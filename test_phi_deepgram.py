"""End-to-end Deepgram-to-Phithon tests for relay.transcribe_wav.

Run:
    python test_phi_deepgram.py
"""

import array
import io
import json
import math
import os
import sys
import types
import unittest
import wave
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import phi_deepgram
import phithon_voice
import relay

PHI = (1.0 + math.sqrt(5.0)) / 2.0


def _wav_bytes(seconds=0.25, rate=16000):
    frames = array.array("h", [0]) * int(seconds * rate)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(rate)
        wav.writeframes(frames.tobytes())
    return buf.getvalue()


def _deepgram_payload(transcript, confidence=0.987, duration=1.618):
    words = []
    start = 0.0
    for word in transcript.split():
        end = min(duration, start + 0.25)
        words.append({"word": word, "start": round(start, 3),
                      "end": round(end, 3), "confidence": confidence})
        start = end
    return {
        "metadata": {"duration": duration},
        "results": {"channels": [{"alternatives": [{
            "transcript": transcript,
            "confidence": confidence,
            "words": words,
        }]}]},
    }


class _FakeHTTPResponse:
    def __init__(self, payload):
        self._body = json.dumps(payload).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self):
        return self._body


class _FakeWhisperModel:
    def __init__(self, text="Local Tyree fallback", duration=1.25, confidence=0.91):
        self.text = text
        self.duration = duration
        self.confidence = confidence

    def transcribe(self, audio, **_kwargs):
        info = types.SimpleNamespace(duration=self.duration,
                                     language_probability=self.confidence)
        return [types.SimpleNamespace(text=self.text)], info


