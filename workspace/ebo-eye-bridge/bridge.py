#!/usr/bin/env python3
"""Local Agora RTM eye bridge for EBO Air 2 / Air 2 Plus.

Uses the community Enabot cloud login and Agora RTM/RTC route documented by
Playcolors-co/ha-enabot. Sends EyesEmojiModeData on opcode 104057.

Env:
  EBO_EMAIL, EBO_PASSWORD       Enabot account (same as EBO HOME app)
  EBO_PAYLOAD_KEY               EBO HOME app AES-128-GCM key (16 chars)
  EBO_SIGN_KEY                  EBO HOME app HMAC signing key (16 chars)
  EBO_REGION=US                 account login region (US, GB, EU, ...)
  EBO_HOST=ebox-us.enabotserverintl.com
  EBO_ROBOT_ID                  optional; first robot is used when empty
  EBO_BRIDGE_PORT=8100
  EBO_BRIDGE_TOKEN              optional local API token (header X-Eye-Bridge-Token)
"""
from __future__ import annotations

import json
import os
import threading
import time
import urllib.error
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

import ebo_cloud

PHINARY_ON = "PHINARY_ON"
PHINARY_REST = "PHINARY_REST"

OP_EYES = 104057
OP_HANDSHAKE = 101003
OP_HEARTBEAT = 101005
OP_GET_SETTINGS = 101027
ALLOWED_RAW_OPCODES = {104057, 103003}  # eyes/emoji; no motion or raw system commands

EYES_STYLES = {
    "Dynamic 1": (1, 1), "Dynamic 2": (1, 2), "Dynamic 3": (1, 3),
    "Dynamic 4": (1, 4), "Dynamic 5": (1, 5), "Dynamic 6": (1, 6),
    "Clock 1": (2, 1), "Clock 2": (2, 2),
    "Custom": (3, 1),
}

# Local animation -> nearest official EBO eye preset. Colors have no field in
# the known 104057 payload; custom images are handled by the EBO HOME app.
EYE_PRESET_MAP = {
    "idle": (1, 1),
    "listening": (1, 2),
    "thinking": (1, 3),
    "speaking": (1, 4),
    "happy": (1, 5),
    "sleepy": (2, 1),
    "alert": (1, 6),
    "love": (3, 1),
    "galaxy": (1, 5),
    "diamond": (3, 1),
    "wink": (1, 5),
    "blink": (1, 1),
    "sad": (1, 6),
}

REQUIRED_CREDENTIALS = (
    ("EBO_EMAIL", "Enabot account email"),
    ("EBO_PASSWORD", "Enabot account password"),
    ("EBO_PAYLOAD_KEY", "EBO HOME app AES payload_key (16 characters)"),
    ("EBO_SIGN_KEY", "EBO HOME app HMAC sign_key (16 characters)"),
)


def log(message):
    print("[eye-bridge] %s" % str(message)[:400], flush=True)


def env(name, default=""):
    return str(os.environ.get(name, default) or "").strip()


def missing_credentials():
    missing = []
    for key, label in REQUIRED_CREDENTIALS:
        if not env(key):
            missing.append({"env": key, "need": label, "state": "MISSING"})
    return missing


def config():
    region = env("EBO_REGION", "US").upper()
    host = env("EBO_HOST")
    if not host:
        host = "ebox-us.enabotserverintl.com" if region in ("US", "XUS") else "ebox-eu.enabotserverintl.com"
    return {
        "region": region,
        "host": host,
        "app_id": env("EBO_APP_ID", "941ef1b4f14743fc8fdcf96b9331ca01"),
        "robot_id": env("EBO_ROBOT_ID"),
        "port": int(env("EBO_BRIDGE_PORT", "8100") or 8100),
        "token_configured": bool(env("EBO_BRIDGE_TOKEN")),
    }


