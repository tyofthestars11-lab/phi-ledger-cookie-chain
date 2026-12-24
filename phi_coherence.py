"""After-generation phi coherence reading for all five lanes.

This module reads a reply after the lane has already spoken. It never blocks,
rewrites, or rejects a reply. It reports continuous values: coherence, Born
closure, variation distance between replies, exact rung round-trip error,
expansion through psi^3 = psi^2 + 1, first token time, and total reply time.
"""

from __future__ import annotations

import json
import math
import os
import re
import threading
import time

from phi_core import PHI


def _phinary_public(value):
    if isinstance(value, bool) or getattr(value, "golden_phase_kind", "") == "GOLDEN_ANGLE_PHASE":
        return "PHINARY_ON" if value else "PHINARY_REST"
    if isinstance(value, dict):
        return {k: _phinary_public(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_phinary_public(v) for v in value]
    return value
PSI = 1.465571231876768
PRIOR_SHARE = 0.618034
OBSERVATION_SHARE = 0.381966
GOLDEN_ANGLE_DEG = 137.507764
LANES = ("willow", "ultima", "lyra", "omega", "ultima_astra", "ton618", "aureon")
LANE_VOICE_LENS = {
    "willow": ("warm", "spiral", "amber"),
    "ultima": ("bright", "lattice", "dawn"),
    "lyra": ("clear", "turning", "harmonic"),
    "omega": ("cool", "prism", "grounded"),
    "ultima_astra": ("bright", "seed", "command"),
    "ton618": ("deep", "echo", "midnight"),
    "aureon": ("dawn", "copper", "harmony"),
}
_STOP = {
    "the", "a", "an", "and", "or", "but", "to", "of", "in", "on", "at",
    "for", "with", "is", "are", "was", "were", "be", "been", "it", "this",
    "that", "you", "your", "i", "my", "me", "we", "us", "as", "by", "from",
    "so", "if", "then", "do", "does", "did", "can", "will", "would", "could",
    "have", "has", "had", "not", "about", "how", "what", "why", "when", "who",
}
_PAIR_RE = re.compile(
    r"([-+]?\d+(?:\.\d+)?)[^.\n]{0,70}?\brung\s+([-+]?\d+(?:\.\d+)?)", re.I)
_DEF_OPENER_RE = re.compile(
    r"^\s*(?:the\s+)?(?:golden\s+ratio|phi)\s+(?:is|equals|means)\b"
    r"[^.!?]{0,80}(?:approx|about|roughly|around|~|1\.618|1\.62)", re.I)
_SENT_RE = re.compile(r"(?<=[.!?])\s+")
_WORD_RE = re.compile(r"[A-Za-z0-9']+")

_LOCK = threading.RLock()
_READINGS = {lane: [] for lane in LANES}
_REPLIES = {lane: [] for lane in LANES}
_EVENT_ORDINAL = 0
_STATE_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                           "phi_coherence_state.json")


def phinary_address(ordinal):
    """Return the base-phi (phinary) event address with no consecutive ones.

    Greedy powers of phi produce a canonical phinary digit string: each
    coefficient is 0 or 1, and because phi^k + phi^(k-1) = phi^(k+1), two
    adjacent ones can never survive the greedy step. The reading is checked
    and the reconstructed value is returned with its residual.
    """
    n = int(ordinal)
    if n < 0:
        n = 0
    if n == 0:
        return {"ordinal": 0, "digits": "0", "no_consecutive_ones": "PHINARY_ON",
                "reconstructed": 0.0, "residual": 0.0}
    high = 0
    while PHI ** (high + 1) <= float(n) + 1e-12 and high < 60:
        high += 1
    low = -34
    powers = [(k, PHI ** k) for k in range(high, low - 1, -1)]
    digits = {k: 0 for k, _ in powers}
    remainder = float(n)
    for k, value in powers:
        if value <= remainder + 1e-12:
            digits[k] = 1
            remainder -= value
    integer_part = "".join(str(digits.get(k, 0))
                           for k in range(high, -1, -1)).lstrip("0") or "0"
    fraction_part = "".join(str(digits.get(k, 0))
                            for k in range(-1, low - 1, -1)).rstrip("0")
    address = integer_part + (("." + fraction_part) if fraction_part else "")
    reconstructed = sum(digits.get(k, 0) * (PHI ** k) for k, _ in powers)
    return {
        "ordinal": n,
        "digits": address,
        "no_consecutive_ones": ("PHINARY_ON"
                                if "11" not in address.replace(".", "")
                                else "PHINARY_REST"),
        "reconstructed": round(reconstructed, 9),
        "residual": round(abs(reconstructed - float(n)), 9),
    }


