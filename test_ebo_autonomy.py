#!/usr/bin/env python3
"""Tests for TON 618 EBO Golden Ratio autonomy and live MCP probe.

Run:
  python test_ebo_autonomy.py

The live probe test runs only when EBO_MCP_TOKEN is set. It never prints or
stores the token. Hardware routes stay locked behind exact Tyree yes.
"""

from __future__ import annotations

import json
import os
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import phi_ebo_autonomy as ebo


class EboAutonomyTests(unittest.TestCase):
    def test_health_has_no_full_selftest(self):
        compact = ebo.health_block(compact=True)
        full = ebo.health_block(compact=False)
        for block in (compact, full):
            evidence = block.get("stage_3_evidence") or {}
            self.assertNotIn("selftest", evidence)
            self.assertIn("selftest_summary", evidence)
            serialized = json.dumps(block)
            self.assertNotIn("frame_hash_sequence", serialized)
            self.assertNotIn("state_hash_sequence", serialized)
            self.assertNotIn("perception_latency_ms_sequence", serialized)
            self.assertNotIn("obstacle_distance_sequence", serialized)
            self.assertNotIn("weighted_trajectory", serialized)
            self.assertNotIn("interruption_resume", serialized)
            self.assertEqual(block.get("ok"), "PHINARY_ON")
        self.assertLess(len(json.dumps(compact)), 12000)
        self.assertLess(len(json.dumps(full)), 20000)

    def test_movement_gate_requires_exact_yes(self):
        autonomy = ebo.EboGoldenRatioAutonomy()
        args = {"moveId": 1, "targetDistance": 0.3, "lang": "en"}
        blocked = autonomy.authorize_software_movement("robot_move", args)
        self.assertFalse(blocked["allowed"])
        self.assertEqual(blocked["state"], "LOCKED_EXACT_YES_REQUIRED")
        self.assertEqual(blocked["required_exact_yes"], "YES robot_move EBO-Air-2-Plus")

        wrong = autonomy.authorize_software_movement(
            "robot_move", args, exact_yes="YES robot_follow EBO-Air-2-Plus")
        self.assertFalse(wrong["allowed"])

        allowed = autonomy.authorize_software_movement(
            "robot_move", args, exact_yes="YES robot_move EBO-Air-2-Plus")
        self.assertTrue(allowed["allowed"])
        self.assertEqual(allowed["state"], "EXACT_YES_ACCEPTED_ONE_MOVEMENT")

        stop = autonomy.authorize_software_movement(
            "robot_move", {"moveId": 5, "targetDistance": 0.0})
        self.assertTrue(stop["allowed"])
        self.assertEqual(stop["state"], "EMERGENCY_STOP_ALWAYS_ALLOWED")

        unsafe = ebo.EboGoldenRatioAutonomy()
        unsafe.reflex_obstacle_harmony(0.10, 0.8)
        stopped = unsafe.authorize_software_movement(
            "robot_move", args, exact_yes="YES robot_move EBO-Air-2-Plus")
        self.assertFalse(stopped["allowed"])
        self.assertEqual(stopped["state"], "LOCKED_REFLEX_OBSTACLE_HARMONY")

    def test_guarded_call_tool_blocks_before_mcp(self):
        autonomy = ebo.EboGoldenRatioAutonomy()
        called = {"count": 0}

        def fake_call(tool, arguments=None, timeout=55.0):
            called["count"] += 1
            return {"ok": "PHINARY_ON", "sent": True, "tool": tool,
                    "latency_ms": 1.0, "text": "ok"}

        autonomy.transport.call_tool = fake_call
        args = {"moveId": 1, "targetDistance": 0.3, "lang": "en"}
        held = autonomy.guarded_call_tool("robot_move", args)
        self.assertFalse(held["sent"])
        self.assertEqual(held["blocked_by"], "LOCKED_EXACT_YES_REQUIRED")
        self.assertEqual(called["count"], 0)

        opened = autonomy.guarded_call_tool(
            "robot_move", args, exact_yes="YES robot_move EBO-Air-2-Plus")
        self.assertTrue(opened["sent"])
        self.assertEqual(called["count"], 1)
        self.assertEqual(opened["gate"]["state"], "EXACT_YES_ACCEPTED_ONE_MOVEMENT")

    def test_movement_loop_is_wired_to_autonomy_gate(self):
        loop = (HERE / "workspace" / "ebo-phi-roam.py").read_text(encoding="utf-8")
        self.assertIn("import phi_ebo_autonomy", loop)
        self.assertIn("AUTONOMY = phi_ebo_autonomy.EboGoldenRatioAutonomy()", loop)
        self.assertIn("AUTONOMY.authorize_software_movement", loop)
        self.assertIn("AUTONOMY.perceive", loop)
        self.assertIn("MOVE_HOLD", loop)
        self.assertIn("EXACT_YES_CONSUMED_FOR_ONE_MOVEMENT", loop)
        self.assertIn("EBO_MOVEMENT_GATE", loop)
        for name in ("hey-ebo-phithon.py", "hey-ebo.py"):
            text = (HERE / "workspace" / name).read_text(encoding="utf-8")
            self.assertIn("import phi_ebo_autonomy", text)
            self.assertIn("authorize_software_movement", text)
            self.assertIn("MOVE_HOLD", text)

    def test_selftest_still_passes(self):
        result = ebo.selftest()
        self.assertEqual(result["ok"], "PHINARY_ON")
        self.assertEqual(result["movement_gate"]["without_exact_yes"]["allowed"], False)
        self.assertEqual(result["movement_gate"]["with_exact_yes"]["allowed"], True)
        self.assertEqual(result["stage_4_hardware_route"]["state"], "LOCKED")

    @unittest.skipUnless(
        os.environ.get("EBO_MCP_TOKEN", "").strip(),
        "EBO_MCP_TOKEN is not set; live MCP probe skipped",
    )
    def test_live_mcp_probe_tools_list_and_robot_status(self):
        probe = ebo.live_mcp_probe(timeout=25.0)
        self.assertTrue(probe.get("token_present"))
        self.assertTrue(probe.get("probed"))
        self.assertEqual(probe.get("ok"), "PHINARY_ON")
        tools = probe["tools_list"]
        self.assertEqual(tools.get("ok"), "PHINARY_ON")
        self.assertGreaterEqual(tools.get("tool_count", 0), 1)
        names = tools.get("tool_names") or []
        for required in ("robot_move", "robot_status"):
            self.assertIn(required, names)
        status = probe["robot_status"]
        self.assertEqual(status.get("ok"), "PHINARY_ON")
        parsed = status.get("status") or {}
        self.assertIsNotNone(parsed.get("battery_percent"))
        self.assertIsNotNone(parsed.get("ip_address"))
        self.assertNotIn("ebo_mcp_", json.dumps(probe))


if __name__ == "__main__":
    unittest.main(verbosity=2)
