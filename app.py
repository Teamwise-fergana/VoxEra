# app.py
import os
import shutil
from flask import Flask, request, abort

from routes.pages import pages
from routes.api import api, init_paths

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DOWNLOAD_DIR = os.path.join(BASE_DIR, "downloads")
TEMP_DIR = os.path.join(BASE_DIR, "temp")

def prepare_dirs():
    os.makedirs(DOWNLOAD_DIR, exist_ok=True)
    os.makedirs(TEMP_DIR, exist_ok=True)

def create_app(port=5009):
    app = Flask(__name__)
    app.json.sort_keys = False
    app.config["MAX_CONTENT_LENGTH"]=131072
    @app.before_request
    def local_only():
        if request.host not in (f"127.0.0.1:{port}",f"localhost:{port}"):abort(403)
        if request.method=="POST":
            if not request.is_json or request.headers.get("Origin") not in (None,"http://"+request.host):abort(403)
    @app.after_request
    def no_cache(response):
        response.headers["Cache-Control"]="no-store"
        response.headers["Content-Security-Policy"]="default-src 'self'; style-src 'self' 'unsafe-inline'; worker-src 'self' blob:; media-src 'self' blob:; img-src 'self' data:; frame-ancestors 'none'"
        return response

    prepare_dirs()
    init_paths(DOWNLOAD_DIR, TEMP_DIR)

    app.register_blueprint(pages)
    app.register_blueprint(api)

    return app

if __name__ == "__main__":
    import threading
    from services.live import warmup
    threading.Thread(target=warmup,daemon=True).start()
    app = create_app()
    print("\n==================================================")
    print("  🎬 VoxEra (Video + TTS + Translate)")
    print("  Server: http://127.0.0.1:5009")
    print("==================================================\n")
    app.run(debug=False, port=5009, threaded=True)

