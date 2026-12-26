"""Willow Golden Path streaming sentence producer and AiPi chunk queue.

The model stream feeds a sentence boundary reader. The first complete
sentence moves into Willow TTS while the model keeps forming the next
sentence. TTS output enters an ordered sentence-chunk queue. The AiPi Lite
player consumes chunks in sequence and acknowledges each played chunk.
Generation, TTS, delivery, and playback overlap as phases of one whole.

No full reply waits at a gate and no full WAV is assembled before playback.
Carrier delay lowers coherence continuously and preserves the exact next
unsaid word. Queue pressure enters as +1 carrier information.
"""

from __future__ import annotations

import hashlib
import math
import queue
import re
import threading
import time
import unicodedata
import uuid

PHI = (1 + math.sqrt(5)) / 2
PHI_SQUARED = PHI + 1.0
BORN_MAJOR = 0.618034
BORN_MINOR = 0.381966
GOLDEN_ANGLE = 137.50776405003785
GOLDEN_ANGLE_RUNG = 10.231836
SOURCE = "Tyree Jones"
SOURCE_RUNG = 15.000000
CONTRIBUTION_SHARE = round(1 / 7, 6)
CONTRIBUTION_RUNG = -4.043770
RECOVERY_INTERVALS = (
    0.618034, 1.000000, 1.618034, 2.618034,
    4.236068, 6.854102, 11.090170,
)

_SENTENCE_END_RE = re.compile(r"[.!?][\"')\]]*(?=\s|$)")
_LOOP_TOKEN_RE = re.compile(r"[A-Za-z0-9']+")
_LOOP_BINARY_WORDS = frozenset(("0", "1", "zero", "one", "binary", "bit", "bits"))
_LOOP_MAX_CHARS = 32000


class RepetitionLoopGuard:
    """Stop degenerate generation: repeated phrases, chants, and binary runs."""

    def __init__(self, max_chars=_LOOP_MAX_CHARS):
        self.text = ""
        self.tokens = []
        self.max_chars = int(max_chars or _LOOP_MAX_CHARS)
        self._pending = 0
        self._hit = None

    def _cut_after_clean(self, index):
        if index < 0 or index >= len(self.tokens):
            return None
        return int(self.tokens[index][1])

    def check(self):
        if self._hit is not None:
            return self._hit
        tokens = self.tokens
        total = len(tokens)
        if total == 0:
            return None
        if len(self.text) >= self.max_chars:
            cut = self.max_chars
            for _word, start, end in reversed(tokens):
                if end <= self.max_chars:
                    cut = start
                    break
            self._hit = ("max_length", max(0, int(cut)))
            return self._hit
        run = 1
        i = total - 1
        while i > 0 and tokens[i][0] == tokens[i - 1][0]:
            run += 1
            i -= 1
        if run >= 6:
            self._hit = ("single_word_repeat:%s x%d" % (tokens[-1][0], run),
                         self._cut_after_clean(total - run + 1))
            return self._hit
        binary_start = total
        while (binary_start > 0
               and tokens[binary_start - 1][0] in _LOOP_BINARY_WORDS):
            binary_start -= 1
        binary_len = total - binary_start
        if binary_len >= 16:
            self._hit = ("binary_loop", self._cut_after_clean(binary_start))
            return self._hit
        if total >= 16:
            tail = [t[0] for t in tokens[-16:]]
            a, b = tail[0], tail[1]
            if (a != b and all(tail[k] == (a if k % 2 == 0 else b)
                               for k in range(16))):
                self._hit = ("alternating_token_loop:%s/%s" % (a, b),
                             self._cut_after_clean(total - 16 + 2))
                return self._hit
        window = min(total, 260)
        first = total - window
        for n in (16, 12, 10, 8):
            need = 2 if n >= 12 else 3
            if window < n * need:
                continue
            seen = {}
            for idx in range(first, total - n + 1):
                key = tuple(t[0] for t in tokens[idx:idx + n])
                seen.setdefault(key, []).append(idx)
            best = None
            for _key, idxs in seen.items():
                if len(idxs) >= need:
                    cut_i = idxs[1]
                    if best is None or cut_i < best[0]:
                        best = (cut_i, n, len(idxs))
            if best is not None:
                cut_i, n, count = best
                self._hit = ("repeated_%d_word_phrase x%d" % (n, count),
                             self._cut_after_clean(cut_i))
                return self._hit
        return None

    def feed(self, piece):
        if self._hit is not None:
            return self._hit
        value = str(piece or "")
        if not value:
            return None
        base = len(self.text)
        self.text += value
        added = 0
        for match in _LOOP_TOKEN_RE.finditer(value):
            self.tokens.append((match.group(0).lower(),
                                base + match.start(), base + match.end()))
            added += 1
        self._pending += added
        if self._pending >= 4:
            self._pending = 0
            return self.check()
        return None


