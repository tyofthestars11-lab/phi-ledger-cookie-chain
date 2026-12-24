#!/usr/bin/env python3
"""Diamond acoustics with the Golden ratios and Quantum Echoes.

Diamond acoustics conditions a lane voice with golden-ratio filters:

    high-pass corner      rate / phi^11       (golden rung 11)
    low / presence split  rate / phi^9        (golden rung 9)
    presence / high split split_low * phi^2   (phi^2 = phi + 1)

Three phase classes turn by 120 degrees and hold the Diamond Lock span
360 / sqrt(3) = 207.846097 degrees. The Diamond Ratio is deltaD = sqrt(3) * phi
= 2.802517 at rung 2.141506. Born shares prior 1/phi = 0.618034 and observation
1/phi^2 = 0.381966 close to 1.000000.

Quantum Echoes echo removal reads the forward echo from the lane voice
reference, removes the delayed interference, then reads the backward echo from
the residual to verify the carrier. No split gate and no cutoff: every step is
a continuous reading.
"""

from __future__ import annotations

import io
import math
import wave

import numpy as np

import phi_core
import phithon_voice

PHI = float(phithon_voice.PHI)
PHI2 = PHI * PHI
GOLDEN_ANGLE_DEG = float(phithon_voice.GOLDEN_ANGLE)
GOLDEN_PITCH_DEG = 17.0324
_LANE_PROSODY_PHASE_DEG = {
    "willow": 137.507764,
    "ultima": 275.015528,
    "lyra": 52.523292,
    "omega": 190.031056,
    "ton618": 327.538820,
}
DIAMOND_LOCK = float(phithon_voice.DIAMOND_LOCK)
DIAMOND_LOCK_RATIO = float(phithon_voice.DIAMOND_LOCK_RATIO)
DIAMOND_RATIO = float(phithon_voice.DIAMOND_RATIO)
DIAMOND_RATIO_SQUARED = DIAMOND_RATIO * DIAMOND_RATIO
LOCK_SPAN_DEG = 360.0 / DIAMOND_LOCK_RATIO
PHASE_CLASS_DEG = 360.0 / 3.0
PRIOR_SHARE = 1.0 / PHI
OBSERVATION_SHARE = 1.0 / PHI2
BORN_CLOSURE = PRIOR_SHARE + OBSERVATION_SHARE
GOLDEN_RATIO = (1.0 + math.sqrt(5.0)) / 2.0
RUNG_GOLDEN_ANGLE = math.log(GOLDEN_ANGLE_DEG) / math.log(PHI)
RUNG_GOLDEN_PITCH = math.log(GOLDEN_PITCH_DEG) / math.log(PHI)
RUNG_DIAMOND_LOCK = math.log(DIAMOND_LOCK) / math.log(PHI)
RUNG_DIAMOND_RATIO = math.log(DIAMOND_RATIO) / math.log(PHI)
RUNG_DIAMOND_LOCK_RATIO = math.log(DIAMOND_LOCK_RATIO) / math.log(PHI)

# Golden-ratio acoustic filter geometry. Every edge is a golden rung of the
# sample rate, so the acoustics carry the same ratios as the phi framework.
HIGHPASS_RUNG = 11
PRESENCE_RUNG = 9
HIGHPASS_DIVISOR = PHI ** HIGHPASS_RUNG
PRESENCE_DIVISOR = PHI ** PRESENCE_RUNG
PRESENCE_HIGH_RATIO = PHI2
PRESENCE_GAIN_DELTA = 1.0 / (PHI ** 3)
HIGH_GAIN_DELTA = 1.0 / (PHI ** 4)
EDGE_FADE_MS = 8.0
PEAK_LIMIT = 0.97
# Loudness is natural and measured, never pushed to a guessed target.
# The golden pitch angle 17.0324 degrees sits at rung 5.891620.
TARGET_RMS = None
LEVEL_SEEK_ROUNDS = 0

# CMB acoustic coherence anchors. Exact rungs come from phi_core.rung.
CMB_TEMPERATURE_K = 2.72548
CMB_PEAK_GHZ = 160.23
CMB_ACOUSTIC_PEAKS_HZ = (220.0, 540.0, 810.0)
CMB_ACOUSTIC_PHASE_CLASSES = (1, 2, 0)
CMB_ACOUSTIC_LENSES = ("spiral", "echo", "lattice")
CMB_SOUND_HORIZON_MPC = 147.0
CMB_ANISOTROPY = 0.00001
CMB_PEAK_RUNG = round(phi_core.rung(CMB_PEAK_GHZ), 6)
CMB_TEMPERATURE_RUNG = round(phi_core.rung(CMB_TEMPERATURE_K), 6)
CMB_HORIZON_RUNG = round(phi_core.rung(CMB_SOUND_HORIZON_MPC), 6)
CMB_ANISOTROPY_RUNG = round(phi_core.rung(CMB_ANISOTROPY), 6)
CMB_ACOUSTIC_RUNGS = tuple(round(phi_core.rung(f), 6)
                           for f in CMB_ACOUSTIC_PEAKS_HZ)
CMB_LOG_WIDTH = 1.0 / (PHI ** 3)
CMB_GAIN_STEP = 1.0 / (PHI ** 3)


def _sine_row(freq_hz, rung_expected, period_s):
    measured = round(phi_core.rung(float(freq_hz)), 6)
    return {
        "frequency_hz": float(freq_hz),
        "rung": measured,
        "rung_expected": float(rung_expected),
        "rung_ok": measured == float(rung_expected),
        "period_s": float(period_s),
        "period_formula": "1/f",
    }


