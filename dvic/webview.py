"""
DVIC live page at http://localhost:8765  (Squirrel Hunter XP · Claude AI)
Only listens on this computer (127.0.0.1).

  /              the live page (dvic/web/live.html): live view, controller test view, setup,
                 settings, voice, tests, about
  /state         everything the page shows (JSON, about 30 times a second)
  /tests/...     the two check-up tests (same files as the stand-alone web tests)
  /api/...       page buttons -> the program (panic, names, mapping, settings, voice, save test)
"""
import base64
import json
import os
import re
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PORT = 8765
WEB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "web")
_lock = threading.Lock()
_state = {}
_actions = []          # requests from the page, picked up by the app's loop
last_poll = 0.0        # last time a page asked for /state (fix 13: reuse the open tab)
results_dir = None     # set by the app: where saved test results go

TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript", ".css": "text/css",
         ".png": "image/png", ".json": "application/json", ".wav": "audio/wav"}


def _safe(name):
    return re.sub(r"[^A-Za-z0-9 ._-]", "", name)[:120] or "file"


class _H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code, body, ctype):
        b = body if isinstance(body, bytes) else body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def _file(self, path):
        full = os.path.normpath(os.path.join(WEB, path))
        if not full.startswith(WEB) or not os.path.isfile(full):
            return self._send(404, "not found", "text/plain")
        with open(full, "rb") as f:
            self._send(200, f.read(), TYPES.get(os.path.splitext(full)[1], "application/octet-stream"))

    def do_GET(self):
        global last_poll
        p = self.path.split("?")[0]
        if p.startswith("/state"):
            last_poll = time.monotonic()
            with _lock:
                body = json.dumps(_state)
            self._send(200, body, "application/json")
        elif p.startswith("/tests/"):
            self._file(p[len("/tests/"):])
        elif p.startswith("/api/results"):
            out = []
            if results_dir and os.path.isdir(results_dir):
                out = sorted(os.listdir(results_dir), reverse=True)[:60]
            self._send(200, json.dumps(out), "application/json")
        elif p in ("/", "/index.html", "/live"):
            self._file("live.html")
        else:
            self._send(404, "not found", "text/plain")

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(n) if n else b"{}"
        try:
            data = json.loads(raw or b"{}")
        except Exception:
            data = {}
        p = self.path.split("?")[0]
        if p.startswith("/panic"):
            with _lock:
                _actions.append(("panic", {}))
            return self._send(200, "{}", "application/json")
        if p.startswith("/api/save-test"):
            return self._send(200, json.dumps(save_test(data)), "application/json")
        if p.startswith("/api/"):
            with _lock:
                _actions.append((p[5:], data))
            return self._send(200, '{"ok":true}', "application/json")
        self._send(404, "{}", "application/json")


def save_test(data):
    """A test page finished inside DVIC: keep its log, raw data and chart in 'Test results' (history #21)."""
    if not results_dir:
        return {"ok": False}
    try:
        os.makedirs(results_dir, exist_ok=True)
        base = _safe(f"DVIC {data.get('test', 'test')} {data.get('stamp', time.strftime('%Y-%m-%d %H%M'))}")
        with open(os.path.join(results_dir, base + " - log + AI prompt.txt"), "w", encoding="utf-8") as f:
            f.write(data.get("log", ""))
        if data.get("csv"):
            with open(os.path.join(results_dir, base + " - raw data.csv"), "w", encoding="utf-8") as f:
                f.write(data["csv"])
        png = data.get("png", "")
        if png.startswith("data:image/png;base64,"):
            with open(os.path.join(results_dir, base + " - results.png"), "wb") as f:
                f.write(base64.b64decode(png.split(",", 1)[1]))
        return {"ok": True, "name": base}
    except Exception as ex:
        print("could not save test results:", ex, flush=True)
        return {"ok": False}


def publish(state):
    with _lock:
        _state.clear()
        _state.update(state)


def take_actions():
    with _lock:
        a = list(_actions)
        _actions.clear()
    return a


def start():
    try:
        srv = ThreadingHTTPServer(("127.0.0.1", PORT), _H)
    except OSError as ex:
        print("Live browser view could not start:", ex, flush=True)
        return None
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    print(f"Live browser view: http://localhost:{PORT}", flush=True)
    return srv
