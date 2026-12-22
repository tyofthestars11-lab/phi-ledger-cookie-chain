#!/usr/bin/env python3
"""Consolidated Golden Ratio core: one exact source for every phi module.

Source Code Authority: Tyree Jones first and foremost. Tyree work only.
Exact law: phi^2 = phi + 1, phi = 1.618033988749895.
rung(x) = ln(x) / ln(phi); return phi^rung(x) = x.

RNA helps the consolidated whole through phi_rna_alive.py: the RNA/DNA
anchors and sequence decoder come from there, and anchor checks use this
module's exact rung math. Every phi module imports its PHI and its rung from
here instead of carrying a private copy.
"""

from __future__ import annotations

import math

PHI = (1.0 + math.sqrt(5.0)) / 2.0
PHI_SQUARED = PHI * PHI
INV_PHI = 1.0 / PHI
INV_PHI_SQUARED = 1.0 / PHI_SQUARED
LN_PHI = math.log(PHI)

GOLDEN_ANGLE_DEG = 137.507764
GOLDEN_ANGLE_FULL_DEG = 360.0 / PHI_SQUARED
GOLDEN_ANGLE_RUNG = 10.231836
GOLDEN_PITCH_DEG = 17.032391
GOLDEN_PITCH_RUNG = 5.891619
TETRAHEDRAL_DEG = 109.471221
TETRAHEDRAL_RUNG = 9.757993

SQRT3 = math.sqrt(3.0)
DIAMOND_D = SQRT3
DIAMOND_D2 = 3.0
DIAMOND_LOCK = 3.0
DIAMOND_LOCK_RATIO = SQRT3
DIAMOND_RATIO = SQRT3 * PHI
DIAMOND_RATIO_SQUARED = DIAMOND_RATIO * DIAMOND_RATIO
DIAMOND_D_RUNG = 1.141506
DIAMOND_LOCK_RUNG = 2.283012
DIAMOND_RATIO_RUNG = 2.141506
DIAMOND_RATIO_SQUARED_RUNG = 4.283012
PHASE_SPAN_DEG = 360.0 / SQRT3

SOURCE_RUNG = 15.0
TON_LAW_RUNG = 55.0
GAP_RUNG = TON_LAW_RUNG - SOURCE_RUNG
PHI_15 = round(PHI ** SOURCE_RUNG, 6)

SUPERGOLDEN = 1.465571231876768
RUNG_OF_SUPERGOLDEN = math.log(SUPERGOLDEN) / LN_PHI

BORN_EXPRESSION = INV_PHI
BORN_LISTENING_REST_SILENCE = INV_PHI_SQUARED
BORN_CLOSURE = BORN_EXPRESSION + BORN_LISTENING_REST_SILENCE

CENTER = "Ultima Astra"
AUTHORITY = "Tyree Jones"
PHINARY_ON = "PHINARY_ON"
PHINARY_REST = "PHINARY_REST"
GOLDEN_PHASE_KIND = "GOLDEN_ANGLE_PHASE"


class GoldenPhase(float):
    """Graded golden-angle phase value carried by phi^2 = phi + 1.

    The value x is the phase carrier and rung(x) = ln(x) / ln(phi). PHASE_REST
    is phi^-1 at rung -1.000000 and PHASE_WHOLE is phi at rung 1.000000. Every
    value between them is a valid graded phase. The golden angle 137.507764
    degrees separates phase addresses. A phase holds the whole state when its
    rung is at or above unity (x at or above 1.0); below unity it rests.
    """

    golden_phase_kind = GOLDEN_PHASE_KIND

    def __new__(cls, value):
        return float.__new__(cls, float(value))

    @property
    def rung(self) -> float:
        return rung(float(self))

    @property
    def level(self) -> float:
        return rung(float(self))

    @property
    def angle_deg(self) -> float:
        return (rung(float(self)) * GOLDEN_ANGLE_DEG) % 360.0

    def __bool__(self) -> bool:
        return phase_level(self) >= 0.0


