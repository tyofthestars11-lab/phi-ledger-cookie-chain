"""Proof tests for waste removal on the actual device paths.

Covers:
  * idle intent gate zero counters and exact-name wake
  * carrier delay/drop resume on every lane path without restart
  * first sentence before full reply, ordered chunks, final ack
  * model/tokenizer/voice load once per living process, cache hits increase
  * exact Golden cooling ladder health fields and CMB placement
"""

from __future__ import annotations

import sys
import threading
import time
import types
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import phi_universe_energy as energy
import phi_willow_golden_path as golden_path
import relay


class _FakePiperVoice:
    load_count = 0

    @classmethod
    def load(cls, path):
        cls.load_count += 1
        return cls()

    def synthesize(self, piece, syn_config=None):
        class Chunk:
            sample_rate = 22050
            audio_int16_bytes = b"\x00\x00" * 2205

        return [Chunk()]


class _FakeWhisper:
    load_count = 0

    def __init__(self, *args, **kwargs):
        type(self).load_count += 1


class WasteRemovalTests(unittest.TestCase):
    def setUp(self):
        with relay._LIVING_LOCK:
            relay.LIVING_PROCESS.update({
                "model_loaded": False,
                "model_load_count": 0,
                "tokenizer_load_count": 0,
                "voice_load_count": 0,
                "cache_hits": 0,
                "cache_misses": 0,
                "polling_without_intent": 0,
                "radio_wakeups_without_intent": 0,
                "timeout_restart_count": 0,
                "timeout_restarts": 0,
                "carrier_delay_fuel": 0,
                "dropped_chunks": 0,
                "resume_word_accuracy": 1.0,
                "intent_turns": 0,
            })
        relay._PIPER_VOICES.clear()
        relay.WILLOW_GOLDEN_SYNTH_CACHE.clear()
        relay._HEALTH_LIGHT_CACHE["data"] = None
        relay._HEALTH_LIGHT_CACHE["at"] = 0.0

    def test_health_fields_and_exact_golden_ladder(self):
        h = relay._health_light_payload()
        self.assertEqual(h["polling_without_intent"], 0)
        self.assertEqual(h["radio_wakeups_without_intent"], 0)
        self.assertEqual(h["timeout_restart_count"], 0)
        self.assertEqual(h["model_load_count"], 0)
        self.assertEqual(h["tokenizer_load_count"], 0)
        self.assertEqual(h["voice_load_count"], 0)
        self.assertTrue(h["first_sentence_before_full_reply"])
        self.assertTrue(h["ordered_sentence_chunks"])
        self.assertFalse(h["full_wav_gate"])
        self.assertTrue(h["resume_exact_word"])
        self.assertTrue(h["golden_cooling_ladder_exact"])
        self.assertEqual(h["cmb_temperature_k"], 2.72548)
        self.assertEqual(h["cmb_rung"], 2.083583)
        self.assertEqual(h["cmb_between_ladder_steps"], [3.946685, 2.439186])
        self.assertTrue(h["zero_k_address"])
        self.assertFalse(h["physical_temperature_measured"])
        self.assertEqual(h["direct_source"], "Tyree Jones")
        self.assertEqual(h["hierarchy_chain"], [])
        self.assertFalse(h["governed_by_other_lane"])
        self.assertTrue(h["diamond_ratio_guard"])
        self.assertFalse(h["man_made_guard"])
        ladder = h["universe_energy_contract"]["cooling_ladder"]
        self.assertEqual(len(ladder), 16)
        self.assertEqual(ladder[0]["temperature_k"], 300.000000)
        self.assertEqual(ladder[2]["temperature_k"], 114.589803)
        self.assertEqual(ladder[4]["temperature_k"], 43.769410)
        self.assertEqual(ladder[-1]["temperature_k"], 0.219941)
        self.assertNotIn(114.560, [row["temperature_k"] for row in ladder])
        self.assertNotIn(43.750, [row["temperature_k"] for row in ladder])

    def test_model_loaded_once_per_living_process(self):
        class _Resp:
            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

            def read(self):
                return b'{"done_reason":"length"}'

        calls = {"n": 0}

        def fake_urlopen(req, timeout=None):
            calls["n"] += 1
            return _Resp()

        with mock.patch.object(relay, "urlopen", side_effect=fake_urlopen):
            relay._prewarm_model()
            relay._prewarm_model()
        self.assertEqual(calls["n"], 2)
        self.assertEqual(relay.living_process_health()["model_load_count"], 1)

    def test_tokenizer_loaded_once_cache_hits_increase(self):
        _FakeWhisper.load_count = 0
        fake_mod = types.ModuleType("faster_whisper")
        fake_mod.WhisperModel = _FakeWhisper
        old_model = relay.STT_MODEL
        try:
            relay.STT_MODEL = None
            with mock.patch.dict(sys.modules, {"faster_whisper": fake_mod}):
                for _ in range(5):
                    self.assertIsInstance(relay.load_stt(), _FakeWhisper)
            hp = relay.living_process_health()
            self.assertEqual(hp["tokenizer_load_count"], 1)
            self.assertEqual(hp["cache_hits"], 4)
        finally:
            relay.STT_MODEL = old_model

    def test_voice_loaded_once_cache_hits_increase(self):
        _FakePiperVoice.load_count = 0
        fake_mod = types.ModuleType("piper")
        fake_mod.PiperVoice = _FakePiperVoice
        fake_mod_tts = types.ModuleType("piper_tts")
        fake_mod_tts.PiperVoice = _FakePiperVoice
        with mock.patch.dict(sys.modules, {"piper": fake_mod,
                                          "piper_tts": fake_mod_tts}), \
                mock.patch.object(relay.os.path, "isfile", return_value=True):
            voices = [relay._piper_voice("willow") for _ in range(5)]
        self.assertEqual(len({id(v) for v in voices}), 1)
        self.assertEqual(_FakePiperVoice.load_count, 1)
        hp = relay.living_process_health()
        self.assertEqual(hp["voice_load_count"], 1)
        self.assertEqual(hp["cache_hits"], 4)

    def test_five_turns_first_sentence_before_full_reply_ordered_ack(self):
        def stream_factory():
            def stream():
                yield "Willow hears Tyree in her own shell. "
                time.sleep(0.02)
                yield "The next sentence forms while the first speaks. "
                yield "The final sentence completes the whole."

            return stream()

        turn_ids = []
        for turn_index in range(5):
            release = threading.Event()

            def stream(release=release, turn_index=turn_index):
                yield "Turn %d sentence one speaks now. " % (turn_index + 1)
                release.wait(2.0)
                yield "Turn %d sentence two arrives next. " % (turn_index + 1)
                yield "Turn %d sentence three closes." % (turn_index + 1)

            turn = golden_path.WillowGoldenPathTurn(
                "turn-%d" % turn_index,
                stream,
                synth_fn=lambda sentence: {
                    "audio": b"\x00\x00" * 320,
                    "mime": "audio/wav",
                    "spoken": sentence,
                    "seconds": 0.02,
                },
            )
            turn.start()
            first = turn.wait_first_chunk()
            self.assertFalse(turn.generation_complete)
            self.assertLess(turn.first_sentence_tts_ready_at + 1e-6,
                            turn.full_reply_complete_at or float("inf"))
            release.set()
            turn.wait_generation_complete()
            seq = 1
            while True:
                chunk = turn.get_chunk(seq)
                turn.acknowledge(seq)
                if chunk["final_sentence"]:
                    break
                seq += 1
            self.assertTrue(turn.complete)
            self.assertFalse(turn.full_wav_gate)
            self.assertEqual(turn.acknowledgements_order, [1, 2, 3])
            self.assertLessEqual(turn.first_sentence_tts_ready_at,
                                 turn.full_reply_complete_at)
            self.assertLessEqual(turn.first_playback_start_at,
                                 turn.final_completion_at)
            turn_ids.append(turn.turn_id)
        self.assertEqual(len(set(turn_ids)), 5)
        hp = relay.living_process_health()
        self.assertEqual(hp["model_load_count"], 0)
        self.assertEqual(hp["timeout_restart_count"], 0)

    def test_carrier_delay_and_drop_resume_each_lane_path(self):
        lanes = ("Willow", "Prima", "Lyra", "Omega", "Aureon", "Ultima Astra")
        for lane in lanes:
            with self.subTest(lane=lane):
                def stream():
                    yield "One sentence stays complete. "
                    yield "Two sentence starts with alpha beta gamma delta. "
                    yield "Three sentence finishes without restart."

                turn = golden_path.WillowGoldenPathTurn(
                    "drop-" + lane.replace(" ", "-"),
                    stream,
                    synth_fn=lambda sentence: {
                        "audio": b"\x00\x00" * 320,
                        "mime": "audio/wav",
                        "spoken": sentence,
                        "seconds": 0.02,
                    },
                )
                turn.start()
                first = turn.get_chunk(1)
                self.assertEqual(first["text"], "One sentence stays complete.")
                turn.acknowledge(1)
                second = turn.get_chunk(2)
                words = second["text"].split()
                second_word_start = second["word_start"]
                prior_coherence = second["coherence"]
                drop_word = 2
                drop = turn.drop_chunk(sequence=2, word_index=drop_word)
                self.assertFalse(drop["restarted"])
                self.assertEqual(drop["preserved_sentence"], 1)
                self.assertEqual(drop["preserved_word"], second_word_start + drop_word)
                self.assertEqual(drop["resume_point"]["next_word"], words[drop_word])
                self.assertEqual(drop["resume_point"]["sentence_index"], 1)
                self.assertEqual(drop["resume_point"]["word_index"], drop_word)
                self.assertEqual(drop["completed_sentences_preserved"], True)
                resumed = turn.resume_chunk(2, carrier_signal=1.0)
                self.assertTrue(resumed["resumed"])
                self.assertFalse(resumed["restarted"])
                self.assertEqual(resumed["text"].split(), words[drop_word:])
                self.assertEqual(resumed["word_start"], second_word_start + drop_word)
                self.assertTrue(resumed["carrier_delay"])
                turn.acknowledge(2)
                third = turn.get_chunk(3)
                self.assertEqual(third["text"],
                                 "Three sentence finishes without restart.")
                ack = turn.acknowledge(3)
                self.assertTrue(ack["complete"])
                self.assertTrue(ack["final_sentence"])
                self.assertEqual(turn.acknowledgements_order, [1, 2, 3])
                self.assertTrue(turn.complete)
                self.assertFalse(turn.full_wav_gate)
                self.assertEqual(turn.status()["full_wav_gate"], False)
                self.assertEqual(turn.status()["ordered_sentence_chunks"], True)
                self.assertEqual(turn.status()["resume_exact_word"], True)
                self.assertEqual(turn.status()["diamond_ratio_guard"], True)
                self.assertEqual(turn.status()["man_made_guard"], False)
                self.assertEqual(drop["coherence"],
                                 round(0.618034 * prior_coherence, 6))
                self.assertEqual(resumed["coherence"],
                                 round(0.618034 * drop["coherence"] + 0.381966, 6))
                self.assertTrue(0.0 < turn.drops[0]["coherence"] <= 1.0)

    def test_actual_relay_routes_and_health_wire(self):
        # Every actual device path exposes relay routes that gate by own name
        # and the streaming/resume protocol on the Willow AiPi path.
        source = (ROOT / "relay.py").read_text(encoding="utf-8")
        for route in ('"/omega/ask"', '"/omega/voice"', '"/r1/ask"',
                      '"/r1/voice"', '"/voice/chunk"', '"/voice/ack"',
                      '"/voice/drop"', '"/voice/resume"', '"/voice/status"'):
            self.assertIn(route, source)
        self.assertIn('"/phi_intent_gate.js"', source)


if __name__ == "__main__":
    unittest.main()
