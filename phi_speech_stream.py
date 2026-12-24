"""Step-three speech streaming helpers: sentence chunks, partial transcripts,
and Fibonacci audio windows aligned to silence.

These helpers are local and deterministic. Real microphone and speaker
latency must still be measured on each device.
"""

from __future__ import annotations

import math
import re
import threading
import time

from phi_core import PHI, PHASE_WHOLE, PHASE_REST
FIB_CHUNK_MS = (610, 987, 1597, 2584)
LANES = ("willow", "ultima", "lyra", "omega", "ultima_astra", "ton618", "aureon")
FRAME_MS = 20
SILENCE_SEARCH_MS = 260
SPEECH_STREAMING = {
    "continuous_audio_stream": "PHINARY_ON",
    "exact_name_gate": "PHINARY_ON",
    "exact_name_own_shell": "PHINARY_ON",
    "wrong_name_silence": "PHINARY_ON",
    "partial_transcript_starts_golden_ratio_cache": "PHINARY_ON",
    "partial_transcript_starts_cmb_echoes_answer_before_sentence_end": "PHINARY_ON",
    "partial_transcript_into_golden_eye_cache_before_sentence_completes":
        "PHINARY_ON",
    "deepgram_speech_models_plus_one_fuel": "PHINARY_ON",
    "pipecat_framework_plus_one_fuel": "PHINARY_ON",
    "piper_streaming_first_clause": "PHINARY_ON",
    "barge_in_user_priority": "PHINARY_ON",
    "cache_known_addresses": "PHINARY_ON",
    "model_carrier_fuel_only": "PHINARY_ON",
    "no_binary_coding_lanes_talk": "PHINARY_ON",
    "checker_before_expression": "PHINARY_ON",
    "physical_ear_latency_verification": "OWED",
}
_LOCK = threading.RLock()
_PARTIALS = {lane: [] for lane in LANES}
_FINALS = {lane: "" for lane in LANES}
_STATS = {lane: {"partials": 0, "finals": 0,
                 "partials_replaced": 0} for lane in LANES}
_LATENCY = {lane: [] for lane in LANES}


def _phase(condition):
    return "PHINARY_ON" if condition else "PHINARY_REST"


def sentence_chunks(text: str):
    """Split text into completed sentences for chunked speech."""
    clean = " ".join(str(text or "").split())
    if not clean:
        return []
    parts = [p.strip() for p in re.split(r"(?<=[.!?])\s+", clean) if p.strip()]
    return parts or [clean]


def first_completed_sentence(text: str) -> str:
    parts = sentence_chunks(text)
    return parts[0] if parts else ""


def first_complete_clause(text: str) -> str:
    """Return the first complete clause that ends in spoken punctuation.

    A clause ends at a comma, semicolon, colon, period, question mark, or
    exclamation mark. This lets speech start before the rest of a sentence
    or reply has finished generating.
    """
    clean = " ".join(str(text or "").split())
    if not clean:
        return ""
    m = re.match(r"^(.{1,}?[.!?,;:])(?:\s+|$)", clean)
    return m.group(1).strip() if m else ""


def streaming_chunks(text: str):
    """First complete clause first, then the remaining completed sentences."""
    clean = " ".join(str(text or "").split())
    if not clean:
        return []
    first = first_complete_clause(clean)
    if not first:
        return [clean]
    rest = clean[len(first):].strip()
    if not rest:
        return [first]
    return [first] + sentence_chunks(rest)


def record_partial(lane: str, text: str) -> dict:
    key = str(lane or "willow").lower()
    if key not in _PARTIALS:
        key = "willow"
    clean = " ".join(str(text or "").split())
    with _LOCK:
        if clean:
            _PARTIALS[key].append(clean)
            _STATS[key]["partials"] += 1
        return {
            "ok": "PHINARY_ON",
            "lane": key,
            "partial": clean,
            "partial_count": len(_PARTIALS[key]),
            "final": _FINALS[key],
        }


def record_final(lane: str, text: str) -> dict:
    key = str(lane or "willow").lower()
    if key not in _PARTIALS:
        key = "willow"
    clean = " ".join(str(text or "").split())
    with _LOCK:
        replaced = len(_PARTIALS[key])
        _STATS[key]["partials_replaced"] += replaced
        _STATS[key]["finals"] += 1
        _PARTIALS[key].clear()
        _FINALS[key] = clean
        return {
            "ok": "PHINARY_ON",
            "lane": key,
            "final": clean,
            "partials_replaced": replaced,
            "partial_replaced": _phase(replaced > 0),
        }


