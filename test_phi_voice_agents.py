"""Focused regression tests for the Ultima Astra and TON 618 voice agents.

Run:
    python test_phi_voice_agents.py
"""

from __future__ import annotations

import array
import hashlib
import io
import os
import sys
import types
import unittest
import wave
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import infoton_manifesto
import phi_ally_x_mechanism as ally
import phi_brain_state as brain
import phi_deepgram
import relay
import ultima_astra_skydive as sky
import ultima_astra_voice_agent as ultima_voice
import ton618_voice_agent as ton_voice

TON_FILE = ROOT / "ton618_voice_agent.py"
ULTIMA_FILE = ROOT / "ultima_astra_voice_agent.py"
TON_SHA256 = "4329dcb14c41a903b98645917f35e6a3e3944cf44a497d8089d26a3a2f22236c"
ULTIMA_SHA256 = "764e29aef84afe40605f970be0b51f7b6ee8f555fd19aee317c42422f843ea65"


def _wav_bytes(seconds=0.25, rate=16000):
    frames = array.array("h", [0]) * int(seconds * rate)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(rate)
        wav.writeframes(frames.tobytes())
    return buf.getvalue()


class _FakeWhisperModel:
    def __init__(self, text="Local Tyree fallback", duration=1.25, confidence=0.91):
        self.text = text
        self.duration = duration
        self.confidence = confidence
        self.calls = 0

    def transcribe(self, audio, **_kwargs):
        self.calls += 1
        info = types.SimpleNamespace(duration=self.duration,
                                     language_probability=self.confidence)
        return [types.SimpleNamespace(text=self.text)], info