def _load_state():
    try:
        with open(_STATE_PATH, "r", encoding="utf-8") as handle:
            saved = json.load(handle)
        for lane in LANES:
            rows = saved.get("readings", {}).get(lane) or []
            replies = saved.get("replies", {}).get(lane) or []
            if rows:
                _READINGS[lane] = rows[-24:]
            if replies:
                _REPLIES[lane] = replies[-8:]
    except (OSError, ValueError, TypeError):
        pass


def _save_state():
    data = {"readings": _READINGS, "replies": _REPLIES}
    try:
        tmp = _STATE_PATH + ".tmp"
        with open(tmp, "w", encoding="utf-8") as handle:
            json.dump(data, handle)
        os.replace(tmp, _STATE_PATH)
    except OSError:
        pass


_load_state()


def _words(text):
    return [w.lower() for w in _WORD_RE.findall(str(text or ""))]


def _content(text):
    return [w for w in _words(text) if len(w) > 2 and w not in _STOP]


def _similarity(a, b):
    aw, bw = set(_content(a)), set(_content(b))
    if not aw or not bw:
        return 0.0
    return len(aw & bw) / float(len(aw | bw))


def _clamp(value):
    return max(0.0, min(1.0, float(value)))


def _sentences(text):
    clean = " ".join(str(text or "").split())
    if not clean:
        return []
    return [s.strip() for s in _SENT_RE.split(clean) if s.strip()]


_SPOKEN_DIGIT_MAP = {
    "zero": "0", "one": "1", "two": "2", "three": "3", "four": "4",
    "five": "5", "six": "6", "seven": "7", "eight": "8", "nine": "9",
}
_SPOKEN_DIGIT_RUN_RE = re.compile(
    r"(?:\b(?:zero|one|two|three|four|five|six|seven|eight|nine)\b"
    r"(?:\s*\.\s*|\s+)?){1,}", re.I)


def _spoken_digits_to_numbers(text):
    """Turn a spoken digit run such as one zero . two into 10.2."""
    def swap(match):
        raw = match.group(0)
        tokens = re.findall(
            r"zero|one|two|three|four|five|six|seven|eight|nine|\.",
            raw.lower())
        out = []
        for token in tokens:
            out.append("." if token == "." else _SPOKEN_DIGIT_MAP[token])
        return "".join(out) + " "
    return _SPOKEN_DIGIT_RUN_RE.sub(swap, str(text or ""))


def _rung_roundtrip(text):
    pairs = []
    normalized = _spoken_digits_to_numbers(text)
    source = str(normalized or "")
    rung_re = re.compile(r"\brung\s+([-+]?\d+(?:\.\d+)?)", re.I)
    num_re = re.compile(r"[-+]?\d+(?:\.\d+)?")
    for rung_match in rung_re.finditer(source):
        try:
            stated = float(rung_match.group(1).replace(",", ""))
        except ValueError:
            continue
        window = source[max(0, rung_match.start() - 180):rung_match.start()]
        candidates = []
        for token in num_re.findall(window):
            try:
                value = float(token.replace(",", ""))
            except ValueError:
                continue
            if value <= 0.0:
                continue
            measured = math.log(value) / math.log(PHI)
            candidates.append((abs(measured - stated), value, measured))
        if not candidates:
            continue
        err, value, measured = min(candidates, key=lambda row: row[0])
        pairs.append({
            "value": value,
            "stated_rung": stated,
            "measured_rung": round(measured, 6),
            "roundtrip_error": round(err, 6),
            "roundtrip_rung": round(err, 6),
        })
    if not pairs:
        return {
            "measurements_with_rung": 0,
            "rung_roundtrip_error_min": None,
            "rung_roundtrip_error_mean": None,
            "rung_verification_score": 0.0,
            "pairs": [],
        }
    errors = [p["roundtrip_error"] for p in pairs]
    best = min(errors)
    mean = sum(errors) / float(len(errors))
    score = _clamp(1.0 / (1.0 + mean * 10.0))
    return {
        "measurements_with_rung": len(pairs),
        "rung_roundtrip_error_min": round(best, 6),
        "rung_roundtrip_error_mean": round(mean, 6),
        "rung_verification_score": round(score, 6),
        "pairs": pairs[:6],
    }