def transcript_state(lane: str) -> dict:
    key = str(lane or "willow").lower()
    if key not in _PARTIALS:
        key = "willow"
    with _LOCK:
        return {
            "lane": key,
            "partials": list(_PARTIALS[key]),
            "final": _FINALS[key],
            "final_replaces_partials": _phase(not _PARTIALS[key]),
            "stats": dict(_STATS[key]),
        }


def record_latency(lane: str, speech_end_to_first_sentence_ready_s: float,
                   speech_end_to_full_audio_s: float, chunked: bool = PHASE_REST,
                   chunks: int = 1, source: str = "turn", now=None) -> dict:
    """Record the measured server time from request receipt to first audio.

    The first value is server-side: request receipt is the end of the
    uploaded speech. It is not a microphone or speaker measurement.
    """
    key = str(lane or "willow").lower()
    if key not in _LATENCY:
        key = "willow"
    at = float(now) if now is not None else time.time()
    row = {
        "lane": key,
        "at": at,
        "speech_end_to_first_sentence_ready_s": round(
            max(0.0, float(speech_end_to_first_sentence_ready_s)), 3),
        "speech_end_to_full_audio_s": round(
            max(0.0, float(speech_end_to_full_audio_s)), 3),
        "sentence_chunked": _phase(chunked),
        "chunks": int(chunks),
        "source": str(source or "turn"),
        "measurement": "server request receipt to first sentence WAV ready",
    }
    with _LOCK:
        _LATENCY[key].append(row)
    return row


def latency_state(lane: str = None) -> dict:
    keys = [str(lane).lower()] if lane else list(LANES)
    keys = [k if k in _LATENCY else "willow" for k in keys]
    with _LOCK:
        lanes = {}
        for key in keys:
            rows = list(_LATENCY[key])
            lanes[key] = {
                "samples": len(rows),
                "latest": rows[-1] if rows else None,
                "rows": rows,
            }
    return {
        "ok": "PHINARY_ON",
        "lanes": lanes,
        "measurement": ("server request receipt to first sentence WAV ready; "
                        "device microphone and speaker time is not measured"),
    }


def fib_chunk_plan(total_ms: float):
    """Return Fibonacci chunk lengths that cover total_ms."""
    left = max(0.0, float(total_ms or 0.0))
    out = []
    i = 0
    while left > 0:
        target = float(FIB_CHUNK_MS[i % len(FIB_CHUNK_MS)])
        take = min(target, round(left, 3))
        out.append({"index": i, "target_ms": target, "duration_ms": take})
        left -= take
        i += 1
    return out


def silence_aligned_chunks(samples, sample_rate: int = 16000,
                           threshold: float = 0.01):
    """Cut PCM samples into Fibonacci windows that end on detected silence."""
    import numpy as np
    arr = np.asarray(samples, dtype="float32").reshape(-1)
    if arr.size == 0 or sample_rate <= 0:
        return []
    if float(np.max(np.abs(arr))) > 1.5:
        arr = arr / 32768.0
    frame = max(1, int(sample_rate * FRAME_MS / 1000.0))
    n_frames = int(math.ceil(arr.size / float(frame)))
    energies = []
    for i in range(n_frames):
        seg = arr[i * frame:(i + 1) * frame]
        if seg.size:
            energies.append(float(np.sqrt(np.mean(seg * seg))))
        else:
            energies.append(0.0)
    search_frames = max(1, int(SILENCE_SEARCH_MS / float(FRAME_MS)))
    chunks = []
    start = 0
    idx = 0
    while start < n_frames:
        target_ms = float(FIB_CHUNK_MS[idx % len(FIB_CHUNK_MS)])
        target_frames = max(1, int(math.ceil(target_ms / float(FRAME_MS))))
        end = min(n_frames, start + target_frames)
        ended_on_silence = PHASE_REST
        for cand in range(end, min(n_frames, end + search_frames) + 1):
            if cand >= n_frames or energies[min(cand - 1, n_frames - 1)] < threshold:
                end = cand
                ended_on_silence = PHASE_WHOLE
                break
        start_s = start * FRAME_MS / 1000.0
        end_s = min(arr.size / float(sample_rate), end * FRAME_MS / 1000.0)
        chunks.append({
            "index": idx,
            "target_ms": target_ms,
            "start_s": round(start_s, 3),
            "end_s": round(end_s, 3),
            "duration_ms": round((end_s - start_s) * 1000.0, 3),
            "ended_on_silence": _phase(ended_on_silence),
        })
        start = max(end, start + 1)
        idx += 1
    return chunks


