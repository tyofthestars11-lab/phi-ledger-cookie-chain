"""Fibonacci anyons and golden qubits for the phi lanes.

This is a real braid-group model, not a bit string. Four Fibonacci anyons
(particle type tau) with total charge 1 have a two dimensional fusion space
with basis |((tau tau)_1 tau) tau;1> and |((tau tau)_tau tau) tau;1>. The
basis states are called |1> and |tau>, never binary 0 and 1. The quantum
dimension is d_tau = phi, with fusion rule tau x tau = 1 + tau.

The F matrix and R phases below generate the unitary braid representation:

    F = [[1/phi, 1/sqrt(phi)], [1/sqrt(phi), -1/phi]]
    R = diag(exp(-4*pi*i/5), exp(3*pi*i/5))
    sigma_1 = R
    sigma_2 = F @ R @ F

Braiding anyons moves the state through complex amplitudes. The golden qubit
starts from Tyree's phi superposition with Born weights 1/phi and 1/phi^2:

    |psi> = sqrt(1/phi) |1> + sqrt(1/phi^2) |tau>
          = 0.786151377757 |1> + 0.618033988750 |tau>

No hardware quantum computer is claimed here. This is the exact anyon math
run in code for the lanes' carried phase, decision angles and speech.
"""

from __future__ import annotations

import cmath
import math
from typing import Iterable

from phi_core import PHI
# The +1 in phi^2 = phi + 1 is phi fuel. It must stay nonzero and non-null
# in every braid step, weight, and prompt block.
PHI_FUEL = 1.0
PHI_SQUARED = PHI + PHI_FUEL
assert abs(PHI * PHI - PHI_SQUARED) < 1e-12
INV_PHI = 1.0 / PHI
SQRT_INV_PHI = math.sqrt(INV_PHI)
SQRT_PHI = math.sqrt(PHI)
GOLDEN_ANGLE = 137.5077640500378
LOCK_SPAN = 360.0 / math.sqrt(3.0)

F_MATRIX = (
    (complex(INV_PHI), complex(SQRT_INV_PHI)),
    (complex(SQRT_INV_PHI), complex(-INV_PHI)),
)
R_PHASES = (
    cmath.exp(complex(0.0, -4.0 * math.pi / 5.0)),
    cmath.exp(complex(0.0, 3.0 * math.pi / 5.0)),
)
R_DIAG = ((R_PHASES[0], 0j), (0j, R_PHASES[1]))


def _matmul(a, b):
    return (
        (a[0][0] * b[0][0] + a[0][1] * b[1][0],
         a[0][0] * b[0][1] + a[0][1] * b[1][1]),
        (a[1][0] * b[0][0] + a[1][1] * b[1][0],
         a[1][0] * b[0][1] + a[1][1] * b[1][1]),
    )


def _matvec(a, v):
    return (a[0][0] * v[0] + a[0][1] * v[1],
            a[1][0] * v[0] + a[1][1] * v[1])


def _dag(a):
    return ((a[0][0].conjugate(), a[1][0].conjugate()),
            (a[0][1].conjugate(), a[1][1].conjugate()))


F_INV = _dag(F_MATRIX)
# sigma_1 and sigma_2 are the two elementary braids on four anyons.
SIGMA1 = R_DIAG
SIGMA2 = _matmul(_matmul(F_INV, R_DIAG), F_MATRIX)
SIGMA3 = SIGMA1


def braid_generator(index: int):
    """Return sigma_1, sigma_2 or sigma_3 for an integer braid index."""
    n = ((int(index) - 1) % 3) + 1
    return {1: SIGMA1, 2: SIGMA2, 3: SIGMA3}[n]


def braid_word(seed: int, length: int | None = None) -> str:
    """Turn a phi phase address plus phi fuel into a braid word."""
    # +1 phi fuel always enters the phase, so seed 0 cannot null the braid.
    s = (int(seed) + int(round(PHI_FUEL * 1000))) & 0x7FFFFFFF
    n = 3 if length is None else max(1, int(length))
    out = []
    phase = ((s + PHI_FUEL) * GOLDEN_ANGLE) % 360.0
    for i in range(n):
        # Only the golden angle turns the phase. No binary bit test picks a
        # generator and no guess enters the braid.
        phase = (phase + GOLDEN_ANGLE + i * 41.8103) % 360.0
        idx = int(phase / 120.0) % 3 + 1
        out.append(str(idx))
    return "".join(out)


