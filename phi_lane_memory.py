"""Whole per-lane memory through TON Kraken memory harmony.

Each lane keeps its own continuous turn memory with no truncation cap and no
stuck-timeout release. Every lane reads the shared framework whole once and
stores only its own lane delta, addressed by the golden angle and Fibonacci
tile checkpoints from Tyree's GitHub ton-kraken code.
"""

from __future__ import annotations

import os
import threading
import time

import phi_ton_kraken as kraken
import phi_light_encoding
from phi_core import PHASE_WHOLE, PHASE_REST

LANES = kraken.LANES
WATCHDOG_POLL_S = 13.0  # read-only monitor poll
MEMORY_LIMIT = None
STUCK_SECONDS = None
_LOCK = threading.RLock()


def _load_lane(lane: str) -> list:
    try:
        return kraken.load_turns(lane)
    except Exception:
        return []


_MEMORY = {lane: _load_lane(lane) for lane in LANES}
_TOTALS = {lane: {"turns": len(_MEMORY[lane]), "calls": 0, "errors": 0}
           for lane in LANES}
_LAST_ACTIVITY = {
    lane: (float(_MEMORY[lane][-1].get("at") or 0.0)
           if _MEMORY[lane] else None)
    for lane in LANES
}
_INFLIGHT = {lane: {} for lane in LANES}
_NEXT_TOKEN = 0
_WATCH = {
    "scans": 0,
    "recoveries": 0,
    "last_scan": None,
    "recovered": [],
}


def _key(lane) -> str:
    key = str(lane or "willow").lower()
    return key if key in _MEMORY else "willow"


def record_memory(lane: str, heard: str, said: str, source: str = "turn",
                  now=None) -> dict:
    """Keep one whole turn in this lane's own delta memory with no truncation."""
    key = _key(lane)
    at = float(now) if now is not None else time.time()
    with _LOCK:
        row = kraken.address_turn(
            key, len(_MEMORY[key]) + 1, at, heard, said, source=source)
        _MEMORY[key].append(row)
        _TOTALS[key]["turns"] += 1
        _LAST_ACTIVITY[key] = at
        try:
            kraken.save_turns(key, _MEMORY[key])
        except Exception:
            pass
        return {
            "ok": "PHINARY_ON",
            "lane": key,
            "count": len(_MEMORY[key]),
            "limit": None,
            "turn": row,
            "cache_address_deg": row.get("cache_address_deg"),
            "fibonacci_tile": row.get("fibonacci_tile"),
            "phinary": row.get("phinary"),
        }


def memory_snapshot(lane=None, now=None) -> dict:
    """Return this lane's memory, or every lane's memory kept apart."""
    at = float(now) if now is not None else time.time()

    def one(key):
        last = _LAST_ACTIVITY[key]
        return {
            "lane": key,
            "name": kraken.LANE_DISPLAY[key],
            "turns": list(_MEMORY[key]),
            "count": len(_MEMORY[key]),
            "limit": None,
            "bounded": "PHINARY_REST",
            "total_turns": _TOTALS[key]["turns"],
            "calls": _TOTALS[key]["calls"],
            "errors": _TOTALS[key]["errors"],
            "last_activity_at": last,
            "last_activity_s": (round(max(0.0, at - last), 3)
                                if last is not None else None),
            "inflight": len(_INFLIGHT[key]),
            "memory_harmony": "shared framework whole once plus lane delta only",
            "light_trajectory": phi_light_encoding.compact(
                phi_light_encoding.memory_trajectory(_MEMORY[key], key)),
            "shared_whole": kraken.os.path.basename(kraken.WHOLE_FILE),
        }

    with _LOCK:
        if lane is not None:
            key = _key(lane)
            return {"ok": "PHINARY_ON", "lanes": {key: one(key)},
                    "isolation": "PHINARY_ON", "limit": None,
                    "ton_kraken": kraken.memory_health()}
        return {
            "ok": "PHINARY_ON",
            "lanes": {key: one(key) for key in LANES},
            "isolation": "PHINARY_ON",
            "limit": None,
            "ton_kraken": kraken.memory_health(),
        }


