import os
import uuid
import threading
from urllib.parse import urlparse
from flask import Blueprint, request, jsonify, send_from_directory
from services.job_store import init_job, get_logs, job_to_dict
from services.live import process_video_task
from services.translator import translate
from services.tts import synthesize
from config import VOICES


api = Blueprint("api", __name__)

def init_paths(download_dir, temp_dir):
    global DOWNLOAD_DIR, TEMP_DIR
    DOWNLOAD_DIR, TEMP_DIR = download_dir, temp_dir

def field(key, default=""):
    data = request.get_json(silent=True)
    val = data.get(key) if isinstance(data, dict) else None
    return val.strip() if isinstance(val, str) else default

def settings():
    lang = field("lang","uz")
    voices = VOICES.get(lang, {})
    return lang, field("voice", next(iter(voices), ""))

@api.get("/api/voices")
def voices():
    return jsonify(VOICES)

@api.post("/api/video/start")
def start_video():
    lang, voice = settings()
    url = field("url")
    try:
        parsed = urlparse(url)
        if parsed.scheme not in ("http","https") or parsed.hostname not in {"youtu.be","youtube.com","www.youtube.com","m.youtube.com","music.youtube.com"}:
            raise ValueError()
    except ValueError:
        return jsonify(error="YouTube havolasini kiriting."), 400
    if lang not in VOICES:return jsonify(error="Tilni tekshiring."),400
    job_id = uuid.uuid4().hex[:16]
    init_job(job_id)
    threading.Thread(target=process_video_task,args=(job_id,url,lang,DOWNLOAD_DIR,TEMP_DIR),daemon=True).start()
    return jsonify(job_id=job_id)

@api.get("/api/video/status/<job_id>")
def video_status(job_id):
    data = job_to_dict(job_id)
    return jsonify(data) if data else (jsonify(error="Vazifa topilmadi."),404)

@api.get("/api/video/logs/<job_id>")
def video_logs(job_id):
    logs, index = get_logs(job_id, max(0,request.args.get("from",0,type=int)))
    return jsonify(logs=logs,next_index=index)

@api.get("/api/stream/<filename>")
@api.get("/api/tts/audio/<filename>")
def stream(filename):
    mime={".ts":"video/mp2t",".m3u8":"application/vnd.apple.mpegurl"}.get(os.path.splitext(filename)[1])
    return send_from_directory(DOWNLOAD_DIR,filename,mimetype=mime)

@api.post("/api/tts")
def tts_from_text():
    text = field("text")
    lang, voice = settings()
    if not (0 < len(text) <= 4500 and voice in VOICES.get(lang,{})):
        return jsonify(error="Ovozni tanlang va 1–4500 ta belgi kiriting."),400
    name = "tts_"+uuid.uuid4().hex+".mp3"
    try:
        synthesize(text,os.path.join(DOWNLOAD_DIR,name),lang,voice)
    except Exception as exc:
        return jsonify(error=f"Ovoz yaratilmadi ({type(exc).__name__}). Boshqa ovozni sinang."),502
    return jsonify(ok=True,voice=VOICES[lang][voice],audio_url="/api/tts/audio/"+name)

@api.post("/api/translate")
def translate_text():
    text, target = field("text"), field("target","uz")
    if not (0 < len(text) <= 4500 and target in VOICES):
        return jsonify(error="Tarjima tilini tanlang va 1–4500 ta belgi kiriting."),400
    try:
        source=field("source","en")
        if source not in VOICES:return jsonify(error="Kirish tilini tanlang."),400
        return jsonify(translated=translate(text,target,source))
    except Exception:
        return jsonify(error="Tarjima tugamadi. Mahalliy model fayllarini tekshiring."),502
