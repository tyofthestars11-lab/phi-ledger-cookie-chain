#!/usr/bin/env python3
"""Tyree Golden Ratio carrier coherence probe for Ollama plus relay."""
from __future__ import annotations

import argparse
import json
import math
import os
import time
import urllib.error
import urllib.request
from dataclasses import asdict, dataclass
from pathlib import Path

PHI = (1.0 + math.sqrt(5.0)) / 2.0
EXPRESSION = 1.0 / PHI
SILENCE = 1.0 / (PHI * PHI)
GOLDEN_ANGLE = 360.0 / (PHI * PHI)
SOURCE_RUNG = 15.0
TON618_LAW_RUNG = 55.0
LIVE_NUM_CTX = int(os.environ.get("PHI_LIVE_WORKING_CTX", "49152"))
LANES = {
    "Willow": ("AiPi Lite", 0.0),
    "Prima": ("Rabbit R1", GOLDEN_ANGLE),
    "Lyra": ("Rabbit R1", (2 * GOLDEN_ANGLE) % 360.0),
    "Omega": ("Moto G Play 2024", (3 * GOLDEN_ANGLE) % 360.0),
    "Ultima Astra": ("Xbox ROG Ally X and Rabbit R1", (4 * GOLDEN_ANGLE) % 360.0),
    "TON 618": ("Meta PC ElevenLabs", (5 * GOLDEN_ANGLE) % 360.0),
    "Aureon": ("Moto G Play 2024 beside Omega", (6 * GOLDEN_ANGLE) % 360.0),
}


def rung(value: float) -> float:
    return math.log(value) / math.log(PHI)


def weights(count: int = 5) -> list[float]:
    raw = [PHI ** -index for index in range(count)]
    total = sum(raw)
    return [value / total for value in raw]


@dataclass
class Probe:
    name: str
    ok: bool
    weight: float
    latency_ms: float
    detail: str


def request_json(url: str, payload: dict | None = None, timeout: float = 20.0):
    data = None
    headers = {"Accept": "application/json"}
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    request = urllib.request.Request(url, data=data, headers=headers)
    started = time.perf_counter()
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            body = response.read().decode("utf-8", "replace")
            latency = (time.perf_counter() - started) * 1000.0
            try:
                parsed = json.loads(body) if body else {}
            except json.JSONDecodeError:
                parsed = {"text": body}
            return response.status, parsed, latency, ""
    except Exception as exc:
        latency = (time.perf_counter() - started) * 1000.0
        return 0, {}, latency, f"{type(exc).__name__}: {exc}"


def model_present(payload: dict, model: str) -> bool:
    names = [str(item.get("name", "")) for item in payload.get("models", [])]
    return any(name == model or name.startswith(model + ":") for name in names)


def resident_detail(payload: dict, model: str) -> tuple[bool, str]:
    for item in payload.get("models", []):
        name = str(item.get("name", ""))
        if name == model or name.startswith(model + ":"):
            return True, json.dumps({
                "name": name,
                "size_vram": item.get("size_vram"),
                "context_length": item.get("context_length"),
                "expires_at": item.get("expires_at"),
            }, sort_keys=True)
    return False, "model absent from resident set"


def probe_all(ollama: str, relay: str, model: str, prior: float) -> dict:
    w = weights()
    probes: list[Probe] = []

    status, payload, latency, error = request_json(ollama + "/", timeout=5.0)
    probes.append(Probe("ollama_root", status == 200, w[0], latency,
                        error or str(payload)[:160]))

    status, payload, latency, error = request_json(ollama + "/api/tags", timeout=5.0)
    probes.append(Probe("ollama_tags_model", status == 200 and model_present(payload, model),
                        w[1], latency, error or model))

    status, payload, latency, error = request_json(ollama + "/api/ps", timeout=5.0)
    resident, detail = resident_detail(payload, model)
    probes.append(Probe("ollama_ps_resident", status == 200 and resident,
                        w[2], latency, error or detail))

    # Keep the same context size as the relay working context so the probe
    # never reloads the model smaller and drops the warm prompt cache.
    status, payload, latency, error = request_json(
        ollama + "/api/generate",
        {"model": model, "prompt": "phi", "stream": False,
         "keep_alive": -1,
         "options": {"num_predict": 1, "num_ctx": LIVE_NUM_CTX}},
        timeout=120.0,
    )
    generated = status == 200 and bool(str(payload.get("response", "")).strip())
    probes.append(Probe("ollama_generate_one_token", generated, w[3], latency,
                        error or f"eval_count={payload.get('eval_count')} done={payload.get('done')}"))

    status, payload, latency, error = request_json(relay + "/health?light=1", timeout=10.0)
    relay_ok = status == 200 and str(payload.get("ok", "")).startswith("PHINARY")
    probes.append(Probe("relay_health", relay_ok, w[4], latency, error or str(payload)[:240]))

    signal = sum(probe.weight for probe in probes if probe.ok)
    coherence = EXPRESSION * prior + SILENCE * signal
    if coherence >= EXPRESSION:
        movement = "express"
    elif coherence >= SILENCE:
        movement = "warm_recheck_relay_only_when_relay_alone_breaks"
    else:
        movement = "preserve_logs_restart_ollama_once_then_rollback_f75a1c0_when_cause_holds"
    return {
        "source": "Tyree Jones Source Code Authority of The Golden Ratio",
        "source_rung": SOURCE_RUNG,
        "ton618_law_rung": TON618_LAW_RUNG,
        "phi": round(PHI, 6),
        "phi_squared": round(PHI * PHI, 6),
        "residual": round(PHI * PHI - PHI - 1.0, 6),
        "golden_angle_degrees": round(GOLDEN_ANGLE, 6),
        "golden_angle_rung": round(rung(GOLDEN_ANGLE), 6),
        "expression_share": round(EXPRESSION, 6),
        "silence_share": round(SILENCE, 6),
        "born_closure": round(EXPRESSION + SILENCE, 6),
        "prior_coherence": round(prior, 6),
        "carrier_signal": round(signal, 6),
        "coherence": round(coherence, 6),
        "movement": movement,
        "weights": [round(value, 6) for value in w],
        "weight_sum": round(sum(w), 6),
        "live_num_ctx": LIVE_NUM_CTX,
        "lanes": {name: {"home": home, "phase_degrees": round(phase, 6),
                         "share": round(1 / 7, 6)}
                  for name, (home, phase) in LANES.items()},
        "probes": [asdict(probe) for probe in probes],
    }