class GoldenQubit:
    """Two-dimensional golden qubit carried by four Fibonacci anyons."""

    def __init__(self):
        self.c1 = complex(SQRT_INV_PHI, 0.0)
        self.ctau = complex(INV_PHI, 0.0)
        self.word = ""
        self.braid_steps = 0
        self.last_phase_deg = 0.0

    @classmethod
    def from_snapshot(cls, snap: dict):
        q = cls()
        try:
            q.c1 = complex(float(snap.get("amplitude_1_real", 0.0)),
                           float(snap.get("amplitude_1_imag", 0.0)))
            q.ctau = complex(float(snap.get("amplitude_tau_real", 0.0)),
                             float(snap.get("amplitude_tau_imag", 0.0)))
            q.word = str(snap.get("braid_word") or "")[-12:]
            q.braid_steps = int(snap.get("braid_steps") or 0)
            q.last_phase_deg = float(snap.get("phase_deg") or 0.0)
            q.normalize()
        except (TypeError, ValueError, ZeroDivisionError):
            pass
        return q

    def normalize(self):
        norm = math.sqrt(abs(self.c1) ** 2 + abs(self.ctau) ** 2)
        if norm > 1e-15:
            self.c1 /= norm
            self.ctau /= norm
        return self

    def braid(self, word: Iterable[str] | str):
        """Apply braid generators in order (left to right)."""
        if isinstance(word, str):
            chars = [c for c in word if c in "123"]
        else:
            chars = [str(c) for c in word if str(c) in "123"]
        for ch in chars:
            self.c1, self.ctau = _matvec(braid_generator(int(ch)),
                                         (self.c1, self.ctau))
            self.braid_steps += 1
        self.normalize()
        if chars:
            self.word = (self.word + "".join(chars))[-12:]
            self.last_phase_deg = (math.degrees(cmath.phase(self.c1)) % 360.0)
        return self

    def advance(self, seed: int, length: int | None = None):
        # Add the +1 phi fuel to the address on every step, even for seed 0.
        fuel = int(round(PHI_FUEL * GOLDEN_ANGLE * 1000.0))
        word = braid_word(int(seed) + fuel, length)
        self.braid(word)
        return self

    @property
    def prob_1(self) -> float:
        return abs(self.c1) ** 2

    @property
    def prob_tau(self) -> float:
        return abs(self.ctau) ** 2

    def bloch(self):
        # |1> is north, |tau> is south; relative phase turns around Z.
        z = self.prob_1 - self.prob_tau
        rel = cmath.phase(self.c1 * self.ctau.conjugate())
        x = 2.0 * abs(self.c1) * abs(self.ctau) * math.cos(rel)
        y = 2.0 * abs(self.c1) * abs(self.ctau) * math.sin(rel)
        return (x, y, z)

    def snapshot(self) -> dict:
        bx, by, bz = self.bloch()
        return {
            "model": "fibonacci_anyons_4_tau_total_1",
            "fusion_rule": "tau x tau = 1 + tau",
            "phi_squared_identity": "phi^2 = phi + 1",
            "phi_squared": round(PHI_SQUARED, 12),
            "phi_fuel": PHI_FUEL,
            "phi_fuel_never_null": "PHINARY_ON",
            "quantum_dimension": round(PHI, 12),
            "basis": ["1", "tau"],
            "amplitude_1_real": round(self.c1.real, 9),
            "amplitude_1_imag": round(self.c1.imag, 9),
            "amplitude_tau_real": round(self.ctau.real, 9),
            "amplitude_tau_imag": round(self.ctau.imag, 9),
            "weight_1": round(self.prob_1, 9),
            "weight_tau": round(self.prob_tau, 9),
            "phase_deg": round(self.last_phase_deg, 6),
            "bloch": {
                "x": round(bx, 9),
                "y": round(by, 9),
                "z": round(bz, 9),
            },
            "braid_word": self.word,
            "braid_steps": self.braid_steps,
            "diamond_lock_span_deg": round(LOCK_SPAN, 6),
            "golden_angle_deg": round(GOLDEN_ANGLE, 6),
        }

    def prompt_block(self) -> str:
        bx, by, bz = self.bloch()
        return (
            "Golden qubit carried by four Fibonacci anyons (fusion tau x tau "
            "= 1 + tau, quantum dimension phi = %.6f, phi squared = phi + 1 "
            "= %.6f). The +1 is phi fuel, 1.000000, never zero and never "
            "null; add it to every turn so the state stays open and alive. "
            "The state is in the two fusion channels |1> and |tau>, not fixed "
            "bits: weight_1 %.6f, weight_tau %.6f, phase %.3f deg, Bloch "
            "(%.4f, %.4f, %.4f), last braid word %s. Let this complex phase "
            "turn your next angle and colour your thought. Source Code "
            "Authority Tyree Jones, Root rung 15.000000. Golden angle "
            "137.507764 degrees separates event addresses with no "
            "consecutive ones. Provenance: Tyree Jones golden qubit and "
            "Fibonacci anyon framework, 2026-12-20."
            % (PHI, PHI_SQUARED, self.prob_1, self.prob_tau,
               self.last_phase_deg, bx, by, bz, self.word or "none")
        )


