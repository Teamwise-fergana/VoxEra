"""Per-cue audiovisual dubbing, with one continuous output media timeline."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import re
import subprocess
import numpy as np
from services.downloader import parallel_download
from services.job_store import add_log,set_job_field
from services.translator import Translation
from services.tts import Speech,pcm,RATE
from services.speakers import Tracker,UZ
from services.visual import Faces

def fit(x,limit):
    # Preserve the intended pitch. Keep short pauses and avoid overstretching.
    ratio=max(.92,len(x)/max(1,limit-480))
    if .985<ratio<1.02 and len(x)<=limit:return x,1.
    chain=[]
    r=ratio
    while r>2:
        chain.append("atempo=2")
        r/=2
    chain.append(f"atempo={r:.7f}")
    z=pcm(x.tobytes(),filters=','.join(chain))
    if not len(z):z=x
    if len(z)>limit:
        # Compensate for the residual frame rounding without cutting the last word.
        z=np.interp(np.linspace(0,len(z)-1,limit),np.arange(len(z)),z).astype('<i2')
    return z,len(x)/max(len(z),1)

def media_duration(video):
    return float(subprocess.check_output(['ffprobe','-v','error','-show_entries','format=duration',
        '-of','csv=p=0',str(video)],timeout=30))

def prepare(rows,duration):
    keep=[]
    for r in sorted(rows,key=lambda r:r['start']):
        a=max(0,r['start'])
        b=min(duration,r['end'])
        if a>=duration or b<=a:continue
        cleaned=re.sub(r'\[[^\]]*\]|[♪♫]+',' ',r['text']).strip()
        if not any(c.isalnum() for c in cleaned):continue
        parts=[s.strip(' >-') for s in re.split(r'\s*>>\s*',cleaned) if s.strip(' >-')]
        weight=sum(map(len,parts))
        pos=a
        for text in parts:
            end=pos+(b-a)*len(text)/weight
            if keep and pos-keep[-1]['start']<.08:
                keep[-1]['text']+=' '+text
                keep[-1]['end']=max(keep[-1]['end'],end)
            else:
                keep.append(dict(start=pos,end=end,text=text,source=r.get("source","en"),n=1))
            pos=end
    for r,q in zip(keep,keep[1:]):r['end']=min(q['start'],r['end'])
    return keep

def segments(rows):
    out=[]
    for row in rows:
        if out and row['role']==out[-1]['role'] and row['start']-out[-1]['end']<.65 and (
            row['end']-out[-1]['start']<9 and len(row['text'])+len(out[-1]['text'])<195
            and not re.search(r'[.!?]$',out[-1]['text'])):
            out[-1]['text']+=' '+row['text']
            out[-1]['end']=row['end']
            out[-1]['n']+=1
        else:out.append(row.copy())
    return out

def analyze(video,rows,tmp,job):
    raw=tmp/'source.raw'
    subprocess.run(['ffmpeg','-v','error','-y','-i',str(video),'-vn','-ac','1','-ar','16000','-f','s16le',str(raw)],
        check=True,timeout=600)
    tracker=Tracker()
    faces=None
    try:
        faces=Faces(video)
    except Exception:
        add_log(job,'Tasvir tahlili ochilmadi. Ovoz bo‘yicha ajratish davom etmoqda.','warning')
    try:
        with raw.open('rb') as source:
            for i,r in enumerate(rows):
                face=None
                if faces is not None:
                    try:face=faces.speaker(r['start'],r['end'])
                    except Exception:
                        faces.close()
                        faces=None
                        add_log(job,'Tasvir uzildi. Ovoz tahlili davom etmoqda.','warning')
                start=int(r['start']*16000)
                source.seek(start*2)
                x=np.frombuffer(source.read(min(96000,int(r['end']*16000)-start)*2),dtype='<i2')
                r['role']=tracker.identify(x,face)
                r['face']=face
                set_job_field(job,progress=1+int(24*(i+1)/len(rows)),speakers=len(tracker.people))
                if (i+1)%25==0:add_log(job,f"Ovozlar tahlili · {i+1}/{len(rows)}")
        if faces is not None:
            add_log(job,f"Yuz harakati aniqlangan replikalar · {faces.active}/{len(rows)}")
    finally:
        if faces is not None:faces.close()
    roles=sorted({r['role'] for r in rows})
    set_job_field(job,speakers=len(roles))
    add_log(job,' · '.join(f'{UZ[k]} {i}' for k,i in roles),'highlight')

def render(video,rows,lang,duration,tmp,job,audit):
    engine=Translation(lang,rows[0]['source'])
    speech=Speech(lang)
    audio=tmp/'speech.raw'
    count=0
    prior_online=[]
    with audio.open('wb') as f:
        f.truncate(round(duration*RATE)*2)
        for lead in range(0,len(rows),16):
            group=rows[lead:lead+16]
            add_log(job,f"Tarjima va ovoz · {lead+1}–{lead+len(group)} / {len(rows)}")
            lines=engine.batch([q['text'] for q in group])
            for i,(r,line) in enumerate(zip(group,lines,strict=True),lead):
                start=round(r['start']*RATE)
                next_start=rows[i+1]['start'] if i+1<len(rows) else duration
                stop=round(min(next_start,r['end']+.45,duration)*RATE)
                if stop<=start:continue
                online_before=not speech.offline
                x=speech.line(line,r['role'])
                if online_before and speech.offline:
                    # Rebuild earlier cloud lines locally so the same role never
                    # changes its base voice halfway through the finished film.
                    add_log(job,'Ovoz xizmati uzildi. Saqlangan ohanglar moslanmoqda…','warning')
                    speech.cache.clear()
                    fallback_voice=speech.last_voice
                    for old,txt,pos in prior_online:
                        size=old['limit']
                        alt,ratio=fit(speech.line(txt,old['role']),size)
                        f.seek(pos*2)
                        f.write(alt.tobytes())
                        f.write(bytes((size-len(alt))*2))
                        old.update(profile=speech.last_voice,tempo=round(ratio,4),samples=len(alt))
                    speech.last_voice=fallback_voice
                z,speed=fit(x,stop-start)
                f.seek(start*2)
                f.write(z.tobytes())
                count+=r['n']
                audit.append(dict(start=r['start'],end=r['end'],role=r['role'],profile=speech.last_voice,
                    tempo=round(speed,4),samples=len(z),limit=stop-start,translation='local' if engine.offline else 'online'))
                if 'Neural@' in speech.last_voice:prior_online.append((audit[-1],line,start))
                set_job_field(job,subs_used=count,progress=25+int(64*(i+1)/len(rows)))
    return audio

def mux(video,raw,out,duration):
    subprocess.run(['ffmpeg','-v','error','-y','-i',str(video),'-f','s16le','-ar','24000','-ac','1','-i',str(raw),
        '-filter_complex','[0:a]volume=0.10[bg];[1:a][bg]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.95:latency=1[a]',
        '-map','0:v:0','-map','[a]','-vf','pad=ceil(iw/2)*2:ceil(ih/2)*2','-c:v','libx264','-preset','veryfast',
        '-threads','3','-crf','22','-pix_fmt','yuv420p','-c:a','aac','-b:a','96k','-ac','1','-ar','24000',
        '-movflags','+faststart','-t',str(duration),str(out)],check=True,timeout=max(180,duration*3))
    if abs(media_duration(out)-duration)>.30:raise RuntimeError("Video davomiyligi mos kelmadi.")

def dub(video,subs,lang,job,download_dir,temp_dir):
    duration=media_duration(video)
    rows=prepare(subs,duration)
    if not rows:raise RuntimeError("Bu videoda o‘qiladigan subtitr topilmadi.")
    add_log(job,'Yuzlar, lab harakati va ovozlar tahlil qilinmoqda…','highlight')
    set_job_field(job,subs_total=len(rows),status="Personajlar aniqlanmoqda")
    audit=[]
    with TemporaryDirectory(dir=temp_dir) as w:
        tmp=Path(w)
        analyze(video,rows,tmp,job)
        set_job_field(job,status="Tarjima va ovoz")
        raw=render(video,segments(rows),lang,duration,tmp,job,audit)
        add_log(job,'Video va ovoz birlashtirilmoqda…')
        set_job_field(job,progress=92,status="Video tayyorlanmoqda")
        out=tmp/(job+'_dub.mp4')
        mux(video,raw,out,duration)
        out.replace(Path(download_dir)/out.name)
    add_log(job,"Dublyaj tayyor.","success")
    set_job_field(job,result='/api/stream/'+out.name,status='Tayyor',progress=100,done=True)
    return audit

def process_video_task(job,url,lang,download_dir,temp_dir):
    video=None
    try:
        video,_,subs=parallel_download(url,job,download_dir,temp_dir,add_log)
        if not subs:raise RuntimeError("Subtitr olinmadi. Subtitrli videoni tanlang.")
        dub(video,subs,lang,job,download_dir,temp_dir)
    except Exception as exc:
        msg=str(exc)[:170] if isinstance(exc,RuntimeError) else f"Dublyaj tugamadi ({type(exc).__name__})."
        add_log(job,msg,"error")
        set_job_field(job,status=msg,done=True)
    finally:
        if video:Path(video).unlink(missing_ok=True)
