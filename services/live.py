"""VoxEra: pipelined cue analysis, translation, speech and one HLS timeline."""
import json
import subprocess
import time
import threading
from pathlib import Path
from tempfile import TemporaryDirectory
from concurrent.futures import ThreadPoolExecutor,Future
import numpy as np
from services.source import source
from services.dubbing import prepare,media_duration,segments,fit
from services.speakers import Tracker,UZ
from services.visual import Faces
from services.tts import Speech,RATE
from services.translator import Translation
from services.job_store import set_job_field,add_log

def blocks(rows,duration):
    i=0
    while i<len(rows):
        j=i+1
        budget=0 if i==0 else (7 if i==1 else 19)
        while j<len(rows) and j-i<14 and rows[j]['start']-rows[i]['start']<budget:j+=1
        stop=duration if j==len(rows) else rows[j]['start']
        yield rows[i:j],stop
        i=j

def analyze(video,rows,duration,job,stop):
    tracker=Tracker()
    faces=None
    src=subprocess.Popen(['ffmpeg','-v','error','-i',video,'-vn','-ac','1','-ar','16000','-f','s16le','pipe:1'],
        stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
    offset=0
    roles=set()
    try:
        try:faces=Faces(video)
        except Exception:add_log(job,'Tasvir olinmadi. Tahlil ovoz orqali davom etadi.','warning')
        for group,end in blocks(rows,duration):
            for r in group:
                if stop.is_set():return
                face=None
                if faces:
                    try:face=faces.speaker(r['start'],r['end'])
                    except Exception:
                        faces.close()
                        faces=None
                width=r['end']-r['start']
                a=round((r['start']+max(0.,width-4)*.68)*16000)
                b=min(round(r['end']*16000),a+64000)
                while offset<a:
                    gap=src.stdout.read(min(65536,(a-offset)*2))
                    if not gap:break
                    offset+=len(gap)//2
                data=src.stdout.read(max(0,b-a)*2)
                offset+=len(data)//2
                r['role']=tracker.identify(np.frombuffer(data,dtype='<i2'),face)
                if r['role'] not in roles:
                    roles.add(r['role'])
                    k,n=r['role']
                    add_log(job,f"{r['start']:.1f} s · {UZ[k]} {n}",'highlight')
                    set_job_field(job,speakers=len(roles))
            yield segments(group),end
    finally:
        if faces:faces.close()
        src.stdout.close()
        if src.poll() is None:src.terminate()
        src.wait(timeout=10)

def encoder(video,job,folder,duration):
    return subprocess.Popen(['ffmpeg','-v','error','-y','-threads','2','-i',video,
        '-probesize','2048','-analyzeduration','0','-f','s16le','-ar','24000','-ac','1','-i','pipe:0',
        '-filter_complex','[0:a]volume=0.10[bg];[1:a][bg]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.95:latency=1[a]',
        '-map','0:v:0','-map','[a]','-t',str(duration),'-vf','pad=ceil(iw/2)*2:ceil(ih/2)*2',
        '-c:v','libx264','-preset','ultrafast','-tune','zerolatency','-crf','25','-threads','2',
        '-pix_fmt','yuv420p','-force_key_frames','expr:gte(t,n_forced*1)','-sc_threshold','0',
        '-c:a','aac','-ar','24000','-ac','1','-b:a','96k','-f','hls','-hls_time','1','-hls_list_size','0',
        '-hls_playlist_type','event','-hls_flags','independent_segments+temp_file','-hls_segment_filename',
        job+'_%05d.ts',job+'.m3u8'],stdin=subprocess.PIPE,cwd=folder,stderr=subprocess.DEVNULL)

def live(video,subs,lang,job,folder,start,pre=None):
    duration=media_duration(video)
    rows=prepare(subs,duration)
    if not rows:raise RuntimeError("O‘qiladigan subtitr topilmadi.")
    set_job_field(job,subs_total=len(rows),status='Birinchi gaplar tarjima qilinmoqda…')
    stop=threading.Event()
    add_log(job,f"Manba tayyor · {time.monotonic()-start:.3f} s")
    enc=encoder(video,job,folder,duration)
    path=folder/(job+'.m3u8')
    tr=pre['tr'] if pre else Translation(lang,rows[0]['source'])
    speech=Speech(lang)
    def synthesize(r,line,stop_time):
        x=None
        if pre and r['start']==rows[0]['start'] and r['role'] in pre['audio']:
            sample=pre['audio'][r['role']].result()
            if sample is not None:x=sample
        if x is None:x=speech.line(line,r['role'])
        limit=round(min(stop_time,r['end']+.45)*RATE)-round(r['start']*RATE)
        z,speed=fit(x,max(1,limit))
        return z,speed
    def translate(group):
        lines=tr.batch([q['text'] for q in group])
        return lines,('local' if tr.offline else 'online')
    def observe():
        while not stop.wait(.08):
            if path.exists():
                try:num=path.read_text(encoding='utf8').count('#EXTINF')
                except OSError:continue
                if num>=2:
                    latency=round(time.monotonic()-start,2)
                    set_job_field(job,playlist='/api/stream/'+path.name,latency=latency,status='Dublyaj davom etmoqda')
                    add_log(job,f'Birinchi qismlar tayyor · {latency} s','success')
                    return
    waiter=threading.Thread(target=observe,daemon=True)
    waiter.start()
    used=cursor=0
    records=[]
    def zeros(n):
        while n>0:
            block=min(n,24000)
            enc.stdin.write(bytes(2*block))
            n-=block
    stream=analyze(video,rows,duration,job,stop)
    # Predict a continuation. Reuse its audio only for the same confirmed
    # speaker, word boundaries and time slots. Never guess who is speaking.
    windows=iter(blocks(rows,duration))
    next(windows)
    look=next(windows,None)
    predicted=None
    def speculate(workers,identity):
        if not look:return None
        group,end=look
        merged=segments([dict(r,role=identity) for r in group])
        until=merged[1]['start'] if len(merged)>1 else end
        def run():
            try:
                lines,mode=translate(merged)
                z=synthesize(merged[0],lines[0],until)
                return lines,mode,z
            except Exception:return None
        return signature(merged),identity,workers.submit(run)
    def signature(group):return [(r['start'],r['end'],r['text']) for r in group]

    try:
        with ThreadPoolExecutor(1) as vision,ThreadPoolExecutor(1) as mt,ThreadPoolExecutor(2) as voices:
            first=pre['translation'] if pre else mt.submit(translate,rows[:1])
            def ahead():
                result=next(stream,None)
                if result is None:return None
                group,end=result
                if group[0]['start']==rows[0]['start']:return group,end,first
                if predicted and predicted[0]==signature(group):return group,end,None
                return group,end,mt.submit(translate,group)
            pending=vision.submit(ahead)
            try:
                while True:
                    part=pending.result()
                    if part is None:break
                    group,end,translated=part
                    if used==0:predicted=speculate(mt,group[0]['role'])
                    pending=vision.submit(ahead)
                    prefetched=None
                    if translated is None:
                        result=predicted[2].result()
                        if result:
                            lines,mode,z0=result
                            if group[0]['role']==predicted[1]:prefetched=z0
                        else:lines,mode=translate(group)
                    else:lines,mode=translated.result()
                    work=[]
                    for i,(row,line) in enumerate(zip(group,lines,strict=True)):
                        until=group[i+1]['start'] if i+1<len(group) else end
                        if i==0 and prefetched is not None:
                            future=Future()
                            future.set_result(prefetched)
                        else:future=voices.submit(synthesize,row,line,until)
                        work.append((row,until,future))
                    for row,until,future in work:
                        a=round(row['start']*RATE)
                        zeros(a-cursor)
                        z,speed=future.result()
                        enc.stdin.write(z.tobytes())
                        cursor=a+len(z)
                        used+=row['n']
                        zeros(round(until*RATE)-cursor)
                        cursor=round(until*RATE)
                        enc.stdin.flush()
                        elapsed=round(time.monotonic()-start,3)
                        records.append([elapsed,round(until,3),round(speed,3),used,mode,row['role'][0],row['role'][1],round(row['start'],3),round(row['end'],3)])
                        set_job_field(job,subs_used=used,progress=min(99,int(100*until/duration)),ready=round(until,2))
                    add_log(job,f'{used}/{len(rows)} · {end:.1f} s tayyor','success')
            finally:stop.set()
        enc.stdin.close()
        if enc.wait(timeout=90) or not path.exists():raise RuntimeError("Video oqimi uzildi.")
        final=folder/(job+'_dub.mp4')
        subprocess.run(['ffmpeg','-v','error','-y','-i',str(path),'-c','copy','-movflags','+faststart',str(final)],
                       check=True,timeout=max(120,duration))
        set_job_field(job,result='/api/stream/'+final.name,done=True,progress=100,status='Tayyor')
        add_log(job,'MP4 tayyor.','success')
        return records
    finally:
        stop.set()
        stream.close()
        if enc.poll() is None:enc.kill()
        enc.wait(timeout=10)
        if not enc.stdin.closed:
            try:enc.stdin.close()
            except OSError:pass

def process_video_task(job,url,lang,download_dir,temp_dir):
    start=time.monotonic()
    threading.Thread(target=warmup,daemon=True).start()
    try:
        with TemporaryDirectory(dir=temp_dir) as w,ThreadPoolExecutor(3) as fast:
            pre={}
            def early(rows,duration):
                prepared=prepare(rows[:3],duration)
                if not prepared:return
                first=prepared[0]
                tr=Translation(lang,first['source'])
                def initial():
                    text=tr.batch([first['text']])
                    return text,('local' if tr.offline else 'online')
                mt=fast.submit(initial)
                pre.update(tr=tr,translation=mt,audio={})
                def candidate(role):
                    try:
                        from services.tts import online,profile,ff,trim
                        import asyncio
                        voice,_=profile(lang,role)
                        text=mt.result()[0][0]
                        data=asyncio.run(asyncio.wait_for(online(text,voice),timeout=6))
                        x=trim(np.frombuffer(ff(["-i","pipe:0","-ar","24000","-ac","1","-f","s16le","pipe:1"],data),dtype="<i2"))
                        x=x.astype(np.float32)
                        gain=min(28500/max(1,float(np.abs(x).max())),3400/max(1,float(np.sqrt(np.mean(x*x)))))
                        return (x*gain).astype('<i2')
                    except Exception:return None
                for role in [('male',1),('female',1)]:pre['audio'][role]=fast.submit(candidate,role)
            with source(url,job,download_dir,temp_dir,Path(w),early) as (video,subs):
                if not subs:raise RuntimeError("Subtitrli videoni tanlang.")
                return live(video,subs,lang,job,Path(download_dir),start,pre)
    except Exception as exc:
        msg=str(exc)[:140] if isinstance(exc,RuntimeError) else f"Oqim uzildi ({type(exc).__name__}). Havolani qayta tekshiring."
        add_log(job,msg,'error')
        set_job_field(job,status=msg,done=True)
        return None


def warmup():
    from services.speakers import model
    model('speaker')
    model('roles')
