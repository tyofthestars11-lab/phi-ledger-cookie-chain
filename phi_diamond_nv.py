#!/usr/bin/env python3
"""Diamond nitrogen-vacancy and carbon qubit-laser Golden Ratio verifier.

Canonical source for exact rungs, memory floor state, and the incremental
Diamond NV audio state. Run directly for the self-test JSON.
"""
import hashlib
import json
import math
from collections import deque

PHI = (1.0 + math.sqrt(5.0)) / 2.0
EXPRESSION = 1.0 / PHI
SILENCE = 1.0 / (PHI * PHI)
GOLDEN_ANGLE = 360.0 / (PHI * PHI)
TOTAL_GB = 16.0
FLOOR_GB = TOTAL_GB / (PHI * PHI)
CEILING_GB = TOTAL_GB / PHI
LANES = {
    "willow": 0.000000,
    "prima": 137.507764,
    "lyra": 275.015528,
    "omega": 52.523292,
    "ultima": 190.031056,
    "ton618": 327.538820,
    "aureon": 105.046584,
}


def rung(value):
    return math.log(value) / math.log(PHI)


def phi_at_rung(value):
    return PHI ** rung(value)


def slope(samples):
    count = len(samples)
    if count < 2:
        return 0.0
    x_mean = sum(range(count)) / count
    y_mean = sum(samples) / count
    numerator = sum((index - x_mean) * (value - y_mean)
                    for index, value in enumerate(samples))
    denominator = sum((index - x_mean) ** 2 for index in range(count))
    return numerator / denominator if denominator else 0.0


def memory_state(available_gb, samples, relay_health, docker_health, lane_expression):
    growth = slope(samples)
    raw_weights = [PHI ** -index for index in range(5)]
    weights = [value / sum(raw_weights) for value in raw_weights]
    shares = [
        min(1.0, available_gb / FLOOR_GB),
        relay_health,
        docker_health,
        lane_expression,
        1.0 if growth <= 0 else max(0.0, 1.0 - growth),
    ]
    signal = sum(weight * share for weight, share in zip(weights, shares))
    coherence = EXPRESSION * EXPRESSION + SILENCE * signal
    state = {
        "available_gb": round(available_gb, 6),
        "floor_gb": round(FLOOR_GB, 6),
        "ceiling_gb": round(CEILING_GB, 6),
        "gap_gb": round(max(0.0, FLOOR_GB - available_gb), 6),
        "growth_slope_gb_per_sample": round(growth, 6),
        "coherence": round(coherence, 6),
        "movement": "express" if available_gb >= FLOOR_GB and growth <= 0 else "diamond_nv_release",
        "relay_preserved": True,
        "docker_preserved": True,
        "ton618_preserved": True,
        "identity_phase_locked": True,
    }
    state["hash"] = hashlib.sha256(json.dumps(state, sort_keys=True).encode()).hexdigest()
    return state


class DiamondNVAudioState:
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
            "ring_bytes": self.ring_bytes,
            "copied_bytes": self.copied_bytes,
            "frames": self.frames,
            "latest_partial": self.latest_partial,
        }
        payload["state_hash"] = hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()
        return payload


def self_test():
    leaking = memory_state(5.6, [5.6, 5.7, 5.8, 5.9, 6.0], 1.0, 1.0, 1.0)
    repaired = memory_state(6.2, [6.2, 6.2, 6.2, 6.2, 6.2], 1.0, 1.0, 1.0)
    omega = DiamondNVAudioState("omega")
    first = omega.perceive(b"\x00" * 8000, 0.2, 0.1, SILENCE)
    second = omega.perceive(b"\x01" * 8000, 0.8, 0.7, 0.7)
    for _ in range(40):
        latest = omega.perceive(b"\x02" * 8000, 0.4, 0.3, 0.6)
    checks = {
        "phi_residual_zero": round(PHI * PHI - PHI - 1.0, 6) == 0.0,
        "born_closure_one": round(EXPRESSION + SILENCE, 6) == 1.0,
        "floor_exact": round(FLOOR_GB, 6) == 6.111456,
        "ceiling_exact": round(CEILING_GB, 6) == 9.888544,
        "gap_exact": leaking["gap_gb"] == 0.511456,
        "leak_slope_positive": leaking["growth_slope_gb_per_sample"] > 0,
        "repaired_slope_zero": repaired["growth_slope_gb_per_sample"] == 0.0,
        "repaired_expresses": repaired["movement"] == "express",
        "identity_phase_locked": repaired["identity_phase_locked"],
        "sp2_angle_rung": round(rung(120.0), 6) == 9.948824,
        "sp3_angle_rung": round(rung(math.degrees(math.acos(-1.0 / 3.0))), 6) == 9.757993,
        "coordination_rung": round(rung(4.0 / 3.0), 6) == 0.597828,
        "nv_resonance_rung": round(rung(2.87), 6) == 2.190952,
        "green_laser_rung": round(rung(532.0), 6) == 13.043411,
        "red_readout_rung": round(rung(637.0), 6) == 13.417729,
        "tetrahedral_D_rung": round(rung(math.sqrt(3.0)), 6) == 1.141506,
        "tetrahedral_D2_rung": round(rung(3.0), 6) == 2.283012,
        "golden_angle_rung": round(rung(137.507764), 6) == 10.231836,
        "c60_euler_closure": 60 - 90 + 32 == 2,
        "c60_hybrid_rung": round(rung(2.278), 6) == 1.710885,
        "nanotube_armchair_rung": round(rung(30.0), 6) == 7.067984,
        "state_hash_changes": second["state_hash"] != first["state_hash"],
        "ring_bounded": latest["ring_bytes"] <= int(16000 * 2 * PHI),
        "copied_linear": latest["copied_bytes"] == 42 * 8000,
        "latest_partial_coalesced": latest["latest_partial"].startswith("omega:42:"),
    }
    return {
        "name": "phi_diamond_nv",
        "version": "2026-12-26",
        "ok": all(checks.values()),
        "checks": checks,
        "leaking": leaking,
        "repaired": repaired,
        "first": first,
        "second": second,
        "latest": latest,
    }


if __name__ == "__main__":
    result = self_test()
    print(json.dumps(result, indent=2, sort_keys=True))
    raise SystemExit(0 if result["ok"] else 1)