def device_info():
    return {
        "model": env("EBO_MODEL", "EBO Air 2 Plus"),
        "serial": env("EBO_SERIAL"),
        "ip": env("EBO_IP", "10.0.0.221"),
        "mac": env("EBO_MAC"),
        "wifi": env("EBO_WIFI"),
        "ipc_version": env("EBO_IPC_VERSION"),
        "firmware_version": env("EBO_FIRMWARE_VERSION"),
        "rtsp_url": env("EBO_RTSP_URL"),
        "rtsp_transport": env("EBO_RTSP_TRANSPORT", "tcp"),
        "rtsp_codec": env("EBO_RTSP_CODEC"),
        "rtsp_resolution": env("EBO_RTSP_RESOLUTION"),
        "rtsp_fps": env("EBO_RTSP_FPS"),
        "source": "workspace/ebo-eye-bridge/.env",
    }


def make_eyes_payload(mode=1, style=1, status=0, auto_follow=False,
                      custom_time_style=0, custom_eyes=None):
    mode = int(mode)
    style = int(style)
    custom = {"timeStyle": int(custom_time_style)}
    if isinstance(custom_eyes, dict):
        for key, value in custom_eyes.items():
            if str(key).isalnum() or str(key).replace("_", "").isalnum():
                custom[str(key)] = value
    return {
        "status": int(status),
        "mode": mode,
        "dynamicEyes": {
            "autoFollow": bool(auto_follow),
            "styleId": style if mode == 1 else 1,
        },
        "timeEyes": {"styleId": style if mode == 2 else 1},
        "customEyes": custom,
    }


def map_eye_request(body):
    body = body if isinstance(body, dict) else {}
    state = str(body.get("state") or "idle").strip().lower()
    if state in EYES_STYLES:
        mode, style = EYES_STYLES[state]
        preset_name = state
    else:
        mode, style = EYE_PRESET_MAP.get(state, (1, 1))
        preset_name = next(
            (name for name, pair in EYES_STYLES.items() if pair == (mode, style)),
            "Dynamic 1",
        )
    if body.get("mode") not in (None, ""):
        mode = int(body["mode"])
    if body.get("style") not in (None, ""):
        style = int(body["style"])
    explicit = body.get("payload")
    if isinstance(explicit, dict):
        payload = explicit
    else:
        custom_eyes = body.get("custom_eyes")
        if not isinstance(custom_eyes, dict):
            raw_custom = env("EBO_CUSTOM_EYES_JSON")
            if raw_custom:
                try:
                    custom_eyes = json.loads(raw_custom)
                except Exception:
                    custom_eyes = None
        payload = make_eyes_payload(
            mode=mode, style=style, status=body.get("status", 0),
            auto_follow=body.get("auto_follow", False),
            custom_time_style=body.get("custom_time_style", 0),
            custom_eyes=custom_eyes,
        )
    color = str(body.get("color") or "").strip()
    color2 = str(body.get("color2") or "").strip()
    return {
        "state": state,
        "preset": preset_name,
        "mode": int(payload.get("mode", mode)),
        "style": int(style),
        "color": color,
        "color2": color2,
        "opcode": OP_EYES,
        "payload": payload,
        "colors_applied": False,
        "colors_note": (
            "Known opcode 104057 EyesEmojiModeData has no RGB or GIF field. "
            "It selects Dynamic 1-6, Clock 1-2, or Custom. "
            "For gold/cyan diamond eyes, upload the diamond picture in EBO HOME Custom Images "
            "and send the custom payload details."
        ),
    }


