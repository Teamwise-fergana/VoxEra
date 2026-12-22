# services/job_store.py
from dataclasses import dataclass, field
from typing import Dict, List, Any
import threading

@dataclass
class Job:
    status: str = "Boshlanmoqda..."
    progress: int = 0
    chunks: List[str] = field(default_factory=list)
    playlist: str = ""
    ready: float = 0
    latency: float = 0
    result: str = ""
    speakers: int = 0
    done: bool = False
    subs_used: int = 0
    subs_total: int = 0

_jobs: Dict[str, Job] = {}
_logs: Dict[str, List[dict]] = {}
_lock = threading.Lock()

def init_job(job_id: str):
    with _lock:
        _jobs[job_id] = Job()
        _logs[job_id] = []

def get_job(job_id: str) -> Job | None:
    with _lock:
        return _jobs.get(job_id)

def set_job_field(job_id: str, **kwargs):
    with _lock:
        job = _jobs.get(job_id)
        if not job:
            return
        for k, v in kwargs.items():
            setattr(job, k, v)

def append_chunk(job_id: str, url: str):
    with _lock:
        job = _jobs.get(job_id)
        if job:
            job.chunks.append(url)

def add_log(job_id: str, text: str, log_type: str = "info"):
    with _lock:
        if job_id not in _logs:
            _logs[job_id] = []
        _logs[job_id].append({"text": text, "type": log_type})

def get_logs(job_id: str, from_idx: int = 0):
    with _lock:
        all_logs = _logs.get(job_id, [])
        return all_logs[from_idx:], len(all_logs)

def job_to_dict(job_id: str) -> dict:
    with _lock:
        job = _jobs.get(job_id)
        if not job:
            return {}
        return {
            "status": job.status,
            "progress": job.progress,
            "playlist":job.playlist,"ready":job.ready,"latency":job.latency,
            "speakers":job.speakers,"result":job.result,
            "done": job.done,
            "subs_used": job.subs_used,
            "subs_total": job.subs_total,
        }
