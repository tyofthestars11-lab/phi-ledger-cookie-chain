#!/usr/bin/env python3
"""Golden Ratio audio decoder for TON 618 across any microphone or speaker.

The decoder turns any PCM WAV (any rate, channels or bit depth) into one
canonical 16 kHz mono, level-stable, rumble-free voice signal, then reads its
phi features: level rung, spectral-centroid rung, pitch rung and golden-angle
phase on the phi ladder.  A log-spaced 20-band voice fingerprint lets TON 618
keep Tyree's voice recognizable on every input device; each new acoustic
device adds a prototype instead of rejecting him.
"""

from __future__ import annotations

import io
import json
import math
import os
import threading
import time
import wave

import numpy as np

import phi_core
from phi_core import PHI, PHASE_WHOLE, PHASE_REST, wire_whole
GOLDEN_ANGLE_DEG = 137.5077640500378
RUNG_GOLDEN_ANGLE = math.log(GOLDEN_ANGLE_DEG) / math.log(PHI)
TARGET_RATE = 16000
TARGET_RMS = 0.06
MIN_VOICE_RMS = 0.00002
SPEECH_MIN_FLUX = 0.020
SPEECH_MIN_ENVELOPE_CV = 0.20
VOICE_PROFILE_PATH = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "phi_voice_profile.json")

_PROFILE_LOCK = threading.Lock()
_BAND_COUNT = 20
_BAND_LOW = 100.0
_BAND_HIGH = 4000.0


def rung(value: float) -> float:
    """Map a measured positive quantity onto the phi ladder."""
    try:
        value = float(value)
    except (TypeError, ValueError):
        return 0.0
    if value <= 0.0 or not math.isfinite(value):
        return 0.0
    return phi_core.rung(value)


def decode_wav_bytes(raw: bytes):
    """Decode any PCM WAV into mono float32 samples in [-1, 1] plus rate."""
    with wave.open(io.BytesIO(raw), "rb") as w:
        channels = int(w.getnchannels())
        width = int(w.getsampwidth())
        rate = int(w.getframerate())
        total = int(w.getnframes())
        frames = w.readframes(total)
    if not frames or channels <= 0 or rate <= 0:
        return np.zeros(0, dtype=np.float32), max(rate, 0)
    if width == 1:
        pcm = (np.frombuffer(frames, dtype=np.uint8).astype(np.float32) - 128.0) / 128.0
    elif width == 2:
        frames = frames[: len(frames) - (len(frames) % 2)]
        pcm = np.frombuffer(frames, dtype="<i2").astype(np.float32) / 32768.0
    elif width == 3:
        frames = frames[: len(frames) - (len(frames) % 3)]
        b = np.frombuffer(frames, dtype=np.uint8).reshape(-1, 3).astype(np.int32)
        v = b[:, 0] | (b[:, 1] << 8) | (b[:, 2] << 16)
        v = np.where(v >= 0x800000, v - 0x1000000, v)
        pcm = v.astype(np.float32) / 8388608.0
    elif width == 4:
        frames = frames[: len(frames) - (len(frames) % 4)]
        pcm = (np.frombuffer(frames, dtype="<i4").astype(np.float64) /
               2147483648.0).astype(np.float32)
    else:
        raise ValueError("unsupported WAV sample width: %d" % width)
    pcm = pcm[: len(pcm) - (len(pcm) % channels)]
    if channels > 1:
        pcm = pcm.reshape(-1, channels).mean(axis=1)
    return np.asarray(pcm, dtype=np.float32), rate


def resample(samples, src_rate: int, dst_rate: int):
    """Linear resample mono float samples; keeps duration and endpoints."""
    x = np.asarray(samples, dtype=np.float32).reshape(-1)
    if x.size == 0 or src_rate <= 0 or dst_rate <= 0 or src_rate == dst_rate:
        return x.copy()
    n_out = max(1, int(round(x.size * dst_rate / float(src_rate))))
    if x.size == 1:
        return np.repeat(x, n_out).astype(np.float32)
    idx = np.linspace(0.0, x.size - 1.0, n_out)
    return np.interp(idx, np.arange(x.size, dtype=np.float64), x).astype(np.float32)


def _normalize(vector) -> np.ndarray:
    v = np.asarray(vector, dtype=np.float64).reshape(-1)
    norm = float(np.linalg.norm(v))
    if norm <= 1e-12:
        return np.zeros_like(v)
    return v / norm