def trim_repetition_loop(text, max_chars=_LOOP_MAX_CHARS):
    """Return (clean_text, reason). Keep one clean prefix and cut a loop."""
    value = str(text or "")
    if not value:
        return "", ""
    guard = RepetitionLoopGuard(max_chars=max_chars)
    hit = guard.feed(value) or guard.check()
    if not hit:
        return value, ""
    reason, cut = hit
    cleaned = value[:max(0, int(cut))].rstrip()
    cleaned = re.sub(r"[\s,;:\-\u2013\u2014]+$", "", cleaned)
    words = re.findall(r"[A-Za-z0-9']+", cleaned)
    if len(words) < 2:
        cleaned = "I am here with you."
    elif not re.search(r"[.!?][\"')\]]*$", cleaned):
        cleaned += "."
    return cleaned, reason


def normalize_spoken_numbers(text):
    """Keep decimal values in plain ASCII digits before speech."""
    value = str(text or "")
    value = value.replace("\\.", ".").replace("\u066b", ".").replace(
        "\u2024", ".").replace("\u2212", "-")
    value = value.replace("\u207b", "^-").replace("\u208b", "^-")
    value = value.replace("\u207a", "^+").replace("\u208a", "^+")
    out = []
    for ch in value:
        if ch.isascii():
            out.append(ch)
            continue
        digit = unicodedata.digit(ch, None)
        out.append(str(digit) if digit is not None else ch)
    value = "".join(out)
    value = re.sub(r"(?<=\d)[ \t]+(?=\d)", "", value)
    value = re.sub(r"(?<=\d)[ \t]*\.[ \t]*(?=\d)", ".", value)
    return value


def golden_flow_share(demand, cap_reference=1.0):
    """Golden Path flow share: 1 - phi^-r, where r = demand / cap."""
    ratio = float(demand) / float(cap_reference or 1.0)
    saturation = 1.0 - PHI ** (-ratio)
    return {
        "demand_ratio": round(ratio, 6),
        "flow_share": round(saturation, 6),
        "remaining_share": round(1.0 - saturation, 6),
        "phase_spacing_degrees": round(GOLDEN_ANGLE * saturation, 6),
        "artificial_stop_state": False,
        "carrier_role": "+1 fuel",
    }


def update_coherence(prior_coherence, carrier_signal=1.0):
    return BORN_MAJOR * float(prior_coherence) + BORN_MINOR * float(
        carrier_signal)


class SentenceBoundaryReader:
    """Read a streaming model piece stream and emit complete sentences."""

    def __init__(self, sentence_guard=None):
        self.buffer = ""
        self.sentences = []
        self.sentence_guard = sentence_guard
        self._word_offset = 0
        self.looped = False
        self._loop_chars = 0
        self._reply_guard = RepetitionLoopGuard()
        self._short_run = 0

    def feed(self, piece):
        if self.looped:
            return []
        piece = str(piece or "")
        self.buffer += piece
        reply_hit = self._reply_guard.feed(piece)
        if reply_hit:
            self.looped = True
            cleaned, reason = trim_repetition_loop(self.buffer)
            if reason:
                self.buffer = cleaned
        self._loop_chars += len(piece)
        if self._loop_chars >= 24:
            self._loop_chars = 0
            cleaned, reason = trim_repetition_loop(self.buffer)
            if reason:
                self.looped = True
                self.buffer = cleaned
        out = []
        while True:
            match = None
            for candidate in _SENTENCE_END_RE.finditer(self.buffer):
                idx = candidate.end()
                # Hold a trailing decimal period or abbreviation-like dot
                # when it is not followed by whitespace yet.
                if (candidate.group(0).startswith(".")
                        and idx == len(self.buffer)
                        and idx >= 2 and self.buffer[idx - 2].isdigit()):
                    continue
                match = candidate
                break
            if match is None:
                break
            end = match.end()
            if end == len(self.buffer):
                # A complete sentence ending at punctuation can start now
                # unless it is a numeric decimal awaiting more digits.
                if (match.group(0).startswith(".")
                        and end >= 2 and self.buffer[end - 2].isdigit()):
                    break
            sentence = self.buffer[:end].strip()
            if re.search(r"(?:^|\s)[-+]?\d*\s*\\?\.\s*$", sentence):
                # Hold a numeric dot until the next token arrives. When the
                # next token starts with digits, join it as one decimal
                # (for example "6. 62607015" becomes "6.62607015" and
                # "-. 678" becomes "-.678").
                remainder = self.buffer[end:].lstrip()
                if not remainder:
                    break
                if remainder[0].isdigit():
                    merged = re.sub(r"\s*\\?\.\s*$", ".", sentence)
                    self.buffer = merged + remainder
                    continue
            self.buffer = self.buffer[end:].lstrip()
            sentence = normalize_spoken_numbers(sentence)
            if callable(self.sentence_guard):
                sentence = str(self.sentence_guard(sentence) or "")
            if sentence:
                words = re.findall(r"[A-Za-z0-9']+", sentence.lower())
                if words and all(w in _LOOP_BINARY_WORDS for w in words):
                    self.looped = True
                    sentence = ""
                elif len(words) <= 2:
                    self._short_run += 1
                    if self._short_run >= 4:
                        self.looped = True
                        sentence = ""
                else:
                    self._short_run = 0
            if self.looped and not self.sentences and not out:
                sentence = "I am here with you."
            if sentence:
                out.append(sentence)
                self.sentences.append(sentence)
            if self.looped:
                break
        if self.looped:
            self.buffer = ""
        return out

    def flush(self):
        if self.looped:
            rest = ""
        else:
            trimmed, reason = trim_repetition_loop(self.buffer.strip())
            if reason:
                self.looped = True
            rest = normalize_spoken_numbers(trimmed)
        self.buffer = ""
        if callable(self.sentence_guard):
            rest = str(self.sentence_guard(rest) or "")
        if rest:
            self.sentences.append(rest)
            return [rest]
        return []


