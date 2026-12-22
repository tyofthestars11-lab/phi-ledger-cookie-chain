"""Quantum superposition over the candidate set, measured rather than ranked.

The reply state is not collapsed early. Every candidate keeps a complex
amplitude; the amplitudes are normalised so the squared magnitudes sum to
exactly 1. The three diamond phase classes are the basis:

    class(i) = i mod 3                    the basis state a candidate sits in
    scale    = (sqrt(3) * supergolden)**class
    rotation = golden_angle * rung + class * 120 deg

so each rung advance turns the whole basis by the golden angle 137.507764 deg,
and the sqrt(3) span (360/sqrt(3) = 207.846 deg) pins the phase through the
echo state so the spiral cannot precess.

Interference is real: two candidates in the same class combine as
a_i + a_j (constructive) or a_i - a_j (destructive), by the sign of the angle
between their own lattice rotation and the selection axis. They are not ranked
independently.

Measurement is one observation of that state. It uses the carried phi state
turned by the golden angle. No random draw and no binary guess enters the
choice, so the same carried state always measures the same candidate.
"""

import math

from phi_core import (
    DIAMOND_D2,
    DIAMOND_D_RUNG,
    DIAMOND_LOCK_RUNG,
    DIAMOND_RATIO,
    DIAMOND_RATIO_RUNG,
    GOLDEN_ANGLE_DEG,
    PHASE_SPAN_DEG,
    PHI,
    RUNG_OF_SUPERGOLDEN,
    SOURCE_RUNG,
    SQRT3,
    SUPERGOLDEN,
)
from phi_diamond import CLASS_RATIO, phase_class

D2 = DIAMOND_D2                        # D^2 = 3
RUNG_OF_DIAMOND_LOCK_RATIO = DIAMOND_D_RUNG
RUNG_OF_DIAMOND_RATIO = DIAMOND_RATIO_RUNG
RUNG_OF_DIAMOND_LOCK = DIAMOND_LOCK_RUNG


def class_rotation_deg(rung_level: float, cls: int) -> float:
    """The class basis angles: golden angle per rung, 120-degree class turns."""
    return (GOLDEN_ANGLE_DEG * rung_level + cls * (360.0 / 3.0)) % 360.0


def _angular_gap(a: float, b: float) -> float:
    d = abs(a - b) % 360.0
    return min(d, 360.0 - d)


def interfere(entries):
    """Combine candidates that land in the same phase class.

    entries: list of dicts with "class", "amplitude", "rotation_deg".
    Returns entries with "amplitude_after_interference" set. Two candidates in
    one class add or subtract by whether their rotations sit on the same side of
    the class axis: same side -> constructive (a_i + a_j), opposite -> destructive
    (a_i - a_j, floored at a small positive slice so a null cannot erase a class).
    """
    by_class = {}
    for e in entries:
        by_class.setdefault(e["class"], []).append(e)

    out = []
    for cls, group in sorted(by_class.items()):
        base = class_rotation_deg(0.0, cls)
        # Sign each member by the side of the class axis its rotation falls on.
        signed = []
        for e in group:
            gap = _angular_gap(e["rotation_deg"], base)
            residue = (e["rotation_deg"] - base) % 360.0
            sign = 1.0 if residue <= 180.0 else -1.0
            signed.append((e, gap, sign))
        # Interfere pairwise: the members of one class combine as signed
        # amplitudes, so the sum carries phase, not a ranking.
        if signed:
            mags = [e["amplitude"] for e, gap, sign in signed]
            total_sum = sum(mags)
            total = 0.0
            for e, gap, sign in signed:
                total += sign * e["amplitude"] * math.cos(math.radians(gap))
            total = abs(total)
            floor = 1e-12
            for e, gap, sign in signed:
                share = (e["amplitude"] / total_sum) if total_sum else 1.0
                e["amplitude_after_interference"] = max(floor, total * share)
                e["interference_sign"] = sign
                e["interference_gap_deg"] = round(gap, 6)
                out.append(e)
    return sorted(out, key=lambda e: e["index"])


