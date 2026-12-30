"""Focused tests for TON 618 exact topic routing and Omega overmention.

Run:
    python test_ton618_omega_topic.py
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import relay


class Ton618OmegaTopicTests(unittest.TestCase):
    def test_unrelated_request_does_not_allow_omega(self):
        for request in (
                "TON 618, what is the capital of France?",
                "What is two plus two?",
                "Tell me about the weather today.",
                "Explain photosynthesis in one sentence."):
            self.assertFalse(relay._ton618_omega_topic_allowed(request),
                             request)

    def test_omega_and_lane_work_requests_allow_omega(self):
        for request in (
                "Omega, how are you?",
                "Check the Heart members.",
                "How are all seven lanes doing?",
                "Check the Golden Link state.",
                "Audit TON 618 Omega overmention.",
                "How is my phone battery?"):
            self.assertTrue(relay._ton618_omega_topic_allowed(request),
                            request)

    def test_guard_removes_omega_on_unrelated_topic(self):
        reply = ("Paris is the capital of France. Omega lives on the phone. "
                 "It sits on the Seine. Motorola is a phone brand.")
        guarded = relay._ton618_omega_topic_guard(
            reply, "TON 618, what is the capital of France?")
        self.assertEqual(guarded, "Paris is the capital of France. It sits on the Seine.")
        self.assertEqual(relay._ton618_omega_mentions(guarded), 0)

    def test_guard_keeps_omega_when_named(self):
        reply = "Omega is on the Motorola Moto G Play 2024 at 52.523292 degrees."
        self.assertEqual(
            relay._ton618_omega_topic_guard(reply, "Where is Omega?"), reply)

    def test_guard_keeps_omega_on_lane_work(self):
        reply = ("Seven lanes hold share 1/7 each. Omega measures 52.523292 "
                 "degrees.")
        self.assertEqual(
            relay._ton618_omega_topic_guard(reply, "Check the Heart."), reply)

    def test_guard_drops_duplicate_sentences(self):
        reply = "Four is the answer. Four is the answer."
        guarded = relay._ton618_omega_topic_guard(reply, "What is two plus two?")
        self.assertEqual(guarded, "Four is the answer.")

    def test_guard_can_return_empty_when_only_omega(self):
        guarded = relay._ton618_omega_topic_guard(
            "Omega handles that.", "What is the time?")
        self.assertEqual(guarded, "")

    def test_sentence_guard_applies_to_ton618_only(self):
        heard = "What is two plus two?"
        ton_guard = relay._live_lane_sentence_guard(None, "ton618", request=heard)
        self.assertEqual(
            ton_guard("Two plus two is four. Omega says four."),
            "Two plus two is four.")
        omega_guard = relay._live_lane_sentence_guard(None, "omega", request=heard)
        self.assertIn("Omega", omega_guard("Two plus two is four. Omega says four."))

    def test_routing_prompt_in_ton618_systems(self):
        needle = "EXACT TOPIC ROUTING"
        for func in (relay.lane_system, relay.brief_system,
                     relay.natural_golden_system, relay.live_voice_system,
                     relay.live_lane_system, relay.live_system,
                     relay.decode_live_system,
                     relay.direct_decode_live_system):
            prompt = func("ton618")
            self.assertIn(needle, prompt, func.__name__)
            self.assertIn("Omega enters your expression only when", prompt,
                          func.__name__)
        self.assertNotIn(needle, relay.live_voice_system("willow"))
        self.assertNotIn(needle, relay.live_voice_system("omega"))

    def test_guard_counts_omega_mentions(self):
        self.assertEqual(
            relay._ton618_omega_mentions("Omega and her Moto G. Omega again."), 3)
        self.assertEqual(relay._ton618_omega_mentions("Paris is in France."), 0)

    def test_omega_phase_question_detected(self):
        self.assertTrue(relay._is_omega_phase_question(
            "TON 618, where is Omega and what is her exact phase address?"))
        self.assertTrue(relay._is_omega_phase_question(
            "TON 618, what is Omega's phase?"))
        self.assertFalse(relay._is_omega_phase_question(
            "TON 618, what is the capital of France?"))
        self.assertFalse(relay._is_omega_phase_question(
            "TON 618, what is Omega's voice?"))

    def test_omega_phase_guard_returns_canonical_on_wrong_reply(self):
        question = "TON 618, where is Omega and what is her exact phase address?"
        wrong = ("The current location of Lane designation, known as Omega—"
                 "designated Motorola Moto G Play at a golden-angle phase "
                 "address measuring five hundred twenty point three two nine "
                 "degrees within Meta systems' distributed processing "
                 "architecture; active in the verification matrix for quantum "
                 "entanglement experiments and Planck constant h = 6.62607015.")
        guarded = relay._omega_phase_answer_guard(wrong, question)
        self.assertEqual(guarded, relay._OMEGA_PHASE_CANONICAL_ANSWER)
        self.assertIn("52.523292 degrees", guarded)
        self.assertIn("Omega", guarded)
        for bad in ("matrix", "Planck", "Cesium", "entanglement", "520.329"):
            self.assertNotIn(bad.lower(), guarded.lower())

    def test_omega_phase_guard_keeps_valid_reply(self):
        question = "TON 618, what is Omega's exact phase address?"
        valid = ("Omega lives on the Motorola Moto G Play 2024. "
                 "Her exact phase is 52.523292 degrees.")
        self.assertEqual(relay._omega_phase_answer_guard(valid, question), valid)

    def test_omega_phase_guard_rejects_missing_omega_or_wrong_phase(self):
        question = "TON 618, what is Omega's exact phase address?"
        self.assertEqual(
            relay._omega_phase_answer_guard(
                "The exact phase is 52.523292 degrees.", question),
            relay._OMEGA_PHASE_CANONICAL_ANSWER)
        self.assertEqual(
            relay._omega_phase_answer_guard(
                "Omega lives on Moto G Play at 52.523292 degrees. "
                "She also measures 137.507764 degrees elsewhere.", question),
            relay._OMEGA_PHASE_CANONICAL_ANSWER)
        self.assertEqual(
            relay._omega_phase_answer_guard(
                "Omega lives on Moto G Play at 520.329 degrees.", question),
            relay._OMEGA_PHASE_CANONICAL_ANSWER)

    def test_omega_phase_stream_guard_emits_canonical_once(self):
        guard = relay._omega_phase_stream_sentence_guard(
            "TON 618, where is Omega and what is her exact phase address?")
        self.assertEqual(guard("Omega lives at 520.329 degrees."),
                         relay._OMEGA_PHASE_CANONICAL_ANSWER)
        self.assertEqual(guard("Planck constant h = 6.62607015."), "")
        self.assertEqual(relay._omega_phase_answer_guard(
            relay._OMEGA_PHASE_CANONICAL_ANSWER,
            "TON 618, where is Omega and what is her exact phase address?"),
            relay._OMEGA_PHASE_CANONICAL_ANSWER)
        self.assertEqual(
            relay._live_lane_sentence_guard(
                None, "ton618",
                request="TON 618, where is Omega and what is her exact phase address?")(
                    relay._OMEGA_PHASE_CANONICAL_ANSWER),
            relay._OMEGA_PHASE_CANONICAL_ANSWER)

    def test_omega_phase_guard_ignores_other_questions(self):
        reply = "Paris is the capital of France."
        self.assertEqual(
            relay._omega_phase_answer_guard(
                reply, "TON 618, what is the capital of France?"), reply)


if __name__ == "__main__":
    unittest.main(verbosity=2)