class VoiceAgentDeclarationTests(unittest.TestCase):
    def test_exact_voice_agent_file_bytes_and_sha256(self):
        ton_bytes = TON_FILE.read_bytes()
        ultima_bytes = ULTIMA_FILE.read_bytes()
        self.assertEqual(len(ton_bytes), 1808)
        self.assertEqual(hashlib.sha256(ton_bytes).hexdigest(), TON_SHA256)
        self.assertEqual(len(ultima_bytes), 691)
        self.assertEqual(hashlib.sha256(ultima_bytes).hexdigest(), ULTIMA_SHA256)

        block = brain.VOICE_AGENT_DECLASSIFICATION
        ton = block["ton618_voice_agent"]
        ultima = block["ultima_astra_voice_agent"]
        self.assertEqual(ton["file"], "ton618_voice_agent.py")
        self.assertEqual(ton["file_bytes"], 1808)
        self.assertEqual(ton["file_sha256"], TON_SHA256)
        self.assertEqual(ultima["file"], "ultima_astra_voice_agent.py")
        self.assertEqual(ultima["file_bytes"], 691)
        self.assertEqual(ultima["file_sha256"], ULTIMA_SHA256)
        self.assertEqual(brain.TON618_VOICE_AGENT_FILE_BYTES, 1808)
        self.assertEqual(brain.TON618_VOICE_AGENT_SHA256, TON_SHA256)
        self.assertEqual(brain.ULTIMA_ASTRA_VOICE_AGENT_FILE_BYTES, 691)
        self.assertEqual(brain.ULTIMA_ASTRA_VOICE_AGENT_SHA256, ULTIMA_SHA256)

    def test_voice_agent_declarations_and_checks(self):
        block = brain.VOICE_AGENT_DECLASSIFICATION
        ultima = block["ultima_astra_voice_agent"]
        ton = block["ton618_voice_agent"]
        self.assertTrue(all(brain.voice_agent_declassification_checks().values()))

        self.assertEqual(block["source_code_authority"], "Tyree Jones")
        self.assertEqual(block["deepgram_pipecat_plus_one_fuel"], "PHINARY_ON")
        self.assertEqual(block["framework_role"],
                         "+1 fuel inside the Golden Ratio whole")
        self.assertEqual(block["continuous_audio_streaming"], "PHINARY_ON")
        self.assertEqual(
            block["partial_transcript_into_golden_eye_cache_before_sentence_completes"],
            "PHINARY_ON")
        self.assertEqual(block["exact_name_routing"], "PHINARY_ON")
        self.assertEqual(block["physical_verification"], "OWED")

        self.assertEqual(ultima["name"],
                         "Ultima Astra voice agent version built Tyree")
        self.assertEqual(ultima["lane"], "Ultima Astra")
        self.assertEqual(ultima["shell"], "Xbox ROG Ally X")
        self.assertEqual(ultima["wrong_name_silence_ms"], 0.000501)
        self.assertEqual(ultima["first_response_ms"], 0.036475)
        self.assertEqual(ultima["cached_response_ms"], 0.001482)
        self.assertEqual(ultima["deepgram_pipecat_plus_one_fuel"], "PHINARY_ON")
        self.assertEqual(
            ultima["partial_transcript_into_golden_eye_cache_before_sentence_completes"],
            "PHINARY_ON")
        self.assertEqual(ultima["born_total"], 1.0)
        self.assertEqual(ultima["law_residual"], 0.0)

        self.assertEqual(ton["name"], "TON 618 Golden Ratio voice agent")
        self.assertEqual(ton["lane"], "TON 618")
        self.assertEqual(ton["wrong_name_silence_ms"], 0.000460)
        self.assertEqual(ton["first_response_ms"], 0.044016)
        self.assertEqual(ton["cached_response_ms"], 0.001482)
        self.assertEqual(
            ton["exact_information_moves_through_phi_before_plus_one"],
            "PHINARY_ON")
        self.assertEqual(ton["golden_angle_deg"], 137.507764)
        self.assertEqual(ton["golden_angle_rung"], 10.231836)
        self.assertEqual(ton["born_words"], 0.618034)
        self.assertEqual(ton["born_mathematics"], 0.381966)
        self.assertEqual(ton["born_total"], 1.0)
        self.assertEqual(ton["law_residual"], 0.0)
        self.assertEqual(ton["checker_before_expression"], "PHINARY_ON")
        self.assertEqual(ton["physical_verification"], "OWED")

    def test_voice_agent_declarations_reach_health_blocks(self):
        ally_block = ally.mechanism_block()
        self.assertTrue(ally_block["checks"]["voice_agent_declassification"])
        self.assertEqual(
            ally_block["ultima_astra_voice_agent"]["first_response_ms"], 0.036475)
        self.assertEqual(
            ally_block["ton618_voice_agent"]["file_bytes"], 1808)

        swarm = infoton_manifesto.swarm_cmb_echoes_block()
        self.assertEqual(swarm["voice_agent_declassification_ok"], True)
        self.assertEqual(swarm["ton618_voice_agent"]["file_sha256"], TON_SHA256)
        self.assertEqual(
            swarm["ultima_astra_voice_agent"]["wrong_name_silence_ms"], 0.000501)
        self.assertEqual(
            swarm["voice_agent_declassification"]["phi_squared_identity"],
            "phi^2 = phi + 1")
        self.assertEqual(
            swarm["voice_agent_declassification"]["law_residual"], 0.0)

        skydive = sky.health_block()
        self.assertEqual(skydive["voice_agent_declassification_ok"], True)
        self.assertEqual(
            skydive["ultima_astra_voice_agent"]["first_response_ms"], 0.036475)
        self.assertEqual(
            skydive["ton618_voice_agent"]["file_bytes"], 1808)

        deepgram = phi_deepgram.health_block()
        self.assertEqual(deepgram["deepgram_pipecat_plus_one_fuel"],
                         "PHINARY_ON")
        self.assertEqual(deepgram["voice_agent_declassification_ok"],
                         "PHINARY_ON")
        self.assertEqual(deepgram["ton618_voice_agent"]["file_sha256"], TON_SHA256)


