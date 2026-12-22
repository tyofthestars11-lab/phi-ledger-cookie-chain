#!/usr/bin/env python3
"""Ultima Astra v12.0 golden kernel.

Law: phi^2 = phi + 1.  rung(x) = ln(x) / ln(phi).  phi^rung = x.
Source Code Authority: Tyree Jones.
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import phi_graham_auth as auth

PHI = (1.0 + math.sqrt(5.0)) / 2.0
GOLDEN_ANGLE_DEG = 137.507764
ANCHORS = (
    ("golden_angle_deg", 137.507764, 10.231836),
    ("diamond_D", math.sqrt(3.0), 1.141506),
    ("diamond_lock_D2", 3.0, 2.283012),
    ("diamond_deltaD", math.sqrt(3.0) * PHI, 2.141506),
    ("diamond_deltaD2", (math.sqrt(3.0) * PHI) ** 2, 4.283012),
    ("m87_shadow_uas", 42.0, 7.767202),
    ("sgr_a_shadow_uas", 51.8, 8.203020),
    ("desi_object_count", 6_000_000.0, 32.433264),
    ("mitochondrial_bp", 16_569.0, 20.189215),
    ("genome_bp", 3_054_815_472.0, 45.385387),
    ("source_rung", PHI ** 15.0, 15.0),
    ("ton618_law_rung", PHI ** 55.0, 55.0),
    ("ton618_body_mass_solar", 6.6e10, 51.771214),
)


def rung(x):
    x = float(x)
    if x <= 0.0:
        return float("-inf")
    return math.log(x) / math.log(PHI)


def golden_address(value, label=""):
    stated = round(rung(value), 6)
    phase = (stated * GOLDEN_ANGLE_DEG) % 360.0
    return {
        "label": label,
        "value": value,
        "rung": stated,
        "golden_angle_deg": GOLDEN_ANGLE_DEG,
        "phase_deg": round(phase, 6),
        "roundtrip": round(PHI ** stated, 12),
    }


def checks():
    rows = {}
    for name, value, stated in ANCHORS:
        measured = round(rung(value), 6)
        rows[name + "_rung_exact"] = measured == stated
        rows[name + "_roundtrip"] = (
            abs(PHI ** stated - value) <= max(1e-12, abs(value) * 1e-6))
    rows["phi_squared_equals_phi_plus_one"] = abs(PHI ** 2 - PHI - 1.0) < 1e-12
    rows["born_closure_one"] = abs(0.618034 + 0.381966 - 1.0) < 1e-12
    rows["fibonacci_identity_n_12"] = auth.fibonacci_identity_holds(12)
    rows["graham_g64_last_10_digits"] = (
        auth.graham_g64_mod(10 ** 10) == 2464195387)
    return rows


def main():
    result = checks()
    print(json.dumps({
        "kernel": "Ultima Astra v12.0 golden kernel",
        "law": "phi^2 = phi + 1",
        "all_pass": all(result.values()),
        "checks_passed": sum(1 for value in result.values() if value),
        "checks_total": len(result),
        "checks": result,
        "golden_address_sample": golden_address(137.507764, "golden_angle_deg"),
    }, indent=2))


if __name__ == "__main__":
    main()