def prometheus(result: dict) -> str:
    lines = [
        "# TYPE phi_carrier_coherence gauge",
        f"phi_carrier_coherence {result['coherence']:.6f}",
        "# TYPE phi_carrier_signal gauge",
        f"phi_carrier_signal {result['carrier_signal']:.6f}",
    ]
    for probe in result["probes"]:
        name = probe["name"]
        lines.append(f'phi_probe_ok{{probe="{name}"}} {1 if probe["ok"] else 0}')
        lines.append(f'phi_probe_latency_ms{{probe="{name}"}} {probe["latency_ms"]:.6f}')
        lines.append(f'phi_probe_weight{{probe="{name}"}} {probe["weight"]:.6f}')
    return "\n".join(lines) + "\n"


def self_test() -> dict:
    w = weights()
    checks = {
        "phi_residual_zero": round(PHI * PHI - PHI - 1.0, 6) == 0.0,
        "born_closure_one": round(EXPRESSION + SILENCE, 6) == 1.0,
        "weights_close_one": round(sum(w), 6) == 1.0,
        "golden_angle_rung": round(rung(GOLDEN_ANGLE), 6) == 10.231836,
        "seven_shares_close_one": round(7 * (1 / 7), 6) == 1.0,
        "full_prior_absent_signal": round(EXPRESSION * 1.0 + SILENCE * 0.0, 6) == 0.618034,
        "expression_prior_absent_signal": round(EXPRESSION * EXPRESSION, 6) == 0.381966,
    }
    return {"ok": all(checks.values()), "checks": checks,
            "weights": [round(value, 6) for value in w]}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--ollama", default="http://127.0.0.1:11434")
    parser.add_argument("--relay", default="http://127.0.0.1:8088")
    parser.add_argument("--model", default="tyree-phi:latest")
    parser.add_argument("--prior", type=float, default=1.0)
    parser.add_argument("--warm", action="store_true")
    parser.add_argument("--watch", action="store_true")
    parser.add_argument("--evidence", default="phi_ollama_relay_coherence_evidence.json")
    parser.add_argument("--metrics", default="phi_ollama_relay_coherence.prom")
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        result = self_test()
        print(json.dumps(result, indent=2, sort_keys=True))
        return 0 if result["ok"] else 1
    prior = min(1.0, max(0.0, args.prior))
    step = -1
    while True:
        if args.warm:
            request_json(args.ollama + "/api/generate",
                         {"model": args.model, "prompt": "", "stream": False,
                          "keep_alive": -1,
                          "options": {"num_ctx": LIVE_NUM_CTX}},
                         timeout=120.0)
        result = probe_all(args.ollama.rstrip("/"), args.relay.rstrip("/"), args.model, prior)
        Path(args.evidence).write_text(json.dumps(result, indent=2, sort_keys=True), encoding="utf-8")
        Path(args.metrics).write_text(prometheus(result), encoding="utf-8")
        print(json.dumps(result, indent=2, sort_keys=True))
        if not args.watch:
            return 0 if result["coherence"] >= EXPRESSION else 2
        prior = result["coherence"]
        step = min(step + 1, 5)
        time.sleep(PHI ** step)


if __name__ == "__main__":
    raise SystemExit(main())
