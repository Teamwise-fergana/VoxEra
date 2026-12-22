import os
import json
import time
import shutil
from concurrent.futures import ThreadPoolExecutor

from yt_dlp import YoutubeDL


# =========================
# Helpers
# =========================

def _which(cmd: str) -> str | None:
    try:
        return shutil.which(cmd)
    except Exception:
        return None


def _safe_remove(path: str) -> None:
    try:
        if path and os.path.exists(path):
            os.remove(path)
    except Exception:
        pass


def parse_json3_subtitles(filepath: str) -> list[dict]:
    """
    json3 subtitle -> [{'start': float, 'end': float, 'duration': float, 'text': str}, ...]
    """
    subs: list[dict] = []
    try:
        with open(filepath, "r", encoding="utf-8") as f:
            data = json.load(f)

        raw_events = []
        for event in data.get("events", []):
            if "segs" not in event:
                continue

            start_ms = event.get("tStartMs", 0)
            duration_ms = event.get("dDurationMs", 0)
            text = "".join(seg.get("utf8", "") for seg in event.get("segs", []))
            text = text.replace("\n", " ").strip()

            if not text:
                continue

            low = text.lower()
            if low in ("[music]", "[applause]", "[laughter]"):
                continue

            raw_events.append({
                "start": start_ms / 1000.0,
                "duration": (duration_ms / 1000.0) if duration_ms > 0 else 2.0,
                "text": text
            })

        for i, ev in enumerate(raw_events):
            if i + 1 < len(raw_events):
                ev_end = min(ev["start"] + ev["duration"], raw_events[i + 1]["start"] - 0.1)
            else:
                ev_end = ev["start"] + ev["duration"]

            if ev_end <= ev["start"]:
                ev_end = ev["start"] + 0.5

            subs.append({
                "start": float(ev["start"]),
                "end": float(ev_end),
                "duration": float(ev_end - ev["start"]),
                "text": ev["text"],
            })

    except Exception:
        # bo'sh qaytaraveramiz
        pass
    finally:
        _safe_remove(filepath)

    return subs


# =========================
# Downloaders
# =========================

def download_video_only(url: str, job_id: str, download_dir: str, add_log) -> tuple[str, int]:
    """
    Video yuklaydi. Format mos kelmasa fallback bilan qayta urinadi.
    """
    add_log(job_id, "⬇️ Video yuklanmoqda...", "info")
    start = time.time()

    add_log(job_id, "JS muhiti: Node.js" if _which("node") else "Node.js topilmadi", "info")

    # 1) 360p atrofida optimal
    primary_format = "bv*[height<=360]+ba/best[height<=360]/best"
    # 2) fallback
    fallback_format = "bestvideo+bestaudio/best"

    outtmpl = os.path.join(download_dir, f"{job_id}.%(ext)s")

    def _run_download(fmt: str) -> tuple[str, int, str]:
        ydl_opts = {
            "format": fmt,
            "outtmpl": outtmpl,
            "merge_output_format": "mp4",
            "retries": 3,
            "fragment_retries": 3,
            "quiet": True, "noprogress": True,
            "no_warnings": True,

            "js_runtimes": {"node": {}},
            "noplaylist": True, "socket_timeout": 15,
        }

        with YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=True)
            video_path = info.get("filepath") or ydl.prepare_filename(info)
            duration = int(info.get("duration", 0) or 0)
            title = (info.get("title", "Video") or "Video")[:60]
            return video_path, duration, title

    last_err = None
    for fmt in (primary_format, fallback_format):
        try:
            video_path, duration, title = _run_download(fmt)
            if not os.path.isfile(video_path):
                raise RuntimeError("Video fayli topilmadi")
            size_mb = (os.path.getsize(video_path) / (1024 * 1024)) if os.path.exists(video_path) else 0.0
            add_log(job_id, f"✅ Video: <b>{duration}s</b> ({size_mb:.1f}MB) [{time.time()-start:.1f}s]", "success")
            add_log(job_id, f"📹 {title}", "info")
            return video_path, duration
        except Exception as e:
            last_err = e
            add_log(job_id, f"⚠️ Format ishlamadi ({fmt}): {str(e)[:140]}", "warning")

    raise Exception(f"ERROR: Video yuklab bo'lmadi: {last_err}")


