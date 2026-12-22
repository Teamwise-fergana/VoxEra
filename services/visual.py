"""Transient, per-video face tracks and mouth activity. No external gallery."""
from pathlib import Path
import subprocess
import cv2 as cv
import numpy as np
from services.speakers import unit

BASE=Path(__file__).resolve().parents[1]
W,H,FPS=480,288,5
cv.setNumThreads(2)

class Faces:
    def __init__(self,path):
        self.detector=cv.FaceDetectorYN.create(str(BASE/'face_detection_yunet_2023mar.onnx'),'',(W,H),0.70)
        self.rec=cv.FaceRecognizerSF.create(str(BASE/'face_recognition_sface_2021dec_int8.onnx'),'')
        self.gallery=[]
        self.tick=0
        self.active=0
        self.pipe=subprocess.Popen(['ffmpeg','-v','error','-threads','2','-i',str(path),'-an','-vf',
            f'fps={FPS},scale={W}:{H}:force_original_aspect_ratio=decrease,pad={W}:{H}:(ow-iw)/2:(oh-ih)/2',
            '-pix_fmt','bgr24','-f','rawvideo','pipe:1'],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)

    def close(self):
        self.pipe.stdout.close()
        if self.pipe.poll() is None:self.pipe.terminate()
        self.pipe.wait(timeout=10)

    def match(self,crop,used):
        feat=unit(self.rec.feature(crop).flatten())
        scores=[float(v@feat) if i not in used else -1 for i,v in enumerate(self.gallery)]
        if scores and max(scores)>=.39:
            i=int(np.argmax(scores))
            self.gallery[i]=unit(5*self.gallery[i]+feat)
            return i
        self.gallery.append(feat)
        return len(self.gallery)-1

    def speaker(self,start,end):
        tracks=[]
        stop=min(end,start+2.6)
        while self.tick/FPS<stop:
            data=self.pipe.stdout.read(W*H*3)
            if len(data)!=W*H*3:return None
            t=self.tick
            self.tick+=1
            if t/FPS<start:continue
            im=np.frombuffer(data,dtype=np.uint8).reshape(H,W,3)
            boxes=self.detector.detect(im)[1]
            if boxes is None:continue
            for b in boxes:
                if b[2]<24 or b[3]<32:continue
                center=b[:2]+b[2:4]*.5
                patch=self.rec.alignCrop(im,b)
                gray=cv.GaussianBlur(cv.cvtColor(patch,cv.COLOR_BGR2GRAY),(5,5),0)
                eligible=[p for p in tracks if p['time']==t-1 and abs(p['w']-b[2])<.28*b[2]]
                p=min(eligible,key=lambda r:np.linalg.norm(r['center']-center),default=None)
                if p is None or np.linalg.norm(p['center']-center)>.30*b[2]:
                    p=dict(changes=[],patch=patch,first=t)
                    tracks.append(p)
                else:
                    diff=cv.absdiff(p['gray'],gray)
                    mouth=float(diff[80:102,34:79].mean())
                    rest=float(diff[51:75,22:91].mean())
                    p['changes'].append(mouth-0.85*rest)
                p.update(center=center,w=b[2],gray=gray,time=t)
        candidates=[]
        occupied={}
        for p in tracks:
            if len(p['changes'])<2:continue
            used={i for i,last in occupied.items() if last>=p['first']}
            i=self.match(p['patch'],used)
            occupied[i]=p['time']
            score=float(np.mean(p['changes']))*min(1,len(p['changes'])/4)
            candidates.append((score,i))
        candidates.sort(reverse=True)
        if not candidates or candidates[0][0]<2.0:return None
        if any(i!=candidates[0][1] and s>candidates[0][0]*.76 for s,i in candidates[1:]):return None
        self.active+=1
        return candidates[0][1]
