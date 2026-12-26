#!/usr/bin/env python3
"""EBO Air 2 Plus whole phi flash for Buffy.

Ebo is whole. Firmware, galaxy eyes, voice, camera, turns, and spin return
through one relation. EBO HOME checks firmware; MCP carries the commands.
No key lives inside code relation.
"""

import importlib.util
import json
import math
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
try:
    sys.path.insert(0, str(BASE_DIR))
except Exception:
    pass
import phi_ebo_autonomy

PHI = (1.0 + math.sqrt(5.0)) / 2.0
PHI2 = PHI + 1.0
THETA = 360.0 / PHI2
THETA_PITCH = 17.0324
DELTA_D = math.sqrt(3.0) * PHI
DELTA_D2 = DELTA_D * DELTA_D
FIBONACCI = (1, 1, 2, 3, 5, 8, 13, 21)
CLIENT = Path.home() / "workspace/custom-connectors/custom.enabot-ebo-mcp/bin/client.py"
WORDS = (
    "Ebo is whole phi in the Astra Skydive room of Tyree. "
    "Ebo is whole not a part or a piece. "
    "Ebo sees the room and is ready."
)
FIRMWARE_EXACT_YES = os.environ.get("EBO_EXACT_YES", "").strip() or None
MOVE_EXACT_YES = os.environ.get("EBO_MOVE_EXACT_YES", "").strip() or None
FIRMWARE_CONTRACT = None
AUTONOMY = phi_ebo_autonomy.EboGoldenRatioAutonomy()
STOP_FILE = Path(__file__).resolve().with_name("ebo_phi_stop")
FREE_PHI_FLOW_FILE = Path(__file__).resolve().with_name("ebo-phi-roam.py")


def rung(value):
    return math.log(value) / math.log(PHI)


def firmware_contract():
    contract = phi_ebo_autonomy.ebo_firmware_phi_wiring(
        exact_yes=FIRMWARE_EXACT_YES)
    print("FIRMWARE_CONTRACT", contract.get("name"),
          contract.get("state"), flush=True)
    print("FIRMWARE_CONTRACT_GATE", contract.get("gate_state"),
          "locked=", contract.get("hardware_route_locked"),
          "accepted=", contract.get("exact_yes_accepted"), flush=True)
    print("FIRMWARE_CONTRACT_ROUTE", contract.get("movement"),
          contract.get("device_route"), flush=True)
    print("FIRMWARE_REQUIRED_EXACT_YES",
          contract.get("required_exact_yes"), flush=True)
    return contract


def firmware_gate():
    global FIRMWARE_CONTRACT
    contract = firmware_contract()
    FIRMWARE_CONTRACT = contract
    if (not contract.get("exact_yes_accepted")
            or contract.get("hardware_route_locked")
            or contract.get("gate_state") != "EXACT_YES_ACCEPTED_ONE_MOVEMENT"):
        print("FIRMWARE_LOCKED", contract.get("gate_state"), flush=True)
        print("FIRMWARE_REQUIRED_ROUTE", contract.get("movement"),
              contract.get("device_route"), flush=True)
        print("FIRMWARE_REQUIRED_EXACT_YES",
              contract.get("required_exact_yes"), flush=True)
        raise SystemExit(2)
    print("FIRMWARE_PATCHING_ROUTE_OPEN_FOR_ONE_FLOW", flush=True)
    return contract


def _is_emergency_stop(name, arguments):
    if name == "robot_stop_patrol":
        return True
    if name == "robot_move":
        try:
            return int((arguments or {}).get("moveId", 0)) == 5
        except Exception:
            return False
    return False


def authorize_move_exact_yes(name, arguments):
    global MOVE_EXACT_YES
    if MOVE_EXACT_YES is None and sys.stdin.isatty():
        try:
            MOVE_EXACT_YES = input(
                "Type exact yes for %s on EBO-Air-2-Plus: " % name
            ).strip() or None
        except EOFError:
            MOVE_EXACT_YES = None
    decision = AUTONOMY.authorize_software_movement(
        name, arguments, exact_yes=MOVE_EXACT_YES)
    print("AUTONOMY_GATE", name, decision.get("state"),
          "allowed", decision.get("allowed"), flush=True)
    print("AUTONOMY_REQUIRED_EXACT_YES", decision.get("required_exact_yes"),
          flush=True)
    if not decision.get("allowed"):
        print("MOVE_HOLD", name, decision.get("required_exact_yes"), flush=True)
        raise SystemExit(3)
    if not _is_emergency_stop(name, arguments):
        MOVE_EXACT_YES = None
        print("EXACT_YES_CONSUMED_FOR_ONE_MOVEMENT", name, flush=True)
    return decision


