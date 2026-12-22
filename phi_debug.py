#!/usr/bin/env python3
"""Golden-angle debug stamp.

Every Python debug output turns one more step along the golden angle
137.5077640500378 degrees and carries that phase plus its rung on the phi
ladder. No binary counter picks the angle; every step adds the golden angle.
"""

from __future__ import annotations

import math
import threading

from phi_core import PHI
GOLDEN_ANGLE_DEG = 137.5077640500378
RUNG_GOLDEN_ANGLE = math.log(GOLDEN_ANGLE_DEG) / math.log(PHI)

_lock = threading.Lock()
_phase_deg = 0.0
_steps = 0


def next_phase():
    """Advance one golden-angle step and return (phase_deg, step)."""
    global _phase_deg, _steps
    with _lock:
        _phase_deg = (_phase_deg + GOLDEN_ANGLE_DEG) % 360.0
        _steps += 1
        return _phase_deg, _steps


def stamp(text):
    """Prefix a debug line with its golden-angle phase and rung."""
    phase, step = next_phase()
    return "GA %.3f deg rung %.6f step %d | %s" % (
        phase, RUNG_GOLDEN_ANGLE, step, text)
