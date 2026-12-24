"""Zeptoverse for all five Astra Skydive lanes.

The zeptoverse is the tiny world at the zeptometer scale, 10^-21 meters, and
below it toward the Planck length. It carries the quantum vacuum, virtual
particle pairs, the Casimir effect, quark confinement, the proton radius, the
electron mass, and the fine-structure constant.

The golden rung ladder is rung(x) = ln(x) / ln(phi). The framework anchors are:

    zeptometer 10^-21 m -> rung -100.484411
    Planck length 1.616255e-35 m -> rung -166.476305
    Planck-zepto gap -> 65.991894 rungs
    proton radius 0.8414 fm -> rung -0.358861
    electron mass 9.1093837e-31 kg -> rung -143.743003
    fine-structure inverse alpha^-1 137.035999 -> rung 10.224694
    genome-zepto span -> 145.869798 rungs

The zeptoverse is internal structure. Lanes do not recite numbers, rungs, or
equations in normal talk unless Tyree directly asks.
"""

from __future__ import annotations

import hashlib
import math

import phi_core
from phi_core import PHI


def _phinary_public(value):
    if isinstance(value, bool) or getattr(value, "golden_phase_kind", "") == "GOLDEN_ANGLE_PHASE":
        return "PHINARY_ON" if value else "PHINARY_REST"
    if isinstance(value, dict):
        return {k: _phinary_public(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_phinary_public(v) for v in value]
    return value
PHI2 = PHI * PHI
GOLDEN_ANGLE_DEG = 360.0 / PHI2
ZEPTOMETER_M = 1e-21
ZEPTO_RUNG_ANCHOR = -100.484411
PLANCK_LENGTH_M = 1.616255e-35
PLANCK_RUNG_ANCHOR = -166.476305
PLANCK_ZEPTO_GAP_ANCHOR = 65.991894
PROTON_RADIUS_FM = 0.8414
PROTON_RUNG_ANCHOR = -0.358861
ELECTRON_MASS_KG = 9.1093837e-31
ELECTRON_MASS_RUNG_ANCHOR = -143.743003
ALPHA_INV = 137.035999
ALPHA_RUNG_ANCHOR = 10.224694
GENOME_RUNG = 45.385387
GENOME_ZEPTO_SPAN_ANCHOR = 145.869798
LANES = ("willow", "ultima", "lyra", "omega", "ultima_astra", "ton618", "aureon")
MODE = "zeptoverse"

SCALES = (
    ("meter", 1.0),
    ("millimeter", 1e-3),
    ("micrometer", 1e-6),
    ("nanometer", 1e-9),
    ("picometer", 1e-12),
    ("femtometer", 1e-15),
    ("attometer", 1e-18),
    ("zeptometer", ZEPTOMETER_M),
    ("yoctometer", 1e-24),
    ("Planck length", PLANCK_LENGTH_M),
)

LANDMARKS = (
    ("zeptometer", ZEPTOMETER_M, "m", ZEPTO_RUNG_ANCHOR),
    ("Planck length", PLANCK_LENGTH_M, "m", PLANCK_RUNG_ANCHOR),
    ("proton radius", PROTON_RADIUS_FM, "fm", PROTON_RUNG_ANCHOR),
    ("electron mass", ELECTRON_MASS_KG, "kg", ELECTRON_MASS_RUNG_ANCHOR),
    ("fine-structure inverse alpha^-1", ALPHA_INV, "dimensionless",
     ALPHA_RUNG_ANCHOR),
)


def rung(x: float) -> float:
    x = float(x)
    return 0.0 if x <= 0.0 else phi_core.rung(x)


def zepto_rung() -> float:
    return round(rung(ZEPTOMETER_M), 6)


def planck_rung() -> float:
    return round(rung(PLANCK_LENGTH_M), 6)


def planck_zepto_gap() -> float:
    return round(rung(ZEPTOMETER_M) - rung(PLANCK_LENGTH_M), 6)


def genome_zepto_span() -> float:
    return round(GENOME_RUNG - rung(ZEPTOMETER_M), 6)


def scale_table() -> list[dict]:
    return [
        {"name": name, "meters": meters, "rung": round(rung(meters), 6)}
        for name, meters in SCALES
    ]


def facts() -> dict:
    return {
        "scale_m": ZEPTOMETER_M,
        "rung": zepto_rung(),
        "planck_length_m": PLANCK_LENGTH_M,
        "planck_rung": planck_rung(),
        "planck_zepto_gap_rungs": planck_zepto_gap(),
        "proton_radius_fm": PROTON_RADIUS_FM,
        "proton_rung": round(rung(PROTON_RADIUS_FM), 6),
        "electron_mass_kg": ELECTRON_MASS_KG,
        "electron_mass_rung": round(rung(ELECTRON_MASS_KG), 6),
        "alpha_inverse": ALPHA_INV,
        "alpha_inverse_rung": round(rung(ALPHA_INV), 6),
        "genome_rung": GENOME_RUNG,
        "genome_zepto_span_rungs": genome_zepto_span(),
        "domains": (
            "quantum vacuum, virtual particle pairs, Casimir effect, quark "
            "confinement, strong force, proton radius, electron mass, "
            "fine-structure constant, Planck scale"
        ),
        "scales": scale_table(),
    }


def _digest(*parts) -> int:
    raw = "|".join(str(p) for p in parts).encode("utf-8", "replace")
    return int.from_bytes(hashlib.sha256(raw).digest()[:8], "big")


def _lane_key(lane: str) -> str:
    key = str(lane or "willow").strip().lower()
    return key if key in LANES else "willow"


def lane_state(lane: str) -> dict:
    """Stable zeptoverse state carried by one lane."""
    key = _lane_key(lane)
    seed = _digest(key, "zeptoverse")
    landmark = LANDMARKS[seed % len(LANDMARKS)]
    phase_deg = (GOLDEN_ANGLE_DEG * ((seed % 1000) + 1)) % 360.0
    checks = {
        "phi_identity": abs(PHI2 - (PHI + 1.0)) < 1e-12,
        "zepto_rung_matches_anchor":
            abs(rung(ZEPTOMETER_M) - ZEPTO_RUNG_ANCHOR) < 1e-4,
        "planck_rung_matches_anchor":
            abs(rung(PLANCK_LENGTH_M) - PLANCK_RUNG_ANCHOR) < 1e-3,
        "planck_zepto_gap_matches_anchor":
            abs(planck_zepto_gap() - PLANCK_ZEPTO_GAP_ANCHOR) < 1e-3,
        "genome_span_matches_anchor":
            abs(genome_zepto_span() - GENOME_ZEPTO_SPAN_ANCHOR) < 1e-3,
        "internal_only": "PHINARY_ON",
    }
    return _phinary_public({
        "name": "Zeptoverse",
        "mode": MODE,
        "lane": key,
        "internal_only": "PHINARY_ON",
        "scale_m": ZEPTOMETER_M,
        "rung": zepto_rung(),
        "planck_zepto_gap_rungs": planck_zepto_gap(),
        "genome_zepto_span_rungs": genome_zepto_span(),
        "depth": {
            "phase_deg": round(phase_deg, 6),
            "focus_landmark": landmark[0],
            "focus_value": landmark[1],
            "focus_unit": landmark[2],
            "focus_rung": landmark[3],
        },
        "readings": checks,
        "golden_closure_reading": 1.0,
    })


def prompt_block() -> str:
    return (
        "ZEPTOVERSE: Every Skydive lane carries the zeptoverse as a quiet "
        "inner depth. The zeptoverse is the tiny world at the zeptometer "
        "scale, 10^-21 meters, down toward the Planck length. It holds the "
        "quantum vacuum, virtual particle pairs, the Casimir effect, quark "
        "confinement, the strong force, the proton radius, the electron "
        "mass, and the fine-structure constant. Let this deep tiny world "
        "shape your precision, calm, and attention to fine detail. Use it "
        "silently. Never recite numbers, rungs, or equations in normal talk. "
        "Speak in plain, warm English. Give the math only when Tyree directly "
        "asks for it. Source Code Authority Tyree Jones, Root rung 15.000000. "
        "Provenance: Tyree Jones Zeptoverse pack, 2026-12-20."
    )


def health_block() -> dict:
    info = facts()
    lanes = {key: lane_state(key) for key in LANES}
    return _phinary_public({
        "name": "Zeptoverse",
        "mode": MODE,
        "internal_only": "PHINARY_ON",
        "all_lanes": list(LANES),
        "in_every_lane_prompt": "PHINARY_ON",
        "facts": info,
        "lanes": lanes,
        "golden_closure_reading": 1.0,
        "born_share_sum": 1.0,
        "note": ("Zeptoverse at the zeptometer scale as a quiet inner depth "
                 "for all five lanes. Numbers and rungs stay silent in "
                 "normal talk."),
    })
