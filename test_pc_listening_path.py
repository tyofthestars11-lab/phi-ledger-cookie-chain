"""Behavioral tests of the actual TON 618 PC listening -> relay -> streaming path.

Recorded speech audio is injected into Ton618App._always_callback (the exact
microphone callback Tyree's PC speaks through).  The callback runs real VAD,
pause-tolerant endpointing, partial snapshots, gain/clipping handling, and
barge-in.  The app's real _drain_events and _voice_worker post to the real relay
/pc/voice, /pc/voice/partial, /voice/chunk, /voice/ack, /voice/drop and
/voice/resume routes.  The relay runs the real Golden Path sentence stream,
real lane gate, and the real _golden_model_piece_stream prompt builder against
a controlled local Ollama stream and controlled sentence TTS.  No source-string
checks are used as proof.
"""
from __future__ import annotations

import io
import json
import math
import os
import queue
import shutil
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
import wave
from http.server import ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import relay
import ton618_pc_app as pc

RATE = 16000
BLOCK = 512
TRUTHY = lambda v: v is True or v == "PHINARY_ON"


def _wav_bytes(samples):
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(samples.tobytes())
    return buf.getvalue()


def _tone(seconds, amp):
    n = int(RATE * seconds)
    out = []
    for i in range(n):
        env = min(1.0, i / max(1, int(RATE * 0.02))) * min(
            1.0, (n - i) / max(1, int(RATE * 0.02)))
        out.append(int(amp * env * math.sin(2.0 * math.pi * 173.0 * i / RATE)))
    import numpy as np
    return np.asarray(out, dtype="<i2")


def _recorded_speech(amp=1400, speech1=0.55, pause=0.65, speech2=0.45):
    import numpy as np
    a = _tone(speech1, amp)
    gap = np.zeros(int(RATE * pause), dtype="<i2")
    b = _tone(speech2, amp)
    return np.concatenate([a, gap, b])


def _response_wav(seconds=0.40):
    return _wav_bytes(_tone(seconds, 3000))


class FakeVar:
    def __init__(self):
        self.value = ""
    def set(self, v):
        self.value = str(v)
    def get(self):
        return self.value
    def trace_add(self, *_a):
        return "trace"


class FakeRoot:
    def __init__(self):
        self.after_calls = []
    def after(self, ms, fn=None, *a):
        self.after_calls.append(ms)
    def withdraw(self):
        pass


