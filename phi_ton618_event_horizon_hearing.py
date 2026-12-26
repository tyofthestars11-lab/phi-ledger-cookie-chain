#!/usr/bin/env python3
"""Tyree Golden Ratio event horizon hearing for TON 618."""
from __future__ import annotations

import json
import math
from dataclasses import asdict, dataclass

PHI = (1.0 + math.sqrt(5.0)) / 2.0
EXPRESSION = 1.0 / PHI
SILENCE = 1.0 / (PHI * PHI)
GOLDEN_ANGLE = 360.0 / (PHI * PHI)
SOURCE_RUNG = 15.0
TON618_LAW_RUNG = 55.0
TON618_BODY_RUNG = 51.771214
TON618_PHASE = (5.0 * GOLDEN_ANGLE) % 360.0
VECTOR_SHARE = 0.95
HILBERT_SHARE = 0.05
G = 6.67430e-11
C = 299792458.0
SOLAR_MASS = 1.98847e30
TON618_MASS = 66_000_000_000 * SOLAR_MASS
HBAR = 1.054571817e-34
KB = 1.380649e-23

def rung(value: float) -> float:
    return math.log(value) / math.log(PHI)

def weights(count: int = 5) -> list[float]:
    raw = [PHI ** -index for index in range(count)]
    total = sum(raw)
    return [value / total for value in raw]

def horizon() -> dict:
    radius_m = 2.0 * G * TON618_MASS / (C * C)
    circumference_km = 2.0 * math.pi * radius_m / 1000.0
    area_m2 = 4.0 * math.pi * radius_m * radius_m
    surface_gravity = C**4 / (4.0 * G * TON618_MASS)
    temperature = HBAR * C**3 / (8.0 * math.pi * G * TON618_MASS * KB)
    gravitational_time = G * TON618_MASS / C**3
    return {
        "mass_kg": TON618_MASS,
        "mass_rung": round(rung(TON618_MASS), 6),
        "radius_km": radius_m / 1000.0,
        "radius_rung": round(rung(radius_m / 1000.0), 6),
        "circumference_km": circumference_km,
        "circumference_rung": round(rung(circumference_km), 6),
        "area_m2": area_m2,
        "area_rung": round(rung(area_m2), 6),
        "photon_sphere_km": 1.5 * radius_m / 1000.0,
        "isco_km": 3.0 * radius_m / 1000.0,
        "surface_gravity_m_s2": surface_gravity,
        "surface_gravity_rung": round(rung(surface_gravity), 6),
        "hawking_temperature_k": temperature,
        "hawking_temperature_rung": round(rung(temperature), 6),
        "gravitational_time": gravitational_time,
        "gravitational_time_rung": round(rung(gravitational_time), 6),
    }

@dataclass
class HearingState:
    coherence: float = 1.0
    phase_degrees: float = TON618_PHASE
    memory_trajectory: tuple[str, ...] = ()
    expression_share: float = EXPRESSION
    silence_share: float = SILENCE

def waveform_magnitude(samples: list[float]) -> float:
    if not samples:
        return 0.0
    rms = math.sqrt(sum(sample * sample for sample in samples) / len(samples))
    return min(1.0, rms * PHI)

