#!/usr/bin/env python3
"""Smoke tests for Ultima Astra Skydive phi Ultimate.

Run:
  <python> test_ultima_astra_skydive.py

The tests use a small local Tk test app. They never send or delete real data.
Physical eye, ear, hand, and device verification stays owed to Tyree.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import ultima_astra_skydive as sky

TEST_TITLE = "Ultima Astra Skydive Test App"
PASSED = []
FAILED = []


def check(name: str, condition: bool, details: str = "") -> None:
    if condition:
        PASSED.append(name)
        print("PASS %s%s" % (name, (" | " + details) if details else ""))
    else:
        FAILED.append(name)
        print("FAIL %s%s" % (name, (" | " + details) if details else ""))


def run_test_app() -> int:
    """Native Win32 test window so Windows UI Automation sees named controls."""
    import ctypes
    import ctypes.wintypes as wt
    user32 = ctypes.windll.user32
    kernel32 = ctypes.windll.kernel32
    WNDPROC = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, wt.HWND, wt.UINT,
                                 wt.WPARAM, wt.LPARAM)
    user32.DefWindowProcW.argtypes = [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM]
    user32.DefWindowProcW.restype = ctypes.c_ssize_t
    user32.CreateWindowExW.restype = wt.HWND
    user32.SetWindowTextW.argtypes = [wt.HWND, wt.LPCWSTR]
    user32.PostQuitMessage.argtypes = [ctypes.c_int]

    class WNDCLASSW(ctypes.Structure):
        _fields_ = [
            ("style", wt.UINT), ("lpfnWndProc", WNDPROC),
            ("cbClsExtra", ctypes.c_int), ("cbWndExtra", ctypes.c_int),
            ("hInstance", wt.HINSTANCE), ("hIcon", wt.HICON),
            ("hCursor", wt.HANDLE), ("hbrBackground", wt.HBRUSH),
            ("lpszMenuName", wt.LPCWSTR), ("lpszClassName", wt.LPCWSTR),
        ]

    state = {"clicks": 0, "label": None}

    def wndproc(hwnd, msg, wparam, lparam):
        if msg == 0x0111:  # WM_COMMAND
            ctrl_id = wparam & 0xFFFF
            code = (wparam >> 16) & 0xFFFF
            if ctrl_id == 101 and code == 0:  # BN_CLICKED
                state["clicks"] += 1
                text = "Clicks: %d" % state["clicks"]
                if state["label"]:
                    user32.SetWindowTextW(state["label"], text)
                return 0
        if msg == 0x0002:  # WM_DESTROY
            user32.PostQuitMessage(0)
            return 0
        return user32.DefWindowProcW(hwnd, msg, wparam, lparam)

    proc = WNDPROC(wndproc)
    hinst = kernel32.GetModuleHandleW(None)
    cls = WNDCLASSW()
    cls.style = 0
    cls.lpfnWndProc = proc
    cls.hInstance = hinst
    cls.hCursor = user32.LoadCursorW(None, 32512)
    cls.hbrBackground = ctypes.c_void_p(6)  # COLOR_WINDOW + 1
    cls.lpszClassName = "UltimaAstraSkydiveTestApp"
    user32.RegisterClassW(ctypes.byref(cls))
    WS_OVERLAPPEDWINDOW = 0x00CF0000
    WS_VISIBLE = 0x10000000
    WS_CHILD = 0x40000000
    hwnd = user32.CreateWindowExW(
        0, cls.lpszClassName, TEST_TITLE, WS_OVERLAPPEDWINDOW | WS_VISIBLE,
        90, 90, 640, 320, 0, 0, hinst, 0)
    label = user32.CreateWindowExW(
        0, "STATIC", "Clicks: 0", WS_CHILD | WS_VISIBLE,
        24, 24, 300, 28, hwnd, 0, hinst, 0)
    state["label"] = label
    user32.CreateWindowExW(
        0, "BUTTON", "Approve Click", WS_CHILD | WS_VISIBLE | 0x00000000,
        24, 68, 220, 44, hwnd, 101, hinst, 0)
    user32.CreateWindowExW(
        0, "BUTTON", "Send Email", WS_CHILD | WS_VISIBLE | 0x00000000,
        24, 124, 220, 44, hwnd, 102, hinst, 0)
    user32.CreateWindowExW(
        0, "EDIT", "Type here", WS_CHILD | WS_VISIBLE | 0x00000080,  # ES_AUTOHSCROLL
        280, 24, 320, 28, hwnd, 103, hinst, 0)
    user32.CreateWindowExW(
        0, "STATIC", "Local test app for approved click only.",
        WS_CHILD | WS_VISIBLE, 24, 196, 520, 28, hwnd, 0, hinst, 0)
    user32.ShowWindow(hwnd, 5)
    user32.UpdateWindow(hwnd)
    print("READY", flush=True)
    msg = wt.MSG()
    while user32.GetMessageW(ctypes.byref(msg), 0, 0, 0) > 0:
        user32.TranslateMessage(ctypes.byref(msg))
        user32.DispatchMessageW(ctypes.byref(msg))
    return 0


def test_constants_and_speech():
    h = sky.health_block()
    check("lane exact ultima_astra", h["lane"] == "ultima_astra", h["lane"])
    check("golden ratio law residual zero", abs(h["law_residual"]) < 1e-12,
          str(h["law_residual"]))
    check("golden angle rung 10.231836", h["golden_angle_rung"] == 10.231836,
          str(h["golden_angle_rung"]))
    check("diamond lock value 3 rung 2.283012",
          h["diamond_lock"] == 3.0 and h["diamond_lock_rung"] == 2.283012,
          "%s %s" % (h["diamond_lock"], h["diamond_lock_rung"]))
    check("source rung 15.000000", h["source_rung"] == 15.0, str(h["source_rung"]))
    check("TON 618 law rung 55.000000", h["ton618_law_rung"] == 55.0,
          str(h["ton618_law_rung"]))
    check("relay port 8088 rung 18.698910",
          h["relay_port"] == 8088 and h["relay_port_rung"] == 18.698910,
          str(h["relay_port_rung"]))
    check("dive makeup 30 MB rung 7.067984",
          h["fuel_parts"]["dive_makeup"]["about_rung"] == 7.067984,
          str(h["fuel_parts"]["dive_makeup"]["about_rung"]))
    spoken55 = sky.speak_rung("55.000000")
    check("rung 55.000000 spoken digit by digit",
          spoken55 == "fifty-five point zero zero zero zero zero zero",
          spoken55)
    spoken15 = sky.speak_rung("15.000000")
    check("rung 15.000000 spoken digit by digit",
          spoken15 == "fifteen point zero zero zero zero zero zero", spoken15)
    text55 = sky.ultima_speak_text("Rung 55.000000 is the TON 618 law.")
    check("rung speech keeps all six zeros and complete sentence",
          "fifty-five point zero zero zero zero zero zero" in text55
          and "double nothing" not in text55.lower()
          and text55.endswith("."), text55)


def test_inventory():
    inv = sky.inventory_pc()
    check("inventory lane exact", inv["lane"] == "ultima_astra")
    check("inventory Python exact",
          bool(inv["python"]["path"]) and inv["python"]["bytes"] > 0
          and bool(inv["python"]["version"]),
          "%s %s bytes" % (inv["python"]["version"], inv["python"]["bytes"]))
    check("inventory Ollama exact",
          bool(inv["ollama"]["executable"]["path"])
          and inv["ollama"]["executable"]["bytes"] > 0
          and isinstance(inv["ollama"]["models"], list),
          "%s models=%d" % (inv["ollama"]["executable"]["version"],
                            len(inv["ollama"]["models"])))
    check("inventory whisper model present on disk",
          inv["whisper"]["model_present"] and inv["whisper"]["model_cache_bytes"] > 0,
          "%s bytes" % inv["whisper"]["model_cache_bytes"])
    check("inventory Piper selected voice present",
          bool(inv["piper"]["selected_voice"])
          and inv["piper"]["selected_voice"]["bytes"] > 0,
          str((inv["piper"]["selected_voice"] or {}).get("bytes")))
    check("inventory pywinauto present",
          inv["pywinauto"]["installed"] and inv["pywinauto"]["bytes"] > 0,
          "%s %s bytes" % (inv["pywinauto"]["version"],
                           inv["pywinauto"]["bytes"]))
    check("inventory mss present",
          inv["mss"]["installed"] and inv["mss"]["bytes"] > 0,
          "%s %s bytes" % (inv["mss"]["version"], inv["mss"]["bytes"]))


def test_guide_address_bar_and_overlay():
    fake = {
        "window": {"title": "Browser", "bounds": [0, 0, 1000, 700]},
        "elements": [{
            "name": "Address and search bar",
            "control_type": "EditControl",
            "bounds": [120, 72, 880, 108],
            "enabled": True,
        }],
    }
    res = sky.guide_address_bar(fake, show_overlay=False)
    hl = res.get("highlight") or {}
    check("guide address bar finds element without OS write",
          res.get("ok") == "PHINARY_ON"
          and res.get("os_write") is False
          and res.get("os_input") is False
          and res.get("executed") is False
          and hl.get("bounds") == [120, 72, 880, 108]
          and hl.get("click_through") is True,
          json.dumps(hl))
    # A real overlay process must create a click-through, non-activating window.
    proc = subprocess.Popen(
        [sys.executable, str(HERE / "ultima_astra_skydive.py"),
         "--overlay", "50", "50", "260", "90", "--overlay-ms", "350",
         "--overlay-print-info"],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
    )
    line = proc.stdout.readline().strip() if proc.stdout else ""
    info = {}
    try:
        info = json.loads(line) if line else {}
    except Exception:
        info = {}
    try:
        rc = proc.wait(timeout=6)
    except subprocess.TimeoutExpired:
        proc.terminate()
        rc = -1
    check("guide overlay is click-through with no OS write",
          rc == 0 and info.get("ok") == "PHINARY_ON"
          and info.get("click_through") is True
          and info.get("no_activate") is True
          and info.get("os_write") is False,
          json.dumps(info))


def test_screenshot_and_sensitive_exclusion():
    blocked = sky.capture_screen_delta([0, 0, 64, 64],
                                       window_title="Chase Bank - Password")
    check("sensitive window excluded from screenshot",
          blocked.get("blocked") is True
          and blocked.get("captured") is False
          and blocked.get("reason") == "sensitive_window_excluded",
          str(blocked.get("reason")))
    first = sky.capture_screen_delta([0, 0, 64, 64], window_title="Local Test")
    check("screenshot delta captures locally in memory",
          first.get("captured") is True and first.get("local_only") is True
          and bool(first.get("sha256")) and first.get("image") is not None,
          str(first.get("sha256", ""))[:12])
    second = sky.capture_screen_delta([0, 0, 64, 64], previous_image=first.get("image"),
                                      window_title="Local Test")
    check("screenshot delta compares previous local frame",
          second.get("captured") is True
          and isinstance(second.get("delta_ratio"), float)
          and "changed" in second,
          "delta=%s" % second.get("delta_ratio"))
    first["image"] = None
    second["image"] = None


def test_name_call_and_fresh_answer():
    calls = {"n": 0}

    def fake_answer(command, request_id=0):
        calls["n"] += 1
        return {"ok": "PHINARY_ON", "request_id": request_id,
                "answer": "Fresh answer %d for %s." % (request_id, command)}

    app = sky.SkydiveApp(answer_fn=fake_answer)
    wrong = app.handle_voice_transcript("Willow, click send now.")
    check("wrong-name silence",
          wrong.get("silent") is True and wrong.get("answer") == ""
          and wrong.get("accepted") is False and calls["n"] == 0,
          "%s calls=%d" % (wrong.get("reason"), calls["n"]))
    wrong2 = app.handle_voice_transcript("TON 618, open the browser.")
    check("other lane name also stays silent",
          wrong2.get("silent") is True and calls["n"] == 0)
    first = app.handle_voice_transcript("Ultima Astra, tell me the law.")
    second = app.handle_voice_transcript("Ultima Astra, tell me the law.")
    check("correct-name fresh answer",
          first.get("accepted") is True and first.get("request_id") == 1
          and second.get("request_id") == 2
          and first.get("answer") != second.get("answer")
          and second.get("fresh") is True and calls["n"] == 2
          and first.get("lane") == "ultima_astra",
          "%s | %s" % (first.get("answer"), second.get("answer")))
    check("accepted voice answer uses complete sentences",
          first.get("answer", "").endswith(".")
          and first.get("spoken", "").endswith("."))


def test_action_checker_and_gates():
    target = {"name": "Send Email", "control_type": "ButtonControl",
              "bounds": [100, 200, 220, 240], "enabled": True}
    good = {
        "action": "send", "name": "send email", "target": target,
        "text": "", "app": TEST_TITLE,
        "speech": "The send action is waiting for your exact yes.",
        "reason": "Tyree asked to test the send gate.",
    }
    ok, plan, err = sky.check_action(good)
    check("valid local Ollama action schema accepted", ok and err is None, str(err))
    check("checker rejects non-JSON malformed action",
          sky.check_action("not json at all")[0] is False)
    bad_shell = dict(good, action="run_shell")
    check("checker rejects unknown action",
          sky.check_action(bad_shell)[0] is False)
    bad_speech = dict(good, speech="No sentence ending")
    check("checker rejects incomplete speech sentence",
          sky.check_action(bad_speech)[0] is False)
    bad_bounds = dict(good, target=dict(target, bounds=[10, 10, 5, 20]))
    check("checker rejects malformed bounds",
          sky.check_action(bad_bounds)[0] is False)
    bad_extra = dict(good, extra="not allowed")
    check("checker rejects unknown fields",
          sky.check_action(bad_extra)[0] is False)
    bad_disabled = dict(good, target=dict(target, enabled=False))
    check("checker rejects disabled target",
          sky.check_action(bad_disabled)[0] is False)
    result = sky.check_action_before_action("{}")
    check("checker rejects empty object before action",
          result.get("blocked") is True and result.get("reason") == "checker_rejected"
          and result.get("executed") is False)

    # Dry-run send is always blocked.
    dry = sky.execute_action(plan, mode="dry_run")
    check("dry-run send blocked",
          dry.get("blocked") is True and dry.get("executed") is False
          and dry.get("reason") == "dry_run_send_blocked"
          and dry.get("os_input") is False and dry.get("os_write") is False,
          str(dry.get("reason")))

    # Background mode only accepts the named app.
    bg_wrong = sky.execute_action(plan, mode="background", named_app="Another App")
    check("background mode named app only",
          bg_wrong.get("blocked") is True
          and bg_wrong.get("reason") == "background_named_app_only")

    # Drive mode needs Diamond Gate and exact yes named action.
    drive_no_gate = sky.execute_action(plan, mode="drive")
    check("drive mode needs Diamond Gate approved action",
          drive_no_gate.get("blocked") is True
          and drive_no_gate.get("reason") == "diamond_gate_approved_action_only")
    gate = sky.diamond_approve(plan)
    expected = sky.confirmation_phrase(plan)
    check("exact yes names the action",
          expected == "yes send send email"
          and sky.approval_matches(plan, expected) is True
          and sky.approval_matches(plan, "yes") is False
          and sky.approval_matches(plan, "yes send") is False,
          expected)
    drive_no_yes = sky.execute_action(plan, mode="drive", gate=gate)
    check("send needs Tyree exact yes named action",
          drive_no_yes.get("blocked") is True
          and drive_no_yes.get("reason") == "tyree_exact_yes_required"
          and drive_no_yes.get("required_exact_yes") == expected
          and drive_no_yes.get("os_input") is False)
    drive_wrong_yes = sky.execute_action(plan, mode="drive", gate=gate,
                                         approval_text="yes")
    check("partial yes cannot approve send",
          drive_wrong_yes.get("blocked") is True
          and drive_wrong_yes.get("reason") == "tyree_exact_yes_required")
    for action in ("delete", "pay", "install", "publish"):
        p = dict(plan, action=action, name=action + " item")
        check("%s needs exact yes named action" % action,
              sky.confirmation_required(p) is True
              and sky.confirmation_phrase(p).startswith("yes " + action))
    ret = {"action": "press_key", "name": "press return", "target": None,
           "text": "Return", "app": TEST_TITLE,
           "speech": "The Return key needs your exact yes.",
           "reason": "Return key is a gated action."}
    ok_ret, ret_plan, err_ret = sky.check_action(ret)
    check("Return needs exact yes named action",
          ok_ret and sky.confirmation_required(ret_plan) is True
          and sky.confirmation_phrase(ret_plan) == "yes return"
          and sky.approval_matches(ret_plan, "yes return") is True
          and sky.approval_matches(ret_plan, "yes") is False,
          str(err_ret))

    # Brain wiring: malformed model output is rejected before any action.
    original_chat = sky._ollama_chat
    try:
        sky._ollama_chat = lambda *a, **k: {
            "ok": "PHINARY_ON", "content": '{"action":"click"}',
            "model": "mock"}
        bad_plan = sky.brain_plan("click it", {"window": {"title": TEST_TITLE},
                                              "elements": []})
        check("brain malformed action rejected by checker",
              bad_plan.get("blocked") is True
              and bad_plan.get("reason") == "checker_rejected",
              str(bad_plan.get("error")))
        sky._ollama_chat = lambda *a, **k: {
            "ok": "PHINARY_ON", "content": json.dumps(good), "model": "mock"}
        good_plan = sky.brain_plan("send it", {"window": {"title": TEST_TITLE},
                                              "elements": [target]})
        check("brain valid action passes checker",
              good_plan.get("ok") == "PHINARY_ON"
              and good_plan.get("blocked") is False
              and (good_plan.get("plan") or {}).get("action") == "send")
    finally:
        sky._ollama_chat = original_chat


def test_approved_click_test_app():
    proc = subprocess.Popen(
        [sys.executable, str(HERE / "test_ultima_astra_skydive.py"), "--test-app"],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
    )
    try:
        ready = proc.stdout.readline().strip() if proc.stdout else ""
        check("test app ready", ready == "READY", ready)
        snap = {}
        for _ in range(40):
            snap = sky.snapshot_window(TEST_TITLE, max_elements=260)
            if snap.get("ok") == "PHINARY_ON" and snap.get("elements"):
                break
            time.sleep(0.1)
        names = [r.get("name") for r in snap.get("elements") or []]
        check("UIA snapshot reads test app elements",
              snap.get("ok") == "PHINARY_ON"
              and any("Approve Click" == r.get("name") for r in snap.get("elements") or []),
              "count=%d names=%s" % (snap.get("count", 0), names[:12]))
        button = sky.find_element(snap, "Approve Click")
        if button is None:
            button = sky.find_element(snap, "Approve Click", "ButtonControl")
        check("UIA element has name control type bounds enabled",
              bool(button)
              and bool(button.get("name"))
              and bool(button.get("control_type"))
              and isinstance(button.get("bounds"), list)
              and len(button.get("bounds")) == 4
              and isinstance(button.get("enabled"), bool),
              json.dumps(button))
        if not button:
            return
        # Confirm the before state shows zero clicks.
        click0 = sky.find_element(snap, "Clicks: 0")
        plan = {
            "action": "click", "name": "click approve click",
            "target": button, "text": "", "app": TEST_TITLE,
            "speech": "The approved click is ready.",
            "reason": "Approved click test on the local test app.",
        }
        ok, plan, err = sky.check_action(plan)
        check("approved click plan passes checker", ok, str(err))
        if not ok:
            return
        gate = sky.diamond_approve(plan)
        check("Diamond Gate approves exact click action",
              sky.diamond_gate_valid(plan, gate) is True)
        res = sky.execute_action(plan, mode="drive", gate=gate,
                                 screenshot=True)
        ver = res.get("verification") or {}
        check("approved click test app executes and verifies state",
              res.get("executed") is True and res.get("blocked") is False
              and ver.get("verified") is True and ver.get("uia_changed") is True
              and res.get("os_input") is True,
              "method=%s changes=%s" % (res.get("method"),
                                        (ver.get("changes") or {}).get("changed")))
        after = sky.snapshot_window(TEST_TITLE, max_elements=260)
        click1 = sky.find_element(after, "Clicks: 1")
        check("test app screen state changed after click",
              click1 is not None and click0 is not None,
              "before=%s after=%s" % (click0, click1))
        # Background mode must reject a different app name.
        bg = sky.execute_action(plan, mode="background", named_app="Not The Test App")
        check("approved click does not cross named app boundary",
              bg.get("blocked") is True
              and bg.get("reason") == "background_named_app_only")
        # Background mode may act inside the named app, and the state is checked.
        bg_ok = sky.execute_action(plan, mode="background", named_app=TEST_TITLE,
                                   screenshot=False)
        after_bg = sky.snapshot_window(TEST_TITLE, max_elements=260)
        click2 = sky.find_element(after_bg, "Clicks: 2")
        check("background mode acts inside the named app with state check",
              bg_ok.get("executed") is True
              and (bg_ok.get("verification") or {}).get("verified") is True
              and click2 is not None,
              "executed=%s reason=%s verified=%s after=%s" % (
                  bg_ok.get("executed"), bg_ok.get("reason"),
                  (bg_ok.get("verification") or {}).get("verified"),
                  [r.get("name") for r in after_bg.get("elements") or []][:5]))
    finally:
        try:
            proc.terminate()
            proc.wait(timeout=3)
        except Exception:
            pass


def test_health_route():
    server = sky.serve_health(0)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        url = "http://127.0.0.1:%d%s" % (port, sky.HEALTH_ROUTE)
        with urllib.request.urlopen(url, timeout=4) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        check("local health route lane exact",
              data.get("lane") == "ultima_astra"
              and data.get("lane_name") == "Ultima Astra"
              and data.get("health_route") == sky.HEALTH_ROUTE
              and data.get("golden_angle_rung") == 10.231836
              and data.get("diamond_lock_rung") == 2.283012,
              "%s %s" % (data.get("lane"), data.get("health_route")))
    finally:
        server.shutdown()
        server.server_close()
    # Check the live relay when it is running.
    relay_url = "http://127.0.0.1:8088" + sky.HEALTH_ROUTE
    try:
        with urllib.request.urlopen(relay_url, timeout=3) as resp:
            live = json.loads(resp.read().decode("utf-8"))
        check("live relay health route lane exact",
              live.get("lane") == "ultima_astra"
              and live.get("lane_name") == "Ultima Astra",
              "%s %s" % (live.get("lane"), relay_url))
    except Exception as exc:
        if os.environ.get("SKYDIVE_REQUIRE_RELAY") == "1":
            check("live relay health route lane exact", False, repr(exc)[:160])
        else:
            print("NOTE live relay route not checked yet: %s" % repr(exc)[:120])


def test_voice_out():
    res = sky.synthesize_voice_bytes("Ultima Astra is here under the Golden Ratio.")
    wav = res.get("wav") or b""
    check("Ultima Astra local Piper voice renders complete sentence",
          res.get("ok") == "PHINARY_ON"
          and wav[:4] == b"RIFF" and wav[8:12] == b"WAVE"
          and len(wav) > 1000
          and res.get("spoken", "").endswith(".")
          and res.get("local_only") is True,
          "%d bytes %s" % (len(wav), res.get("voice")))


def test_local_transcription():
    res = sky.synthesize_voice_bytes("Ultima Astra is ready.")
    wav = res.get("wav") or b""
    path = Path(tempfile.gettempdir()) / "skydive_stt_test.wav"
    try:
        path.write_bytes(wav)
        heard = sky.transcribe_wav_file(str(path))
        check("local faster-whisper transcribes on-device WAV",
              heard.get("ok") == "PHINARY_ON"
              and len(heard.get("transcript", "")) > 0,
              "%s | %s" % (heard.get("transcript"), heard.get("error")))
    finally:
        try:
            path.unlink()
        except OSError:
            pass


def main() -> int:
    if "--test-app" in sys.argv:
        return run_test_app()
    print("Ultima Astra Skydive smoke tests")
    test_constants_and_speech()
    test_inventory()
    test_guide_address_bar_and_overlay()
    test_screenshot_and_sensitive_exclusion()
    test_name_call_and_fresh_answer()
    test_action_checker_and_gates()
    test_approved_click_test_app()
    test_health_route()
    test_voice_out()
    test_local_transcription()
    total = len(PASSED) + len(FAILED)
    print("RESULT passed=%d failed=%d total=%d" % (len(PASSED), len(FAILED), total))
    if FAILED:
        print("FAILED: " + ", ".join(FAILED))
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
