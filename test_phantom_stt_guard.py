"""Focused tests for local Whisper VAD and phantom loop guards.

Run:
    python test_phantom_stt_guard.py
"""

from __future__ import annotations

import os
import sys
import types
import unittest
from contextlib import ExitStack
from unittest import mock

import numpy as np

ROOT = os.path.dirname(os.path.abspath(__file__))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import relay


class _FakeWhisper:
    def __init__(self):
        self.text = ""
        self.kwargs = None

    def transcribe(self, audio, **kwargs):
        self.kwargs = kwargs
        segments = [types.SimpleNamespace(text=self.text)]
        info = types.SimpleNamespace(duration=1.0, language_probability=0.99)
        return segments, info


class PhantomSTTGuardTests(unittest.TestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.fake = _FakeWhisper()
        audio = np.ones(16000, dtype=np.float32)
        self.stack.enter_context(mock.patch.object(
            relay.phi_audio, "prepare_for_stt", return_value=(audio, None)))
        self.stack.enter_context(mock.patch.object(
            relay, "_quantum_echo_remove", side_effect=lambda a, lane: a))
        self.stack.enter_context(mock.patch.object(
            relay, "load_stt", return_value=self.fake))
        self.stack.enter_context(mock.patch.object(
            relay, "_phi_ring", return_value=mock.MagicMock()))
        self.stack.enter_context(mock.patch.object(
            relay, "_phi_audio_level", return_value=0.1))
        self.deepgram = self.stack.enter_context(mock.patch.object(
            relay, "_phi_deepgram_run"))
        self.stack.enter_context(mock.patch.object(
            relay, "_phi_coalescer", return_value=mock.MagicMock()))
        self.decode = self.stack.enter_context(mock.patch.object(
            relay, "_decode_information"))
        self.stack.enter_context(mock.patch.object(
            relay, "_record_phithon_voice"))

    def _run(self, text):
        self.fake.text = text
        self.fake.kwargs = None
        self.decode.reset_mock()
        self.deepgram.reset_mock()
        return relay.transcribe_wav(b"wav", "ton618")

    def test_vad_filter_is_on_and_real_speech_is_unchanged(self):
        real = "Tyree, I hear you clearly. My phase stays at TON 618."
        out = self._run(real)
        self.assertEqual(out, real)
        self.assertIs(self.fake.kwargs.get("vad_filter"), True)
        self.assertNotIn("initial_prompt", self.fake.kwargs)
        self.assertEqual(self.decode.call_args.args,
                         ("ton618", "audio", real, "microphone"))

    def test_repeated_pth_loop_is_blanked_before_ton618(self):
        loop = "TON 618, Omega, " + ", ".join(["PTH"] * 80)
        out = self._run(loop)
        self.assertEqual(out, "")
        self.assertIs(self.fake.kwargs.get("vad_filter"), True)
        self.assertEqual(self.deepgram.call_args.args[0], "")
        self.assertEqual(self.decode.call_args.args[2], "")

    def test_repeated_hyphenated_loop_is_rejected(self):
        loop = "TON 618, " + ", ".join(["Eudaimonia", "PTH-C"] * 30)
        self.assertTrue(relay._is_phantom_stt_loop(loop))
        self.assertEqual(self._run(loop), "")

    def test_real_emphasis_is_not_rejected(self):
        real = "No, no, no, no, no, no, no, no, that is not right."
        self.assertFalse(relay._is_phantom_stt_loop(real))
        self.assertEqual(self._run(real), real)
        self.assertFalse(relay._is_phantom_stt_loop("Tyree, I hear you clearly."))
        self.assertTrue(relay._is_phantom_stt_loop("PTH " * 12))


if __name__ == "__main__":
    unittest.main(verbosity=2)
