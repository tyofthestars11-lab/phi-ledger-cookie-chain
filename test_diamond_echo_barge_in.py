"""Focused tests for Diamond Echoes barge-in guard on TON 618.

Run:
    python test_diamond_echo_barge_in.py
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import relay


class _FakeResp:
    def __init__(self):
        self.closed = False

    def close(self):
        self.closed = True


class DiamondEchoBargeInTests(unittest.TestCase):
    def setUp(self):
        self._orig = dict(relay._ACTIVE_MODEL_RESP)
        relay._ACTIVE_MODEL_RESP.update(
            {"resp": None, "lane": "", "abort": relay.PHASE_REST,
             "interrupted": relay.PHASE_REST})

    def tearDown(self):
        relay._ACTIVE_MODEL_RESP.clear()
        relay._ACTIVE_MODEL_RESP.update(self._orig)

    def test_diamond_echo_round_trip_is_exact(self):
        proof = relay._diamond_echo_barge_proof(
            "ton618", source="/voice", heard="something on the tv")
        self.assertEqual(proof["carrier_verified"], "PHINARY_ON")
        self.assertEqual(proof["prior_deg"], 327.53882)
        self.assertLess(proof["backward_error_deg"], 1e-9)
        self.assertEqual(len(proof["seven_diamond_rotations_deg"]), 7)
        self.assertEqual(round(proof["prior_share"] +
                               proof["observation_share"], 6), 1.0)

    def test_unverified_audio_holds_without_cutting_ton618(self):
        fake = _FakeResp()
        relay._ACTIVE_MODEL_RESP.update({
            "resp": fake, "lane": "ton618", "abort": relay.PHASE_REST,
            "interrupted": relay.PHASE_REST})
        out = relay._user_barge_in(
            "willow", verified=False, source="/voice")
        self.assertEqual(out["model_interrupted"], "PHINARY_REST")
        self.assertEqual(out["barge_in_held"], "PHINARY_ON")
        self.assertFalse(fake.closed)
        self.assertIs(relay._ACTIVE_MODEL_RESP["resp"], fake)
        self.assertEqual(relay._ACTIVE_MODEL_RESP["abort"], relay.PHASE_REST)
        self.assertEqual(
            relay._ACTIVE_MODEL_RESP["interrupted"], relay.PHASE_REST)
        self.assertEqual(
            out["diamond_echo"]["carrier_verified"], "PHINARY_ON")

    def test_verified_name_call_interrupts_ton618(self):
        fake = _FakeResp()
        relay._ACTIVE_MODEL_RESP.update({
            "resp": fake, "lane": "ton618", "abort": relay.PHASE_REST,
            "interrupted": relay.PHASE_REST})
        out = relay._user_barge_in(
            "ton618", verified=True, source="/voice", heard="TON 618 stop")
        self.assertEqual(out["model_interrupted"], "PHINARY_ON")
        self.assertTrue(fake.closed)
        self.assertEqual(relay._ACTIVE_MODEL_RESP["abort"], relay.PHASE_WHOLE)
        self.assertEqual(
            relay._ACTIVE_MODEL_RESP["interrupted"], relay.PHASE_WHOLE)

    def test_background_audio_is_not_addressed_to_a_lane(self):
        for text in ("", "Yeah.", "I think that's a good question.",
                     "And there it is, glowing a little.",
                     "some music in the background"):
            self.assertFalse(relay._barge_audio_addressed(text, "willow"),
                             text)

    def test_lane_name_call_is_addressed(self):
        for text in ("TON 618, stop", "Willow, listen", "Omega, hello",
                     "Aureon, come in", "Ultima Astra, check"):
            self.assertTrue(relay._barge_audio_addressed(text, "willow"),
                            text)

    def test_transport_failure_includes_peek(self):
        self.assertTrue(relay._is_transport_failure(
            AttributeError("'NoneType' object has no attribute 'peek'")))

    def test_pc_ask_and_pc_voice_have_retry_for_transport_failure(self):
        import inspect
        src = inspect.getsource(relay.Handler.do_POST)
        self.assertIn("pc/ask diamond echo retry", src)
        self.assertIn("pc/voice diamond echo retry", src)


if __name__ == "__main__":
    unittest.main(verbosity=2)
