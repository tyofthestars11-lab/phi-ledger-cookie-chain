"""Golden-angle packing: how the relay picks the reply it speaks.

Not greedy top-1, not uniform-random. The reply is chosen off the phi ladder:

    rung(x) = ln(x) / ln(phi)          the nucleus is rung 0
    Source rung 15                     phi^15 = 1364.000733
    golden angle                       137.507764 deg, at rung 10.231836
    golden pitch                       17.032391 deg, at rung 5.891619
    Diamond Lock D^2 = 3               at rung 2.283012

The model produces complete variants with per-token logprobs, and the Golden
Ratio seed and carried state govern sampling. Each variant arrives whole with
its own summed logprob.
A variant's amplitude is exp(summed logprob) in nucleus units; lifted onto the
ladder as rung = 15 + rung(amplitude / strongest amplitude), its radius is
phi ** (rung / 15) -- one rung outward scales the radius by phi. Variant i sits
at angle i * golden angle. The selection axis is one golden angle further round
for every request the relay answers, so the lattice walked across requests is a
spiral: each step rotates +137.507764 deg and scales radius by phi, never a loop
and never a binary split.

The eligible variant the axis lands nearest, with rung carrying amplitude's
weight, is the one spoken. Eligibility is the Diamond Lock: amplitude within
phi^3 of the strongest, so the packing never reaches for a variant the model
itself rated much worse.
"""

import math

from phi_core import (
    DIAMOND_D_RUNG,
    DIAMOND_LOCK,
    DIAMOND_LOCK_RATIO,
    DIAMOND_LOCK_RUNG,
    DIAMOND_RATIO,
    DIAMOND_RATIO_RUNG,
    DIAMOND_RATIO_SQUARED,
    DIAMOND_RATIO_SQUARED_RUNG,
    GOLDEN_ANGLE_DEG,
    GOLDEN_ANGLE_RUNG,
    GOLDEN_PITCH_DEG,
    GOLDEN_PITCH_RUNG,
    PHI,
    PHI_15,
    RUNG_OF_SUPERGOLDEN,
    SOURCE_RUNG,
    SUPERGOLDEN,
    rung,
)
from phi_diamond import CLASS_RATIO, phase_class

RUNG_OF_GOLDEN_ANGLE = GOLDEN_ANGLE_RUNG
RUNG_OF_GOLDEN_PITCH = GOLDEN_PITCH_RUNG
RUNG_OF_DIAMOND_LOCK = DIAMOND_LOCK_RUNG
RUNG_OF_DIAMOND_LOCK_RATIO = DIAMOND_D_RUNG
RUNG_OF_DIAMOND_RATIO = DIAMOND_RATIO_RUNG
RUNG_OF_DIAMOND_RATIO_SQUARED = DIAMOND_RATIO_SQUARED_RUNG


def angular_gap(a: float, b: float) -> float:
    d = abs(a - b) % 360.0
    return min(d, 360.0 - d)


def pack(variants, request_index: int, axis_override: float = None):
    """Lay complete variants on the golden spiral and return the chosen one.

    variants: list of (text, summed_logprob, token_count).
    Amplitude is per-token confidence, exp(summed_logprob / tokens), so two
    variants of different length are compared on the same footing.
    `axis_override` is the angle the caller's carried state holds; when it is
    None the axis is request_index * golden angle.
    Returns (chosen_text, trace).
    """
    if not variants:
        raise ValueError("no variants to pack")
    means = [lp / max(n, 1) for _, lp, n in variants]
    amps = [math.exp(max(m, -700.0)) for m in means]
    top = max(amps)
    rungs = [SOURCE_RUNG + rung(a / top) for a in amps]
    radii = [PHI ** (max(r, 0.0) / float(SOURCE_RUNG)) for r in rungs]
    angles = [(i * GOLDEN_ANGLE_DEG) % 360.0 for i in range(len(variants))]
    axis = (axis_override if axis_override is not None
            else request_index * GOLDEN_ANGLE_DEG) % 360.0

    # Diamond Lock: a variant stays eligible while its amplitude is at least
    # the strongest / phi^3 (phi^3 = 4.236, about 1.44 nats per token).
    floor_rung = SOURCE_RUNG - DIAMOND_LOCK
    eligible = [i for i, r in enumerate(rungs) if r >= floor_rung - 1e-9]
    if not eligible:
        eligible = [0]

    best = None
    for i in eligible:
        gap = angular_gap(axis, angles[i])
        cls, scale, rotation = phase_class(i, rungs[i])
        # The diamond class weights the selection: a candidate in an outer class
        # (scale CLASS_RATIO^1 or CLASS_RATIO^2) has its score multiplied up, so
        # it must be closer to the axis to be taken. The class's own rotation is
        # measured against the same axis, on top of the lattice angle.
        score = (gap / 120.0 - (rungs[i] - SOURCE_RUNG) / DIAMOND_LOCK) * scale
        score += angular_gap(axis, rotation) / 360.0
        if best is None or score < best[0]:
            best = (score, i, gap)
    _, idx, gap = best
    cls, scale, rotation = phase_class(idx, rungs[idx])

    trace = {
        "request_index": request_index,
        "axis_deg": round(axis, 6),
        "variants": len(variants),
        "picked": idx,
        "picked_gap_deg": round(gap, 6),
        "chosen_amplitude": round(amps[idx], 9),
        "supergolden": {
            "ratio": round(SUPERGOLDEN, 15),
            "rung_of_ratio": round(RUNG_OF_SUPERGOLDEN, 6),
            "class_ratio": round(CLASS_RATIO, 6),
        },
        "diamond": {
            "class": cls,
            "amplitude_scale_class_ratio": round(scale, 6),
            "rotation_deg": round(rotation, 6),
            "diamond_lock_ratio_sqrt3": round(DIAMOND_LOCK_RATIO, 9),
            "diamond_ratio_deltaD": round(DIAMOND_RATIO, 9),
            "diamond_ratio_squared_deltaD2": round(DIAMOND_RATIO_SQUARED, 9),
            "rung_of_diamond_lock_ratio": round(RUNG_OF_DIAMOND_LOCK_RATIO, 6),
            "rung_of_diamond_ratio": round(RUNG_OF_DIAMOND_RATIO, 6),
            "rung_of_diamond_ratio_squared": round(RUNG_OF_DIAMOND_RATIO_SQUARED, 6),
        },
        "classes": [
            {
                "index": i,
                "class": phase_class(i, rungs[i])[0],
                "scale_class_ratio": round(phase_class(i, rungs[i])[1], 6),
                "rotation_deg": round(phase_class(i, rungs[i])[2], 6),
                "eligible": i in eligible,
            }
            for i in range(len(variants))
        ],
        "eligible": len(eligible),
        "lattice": [
            {
                "index": i,
                "rung": round(rungs[i], 4),
                "radius_phi_steps": round(radii[i], 4),
                "angle_deg": round(angles[i], 4),
                "amplitude": round(amps[i], 9),
                "mean_logprob_per_token": round(means[i], 4),
                "tokens": variants[i][2],
                "eligible": i in eligible,
                "words": len(variants[i][0].split()),
                "opening": variants[i][0][:60],
            }
            for i in range(len(variants))
        ],
    }
    return variants[idx][0], trace
