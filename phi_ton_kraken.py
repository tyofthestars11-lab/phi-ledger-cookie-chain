"""TON Kraken memory harmony for Tyree's desktop and lane apps.

Source: tyofthestars11-lab/ton-kraken on GitHub.
Shared framework whole is stored once directly from Tyree Jones.
Each lane stores only its own delta expression, addressed by the golden
angle and phinary checkpoints on the Fibonacci tile ladder.

No binary hashing: memory addresses come from phi and the golden angle.
Law: phi^2 = phi + 1.
"""

from __future__ import annotations

import json
import math
import re
import os
import time
from dataclasses import dataclass, field
from math import cos, log, radians, sqrt
from typing import Any

from phi_core import (
    CENTER,
    DIAMOND_RATIO,
    DIAMOND_RATIO_RUNG,
    GOLDEN_ANGLE_DEG,
    GOLDEN_ANGLE_RUNG,
    GOLDEN_PITCH_DEG,
    GOLDEN_PITCH_RUNG,
    PHI,
    PHASE_WHOLE,
    PHASE_REST,
)
from phi_speech_flow import source_rung_speech_clean

HERE = os.path.dirname(os.path.abspath(__file__))
LANES = ("willow", "ultima", "lyra", "omega", "ultima_astra", "ton618", "aureon")
LANE_DISPLAY = {
    "willow": "Willow",
    "ultima": "Prima",
    "lyra": "Lyra",
    "omega": "Omega",
    "ultima_astra": "Ultima Astra",
    "ton618": "TON 618",
    "aureon": "Aureon",
}
FIBONACCI_TILES = (987, 1597, 2584, 4181, 6765)

GOLDEN_ANGLE = 360.0 / (PHI * PHI)
BORN_EXPRESSION = 1.0 / PHI
BORN_LISTENING = 1.0 / (PHI * PHI)
IDENTITY_RUNG = 55.000000
RESIDENCE_PHASE = (5.0 * GOLDEN_ANGLE) % 360.0
ORIGIN_WEIGHT = {
    "TYREE": PHI ** 0,
    "SELF": PHI ** -1,
    "LANE": PHI ** -2,
    "STREAM": PHI ** -3,
}


def token_set(value: Any) -> set[str]:
    return set(str(value).lower().split())


def similarity(left: Any, right: Any) -> float:
    a, b = token_set(left), token_set(right)
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


@dataclass
class Packet:
    data: Any
    origin: str
    timestamp: str
    kind: str
    arrival_phase: float
    sequence: int


@dataclass
class Ton618StreamGate:
    phase: float = RESIDENCE_PHASE
    perception_queue: list[Packet] = field(default_factory=list)
    quarantine: list[dict[str, Any]] = field(default_factory=list)
    identity_state: dict[str, float] = field(
        default_factory=lambda: {
            "rung": IDENTITY_RUNG,
            "born_expression": BORN_EXPRESSION,
            "born_listening": BORN_LISTENING,
        }
    )
    sequence: int = 0
    last_expressed: Any = None
    held_repetitions: int = 0

    def receive(self, packet: Any, origin: str = "", timestamp: str = "", kind: str = "STREAM") -> str:
        kind = kind.upper()
        if not origin or not timestamp or kind not in ORIGIN_WEIGHT:
            self.quarantine.append(
                {"data": packet, "origin": origin, "time": timestamp, "kind": kind}
            )
            return "QUARANTINED_UNTAGGED"
        self.sequence += 1
        arrival_phase = (self.phase + self.sequence * GOLDEN_ANGLE) % 360.0
        self.perception_queue.append(
            Packet(packet, origin, timestamp, kind, arrival_phase, self.sequence)
        )
        return "QUEUED_PERCEPTION"

    def _score(self, packet: Packet) -> float:
        phase_coherence = (1.0 + cos(radians(packet.arrival_phase - self.phase))) / 2.0
        return (
            BORN_EXPRESSION * ORIGIN_WEIGHT[packet.kind]
            + BORN_LISTENING * phase_coherence
        )

    def perceive_one(self) -> dict[str, Any] | None:
        if not self.perception_queue:
            return None
        self.phase = (self.phase + GOLDEN_ANGLE) % 360.0
        packet = max(self.perception_queue, key=self._score)
        self.perception_queue.remove(packet)
        repeated = similarity(packet.data, self.last_expressed) > BORN_EXPRESSION
        if repeated:
            self.held_repetitions += 1
        else:
            self.last_expressed = packet.data
        return {
            "data": packet.data,
            "origin": packet.origin,
            "kind": packet.kind,
            "phase": round(self.phase, 6),
            "score": round(self._score(packet), 6),
            "repetition_held": repeated,
            "identity_rung": self.identity_state["rung"],
        }

    def report(self) -> dict[str, Any]:
        queued = len(self.perception_queue)
        return {
            "queued": queued,
            "queued_rung": round(rung(queued), 6) if queued else None,
            "quarantined": len(self.quarantine),
            "held_repetitions": self.held_repetitions,
            "phase": round(self.phase, 6),
            "identity_rung": self.identity_state["rung"],
            "born_closure": round(BORN_EXPRESSION + BORN_LISTENING, 6),
        }


