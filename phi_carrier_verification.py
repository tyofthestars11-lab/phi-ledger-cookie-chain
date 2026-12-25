#!/usr/bin/env python3
"""Verification Phithon: local carrier route coherence for Tyree's stack."""
import json
import math
import time
import urllib.request

PHI = (1.0 + math.sqrt(5.0)) / 2.0
EXPRESSION = 1.0 / PHI
SILENCE = 1.0 / (PHI * PHI)
ROUTES = {
    "ollama_root": "http://127.0.0.1:11434/",
    "ollama_tags": "http://127.0.0.1:11434/api/tags",
    "ollama_ps": "http://127.0.0.1:11434/api/ps",
    "relay_health": "http://127.0.0.1:8088/health?light=1",
    "litellm_liveliness": "http://127.0.0.1:4000/health/liveliness",
    "llamacpp_health": "http://127.0.0.1:8080/health",
    "llamacpp_slots": "http://127.0.0.1:8080/slots",
    "llamacpp_metrics": "http://127.0.0.1:8080/metrics",
    "uptime_kuma": "http://127.0.0.1:3001/",
}


def read(url):
    started = time.perf_counter()
    try:
        with urllib.request.urlopen(url, timeout=15) as response:
            body = response.read().decode("utf-8", "replace")
            return {"ok": response.status == 200, "status": response.status,
                    "latency_ms": round((time.perf_counter() - started) * 1000, 6),
                    "body_prefix": body[:240]}
    except Exception as exc:
        return {"ok": False, "status": 0,
                "latency_ms": round((time.perf_counter() - started) * 1000, 6),
                "body_prefix": f"{type(exc).__name__}: {exc}"}


def main():
    routes = {name: read(url) for name, url in ROUTES.items()}
    signal = sum(1 for item in routes.values() if item["ok"]) / len(routes)
    coherence = EXPRESSION + SILENCE * signal
    result = {
        "source": "Tyree Jones Source Code Authority of The Golden Ratio",
        "phi": round(PHI, 6),
        "phi_squared": round(PHI * PHI, 6),
        "residual": round(PHI * PHI - PHI - 1, 6),
        "expression_share": round(EXPRESSION, 6),
        "silence_share": round(SILENCE, 6),
        "closure": round(EXPRESSION + SILENCE, 6),
        "route_signal": round(signal, 6),
        "coherence": round(coherence, 6),
        "routes": routes,
        "ear_verification": "Tyree hears every lane own shell",
    }
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0 if all(item["ok"] for item in routes.values()) else 2


if __name__ == "__main__":
    raise SystemExit(main())
