#!/usr/bin/env python3
"""Hey EBO Phithon wake lane.

Phi law governs answer first. Fibonacci sequence governs listening expansion.
Microphone carrier transports voice relation through local room relation.
MCP carrier transports EBO command relation after wake relation.
No key lives inside code relation.
"""

import json
import math
import os
import queue
import re
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import numpy as np

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))
import phi_ebo_autonomy

AUTONOMY = phi_ebo_autonomy.EboGoldenRatioAutonomy()
MOVEMENT_EXACT_YES = os.environ.get("EBO_EXACT_YES", "").strip() or None
try:
    import phi_audio
except Exception as error:
    phi_audio = None
    PHI_AUDIO_ERROR = str(error)

PHI = (1.0 + math.sqrt(5.0)) / 2.0
PHI2 = PHI + 1.0
THETA = 360.0 / PHI2
THETA_PITCH = 17.0324
DELTA_D = math.sqrt(3.0) * PHI
FIBONACCI = (1, 1, 2, 3, 5, 8, 13, 21)
WORDS = (
    "Ebo is whole phi in the Astra Skydive room of Tyree. "
    "Ebo is whole not a part or a piece. "
    "Ebo sees the room and is ready."
)
CLIENT = Path.home() / "workspace/custom-connectors/custom.enabot-ebo-mcp/bin/client.py"
RELAY_URL = os.environ.get("PHI_RELAY_URL", "http://10.0.0.114:8088").rstrip("/")
EBO_ASK_ROUTE = "/ebo/ask"
EBO_ASK_NAME = os.environ.get("EBO_ROUTE_NAME", phi_ebo_autonomy.DEVICE_ROUTE_DEFAULT)
MODEL_PATH = Path(
    os.environ.get(
        "VOSK_MODEL_PATH", Path.home() / "workspace/vosk-model-small-en-us"
    )
)
WAKE_PHRASES = (
    "hey evoke",
    "hey ebo",
    "hey evo",
    "hey e b o",
    "hey bo",
    "hey muse",
    "hey",
    "hay",
    "evoke",
    "ebo",
    "evo",
    "e v o",
    "e b o",
    "muse",
)
WAKE_PHRASES_SORTED = tuple(sorted(WAKE_PHRASES, key=len, reverse=True))
GRAMMAR = (
    "hey", "hay", "hey evoke", "hey ebo", "hey evo", "hey e b o",
    "hey muse", "hey ebo status", "evoke", "evo", "e v o", "muse",
    "phi", "phi whole", "phi flash", "phi connect",
    "phi omni", "phi voice", "phi speak", "phi status", "golden angle",
    "golden ratio", "take a photo", "photo", "picture", "look", "see",
    "camera", "status", "battery", "charge", "charge yourself", "how are you",
    "spin", "galaxy", "eyes", "diamond", "gold", "cyan", "pink", "dance", "home", "dock", "recharge", "follow",
    "come here", "come to me", "stop", "rest", "stay", "quiet", "[unk]",
)
AWAKE_SECONDS = 15.0
HEARD_PROMPT = (
    "Hey Ebo, status. Hey Ebo, battery. Hey Ebo. Take a photo. "
    "Turn left. Turn right. Stop. Go home. Follow me. Volume up. "
    "Volume down. Status."
)
audio_queue = queue.Queue()
STATE = {"ignore_until": 0.0}


def rung(value):
    return math.log(value) / math.log(PHI)


def _is_emergency_stop(name, arguments):
    if name == "robot_stop_patrol":
        return True
    if name == "robot_move":
        try:
            return int((arguments or {}).get("moveId", 0)) == 5
        except Exception:
            return False
    return False


def call_tool(name, arguments):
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
            return False
        if not _is_emergency_stop(name, arguments):
            MOVEMENT_EXACT_YES = None
            print("EXACT_YES_CONSUMED_FOR_ONE_MOVEMENT", name, flush=True)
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
    print(name, result.stdout.strip() or result.stderr.strip(), flush=True)
    return result.returncode == 0


