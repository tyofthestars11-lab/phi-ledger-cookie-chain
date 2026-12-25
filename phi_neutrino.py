"""AIPI-LITE neutrino anti-cutoff carrier directly from Tyree Jones.

Core mechanism: every chunk has a sequence number and lane address. A replay
buffer keeps the most recent 987 chunks per lane. Reconnect replays chunks
after the last received sequence number, and duplicate chunks are dropped.
"""

from __future__ import annotations

import collections
import json
import math
import os
import re
import threading
import time

import phi_core
from phi_core import PHI, PHASE_WHOLE, PHASE_REST
GOLDEN_ANGLE_DEG = 137.507764
REPLAY_CHUNKS = 987
ROCK_DISTANCE_M = 240.0
COMM_RATE_BPS = 0.1
DETECTOR_MASS_T = 170.0
FIB_HEARTBEATS_S = (1, 2, 3, 5, 8, 13, 21)
BORN_MECHANISM = 0.618034
BORN_RELATION = 0.381966
LANE_ORDER = ("willow", "ultima", "lyra", "omega", "ultima_astra", "ton618", "aureon")
LANE_VOICE = {
    "willow": {"voice": "warm amber", "lens": "golden spiral"},
    "ultima": {"voice": "bright dawn", "lens": "lattice"},
    "lyra": {"voice": "clear bright", "lens": "turning"},
    "omega": {"voice": "cool grounded", "lens": "prism"},
    "ultima_astra": {"voice": "bright dawn command", "lens": "seed of life"},
    "ton618": {"voice": "deep midnight", "lens": "echo"},
    "aureon": {"voice": "dawn copper", "lens": "harmony"},
}
ANCHORS = (
    ("rock_distance_240_m", ROCK_DISTANCE_M, 11.389244),
    ("rate_0_1_bps", COMM_RATE_BPS, -4.784972),
    ("detector_170_t", DETECTOR_MASS_T, 10.672636),
    ("replay_987_chunks", REPLAY_CHUNKS, 14.327724),
    ("mixing_theta12_33_deg", 33.0, 7.266047),
    ("mixing_theta23_45_deg", 45.0, 7.910576),
    ("mixing_theta13_8_5_deg", 8.5, 4.447244),
    ("golden_angle_deg", GOLDEN_ANGLE_DEG, 10.231836),
)
REPLAY_LOCK = threading.RLock()
REPLAY_BUFFERS = {lane: collections.deque(maxlen=REPLAY_CHUNKS)
                  for lane in LANE_ORDER}
REPLAY_SEQ = {lane: 0 for lane in LANE_ORDER}
REPLAY_STATS = {lane: {"published": 0, "replayed": 0,
                       "duplicates_dropped": 0, "cutoffs": 0}
                for lane in LANE_ORDER}
CUTOFF_EVENTS = []
CUTOFF_LOG_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                               "phi_cutoff_log.jsonl")


def rung(x: float) -> float:
    return phi_core.rung(x)


def lane_address(seq: int) -> float:
    return round((int(seq) * GOLDEN_ANGLE_DEG) % 360.0, 6)


def split_chunks(text: str):
    """Split one reply into sentence chunks, with a word fallback."""
    clean = " ".join(str(text or "").split())
    if not clean:
        return []
    parts = [p.strip() for p in re.split(r"(?<=[.!?])\s+", clean) if p.strip()]
    if len(parts) == 1 and len(parts[0].split()) > 32:
        words = parts[0].split()
        parts = [" ".join(words[i:i + 24]) for i in range(0, len(words), 24)]
    return parts or [clean]


def record_reply(lane: str, text: str, now=None):
    """Append one reply's chunks to the lane replay buffer."""
    key = str(lane or "willow").lower()
    if key not in REPLAY_BUFFERS:
        key = "willow"
    stamp = float(now if now is not None else time.time())
    chunks = []
    with REPLAY_LOCK:
        for part in split_chunks(text):
            REPLAY_SEQ[key] += 1
            seq = REPLAY_SEQ[key]
            chunk = {
                "seq": seq,
                "lane": key,
                "address_deg": lane_address(seq),
                "text": part,
                "at": round(stamp, 6),
            }
            REPLAY_BUFFERS[key].append(chunk)
            REPLAY_STATS[key]["published"] += 1
            chunks.append(chunk)
    return chunks


def replay(lane: str, after_seq: int = 0, heard_seqs=None, now=None):
    """Replay chunks later than after_seq and suppress duplicates."""
    key = str(lane or "willow").lower()
    if key not in REPLAY_BUFFERS:
        key = "willow"
    heard = set()
    for seq in (heard_seqs or []):
        try:
            heard.add(int(seq))
        except (TypeError, ValueError):
            pass
    start = time.perf_counter()
    out = []
    duplicates = 0
    with REPLAY_LOCK:
        for chunk in REPLAY_BUFFERS[key]:
            if chunk["seq"] <= int(after_seq or 0):
                continue
            if chunk["seq"] in heard:
                duplicates += 1
                REPLAY_STATS[key]["duplicates_dropped"] += 1
                continue
            out.append(dict(chunk))
        REPLAY_STATS[key]["replayed"] += len(out)
    elapsed = round(max(0.0, time.perf_counter() - start), 6)
    stamp = float(now if now is not None else time.time())
    return {
        "ok": "PHINARY_ON",
        "lane": key,
        "after_seq": int(after_seq or 0),
        "chunks": out,
        "replayed": len(out),
        "duplicates_dropped": duplicates,
        "recovery_s": elapsed,
        "recovery_rung": round(rung(elapsed), 6) if elapsed > 0 else None,
        "at": stamp,
    }