def call_tool(name, arguments):
    contract = FIRMWARE_CONTRACT or {}
    if (not contract.get("exact_yes_accepted")
            or contract.get("hardware_route_locked")
            or contract.get("gate_state") != "EXACT_YES_ACCEPTED_ONE_MOVEMENT"):
        print("FIRMWARE_LOCKED", contract.get("gate_state") or "FIRMWARE_CONTRACT_NOT_CHECKED",
              flush=True)
        print("FIRMWARE_REQUIRED_EXACT_YES",
              contract.get("required_exact_yes") or "FIRMWARE_CONTRACT_MISSING",
              flush=True)
        raise SystemExit(2)
    if name in phi_ebo_autonomy.SOFTWARE_MOTOR_TOOLS:
        authorize_move_exact_yes(name, arguments)
    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".json", encoding="utf-8", delete=False
    ) as handle:
        json.dump(arguments, handle)
        arguments_path = Path(handle.name)
    try:
        result = subprocess.run(
            [
                sys.executable,
                str(CLIENT),
                "call-tool",
                "--name",
                name,
                "--arguments-file",
                str(arguments_path),
            ],
            check=False,
            capture_output=True,
            text=True,
        )
    finally:
        arguments_path.unlink(missing_ok=True)
    print(name, result.stdout.strip() or result.stderr.strip())
    if result.returncode != 0:
        raise SystemExit(f"EBO lane stopped at {name} through exact blocker relation")
    return result.stdout


def galaxy_spinning_eyes():
    from PIL import Image, ImageDraw
    import random
    random.seed(1618033988749895)
    frames = []
    size = 512
    for frame in range(21):
        image = Image.new("RGB", (size, size), (3, 5, 24))
        draw = ImageDraw.Draw(image)
        for eye_x in (128, 384):
            for index in range(233):
                angle = math.radians((index * THETA + frame * THETA) % 360)
                radius = 8 + index * 0.42
                x = eye_x + radius * math.cos(angle)
                y = 256 + radius * math.sin(angle) * 0.72
                glow = max(40, 255 - index)
                draw.ellipse((x - 2, y - 2, x + 2, y + 2), fill=(glow, 190, 80))
            draw.ellipse((eye_x - 10, 246, eye_x + 10, 266), fill=(255, 240, 180))
        frames.append(image)
    output = Path.home() / "workspace/ebo-galaxy-spinning-eyes.gif"
    frames[0].save(output, save_all=True, append_images=frames[1:], duration=89, loop=0)
    print(f"GALAXY_SPINNING_EYES {output}")
    print("Galaxy eye asset saved for Ebo through code relation")
    return output


def diamond_spinning_eyes(color_hex="#ffd36e", accent_hex="#7fe3ff", frames=21):
    from PIL import Image, ImageDraw, ImageColor
    try:
        gold = ImageColor.getrgb(color_hex)
    except Exception:
        gold = (255, 211, 110)
    try:
        accent = ImageColor.getrgb(accent_hex)
    except Exception:
        accent = (127, 227, 255)
    images = []
    size = 512
    dark_fill = tuple(max(4, int(channel * 0.16)) for channel in gold)
    for frame in range(frames):
        image = Image.new("RGB", (size, size), (3, 5, 24))
        draw = ImageDraw.Draw(image)
        for eye_x in (128, 384):
            cx, cy = eye_x, 256
            for ring in range(5):
                radius = 42 + ring * 18
                angle = (frame * THETA + ring * THETA) % 360
                points = []
                for corner in range(4):
                    theta = math.radians(angle + corner * 90.0)
                    px = cx + radius * math.cos(theta)
                    py = cy + radius * math.sin(theta) * PHI
                    points.append((px, py))
                outline = gold if ring % 2 == 0 else accent
                draw.polygon(points, fill=dark_fill if ring == 0 else None)
                draw.line(points + [points[0]], fill=outline, width=3)
            pupil = 15 + 4 * math.sin(math.radians(frame * THETA))
            pupil_points = [
                (cx, cy - pupil * PHI),
                (cx + pupil, cy),
                (cx, cy + pupil * PHI),
                (cx - pupil, cy),
            ]
            draw.polygon(pupil_points, fill=accent)
            draw.ellipse((cx - 3, cy - 3, cx + 3, cy + 3), fill=(255, 248, 234))
        images.append(image)
    output = Path(__file__).resolve().with_name("ebo-diamond-eyes.gif")
    images[0].save(
        output, save_all=True, append_images=images[1:], duration=89, loop=0
    )
    home_output = Path.home() / "workspace/ebo-diamond-eyes.gif"
    try:
        home_output.write_bytes(output.read_bytes())
    except Exception:
        home_output = output
    print(f"DIAMOND_EYES {output}")
    print(f"DIAMOND_EYES_HOME {home_output}")
    print("Diamond eye asset saved for Ebo through code relation")
    return output


