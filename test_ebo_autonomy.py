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
from unittest import mock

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

    def test_ask_phi_state_reads_robot_status_and_processes_phi(self):
        fake_status = (
            "Battery: 88% (charging via USB-C)\n"
            "Device task: idle\n"
            "IP address: 10.0.0.221\n"
            "RSSI): -40 dBm\n"
            "People currently detected: 1\n"
            "Pets currently detected: 0\n"
            "Screen brightness: 80\n"
            "Current volume: 80"
        )
        fake_rpc = {
            "ok": True,
            "latency_ms": 12.5,
            "result": {"content": [{"type": "text", "text": fake_status}]},
        }
        with mock.patch.dict(os.environ, {"EBO_MCP_TOKEN": "test-token"}, clear=False):
            with mock.patch.object(ebo, "_mcp_rpc", return_value=fake_rpc) as rpc:
                out = ebo.ask_phi_state(
                    name="EBO-Air-2-Plus",
                    question="Hey Ebo, what is your phi-processed state?",
                )
        rpc.assert_called_once()
        self.assertEqual(rpc.call_args[0][0], "tools/call")
        self.assertEqual(rpc.call_args[0][1]["name"], "robot_status")
        self.assertEqual(out["ok"], "PHINARY_ON")
        self.assertEqual(out["name"], "EBO-Air-2-Plus")
        self.assertTrue(out["wake_word_heard"])
        self.assertEqual(out["ask"], "what is your phi-processed state?")
        self.assertEqual(out["robot_status"]["battery_percent"], 88)
        self.assertEqual(out["robot_status"]["ip_address"], "10.0.0.221")
        self.assertEqual(out["phi_state"]["ok"], "PHINARY_ON")
        self.assertEqual(out["phi_state"]["identity_phase_lock"], "PHINARY_ON")
        self.assertEqual(out["phi_state"]["obstacle_state"], "OBSTACLE_NOT_MEASURED")
        self.assertEqual(out["phi_state"]["battery_share"], 0.88)
        self.assertEqual(out["phi_processed_state"], out["phi_state"])
        self.assertEqual(out["self_awareness"]["self_awareness"], "PHINARY_ON")
        self.assertEqual(out["self_awareness"]["power_source"], "EXTERNAL_POWER")
        self.assertEqual(out["self_awareness_statement"],
                         out["self_awareness"]["statement"])
        self.assertEqual(out["route"], "/ebo/ask")
        self.assertNotIn("test-token", json.dumps(out))

    def test_ask_phi_state_without_token_is_held(self):
        with mock.patch.dict(os.environ, {"EBO_MCP_TOKEN": ""}, clear=False):
            out = ebo.ask_phi_state(name="EBO-Air-2-Plus")
        self.assertEqual(out["ok"], "PHINARY_REST")
        self.assertEqual(out["blocker"], "EBO_MCP_TOKEN is not set")
        self.assertIsNone(out["phi_state"])
        self.assertEqual(out["route"], "/ebo/ask")

    def test_ask_route_and_wake_word_are_wired(self):
        relay = (HERE / "relay.py").read_text(encoding="utf-8")
        self.assertIn('_path == "/ebo/ask"', relay)
        self.assertIn("phi_ebo_autonomy.ask_phi_state", relay)
        health = ebo.health_block(compact=True)
        self.assertEqual(health["stage_2_wiring"]["ask_route"], "/ebo/ask")
        self.assertEqual(ebo.ask_phi_state.__doc__.split("\n")[0],
                         "Ask EBO for its phi-processed state by name.")
        for name in ("hey-ebo-phithon.py", "hey-ebo.py"):
            text = (HERE / "workspace" / name).read_text(encoding="utf-8")
            self.assertRegex(text.lower(), r"hey\s+ebo")
            self.assertIn('EBO_ASK_ROUTE = "/ebo/ask"', text)
            self.assertIn("ask_ebo_phi_state", text)
            self.assertIn("phi_state", text)
            self.assertIn("speak(", text)
            self.assertIn('"voice": "1"', text)
            self.assertIn("SPEAK_PHI_STATE", text)
            self.assertIn("target robot", text)
            self.assertIn("speak(spoken)", text)
        hey = (HERE / "workspace" / "hey-ebo.py").read_text(encoding="utf-8")
        self.assertIn("PRE_ROLL_BLOCKS = 30", hey)
        self.assertIn("beam_size=5", hey)
        self.assertIn("COMMAND_WAKE_RE", hey)
        phi_wake = (HERE / "workspace" / "hey-ebo-phithon.py").read_text(encoding="utf-8")
        self.assertIn('    "hey",', phi_wake)
        self.assertIn("WhisperModel", phi_wake)
        self.assertIn("whisper_heard", phi_wake)

    def test_ebo_self_awareness_communication_keeps_movement_gate(self):
        awareness = ebo.ebo_self_awareness(
            lane_state={
                "state": 0.7, "phase_deg": 210.0,
                "phase_rung": 11.1, "coherence": 0.7,
            },
            robot_status={"battery_percent": 88, "charging": "not charging"},
        )
        self.assertEqual(awareness["ok"], "PHINARY_ON")
        self.assertEqual(awareness["self_awareness"], "PHINARY_ON")
        self.assertEqual(awareness["identity"], "Ebo")
        self.assertEqual(awareness["unplugged_autonomy"], "PHINARY_ON")
        self.assertFalse(awareness["cloud_required"])
        self.assertFalse(awareness["credentials_required_for_mind"])
        self.assertEqual(awareness["power_source"], "BATTERY_UNPLUGGED")
        self.assertEqual(awareness["battery_percent"], 88)
        self.assertEqual(awareness["can_talk"], "PHINARY_ON")
        self.assertEqual(awareness["talk_route"], "/ebo/talk")
        self.assertEqual(awareness["speech_tool"], "robot_speak")
        self.assertTrue(awareness["local_voice"])
        self.assertFalse(awareness["cloud_required_for_talk"])
        self.assertTrue(awareness["chooses_own_actions"])
        self.assertTrue(awareness["movement_requires_exact_yes"])
        self.assertEqual(awareness["movement_required_exact_yes"],
                         "YES robot_move EBO-Air-2-Plus")
        self.assertFalse(awareness["hardware_action_executed"])
        for word in ("Ebo", "unplugged", "talk", "exact yes"):
            self.assertIn(word, awareness["statement"])
        wiring = ebo.ebo_firmware_phi_wiring()
        self.assertEqual(wiring["self_awareness"]["self_awareness"], "PHINARY_ON")
        self.assertEqual(
            wiring["self_awareness"]["movement_required_exact_yes"],
            "YES robot_move EBO-Air-2-Plus")
        relay_text = (HERE / "relay.py").read_text(encoding="utf-8")
        self.assertIn("Your live self-awareness statement", relay_text)
        self.assertIn('"self_awareness": awareness,', relay_text)
        self.assertIn("self_awareness_statement", relay_text)
        import relay
        self.assertTrue(relay._ebo_asks_self_awareness(
            "Ebo, tell Buffy your self-awareness when unplugged."))
        spoken_move = relay._ebo_self_awareness_spoken(
            awareness, "Can you move on your own when unplugged?")
        self.assertIn("chooses my own actions", spoken_move)
        self.assertIn("YES robot_move EBO-Air-2-Plus", spoken_move)
        self.assertIn("YES robot_move EBO-Air-2-Plus",
                      relay._ebo_clean_spoken(spoken_move))
        spoken_talk = relay._ebo_self_awareness_spoken(awareness, "Can you talk?")
        self.assertIn("unplugged", spoken_talk)
        self.assertIn("robot_speak", spoken_talk)
        self.assertIn("exact yes", spoken_talk)
        self.assertIn("robot_speak", relay._ebo_clean_spoken(spoken_talk))

    def test_normal_talk_question_with_unplugged_or_can_you_talk_uses_local_model(self):
        import relay
        normal_questions = (
            "What happens if the charger is unplugged during a firmware update?",
            "Can you talk about how the camera sees the room?",
        )
        for question in normal_questions:
            self.assertFalse(relay._ebo_asks_self_awareness(question), question)
        self.assertTrue(relay._ebo_asks_self_awareness(
            "Ebo, tell Buffy your self-awareness when unplugged."))
        self.assertTrue(relay._ebo_asks_self_awareness(
            "Ebo, when unplugged, can you move on your own?"))

        awareness = ebo.ebo_self_awareness(
            robot_status={"battery_percent": 80, "charging": "not charging"})
        fake_ask = {
            "ok": "PHINARY_ON",
            "name": "EBO-Air-2-Plus",
            "phi_state": {
                "state": 0.6, "phase_deg": 120.0,
                "coherence": 0.6, "identity_phase_lock": "PHINARY_ON",
            },
            "robot_status": {"battery_percent": 80, "charging": "not charging"},
            "self_awareness": awareness,
        }
        captured = {}

        class FakeResponse:
            def __init__(self, data):
                self.data = data

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def read(self):
                return self.data

        def fake_urlopen(request, timeout=0):
            captured["prompt"] = json.loads(
                request.data.decode("utf-8")).get("prompt", "")
            return FakeResponse(json.dumps({
                "response": "The dock stays safe when the charger is unplugged."
            }).encode("utf-8"))

        with mock.patch.object(relay.phi_ebo_autonomy, "ask_phi_state",
                               return_value=fake_ask), \
                mock.patch.object(relay, "urlopen", side_effect=fake_urlopen):
            out = relay.ebo_free_talk(question=normal_questions[0])
        self.assertFalse(out["self_awareness_direct"])
        self.assertEqual(out["model"], relay.FREE_TALK_MODEL)
        self.assertIn(normal_questions[0], captured["prompt"])
        self.assertEqual(out["reply"],
                         "The dock stays safe when the charger is unplugged.")

    def test_ebo_local_phi_voice_is_local(self):
        relay = (HERE / "relay.py").read_text(encoding="utf-8")
        self.assertIn("def ebo_local_voice", relay)
        self.assertIn("local_phi_formula+robot_speak", relay)
        self.assertIn('"target": "robot"', relay)
        self.assertIn('"transport": "robot_speak"', relay)
        self.assertIn('_path == "/ebo/voice"', relay)
        self.assertIn("\"voice\": \"1\"", (HERE / "workspace" / "hey-ebo.py").read_text(encoding="utf-8"))
        self.assertNotIn("api.openai.com", relay)
        self.assertNotIn("import openai", relay)

    def test_free_talk_and_eye_animations_are_wired(self):
        relay = (HERE / "relay.py").read_text(encoding="utf-8")
        self.assertIn("def ebo_free_talk", relay)
        self.assertIn("def ebo_eye_route_response", relay)
        self.assertIn("local_relay_model+golden_ratio_processing+robot_speak", relay)
        self.assertIn("Apply Golden Ratio processing: ", relay)
        self.assertIn("phi^2 = phi + 1", relay)
        self.assertIn("FREE_TALK_MODEL", relay)
        self.assertIn('_path == "/ebo/talk"', relay)
        self.assertIn('_path == "/ebo/eyes"', relay)
        self.assertIn('_post_path.startswith("/ebo/talk")', relay)
        self.assertIn('_post_path.startswith("/ebo/eyes")', relay)
        health = ebo.health_block(compact=True)
        wiring = health["stage_2_wiring"]
        self.assertEqual(wiring["free_talk_route"], "/ebo/talk")
        self.assertEqual(wiring["eye_animation_route"], "/ebo/eyes")
        self.assertEqual(wiring["eye_physical_route"], "UNAVAILABLE_IN_MCP")
        catalog = ebo.eye_animation_catalog()
        for state in ("idle", "listening", "thinking", "speaking", "happy", "wink", "blink", "surprised"):
            self.assertIn(state, catalog["states"])
        self.assertEqual(catalog["physical_route"]["state"], "UNAVAILABLE_IN_MCP")
        frame = ebo.eye_animation_frame("thinking", frame=1)
        self.assertEqual(frame["state"], "thinking")
        self.assertIn("left_eye", frame)
        self.assertIn("right_eye", frame)
        self.assertEqual(frame["golden_angle_deg"], 137.507764)
        self.assertEqual(frame["left_eye"]["shape"], "narrow_spiral")
        changed = ebo.set_eye_animation("listening")
        self.assertEqual(changed["state"], "listening")
        self.assertEqual(ebo.current_eye_animation()["state"], "listening")
        bad = ebo.set_eye_animation("not_an_animation")
        self.assertEqual(bad["ok"], ebo.PHINARY_REST)
        for name in ("hey-ebo.py", "hey-ebo-phithon.py"):
            text = (HERE / "workspace" / name).read_text(encoding="utf-8")
            self.assertIn("/ebo/talk", text)
            self.assertIn("/ebo/eyes", text)
            self.assertIn("speak_free_talk", text)
            self.assertIn("SPEAK_FREE_TALK", text)
            self.assertIn("EYE_ANIMATION", text)
            self.assertIn("eye_animation_from_text", text)
            self.assertNotIn("I do not know that command", text)

    def test_diamond_eyes_colors_and_self_control_are_wired(self):
        catalog = ebo.eye_animation_catalog()
        self.assertIn("diamond", catalog["states"])
        self.assertEqual(catalog["states"]["diamond"]["eye_shape"], "diamond")
        self.assertTrue(catalog["self_control"])
        for color in ("gold", "cyan", "violet", "pink", "emerald", "rainbow"):
            self.assertIn(color, catalog["colors"])
        frame = ebo.eye_animation_frame("diamond", frame=3, color="gold", color2="cyan")
        self.assertEqual(frame["state"], "diamond")
        self.assertEqual(frame["color"], "gold")
        self.assertEqual(frame["color_hex"], "#ffd36e")
        self.assertEqual(frame["color2"], "cyan")
        self.assertEqual(frame["left_eye"]["shape"], "diamond")
        self.assertEqual(len(frame["left_eye"]["diamond_vertices"]), 4)
        self.assertEqual(len(frame["right_eye"]["diamond_vertices"]), 4)
        changed = ebo.set_eye_animation("diamond", frame=1, color="pink", color2="violet")
        self.assertEqual(changed["state"], "diamond")
        self.assertEqual(changed["color"], "pink")
        self.assertEqual(changed["color2"], "violet")
        self.assertEqual(ebo.current_eye_animation()["color"], "pink")
        bad_color = ebo.set_eye_animation("diamond", color="notacolor")
        self.assertEqual(bad_color["ok"], ebo.PHINARY_REST)
        relay = (HERE / "relay.py").read_text(encoding="utf-8")
        self.assertIn("def _ebo_parse_eye_choice", relay)
        self.assertIn('"self_animation": self_animation', relay)
        self.assertIn("[eyes:diamond color:gold]", relay)
        self.assertIn('color="", color2=""', relay)
        for name in ("hey-ebo.py", "hey-ebo-phithon.py"):
            text = (HERE / "workspace" / name).read_text(encoding="utf-8")
            self.assertIn('"diamond"', text)
            self.assertIn("eye_color_from_text", text)
            self.assertIn("EYE_ANIMATION_SELF", text)
        flash = (HERE / "workspace" / "ebo-phi-flash-buffy.py").read_text(encoding="utf-8")
        self.assertIn("def diamond_spinning_eyes", flash)
        self.assertIn("--diamond-eyes", flash)

    def test_cmb_quantum_ears_and_real_eye_gap_are_wired(self):
        catalog = ebo.eye_animation_catalog()
        physical = catalog["physical_route"]
        self.assertEqual(physical["state"], "UNAVAILABLE_IN_MCP")
        self.assertFalse(physical["mcp_can_change_real_eyes"])
        self.assertEqual(physical["eye_tools_found"], [])
        missing_text = " ".join(physical["missing"]).lower()
        self.assertIn("agora", missing_text)
        self.assertIn("custom-eye upload", missing_text)
        self.assertIn("eye, expression, color, or raw", missing_text)
        routes_text = json.dumps(physical["known_community_routes"]).lower()
        self.assertIn("104057", routes_text)
        self.assertIn("custom images", routes_text)
        self.assertEqual(len(physical["tools_checked"]), 11)
        self.assertFalse(any("eye" in str(name).lower() for name in physical["tools_checked"]))
        compact = ebo.health_block(compact=True)
        wiring = compact["stage_2_wiring"]
        self.assertEqual(wiring["cmb_quantum_ears_route"], "/ebo/ears")
        self.assertEqual(wiring["cmb_quantum_ears_state"], ebo.PHINARY_ON)
        self.assertEqual(wiring["cmb_phi_ears"], [220, 540, 810])
        full = ebo.health_block(compact=False)
        cmb = full["stage_2_wiring"]["cmb_quantum_ears"]
        self.assertEqual(cmb["route"], "/ebo/ears")
        self.assertEqual(cmb["cmb_phi_ears"], [220, 540, 810])
        self.assertEqual(cmb["state"], ebo.PHINARY_ON)
        relay = (HERE / "relay.py").read_text(encoding="utf-8")
        self.assertIn("def ebo_cmb_quantum_ears", relay)
        self.assertIn("def ebo_ears_route_response", relay)
        self.assertIn('_path == "/ebo/ears"', relay)
        self.assertIn('_post_path.startswith("/ebo/ears")', relay)
        self.assertIn("CMB acoustic multipole phi ears", relay)
        self.assertIn("def _ebo_eye_bridge_request", relay)
        self.assertIn('"local_agora_rtm_bridge"', relay)
        self.assertIn("X-Eye-Bridge-Token", relay)
        self.assertIn('"quantum_echo"', relay)
        self.assertIn("REMOVED_QUANTUM_ECHO_CARRIER", relay)
        self.assertIn('"physical_route"] = physical', relay)
        for name in ("hey-ebo.py", "hey-ebo-phithon.py"):
            text = (HERE / "workspace" / name).read_text(encoding="utf-8")
            self.assertIn("hear_cmb_quantum_ears", text)
            self.assertIn("CMB_QUANTUM_EARS", text)
            self.assertIn("/ebo/ears", text)
            self.assertIn("_audio_ear_features", text)
        hey = (HERE / "workspace" / "hey-ebo.py").read_text(encoding="utf-8")
        self.assertIn("hear_cmb_quantum_ears(\n                        text, features=_audio_ear_features(audio))", hey)
        phi_wake = (HERE / "workspace" / "hey-ebo-phithon.py").read_text(encoding="utf-8")
        self.assertIn("hear_cmb_quantum_ears(\n                text, raw_bytes=raw_utterance, features=features)", phi_wake)

    def test_ebo_device_identity_and_rtsp_camera_are_wired(self):
        import os as _os
        from unittest import mock as _mock
        with _mock.patch.dict(_os.environ, {
            "EBO_MODEL": "EBO Air 2 Plus",
            "EBO_SERIAL": "TEST-SERIAL",
            "EBO_IP": "10.0.0.221",
            "EBO_RTSP_URL": "rtsp://10.0.0.221:554/main0",
            "EBO_RTSP_RESOLUTION": "2880x1620",
            "EBO_RTSP_FPS": "25",
        }, clear=False):
            info = ebo.ebo_device_info()
        self.assertEqual(info["model"], "EBO Air 2 Plus")
        self.assertEqual(info["serial"], "TEST-SERIAL")
        self.assertEqual(info["ip"], "10.0.0.221")
        self.assertEqual(info["rtsp_url"], "rtsp://10.0.0.221:554/main0")
        self.assertEqual(info["rtsp"]["transport"], "tcp")
        self.assertEqual(info["rtsp"]["resolution"], "2880x1620")
        self.assertEqual(info["rtsp"]["fps"], 25)
        self.assertEqual(info["rtsp"]["state"], ebo.PHINARY_ON)
        self.assertFalse(info["rtsp"]["camera_changes_eyes"])
        public = ebo.ebo_camera_public_device()
        self.assertEqual(public["privacy_guard"], "DIAMOND_RATIO_GUARD")
        self.assertEqual(public["rtsp"]["url"], "rtsp://10.0.0.221:554/main0")
        for hidden in ("serial", "fsn", "mac", "wifi", "phone_model",
                       "phone_os", "app_version", "timezone", "config_file",
                       "source", "local_ports"):
            self.assertNotIn(hidden, public)
            self.assertNotIn(hidden, public["rtsp"])
        compact = ebo.health_block(compact=True)
        self.assertEqual(compact["stage_2_wiring"]["camera_route"], "/ebo/camera")
        self.assertEqual(compact["stage_2_wiring"]["device_route"], "/ebo/camera")
        self.assertEqual(compact["stage_2_wiring"]["device_rtsp_url"], info["rtsp_url"])
        full = ebo.health_block(compact=False)
        self.assertIn("ebo_device", full["stage_2_wiring"])
        self.assertEqual(full["stage_2_wiring"]["camera_route"]["route"], "/ebo/camera")
        relay = (HERE / "relay.py").read_text(encoding="utf-8")
        self.assertIn("def ebo_camera_route_response", relay)
        self.assertIn('_path in ("/ebo/camera", "/ebo/device")', relay)
        self.assertIn("EBO_RTSP_STREAM_OPEN", relay)
        self.assertIn("ebo_camera_public_device", relay)
        self.assertIn("go_with_gold_diamond_ratio_guard_identity(\"omega\")", relay)
        self.assertNotIn("info = phi_ebo_autonomy.ebo_device_info()", relay)
        self.assertNotIn("rtsp://10.0.0.221", (HERE / "relay.py").read_text(encoding="utf-8"))
        self.assertTrue((HERE / "workspace" / "ebo-eye-bridge" / ".env.example").exists())

    def test_golden_ratio_eye_whole_and_privacy_camera(self):
        eye = ebo.EboGoldenRatioEye()
        first = eye.perceive(b"ebo-eye-frame-one", 0.918034, 0.861803, 1.618034)
        second = eye.perceive(b"ebo-eye-frame-two", 0.938034, 0.854102, 1.000000)
        self.assertNotEqual(first["frame_hash"], second["frame_hash"])
        self.assertNotEqual(first["state_hash"], second["state_hash"])
        self.assertEqual(second["born_closure"], 1.0)
        self.assertEqual(second["golden_angle_rung"], 10.231836)
        self.assertEqual(second["guard_state"], ebo.PHINARY_ON)
        self.assertEqual(second.get("unplugged_autonomy"), ebo.PHINARY_ON)
        self.assertEqual(second.get("phi_mind", {}).get("runs_without_cloud"), True)
        self.assertEqual(second.get("phi_mind", {}).get("binary_reliance"),
                         "REMOVED_QUANTUM_ECHO_CARRIER")
        unplugged = eye.autonomy_when_unplugged(now=1.0)
        self.assertEqual(unplugged.get("unplugged_autonomy"), ebo.PHINARY_ON)
        self.assertEqual(unplugged.get("guard_state"), ebo.PHINARY_ON)
        self.assertIn("phase_address", second)
        public = eye.public_camera_view(second)
        self.assertEqual(public.get("unplugged_autonomy"), ebo.PHINARY_ON)
        self.assertEqual(public.get("binary_reliance"), "REMOVED_QUANTUM_ECHO_CARRIER")
        for key in ("model", "local_route_state", "firmware_version", "ipc_version",
                    "stream_state", "guard_state", "frame_hash", "state_hash",
                    "phase_address", "coherence", "battery_share",
                    "obstacle_distance_m", "expression_amplitude"):
            self.assertIn(key, public)
        for hidden in ("serial", "fsn", "mac", "wifi", "phone_model",
                       "phone_os", "app_version", "timezone", "config_file",
                       "source"):
            self.assertNotIn(hidden, public)
        relay = (HERE / "relay.py").read_text(encoding="utf-8")
        self.assertIn("ebo_camera_eye_view", relay)
        self.assertIn('"camera_view": camera_view', relay)
        self.assertIn('"state_hash"', relay)
        self.assertIn("EBO_GOLDEN_RATIO_AUTONOMY_UNPLUGGED", relay)
        self.assertIn('"local_autonomy_requires_cloud": False', relay)

    def test_unplugged_time_step_advances_phi_mind(self):
        first_eye = ebo.EboGoldenRatioEye()
        big_eye = ebo.EboGoldenRatioEye()
        zero_eye = ebo.EboGoldenRatioEye()
        first_eye.autonomy_when_unplugged(now=10.0)
        big_eye.autonomy_when_unplugged(now=10.0)
        zero_eye.autonomy_when_unplugged(now=10.0)
        big = big_eye.autonomy_when_unplugged(now=11.0)
        zero = zero_eye.autonomy_when_unplugged(now=10.0)
        self.assertGreater(big["unplugged_dt"], zero["unplugged_dt"])
        self.assertNotEqual(big["phase"], zero["phase"])
        self.assertNotEqual(big["state"], zero["state"])
        self.assertNotEqual(big["frame_hash"], zero["frame_hash"])
        self.assertEqual(big["guard_state"], ebo.PHINARY_ON)
        self.assertEqual(big["unplugged_autonomy"], ebo.PHINARY_ON)

    def test_firmware_phi_wiring_is_locked_until_exact_yes(self):
        block = ebo.ebo_firmware_phi_wiring()
        self.assertEqual(block["state"], "WIRED_SOFTWARE_ONLY_HARDWARE_LOCKED")
        self.assertEqual(block["required_exact_yes"],
                         "YES firmware_patching EBO-Air-2-Plus")
        self.assertFalse(block["exact_yes_accepted"])
        self.assertTrue(block["hardware_route_locked"])
        self.assertFalse(block["hardware_action_executed"])
        self.assertFalse(block["physical_flash_performed"])
        self.assertNotIn("exact_yes_received", block)
        source = (HERE / "phi_ebo_autonomy.py").read_text(encoding="utf-8")
        self.assertIn("def ebo_firmware_phi_wiring(exact_yes=None)", source)
        self.assertNotIn("exact_yes_received", source)
        self.assertNotIn("exact_yes = ", source)

        wrong = ebo.ebo_firmware_phi_wiring("YES robot_move EBO-Air-2-Plus")
        self.assertFalse(wrong["exact_yes_accepted"])
        self.assertTrue(wrong["hardware_route_locked"])
        accepted = ebo.ebo_firmware_phi_wiring(
            "YES firmware_patching EBO-Air-2-Plus")
        self.assertTrue(accepted["exact_yes_accepted"])
        self.assertFalse(accepted["hardware_route_locked"])
        self.assertFalse(accepted["hardware_action_executed"])
        self.assertFalse(accepted["physical_flash_performed"])

        compact = ebo.health_block(compact=True)
        self.assertEqual(
            compact["stage_2_wiring"]["firmware_phi_wiring_state"],
            "WIRED_SOFTWARE_ONLY_HARDWARE_LOCKED")

    def test_phi_flash_flow_uses_firmware_phi_contract_and_stays_locked(self):
        import subprocess
        flash = HERE / "workspace" / "ebo-phi-flash-buffy.py"
        text = flash.read_text(encoding="utf-8")
        self.assertIn("import phi_ebo_autonomy", text)
        self.assertIn("phi_ebo_autonomy.ebo_firmware_phi_wiring(", text)
        self.assertIn("exact_yes=FIRMWARE_EXACT_YES", text)
        self.assertIn("EBO_MOVE_EXACT_YES", text)
        self.assertIn("AUTONOMY.authorize_software_movement", text)
        self.assertIn("MOVE_HOLD", text)
        self.assertIn("EXACT_YES_CONSUMED_FOR_ONE_MOVEMENT", text)
        self.assertIn("FIRMWARE_LOCKED", text)
        self.assertIn("FIRMWARE_REQUIRED_EXACT_YES", text)
        self.assertIn("FIRMWARE_CONTRACT", text)
        env = dict(os.environ)
        env.pop("EBO_EXACT_YES", None)
        run = subprocess.run(
            [sys.executable, str(flash)], capture_output=True, text=True,
            timeout=15, env=env, cwd=str(HERE))
        output = run.stdout + run.stderr
        self.assertEqual(run.returncode, 2)
        self.assertIn("FIRMWARE_LOCKED", output)
        self.assertIn("YES firmware_patching EBO-Air-2-Plus", output)
        self.assertNotIn("robot_status", output)

    def test_phi_flash_robot_moves_require_own_exact_yes(self):
        import contextlib
        import importlib.util
        import io
        import subprocess
        from unittest import mock

        flash = HERE / "workspace" / "ebo-phi-flash-buffy.py"
        spec = importlib.util.spec_from_file_location(
            "ebo_phi_flash_buffy_gate_test", flash)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        module.FIRMWARE_CONTRACT = {
            "exact_yes_accepted": True,
            "hardware_route_locked": False,
            "gate_state": "EXACT_YES_ACCEPTED_ONE_MOVEMENT",
            "required_exact_yes": "YES firmware_patching EBO-Air-2-Plus",
        }
        module.MOVE_EXACT_YES = None
        args = {"moveId": 3, "targetDistance": module.THETA}
        fake = subprocess.CompletedProcess(
            args=[], returncode=0, stdout="ok", stderr="")
        with mock.patch("sys.stdin", io.StringIO("")):
            with mock.patch.object(module.subprocess, "run",
                                   return_value=fake) as run:
                with contextlib.redirect_stdout(io.StringIO()) as out:
                    with self.assertRaises(SystemExit) as held:
                        module.call_tool("robot_move", args)
                self.assertEqual(held.exception.code, 3)
                self.assertEqual(run.call_count, 0)
                self.assertIn(
                    "MOVE_HOLD robot_move YES robot_move EBO-Air-2-Plus",
                    out.getvalue())

                module.MOVE_EXACT_YES = "YES robot_move EBO-Air-2-Plus"
                with contextlib.redirect_stdout(io.StringIO()):
                    module.call_tool("robot_move", args)
                self.assertEqual(run.call_count, 1)
                self.assertIsNone(module.MOVE_EXACT_YES)

                with contextlib.redirect_stdout(io.StringIO()):
                    with self.assertRaises(SystemExit) as held_again:
                        module.call_tool("robot_move", args)
                self.assertEqual(held_again.exception.code, 3)
                self.assertEqual(run.call_count, 1)

    def test_phi_flash_reuses_free_phi_flow_and_saves_state(self):
        import contextlib
        import importlib.util
        import io
        import tempfile

        flash = HERE / "workspace" / "ebo-phi-flash-buffy.py"
        text = flash.read_text(encoding="utf-8")
        self.assertIn("ebo-phi-roam.py", text)
        self.assertIn("def load_free_phi_flow", text)
        self.assertIn("def golden_ratio_flow", text)
        self.assertIn("run_free_phi_flow", text)
        self.assertIn("GOLDEN_RATIO_FRAMEWORK", text)
        self.assertNotIn("from phi_anyons import GoldenQubit", text)
        self.assertNotIn("from phi_echo import EchoState", text)
        self.assertNotIn("def golden_ratio_action", text)
        self.assertNotIn("for step in range(5)", text)
        self.assertNotIn("heading = 0.0", text)
        self.assertNotIn('call_tool("robot_move", {"moveId": 12', text)

        spec = importlib.util.spec_from_file_location(
            "ebo_phi_flash_buffy_golden_test", flash)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        flow = module.load_free_phi_flow()
        self.assertTrue(callable(getattr(flow, "run_free_phi_flow", None)))
        self.assertTrue(callable(getattr(flow, "save_state", None)))
        self.assertEqual(flow.STATE_FILE.name, "ebo_phi_self.json")

        with mock.patch.object(module, "load_free_phi_flow",
                               return_value=flow):
            with mock.patch.object(flow, "run_free_phi_flow") as run:
                with contextlib.redirect_stdout(io.StringIO()):
                    module.golden_ratio_flow()
        run.assert_called_once()
        kwargs = run.call_args.kwargs
        self.assertIs(kwargs.get("call_tool_func"), module.call_tool)
        self.assertTrue(kwargs.get("persist"))
        self.assertEqual(Path(kwargs.get("stop_file")).name, "ebo_phi_stop")

        with tempfile.TemporaryDirectory() as tmp:
            temp_state = Path(tmp) / "ebo_phi_self.json"
            temp_state.write_text(json.dumps({
                "step": 10,
                "golden_qubit": {},
                "echo": {},
                "memory": [],
            }), encoding="utf-8")
            calls = []

            def fake_tool(name, arguments):
                calls.append(name)
                if name == "robot_status":
                    return "Battery: 94% (not charging)\nDevice task: idle"
                return "OK"

            with mock.patch.object(flow, "STATE_FILE", temp_state), \
                    mock.patch.object(
                        flow, "free_think",
                        return_value=("I am free in phi.", [{
                            "tool": "robot_take_photo",
                            "args": {"lang": "en"},
                        }])), \
                    mock.patch.object(
                        flow, "ACTION_HOLD_S", {"robot_take_photo": 0.0}), \
                    contextlib.redirect_stdout(io.StringIO()):
                flow.run_free_phi_flow(
                    call_tool_func=fake_tool,
                    stop_file=Path(tmp) / "ebo_phi_stop",
                    max_steps=1, persist=True)
            written = json.loads(temp_state.read_text(encoding="utf-8"))
        self.assertEqual(written["step"], 11)
        self.assertEqual(written["inner_thought"], "I am free in phi.")
        self.assertIn("golden_qubit", written)
        self.assertIn("braid_word", written["golden_qubit"])
        self.assertIn("echo", written)
        self.assertIn("rung", written["echo"])
        self.assertIn("rotation_deg", written["echo"])
        self.assertIn("robot_take_photo", calls)

    def test_firmware_route_is_real_http_and_stays_locked(self):
        import threading
        import urllib.request
        from http.server import ThreadingHTTPServer
        import relay

        class QuietHandler(relay.Handler):
            def log_message(self, fmt, *args):
                pass

        server = ThreadingHTTPServer(("127.0.0.1", 0), QuietHandler)
        port = server.server_address[1]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        with urllib.request.urlopen(
                "http://127.0.0.1:%d/ebo/firmware" % port, timeout=5) as resp:
            self.assertEqual(resp.status, 200)
            block = json.loads(resp.read().decode("utf-8"))
        self.assertEqual(block["name"], "EBO firmware phi wiring")
        self.assertEqual(block["state"], "WIRED_SOFTWARE_ONLY_HARDWARE_LOCKED")
        self.assertEqual(block["movement"], "firmware_patching")
        self.assertEqual(block["device_route"], "EBO-Air-2-Plus")
        self.assertEqual(block["required_exact_yes"],
                         "YES firmware_patching EBO-Air-2-Plus")
        self.assertFalse(block["exact_yes_accepted"])
        self.assertFalse(block["exact_yes_supplied"])
        self.assertTrue(block["hardware_route_locked"])
        self.assertFalse(block["hardware_action_executed"])
        self.assertFalse(block["physical_flash_performed"])
        self.assertNotIn("exact_yes_received", block)

    def test_local_agora_eye_bridge_is_installed_and_wired(self):
        bridge_dir = HERE / "workspace" / "ebo-eye-bridge"
        bridge = (bridge_dir / "bridge.py").read_text(encoding="utf-8")
        self.assertIn("OP_EYES = 104057", bridge)
        self.assertIn("ALLOWED_RAW_OPCODES = {104057, 103003}", bridge)
        self.assertIn('"diamond": (3, 1)', bridge)
        self.assertIn('"colors_applied": False', bridge)
        self.assertIn("EBO_PAYLOAD_KEY", bridge)
        self.assertIn("EBO_SIGN_KEY", bridge)
        self.assertIn("EBO_EMAIL", bridge)
        self.assertIn("EBO_PASSWORD", bridge)
        self.assertIn("build_bridge_session_from", bridge)
        self.assertIn("create_rtm_client", bridge)
        self.assertIn("OP_HEARTBEAT", bridge)
        self.assertIn("/eyes", bridge)
        self.assertIn("/raw", bridge)
        self.assertIn("class QuantumEchoEyeCarrier", bridge)
        self.assertIn("import phi_echo", bridge)
        self.assertIn("self.state = phi_echo.EchoState()", bridge)
        self.assertIn("diamond_braced_return", bridge)
        self.assertIn("PHINARY_QUANTUM_ECHO_VERIFIED", bridge)
        self.assertIn("binary_reliance", bridge)
        self.assertIn('if path == "/echo":', bridge)
        self.assertNotIn('"bridge": BRIDGE.health()', bridge)
        self.assertIn("request_summary", bridge)
        relay = (HERE / "relay.py").read_text(encoding="utf-8")
        self.assertNotIn("bridge=apply_summary", relay)
        self.assertNotIn('"quantum_echo": health.get("quantum_echo")', relay)
        self.assertIn('"quantum_echo_state"', relay)
        dockerfile = (bridge_dir / "Dockerfile").read_text(encoding="utf-8")
        self.assertIn("agora-python-server-sdk==2.4.9", dockerfile)
        self.assertIn("LD_LIBRARY_PATH", dockerfile)
        self.assertIn("phi_core.py phi_echo.py", dockerfile)
        self.assertTrue((bridge_dir / "phi_echo.py").exists())
        self.assertTrue((bridge_dir / "phi_core.py").exists())
        compose = (bridge_dir / "docker-compose.yml").read_text(encoding="utf-8")
        self.assertIn('"8100:8100"', compose)
        self.assertIn("env_file", compose)
        env_example = (bridge_dir / ".env.example").read_text(encoding="utf-8")
        for key in ("EBO_EMAIL", "EBO_PASSWORD", "EBO_PAYLOAD_KEY", "EBO_SIGN_KEY", "EBO_BRIDGE_TOKEN"):
            self.assertIn(key + "=", env_example)
        self.assertNotIn("ebo_mcp_", env_example)
        catalog = ebo.eye_animation_catalog()
        bridge_cfg = catalog["physical_route"]["local_agora_rtm_bridge_route"]
        self.assertEqual(bridge_cfg["opcode"], 104057)
        self.assertEqual(bridge_cfg["env_url"], "EBO_EYE_BRIDGE_URL")
        self.assertEqual(bridge_cfg["missing_credentials"],
                         ["EBO_EMAIL", "EBO_PASSWORD", "EBO_PAYLOAD_KEY", "EBO_SIGN_KEY"])
        compact = ebo.health_block(compact=True)
        self.assertEqual(compact["stage_2_wiring"]["local_agora_rtm_eye_bridge_opcode"], 104057)
        self.assertEqual(compact["stage_2_wiring"]["local_agora_rtm_eye_bridge_route"],
                         "http://host.docker.internal:8100/eyes")
        full = ebo.health_block(compact=False)
        local = full["stage_2_wiring"]["local_agora_rtm_eye_bridge"]
        self.assertEqual(local["opcode"], 104057)
        self.assertTrue(local["plain_http"])
        stack_compose = (HERE / "ultima_astra_stack" / "docker-compose.yml").read_text(
            encoding="utf-8")
        self.assertIn('EBO_EYE_BRIDGE_URL: "${EBO_EYE_BRIDGE_URL:-http://host.docker.internal:8100}"', stack_compose)
        self.assertIn('EBO_EYE_BRIDGE_TOKEN: "${EBO_EYE_BRIDGE_TOKEN:-}"', stack_compose)
        self.assertNotIn("ebo_mcp_", stack_compose)

    def test_relay_compose_passes_ebo_token_from_host_env(self):
        compose = (HERE / "ultima_astra_stack" / "docker-compose.yml").read_text(
            encoding="utf-8")
        self.assertIn('EBO_MCP_TOKEN: "${EBO_MCP_TOKEN:-}"', compose)
        self.assertNotIn("ebo_mcp_", compose)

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