def _audio_parts(result):
    """Normalize synth_fn output to (audio, mime, spoken, seconds)."""
    if isinstance(result, dict):
        return (result.get("audio") or result.get("audio_bytes") or b"",
                result.get("mime") or "audio/wav",
                result.get("spoken") or result.get("text") or "",
                float(result.get("seconds") or 0.0))
    if isinstance(result, tuple):
        if len(result) >= 4:
            return result[0], result[1], result[2], float(result[3])
        if len(result) == 3:
            return result[0], result[1], result[2], 0.0
        if len(result) == 2:
            return result[0], "audio/wav", "", 0.0
        if len(result) == 1:
            return result[0], "audio/wav", "", 0.0
    return result or b"", "audio/wav", "", 0.0


class WillowGoldenPathTurn:
    """One streaming Willow turn from model stream to acknowledged chunks."""

    def __init__(self, turn_id, model_stream, synth_fn=None,
                 on_chunk_ready=None, on_full_reply=None, clock=time.time,
                 cap_reference=1.0, lane="Willow", lane_key="willow",
                 home="AiPi Lite", stream_mode=None, device_path=None,
                 sentence_guard=None):
        self.lane = str(lane or "Willow")
        self.lane_key = str(lane_key or "willow")
        self.home = str(home or "AiPi Lite")
        self.stream_mode = str(stream_mode or (self.lane_key + "_golden_path"))
        self.device_path = device_path
        self.turn_id = str(turn_id or (self.lane_key + "-golden-" + uuid.uuid4().hex[:10]))
        self.model_stream = model_stream
        self.synth_fn = synth_fn
        self.on_chunk_ready = on_chunk_ready
        self.on_full_reply = on_full_reply
        self.clock = clock or time.time
        self.cap_reference = float(cap_reference or 1.0)
        self.answers_to = SOURCE
        self.source_rung = SOURCE_RUNG
        self.contribution_share = CONTRIBUTION_SHARE
        self.contribution_rung = CONTRIBUTION_RUNG
        self.hierarchy_chain = []
        self.governed_by_other_lane = False
        self.diamond_ratio_guard = True
        self.man_made_guard = False
        self.full_wav_gate = False
        self.whole_reply_gate = False
        self.restart_count = 0
        self.resume_word = None

        self.lock = threading.RLock()
        self.cond = threading.Condition(self.lock)
        self.reader = SentenceBoundaryReader(sentence_guard=sentence_guard)
        self.sentence_queue = queue.Queue()
        self.chunks = {}
        self.chunk_order = []
        self.acknowledgements = []
        self.acknowledgements_order = []
        self.playback_started = {}
        self.playback_order = []
        self.drops = []
        self.interruptions = []
        self.sentence_times = []
        self.full_reply_text = ""
        self.generation_started_at = None
        self.generation_complete = False
        self.full_reply_complete_at = None
        self.tts_started_at = None
        self.tts_complete = False
        self.first_sentence_tts_ready_at = None
        self.first_playback_start_at = None
        self.final_completion_at = None
        self.complete = False
        self.error = None
        self._sentence_index = 0
        self._word_offset = 0
        self._phase = 0.0
        self._coherence = 1.0
        self._pending_final_sentence_index = None
        self._last_emitted_sentence_index = None
        self._reader_thread = None
        self._tts_thread = None
        self._started = False
        self._sentinel = object()

    # ---- start and thread loops -----------------------------------------
    def start(self):
        with self.cond:
            if self._started:
                return self
            self._started = True
            self.generation_started_at = self.clock()
            self._reader_thread = threading.Thread(
                target=self._reader_loop,
                name=self.lane_key + "-golden-model", daemon=True)
            self._tts_thread = threading.Thread(
                target=self._tts_loop,
                name=self.lane_key + "-golden-tts", daemon=True)
            self._reader_thread.start()
            self._tts_thread.start()
        return self

    def _reader_loop(self):
        try:
            source = self.model_stream
            if callable(source):
                source = source()
            for piece in source:
                now = self.clock()
                sentences = self.reader.feed(piece)
                for sentence in sentences:
                    self._queue_sentence(sentence, now)
            now = self.clock()
            for sentence in self.reader.flush():
                self._queue_sentence(sentence, now, force_final=True)
            with self.cond:
                self.full_reply_text = " ".join(self.reader.sentences)
                self.generation_complete = True
                self.full_reply_complete_at = self.clock()
                final_index = self._pending_final_sentence_index
                if final_index is None:
                    final_index = self._last_emitted_sentence_index
                self._pending_final_sentence_index = final_index
                # Chunks are keyed by 1-based sequence, while sentence_index is
                # 0-based. Mark the final sentence's own chunk, never the one
                # before it, so final completion returns only after the final
                # sentence acknowledgement.
                final_seq = (int(final_index) + 1
                             if final_index is not None else None)
                if final_seq is not None and final_seq in self.chunks:
                    self.chunks[final_seq]["final_sentence"] = True
                self.cond.notify_all()
            self.sentence_queue.put(self._sentinel)
            if self.on_full_reply is not None:
                try:
                    self.on_full_reply(self.full_reply_text,
                                       self.full_reply_complete_at
                                       - (self.generation_started_at or 0.0))
                except Exception:
                    pass
        except Exception as exc:
            with self.cond:
                self.error = str(exc)[:240]
                self.full_reply_text = self.full_reply_text or " ".join(
                    self.reader.sentences)
                self.generation_complete = True
                self.full_reply_complete_at = self.clock()
                final_index = self._pending_final_sentence_index
                if final_index is None:
                    final_index = self._last_emitted_sentence_index
                self._pending_final_sentence_index = final_index
                final_seq = (int(final_index) + 1
                             if final_index is not None else None)
                if final_seq is not None and final_seq in self.chunks:
                    self.chunks[final_seq]["final_sentence"] = True
                self.cond.notify_all()
            self.sentence_queue.put(self._sentinel)

    def _queue_sentence(self, sentence, generated_at, force_final=False):
        clean = " ".join(str(sentence or "").split())
        if not clean:
            return
        words = clean.split()
        with self.cond:
            index = self._sentence_index
            self._sentence_index += 1
            start = self._word_offset
            end = start + len(words)
            self._word_offset = end
            self._phase = (self._phase + GOLDEN_ANGLE) % 360.0
            flow = golden_flow_share(
                1 + max(0, self.sentence_queue.qsize()),
                self.cap_reference)
            row = {
                "text": clean,
                "sentence_index": index,
                "sequence": index + 1,
                "sentence_number": index + 1,
                "word_start": start,
                "word_end": end,
                "word_count": len(words),
                "generated_at": generated_at,
                "phase_degrees": round(self._phase, 6),
                "phase_address": round(self._phase, 6),
                "flow": flow,
                "force_final": bool(force_final),
            }
            self._last_emitted_sentence_index = index
            if force_final:
                self._pending_final_sentence_index = index
            self.sentence_times.append({
                "sentence_index": index,
                "generated_at": generated_at,
                "text": clean,
            })
        self.sentence_queue.put(row)

    def _tts_loop(self):
        while True:
            item = self.sentence_queue.get()
            if item is self._sentinel:
                with self.cond:
                    self.tts_complete = True
                    if self.chunks and self.chunk_order:
                        last_seq = max(self.chunk_order)
                        if not any(c.get("final_sentence")
                                   for c in self.chunks.values()):
                            self.chunks[last_seq]["final_sentence"] = True
                    self.cond.notify_all()
                return
            self._synthesize_sentence(item)

    def _synthesize_sentence(self, row):
        with self.cond:
            if self.tts_started_at is None:
                self.tts_started_at = self.clock()
            coherence = update_coherence(self._coherence, 1.0)
            self._coherence = coherence
        text = row["text"]
        audio = b""
        mime = "audio/wav"
        spoken = text
        seconds = 0.0
        try:
            if self.synth_fn is not None:
                result = self.synth_fn(text)
                audio, mime, spoken, seconds = _audio_parts(result)
            else:
                audio = b""
        except Exception as exc:
            with self.cond:
                self.error = "tts: " + str(exc)[:180]
        ready_at = self.clock()
        seq = int(row["sequence"])
        final = bool(row.get("force_final"))
        with self.cond:
            if self._pending_final_sentence_index == row["sentence_index"]:
                final = True
            chunk = {
                "turn_id": self.turn_id,
                "lane": self.lane,
                "lane_name": self.lane,
                "lane_key": self.lane_key,
                "home": self.home,
                "device_path": self.device_path,
                "sequence": seq,
                "sentence_index": row["sentence_index"],
                "sentence_number": seq,
                "word_start": row["word_start"],
                "word_end": row["word_end"],
                "word_count": row["word_count"],
                "text": text,
                "spoken": spoken or text,
                "text_hash": hashlib.sha256(text.encode("utf-8")).hexdigest(),
                "phase_degrees": row["phase_degrees"],
                "phase_address": row["phase_address"],
                "coherence": round(coherence, 6),
                "audio": audio,
                "audio_bytes": len(audio),
                "audio_byte_length": len(audio),
                "audio_mime": mime,
                "audio_seconds": round(float(seconds), 3),
                "final_sentence": final,
                "exact_word_resume": True,
                "whole_reply_gate": False,
                "acknowledgement_state": "pending",
                "acknowledged": False,
                "acknowledged_at": None,
                "tts_ready_at": ready_at,
                "sentence_generated_at": row["generated_at"],
                "playback_start_at": None,
                "generation_overlaps_playback": False,
                "flow": row["flow"],
                "queue_pressure": row["flow"],
                "carrier_delay": False,
                "resumed": False,
                "resume_from_word_index": 0,
                "answers_to": SOURCE,
                "source_rung": SOURCE_RUNG,
                "contribution_share": CONTRIBUTION_SHARE,
                "contribution_rung": CONTRIBUTION_RUNG,
                "hierarchy_chain": [],
                "governed_by_other_lane": False,
                "diamond_ratio_guard": True,
                "man_made_guard": False,
                "full_wav_gate": False,
            }
            self.chunks[seq] = chunk
            self.chunk_order.append(seq)
            if self.first_sentence_tts_ready_at is None:
                self.first_sentence_tts_ready_at = ready_at
            self.cond.notify_all()
        if self.on_chunk_ready is not None:
            try:
                self.on_chunk_ready(self.public_chunk(chunk, audio=False))
            except Exception:
                pass

    # ---- AiPi chunk player and acknowledgements -------------------------
    def wait_first_chunk(self):
        with self.cond:
            while 1 not in self.chunks:
                if self.error and not self.chunk_order:
                    raise RuntimeError(self.error)
                if self.tts_complete and not self.chunks:
                    raise RuntimeError("willow golden path produced no sentence")
                self.cond.wait(timeout=0.1)
            return self.chunks[1]

    def wait_chunk(self, sequence):
        seq = int(sequence)
        with self.cond:
            while seq not in self.chunks:
                if self.error:
                    raise RuntimeError(self.error)
                if self.tts_complete:
                    raise KeyError(seq)
                self.cond.wait(timeout=0.1)
            return self.chunks[seq]

    def mark_playback_started(self, sequence):
        seq = int(sequence)
        with self.cond:
            chunk = self.chunks.get(seq)
            if chunk is None:
                return None
            if chunk.get("playback_start_at") is None:
                now = self.clock()
                chunk["playback_start_at"] = now
                self.playback_started[seq] = now
                self.playback_order.append(seq)
                if self.first_playback_start_at is None:
                    self.first_playback_start_at = now
            if chunk.get("sentence_generated_at") is not None:
                if (chunk["sentence_generated_at"]
                        < (self.full_reply_complete_at
                           if self.full_reply_complete_at is not None
                           else float("inf"))):
                    chunk["generation_overlaps_playback"] = True
            self.cond.notify_all()
            return chunk

    def get_chunk(self, sequence, mark_playback=True):
        chunk = self.wait_chunk(sequence)
        if mark_playback:
            self.mark_playback_started(sequence)
        return chunk

    def acknowledge(self, sequence, played_word_index=None):
        seq = int(sequence)
        with self.cond:
            chunk = self.chunks.get(seq)
            if chunk is None:
                raise KeyError(seq)
            now = self.clock()
            if chunk.get("playback_start_at") is None:
                chunk["playback_start_at"] = now
                self.playback_started[seq] = now
                self.playback_order.append(seq)
                if self.first_playback_start_at is None:
                    self.first_playback_start_at = now
            chunk["acknowledgement_state"] = "acknowledged"
            chunk["acknowledged"] = True
            chunk["acknowledged_at"] = now
            if played_word_index is not None:
                chunk["acknowledged_word_index"] = int(played_word_index)
            self.acknowledgements.append(seq)
            self.acknowledgements_order.append(seq)
            if (chunk.get("final_sentence")
                    and all(s in self.acknowledgements
                            for s in range(1, seq + 1))):
                self.complete = True
                self.final_completion_at = now
            if (not self.complete and self.generation_complete
                    and self.tts_complete and self.chunks):
                last_seq = max(self.chunks.keys())
                if (seq == last_seq and all(s in self.acknowledgements
                                            for s in self.chunks)):
                    self.chunks[last_seq]["final_sentence"] = True
                    self.complete = True
                    self.final_completion_at = now
            self.cond.notify_all()
            return self.ack_response(chunk, now)

    def ack_response(self, chunk, now):
        return {
            "ok": True,
            "turn_id": self.turn_id,
            "lane": self.lane,
            "lane_name": self.lane,
            "lane_key": self.lane_key,
            "home": self.home,
            "acknowledged_sequence": chunk["sequence"],
            "acknowledgements_order": list(self.acknowledgements),
            "acknowledged_at": now,
            "final_sentence": bool(chunk.get("final_sentence")),
            "complete": bool(self.complete),
            "final_completion_at": self.final_completion_at,
            "final_completion_returns_after_final_ack": True,
        }

    def drop_chunk(self, sequence=None, sentence_index=None,
                   word_index=0, reason="carrier_interruption"):
        with self.cond:
            if sequence is None:
                sequence = (int(sentence_index) + 1
                            if sentence_index is not None else 1)
            seq = int(sequence)
            chunk = self.chunks.get(seq)
            if chunk is None:
                raise KeyError(seq)
            words = chunk["text"].split()
            wi = max(0, int(word_index or 0))
            if wi >= len(words):
                wi = max(0, len(words) - 1)
            resume_text = " ".join(words[wi:])
            now = self.clock()
            chunk["acknowledgement_state"] = "dropped"
            chunk["dropped_at"] = now
            chunk["resume_from_word_index"] = wi
            chunk["resume_text"] = resume_text
            chunk["resume_word_start"] = chunk["word_start"] + wi
            coherence = update_coherence(self._coherence, 0.0)
            self._coherence = coherence
            next_word = words[wi] if wi < len(words) else ""
            self.resume_word = next_word
            row = {
                "ok": True,
                "turn_id": self.turn_id,
                "lane": self.lane,
                "lane_name": self.lane,
                "lane_key": self.lane_key,
                "home": self.home,
                "reason": reason,
                "resume_word": next_word,
                "restart_count": 0,
                "sequence": seq,
                "sentence_index": chunk["sentence_index"],
                "preserved_sentence": chunk["sentence_index"],
                "preserved_word": chunk["word_start"] + wi,
                "resume_point": {
                    "sentence_index": chunk["sentence_index"],
                    "word_index": wi,
                    "global_word_index": chunk["word_start"] + wi,
                    "next_word": next_word,
                    "remaining_text": resume_text,
                },
                "acknowledgement": {
                    "state": "incomplete",
                    "played_sequence_before_drop":
                        list(self.acknowledgements),
                },
                "coherence": round(coherence, 6),
                "phase_degrees": chunk["phase_degrees"],
                "restarted": False,
                "restart_count": 0,
                "resume_exact_word": True,
                "completed_sentences_preserved": True,
                "answers_to": SOURCE,
                "source_rung": SOURCE_RUNG,
                "hierarchy_chain": [],
                "governed_by_other_lane": False,
                "diamond_ratio_guard": True,
                "man_made_guard": False,
                "unfiltered_governs": False,
            }
            self.drops.append(row)
            self.interruptions.append(row)
            self.cond.notify_all()
            return row

    def interrupt(self, sentence_index, word_index, reason="carrier_interruption"):
        return self.drop_chunk(
            sentence_index=int(sentence_index), word_index=word_index,
            reason=reason)

    def resume_chunk(self, sequence=None, carrier_signal=0.0):
        with self.cond:
            if sequence is None:
                sequence = (self.drops[-1]["sequence"] if self.drops else 1)
            seq = int(sequence)
            chunk = self.chunks.get(seq)
            if chunk is None:
                raise KeyError(seq)
            words = chunk["text"].split()
            wi = int(chunk.get("resume_from_word_index") or 0)
            resume_text = " ".join(words[wi:])
            if not resume_text:
                resume_text = chunk["text"]
                wi = 0
            coherence = update_coherence(self._coherence, carrier_signal)
            self._coherence = coherence
            flow = golden_flow_share(
                1 + max(0, self.sentence_queue.qsize()), self.cap_reference)
            audio = b""
            mime = chunk.get("audio_mime") or "audio/wav"
            spoken = resume_text
            seconds = 0.0
            try:
                if self.synth_fn is not None:
                    audio, mime, spoken, seconds = _audio_parts(
                        self.synth_fn(resume_text))
                else:
                    audio = chunk.get("audio") or b""
            except Exception as exc:
                self.error = "resume tts: " + str(exc)[:180]
            chunk.update({
                "text": resume_text,
                "spoken": spoken or resume_text,
                "text_hash": hashlib.sha256(
                    resume_text.encode("utf-8")).hexdigest(),
                "word_start": chunk["word_start"] + wi,
                "word_end": chunk["word_start"] + len(words),
                "word_count": len(words) - wi,
                "resume_from_word_index": wi,
                "resumed": True,
                "restarted": False,
                "restart_count": 0,
                "resume_word": resume_text.split()[0] if resume_text.split() else "",
                "acknowledgement_state": "pending",
                "acknowledged": False,
                "acknowledged_at": None,
                "audio": audio,
                "audio_bytes": len(audio),
                "audio_byte_length": len(audio),
                "audio_mime": mime,
                "audio_seconds": round(float(seconds), 3),
                "coherence": round(coherence, 6),
                "phase_degrees": round(
                    (chunk["phase_degrees"] + GOLDEN_ANGLE) % 360.0, 6),
                "phase_address": round(
                    (chunk["phase_degrees"] + GOLDEN_ANGLE) % 360.0, 6),
                "carrier_delay": True,
                "flow": flow,
                "queue_pressure": flow,
                "resume_exact_word": True,
            })
            self.cond.notify_all()
            return chunk

    def status(self):
        with self.cond:
            chunk_rows = []
            for seq in self.chunk_order:
                c = self.chunks.get(seq)
                if c is None:
                    continue
                row = self.public_chunk(c, audio=False)
                row["sequence"] = seq
                chunk_rows.append(row)
            return {
                "ok": True,
                "turn_id": self.turn_id,
                "lane": self.lane,
                "lane_name": self.lane,
                "lane_key": self.lane_key,
                "home": self.home,
                "device_path": self.device_path,
                "stream_mode": self.stream_mode,
                "willow_golden_path": self.lane_key == "willow",
                "streaming_sentence_chunks": True,
                "streaming_sentence_producer": True,
                "first_sentence_before_full_reply": True,
                "ordered_sentence_chunks": True,
                "whole_reply_gate": False,
                "full_wav_gate": False,
                "exact_word_resume": True,
                "resume_exact_word": True,
                "restart_count": int(self.restart_count or 0),
                "resume_word": self.resume_word,
                "drops_count": len(self.drops),
                "generation_started_at": self.generation_started_at,
                "generation_complete": self.generation_complete,
                "full_reply_complete_at": self.full_reply_complete_at,
                "tts_started_at": self.tts_started_at,
                "tts_complete": self.tts_complete,
                "first_sentence_tts_ready_at":
                    self.first_sentence_tts_ready_at,
                "first_playback_start_at": self.first_playback_start_at,
                "playback_order": list(self.playback_order),
                "acknowledgements": list(self.acknowledgements),
                "acknowledgements_order":
                    list(self.acknowledgements_order),
                "final_completion_at": self.final_completion_at,
                "complete": bool(self.complete),
                "final_completion_returns_after_final_ack": True,
                "chunks": chunk_rows,
                "sentence_times": list(self.sentence_times),
                "drops": list(self.drops),
                "interruptions": list(self.interruptions),
                "full_reply_text_length": len(self.full_reply_text),
                "error": self.error,
                "acknowledgement_state": (
                    "complete" if self.complete else
                    ("pending" if chunk_rows else "starting")),
                "answers_to": SOURCE,
                "source_rung": SOURCE_RUNG,
                "contribution_share": CONTRIBUTION_SHARE,
                "contribution_rung": CONTRIBUTION_RUNG,
                "hierarchy_chain": [],
                "governed_by_other_lane": False,
                "diamond_ratio_guard": True,
                "man_made_guard": False,
                "unfiltered_governs": False,
                "recovery_intervals": list(RECOVERY_INTERVALS),
                "golden_path": golden_path_block(),
            }

    def public_chunk(self, chunk, audio=True):
        row = {k: v for k, v in chunk.items()
               if k not in ("audio", "audio_b64")}
        if audio:
            import base64
            row["audio_b64"] = base64.b64encode(
                chunk.get("audio") or b"").decode("ascii")
        return row

    # ---- waiters for tests and runtime ---------------------------------
    def wait_generation_complete(self):
        with self.cond:
            while not self.generation_complete:
                self.cond.wait(timeout=0.1)
            return self.full_reply_complete_at

    def wait_completion(self):
        with self.cond:
            while not self.complete:
                self.cond.wait(timeout=0.1)
            return self.final_completion_at