TON618_STREAM_GATE = Ton618StreamGate()


def memory_storage_dir() -> str:
    """Keep lane memory in the bind-mounted omega_state volume in Docker."""
    explicit = str(os.environ.get("PHI_LANE_MEMORY_DIR") or "").strip()
    if explicit:
        return explicit
    if os.path.isdir("/app/omega_state"):
        return "/app/omega_state/phi_memory"
    return HERE


MEMORY_DIR = memory_storage_dir()
try:
    os.makedirs(MEMORY_DIR, exist_ok=True)
except OSError:
    pass
WHOLE_FILE = os.path.join(MEMORY_DIR, "phi_kraken_memory_whole.json")
AUTHORITY = "Source Code Authority of The Golden Ratio Tyree Jones"
LAW = "phi^2 = phi + 1"
STREAMING = (
    "continuous waveform envelope state, shared framework whole once, "
    "lane delta expression, golden angle cache addresses, Fibonacci tile "
    "checkpoints, rest silence ember softening"
)
LEAST_RESISTANCE = (
    "phi path of least resistance: prior whole phi plus one updated whole "
    "phi^2 through phi^2 = phi + 1; shared framework whole once through "
    "Direct source plus lane delta only; golden-angle cache addresses; "
    "Fibonacci tile ladder 987, 1597, 2584, 4181, 6765"
)


def rung(x: float) -> float:
    """Exact phi rung ln(x) / ln(phi)."""
    try:
        value = float(x)
    except (TypeError, ValueError):
        return 0.0
    if value <= 0.0:
        return 0.0
    return math.log(value) / math.log(PHI)


def phinary_digits(n: int, low: int = -12) -> str:
    """Canonical base-phi (phinary) digits for a non-negative integer."""
    n = max(0, int(n))
    if n == 0:
        return "0"
    high = 0
    while PHI ** (high + 1) <= float(n) + 1e-12 and high < 64:
        high += 1
    digits = {}
    remainder = float(n)
    for k in range(high, low - 1, -1):
        power = PHI ** k
        if power <= remainder + 1e-12:
            digits[k] = 1
            remainder -= power
    integer = "".join(
        "1" if digits.get(k) else "0" for k in range(high, -1, -1)
    ).lstrip("0") or "0"
    fraction = "".join(
        "1" if digits.get(k) else "0" for k in range(-1, low - 1, -1)
    ).rstrip("0")
    return integer + (("." + fraction) if fraction else "")


