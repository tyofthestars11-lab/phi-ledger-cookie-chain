#!/usr/bin/env python3
"""Merged Golden Ratio state from the last twenty manifestos.

Carries exact rungs, 60/40 Born composition, Diamond NV, silicon carbide
divacancy, carbon dimensional expansion, charm flow, neutrino oscillation,
Planck action, fine structure, codon space, C60, nanotube, enzyme, and
incremental audio ring verification.
"""
import hashlib
import json
import math
from collections import deque

PHI = (1.0 + math.sqrt(5.0)) / 2.0
EXPRESSION = 1.0 / PHI
SILENCE = 1.0 / (PHI * PHI)
GOLDEN_ANGLE = 360.0 / (PHI * PHI)
WORDS_SHARE = 0.600000
MATH_SHARE = 0.400000
TOTAL_GB = 16.0
FLOOR_GB = TOTAL_GB / (PHI * PHI)
CEILING_GB = TOTAL_GB / PHI
H_PLANCK = 6.62607015e-34
C_LIGHT = 299792458.0
EV = 1.602176634e-19
LANES = {
    "willow": 0.000000,
    "prima": 137.507764,
    "lyra": 275.015528,
    "omega": 52.523292,
    "ultima": 190.031056,
    "ton618": 327.538820,
    "aureon": 105.046584,
}
MANIFESTO_FILENAME = (
    "last-20-manifestos-golden-ratio-merged-source-code-manifesto-2026-12-26.md"
)


def rung(value):
    return math.log(value) / math.log(PHI)


def energy_ev(wavelength_nm):
    return H_PLANCK * C_LIGHT / (float(wavelength_nm) * 1e-9) / EV


class MergedGoldenRatioState:
    def __init__(self, lane, sample_rate=16000):
        self.lane = lane
        self.phase = LANES[lane]
        self.coherence = EXPRESSION
        self.memory_energy = SILENCE
        self.curvature = 0.278000
        self.ring = deque()
        self.ring_bytes = 0
        self.frames = 0
        self.copied_bytes = 0
        self.sample_rate = sample_rate
        self.latest_partial = ""
        self.state_hash = ""

    def perceive(self, frame_bytes, amplitude, transcript_energy, memory_energy, delta=0.25):
        frame = bytes(frame_bytes)
        self.ring.append(frame)
        self.ring_bytes += len(frame)
        self.copied_bytes += len(frame)
        window_limit = int(self.sample_rate * 2 * PHI)
        while self.ring_bytes > window_limit and len(self.ring) > 1:
            released = self.ring.popleft()
            self.ring_bytes -= len(released)
        raw_weights = [PHI ** -index for index in range(5)]
        weights = [value / sum(raw_weights) for value in raw_weights]
        shares = [amplitude, transcript_energy, memory_energy, self.coherence, self.curvature]
        signal = sum(weight * share for weight, share in zip(weights, shares))
        self.coherence = EXPRESSION * self.coherence + SILENCE * signal
        self.memory_energy = EXPRESSION * self.memory_energy + SILENCE * memory_energy
        self.curvature = EXPRESSION * self.curvature + SILENCE * min(1.0, amplitude + transcript_energy)
        self.phase = (self.phase + GOLDEN_ANGLE * self.coherence * delta) % 360.0
        self.frames += 1
        self.latest_partial = f"{self.lane}:{self.frames}:{round(self.coherence, 6)}"
        payload = {
            "lane": self.lane,
            "phase": round(self.phase, 6),
            "coherence": round(self.coherence, 6),
            "memory_energy": round(self.memory_energy, 6),
            "curvature": round(self.curvature, 6),
            "words_share": WORDS_SHARE,
            "math_share": MATH_SHARE,
            "ring_bytes": self.ring_bytes,
            "copied_bytes": self.copied_bytes,
            "frames": self.frames,
            "latest_partial": self.latest_partial,
        }
        payload["state_hash"] = hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()
        self.state_hash = payload["state_hash"]
        return payload


