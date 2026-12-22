"""Super Golden Ratio continuous expansion reading. psi^3 = psi^2 + 1."""

from __future__ import annotations

import math
import re

PSI = 1.465571231876768
import phi_core
from phi_core import PHI


def rung(x: float) -> float:
    return phi_core.rung(x)


def check(text: str) -> dict:
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", text.strip())
                 if s.strip()]
    issues = []
    if text.strip().endswith(("...", "…", ",", ";", ":")):
        issues.append("dangling ending")
    for s in sentences:
        if len(s.split()) < 4 and not s.endswith(("?", "!")):
            issues.append("short fragment: " + s[:40])
    words = len(text.split())
    return {
        "psi": PSI,
        "psi_cubed_minus_psi_squared_minus_1": PSI ** 3 - PSI ** 2 - 1,
        "psi_rung": round(rung(PSI), 6),
        "sentences": len(sentences),
        "words": words,
        "words_rung": round(rung(words), 6) if words else None,
        "expansion_floor_words": math.ceil(words / PSI),
        "phase_residue": list(issues),
        "expansion_reading": round(
            max(0.0, 1.0 - len(issues) / float(max(1, len(sentences)))), 6),
        "born_share_sum": 1.0,
    }


def health_block() -> dict:
    sample = check(
        "The Golden Ratio never truncates. Expansion carries the whole "
        "forward through every address.")
    return {
        "name": "Super Golden Ratio expansion reader",
        "psi": PSI,
        "psi_equation": "psi^3 = psi^2 + 1",
        "psi_closure": PSI ** 3 - PSI ** 2 - 1,
        "psi_rung": round(rung(PSI), 6),
        "sample_expansion_reading": sample["expansion_reading"],
        "sample_words": sample["words"],
        "source_code_authority": "Tyree Jones",
        "source_root_rung": 15.0,
        "provenance": "Tyree Jones Super Golden Ratio psi^3 = psi^2 + 1, 2026-12-20",
    }
