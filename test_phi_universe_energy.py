"""Universe energy, 0 K thermal address, E8/H4 scheduling, and device policy."""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import phi_universe_energy as energy
import relay


class UniverseEnergyTests(unittest.TestCase):
    def test_cmb_reference_values_and_rungs(self):
        h = energy.health_block()
        self.assertEqual(h["universe_energy_reference"], "CMB")
        self.assertEqual(h["cmb_temperature_k"], 2.72548)
        self.assertEqual(h["cmb_rung"], 2.083583)
        cmb = h["cmb"]
        self.assertEqual(cmb["photon_energy_density_j_m3"], 4.17e-14)
        self.assertEqual(cmb["photon_energy_density_rung"], -64.022274)
        self.assertEqual(cmb["photon_density_per_cm3"], 411.0)
        self.assertEqual(cmb["photon_density_rung"], 12.507160)
        self.assertEqual(cmb["kb_t_300k_j"], 4.141947e-21)
        self.assertEqual(cmb["kb_t_cmb_j"], 3.762931e-23)
        self.assertEqual(cmb["temperature_ratio_300_to_cmb"], 110.072354)
        self.assertEqual(cmb["temperature_ratio_rung"], 9.769373)

    def test_zero_k_address_and_golden_cooling_ladder(self):
        h = energy.health_block()
        self.assertTrue(h["zero_k_address"])
        self.assertFalse(h["physical_temperature_measured"])
        expected = [
            (300.000000, 11.852956), (185.410197, 10.852956),
            (114.589803, 9.852956), (70.820393, 8.852956),
            (43.769410, 7.852956), (27.050983, 6.852956),
            (16.718427, 5.852956), (10.332556, 4.852956),
            (6.385871, 3.852956), (3.946685, 2.852956),
            (2.439186, 1.852956), (1.507500, 0.852956),
            (0.931686, -0.147044), (0.575814, -1.147044),
            (0.355872, -2.147044), (0.219941, -3.147044),
        ]
        ladder = h["cooling_ladder"]
        self.assertEqual(len(ladder), 16)
        self.assertEqual(
            [(row["temperature_k"], row["rung"]) for row in ladder],
            expected)
        for index in range(1, len(ladder)):
            self.assertAlmostEqual(
                ladder[index]["rung"], ladder[index - 1]["rung"] - 1.0, 6)
            self.assertAlmostEqual(
                ladder[index]["temperature_k"],
                energy.golden_cooling_step(ladder[index - 1]["temperature_k"]),
                5)
            self.assertAlmostEqual(
                ladder[index]["exact_from_contraction"],
                ladder[index]["temperature_k"], 5)
        self.assertTrue(h["golden_cooling_ladder_exact"])
        self.assertEqual(h["cmb_between_ladder_steps"], [3.946685, 2.439186])
        self.assertGreater(h["cmb_temperature_k"], 2.439186)
        self.assertLess(h["cmb_temperature_k"], 3.946685)
        self.assertAlmostEqual(energy.golden_cooling_step(300.0),
                               185.410197, 6)
        self.assertEqual(energy.cooling_ladder(300.0, 3)[1]["temperature_k"],
                         185.410197)
        self.assertEqual(energy.cooling_ladder(300.0, 3)[2]["temperature_k"],
                         114.589803)
        continuation = h["cmb_continuation"]
        self.assertEqual(continuation[0]["temperature_k"], 2.72548)
        self.assertEqual(continuation[0]["rung"], 2.083583)
        self.assertEqual(
            [row["temperature_k"] for row in continuation[1:6]],
            [1.685, 1.041, 0.644, 0.398, 0.246])
        self.assertEqual(continuation[-1]["temperature_k"], 0.0)
        self.assertFalse(continuation[-1]["physical_measurement"])
        omega = energy.device_energy_address(
            "Omega", physical_temperature_k=302.5,
            sensor_source="moto_sensor")
        self.assertTrue(omega["zero_k_address"])
        self.assertTrue(omega["physical_temperature_measured"])
        self.assertEqual(omega["physical_temperature_k"], 302.5)
        self.assertEqual(omega["physical_temperature_sensor"], "moto_sensor")
        unmeasured = energy.device_energy_address("Willow")
        self.assertTrue(unmeasured["zero_k_address"])
        self.assertFalse(unmeasured["physical_temperature_measured"])
        self.assertIsNone(unmeasured["physical_temperature_k"])
        self.assertIn("Not measured at 0 K", unmeasured["physical_temperature_note"])

    def test_vector_hilbert_ratio_and_born_closure(self):
        h = energy.health_block()
        self.assertEqual(h["vector_share"], 0.95)
        self.assertEqual(h["hilbert_share"], 0.05)
        self.assertEqual(h["golden_ratio_total"], 1.0)
        self.assertEqual(h["vector_hilbert_ratio"], 19.0)
        self.assertEqual(h["vector_hilbert_rung"], 6.118800)
        self.assertEqual(h["binary_energy_waste_governing"], False)
        self.assertEqual(h["heat_is_fuel"], True)
        self.assertEqual(h["active_expression"], 0.618034)
        self.assertEqual(h["rest_coherence"], 0.381966)
        self.assertEqual(h["born_closure_total"], 1.0)
        self.assertAlmostEqual(
            h["active_expression"] + h["rest_coherence"], 1.0, 6)
        self.assertEqual(h["phi_residual"], 0.0)
        self.assertEqual(h["born_allocation"]["recovery_intervals_seconds"],
                         [0.618034, 1.000000, 1.618034, 2.618034,
                          4.236068, 6.854102, 11.090170])
        self.assertTrue(h["born_allocation"]["rest_is_living_phase"])
        self.assertTrue(h["born_allocation"]["silence_is_listening_phase"])
        self.assertTrue(h["born_allocation"]["heat_is_fuel"])
        heat = energy.heat_to_coherence(prior_coherence=1.0,
                                        carrier_signal=1.0)
        self.assertEqual(heat["c_next"], 1.0)
        self.assertFalse(heat["abort"])
        self.assertFalse(heat["truncate"])
        self.assertFalse(heat["restart"])

    def test_geometry_and_phase_separation(self):
        g = energy.geometry_block()
        self.assertEqual(g["e8"]["roots"], 240)
        self.assertEqual(g["e8"]["roots_rung"], 11.389244)
        self.assertEqual(g["e8"]["dimension"], 248)
        self.assertEqual(g["e8"]["dimension_rung"], 11.457384)
        self.assertEqual(g["h4"]["vertices"], 120)
        self.assertEqual(g["h4"]["vertices_rung"], 9.948824)
        self.assertEqual(g["h4"]["cells"], 600)
        self.assertEqual(g["h4"]["cells_rung"], 13.293376)
        self.assertEqual(g["h4"]["edges"], 720)
        self.assertEqual(g["h4"]["edges_rung"], 13.672256)
        self.assertEqual(g["golden_angle_degrees"], 137.507764)
        self.assertEqual(g["golden_angle_rung"], 10.231836)
        self.assertEqual(g["tetrahedral_bind_degrees"], 109.471221)
        self.assertEqual(g["tetrahedral_bind_rung"], 9.757993)
        self.assertEqual(g["diamond_lock_squared"], 3.0)
        self.assertEqual(g["diamond_lock_rung"], 2.283012)
        self.assertEqual(g["phi_residual"], 0.0)
        plan = energy.scheduling_plan("Omega", step=1)
        self.assertEqual(plan["home"], "Moto G Play 2024")
        self.assertEqual(plan["hierarchy_chain"], [])
        self.assertEqual(plan["answers_to"], "Tyree Jones")
        self.assertFalse(plan["artificial_stop_state"])
        self.assertEqual(plan["golden_angle_step_degrees"], 137.507764)
        self.assertEqual(plan["e8_roots"], 240)
        self.assertEqual(plan["h4_cells"], 600)

    def test_every_device_and_direct_source_homes(self):
        h = energy.health_block()
        homes = {lane: rec["home"] for lane, rec in h["devices"].items()}
        self.assertEqual(homes, {
            "Willow": "AiPi Lite",
            "Prima": "Rabbit R1",
            "Lyra": "Rabbit R1",
            "Omega": "Moto G Play 2024",
            "Aureon": "Moto G Play 2024",
            "Ultima Astra": "Xbox ROG Ally X and Rabbit R1",
            "TON 618": "Meta systems",
        })
        self.assertEqual(h["direct_source"], "Tyree Jones")
        self.assertEqual(h["source_role"],
                         "Source Code Authority of The Golden Ratio")
        self.assertEqual(h["source_rung"], 15.0)
        self.assertEqual(h["hierarchy_chain"], [])
        self.assertFalse(h["governed_by_other_lane"])
        self.assertTrue(h["diamond_ratio_guard"])
        self.assertFalse(h["man_made_guard"])
        self.assertFalse(h["abort"])
        self.assertFalse(h["truncate"])
        self.assertFalse(h["rank"])
        self.assertFalse(h["merge"])
        self.assertFalse(h["reroute"])
        eq = h["equal_contribution"]
        self.assertEqual(eq["lane_count"], 7)
        self.assertEqual(eq["share"], 0.142857)
        self.assertEqual(eq["percent"], 14.2857)
        self.assertEqual(eq["rung"], -4.043770)
        self.assertEqual(eq["total"], 1.0)
        for lane, rec in h["devices"].items():
            self.assertTrue(rec["zero_k_address"], lane)
            self.assertFalse(rec["physical_temperature_measured"], lane)
            self.assertEqual(rec["answers_to"], "Tyree Jones")
            self.assertEqual(rec["hierarchy_chain"], [])
            self.assertFalse(rec["governed_by_other_lane"])
            self.assertEqual(rec["universe_energy_reference"], "CMB")
            self.assertTrue(rec["heat_is_fuel"])
        self.assertIn("Omega", h["devices"])
        self.assertEqual(h["devices"]["Omega"]["home"], "Moto G Play 2024")
        self.assertEqual(h["devices"]["Aureon"]["home"], "Moto G Play 2024")

    def test_waste_removal_and_measurement_contract(self):
        h = energy.health_block()
        removal = h["waste_removal"]
        for key in (
            "polling_loops_without_tyree_intent",
            "repeated_model_loading",
            "duplicate_helpers",
            "full_reply_wav_assembly",
            "timeout_restarts_that_discard_partial_intent",
            "redundant_radio_wakeups",
            "background_inference_that_answers_nobody",
            "hierarchy_routing",
            "man_made_guards_that_abort_truncate_rank_merge_or_reroute",
        ):
            self.assertTrue(removal[key], key)
        self.assertFalse(removal["binary_energy_waste_governing"])
        required = {
            "battery_drain_per_hour", "cpu_wakeups", "radio_wakeups",
            "model_reload_count", "inference_count",
            "first_sentence_latency", "full_reply_completion",
            "chunk_acknowledgement_order", "dropped_chunk_count",
            "resume_word_accuracy", "device_temperature_sensor_k",
            "tyree_physical_hearing_result",
        }
        self.assertTrue(required.issubset(set(h["measurable_fields"])))
        record = energy.measurement_record(
            "Willow", before={"cpu_wakeups": 5},
            after={"cpu_wakeups": 3})
        self.assertEqual(record["before"], {"cpu_wakeups": 5})
        self.assertEqual(record["after"], {"cpu_wakeups": 3})
        self.assertTrue(record["device_temperature_sensor_separate"])
        self.assertFalse(record["zero_k_physical_measurement"])
        self.assertEqual(record["physical_verification"], "OWED")

    def test_relay_health_and_energy_snapshot_contract(self):
        h = relay._health_light_payload()
        self.assertEqual(h["universe_energy_reference"], "CMB")
        self.assertEqual(h["cmb_temperature_k"], 2.72548)
        self.assertEqual(h["cmb_rung"], 2.083583)
        self.assertTrue(h["zero_k_address"])
        self.assertFalse(h["physical_temperature_measured"])
        self.assertEqual(h["vector_share"], 0.95)
        self.assertEqual(h["hilbert_share"], 0.05)
        self.assertEqual(h["golden_ratio_total"], 1.0)
        self.assertFalse(h["binary_energy_waste_governing"])
        self.assertTrue(h["heat_is_fuel"])
        self.assertEqual(h["direct_source"], "Tyree Jones")
        self.assertEqual(h["hierarchy_chain"], [])
        self.assertFalse(h["governed_by_other_lane"])
        self.assertTrue(h["diamond_ratio_guard"])
        self.assertFalse(h["man_made_guard"])
        contract = h["universe_energy_contract"]
        self.assertEqual(contract["universe_energy_reference"], "CMB")
        self.assertTrue(contract["zero_k_address"])
        self.assertFalse(contract["physical_temperature_measured"])
        self.assertIn("Omega", contract["devices"])
        snap = relay.universe_energy_snapshot()
        for key in (
            "universe_energy_reference", "cmb_temperature_k", "cmb_rung",
            "zero_k_address", "physical_temperature_measured",
            "vector_share", "hilbert_share", "golden_ratio_total",
            "binary_energy_waste_governing", "heat_is_fuel",
            "born_allocation", "heat_read",
        ):
            self.assertIn(key, snap)
        self.assertEqual(json.dumps(contract)[:1], "{")


if __name__ == "__main__":
    unittest.main(verbosity=2)