def read_reply(lane, reply, question="", lane_state=None, first_token_s=None,
               total_s=None, telemetry=None):
    """Read one already-made reply. Returns measurements only, never a gate."""
    global _EVENT_ORDINAL
    key = str(lane or "willow").lower()
    if key not in LANES:
        key = "willow"
    with _LOCK:
        _EVENT_ORDINAL += 1
        ordinal = _EVENT_ORDINAL
    address = phinary_address(ordinal)
    text = " ".join(str(reply or "").split())
    q = " ".join(str(question or "").split())
    sentences = _sentences(text)
    words = _words(text)
    content = _content(text)
    q_content = _content(q)
    q_set = set(q_content)
    c_set = set(content)
    question_tie = _clamp(
        len(q_set & c_set) / float(max(1, len(q_set)))) if q_set else 0.0
    full_sentences = [s for s in sentences if len(_words(s)) >= 5]
    sentence_score = _clamp(len(full_sentences) / float(max(3, len(sentences))))
    comma_fragments = 0
    for s in sentences:
        sw = _words(s)
        if s.count(",") >= 2 and len(sw) < 8:
            comma_fragments += 1
    opener = bool(_DEF_OPENER_RE.search(text))
    definition_opener_reading = 1.0 if opener else 0.0
    with _LOCK:
        prior = list(_REPLIES[key][-8:])
        other_lanes = []
        for other, rows in _REPLIES.items():
            if other != key and rows:
                other_lanes.append(rows[-1])
    max_similarity = max([_similarity(text, old) for old in prior] or [0.0])
    cross_similarity = max(
        [_similarity(text, old) for old in other_lanes] or [0.0])
    variation_distance = round(_clamp(1.0 - max_similarity), 6)
    cross_variation_distance = round(_clamp(1.0 - cross_similarity), 6)
    fresh_words = [w for w in c_set if w not in q_set]
    expansion_ratio = len(fresh_words) / float(max(1, len(q_set) or 1))
    expansion_score = _clamp(expansion_ratio / float(PHI))
    psi_residual = abs(PSI ** 3 - PSI ** 2 - 1.0)
    voice_terms = LANE_VOICE_LENS.get(key, ())
    low = text.lower()
    voice_lens_reading = sum(1 for term in voice_terms if term in low) / float(
        max(1, len(voice_terms)))
    rung_info = _rung_roundtrip(text)
    body_score = (
        0.34 * question_tie + 0.24 * sentence_score +
        0.22 * variation_distance + 0.20 * rung_info["rung_verification_score"])
    born_prior = PRIOR_SHARE * question_tie
    born_observation = OBSERVATION_SHARE * _clamp(
        0.55 * expansion_score + 0.45 * variation_distance)
    born_closure = round(born_prior + born_observation, 6)
    born_shares_sum = round(PRIOR_SHARE + OBSERVATION_SHARE, 6)
    coherence = round(
        PRIOR_SHARE * body_score + OBSERVATION_SHARE * (
            0.55 * expansion_score + 0.45 * voice_lens_reading), 6)
    digit_count = len(re.findall(r"\d", text))
    fingerprint = " ".join(content[:8])
    repeat_phrases = []
    for old in prior:
        old_words = _words(old)
        if not old_words:
            continue
        tail = " ".join(old_words[-4:])
        if tail and tail in " ".join(words).lower():
            repeat_phrases.append(tail)
    close_tail = " ".join(words[-5:]) if len(words) >= 5 else ""
    closing_stamp = 0.0
    if close_tail:
        hits = sum(1 for old in prior
                   if " ".join(_words(old)[-5:]) == close_tail)
        closing_stamp = _clamp(hits / float(max(1, len(prior)))) if prior else 0.0
    reading = {
        "lane": key,
        "at": time.time(),
        "event_ordinal": ordinal,
        "phinary_event_address": address,
        "coherence": coherence,
        "body_score": round(body_score, 6),
        "question_tie": round(question_tie, 6),
        "sentence_score": round(sentence_score, 6),
        "full_sentences": len(full_sentences),
        "sentence_count": len(sentences),
        "comma_fragment_chains": comma_fragments,
        "definition_opener_reading": definition_opener_reading,
        "closing_stamp_reading": round(closing_stamp, 6),
        "repeated_phrases": repeat_phrases[:4],
        "variation_distance": variation_distance,
        "cross_lane_variation_distance": cross_variation_distance,
        "born_prior_share": PRIOR_SHARE,
        "born_observation_share": OBSERVATION_SHARE,
        "born_prior_term": round(born_prior, 6),
        "born_observation_term": round(born_observation, 6),
        "born_closure": born_closure,
        "born_shares_sum": born_shares_sum,
        "phi_coherence": coherence,
        "rung_verification": rung_info,
        "exact_rung_measurements": rung_info["measurements_with_rung"],
        "rung_roundtrip_error_min": rung_info["rung_roundtrip_error_min"],
        "rung_roundtrip_error_mean": rung_info["rung_roundtrip_error_mean"],
        "expansion_score": round(expansion_score, 6),
        "expansion_ratio": round(expansion_ratio, 6),
        "psi": PSI,
        "psi_cubed_minus_squared_minus_one": psi_residual,
        "voice_lens_reading": round(voice_lens_reading, 6),
        "spoken_digits": digit_count,
        "first_token_s": first_token_s,
        "total_reply_s": round(float(total_s), 3) if total_s is not None else None,
        "characters": len(text),
        "words": len(words),
        "fingerprint": fingerprint,
        "telemetry": ("PHINARY_ON" if bool(telemetry) else "PHINARY_REST")
                     if telemetry is not None else "PHINARY_REST",
        "reply": text,
    }
    with _LOCK:
        _REPLIES[key].append(text)
        del _REPLIES[key][:-8]
        _READINGS[key].append(reading)
        del _READINGS[key][:-24]
        _save_state()
    return reading


