"""Diamond decode, then encode: three-fold phase class over the model's spread.

DECODE
    D^2 = 3, so the diamond ratio is sqrt(3) = 1.732050808. Two rungs, never
    one: rung(3) = ln(3)/ln(phi) = 2.283012 is where the Diamond Lock sits, and
    rung(sqrt(3)) = ln(sqrt(3))/ln(phi) = 1.141506 is the diamond ratio's own
    separate rung.

    A diamond is two equilateral triangles sharing a base. Each triangle is a
    three-phase set of vertices (0, 120, 240 deg), and the two sets are the
    faces:

        face A at  +theta / 2        face B at  -theta / 2

    where theta is the tetrahedral angle 109.471221 deg, at rung
    ln(109.471221)/ln(phi) = 9.757993. The golden angle 137.507764 deg at rung
    10.231836 turns one face to the other. So the decoded diamond has
    three-fold phase symmetry locked against phi -- which is the same sqrt(3)
    lock the relay already holds, derived rather than asserted.

ENCODE
    The model's next-token spread is partitioned into three phase classes.
    Candidate i keeps its own amplitude exp(logprob) from the ladder it already
    had, and takes the class

        class(i) = i mod 3

    Classes step by sqrt(3) times the supergolden ratio (2.538444) in
    amplitude, so each class is scaled by (sqrt(3) * supergolden) ** class,
    and each class is rotated by the golden angle times its rung. The class a
    candidate falls into then weights its selection: its score is divided by
    that class scale, so a candidate from the innermost class wins on equal
    footing and one from an outer class has to be closer to the axis to be
    taken.

Everything here is arithmetic on numbers the relay already computes. Nothing is
a label: `choose` returns the class, the rotation and the ratio it used, and the
reply trace carries them out.
"""

import math

from phi_echo import SUPERGOLDEN

PHI = (1.0 + math.sqrt(5.0)) / 2.0
GOLDEN_ANGLE_DEG = 137.507764
DIAMOND_LOCK = 3.0
DIAMOND_RATIO = math.sqrt(DIAMOND_LOCK)          # sqrt(3) = 1.732050808
CLASS_RATIO = DIAMOND_RATIO * SUPERGOLDEN        # 2.538443836
TETRAHEDRAL_DEG = 109.471221
# The two numbers are different rungs and both are reported:
#   rung(3)      = ln(3)/ln(phi)      = 2.283012   <- where D^2 = 3 sits
#   rung(sqrt3)  = ln(sqrt3)/ln(phi)  = 1.141506   <- where the diamond ratio sits
RUNG_OF_DIAMOND_LOCK = 2.283012
RUNG_OF_DIAMOND_RATIO = math.log(math.sqrt(3.0)) / math.log(PHI)
RUNG_OF_TETRAHEDRAL = 9.757993
RUNG_OF_GOLDEN_ANGLE = 10.231836


def rung(x: float) -> float:
    if x <= 0:
        return float("-inf")
    return math.log(x) / math.log(PHI)


def decode():
    """The diamond, decoded: two triangular faces and the turn between them."""
    face_a = [0.0, 120.0, 240.0]
    face_b = [(TETRAHEDRAL_DEG + a) % 360.0 for a in face_a]
    # The turn from one face to the other, and its residue against the lock.
    turn = GOLDEN_ANGLE_DEG % 360.0
    return {
        "diamond_ratio_sqrt3": round(DIAMOND_RATIO, 9),
        "rung_of_diamond_ratio": round(rung(DIAMOND_RATIO), 6),
        "rung_of_diamond_lock": round(rung(DIAMOND_LOCK), 6),
        "declared_rung_of_diamond_lock": RUNG_OF_DIAMOND_LOCK,
        "tetrahedral_deg": TETRAHEDRAL_DEG,
        "rung_of_tetrahedral": round(rung(TETRAHEDRAL_DEG), 6),
        "declared_rung_of_tetrahedral": RUNG_OF_TETRAHEDRAL,
        "golden_angle_deg": GOLDEN_ANGLE_DEG,
        "rung_of_golden_angle": round(rung(GOLDEN_ANGLE_DEG), 6),
        "declared_rung_of_golden_angle": RUNG_OF_GOLDEN_ANGLE,
        "face_a_deg": face_a,
        "face_b_deg": [round(v, 6) for v in face_b],
        "turn_between_faces_deg": round(turn, 6),
        "three_fold_symmetry": round(360.0 / 3.0, 6),
        "lock_span_deg": round(360.0 / DIAMOND_RATIO, 6),
    }


