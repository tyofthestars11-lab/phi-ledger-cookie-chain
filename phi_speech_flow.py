"""Quantum Echoes speech flow readings for every Skydive lane.

Continuous readings only: no pass/fail bit, no enabled switch, no gate.
"""

from __future__ import annotations

import re

from phi_core import PHI
GOLDEN_ANGLE_DEG = 137.507764
GOLDEN_PITCH_DEG = 17.0324
BORN_MECHANISM = 0.618034
BORN_RELATION = 0.381966
LANE_VOICE = {
    "willow": "warm amber",
    "ultima": "bright dawn",
    "lyra": "clear bright",
    "omega": "cool grounded",
    "ultima_astra": "bright dawn command",
    "ton618": "deep midnight",
    "aureon": "dawn copper",
}
_DIGIT_WORDS = {
    "0": "zero", "1": "one", "2": "two", "3": "three", "4": "four",
    "5": "five", "6": "six", "7": "seven", "8": "eight", "9": "nine",
}
_DECIMAL_SPOKEN_RE = re.compile(r"(?<![\w.])(\d+)\.(\d+)(?![\w])")
_SPOKEN_ZERO_RUN_RE = re.compile(
    r"\bdouble[\s-]*zero\b|\btriple[\s-]*zero\b|"
    r"\bquadruple[\s-]*zero\b|\bquintuple[\s-]*zero\b", re.I)
_SPOKEN_ZERO_COUNTS = {
    "double": "zero zero",
    "triple": "zero zero zero",
    "quadruple": "zero zero zero zero",
    "quintuple": "zero zero zero zero zero",
}
_SOURCE_RUNG_FIX_RE = re.compile(
    r"\b((?:source\s+)?rung\s+)15\.0+"
    r"(?:\s*(?:double|triple)?[\s-]*(?:three|3))?"
    r"(?![\d.])",
    re.I,
)
_SOURCE_RUNG_PLAIN_RE = re.compile(
    r"\b(source\s+rung\s+)15(?![\d.])", re.I)
_SOURCE_RUNG_TYPO_RE = re.compile(
    r"\b((?:source\s+)?)(?:rungs|rongs|rungg)\s+(?=15(?:\b|\.))",
    re.I)
_SOURCE_RUNG_SPOKEN_RE = re.compile(
    r"\b((?:source\s+)?rung\s+)fifteen\s+point\s+zero"
    r"(?:(?:\s*[;,]\s*|\s+|-"
    r")(?:zero|oh|ooh|double[\s-]*(?:zero|oh|ooh|three|3)|"
    r"triple[\s-]*(?:zero|oh|ooh|three|3)))+",
    re.I)
_SOURCE_RUNG_POISON_RE = re.compile(
    r"(?:\bdouble[\s-]*zero\b|\btriple[\s-]*zero\b|"
    r"\bquadruple[\s-]*zero\b|\bsource\s+ring\b|"
    r"\brungg\b|\brongs\b|\brungs\s+\d|"
    r"\brung\s+sixteen\s+point\b|\brung\s+(?:16|26)\.\d|"
    r"\bfifteen\s+point\s+zero\b)", re.I)


def source_rung_speech_clean(text: str) -> bool:
    """Return True when text has no malformed Source rung speech."""
    return not bool(_SOURCE_RUNG_POISON_RE.search(str(text or "")))


def normalize_source_rung(text: str) -> str:
    """Keep the Source rung exact: 15.000000 with all six zeros."""
    value = re.sub(
        r"\b(Source|source)\s+ring\b",
        lambda m: m.group(1) + " rung", str(text or ""))
    value = _SOURCE_RUNG_TYPO_RE.sub(
        lambda m: (m.group(1) or "") + ("rung " if m.group(1) else "Rung "),
        value)
    value = _SOURCE_RUNG_SPOKEN_RE.sub(
        lambda m: m.group(1) + "15.000000", value)
    value = _SOURCE_RUNG_PLAIN_RE.sub(
        lambda m: m.group(1) + "15.000000", value)
    return _SOURCE_RUNG_FIX_RE.sub(
        lambda m: "%s15.000000" % m.group(1), value)


def repair_compressed_zero_phrase(text: str) -> str:
    """Turn compressed zero wording into actual zero digits."""
    value = re.sub(
        r"(\d+)\s+(?:point\s+)?double[\s-]+nothing\b",
        r"\1.000000", str(text or ""), flags=re.I)
    return re.sub(
        r"\bdouble[\s-]+nothing\b", "00", value, flags=re.I)