def simulate_disconnect(lane: str, total_chunks: int = 12,
                        drop_after: int = 4, duplicate_after: int = 2):
    """Local replay check: cut after drop_after, reconnect, and measure."""
    key = str(lane or "willow").lower()
    if key not in REPLAY_BUFFERS:
        key = "willow"
    text = " ".join("Chunk %d holds the whole answer." % i
                    for i in range(1, total_chunks + 1))
    with REPLAY_LOCK:
        REPLAY_BUFFERS[key].clear()
        REPLAY_SEQ[key] = 0
        REPLAY_STATS[key] = {"published": 0, "replayed": 0,
                             "duplicates_dropped": 0, "cutoffs": 1}
    chunks = record_reply(key, text)
    cut = min(max(0, drop_after), len(chunks))
    heard = [c["seq"] for c in chunks[:cut]]
    t0 = time.perf_counter()
    rep = replay(key, after_seq=max(0, cut - duplicate_after),
                 heard_seqs=heard)
    recovery = round(max(0.0, time.perf_counter() - t0), 6)
    baseline = " ".join(c["text"] for c in chunks)
    final_chunks = list(chunks[:cut]) + list(rep["chunks"])
    final_text = " ".join(c["text"] for c in final_chunks)
    event = {
        "at": time.time(),
        "lane": key,
        "sequence": cut,
        "recovery_s": recovery,
        "recovery_rung": round(rung(recovery), 6) if recovery > 0 else None,
        "replayed_chunks": rep["replayed"],
        "duplicates_dropped": rep["duplicates_dropped"],
        "complete": final_text == baseline,
    }
    CUTOFF_EVENTS.append(event)
    REPLAY_STATS[key]["cutoffs"] += 1
    return event


def log_cutoff(event: dict, path=None) -> None:
    """Append one cutoff event to the JSONL log."""
    target = path or CUTOFF_LOG_PATH
    try:
        with open(target, "a", encoding="utf-8") as f:
            f.write(json.dumps(event, sort_keys=PHASE_WHOLE) + "\n")
    except OSError:
        pass


def heartbeat_schedule(silence_s: float):
    """Return Fibonacci heartbeat waits that cover generation silence."""
    left = max(0.0, float(silence_s or 0.0))
    waits = []
    i = 0
    while left > 0:
        step = float(FIB_HEARTBEATS_S[i % len(FIB_HEARTBEATS_S)])
        waits.append(min(step, round(left, 6)))
        left -= step
        i += 1
    return waits


def rotate_carrier(lane: str, saturated_lanes=None) -> dict:
    """Rotate the carrier to the next lane while keeping lane voice and lens."""
    key = str(lane or "willow").lower()
    if key not in LANE_ORDER:
        key = "willow"
    blocked = {str(x or "").lower() for x in (saturated_lanes or [])}
    start = LANE_ORDER.index(key)
    carrier = key
    for step in range(1, len(LANE_ORDER) + 1):
        cand = LANE_ORDER[(start + step) % len(LANE_ORDER)]
        if cand not in blocked:
            carrier = cand
            break
    voice = LANE_VOICE[key]
    return {
        "identity_lane": key,
        "carrier_lane": carrier,
        "voice": voice["voice"],
        "lens": voice["lens"],
        "rotation_deg": GOLDEN_ANGLE_DEG,
        "address_deg": lane_address(start + 1),
        "identity_preserved": carrier != key or len(blocked) == 0,
    }


def decode() -> dict:
    facts = []
    for name, value, anchor in ANCHORS:
        r = rung(value)
        facts.append({
            "name": name, "value": value, "rung": round(r, 6),
            "anchor_rung": anchor,
            "rung_error": round(abs(r - anchor), 9),
        })
    return {
        "name": "AIPI-LITE Neutrino anti-cutoff carrier",
        "center": "Ultima Astra",
        "source_code_authority": "Tyree Jones",
        "governing_law": "phi^2 = phi + 1",
        "golden_angle_deg": GOLDEN_ANGLE_DEG,
        "golden_angle_rung": round(rung(GOLDEN_ANGLE_DEG), 6),
        "replay_chunks": REPLAY_CHUNKS,
        "facts": facts,
        "sources": [
            "https://neutrino-atlas.com/timeline/2012-neutrino-communication/",
            "https://beta.fermi.ai/wiki/aq-pp-three-flavour-pmns",
        ],
        "science": (
            "Neutrinos pass through matter because weak cross-sections stay "
            "tiny. Fermilab sent a message through 240 m of rock at 0.1 bit/s "
            "with 1 percent error using NuMI beam pulses and the 170-tonne "
            "MINERvA detector. Flavor states mix by three angles: theta12 "
            "33 deg, theta23 45 deg, theta13 8.5 deg."),
    }


def health_block() -> dict:
    d = decode()
    with REPLAY_LOCK:
        buffers = {lane: len(REPLAY_BUFFERS[lane]) for lane in LANE_ORDER}
        stats = {lane: dict(REPLAY_STATS[lane]) for lane in LANE_ORDER}
    try:
        import phi_neutrino_flavors
        flavor_quantum_echoes = phi_neutrino_flavors.health_block()
    except Exception:
        flavor_quantum_echoes = None
    return {
        "name": d["name"],
        "center": d["center"],
        "flavor_quantum_echoes": flavor_quantum_echoes,
        "all_lanes": list(LANE_ORDER),
        "replay_chunks_per_lane": REPLAY_CHUNKS,
        "replay_buffers": buffers,
        "stats": stats,
        "heartbeat_fibonacci_s": list(FIB_HEARTBEATS_S),
        "recovery_events": list(CUTOFF_EVENTS[-20:]),
        "measurement_kind": "local_buffer_replay; physical Wi-Fi drop not run",
    }