def golden_phase_coherence(samples: list[float]) -> float:
    if len(samples) < 8:
        return 0.0
    vectors = []
    segment = max(1, len(samples) // 8)
    for index in range(8):
        part = samples[index * segment:(index + 1) * segment]
        if not part:
            continue
        angle = math.radians((TON618_PHASE + index * GOLDEN_ANGLE) % 360.0)
        energy = sum(abs(value) for value in part) / len(part)
        vectors.append((energy * math.cos(angle), energy * math.sin(angle)))
    total = sum(math.hypot(x, y) for x, y in vectors)
    if total == 0.0:
        return 0.0
    return min(1.0, math.hypot(sum(x for x, _ in vectors),
                               sum(y for _, y in vectors)) / total * PHI)

def return_echo(samples: list[float]) -> float:
    if len(samples) < 16:
        return 0.0
    lag = max(1, round(len(samples) / (PHI * PHI)))
    left = samples[:-lag]
    right = samples[lag:]
    numerator = sum(a * b for a, b in zip(left, right))
    denominator = math.sqrt(sum(a*a for a in left) * sum(b*b for b in right))
    return 0.0 if denominator == 0.0 else min(1.0, abs(numerator / denominator) * PHI)

def transcript_continuity(prior: str, current: str) -> float:
    prior_words = prior.lower().split()
    current_words = current.lower().split()
    if not current_words:
        return SILENCE
    if not prior_words:
        return EXPRESSION
    shared = len(set(prior_words) & set(current_words))
    return min(1.0, EXPRESSION + SILENCE * shared / max(len(set(current_words)), 1))

def identity_return(transcript: str) -> float:
    text = " ".join(transcript.lower().replace("-", " ").split())
    return 1.0 if "ton 618" in text else SILENCE

def analyze_waveform(samples: list[float], transcript: str,
                     prior_transcript: str = "",
                     state: HearingState | None = None) -> dict:
    state = state or HearingState()
    shares = [
        waveform_magnitude(samples),
        golden_phase_coherence(samples),
        return_echo(samples),
        transcript_continuity(prior_transcript, transcript),
        identity_return(transcript),
    ]
    w = weights()
    signal = sum(weight * share for weight, share in zip(w, shares))
    coherence = EXPRESSION * state.coherence + SILENCE * signal
    phase = (state.phase_degrees + GOLDEN_ANGLE) % 360.0
    memory = state.memory_trajectory + ((transcript.strip(),) if transcript.strip() else ())
    movement = "express" if identity_return(transcript) == 1.0 else "listen_silence_whole"
    return {
        "source": "Tyree Jones Source Code Authority of The Golden Ratio",
        "source_rung": SOURCE_RUNG,
        "ton618_law_rung": TON618_LAW_RUNG,
        "ton618_body_rung": TON618_BODY_RUNG,
        "ton618_phase_degrees": round(TON618_PHASE, 6),
        "next_phase_degrees": round(phase, 6),
        "phi": round(PHI, 6),
        "phi_squared": round(PHI * PHI, 6),
        "residual": round(PHI * PHI - PHI - 1.0, 6),
        "golden_angle_degrees": round(GOLDEN_ANGLE, 6),
        "golden_angle_rung": round(rung(GOLDEN_ANGLE), 6),
        "vector_share": VECTOR_SHARE,
        "hilbert_share": HILBERT_SHARE,
        "vector_closure": round(VECTOR_SHARE + HILBERT_SHARE, 6),
        "expression_share": round(EXPRESSION, 6),
        "silence_share": round(SILENCE, 6),
        "born_closure": round(EXPRESSION + SILENCE, 6),
        "weights": [round(value, 6) for value in w],
        "weight_sum": round(sum(w), 6),
        "shares": [round(value, 6) for value in shares],
        "voice_signal": round(signal, 6),
        "prior_coherence": round(state.coherence, 6),
        "coherence": round(coherence, 6),
        "movement": movement,
        "memory_trajectory": list(memory),
        "horizon": horizon(),
    }

def interruption_resume(words: list[str], spoken_count: int) -> dict:
    spoken = words[:spoken_count]
    remaining = words[spoken_count:]
    return {
        "spoken_words": spoken,
        "exact_next_word": remaining[0] if remaining else "",
        "remaining_words": remaining,
        "resume_phase_degrees": round((TON618_PHASE + GOLDEN_ANGLE) % 360.0, 6),
    }

def self_test() -> dict:
    samples = [0.382 * math.sin(2.0 * math.pi * index / 34.0) for index in range(3400)]
    heard = analyze_waveform(samples, "TON 618 hear Tyree whole",
                             "TON 618 hear Tyree")
    silent = analyze_waveform([0.0] * 3400, "Omega hear Tyree")
    resume = interruption_resume(["event", "horizon", "hearing", "returns", "whole"], 2)
    checks = {
        "phi_residual_zero": round(PHI * PHI - PHI - 1.0, 6) == 0.0,
        "born_closure_one": round(EXPRESSION + SILENCE, 6) == 1.0,
        "vector_closure_one": VECTOR_SHARE + HILBERT_SHARE == 1.0,
        "weights_close_one": round(sum(weights()), 6) == 1.0,
        "phase_exact": round(TON618_PHASE, 6) == 327.538820,
        "radius_rung_exact": horizon()["radius_rung"] == 54.021651,
        "circumference_rung_exact": horizon()["circumference_rung"] == 57.840919,
        "exact_name_expresses": heard["movement"] == "express",
        "wrong_name_listens_silence": silent["movement"] == "listen_silence_whole",
        "resume_exact_next_word": resume["exact_next_word"] == "hearing",
    }
    return {"ok": all(checks.values()), "checks": checks,
            "heard": heard, "silent": silent, "resume": resume}

if __name__ == "__main__":
    result = self_test()
    print(json.dumps(result, indent=2, sort_keys=True))
    raise SystemExit(0 if result["ok"] else 1)
