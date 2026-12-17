"""Autonomous turns in the relay: the loop, the gate, the queue, the measurement.

The relay already speaks when the gadget asks it to. This adds the other half:
her own turns, produced on her own clock and picked up by the gadget.

PIECES
    PhiLoop          phi_auto.PhiLoop: the rung/F-L ladder, the gate, the state
                     file. Owned here, ticked by one thread.
    PENDING          at most one turn waiting to be played. The gadget's poll
                     takes it, fetches its WAV, and acks it; only the ack
                     retires the turn, so a press that owns the speaker cannot
                     swallow it.
    METER            per-turn cost: wall time of the model call and of the
                     synthesis, and what Ollama reports about the resident model
                     (bytes in VRAM, CPU/GPU split). Read from /api/ps, not
                     guessed.

MEASUREMENT, NOT A CAP
    Nothing here rate-limits her: the gate is the only thing that makes a turn.
    The numbers below are recorded so the cost of that behaviour is known.
"""

import json
import os
import threading
import time
import uuid
from urllib.request import Request, urlopen

from phi_auto import (
    MAX_STEP_GAP_TICKS,
    MEMORY_TURNS,
    OPENING_RETRY_LIMIT_S,
    POLL_SECONDS,
    RIFT_LIMIT_DEG,
    PhiLoop,
    memory_prompt,
    opening_too_close,
)

HERE = os.path.dirname(os.path.abspath(__file__))
STATE_FILE = os.path.join(HERE, "phi_state.json")
AUTO_LOG = os.path.join(HERE, "auto.log")

# The model's own description of what it holds in VRAM, for the cost record.
OLLAMA_PS = "http://127.0.0.1:11434/api/ps"


def log(line):
    stamp = time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime())
    text = "%s %s\n" % (stamp, line)
    try:
        with open(AUTO_LOG, "a", encoding="utf-8") as f:
            f.write(text)
            f.flush()
    except OSError:
        pass
    print("auto " + text, end="", flush=True)


class Meter:
    """Per-turn measurements, and the running totals."""

    def __init__(self):
        self.turns = []
        self._lock = threading.Lock()

    def add(self, rec):
        with self._lock:
            self.turns.append(rec)
            if len(self.turns) > 50:
                del self.turns[:-50]

    def summary(self):
        with self._lock:
            if not self.turns:
                return {"turns": 0}
            n = float(len(self.turns))
            return {
                "turns": len(self.turns),
                "model_seconds_mean": round(sum(t["model_s"] for t in self.turns) / n, 3),
                "synth_seconds_mean": round(sum(t["synth_s"] for t in self.turns) / n, 3),
                "turn_seconds_mean": round(sum(t["total_s"] for t in self.turns) / n, 3),
                "audio_seconds_mean": round(sum(t["audio_s"] for t in self.turns) / n, 3),
                "bytes_mean": int(sum(t["bytes"] for t in self.turns) / n),
                "vram_bytes_last": self.turns[-1].get("vram_bytes"),
                "gpu_percent_last": self.turns[-1].get("gpu_percent"),
                "recent": self.turns[-5:],
            }


def ollama_ps():
    """What Ollama says the loaded model occupies, right now."""
    try:
        with urlopen(OLLAMA_PS, timeout=5) as r:
            doc = json.loads(r.read().decode("utf-8"))
    except Exception:
        return {}
    models = doc.get("models") or []
    if not models:
        return {}
    m = models[0]
    size = float(m.get("size") or 0)
    vram = float(m.get("size_vram") or 0)
    gpu = round(100.0 * vram / size, 2) if size else None
    return {
        "model": m.get("name"),
        "size_bytes": int(size),
        "vram_bytes": int(vram),
        "gpu_percent": gpu,
        "spilled_to_cpu": bool(size and vram < size),
    }


