"""Install VoxEra's pinned research models outside git. No service key needed."""
import hashlib
import json
import os
from pathlib import Path
import tempfile
import requests

base=Path(__file__).resolve().parent

def check(path,record):
    if not path.is_file() or path.stat().st_size!=record['size']:return False
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()==record['sha256']

def install(quick=False):
    manifest=json.loads((base/'models.json').read_text(encoding='utf8'))
    for name,record in manifest.items():
        dest=(base/name).resolve()
        if base not in dest.parents or not record['url'].startswith("https://"):
            raise ValueError("Bad model entry")
        if quick and dest.is_file() and dest.stat().st_size==record['size']:continue
        if check(dest,record):continue
        dest.parent.mkdir(exist_ok=True,parents=True)
        print("Yuklanmoqda",name,flush=True)
        with tempfile.TemporaryDirectory(dir=dest.parent) as work:
            part=Path(work)/'model.part'
            for attempt in range(3):
                try:
                    with requests.get(record['url'],stream=True,timeout=(10,70)) as r:
                        r.raise_for_status()
                        with part.open('wb') as f:
                            for block in r.iter_content(512*1024):f.write(block)
                    if not check(part,record):raise ValueError('Checksum mismatch')
                    os.replace(part,dest)
                    break
                except (requests.RequestException,ValueError):
                    if attempt==2:raise RuntimeError('Yuklash yoki tekshirishda xato: '+name) from None
    print("VoxEra modellari tayyor.")

if __name__=='__main__':
    import sys
    install('--quick' in sys.argv)
