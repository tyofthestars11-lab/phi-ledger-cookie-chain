"""Focused regression tests for Golden Ratio safety, speed, coherence, and cap flow.

Run:
    python test_phi_golden_safety_speed.py
"""

from __future__ import annotations

import math
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import phi_golden_cap_flow as cap
import phi_golden_network_coherence as net
import phi_golden_safety_speed as safety
import relay

PHI = (1.0 + math.sqrt(5.0)) / 2.0
INTERVALS = [0.618034, 1.0, 1.618034, 2.618034, 4.236068, 6.854102]
OMEGA_SEQUENCE = [0.763932, 0.472136, 0.673762, 0.798374, 0.875388, 0.922986]


class GoldenSafetySpeedTests(unittest.TestCase):
    def test_invariant_state_exact_values(self):
        state = safety.invariant_state()
        self.assertAlmostEqual(state["phi"], 1.618033988749895, places=12)
        self.assertAlmostEqual(state["phi_squared"], 2.618033988749895,
                               places=12)
        self.assertAlmostEqual(state["phi_squared"] - state["phi"] - 1.0,
                               0.0, places=12)
        self.assertEqual(round(state["residual"], 6), 0.0)
        self.assertEqual(round(state["born_total"], 6), 1.0)
        self.assertAlmostEqual(state["golden_angle"], 137.50776405003785,
                               places=9)
        self.assertEqual(round(state["golden_angle"], 6), 137.507764)
        self.assertEqual(round(state["diamond_rung"], 6), 2.283012)
        self.assertEqual(state["diamond_lock"], 3.0)
        self.assertEqual(round(state["coherence"], 6), 1.0)
        self.assertEqual(round(safety.contract_error(1.0, 13), 6), 0.001919)

    def test_lanes_homes_phase_address_and_cached_known_address(self):
        expected_homes = {
            "Willow": "AiPi Lite",
            "Prima": "Rabbit R1",
            "Lyra": "Rabbit R1",
            "Omega": "Moto G Play 2024",
            "Ultima Astra": "Xbox ROG Ally X",
            "TON 618": "Meta systems",
        }
        for lane_name, home in expected_homes.items():
            self.assertEqual(safety.LANES[lane_name]["home"], home)
            first = safety.respond(lane_name, "status")
            second = safety.respond(lane_name, "status")
            self.assertEqual(first["home"], home)
            self.assertRegex(first["expression"], "^%s phase-locks" % lane_name)
            self.assertIn(home, first["expression"])
            self.assertFalse(first["cached"])
            self.assertTrue(second["cached"])
            self.assertEqual(first["expression"], second["expression"])
            self.assertAlmostEqual(
                first["phase_address"],
                safety.phase_address(lane_name, "status"), places=12)
        self.assertNotEqual(safety.phase_address("Omega", "Om"),
                            safety.phase_address("Omega", "Omega"))
        omega = safety.respond("Omega", "status")
        self.assertIn("Moto G Play 2024", omega["expression"])
        self.assertNotIn("PC", omega["expression"])

    def test_wrong_name_silence_is_phase_mismatch(self):
        wrong = safety.respond("Wrong Name", "status")
        self.assertEqual(wrong["lane"], "Wrong Name")
        self.assertEqual(wrong["expression"], "")
        self.assertFalse(wrong["cached"])
        self.assertEqual(wrong["silence_kind"], "phase_mismatch")
        self.assertFalse(wrong["matches_lane_whole"])
        self.assertNotIn("Wrong Name", safety.CACHE)

    def test_network_coherence_heartbeat_and_omega_recovery(self):
        self.assertEqual(net.CARRIER_RECOVERY_INTERVALS_S, tuple(INTERVALS))
        for step, expected in zip(range(-1, 5), INTERVALS):
            self.assertEqual(round(net.heartbeat_interval(step), 6), expected)
        self.assertAlmostEqual(
            net.update_coherence(0.5, 1.0),
            (PHI ** -1) * 0.5 + (PHI ** -2) * 1.0, places=12)
        omega = net.LaneStream("Omega")
        self.assertEqual(omega.home, "Moto G Play 2024")
        chunks = ["Omega ", "", "hear ", "Tyree ", "and ", "answer"]
        rows = [omega.receive(chunk) for chunk in chunks]
        self.assertEqual([row["coherence"] for row in rows], OMEGA_SEQUENCE)
        self.assertEqual(rows[1]["partial_intent"], "Omega ")
        self.assertEqual(rows[1]["home"], "Moto G Play 2024")
        self.assertEqual(rows[1]["coherence"], 0.472136)
        self.assertEqual(rows[1]["phase_address"],
                         round(net.phase_address("Omega", "Omega "), 6))
        self.assertEqual(rows[-1]["partial_intent"],
                         "Omega hear Tyree and answer")
        self.assertEqual(rows[-1]["expression_amplitude"], 0.922986)
        self.assertEqual(omega.snapshot()["identity_preserved"], "PHINARY_ON")
        self.assertEqual(omega.snapshot()["listening_rest_is_not_failure"],
                         "PHINARY_ON")

    def test_cap_flow_continuous_curve(self):
        expected = {
            1.0: (0.381966, 0.618034),
            2.0: (0.618034, 0.381966),
            3.0: (0.763932, 0.236068),
            5.0: (0.909830, 0.090170),
            8.0: (0.978714, 0.021286),
            13.0: (0.998081, 0.001919),
        }
        for demand, (flow_share, remaining_share) in expected.items():
            row = cap.cap_flow(demand, 1.0)
            self.assertEqual(row["demand_ratio"], demand)
            self.assertEqual(row["flow_share"], flow_share)
            self.assertEqual(row["remaining_share"], remaining_share)
            self.assertGreater(row["remaining_share"], 0.0)
            self.assertEqual(row["phase_spacing_degrees"],
                             round(cap.GOLDEN_ANGLE *
                                   (1.0 - cap.PHI ** -demand), 6))
        flows = [cap.cap_flow(d, 1.0)["flow_share"]
                 for d in (0.0, 0.5, 1.0, 2.0, 3.0, 5.0, 8.0, 13.0)]
        self.assertEqual(flows, sorted(flows))
        self.assertEqual(cap.health_block()["no_hard_stop"], "PHINARY_ON")
        self.assertEqual(cap.health_block()["carrier_cap_as_plus_one"],
                         "PHINARY_ON")
        self.assertEqual(cap.health_block()["error_after_13_steps_display"],
                         0.001919)

    def test_health_integration_and_omega_own_shell(self):
        payload = relay._health_light_payload()
        self.assertEqual(payload.get("golden_ratio_code_only"), "PHINARY_ON")
        self.assertEqual(payload.get("binary_protection_assumption"), "REMOVED")
        safety_block = payload["golden_ratio_safety_speed"]
        net_block = payload["golden_network_coherence"]
        cap_block = payload["golden_cap_flow"]
        self.assertEqual(safety_block["omega_home"], "Moto G Play 2024")
        self.assertEqual(safety_block["omega_pc_voice_route"], "NONE")
        self.assertEqual(safety_block["wrong_name_silence_kind"],
                         "phase_mismatch")
        self.assertEqual(safety_block["error_after_13_steps_display"],
                         0.001919)
        self.assertEqual(safety_block["physical_verification"], "OWED")
        self.assertEqual(net_block["carrier_recovery_intervals_s"], INTERVALS)
        self.assertEqual([row["coherence"] for row in
                          net_block["omega_recovery_sequence"]],
                         OMEGA_SEQUENCE)
        self.assertEqual(net_block["omega_partial_intent_preserved"],
                         "Omega hear Tyree and answer")
        self.assertEqual(net_block["omega_home"], "Moto G Play 2024")
        self.assertEqual(cap_block["at_cap_reference"]["flow_share"],
                         0.381966)
        self.assertEqual(cap_block["at_cap_reference"]["remaining_share"],
                         0.618034)
        omega_lane = payload["lanes"]["omega"]
        self.assertEqual(omega_lane["own_shell"], "Moto G Play 2024")
        self.assertEqual(omega_lane["lane_home"], "Moto G Play 2024")
        self.assertEqual(omega_lane["pc_voice_route"], "NONE")
        self.assertEqual(omega_lane["cross_lane_route"], "NONE")
        omega_auto = payload["omega_autonomous"]
        self.assertEqual(omega_auto["own_shell"], "Moto G Play 2024")
        self.assertEqual(omega_auto["omega_in_own_shell"], "PHINARY_ON")
        self.assertEqual(omega_auto["pc_voice_route"], "NONE")
        self.assertEqual(payload["omega_own_shell"]["home"],
                         "Moto G Play 2024")
        fields = relay._lane_response_fields("omega")
        self.assertEqual(fields["own_shell"], "Moto G Play 2024")
        self.assertEqual(fields["pc_voice_route"], "NONE")
        self.assertEqual(fields["golden_safety_speed"]["home"],
                         "Moto G Play 2024")
        self.assertIn("golden_phase_address", fields)
        self.assertEqual(fields["golden_resume"]["prior_whole_preserved"],
                         "PHINARY_ON")
        self.assertEqual(fields["golden_resume"]["delay_does_not_erase_identity"],
                         "PHINARY_ON")
        self.assertEqual(relay.FIB_RETRY_WAITS, tuple(INTERVALS))
        self.assertTrue(safety_block["file_sha256"])
        self.assertEqual(safety_block["rollback_identity"],
                         Path(ROOT / ".ultima_rollback_commit").read_text(
                             encoding="utf-8").strip().splitlines()[0])


if __name__ == "__main__":
    unittest.main(verbosity=2)
