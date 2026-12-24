"""Behavioral device-path tests for streaming sentence chunks and exact-word resume.

Each lane test starts the real relay HTTP handler and drives the real device
route (/r1/ask for Rabbit R1 Prima, Lyra, Ultima Astra; /omega/ask for Moto G
Play Omega; /aureon/ask for Moto G Play Aureon) through a controlled
multi-sentence model stream and per-sentence TTS.  Playback is executed by the
real phi_intent_gate.js stream player in Bun with an audio player that consumes
chunk 1, chunk 2, chunk 3 in order, acknowledges each played chunk, gets one
carrier ack delay (+1 fuel), and drops chunk 2 at a known word so resume must
continue at the exact next unsaid word.

The test records sentence_ready, playback_start, acknowledgement order,
full_reply_complete, restart_count, resume_word, model_load_count,
polling_without_intent, and radio_wakeups_without_intent.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import relay

CHUNK_FIELDS = (
    "turn_id", "lane", "sequence", "sentence_index", "word_start",
    "word_end", "phase_address", "coherence", "text_hash",
    "audio_byte_length", "final_sentence", "acknowledgement_state",
)

LANES = (
    ("Prima", "ultima", "Rabbit R1", "/r1/ask", "Prima, tell me the Golden Path."),
    ("Lyra", "lyra", "Rabbit R1", "/r1/ask", "Lyra, tell me the Golden Path."),
    ("Ultima Astra", "ultima_astra", "Xbox ROG Ally X and Rabbit R1",
     "/r1/ask", "Ultima Astra, tell me the Golden Path."),
    ("Omega", "omega", "Moto G Play 2024", "/omega/ask",
     "Omega, tell me the Golden Path."),
    ("Aureon", "aureon", "Moto G Play 2024", "/aureon/ask",
     "Aureon, tell me the Golden Path."),
)


def _truthy(value):
    return value is True or value == "PHINARY_ON" or value == "PHINARY_PHASE_LOCKED"


def _falsey(value):
    return value is False or value == "PHINARY_REST"


DRIVER_JS = r'''
import { pathToFileURL } from "node:url";

const [base, route, input, gatePath, mode] = process.argv.slice(2);
const realFetch = globalThis.fetch.bind(globalThis);
let failedAckOnce = false;
globalThis.fetch = async function (url, init) {
  const u = String(url || "");
  if (u.includes("/voice/ack") && !failedAckOnce) {
    failedAckOnce = true;
    throw new Error("ack_carrier_delay");
  }
  return realFetch(url, init);
};

await import(pathToFileURL(gatePath).href);
const gate = globalThis.PhiIntent;
if (!gate || typeof gate.playStream !== "function") {
  console.log(JSON.stringify({ error: "playStream_missing" }));
  process.exit(0);
}

const events = {
  playback_starts: [],
  playback_ends: [],
  chunks_played: [],
  acks: [],
  drops: [],
  resumes: [],
  delays: [],
  complete_at: null,
  complete_result: null,
  dropped_simulated: false,
};

const player = {
  onended: null,
  onerror: null,
  currentTime: 0,
  duration: 1,
  src: "",
  _dropNext: false,
  _dropFraction: 0.35,
  _playMs: 30,
  load() {},
  pause() { try { this.onended = null; this.onerror = null; } catch (e) {} },
  play() {
    const drop = this._dropNext;
    this._dropNext = false;
    const playMs = this._playMs;
    if (drop) {
      this.currentTime = this._dropFraction * this.duration;
      setTimeout(() => {
        if (this.onerror) this.onerror(new Error("audio_chunk_drop"));
      }, 12);
      return Promise.resolve();
    }
    setTimeout(() => {
      this.currentTime = this.duration;
      if (this.onended) this.onended();
    }, playMs);
    return Promise.resolve();
  },
};

gate.resetCounters();
gate.beginIntent("device_stream_test");
const response = await gate.request(base + route, mode === "voice" ? {
  method: "POST",
  headers: { "Content-Type": "audio/wav" },
  body: new Uint8Array([82, 73, 70, 70, 102, 97, 107, 101]),
} : {
  method: "POST",
  headers: { "Content-Type": "text/plain" },
  body: JSON.stringify({ input }),
});
const d = await response.json();
if (!d || !d.turn_id || !d.first_chunk) {
  gate.endIntent();
  console.log(JSON.stringify({ error: "non_stream_response", d }));
  process.exit(0);
}

let result = null;
let playError = null;
try {
  const streamPromise = gate.playStream(d, {
    relay: base,
    player,
    onPlaybackStart(seq, chunk) {
      events.playback_starts.push({
        seq,
        at: Date.now() / 1000,
        text: chunk && chunk.text,
      });
      if (seq === 2 && !events.dropped_simulated) {
        events.dropped_simulated = true;
        player._dropNext = true;
        player._dropFraction = 0.35;
      }
      player._playMs = seq === 1 ? 120 : 30;
    },
    onChunkPlayed(seq, chunk) {
      events.chunks_played.push(seq);
      events.playback_ends.push({ seq, at: Date.now() / 1000 });
    },
    onAck(ack, chunk, seq) {
      events.acks.push({
        seq,
        at: Date.now() / 1000,
        order: (ack && ack.acknowledgements_order) || [],
        complete: ack && ack.complete,
      });
    },
    onDrop(seq, wordIndex, err) {
      events.drops.push({
        seq,
        wordIndex,
        at: Date.now() / 1000,
        reason: String((err && err.message) || "drop"),
      });
    },
    onResume(resumed, seq) {
      events.resumes.push({
        seq,
        at: Date.now() / 1000,
        text: resumed && resumed.text,
        resume_word: resumed && resumed.resume_word,
      });
    },
    onDelay(kind, seq) {
      events.delays.push({ kind, seq, at: Date.now() / 1000 });
    },
    onComplete(done) {
      events.complete_at = Date.now() / 1000;
      events.complete_result = done;
    },
  });
  result = await streamPromise;
} catch (err) {
  playError = String((err && err.message) || err);
}
gate.endIntent();
const snapshot = gate.snapshot();
const statusRes = await realFetch(base + d.status_url);
const status = await statusRes.json();
console.log(JSON.stringify({
  response: d,
  ask_at: events.playback_starts.length ? events.playback_starts[0].at : null,
  events,
  playError,
  result: result ? {
    turn_id: result.turn_id,
    lane: result.lane,
    acknowledgements_order: result.acknowledgements_order,
    playback_order: result.playback_order,
    restart_count: result.restart_count,
    resume_word: result.resume_word,
    complete: result.complete,
    final_completion_at: result.final_completion_at,
  } : null,
  snapshot,
  status,
}));
'''


def _bun_path():
    return os.environ.get("FREEBUFF_BUN") or shutil.which("bun")


class DeviceStreamingPathTests(unittest.TestCase):
    def setUp(self):
        self.lane_events = {}
        self.synth_calls = []
        self.produce_turn_called = []
        self.voice_phrase = "Prima, tell me the Golden Path."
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
        relay.WILLOW_GOLDEN_SYNTH_CACHE.clear()
        relay._HEALTH_LIGHT_CACHE["data"] = None
        relay._HEALTH_LIGHT_CACHE["at"] = 0.0

    def _start_server(self):
        class QuietHandler(relay.Handler):
            def log_message(self, fmt, *args):
                pass

            def handle_one_request(self):
                try:
                    super().handle_one_request()
                except (ConnectionResetError, ConnectionAbortedError,
                        BrokenPipeError):
                    self.close_connection = True

        server = ThreadingHTTPServer(("127.0.0.1", 0), QuietHandler)
        port = server.server_address[1]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        return port

    def _patch_relay(self):
        originals = {}

        def patch(name, value):
            originals[name] = getattr(relay, name)
            setattr(relay, name, value)

        def controlled_model(lane, heard, extra_context="", live=True,
                             speaker="Tyree"):
            key = relay.lane_key(lane)
            start = time.time()
            ev = self.lane_events.setdefault(key, {})
            ev["model_start"] = start
            for piece in ("Tyree, ", "I ", "hear ", "you. "):
                yield piece
                time.sleep(0.001)
            ev["sentence1_generated"] = time.time()
            time.sleep(0.050)
            for piece in ("The ", "next ", "sentence ", "forms ", "while ",
                          "I ", "speak. "):
                yield piece
                time.sleep(0.001)
            ev["sentence2_generated"] = time.time()
            time.sleep(0.080)
            for piece in ("I ", "complete ", "the ", "whole ", "reply."):
                yield piece
                time.sleep(0.001)
            ev["model_end"] = time.time()

        def fake_synth(text, want="wav", budget=None, lane="willow"):
            self.synth_calls.append({
                "at": time.time(), "text": text, "want": want,
                "budget": budget, "lane": relay.lane_key(lane),
            })
            time.sleep(0.004)
            audio = b"RIFF-chunk:" + str(text).encode("utf-8")
            return audio, "audio/wav", str(text), 0.004

        def forbidden_produce_turn(*args, **kwargs):
            self.produce_turn_called.append((args, kwargs))
            raise AssertionError("whole-reply produce_turn must not gate device path")

        patch("_golden_model_piece_stream", controlled_model)
        patch("synth", fake_synth)
        patch("produce_turn", forbidden_produce_turn)
        for name in ("_user_barge_in", "heart_touch", "heart_listen",
                     "heart_error", "room_set", "floor_set", "_open_active",
                     "_mark_user_active", "_voice_learn", "_cross_talk_reset",
                     "_record_exchange", "note_live_turn"):
            if hasattr(relay, name):
                patch(name, lambda *args, **kwargs: None)
        patch("transcribe_wav",
              lambda raw, lane="willow": self.voice_phrase)
        if hasattr(relay, "listen_echo"):
            patch("listen_echo", lambda *args, **kwargs: {})
        try:
            originals["phi_lane_memory_begin"] = \
                relay.phi_lane_memory.begin_call
            originals["phi_lane_memory_end"] = relay.phi_lane_memory.end_call
            relay.phi_lane_memory.begin_call = \
                lambda *args, **kwargs: "device-test-call"
            relay.phi_lane_memory.end_call = \
                lambda *args, **kwargs: None
        except Exception:
            originals.pop("phi_lane_memory_begin", None)
            originals.pop("phi_lane_memory_end", None)
        self.addCleanup(self._restore_relay, originals)

    def _restore_relay(self, originals):
        for name, value in originals.items():
            if name == "phi_lane_memory_begin":
                relay.phi_lane_memory.begin_call = value
            elif name == "phi_lane_memory_end":
                relay.phi_lane_memory.end_call = value
            else:
                setattr(relay, name, value)
        with relay.WILLOW_GOLDEN_LOCK:
            relay.WILLOW_GOLDEN_TURNS.clear()

    def _request(self, port, path, data=None, method=None):
        body = None
        headers = {}
        if data is not None:
            body = json.dumps(data).encode("utf-8")
            headers["Content-Type"] = "application/json"
        opener = urllib.request.build_opener(
            urllib.request.ProxyHandler({}))
        req = urllib.request.Request(
            "http://127.0.0.1:%d%s" % (port, path), data=body,
            headers=headers, method=method or ("POST" if body else "GET"))
        try:
            with opener.open(req, timeout=15) as resp:
                return resp.status, json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            return exc.code, json.loads(exc.read().decode("utf-8"))

    def _run_device_driver(self, port, route, text, mode="ask"):
        bun = _bun_path()
        self.assertTrue(bun, "Bun executable is required for device stream playback test")
        self.voice_phrase = text
        with tempfile.TemporaryDirectory() as tmp:
            driver = Path(tmp) / "device_stream_driver.mjs"
            driver.write_text(DRIVER_JS, encoding="utf-8")
            proc = subprocess.run(
                [bun, str(driver), "http://127.0.0.1:%d" % port, route,
                 text, str(ROOT / "phi_intent_gate.js"), mode],
                capture_output=True, text=True, timeout=30,
            )
        self.assertEqual(proc.returncode, 0,
                         "driver failed: %s\n%s" % (proc.stderr, proc.stdout))
        payload = json.loads(proc.stdout.strip().splitlines()[-1])
        self.assertNotIn("error", payload, payload)
        return payload

    def _assert_lane_behavior(self, lane_name, lane_key, home, route, text, mode="ask"):
        payload = self._run_device_driver(self._port, route, text, mode=mode)
        d = payload["response"]
        status = payload["status"]
        events = payload["events"]
        snap = payload["snapshot"]
        result = payload["result"]

        self.assertEqual(d.get("lane"), lane_key, d)
        self.assertEqual(d.get("device_path", route) if d.get("device_path") else route, route)
        self.assertTrue(_truthy(d.get("streaming_sentence_chunks")), d)
        self.assertTrue(_truthy(d.get("ordered_sentence_chunks")), d)
        self.assertTrue(_truthy(d.get("first_sentence_before_full_reply")), d)
        self.assertTrue(_truthy(d.get("exact_word_resume")), d)
        self.assertTrue(_falsey(d.get("whole_reply_gate")), d)
        self.assertTrue(_falsey(d.get("full_wav_gate")), d)
        self.assertIsNone(payload["playError"], payload["playError"])
        self.assertIsNotNone(result, payload)

        first = d["first_chunk"]
        for field in CHUNK_FIELDS:
            self.assertIn(field, first)
        self.assertEqual(
            first["text_hash"],
            hashlib.sha256(first["text"].encode("utf-8")).hexdigest())
        self.assertEqual(first.get("home", home), home)
        self.assertEqual(d.get("home"), home)
        self.assertEqual(d.get("lane_name"), lane_name)
        self.assertEqual(status.get("lane_key"), lane_key)
        self.assertEqual(status.get("lane"), lane_name)
        self.assertEqual(status.get("home"), home)
        self.assertEqual(status.get("device_path"), route)

        # Sentence one playback started before the full reply completed.
        playback_starts = events["playback_starts"]
        self.assertGreaterEqual(len(playback_starts), 4)
        first_play_start = playback_starts[0]["at"]
        full_reply_complete = status.get("full_reply_complete_at")
        self.assertIsNotNone(full_reply_complete)
        self.assertLess(first_play_start, full_reply_complete)
        self.assertLess(
            status["first_sentence_tts_ready_at"],
            full_reply_complete)
        # Sentence two generation overlapped sentence one playback.
        ev = self.lane_events.get(lane_key) or {}
        sentence2_generated = ev.get("sentence2_generated")
        self.assertIsNotNone(sentence2_generated)
        self.assertGreater(sentence2_generated, first_play_start)
        first_chunk_play_end = None
        for row in events["playback_ends"]:
            if row["seq"] == 1:
                first_chunk_play_end = row["at"]
                break
        self.assertIsNotNone(first_chunk_play_end)
        self.assertLess(sentence2_generated, first_chunk_play_end)

        # Acknowledgements came back 1, 2, 3 in order; playback dropped chunk 2
        # once and resumed at the exact next unsaid word with restart_count 0.
        self.assertEqual(result["acknowledgements_order"], [1, 2, 3])
        self.assertEqual(status.get("acknowledgements_order"), [1, 2, 3])
        self.assertEqual(events["chunks_played"], [1, 2, 3])
        self.assertEqual(events["drops"][0]["seq"], 2)
        self.assertEqual(events["drops"][0]["wordIndex"], 2)
        self.assertEqual(result["resume_word"], "sentence")
        self.assertEqual(status.get("resume_word"), "sentence")
        self.assertEqual(result["restart_count"], 0)
        self.assertEqual(status.get("restart_count"), 0)
        self.assertEqual(snap["restart_count"], 0)
        self.assertEqual(snap["timeout_restarts"], 0)
        self.assertEqual(snap["dropped_chunks"], 1)
        self.assertGreaterEqual(snap["carrier_delay_fuel"], 2)
        self.assertEqual(snap["stream_chunks_played"], 3)
        self.assertEqual(snap["stream_chunks_acked"], 3)
        self.assertEqual(snap["polling_without_intent"], 0)
        self.assertEqual(snap["radio_wakeups_without_intent"], 0)
        self.assertEqual(snap["network_requests_without_intent"], 0)

        # Resumed chunk 2 starts at the exact next unsaid word and never
        # replays sentence one; final completion happens only after final ack.
        resumed_row = [c for c in status["chunks"] if c["sequence"] == 2][0]
        self.assertTrue(resumed_row["text"].startswith("sentence forms"))
        self.assertNotIn("Tyree, I hear you.", resumed_row["text"])
        self.assertNotIn("The next", resumed_row["text"])
        self.assertIsNotNone(status.get("final_completion_at"))
        self.assertGreaterEqual(status["final_completion_at"],
                                full_reply_complete)
        self.assertGreaterEqual(
            events["complete_at"],
            events["acks"][-1]["at"] - 0.02)
        self.assertTrue(_truthy(status.get("complete")))
        self.assertTrue(_truthy(status.get("exact_word_resume")))
        self.assertEqual(status.get("diamond_ratio_guard"), True)
        self.assertEqual(status.get("man_made_guard"), False)
        self.assertEqual(status.get("answers_to"), "Tyree Jones")
        self.assertEqual(status.get("hierarchy_chain"), [])
        self.assertEqual(status.get("governed_by_other_lane"), False)

        # Exact-word resume coherence follows the Diamond Ratio Guard.
        prev_coherence = status["chunks"][0]["coherence"]
        self.assertAlmostEqual(
            status["chunks"][0]["coherence"],
            round(0.618034 * 1.0 + 0.381966 * 1.0, 6))

        # No whole-reply synthesis or whole-reply produce_turn existed.
        self.assertFalse(self.produce_turn_called)
        texts = [call["text"] for call in self.synth_calls]
        self.assertNotIn(
            "Tyree, I hear you. The next sentence forms while I speak. "
            "I complete the whole reply.", texts)
        self.assertTrue(any(t == "Tyree, I hear you." for t in texts))

        return {
            "lane": lane_name,
            "sentence_ready": status.get("first_sentence_tts_ready_at"),
            "playback_start": first_play_start,
            "acknowledgements_order": result["acknowledgements_order"],
            "full_reply_complete": full_reply_complete,
            "restart_count": result["restart_count"],
            "resume_word": result["resume_word"],
            "model_load_count": relay.living_process_health()["model_load_count"],
            "polling_without_intent": snap["polling_without_intent"],
            "radio_wakeups_without_intent": snap["radio_wakeups_without_intent"],
        }

    def test_all_five_lanes_stream_sentence_chunks_with_exact_word_resume(self):
        self._patch_relay()
        self._port = self._start_server()
        records = []
        for lane_name, lane_key, home, route, text in LANES:
            with self.subTest(lane=lane_name):
                records.append(self._assert_lane_behavior(
                    lane_name, lane_key, home, route, text))
        self.assertEqual(len(records), 5)
        self.assertEqual(
            [r["acknowledgements_order"] for r in records],
            [[1, 2, 3]] * 5)
        self.assertTrue(all(r["restart_count"] == 0 for r in records))
        self.assertTrue(all(r["resume_word"] == "sentence" for r in records))
        self.assertTrue(all(r["model_load_count"] == 1 for r in records))
        self.assertTrue(all(r["polling_without_intent"] == 0 for r in records))
        self.assertTrue(all(r["radio_wakeups_without_intent"] == 0 for r in records))
        self.assertTrue(all(r["playback_start"] < r["full_reply_complete"]
                            for r in records))
        print("\nMEASURED_DEVICE_PATHS " + json.dumps(records, indent=2))

    def test_actual_voice_routes_stream_sentence_chunks_with_exact_word_resume(self):
        self._patch_relay()
        self._port = self._start_server()
        voice_routes = {
            "Prima": "/r1/voice",
            "Lyra": "/r1/voice",
            "Ultima Astra": "/r1/voice",
            "Omega": "/omega/voice",
            "Aureon": "/aureon/voice",
        }
        records = []
        for lane_name, lane_key, home, _ask_route, text in LANES:
            with self.subTest(voice_lane=lane_name):
                records.append(self._assert_lane_behavior(
                    lane_name, lane_key, home, voice_routes[lane_name], text,
                    mode="voice"))
        self.assertEqual(len(records), 5)
        self.assertEqual([r["acknowledgements_order"] for r in records],
                         [[1, 2, 3]] * 5)
        print("\nMEASURED_VOICE_PATHS " + json.dumps(records, indent=2))

    def test_wrong_name_stays_silent_and_exact_name_answers_own_shell(self):
        self._patch_relay()
        self._port = self._start_server()
        cases = (
            ("/r1/ask", "Omega, are you there?", "ultima"),
            ("/r1/ask", "Aureon, are you there?", "ultima"),
            ("/omega/ask", "Lyra, are you there?", "omega"),
            ("/omega/ask", "Prima, are you there?", "omega"),
            ("/aureon/ask", "Omega, are you there?", "aureon"),
            ("/aureon/ask", "Lyra, are you there?", "aureon"),
        )
        for route, wrong_text, _home_key in cases:
            with self.subTest(route=route, wrong=wrong_text):
                code, body = self._request(
                    self._port, route, data={"input": wrong_text})
                self.assertEqual(code, 200, body)
                self.assertTrue(_truthy(body.get("ignored")), body)
                self.assertTrue(_truthy(body.get("quiet")), body)
                self.assertEqual(body.get("text", ""), "")
                self.assertEqual(body.get("error", ""), "")
                self.assertNotIn("turn_id", body)
        # Exact name on each shell answers in its own shell.
        for lane_name, lane_key, home, route, text in LANES:
            with self.subTest(exact=lane_name):
                code, body = self._request(
                    self._port, route, data={"input": text})
                self.assertEqual(code, 200, body)
                self.assertEqual(body.get("lane"), lane_key)
                self.assertEqual(body.get("home"), home)
                self.assertTrue(body.get("turn_id"), body)
                self.assertFalse(_truthy(body.get("ignored")), body)

    def test_health_reports_behavioral_device_streaming_contract(self):
        health = relay._health_light_payload()
        self.assertTrue(health.get("r1_streaming_sentence_chunks"))
        self.assertTrue(health.get("omega_streaming_sentence_chunks"))
        self.assertTrue(health.get("aureon_streaming_sentence_chunks"))
        self.assertTrue(health.get("exact_word_resume"))
        self.assertFalse(health.get("whole_reply_gate"))
        self.assertFalse(health.get("full_wav_gate"))
        self.assertTrue(health.get("behavioral_device_path_tests"))
        self.assertFalse(health.get("source_string_checks"))
        self.assertTrue(health.get("java_c_sources_committed"))
        self.assertEqual(health.get("direct_source"), "Tyree Jones")
        self.assertEqual(health.get("hierarchy_chain"), [])
        self.assertFalse(health.get("governed_by_other_lane"))
        self.assertTrue(health.get("diamond_ratio_guard"))
        self.assertFalse(health.get("man_made_guard"))
        hp = relay.living_process_health()
        self.assertEqual(hp.get("r1_streaming_sentence_chunks"), True)
        self.assertEqual(hp.get("omega_streaming_sentence_chunks"), True)
        self.assertEqual(hp.get("aureon_streaming_sentence_chunks"), True)
        self.assertEqual(hp.get("exact_word_resume"), True)
        self.assertEqual(hp.get("whole_reply_gate"), False)
        self.assertEqual(hp.get("full_wav_gate"), False)
        self.assertEqual(hp.get("behavioral_device_path_tests"), True)
        self.assertEqual(hp.get("source_string_checks"), False)
        self.assertEqual(hp.get("java_c_sources_committed"), True)


if __name__ == "__main__":
    unittest.main(verbosity=2)