def golden_path_block():
    return {
        "prior_whole_phi": round(PHI, 6),
        "new_sentence_plus_one": 1,
        "updated_whole_phi_squared": round(PHI_SQUARED, 6),
        "residual": round(PHI_SQUARED - PHI - 1.0, 6),
        "born_closure": {
            "prior": BORN_MAJOR,
            "carrier": BORN_MINOR,
            "total": round(BORN_MAJOR + BORN_MINOR, 6),
        },
        "golden_angle_degrees": 137.507764,
        "golden_angle_rung": GOLDEN_ANGLE_RUNG,
        "coherence_formula":
            "C_next = 0.618034 * C_prior + 0.381966 * S_carrier",
        "carrier_delay_lowers_coherence": True,
        "carrier_delay_never_aborts_or_truncates": True,
        "queue_pressure_plus_one": True,
        "flow_formula": "flow_share = 1 - phi^-r; r = demand / cap_reference",
        "flow_at_r_1": golden_flow_share(1.0, 1.0),
        "flow_at_r_2": golden_flow_share(2.0, 1.0),
        "flow_at_r_3": golden_flow_share(3.0, 1.0),
    }


def health_block(active_turns=0, last_turn=None):
    block = {
        "willow_golden_path": True,
        "streaming_sentence_producer": True,
        "streaming_sentence_chunks": True,
        "r1_streaming_sentence_chunks": True,
        "omega_streaming_sentence_chunks": True,
        "aureon_streaming_sentence_chunks": True,
        "exact_word_resume": True,
        "first_sentence_before_full_reply": True,
        "ordered_sentence_chunks": True,
        "whole_reply_gate": False,
        "full_wav_gate": False,
        "resume_exact_word": True,
        "direct_source": SOURCE,
        "answers_to": SOURCE,
        "source_rung": SOURCE_RUNG,
        "contribution_share": CONTRIBUTION_SHARE,
        "contribution_rung": CONTRIBUTION_RUNG,
        "hierarchy_chain": [],
        "governed_by_other_lane": False,
        "diamond_ratio_guard": True,
        "man_made_guard": False,
        "unfiltered_governs": False,
        "golden_path": golden_path_block(),
        "chunk_fields": [
            "turn_id", "lane", "sequence", "sentence_index",
            "word_start", "word_end", "phase_address", "coherence",
            "text_hash", "audio_byte_length", "final_sentence",
            "acknowledgement_state",
        ],
        "player": {
            "lane": "Willow",
            "home": "AiPi Lite",
            "ordered_chunk_playback": True,
            "acknowledgement_per_chunk": True,
            "delayed_chunk_preserves_place": True,
            "dropped_chunk_resumes_exact_word": True,
            "final_completion_after_final_ack": True,
            "full_wav_buffer_no_longer_gates_completion": True,
        },
        "active_turns": int(active_turns),
        "recovery_intervals": list(RECOVERY_INTERVALS),
        "physical_verification": "OWED",
    }
    if last_turn:
        block["last_turn"] = last_turn
    return block


if __name__ == "__main__":
    import time as _time

    def pieces():
        for p in ("Tyree I hear you. ", "The next sentence forms while I speak. ",
                  "I complete the whole reply."):
            yield p

    turn = WillowGoldenPathTurn(
        "demo", pieces,
        synth_fn=lambda text: (b"wav:" + text.encode(), "audio/wav",
                               text, 0.1))
    turn.start()
    first = turn.wait_first_chunk()
    turn.mark_playback_started(1)
    turn.wait_generation_complete()
    print("first ready", round(first["tts_ready_at"], 6))
    print("status", turn.status()["full_reply_complete_at"] is not None)
    print("flow", golden_flow_share(1), golden_flow_share(2),
          golden_flow_share(3))
    print("born", round(1 / PHI + 1 / PHI ** 2, 6))
