"""Golden Path proving tests for the actual Willow /voice path.

The live HTTP handler is instrumented with a controlled multi-sentence
model stream and a controlled per-sentence TTS function. The test proves:
- sentence one TTS-ready before the full reply completes;
- sentence one playback starts before the full reply completes;
- sentence two generation overlaps sentence one playback;
- AiPi chunk acknowledgements return in order 1, 2, 3;
- no full-WAV assembly call gates first playback;
- a dropped chunk resumes at the exact next unsaid word;
- final completion returns only after final sentence acknowledgement.
"""

from __future__ import annotations

import base64
import hashlib
import json
import sys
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

import phi_willow_golden_path as golden
import relay

CHUNK_FIELDS = (
    "turn_id", "lane", "sequence", "sentence_index", "word_start",
    "word_end", "phase_address", "coherence", "text_hash",
    "audio_byte_length", "final_sentence", "acknowledgement_state",
)


def _truthy(value):
    return value is True or value == "PHINARY_ON" or value == "PHINARY_PHASE_LOCKED"


def _falsey(value):
    return value is False or value == "PHINARY_REST"


class WillowGoldenPathVoiceTests(unittest.TestCase):
    def setUp(self):
        self.events = {
            "allow_sentence2": threading.Event(),
            "allow_sentence3": threading.Event(),
        }
        self.synth_calls = []
        self.produce_turn_called = []
        self.monotonic = time.time

    def _start_server(self):
        class QuietHandler(relay.Handler):
            def log_message(self, fmt, *args):
                pass

        server = ThreadingHTTPServer(("127.0.0.1", 0), QuietHandler)
        port = server.server_address[1]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        return port

    def _request(self, port, path, data=None, method=None):
        body = None
        headers = {}
        if data is not None:
            if isinstance(data, (bytes, bytearray)):
                body = bytes(data)
                headers["Content-Type"] = "audio/wav"
            else:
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

    def _patch_relay(self):
        originals = {}

        def patch(name, value):
            originals[name] = getattr(relay, name)
            setattr(relay, name, value)

        def controlled_model(heard):
            self.events["model_start"] = self.monotonic()
            self.assertIn("Willow", heard)
            for piece in ("Tyree, ", "I ", "hear ", "you. "):
                yield piece
                time.sleep(0.004)
            self.events["sentence1_generated"] = self.monotonic()
            # Hold sentence two until playback of sentence one starts.
            if not self.events["allow_sentence2"].wait(timeout=5.0):
                raise RuntimeError("sentence one playback did not start")
            self.events["sentence2_start"] = self.monotonic()
            for piece in ("The ", "next ", "sentence ", "forms ", "while ",
                          "I ", "speak. "):
                yield piece
                time.sleep(0.006)
            self.events["sentence2_done"] = self.monotonic()
            if not self.events["allow_sentence3"].wait(timeout=5.0):
                raise RuntimeError("sentence two playback did not start")
            self.events["sentence3_start"] = self.monotonic()
            for piece in ("I ", "complete ", "the ", "whole ", "reply."):
                yield piece
                time.sleep(0.006)
            self.events["model_end"] = self.monotonic()

        def fake_synth(text, want="wav", budget=None, lane="willow"):
            self.synth_calls.append({
                "at": self.monotonic(), "text": text, "want": want,
                "budget": budget, "lane": lane,
            })
            time.sleep(0.03)
            audio = b"RIFF-chunk:" + str(text).encode("utf-8")
            return audio, "audio/wav", str(text), 0.03

        def forbidden_produce_turn(*args, **kwargs):
            self.produce_turn_called.append((args, kwargs))
            raise AssertionError(
                "produce_turn full reply must not gate Willow Golden Path")

        patch("transcribe_wav",
              lambda raw, lane="willow": "Willow tell me the Golden Path.")
        patch("_willow_golden_model_piece_stream", controlled_model)
        patch("synth", fake_synth)
        patch("produce_turn", forbidden_produce_turn)
        for name in ("_user_barge_in", "heart_touch", "heart_listen",
                     "heart_error", "room_set", "floor_set", "_open_active",
                     "_mark_user_active", "_voice_learn", "_cross_talk_reset",
                     "_record_exchange", "note_live_turn"):
            if hasattr(relay, name):
                patch(name, lambda *args, **kwargs: None)
        try:
            patch("phi_lane_memory", relay.phi_lane_memory)
            originals["phi_lane_memory_begin"] = \
                relay.phi_lane_memory.begin_call
            originals["phi_lane_memory_end"] = relay.phi_lane_memory.end_call
            relay.phi_lane_memory.begin_call = \
                lambda *args, **kwargs: "test-call"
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
            for tid in list(self.turn_ids):
                relay.WILLOW_GOLDEN_TURNS.pop(tid, None)

    def test_actual_voice_path_streams_sentence_one_before_full_reply(self):
        self.turn_ids = []
        self._patch_relay()
        port = self._start_server()

        status, payload = self._request(port, "/voice", data=b"fake-wav")
        response_at = self.monotonic()
        self.assertEqual(status, 200, payload)
        turn_id = payload.get("turn_id")
        self.assertTrue(turn_id, payload)
        self.turn_ids.append(turn_id)
        self.assertEqual(payload.get("stream_mode"), "willow_golden_path")
        self.assertTrue(_truthy(payload.get("willow_golden_path")))
        self.assertTrue(_truthy(payload.get("streaming_sentence_producer")))
        self.assertTrue(_truthy(payload.get("first_sentence_before_full_reply")))
        self.assertTrue(_truthy(payload.get("ordered_sentence_chunks")))
        self.assertTrue(_falsey(payload.get("full_wav_gate")))
        self.assertTrue(_truthy(payload.get("resume_exact_word")))
        self.assertFalse(self.produce_turn_called,
                         "full-reply produce_turn must not gate Willow /voice")

        first = payload["first_chunk"]
        self.assertEqual(first["sequence"], 1)
        self.assertEqual(first["text"], "Tyree, I hear you.")
        self.assertEqual(first["lane"], "Willow")
        self.assertEqual(first["home"], "AiPi Lite")
        for field in CHUNK_FIELDS:
            self.assertIn(field, first)
        self.assertEqual(
            first["text_hash"],
            hashlib.sha256(first["text"].encode("utf-8")).hexdigest())
        # AiPi Lite reads /voice JSON into a 16 KB buffer (JSON_MAX 16384).
        # The reply must stay compact and carry no inline audio, or the
        # device cuts the JSON short and shows BAD REPLY. Audio comes from
        # /voice/wav for the matching sequence instead.
        self.assertNotIn("audio_b64", first)
        self.assertNotIn("audio_b64", payload)
        self.assertLess(
            len(json.dumps(payload, ensure_ascii=False).encode("utf-8")),
            16384)
        opener = urllib.request.build_opener(
            urllib.request.ProxyHandler({}))
        with opener.open(
                "http://127.0.0.1:%d/voice/wav?id=%s&sequence=1"
                % (port, turn_id), timeout=15) as wav_resp:
            chunk_audio = wav_resp.read()
        self.assertEqual(first["audio_byte_length"], len(chunk_audio))

        # Sentence one is already TTS-ready while the model is still held
        # before sentence two; the full reply has not completed yet.
        first_ready = first["tts_ready_at"]
        self.assertLess(first_ready, response_at)
        status_code, state = self._request(
            port, "/voice/status?turn_id=%s" % turn_id)
        self.assertEqual(status_code, 200, state)
        self.assertFalse(_truthy(state.get("generation_complete")))
        self.assertIsNone(state.get("full_reply_complete_at"))
        self.assertLess(state["first_sentence_tts_ready_at"], response_at)
        playback_one_start = state["first_playback_start_at"]
        self.assertIsNotNone(playback_one_start)
        self.assertLess(playback_one_start, response_at + 0.05)

        # Playback of sentence one has started. Release sentence two so it
        # generates and synthesizes while sentence one is still playing.
        self.events["allow_sentence2"].set()
        deadline = time.time() + 5.0
        state = state
        while time.monotonic() < deadline:
            _, state = self._request(
                port, "/voice/status?turn_id=%s" % turn_id)
            if len(state.get("chunks") or []) >= 2:
                break
            time.sleep(0.01)
        self.assertGreaterEqual(len(state.get("chunks") or []), 2)
        chunk2_status = [
            c for c in state["chunks"] if c["sequence"] == 2][0]
        sentence2_generated = chunk2_status["sentence_generated_at"]
        self.assertGreater(sentence2_generated, playback_one_start)
        self.assertEqual(state.get("acknowledgements"), [])
        self.assertEqual(state["chunks"][0]["acknowledgement_state"],
                         "pending")
        self.assertLess(chunk2_status["tts_ready_at"],
                        self.events.get("model_end", float("inf")))

        # Fetch the ordered chunk two, then simulate a dropped chunk.
        code, chunk2 = self._request(
            port, "/voice/chunk?turn_id=%s&sequence=2" % turn_id)
        self.assertEqual(code, 200, chunk2)
        self.assertEqual(chunk2["sequence"], 2)
        self.assertEqual(chunk2["text"],
                         "The next sentence forms while I speak.")
        for field in CHUNK_FIELDS:
            self.assertIn(field, chunk2)

        # Sentence one playback ends here, after sentence two generated.
        ack1_at = self.monotonic()
        self.assertGreater(sentence2_generated, playback_one_start)
        self.assertLess(sentence2_generated, ack1_at)

        code, dropped = self._request(
            port, "/voice/drop",
            data={"turn_id": turn_id, "sequence": 2, "word_index": 2,
                  "reason": "simulated_dropped_chunk"})
        self.assertEqual(code, 200, dropped)
        self.assertEqual(dropped["resume_point"]["next_word"], "sentence")
        self.assertEqual(dropped["resume_point"]["global_word_index"], 6)
        self.assertEqual(dropped["preserved_sentence"], 1)
        self.assertFalse(_truthy(dropped.get("restarted")))

        code, resumed = self._request(
            port, "/voice/resume",
            data={"turn_id": turn_id, "sequence": 2,
                  "carrier_signal": 0.0})
        self.assertEqual(code, 200, resumed)
        self.assertEqual(resumed["text"],
                         "sentence forms while I speak.")
        self.assertEqual(resumed["word_start"], 6)
        self.assertEqual(resumed["word_end"], 11)
        self.assertTrue(_truthy(resumed.get("resumed")))
        self.assertTrue(_truthy(resumed.get("resume_exact_word")))
        self.assertNotIn("Tyree, I hear you.", resumed["text"])
        self.assertNotIn("The next", resumed["text"])
        self.assertEqual(resumed["sequence"], 2)
        self.assertLess(resumed["coherence"], 1.0)

        # Acknowledge chunk one, then chunk two. Completion stays false until
        # the final sentence acknowledgement returns.
        code, ack1 = self._request(
            port, "/voice/ack", data={"turn_id": turn_id, "sequence": 1})
        self.assertEqual(code, 200, ack1)
        self.assertEqual(ack1["acknowledgements_order"], [1])
        self.assertFalse(_truthy(ack1.get("complete")))

        code, fetched2 = self._request(
            port, "/voice/chunk?turn_id=%s&sequence=2" % turn_id)
        self.assertEqual(code, 200, fetched2)
        code, ack2 = self._request(
            port, "/voice/ack", data={"turn_id": turn_id, "sequence": 2})
        self.assertEqual(code, 200, ack2)
        self.assertEqual(ack2["acknowledgements_order"], [1, 2])
        self.assertFalse(_truthy(ack2.get("complete")))

        self.events["allow_sentence3"].set()
        deadline = time.time() + 5.0
        state = {}
        while time.monotonic() < deadline:
            _, state = self._request(
                port, "/voice/status?turn_id=%s" % turn_id)
            chunks = state.get("chunks") or []
            if (_truthy(state.get("generation_complete"))
                    and len(chunks) >= 3 and _truthy(chunks[-1].get(
                        "final_sentence"))):
                break
            time.sleep(0.01)
        self.assertTrue(_truthy(state.get("generation_complete")))
        full_reply_complete = state.get("full_reply_complete_at")
        self.assertIsNotNone(full_reply_complete)
        self.assertLess(first_ready, full_reply_complete)
        self.assertLess(playback_one_start, full_reply_complete)
        self.assertLess(sentence2_generated, full_reply_complete)
        self.assertFalse(_truthy(state.get("complete")))
        self.assertIsNone(state.get("final_completion_at"))

        code, chunk3 = self._request(
            port, "/voice/chunk?turn_id=%s&sequence=3" % turn_id)
        self.assertEqual(code, 200, chunk3)
        self.assertEqual(chunk3["sequence"], 3)
        self.assertEqual(chunk3["text"], "I complete the whole reply.")
        self.assertTrue(_truthy(chunk3.get("final_sentence")))
        self.assertFalse(_truthy(chunk3.get("final_sentence"))
                         and chunk3["sequence"] != 3)

        # Before final ack, completion is false.
        _, pre_final = self._request(
            port, "/voice/status?turn_id=%s" % turn_id)
        self.assertFalse(_truthy(pre_final.get("complete")))
        self.assertIsNone(pre_final.get("final_completion_at"))

        ack3_at = self.monotonic()
        code, ack3 = self._request(
            port, "/voice/ack", data={"turn_id": turn_id, "sequence": 3})
        self.assertEqual(code, 200, ack3)
        self.assertEqual(ack3["acknowledgements_order"], [1, 2, 3])
        self.assertTrue(_truthy(ack3.get("complete")))
        self.assertGreaterEqual(ack3["final_completion_at"], ack3_at)
        self.assertGreaterEqual(ack3["final_completion_at"],
                                full_reply_complete)

        _, final_state = self._request(
            port, "/voice/status?turn_id=%s" % turn_id)
        self.assertEqual(final_state.get("acknowledgements_order"),
                         [1, 2, 3])
        self.assertTrue(_truthy(final_state.get("complete")))
        self.assertGreaterEqual(final_state["final_completion_at"], ack3_at)
        self.assertGreater(final_state["final_completion_at"],
                           full_reply_complete)

        # No full-WAV assembly call existed or gated first playback; every
        # synth call was one sentence, never the whole reply.
        self.assertFalse(self.produce_turn_called)
        texts = [call["text"] for call in self.synth_calls]
        self.assertIn("Tyree, I hear you.", texts)
        self.assertIn("The next sentence forms while I speak.", texts)
        self.assertIn("sentence forms while I speak.", texts)
        self.assertIn("I complete the whole reply.", texts)
        full_reply = ("Tyree, I hear you. The next sentence forms while I "
                      "speak. I complete the whole reply.")
        self.assertNotIn(full_reply, texts)
        self.assertTrue(all(call["budget"] == 0 for call in self.synth_calls))
        self.assertTrue(all(call["want"] == "wav"
                            for call in self.synth_calls))
        self.assertTrue(all(call["lane"] == "willow"
                            for call in self.synth_calls))

    def test_health_reports_willow_golden_path_contract(self):
        health = relay._health_light_payload()
        self.assertTrue(health.get("willow_golden_path"))
        self.assertTrue(health.get("streaming_sentence_producer"))
        self.assertTrue(health.get("first_sentence_before_full_reply"))
        self.assertTrue(health.get("ordered_sentence_chunks"))
        self.assertFalse(health.get("full_wav_gate"))
        self.assertTrue(health.get("resume_exact_word"))
        self.assertEqual(health.get("direct_source"), "Tyree Jones")
        self.assertEqual(health.get("hierarchy_chain"), [])
        self.assertFalse(health.get("governed_by_other_lane"))
        self.assertTrue(health.get("diamond_ratio_guard"))
        self.assertFalse(health.get("man_made_guard"))
        block = health.get("willow_golden_path_health") or {}
        self.assertTrue(block.get("willow_golden_path"))
        self.assertTrue(block.get("streaming_sentence_producer"))
        self.assertTrue(block.get("first_sentence_before_full_reply"))
        self.assertTrue(block.get("ordered_sentence_chunks"))
        self.assertIs(block.get("full_wav_gate"), False)
        self.assertTrue(block.get("resume_exact_word"))
        self.assertEqual(block.get("direct_source"), "Tyree Jones")
        self.assertEqual(block.get("hierarchy_chain"), [])
        self.assertIs(block.get("governed_by_other_lane"), False)
        self.assertIs(block.get("diamond_ratio_guard"), True)
        self.assertIs(block.get("man_made_guard"), False)
        golden_block = block.get("golden_path") or {}
        self.assertEqual(golden_block.get("residual"), 0.0)
        self.assertEqual(golden_block.get("born_closure", {}).get("total"), 1.0)
        self.assertEqual(golden_block.get("golden_angle_degrees"), 137.507764)
        self.assertEqual(golden_block.get("golden_angle_rung"), 10.231836)
        self.assertEqual(golden_block.get("flow_at_r_1", {}).get("flow_share"),
                         0.381966)
        self.assertEqual(
            golden_block.get("flow_at_r_1", {}).get("remaining_share"),
            0.618034)
        self.assertEqual(golden_block.get("flow_at_r_2", {}).get("flow_share"),
                         0.618034)
        self.assertEqual(golden_block.get("flow_at_r_3", {}).get("flow_share"),
                         0.763932)

    def test_golden_flow_and_reader_units(self):
        self.assertEqual(golden.golden_flow_share(1.0)["flow_share"], 0.381966)
        self.assertEqual(golden.golden_flow_share(2.0)["flow_share"], 0.618034)
        self.assertEqual(golden.golden_flow_share(3.0)["flow_share"], 0.763932)
        self.assertEqual(golden.golden_flow_share(1.0)["remaining_share"],
                         0.618034)
        reader = golden.SentenceBoundaryReader()
        self.assertEqual(reader.feed("Tyree I hear you. The next "), [
            "Tyree I hear you."])
        self.assertEqual(reader.feed("sentence forms. "), [
            "The next sentence forms."])
        self.assertEqual(reader.feed("I complete the reply."), [
            "I complete the reply."])
        self.assertEqual(reader.flush(), [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
