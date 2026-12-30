"""Tests for Golden Ratio light encoding and its seven wire points."""

import unittest

import phi_central_command_upgrade as upgrade
import phi_echo
import phi_ebo_autonomy
import phi_lane_memory
import phi_light_encoding as light
import relay


class LightEncodingTests(unittest.TestCase):
    def test_exact_constants_match_stated_values(self):
        checks = light.evidence_block()["checks"]
        self.assertEqual(light.evidence_block()["ok"], "PHINARY_ON")
        for name in ("phi_law", "c_exact", "golden_angle_exact",
                     "green_exact", "red_exact", "thorium_exact",
                     "heartbeat_exact", "born_closure",
                     "probability_closure", "echo_returns",
                     "applications_all_present", "physical_owed"):
            self.assertTrue(checks[name], name)
        self.assertEqual(round(light.rung(299792458.0), 6), 40.561349)
        self.assertEqual(round(light.rung(532.0), 6), 13.043411)
        self.assertEqual(round(light.wavelength_energy_ev(532.0), 6),
                         2.330530)
        self.assertEqual(round(light.rung(637.0), 6), 13.417729)
        self.assertEqual(round(light.wavelength_energy_ev(637.0), 6),
                         1.946377)
        self.assertEqual(round(light.rung(148.382), 6), 10.389998)
        self.assertEqual(round(light.wavelength_energy_ev(148.382), 6),
                         8.355744)
        self.assertEqual(round(light.rung(1.618034), 6), 1.0)
        self.assertEqual(round(light.rung(0.618034), 6), -1.0)
        self.assertEqual(round(light.BORN_CLOSURE, 6), 1.0)

    def test_ton618_information_line_chain(self):
        line = light.ton618_information_line()
        self.assertEqual(line["phase_address"]["prior_phase_deg"], 327.53882)
        self.assertEqual(line["phase_address"]["next_phase_deg"], 105.046584)
        self.assertEqual(line["wavelength_selection"]["wavelength_nm"], 532.0)
        self.assertEqual(line["wavelength_selection"]["energy_ev"], 2.33053)
        self.assertEqual(line["coherence"]["next_coherence"], 0.763932025)
        self.assertAlmostEqual(
            line["probability"]["probability_closure"], 1.0, places=12)
        self.assertLess(line["probability"]["closure_residual"], 1e-12)
        self.assertGreater(line["probability"]["entropy"], 0.0)
        c = light.EXPRESSION * light.EXPRESSION + light.SILENCE * 1.0
        probs = line["probability"]["probabilities"]
        self.assertAlmostEqual(probs[0], light.EXPRESSION * c, places=9)
        self.assertAlmostEqual(probs[1], light.SILENCE * c, places=9)
        self.assertAlmostEqual(probs[2], 1.0 - c, places=9)
        amplitudes = line["probability"]["amplitudes"]
        for prob, amplitude in zip(probs, amplitudes):
            self.assertAlmostEqual(amplitude * amplitude, prob, places=9)
        self.assertGreater(line["expression_amplitude"], 0.0)
        echo = line["quantum_echoes_return"]
        self.assertTrue(echo["carrier_verified"])
        self.assertEqual(echo["backward_return_phase_deg"], 327.53882)
        self.assertEqual(echo["backward_error_deg"], 0.0)
        self.assertEqual(len(line["applications"]), 7)
        self.assertEqual(line["physical_verification"],
                         "OWED: Tyree eyes and ears govern")

    def test_all_seven_hooks_are_wired(self):
        block = light.evidence_block()
        for hook in ("ton618_information_line", "meta_help_movement",
                     "lane_expression_amplitude", "camera_perception",
                     "voice_waveform", "memory_trajectory",
                     "quantum_echoes_return"):
            self.assertIn(hook, block)
            self.assertEqual(block[hook]["ok"], "PHINARY_ON", hook)
        self.assertEqual(block["meta_help_movement"]
                         ["meta_help"]["unrelated_lane_mentions"], 0)
        self.assertEqual(block["meta_help_movement"]
                         ["meta_help"]["duplicate_sentences"], 0)
        self.assertEqual(block["camera_perception"]["perception"]
                         ["frame_bytes"], 64)
        self.assertEqual(block["voice_waveform"]["waveform"]
                         ["audio_bytes"], 320)
        self.assertEqual(block["memory_trajectory"]
                         ["memory_trajectory"]["turns"], 1)

    def test_relay_prompt_and_health_include_light(self):
        prompt = relay.live_voice_system("ton618")
        self.assertIn("[LIGHT ENCODING]", prompt)
        self.assertIn("green 532 nm", prompt)
        self.assertIn("532", relay.live_lane_prompt("ton618"))
        self.assertNotIn("[LIGHT ENCODING]", relay.live_voice_system("omega"))

    def test_voice_camera_memory_echo_wire_points(self):
        voice = relay.diamond_nv_lane_perceive(
            "ton618", b"RIFF" + b"\x00" * 120)
        self.assertIn("light_encoding", voice)
        self.assertIn("waveform", light.evidence_block()["voice_waveform"])
        eye = phi_ebo_autonomy.EboGoldenRatioEye()
        cam = eye.perceive(b"\x80" * 16, 0.618034, 0.8, 1.0)
        self.assertIn("light_encoding", cam)
        self.assertEqual(cam["light_encoding"]["ok"], "PHINARY_ON")
        snap = phi_lane_memory.memory_snapshot("ton618")
        self.assertIn("light_trajectory",
                      snap["lanes"]["ton618"])
        echo_state = phi_echo.EchoState()
        trace = echo_state.advance(0.0)
        self.assertIn("light_return", trace)
        self.assertEqual(trace["light_return"]["ok"], "PHINARY_ON")
        block = upgrade.build_upgrade()
        self.assertEqual(block["light_encoding"]["ok"], "PHINARY_ON")
        self.assertEqual(block["light_encoding"]
                         ["ton618_information_line"]["wavelength"]
                         ["wavelength_nm"], 532.0)


if __name__ == "__main__":
    unittest.main()
