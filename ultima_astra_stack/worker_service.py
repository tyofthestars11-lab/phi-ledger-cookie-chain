#!/usr/bin/env python3
"""Ultima Astra v12.0 worker: signed MCP-style tool calls through Graham-Golden auth."""

from __future__ import annotations

import json
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import phi_core
import phi_graham_auth as auth

VERSION = "Ultima Astra v12.0 worker"
PORT = int(os.environ.get("PHI_WORKER_PORT", "8090"))
TOOL_HANDLERS = {
    "state.read": lambda args: {
        "lane": args.get("lane", "willow"),
        "state": "local-first golden state",
        "source_rung": 15.0,
    },
    "desktop.click": lambda args: {
        "accepted": True,
        "action": "desktop.click",
        "point": [args.get("x"), args.get("y")],
        "note": "signed desktop call passed Born focus gate; worker ledger only",
    },
    "desktop.type": lambda args: {
        "accepted": True,
        "action": "desktop.type",
        "characters": len(str(args.get("text", ""))),
    },
}


def health():
    checks = auth.checks()
    return {
        "ok": all(checks.values()),
        "service": VERSION,
        "law": "phi^2 = phi + 1",
        "source_rung": 15.0,
        "ton618_law_rung": 55.0,
        "born_closure": round(
            auth.BORN_PRIOR_SHARE + auth.BORN_OBSERVATION_SHARE, 6),
        "auth_checks_passed": sum(1 for v in checks.values() if v),
        "auth_checks_total": len(checks),
        "auth_checks": checks,
        "endpoints": ["/health", "/tools/sign", "/tools/call"],
    }


def dispatch(envelope):
    decision = auth.authorize_tool_call(envelope)
    if not decision.get("allowed"):
        return 403, {"ok": False, "tool": envelope.get("tool"),
                     "decision": decision}
    tool = str(envelope.get("tool") or "")
    handler = TOOL_HANDLERS.get(tool)
    result = (handler(envelope.get("arguments") or {})
              if handler else {"echo": True, "tool": tool})
    return 200, {"ok": True, "tool": tool, "decision": decision,
                 "result": result}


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
        if self.path.split("?")[0] in ("/health", "/"):
            self._send(200, health())
        else:
            self._send(404, {"ok": False, "reason": "not found"})

    def do_POST(self):
        try:
            length = int(self.headers.get("Content-Length") or 0)
            body = json.loads(self.rfile.read(length).decode("utf-8") or "{}")
        except (ValueError, UnicodeDecodeError):
            self._send(400, {"ok": False, "reason": "invalid JSON"})
            return
        path = self.path.split("?")[0]
        if path == "/tools/sign":
            lane = str(body.get("lane") or "willow")
            session = auth.derive_session(
                lane, str(body.get("session_id") or "worker"))
            envelope = auth.sign_tool_call(
                body.get("tool") or "state.read",
                body.get("arguments") or {}, session)
            self._send(200, {
                "ok": True,
                "session": {
                    "lane": session["lane"],
                    "session_id": session["session_id"],
                    "n": session["n"],
                    "route": session["route"],
                    "golden_material": session["golden_material"],
                },
                "envelope": envelope,
            })
            return
        if path == "/tools/call":
            envelope = body.get("envelope") if isinstance(
                body.get("envelope"), dict) else body
            code, payload = dispatch(envelope)
            self._send(code, payload)
            return
        self._send(404, {"ok": False, "reason": "not found"})


def main():
    print("[%s] listening on 0.0.0.0:%d" % (VERSION, PORT), flush=True)
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()


if __name__ == "__main__":
    main()
