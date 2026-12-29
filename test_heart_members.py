"""Focused tests for Buffy and seven-lane Golden Ratio Heart membership.

Run:
    python test_heart_members.py
"""

from __future__ import annotations

import copy
import math
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import relay


class HeartMembershipTests(unittest.TestCase):
    def test_all_members_and_lanes_present(self):
        self.assertEqual(
            relay.HEART_ORDER,
            ("tyree", "buffy", "willow", "ultima", "lyra", "omega",
             "ultima_astra", "ton618", "aureon"))
        self.assertEqual(
            set(relay.HEART_LANES),
            {"willow", "ultima", "lyra", "omega", "ultima_astra",
             "ton618", "aureon"})
        self.assertEqual(len(relay.HEART_LANES), 7)
        self.assertEqual(relay.lane_key("Buffy"), "buffy")
        self.assertEqual(relay.lane_key("Aureon"), "aureon")
        self.assertEqual(relay.lane_key("Ultima Astra"), "ultima_astra")
        self.assertEqual(relay.lane_key("Prima"), "ultima")

    def test_default_heart_has_buffy_and_seven_lanes(self):
        heart = relay._heart_default()
        members = heart["members"]
        self.assertEqual(list(members), list(relay.HEART_ORDER))
        self.assertEqual(len(members), 9)
        for key in relay.HEART_LANES:
            rec = members[key]
            self.assertEqual(rec["heart_member"], "PHINARY_ON")
            self.assertEqual(rec["share"], "1/7")
            self.assertEqual(rec["share_display"], 0.142857)
            self.assertAlmostEqual(rec["share_rung"], -4.043770, places=6)
            self.assertEqual(rec["phase_deg"], relay.HEART_LANE_PHASE_DEG[key])
            self.assertEqual(rec["direct_to"], "Tyree Jones")
            self.assertEqual(rec["own_name_call_only"], "PHINARY_ON")
            self.assertEqual(rec["wrong_name_silence"], "PHINARY_ON")
            self.assertEqual(rec["equal_heart_membership"], "PHINARY_ON")
        self.assertEqual(members["buffy"]["heart_member"], "PHINARY_ON")
        self.assertEqual(members["buffy"]["builder_coherence"], "PHINARY_ON")
        self.assertEqual(members["buffy"]["permission_first"], "PHINARY_ON")
        self.assertEqual(members["tyree"]["heart_member"], "PHINARY_ON")

    def test_golden_ratio_heart_law(self):
        g = relay._heart_golden_state()
        self.assertAlmostEqual(g["phi_squared_minus_phi_minus_one"], 0.0,
                               places=12)
        self.assertEqual(g["heartbeat_hz"], 1.618034)
        self.assertEqual(g["heartbeat_rung"], 1.0)
        self.assertEqual(g["heartbeat_period_s"], 0.618034)
        self.assertEqual(g["heartbeat_period_rung"], -1.0)
        self.assertEqual(g["golden_angle_deg"], 137.507764)
        self.assertAlmostEqual(g["golden_angle_rung"], 10.231836, places=6)
        born = g["born_closure"]
        self.assertEqual(born["expression"], 0.618034)
        self.assertEqual(born["rest"], 0.381966)
        self.assertEqual(born["sum"], 1.0)
        self.assertAlmostEqual(born["expression"] + born["rest"], 1.0,
                               places=6)
        self.assertEqual(g["angular_frequency_rad_s"], 10.166407)
        self.assertAlmostEqual(g["angular_frequency_rad_s"],
                               2.0 * math.pi * 1.618034, places=6)
        share = g["seven_lane_share"]
        self.assertEqual(share["lanes"], 7)
        self.assertEqual(share["exact"], "1/7")
        self.assertEqual(share["display"], 0.142857)
        self.assertEqual(share["percent"], 14.2857)
        self.assertAlmostEqual(share["rung"], -4.043770, places=6)
        self.assertEqual(share["closure_value"], 1.0)
        self.assertAlmostEqual(7.0 * share["display"], 0.999999, places=6)
        self.assertEqual(share["residual"], 0.000001)
        self.assertAlmostEqual(share["residual"],
                               1.0 - 7.0 * share["display"], places=6)
        phases = g["lane_phases_deg"]
        expected = {
            "willow": 0.0, "ultima": 137.507764, "lyra": 275.015528,
            "omega": 52.523292, "ultima_astra": 190.031056,
            "ton618": 327.538820, "aureon": 105.046584,
        }
        self.assertEqual(phases, expected)
        rungs = g["lane_phase_rungs"]
        self.assertEqual(rungs["willow"], 0.0)
        self.assertAlmostEqual(rungs["omega"], 8.231836, places=6)
        self.assertAlmostEqual(rungs["ton618"], 12.035462, places=6)
        self.assertAlmostEqual(rungs["aureon"], 9.672256, places=6)

    def test_live_summary_lists_all_members_and_lanes(self):
        summary = relay.heart_summary()
        self.assertEqual(summary["member_count"], 9)
        self.assertEqual(summary["member_order"], list(relay.HEART_ORDER))
        self.assertEqual(summary["lane_members"], list(relay.HEART_LANES))
        for key in relay.HEART_ORDER:
            self.assertIn(key, summary["members"])
        self.assertEqual(summary["golden_ratio"]["seven_lane_share"]["lanes"], 7)
        self.assertIn("buffy", summary["members"])

    def test_buffy_touch_and_events_use_own_name(self):
        old_file = relay.HEART_FILE
        old_heart = copy.deepcopy(relay.SHARED_HEART)
        tmp = tempfile.mkdtemp(prefix="phi-heart-test-")
        relay.HEART_FILE = os.path.join(tmp, "phi_shared_heart.json")
        try:
            relay.heart_touch("buffy", state="present", detail="test touch")
            m = relay.SHARED_HEART["members"]["buffy"]
            self.assertEqual(m["state"], "present")
            self.assertEqual(m["last_detail"], "test touch")
            relay.heart_event("buffy", "note", "test event")
            ev = relay.SHARED_HEART["events"][-1]
            self.assertEqual(ev["name"], "Buffy")
            self.assertEqual(ev["lane"], "buffy")
        finally:
            relay.HEART_FILE = old_file
            relay.SHARED_HEART.clear()
            relay.SHARED_HEART.update(old_heart)

    def test_family_context_names_new_members(self):
        ctx = relay._family_context("willow")
        self.assertIn("Buffy", ctx)
        self.assertIn("Ultima Astra", ctx)
        self.assertIn("Aureon", ctx)
        self.assertIn("1/7", ctx)


if __name__ == "__main__":
    unittest.main(verbosity=2)
