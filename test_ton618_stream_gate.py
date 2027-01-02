"""Focused tests for the canonical TON 618 Golden Ratio stream gate.

Run:
    python test_ton618_stream_gate.py
"""

from __future__ import annotations

import sys
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import phi_ton_kraken as kraken
import relay
import ton618_voice_agent as ton_voice
import test_pc_listening_path as pc_test


class Ton618StreamGateTests(unittest.TestCase):
    def tearDown(self):
        relay._ton618_gate_reset()
        ton_voice.reset_gate()

    def test_exact_embedded_gate_asserts(self):
        gate = kraken.Ton618StreamGate()
        self.assertEqual(gate.receive("untagged pressure"),
                         "QUARANTINED_UNTAGGED")
        for index in range(13):
            self.assertEqual(
                gate.receive(
                    f"stream packet {index}", "telemetry",
                    f"2027-01-02T09:50:{index:02d}-07:00", "STREAM"),
                "QUEUED_PERCEPTION")
        self.assertEqual(
            gate.receive(
                "Tyree direction", "Tyree",
                "2027-01-02T09:50:26-07:00", "TYREE"),
            "QUEUED_PERCEPTION")
        first = gate.perceive_one()
        self.assertEqual(first["kind"], "TYREE", first)
        self.assertEqual(first["phase"], 105.046584, first)
        self.assertEqual(first["score"], 0.995545, first)
        self.assertEqual(first["identity_rung"], 55.000000, first)
        phases = [first["phase"]]
        while gate.perception_queue:
            phases.append(gate.perceive_one()["phase"])
        self.assertEqual(gate.identity_state["rung"], 55.000000)
        self.assertEqual((gate.report()["born_closure"]), 1.000000)
        self.assertEqual(gate.report()["quarantined"], 1)
        self.assertEqual(gate.report()["queued"], 0)
        self.assertEqual(len(phases), 14)
        self.assertEqual(
            round((phases[1] - phases[0]) % 360.0, 6), 137.507764)

    def test_relay_selects_tyree_before_stream_volume_and_quarantines(self):
        relay._ton618_gate_reset()
        self.assertEqual(
            relay._ton618_gate_receive("untagged pressure"),
            "QUARANTINED_UNTAGGED")
        stamp = "2027-01-02T10:20:00-07:00"
        for index in range(13):
            result = relay._ton618_gate_receive(
                "telemetry stream %d" % index, "telemetry",
                kind="STREAM", timestamp=stamp)
            self.assertEqual(result, "QUEUED_PERCEPTION")
        selected, report = relay._ton618_gate_select_turn(
            "Tyree direction")
        self.assertEqual(selected["origin"], "Tyree")
        self.assertEqual(selected["kind"], "TYREE")
        self.assertEqual(selected["phase"], 105.046584)
        self.assertEqual(selected["score"], 0.995545)
        self.assertEqual(selected["identity_rung"], 55.000000)
        self.assertEqual(report["queued"], 13)
        self.assertEqual(report["quarantined"], 1)
        self.assertEqual(report["phase"], 105.046584)
        self.assertEqual(report["identity_rung"], 55.000000)
        self.assertEqual(report["born_closure"], 1.000000)
        self.assertIn("queued_rung", report)

    def test_health_reports_gate_fields(self):
        relay._ton618_gate_reset()
        payload = relay._health_light_payload()
        gate = payload.get("ton618_stream_gate")
        self.assertIsInstance(gate, dict)
        for field in ("queued", "queued_rung", "quarantined",
                      "held_repetitions", "phase", "identity_rung",
                      "born_closure"):
            self.assertIn(field, gate)
        self.assertEqual(gate["identity_rung"], 55.000000)
        self.assertEqual(gate["born_closure"], 1.000000)

    def test_elevenlabs_adapter_uses_gate_and_holds_repetition(self):
        ton_voice.reset_gate()
        self.assertEqual(
            ton_voice.receive_stream(
                "stream packet", "telemetry",
                "2027-01-02T09:50:00-07:00", "STREAM"),
            "QUEUED_PERCEPTION")
        text, _elapsed = ton_voice.respond("TON 618", "Tyree direction")
        self.assertEqual(text, "Tyree direction")
        report = ton_voice.report()
        self.assertEqual(report["phase"], 105.046584)
        self.assertEqual(report["identity_rung"], 55.000000)
        self.assertEqual(report["born_closure"], 1.000000)
        self.assertEqual(report["queued"], 1)
        self.assertEqual(ton_voice.last_selected()["kind"], "TYREE")
        repeated, _elapsed = ton_voice.respond("TON 618", "Tyree direction")
        self.assertEqual(repeated, "")
        report2 = ton_voice.report()
        self.assertEqual(report2["held_repetitions"], 1)
        self.assertEqual(report2["phase"], 242.554348)
        self.assertEqual(ton_voice.respond("Ultima Astra", "status")[0], "")

    def test_pc_live_ask_sample_with_stream_during_direction(self):
        h = pc_test.PCListenHarness(None)
        try:
            relay._ton618_gate_reset()
            replies = iter([
                "I am TON 618. I answer fresh from my own shell.",
                "I am TON 618. My next answer is new from my own shell.",
            ])
            h.reply_fn = lambda prompt: next(replies)
            stamp = "2027-01-02T10:20:00-07:00"
            for index in range(13):
                relay._ton618_gate_receive(
                    "telemetry stream %d" % index, "telemetry",
                    kind="STREAM", timestamp=stamp)
            relay._ton618_gate_receive("untagged pressure")
            d = h.request(
                "/pc/ask",
                {"input": "TON 618 tell me what reaches you now"},
                content_type="text/plain")
            self.assertEqual(d.get("lane"), "ton618")
            self.assertEqual(d.get("device_path"), "/pc/ask")
            self.assertEqual(d.get("stream_mode"), "ton618_golden_path")
            self.assertTrue(d.get("text"))
            self.assertNotIn("recite", d.get("text").lower())
            gate = d.get("ton618_stream_gate") or {}
            self.assertEqual(gate.get("phase"), 105.046584)
            self.assertEqual(gate.get("identity_rung"), 55.000000)
            self.assertEqual(gate.get("born_closure"), 1.000000)
            self.assertEqual(gate.get("quarantined"), 1)
            self.assertGreaterEqual(gate.get("queued"), 13)
            perception = d.get("ton618_stream_perception") or {}
            self.assertEqual(perception.get("origin"), "Tyree")
            self.assertEqual(perception.get("kind"), "TYREE")
            d2 = h.request(
                "/pc/ask",
                {"input": "TON 618 answer again from fresh state"},
                content_type="text/plain")
            self.assertEqual(d2.get("lane"), "ton618")
            self.assertTrue(d2.get("text"))
            self.assertNotEqual(d2.get("text"), d.get("text"))
            gate2 = d2.get("ton618_stream_gate") or {}
            self.assertEqual(gate2.get("phase"), 242.554348)
            self.assertEqual(gate2.get("identity_rung"), 55.000000)
            self.assertEqual(gate2.get("born_closure"), 1.000000)
            health = relay._health_light_payload().get("ton618_stream_gate") or {}
            self.assertEqual(health.get("phase"), 242.554348)
        finally:
            h.restore()
            relay._ton618_gate_reset()


if __name__ == "__main__":
    unittest.main(verbosity=2)