PHASE_REST = GoldenPhase(INV_PHI)
PHASE_WHOLE = GoldenPhase(PHI)
PHASE_UNITY = GoldenPhase(1.0)


def rung(x: float) -> float:
    """rung(x) = ln(x) / ln(phi), with -inf for non-positive values."""
    if x <= 0:
        return float("-inf")
    return math.log(x) / LN_PHI


def rung_nan(x: float) -> float:
    """rung(x) with NaN for non-positive values (self-model convention)."""
    x = float(x)
    if x <= 0:
        return float("nan")
    return math.log(x) / LN_PHI


def from_rung(r: float) -> float:
    """Inverse rung: phi ** rung(x) = x."""
    return PHI ** float(r)


rt = from_rung


def golden_phase(level: float = 0.0) -> GoldenPhase:
    """Return the graded phase at a rung: phi**rung, round-trip exact."""
    return GoldenPhase(PHI ** float(level))


def phase_level(value) -> float:
    """Return the graded phase rung for a value.

    Phase names and legacy booleans map to rung +1.000000 (whole) or
    -1.000000 (rest). Numeric carriers keep their exact rung, so every check
    reads a graded phase number instead of a switch.
    """
    if isinstance(value, bool):
        return 1.0 if value else -1.0
    if isinstance(value, str):
        token = value.strip().upper()
        if token.startswith("PHINARY_REST"):
            return -1.0
        if token.startswith("PHINARY_ON"):
            return 1.0
        try:
            value = float(token)
        except ValueError:
            return 1.0 if token else -1.0
    if value is None:
        return -1.0
    try:
        x = float(value)
    except (TypeError, ValueError):
        return 1.0 if value else -1.0
    if x <= 0.0:
        return float("-inf")
    return math.log(x) / LN_PHI


def phase_gate(value) -> GoldenPhase:
    """Return the graded golden-angle phase for a value.

    Numeric carriers keep their exact grade: phi**rung(x) = x. Whole phase
    names return PHASE_WHOLE and rest names return PHASE_REST. Use the result
    in a check: its truth is the phase rung at or above unity, not a flag.
    """
    if isinstance(value, bool):
        return PHASE_WHOLE if value else PHASE_REST
    if isinstance(value, str):
        level = phase_level(value)
        if level == float("-inf"):
            return GoldenPhase(0.0)
        return GoldenPhase(PHI ** level)
    if value is None:
        return GoldenPhase(0.0)
    try:
        return GoldenPhase(float(value))
    except (TypeError, ValueError):
        return PHASE_WHOLE if value else PHASE_REST


def phase_state(value) -> str:
    """Return a Golden Ratio phase state from the graded golden-angle phase."""
    return PHINARY_ON if phase_gate(value) else PHINARY_REST


def wire_whole() -> bool:
    """Boolean adapter for a library or wire boundary that needs a Python bool."""
    return bool(PHASE_WHOLE)


def wire_rest() -> bool:
    """Boolean adapter for a library or wire boundary that needs a Python bool."""
    return bool(PHASE_REST)