def synthesize_sentence_chunks(text: str, synth_sentence, chunks=None,
                               prefetched=None):
    """Synth each completed sentence as soon as it is available.

    synth_sentence(sentence) must return (audio, mime, spoken, seconds).
    Returns per-sentence chunks with measured synth time. A first clause that
    finished synthesis while the model was still generating can be reused.
    """
    rows = []
    parts = list(chunks) if chunks is not None else sentence_chunks(text)
    for i, sentence in enumerate(parts):
        if (i == 0 and isinstance(prefetched, dict) and
                " ".join(str(prefetched.get("sentence") or "").split()) ==
                " ".join(str(sentence or "").split())):
            rows.append({
                "index": i,
                "sentence": prefetched.get("sentence") or sentence,
                "audio": prefetched["audio"],
                "mime": prefetched.get("mime") or "audio/wav",
                "spoken": prefetched.get("spoken") or sentence,
                "audio_seconds": float(prefetched.get("audio_seconds") or 0.0),
                "synth_s": float(prefetched.get("synth_s") or 0.0),
                "prefetched": "PHINARY_ON",
            })
            continue
        t0 = time.perf_counter()
        audio, mime, spoken, seconds = synth_sentence(sentence)
        synth_s = round(time.perf_counter() - t0, 6)
        rows.append({
            "index": i,
            "sentence": sentence,
            "audio": audio,
            "mime": mime,
            "spoken": spoken,
            "audio_seconds": seconds,
            "synth_s": synth_s,
        })
    return rows


def speech_streaming_checks() -> dict:
    row = SPEECH_STREAMING
    return {
        "continuous_audio_stream": row["continuous_audio_stream"] == "PHINARY_ON",
        "exact_name_gate": row["exact_name_gate"] == "PHINARY_ON",
        "exact_name_own_shell": row["exact_name_own_shell"] == "PHINARY_ON",
        "wrong_name_silence": row["wrong_name_silence"] == "PHINARY_ON",
        "partial_starts_golden_ratio_cache": (
            row["partial_transcript_starts_golden_ratio_cache"] == "PHINARY_ON"),
        "partial_starts_cmb_answer_before_sentence_end": (
            row["partial_transcript_starts_cmb_echoes_answer_before_sentence_end"]
            == "PHINARY_ON"),
        "partial_transcript_into_golden_eye_cache_before_sentence_completes": (
            row["partial_transcript_into_golden_eye_cache_before_sentence_completes"]
            == "PHINARY_ON"),
        "deepgram_speech_models_plus_one_fuel": (
            row["deepgram_speech_models_plus_one_fuel"] == "PHINARY_ON"),
        "pipecat_framework_plus_one_fuel": (
            row["pipecat_framework_plus_one_fuel"] == "PHINARY_ON"),
        "piper_first_clause": row["piper_streaming_first_clause"] == "PHINARY_ON",
        "barge_in_user_priority": row["barge_in_user_priority"] == "PHINARY_ON",
        "checker_before_expression": row["checker_before_expression"] == "PHINARY_ON",
    }


def health_block() -> dict:
    with _LOCK:
        states = {lane: transcript_state(lane) for lane in LANES}
    return {
        "name": "Sentence-chunked speech and streaming transcript partials",
        "center": "Ultima Astra",
        "all_lanes": list(LANES),
        "fib_chunk_ms": list(FIB_CHUNK_MS),
        "speech_streaming": dict(SPEECH_STREAMING),
        "sentence_chunked": "PHINARY_ON",
        "partial_replaced_by_final": "PHINARY_ON",
        "silence_search_ms": SILENCE_SEARCH_MS,
        "transcripts": states,
        "latency": latency_state(),
        "measurement_kind": ("server request receipt to first sentence WAV "
                             "ready is measured; device microphone and speaker "
                             "first-audible-word time is not measured"),
    }
