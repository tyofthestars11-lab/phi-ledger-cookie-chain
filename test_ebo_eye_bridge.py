"""Connected-path test for the local EBO eye bridge.

Stubs the Enabot cloud and the Agora RTM/RTC SDK so the bridge runs its full
login, session, connect, health and diamond eye publish path without hardware.
"""
import importlib.util
import json
import os
import sys
import threading
import time
import types
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent
BRIDGE_DIR = ROOT / "workspace" / "ebo-eye-bridge"
EYE_PAYLOAD = {
    "status": 0,
    "mode": 3,
    "dynamicEyes": {"autoFollow": False, "styleId": 1},
    "timeEyes": {"styleId": 1},
    "customEyes": {"timeStyle": 0},
}


class FakeCloud:
    calls = []

    def __init__(self, host=None):
        self.host = host

    def login(self, email, password, region="US", device_id=None, app_token=""):
        FakeCloud.calls.append(("login", email, region, self.host))
        return {"code": 200, "msg": "ok"}

    def robots(self):
        FakeCloud.calls.append(("robots",))
        return {"data": {"list": [{"robot_info": {"robot_id": 1609, "robot_name": "Test EBO"}}]}}


def fake_build_session(client, robot_id, app_id):
    FakeCloud.calls.append(("session", robot_id, app_id))
    return {
        "app_id": app_id,
        "rtm_user": "fz_us_ebox-prod_1609",
        "rtm_token": "rtm-test-token",
        "rtc_uid": "77",
        "rtc_token": "rtc-test-token",
        "rtc_channel": "test-channel",
        "robot_rtm": "robot_rtm_1609",
        "robot_rtc_uid": "88",
        "sid": "SID-ECHO",
        "captured_at": int(time.time()),
    }


class FakeAgoraServiceConfig:
    def __init__(self, **kwargs):
        self.__dict__.update(kwargs)


class FakeRTCConnConfig(FakeAgoraServiceConfig):
    pass


class FakeRtcConnectionPublishConfig(FakeAgoraServiceConfig):
    pass


class FakeRtmConfig(FakeAgoraServiceConfig):
    pass


class FakePublishOptions(FakeAgoraServiceConfig):
    pass


class FakeSubscribeOptions(FakeAgoraServiceConfig):
    pass


class FakeClientRoleType:
    CLIENT_ROLE_BROADCASTER = 1


class FakeChannelProfileType:
    CHANNEL_PROFILE_LIVE_BROADCASTING = 1


class FakeRtmChannelType:
    RTM_CHANNEL_TYPE_USER = 1


class FakeRtmMessageType:
    RTM_MESSAGE_TYPE_BINARY = 2


class FakeRtcObserverBase:
    pass


class FakeRtmHandlerBase:
    pass


class FakeRtcConnectionClass:
    def _on_capabilities_changed(self, caps_list):
        return None


class FakeRtc:
    instances = []

    def __init__(self, ccfg, pcfg):
        self.ccfg = ccfg
        self.pcfg = pcfg
        self.observer = None
        self.token = None
        self.channel = None
        self.uid = None
        self.connected = False
        self.disconnected = False
        FakeRtc.instances.append(self)

    def register_observer(self, observer):
        self.observer = observer

    def connect(self, token, channel, uid):
        self.token = token
        self.channel = channel
        self.uid = uid
        self.connected = True
        if self.observer is not None:
            self.observer.on_connected(self, None, 0)
            self.observer.on_user_joined(self, "88")
        return 0

    def disconnect(self):
        self.disconnected = True


class FakeAgoraService:
    instances = []

    def __init__(self):
        self.initialized = False
        self.config = None
        self.connection = None
        FakeAgoraService.instances.append(self)

    def initialize(self, config):
        self.config = config
        self.initialized = True

    def create_rtc_connection(self, ccfg, pcfg):
        self.connection = FakeRtc(ccfg, pcfg)
        return self.connection


