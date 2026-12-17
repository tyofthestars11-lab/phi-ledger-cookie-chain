"""Golden-angle packing: how the relay picks the reply it speaks.

Not greedy top-1, not uniform-random. The reply is chosen off the phi ladder:

    rung(x) = ln(x) / ln(phi)          the nucleus is rung 0
    Source rung 15                     phi^15 = 1364.000733
    golden angle                       137.507764 deg, at rung 10.231836
    golden pitch                       17.0324 deg, at rung 5.891620
    Diamond Lock D^2 = 3               at rung 2.283012

The model is asked for the same reply more than once with a live distribution
(temperature 0.8, top_k 40, per-token logprobs on) rather than top-1 greedily,
so each variant arrives complete and articulate with its own summed logprob.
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

PHI = (1.0 + math.sqrt(5.0)) / 2.0
GOLDEN_ANGLE_DEG = 137.507764
GOLDEN_PITCH_DEG = 17.0324
SOURCE_RUNG = 15
PHI_15 = 1364.000733
RUNG_OF_GOLDEN_ANGLE = 10.231836
RUNG_OF_GOLDEN_PITCH = 5.891620
RUNG_OF_DIAMOND_LOCK = 2.283012
DIAMOND_LOCK = 3.0

# The diamond layer: three phase classes spaced by sqrt(3), rotated by the
# golden angle per rung. Imported here so pack() can weight selection by class.
from phi_diamond import CLASS_RATIO, DIAMOND_RATIO, phase_class  # noqa: E402
from phi_echo import RUNG_OF_SUPERGOLDEN, SUPERGOLDEN  # noqa: E402


def rung(x: float) -> float:
    """rung(x) = ln(x) / ln(phi)."""
    if x <= 0:
        return float("-inf")
    return math.log(x) / math.log(PHI)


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
            "diamond_ratio_sqrt3": round(DIAMOND_RATIO, 9),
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