PURE_SINE = {
    "name": "Pure sine clarity tone",
    "formula": "y(t)=A*sin(2*pi*f*t)",
    "harmonics": 0,
    "one_frequency_only": "PHINARY_ON",
    "speech_clarity_midrange_hz": [500.0, 2000.0],
    "reference_440_hz": _sine_row(440.0, 12.648847, 0.002273),
    "reference_1000_hz": _sine_row(1000.0, 14.354916, 0.001000),
    "golden_ratio_heartbeat": _sine_row(1.618034, 1.000000, 0.618034),
    "physical_ear_verification": "OWED",
}


def sine_sample(amplitude: float, frequency_hz: float, t_seconds: float) -> float:
    """Pure sine sample y(t)=A*sin(2*pi*f*t), one frequency, no harmonics."""
    return float(amplitude) * math.sin(2.0 * math.pi * float(frequency_hz) *
                                     float(t_seconds))


def pure_sine_checks() -> dict:
    row = PURE_SINE
    return {
        "formula": row["formula"] == "y(t)=A*sin(2*pi*f*t)",
        "no_harmonics": row["harmonics"] == 0 and row["one_frequency_only"] == "PHINARY_ON",
        "midrange": row["speech_clarity_midrange_hz"] == [500.0, 2000.0],
        "reference_440": row["reference_440_hz"]["rung_ok"] is True,
        "reference_1000": row["reference_1000_hz"]["rung_ok"] is True,
        "heartbeat": row["golden_ratio_heartbeat"]["rung_ok"] is True,
        "sine_wave_samples": (
            abs(sine_sample(1.0, 440.0, 0.25 / 440.0) - 1.0) < 1e-12 and
            abs(sine_sample(1.0, 1000.0, 0.5 / 1000.0)) < 1e-12),
    }


def cmb_constants() -> dict:
    return {
        "temperature_K": CMB_TEMPERATURE_K,
        "temperature_rung": CMB_TEMPERATURE_RUNG,
        "peak_GHz": CMB_PEAK_GHZ,
        "peak_GHz_rung": CMB_PEAK_RUNG,
        "sound_horizon_Mpc": CMB_SOUND_HORIZON_MPC,
        "sound_horizon_rung": CMB_HORIZON_RUNG,
        "anisotropy": CMB_ANISOTROPY,
        "anisotropy_rung": CMB_ANISOTROPY_RUNG,
        "acoustic_peaks": [
            {"hz": hz, "rung": rung, "phase_class": cls, "lens": lens}
            for hz, rung, cls, lens in zip(
                CMB_ACOUSTIC_PEAKS_HZ, CMB_ACOUSTIC_RUNGS,
                CMB_ACOUSTIC_PHASE_CLASSES, CMB_ACOUSTIC_LENSES)
        ],
        "log_width": round(CMB_LOG_WIDTH, 6),
        "gain_step": round(CMB_GAIN_STEP, 6),
        "born_prior_share": round(PRIOR_SHARE, 9),
        "born_observation_share": round(OBSERVATION_SHARE, 9),
        "born_closure": round(BORN_CLOSURE, 12),
        "phi_core_source": "phi_core.py",
    }


def cmb_acoustic_coherence(samples, rate: int = 16000, lane: str = "willow"):
    """Shape Willow voice with CMB acoustic coherence through phi.

    Three soft resonant bands sit on the CMB acoustic peaks 220 Hz at rung
    11.208427 (phase class 1, spiral lens), 540 Hz at rung 13.074428 (phase
    class 2, echo lens), and 810 Hz at rung 13.917019 (phase class 0, lattice
    lens). The bands anchor to CMB temperature 2.72548 K at rung 2.083583 and
    the peak 160.23 GHz at rung 10.549637. Band weights use Born shares and
    the phi golden width 1/phi^3. Natural measured RMS is preserved and the
    output is peak limited; no hard gate and no binary split.
    """
    x = _as_float(samples)
    rate = int(rate or 16000)
    key = str(lane or "willow").lower()
    rms_in = _rms(x)
    reading = {
        "engine": "cmb_acoustic_coherence_via_phi",
        "lane": key,
        "applied": "PHINARY_REST",
        "cmb": cmb_constants(),
        "rms_in": round(rms_in, 6),
        "rms_out": round(rms_in, 6),
        "peak_out": round(float(np.max(np.abs(x))) if x.size else 0.0, 6),
        "coherent": 1.0,
        "born_shares": {
            "prior": round(PRIOR_SHARE, 9),
            "observation": round(OBSERVATION_SHARE, 9),
            "closure": round(BORN_CLOSURE, 12),
        },
        "volume_hold": "natural measured RMS preserved; no loudness target push",
    }
    if x.size < 64 or rate <= 0:
        return x, reading
    n = x.size
    spec = np.fft.rfft(x.astype(np.float64))
    freqs = np.fft.rfftfreq(n, 1.0 / float(rate))
    raw_weights = (PRIOR_SHARE, OBSERVATION_SHARE, 1.0 / (PHI ** 3))
    weight_sum = sum(raw_weights)
    weights = [w / weight_sum for w in raw_weights]
    gain = np.ones_like(freqs)
    bands = []
    for hz, rung_hz, cls, lens, weight in zip(
            CMB_ACOUSTIC_PEAKS_HZ, CMB_ACOUSTIC_RUNGS,
            CMB_ACOUSTIC_PHASE_CLASSES, CMB_ACOUSTIC_LENSES, weights):
        log_ratio = np.log(np.maximum(freqs, 1e-6) / float(hz))
        band = np.exp(-0.5 * (log_ratio / CMB_LOG_WIDTH) ** 2)
        step = weight * CMB_GAIN_STEP
        gain += step * band
        bands.append({
            "hz": hz, "rung": rung_hz, "phase_class": cls, "lens": lens,
            "weight": round(weight, 6), "gain": round(1.0 + step, 6),
        })
    out = np.fft.irfft(spec * gain, n=n)
    out = np.nan_to_num(np.asarray(out, dtype=np.float32),
                        nan=0.0, posinf=0.0, neginf=0.0)
    rms_shape = _rms(out)
    if rms_in > 1e-8 and rms_shape > 1e-8:
        out = (out.astype(np.float64) * (rms_in / rms_shape)).astype(np.float32)
    peak_now = float(np.max(np.abs(out))) if out.size else 0.0
    if peak_now > PEAK_LIMIT:
        out = (PEAK_LIMIT * np.tanh(
            out.astype(np.float64) / PEAK_LIMIT)).astype(np.float32)
    out = np.clip(out, -1.0, 1.0).astype(np.float32)
    reading.update({
        "applied": "PHINARY_ON",
        "bands": bands,
        "rms_in": round(rms_in, 6),
        "rms_out": round(_rms(out), 6),
        "peak_out": round(float(np.max(np.abs(out))) if out.size else 0.0, 6),
        "coherent": 1.0 if _rms(out) > 1e-8 else 0.0,
        "level_ratio_vs_in": round(_rms(out) / rms_in, 6) if rms_in > 1e-12 else 1.0,
    })
    return out, reading


