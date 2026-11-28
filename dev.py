#!/usr/bin/env python3
"""Live preview: rebuilds on save and reloads the browser.

    python3 dev.py        -> http://localhost:8000

Includes drafts/*.html (marked [DRAFT]). Never published: build.py alone ignores drafts/.
"""
import functools
import http.server
import importlib
import threading
import time
import traceback
from pathlib import Path

import build
import config

ROOT = Path(__file__).parent
WATCH = ["posts", "drafts", "pages", "static", "config.py", "build.py"]
PORT = 8000


def snapshot():
    files = []
    for w in WATCH:
        p = ROOT / w
        files += [p] if p.is_file() else [f for f in p.rglob("*") if f.is_file()]
    return {str(f): f.stat().st_mtime for f in files}


def rebuild():
    try:
        importlib.reload(config)
        importlib.reload(build)
        build.DEV = True
        build.build()
    except Exception:
        traceback.print_exc()


def watch():
    last = snapshot()
    while True:
        time.sleep(0.4)
        now = snapshot()
        if now != last:
            last = now
            rebuild()


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()


if __name__ == "__main__":
    rebuild()
    threading.Thread(target=watch, daemon=True).start()
    handler = functools.partial(Quiet, directory=str(ROOT / "site"))
    print(f"Preview at http://localhost:{PORT}  (Ctrl+C to stop)")
    http.server.ThreadingHTTPServer(("", PORT), handler).serve_forever()