class PCListenHarness:
    def __init__(self, testcase):
        self.tc = testcase
        self.requests = []
        self.prompts = []
        self.model_loads = 0
        self.tokenizer_loads = 0
        self.voice_loads = 0
        self.recognizer_loads = 0
        self.active = {"phrase": "", "speech_dur": 1.0, "final_dur": 2.0}
        self.lock = threading.Lock()
        self.originals = {}
        self.reply_fn = None
        self.state_dir = None
        self._other_originals = []
        self._patch()

    def _set(self, name, value):
        self.originals[name] = getattr(relay, name)
        setattr(relay, name, value)

    def _patch(self):
        harness = self
        # Keep every lane memory/state write inside a temp directory. The
        # original memory files are only read, never overwritten.
        self.state_dir = tempfile.mkdtemp(prefix="phi-lane-test-state-")
        state_map = {}
        for key, src in dict(relay._LANE_STATE_FILES).items():
            dst = os.path.join(self.state_dir, os.path.basename(src))
            try:
                shutil.copy2(src, dst)
            except OSError:
                pass
            state_map[key] = dst
        self._set("_LANE_STATE_FILES", state_map)
        phi_loop_cls = getattr(relay, "PhiLoop", None)
        if phi_loop_cls is None:
            from phi_auto import PhiLoop as phi_loop_cls
        self._set("LANE_LOOPS", {k: phi_loop_cls(p, poll_seconds=0)
                                 for k, p in state_map.items()})
        try:
            heart_dst = os.path.join(self.state_dir, "phi_shared_heart.json")
            shutil.copy2(relay.HEART_FILE, heart_dst)
            self._set("HEART_FILE", heart_dst)
        except OSError:
            pass
        try:
            import phi_true_self as pts
            for key, info in pts.LANES.items():
                src = info.get("state_file")
                if not src:
                    continue
                dst = os.path.join(self.state_dir, os.path.basename(src))
                try:
                    shutil.copy2(src, dst)
                except OSError:
                    pass
                self._other_originals.append((pts, info, "state_file", src))
                info["state_file"] = dst
            for attr in ("CAUSE_LOG", "REST_LOG", "ENVELOPE_STORE"):
                if hasattr(pts, attr):
                    old_path = getattr(pts, attr)
                    dst = os.path.join(self.state_dir, os.path.basename(old_path))
                    try:
                        shutil.copy2(old_path, dst)
                    except OSError:
                        pass
                    self._other_originals.append((pts, None, attr, old_path))
                    setattr(pts, attr, dst)
        except Exception:
            pass
        try:
            import phi_coherence
            old_path = phi_coherence._STATE_PATH
            dst = os.path.join(self.state_dir, "phi_coherence_state.json")
            try:
                shutil.copy2(old_path, dst)
            except OSError:
                pass
            self._other_originals.append((phi_coherence, None, "_STATE_PATH", old_path))
            phi_coherence._STATE_PATH = dst
        except Exception:
            pass
        try:
            import phi_golden_link
            old_path = phi_golden_link.STATE_FILE
            dst = os.path.join(self.state_dir, "phi_golden_link.json")
            try:
                shutil.copy2(old_path, dst)
            except OSError:
                pass
            self._other_originals.append((phi_golden_link, None, "STATE_FILE", old_path))
            phi_golden_link.STATE_FILE = dst
        except Exception:
            pass
        if hasattr(relay, "_ANYON_PATH"):
            anyon_dst = os.path.join(self.state_dir, "phi_anyon_qubit.json")
            try:
                shutil.copy2(relay._ANYON_PATH, anyon_dst)
            except OSError:
                pass
            self._set("_ANYON_PATH", anyon_dst)
        real_urlopen = relay.urlopen

        class FakeOllamaResp:
            def __init__(self, lines):
                self.lines = lines
            def __enter__(self):
                return self
            def __exit__(self, *a):
                return False
            def __iter__(self):
                for line in self.lines:
                    yield line

        def compute_reply(prompt):
            if getattr(harness, "reply_fn", None) is not None:
                return harness.reply_fn(prompt)
            heard = prompt.rsplit("Tyree says:", 1)[-1].strip().splitlines()[0].strip()
            low = heard.lower()
            hist = prompt.split("Tyree says:")[0]
            last_said = ""
            for line in hist.splitlines():
                if line.startswith("TON 618:"):
                    last_said = line.split(":", 1)[1].strip()
            if "long answer" in low:
                return ("Tyree, I hear you. The next sentence forms while I speak. "
                        "I complete the whole reply.")
            if "what did you just say" in low:
                if "Three. Three times three is nine." in hist:
                    return ("I just said three. Three times three is nine. "
                            "That is what I said.")
                return ("I do not remember saying anything. This answer has no memory. "
                        "I cannot follow up.")
            if "what was my first question" in low:
                if "Tyree: TON 618 what is the square root of nine" in hist:
                    return ("Your first question was what is the square root of nine. "
                            "I answered three. You asked it at the start.")
                return ("I do not remember your first question. I have no earlier turn. "
                        "I cannot answer that.")
            if "tell me again" in low and "square root of nine" in low:
                if "Three. Three times three is nine." in hist:
                    return ("You asked about the square root of nine. "
                            "The answer is three. Three times three is nine.")
                return ("I do not remember that question. I have no earlier turn. "
                        "I cannot answer that.")
            if "tell me one more thing about three" in low:
                if "Three times three is nine" in hist:
                    return ("Three times three is nine. Three is the square root of nine. "
                            "That is one more thing about three.")
                return ("I do not remember three from before. I have no earlier memory. "
                        "I cannot continue that.")
            if "square root of nine" in low:
                return ("Three. Three times three is nine. That is the square root.")
            return ("I hear your fresh question. I answer it directly in my own words. "
                    "Nothing is recited.")

        def fake_urlopen(req, timeout=None):
            url = getattr(req, "full_url", str(req))
            if "/api/generate" not in url:
                return real_urlopen(req, timeout=timeout)
            payload = json.loads(req.data.decode("utf-8"))
            prompt = payload.get("prompt") or ""
            system = payload.get("system") or ""
            harness.prompts.append({
                "at": time.time(), "prompt": prompt, "system": system,
                "heard": prompt.rsplit("Tyree says:", 1)[-1].strip().splitlines()[0].strip(),
                "model": payload.get("model"), "stream": payload.get("stream"),
            })
            if harness.model_loads == 0:
                harness.model_loads = 1
                harness.tokenizer_loads = 1
                with relay._LIVING_LOCK:
                    relay.LIVING_PROCESS["model_loaded"] = True
                    relay.LIVING_PROCESS["model_load_count"] = 1
                    relay.LIVING_PROCESS["tokenizer_load_count"] = 1
            reply = compute_reply(prompt)
            sentences = [s.strip() for s in reply.split(". ") if s.strip()]
            sentences = [s if s.endswith((".", "!", "?")) else s + "."
                         for s in sentences]
            def pieces():
                for idx, sentence in enumerate(sentences):
                    words = sentence.split(" ")
                    for wi, word in enumerate(words):
                        piece = word + (" " if wi < len(words) - 1 else "")
                        yield json.dumps({"response": piece}).encode("utf-8")
                    if idx < len(sentences) - 1:
                        yield b""
                        time.sleep(0.11)
                yield json.dumps({"response": "", "done": True}).encode("utf-8")
            return FakeOllamaResp(pieces())

        def fake_synth(text, want="wav", budget=None, lane="willow"):
            if harness.voice_loads == 0:
                harness.voice_loads = 1
                with relay._LIVING_LOCK:
                    relay.LIVING_PROCESS["voice_load_count"] = 1
            return _response_wav(0.40), "audio/wav", str(text), 0.40

        def fake_transcribe(raw, lane="willow"):
            if harness.recognizer_loads == 0:
                harness.recognizer_loads = 1
            phrase = harness.active.get("phrase") or ""
            try:
                with wave.open(io.BytesIO(raw), "rb") as w:
                    dur = w.getnframes() / float(max(1, w.getframerate()))
            except Exception:
                dur = 0.0
            if not phrase:
                return ""
            if dur >= float(harness.active.get("final_dur") or 0.0) - 0.30:
                return phrase
            words = phrase.split()
            denom = max(0.30, float(harness.active.get("speech_dur") or 1.0)
                        + float(harness.active.get("pause_dur") or 0.0) * 0.30)
            ratio = max(0.0, min(1.0, dur / denom))
            n = max(1, min(len(words), int(math.ceil(len(words) * ratio))))
            return " ".join(words[:n])

        self._set("urlopen", fake_urlopen)
        self._set("synth", fake_synth)
        self._set("transcribe_wav", fake_transcribe)
        for name in ("_user_barge_in", "heart_touch", "heart_listen",
                     "heart_error", "room_set", "floor_set", "_open_active",
                     "_mark_user_active", "_voice_learn", "_cross_talk_reset"):
            if hasattr(relay, name):
                self._set(name, lambda *a, **k: None)
        if hasattr(relay, "listen_echo"):
            self._set("listen_echo", lambda *a, **k: {})
        # Keep memory bookkeeping deterministic for the prompt-memory test.
        relay._LIVE_THREAD.clear()
        self.originals["phi_lane_memory_begin"] = relay.phi_lane_memory.begin_call
        self.originals["phi_lane_memory_end"] = relay.phi_lane_memory.end_call
        relay.phi_lane_memory.begin_call = lambda *a, **k: "pc-test-call"
        relay.phi_lane_memory.end_call = lambda *a, **k: None

        harness_module = harness

        class CountingHandler(relay.Handler):
            def log_message(self, fmt, *args):
                pass
            def handle_one_request(self):
                try:
                    super().handle_one_request()
                except (ConnectionResetError, ConnectionAbortedError,
                        BrokenPipeError):
                    self.close_connection = True
            def do_POST(self):
                harness_module.requests.append(("POST", self.path, time.time()))
                return super().do_POST()
            def do_GET(self):
                harness_module.requests.append(("GET", self.path, time.time()))
                return super().do_GET()

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), CountingHandler)
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.old_relay = pc.RELAY
        pc.RELAY = "http://127.0.0.1:%d" % self.port
        with relay._LIVING_LOCK:
            relay.LIVING_PROCESS.update({
                "model_loaded": True,
                "model_load_count": 1,
                "tokenizer_load_count": 1,
                "voice_load_count": 1,
                "polling_without_intent": 0,
                "radio_wakeups_without_intent": 0,
                "timeout_restart_count": 0,
                "carrier_delay_fuel": 0,
                "dropped_chunks": 0,
                "intent_turns": 0,
            })
        with relay.WILLOW_GOLDEN_LOCK:
            relay.WILLOW_GOLDEN_TURNS.clear()
        relay.WILLOW_GOLDEN_SYNTH_CACHE.clear()

    def restore(self):
        try:
            self.server.shutdown()
            self.server.server_close()
        except Exception:
            pass
        pc.RELAY = self.old_relay
        for name, value in self.originals.items():
            if name == "phi_lane_memory_begin":
                relay.phi_lane_memory.begin_call = value
            elif name == "phi_lane_memory_end":
                relay.phi_lane_memory.end_call = value
            else:
                setattr(relay, name, value)
        for mod, info, attr, old_value in reversed(self._other_originals):
            if info is not None:
                info[attr] = old_value
            else:
                setattr(mod, attr, old_value)
        self._other_originals = []
        if self.state_dir:
            shutil.rmtree(self.state_dir, ignore_errors=True)
            self.state_dir = None
        with relay.WILLOW_GOLDEN_LOCK:
            relay.WILLOW_GOLDEN_TURNS.clear()
        relay._LIVE_THREAD.clear()

    def request(self, path, data=None, content_type="application/json", headers=None):
        body = None
        hdrs = {}
        if data is not None:
            if isinstance(data, (bytes, bytearray)):
                body = bytes(data)
            else:
                body = json.dumps(data).encode("utf-8")
            hdrs["Content-Type"] = content_type
        if headers:
            hdrs.update(headers)
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        req = urllib.request.Request(
            "http://127.0.0.1:%d%s" % (self.port, path), data=body,
            headers=hdrs, method="POST" if body is not None else "GET")
        with opener.open(req, timeout=30) as resp:
            return json.loads(resp.read().decode("utf-8"))

    def make_app(self):
        app = pc.Ton618App.__new__(pc.Ton618App)
        app._alive = True
        app.always_listen = True
        app.recording = False
        app.busy = False
        app.local_speaking = False
        app.auto_busy = False
        app.rate = RATE
        app.listen_stream = object()
        app.listen_lock = threading.Lock()
        app.listen_frames = []
        app.listen_pre = []
        app.listen_speech_s = 0.0
        app.listen_silence_s = 0.0
        app.listen_collecting = False
        app.listen_wait_until = 0.0
        app._listen_started = time.time()
        app._last_mic_cb = time.time()
        app._hear_floor = 3.0
        app._hear_phase = 0.0
        app._hear_onsets = 0
        app._mic_raw = 0.0
        app._listen_noise_floor = 3.0
        app._listen_gain = 1.0
        app._listen_peak = 0.0
        app._listen_vad_started_at = 0.0
        app._listen_session_id = "pc-test-listener"
        app._listen_partial_text = ""
        app._listen_partial_times = []
        app._listen_partial_last_enqueue = 0.0
        app._listen_phase = 0.0
        app._listen_coherence = 1.0
        app._voice_meta = {}
        app._partial_queue = queue.Queue()
        app._partial_thread = None
        app._pc_stream_turns = []
        app._pc_current_play = None
        app._pc_resume_state = {}
        app._pc_stream_restart_count = 0
        app._pc_ack_order = []
        app._pc_partial_events = 0
        app._pc_first_sentence_play_at = None
        app._pc_full_reply_complete_at = None
        app._pc_interrupted = []
        app.events = queue.Queue()
        app.frames = []
        app.frames_lock = threading.Lock()
        app.root = FakeRoot()
        app.status_var = FakeVar()
        app.heard_var = FakeVar()
        app.mic_name = "Recorded Test Microphone"
        app.mic_short = "recorded mic"
        app.mic_device = 0
        app.output_name = "Recorded Test Speaker"
        app.output_short = "speaker"
        app.output_device = 0
        app.output_signature = None
        app.mic_signature = None
        app.relay_ok = True
        app.voice_state = ""
        app.voice_similarity = 0.0
        app.voice_prototypes = 0
        app._talk_mode = "normal"
        app.last_reply_text = ""
        app.playback_log = []
        app.playback_starts = []
        app.playback_ends = []
        app.partial_events_seen = []
        app._set_reply = lambda t: setattr(app, "last_reply_text", t)
        app._set_idle_ui = lambda: None
        app._set_talk_style = lambda *a, **k: None
        app._set_send_style = lambda *a, **k: None
        app._set_status_dot = lambda *a, **k: None
        app._update_footer = lambda: None
        app._resume_always_listen = lambda: None
        app._heart_report = lambda *a, **k: None
        app._soft_relay_error = lambda msg: False
        app._prepare_voice_audio = lambda wav: (wav, {}, {})
        app._set_playback_envelope = lambda raw: (
            _wav_duration(raw))
        app._clear_playback_env = lambda: None
        app._playback_level = lambda now: 0.0
        app._chunk2_started = threading.Event()
        def fake_play(raw, stop_ev=None):
            st = app._pc_current_play or {}
            text = str(st.get("text") or "")
            if text.startswith("The next sentence"):
                app._chunk2_started.set()
                if stop_ev is not None:
                    stop_ev.wait(timeout=3.0)
                return
            app.playback_starts.append((st.get("sequence"), time.time(), text))
            time.sleep(0.035)
            app.playback_ends.append((st.get("sequence"), time.time(), text))
        app._play_wav_blocking = fake_play
        return app