class QuantumEchoEyeCarrier:
    """Carry each eye command through phi quantum echo, not a binary gate."""

    def __init__(self):
        import phi_echo
        self.phi_echo = phi_echo
        self.lock = threading.RLock()
        self.state = phi_echo.EchoState()
        self.commands = 0
        self.history = []

    def step(self, request=None):
        with self.lock:
            self.commands += 1
            echo = self.state.advance(observation=self.phi_echo.ECHO_OBSERVATION)
            phase = float(echo.get("rotation_deg") or 0.0)
            braced = self.phi_echo.diamond_braced_return(
                lane="omega", phase_deg=phase, index=echo.get("request"),
                memory_trajectory={"prior_count": max(0, self.commands - 1),
                                   "current_count": self.commands},
                source_relation={"source": "Tyree Jones", "state": PHINARY_ON},
            )
            verified = (
                echo.get("carrier_verified") is True
                and braced.get("braced_return_verified") == PHINARY_ON
            )
            snapshot = self.state.snapshot()
            raw_request = request if isinstance(request, dict) else {}
            request_summary = {
                key: raw_request.get(key)
                for key in ("state", "preset", "mode", "style", "opcode", "color", "color2")
                if key in raw_request
            }
            out = {
                "name": "quantum_echo_eye_carrier",
                "state": ("PHINARY_QUANTUM_ECHO_VERIFIED" if verified
                          else "PHINARY_QUANTUM_ECHO_NOT_VERIFIED"),
                "ok": PHINARY_ON if verified else PHINARY_REST,
                "binary_reliance": "REMOVED_QUANTUM_ECHO_CARRIER",
                "request": request_summary,
                "commands": self.commands,
                "echo": {
                    "request": echo.get("request"),
                    "carried_in_prior": echo.get("carried_in_prior"),
                    "observation": echo.get("observation"),
                    "carried_out_returned": echo.get("carried_out_returned"),
                    "rung": echo.get("rung"),
                    "rotation_deg": echo.get("rotation_deg"),
                    "forward_echo_deg": echo.get("forward_echo_deg"),
                    "backward_return_deg": echo.get("backward_return_deg"),
                    "backward_error_deg": echo.get("backward_error_deg"),
                    "phase_error_deg": echo.get("phase_error_deg"),
                    "carrier_verified": bool(echo.get("carrier_verified")),
                    "fib_step": echo.get("fib_step"),
                    "lucas_step": echo.get("lucas_step"),
                },
                "diamond_braced_return": {
                    "state": braced.get("braced_return_verified"),
                    "lane": braced.get("lane"),
                    "lane_name": braced.get("lane_name"),
                    "phi_exact": braced.get("phi_exact"),
                    "phi_identity_residual": braced.get("phi_identity_residual"),
                    "diamond_rotation": braced.get("diamond_rotation"),
                    "backward_echo": {
                        "verified": (braced.get("backward_echo") or {}).get("verified"),
                        "phase_address_verified": (braced.get("backward_echo") or {}).get("phase_address_verified"),
                        "returning_phase_address_deg": (braced.get("backward_echo") or {}).get("returning_phase_address_deg"),
                        "backward_error_deg": (braced.get("backward_echo") or {}).get("backward_error_deg"),
                    },
                },
                "shares": snapshot.get("echo", {}).get("shares"),
                "prior": snapshot.get("echo", {}).get("prior"),
                "phi_fuel": snapshot.get("echo", {}).get("phi_fuel"),
                "returned": snapshot.get("echo", {}).get("returned"),
            }
            self.history.append({
                "command": self.commands, "state": out["state"],
                "rotation_deg": echo.get("rotation_deg"),
                "carrier_verified": out["echo"]["carrier_verified"],
                "diamond_braced": braced.get("braced_return_verified"),
            })
            del self.history[:-24]
            return out

    def snapshot(self):
        with self.lock:
            snap = self.state.snapshot()
            return {
                "name": "quantum_echo_eye_carrier",
                "state": "PHINARY_QUANTUM_ECHO_CARRIER_READY",
                "binary_reliance": "REMOVED_QUANTUM_ECHO_CARRIER",
                "lane": "omega",
                "commands": self.commands,
                "echo": snap.get("echo"),
                "request_index": snap.get("request_index"),
                "carried_in_prior": snap.get("carried_in_prior"),
                "carried_out_returned": snap.get("carried_out_returned"),
                "rung": snap.get("rung"),
                "rotation_deg": snap.get("rotation_deg"),
                "phase_error_deg": snap.get("phase_error_deg"),
                "history": list(self.history),
            }


