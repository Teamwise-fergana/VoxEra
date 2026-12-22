"""Bounded localhost range reader for a YouTube file still being received."""
import json
import re
import shutil
import time
import uuid
import threading
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse,parse_qs
from yt_dlp import YoutubeDL
from services.downloader import parallel_download,parse_json3_subtitles
from services.job_store import add_log

class Growing:
    def __init__(self,path):
        self.path=path
        self.size=0
        self.total=0
        self.error=False
        self.done=False
        self.stop=False
        self.cv=threading.Condition()
        self.token='/'+uuid.uuid4().hex+'.mp4'

    def update(self,d):
        if self.stop:raise RuntimeError('Stopped')
        with self.cv:
            self.total=d.get('total_bytes') or self.total
            self.size=d.get('downloaded_bytes') or self.size
            self.cv.notify_all()

    def download(self,info):
        try:
            opts=dict(quiet=True,no_warnings=True,noprogress=True,nopart=True,fixup='never',
                progress_hooks=[self.update],socket_timeout=10,retries=2,outtmpl=str(self.path))
            with YoutubeDL(opts) as y:
                ok=y.dl(str(self.path),info)[0]
            if not ok or not self.path.is_file():raise OSError()
            with self.cv:
                self.size=self.total=self.path.stat().st_size
                self.done=True
                self.cv.notify_all()
        except Exception:
            with self.cv:
                self.error=True
                self.cv.notify_all()

    def serve(self):
        file=self
        class Read(BaseHTTPRequestHandler):
            def log_message(self,*a):pass
            def do_GET(self):
                if self.path!=file.token:return self.send_error(404)
                rng=re.fullmatch(r'bytes=(\d+)-(\d*)',self.headers.get('Range',''))
                pos=int(rng[1]) if rng else 0
                stop=min(file.total,int(rng[2])+1) if rng and rng[2] else file.total
                if pos>=stop:return self.send_error(416)
                self.send_response(206 if rng else 200)
                self.send_header('Content-Type','video/mp4')
                self.send_header('Accept-Ranges','bytes')
                self.send_header('Content-Length',str(stop-pos))
                if rng:self.send_header('Content-Range',f'bytes {pos}-{stop-1}/{file.total}')
                self.end_headers()
                try:
                    with file.path.open('rb',buffering=0) as src:
                        src.seek(pos)
                        while pos<stop:
                            with file.cv:
                                file.cv.wait_for(lambda:file.size>pos or file.error or file.done or file.stop,30)
                                if file.stop or file.error or file.size<=pos:return
                            part=src.read(min(65536,file.size-pos,stop-pos))
                            if not part:
                                time.sleep(.03)
                                continue
                            self.wfile.write(part)
                            pos+=len(part)
                except OSError:pass
        self.server=ThreadingHTTPServer(('127.0.0.1',0),Read)
        threading.Thread(target=self.server.serve_forever,daemon=True).start()
        return f'http://127.0.0.1:{self.server.server_port}'+self.token

def captions(y,info,tmp):
    for group,langs in [('subtitles',['en','en-US','en-GB','uz','ru','tr']),
                        ('automatic_captions',['en-orig','ru-orig','uz-orig','tr-orig','en','uz','ru','tr'])]:
        for lang in langs:
            entries=(info.get(group) or {}).get(lang,[])
            track=next((q for q in entries if q.get('ext')=='json3' and q.get('url')),None)
            if not track:continue
            path=tmp/'track.json3'
            with y.urlopen(track['url']) as response:path.write_bytes(response.read())
            rows=parse_json3_subtitles(str(path))
            if rows:
                for r in rows:r['source']=lang.split('-')[0]
                return rows
    raise RuntimeError("Subtitr topilmadi.")

@contextmanager
def source(url,job,download_dir,temp_dir,tmp,early=None):
    u=urlparse(url)
    vid=u.path.strip('/') if u.hostname=='youtu.be' else parse_qs(u.query).get('v',[''])[0]
    cache=Path(temp_dir)/'cache'
    if re.fullmatch('[a-zA-Z0-9_-]{11}',vid):
        media=cache/(vid+'.mp4')
        meta=cache/(vid+'.json')
        if media.exists() and meta.exists():
            try:info=json.loads(meta.read_text(encoding='utf8'))
            except (ValueError,OSError):info={}
            if info.get('subs'):
                add_log(job,'Video va subtitrlar tayyor.','success')
                if early:early(info['subs'],info['duration'])
                yield str(media),info['subs']
                return
    add_log(job,'YouTube oqimi va subtitrlar olinmoqda…')
    pipe=Growing(tmp/'stream.mp4')
    ready=False
    try:
        with ThreadPoolExecutor(max_workers=2) as pool:
            try:
                with YoutubeDL(dict(format='18/best[height<=360][ext=mp4][protocol=https]',
                    js_runtimes={'node':{}},extractor_args={'youtube':{'skip':['hls','dash']}},quiet=True,no_warnings=True,noprogress=True,noplaylist=True,
                    socket_timeout=10,retries=1)) as y:
                    info=y.extract_info(url,download=False)
                    if info.get('is_live') or not info.get('duration'):raise ValueError()
                    task=pool.submit(pipe.download,info)
                    rows=captions(y,info,tmp)
                    if early:early(rows,info['duration'])
                    with pipe.cv:
                        pipe.cv.wait_for(lambda:pipe.error or pipe.done or (pipe.total and pipe.size>=65536),20)
                        if pipe.error or not pipe.total or not pipe.size:raise OSError()
                    handle=pipe.serve()
                    ready=True
            except Exception:
                pipe.stop=True
            if ready:
                add_log(job,f"Oqim ochildi · {len(rows)} ta subtitr",'success')
                yield handle,rows
                if pipe.done and re.fullmatch('[a-zA-Z0-9_-]{11}',vid):
                    try:
                        cache.mkdir(exist_ok=True)
                        if sum(p.stat().st_size for p in cache.glob('*.mp4'))+pipe.size<350*1024**2:
                            shutil.copyfile(pipe.path,media)
                            meta.write_text(json.dumps(dict(duration=info['duration'],subs=rows)),encoding='utf8')
                    except OSError:pass
                return
    finally:
        with pipe.cv:
            pipe.stop=True
            pipe.cv.notify_all()
        if ready:
            pipe.server.shutdown()
            pipe.server.server_close()
    add_log(job,'Muqobil video formati yuklanmoqda…')
    path,_,rows=parallel_download(url,job,download_dir,temp_dir,add_log)
    try:yield path,rows
    finally:Path(path).unlink(missing_ok=True)