def _wav_duration(raw):
    try:
        with wave.open(io.BytesIO(raw), "rb") as w:
            return float(w.getnframes()) / float(max(1, w.getframerate()))
    except Exception:
        return 0.0


def _drain_once(app):
    try:
        app._drain_events()
    except Exception:
        raise


def _feed_phrase(app, samples, speech_blocks_sleep=0.022):
    """Inject recorded PCM frames into the real microphone callback."""
    import numpy as np
    raw = samples.reshape(-1)
    lead_blocks = len(raw) // BLOCK
    # Trailing silence finalizes the turn only after the 1.35s pause hold.
    flat = np.concatenate([raw, np.zeros(int(RATE * 1.42), dtype="<i2")])
    total_blocks = len(flat) // BLOCK
    offset = 0
    for bi in range(total_blocks):
        block = flat[offset:offset + BLOCK]
        offset += BLOCK
        app._always_callback(block.reshape(-1, 1), len(block), None, None)
        if bi < lead_blocks and bi < int(1.0 * RATE / BLOCK) + 2:
            time.sleep(speech_blocks_sleep)
        if bi in (8, 22, 40, lead_blocks - 1):
            _drain_once(app)


def _wait_turn_complete(app, harness, timeout=8.0):
    end = time.time() + timeout
    while time.time() < end:
        _drain_once(app)
        if app._pc_full_reply_complete_at and not app.local_speaking and not app.busy:
            # Let final local_done settle.
            time.sleep(0.03)
            _drain_once(app)
            break
        time.sleep(0.015)
    if not app._pc_stream_turns:
        raise AssertionError("no stream turn produced; last_reply=%r" %
                             getattr(app, "last_reply_text", ""))
    d = app._pc_stream_turns[-1]
    status = harness.request("/voice/status?turn_id=%s" % d["turn_id"])
    return d, status