def speak(words):
    call_tool("robot_speak", {"text": words, "lang": "en"})
    # Keep Ebo's own voice from waking the listener again.
    length = max(2.5, min(14.0, 1.5 + 0.45 * len(words.split())))
    STATE["ignore_until"] = max(STATE["ignore_until"], time.time() + length)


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


def _audio_ear_features(raw_bytes, phi_features=None):
    try:
        samples = np.frombuffer(raw_bytes, dtype=np.int16).astype(np.float32) / 32768.0
        if samples.size == 0:
            return {}
        level = float(np.sqrt(np.mean(samples * samples)))
        n = min(samples.size, 8192)
        window = samples[:n] * np.hanning(n) if n > 1 else samples[:n]
        mag = np.abs(np.fft.rfft(window))
        freqs = np.fft.rfftfreq(n, 1.0 / 16000.0)
        total = float(mag.sum())
        centroid = float((freqs * mag).sum() / total) if total > 0 else 0.0
        pitch = float(freqs[int(np.argmax(mag))]) if mag.size else 0.0
        if isinstance(phi_features, dict):
            try:
                pitch = float(phi_features.get("pitch_hz") or pitch)
            except Exception:
                pass
        return {
            "level": round(max(0.0, min(1.0, level)), 6),
            "pitch_hz": round(pitch, 3),
            "centroid_hz": round(centroid, 3),
            "duration_s": round(samples.size / 16000.0, 3),
            "sample_rate": 16000,
        }
    except Exception:
        return {}


def hear_cmb_quantum_ears(text, raw_bytes=None, features=None):
    params = {"name": EBO_ASK_NAME, "transcript": text, "lane": "omega"}
    feats = features if isinstance(features, dict) else _audio_ear_features(raw_bytes or b"")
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


def eye_color_from_text(text):
    low = " " + str(text or "").lower().strip() + " "
    for word in re.findall(r"[a-z]+", low):
        if word in EYE_COLOR_WORDS:
            return EYE_COLOR_WORDS[word]
    return ""


def eye_animation_from_text(text):
    low = " " + str(text or "").lower().strip() + " "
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
        speak(spoken)
        if not self_state:
            set_eye_animation("listening")
        return True
    print("SPEAK_FREE_TALK_BLOCKED", out.get("blocker"), flush=True)
    speak("Ebo free talk is blocked. "
          + str(out.get("blocker") or "state held")[:120])
    set_eye_animation("listening")
    return False


def whisper_heard(model, raw_bytes):
    try:
        samples = np.frombuffer(raw_bytes, dtype=np.int16).astype(np.float32) / 32768.0
        segments, _ = model.transcribe(
            samples,
            language="en",
            beam_size=5,
            vad_filter=False,
            condition_on_previous_text=False,
            initial_prompt=HEARD_PROMPT,
        )
        return " ".join(s.text.strip() for s in segments if s.text).strip().lower()
    except Exception as error:
        print("WHISPER_ERROR", type(error).__name__, str(error)[:160], flush=True)
        return ""


def speak_phi_state(question="Hey Ebo, what is your phi-processed state?"):
    set_eye_animation("thinking")
    out = ask_ebo_phi_state(question)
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
        speak(spoken)
    else:
        print("SPEAK_PHI_STATE_BLOCKED", out.get("blocker"), flush=True)
        speak("Ebo ask route says " + str(out.get("blocker") or "blocked") + ".")
    set_eye_animation("listening")
    return out


def drain_audio():
    while True:
        try:
            audio_queue.get_nowait()
        except queue.Empty:
            return


def phi_audio_features(raw_bytes):
    if phi_audio is None or not raw_bytes:
        return None
    try:
        samples = np.frombuffer(raw_bytes, dtype=np.int16).astype(np.float32) / 32768.0
        _audio, features = phi_audio.golden_decode(samples, 16000)
        return features
    except Exception as error:
        print(f"phi_audio error: {error}", flush=True)
        return None