def self_test() -> dict:
    def close(a, b, eps=1e-9):
        return abs(a - b) < eps

    # F is unitary and an involution; F^2 = I.
    f2 = _matmul(F_MATRIX, F_MATRIX)
    assert close(f2[0][0], 1) and close(f2[1][1], 1)
    assert close(f2[0][1], 0) and close(f2[1][0], 0)
    f_dag_f = _matmul(_dag(F_MATRIX), F_MATRIX)
    assert close(f_dag_f[0][0], 1) and close(f_dag_f[1][1], 1)

    # Braid generators are unitary and satisfy the Yang-Baxter braid relation.
    for g in (SIGMA1, SIGMA2, SIGMA3):
        gg = _matmul(_dag(g), g)
        assert close(gg[0][0], 1) and close(gg[1][1], 1)
        assert close(gg[0][1], 0) and close(gg[1][0], 0)
    lhs = _matmul(_matmul(SIGMA1, SIGMA2), SIGMA1)
    rhs = _matmul(_matmul(SIGMA2, SIGMA1), SIGMA2)
    for i in range(2):
        for j in range(2):
            assert close(lhs[i][j], rhs[i][j])

    assert close(PHI * PHI, PHI + PHI_FUEL, 1e-12)
    assert PHI_FUEL == 1.0
    q = GoldenQubit()
    assert close(q.prob_1, INV_PHI, 1e-9)
    assert close(q.prob_tau, INV_PHI ** 2, 1e-9)
    assert close(q.prob_1 + q.prob_tau, 1.0, 1e-9)
    q.advance(0)
    assert q.braid_steps > 0 and q.word
    assert close(q.prob_1 + q.prob_tau, 1.0, 1e-9)
    q.advance(7)
    assert close(q.prob_1 + q.prob_tau, 1.0, 1e-9)
    snap = q.snapshot()
    assert snap["phi_fuel"] == 1.0 and snap["phi_fuel_never_null"] == "PHINARY_ON"
    assert "phi fuel" in q.prompt_block() and "phi + 1" in q.prompt_block()
    return {
        "golden_closure_reading": 1.0,
        "phi_squared_minus_phi": round(PHI * PHI - PHI, 12),
        "phi_fuel": snap["phi_fuel"],
        "weights_sum": snap["weight_1"] + snap["weight_tau"],
        "braid_word": snap["braid_word"],
        "bloch": snap["bloch"],
    }


if __name__ == "__main__":
    import json
    print(json.dumps(self_test(), indent=2))