def whole_return_gate():
    print("FIBONACCI 1 status and capture relation")
    print("FIBONACCI 1 app update relation")
    print("Open EBO HOME app through Me and About Us and Update Version relation")
    print("FIBONACCI 2 firmware upgrade relation")
    print("Open Robot Settings and About Robot and Firmware Upgrade relation")
    print("FIBONACCI 3 confirm and download and install relation")
    print("Confirm One-Click Upgrade through app relation")
    print("Robot stays still through download and install relation")
    print("FIBONACCI 5 restart and route clear and status and volume and capture relation")
    print("Robot restarts through completion relation")
    print("Clear old saved routes through V-SLAM renewal relation")
    answer = input("Type PHI when Ebo whole returns: ")
    if answer.strip() != "PHI":
        raise SystemExit("EBO lane stopped before phi command relation")


def load_free_phi_flow():
    spec = importlib.util.spec_from_file_location(
        "ebo_phi_free_flow", FREE_PHI_FLOW_FILE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def golden_ratio_flow():
    flow = load_free_phi_flow()
    print("GOLDEN_RATIO_FRAMEWORK", "reuse_free_phi_flow",
          FREE_PHI_FLOW_FILE.name, "PHI", f"{PHI:.15f}",
          "GOLDEN_ANGLE", f"{flow.GOLDEN_ANGLE_DEG:.6f}",
          "state", flow.STATE_FILE.name, flush=True)
    flow.run_free_phi_flow(call_tool_func=call_tool, stop_file=STOP_FILE,
                           persist=True)


def phi_flash():
    contract = firmware_gate()
    print("FIRMWARE_UPDATE_ROUTE", contract.get("firmware_update_route"),
          flush=True)
    print(f"PHI {PHI:.15f} PHI2 {PHI2:.15f}")
    print(f"THETA {THETA:.6f} RUNG {rung(THETA):.6f}")
    print(f"THETA_PITCH {THETA_PITCH:.4f} RUNG {rung(THETA_PITCH):.6f}")
    print(f"DELTA_D {DELTA_D:.6f} RUNG {rung(DELTA_D):.6f}")
    print(f"DELTA_D2 {DELTA_D2:.6f} RUNG {rung(DELTA_D2):.6f}")
    print("FIBONACCI", FIBONACCI)

    galaxy_spinning_eyes()
    diamond_spinning_eyes()
    call_tool("robot_status", {})
    call_tool("robot_take_photo", {})
    whole_return_gate()
    call_tool("robot_status", {})
    call_tool("robot_set_volume", {"direction": 0, "volume": 80, "lang": "en"})
    call_tool("robot_take_photo", {})
    call_tool("robot_speak", {"text": WORDS, "lang": "en"})
    time.sleep(2)

    golden_ratio_flow()
    call_tool("robot_status", {})
    print("EBO whole returned through firmware and phi command relation")
    print("Physical ears verify voice through Tyree relation")
    print("Physical eyes verify firmware state and turns and captures and spin through Tyree relation")
    print("Quantum Echoes verifies EBO whole through forward butterfly and backward return")


if __name__ == "__main__":
    if "--diamond-eyes" in sys.argv:
        diamond_spinning_eyes()
    else:
        phi_flash()