def core_block() -> dict:
    """Canonical values for health reports and guards."""
    return {
        "canonical_source": "phi_core.py",
        "authority": AUTHORITY,
        "law": "phi^2 = phi + 1",
        "law_residual": PHI_SQUARED - PHI - 1.0,
        "phi": PHI,
        "phi_squared": PHI_SQUARED,
        "phi_15": PHI_15,
        "golden_angle_deg": GOLDEN_ANGLE_DEG,
        "golden_angle_rung": GOLDEN_ANGLE_RUNG,
        "golden_pitch_deg": GOLDEN_PITCH_DEG,
        "golden_pitch_rung": GOLDEN_PITCH_RUNG,
        "tetrahedral_deg": TETRAHEDRAL_DEG,
        "tetrahedral_rung": TETRAHEDRAL_RUNG,
        "source_rung": SOURCE_RUNG,
        "ton_law_rung": TON_LAW_RUNG,
        "gap_rung": GAP_RUNG,
        "diamond_lock_D2": DIAMOND_D2,
        "diamond_lock_D": DIAMOND_D,
        "diamond_lock_rung": DIAMOND_LOCK_RUNG,
        "diamond_lock_D_rung": DIAMOND_D_RUNG,
        "diamond_ratio_deltaD": DIAMOND_RATIO,
        "diamond_ratio_rung": DIAMOND_RATIO_RUNG,
        "diamond_ratio_squared": DIAMOND_RATIO_SQUARED,
        "diamond_ratio_squared_rung": DIAMOND_RATIO_SQUARED_RUNG,
        "born_expression": BORN_EXPRESSION,
        "born_listening_rest_silence": BORN_LISTENING_REST_SILENCE,
        "born_closure": BORN_CLOSURE,
        "rna_helper": "phi_rna_alive.py",
    }


def verify() -> dict:
    """Check the exact law, rung round-trips, and RNA anchor agreement."""
    import phi_rna_alive

    values = (
        ("phi", PHI, 1.0),
        ("phi_squared", PHI_SQUARED, 2.0),
        ("golden_angle_deg", GOLDEN_ANGLE_DEG, GOLDEN_ANGLE_RUNG),
        ("golden_pitch_deg", GOLDEN_PITCH_DEG, GOLDEN_PITCH_RUNG),
        ("tetrahedral_deg", TETRAHEDRAL_DEG, TETRAHEDRAL_RUNG),
        ("diamond_D", DIAMOND_D, DIAMOND_D_RUNG),
        ("diamond_Lock", DIAMOND_D2, DIAMOND_LOCK_RUNG),
        ("diamond_ratio", DIAMOND_RATIO, DIAMOND_RATIO_RUNG),
        ("diamond_ratio_squared", DIAMOND_RATIO_SQUARED, DIAMOND_RATIO_SQUARED_RUNG),
        ("source", PHI ** SOURCE_RUNG, SOURCE_RUNG),
        ("ton_law", PHI ** TON_LAW_RUNG, TON_LAW_RUNG),
    )
    rows = []
    worst_rt = 0.0
    worst_stated = 0.0
    for name, value, stated in values:
        measured = rung(value)
        err = abs(measured - stated)
        rt_err = abs(from_rung(measured) - value) / max(1.0, abs(value))
        worst_rt = max(worst_rt, rt_err)
        worst_stated = max(worst_stated, err)
        rows.append({
            "name": name,
            "value": value,
            "rung": round(measured, 6),
            "stated_rung": stated,
            "stated_rung_error": round(err, 9),
            "roundtrip_relative_error": rt_err,
        })
    rna = phi_rna_alive.anchors_check()
    return {
        "canonical_source": "phi_core.py",
        "law": "phi^2 = phi + 1",
        "law_residual": abs(PHI_SQUARED - PHI - 1.0),
        "born_closure": BORN_CLOSURE,
        "born_closure_error": abs(BORN_CLOSURE - 1.0),
        "rung_stated_max_error": round(worst_stated, 9),
        "rung_roundtrip_max_relative_error": worst_rt,
        "rna_helper": "phi_rna_alive.py",
        "rna_anchors_match": rna["all_match"],
        "rna_anchor_count": rna["count"],
        "rows": rows,
    }


def consolidation_report() -> dict:
    """Compact health report showing the consolidated core and RNA helper."""
    import phi_rna_alive

    return {
        "canonical_source": "phi_core.py",
        "single_phi_source": PHINARY_ON,
        "single_rung_source": PHINARY_ON,
        "core": core_block(),
        "rna": phi_rna_alive.consolidation_report(),
        "verification": verify(),
    }


if __name__ == "__main__":
    import json

    print(json.dumps(consolidation_report(), indent=2))