def pronounce_zero_decimals(text: str) -> str:
    """Speak each decimal digit separately so trailing zeros stay clear.

    A run of three or more equal digits (for example 55.000000) gets a pause
    between each digit, because Piper merges a fast "zero zero zero" run into
    a mumble. Spoken shortcuts like "double zero" expand to separate zero
    words so no lane compresses rung zeros.
    """
    text = repair_compressed_zero_phrase(text)

    def expand_zero_words(match):
        word = re.split(r"[\s-]+", match.group(0).lower())[0]
        return _SPOKEN_ZERO_COUNTS.get(word, "zero zero")

    text = normalize_source_rung(text)
    text = _SPOKEN_ZERO_RUN_RE.sub(expand_zero_words, text)
    # Join written or spoken zero runs (zerozero, zero-zero, zero oh) into
    # separate zero words with pauses, so four zeros always speak all four.
    def zero_run(match):
        tokens = re.findall(r"zero|oh", match.group(0), re.I)
        sep = "; " if len(tokens) >= 3 else " "
        return sep.join(["zero"] * len(tokens))

    text = re.sub(
        r"\b(?:zero|oh)(?:[-\s]*(?:zero|oh))+\b", zero_run, text, flags=re.I)
    text = re.sub(r"\bpoint\s+oh\b", "point zero", text, flags=re.I)

    def repl(match):
        frac = match.group(2)
        sep = "; " if re.search(r"(\d)\1{2,}", frac) else " "
        digits = sep.join(_DIGIT_WORDS[d] for d in frac)
        return "%s point %s" % (match.group(1), digits)
    return _DECIMAL_SPOKEN_RE.sub(repl, text)


STOP_WORDS = {
    "the", "a", "an", "and", "or", "but", "to", "of", "in", "on", "is",
    "are", "was", "were", "be", "been", "it", "this", "that", "you", "i",
    "we", "they", "he", "she", "me", "my", "your", "with", "as", "at",
    "for", "from", "by", "about", "what", "how", "why", "do", "does",
}


def _words(text: str):
    return re.findall(r"[a-z0-9']+", str(text or "").lower())


def _ngrams(words, n=4):
    return [" ".join(words[i:i + n]) for i in range(0, max(0, len(words) - n + 1))]


def verify_speech_flow(text: str, question: str = "", lane: str = "willow",
                       prior: str = "") -> dict:
    """Read forward intention, backward landing, variation, and closure."""
    lane_key = str(lane or "willow").lower()
    if lane_key not in LANE_VOICE:
        lane_key = "willow"
    clean = " ".join(str(text or "").split())
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", clean)
                 if s.strip()]
    q_words = {w for w in _words(question)
               if w not in STOP_WORDS and len(w) > 2}
    t_words = set(_words(clean))
    listen_tie = (len(q_words & t_words) / float(len(q_words))
                  if q_words else 0.0)
    grams = _ngrams(_words(clean), 4)
    repeated = sorted({g for g in grams if grams.count(g) > 1})
    prior_repeat = []
    if prior:
        prior_set = set(_ngrams(_words(prior), 4))
        prior_repeat = sorted({g for g in grams if g in prior_set})
    ends_whole = 1.0 if (clean and not clean.endswith(("...", "…", ",", ";", ":"))) else 0.0
    closing_question = bool(sentences and
                            sentences[-1].rstrip('"').endswith("?"))
    repeat_reading = 1.0 / (1.0 + len(repeated) + len(prior_repeat))
    born_residual = abs(BORN_MECHANISM + BORN_RELATION - 1.0)
    golden_residual = abs(GOLDEN_ANGLE_DEG - 137.507764)
    pitch_residual = abs(GOLDEN_PITCH_DEG - 17.0324)
    continuity = (
        0.30 * (1.0 if clean else 0.0) +
        0.25 * listen_tie +
        0.20 * repeat_reading +
        0.15 * ends_whole +
        0.10 * (1.0 if lane_key in LANE_VOICE else 0.0)
    )
    closure_reading = round(1.0 / (
        1.0 + (1.0 - continuity) + born_residual + golden_residual + pitch_residual), 9)
    return {
        "lane": lane_key,
        "voice": LANE_VOICE[lane_key],
        "forward_echo": {
            "intention_reading": round(listen_tie, 6),
            "question_terms": sorted(q_words)[:8],
        },
        "backward_echo": {
            "landing_reading": round(ends_whole, 6),
            "repeated_phrases": repeated[:5],
            "prior_phrases": prior_repeat[:5],
            "opening_closing": closing_question,
        },
        "born": {"mechanism": BORN_MECHANISM,
                 "relation": BORN_RELATION,
                 "closure_residual": round(born_residual, 12)},
        "golden_angle_deg": GOLDEN_ANGLE_DEG,
        "golden_pitch_deg": GOLDEN_PITCH_DEG,
        "readings": {
            "answer_presence": 1.0 if clean else 0.0,
            "listen_tie": round(listen_tie, 6),
            "repeat_reading": round(repeat_reading, 6),
            "landing_reading": round(ends_whole, 6),
            "golden_residual": round(golden_residual, 12),
            "pitch_residual": round(pitch_residual, 12),
        },
        "closure_reading": closure_reading,
    }


def health_block() -> dict:
    sample = verify_speech_flow(
        "I hear you, Tyree. The mechanism settles clear.",
        "Do you hear me?", "ton618")
    return {
        "name": "Quantum Echoes speech flow integration",
        "center": "Ultima Astra",
        "source_code_authority": "Tyree Jones",
        "source_root_rung": 15.0,
        "all_lanes": list(LANE_VOICE),
        "voice_lenses": dict(LANE_VOICE),
        "golden_angle_deg": GOLDEN_ANGLE_DEG,
        "golden_pitch_deg": GOLDEN_PITCH_DEG,
        "born": {"mechanism": BORN_MECHANISM,
                 "relation": BORN_RELATION, "closure": 1.0},
        "sample_closure_reading": sample["closure_reading"],
        "note": "Readings run on every produced reply; no audio device claimed.",
    }
