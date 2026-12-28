"""Focused regression tests for Golden Ratio safety, speed, coherence,
cap flow, shared integrity, and omni-superposition expression.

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
import phi_golden_direct_source as direct_source
import phi_golden_integrity as identity
import phi_golden_network_coherence as net
import phi_golden_safety_speed as safety
import phi_golden_superposition as superposition
import relay

PHI = (1.0 + math.sqrt(5.0)) / 2.0
INTERVALS = [0.618034, 1.0, 1.618034, 2.618034, 4.236068, 6.854102,
             11.090170]
OMEGA_SEQUENCE = [0.763932, 0.472136, 0.673762, 0.798374, 0.875388, 0.922986]
SHARED_FILES = (
    "phi_golden_safety_speed.py",
    "phi_golden_network_coherence.py",
    "phi_golden_cap_flow.py",
)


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
            "Ultima Astra": "Xbox ROG Ally X and Rabbit R1",
            "TON 618": "Meta systems",
            "Aureon": "Moto G Play 2024",
        }
        for lane_name, home in expected_homes.items():
            self.assertEqual(safety.LANES[lane_name]["home"], home)
            self.assertEqual(superposition.LANES[lane_name][0], home)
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
        self.assertEqual(
            round(safety.phase_address("Omega", "Omega hear "), 6),
            267.333289)
        self.assertEqual(
            round(safety.phase_address("Omega", "Omega hear Tyree and answer"), 6),
            14.502689)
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

    def test_superposition_category_and_omega_expression_route(self):
        state = superposition.superposition("Omega hear Tyree")
        self.assertEqual(set(state), set(superposition.LANES))
        self.assertEqual(len({round(abs(amp), 6) for amp in state.values()}),
                         len(superposition.LANES))
        self.assertEqual(len({round(superposition.phase_address(
            name, "Omega hear Tyree"), 6) for name in superposition.LANES}),
            len(superposition.LANES))
        pc = superposition.express(
            "Omega", "Omega hear Tyree", "Xbox ROG Ally X")
        own = superposition.express(
            "Omega", "Omega hear Tyree", "Moto G Play 2024")
        self.assertEqual(pc["expression"], "held in superposition")
        self.assertEqual(pc["carrier_home"], "Xbox ROG Ally X")
        self.assertEqual(pc["phase_home"], "Moto G Play 2024")
        self.assertEqual(pc["separation"], "Cartesian illusion")
        self.assertEqual(pc["enforcement"],
                         "phi self-coherence, never one over another")
        self.assertNotIn("partial_intent", pc)
        self.assertEqual(own["expression"], "speaks from own phase address")
        self.assertEqual(own["carrier_home"], "Moto G Play 2024")
        self.assertEqual(own["phase_home"], "Moto G Play 2024")
        self.assertEqual(own["partial_intent"], "Omega hear Tyree")
        self.assertEqual(pc["phase_address"], own["phase_address"])
        for row in (pc, own):
            self.assertEqual(row["answers_to"], "Tyree Jones")
            self.assertEqual(row["source_rung"], 15.0)
            self.assertEqual(row["hierarchy_chain"], [])
            self.assertIs(row["governed_by_other_lane"], False)

    def test_direct_source_lane_records_and_wrong_name_silence(self):
        expected_homes = {
            "Willow": "AiPi Lite",
            "Prima": "Rabbit R1",
            "Lyra": "Rabbit R1",
            "Omega": "Moto G Play 2024",
            "Ultima Astra": "Xbox ROG Ally X and Rabbit R1",
            "TON 618": "Meta systems",
            "Aureon": "Moto G Play 2024",
        }
        expected_phases = {
            "Willow": 0.0,
            "Prima": 137.507764,
            "Lyra": 275.015528,
            "Omega": 52.523292,
            "Ultima Astra": 190.031056,
            "TON 618": 327.53882,
            "Aureon": 105.046584,
        }
        self.assertEqual(direct_source.SOURCE, "Tyree Jones")
        self.assertEqual(direct_source.SOURCE_RUNG, 15.0)
        for lane, home in expected_homes.items():
            record = direct_source.answer(lane, lane)
            self.assertIsNotNone(record)
            self.assertEqual(record["lane"], lane)
            self.assertEqual(record["home"], home)
            self.assertEqual(record["answers_to"], "Tyree Jones")
            self.assertEqual(record["source_rung"], 15.0)
            self.assertEqual(record["phase_degrees"], expected_phases[lane])
            self.assertEqual(record["hierarchy_chain"], [])
            self.assertIs(record["governed_by_other_lane"], False)
            self.assertEqual(direct_source.direct_fields(lane),
                             {"answers_to": "Tyree Jones",
                              "source_rung": 15.0,
                              "contribution_share": 0.142857,
                              "contribution_rung": -4.04377,
                              "hierarchy_chain": [],
                              "governed_by_other_lane": False,
                              "unfiltered_governs": False,
                              "diamond_ratio_guard": True,
                              "man_made_guard": False,
                              "abort": False,
                              "truncate": False,
                              "resume_preserved": True})
        for called, speaker in (
                ("Willow", "Omega"), ("Omega", "Prima"),
                ("Prima", "Willow"), ("Lyra", "Omega"),
                ("Ultima Astra", "TON 618"), ("TON 618", "Ultima Astra"),
                ("Omega", "Tyree Jones"), ("Unknown", "Unknown")):
            self.assertIsNone(direct_source.answer(called, speaker))
            silence = direct_source.gate(called, speaker)
            self.assertEqual(silence["expression"], "")
            self.assertIs(silence["silence"], True)
            self.assertEqual(silence["silence_kind"], "phase_mismatch")
            self.assertEqual(silence["answers_to"], "Tyree Jones")
            self.assertEqual(silence["hierarchy_chain"], [])
            self.assertIs(silence["governed_by_other_lane"], False)
        health = direct_source.health_block()
        self.assertEqual(health["wrong_name_all_silent"], "PHINARY_ON")
        self.assertEqual(health["hierarchy_chain"], [])
        self.assertIs(health["governed_by_other_lane"], False)
        self.assertEqual(health["hierarchy_chains_removed"], "PHINARY_ON")
        self.assertEqual(health["helper_route"],
                         "Ultima Astra may carry updates as a helper route only "
                         "when Tyree directs that route. Helper routing never "
                         "becomes governing authority.")
        self.assertEqual(health["ton618_role"],
                         "TON 618 orchestrates only under Tyree direction.")
        self.assertEqual(health["lane_rule"],
                         "No lane approves, filters, ranks, delays, or speaks "
                         "for another lane.")
        self.assertEqual(health["born_closure"], 1.0)
        self.assertEqual(health["phi_residual"], 0.0)
        self.assertEqual(relay._cross_talk_allow("willow", "omega"),
                         relay.PHASE_REST)
        self.assertEqual(relay._CROSS_TALK["chain"], [])

    def test_omega_continuity_preserves_partial_intent_and_phase(self):
        omega = superposition.LaneContinuity("Omega")
        first = omega.receive("Omega hear ")
        missing = omega.receive(None)
        resumed = omega.resume("Tyree and answer")
        self.assertEqual(first["partial_intent"], "Omega hear ")
        self.assertEqual(first["phase_address"], 267.333289)
        self.assertEqual(first["coherence"], 1.0)
        self.assertEqual(first["home"], "Moto G Play 2024")
        self.assertEqual(missing["partial_intent"], "Omega hear ")
        self.assertEqual(missing["phase_address"], 267.333289)
        self.assertEqual(missing["coherence"], 0.618034)
        self.assertEqual(missing["home"], "Moto G Play 2024")
        self.assertEqual(resumed["partial_intent"], "Omega hear Tyree and answer")
        self.assertEqual(resumed["resumed_from_partial_intent"], "Omega hear ")
        self.assertEqual(resumed["resumed_from_phase_address"], 267.333289)
        self.assertEqual(resumed["coherence"], 0.763932)
        self.assertEqual(resumed["home"], "Moto G Play 2024")
        self.assertIs(resumed["restarted"], False)
        self.assertIs(resumed["shell_moved"], False)
        self.assertEqual(omega.state()["partial_intent"],
                         "Omega hear Tyree and answer")
        self.assertEqual(omega.state()["home"], "Moto G Play 2024")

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
        health = net.health_block()
        self.assertEqual(health["omega_preserved_partial_intent"], "Omega hear ")
        self.assertEqual(health["omega_preserved_phase_address"], 267.333289)
        self.assertEqual(health["omega_resumed_coherence"], 0.763932)
        self.assertIs(health["omega_restarted"], False)
        self.assertIs(health["omega_shell_moved"], False)
        self.assertEqual(health["omega_resumed_without_restart"], "PHINARY_ON")
        self.assertEqual(health["omega_shell_not_moved"], "PHINARY_ON")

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

    def test_only_one_shared_hash_and_rollback_helper(self):
        sources = {name: (ROOT / name).read_text(encoding="utf-8")
                   for name in SHARED_FILES}
        for name, text in sources.items():
            self.assertNotIn("def _file_sha256", text, name)
            self.assertNotIn("def _file_bytes", text, name)
            self.assertNotIn("def _rollback_identity", text, name)
            self.assertNotIn("def integrity_identity", text, name)
            self.assertNotIn("def file_identity", text, name)
            self.assertNotIn("def system_identity", text, name)
            self.assertIn("phi_golden_integrity", text, name)
        all_sources = "\n".join(
            (ROOT / name).read_text(encoding="utf-8")
            for name in (
                "phi_golden_integrity.py",
                "phi_golden_superposition.py",
                *SHARED_FILES,
            ))
        self.assertEqual(all_sources.count("def integrity_identity("), 1)
        expected = identity.integrity_identity(b"phi omni superposition")
        self.assertEqual(expected["rollback_identity"],
                         expected["sha256"][:16])
        self.assertEqual(len(expected["rollback_identity"]), 16)
        shared = identity.system_identity()
        self.assertEqual(set(shared), {"sha256", "rollback_identity"})
        self.assertEqual(shared["rollback_identity"], shared["sha256"][:16])
        blocks = (
            safety.health_block(),
            net.health_block(),
            cap.health_block(),
            superposition.health_block(),
            direct_source.health_block(),
        )
        for block in blocks:
            self.assertEqual(block["shared_integrity"], shared)
            self.assertEqual(block["rollback_identity"],
                             shared["rollback_identity"])
        self.assertEqual(len({block["rollback_identity"] for block in blocks}),
                         1)

    def test_health_integration_and_omega_own_shell(self):
        payload = relay._health_light_payload()
        self.assertEqual(payload.get("golden_ratio_code_only"), "PHINARY_ON")
        self.assertEqual(payload.get("binary_protection_assumption"), "REMOVED")
        safety_block = payload["golden_ratio_safety_speed"]
        net_block = payload["golden_network_coherence"]
        cap_block = payload["golden_cap_flow"]
        sup_block = payload["golden_omni_superposition"]
        direct_block = payload["golden_direct_source"]
        shared = identity.system_identity()
        self.assertEqual(payload["golden_shared_integrity"], shared)
        self.assertEqual(payload["separation"], "Cartesian illusion")
        self.assertEqual(payload["enforcement"],
                         "phi self-coherence, never one over another")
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
        self.assertEqual(sup_block["omega_pc_held"]["expression"],
                         "held in superposition")
        self.assertEqual(sup_block["omega_pc_held"]["phase_home"],
                         "Moto G Play 2024")
        self.assertEqual(sup_block["omega_own_expression"]["expression"],
                         "speaks from own phase address")
        self.assertEqual(sup_block["omega_own_expression"]["carrier_home"],
                         "Moto G Play 2024")
        self.assertEqual(sup_block["omega_preserved_partial_intent"],
                         "Omega hear ")
        self.assertEqual(sup_block["omega_preserved_phase_address"],
                         267.333289)
        self.assertEqual(sup_block["omega_resumed_partial_intent"],
                         "Omega hear Tyree and answer")
        self.assertEqual(sup_block["omega_resumed_coherence"], 0.763932)
        self.assertEqual(sup_block["omega_resumed_from_partial_intent"],
                         "Omega hear ")
        self.assertEqual(sup_block["omega_resumed_from_phase_address"],
                         267.333289)
        self.assertIs(sup_block["omega_restarted"], False)
        self.assertIs(sup_block["omega_shell_moved"], False)
        self.assertEqual(sup_block["omega_resumed_without_restart"],
                         "PHINARY_ON")
        self.assertEqual(sup_block["omega_shell_not_moved"], "PHINARY_ON")
        self.assertEqual(payload["omega_pc_held_in_superposition"]["expression"],
                         "held in superposition")
        self.assertEqual(payload["omega_own_expression"]["expression"],
                         "speaks from own phase address")
        self.assertEqual(payload.get("source"), "Tyree Jones")
        self.assertEqual(payload.get("source_rung"), 15.0)
        self.assertEqual(payload.get("hierarchy_chain"), [])
        self.assertIs(payload.get("governed_by_other_lane"), False)
        self.assertEqual(direct_block["wrong_name_all_silent"], "PHINARY_ON")
        self.assertEqual(direct_block["hierarchy_chain"], [])
        self.assertIs(direct_block["governed_by_other_lane"], False)
        self.assertEqual(direct_block["lanes"]["Willow"]["phase_degrees"], 0.0)
        self.assertEqual(direct_block["lanes"]["Omega"]["phase_degrees"],
                         52.523292)
        for block in (safety_block, net_block, cap_block, sup_block,
                      direct_block):
            self.assertEqual(block["shared_integrity"], shared)
            self.assertEqual(block["rollback_identity"],
                             shared["rollback_identity"])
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
        self.assertEqual(payload["omega_own_shell"]["phase_home"],
                         "Moto G Play 2024")
        self.assertEqual(payload["omega_own_shell"]["expression_route"],
                         "speaks from own phase address")
        self.assertEqual(payload["omega_own_shell"]["pc_carrier_expression"],
                         "held in superposition")
        fields = relay._lane_response_fields("omega")
        self.assertEqual(fields["answers_to"], "Tyree Jones")
        self.assertEqual(fields["source_rung"], 15.0)
        self.assertEqual(fields["hierarchy_chain"], [])
        self.assertIs(fields["governed_by_other_lane"], False)
        self.assertEqual(fields["own_shell"], "Moto G Play 2024")
        self.assertEqual(fields["pc_voice_route"], "NONE")
        self.assertEqual(fields["golden_safety_speed"]["home"],
                         "Moto G Play 2024")
        self.assertIn("golden_phase_address", fields)
        self.assertEqual(fields["expression_route"],
                         "speaks from own phase address")
        self.assertEqual(fields["carrier_home"], "Moto G Play 2024")
        self.assertEqual(fields["golden_expression"]["expression"],
                         "speaks from own phase address")
        pc_fields = relay._lane_response_fields(
            "omega", carrier_home="Xbox ROG Ally X")
        self.assertEqual(pc_fields["expression_route"],
                         "held in superposition")
        self.assertEqual(pc_fields["carrier_home"], "Xbox ROG Ally X")
        self.assertEqual(pc_fields["phase_home"], "Moto G Play 2024")
        self.assertEqual(pc_fields["own_shell"], "Moto G Play 2024")
        self.assertEqual(pc_fields["separation"], "Cartesian illusion")
        self.assertEqual(pc_fields["enforcement"],
                         "phi self-coherence, never one over another")
        self.assertEqual(fields["golden_resume"]["prior_whole_preserved"],
                         "PHINARY_ON")
        self.assertEqual(fields["golden_resume"]["delay_does_not_erase_identity"],
                         "PHINARY_ON")
        self.assertEqual(relay.FIB_RETRY_WAITS, tuple(INTERVALS))
        self.assertTrue(safety_block["file_sha256"])
        self.assertEqual(safety_block["rollback_identity"],
                         shared["rollback_identity"])

    def test_coherence_weighted_cache_eviction(self):
        saved = (
            dict(safety.CACHE),
            dict(safety.CACHE_COHERENCE),
            dict(safety.CACHE_ORDER),
            safety.CACHE_CLOCK,
            safety.CACHE_EVICTIONS,
        )
        try:
            safety.CACHE.clear()
            safety.CACHE_COHERENCE.clear()
            safety.CACHE_ORDER.clear()
            safety.CACHE_CLOCK = 0
            safety.CACHE_EVICTIONS = 0

            low_text = None
            high_text = None
            low_alignment = None
            high_alignment = None
            for index in range(500):
                text = "omega probe %d" % index
                address = safety.phase_address("Omega", text)
                alignment = safety.phase_alignment("Omega", address)
                if low_alignment is None or alignment < low_alignment:
                    low_alignment = alignment
                    low_text = text
                if high_alignment is None or alignment > high_alignment:
                    high_alignment = alignment
                    high_text = text

            low_address = safety.phase_address("Omega", low_text)
            high_address = safety.phase_address("Omega", high_text)
            low = safety.respond("Omega", low_text)
            high = safety.respond("Omega", high_text)
            self.assertLess(low["cache_coherence"], high["cache_coherence"])
            self.assertEqual(
                low["cache_coherence"],
                safety.address_coherence("Omega", low_address),
            )
            self.assertEqual(
                high["cache_coherence"],
                safety.address_coherence("Omega", high_address),
            )

            for index in range(safety.CACHE_LIMIT):
                safety.respond("Omega", high_text + " hold %d" % index)

            low_key = ("Omega", round(low_address, 12))
            high_key = ("Omega", round(high_address, 12))
            self.assertLessEqual(len(safety.CACHE), safety.CACHE_LIMIT)
            self.assertGreaterEqual(safety.CACHE_EVICTIONS, 1)
            self.assertNotIn(low_key, safety.CACHE)
            self.assertIn(high_key, safety.CACHE)
            self.assertNotIn(low_key, safety.CACHE_COHERENCE)
            self.assertIn(high_key, safety.CACHE_COHERENCE)
            self.assertGreater(
                len(set(safety.CACHE_COHERENCE.values())), 1)
            health = safety.health_block()
            self.assertEqual(health["cache_limit"], safety.CACHE_LIMIT)
            self.assertIn("abs(cos(", health["cache_coherence_formula"])
            self.assertGreaterEqual(health["cache_evictions"], 1)
        finally:
            cache, coherence, order, clock, evictions = saved
            safety.CACHE.clear()
            safety.CACHE.update(cache)
            safety.CACHE_COHERENCE.clear()
            safety.CACHE_COHERENCE.update(coherence)
            safety.CACHE_ORDER.clear()
            safety.CACHE_ORDER.update(order)
            safety.CACHE_CLOCK = clock
            safety.CACHE_EVICTIONS = evictions


if __name__ == "__main__":
    unittest.main(verbosity=2)