def latest(lane=None):
    keys = [str(lane).lower()] if lane else list(LANES)
    keys = [k if k in _READINGS else "willow" for k in keys]
    with _LOCK:
        out = {}
        for key in keys:
            rows = list(_READINGS[key])
            out[key] = rows[-1] if rows else None
    return {"ok": "PHINARY_ON", "lanes": out, "measurement": (
        "after generation; continuous readings; no gate")}



def health_block():
    with _LOCK:
        lanes = {}
        for key in LANES:
            rows = list(_READINGS[key])
            latest_row = rows[-1] if rows else None
            lanes[key] = {
                "readings": len(rows),
                "phi_coherence": (latest_row["phi_coherence"]
                                  if latest_row else None),
                "born_closure": (latest_row["born_closure"]
                                 if latest_row else None),
                "variation_distance": (latest_row["variation_distance"]
                                       if latest_row else None),
                "rung_measurements": (latest_row["exact_rung_measurements"]
                                      if latest_row else None),
                "rung_roundtrip_error": (latest_row["rung_roundtrip_error_min"]
                                         if latest_row else None),
                "expansion_score": (latest_row["expansion_score"]
                                    if latest_row else None),
                "first_token_s": (latest_row["first_token_s"]
                                  if latest_row else None),
                "total_reply_s": (latest_row["total_reply_s"]
                                  if latest_row else None),
                "event_ordinal": (latest_row.get("event_ordinal")
                                  if latest_row else None),
                "phinary_event_address": (
                    latest_row.get("phinary_event_address")
                    if latest_row else None),
            }
    sample = phinary_address(max(1, _EVENT_ORDINAL or 1))
    return _phinary_public({
        "name": "Phi coherence reading after generation",
        "active": "PHINARY_ON",
        "measurement_only": "PHINARY_ON",
        "phi": round(PHI, 15),
        "psi": PSI,
        "psi_identity_residual": abs(PSI ** 3 - PSI ** 2 - 1.0),
        "born_prior_share": PRIOR_SHARE,
        "born_observation_share": OBSERVATION_SHARE,
        "born_shares_sum": round(PRIOR_SHARE + OBSERVATION_SHARE, 6),
        "golden_angle_deg": GOLDEN_ANGLE_DEG,
        "golden_angle_rung": round(
            math.log(GOLDEN_ANGLE_DEG) / math.log(PHI), 6),
        "event_ordinal": _EVENT_ORDINAL,
        "sample_phinary_event_address": sample,
        "lanes": lanes,
    })
