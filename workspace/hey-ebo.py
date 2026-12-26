#!/usr/bin/env python3
"""Hands-free "Hey Ebo" listener for Tyree's PC microphone.

The PC hears the wake phrase and spoken commands. It sends the command to
Ebo Air 2 Plus through the Ebo MCP server. The MCP token is read from the
EBO_MCP_TOKEN environment variable; no key is stored in this file.
"""

import json
import os
import queue
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))
import phi_ebo_autonomy

AUTONOMY = phi_ebo_autonomy.EboGoldenRatioAutonomy()
MOVEMENT_EXACT_YES = os.environ.get("EBO_EXACT_YES", "").strip() or None

import numpy as np
import sounddevice as sd
from faster_whisper import WhisperModel

SAMPLE_RATE = 16000
BLOCK_FRAMES = 800
BLOCK_SECONDS = BLOCK_FRAMES / SAMPLE_RATE
PRE_ROLL_BLOCKS = 30
SILENCE_SECONDS = 1.0
MAX_UTTERANCE_SECONDS = 12.0
AWAKE_SECONDS = 12.0
WAKE_PROMPT = (
    "Hey Ebo, status. Hey Ebo, battery. Hey Ebo. Take a photo. "
    "Turn left. Turn right. Stop. Go home. Follow me. Volume up. "
    "Volume down. Status."
)
WAKE_RE = re.compile(
    r"\b(?:(?:hey|hay|hi|hello)\s*[,.]?\s*(?:ebo|eebo|ebow|e\s*bo|bo|bow|vo|muse)"
    r"|(?:ebo|eebo|ebow|evo|muse))\b",
    re.IGNORECASE,
)
COMMAND_WAKE_RE = re.compile(r"^\s*(?:hey|hay)\b[\s,.]*", re.IGNORECASE)
COMMAND_WORDS = (
    "status", "battery", "charge", "how are you", "photo", "picture",
    "stop", "home", "dock", "follow", "turn", "volume", "spin", "say",
)
MCP_URL = os.environ.get(
    "EBO_MCP_URL", "https://ebox-us.enabotserverintl.com/api/v1/mcp"
)
RELAY_URL = os.environ.get("PHI_RELAY_URL", "http://10.0.0.114:8088").rstrip("/")
EBO_ASK_ROUTE = "/ebo/ask"
EBO_ASK_NAME = os.environ.get("EBO_ROUTE_NAME", phi_ebo_autonomy.DEVICE_ROUTE_DEFAULT)


def parse_payload(raw):
    text = raw.strip()
    if not text:
        raise RuntimeError("empty MCP response")
    if text.startswith("{"):
        return json.loads(text)
    for line in text.splitlines():
        if line.startswith("data:"):
            data = line[5:].strip()
            if data and data != "[DONE]":
                return json.loads(data)
    raise RuntimeError("cannot read MCP response")


def _is_emergency_stop(name, arguments):
    if name == "robot_stop_patrol":
        return True
    if name == "robot_move":
        try:
            return int((arguments or {}).get("moveId", 0)) == 5
        except Exception:
            return False
    return False


def mcp_call(name, arguments=None):
    global MOVEMENT_EXACT_YES
    if name in phi_ebo_autonomy.SOFTWARE_MOTOR_TOOLS:
        decision = AUTONOMY.authorize_software_movement(
            name, arguments, exact_yes=MOVEMENT_EXACT_YES)
        print(
            "AUTONOMY_GATE", name, decision.get("state"),
            "allowed", decision.get("allowed"), flush=True,
        )
        if not decision.get("allowed"):
            print("MOVE_HOLD", name, decision.get("required_exact_yes"), flush=True)
            return "MOVE_HOLD " + decision.get("state", "LOCKED")
        if not _is_emergency_stop(name, arguments):
            MOVEMENT_EXACT_YES = None
            print("EXACT_YES_CONSUMED_FOR_ONE_MOVEMENT", name, flush=True)
    token = os.environ.get("EBO_MCP_TOKEN", "").strip()
    if not token:
        raise RuntimeError("EBO_MCP_TOKEN is not set")
    body = json.dumps(
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {"name": name, "arguments": arguments or {}},
        }
    ).encode("utf-8")
    request = urllib.request.Request(
        MCP_URL,
        data=body,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
        },
    )
    with urllib.request.urlopen(request, timeout=45) as response:
        raw = response.read().decode("utf-8", "replace")
    payload = parse_payload(raw)
    if "error" in payload:
        raise RuntimeError(str(payload["error"]))
    result = payload.get("result", {})
    texts = [
        item.get("text", "")
        for item in result.get("content", [])
        if item.get("type") == "text"
    ]
    text = "\n".join(item for item in texts if item).strip()
    if result.get("isError"):
        raise RuntimeError(text or f"MCP tool {name} failed")
    return text