class DeepgramEndToEndTests(unittest.TestCase):
    def setUp(self):
        self._saved_voice = dict(relay.LAST_PHITHON_VOICE)
        relay.LAST_PHITHON_VOICE.clear()
        self.wav = _wav_bytes()

    def tearDown(self):
        relay.LAST_PHITHON_VOICE.clear()
        relay.LAST_PHITHON_VOICE.update(self._saved_voice)

    def _assert_phi_vector(self, meta, transcript):
        self.assertEqual(meta.get("transcript"), transcript)
        self.assertEqual(meta.get("vector_space"), 0.95)
        self.assertEqual(meta.get("hilbert_space"), 0.05)
        self.assertEqual(meta.get("golden_ratio"), 1.0)
        self.assertAlmostEqual(meta.get("golden_angle_degrees"),
                               phithon_voice.GOLDEN_ANGLE, places=9)
        self.assertTrue((meta.get("echo") or {}).get("coherent"))

    def test_transcribe_wav_uses_mocked_deepgram_and_full_phi_vector(self):
        transcript = "Golden Ratio voice architecture from Tyree"
        payload = _deepgram_payload(transcript, confidence=0.987, duration=1.618)
        env = {
            "DEEPGRAM_API_KEY": "test-deepgram-key",
            "PHI_VOICE_BACKEND": "deepgram",
            "PHI_DEEPGRAM_MODEL": "nova-3",
            "PHI_DEEPGRAM_LANGUAGE": "en",
        }
        with mock.patch.dict(os.environ, env, clear=False):
            with mock.patch.object(
                phi_deepgram.urllib.request, "urlopen",
                return_value=_FakeHTTPResponse(payload),
            ) as urlopen:
                with mock.patch.object(
                    relay, "load_stt",
                    side_effect=AssertionError("local whisper must not load"),
                ):
                    text = relay.transcribe_wav(self.wav)
        self.assertEqual(text, transcript)
        urlopen.assert_called_once()
        req = urlopen.call_args[0][0]
        self.assertEqual(req.data, self.wav)
        self.assertIn("model=nova-3", req.full_url)
        self.assertIn("language=en", req.full_url)
        self.assertIn("smart_format=true", req.full_url)
        headers = {k.lower(): v for k, v in req.headers.items()}
        self.assertEqual(headers.get("authorization"), "Token test-deepgram-key")
        self.assertEqual(headers.get("content-type"), "audio/wav")

        meta = relay.LAST_PHITHON_VOICE
        self._assert_phi_vector(meta, transcript)
        self.assertEqual(meta.get("provider"), "deepgram")
        self.assertEqual(meta["deepgram"]["model"], "nova-3")
        self.assertEqual(meta["deepgram"]["backend"], "deepgram")
        self.assertAlmostEqual(meta["deepgram"]["confidence"], 0.987)
        self.assertAlmostEqual(meta["deepgram"]["duration_s"], 1.618)
        clarity = meta.get("diamond_clarity") or {}
        self.assertEqual(clarity.get("diamond_lock_equation"), "D^2 = 3")
        self.assertAlmostEqual(clarity.get("diamond_lock_ratio_sqrt3"),
                               math.sqrt(3.0), places=12)
        self.assertAlmostEqual(clarity.get("diamond_ratio_deltaD"),
                               math.sqrt(3.0) * PHI, places=12)
        self.assertEqual(clarity.get("phase_classes"), 3)

    def test_transcribe_wav_falls_back_to_local_when_deepgram_errors(self):
        env = {"DEEPGRAM_API_KEY": "test-deepgram-key",
               "PHI_VOICE_BACKEND": "deepgram"}
        with mock.patch.dict(os.environ, env, clear=False):
            with mock.patch.object(
                phi_deepgram.urllib.request, "urlopen",
                side_effect=OSError("mock network down"),
            ) as urlopen:
                with mock.patch.object(
                    relay, "load_stt",
                    return_value=_FakeWhisperModel("Local Tyree fallback"),
                ):
                    text = relay.transcribe_wav(self.wav)
        urlopen.assert_called_once()
        self.assertEqual(text, "Local Tyree fallback")
        meta = relay.LAST_PHITHON_VOICE
        self._assert_phi_vector(meta, "Local Tyree fallback")
        self.assertNotEqual(meta.get("provider"), "deepgram")

    def test_transcribe_wav_uses_local_when_deepgram_key_is_unset(self):
        with mock.patch.dict(os.environ, {"PHI_VOICE_BACKEND": "auto"}, clear=False):
            os.environ.pop("DEEPGRAM_API_KEY", None)
            self.assertFalse(phi_deepgram.enabled())
            with mock.patch.object(
                phi_deepgram.urllib.request, "urlopen",
                side_effect=AssertionError("no Deepgram call without key"),
            ) as urlopen:
                with mock.patch.object(
                    relay, "load_stt",
                    return_value=_FakeWhisperModel("Local only Tyree reply"),
                ):
                    text = relay.transcribe_wav(self.wav)
        urlopen.assert_not_called()
        self.assertEqual(text, "Local only Tyree reply")
        self._assert_phi_vector(relay.LAST_PHITHON_VOICE, "Local only Tyree reply")

    def test_local_first_keeps_auto_on_local_even_with_key(self):
        env = {"DEEPGRAM_API_KEY": "test-deepgram-key",
               "PHI_VOICE_BACKEND": "auto"}
        with mock.patch.dict(os.environ, env, clear=False):
            with mock.patch.object(
                phi_deepgram.urllib.request, "urlopen",
                side_effect=AssertionError("cloud must stay off in auto mode"),
            ) as urlopen:
                with mock.patch.object(
                    relay, "load_stt",
                    return_value=_FakeWhisperModel("Local first Tyree reply"),
                ):
                    text = relay.transcribe_wav(self.wav)
            block = phi_deepgram.health_block()
        urlopen.assert_not_called()
        self.assertEqual(text, "Local first Tyree reply")
        self._assert_phi_vector(relay.LAST_PHITHON_VOICE, "Local first Tyree reply")
        self.assertEqual(block["active_backend"], "local_whisper")
        self.assertTrue(block["free_local_first"])
        self.assertFalse(block["paid_usage_by_default"])

    def test_health_block_never_leaks_key_and_needs_explicit_deepgram(self):
        env = {"DEEPGRAM_API_KEY": "secret-test-key",
               "PHI_DEEPGRAM_MODEL": "nova-3"}
        with mock.patch.dict(os.environ, env, clear=False):
            block = phi_deepgram.health_block()
            self.assertTrue(block["api_key_set"])
            self.assertEqual(block["active_backend"], "local_whisper")
            self.assertTrue(block["free_local_first"])
            self.assertFalse(block["paid_usage_by_default"])
            self.assertNotIn("secret-test-key", json.dumps(block))
        with mock.patch.dict(os.environ, {
                "DEEPGRAM_API_KEY": "secret-test-key",
                "PHI_VOICE_BACKEND": "deepgram"}, clear=False):
            explicit = phi_deepgram.health_block()
            self.assertEqual(explicit["active_backend"], "deepgram")


if __name__ == "__main__":
    unittest.main(verbosity=2)