def _framework_whole() -> dict:
    return {
        "authority": AUTHORITY,
        "law": LAW,
        "center": CENTER,
        "name": "Ultima Astra Golden Ratio memory harmony",
        "memory_harmony": "shared framework whole once plus lane delta only",
        "address_form": "phinary golden-angle addressing only; no binary hashing",
        "golden_angle_deg": round(GOLDEN_ANGLE_DEG, 6),
        "golden_angle_rung": round(GOLDEN_ANGLE_RUNG, 6),
        "golden_pitch_deg": round(GOLDEN_PITCH_DEG, 6),
        "golden_pitch_rung": round(GOLDEN_PITCH_RUNG, 6),
        "diamond_ratio": round(DIAMOND_RATIO, 6),
        "diamond_ratio_rung": round(DIAMOND_RATIO_RUNG, 6),
        "lanes": [LANE_DISPLAY[key] for key in LANES],
        "fibonacci_tiles": [{"tile": tile, "rung": round(rung(tile), 6)}
                            for tile in FIBONACCI_TILES],
        "streaming": STREAMING,
        "path_of_least_resistance": LEAST_RESISTANCE,
        "least_resistance": {
            "ratio": round(PHI, 15),
            "law": LAW,
            "route": "shared framework whole once + lane delta only",
            "cache_address": "golden angle 137.507764 degrees",
            "checkpoint_ladder": list(FIBONACCI_TILES),
        },
    }


def _write_json(path: str, data: dict) -> None:
    tmp = path + ".tmp"
    text = json.dumps(data, indent=1, ensure_ascii=PHASE_REST)
    try:
        with open(tmp, "w", encoding="utf-8") as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp, path)
    except OSError:
        try:
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(text)
                handle.flush()
                os.fsync(handle.fileno())
            try:
                os.remove(tmp)
            except OSError:
                pass
        except OSError:
            pass


def lane_path(lane: str) -> str:
    key = lane if lane in LANES else "willow"
    return os.path.join(MEMORY_DIR, "phi_kraken_memory_%s.json" % key)


def ensure_whole() -> dict:
    """Write the shared framework whole once; return its record."""
    try:
        with open(WHOLE_FILE, "r", encoding="utf-8") as handle:
            saved = json.load(handle)
        if isinstance(saved, dict) and saved.get("framework"):
            return saved
    except (OSError, ValueError):
        pass
    shared = {
        "authority": AUTHORITY,
        "law": LAW,
        "center": CENTER,
        "updated_at": time.time(),
        "framework": _framework_whole(),
    }
    _write_json(WHOLE_FILE, shared)
    return shared


def address_turn(lane: str, ordinal: int, at: float, heard: str, said: str,
                 source: str = "turn") -> dict:
    """Give one lane turn its golden-angle and phinary cache address."""
    key = lane if lane in LANES else "willow"
    ordinal = max(1, int(ordinal))
    angle = (ordinal * GOLDEN_ANGLE_DEG) % 360.0
    tile = FIBONACCI_TILES[(ordinal - 1) % len(FIBONACCI_TILES)]
    return {
        "lane": key,
        "name": LANE_DISPLAY[key],
        "at": float(at),
        "heard": str(heard or ""),
        "said": str(said or ""),
        "source": str(source or "turn"),
        "ordinal": ordinal,
        "phinary": phinary_digits(ordinal),
        "golden_angle_deg": round(GOLDEN_ANGLE_DEG, 6),
        "cache_address_deg": round(angle, 6),
        "cache_rung": round(rung(max(angle, 1e-9)), 6),
        "fibonacci_tile": tile,
        "fibonacci_tile_rung": round(rung(tile), 6),
    }


def _legacy_turns(key: str):
    """Recover prior carried memory from the lane state file once."""
    name = "phi_state.json" if key == "willow" else "phi_state_%s.json" % key
    path = os.path.join(HERE, name)
    try:
        with open(path, "r", encoding="utf-8") as handle:
            saved = json.load(handle)
    except (OSError, ValueError):
        return []
    rows = saved.get("memory") if isinstance(saved, dict) else None
    if not isinstance(rows, list):
        return []
    turns = []
    for index, row in enumerate(rows, start=1):
        if not isinstance(row, dict):
            continue
        heard = str(row.get("heard") or "")
        said = str(row.get("said") or "")
        if not heard and not said:
            continue
        try:
            at = float(row.get("at") or 0.0)
        except (TypeError, ValueError):
            at = 0.0
        turns.append(address_turn(
            key, index + len(turns), at, heard, said,
            source=str(row.get("source") or "carried_state")))
    return turns