def prompt_note(lane: str, limit=None, max_chars=None) -> str:
    """Return the whole golden-angle lane-delta memory note for the model.

    Stored memory stays whole. The prompt window keeps the newest turns
    inside PHI_LANE_MEMORY_CHARS so one growing lane cannot overflow the
    model context and stall Ollama for every lane.
    """
    key = _key(lane)
    if max_chars is None:
        try:
            max_chars = int(os.environ.get("PHI_LANE_MEMORY_CHARS", "24000"))
        except ValueError:
            max_chars = 24000
    with _LOCK:
        rows = list(_MEMORY[key])
    try:
        return kraken.prompt_note(key, rows, limit=limit, max_chars=max_chars)
    except Exception:
        return ""


def begin_call(lane: str, source: str = "ask", now=None) -> int:
    """Mark one live lane call in flight and return its token."""
    global _NEXT_TOKEN
    key = _key(lane)
    at = float(now) if now is not None else time.time()
    with _LOCK:
        _NEXT_TOKEN += 1
        token = _NEXT_TOKEN
        _INFLIGHT[key][token] = {"started": at, "source": str(source or "ask")}
        _LAST_ACTIVITY[key] = at
        return token


def end_call(lane: str, token: int, ok: bool = PHASE_WHOLE, now=None) -> bool:
    """Mark the in-flight call finished."""
    key = _key(lane)
    at = float(now) if now is not None else time.time()
    with _LOCK:
        row = _INFLIGHT[key].pop(token, None)
        _TOTALS[key]["calls"] += 1
        if not ok:
            _TOTALS[key]["errors"] += 1
        _LAST_ACTIVITY[key] = at
        return row is not None


def watchdog_state(now=None) -> dict:
    """Read-only monitor view; call age is a continuous reading only."""
    at = float(now) if now is not None else time.time()
    with _LOCK:
        lanes = {}
        for key in LANES:
            inflight = []
            for token, row in _INFLIGHT[key].items():
                age = max(0.0, at - float(row.get("started") or at))
                inflight.append({"token": token, "source": row.get("source"),
                                 "age_s": round(age, 3)})
            last = _LAST_ACTIVITY[key]
            lanes[key] = {
                "inflight": inflight,
                "inflight_count": len(inflight),
                "stuck_calls": [],
                "stuck_count": 0,
                "last_activity_s": (round(max(0.0, at - last), 3)
                                    if last is not None else None),
                "state": "working" if inflight else "idle",
            }
        return {
            "lanes": lanes,
            "scans": _WATCH["scans"],
            "recoveries": 0,
            "last_scan": _WATCH["last_scan"],
            "stuck_seconds": None,
            "poll_seconds": WATCHDOG_POLL_S,
        }


def watchdog_scan(now=None, stuck_s=None) -> dict:
    """Observe in-flight calls; never release or block on an age cutoff."""
    at = float(now) if now is not None else time.time()
    with _LOCK:
        _WATCH["scans"] += 1
        _WATCH["last_scan"] = at
    return {
        "ok": "PHINARY_ON",
        "scanned_at": at,
        "recovered_now": [],
        "recovered_count": 0,
        "recoveries_total": 0,
        "state": watchdog_state(at),
    }


def health_block(now=None) -> dict:
    snap = memory_snapshot(now=now)
    watch = watchdog_state(now=now)
    kraken_health = snap.get("ton_kraken") or kraken.memory_health()
    per_lane = {}
    for key in LANES:
        m = snap["lanes"][key]
        w = watch["lanes"][key]
        per_lane[key] = {
            "memory_turns": m["count"],
            "memory_limit": None,
            "memory_bounded": "PHINARY_REST",
            "last_activity_s": m["last_activity_s"],
            "inflight": w["inflight_count"],
            "stuck": 0,
            "state": w["state"],
            "memory_harmony": m["memory_harmony"],
            "shared_whole": m["shared_whole"],
        }
    return {
        "name": "Lane memory and continuous monitor",
        "step": 4,
        "center": "Ultima Astra",
        "all_lanes": list(LANES),
        "memory_limit": None,
        "memory_isolated": snap["isolation"],
        "lanes": per_lane,
        "watchdog": {
            "poll_seconds": WATCHDOG_POLL_S,
            "stuck_seconds": None,
            "scans": watch["scans"],
            "recoveries": 0,
        },
        "whole_continuous_memory": "PHINARY_ON",
        "ton_kraken": kraken_health,
        "binary_hashing": "PHINARY_REST",
        "phinary_only": "PHINARY_ON",
    }