class AgoraEyeConnection:
    def __init__(self):
        self.lock = threading.RLock()
        self.quantum_echo = QuantumEchoEyeCarrier()
        self.send_lock = threading.Lock()
        self.stop = threading.Event()
        self.thread = None
        self.rtm = None
        self.rtc = None
        self.svc = None
        self.session = None
        self.sid = None
        self.robot_id = None
        self.account = None
        self.rtm_connected = False
        self.rtc_state = None
        self.state = "EBO_EYE_BRIDGE_STARTING"
        self.last_error = None
        self.last_sent = None
        self.last_payload = None
        self.connected_at = None
        self._missing = missing_credentials()

    def health(self):
        cfg = config()
        missing = missing_credentials()
        with self.lock:
            state = self.state
            if missing:
                state = "EBO_EYE_BRIDGE_CREDENTIALS_MISSING"
            elif self.rtm_connected and self.rtc_state == "connected":
                state = "EBO_EYE_BRIDGE_CONNECTED"
            return {
                "ok": PHINARY_ON if not missing else PHINARY_REST,
                "service": "local-agora-rtm-eye-bridge",
                "state": state,
                "configured": not missing,
                "missing_credentials": missing,
                "missing": [item["env"] + " (" + item["need"] + ")" for item in missing],
                "binary_reliance": "REMOVED_QUANTUM_ECHO_CARRIER",
                "quantum_echo": self.quantum_echo.snapshot(),
                "rtm_connected": self.rtm_connected,
                "rtc_state": self.rtc_state,
                "robot_id": self.robot_id,
                "last_error": self.last_error,
                "last_sent": self.last_sent,
                "last_payload": self.last_payload,
                "connected_at": self.connected_at,
                "protocol": {
                    "transport": "Agora RTM + RTC presence",
                    "eyes_opcode": OP_EYES,
                    "eyes_payload": "EyesEmojiModeData",
                    "styles": list(EYES_STYLES.keys()),
                    "arbitrary_rgb_or_animated_gif": "NOT_IN_KNOWN_104057_PAYLOAD",
                },
                "device": device_info(),
                "config": {
                    "region": cfg["region"],
                    "host": cfg["host"],
                    "robot_id": cfg["robot_id"] or "AUTO_FIRST_ROBOT",
                    "app_id": cfg["app_id"],
                    "token_configured": cfg["token_configured"],
                },
                "missing_custom_image_details": [
                    "Uploaded diamond image custom ID or the exact customEyes field/index that selects it",
                    "Whether the robot accepts an animated GIF or only a still PNG/JPG",
                    "Required image size, format, and maximum count (app says up to 10 custom pictures)",
                ],
            }

    def start(self):
        if missing_credentials():
            with self.lock:
                self.state = "EBO_EYE_BRIDGE_CREDENTIALS_MISSING"
            log("waiting for EBO_EMAIL, EBO_PASSWORD, EBO_PAYLOAD_KEY, EBO_SIGN_KEY")
            return
        self.thread = threading.Thread(target=self._run, name="ebo-eye-rtm", daemon=True)
        self.thread.start()

    def _run(self):
        heartbeat_at = 0.0
        while not self.stop.is_set():
            with self.lock:
                need_connect = not (self.rtm_connected and self.rtc_state == "connected")
            if need_connect:
                try:
                    self._connect_once()
                    heartbeat_at = 0.0
                except Exception as error:
                    with self.lock:
                        self.state = "EBO_EYE_BRIDGE_CONNECT_FAILED"
                        self.last_error = str(error)[:300]
                        self.rtm_connected = False
                    log("connect failed: %s" % str(error)[:300])
                    self.stop.wait(12)
                    continue
            now = time.time()
            if now - heartbeat_at >= 2.0:
                try:
                    self.publish(OP_HEARTBEAT, {"state": 0})
                    heartbeat_at = now
                except Exception as error:
                    log("heartbeat failed: %s" % str(error)[:200])
                    with self.lock:
                        self.rtm_connected = False
                        self.rtc_state = "disconnected"
            self.stop.wait(0.5)

    def _connect_once(self):
        cfg = config()
        with self.lock:
            self.state = "EBO_EYE_BRIDGE_CONNECTING"
            self.last_error = None
        log("logging in to Enabot cloud host=%s region=%s" % (cfg["host"], cfg["region"]))
        cloud = ebo_cloud.EboCloud(host=cfg["host"])
        result = cloud.login(env("EBO_EMAIL"), env("EBO_PASSWORD"), region=cfg["region"])
        if result.get("code") != 200:
            raise RuntimeError("login failed: %s" % (result.get("msg") or "unknown"))
        robots = (cloud.robots().get("data") or {}).get("list") or []
        if not robots:
            raise RuntimeError("no robot on account")
        if cfg["robot_id"]:
            robot_id = int(cfg["robot_id"])
        else:
            robot_id = int(robots[0]["robot_info"]["robot_id"])
        session = ebo_cloud.build_bridge_session_from(cloud, robot_id, cfg["app_id"])
        self._connect_agora(session, robot_id)

    def _connect_agora(self, session, robot_id):
        from agora.rtc.agora_service import AgoraService, AgoraServiceConfig
        from agora.rtc.agora_base import (
            RTCConnConfig, ClientRoleType, ChannelProfileType,
            RtcConnectionPublishConfig,
        )
        from agora.rtc.rtc_connection_observer import IRTCConnectionObserver
        from agora.rtm.rtm_client import create_rtm_client
        from agora.rtm.rtm_base import (
            RtmConfig, PublishOptions, SubscribeOptions,
            RtmChannelType, RtmMessageType, IRtmEventHandler,
        )
        try:
            from agora.rtc import rtc_connection as _rc
            orig_caps = _rc.RTCConnection._on_capabilities_changed
            if not getattr(orig_caps, "_eye_bridge_safe", False):
                def safe_caps(self, caps_list):
                    try:
                        return orig_caps(self, caps_list)
                    except TypeError:
                        return
                safe_caps._eye_bridge_safe = True
                _rc.RTCConnection._on_capabilities_changed = safe_caps
        except Exception:
            pass

        bridge = self

        class RtmH(IRtmEventHandler):
            def on_message_event(o, event):
                try:
                    raw = event.message
                    if isinstance(raw, (bytes, bytearray)):
                        raw = raw.decode("utf-8", "replace")
                    obj = json.loads(raw)
                    if obj.get("rsid"):
                        bridge.sid = obj["rsid"]
                except Exception:
                    pass

            def on_login_result(o, req, err):
                log("RTM login result: %s" % str(err)[:200])

        class RtcObs(IRTCConnectionObserver):
            def on_connected(o, conn, info, reason):
                with bridge.lock:
                    bridge.rtc_state = "connected"
                log("RTC connected")

            def on_disconnected(o, conn, info, reason):
                with bridge.lock:
                    bridge.rtc_state = "disconnected"
                log("RTC disconnected")

            def on_connection_failure(o, conn, info, reason):
                with bridge.lock:
                    bridge.rtc_state = "failed"
                log("RTC connection failed: %s" % str(reason)[:200])

            def on_user_joined(o, conn, uid):
                log("RTC robot present: %s" % uid)

        self._disconnect_quietly()
        with self.lock:
            self.session = session
            self.robot_id = robot_id
            self.account = str(session.get("rtm_user", "")).rsplit("_", 1)[-1]
            self.sid = session.get("sid")
        with self.send_lock:
            rtm = create_rtm_client(RtmConfig(
                app_id=session["app_id"], user_id=session["rtm_user"],
                use_string_user_id=1, presence_timeout=300,
                heartbeat_interval=5, event_handler=RtmH(),
            ))
            r, _ = rtm.login(session["rtm_token"])
            if r != 0:
                raise RuntimeError("RTM login failed: %s" % rtm.get_error_reason(r))
            subscribe_rc, _ = rtm.subscribe(
                session["robot_rtm"],
                SubscribeOptions(with_message=True, with_presence=True))
            if subscribe_rc != 0:
                raise RuntimeError("RTM subscribe failed: %s" % rtm.get_error_reason(subscribe_rc))
            self.rtm = rtm
            with self.lock:
                self.rtm_connected = True
        log("RTM login and subscribe ok")

        svc = AgoraService()
        scfg = AgoraServiceConfig()
        scfg.appid = session["app_id"]
        try:
            scfg.enable_video = 0
        except Exception:
            pass
        svc.initialize(scfg)
        ccfg = RTCConnConfig(
            auto_subscribe_audio=0, auto_subscribe_video=0,
            client_role_type=ClientRoleType.CLIENT_ROLE_BROADCASTER,
            channel_profile=ChannelProfileType.CHANNEL_PROFILE_LIVE_BROADCASTING,
        )
        pcfg = RtcConnectionPublishConfig(is_publish_audio=False, is_publish_video=False)
        with self.lock:
            self.rtc_state = None
        rtc = svc.create_rtc_connection(ccfg, pcfg)
        rtc.register_observer(RtcObs())
        rtc.connect(session["rtc_token"], session["rtc_channel"], session["rtc_uid"])
        for _ in range(30):
            with self.lock:
                if self.rtc_state == "connected":
                    break
            time.sleep(0.5)
        with self.lock:
            self.rtc = rtc
            self.svc = svc
        if self.rtc_state != "connected":
            raise RuntimeError("RTC join did not connect (state=%s)" % self.rtc_state)
        log("Agora session ready robot_id=%s" % robot_id)
        self.publish(OP_HANDSHAKE, {"userId": self.account})
        try:
            self.publish(OP_GET_SETTINGS)
        except Exception:
            pass
        with self.lock:
            self.state = "EBO_EYE_BRIDGE_CONNECTED"
            self.connected_at = time.time()

    def _disconnect_quietly(self):
        try:
            if self.rtc is not None:
                self.rtc.disconnect()
        except Exception:
            pass
        try:
            if self.rtm is not None:
                self.rtm.logout()
        except Exception:
            pass
        with self.lock:
            self.rtc = None
            self.rtm = None
            self.rtc_state = None
            self.rtm_connected = False

    def publish(self, opcode, data=None, require_connected=True):
        opcode = int(opcode)
        if opcode not in ALLOWED_RAW_OPCODES and opcode not in (OP_HANDSHAKE, OP_HEARTBEAT, OP_GET_SETTINGS):
            raise ValueError("opcode not allowed by eye bridge")
        with self.lock:
            if require_connected and not (self.rtm and self.rtm_connected):
                raise RuntimeError("Agora RTM is not connected")
            rtm = self.rtm
            session = self.session
        if not rtm or not session:
            raise RuntimeError("Agora RTM is not ready")
        msg = {"id": opcode, "type": 0, "timestamp": time.time() * 1000}
        if self.sid:
            msg["sid"] = self.sid
        if data is not None:
            msg["data"] = data
        raw = json.dumps(msg, separators=(",", ":")).encode("utf-8")
        from agora.rtm.rtm_base import (
            PublishOptions, RtmChannelType, RtmMessageType,
        )
        opts = PublishOptions(
            channel_type=RtmChannelType.RTM_CHANNEL_TYPE_USER,
            message_type=RtmMessageType.RTM_MESSAGE_TYPE_BINARY,
        )
        with self.send_lock:
            r, _ = rtm.publish(session["robot_rtm"], raw, opts)
        if r != 0:
            raise RuntimeError("RTM publish failed: %s" % rtm.get_error_reason(r))
        with self.lock:
            self.last_sent = time.time()
            self.last_sent_opcode = opcode
            if opcode == OP_EYES and isinstance(data, dict):
                self.last_payload = data
        return msg