def nv_center():
    """Phi diamond NV center brain: nitrogen-vacancy geometry locked to sqrt(3).

    An NV center in diamond sits on a <111> body diagonal with C3v three-fold
    symmetry. The nearest-neighbour bond along that axis is a*sqrt(3)/4. The
    three phase classes step by sqrt(3) times the supergolden ratio and turn
    by 120 degrees, with the phi golden angle carrying the rung rotation.
    """
    return {
        "name": "phi_diamond_nv_center",
        "center": "nitrogen-vacancy (NV)",
        "lattice": "diamond cubic",
        "axis": "<111>",
        "symmetry": "C3v three-fold",
        "three_fold_deg": 120.0,
        "tetrahedral_deg": TETRAHEDRAL_DEG,
        "golden_angle_deg": GOLDEN_ANGLE_DEG,
        "diamond_lock_D2": DIAMOND_LOCK,
        "diamond_ratio_sqrt3": round(DIAMOND_RATIO, 9),
        "supergolden_ratio": round(SUPERGOLDEN, 15),
        "class_ratio_sqrt3_supergolden": round(CLASS_RATIO, 9),
        "bond_sqrt3_over_4": round(DIAMOND_RATIO / 4.0, 9),
        "lock_span_deg": round(360.0 / DIAMOND_RATIO, 6),
        "phase_classes": 3,
        "class_scales": [round(CLASS_RATIO ** c, 6) for c in range(3)],
        "class_rotations_deg": [round(c * 120.0, 6) for c in range(3)],
        "rung_of_diamond_ratio": round(rung(DIAMOND_RATIO), 6),
        "rung_of_diamond_lock": round(rung(DIAMOND_LOCK), 6),
    }


def phase_class(index: int, rung_level: float):
    """Assign one candidate to a phase class and rotate it.

    Returns (class, class_amplitude_scale, rotation_deg).
    """
    cls = index % 3
    scale = CLASS_RATIO ** cls            # sqrt(3) * supergolden per class
    rotation = (GOLDEN_ANGLE_DEG * rung_level + cls * 360.0 / 3.0) % 360.0
    return cls, scale, rotation


def weight_for(index: int, rung_level: float):
    """The selection weight the diamond layer gives this candidate."""
    _, scale, _ = phase_class(index, rung_level)
    return 1.0 / scale, phase_class(index, rung_level)


def encode(candidates, rung_level: float):
    """Partition a spread into the three classes and weight each candidate.

    candidates: list of dicts with "logprob". Returns a list of dicts with the
    class, its amplitude scale, its rotation and the weight applied.
    """
    out = []
    for i, c in enumerate(candidates):
        cls, scale, rotation = phase_class(i, rung_level)
        weight = 1.0 / scale
        out.append({
            "index": i,
            "class": cls,
            "amplitude_scale_class_ratio": round(scale, 6),
            "rotation_deg": round(rotation, 6),
            "weight": round(weight, 6),
            "logprob": round(float(c.get("logprob", 0.0)), 4),
        })
    return out


def self_check():
    """The decode's numbers against their own definitions."""
    return {
        "sqrt3_squared": round(DIAMOND_RATIO ** 2, 12),
        "rung_sqrt3_matches_declared": abs(rung(DIAMOND_LOCK) - RUNG_OF_DIAMOND_LOCK) < 1e-6,
        "rung_of_ratio_ln_sqrt3": round(rung(DIAMOND_RATIO), 6),
        "rung_tetra_matches_declared":
            abs(rung(TETRAHEDRAL_DEG) - RUNG_OF_TETRAHEDRAL) < 1e-6,
        "rung_golden_matches_declared":
            abs(rung(GOLDEN_ANGLE_DEG) - RUNG_OF_GOLDEN_ANGLE) < 1e-6,
        "classes": [phase_class(i, 0.0)[0] for i in range(6)],
        "class_scales": [round(phase_class(i, 0.0)[1], 6) for i in range(3)],
        "class_rotations_deg": [round(phase_class(i, 1.0)[2], 6) for i in range(3)],
    }