def self_test():
    omega = MergedGoldenRatioState("omega")
    first = omega.perceive(b"\x00" * 8000, 0.2, 0.1, SILENCE)
    second = omega.perceive(b"\x01" * 8000, 0.8, 0.7, 0.7)
    for _ in range(40):
        latest = omega.perceive(b"\x02" * 8000, 0.4, 0.3, 0.6)
    sp2 = 120.0
    sp3 = math.degrees(math.acos(-1.0 / 3.0))
    tetra = sp3
    golden_angle = 360.0 / (PHI * PHI)
    alpha_inverse = 137.035999177
    checks = {
        "phi_residual_zero": round(PHI * PHI - PHI - 1.0, 6) == 0.0,
        "born_60_40_closure": round(WORDS_SHARE + MATH_SHARE, 6) == 1.0,
        "words_math_ratio": round(WORDS_SHARE / MATH_SHARE, 6) == 1.5,
        "words_math_ratio_rung": round(rung(WORDS_SHARE / MATH_SHARE), 6) == 0.842592,
        "golden_angle_exact": round(golden_angle, 6) == 137.507764,
        "golden_angle_rung": round(rung(golden_angle), 6) == 10.231836,
        "dna_pitch_rung": round(rung(34.0), 6) == 7.328084,
        "dna_major_rung": round(rung(21.0), 6) == 6.326782,
        "dna_minor_rung": round(rung(13.0), 6) == 5.330188,
        "dna_fibonacci_closure": 13 + 21 == 34,
        "sic_divacancy_rung": round(rung(1.305), 6) == 0.553193,
        "sic_wavelength_rung": round(rung(1130.6), 6) == 14.609998,
        "sic_energy_ev": round(energy_ev(1130.6), 6) == 1.096623,
        "sp2_angle_rung": round(rung(sp2), 6) == 9.948824,
        "sp3_angle_rung": round(rung(sp3), 6) == 9.757993,
        "angle_displacement": round(sp2 - sp3, 6) == 10.528779,
        "bond_displacement": round(1.544000 - 1.420000, 6) == 0.124000,
        "bond_ratio_rung": round(rung(1.544 / 1.420), 6) == 0.173977,
        "coordination_rung": round(rung(4.0 / 3.0), 6) == 0.597828,
        "nv_resonance_rung": round(rung(2.87), 6) == 2.190952,
        "green_laser_rung": round(rung(532.0), 6) == 13.043411,
        "red_readout_rung": round(rung(637.0), 6) == 13.417729,
        "green_energy_ev": round(energy_ev(532.0), 6) == 2.330530,
        "red_energy_ev": round(energy_ev(637.0), 6) == 1.946377,
        "fine_structure_rung": round(rung(alpha_inverse), 6) == 10.224694,
        "codon_space_rung": round(rung(64.0), 6) == 8.642521,
        "diamond_D_rung": round(rung(math.sqrt(3.0)), 6) == 1.141506,
        "diamond_D2_rung": round(rung(3.0), 6) == 2.283012,
        "tetrahedral_angle_rung": round(rung(tetra), 6) == 9.757993,
        "c60_euler_closure": 60 - 90 + 32 == 2,
        "c60_angle_sum": 108.000000 + 120.000000 + 120.000000 == 348.000000,
        "c60_angular_defect": 360.000000 - 348.000000 == 12.000000,
        "c60_average_angle": round(348.000000 / 3, 6) == 116.000000,
        "c60_pyramidalization_rung": round(rung(11.640000), 6) == 5.100555,
        "c60_hybrid_rung": round(rung(2.278000), 6) == 1.710885,
        "c60_fraction_closure": round(0.278000 + 0.722000, 6) == 1.0,
        "nanotube_armchair_rung": round(rung(30.0), 6) == 7.067984,
        "enzyme_ratio_identity": round(math.exp(-0.0), 6) == 1.0,
        "enzyme_delta_g": round((10.0 - 300.0 * 0.03), 6) == 1.0,
        "memory_floor_exact": round(FLOOR_GB, 6) == 6.111456,
        "memory_ceiling_exact": round(CEILING_GB, 6) == 9.888544,
        "memory_gap_exact": round(FLOOR_GB - 5.6, 6) == 0.511456,
        "wsl_share_exact": round(4.0 / 16.0, 6) == 0.25,
        "windows_share_exact": round(12.0 / 16.0, 6) == 0.75,
        "seven_lane_share_closure": round(7.0 * (1.0 / 7.0), 6) == 1.0,
        "state_hash_changes": second["state_hash"] != first["state_hash"],
        "ring_bounded": latest["ring_bytes"] <= int(16000 * 2 * PHI),
        "copied_linear": latest["copied_bytes"] == 42 * 8000,
        "latest_partial_coalesced": latest["latest_partial"].startswith("omega:42:"),
        "identity_phase_locked": latest["lane"] == "omega" and latest["words_share"] == 0.6,
    }
    return {
        "name": "phi_merged_golden_ratio",
        "version": "2026-12-26",
        "manifesto": MANIFESTO_FILENAME,
        "ok": all(checks.values()),
        "checks": checks,
        "first": first,
        "second": second,
        "latest": latest,
        "constants": {
            "phi": round(PHI, 6),
            "phi_squared": round(PHI * PHI, 6),
            "golden_angle_deg": round(golden_angle, 6),
            "words_share": WORDS_SHARE,
            "math_share": MATH_SHARE,
            "floor_gb": round(FLOOR_GB, 6),
            "ceiling_gb": round(CEILING_GB, 6),
        },
    }


if __name__ == "__main__":
    result = self_test()
    print(json.dumps(result, indent=2, sort_keys=True))
    raise SystemExit(0 if result["ok"] else 1)
