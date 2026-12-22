"""Cue-level speaker tracking. No names or reference voices are required."""
from pathlib import Path
from functools import lru_cache
from collections import Counter
import numpy as np
import kaldi_native_fbank as knf
import onnxruntime as ort

BASE=Path(__file__).resolve().parents[1]
LABELS=('female','male','child')
UZ={'male':'Erkak','female':'Ayol','child':'Bola'}

@lru_cache(maxsize=2)
def model(name):
    opt=ort.SessionOptions()
    opt.intra_op_num_threads=2
    opt.inter_op_num_threads=1
    opt.add_session_config_entry('session.intra_op.allow_spinning','0')
    return ort.InferenceSession(str(BASE/(name+'.onnx')),opt,providers=['CPUExecutionProvider'])

def unit(x):
    return x/max(float(np.linalg.norm(x)),1e-8)

def embedding(x):
    opt=knf.FbankOptions()
    opt.frame_opts.dither=0
    opt.frame_opts.samp_freq=16000
    opt.mel_opts.num_bins=80
    opt.mel_opts.debug_mel=False
    bank=knf.OnlineFbank(opt)
    bank.accept_waveform(16000,x.tolist())
    bank.input_finished()
    f=np.stack([bank.get_frame(i) for i in range(bank.num_frames_ready)])
    f-=f.mean(axis=0)
    return unit(model('speaker').run(None,{'x':f[None]})[0][0])

def classify(x):
    x=x[:36000]
    x=(x-x.mean())/np.sqrt(x.var()+1e-7)
    # This particular ONNX export returns female, male, child, in that order.
    age,probs=model('roles').run(['age','gender'],{'input_values':x[None]})
    prob=probs[0]
    if float(age[0,0])<.19 and float(prob[2])>=.05:
        return 'child',max(.66,float(prob[2]))
    return LABELS[int(prob.argmax())],float(prob.max())

def sample(x):
    x=x.astype(np.float32)/32768
    frames=len(x)//320
    if frames<10:return None
    p=np.mean(x[:frames*320].reshape(-1,320)**2,axis=1)
    hot=np.flatnonzero(p>max(0.0000002,p.max()*0.003))
    if len(hot)<9:return None
    x=x[max(0,hot[0]-3)*320:(hot[-1]+4)*320]
    if len(x)>64000:
        mid=len(x)//2
        x=x[mid-32000:mid+32000]
    return x

class Tracker:
    def __init__(self):
        self.people=[]
        self.counts=Counter()
        self.last=None

        self.links={}

    def identify(self,pcm,face=None):
        known=self.links.get(face)
        if known and known[1]>=2:
            linked=known[0]
        else:
            linked=None
        x=sample(pcm)
        if x is None:
            return linked or self.last or ('female',1)
        v=embedding(x)
        sims=[float(v@p['center']) for p in self.people]
        i=int(np.argmax(sims)) if sims else None
        score=sims[i] if sims else -1
        if linked and score<0.48:
            j=next((k for k,p in enumerate(self.people) if p['role']==linked),None)
            if j is not None and (sims[j]>=max(.13,score-.14) or (score<.24 and len(x)<48000)):
                self.last=linked
                return linked
        # A different mouth track is evidence against merging two similar voices.
        conflict=face is not None and i is not None and any(
            k!=face and r==self.people[i]['role'] and n>=2 for k,(r,n) in self.links.items())
        cutoff=.56 if conflict else (.31 if len(x)<24000 else .40)
        if score>=cutoff:
            p=self.people[i]
            if score>=0.4:
                p['center']=unit(p['center']*min(6,p['n'])+v)
                p['n']+=1
            self.last=p['role']
        elif len(x)<12800 and self.last and not conflict:
            self.last=self.people[i]['role'] if score>0.23 else self.last
        else:
            kind,confidence=classify(x)
            if not conflict and score>0.23 and (self.people[i]['role'][0]==kind or confidence<0.65) and len(x)<32000:
                self.last=self.people[i]['role']
            else:
                self.counts[kind]+=1
                self.last=(kind,self.counts[kind])
                self.people.append(dict(role=self.last,center=v,n=1))
        if face is not None and len(x)>=12800:
            if known is None:self.links[face]=(self.last,1)
            elif known[0]==self.last:self.links[face]=(self.last,known[1]+1)
            elif known[1]<=1:self.links[face]=(self.last,1)
            else:self.links[face]=(known[0],known[1]-1)
        return self.last