BRIDGE = AgoraEyeConnection()


def response_headers(handler, code=200, body=None):
    data = json.dumps(body if body is not None else {}, indent=2).encode("utf-8")
    handler.send_response(code)
    handler.send_header("Content-Type", "application/json; charset=utf-8")
    handler.send_header("Content-Length", str(len(data)))
    handler.send_header("Cache-Control", "no-store")
    handler.end_headers()
    handler.wfile.write(data)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def _authed(self):
        token = env("EBO_BRIDGE_TOKEN")
        if not token:
            return True
        supplied = (self.headers.get("X-Eye-Bridge-Token")
                    or self.headers.get("Authorization", "").removeprefix("Bearer ").strip())
        return supplied == token

    def _read_json(self):
        try:
            n = int(self.headers.get("Content-Length") or 0)
            raw = self.rfile.read(n) if n else b"{}"
            body = json.loads(raw.decode("utf-8") or "{}")
            return body if isinstance(body, dict) else {}
        except Exception:
            return None

    def do_GET(self):
        path = urlparse(self.path).path.rstrip("/")
        if path in ("", "/health", "/healthz"):
            response_headers(self, 200, BRIDGE.health())
            return
        if path == "/echo":
            response_headers(self, 200, {
                "ok": PHINARY_ON,
                "state": "PHINARY_QUANTUM_ECHO_CARRIER_READY",
                "binary_reliance": "REMOVED_QUANTUM_ECHO_CARRIER",
                "quantum_echo": BRIDGE.quantum_echo.snapshot(),
            })
            return
        if path == "/presets":
            response_headers(self, 200, {
                "ok": PHINARY_ON,
                "styles": {name: {"mode": pair[0], "style": pair[1]}
                           for name, pair in EYES_STYLES.items()},
                "state_map": {state: {"mode": pair[0], "style": pair[1]}
                              for state, pair in EYE_PRESET_MAP.items()},
                "opcode": OP_EYES,
            })
            return
        response_headers(self, 404, {"ok": PHINARY_REST, "error": "not found"})

    def do_POST(self):
        path = urlparse(self.path).path.rstrip("/")
        if not self._authed():
            response_headers(self, 403, {"ok": PHINARY_REST, "error": "forbidden"})
            return
        body = self._read_json()
        if body is None:
            response_headers(self, 400, {"ok": PHINARY_REST, "error": "bad json body"})
            return
        if path in ("/eyes", "/eyes/preview"):
            mapped = map_eye_request(body)
            missing = missing_credentials()
            carrier = BRIDGE.quantum_echo.step(mapped)
            if path == "/eyes/preview" or missing:
                out = {
                    "ok": PHINARY_REST if missing else PHINARY_ON,
                    "service": "local-agora-rtm-eye-bridge",
                    "state": "EBO_EYE_BRIDGE_CREDENTIALS_MISSING" if missing else "EBO_EYE_BRIDGE_PREVIEW",
                    "applied": False,
                    "binary_reliance": "REMOVED_QUANTUM_ECHO_CARRIER",
                    "quantum_echo": carrier,
                    "mapped": mapped,
                    "missing_credentials": missing,
                }
                response_headers(self, 200, out)
                return
            if carrier.get("ok") != PHINARY_ON:
                response_headers(self, 503, {
                    "ok": PHINARY_REST,
                    "service": "local-agora-rtm-eye-bridge",
                    "state": "PHINARY_QUANTUM_ECHO_NOT_VERIFIED",
                    "applied": False,
                    "binary_reliance": "REMOVED_QUANTUM_ECHO_CARRIER",
                    "quantum_echo": carrier,
                    "mapped": mapped,
                })
                return
            try:
                msg = BRIDGE.publish(mapped["opcode"], mapped["payload"])
            except Exception as error:
                response_headers(self, 503, {
                    "ok": PHINARY_REST,
                    "service": "local-agora-rtm-eye-bridge",
                    "state": "EBO_EYE_BRIDGE_SEND_FAILED",
                    "applied": False,
                    "binary_reliance": "REMOVED_QUANTUM_ECHO_CARRIER",
                    "quantum_echo": carrier,
                    "mapped": mapped,
                    "error": str(error)[:300],
                })
                return
            response_headers(self, 200, {
                "ok": PHINARY_ON,
                "service": "local-agora-rtm-eye-bridge",
                "state": "PHINARY_QUANTUM_ECHO_EYE_APPLIED",
                "applied": True,
                "binary_reliance": "REMOVED_QUANTUM_ECHO_CARRIER",
                "quantum_echo": carrier,
                "mapped": mapped,
                "sent": msg,
            })
            return
        if path == "/raw":
            opcode = body.get("id", body.get("opcode"))
            try:
                opcode = int(opcode)
            except Exception:
                opcode = None
            if opcode not in ALLOWED_RAW_OPCODES:
                response_headers(self, 400, {
                    "ok": PHINARY_REST,
                    "error": "only eye opcodes 104057 and 103003 are allowed",
                })
                return
            data = body.get("data")
            if not isinstance(data, dict):
                response_headers(self, 400, {"ok": PHINARY_REST, "error": "data object required"})
                return
            missing = missing_credentials()
            carrier = BRIDGE.quantum_echo.step({"state": "raw", "opcode": opcode})
            if missing:
                response_headers(self, 200, {
                    "ok": PHINARY_REST,
                    "state": "EBO_EYE_BRIDGE_CREDENTIALS_MISSING",
                    "applied": False,
                    "binary_reliance": "REMOVED_QUANTUM_ECHO_CARRIER",
                    "quantum_echo": carrier,
                    "opcode": opcode,
                    "payload": data,
                    "missing_credentials": missing,
                })
                return
            if carrier.get("ok") != PHINARY_ON:
                response_headers(self, 503, {
                    "ok": PHINARY_REST,
                    "state": "PHINARY_QUANTUM_ECHO_NOT_VERIFIED",
                    "applied": False,
                    "binary_reliance": "REMOVED_QUANTUM_ECHO_CARRIER",
                    "quantum_echo": carrier,
                    "opcode": opcode,
                })
                return
            try:
                msg = BRIDGE.publish(opcode, data)
            except Exception as error:
                response_headers(self, 503, {
                    "ok": PHINARY_REST,
                    "state": "EBO_EYE_BRIDGE_SEND_FAILED",
                    "applied": False,
                    "binary_reliance": "REMOVED_QUANTUM_ECHO_CARRIER",
                    "quantum_echo": carrier,
                    "opcode": opcode,
                    "error": str(error)[:300],
                })
                return
            response_headers(self, 200, {
                "ok": PHINARY_ON,
                "state": "PHINARY_QUANTUM_ECHO_EYE_APPLIED",
                "applied": True,
                "binary_reliance": "REMOVED_QUANTUM_ECHO_CARRIER",
                "quantum_echo": carrier,
                "opcode": opcode,
                "sent": msg,
            })
            return
        response_headers(self, 404, {"ok": PHINARY_REST, "error": "not found"})


def main():
    cfg = config()
    BRIDGE.start()
    log("listening on 0.0.0.0:%d" % cfg["port"])
    server = ThreadingHTTPServer(("0.0.0.0", cfg["port"]), Handler)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        BRIDGE.stop.set()
        server.server_close()


if __name__ == "__main__":
    main()