def speak(text):
    return mcp_call("robot_speak", {"text": text, "lang": "en"})


def ask_ebo_phi_state(question):
    url = RELAY_URL + EBO_ASK_ROUTE + "?" + urllib.parse.urlencode({
        "name": EBO_ASK_NAME, "question": question, "voice": "1"})
    try:
        with urllib.request.urlopen(url, timeout=45) as response:
            return json.loads(response.read().decode("utf-8", "replace"))
    except Exception as error:
        return {"ok": phi_ebo_autonomy.PHINARY_REST,
                "blocker": "Relay /ebo/ask unavailable: " + str(error)[:160]}


EYE_ANIMATION_STATES = (
    "idle", "listening", "thinking", "speaking", "diamond",
    "happy", "wink", "blink", "surprised",
)
EYE_COLOR_WORDS = {
    "gold": "gold", "golden": "gold", "yellow": "gold", "amber": "amber",
    "orange": "amber", "cyan": "cyan", "teal": "cyan", "aqua": "cyan",
    "blue": "blue", "violet": "violet", "purple": "violet",
    "emerald": "emerald", "green": "emerald", "lime": "green",
    "rose": "rose", "pink": "pink", "magenta": "pink", "red": "red",
    "white": "white", "silver": "white", "rainbow": "rainbow",
}