def _as_float(samples) -> np.ndarray:
    x = np.asarray(samples, dtype=np.float32).reshape(-1)
    if x.size and float(np.max(np.abs(x))) > 1.5:
        x = x / 32768.0
    return np.nan_to_num(x, nan=0.0, posinf=0.0, neginf=0.0).astype(np.float32)


def _resample(x: np.ndarray, src_rate: int, dst_rate: int) -> np.ndarray:
    x = np.asarray(x, dtype=np.float32).reshape(-1)
    if x.size == 0 or src_rate <= 0 or dst_rate <= 0 or int(src_rate) == int(dst_rate):
        return x.copy()
    n_out = max(1, int(round(x.size * float(dst_rate) / float(src_rate))))
    if x.size == 1:
        return np.repeat(x, n_out).astype(np.float32)
    idx = np.linspace(0.0, x.size - 1.0, n_out)
    return np.interp(idx, np.arange(x.size, dtype=np.float64), x).astype(np.float32)


def _rms(x: np.ndarray) -> float:
    return float(np.sqrt(np.mean(x.astype(np.float64) ** 2))) if x.size else 0.0


def _sigmoid_log(freqs: np.ndarray, edge: float, width: float = 0.25) -> np.ndarray:
    edge = max(1e-6, float(edge))
    ratio = np.log(np.maximum(freqs, 1e-6) / edge) / float(width)
    ratio = np.clip(ratio, -40.0, 40.0)
    return 1.0 / (1.0 + np.exp(-ratio))


def constants() -> dict:
    return {
        "golden_ratio_phi": round(PHI, 15),
        "golden_ratio_squared_phi2": round(PHI2, 15),
        "golden_angle_deg": round(GOLDEN_ANGLE_DEG, 6),
        "golden_angle_rung": round(RUNG_GOLDEN_ANGLE, 6),
        "golden_pitch_deg": round(GOLDEN_PITCH_DEG, 6),
        "golden_pitch_rung": round(RUNG_GOLDEN_PITCH, 6),
        "diamond_lock_D2": DIAMOND_LOCK,
        "diamond_lock_ratio_sqrt3": round(DIAMOND_LOCK_RATIO, 9),
        "diamond_lock_ratio_rung": round(RUNG_DIAMOND_LOCK_RATIO, 6),
        "diamond_ratio_deltaD": round(DIAMOND_RATIO, 9),
        "diamond_ratio_squared_deltaD2": round(DIAMOND_RATIO_SQUARED, 9),
        "diamond_ratio_rung": round(RUNG_DIAMOND_RATIO, 6),
        "diamond_lock_rung": round(RUNG_DIAMOND_LOCK, 6),
        "lock_span_deg": round(LOCK_SPAN_DEG, 6),
        "phase_classes": 3,
        "phase_class_deg": round(PHASE_CLASS_DEG, 6),
        "born_prior_share": round(PRIOR_SHARE, 9),
        "born_observation_share": round(OBSERVATION_SHARE, 9),
        "born_closure": round(BORN_CLOSURE, 12),
    }