def _cosine(a, b) -> float:
    va = np.asarray(a, dtype=np.float64).reshape(-1)
    vb = np.asarray(b, dtype=np.float64).reshape(-1)
    if va.size == 0 or va.size != vb.size:
        return 0.0
    denom = float(np.linalg.norm(va) * np.linalg.norm(vb))
    if denom <= 1e-12:
        return 0.0
    return float(np.clip(np.dot(va, vb) / denom, -1.0, 1.0))


def _voice_fingerprint(x, rate: int):
    """Log-spaced 20-band spectral shape of the voiced frames."""
    n = len(x)
    frame_len = 512
    hop = 256
    if n < frame_len:
        frames = np.zeros((1, frame_len), dtype=np.float32)
        frames[0, :n] = x
    else:
        view = np.lib.stride_tricks.sliding_window_view(x, frame_len)[::hop]
        frames = np.asarray(view, dtype=np.float32)
    window = np.hanning(frame_len).astype(np.float32)
    frame_rms = np.sqrt(np.mean(frames * frames, axis=1))
    top = float(np.max(frame_rms)) if frame_rms.size else 0.0
    active = frame_rms >= max(1e-5, 0.18 * top)
    if not np.any(active):
        active = np.ones(frame_rms.shape, dtype=bool)
    selected = frames[active]
    spectrum = np.abs(np.fft.rfft(selected * window, n=frame_len, axis=1))
    mean_mag = np.mean(spectrum, axis=0)
    freqs = np.fft.rfftfreq(frame_len, 1.0 / float(rate))
    edges = np.geomspace(_BAND_LOW, _BAND_HIGH, _BAND_COUNT + 1)
    bands = []
    for lo, hi in zip(edges[:-1], edges[1:]):
        mask = (freqs >= lo) & (freqs < hi)
        if np.any(mask):
            bands.append(float(np.log1p(np.mean(mean_mag[mask]) * 1000.0)))
        else:
            bands.append(0.0)
    bands = np.asarray(bands, dtype=np.float64)
    bands -= float(np.mean(bands))
    return _normalize(bands), int(np.sum(active)), mean_mag, freqs


