"""Offline regression checks. Run with the same interpreter as app.py."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from services import dubbing as d
from services.tts import Speech,profile
from services.job_store import init_job
from app import create_app
import numpy as np
import requests

def check():
    import os
    os.environ.pop("VOXERA_GEMINI_API_KEY",None)
    app=create_app()
    c=app.test_client()
    host='http://127.0.0.1:5009'
    page=c.get('/',base_url=host).get_data(as_text=True)
    assert all(x not in page for x in ('id="duration"','videoVoice','id="engine"','NLLB','Gapiring','Mahalliy tarjima','Sun’iy intellekt va neyron tarmoqlar','class="subtitle"'))
    for kind in ('male','female','child'):
        assert len({profile('uz',(kind,n)) for n in range(1,101)})==100
    with patch('services.translator.requests.get',side_effect=requests.Timeout()) as attempts:
        r=c.post('/api/translate',base_url=host,json=dict(text='Good morning.',source='en',target='uz'))
        assert r.status_code==200 and r.json['translated'] and attempts.call_count==1
    # Verify optional Gemini routing and client isolation without contacting a service.
    fake="sample-only-for-offline-test"
    with patch.dict(os.environ,{"VOXERA_GEMINI_API_KEY":fake}), patch('services.translator.requests.post') as send:
        send.return_value.json.return_value={"candidates":[{"content":{"parts":[{"text":'["Sinov"]'}]}}]}
        r=c.post('/api/translate',base_url=host,json=dict(text='This text has no fixed match.',source='en',target='uz'))
        assert r.status_code==200 and r.json['translated']=='Sinov'
        assert send.call_count==1 and send.call_args.kwargs['headers']['x-goog-api-key']==fake
        assert fake not in r.get_data(as_text=True) and fake not in c.get('/',base_url=host).get_data(as_text=True)
    with patch('services.tts.online',side_effect=TimeoutError()):
        for lang,text in [('uz','Bugun havo yaxshi.'),('ru','Добрый день.'),('tr','Merhaba.'),('en','Hello.')]:
            speech=Speech(lang)
            assert len(speech.line(text,('male',1)))>1000 and speech.offline
    with TemporaryDirectory(dir='temp') as w:
        tmp=Path(w)
        data=d.pcm((np.sin(np.arange(24000)*.02)*20000).astype('<i2').tobytes())
        from services.tts import ff
        mp3=ff(['-ar','24000','-ac','1','-f','s16le','-i','pipe:0','-f','mp3','pipe:1'],data.tobytes())
        init_job('test')
        rows=[dict(source='uz',role=('female',1),text=t,start=i*3,end=i*3+2.8,n=1) for i,t in enumerate(['Salom.','Yaxshimisiz?'])]
        audit=[]
        with patch('services.tts.online',side_effect=[mp3,TimeoutError()]):
            raw=d.render(None,rows,'uz',6,tmp,'test',audit)
            assert raw.stat().st_size==6*24000*2 and len(audit)==2
            assert all(r['profile'].startswith('f1@') and r['samples']<=r['limit'] for r in audit)
    print('OK: display, profiles, offline translation, 4 TTS languages, mid-job fallback, timeline.')

if __name__=='__main__':check()