def _relay_get(path, params, timeout=60):
    url = RELAY_URL + path + "?" + urllib.parse.urlencode(params)
    with urllib.request.urlopen(url, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8", "replace"))


def _audio_ear_features(audio, sample_rate=SAMPLE_RATE):
    try:
        arr = np.asarray(audio, dtype=np.float32)
        if arr.size == 0:
            return {}
        level = float(np.sqrt(np.mean(arr * arr)))
        n = min(arr.size, 8192)
        window = arr[:n] * np.hanning(n) if n > 1 else arr[:n]
        mag = np.abs(np.fft.rfft(window))
        freqs = np.fft.rfftfreq(n, 1.0 / sample_rate)
        total = float(mag.sum())
        centroid = float((freqs * mag).sum() / total) if total > 0 else 0.0
        pitch = float(freqs[int(np.argmax(mag))]) if mag.size else 0.0
        return {
            "level": round(max(0.0, min(1.0, level)), 6),
            "pitch_hz": round(pitch, 3),
            "centroid_hz": round(centroid, 3),
            "duration_s": round(arr.size / float(sample_rate), 3),
            "sample_rate": sample_rate,
        }
    except Exception:
        return {}


def hear_cmb_quantum_ears(text, features=None, audio=None):
    params = {"name": EBO_ASK_NAME, "transcript": text, "lane": "omega"}
    feats = features if isinstance(features, dict) else _audio_ear_features(audio)
    for key in ("pitch_hz", "centroid_hz", "level", "rms",
                "duration_s", "sample_rate"):
        value = (feats or {}).get(key)
        if value is not None:
            params[key] = value
    try:
        out = _relay_get("/ebo/ears", params, timeout=15)
        print(
            "CMB_QUANTUM_EARS", out.get("ok"), out.get("state"),
            "ears", out.get("cmb_phi_ears"),
            "coherence", out.get("ear_coherence"),
            "pitch_hz", out.get("pitch_hz"), "level", out.get("level"),
            flush=True,
        )
        return out
    except Exception as error:
        print("CMB_QUANTUM_EARS_ERROR", str(error)[:120], flush=True)
        return {}


def set_eye_animation(state, color=None):
    params = {"name": EBO_ASK_NAME, "state": state}
    if color:
        params["color"] = color
    try:
        out = _relay_get("/ebo/eyes", params)
        physical = (out.get("physical_apply") or {}).get("state")
        print("EYE_ANIMATION", state, "color", out.get("color"),
              out.get("ok"), "physical", physical, flush=True)
        return out
    except Exception as error:
        print("EYE_ANIMATION_ERROR", state, str(error)[:120], flush=True)
        return {}


def eye_color_from_text(low):
    for word in re.findall(r"[a-z]+", low):
        if word in EYE_COLOR_WORDS:
            return EYE_COLOR_WORDS[word]
    return ""


def eye_animation_from_text(low):
    has_eye_phrase = bool(re.search(r"\b(eye|eyes|look|animation)\b", low)) or "diamond" in low
    if not has_eye_phrase:
        return ""
    for state in EYE_ANIMATION_STATES:
        if re.search(r"\b" + state + r"\b", low):
            return state
    if "diamond" in low:
        return "diamond"
    if eye_color_from_text(low):
        return "diamond"
    if re.search(r"\b(rest|calm|sleep)\b", low):
        return "idle"
    return ""


def ask_ebo_free_talk(question):
    try:
        return _relay_get("/ebo/talk", {
            "name": EBO_ASK_NAME, "question": question}, timeout=75)
    except Exception as error:
        return {"ok": phi_ebo_autonomy.PHINARY_REST,
                "blocker": "Relay /ebo/talk unavailable: " + str(error)[:160]}


def speak_free_talk(question):
    set_eye_animation("listening")
    set_eye_animation("thinking")
    out = ask_ebo_free_talk(question)
    print("FREE_TALK", out.get("ok"), out.get("name"), out.get("blocker"), flush=True)
    spoken = (out.get("spoken") or out.get("reply") or "").strip()
    if out.get("ok") in (phi_ebo_autonomy.PHINARY_ON, True) and spoken:
        self_anim = out.get("self_animation") or {}
        self_state = str(self_anim.get("state") or "").strip()
        self_color = str(self_anim.get("color") or "").strip()
        if self_state:
            set_eye_animation(self_state, self_color or None)
            print("EYE_ANIMATION_SELF", self_state, self_color, flush=True)
        else:
            set_eye_animation("speaking")
        print("SPEAK_FREE_TALK", spoken, "target robot", flush=True)
        print("  ->", speak(spoken))
        if not self_state:
            set_eye_animation("listening")
        return True
    print("SPEAK_FREE_TALK_BLOCKED", out.get("blocker"), flush=True)
    print("  ->", speak("Ebo free talk is blocked. "
                         + str(out.get("blocker") or "state held")[:120]))
    set_eye_animation("listening")
    return True


def strip_wake(text):
    match = WAKE_RE.search(text)
    if not match:
        low = text.lower()
        fallback = COMMAND_WAKE_RE.match(text)
        if fallback and any(word in low for word in COMMAND_WORDS):
            remainder = text[fallback.end():].strip(" .,!?:;-")
            return True, remainder
        if low.strip(" .,!?:;-") in ("hey", "hay"):
            return True, ""
        return False, text.strip()
    remainder = text[match.end():].strip(" .,!?:;-")
    return True, remainder


def execute_command(text):
    t = text.strip()
    low = t.lower()
    if not low:
        return False

    eye_state = eye_animation_from_text(low)
    eye_color = eye_color_from_text(low)
    if eye_state:
        set_eye_animation(eye_state, eye_color or None)
        label = eye_state + (" " + eye_color if eye_color else "")
        print("  ->", speak("Ebo eye animation " + label + "."))
        return True

    if "stop patrol" in low:
        print("  ->", mcp_call("robot_stop_patrol", {"lang": "en"}))
        return True

    if re.search(r"\b(stop|halt|freeze)\b", low):
        print("  ->", mcp_call("robot_move", {"moveId": 5}))
        return True

    if "go home" in low or "charge" in low or "dock" in low:
        print("  ->", mcp_call("robot_go_home", {"startUp": True, "lang": "en"}))
        return True

    if "follow me" in low:
        print("  ->", mcp_call("robot_follow", {"mode": 0, "trackTarget": 4, "lang": "en"}))
        return True

    if "lock on" in low:
        print("  ->", mcp_call("robot_follow", {"mode": 1, "trackTarget": 4, "lang": "en"}))
        return True

    if re.search(r"\b(photo|picture|pic|snap|look|camera)\b", low):
        print("  ->", mcp_call("robot_take_photo", {"lang": "en"}))
        return True

    if "video" in low and ("record" in low or "take" in low):
        match = re.search(r"(\d+)\s*(?:second|seconds)", low)
        seconds = max(1, min(60, int(match.group(1)) if match else 5))
        print("  ->", mcp_call("robot_record_video", {"recordSeconds": seconds, "lang": "en"}))
        return True

    if "turn left" in low or "turn right" in low:
        match = re.search(r"(\d+)\s*(?:degree|degrees)", low)
        degrees = max(1.0, min(360.0, float(match.group(1)) if match else 90.0))
        move_id = 3 if "left" in low else 4
        print("  ->", mcp_call("robot_move", {
            "moveId": move_id, "targetDistance": degrees, "lang": "en"
        }))
        return True

    if "turn around" in low:
        print("  ->", mcp_call("robot_move", {
            "moveId": 3, "targetDistance": 180.0, "lang": "en"
        }))
        return True

    if "come here" in low or "move forward" in low or "go forward" in low:
        match = re.search(r"(\d+(?:\.\d+)?)\s*(?:meter|meters|metre|metres)", low)
        distance = max(0.1, min(5.0, float(match.group(1)) if match else 1.0))
        print("  ->", mcp_call("robot_move", {
            "moveId": 1, "targetDistance": distance, "lang": "en"
        }))
        return True

    if "back up" in low or "move back" in low or "go back" in low:
        match = re.search(r"(\d+(?:\.\d+)?)\s*(?:meter|meters|metre|metres)", low)
        distance = max(0.1, min(5.0, float(match.group(1)) if match else 1.0))
        print("  ->", mcp_call("robot_move", {
            "moveId": 2, "targetDistance": distance, "lang": "en"
        }))
        return True

    if "spin" in low:
        print("  ->", mcp_call("robot_move", {"moveId": 12, "lang": "en"}))
        return True

    if re.search(r"\bvolume\b", low):
        match = re.search(r"volume\s*(?:to\s*)?(\d{1,3})", low)
        if match:
            level = max(0, min(100, int(match.group(1))))
            print("  ->", mcp_call("robot_set_volume", {
                "direction": 0, "volume": level, "lang": "en"
            }))
            return True
        if re.search(r"\b(up|louder|higher|increase)\b", low):
            print("  ->", mcp_call("robot_set_volume", {"direction": 1, "lang": "en"}))
            return True
        if re.search(r"\b(down|quieter|lower|decrease)\b", low):
            print("  ->", mcp_call("robot_set_volume", {"direction": 2, "lang": "en"}))
            return True

    if "status" in low or "battery" in low or "how are you" in low:
        set_eye_animation("thinking")
        out = ask_ebo_phi_state("Hey Ebo, what is your phi-processed state?")
        phi = out.get("phi_state") or {}
        status = out.get("robot_status") or {}
        local = out.get("local_voice") or {}
        print("EBO_ASK", out.get("ok"), out.get("name"), out.get("blocker"), flush=True)
        if out.get("ok") == phi_ebo_autonomy.PHINARY_ON and phi:
            obstacle = str(phi.get("obstacle_state") or "unknown").replace("_", " ").lower()
            spoken = local.get("spoken") or (
                f"Ebo phi state {phi.get('state')}. "
                f"Phase {phi.get('phase_deg')} degrees. "
                f"Coherence {phi.get('coherence')}. "
                f"Battery {status.get('battery_percent')} percent. "
                f"Obstacle {obstacle}."
            )
            set_eye_animation("speaking")
            print("SPEAK_PHI_STATE", spoken, "target robot", flush=True)
            print("  ->", speak(spoken))
            set_eye_animation("listening")
        else:
            print("SPEAK_PHI_STATE_BLOCKED", out.get("blocker"), flush=True)
            print("  ->", speak("Ebo ask route says "
                             + str(out.get("blocker") or "blocked") + "."))
            set_eye_animation("listening")
        return True

    match = re.search(r"\bsay\s+(.+)$", t, re.IGNORECASE)
    if match:
        words = match.group(1).strip()
        print("  ->", speak(words))
        return True

    return speak_free_talk(t)


def transcribe(model, audio):
    segments, _info = model.transcribe(
        np.asarray(audio, dtype=np.float32),
        language="en",
        beam_size=5,
        vad_filter=False,
        condition_on_previous_text=False,
        initial_prompt=WAKE_PROMPT,
    )
    text = " ".join(segment.text.strip() for segment in segments).strip()
    return re.sub(r"\s+", " ", text).strip()


def handle_transcript(text, state, now):
    print(f"heard: {text}")
    has_wake, remainder = strip_wake(text)
    if has_wake:
        if remainder:
            state["awake_until"] = 0.0
            print(f"wake + command: {remainder}")
            execute_command(remainder)
        else:
            state["awake_until"] = now + AWAKE_SECONDS
            print("wake only: Ebo hears you.")
            print("  ->", speak("Ebo hears you."))
        state["ignore_until"] = now + 2.5
        return
    if now < state["awake_until"]:
        state["awake_until"] = 0.0
        print(f"command: {remainder or text}")
        execute_command(remainder or text)
        state["ignore_until"] = now + 2.5
        return
    print("ignored: no wake phrase")


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if not os.environ.get("EBO_MCP_TOKEN", "").strip():
        raise SystemExit("Set EBO_MCP_TOKEN before running this listener.")
    print("Loading speech model...", flush=True)
    model = WhisperModel("base.en", device="cpu", compute_type="int8")
    device = sd.query_devices(kind="input")
    print(f"Mic: {device['name']} (index {device['index']})", flush=True)
    print("Listening for: Hey Ebo", flush=True)
    print("Try: Hey Ebo, take a photo | Hey Ebo, turn left | Hey Ebo, status", flush=True)
    print("Free talk: after wake, just talk. Eye commands: Ebo diamond eyes, Ebo eyes thinking gold.", flush=True)
    set_eye_animation("listening")
    hear_cmb_quantum_ears("", features={})

    audio_queue = queue.Queue()

    def callback(indata, frames, time_info, status):
        if status:
            print(f"mic status: {status}", flush=True)
        audio_queue.put(indata.copy().reshape(-1).astype(np.float32))

    state = {"awake_until": 0.0, "ignore_until": 0.0, "noise_floor": 0.0002}
    with sd.InputStream(
        samplerate=SAMPLE_RATE,
        channels=1,
        dtype="float32",
        blocksize=BLOCK_FRAMES,
        callback=callback,
    ):
        pre_roll = []
        collecting = False
        utterance = []
        speech_seconds = 0.0
        silence_seconds = 0.0
        started_at = 0.0

        while True:
            block = audio_queue.get()
            now = time.time()
            if now < state["ignore_until"]:
                continue
            rms = float(np.sqrt(np.mean(block * block)))
            if not collecting:
                if rms < max(0.003, state["noise_floor"] * 4.0):
                    state["noise_floor"] = (
                        0.995 * state["noise_floor"] + 0.005 * rms
                    )
                threshold = max(0.0035, state["noise_floor"] * 4.0 + 0.002)
                pre_roll.append(block)
                if len(pre_roll) > PRE_ROLL_BLOCKS:
                    pre_roll.pop(0)
                if rms > threshold:
                    collecting = True
                    utterance = list(pre_roll)
                    pre_roll = []
                    speech_seconds = BLOCK_SECONDS
                    silence_seconds = 0.0
                    started_at = now
                continue

            utterance.append(block)
            if rms > threshold:
                speech_seconds += BLOCK_SECONDS
                silence_seconds = 0.0
            else:
                silence_seconds += BLOCK_SECONDS
            if (
                silence_seconds >= SILENCE_SECONDS
                and speech_seconds >= 0.12
            ) or (now - started_at >= MAX_UTTERANCE_SECONDS):
                audio = np.concatenate(utterance)
                collecting = False
                utterance = []
                pre_roll = []
                while not audio_queue.empty():
                    try:
                        audio_queue.get_nowait()
                    except queue.Empty:
                        break
                try:
                    text = transcribe(model, audio)
                except Exception as error:
                    print(f"transcribe error: {error}", flush=True)
                    continue
                if text:
                    hear_cmb_quantum_ears(
                        text, features=_audio_ear_features(audio))
                    try:
                        handle_transcript(text, state, time.time())
                    except (urllib.error.URLError, RuntimeError, OSError) as error:
                        print(f"MCP error: {error}", flush=True)


if __name__ == "__main__":
    main()