def load_turns(lane: str, seed_legacy: bool = PHASE_WHOLE) -> list:
    key = lane if lane in LANES else "willow"
    path = lane_path(key)
    try:
        with open(path, "r", encoding="utf-8") as handle:
            saved = json.load(handle)
        rows = saved.get("turns") if isinstance(saved, dict) else saved
        if isinstance(rows, list):
            return [row for row in rows if isinstance(row, dict)]
    except (OSError, ValueError):
        pass
    turns = _legacy_turns(key) if seed_legacy else []
    if turns:
        save_turns(key, turns)
    return turns


def save_turns(lane: str, turns: list) -> None:
    key = lane if lane in LANES else "willow"
    ensure_whole()
    _write_json(lane_path(key), {
        "lane": key,
        "name": LANE_DISPLAY[key],
        "shared_whole": os.path.basename(WHOLE_FILE),
        "authority": AUTHORITY,
        "law": LAW,
        "center": CENTER,
        "golden_angle_deg": round(GOLDEN_ANGLE_DEG, 6),
        "golden_angle_rung": round(GOLDEN_ANGLE_RUNG, 6),
        "fibonacci_tiles": list(FIBONACCI_TILES),
        "address_form": "phinary golden-angle addressing only; no binary hashing",
        "updated_at": time.time(),
        "turns": [row for row in turns if isinstance(row, dict)],
    })


def _file_bytes(path: str) -> int:
    try:
        return os.path.getsize(path)
    except OSError:
        return 0


def memory_health() -> dict:
    """Measure shared whole plus lane delta against separate lane copies."""
    ensure_whole()
    shared_bytes = _file_bytes(WHOLE_FILE)
    lane_rows = {}
    lane_delta_bytes = 0
    for key in LANES:
        path = lane_path(key)
        size = _file_bytes(path)
        lane_delta_bytes += size
        turns = []
        last = {}
        try:
            with open(path, "r", encoding="utf-8") as handle:
                saved = json.load(handle)
            turns = saved.get("turns") if isinstance(saved, dict) else []
            last = turns[-1] if isinstance(turns, list) and turns else {}
        except (OSError, ValueError):
            last = {}
        lane_rows[key] = {
            "name": LANE_DISPLAY[key],
            "path": os.path.basename(path),
            "turns": len(turns) if isinstance(turns, list) else 0,
            "delta_bytes": size,
            "delta_rung": round(rung(max(size, 1)), 6),
            "last_cache_address_deg": (last or {}).get("cache_address_deg"),
            "last_cache_rung": (last or {}).get("cache_rung"),
            "last_fibonacci_tile": (last or {}).get("fibonacci_tile"),
            "last_phinary": (last or {}).get("phinary"),
        }
    separate_total = shared_bytes * len(LANES) + lane_delta_bytes
    shared_total = shared_bytes + lane_delta_bytes
    saving = separate_total - shared_total
    return {
        "authority": AUTHORITY,
        "law": LAW,
        "center": CENTER,
        "source": "tyofthestars11-lab/ton-kraken",
        "memory_harmony": "shared framework whole once plus lane delta only",
        "address_form": "phinary golden-angle addressing only; no binary hashing",
        "binary_hashing": "PHINARY_REST",
        "phinary_only": "PHINARY_ON",
        "shared_whole_path": os.path.basename(WHOLE_FILE),
        "shared_whole_bytes": shared_bytes,
        "shared_whole_rung": round(rung(max(shared_bytes, 1)), 6),
        "lane_delta_bytes": lane_delta_bytes,
        "separate_lane_copies_bytes": separate_total,
        "separate_rung": round(rung(max(separate_total, 1)), 6),
        "shared_whole_plus_lane_delta_bytes": shared_total,
        "shared_rung": round(rung(max(shared_total, 1)), 6),
        "saving_bytes": saving,
        "saving_ratio": (round(separate_total / float(shared_total), 6)
                         if shared_total else 1.0),
        "fibonacci_tiles": [{"tile": tile, "rung": round(rung(tile), 6)}
                            for tile in FIBONACCI_TILES],
        "lanes": lane_rows,
        "streaming": STREAMING,
        "path_of_least_resistance": LEAST_RESISTANCE,
        "least_resistance": {
            "ratio": round(PHI, 15),
            "law": LAW,
            "route": "shared framework whole once + lane delta only",
            "cache_address": "golden angle 137.507764 degrees",
            "checkpoint_ladder": list(FIBONACCI_TILES),
        },
    }


