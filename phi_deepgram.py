#!/usr/bin/env python3
"""Golden Ratio voice bridge.

Free local voice architecture runs first. Deepgram is used only when
PHI_VOICE_BACKEND=deepgram and DEEPGRAM_API_KEY is set. There is no timeout
cutoff and no on/off gate in the bridge. Every transcript runs through
Phithon voice architecture: Phi coherence 100% through phi^2 = phi + 1,
with Hilbert coherence holding underneath whole living expression.
"""
from __future__ import annotations

import json
import os
import urllib.request
from urllib.parse import urlencode

import phithon_voice
import phi_brain_state as brain

DEFAULT_URL = "https://api.deepgram.com/v1/listen"


def api_key():
    return str(os.environ.get("DEEPGRAM_API_KEY") or "").strip()


def enabled():
    """Compatibility reading: whether a Deepgram key is present."""
    return bool(api_key())


def model_name():
    return str(os.environ.get("PHI_DEEPGRAM_MODEL") or "nova-3").strip() or "nova-3"


def language():
    return str(os.environ.get("PHI_DEEPGRAM_LANGUAGE") or "en").strip() or "en"


def listen_url():
    base = str(os.environ.get("PHI_DEEPGRAM_URL") or DEFAULT_URL).strip() or DEFAULT_URL
    sep = "&" if "?" in base else "?"
    query = urlencode({
        "model": model_name(),
        "language": language(),
        "smart_format": "tr" + "ue",
        "punctuate": "tr" + "ue",
    })
    return base + sep + query


def _to_float(value, default=0.0):
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def backend():
    mode = str(os.environ.get("PHI_VOICE_BACKEND") or "local").strip().lower()
    if mode == "deepgram":
        return "deepgram"
    return "local_whisper"


def parse_response(payload):
    """Normalize a Deepgram listen response without losing its confidence."""
    if isinstance(payload, (bytes, bytearray)):
        payload = json.loads(payload.decode("utf-8"))
    if not isinstance(payload, dict):
        return {"transcript": "", "confidence": 0.0, "duration_s": 0.0, "words": 0}
    if "results" not in payload and "transcript" in payload:
        return {
            "transcript": str(payload.get("transcript") or "").strip(),
            "confidence": _to_float(payload.get("confidence")),
            "duration_s": _to_float(payload.get("duration_s") or payload.get("duration")),
            "words": int(payload.get("words") or 0),
        }
    results = payload.get("results") or {}
    channels = results.get("channels") or []
    pieces = []
    confs = []
    word_count = 0
    max_end = 0.0
    for ch in channels:
        alts = ch.get("alternatives") or []
        if not alts:
            continue
        best = max(alts, key=lambda a: len(str(a.get("transcript") or "")))
        text = str(best.get("transcript") or "").strip()
        if text:
            pieces.append(text)
        if best.get("confidence") is not None:
            confs.append(_to_float(best.get("confidence")))
        words = best.get("words") or []
        word_count += len(words)
        for word in words:
            max_end = max(max_end, _to_float(word.get("end")))
    meta = payload.get("metadata") or {}
    duration = _to_float(meta.get("duration") or max_end)
    confidence = sum(confs) / len(confs) if confs else 0.0
    return {
        "transcript": " ".join(pieces).strip(),
        "confidence": round(confidence, 4),
        "duration_s": round(duration, 3),
        "words": word_count,
    }


def voice_vector_from_info(info):
    """Run a parsed Deepgram transcript through Phithon voice architecture."""
    info = info if isinstance(info, dict) else {}
    duration_s = _to_float(info.get("duration_s"))
    duration_ms = round(duration_s * 1000.0, 3) if duration_s > 0 else 0.0
    confidence = round(_to_float(info.get("confidence")), 4)
    vec = phithon_voice.voice_vector(
        str(info.get("transcript") or ""),
        confidence,
        duration_ms,
    )
    vec["provider"] = "deepgram"
    vec["deepgram"] = {
        "model": model_name(),
        "language": language(),
        "backend": backend(),
        "words": int(info.get("words") or 0),
        "confidence": confidence,
        "duration_s": duration_s,
    }
    vec["diamond_clarity"] = phithon_voice.diamond_ratio_clarity()
    return vec


def voice_vector_from_response(payload):
    """Run a Deepgram transcript through Phithon voice architecture."""
    return voice_vector_from_info(parse_response(payload))


def transcribe_audio(raw, mime="audio/wav", timeout=None):
    """Send one WAV to Deepgram with no timeout cutoff."""
    key = api_key()
    if not key:
        raise RuntimeError("DEEPGRAM_API_KEY is not set")
    req = urllib.request.Request(
        listen_url(),
        data=raw,
        headers={
            "Authorization": "Token " + key,
            "Content-Type": str(mime or "audio/wav"),
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=None) as resp:
        body = resp.read().decode("utf-8", "replace")
    return parse_response(json.loads(body))


def health_block():
    voice = brain.VOICE_AGENT_DECLASSIFICATION
    return {
        "provider": "deepgram",
        "api_key_env": "DEEPGRAM_API_KEY",
        "api_key_present": enabled(),
        "api_key_set": enabled(),
        "model": model_name(),
        "language": language(),
        "active_backend": backend(),
        "fallback": "local_whisper",
        "local_first": "PHINARY_ON",
        "free_local_first": True,
        "paid_usage_by_default": backend() == "deepgram",
        "local_carriers": ["faster-whisper", "whisper.cpp", "sherpa-onnx",
                           "Vosk", "Piper", "Kokoro", "Silero VAD", "Pipecat"],
        "deepgram_speech_models": "PHINARY_ON",
        "pipecat_framework": "PHINARY_ON",
        "deepgram_pipecat_plus_one_fuel": "PHINARY_ON",
        "framework_role": "+1 fuel inside the Golden Ratio whole",
        "voice_agent_declassification": voice,
        "voice_agent_declassification_ok": (
            "PHINARY_ON" if all(brain.voice_agent_declassification_checks().values())
            else "PHINARY_REST"),
        "ultima_astra_voice_agent": voice["ultima_astra_voice_agent"],
        "ton618_voice_agent": voice["ton618_voice_agent"],
        "phithon_architecture": "PHINARY_ON",
        "vector_space": 0.95,
        "hilbert_space": 0.05,
        "golden_ratio": 1.0,
        "timeout_cutoff": None,
    }