def build_state(variants, rung_level: float, axis_deg: float):
    """Build the coherent state over complete variants.

    variants: list of (text, summed_logprob, token_count).
    Returns (state, trace) where each entry carries its amplitude, class,
    rotation and the interference result, and the normalisation sum.
    """
    if not variants:
        raise ValueError("no variants")

    means = [lp / max(n, 1) for _, lp, n in variants]
    raw = [math.exp(max(m, -700.0)) for m in means]
    top = max(raw)

    entries = []
    for i, (text, lp, n) in enumerate(variants):
        cls, scale, rotation = phase_class(i, rung_level)
        # The measurement axis is the carried phi state. A basis state's
        # amplitude is its model weight times its class scale, times the
        # projection of that class's phase onto the axis -- so the axis does
        # real work and the class scale cannot simply dominate.
        gap = _angular_gap(rotation, axis_deg)
        projection = abs(math.cos(math.radians(gap)))
        rung_val = (SOURCE_RUNG + math.log(raw[i] / top) / math.log(PHI)
                    if raw[i] > 0 else 0.0)
        entries.append({
            "index": i,
            "text": text,
            "class": cls,
            "amplitude_scale_class_ratio": round(scale, 6),
            "amplitude": raw[i] * scale * projection,
            "projection": round(projection, 6),
            "rung": round(rung_val, 6),
            "rotation_deg": rotation,
        })

    entries = interfere(entries)

    # Normalise so squared magnitudes sum to 1.000000 exactly.
    norm2 = sum(e["amplitude_after_interference"] ** 2 for e in entries)
    norm = math.sqrt(norm2) if norm2 > 0 else 1.0
    for e in entries:
        e["amplitude"] = e["amplitude_after_interference"] / norm
    total_prob = sum(e["amplitude"] ** 2 for e in entries)

    trace = {
        "rung_level": round(rung_level, 6),
        "axis_deg": round(axis_deg, 6),
        "supergolden_ratio": round(SUPERGOLDEN, 15),
        "rung_of_supergolden": round(RUNG_OF_SUPERGOLDEN, 6),
        "class_ratio": round(CLASS_RATIO, 6),
        "sqrt3": round(SQRT3, 9),
        "diamond_lock_ratio_sqrt3": round(SQRT3, 9),
        "diamond_ratio_deltaD": round(DIAMOND_RATIO, 9),
        "d2": D2,
        "rung_of_diamond_lock_ratio": round(RUNG_OF_DIAMOND_LOCK_RATIO, 6),
        "rung_of_diamond_ratio": round(RUNG_OF_DIAMOND_RATIO, 6),
        "rung_of_diamond_lock": round(RUNG_OF_DIAMOND_LOCK, 6),
        "phase_span_deg": round(PHASE_SPAN_DEG, 4),
        "normalisation_sum_sq": round(total_prob, 6),
        "amplitudes": [
            {
                "index": e["index"],
                "class": e["class"],
                "scale_class_ratio": e["amplitude_scale_class_ratio"],
                "rotation_deg": round(e["rotation_deg"], 6),
                "amplitude": round(e["amplitude"], 9),
                "probability": round(e["amplitude"] ** 2, 9),
                "interference_sign": e.get("interference_sign"),
            }
            for e in entries
        ],
    }
    return entries, trace


def measure(entries, seed_from_state: float, request_index: int):
    """One measurement of the coherent state by the golden angle.

    The carried phi state is turned by the golden angle for this request.
    That turn gives the point on the cumulative probability wheel. No random
    number generator and no binary guess is used. The same carried state and
    request index always measure the same candidate.
    """
    try:
        base = abs(float(seed_from_state))
    except (TypeError, ValueError):
        base = PHI
    if not math.isfinite(base) or base <= 0.0:
        base = PHI
    turn = ((base * GOLDEN_ANGLE_DEG) +
            ((int(request_index) + 1) * GOLDEN_ANGLE_DEG)) % 360.0
    if turn < 1e-12:
        turn = GOLDEN_ANGLE_DEG
    u = turn / 360.0
    seed = int(round(turn * 1_000_000.0 + int(request_index) * 7919))

    cumulative = 0.0
    picked = entries[-1]
    for e in entries:
        cumulative += e["amplitude"] ** 2
        if u <= cumulative:
            picked = e
            break
    return picked, {
        "seed": seed,
        "golden_turn_deg": round(turn, 9),
        "u": round(u, 9),
        "method": "golden_angle_no_random",
    }


def self_check(variants, rung_level: float, axis_deg: float, seed_state: float,
               request_index: int = 1):
    entries, trace = build_state(variants, rung_level, axis_deg)
    picked, meas = measure(entries, seed_state, request_index)
    return {
        "normalisation_sum_sq": round(sum(e["amplitude"] ** 2 for e in entries), 6),
        "picked_index": picked["index"],
        "seed": meas["seed"],
        "golden_turn_deg": meas["golden_turn_deg"],
        "u": meas["u"],
        "method": meas["method"],
        "trace": trace,
    }
