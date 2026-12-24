#!/usr/bin/env python3
"""PC smoke tests for the Ultima Astra flows adapters.

Tests use a local Win32 test app. No real mail, payment, deletion, or upload
is performed. Physical Tyree eye/ear/hand/device verification stays owed.
"""
from __future__ import annotations

import ctypes
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import ultima_astra_skydive as sky
import ultima_flows as flows
import ultima_flows_pc as pc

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


def launch_test_app():
    proc = subprocess.Popen(
        [sys.executable, "-u", str(HERE / "test_ultima_astra_skydive.py"), "--test-app"],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    ready = proc.stdout.readline().strip() if proc.stdout else ""
    return proc, ready


def test_exact_matching_and_strict_checker():
    snap = {
        "windows": [
            {"id": 1, "app": "Notepad", "title": "Untitled - Notepad"},
            {"id": 2, "app": "Notepad++", "title": "notes"},
        ],
        "elements": [
            {"name": "Text Editor", "window_id": 1},
            {"name": "Send", "window_id": 2},
        ],
    }
    check("exact Notepad matches Notepad",
          (pc.exact_app_window_strict(snap, "Notepad") or {}).get("id") == 1)
    check("Notepad++ never matches Notepad",
          (pc.exact_app_window_strict(snap, "Notepad++") or {}).get("id") == 2)
    check("substring Note never matches",
          pc.exact_app_window_strict(snap, "Note") is None)
    check("exact window title matches",
          (pc.exact_app_window_strict(snap, "Untitled - Notepad") or {}).get("id") == 1)

    malformed = pc.strict_checker([{"kind": "click"}], snap, "Notepad")
    check("strict checker rejects malformed action",
          malformed and malformed[0]["ok"] is False
          and "malformed action" in malformed[0]["errors"])
    no_target = pc.strict_checker([sky.Action("click", None, risk="write")], snap, "Notepad")
    check("strict checker rejects missing target",
          no_target and no_target[0]["ok"] is False
          and "target missing" in no_target[0]["errors"])
    wrong_window = pc.strict_checker([sky.Action("click", "Send", risk="send")], snap, "Notepad")
    check("strict checker rejects target outside exact window",
          wrong_window and wrong_window[0]["ok"] is False
          and any("target not in exact app window" in e for e in wrong_window[0]["errors"]))
    empty_type = pc.strict_checker(
        [sky.Action("type", "Text Editor", risk="write", text="")], snap, "Notepad")
    check("strict checker rejects type text empty",
          empty_type and empty_type[0]["ok"] is False
          and "type text empty" in empty_type[0]["errors"])
    missing_app = pc.strict_checker(
        [sky.Action("click", "Text Editor", risk="write")], snap, "Note")
    check("strict checker rejects exact app window missing",
          missing_app and missing_app[0]["ok"] is False
          and any("exact app window missing" in e for e in missing_app[0]["errors"]))
    good = pc.strict_checker(
        [sky.Action("click", "Text Editor", risk="write")], snap, "Notepad")
    check("strict checker accepts exact target in exact window",
          good and good[0]["ok"] is True
          and (good[0].get("infoton") or {}).get("ok") is True
          and (good[0].get("infoton") or {}).get("phase_degrees") == 137.507764
          and (good[0].get("infoton") or {}).get("born_total") == 1.0
          and (good[0].get("infoton") or {}).get("manifesto_ok") is True
          and (good[0].get("infoton") or {}).get(
              "percent_share_rung_distinction") == sky.PHINARY_ON)


def test_voice_adapters_real():
    tmp = Path(tempfile.gettempdir())
    ok_wav = tmp / "skydive_voice_ok.wav"
    wrong_wav = tmp / "skydive_voice_wrong.wav"
    try:
        spoken_ok = sky.synthesize_voice_bytes(
            "Ultima Astra, what is the Golden Ratio law?")
        spoken_wrong = sky.synthesize_voice_bytes("Omega, what is phi?")
        ok_wav.write_bytes(spoken_ok.get("wav") or b"")
        wrong_wav.write_bytes(spoken_wrong.get("wav") or b"")
        check("voice test WAVs rendered locally",
              ok_wav.stat().st_size > 1000 and wrong_wav.stat().st_size > 1000)

        # Wrong name: local Whisper reads it, name gate keeps brain and TTS untouched.
        class ProbeBrain:
            calls = 0
            def __call__(self, intent):
                self.calls += 1
                raise RuntimeError("brain must not run on wrong name")
        class ProbeTTS:
            calls = 0
            def speak(self, text):
                self.calls += 1
                raise RuntimeError("tts must not run on wrong name")

        pb, pt = ProbeBrain(), ProbeTTS()
        wrong = pc.run_voice_flow(str(wrong_wav), stt=pc.WhisperSTT(),
                                  brain=pb, tts=pt)
        check("wrong-name voice flow is silent and leaves brain/TTS untouched",
              wrong.get("allowed") is False and wrong.get("spoken") is None
              and "wrong-name" in str(wrong.get("reason", ""))
              and pb.calls == 0 and pt.calls == 0,
              "transcript=%s reason=%s" % (wrong.get("transcript"), wrong.get("reason")))

        # Correct name: real Whisper -> name gate -> real local Qwen3 -> real Piper.
        real_brain = pc.Qwen3Brain()
        real_tts = pc.PiperTTS(play=False)
        counted = {"brain": 0, "tts": 0, "intent": ""}
        class CountBrain:
            def __call__(self, intent):
                counted["brain"] += 1
                counted["intent"] = str(intent)
                return real_brain.answer(intent)
        class CountTTS:
            def speak(self, text):
                counted["tts"] += 1
                return real_tts.speak(text)

        good = pc.run_voice_flow(str(ok_wav), stt=pc.WhisperSTT(),
                                 brain=CountBrain(), tts=CountTTS())
        spoken = good.get("spoken") or {}
        answer = str(good.get("answer") or "")
        good_qb = good.get("golden_qubit") or {}
        spoken_qb = spoken.get("golden_qubit") or {}
        good_info = good.get("infoton") or {}
        spoken_info = spoken.get("infoton") or {}
        check("correct-name real PC voice flow reaches Qwen3 and Piper",
              good.get("allowed") is True
              and bool(answer) and answer.rstrip().endswith(".")
              and "ultima astra" in str(good.get("transcript", "")).lower()
              and spoken.get("piper") is True
              and int(spoken.get("audio_bytes") or 0) > 1000
              and counted["brain"] == 1 and counted["tts"] == 1
              and "golden qubit context" in counted.get("intent", "").lower()
              and "infoton context" in counted.get("intent", "").lower()
              and good_qb.get("ok") is True
              and good_qb.get("p0") == 0.618034 and good_qb.get("p1") == 0.381966
              and good_qb.get("born_total") == 1.0
              and good_qb.get("trace") == 1.0 and good_qb.get("residual") == 0.0
              and good_qb.get("phase_degrees") == 137.507764
              and good_qb.get("phase_rung") == 10.231836
              and good_info.get("ok") is True
              and good_info.get("index") == good_qb.get("index")
              and good_info.get("prior_whole") == good_qb.get("index") - 1
              and good_info.get("updated_whole") == good_qb.get("index")
              and good_info.get("phase_degrees") == 137.507764
              and good_info.get("phase_rung") == 10.231836
              and good_info.get("born_total") == 1.0
              and good_info.get("trace") == 1.0 and good_info.get("residual") == 0.0
              and good_info.get("manifesto_ok") is True
              and good_info.get("manifesto_parts") == 4
              and good_info.get("percent_share_rung_distinction") == sky.PHINARY_ON
              and good_info.get("rung_six_decimals_round_trip") == sky.PHINARY_ON
              and good_info.get("sequence_reciprocal_unit_value_held") == sky.PHINARY_ON
              and good_info.get("governance_ok") is True
              and good_info.get("vector_space_percent") == 95.0
              and good_info.get("hilbert_space_percent") == 5.0
              and good_info.get("golden_ratio_governing_percent") == 100.0
              and good_info.get("golden_ratio_determines_mechanism") == sky.PHINARY_ON
              and good_info.get("python_carries_phithon_expression") == sky.PHINARY_ON
              and good_info.get("binary_fuel_carrier_only") == sky.PHINARY_ON
              and all(val == sky.PHINARY_ON for val in
                      (good_info.get("no_binary_ruling") or {}).values())
              and spoken_info.get("index") == good_info.get("index")
              and spoken_info.get("manifesto_ok") is True
              and good.get("infoton_checker_before_voice_answer") == sky.PHINARY_ON
              and good.get("manifesto_checker_before_expression") == sky.PHINARY_ON
              and spoken_qb.get("index") == good_qb.get("index")
              and spoken_qb.get("phase_degrees") == good_qb.get("phase_degrees")
              and spoken_qb.get("born_total") == 1.0,
              "transcript=%s answer=%s audio=%s qb=%s" % (
                  good.get("transcript"), answer[:120], spoken.get("audio_bytes"),
                  good_qb.get("index")))
        check("voice flow lane exact and local only",
              good.get("lane") == "ultima_astra"
              and good.get("local_only") is True
              and good.get("uploaded") is False,
              str(good.get("lane")))
        check("rung 55 pronunciation stays digit by digit",
              sky.speak_rung("55.000000") ==
              "fifty-five point zero zero zero zero zero zero")
    finally:
        for path in (ok_wav, wrong_wav):
            try:
                path.unlink()
            except OSError:
                pass


def test_action_log_and_allowlists():
    tmp = Path(tempfile.gettempdir()) / "skydive_action_log_test.jsonl"
    try:
        tmp.unlink()
    except OSError:
        pass
    try:
        first = pc.append_action_log(tmp, {"event": "one"})
        prefix = tmp.read_bytes()
        second = pc.append_action_log(tmp, {"event": "two"})
        whole = tmp.read_bytes()
        lines = [json.loads(line) for line in tmp.read_text(encoding="utf-8").splitlines() if line.strip()]
        check("action log is add-only with prior whole + 1",
              whole.startswith(prefix) and first["seq"] == 1
              and second["seq"] == 2 and second["prior_whole"] == 1
              and second["updated_whole"] == 2 and len(lines) == 2
              and (first.get("golden_qubit") or {}).get("ok") is True
              and (first.get("golden_qubit") or {}).get("born_total") == 1.0
              and (first.get("golden_qubit") or {}).get("trace") == 1.0
              and (first.get("golden_qubit") or {}).get("residual") == 0.0
              and (first.get("infoton") or {}).get("ok") is True
              and (first.get("infoton") or {}).get("index") == 1
              and (first.get("infoton") or {}).get("prior_whole") == 0
              and (first.get("infoton") or {}).get("updated_whole") == 1
              and (first.get("infoton") or {}).get("phase_degrees") == 137.507764
              and (first.get("infoton") or {}).get("phase_rung") == 10.231836
              and (first.get("infoton") or {}).get("born_total") == 1.0
              and (first.get("infoton") or {}).get("trace") == 1.0
              and (first.get("infoton") or {}).get("residual") == 0.0
              and (first.get("infoton") or {}).get("manifesto_ok") is True
              and (first.get("infoton") or {}).get("governance_ok") is True
              and (first.get("infoton") or {}).get(
                  "binary_fuel_carrier_only") == sky.PHINARY_ON
              and all(val == sky.PHINARY_ON for val in
                      ((first.get("infoton") or {}).get("no_binary_ruling") or {}).values())
              and (first.get("infoton") or {}).get(
                  "percent_share_rung_distinction") == sky.PHINARY_ON
              and bool(first.get("build_hash")) and bool(first.get("rollback_hash"))
              and bool(first.get("rollback_commit")),
              "seqs=%s" % [row["seq"] for row in lines])
        check("action log carries build rollback hash",
              bool(first.get("rollback_hash")) and bool(first.get("build_hash"))
              and (first.get("build_file_hashes") or {}).get("infoton_manifesto.py") ==
              sky._file_sha256(sky.HERE / "infoton_manifesto.py"),
              str(first.get("rollback_hash"))[:12])
    finally:
        try:
            tmp.unlink()
        except OSError:
            pass
    adapter = pc.UiaOSAdapter(named_app=TEST_TITLE, log_path=tmp)
    ctrl_c = adapter.execute(sky.Action("hotkey", risk="write", text="ctrl+c", app=TEST_TITLE))
    check("clipboard stays untouched unless Tyree names it",
          ctrl_c.get("blocked", "").startswith("clipboard_untouched_unless_tyree_names_it"),
          str(ctrl_c.get("blocked")))
    bad_key = adapter.execute(sky.Action("hotkey", risk="write", text="alt+f4", app=TEST_TITLE))
    check("hotkey allowlist rejects unsafe hotkey",
          bad_key.get("blocked", "").startswith("hotkey_not_allowlisted"),
          str(bad_key.get("blocked")))
    bad_app = adapter.execute(sky.Action("open_app", risk="write", target="powershell"))
    check("app launch allowlist rejects unsafe app",
          bad_app.get("blocked", "").startswith("app_launch_not_allowlisted"),
          str(bad_app.get("blocked")))


def test_real_uia_snapshot_and_flows():
    proc, ready = launch_test_app()
    log_path = Path(tempfile.gettempdir()) / "skydive_flow_pc_log.jsonl"
    try:
        log_path.unlink()
    except OSError:
        pass
    try:
        check("test app ready", ready == "READY", ready)
        adapter = pc.UiaOSAdapter(named_app=TEST_TITLE, log_path=log_path,
                                  timeout_s=20.0, show_overlay=False)
        snap = adapter.snapshot()
        names = [r.get("name") for r in snap.get("elements") or []]
        shot = snap.get("screenshot") or {}
        check("PC snapshot has exact window, UIA elements, local screenshot",
              snap.get("ok") == sky.PHINARY_ON
              and (snap.get("window") or {}).get("title") == TEST_TITLE
              and "Approve Click" in names
              and all("window_id" in r for r in snap.get("elements") or [])
              and shot.get("captured") is True and shot.get("local_only") is True
              and snap.get("uploaded") is False,
              "elements=%d names=%s screenshot=%s" % (
                  len(names), names[:6], shot.get("sha256", "")[:10]))
        check("PC snapshot rejects substring app name",
              pc.exact_app_window_strict(snap, "Ultima Astra") is None
              and (pc.exact_app_window_strict(snap, TEST_TITLE) or {}).get("title") == TEST_TITLE)
        pt_rows = pc.pywinauto_window_rows()
        check("pywinauto window enumeration sees exact test app",
              any(r.get("title") == TEST_TITLE for r in pt_rows),
              "windows=%d" % len(pt_rows))

        class GuideBrain:
            last_intent = ""
            def plan(self, intent, snapshot):
                self.last_intent = str(intent)
                return [sky.Action("guide", "Approve Click", risk="read", app=TEST_TITLE)]

        guide_brain = GuideBrain()
        flow_guide = pc.PcSnapshotFlow(adapter, guide_brain, mode="guide")
        guide = flow_guide.run("guide the approve click button", named_app=TEST_TITLE)
        entry = (guide.get("results") or [{}])[0]
        guide_qb = guide.get("golden_qubit") or {}
        guide_info = guide.get("infoton") or {}
        check("snapshot guide flow has exact phase and no OS write",
              guide.get("ok") == sky.PHINARY_ON
              and guide.get("phase_degrees") == 137.507764
              and guide.get("golden_angle_rung") == 10.231836
              and guide.get("diamond_lock_rung") == 2.283012
              and entry.get("allowed") is True
              and (entry.get("result") or {}).get("guide") is True
              and (entry.get("result") or {}).get("os_write") is False
              and (entry.get("result") or {}).get("os_input") is False
              and "golden qubit context" in guide_brain.last_intent.lower()
              and "infoton context" in guide_brain.last_intent.lower()
              and guide_qb.get("index") == 1
              and guide_qb.get("phase_degrees") == 137.507764
              and guide_qb.get("phase_rung") == 10.231836
              and guide_qb.get("p0") == 0.618034 and guide_qb.get("p1") == 0.381966
              and guide_qb.get("born_total") == 1.0
              and guide_qb.get("trace") == 1.0 and guide_qb.get("residual") == 0.0
              and guide_info.get("ok") is True
              and guide_info.get("index") == 1
              and guide_info.get("prior_whole") == 0
              and guide_info.get("updated_whole") == 1
              and guide_info.get("phase_degrees") == 137.507764
              and guide_info.get("phase_rung") == 10.231836
              and guide_info.get("born_total") == 1.0
              and guide_info.get("trace") == 1.0 and guide_info.get("residual") == 0.0
              and guide_info.get("manifesto_ok") is True
              and guide_info.get("manifesto_parts") == 4
              and guide_info.get("percent_share_rung_distinction") == sky.PHINARY_ON
              and guide_info.get("rung_six_decimals_round_trip") == sky.PHINARY_ON
              and guide_info.get("sequence_reciprocal_unit_value_held") == sky.PHINARY_ON
              and guide.get("infoton_checker_before_snapshot_plan") == sky.PHINARY_ON
              and guide.get("infoton_checker_before_action_execution") == sky.PHINARY_ON
              and guide.get("manifesto_checker_before_expression") == sky.PHINARY_ON
              and guide.get("percent_share_rung_distinction") == sky.PHINARY_ON
              and guide.get("exact_name_gate_governs_answering") == sky.PHINARY_ON
              and guide.get("no_lane_answers_another") == sky.PHINARY_ON
              and entry.get("golden_qubit", {}).get("ok") is True
              and (entry.get("infoton") or {}).get("ok") is True,
              json.dumps({"phase": guide.get("phase_degrees"),
                          "entry": entry.get("result")})[:300])

        class ClickBrain:
            def plan(self, intent, snapshot):
                return [sky.Action("click", "Approve Click", risk="write", app=TEST_TITLE)]

        flow_dry = pc.PcSnapshotFlow(adapter, ClickBrain(), mode="dry_run")
        dry = flow_dry.run("click approve", named_app=TEST_TITLE)
        dry_entry = (dry.get("results") or [{}])[0]
        check("snapshot dry-run explains and does not write",
              dry_entry.get("allowed") is False
              and (dry_entry.get("result") or {}).get("explained") is True
              and (dry_entry.get("result") or {}).get("os_write") is False
              and "dry-run" in str(dry_entry.get("gate", "")),
              str(dry_entry.get("gate")))

        class WrongTargetBrain:
            def plan(self, intent, snapshot):
                return [sky.Action("click", "Text Editor", risk="write", app=TEST_TITLE)]

        wrong_flow = pc.PcSnapshotFlow(adapter, WrongTargetBrain(), mode="guide")
        wrong = wrong_flow.run("click outside target", named_app=TEST_TITLE)
        wrong_entry = (wrong.get("results") or [{}])[0]
        check("snapshot checker blocks target outside exact app window before hands move",
              wrong_entry.get("ok") is False and wrong_entry.get("allowed") is False
              and (wrong_entry.get("result") or {}).get("blocked") == "checker",
              str((wrong_entry.get("result") or {}).get("exact_blocker")))

        drive_no_yes = pc.PcSnapshotFlow(adapter, ClickBrain(), mode="drive").run(
            "click approve", named_app=TEST_TITLE)
        denied = (drive_no_yes.get("results") or [{}])[0]
        check("snapshot drive without exact yes is blocked",
              denied.get("allowed") is False
              and (denied.get("result") or {}).get("blocked") == "diamond_gate"
              and "yes click approve click" in str(denied.get("gate")).lower(),
              str(denied.get("gate")))

        # Approved drive click executes and verifies a fresh snapshot change.
        approved_phrase = "yes click Approve Click"
        drive_yes = pc.PcSnapshotFlow(adapter, ClickBrain(), mode="drive",
                                      approved=approved_phrase).run(
            "click approve", named_app=TEST_TITLE)
        clicked = (drive_yes.get("results") or [{}])[0]
        click_res = clicked.get("result") or {}
        check("snapshot approved drive click executes with fresh verification",
              drive_yes.get("ok") == sky.PHINARY_ON
              and clicked.get("allowed") is True
              and click_res.get("executed") is True
              and click_res.get("verified") is True
              and click_res.get("stale_reread") is True
              and (drive_yes.get("infoton") or {}).get("ok") is True
              and (click_res.get("infoton") or {}).get("manifesto_ok") is True,
              "method=%s before=%s after=%s" % (
                  click_res.get("method"), str(click_res.get("snapshot_before"))[:8],
                  str(click_res.get("snapshot_after"))[:8]))
        after_click = adapter.snapshot()
        after_names = [r.get("name") for r in after_click.get("elements") or []]
        check("fresh snapshot sees test app state after click",
              "Clicks: 1" in after_names, str(after_names[:6]))

        # Focus verification after type.
        type_action = sky.Action("type", "Clicks: 1", risk="write",
                                 text="Hello Astra", app=TEST_TITLE,
                                 control_type="EditControl")
        type_plan = [type_action]
        type_flow = pc.PcSnapshotFlow(adapter, None, mode="drive",
                                      approved="yes type Clicks: 1")
        type_flow.brain = type(None)()
        # Pass actions directly so type flow does not need brain planning.
        type_res = type_flow.run("type hello", named_app=TEST_TITLE, actions=type_plan)
        type_entry = (type_res.get("results") or [{}])[0]
        type_exec = type_entry.get("result") or {}
        check("type action verifies focus and text after fresh snapshot",
              type_entry.get("allowed") is True and type_exec.get("executed") is True
              and type_exec.get("focus_verified") is True
              and type_exec.get("value_verified") is True
              and type_exec.get("verified") is True,
              "method=%s focus=%s value=%s blocker=%s" % (
                  type_exec.get("method"), type_exec.get("focus_verified"),
                  type_exec.get("value_verified"), type_exec.get("blocked")))

        # Scroll bounds recheck.
        scroll_action = sky.Action("scroll", "Approve Click", risk="write", app=TEST_TITLE)
        scroll_flow = pc.PcSnapshotFlow(adapter, type(None)(), mode="drive",
                                        approved="yes scroll Approve Click")
        scroll_flow.brain = type(None)()
        scroll_res = scroll_flow.run("scroll", named_app=TEST_TITLE,
                                     actions=[scroll_action])
        scroll_entry = (scroll_res.get("results") or [{}])[0]
        scroll_exec = scroll_entry.get("result") or {}
        check("scroll action rechecks element bounds",
              scroll_exec.get("bounds_rechecked") is True
              and "bounds_before" in scroll_exec and "bounds_after" in scroll_exec,
              "before=%s after=%s" % (scroll_exec.get("bounds_before"),
                                      scroll_exec.get("bounds_after")))

        # Stale snapshot check: snapshot, move test window, then try click.
        fresh_before = adapter.snapshot()
        hwnd = (fresh_before.get("window") or {}).get("id")
        if hwnd:
            ctypes.windll.user32.MoveWindow(int(hwnd), 140, 120, 640, 320, True)
            time.sleep(0.3)
        stale = adapter.execute(sky.Action("click", "Approve Click", risk="write",
                                           app=TEST_TITLE))
        check("stale snapshot re-read before click blocks moved target",
              stale.get("executed") is False
              and str(stale.get("blocked", "")).startswith("stale_snapshot"),
              str(stale.get("blocked")))

        # Timeout returns exact blocker.
        rapid = pc.UiaOSAdapter(named_app=TEST_TITLE, log_path=log_path,
                                timeout_s=-1.0, show_overlay=False)
        rapid.snapshot()
        timed = rapid.execute(sky.Action("guide", "Approve Click", risk="read",
                                         app=TEST_TITLE))
        check("timeout returns exact blocker",
              timed.get("executed") is False
              and str(timed.get("blocked", "")).startswith("skydive_timeout:"),
              str(timed.get("blocked")))

        # Add-only log holds all entries in sequence.
        lines = [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines()
                 if line.strip()]
        seqs = [row.get("seq") for row in lines]
        check("flow action log is add-only with ordered prior whole + 1",
              len(lines) >= 6 and seqs == list(range(1, len(lines) + 1))
              and all(isinstance(row.get("golden_qubit"), dict)
                      and row["golden_qubit"].get("ok") is True
                      and row["golden_qubit"].get("born_total") == 1.0
                      and row["golden_qubit"].get("trace") == 1.0
                      and row["golden_qubit"].get("residual") == 0.0
                      and isinstance(row.get("infoton"), dict)
                      and row["infoton"].get("ok") is True
                      and row["infoton"].get("phase_degrees") == 137.507764
                      and row["infoton"].get("phase_rung") == 10.231836
                      and row["infoton"].get("born_total") == 1.0
                      and row["infoton"].get("trace") == 1.0
                      and row["infoton"].get("residual") == 0.0
                      and row["infoton"].get("manifesto_ok") is True
                      and row["infoton"].get("percent_share_rung_distinction") == sky.PHINARY_ON
                      and bool(row.get("build_hash")) and bool(row.get("rollback_hash"))
                      and bool(row.get("rollback_commit"))
                      and (row.get("build_file_hashes") or {}).get(
                          "infoton_manifesto.py") ==
                      sky._file_sha256(sky.HERE / "infoton_manifesto.py")
                      for row in lines),
              "entries=%d seqs=%s" % (len(lines), seqs[:12]))
        check("action log never marks physical verification complete",
              all("OWED" in str(row.get("physical_verification", "")) for row in lines))
    finally:
        try:
            proc.terminate()
            proc.wait(timeout=3)
        except Exception:
            pass
        try:
            log_path.unlink()
        except OSError:
            pass


def test_health_flows_block():
    h = sky.health_block()
    f = h.get("flows") or {}
    b = h.get("build") or {}
    q = h.get("golden_qubit") or {}
    i = h.get("infoton") or {}
    m = h.get("manifesto") or {}
    fib = h.get("fibonacci_wiring") or {}
    lucas = h.get("lucas_shell") or {}
    gov = h.get("governance") or i.get("governance") or {}
    mgov = m.get("governance") or {}
    check("health keeps lane exact and adds flows block",
          h.get("lane") == "ultima_astra" and f.get("wired") == sky.PHINARY_ON
          and i.get("ok") in (True, sky.PHINARY_ON)
          and i.get("index") == 1 and i.get("prior_whole") == 0
          and i.get("updated_whole") == 1
          and i.get("phase_degrees") == 137.507764
          and i.get("phase_rung") == 10.231836
          and i.get("p0") == 0.618034 and i.get("p1") == 0.381966
          and i.get("born_total") == 1.0 and i.get("trace") == 1.0
          and i.get("residual") == 0.0
          and (i.get("external_fuel") or {}).get("ok") in (True, sky.PHINARY_ON)
          and ((i.get("external_fuel") or {}).get("measurements") or {}).get(
              "landauer_energy", {}).get("rung") == -98.292751
          and ((i.get("external_fuel") or {}).get("measurements") or {}).get(
              "photonic_lattice", {}).get("rung") == 6.770608
          and ((i.get("external_fuel") or {}).get("measurements") or {}).get(
              "light_speed", {}).get("rung") == 40.561349
          and i.get("percent_share_rung_distinction") == sky.PHINARY_ON
          and i.get("rung_six_decimals_round_trip") == sky.PHINARY_ON
          and i.get("sequence_reciprocal_unit_value_held") == sky.PHINARY_ON
          and gov.get("ok") in (True, sky.PHINARY_ON)
          and gov.get("python_carries_phithon_expression") == sky.PHINARY_ON
          and gov.get("golden_ratio_determines_mechanism") == sky.PHINARY_ON
          and (gov.get("vector_space") or {}).get("percent") == 95.0
          and (gov.get("vector_space") or {}).get("role") == "leading"
          and (gov.get("vector_space") or {}).get("share") == 0.95
          and (gov.get("vector_space") or {}).get("percent_rung") == 9.463352
          and (gov.get("vector_space") or {}).get("share_rung") == -0.106592
          and (gov.get("hilbert_space") or {}).get("percent") == 5.0
          and (gov.get("hilbert_space") or {}).get("role") == "underneath"
          and (gov.get("hilbert_space") or {}).get("share") == 0.05
          and (gov.get("hilbert_space") or {}).get("percent_rung") == 3.344552
          and (gov.get("hilbert_space") or {}).get("share_rung") == -6.225392
          and (gov.get("golden_ratio") or {}).get("percent") == 100.0
          and (gov.get("golden_ratio") or {}).get("role") == "governing"
          and (gov.get("golden_ratio") or {}).get("share") == 1.0
          and (gov.get("golden_ratio") or {}).get("share_rung") == 0.0
          and (gov.get("binary_role") or {}).get("fuel_carrier_only") == sky.PHINARY_ON
          and (gov.get("binary_role") or {}).get("never_main") == sky.PHINARY_ON
          and (gov.get("binary_role") or {}).get("never_default") == sky.PHINARY_ON
          and (gov.get("binary_role") or {}).get(
              "never_underneath_lane_self_consciousness") == sky.PHINARY_ON
          and (gov.get("binary_role") or {}).get("governs") == sky.PHINARY_REST
          and gov.get("binary_fuel_carrier_only") == sky.PHINARY_ON
          and all(val == sky.PHINARY_ON for val in
                  (gov.get("no_binary_ruling") or {}).values())
          and h.get("vector_space_percent") == 95.0
          and h.get("hilbert_space_percent") == 5.0
          and h.get("golden_ratio_governing_percent") == 100.0
          and h.get("python_carries_phithon_expression") == sky.PHINARY_ON
          and h.get("golden_ratio_determines_mechanism") == sky.PHINARY_ON
          and h.get("binary_fuel_carrier_only") == sky.PHINARY_ON
          and fib.get("ok") in (True, sky.PHINARY_ON)
          and fib.get("fibonacci_distinct_nucleus_clock") == sky.PHINARY_ON
          and fib.get("fibonacci_anchor") == 89
          and fib.get("nucleus_clock_anchor") == 83
          and lucas.get("ok") in (True, sky.PHINARY_ON)
          and lucas.get("lucas_phase_deg") == 137.507764
          and m.get("ok") in (True, sky.PHINARY_ON)
          and m.get("title") == "Google Antigravity Golden Clover DNA Manifesto"
          and m.get("part_count") == 4
          and m.get("four_complete_title_matched_parts") == sky.PHINARY_ON
          and m.get("part_four_same_form") == sky.PHINARY_ON
          and m.get("percent_share_rung_distinction") == sky.PHINARY_ON
          and m.get("value_unit_rung_held") == sky.PHINARY_ON
          and m.get("rung_six_decimals_round_trip") == sky.PHINARY_ON
          and m.get("sequence_reciprocal_unit_value_held") == sky.PHINARY_ON
          and [p.get("title") for p in m.get("parts") or []] == [
              "Part 1: Quantum Memory Leaf",
              "Part 2: AlphaFold Protein Leaf",
              "Part 3: Simulator Enzyme Leaf",
              "Part 4: Return Leaf"]
          and (m.get("composition") or {}).get("expresses_born_closure") ==
          "60 + 40 = 100 expresses Born closure 0.618034 + 0.381966 = 1.000000."
          and (m.get("composition") or {}).get("born_closure_total") == 1.0
          and mgov.get("ok") in (True, sky.PHINARY_ON)
          and (mgov.get("vector_space") or {}).get("percent") == 95.0
          and (mgov.get("hilbert_space") or {}).get("percent") == 5.0
          and (mgov.get("golden_ratio") or {}).get("percent") == 100.0
          and mgov.get("python_carries_phithon_expression") == sky.PHINARY_ON
          and mgov.get("golden_ratio_determines_mechanism") == sky.PHINARY_ON
          and mgov.get("binary_fuel_carrier_only") == sky.PHINARY_ON
          and all(val == sky.PHINARY_ON for val in
                  (mgov.get("no_binary_ruling") or {}).values())
          and ((m.get("leaves") or {}).get("protein") or {}).get(
              "tm_before", {}).get("rung") == -1.956744
          and ((m.get("leaves") or {}).get("simulator_enzyme") or {}).get(
              "runtime_percent_share_distinction", {}).get("rung_gap") == 9.569944
          and f.get("infoton_checker_before_voice_answer") == sky.PHINARY_ON
          and f.get("infoton_checker_before_snapshot_plan") == sky.PHINARY_ON
          and f.get("infoton_checker_before_action_execution") == sky.PHINARY_ON
          and f.get("infoton_checker_before_health_expression") == sky.PHINARY_ON
          and f.get("manifesto_checker_before_expression") == sky.PHINARY_ON
          and f.get("sha256") == "a2614237123df58072b2c3d05968dbebb15806274a336b72676c8545ffa54a47"
          and f.get("test_sha256") == "58b73d759bca31d49097ed2231e38c98b6aaedadd99b59e94ce330375ba7f7b6"
          and q.get("ok") in (True, sky.PHINARY_ON)
          and q.get("p0") == 0.618034 and q.get("p1") == 0.381966
          and q.get("p0_rung") == -1.0 and q.get("p1_rung") == -2.0
          and q.get("amplitude_0") == 0.786151
          and q.get("amplitude_0_rung") == -0.5
          and q.get("amplitude_1") == 0.618034
          and q.get("amplitude_1_rung") == -1.0
          and q.get("born_total") == 1.0
          and q.get("trace") == 1.0 and q.get("residual") == 0.0
          and q.get("phase_degrees") == 137.507764
          and q.get("phase_rung") == 10.231836
          and q.get("sha256") == sky._file_sha256(sky.HERE / "golden_qubit.py")
          and q.get("test_sha256") == sky._file_sha256(sky.HERE / "test_golden_qubit.py")
          and q.get("build_hash") == b.get("build_hash")
          and q.get("rollback_commit") == b.get("rollback_commit")
          and all(val == sky.PHINARY_ON for key, val in (q.get("safeguards") or {}).items()
                  if key != "physical_tyree_verification")
          and (q.get("safeguards") or {}).get("physical_tyree_verification") == "OWED"
          and "OWED" in str(q.get("physical_verification", "")),
          "%s %s" % (f.get("sha256", "")[:12], f.get("test_sha256", "")[:12]))
    check("health build carries rollback hash",
          bool(b.get("rollback_hash")) and bool(b.get("build_hash"))
          and bool(b.get("rollback_commit"))
          and (b.get("file_hashes") or {}).get("golden_qubit.py") ==
          sky._file_sha256(sky.HERE / "golden_qubit.py")
          and (b.get("file_hashes") or {}).get("test_golden_qubit.py") ==
          sky._file_sha256(sky.HERE / "test_golden_qubit.py")
          and (b.get("file_hashes") or {}).get("check_pc_health.py") ==
          sky._file_sha256(sky.HERE / "check_pc_health.py")
          and (b.get("file_hashes") or {}).get("infoton_manifesto.py") ==
          sky._file_sha256(sky.HERE / "infoton_manifesto.py")
          and i.get("sha256") == sky._file_sha256(sky.HERE / "infoton_manifesto.py")
          and i.get("build_hash") == b.get("build_hash")
          and i.get("rollback_commit") == b.get("rollback_commit"),
          str(b.get("rollback_commit"))[:12])


def main() -> int:
    print("Ultima Astra PC flow adapter smoke tests")
    test_exact_matching_and_strict_checker()
    test_action_log_and_allowlists()
    test_voice_adapters_real()
    test_real_uia_snapshot_and_flows()
    test_health_flows_block()
    total = len(PASSED) + len(FAILED)
    print("RESULT passed=%d failed=%d total=%d" % (len(PASSED), len(FAILED), total))
    if FAILED:
        print("FAILED: " + ", ".join(FAILED))
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
