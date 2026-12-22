#!/usr/bin/env python3
"""Ultima Astra v12.0 clock service: Fibonacci Lucas nucleus clock on 8092."""

from __future__ import annotations

import json
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import nucleus_clock

VERSION = "Ultima Astra v12.0 clock service"
PORT = int(os.environ.get("PHI_CLOCK_PORT", "8092"))


def health():
    frame = nucleus_clock.clock_frame()
    result = nucleus_clock.checks()
    return {
        "ok": all(result.values()) and bool(frame["all_pass"]),
        "service": VERSION,
        "law": "phi^2 = phi + 1",
        "checks_passed": sum(1 for value in result.values() if value),
        "checks_total": len(result),
        "checks": result,
        "clock": frame,
    }


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        return

    def _send(self, code, payload):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = self.path.split("?")[0]
        if path in ("/health", "/"):
            self._send(200, health())
        elif path == "/clock":
            self._send(200, nucleus_clock.clock_frame())
        else:
            self._send(404, {"ok": False, "reason": "not found"})


def main():
    print("[%s] listening on 0.0.0.0:%d" % (VERSION, PORT), flush=True)
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()


if __name__ == "__main__":
    main()
