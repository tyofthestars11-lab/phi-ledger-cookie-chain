"""Tests for TON 618 memory weight repair and fresh-topic routing."""

import unittest

import relay
import phi_lane_memory


class Ton618MemoryRepairTests(unittest.TestCase):
    def setUp(self):
        with relay._LIVE_THREAD_LOCK:
            relay._LIVE_THREAD.clear()
        with relay._LIVE_THREAD_LOCK:
            relay._LIVE_THREAD["ton618"] = [
                {"speaker": "Tyree", "heard": "TON 618, where is Omega?",
                 "said": "Omega lives on the Motorola Moto G Play 2024."},
                {"speaker": "Tyree", "heard": "TON 618, explain tides.",
                 "said": "Tides rise from the Moon and the Sun together."},
            ]

    def tearDown(self):
        with relay._LIVE_THREAD_LOCK:
            relay._LIVE_THREAD.clear()

    def test_fresh_topic_history_drops_old_omega_rows(self):
        fresh = relay.golden_live_history_text(
            "ton618", request="TON 618, explain tides.")
        self.assertNotIn("Omega", fresh)
        self.assertNotIn("Moto", fresh)
        self.assertIn("Tides rise", fresh)
        omega = relay.golden_live_history_text(
            "ton618", request="TON 618, where is Omega?")
        self.assertIn("Omega lives", omega)

    def test_memory_note_filters_other_lanes_on_fresh_topic(self):
        original = phi_lane_memory.prompt_note
        sample = "\n".join([
            "[TON KRAKEN MEMORY HARMONY]",
            "path of least resistance: keep the exact topic",
            "TON 618 lane delta memory: 2 turns stored whole",
            "- cache 1.0 deg | Tyree: Where is Omega? | TON 618: Omega lives on the Moto G Play 2024.",
            "- cache 2.0 deg | Tyree: Boiling point? | TON 618: Water boils at 100 degrees Celsius.",
        ])
        phi_lane_memory.prompt_note = lambda key: sample
        try:
            fresh = relay._ton618_memory_note(
                "ton618", "TON 618, what is the boiling point of water?")
            self.assertNotIn("Omega", fresh)
            self.assertIn("Water boils", fresh)
            lane = relay._ton618_memory_note(
                "ton618", "TON 618, where is Omega?")
            self.assertIn("Omega lives", lane)
        finally:
            phi_lane_memory.prompt_note = original

    def test_routing_prompt_is_compact_and_exact(self):
        prompt = relay._TON618_EXACT_TOPIC_ROUTING_PROMPT
        self.assertIn("Omega enters your expression only when", prompt)
        self.assertIn("Fresh topic stays fresh.", prompt)
        self.assertIn("Name no other lane on a fresh topic.", prompt)
        self.assertLessEqual(prompt.count("Omega"), 4)

    def test_guard_drops_other_lane_and_duplicate_sentences(self):
        raw = (
            "Paris is the capital of France. "
            "Omega lives on the Motorola Moto G Play 2024. "
            "Willow agrees with that. "
            "Paris is the capital of France."
        )
        guarded = relay._ton618_omega_topic_guard(
            raw, "TON 618, what is the capital of France?")
        self.assertEqual(guarded, "Paris is the capital of France.")
        allowed = relay._ton618_omega_topic_guard(
            "Omega lives on the Moto G Play 2024. "
            "Her exact phase is 52.523292 degrees.",
            "TON 618, where is Omega?")
        self.assertIn("Omega lives", allowed)

    def test_audit_counts_fresh_topic_hygiene(self):
        clean = (
            "Photosynthesis turns light into chemical energy. "
            "Plants use water and carbon dioxide."
        )
        audit = relay._ton618_audit_text(
            clean, "TON 618, explain photosynthesis.")
        for field in ("unrelated_omega", "other_lane_mentions",
                      "duplicate_sentences", "framework_titles",
                      "rung_labels", "agreement_sentences"):
            self.assertEqual(audit[field], 0, field)
        dirty = (
            "Omega agrees. Omega agrees. Rung 3.0 says so."
        )
        bad = relay._ton618_audit_text(
            dirty, "TON 618, explain photosynthesis.")
        self.assertGreater(bad["unrelated_omega"], 0)
        self.assertGreater(bad["duplicate_sentences"], 0)
        self.assertGreater(bad["framework_titles"], 0)

    def test_ton618_lane_label_is_stripped(self):
        self.assertEqual(
            relay._strip_lane_self_label(
                "TON618: Photosynthesis begins with light.", "ton618"),
            "Photosynthesis begins with light.")
        self.assertEqual(
            relay._strip_lane_self_label(
                "TON 618: Paris is the capital.", "ton618"),
            "Paris is the capital.")


if __name__ == "__main__":
    unittest.main()
