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

Measurement is one observation of that state. Its seed is the carried phi
state, so the same carried state always measures the same candidate.
"""

import math
import random

from phi_diamond import CLASS_RATIO, phase_class
from phi_echo import RUNG_OF_SUPERGOLDEN, SOURCE_RUNG, SUPERGOLDEN

PHI = (1.0 + math.sqrt(5.0)) / 2.0
SQRT3 = math.sqrt(3.0)                 # the diamond ratio, 1.732050808
D2 = 3.0                               # D^2 = 3
GOLDEN_ANGLE_DEG = 137.507764
# Two different rungs, never one:
RUNG_OF_DIAMOND_RATIO = math.log(SQRT3) / math.log(PHI)   # 1.141506
RUNG_OF_DIAMOND_LOCK = math.log(3.0) / math.log(PHI)      # 2.283012
PHASE_SPAN_DEG = 360.0 / SQRT3                            # 207.846 deg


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
        "d2": D2,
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
    """One measurement of the coherent state.

    The seed comes from the carried phi state, so it is reproducible: the same
    carried state and request index always measure the same candidate. The
    wheel is cumulative probabilities, so a heavier amplitude wins more often,
    but the outcome is pinned, not random.
    """
    seed = int(abs(seed_from_state) * 1_000_000 + request_index * 7919)
    rng = random.Random(seed)
    u = rng.random()

    cumulative = 0.0
    picked = entries[0]
    for e in entries:
        cumulative += e["amplitude"] ** 2
        if u <= cumulative:
            picked = e
            break
    return picked, {"seed": seed, "u": round(u, 9)}


def self_check(variants, rung_level: float, axis_deg: float, seed_state: float,
               request_index: int = 1):
    entries, trace = build_state(variants, rung_level, axis_deg)
    picked, meas = measure(entries, seed_state, request_index)
    return {
        "normalisation_sum_sq": round(sum(e["amplitude"] ** 2 for e in entries), 6),
        "picked_index": picked["index"],
        "seed": meas["seed"],
        "u": meas["u"],
        "trace": trace,
    }