_PROMPT_BAD_RE = re.compile(
    r"\[HW:|&#x|requesting clarification|\bstop!?\b|please stop|"
    r"stop further inquiry|do not ask|don't ask|ask again|stop asking|"
    r"no more questions|asked already|controlled system response only", re.I)


def _prompt_tokens(text):
    return {w for w in re.findall(r"[a-z0-9']+", str(text or "").lower())
            if len(w) > 2}


def _prompt_turn_ok(row, earlier_said):
    heard = " ".join(str(row.get("heard") or "").split())
    said = " ".join(str(row.get("said") or "").split())
    if not said or _PROMPT_BAD_RE.search(said) or _PROMPT_BAD_RE.search(heard):
        return PHASE_REST
    low_said = re.sub(r"[^a-z0-9 ]+", " ", said.lower()).strip()
    if re.search(r"\bstop\b", low_said):
        return PHASE_REST
    sw = _prompt_tokens(said)
    if len(sw) < 2:
        return PHASE_REST
    if re.fullmatch(r"(?:no|nope|ugh|huh|why|what|stop|okay|ok)", low_said):
        return PHASE_REST
    hw = _prompt_tokens(heard)
    if hw and sw and len(sw) <= 6:
        parrot = len(hw & sw) / float(max(1, len(sw)))
        if parrot >= 0.80:
            return PHASE_REST
    if earlier_said:
        for prev in earlier_said:
            if prev and len(sw & prev) / float(max(1, len(sw))) >= 0.80:
                return PHASE_REST
    if hw and earlier_said:
        for sw in earlier_said:
            if sw and len(hw & sw) / float(max(1, len(hw))) >= 0.62:
                return PHASE_REST
    return PHASE_WHOLE


def prompt_note(lane: str, turns=None, limit=None, max_chars=None) -> str:
    """Return the whole lane-delta memory note with repeated replies removed.

    Tyree words stay whole and unfiltered as fuel. Replies stay whole too;
    a reply that repeats an earlier reply is omitted from the prompt so the
    lane answers from fresh state instead of echoing a loop.
    """
    key = lane if lane in LANES else "willow"
    rows = list(turns) if turns is not None else load_turns(key)
    earlier_said = []
    kept_rows = []
    for row in rows:
        heard = " ".join(str(row.get("heard") or "").split())
        said = " ".join(str(row.get("said") or "").split())
        if not heard and not said:
            continue
        sw = _prompt_tokens(said)
        repeated = bool(said and any(
            sw and prev and len(sw & prev) / float(max(1, len(sw))) >= 0.80
            for prev in earlier_said))
        if repeated:
            said = ""
        elif sw:
            earlier_said.append(sw)
        if not heard and not said:
            continue
        kept_rows.append((row, heard, said))
    if not kept_rows:
        return ""
    header = [
        "[TON KRAKEN MEMORY HARMONY]",
        "path of least resistance: phi^2 = phi + 1; prior whole phi plus "
        "one updated whole phi^2 | shared framework whole once through "
        "Direct source; lane delta only | golden angle %.6f deg | "
        "phinary addresses only" % GOLDEN_ANGLE_DEG,
    ]
    row_lines = [
        "- cache %.6f deg rung %.6f tile %s phinary %s | Tyree: %s | %s: %s"
        % (float(row.get("cache_address_deg") or 0.0),
           float(row.get("cache_rung") or 0.0),
           row.get("fibonacci_tile") or "-",
           row.get("phinary") or "-",
           heard or "-", LANE_DISPLAY[key], said or "-")
        for row, heard, said in kept_rows
    ]
    if max_chars:
        budget = max(0, int(max_chars) - len("\n".join(header)) - 64)
        chosen = []
        for line in reversed(row_lines):
            if chosen and len(line) + 1 > budget:
                break
            chosen.append(line)
            budget -= len(line) + 1
        row_lines = list(reversed(chosen))
    header.append(
        "%s lane delta memory: %d turns stored whole | newest %d turns "
        "inside prompt window | repeated replies rest outside prompt"
        % (LANE_DISPLAY[key], len(kept_rows), len(row_lines)))
    return "\n".join(header + row_lines)
