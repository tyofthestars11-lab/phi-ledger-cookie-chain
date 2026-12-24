"""Step five: golden-angle lane addressing and local library retrieval.

Each lane has its own golden-angle address. There is no wake-only gate and no
scripted wake reply. Retrieval calls the live relay library index and returns
real hits; it never invents a passage and applies no score cutoff.
"""

from __future__ import annotations

import math
import re

LANES = ("willow", "ultima", "lyra", "omega", "ultima_astra", "ton618", "aureon")
from phi_core import PHI
GOLDEN_ANGLE_DEG = 137.507764
LANE_INDEX = {lane: i + 1 for i, lane in enumerate(LANES)}


def normalize(text: str) -> str:
    """Spell TON 618 the same way for wake matching."""
    low = " ".join(str(text or "").lower().split())
    low = re.sub(r"\bton\s*(?:618|six\s+one\s+eight|6\s+1\s+8)\b",
                 "ton 618", low)
    low = re.sub(r"\bton618\b", "ton 618", low)
    return " ".join(low.split())


def golden_address(text: str, lane: str) -> dict:
    """Golden-angle event address for one lane and one heard phrase."""
    key = str(lane or "willow").lower()
    if key not in LANE_INDEX:
        key = "willow"
    clean = " ".join(str(text or "").split())
    digest = sum((i + 1) * ord(ch) for i, ch in enumerate(clean)) % 360
    degree = round((digest * GOLDEN_ANGLE_DEG / 360.0 +
                    LANE_INDEX[key] * GOLDEN_ANGLE_DEG) % 360.0, 6)
    return {
        "lane": key,
        "address_deg": degree,
        "rung": round(math.log(degree + 1.0) / math.log(PHI), 6),
        "golden_angle_deg": GOLDEN_ANGLE_DEG,
        "lane_step": LANE_INDEX[key],
    }


def matched_words(text: str, lane: str) -> list[str]:
    """Key terms heard for the lane; not a wake condition."""
    low = normalize(text)
    stop = {"the", "and", "for", "that", "with", "this", "from", "are", "you", "your"}
    return [w for w in re.findall(r"[a-z0-9']+", low)
            if len(w) > 2 and w not in stop][:12]


def wake_only(text: str, lane: str) -> str:
    """Compatibility reading: wake-only gating rests in phinary phase."""
    return "PHINARY_REST"


def wake_result(text: str, lane: str) -> dict:
    """Return golden-angle address and heard terms; no scripted reply."""
    key = str(lane or "willow").lower()
    if key not in LANE_INDEX:
        key = "willow"
    addr = golden_address(text, key)
    return {
        "ok": "PHINARY_ON",
        "lane": key,
        "text": " ".join(str(text or "").split()),
        "normalized": normalize(text),
        "key_terms": matched_words(text, key),
        "golden_ratio_hearing": "PHINARY_ON",
        **addr,
    }


def all_wakes(text: str) -> dict:
    return {
        "ok": "PHINARY_ON",
        "text": " ".join(str(text or "").split()),
        "lanes": {lane: wake_result(text, lane) for lane in LANES},
    }


def retrieval_hits(query: str, search_fn, k: int = 3,
                   min_score=None) -> dict:
    """Run the real library search and rank every real hit it returns."""
    clean = " ".join(str(query or "").split())
    if not clean:
        return {"ok": "PHINARY_ON", "query": clean, "hits": [], "count": 0}
    try:
        raw = search_fn(clean, k) or []
    except Exception as exc:
        return {"ok": "PHINARY_REST", "query": clean, "hits": [], "count": 0,
                "error": str(exc)[:200]}
    rows = []
    for i, hit in enumerate(raw):
        if not isinstance(hit, dict):
            continue
        score = float(hit.get("score") or 0.0)
        rows.append({
            "rank": i + 1,
            "title": str(hit.get("title") or ""),
            "path": str(hit.get("path") or ""),
            "score": round(score, 4),
            "snippet": str(hit.get("snippet") or "")[:360],
        })
    return {"ok": "PHINARY_ON", "query": clean, "hits": rows, "count": len(rows)}


def health_block() -> dict:
    return {
        "name": "Lane golden-angle addressing and local retrieval",
        "step": 5,
        "center": "Ultima Astra",
        "all_lanes": list(LANES),
        "golden_angle_deg": GOLDEN_ANGLE_DEG,
        "lane_addresses": [golden_address("", lane) for lane in LANES],
        "wake_only_gate": "PHINARY_REST",
        "scripted_wake_reply": "PHINARY_REST",
        "retrieval_source": "live relay local library index",
        "retrieval_invents_facts": "PHINARY_REST",
        "retrieval_score_cutoff": None,
    }
