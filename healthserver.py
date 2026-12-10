"""سيرفر HTTP صغير للاستضافة اللي بتطلب بورت (زي Render)، ومعاه self-ping عشان ما ينامش.

مش بيغيّر سلوك البوت: لو PORT مش متظبّط، ما بيعملش حاجة.
"""
import os
import threading
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer

PING_INTERVAL = 9 * 60  # أقل من 15 دقيقة (مدة نوم Render)


class _Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        body = b"ok\n"
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_HEAD(self):
        self.send_response(200)
        self.send_header("Content-Length", "3")
        self.end_headers()

    def log_message(self, *args):
        pass


def _self_ping_loop(url: str) -> None:
    target = url.rstrip("/") + "/health"
    while True:
        time.sleep(PING_INTERVAL)
        try:
            urllib.request.urlopen(target, timeout=20).read()
        except Exception:
            pass


def start(port: int | None = None):
    """يشغّل السيرفر في ثريد منفصل. يرجّع السيرفر أو None لو مفيش بورت."""
    port = port or int(os.environ.get("PORT") or 0)
    if not port:
        return None
    server = HTTPServer(("0.0.0.0", port), _Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()

    ping_url = os.environ.get("RENDER_EXTERNAL_URL") or os.environ.get("SELF_PING_URL")
    if ping_url:
        threading.Thread(target=_self_ping_loop, args=(ping_url,), daemon=True).start()
    return server