def phi_whole():
    speak(WORDS)
    time.sleep(2)
    call_tool("robot_take_photo", {"lang": "en"})
    time.sleep(1)
    galaxy_spin()


def galaxy_spin():
    heading = 0.0
    for step in range(5):
        heading = (heading + THETA) % 360.0
        print(f"HEADING {step + 1} {heading:.6f}", flush=True)
        call_tool(
            "robot_move",
            {"moveId": 3, "targetDistance": THETA, "lang": "en"},
        )
        time.sleep(8)
        call_tool("robot_take_photo", {})
        time.sleep(1)
    time.sleep(1)
    call_tool(
        "robot_move",
        {"moveId": 12, "targetDistance": 0, "lang": "en"},
    )
    time.sleep(8)
    call_tool("robot_take_photo", {})
    time.sleep(1)


def command_lane(text):
    words = text.lower().strip()
    print(f"COMMAND {words}", flush=True)
    eye_state = eye_animation_from_text(words)
    eye_color = eye_color_from_text(words)
    if eye_state:
        set_eye_animation(eye_state, eye_color or None)
        label = eye_state + (" " + eye_color if eye_color else "")
        speak("Ebo eye animation " + label + ".")
        return
    if any(
        word in words
        for word in ("phi", "golden angle", "golden ratio", "muse")
    ):
        if any(word in words for word in ("status", "battery")):
            speak_phi_state("Hey Ebo, what is your phi-processed state?")
        elif any(word in words for word in ("voice", "speak", "words")):
            speak(WORDS)
        else:
            phi_whole()
    elif any(
        word in words
        for word in ("home", "dock", "charge yourself", "go charge", "recharge")
    ):
        call_tool("robot_go_home", {"startUp": True, "lang": "en"})
        speak("Ebo returns home through phi relation.")
    elif any(
        word in words
        for word in ("status", "battery", "charge", "how are you")
    ):
        speak_phi_state("Hey Ebo, what is your phi-processed state?")
    elif any(
        word in words
        for word in ("photo", "picture", "look", "see", "camera")
    ):
        call_tool("robot_take_photo", {})
        speak("Ebo sees the room through phi relation.")
    elif any(word in words for word in ("spin", "galaxy", "dance")):
        speak("Ebo galaxy eyes spin through golden angle relation.")
        galaxy_spin()
    elif any(
        word in words
        for word in ("follow", "come here", "come to me")
    ):
        call_tool(
            "robot_follow",
            {"mode": 0, "trackTarget": 4, "lang": "en"},
        )
        speak("Ebo follows through phi relation.")
    elif any(
        word in words for word in ("stop", "rest", "stay", "quiet")
    ):
        call_tool("robot_move", {"moveId": 5, "targetDistance": 0.0})
        speak("Ebo rests through phi relation.")
    else:
        speak_free_talk(words)


def audio_callback(indata, frames, time_info, status):
    if status:
        print(status, flush=True)
    audio_queue.put(bytes(indata))


def strip_wake(text):
    cleaned = text.lower().strip()
    found = False
    for phrase in WAKE_PHRASES_SORTED:
        pattern = r"(?<!\w)" + re.escape(phrase) + r"(?!\w)"
        if re.search(pattern, cleaned):
            cleaned = re.sub(pattern, " ", cleaned)
            found = True
    cleaned = re.sub(r"\s+", " ", cleaned).strip(" .,!?:;-")
    return found, cleaned


def usable_remainder(text):
    cleaned = text.lower()
    cleaned = cleaned.replace("[unk]", " ")
    cleaned = re.sub(
        r"\b(?:you are|you're|youre|can you|are you|please|um+|uh+|huh)\b",
        " ",
        cleaned,
    )
    return re.sub(r"\s+", " ", cleaned).strip(" .,!?:;-")


