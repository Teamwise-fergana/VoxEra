import asyncio
import subprocess
import sys
import tempfile
import textwrap
from pathlib import Path
from functools import lru_cache
from threading import Lock
import numpy as np
from config import EDGE

BASE=Path(__file__).resolve().parents[1]
RATE=24000
_lock=Lock()

@lru_cache(maxsize=1)
def _local():
    from gapiring import Gapiring
    return Gapiring("edge",path=BASE/"model")

def ff(args,data=None):
    r=subprocess.run(["ffmpeg","-v","error","-y",*args],input=data,capture_output=True,timeout=100,check=True)
    return r.stdout

def pcm(data,rate=RATE,filters="anull"):
    return np.frombuffer(ff(["-f","s16le","-ar",str(rate),"-ac","1","-i","pipe:0","-af",filters,
        "-f","s16le","-ar",str(RATE),"-ac","1","pipe:1"],data),dtype="<i2")

async def online(text,voice):
    import edge_tts
    data=bytearray()
    async for part in edge_tts.Communicate(text,voice,connect_timeout=5,receive_timeout=10).stream():
        if part["type"]=="audio":data.extend(part["data"])
    return bytes(data)

@lru_cache(maxsize=1)
def _nano():
    from gapiring import Gapiring
    return Gapiring("nano",path=BASE/"nano",dictionary=False)

def local(text,lang,kind,num=1):
    if lang=="uz":
        with _lock:
            x=_nano().speak(text) if kind=="female" and num%3==0 else _local().speak(text,voice="m1" if kind=="male" else "f1")
        return (np.clip(x,-1,1)*32767).astype("<i2")
    data=subprocess.run([sys.executable,"-B",str(BASE/"services/espeak_voice.py"),lang,kind],
        input=text.encode(),capture_output=True,timeout=20,check=True).stdout
    return pcm(data,22050)

def trim(x):
    if len(x)<480 or not np.any(x):raise RuntimeError("Ovoz olinmadi.")
    p=(np.pad(x.astype(np.float32),(0,(-len(x))%480)).reshape(-1,480)**2).mean(axis=1)
    a=np.flatnonzero(p>p.max()*0.0003)
    return x[max(0,int(a[0])-2)*480:(int(a[-1])+4)*480]

def profile(lang,role):
    kind,num=role
    voices=EDGE[lang]
    # Keep allocating distinct shifts beyond the first six voices.
    k=num-1
    shifts=[0,-2.7,2.1,-4,3.2,-1.2]
    semitones=shifts[k] if k<6 else 3.5-6.8*((k*.61803398875)%1)
    semitones=round(semitones,4)
    if kind=="child":
        if lang=="en":return "en-US-AnaNeural",semitones
        return voices[1],5.3+semitones*.42
    # A second Uzbek speaker uses the independent local voice bank.
    if lang=="uz" and (num%2==0 or (kind=="female" and num%3==0)):return None,semitones
    j=2 if lang=="en" and num%2==0 else 0
    return voices[j+int(kind=="female")],semitones

class Speech:
    def __init__(self,lang):
        self.lang=lang
        self.offline=False
        self.cache={}
        self.last_voice=""
    def line(self,text,role):
        key=(text,role)
        if key in self.cache:
            clip,self.last_voice=self.cache[key]
            return clip
        voice,shift=profile(self.lang,role)
        x=None
        if voice and not self.offline:
            try:
                data=asyncio.run(asyncio.wait_for(online(text,voice),timeout=15))
                x=trim(np.frombuffer(ff(["-i","pipe:0","-ar","24000","-ac","1","-f","s16le","pipe:1"],data),dtype="<i2"))
                self.last_voice=voice
            except Exception:
                self.offline=True
        if x is None:
            x=trim(local(text,self.lang,*role))
            self.last_voice=("m1" if role[0]=="male" else "f1") if self.lang=="uz" else "espeak-"+role[0]
            if self.lang=="uz" and role[0]=="female" and role[1]%3==0:self.last_voice="nano"
            if self.lang=="en" and role[0]=="child":shift+=2.5
        self.last_voice+=f"@{shift:+.4f}"
        if shift:
            ratio=2**(shift/12)
            x=pcm(x.tobytes(),filters=f"asetrate={round(RATE*ratio)},aresample=24000,atempo={1/ratio:.6f}")
        x=x.astype(np.float32)
        gain=min(28500/max(1,float(np.abs(x).max())),3400/max(1,float(np.sqrt(np.mean(x*x)))))
        clip=(x*gain).astype("<i2")
        if len(self.cache)>=32:self.cache.pop(next(iter(self.cache),None),None)
        self.cache[key]=(clip,self.last_voice)
        return clip

def synthesize(text,filename,lang,voice):
    speaker=Speech(lang)
    with tempfile.TemporaryDirectory(dir=Path(filename).parent) as temp:
        path=Path(temp)/"audio.raw"
        with path.open("wb") as f:
            for line in textwrap.wrap(text,width=240):
                f.write(speaker.line(line,(voice,1)).tobytes())
                f.write(bytes(4800))
        ff(["-f","s16le","-ar","24000","-ac","1","-i",str(path),"-b:a","96k",str(filename)])