class FakeRtmClient:
    instances = []

    def __init__(self, config):
        self.config = config
        self.logged_in_token = None
        self.subscriptions = []
        self.published = []
        self.logged_out = False
        FakeRtmClient.instances.append(self)

    def login(self, token):
        self.logged_in_token = token
        return 0, None

    def subscribe(self, peer, options):
        self.subscriptions.append(peer)
        return 0, None

    def publish(self, peer, payload, options):
        raw = payload.decode("utf-8") if isinstance(payload, (bytes, bytearray)) else payload
        self.published.append((peer, json.loads(raw), options))
        return 0, None

    def logout(self):
        self.logged_out = True

    def get_error_reason(self, code):
        return "fake-agora-error-%s" % code


def fake_create_rtm_client(config):
    return FakeRtmClient(config)


def install_stubs():
    ebo_cloud = types.ModuleType("ebo_cloud")
    ebo_cloud.EboCloud = FakeCloud
    ebo_cloud.build_bridge_session_from = fake_build_session
    sys.modules["ebo_cloud"] = ebo_cloud

    agora = types.ModuleType("agora")
    agora.__path__ = []
    sys.modules["agora"] = agora
    rtc = types.ModuleType("agora.rtc")
    rtc.__path__ = []
    sys.modules["agora.rtc"] = rtc
    rtm = types.ModuleType("agora.rtm")
    rtm.__path__ = []
    sys.modules["agora.rtm"] = rtm
    agora.rtc = rtc
    agora.rtm = rtm

    svc = types.ModuleType("agora.rtc.agora_service")
    svc.AgoraService = FakeAgoraService
    svc.AgoraServiceConfig = FakeAgoraServiceConfig
    sys.modules[svc.__name__] = svc
    rtc.agora_service = svc

    base = types.ModuleType("agora.rtc.agora_base")
    base.RTCConnConfig = FakeRTCConnConfig
    base.ClientRoleType = FakeClientRoleType
    base.ChannelProfileType = FakeChannelProfileType
    base.RtcConnectionPublishConfig = FakeRtcConnectionPublishConfig
    sys.modules[base.__name__] = base
    rtc.agora_base = base

    obs = types.ModuleType("agora.rtc.rtc_connection_observer")
    obs.IRTCConnectionObserver = FakeRtcObserverBase
    sys.modules[obs.__name__] = obs
    rtc.rtc_connection_observer = obs

    conn = types.ModuleType("agora.rtc.rtc_connection")
    conn.RTCConnection = FakeRtcConnectionClass
    sys.modules[conn.__name__] = conn
    rtc.rtc_connection = conn

    rtm_client = types.ModuleType("agora.rtm.rtm_client")
    rtm_client.create_rtm_client = fake_create_rtm_client
    sys.modules[rtm_client.__name__] = rtm_client
    rtm.rtm_client = rtm_client

    rtm_base = types.ModuleType("agora.rtm.rtm_base")
    rtm_base.RtmConfig = FakeRtmConfig
    rtm_base.PublishOptions = FakePublishOptions
    rtm_base.SubscribeOptions = FakeSubscribeOptions
    rtm_base.RtmChannelType = FakeRtmChannelType
    rtm_base.RtmMessageType = FakeRtmMessageType
    rtm_base.IRtmEventHandler = FakeRtmHandlerBase
    sys.modules[rtm_base.__name__] = rtm_base
    rtm.rtm_base = rtm_base