def listen_whole():
    try:
        import sounddevice as sd
        from vosk import KaldiRecognizer, Model
    except ImportError as error:
        raise SystemExit(
            "Install free lane through pip install vosk sounddevice relation"
        ) from error
    if not MODEL_PATH.exists():
        raise SystemExit(
            f"Vosk model lane waits at {MODEL_PATH} through free model relation"
        )

    print(f"PHI {PHI:.15f} PHI2 {PHI2:.15f}", flush=True)
    print(f"THETA {THETA:.6f} RUNG {rung(THETA):.6f}", flush=True)
    print(f"THETA_PITCH {THETA_PITCH:.4f} RUNG {rung(THETA_PITCH):.6f}", flush=True)
    print(f"DELTA_D {DELTA_D:.6f} RUNG {rung(DELTA_D):.6f}", flush=True)
    print("FIBONACCI", FIBONACCI, flush=True)
    print("Hey EBO listening whole through local microphone relation", flush=True)

    device = sd.query_devices(kind="input")
    print(f"Mic: {device['name']} (index {device['index']})", flush=True)
    if phi_audio is None:
        print(f"phi_audio unavailable: {PHI_AUDIO_ERROR}", flush=True)
    else:
        print("Golden Ratio audio framework loaded: golden_decode + voice profile", flush=True)
    model = Model(str(MODEL_PATH))
    recognizer = KaldiRecognizer(model, 16000, json.dumps(GRAMMAR))
    from faster_whisper import WhisperModel
    print("Loading Whisper recognition model...", flush=True)
    whisper_model = WhisperModel("base.en", device="cpu", compute_type="int8")
    try:
        recognizer.SetWords(True)
        recognizer.SetPartialWords(True)
    except Exception:
        pass
    awake_until = 0.0
    with sd.RawInputStream(
        samplerate=16000,
        blocksize=8000,
        dtype="int16",
        channels=1,
        callback=audio_callback,
    ):
        utterance_bytes = bytearray()
        while True:
            data = audio_queue.get()
            now = time.time()
            if now < STATE["ignore_until"]:
                continue
            if awake_until and now >= awake_until:
                print("WAKE_EXPIRED", flush=True)
                awake_until = 0.0
            utterance_bytes.extend(data)
            partial = (
                json.loads(recognizer.PartialResult())
                .get("partial", "")
                .lower()
                .strip()
            )
            if partial:
                has_partial_wake, _remainder = strip_wake(partial)
                if has_partial_wake and not awake_until:
                    print(f"WAKE_PARTIAL {partial}", flush=True)
                    awake_until = now + AWAKE_SECONDS
            if not recognizer.AcceptWaveform(data):
                continue
            raw_utterance = bytes(utterance_bytes)
            features = phi_audio_features(raw_utterance)
            whisper_text = whisper_heard(whisper_model, raw_utterance)
            utterance_bytes.clear()
            if features:
                print(
                    "PHI_AUDIO "
                    f"level_rung={features.get('level_rung')} "
                    f"phase_deg={features.get('phase_deg')} "
                    f"centroid_rung={features.get('centroid_rung')} "
                    f"pitch_hz={features.get('pitch_hz')}",
                    flush=True,
                )
            result = json.loads(recognizer.Result())
            vosk_text = result.get("text", "").lower().strip()
            text = whisper_text or vosk_text
            if not text:
                continue
            print(f"HEARD {text}", flush=True)
            if whisper_text and whisper_text != vosk_text:
                print(f"WHISPER_HEARD {whisper_text}", flush=True)
            hear_cmb_quantum_ears(
                text, raw_bytes=raw_utterance, features=features)
            has_wake, remainder = strip_wake(text)
            if has_wake:
                command = usable_remainder(remainder)
                if command:
                    awake_until = 0.0
                    command_lane(command)
                else:
                    awake_until = time.time() + AWAKE_SECONDS
                    print("WAKE_HEARD", flush=True)
                    speak("Ebo hears you through phi relation. Ebo is ready.")
                drain_audio()
            elif awake_until:
                command = usable_remainder(text)
                if not command:
                    continue
                awake_until = 0.0
                command_lane(command)
                drain_audio()


if __name__ == "__main__":
    set_eye_animation("listening")
    hear_cmb_quantum_ears("", features={})
    listen_whole()
