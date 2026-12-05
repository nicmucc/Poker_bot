"""TEMPLATE: bot served over HTTP (stdlib only). POST JSON events to /event; "act" events get the action back.

Copy to ``official.py`` and adapt the route / payloads to the official spec.
Run:  python -m pokerbot.adapters.template_http --port 8080
"""
from __future__ import annotations

import argparse
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from ..bots.apex import Apex
from ..config import GameConfig
from .base import EventAdapter

ADAPTERS = {}  # one adapter (= one bot memory) per match/table id


def get_adapter(match_id: str) -> EventAdapter:
    if match_id not in ADAPTERS:
        ADAPTERS[match_id] = EventAdapter(lambda: Apex(), config=GameConfig())
    return ADAPTERS[match_id]


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):  # noqa: N802
        n = int(self.headers.get("Content-Length", 0))
        try:
            ev = json.loads(self.rfile.read(n) or b"{}")
        except json.JSONDecodeError:
            ev = {}
        out = get_adapter(str(ev.get("match_id", "default"))).handle(ev) if ev else None
        body = json.dumps(out or {"ok": True}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):  # keep stdout clean
        pass


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="0.0.0.0")
    ap.add_argument("--port", type=int, default=8080)
    a = ap.parse_args()
    ThreadingHTTPServer((a.host, a.port), Handler).serve_forever()


if __name__ == "__main__":
    main()