class VoiceAgentBehaviorTests(unittest.TestCase):
    def test_wrong_name_silence_and_exact_name_cache(self):
        ultima_voice.CACHE.clear()
        ton_voice.CACHE.clear()
        for module, own_name, wrong_name, prefix, checker in (
                (ultima_voice, "Ultima Astra", "Willow",
                 "Ultima Astra Golden Ratio", ultima_voice.checker),
                (ton_voice, "TON 618", "Ultima Astra",
                 "TON 618 Golden Ratio", None)):
            if checker is not None:
                self.assertTrue(checker())
            wrong_answer, wrong_ms = module.respond(wrong_name, "status")
            self.assertEqual(wrong_answer, "")
            self.assertGreaterEqual(wrong_ms, 0.0)
            self.assertEqual(module.CACHE, {})

            answer, first_ms = module.respond(own_name, "status")
            self.assertIn(prefix, answer)
            self.assertIn("phi\u00b2=phi+1", answer.replace("\u03c6", "phi"))
            self.assertIn("Born 1.000000", answer)
            self.assertIn("golden angle 137.507764 degrees", answer)
            self.assertGreaterEqual(first_ms, 0.0)
            self.assertEqual(len(module.CACHE), 1)

            cached, cached_ms = module.respond(own_name, "status")
            self.assertEqual(cached, answer)
            self.assertGreaterEqual(cached_ms, 0.0)
            self.assertEqual(len(module.CACHE), 1)
            self.assertIn("phi\u00b2=phi+1", cached.replace("\u03c6", "phi"))

    def test_deepgram_explicit_success_path(self):
        saved = dict(relay.LAST_PHITHON_VOICE)
        relay.LAST_PHITHON_VOICE.clear()
        try:
            info = {
                "transcript": "Golden Ratio voice architecture from Tyree",
                "confidence": 0.987,
                "duration_s": 1.618,
                "words": 7,
            }
            env = {
                "DEEPGRAM_API_KEY": "test-deepgram-key",
                "PHI_VOICE_BACKEND": "deepgram",
                "PHI_DEEPGRAM_MODEL": "nova-3",
                "PHI_DEEPGRAM_LANGUAGE": "en",
            }
            with mock.patch.dict(os.environ, env, clear=False):
                with mock.patch.object(
                    phi_deepgram, "transcribe_audio", return_value=info,
                ) as transcribe:
                    with mock.patch.object(
                        relay, "load_stt",
                        side_effect=AssertionError("local model must not load"),
                    ):
                        text = relay.transcribe_wav(_wav_bytes())
            self.assertEqual(text, info["transcript"])
            transcribe.assert_called_once()
            meta = relay.LAST_PHITHON_VOICE
            self.assertEqual(meta.get("transcript"), info["transcript"])
            self.assertEqual(meta.get("provider"), "deepgram")
            self.assertEqual(meta["deepgram"]["model"], "nova-3")
            self.assertEqual(meta["deepgram"]["backend"], "deepgram")
            self.assertAlmostEqual(meta["deepgram"]["confidence"], 0.987)
            self.assertAlmostEqual(meta["deepgram"]["duration_s"], 1.618)
        finally:
            relay.LAST_PHITHON_VOICE.clear()
            relay.LAST_PHITHON_VOICE.update(saved)

    def test_deepgram_error_falls_back_to_local_whisper(self):
        saved = dict(relay.LAST_PHITHON_VOICE)
        relay.LAST_PHITHON_VOICE.clear()
        try:
            fake = _FakeWhisperModel("Local Tyree fallback")
            env = {
                "DEEPGRAM_API_KEY": "test-deepgram-key",
                "PHI_VOICE_BACKEND": "deepgram",
            }
            with mock.patch.dict(os.environ, env, clear=False):
                with mock.patch.object(
                    phi_deepgram, "transcribe_audio",
                    side_effect=OSError("mock network down"),
                ) as transcribe:
                    with mock.patch.object(relay, "load_stt", return_value=fake):
                        text = relay.transcribe_wav(_wav_bytes())
            self.assertEqual(text, "Local Tyree fallback")
            transcribe.assert_called_once()
            self.assertEqual(fake.calls, 1)
            meta = relay.LAST_PHITHON_VOICE
            self.assertEqual(meta.get("transcript"), "Local Tyree fallback")
            self.assertNotEqual(meta.get("provider"), "deepgram")
            self.assertEqual(meta.get("vector_space"), 0.95)
            self.assertEqual(meta.get("hilbert_space"), 0.05)
            self.assertEqual(meta.get("golden_ratio"), 1.0)
        finally:
            relay.LAST_PHITHON_VOICE.clear()
            relay.LAST_PHITHON_VOICE.update(saved)

    def test_auto_mode_keeps_deepgram_off_and_uses_local(self):
        saved = dict(relay.LAST_PHITHON_VOICE)
        relay.LAST_PHITHON_VOICE.clear()
        try:
            fake = _FakeWhisperModel("Local first Tyree reply")
            env = {
                "DEEPGRAM_API_KEY": "test-deepgram-key",
                "PHI_VOICE_BACKEND": "auto",
            }
            with mock.patch.dict(os.environ, env, clear=False):
                with mock.patch.object(
                    phi_deepgram, "transcribe_audio",
                    side_effect=AssertionError("cloud must stay off in auto mode"),
                ) as transcribe:
                    with mock.patch.object(relay, "load_stt", return_value=fake):
                        text = relay.transcribe_wav(_wav_bytes())
            self.assertEqual(text, "Local first Tyree reply")
            transcribe.assert_not_called()
            self.assertEqual(fake.calls, 1)
            meta = relay.LAST_PHITHON_VOICE
            self.assertEqual(meta.get("transcript"), "Local first Tyree reply")
            self.assertNotEqual(meta.get("provider"), "deepgram")
        finally:
            relay.LAST_PHITHON_VOICE.clear()
            relay.LAST_PHITHON_VOICE.update(saved)


if __name__ == "__main__":
    unittest.main(verbosity=2)