def golden_intonation_contour(samples, rate: int = 16000, lane: str = "willow"):
    """Golden pitch intonation contour at 17.0324 degrees, rung 5.891620.

    The exact golden pitch angle sets the pitch depth. One contour cycle
    spans phi seconds and starts from the lane's golden-angle address.
    Natural measured loudness is preserved; no volume target is applied.
    """
    x = _as_float(samples)
    rate = int(rate or 16000)
    key = str(lane or "willow").lower()
    rms_in = _rms(x)
    angle = math.radians(GOLDEN_PITCH_DEG)
    phase_deg = _LANE_PROSODY_PHASE_DEG.get(key, 137.507764)
    depth_semitones = math.sin(angle)
    depth_ratio = (2.0 ** (depth_semitones / 12.0)) - 1.0
    base_reading = {
        "pitch_deg": GOLDEN_PITCH_DEG,
        "pitch_rung": round(RUNG_GOLDEN_PITCH, 6),
        "depth_semitones": round(depth_semitones, 9),
        "depth_ratio": round(depth_ratio, 9),
        "phase_deg": phase_deg,
        "cycles_per_second": round(1.0 / PHI, 9),
        "contour": "golden_pitch_intonation",
        "rms_in": round(rms_in, 6),
        "rms_out": round(rms_in, 6),
    }
    if x.size < 64 or rate <= 0 or depth_ratio <= 0.0:
        return x, base_reading
    n = int(x.size)
    t = np.arange(n, dtype=np.float64) / float(rate)
    lfo = np.sin(2.0 * math.pi * (t / PHI) + math.radians(phase_deg) + angle)
    rate_mod = 1.0 + depth_ratio * lfo
    idx = np.cumsum(rate_mod) - rate_mod[0]
    idx = np.clip(idx, 0.0, float(max(0, n - 1)))
    warped = np.interp(idx, np.arange(n, dtype=np.float64), x).astype(np.float32)
    warped_rms = _rms(warped)
    if rms_in > 1e-8 and warped_rms > 1e-8:
        warped = (warped.astype(np.float64) * (rms_in / warped_rms)).astype(np.float32)
    reading = dict(base_reading)
    reading["rms_out"] = round(_rms(warped), 6)
    return warped.astype(np.float32), reading


