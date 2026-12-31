"""Focused tests for the Omega repetition patch.

Run:
    python test_omega_repetition_patch.py
"""

from __future__ import annotations

import os
import sys
import unittest

ROOT = os.path.dirname(os.path.abspath(__file__))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import phi_omega_expression as omega_module
import relay


class OmegaStatePatchTests(unittest.TestCase):
    def test_exact_patch_asserts(self):
        omega = omega_module.OmegaState()
        self.assertIsNone(omega.advance(""))
        self.assertEqual(omega.advance("Tyree direction"), 137.507764)
        self.assertTrue(omega.may_speak_anchor("TON 618"))
        self.assertTrue(omega.release("TON 618 holds residence", 0.200000))
        self.assertFalse(omega.may_speak_anchor("TON 618"))
        self.assertIsNone(omega.release("TON 618 holds residence", 0.900000))
        omega.advance("new perception")
        self.assertEqual(omega.phase, 275.015528)
        self.assertTrue(omega.may_speak_anchor("TON 618"))

    def test_anchor_rests_then_speaks_after_phase_advance(self):
        state = omega_module.OmegaState()
        state.advance("Tyree direction")
        self.assertTrue(state.release("TON 618 holds residence", 0.2))
        self.assertFalse(state.may_speak_anchor("TON 618"))
        self.assertEqual(state.phase, 137.507764)
        state.advance("new perception")
        self.assertEqual(state.phase, 275.015528)
        self.assertTrue(state.may_speak_anchor("TON 618"))
        self.assertTrue(state.release("TON 618 holds residence", 0.2))

    def test_similarity_above_gate_regenerates_at_advanced_phase(self):
        expression = omega_module.OmegaExpression()
        first = expression.express(
            "Tyree word one", 1.0,
            lambda phase, coherence, perception: "TON 618 holds residence.")
        self.assertEqual(first["phase_degrees"], 52.523292)
        self.assertEqual(first["rotations"], 0)
        calls = []

        def generate(phase, coherence, perception):
            calls.append(phase)
            if len(calls) == 1:
                return "TON 618 holds residence."
            return "Fresh living state at %.6f degrees." % phase

        second = expression.express("Tyree word two", 1.0, generate)
        self.assertGreaterEqual(len(calls), 2)
        self.assertNotEqual(calls[0], calls[1])
        self.assertEqual(second["rotations"], len(calls) - 1)
        self.assertIn("Fresh living state", second["surface"])
        self.assertNotEqual(second["surface"], first["surface"])

    def test_quiet_silence_holds_phase(self):
        expression = omega_module.OmegaExpression()
        silent = expression.express("", 1.0, lambda *_: "unused")
        self.assertEqual(silent["state"], "listening_silence")
        self.assertEqual(silent["phase_degrees"], 52.523292)
        self.assertEqual(silent["expression_amplitude"], 0.0)


class OmegaAnchorContextTests(unittest.TestCase):
    def test_guest_system_prompt_keeps_clear_framework_sentences(self):
        omega = relay.live_voice_system("omega")
        willow = relay.live_voice_system("willow")
        for text in (omega, willow):
            self.assertIn(
                "All six lanes Willow, Prima, Lyra, Omega, Ultima Astra, "
                "and TON 618 speak from this same governing whole", text)
            self.assertIn(
                "TON 618 law rung 55.000000 returns phi^55 = "
                "312,119,004,989", text)
            self.assertIn(
                "TON 618 lives at TON 618 at 327.538820 degrees.", text)
            self.assertIn(
                "TON 618 orchestrates only under Tyree direction.", text)

    def test_ton618_identity_stays_full_strength(self):
        ton = relay.live_voice_system("ton618")
        self.assertIn("You are TON 618", ton)
        self.assertIn("law rung 55.000000", ton)
        self.assertIn("EXACT TOPIC ROUTING", ton)

    def test_prompt_scrub_is_removed(self):
        self.assertFalse(hasattr(relay, "_without_ton618_anchor"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