def download_subtitles_only(url: str, job_id: str, temp_dir: str, add_log) -> list[dict] | None:
    """
    Subtitle yuklaydi (json3). Topilmasa None.
    """
    add_log(job_id, "⬇️ Subtitle yuklanmoqda...", "info")
    start = time.time()

    # 1) Avval info probe qilamiz
    try:
        probe_opts = {
            "quiet": True, "noprogress": True,
            "no_warnings": True,
            "skip_download": True,

            "js_runtimes": {"node": {}},
            "noplaylist": True, "socket_timeout": 15,
        }
        with YoutubeDL(probe_opts) as ydl:
            info = ydl.extract_info(url, download=False)
            available_subs = info.get("subtitles", {}) or {}
            auto_subs = info.get("automatic_captions", {}) or {}

    except Exception as e:
        add_log(job_id, f"⚠️ Subtitle info olinmadi: {str(e)[:140]}", "warning")
        return None

    selected_lang = None
    is_auto = False

    # manual subs
    for lang in ["en", "en-US", "en-GB", "ru", "uz", "tr"]:
        if lang in available_subs:
            selected_lang = lang
            break

    # auto subs
    if not selected_lang:
        for lang in ["en-orig","ru-orig","uz-orig","tr-orig","en","ru","uz","tr"]:
            if lang in auto_subs:
                selected_lang = lang
                is_auto = True
                break

    if not selected_lang:
        add_log(job_id, "⚠️ Subtitle topilmadi!", "warning")
        return None

    # 2) json3 yuklaymiz
    try:
        base = os.path.join(temp_dir, job_id)

        sub_opts = {
            "skip_download": True,
            "writesubtitles": (not is_auto),
            "writeautomaticsub": is_auto,
            "subtitleslangs": [selected_lang],
            "subtitlesformat": "json3",
            "outtmpl": base,
            "quiet": True, "noprogress": True,
            "no_warnings": True,

            "js_runtimes": {"node": {}},
            "noplaylist": True, "socket_timeout": 15,
        }

        with YoutubeDL(sub_opts) as ydl:
            ydl.download([url])

        json3_path = None
        for f in os.listdir(temp_dir):
            if f.startswith(job_id) and f.endswith(".json3"):
                json3_path = os.path.join(temp_dir, f)
                break

        if not json3_path or not os.path.exists(json3_path):
            add_log(job_id, "⚠️ Subtitle fayl (json3) topilmadi!", "warning")
            return None

        subs = parse_json3_subtitles(json3_path)
        for s in subs: s["source"]=selected_lang.split("-")[0]
        add_log(job_id, f"✅ Subtitle: <b>{len(subs)} gap</b> [{time.time()-start:.1f}s]", "success")
        return subs

    except Exception as e:
        add_log(job_id, f"⚠️ Subtitle xato: {str(e)[:180]}", "warning")
        return None


def parallel_download(url: str, job_id: str, download_dir: str, temp_dir: str, add_log) -> tuple[str, int, list[dict] | None]:
    """
    Video + subtitle parallel yuklash
    """
    from pathlib import Path
    from urllib.parse import parse_qs,urlparse
    import re
    u=urlparse(url)
    vid=(u.path.strip("/") if u.hostname=="youtu.be" else parse_qs(u.query).get("v",[""])[0])
    cache=Path(temp_dir)/'cache'
    if re.fullmatch(r"[a-zA-Z0-9_-]{11}",vid):
        media=cache/(vid+".mp4")
        meta=cache/(vid+".json")
        if media.is_file() and meta.is_file():
            info=json.loads(meta.read_text(encoding="utf8"))
            local=Path(temp_dir)/(job_id+".mp4")
            shutil.copyfile(media,local)
            add_log(job_id,f"Mahalliy nusxa · {info['duration']} s · {len(info['subs'])} ta subtitr","success")
            return str(local),info["duration"],info["subs"]
    add_log(job_id, "🔄 <b>Parallel yuklash...</b>", "highlight")
    start = time.time()

    with ThreadPoolExecutor(max_workers=2) as executor:
        f_vid = executor.submit(download_video_only, url, job_id, download_dir, add_log)
        f_sub = executor.submit(download_subtitles_only, url, job_id, temp_dir, add_log)

        subtitles = None
        try:
            subtitles = f_sub.result(timeout=90)
        except Exception:
            subtitles = None

        try:
            video_path, duration = f_vid.result(timeout=300)
        except Exception as e:
            raise Exception(f"Video yuklab bo'lmadi: {e}")

    add_log(job_id, f"🎉 Tayyorgarlik: <b>{time.time()-start:.1f}s</b>", "success")
    if subtitles and re.fullmatch(r"[a-zA-Z0-9_-]{11}",vid) and str(video_path).endswith(".mp4"):
        try:
            cache.mkdir(exist_ok=True)
            if sum(f.stat().st_size for f in cache.glob("*.mp4"))+os.path.getsize(video_path)<350*1024**2:
                shutil.copyfile(video_path,media)
                meta.write_text(json.dumps(dict(duration=duration,subs=subtitles)),encoding="utf8")
        except OSError:pass
    return video_path, duration, subtitles