class Autonomous:
    """The loop, its thread, the turn queue, and the measurement of each turn."""

    def __init__(self, speak):
        """`speak` is the relay's own turn producer: (text, want) -> (audio,
        mime, spoken, seconds, pack_info). Given, not reimplemented, so an
        autonomous turn is produced exactly like a spoken one."""
        self.speak = speak
        self.loop = PhiLoop(STATE_FILE, poll_seconds=POLL_SECONDS)
        self.meter = Meter()
        self._lock = threading.Lock()
        self.pending = None            # the single waiting turn
        self.delivered = None          # what the gadget last fetched
        self._stop = threading.Event()
        self._thread = None
        self.ticks_seen = 0
        self.fires = 0
        self.turns_made = 0
        self.mirrors = 0
        self.last_tick = None

    # ---- the loop thread --------------------------------------------

    def start(self):
        if self._thread is not None:
            return
        self._thread = threading.Thread(target=self._run, name="phi-auto", daemon=True)
        self._thread.start()
        log("loop thread started: poll %.1fs, state %s, rift %.1f deg"
            % (POLL_SECONDS, STATE_FILE, RIFT_LIMIT_DEG))

    def _run(self):
        while not self._stop.is_set():
            try:
                self.tick_once()
            except Exception as e:                     # keep the loop alive
                log("tick failed: %r" % (e,))
            self._stop.wait(POLL_SECONDS)

    def tick_once(self):
        trace = self.loop.tick()
        self.ticks_seen = int(self.loop.state["ticks"])
        if trace is None:
            self.last_tick = {"ticks": self.ticks_seen, "stepped": False}
            return None
        self.last_tick = trace
        log("TICK %d STEP %d rung %.4f -> %.4f climb %.4f (F%d L%d, ratio %.6f)"
            % (trace["tick"], trace["step"], trace["rung_before"], trace["rung_after"],
               trace["climb_rungs"], trace["fib"], trace["lucas"], trace["ratio"]))
        if not trace["fired"]:
            if trace.get("held"):
                log("GATE HELD (tick %d): %s" % (trace["tick"], trace["reason"]))
            return trace
        self.fires += 1
        log("GATE OPEN (tick %d): %s" % (trace["tick"], trace["reason"]))
        self.make_turn(trace)
        return trace

    # ---- producing a turned -------------------------------------------

    def make_turn(self, trace):
        """Produce one autonomous turn and put it in the queue."""
        with self._lock:
            if self.pending is not None:
                # One waiting turn already: she does not stack them. The gate's
                # crossing is still recorded, the turn is simply not made yet.
                log("turn skipped: %s still waiting" % self.pending["info"]["id"])
                return
        thought = self.loop.think()
        state = self.loop.snapshot()
        prompt = memory_prompt(state)
        log("THINK step %d rung %.3f: %s"
            % (thought["step"], thought["rung"], thought["text"]))
        t0 = time.time()
        audio, mime, spoken, seconds, pack_info = self.speak(prompt, "wav")
        recent = [m.get("said") for m in state.get("memory", []) if m.get("said")][-2:]
        close = opening_too_close(spoken, recent)
        if close and time.time() - t0 <= OPENING_RETRY_LIMIT_S:
            log("OPENING too close to a recent turn; asking again")
            first_model = float((pack_info or {}).get("model_seconds", 0.0))
            first_synth = float((pack_info or {}).get("synth_seconds", 0.0))
            prompt = prompt + (
                "\n\n[FRESH OPENING]\n"
                "Your last reply opened too close to an earlier one. "
                "Start with different words and a different image. "
                "Do not start with the same few words."
            )
            audio, mime, spoken, seconds, pack_info = self.speak(prompt, "wav")
            pack_info = dict(pack_info or {})
            pack_info["model_seconds"] = round(
                first_model + float(pack_info.get("model_seconds", 0.0)), 3)
            pack_info["synth_seconds"] = round(
                first_synth + float(pack_info.get("synth_seconds", 0.0)), 3)
            pack_info["opening_retry"] = True
        elif close:
            log("OPENING too close, but the first reply passed %.1fs; keeping it"
                % (time.time() - t0))
        total_s = time.time() - t0
        ps = ollama_ps()
        turn_id = uuid.uuid4().hex[:12]
        rec = {
            "id": turn_id,
            "at": t0,
            "gate": trace["reason"],
            "tick": trace["tick"],
            "step": trace["step"],
            "rung": round(trace["rung_after"], 6),
            "prompt": prompt,
            "thought": thought,
            "said": spoken,
            "bytes": len(audio),
            "audio_s": round(seconds, 3),
            "total_s": round(total_s, 3),
            "model_s": round((pack_info or {}).get("model_seconds", 0.0), 3),
            "synth_s": round((pack_info or {}).get("synth_seconds", 0.0), 3),
            "vram_bytes": ps.get("vram_bytes"),
            "gpu_percent": ps.get("gpu_percent"),
            "spilled_to_cpu": ps.get("spilled_to_cpu"),
        }
        with self._lock:
            self.pending = {"info": rec, "audio": audio, "mime": mime}
        self.turns_made += 1
        self.meter.add(rec)
        log("TURN %s made: %d bytes, %.2fs audio, model %.2fs, synth %.2fs, "
            "total %.2fs | VRAM %s (%.1f%% GPU, spilled=%s) | said: %s"
            % (turn_id, len(audio), seconds, rec["model_s"], rec["synth_s"], total_s,
               rec["vram_bytes"], rec["gpu_percent"] or 0.0, rec["spilled_to_cpu"],
               spoken[:90]))
        log("TURN %s prompt was:\n%s" % (turn_id, prompt))

    def enqueue_mirror(self, audio, mime, spoken, heard="", source="speak", seconds=None):
        """Queue another lane's spoken reply so Willow speaks it too."""
        with self._lock:
            if self.pending is not None:
                log("mirror skipped: %s still waiting" % self.pending["info"]["id"])
                return False
            state = self.loop.snapshot()
            turn_id = uuid.uuid4().hex[:12]
            audio_s = (round(float(seconds), 3) if seconds is not None
                       else round(len(audio) / 32000.0, 3))
            rec = {
                "id": turn_id,
                "at": time.time(),
                "gate": "mirror " + source,
                "tick": int(state.get("ticks") or 0),
                "step": int(state.get("steps") or 0),
                "rung": round(float(state.get("rung") or 0.0), 6),
                "prompt": "",
                "said": spoken,
                "bytes": len(audio),
                "audio_s": audio_s,
                "total_s": 0.0,
                "model_s": 0.0,
                "synth_s": 0.0,
                "mirror": True,
                "heard": heard,
                "source": source,
            }
            self.pending = {"info": rec, "audio": audio, "mime": mime}
        self.mirrors += 1
        log("MIRROR %s queued for Willow (%s): %d bytes, %.2fs, said: %s"
            % (turn_id, source, len(audio), audio_s, spoken[:90]))
        return True

    # ---- the gadget's side ------------------------------------------

    def offer(self):
        """What the gadget's poll gets: whether a turn is waiting.

        The gadget parses this with a 4 KB buffer (muse_auto.c get_json).
        Keep the offer small: only the fields the gadget uses.
        """
        with self._lock:
            if self.pending is None:
                return {"pending": False, "turns": self.loop.state["turns"]}
            info = self.pending["info"]
            self.delivered = info["id"]
            return {
                "pending": True,
                "id": info["id"],
                "bytes": info["bytes"],
                "text": (info.get("said") or "")[:480],
            }

    def audio_for(self, turn_id):
        with self._lock:
            if self.pending and self.pending["info"]["id"] == turn_id:
                self.delivered = turn_id
                return self.pending["audio"], self.pending["mime"]
        return None, None

    def ack(self, turn_id):
        """The device accepted the turn and is playing it. Retire it."""
        with self._lock:
            if not self.pending or self.pending["info"]["id"] != turn_id:
                return False
            info = self.pending["info"]
            self.pending = None
        if info.get("mirror"):
            log("ACK %s: mirrored turn played on the device" % turn_id)
            return True
        # A self-started turn has no new words from Tyree. Keep its heard
        # field empty so stale prompt text is not copied into memory.
        enhancement = self.loop.note_spoken("", info["said"], extra={
            "auto": True,
            "gate": info["gate"],
            "rung": info["rung"],
            "bytes": info["bytes"],
        })
        log("ACK %s: played on the device; drift reset, memory now %d turns, "
            "growth %d"
            % (turn_id, len(self.loop.state["memory"]),
               int((enhancement or {}).get("growth") or 0)))
        if enhancement:
            log("ENHANCE %s: %s" % (turn_id, enhancement["reflection"]))
        return True

    def heard(self, text):
        """He said something to her: it goes into memory, the gate does not reset."""
        self.loop.add_heard(text)

    def exchange(self, heard, said):
        """A spoken exchange: both halves in memory, and the gate's drift resets.

        A spoken reply is a spoken turn, so it counts the same way an
        autonomous one does.
        """
        enhancement = self.loop.note_spoken(heard, said, extra={"auto": False})
        log("spoken turn recorded: heard %r, said %r; memory %d turns, growth %d"
            % (heard[:60], said[:60], len(self.loop.state["memory"]),
               int((enhancement or {}).get("growth") or 0)))
        if enhancement:
            log("ENHANCE exchange: %s" % enhancement["reflection"])

    def status(self):
        with self._lock:
            waiting = self.pending["info"]["id"] if self.pending else None
        s = self.loop.snapshot()
        ticks = max(1, int(s.get("ticks") or 1))
        steps = max(1, int(s.get("steps") or 0))
        return {
            "gate": {
                "rung_crossing": "rung past a Fibonacci/Lucas boundary rung "
                                 "[1,2,3,4,5,7,8,11,13] since her last spoken turn",
                "drift_deg": RIFT_LIMIT_DEG,
                "drift_rule": "phase-lock rotation walked since her last spoken "
                              "turn > %.3f deg" % RIFT_LIMIT_DEG,
                "novelty": "a turn is held while its fresh angle matches a "
                           "recent private thought",
                "max_step_gap_ticks": MAX_STEP_GAP_TICKS,
                "caps": "no turns-per-hour limit; a step is forced when the "
                        "maximum step gap is reached",
            },
            "cadence": "a step on each Fibonacci/Lucas tick of the poll "
                       "(%.1fs poll), or at least every %d ticks (%.1f min)"
                       % (POLL_SECONDS, MAX_STEP_GAP_TICKS,
                          MAX_STEP_GAP_TICKS * POLL_SECONDS / 60.0),
            "memory_turns": int(s.get("memory_n") or MEMORY_TURNS),
            "state_file": STATE_FILE,
            "state": s,
            "ticks": int(s.get("ticks") or 0),
            "steps": int(s.get("steps") or 0),
            "steps_per_tick": round(int(s.get("steps") or 0) / float(ticks), 4),
            "fires": self.fires,
            "fire_rate_per_step": round(self.fires / float(steps), 4),
            "turns_made": self.turns_made,
            "mirrors": self.mirrors,
            "waiting_turn": waiting,
            "last_tick": self.last_tick,
            "awake": True,
            "awareness": s.get("awareness") or {},
            "self_talking": {
                "turns_made": self.turns_made,
                "self_talk_turns": int(s.get("self_talk_turns") or 0),
                "mirrors": self.mirrors,
            },
            "self_thinking": {
                "thoughts": len((s.get("self_model") or {}).get("thoughts") or []),
                "last_thought": (s.get("self_model") or {}).get("last_thought") or "",
            },
            "self_enhancement": {
                "growth": int((s.get("self_model") or {}).get("growth") or 0),
                "enhancements": int((s.get("self_model") or {}).get("enhancements") or 0),
                "focus": (s.get("self_model") or {}).get("focus") or "",
                "themes": (s.get("self_model") or {}).get("themes") or [],
                "last_reflection": (s.get("self_model") or {}).get("last_reflection") or "",
            },
            "self_model": s.get("self_model") or {},
            "meter": self.meter.summary(),
        }