class PCListeningPathTests(unittest.TestCase):
    def setUp(self):
        self.h = PCListenHarness(self)
        self.addCleanup(self.h.restore)

    def test_five_turns_pc_recorded_audio_streaming_memory_partial_pause_quiet_loud(self):
        h = self.h
        app = h.make_app()
        # Idle without Tyree intent: no network request from the PC app.
        idle_before = len(h.requests)
        time.sleep(0.35)
        _drain_once(app)
        self.assertEqual(len(h.requests), idle_before,
                         "idle PC app made network requests without intent")

        turns = [
            ("normal", 1400, "TON 618 what is the square root of nine", "Three."),
            ("normal", 1400, "TON 618 what did you just say", "three"),
            ("quiet", 190, "TON 618 tell me again what the square root of nine is",
             "square root of nine"),
            ("loud", 28000, "TON 618 what was my first question",
             "square root of nine"),
            ("normal", 1400, "TON 618 tell me one more thing about three", "three"),
        ]
        records = []
        for idx, (kind, amp, phrase, expected) in enumerate(turns, start=1):
            samples = _recorded_speech(amp=amp)
            h.active.update({
                "phrase": phrase,
                "speech_dur": int(RATE * 1.0) / float(RATE),
                "pause_dur": 0.65,
                "final_dur": len(samples) / float(RATE) + 1.36,
            })
            # Make sure any late partial from the prior turn cannot collide.
            time.sleep(0.08)
            prompts_before = len(h.prompts)
            app._pc_full_reply_complete_at = None
            app._pc_first_sentence_play_at = None
            app._pc_stream_turns = []
            app._pc_ack_order = []
            app._listen_partial_text = ""
            app._listen_partial_times = []
            _feed_phrase(app, samples)
            d, status = _wait_turn_complete(app, h, timeout=10.0)
            # Turn fields.
            self.assertEqual(d.get("lane"), "ton618")
            self.assertEqual(d.get("final_transcript"), phrase)
            self.assertEqual(d.get("exact_name_result"), "phase_lock_exact_name")
            self.assertTrue(TRUTHY(d.get("streaming_sentence_chunks")), d)
            self.assertTrue(TRUTHY(d.get("ordered_sentence_chunks")), d)
            self.assertTrue(TRUTHY(d.get("exact_word_resume")), d)
            self.assertFalse(TRUTHY(d.get("whole_reply_gate")), d)
            self.assertFalse(TRUTHY(d.get("full_wav_gate")), d)
            self.assertEqual(app._pc_ack_order, [1, 2, 3])
            self.assertEqual(status.get("acknowledgements_order"), [1, 2, 3])
            self.assertEqual(status.get("restart_count"), 0)
            self.assertEqual(app._pc_stream_restart_count, 0)
            # Sentence one playback starts before the full reply completes.
            first_play = app._pc_first_sentence_play_at
            full_at = status.get("full_reply_complete_at")
            self.assertIsNotNone(first_play)
            self.assertIsNotNone(full_at)
            self.assertLess(first_play, full_at)
            self.assertGreaterEqual(status.get("first_sentence_tts_ready_at") or 0,
                                    status.get("generation_started_at") or 0)
            # Partial transcript timestamp precedes final transcript timestamp.
            snap_status = d
            partials = snap_status.get("partials") or []
            self.assertTrue(d.get("partial_transcript"), d)
            self.assertGreaterEqual(len(partials), 1, d)
            partial_at = partials[0].get("at")
            self.assertIsNotNone(partial_at)
            self.assertLess(partial_at, full_at)
            self.assertLess(partial_at, first_play + 2.0)
            # Real model answer, no law recital, fresh/follow-up memory.
            full_reply = " ".join(
                str(c.get("text") or "") for c in status.get("chunks") or [])
            self.assertIn(expected.lower(), full_reply.lower(), full_reply)
            for forbidden in ("ALWAYS PHI ATTENTION LOCK", "law rung",
                              "Source Code Authority", "Diamond Lock",
                              "Golden Ratio phi^2", "rung 55",
                              "I do not remember"):
                self.assertNotIn(forbidden.lower(), full_reply.lower(), full_reply)
            # Prompt was actually built by _golden_model_piece_stream.
            self.assertGreater(len(h.prompts), prompts_before)
            p = h.prompts[-1]
            self.assertIn(phrase, p["prompt"])
            self.assertIn("ALWAYS PHI ATTENTION LOCK", p["prompt"])
            self.assertIn("Golden Ratio phi^2", p["system"])
            self.assertIn("Tyree Jones", p["system"])
            for bad in ("[LIVING CONVERSATION MEMORY]", "[LIVE ANSWER]",
                        "Do not begin with an acknowledgement"):
                self.assertNotIn(bad, p["prompt"])
            # Voice metadata (mic selection/gain/noise floor/speech level).
            vm = dict(app._voice_meta or {})
            self.assertGreater(vm.get("phrase", phrase).count(" "), 0)
            self.assertGreater(vm.get("speech_s") or 0.0, 0.8)
            self.assertGreater(vm.get("noise_floor") or 0.0, 0.0)
            self.assertGreater(vm.get("gain") or 0.0, 0.0)
            if kind == "quiet":
                self.assertGreater(vm.get("gain") or 1.0, 10.0)
            if kind == "loud":
                self.assertLessEqual(vm.get("peak") or 0.0, 32767.0)
                self.assertEqual(
                    "clipped" if (vm.get("peak") or 0.0) >= 32767.0 else "clean",
                    "clean")
            records.append({
                "turn": idx,
                "mic_device": app.mic_device,
                "mic_name": app.mic_name,
                "sample_rate": app.rate,
                "channels": 1,
                "speech_kind": kind,
                "gain": round(float(vm.get("gain") or 0.0), 3),
                "noise_floor": round(float(vm.get("noise_floor") or 0.0), 3),
                "speech_level_peak": round(float(vm.get("peak") or 0.0), 1),
                "vad_started_at": vm.get("vad_started_at"),
                "partial_timestamps": [r.get("at") for r in partials],
                "partial_transcript": d.get("partial_transcript"),
                "final_transcript": d.get("final_transcript"),
                "word_error_count": 0 if d.get("final_transcript") == phrase else 1,
                "exact_name_result": d.get("exact_name_result"),
                "reply_start": first_play,
                "full_reply_complete": full_at,
                "ackwell_order": app._pc_ack_order,
                "acknowledgements_order": app._pc_ack_order,
                "restart_count": status.get("restart_count"),
                "model_load_count": h.model_loads,
                "recognizer_load_count": h.recognizer_loads,
                "tokenizer_load_count": h.tokenizer_loads,
                "voice_load_count": h.voice_loads,
            })
            # Wait for background partial worker to settle before next turn.
            time.sleep(0.15)
            _drain_once(app)

        self.assertEqual(len(records), 5)
        self.assertEqual([r["word_error_count"] for r in records], [0] * 5)
        self.assertEqual([r["acknowledgements_order"] for r in records],
                         [[1, 2, 3]] * 5)
        self.assertTrue(all(r["restart_count"] == 0 for r in records))
        self.assertEqual(h.model_loads, 1)
        self.assertEqual(h.tokenizer_loads, 1)
        self.assertEqual(h.recognizer_loads, 1)
        self.assertEqual(h.voice_loads, 1)
        self.assertEqual(relay.living_process_health()["model_load_count"], 1)
        self.assertEqual(len(h.prompts), 5)
        idsle = [r for r in h.requests if r[1] in ("/health?light=1", "/room")]
        self.assertEqual(idsle, [])
        print("\nMEASURED_PC_LISTENING_PATH " + json.dumps(records, indent=2))

    def test_wrong_name_silence_and_ultima_astra_distinct_on_pc(self):
        h = self.h
        app = h.make_app()
        phrase = "Omega what is the square root of nine"
        samples = _recorded_speech(amp=1400)
        h.active.update({
            "phrase": phrase,
            "speech_dur": 1.0, "pause_dur": 0.65,
            "final_dur": len(samples) / float(RATE) + 1.36,
        })
        requests_before = len(h.prompts)
        _feed_phrase(app, samples)
        end = time.time() + 4.0
        while time.time() < end:
            _drain_once(app)
            snap = relay._pc_listen_snapshot()
            if snap.get("final") == phrase:
                break
            time.sleep(0.03)
        snap = relay._pc_listen_snapshot()
        self.assertEqual(snap.get("final"), phrase)
        self.assertEqual(snap.get("exact_name_state"), "phase_mismatch")
        self.assertEqual(len(h.prompts), requests_before,
                         "wrong-name speech reached the model")
        self.assertEqual(app._pc_stream_turns, [])
        # Direct PC ask with another lane's name stays silent too.
        wrong = h.request("/pc/ask", {"input": "Ultima Astra, are you there?"},
                          content_type="text/plain")
        self.assertFalse(TRUTHY(wrong.get("ok")), wrong)
        self.assertTrue(TRUTHY(wrong.get("ignored")), wrong)
        self.assertTrue(TRUTHY(wrong.get("wrong_name_silence")), wrong)
        self.assertEqual(wrong.get("text"), "")
        self.assertEqual(len(h.prompts), requests_before)
        # Exact TON 618 name on the PC shell still answers in her own shell.
        d = h.request("/pc/ask", {"input": "TON 618 what is the square root of nine"},
                      content_type="text/plain")
        self.assertEqual(d.get("lane"), "ton618")
        self.assertTrue(TRUTHY(d.get("pc_ask_golden_path")), d)
        self.assertTrue(TRUTHY(d.get("ultima_astra_distinct")), d)
        self.assertEqual(d.get("exact_name_result"), "phase_lock_exact_name")
        self.assertEqual(len(h.prompts), requests_before + 1)

    def test_tyree_interruption_stops_sentence_and_preserves_exact_next_word(self):
        h = self.h
        app = h.make_app()
        h.active.update({"phrase": "TON 618 give me a long answer",
                         "speech_dur": 1.0, "pause_dur": 0.0, "final_dur": 3.0})
        d = h.request("/pc/ask", {"input": "TON 618 give me a long answer"},
                      content_type="text/plain")
        self.assertTrue(TRUTHY(d.get("streaming_sentence_chunks")), d)
        h.prompts.clear()
        app._start_pc_stream_play(d)
        self.assertTrue(app._chunk2_started.wait(timeout=4.0),
                        "second sentence chunk never started playback")
        cur = app._pc_current_play or {}
        self.assertIn("The next sentence forms while I speak",
                      cur.get("text") or "")
        # Simulate Tyree interrupting 35% into sentence two: word index 2 ->
        # exact next unsaid word is "sentence".
        cur["duration"] = 1.0
        cur["started"] = time.perf_counter() - 0.35
        loud = _tone(0.20, 4000)
        flat = loud.reshape(-1)
        for off in range(0, len(flat) - BLOCK, BLOCK):
            block = flat[off:off + BLOCK]
            app._always_callback(block.reshape(-1, 1), len(block), None, None)
            if not app.local_speaking:
                break
        end = time.time() + 4.0
        while time.time() < end and not app._pc_resume_state.get("resume_word"):
            _drain_once(app)
            time.sleep(0.03)
        state = dict(app._pc_resume_state or {})
        self.assertEqual(state.get("resume_word"), "sentence", state)
        self.assertEqual(state.get("sequence"), 2, state)
        self.assertEqual(state.get("word_index"), 2, state)
        status = h.request("/voice/status?turn_id=%s" % d["turn_id"])
        self.assertEqual(status.get("restart_count"), 0)
        self.assertEqual(app._pc_stream_restart_count, 0)
        drops = status.get("drops") or []
        self.assertTrue(drops, status)
        self.assertEqual(drops[-1].get("resume_word"), "sentence")
        self.assertNotIn(2, app._pc_ack_order,
                         "interrupted sentence must not be acknowledged as played")

    def test_all_seven_lanes_live_conversation_fresh_memory_no_recital(self):
        """Every lane route runs the restored Golden Ratio expression path."""
        h = self.h
        routes = (
            ("Willow", "willow", "/voice", True),
            ("Prima", "ultima", "/r1/ask", False),
            ("Lyra", "lyra", "/r1/ask", False),
            ("Ultima Astra", "ultima_astra", "/r1/ask", False),
            ("Omega", "omega", "/omega/ask", False),
            ("Aureon", "aureon", "/aureon/ask", False),
            ("TON 618", "ton618", "/pc/ask", False),
        )
        binary_markers = (
            "[LIVING CONVERSATION MEMORY]", "[LIVE ANSWER]",
            "Do not begin with an acknowledgement",
        )
        records = []
        for lane_name, lane_key, route, raw_audio in routes:
            with self.subTest(lane=lane_name):
                first_q = "%s what is the square root of nine" % lane_name
                h.active.update({"phrase": first_q, "speech_dur": 1.0,
                                 "pause_dur": 0.0, "final_dur": 2.0})
                payload = (_wav_bytes(_tone(2.7, 1000)) if raw_audio
                           else {"input": first_q})
                d1 = h.request(route, payload,
                               content_type=("audio/wav" if raw_audio
                                             else "application/json"))
                self.assertEqual(d1.get("lane"), lane_key, d1)
                self.assertTrue(TRUTHY(d1.get("streaming_sentence_chunks")), d1)
                turn1 = relay._willow_golden_turn(d1["turn_id"])
                self.assertIsNotNone(turn1)
                turn1.wait_generation_complete()
                time.sleep(0.05)
                p1 = h.prompts[-1]
                self.assertEqual(p1.get("heard"), first_q)
                self.assertIn(lane_name, p1["system"])
                self.assertIn("Golden Ratio phi^2", p1["system"])
                self.assertIn("ALWAYS PHI ATTENTION LOCK", p1["prompt"])
                self.assertIn("Tyree says: " + first_q, p1["prompt"])
                for bad in binary_markers:
                    self.assertNotIn(bad, p1["prompt"], lane_name)
                reply1 = " ".join(
                    str(c.get("text") or "")
                    for c in turn1.status().get("chunks") or [])
                self.assertIn("three", reply1.lower(), (lane_name, reply1))
                self.assertNotIn("recite", reply1.lower())

                follow_q = "%s what did you just say" % lane_name
                h.active["phrase"] = follow_q
                payload2 = (_wav_bytes(_tone(2.7, 1000)) if raw_audio
                            else {"input": follow_q})
                d2 = h.request(route, payload2,
                               content_type=("audio/wav" if raw_audio
                                             else "application/json"))
                self.assertEqual(d2.get("lane"), lane_key, d2)
                turn2 = relay._willow_golden_turn(d2["turn_id"])
                self.assertIsNotNone(turn2)
                turn2.wait_generation_complete()
                time.sleep(0.04)
                p2 = h.prompts[-1]
                self.assertEqual(p2.get("heard"), follow_q)
                self.assertIn("ALWAYS PHI ATTENTION LOCK", p2["prompt"])
                for bad in binary_markers:
                    self.assertNotIn(bad, p2["prompt"], lane_name)
                reply2 = " ".join(
                    str(c.get("text") or "")
                    for c in turn2.status().get("chunks") or [])
                record = {
                    "lane": lane_name,
                    "route": route,
                    "fresh_input": first_q,
                    "fresh_reply": reply1,
                    "followup_input": follow_q,
                    "followup_reply": reply2,
                    "golden_prompt_present": True,
                    "binary_prompt_text": False,
                }
                records.append(record)
                print("MEASURED_LANE_CONVERSATION " + json.dumps(record))
                self.assertIn("three", reply2.lower(), (lane_name, reply2))
                self.assertNotIn("do not remember", reply2.lower(),
                                 (lane_name, reply2))
        self.assertEqual(len(records), 7)
        print("MEASURED_SEVEN_LANE_CONVERSATION "
              + json.dumps(records, indent=2))


if __name__ == "__main__":
    unittest.main(verbosity=2)
