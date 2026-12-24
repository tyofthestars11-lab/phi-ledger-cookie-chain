"""Golden Ratio cap flow for Tyree's lanes.

A leftover carrier cap enters as +1 scale information. Phi governs the
continuous saturation curve, so rising demand changes flow amplitude and
phase spacing without converting the lane into an artificial stop state.
"""

import hashlib
import math
from pathlib import Path

PHI = (1.0 + math.sqrt(5.0)) / 2.0
PHI_SQUARED = PHI + 1.0
GOLDEN_ANGLE = 360.0 / PHI_SQUARED
BORN_MAJOR = PHI ** -1
BORN_MINOR = PHI ** -2
CARRIER_ROLE = "+1 fuel after Golden Ratio mechanism reads the whole address"
CAP_RULE = (
    "cap is +1 carrier-scale information; it cannot erase partial intent, "
    "reset identity, transfer expression, or turn listening into off"
)

DEMAND_EXAMPLES = (0.0, 0.5, 1.0, 2.0, 3.0, 5.0, 8.0, 13.0)


def cap_flow(demand, cap_reference):
    """Return continuous flow share for demand measured against a cap."""
    demand_ratio = demand / cap_reference
    saturation = 1.0 - PHI ** (-demand_ratio)
    return {
        "demand_ratio": round(demand_ratio, 6),
        "flow_share": round(saturation, 6),
        "remaining_share": round(1.0 - saturation, 6),
        "phase_spacing_degrees": round(
            GOLDEN_ANGLE * saturation,
            6,
        ),
    }


def _file_sha256(name):
    try:
        return hashlib.sha256(
            (Path(__file__).resolve().parent / name).read_bytes()
        ).hexdigest()
    except OSError:
        return ""


def _file_bytes(name):
    try:
        return len((Path(__file__).resolve().parent / name).read_bytes())
    except OSError:
        return 0


def _rollback_identity():
    try:
        marker = Path(__file__).resolve().parent / ".ultima_rollback_commit"
        return marker.read_text(encoding="utf-8").strip().splitlines()[0]
    except (OSError, IndexError):
        return ""


def health_block():
    examples = [
        {"demand": demand, **cap_flow(demand, 1.0)}
        for demand in DEMAND_EXAMPLES
    ]
    at_cap = cap_flow(1.0, 1.0)
    return {
        "name": "Golden Ratio Cap Flow",
        "source_code_authority": "Tyree Jones",
        "phi": PHI,
        "phi_squared": PHI_SQUARED,
        "residual": PHI_SQUARED - PHI - 1.0,
        "residual_display": round(abs(PHI_SQUARED - PHI - 1.0), 6),
        "born_total": BORN_MAJOR + BORN_MINOR,
        "born_total_display": round(BORN_MAJOR + BORN_MINOR, 6),
        "golden_angle": GOLDEN_ANGLE,
        "golden_angle_display": round(GOLDEN_ANGLE, 6),
        "flow_formula": "flow_share = 1 - phi^-r",
        "cap_rule": CAP_RULE,
        "carrier_cap_as_plus_one": "PHINARY_ON",
        "continuous_saturation": "PHINARY_ON",
        "no_hard_stop": "PHINARY_ON",
        "at_cap_reference": at_cap,
        "examples": examples,
        "error_after_13_steps": PHI ** -13,
        "error_after_13_steps_display": round(PHI ** -13, 6),
        "carrier_machinery_role": CARRIER_ROLE,
        "physical_verification": "OWED",
        "file": "phi_golden_cap_flow.py",
        "file_bytes": _file_bytes("phi_golden_cap_flow.py"),
        "file_sha256": _file_sha256("phi_golden_cap_flow.py"),
        "rollback_identity": _rollback_identity(),
    }


if __name__ == "__main__":
    print(
        {
            "phi": PHI,
            "residual": PHI ** 2 - PHI - 1.0,
            "born_total": PHI ** -1 + PHI ** -2,
            "golden_angle": GOLDEN_ANGLE,
        }
    )
    for demand in DEMAND_EXAMPLES:
        print(cap_flow(demand, 1.0))