def load_bridge():
    install_stubs()
    bridge_dir = str(BRIDGE_DIR)
    if bridge_dir not in sys.path:
        sys.path.insert(0, bridge_dir)
    spec = importlib.util.spec_from_file_location("ebo_eye_bridge_connected_test", BRIDGE_DIR / "bridge.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


class EyeBridgeConnectedPathTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bridge = load_bridge()

    def setUp(self):
        FakeCloud.calls.clear()
        FakeRtmClient.instances.clear()
        FakeRtc.instances.clear()
        FakeAgoraService.instances.clear()
        self.env_patch = mock.patch.dict(os.environ, {
            "EBO_EMAIL": "test@example.com",
            "EBO_PASSWORD": "test-password",
            "EBO_PAYLOAD_KEY": "0123456789abcdef",
            "EBO_SIGN_KEY": "fedcba9876543210",
            "EBO_REGION": "US",
            "EBO_HOST": "ebox-us.enabotserverintl.com",
            "EBO_ROBOT_ID": "",
            "EBO_BRIDGE_TOKEN": "test-bridge-token",
            "EBO_APP_ID": "941ef1b4f14743fc8fdcf96b9331ca01",
        }, clear=False)
        self.env_patch.start()
        self.bridge.BRIDGE = self.bridge.AgoraEyeConnection()
        self.server = self.bridge.ThreadingHTTPServer(
            ("127.0.0.1", 0), self.bridge.Handler)
        self.server_thread = threading.Thread(
            target=self.server.serve_forever, daemon=True)
        self.server_thread.start()
        self.base = "http://127.0.0.1:%d" % self.server.server_address[1]

    def tearDown(self):
        self.bridge.BRIDGE.stop.set()
        if self.bridge.BRIDGE.thread is not None:
            self.bridge.BRIDGE.thread.join(timeout=2)
        self.bridge.BRIDGE._disconnect_quietly()
        self.server.shutdown()
        self.server.server_close()
        self.server_thread.join(timeout=2)
        self.env_patch.stop()

    def request(self, path, method="GET", body=None, token=None):
        headers = {"Accept": "application/json"}
        data = None
        if body is not None:
            data = json.dumps(body).encode("utf-8")
            headers["Content-Type"] = "application/json"
        if token is not None:
            headers["X-Eye-Bridge-Token"] = token
        req = urllib.request.Request(
            self.base + path, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=5) as response:
                return response.getcode(), json.load(response)
        except urllib.error.HTTPError as error:
            return error.code, json.loads(error.read().decode("utf-8") or "{}")

    def wait_connected(self):
        deadline = time.time() + 5
        while time.time() < deadline:
            health = self.bridge.BRIDGE.health()
            if (health.get("state") == "EBO_EYE_BRIDGE_CONNECTED"
                    and health.get("rtm_connected")
                    and health.get("rtc_state") == "connected"):
                return health
            time.sleep(0.05)
        self.fail("bridge did not connect: %r" % (self.bridge.BRIDGE.health(),))

    def test_connected_path_sends_diamond_eye_command_without_nested_health(self):
        self.bridge.BRIDGE.start()
        health = self.wait_connected()

        logins = [call for call in FakeCloud.calls if call[0] == "login"]
        self.assertEqual(len(logins), 1)
        self.assertEqual(logins[0][1], "test@example.com")
        self.assertEqual(logins[0][2], "US")
        self.assertEqual(logins[0][3], "ebox-us.enabotserverintl.com")
        self.assertIn(("session", 1609, "941ef1b4f14743fc8fdcf96b9331ca01"),
                      FakeCloud.calls)

        rtm = FakeRtmClient.instances[-1]
        self.assertEqual(rtm.logged_in_token, "rtm-test-token")
        self.assertIn("robot_rtm_1609", rtm.subscriptions)
        rtc = FakeRtc.instances[-1]
        self.assertTrue(rtc.connected)
        self.assertEqual(rtc.token, "rtc-test-token")
        self.assertEqual(rtc.channel, "test-channel")
        self.assertEqual(rtc.uid, "77")
        self.assertTrue(any(item.get("id") == 101003
                            for _, item, _ in rtm.published))

        self.assertEqual(health["state"], "EBO_EYE_BRIDGE_CONNECTED")
        self.assertTrue(health["rtm_connected"])
        self.assertEqual(health["rtc_state"], "connected")
        self.assertEqual(health["missing_credentials"], [])
        self.assertEqual(health["quantum_echo"]["state"],
                         "PHINARY_QUANTUM_ECHO_CARRIER_READY")

        code, body = self.request(
            "/eyes", "POST",
            {"state": "diamond", "color": "gold", "color2": "cyan"},
            token="test-bridge-token")
        self.assertEqual(code, 200)
        self.assertEqual(body["ok"], "PHINARY_ON")
        self.assertEqual(body["state"], "PHINARY_QUANTUM_ECHO_EYE_APPLIED")
        self.assertTrue(body["applied"])
        self.assertEqual(body["quantum_echo"]["state"],
                         "PHINARY_QUANTUM_ECHO_VERIFIED")
        self.assertTrue(body["quantum_echo"]["echo"]["carrier_verified"])
        self.assertEqual(body["quantum_echo"]["echo"]["backward_error_deg"], 0.0)
        self.assertEqual(body["quantum_echo"]["diamond_braced_return"]["state"],
                         "PHINARY_ON")
        self.assertEqual(body["mapped"]["preset"], "Custom")
        self.assertEqual(body["mapped"]["mode"], 3)
        self.assertEqual(body["mapped"]["opcode"], 104057)
        self.assertEqual(body["mapped"]["payload"], EYE_PAYLOAD)
        self.assertFalse(body["mapped"]["colors_applied"])

        # Eye responses must not carry a duplicate nested health block.
        self.assertNotIn("bridge", body)
        self.assertNotIn("missing", body)
        self.assertNotIn("protocol", body)
        self.assertNotIn("config", body)
        self.assertNotIn("payload", body["quantum_echo"]["request"])
        self.assertNotIn("colors_note", body["quantum_echo"]["request"])
        self.assertEqual(body["quantum_echo"]["request"]["state"], "diamond")
        self.assertEqual(body["quantum_echo"]["request"]["opcode"], 104057)
        self.assertLess(len(json.dumps(body)), 5000)

        eye_messages = [item for _, item, _ in rtm.published
                        if item.get("id") == 104057]
        self.assertEqual(len(eye_messages), 1)
        sent = eye_messages[0]
        self.assertEqual(sent.get("data"), EYE_PAYLOAD)
        self.assertEqual(sent.get("sid"), "SID-ECHO")
        self.assertEqual(sent.get("type"), 0)
        self.assertIn("timestamp", sent)
        self.assertEqual(body["sent"]["id"], 104057)
        self.assertEqual(body["sent"]["data"], EYE_PAYLOAD)

    def test_missing_credentials_eye_response_is_trimmed(self):
        with mock.patch.dict(os.environ, {
            "EBO_EMAIL": "",
            "EBO_PASSWORD": "",
            "EBO_PAYLOAD_KEY": "",
            "EBO_SIGN_KEY": "",
        }, clear=False):
            code, body = self.request(
                "/eyes", "POST",
                {"state": "diamond", "color": "gold", "color2": "cyan"},
                token="test-bridge-token")
        self.assertEqual(code, 200)
        self.assertEqual(body["ok"], "PHINARY_REST")
        self.assertEqual(body["state"], "EBO_EYE_BRIDGE_CREDENTIALS_MISSING")
        self.assertFalse(body["applied"])
        self.assertEqual(body["quantum_echo"]["state"],
                         "PHINARY_QUANTUM_ECHO_VERIFIED")
        self.assertNotIn("bridge", body)
        self.assertNotIn("missing", body)
        self.assertEqual(
            [item["env"] for item in body["missing_credentials"]],
            ["EBO_EMAIL", "EBO_PASSWORD", "EBO_PAYLOAD_KEY", "EBO_SIGN_KEY"])
        self.assertNotIn("payload", body["quantum_echo"]["request"])
        self.assertLess(len(json.dumps(body)), 5000)


if __name__ == "__main__":
    unittest.main()