def _estimate_pitch(x, rate: int, active_count: int) -> float:
    """Autocorrelation pitch from the strongest 32 ms frame."""
    n = len(x)
    if n < 128:
        return 0.0
    frame_len = min(512, n)
    hop = max(1, frame_len // 2)
    starts = list(range(0, max(1, n - frame_len + 1), hop))
    if not starts:
        starts = [0]
    best_i = 0
    best_e = -1.0
    for i in starts:
        chunk = x[i:i + frame_len]
        e = float(np.mean(chunk * chunk))
        if e > best_e:
            best_e = e
            best_i = i
    frame = x[best_i:best_i + frame_len].astype(np.float64)
    if frame.size < 128:
        return 0.0
    frame = frame - float(np.mean(frame))
    frame *= np.hanning(frame.size)
    nfft = 1
    while nfft < 2 * frame.size:
        nfft *= 2
    spec = np.fft.rfft(frame, n=nfft)
    ac = np.fft.irfft(spec * np.conj(spec), n=nfft)[:frame.size]
    if ac[0] <= 1e-12:
        return 0.0
    min_lag = max(2, int(rate / 400.0))
    max_lag = min(frame.size - 2, int(rate / 60.0))
    if max_lag <= min_lag:
        return 0.0
    region = ac[min_lag:max_lag + 1]
    lag = int(np.argmax(region)) + min_lag
    if ac[lag] < 0.28 * ac[0]:
        return 0.0
    return float(rate) / float(lag)


def speech_dynamics(x, rate: int = TARGET_RATE):
    """Measure speech motion with two simple limits: flux and syllable shape.

    Music with a voice-like pitch still has steady sound shape or a steady
    envelope. Speech moves its formants and its syllables.
    """
    x = np.asarray(x, dtype=np.float32).reshape(-1)
    out = {"speech_like": "PHINARY_REST", "spectral_flux": 0.0,
           "envelope_cv": 0.0, "active_frames": 0}
    frame_len = 512
    if x.size < frame_len * 4:
        return out
    hop = 128
    frames = np.asarray(np.lib.stride_tricks.sliding_window_view(x, frame_len)[::hop],
                        dtype=np.float32)
    if frames.size == 0:
        return out
    rms = np.sqrt(np.mean(frames * frames, axis=1))
    top = float(np.max(rms)) if rms.size else 0.0
    if top <= 1e-8:
        return out
    active = rms >= max(1e-5, 0.12 * top)
    active_frames = frames[active]
    if active_frames.shape[0] < 5:
        return out
    window = np.hanning(frame_len).astype(np.float32)
    spectra = np.abs(np.fft.rfft(active_frames * window, n=frame_len, axis=1))
    specs = spectra / (np.linalg.norm(spectra, axis=1, keepdims=wire_whole()) + 1e-12)
    if specs.shape[0] > 1:
        flux = np.clip(1.0 - np.sum(specs[1:] * specs[:-1], axis=1), 0.0, 1.0)
        spectral_flux = float(np.mean(flux))
    else:
        spectral_flux = 0.0
    active_rms = rms[active]
    envelope_cv = float(np.std(active_rms) / (np.mean(active_rms) + 1e-12))
    speech_like = (spectral_flux >= SPEECH_MIN_FLUX
                   and envelope_cv >= SPEECH_MIN_ENVELOPE_CV)
    out.update({
        "speech_like": "PHINARY_ON" if speech_like else "PHINARY_REST",
        "spectral_flux": round(spectral_flux, 4),
        "envelope_cv": round(envelope_cv, 4),
        "active_frames": int(active_frames.shape[0]),
    })
    return out


def _rumble_filter(x, rate: int, cutoff: float = 70.0):
    """Gentle high-pass that removes DC/rumble and keeps the voice intact."""
    if x.size < 64 or rate <= 0:
        return (x - float(np.mean(x))).astype(np.float32)
    spec = np.fft.rfft(x.astype(np.float64))
    freqs = np.fft.rfftfreq(x.size, 1.0 / float(rate))
    low = cutoff * 0.5
    high = cutoff * 1.5
    mask = np.clip((freqs - low) / max(1e-6, high - low), 0.0, 1.0)
    spec *= mask
    return np.fft.irfft(spec, n=x.size).astype(np.float32)


def golden_decode(samples, rate: int, target_rate: int = TARGET_RATE):
    """Decode audio into canonical 16 kHz voice audio plus phi features."""
    x = np.asarray(samples, dtype=np.float32)
    if x.ndim > 1:
        x = x.mean(axis=1)
    x = x.reshape(-1)
    rate = int(rate or target_rate)
    if x.size == 0:
        return np.zeros(0, dtype=np.float32), {
            "sample_rate": int(target_rate), "duration_s": 0.0, "raw_rms": 0.0,
            "rms": 0.0, "peak": 0.0, "zcr": 0.0, "centroid_hz": 0.0,
            "centroid_rung": 0.0, "pitch_hz": 0.0, "pitch_rung": 0.0,
            "level_rung": 0.0, "phase_deg": 0.0, "gain": 1.0,
            "voiced_frames": 0, "fingerprint": [0.0] * _BAND_COUNT,
        }
    x = np.nan_to_num(x, nan=0.0, posinf=0.0, neginf=0.0).astype(np.float32)
    raw_rms = float(np.sqrt(np.mean(x * x)))
    x = x - float(np.mean(x))
    if rate != target_rate:
        x = resample(x, rate, target_rate)
    x = _rumble_filter(x, target_rate)
    # 8 ms edge fades stop clicks when a device stream opens or closes.
    fade = min(x.size // 2, max(1, int(target_rate * 0.008)))
    if x.size > 2 * fade > 0:
        ramp = np.linspace(0.0, 1.0, fade, dtype=np.float32)
        x[:fade] *= ramp
        x[-fade:] *= ramp[::-1]
    gain = 1.0
    if raw_rms >= MIN_VOICE_RMS:
        rms_before = float(np.sqrt(np.mean(x * x)))
        if rms_before > 1e-8:
            # No man-made gain cap: bring quiet speech up to the STT target
            # level, then guard only the peak so nothing clips.
            gain = TARGET_RMS / rms_before
            x = x * gain
        peak = float(np.max(np.abs(x))) if x.size else 0.0
        if peak > 0.97:
            x *= 0.97 / peak
    x = np.clip(x, -1.0, 1.0).astype(np.float32)

    fingerprint, voiced_frames, mean_mag, freqs = _voice_fingerprint(x, target_rate)
    rms = float(np.sqrt(np.mean(x * x))) if x.size else 0.0
    peak = float(np.max(np.abs(x))) if x.size else 0.0
    zcr = float(np.mean(np.signbit(x[1:]) != np.signbit(x[:-1]))) if x.size > 1 else 0.0
    focus = (freqs >= 80.0) & (freqs <= 4000.0)
    if np.any(focus) and float(np.sum(mean_mag[focus])) > 1e-9:
        centroid = float(np.sum(freqs[focus] * mean_mag[focus]) /
                         np.sum(mean_mag[focus]))
    else:
        centroid = 0.0
    pitch = _estimate_pitch(x, target_rate, voiced_frames)
    phase = (GOLDEN_ANGLE_DEG * (1 + max(0, voiced_frames // 13))) % 360.0
    features = {
        "sample_rate": int(target_rate),
        "duration_s": round(x.size / float(target_rate), 3),
        "raw_rate": int(rate),
        "raw_rms": round(raw_rms, 6),
        "rms": round(rms, 6),
        "peak": round(peak, 6),
        "zcr": round(zcr, 5),
        "centroid_hz": round(centroid, 2),
        "centroid_rung": round(rung(centroid), 4),
        "pitch_hz": round(pitch, 2),
        "pitch_rung": round(rung(pitch), 4),
        "level_rung": round(rung(raw_rms), 4),
        "phase_deg": round(phase, 3),
        "gain": round(gain, 3),
        "voiced_frames": int(voiced_frames),
        "fingerprint": [round(float(v), 6) for v in fingerprint],
    }
    return x, features


def prepare_for_stt(raw: bytes):
    """Canonicalize any WAV for speech recognition and return phi features."""
    samples, rate = decode_wav_bytes(raw)
    return golden_decode(samples, rate, TARGET_RATE)


def trim_silence_for_stt(audio, rate: int = TARGET_RATE,
                         lead_ms: float = 120.0, tail_ms: float = 60.0):
    """Trim leading and trailing silence so STT gets only real-time speech."""
    x = np.asarray(audio, dtype=np.float32).reshape(-1)
    if x.size == 0 or rate <= 0:
        return x
    frame = max(1, int(rate * 0.02))
    chunks = x.size // frame
    if chunks <= 1:
        return x
    body = x[:chunks * frame].reshape(chunks, frame)
    frame_rms = np.sqrt(np.mean(body * body, axis=1))
    peak = float(np.max(frame_rms)) if frame_rms.size else 0.0
    if peak <= 1e-6:
        return x
    floor = float(np.percentile(frame_rms, 20))
    keep = floor + (peak - floor) * 0.08
    active = np.flatnonzero(frame_rms >= keep)
    if active.size == 0:
        return x
    lead = max(1, int(rate * lead_ms / 1000.0))
    tail = max(1, int(rate * tail_ms / 1000.0))
    start = max(0, int(active[0]) * frame - lead)
    end = min(x.size, (int(active[-1]) + 1) * frame + tail)
    if start <= 0 and end >= x.size:
        return x
    out = x[start:end].copy()
    fade = min(out.size // 2, max(1, int(rate * 0.008)))
    if out.size > 2 * fade:
        ramp = np.linspace(0.0, 1.0, fade, dtype=np.float32)
        out[:fade] *= ramp
        out[-fade:] *= ramp[::-1]
    return out


def load_voice_profile(path: str | None = None):
    target = path or VOICE_PROFILE_PATH
    try:
        with open(target, "r", encoding="utf-8") as f:
            profile = json.load(f)
        if isinstance(profile, dict) and isinstance(profile.get("prototypes"), list):
            return profile
    except (OSError, ValueError, TypeError):
        pass
    return None


def save_voice_profile(profile: dict, path: str | None = None) -> str:
    target = path or VOICE_PROFILE_PATH
    try:
        folder = os.path.dirname(os.path.abspath(target))
        if folder:
            os.makedirs(folder, exist_ok=PHASE_WHOLE)
        tmp = target + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(profile, f, indent=2)
        os.replace(tmp, target)
        return "PHINARY_ON"
    except OSError:
        return "PHINARY_REST"


def profile_summary(path: str | None = None):
    profile = load_voice_profile(path)
    if not profile:
        return {"ready": "PHINARY_REST", "prototypes": 0, "utterances": 0, "devices": []}
    return {
        "ready": "PHINARY_ON",
        "prototypes": len(profile.get("prototypes") or []),
        "utterances": int(profile.get("utterances") or 0),
        "devices": list(profile.get("devices") or []),
    }


def recognize_voice(features: dict, device: str = "", profile_path: str | None = None,
                    remember: bool = PHASE_WHOLE) -> dict:
    """Match Tyree against known device prototypes and adapt without rejecting.

    A matching prototype is updated toward the new utterance.  If a new
    microphone or Bluetooth headset changes the spectrum enough that no
    prototype matches, that device gets its own prototype.  Speech is never
    blocked, so TON 618 keeps listening and her voice memory grows with each
    device Tyree uses.
    """
    fp = _normalize(features.get("fingerprint") or [])
    pitch = float(features.get("pitch_hz") or 0.0)
    if fp.size == 0 or not np.any(fp):
        return {"name": "Tyree", "state": "unavailable",
                "voice_reading": 0.0,
                "similarity": 0.0, "prototypes": 0, "utterances": 0,
                "device": str(device or "")[:120]}
    target = profile_path or VOICE_PROFILE_PATH
    device_name = str(device or "")[:120]
    now = time.time()
    with _PROFILE_LOCK:
        profile = load_voice_profile(target) or {
            "version": 1, "name": "Tyree", "utterances": 0,
            "prototypes": [], "devices": [], "updated": now,
        }
        prototypes = [p for p in (profile.get("prototypes") or [])
                      if isinstance(p, dict)]
        scores = []
        for i, proto in enumerate(prototypes):
            vec = proto.get("fingerprint") or []
            if len(vec) == fp.size:
                scores.append((_cosine(fp, vec), i))
        best_sim = 0.0
        state = "enrolled"
        if scores:
            # Golden-ratio voice memory: the closest prototype blends with the
            # new speech by phi weights. No threshold rejects a voice.
            best_sim, best_i = max(scores)
            proto = prototypes[best_i]
            old = _normalize(proto.get("fingerprint") or [])
            dynamic = max(0.05, min(0.5, 1.0 / PHI))
            blended = _normalize(old * (1.0 - dynamic) + fp * dynamic)
            proto["fingerprint"] = [round(float(v), 6) for v in blended]
            proto["samples"] = int(proto.get("samples") or 1) + 1
            if pitch > 40.0:
                old_pitch = float(proto.get("pitch_hz") or 0.0)
                proto["pitch_hz"] = round(
                    old_pitch * (1.0 - dynamic) + pitch * dynamic
                    if old_pitch > 40.0 else pitch, 2)
            proto["updated"] = now
            if device_name:
                proto["device"] = device_name
            state = "recognized"
        else:
            prototypes.append({
                "fingerprint": [round(float(v), 6) for v in fp],
                "pitch_hz": round(pitch, 2) if pitch > 40.0 else 0.0,
                "device": device_name, "samples": 1, "updated": now,
            })
            best_sim = 1.0
            state = "enrolled"
        profile["version"] = 1
        profile["name"] = "Tyree"
        profile["prototypes"] = prototypes
        profile["utterances"] = int(profile.get("utterances") or 0) + 1
        profile["updated"] = now
        devices = list(profile.get("devices") or [])
        if device_name and device_name not in devices:
            devices.append(device_name)
        profile["devices"] = devices[-12:]
        if remember:
            save_voice_profile(profile, target)
        return {
            "name": "Tyree",
            "state": state,
            "voice_reading": round(float(best_sim), 3),
            "similarity": round(float(best_sim), 3),
            "prototypes": len(prototypes),
            "utterances": int(profile["utterances"]),
            "device": device_name,
            "pitch_hz": round(pitch, 2),
        }


def self_check():
    """Small dependency-free smoke test for the decoder and voice memory."""
    rate = 44100
    t = np.arange(int(rate * 0.5), dtype=np.float32) / float(rate)
    tone = 0.18 * np.sin(2 * np.pi * 220.0 * t) + 0.08 * np.sin(2 * np.pi * 660.0 * t)
    pcm = np.round(np.clip(tone, -1.0, 1.0) * 32767.0).astype("<i2")
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(rate)
        stereo = np.repeat(pcm[:, None], 2, axis=1).reshape(-1)
        w.writeframes(stereo.astype("<i2").tobytes())
    audio, feat = prepare_for_stt(buf.getvalue())
    if audio.size == 0 or feat.get("sample_rate") != TARGET_RATE:
        raise RuntimeError("phi audio decode failed")
    if not (0.02 <= feat.get("rms", 0.0) <= 0.12):
        raise RuntimeError("phi audio level normalization failed")
    return {
        "ok": "PHINARY_ON", "rms": feat.get("rms"), "pitch_hz": feat.get("pitch_hz"),
        "centroid_rung": feat.get("centroid_rung"),
        "phase_deg": feat.get("phase_deg"),
        "fingerprint_bands": len(feat.get("fingerprint") or []),
    }


if __name__ == "__main__":
    print(json.dumps(self_check(), indent=2))