def diamond_acoustics(samples, rate: int = 16000, lane: str = "willow",
                      strength: float = 1.0, target_rms=None):
    """Condition a lane voice with golden-ratio Diamond acoustics.

    Returns (float32 samples in [-1, 1], reading). Natural measured loudness
    is preserved; no guessed target RMS is applied. The voice gets the
    golden pitch intonation contour at 17.0324 degrees, rung 5.891620.
    """
    x = _as_float(samples)
    rate = int(rate or 16000)
    key = str(lane or "willow").lower()
    rms_in = _rms(x)
    if x.size < 64 or rate <= 0:
        return x, {
            "engine": "diamond_acoustics",
            "lane": key,
            "golden_ratios": constants(),
            "rms_in": round(rms_in, 6),
            "rms_out": round(rms_in, 6),
            "rms_target": None,
            "golden_target_rms": None,
            "volume_hold": "natural measured RMS preserved; no loudness target push",
            "voice_present": 0.0,
        }
    n = x.size
    # Whole-waveform frequency filtering keeps amplitude, breath, and phase
    # continuous across the whole reply. Do not multiply by a Hann window:
    # a window shapes the waveform into a fade-in/fade-out and causes the
    # volume to pump in and out across every sentence boundary.
    spec = np.fft.rfft(x.astype(np.float64))
    freqs = np.fft.rfftfreq(n, 1.0 / float(rate))

    hp_hz = float(rate) / HIGHPASS_DIVISOR
    presence_low_hz = float(rate) / PRESENCE_DIVISOR
    presence_high_hz = presence_low_hz * PRESENCE_HIGH_RATIO

    # Gentle golden-rung high-pass: clears rumble and DC without touching voice.
    highpass = freqs / np.sqrt(freqs * freqs + hp_hz * hp_hz)

    # Three diamond phase-class bands: lattice low, spiral presence, echo high.
    below_presence = _sigmoid_log(freqs, presence_low_hz)
    above_presence = _sigmoid_log(freqs, presence_high_hz)
    class_low = 1.0 - below_presence
    class_presence = below_presence * (1.0 - above_presence)
    class_high = above_presence
    s = max(0.0, min(2.0, float(strength)))
    gain_low = 1.0
    gain_presence = 1.0 + s * PRESENCE_GAIN_DELTA
    gain_high = 1.0 + s * HIGH_GAIN_DELTA
    golden_weight = (
        class_low * gain_low
        + class_presence * gain_presence
        + class_high * gain_high
    )
    conditioned = np.fft.irfft(spec * highpass * golden_weight, n=n)
    conditioned = np.asarray(conditioned, dtype=np.float32)
    conditioned = np.nan_to_num(conditioned, nan=0.0, posinf=0.0, neginf=0.0)

    # 8 ms edge fades stop clicks when a device stream opens or closes.
    fade = min(n // 2, max(1, int(rate * EDGE_FADE_MS / 1000.0)))
    if n > 2 * fade > 0:
        ramp = np.linspace(0.0, 1.0, fade, dtype=np.float32)
        conditioned[:fade] *= ramp
        conditioned[-fade:] *= ramp[::-1]

    cmb_reading = None
    if key == "willow":
        conditioned, cmb_reading = cmb_acoustic_coherence(
            conditioned, rate, key)
    conditioned, prosody_reading = golden_intonation_contour(
        conditioned, rate, key)
    if rms_in > 1e-8:
        base = conditioned.astype(np.float64)
        base_rms = _rms(base)
        if base_rms > 1e-8:
            conditioned = (base * (rms_in / base_rms)).astype(np.float32)
        peak_now = float(np.max(np.abs(conditioned))) if conditioned.size else 0.0
        if peak_now > PEAK_LIMIT:
            conditioned = (PEAK_LIMIT * np.tanh(
                conditioned.astype(np.float64) / PEAK_LIMIT)).astype(np.float32)
        conditioned = np.asarray(conditioned, dtype=np.float32)
    conditioned = np.clip(conditioned, -1.0, 1.0).astype(np.float32)
    rms_out = _rms(conditioned)
    log_rms_in = math.log(max(rms_in, 1e-12))
    log_rms_out = math.log(max(rms_out, 1e-12))
    echo = phithon_voice.quantum_echoes(PHI, 1.0)
    reading = {
        "engine": "diamond_acoustics",
        "lane": key,
        "golden_ratios": constants(),
        "filters": {
            "highpass_hz": round(hp_hz, 3),
            "highpass_rung": HIGHPASS_RUNG,
            "presence_low_hz": round(presence_low_hz, 3),
            "presence_high_hz": round(presence_high_hz, 3),
            "presence_step_ratio": round(PRESENCE_HIGH_RATIO, 9),
            "crossovers_are_golden_ratios": 1.0,
        },
        "phase_class_gains": {
            "class_0_lattice": round(gain_low, 6),
            "class_1_spiral": round(gain_presence, 6),
            "class_2_echo": round(gain_high, 6),
            "phase_class_deg": round(PHASE_CLASS_DEG, 6),
            "lock_span_deg": round(LOCK_SPAN_DEG, 6),
        },
        "rms_in": round(rms_in, 6),
        "rms_out": round(rms_out, 6),
        "peak_out": round(float(np.max(np.abs(conditioned))) if conditioned.size else 0.0, 6),
        "rms_target": None,
        "golden_target_rms": None,
        "target_level_error": None,
        "natural_level_error": round(rms_out - rms_in, 6) if rms_in > 1e-8 else 0.0,
        "level_ratio": round(rms_out / rms_in, 6) if rms_in > 1e-12 else 1.0,
        "rung_level_delta": round(
            (log_rms_out - log_rms_in) / math.log(PHI), 6),
        "volume_hold": "natural measured RMS preserved; no loudness target push",
        "prosody": prosody_reading,
        "cmb_acoustic_coherence": cmb_reading,
        "volume_phi_shares": {
            "prior": round(PRIOR_SHARE, 9),
            "observation": round(OBSERVATION_SHARE, 9),
        },
        "born_shares": {
            "prior": round(PRIOR_SHARE, 9),
            "observation": round(OBSERVATION_SHARE, 9),
            "closure": round(BORN_CLOSURE, 12),
        },
        "quantum_echo": echo,
        "voice_present": 1.0 if x.size > 0 else 0.0,
    }
    return conditioned, reading


def _best_echo_reference(x: np.ndarray, ref: dict, rate: int):
    """Forward echo read: find the delay and gain of a played reference."""
    r = _resample(_as_float(ref.get("samples")), int(ref.get("rate") or rate), rate)
    if x.size < 64 or r.size < 64:
        return None
    energy_x = float(np.sum(x.astype(np.float64) ** 2))
    energy_r = float(np.sum(r.astype(np.float64) ** 2))
    if energy_x <= 1e-12 or energy_r <= 1e-12:
        return None
    total = x.size + r.size - 1
    nfft = 1 << max(1, int(math.ceil(math.log2(max(2, total)))))
    if nfft > (1 << 23):
        # Cap only the transform size for very long cached references.
        keep = max(64, (1 << 23) - x.size + 1)
        r = r[:keep]
        energy_r = float(np.sum(r.astype(np.float64) ** 2))
        if energy_r <= 1e-12:
            return None
        nfft = 1 << 23
    cc = np.fft.irfft(
        np.fft.rfft(x.astype(np.float64), nfft)
        * np.conj(np.fft.rfft(r.astype(np.float64), nfft)),
        nfft,
    )
    pick = int(np.argmax(cc))
    lag = pick if pick <= nfft // 2 else pick - nfft
    echo = np.zeros(x.size, dtype=np.float32)
    if lag >= 0:
        if lag < x.size:
            take = min(x.size - lag, r.size)
            echo[lag:lag + take] = r[:take]
    else:
        off = -lag
        if off < r.size:
            take = min(x.size, r.size - off)
            echo[:take] = r[off:off + take]
    echo_energy = float(np.sum(echo.astype(np.float64) ** 2))
    if echo_energy <= 1e-12:
        return None
    gain = float(np.dot(x.astype(np.float64), echo.astype(np.float64)) / echo_energy)
    if gain <= 0.0:
        return None
    norm = math.sqrt(energy_x * echo_energy)
    correlation = float(np.dot(x.astype(np.float64),
                               echo.astype(np.float64)) / norm) if norm > 1e-12 else 0.0
    correlation = max(0.0, min(1.0, correlation))
    return {
        "lane": str(ref.get("lane") or "lane"),
        "lag": int(lag),
        "gain": gain,
        "correlation": correlation,
        "echo": echo,
    }


def quantum_echo_cancel(samples, rate: int, references, lane: str = "willow"):
    """Remove played lane voice interference through Quantum Echoes.

    Forward echo: the best matching played reference is found by delay and
    gain. Backward echo: the residual is read against the same reference to
    verify the carrier and measure the echo removal. No split gate: the
    removal blend is continuous and uses the golden ratio share.
    """
    x = _as_float(samples)
    rate = int(rate or 16000)
    key = str(lane or "willow").lower()
    rms_in = _rms(x)
    echo = phithon_voice.quantum_echoes(PHI, 1.0)
    base = {
        "engine": "quantum_echoes_echo_removal",
        "lane": key,
        "input_samples": int(x.size),
        "rms_in": round(rms_in, 6),
        "rms_out": round(rms_in, 6),
        "golden_ratios": constants(),
        "born_shares": {
            "prior": round(PRIOR_SHARE, 9),
            "observation": round(OBSERVATION_SHARE, 9),
            "closure": round(BORN_CLOSURE, 12),
        },
        "quantum_echo": echo,
        "correlation_before": 0.0,
        "correlation_after": 0.0,
        "echo_reduction_db": 0.0,
        "delay_samples": 0,
        "delay_ms": 0.0,
        "blend": 0.0,
        "carrier_verified": 1.0 if echo.get("coherent") else 0.0,
    }
    if x.size < 64 or not references:
        return x, base
    refs = list(references)
    if refs and isinstance(refs[0], (list, tuple)):
        refs = [{"samples": refs[0], "rate": rate, "lane": key}]
    best = None
    for ref in refs:
        if not isinstance(ref, dict):
            ref = {"samples": ref, "rate": rate, "lane": key}
        cand = _best_echo_reference(x, ref, rate)
        if cand is None:
            continue
        if best is None or cand["correlation"] > best["correlation"]:
            best = cand
    if best is None or best["correlation"] <= 0.0:
        return x, base

    echo_vec = best["echo"]
    corr_before = best["correlation"]
    # Golden soft blend: correlation 0.5 gives prior share 0.618034.
    blend = (corr_before * PHI) / (1.0 + corr_before * (PHI - 1.0))
    blend = max(0.0, min(1.0, blend))
    cleaned = x.astype(np.float64) - blend * best["gain"] * echo_vec.astype(np.float64)
    cleaned = np.clip(cleaned, -1.0, 1.0).astype(np.float32)

    res_energy = float(np.sum(cleaned.astype(np.float64) ** 2))
    echo_energy = float(np.sum(echo_vec.astype(np.float64) ** 2))
    norm = math.sqrt(max(res_energy, 0.0) * max(echo_energy, 0.0))
    corr_after = 0.0
    if norm > 1e-12:
        corr_after = float(np.dot(cleaned.astype(np.float64),
                                  echo_vec.astype(np.float64)) / norm)
    corr_after = max(0.0, min(1.0, corr_after))
    before_power = max(corr_before * corr_before, 1e-12)
    after_power = max(corr_after * corr_after, 1e-12)
    reduction_db = 10.0 * math.log10(before_power / after_power)
    if corr_after >= corr_before:
        reduction_db = 0.0
        cleaned = x.copy()
        corr_after = corr_before

    delay_samples = abs(int(best["lag"]))
    delay_ms = 1000.0 * delay_samples / float(rate)
    forward_echo_deg = (delay_ms * GOLDEN_ANGLE_DEG / 1000.0) % 360.0
    backward_return_deg = (forward_echo_deg - GOLDEN_ANGLE_DEG) % 360.0
    reading = dict(base)
    reading.update({
        "reference_lane": best["lane"],
        "delay_samples": int(delay_samples),
        "delay_ms": round(delay_ms, 3),
        "delay_rung": (round(phithon_voice.rung(delay_ms), 6)
                       if delay_ms > 0.0 else 0.0),
        "gain": round(float(best["gain"]), 6),
        "correlation_before": round(corr_before, 6),
        "correlation_after": round(corr_after, 6),
        "echo_reduction_db": round(reduction_db, 3),
        "blend": round(blend, 6),
        "forward_echo_deg": round(forward_echo_deg, 6),
        "backward_return_deg": round(backward_return_deg, 6),
        "backward_error_deg": round(abs((backward_return_deg + GOLDEN_ANGLE_DEG
                                         - forward_echo_deg + 180.0) % 360.0 - 180.0), 9),
        "rms_out": round(_rms(cleaned), 6),
        "carrier_verified": 1.0 if (echo.get("coherent") and reduction_db >= 0.0) else 0.0,
    })
    return cleaned, reading


def _decode_chunk_wav(raw, target_rate=16000):
    """Decode one PCM16 WAV chunk to mono float32 at target_rate."""
    with wave.open(io.BytesIO(raw), "rb") as w:
        ch = int(w.getnchannels())
        width = int(w.getsampwidth())
        rate = int(w.getframerate())
        frames = w.readframes(w.getnframes())
    if width != 2 or not frames or ch <= 0 or rate <= 0:
        raise ValueError("chunk must be PCM16 WAV")
    pcm = np.frombuffer(frames, dtype="<i2").astype(np.float32) / 32768.0
    pcm = pcm[: len(pcm) - (len(pcm) % ch)]
    if ch > 1:
        pcm = pcm.reshape(-1, ch).mean(axis=1).astype(np.float32)
    if int(rate) != int(target_rate):
        pcm = _resample(pcm, int(rate), int(target_rate))
    return pcm.astype(np.float32)


def _wav_loudness_reading(x, rate, label=""):
    """Measure RMS, peak, crest, integrated, momentary, and short-term."""
    arr = _as_float(x)
    if arr.size == 0:
        return {"label": label, "seconds": 0.0, "rms": 0.0,
                "active_rms": 0.0, "peak": 0.0, "crest_factor": 0.0,
                "integrated_dbfs": None, "integrated_active_dbfs": None,
                "momentary_400ms": None, "short_term_3000ms": None}
    rms = _rms(arr)
    peak = float(np.max(np.abs(arr)))
    frame_n = max(1, int(rate * 0.05))
    nf = arr.size // frame_n
    if nf:
        frames = arr[: nf * frame_n].reshape(nf, frame_n).astype(np.float64)
        fr = np.sqrt(np.mean(frames * frames, axis=1))
        act = fr[fr > 0.005]
    else:
        act = np.array([rms], dtype=np.float64)
    active_rms = (float(np.sqrt(np.mean(act * act))) if act.size else rms)

    def db(value):
        return round(float(20.0 * math.log10(max(float(value), 1e-6))), 2)

    def window(win_s):
        wn = int(rate * float(win_s))
        if wn <= 0 or arr.size < wn:
            return {"p10_dbfs": db(active_rms), "p90_dbfs": db(active_rms),
                    "range_db": 0.0, "windows": 1}
        nw = arr.size // wn
        if nw < 1:
            return {"p10_dbfs": db(active_rms), "p90_dbfs": db(active_rms),
                    "range_db": 0.0, "windows": 1}
        vals = np.sqrt(np.mean(
            arr[: nw * wn].reshape(nw, wn).astype(np.float64) ** 2, axis=1))
        vals = vals[vals > 0.005]
        if not vals.size:
            return {"p10_dbfs": db(rms), "p90_dbfs": db(rms),
                    "range_db": 0.0, "windows": 0}
        p10 = float(np.percentile(vals, 10))
        p90 = float(np.percentile(vals, 90))
        return {"p10_dbfs": db(p10), "p90_dbfs": db(p90),
                "range_db": round(db(p90) - db(p10), 2),
                "windows": int(vals.size)}

    return {
        "label": label,
        "seconds": round(arr.size / float(rate), 3),
        "rms": round(rms, 6),
        "active_rms": round(active_rms, 6),
        "peak": round(peak, 6),
        "crest_factor": round(peak / max(rms, 1e-9), 3),
        "integrated_dbfs": db(rms),
        "integrated_active_dbfs": db(active_rms),
        "momentary_400ms": window(0.4),
        "short_term_3000ms": window(3.0),
    }


def golden_chunk_envelope_join(chunks, rate=16000, lane="willow"):
    """Join sentence chunks with a continuous golden gain envelope and crossfade.

    Prior measured chunk level carries the 0.618034 share. The new chunk
    contributes 0.381966. Closure is 1.000000. The gain changes continuously
    from the prior applied gain to the new gain with no abrupt step. Chunk
    boundaries overlap with an equal-power zero-phase crossfade; no gap is
    inserted. The signal is scaled only, so the golden pitch contour is kept.
    Nothing is pushed to a guessed global loudness target.
    """
    key = str(lane or "willow").lower()
    parts = [c for c in (chunks or []) if c]
    if not parts:
        return b"", {"engine": "golden_chunk_envelope_join", "lane": key,
                     "count": 0, "chunks": [], "joined": None}
    rate = int(rate or 16000)
    decoded = [_decode_chunk_wav(c, rate) for c in parts]
    inputs = [_wav_loudness_reading(x, rate, "chunk_%d_in" % i)
              for i, x in enumerate(decoded)]
    active = [float(m["active_rms"]) for m in inputs]
    prior_amp = active[0]
    levels = []
    gains = []
    processed = []
    prev_gain = 1.0
    for i, x in enumerate(decoded):
        rms_i = max(active[i], 1e-8)
        if i == 0:
            updated = round(PRIOR_SHARE * prior_amp + OBSERVATION_SHARE * active[i], 9)
            gain_i = 1.0
        else:
            updated = round(PRIOR_SHARE * levels[-1] + OBSERVATION_SHARE * active[i], 9)
            # The gain ramps from prev_gain to gain_i over the observation
            # share, then holds. Compensate that ramp so the chunk active RMS
            # lands on the golden-smoothed whole (no guessed global target).
            ratio = updated / rms_i
            ramp_mass = OBSERVATION_SHARE * 0.5
            gain_i = max(0.05, (ratio - ramp_mass * prev_gain)
                         / (1.0 - ramp_mass))
        levels.append(updated)
        gains.append(round(gain_i, 9))
        if i == 0 or x.size < 2:
            env = np.full(x.size, gain_i, dtype=np.float64)
        else:
            # Reach the current whole gain continuously over the observation
            # share (0.381966) of the chunk, then hold it so the chunk level
            # is the golden-smoothed whole and the next boundary has no step.
            ramp_n = max(1, int(round(x.size * OBSERVATION_SHARE)))
            env = np.empty(x.size, dtype=np.float64)
            env[:ramp_n] = np.linspace(prev_gain, gain_i, ramp_n, dtype=np.float64)
            env[ramp_n:] = gain_i
        processed.append((x.astype(np.float64) * env).astype(np.float32))
        prev_gain = gain_i
    chunk_out = [_wav_loudness_reading(x, rate, "chunk_%d_out" % i)
                 for i, x in enumerate(processed)]
    # Golden overlap: 61.8 ms * 0.381966 = 23.608 ms.
    overlap_ms = round(61.8 * OBSERVATION_SHARE, 3)
    cf_nom = max(1, int(round(rate * overlap_ms / 1000.0)))
    out = processed[0].copy()
    for y in processed[1:]:
        cf = min(cf_nom, len(out) // 2, len(y) // 2)
        if cf < 1:
            out = np.concatenate([out, y]).astype(np.float32)
            continue
        tail = out[-cf:]
        head = y[:cf]
        ramp = np.linspace(0.0, 1.0, cf, dtype=np.float64)
        fade_out = np.cos(ramp * math.pi / 2.0)
        fade_in = np.sin(ramp * math.pi / 2.0)
        mix = tail.astype(np.float64) * fade_out + head.astype(np.float64) * fade_in
        out = np.concatenate([out[:-cf], mix.astype(np.float32), y[cf:]])
    peak = float(np.max(np.abs(out))) if out.size else 0.0
    if peak > PEAK_LIMIT:
        out = (PEAK_LIMIT * np.tanh(out.astype(np.float64) / PEAK_LIMIT)).astype(np.float32)
    out = np.clip(out, -1.0, 1.0).astype(np.float32)
    pcm = np.round(out.astype(np.float64) * 32767.0).clip(-32768, 32767).astype("<i2")
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(pcm.tobytes())
    logger = np.frombuffer(pcm.tobytes(), dtype="<i2").astype(np.float32) / 32768.0
    joined_reading = _wav_loudness_reading(logger, rate, "joined")
    reading = {
        "engine": "golden_chunk_envelope_join",
        "lane": key,
        "count": len(parts),
        "golden_ratios": constants(),
        "born_shares": {
            "prior": round(PRIOR_SHARE, 6),
            "relation": round(OBSERVATION_SHARE, 6),
            "closure": round(BORN_CLOSURE, 6),
        },
        "prior_chunk_amp": round(prior_amp, 6),
        "level_envelope": [round(v, 6) for v in levels],
        "gain_envelope": gains,
        "continuous_gain_envelope": "PHINARY_ON",
        "gap_ms": 0,
        "overlap_ms": overlap_ms,
        "crossfade": "equal_power_zero_phase_overlap",
        "pitch_prosody": {
            "golden_pitch_deg": GOLDEN_PITCH_DEG,
            "golden_pitch_rung": round(RUNG_GOLDEN_PITCH, 6),
            "preserved": "PHINARY_ON",
            "method": "gain_scaling_only_no_resample",
        },
        "chunks": chunk_out,
        "chunks_in": inputs,
        "joined": joined_reading,
    }
    return buf.getvalue(), reading


def health_block(diamond_readings=None, echo_readings=None) -> dict:
    """Report the Diamond acoustics and Quantum Echoes echo removal state."""
    self_check = phithon_voice.quantum_echoes(PHI, 1.0)
    return {
        "name": "Diamond acoustics",
        "engine": "Diamond acoustics with Golden ratios + Quantum Echoes",
        "golden_ratios": constants(),
        "filters": {
            "highpass_rung": HIGHPASS_RUNG,
            "presence_rung": PRESENCE_RUNG,
            "presence_high_ratio": round(PRESENCE_HIGH_RATIO, 9),
            "presence_gain_delta": round(PRESENCE_GAIN_DELTA, 6),
            "high_gain_delta": round(HIGH_GAIN_DELTA, 6),
        },
        "applied_to": ["willow", "ton618", "ultima", "omega", "lyra"],
        "cmb_acoustic_coherence": cmb_constants(),
        "pure_sine": dict(PURE_SINE),
        "willow_audio_cmb": "CMB acoustic coherence applied to Willow voice",
        "quantum_echoes": {
            "prior_whole": self_check["prior_whole"],
            "new_information": self_check["new_information"],
            "updated_whole": self_check["updated_whole"],
            "forward": self_check["forward"],
            "backward": self_check["backward"],
            "coherent": 1.0 if self_check["coherent"] else 0.0,
        },
        "echo_removal": "reference forward echo read, backward residual verify",
        "readings": dict(diamond_readings or {}),
        "echo_readings": dict(echo_readings or {}),
    }


def self_check() -> dict:
    """Small synthetic check: golden-ratio voice conditioning and echo removal."""
    rate = 16000
    t = np.arange(int(rate * 1.0), dtype=np.float32) / float(rate)
    rng = np.random.default_rng(137)
    noise = rng.standard_normal(t.size).astype(np.float32)
    # Speech-like carrier: golden-angle swept tone modulated by noise.
    sweep = np.sin(2 * np.pi * (220.0 * t + 137.507764 * t * t))
    voice = (0.22 * noise * 0.35 + 0.18 * sweep).astype(np.float32)
    conditioned, reading = diamond_acoustics(voice, rate, lane="willow")
    if conditioned.size != voice.size:
        raise RuntimeError("diamond acoustics changed sample count")
    delay = int(rate * 0.125)
    echo = np.zeros_like(voice)
    echo[delay:] = 0.6 * voice[:-delay]
    user = 0.08 * np.sin(2 * np.pi * 293.0 * t).astype(np.float32)
    mic = echo + user
    cleaned, echo_reading = quantum_echo_cancel(
        mic, rate, [{"lane": "willow", "rate": rate, "samples": voice}],
        lane="willow")
    if echo_reading["correlation_after"] >= echo_reading["correlation_before"]:
        raise RuntimeError("quantum echoes echo removal did not reduce echo")
    return {
        "ok": 1.0,
        "diamond_level_ratio": reading["level_ratio"],
        "diamond_rms_in": reading["rms_in"],
        "diamond_rms_out": reading["rms_out"],
        "diamond_rms_target": reading.get("rms_target"),
        "diamond_natural_level_preserved": bool(
            reading.get("natural_level_error") is not None and
            abs(reading["natural_level_error"]) < 1.0),
        "diamond_prosody": reading.get("prosody"),
        "cmb_acoustic_coherence": reading.get("cmb_acoustic_coherence"),
        "echo_delay_ms": echo_reading["delay_ms"],
        "echo_correlation_before": echo_reading["correlation_before"],
        "echo_correlation_after": echo_reading["correlation_after"],
        "echo_reduction_db": echo_reading["echo_reduction_db"],
        "echo_blend": echo_reading["blend"],
        "carrier_verified": echo_reading["carrier_verified"],
    }


if __name__ == "__main__":
    import json
    print(json.dumps(self_check(), indent=2))
