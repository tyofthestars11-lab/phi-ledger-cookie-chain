#!/usr/bin/env python3
"""PC adapters that wire Ultima Astra flows to Tyree's Windows PC.

Voice flow:
  push-to-talk capture -> local faster-whisper -> exact name gate Ultima Astra
  -> local Qwen3 Ollama answer -> local Piper speech.

Snapshot flow:
  Windows UI Automation snapshot -> local-only screenshot delta -> brain JSON
  action plan -> Quantum Echoes checker before execution -> Diamond Gate
  permission -> execution -> fresh snapshot verification.

All screen data stays local. Sensitive windows are excluded. Action logs are
add-only with prior whole + 1. No upload or external send happens here.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import threading
import time
from dataclasses import asdict
from pathlib import Path
from typing import Any, Optional

import ultima_astra_skydive as sky
from ultima_flows import SnapshotFlow, VoiceFlow, exact_app_window, normalize

LANE = sky.LANE
LANE_NAME = sky.LANE_NAME
AUTHORITY = sky.AUTHORITY
PHYSICAL_NOTE = "OWED: Tyree eyes, ears, hands, controller, and device read"
VOICE_ORDER = ["push_to_talk_capture", "local_transcription",
               "exact_name_gate_ultima_astra", "local_qwen3_answer",
               "piper_speech"]
SNAPSHOT_ORDER = ["windows_uia_snapshot", "screenshot_delta_local_only",
                  "brain_plan_json_actions", "quantum_echoes_checker_before_execution",
                  "diamond_gate_permission", "execution",
                  "fresh_snapshot_verification"]
_VOICE_GOLDEN_INDEX = {"index": 0}

HOTKEY_ALLOWLIST = {
    "ctrl+a", "ctrl+z", "ctrl+f", "ctrl+s", "ctrl+home", "ctrl+end",
    "escape", "esc", "tab", "shift+tab",
}
CLIPBOARD_HOTKEYS = {"ctrl+c", "ctrl+v", "ctrl+x", "ctrl+insert", "shift+insert"}
APP_LAUNCH_ALLOWLIST = {
    "notepad", "notepad.exe", "calculator", "calc", "calc.exe",
    "paint", "mspaint", "mspaint.exe",
}
DEFAULT_ACTION_LOG = (Path(os.environ.get("LOCALAPPDATA") or str(Path.home()))
                      / "UltimaAstraSkydive" / "action_log.jsonl")
_LOG_LOCK = threading.RLock()


def normalize_exact(text: str) -> str:
    """Exact normalized app/title only. Punctuation is kept meaningful."""
    value = " ".join(str(text or "").strip().split()).casefold()
    if value.endswith(".exe"):
        value = value[:-4]
    return value


def exact_app_window_strict(snapshot: dict, named_app: str) -> Optional[dict]:
    """Exact normalized app or window title only. No substring match.

    Notepad matches Notepad. Notepad++ never matches Notepad. Note never
    matches Notepad.
    """
    want = normalize_exact(named_app)
    if not want:
        return None
    windows = snapshot.get("windows") if isinstance(snapshot, dict) else None
    if not isinstance(windows, list):
        return None
    for row in windows:
        if not isinstance(row, dict):
            continue
        app = normalize_exact(row.get("app", ""))
        title = normalize_exact(row.get("title", ""))
        if app == want or title == want:
            return row
    return None


def process_app_name(pid: int) -> str:
    try:
        import psutil
        return Path(psutil.Process(int(pid)).name()).stem
    except Exception:
        return ""


def append_action_log(path, entry: dict) -> dict:
    """Append one action log line. Never rewrite prior lines. prior whole + 1."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    with _LOG_LOCK:
        prior = 0
        if target.exists():
            try:
                with open(target, "r", encoding="utf-8") as fh:
                    prior = sum(1 for line in fh if line.strip())
            except OSError:
                prior = 0
        rec = dict(entry)
        rec.setdefault("lane", LANE)
        rec.setdefault("authority", AUTHORITY)
        build = sky._build_identity()
        rec.setdefault("rollback_hash", build.get("rollback_hash", ""))
        rec.setdefault("build_hash", build.get("build_hash", ""))
        rec.setdefault("git_head", build.get("git_head", ""))
        rec.setdefault("rollback_commit", build.get("rollback_commit", ""))
        rec.setdefault("build_file_hashes", build.get("file_hashes", {}))
        info = sky.infoton_checker(sky.GOLDEN_QUBIT_INDEX)
        rec.setdefault("golden_qubit", info.get("golden_qubit"))
        rec.setdefault("infoton", sky.infoton_flow_summary(info))
        rec["prior_whole"] = prior
        rec["seq"] = prior + 1
        rec["updated_whole"] = prior + 1
        rec["at"] = time.time()
        with open(target, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec, sort_keys=True, default=str) + "\n")
            fh.flush()
            try:
                os.fsync(fh.fileno())
            except OSError:
                pass
        return rec


def log_count(path) -> int:
    target = Path(path)
    if not target.exists():
        return 0
    try:
        with open(target, "r", encoding="utf-8") as fh:
            return sum(1 for line in fh if line.strip())
    except OSError:
        return 0


# ---------------------------------------------------------------------------
# Voice adapters


class WhisperSTT:
    """Local faster-whisper adapter. audio_ref may be 'ptt' or a WAV path."""

    def __init__(self, duration_s: float = 5.0):
        self.duration_s = float(duration_s)

    def transcribe(self, audio_ref: str) -> str:
        if audio_ref in (None, "", "ptt", "mic"):
            rec = sky.record_push_to_talk(self.duration_s,
                                          initial_prompt=sky.WAKE_NAME)
            if rec.get("ok") != sky.PHINARY_ON:
                raise RuntimeError("push_to_talk_failed: %s" % rec.get("error", "unknown"))
            return str(rec.get("transcript") or "")
        if isinstance(audio_ref, dict):
            audio_ref = audio_ref.get("wav_path") or audio_ref.get("path") or ""
        result = sky.transcribe_wav_file(str(audio_ref),
                                         initial_prompt=sky.WAKE_NAME)
        if result.get("ok") != sky.PHINARY_ON:
            raise RuntimeError("whisper_failed: %s" % result.get("error", "unknown"))
        return str(result.get("transcript") or "")


class Qwen3Brain:
    """Local Qwen3 Ollama adapter for answers and JSON action plans."""

    def __init__(self, model: Optional[str] = None):
        self.model = model or sky.BRAIN_MODEL
        self.last_plan_result = None

    def answer(self, intent: str) -> str:
        result = sky.brain_answer(intent)
        if result.get("ok") != sky.PHINARY_ON:
            raise RuntimeError("qwen3_answer_failed: %s" % result.get("error", "unknown"))
        return str(result.get("answer") or "")

    def __call__(self, intent: str) -> str:
        return self.answer(intent)

    def plan(self, intent: str, snapshot: dict) -> list:
        result = sky.brain_plan(intent, snapshot, model=self.model)
        self.last_plan_result = result
        if result.get("blocked"):
            raise RuntimeError("qwen3_plan_blocked: %s" % (
                result.get("error") or result.get("reason") or "malformed action"))
        plan = result.get("plan") or {}
        action = action_from_plan(plan)
        return [action] if action is not None else []


def action_from_plan(plan: dict) -> Optional[sky.Action]:
    """Convert a checked local brain plan into a flow Action."""
    if not isinstance(plan, dict):
        return None
    name = str(plan.get("action") or "none").strip().lower()
    target_obj = plan.get("target") if isinstance(plan.get("target"), dict) else {}
    target = str(target_obj.get("name") or "").strip() or None
    control_type = str(target_obj.get("control_type") or "").strip()
    text = str(plan.get("text") or "")
    app = str(plan.get("app") or "")
    speech = str(plan.get("speech") or "")
    reason = str(plan.get("reason") or "")
    action_name = str(plan.get("name") or "")
    if name == "none":
        return None
    if name == "guide":
        kind, risk = "guide", "read"
    elif name == "click":
        kind, risk = "click", "write"
    elif name == "type_text":
        kind, risk = "type", "write"
    elif name == "press_key":
        kind = "hotkey"
        risk = "return" if text.strip().lower() in ("return", "enter") else "read"
    elif name in ("send", "delete", "pay", "install", "publish"):
        kind, risk = "click", name
    else:
        return None
    return sky.Action(
        kind=kind,
        target=target,
        risk=risk,
        text=text,
        app=app,
        name=action_name or (kind + (" " + target if target else "")).strip(),
        speech=speech,
        reason=reason,
        control_type=control_type,
    )


class PiperTTS:
    """Ultima Astra's local Piper voice adapter."""

    def __init__(self, play: bool = False, voice: Optional[str] = None):
        self.play = bool(play)
        self.voice = voice

    def speak(self, text: str) -> dict:
        result = sky.speak_ultima(text, play=self.play)
        ok = result.get("ok") == sky.PHINARY_ON
        return {
            "piper": ok,
            "ok": result.get("ok", sky.PHINARY_REST),
            "text": str(text or ""),
            "spoken": result.get("spoken", ""),
            "audio_bytes": result.get("audio_bytes", 0),
            "played": result.get("played", False),
            "voice": result.get("voice", ""),
            "local_only": True,
            "error": result.get("error", ""),
            "blocker": "" if ok else "piper_failed: %s" % result.get("error", "unknown"),
        }


# ---------------------------------------------------------------------------
# Strict checker for the PC snapshot flow


def strict_checker(actions: list, snapshot: dict, named_app: Optional[str] = None,
                   golden_qubit: Optional[dict] = None,
                   infoton: Optional[dict] = None) -> list:
    """Checker before execution: malformed action, kind, risk, target presence,
    exact app window, type text, golden qubit, and Infoton manifesto closure."""
    out = []
    info = (infoton if isinstance(infoton, dict)
            else sky.infoton_checker(sky.GOLDEN_QUBIT_INDEX))
    qb = (golden_qubit if isinstance(golden_qubit, dict)
          else (info.get("golden_qubit") or
                sky.golden_qubit_check(sky.GOLDEN_QUBIT_INDEX)))
    infosum = sky.infoton_flow_summary(info)
    snapshot = snapshot if isinstance(snapshot, dict) else {}
    windows = snapshot.get("windows") if isinstance(snapshot.get("windows"), list) else []
    window = exact_app_window_strict(snapshot, named_app) if named_app else None
    raw_elements = snapshot.get("elements") if isinstance(snapshot.get("elements"), list) else []
    elements = set()
    for element in raw_elements:
        if isinstance(element, dict):
            elements.add((normalize_exact(element.get("name", "")),
                          str(element.get("control_type", "")),
                          element.get("window_id")))
    for action in actions if isinstance(actions, list) else []:
        errors = []
        if not qb.get("ok"):
            errors.append("golden_qubit checker failed")
        if not info.get("ok"):
            errors.append("infoton checker failed")
        if info.get("swarm_cmb_echoes_ok") not in (True, sky.PHINARY_ON):
            errors.append("swarm CMB Echoes checker failed")
        if infosum.get("percent_share_rung_distinction") != sky.PHINARY_ON:
            errors.append("percent-share rung distinction failed")
        if not isinstance(action, sky.Action):
            out.append({"action": {"raw": str(action)[:200]}, "ok": False,
                        "errors": ["malformed action"], "golden_qubit": qb,
                        "infoton": infosum})
            continue
        kind = str(action.kind or "").strip().lower()
        risk = str(action.risk or "").strip().lower()
        target = str(action.target or "").strip()
        control_type = str(getattr(action, "control_type", "") or "").strip()
        text = str(action.text or "")
        if kind not in {"guide", "click", "type", "scroll", "open_app", "hotkey", "focus"}:
            errors.append("kind %s" % kind)
        if risk not in {"read", "write", "send", "delete", "pay", "return", "install", "publish"}:
            errors.append("risk %s" % risk)
        if kind in {"guide", "click", "type", "scroll", "focus"} and not target:
            errors.append("target missing")
        if kind == "open_app" and not (target or str(action.app or "").strip()):
            errors.append("app launch target missing")
        if kind == "hotkey" and not text.strip():
            errors.append("hotkey text missing")
        if kind in {"guide", "click", "type", "focus", "scroll"} and target:
            def matches(name, ctype, wid):
                return (name == normalize_exact(target)
                        and (not control_type or ctype == control_type)
                        and (wid == (window.get("id") if window else wid)))
            if named_app:
                if window is None:
                    errors.append("exact app window missing: %s" % named_app)
                elif not any(matches(n, c, w) for n, c, w in elements):
                    errors.append("target not in exact app window: %s" % target)
            else:
                if not any(name == normalize_exact(target)
                           and (not control_type or ctype == control_type)
                           for name, ctype, _wid in elements):
                    errors.append("target missing from snapshot: %s" % target)
        if kind == "type" and not text.strip():
            errors.append("type text empty")
        out.append({"action": asdict(action), "ok": not errors, "errors": errors,
                    "golden_qubit": qb, "infoton": infosum})
    if not isinstance(actions, list):
        out.append({"action": {"raw": str(actions)[:200]}, "ok": False,
                    "errors": ["malformed action list"], "golden_qubit": qb,
                    "infoton": infosum})
    return out


# ---------------------------------------------------------------------------
# Windows UIA + mss OS adapter


def pywinauto_window_rows() -> list:
    """Enumerate top-level windows through pywinauto's UIA backend."""
    try:
        from pywinauto import Desktop
    except Exception:
        return []
    rows = []
    try:
        for win in Desktop(backend="uia").windows():
            try:
                title = str(win.window_text() or "")
                if not title:
                    continue
                rect = win.rectangle()
                bounds = [int(rect.left), int(rect.top),
                          int(rect.right), int(rect.bottom)]
                if bounds[2] <= bounds[0] or bounds[3] <= bounds[1]:
                    continue
                pid = int(win.process_id() or 0)
                handle = int(win.handle or 0)
                rows.append({
                    "id": handle,
                    "app": process_app_name(pid),
                    "title": title,
                    "bounds": bounds,
                    "pid": pid,
                    "sensitive": sky.is_sensitive_title(title),
                    "ctrl": None,
                })
            except Exception:
                continue
    except Exception:
        return []
    return rows


class UiaOSAdapter:
    """Windows UIA snapshot/execute adapter with local-only screen deltas."""

    def __init__(self, named_app: Optional[str] = None, log_path=None,
                 timeout_s: float = 8.0, show_overlay: bool = False,
                 allow_clipboard: bool = False):
        self.named_app = named_app
        self.log_path = Path(log_path) if log_path else DEFAULT_ACTION_LOG
        self.timeout_s = float(timeout_s)
        self.show_overlay = bool(show_overlay)
        self.allow_clipboard = bool(allow_clipboard)
        self.last_snapshot = None
        self.previous_shot = None
        self._last_ctrls = {}
        self._golden_index = 0
        self.golden_qubit = None
        self.infoton = None
        self._build = sky._build_identity()

    # -- snapshot -----------------------------------------------------------

    def _top_windows(self) -> list:
        auto = sky._uiautomation()
        root = auto.GetRootControl()
        rows = []
        try:
            children = list(root.GetChildren())
        except Exception:
            children = []
        for ctrl in children:
            title = str(getattr(ctrl, "Name", "") or "")
            if not title:
                continue
            bounds = sky._control_bounds(ctrl)
            if bounds[2] <= bounds[0] or bounds[3] <= bounds[1]:
                continue
            pid = int(getattr(ctrl, "ProcessId", 0) or 0)
            handle = int(getattr(ctrl, "NativeWindowHandle", 0) or 0)
            rows.append({
                "id": handle,
                "app": process_app_name(pid),
                "title": title,
                "bounds": bounds,
                "pid": pid,
                "sensitive": sky.is_sensitive_title(title),
                "ctrl": ctrl,
            })
        if not rows:
            return pywinauto_window_rows()
        return rows

    def snapshot(self) -> dict:
        rows = self._top_windows()
        sensitive_rows = [r for r in rows if r.get("sensitive")]
        visible_rows = [r for r in rows if not r.get("sensitive")]
        public_windows = [{
            "id": r["id"], "app": r["app"], "title": r["title"],
            "bounds": r["bounds"],
        } for r in visible_rows]
        snap = {
            "ok": sky.PHINARY_ON,
            "lane": LANE,
            "windows": public_windows,
            "elements": [],
            "window": {"id": 0, "app": "", "title": "", "bounds": [0, 0, 0, 0]},
            "screenshot": None,
            "local_only": True,
            "uploaded": False,
            "screen_never_uploads": sky.PHINARY_ON,
            "sensitive_excluded_count": len(sensitive_rows),
            "sensitive_excluded": True,
            "captured_at": time.time(),
        }
        if self.named_app:
            sensitive_match = exact_app_window_strict(
                {"windows": [{"id": r["id"], "app": r["app"],
                              "title": r["title"]} for r in sensitive_rows]},
                self.named_app)
            if sensitive_match:
                snap["ok"] = sky.PHINARY_REST
                snap["blocked"] = "sensitive_window_excluded"
                snap["blocker"] = "sensitive_window_excluded: %s" % self.named_app
                snap["window"] = {"id": sensitive_match["id"],
                                  "app": sensitive_match["app"],
                                  "title": sensitive_match["title"],
                                  "bounds": [0, 0, 0, 0]}
                self.last_snapshot = snap
                return snap
        target = None
        if self.named_app:
            target = exact_app_window_strict(snap, self.named_app)
            if target is None and any(
                    strict_match_any(r, self.named_app) for r in visible_rows):
                target = next(r for r in visible_rows
                              if strict_match_any(r, self.named_app))
        else:
            fg = sky.foreground_window_info()
            fg_title = normalize_exact(fg.get("title") or "")
            if fg_title:
                target = next((w for w in public_windows
                               if normalize_exact(w.get("title", "")) == fg_title), None)
            if target is None and public_windows:
                target = public_windows[0]
        self._last_ctrls = {r["id"]: r["ctrl"] for r in visible_rows
                            if r.get("ctrl") is not None}
        if target is None:
            snap["blocker"] = ("exact app window missing: %s" % self.named_app
                               if self.named_app else "no window found")
            self.last_snapshot = snap
            return snap
        row = next((r for r in visible_rows if r["id"] == target["id"]), None)
        if row is None:
            snap["blocker"] = "exact app window missing: %s" % (self.named_app or "")
            self.last_snapshot = snap
            return snap
        if row.get("ctrl") is None:
            try:
                row["ctrl"] = sky._uiautomation().ControlFromHandle(row["id"])
            except Exception:
                row["ctrl"] = None
        if row.get("ctrl") is None:
            snap["blocker"] = "exact app window control unavailable: %s" % (self.named_app or "")
            self.last_snapshot = snap
            return snap
        elements = []
        sky._walk_controls(row["ctrl"], elements, 280)
        for element in elements:
            element["window_id"] = row["id"]
        snap["elements"] = elements
        snap["window"] = {
            "id": row["id"], "app": row["app"], "title": row["title"],
            "bounds": row["bounds"],
        }
        shot = sky.capture_screen_delta(row["bounds"],
                                        previous_image=self.previous_shot,
                                        window_title=row["title"])
        if shot.get("image") is not None:
            self.previous_shot = shot.get("image")
        snap["screenshot"] = sky.public_shot(shot)
        core = json.dumps({"windows": public_windows, "elements": elements},
                          sort_keys=True, default=str).encode("utf-8")
        snap["snapshot_id"] = hashlib.sha256(core).hexdigest()
        self.last_snapshot = snap
        return snap

    # -- helpers ------------------------------------------------------------

    def _find_element(self, snapshot: dict, target: str,
                      control_type: str = "") -> Optional[dict]:
        want = normalize_exact(target)
        wanted_type = str(control_type or "")
        for row in (snapshot or {}).get("elements") or []:
            if normalize_exact(row.get("name", "")) != want:
                continue
            if wanted_type and str(row.get("control_type", "")) != wanted_type:
                continue
            return row
        return None

    def _control_for(self, snapshot: dict, element: dict):
        window = snapshot.get("window") or {}
        top = self._last_ctrls.get(window.get("id"))
        if top is None:
            return None
        wanted_name = str(element.get("name") or "")
        wanted_type = str(element.get("control_type") or "")
        wanted_bounds = element.get("bounds") or [0, 0, 0, 0]
        wx = (wanted_bounds[0] + wanted_bounds[2]) / 2.0
        wy = (wanted_bounds[1] + wanted_bounds[3]) / 2.0
        best, best_score = None, None
        stack = [(top, 0)]
        seen = 0
        while stack and seen < 350:
            ctrl, depth = stack.pop()
            seen += 1
            row = sky._control_row(ctrl)
            if row["name"] == wanted_name and row["control_type"] == wanted_type:
                b = row["bounds"]
                score = abs((b[0] + b[2]) / 2.0 - wx) + abs((b[1] + b[3]) / 2.0 - wy)
                if best_score is None or score < best_score:
                    best, best_score = ctrl, score
            if depth < 7:
                try:
                    for child in ctrl.GetChildren():
                        stack.append((child, depth + 1))
                except Exception:
                    pass
        if best is not None:
            return best
        stack = [(top, 0)]
        seen = 0
        while stack and seen < 500:
            ctrl, depth = stack.pop()
            seen += 1
            if str(getattr(ctrl, "Name", "") or "") == wanted_name:
                return ctrl
            if depth < 7:
                try:
                    for child in ctrl.GetChildren():
                        stack.append((child, depth + 1))
                except Exception:
                    pass
        return None

    def _fresh_and_stale(self, action: sky.Action, prior: Optional[dict]):
        fresh = self.snapshot()
        if fresh.get("blocked") or fresh.get("ok") != sky.PHINARY_ON:
            return None, None, {
                "executed": False,
                "blocked": fresh.get("blocker") or fresh.get("blocked") or "snapshot_failed",
                "stale_reread": True,
            }
        window = fresh.get("window") or {}
        if not window.get("id"):
            return None, None, {
                "executed": False,
                "blocked": "exact app window missing after fresh re-read: %s" % (
                    self.named_app or ""),
                "stale_reread": True,
            }
        row = self._find_element(fresh, action.target or "",
                                 getattr(action, "control_type", ""))
        if row is None:
            return None, None, {
                "executed": False,
                "blocked": "stale_snapshot: target missing after fresh re-read: %s" % (
                    action.target or ""),
                "stale_reread": True,
            }
        if isinstance(prior, dict):
            prior_row = self._find_element(prior, action.target or "",
                                           getattr(action, "control_type", ""))
            if prior_row:
                pb = prior_row.get("bounds") or []
                fb = row.get("bounds") or []
                if len(pb) == 4 and len(fb) == 4:
                    if any(abs(int(a) - int(b)) > 2 for a, b in zip(pb, fb)):
                        return None, None, {
                            "executed": False,
                            "blocked": "stale_snapshot: element bounds changed before click: %s %s -> %s" % (
                                action.target, pb, fb),
                            "stale_reread": True,
                        }
            prior_window = prior.get("window") or {}
            if prior_window.get("id") and prior_window.get("id") != window.get("id"):
                return None, None, {
                    "executed": False,
                    "blocked": "stale_snapshot: exact window changed before click",
                    "stale_reread": True,
                }
        ctrl = self._control_for(fresh, row)
        if ctrl is None:
            return None, None, {
                "executed": False,
                "blocked": "stale_snapshot: control no longer found in exact window",
                "stale_reread": True,
            }
        return fresh, (row, ctrl), None

    def highlight(self, action: sky.Action) -> dict:
        snap = self.last_snapshot or self.snapshot()
        row = self._find_element(snap, action.target or "",
                                 getattr(action, "control_type", ""))
        if row is None:
            return {"ok": sky.PHINARY_REST, "blocked": "target_not_in_snapshot",
                    "os_write": False, "os_input": False}
        out = {
            "ok": sky.PHINARY_ON,
            "target": action.target,
            "bounds": row.get("bounds"),
            "click_through": True,
            "os_write": False,
            "os_input": False,
        }
        if self.show_overlay and row.get("bounds"):
            started = sky.show_guide_overlay(row["bounds"], LANE_NAME)
            out["overlay_started"] = bool(started.get("started"))
        return out

    # -- execution ----------------------------------------------------------

    def _log(self, action: sky.Action, result: dict, event: str = "execute",
             golden_qubit: Optional[dict] = None,
             infoton: Optional[dict] = None) -> dict:
        info = (infoton if isinstance(infoton, dict) and "manifesto" in infoton
                else getattr(self, "infoton", None))
        if not isinstance(info, dict):
            info = sky.infoton_checker(sky.GOLDEN_QUBIT_INDEX)
        qb = (golden_qubit
              or info.get("golden_qubit")
              or self.golden_qubit
              or sky.golden_qubit_check(sky.GOLDEN_QUBIT_INDEX))
        rec = {
            "event": event,
            "mode": getattr(self, "mode", ""),
            "action": asdict(action) if isinstance(action, sky.Action) else str(action),
            "result": {k: v for k, v in (result or {}).items()
                       if k not in ("image",)},
            "golden_qubit": qb,
            "infoton": sky.infoton_flow_summary(info),
            "rollback_hash": self._build.get("rollback_hash", ""),
            "build_hash": self._build.get("build_hash", ""),
            "rollback_commit": self._build.get("rollback_commit", ""),
            "git_head": self._build.get("git_head", ""),
            "build_file_hashes": self._build.get("file_hashes", {}),
            "physical_verification": PHYSICAL_NOTE,
        }
        try:
            return append_action_log(self.log_path, rec)
        except Exception as exc:
            return {"ok": sky.PHINARY_REST, "error": str(exc)[:160]}

    def log_flow(self, action, result: dict, event: str = "flow",
                 golden_qubit: Optional[dict] = None,
                 infoton: Optional[dict] = None) -> dict:
        info = (infoton if isinstance(infoton, dict) and "manifesto" in infoton
                else getattr(self, "infoton", None))
        if not isinstance(info, dict):
            info = sky.infoton_checker(sky.GOLDEN_QUBIT_INDEX)
        qb = (golden_qubit
              or info.get("golden_qubit")
              or self.golden_qubit
              or sky.golden_qubit_check(sky.GOLDEN_QUBIT_INDEX))
        rec = {
            "event": event,
            "mode": getattr(self, "mode", ""),
            "action": asdict(action) if isinstance(action, sky.Action) else str(action),
            "result": {k: v for k, v in (result or {}).items()
                       if k not in ("image",)},
            "golden_qubit": qb,
            "infoton": sky.infoton_flow_summary(info),
            "rollback_hash": self._build.get("rollback_hash", ""),
            "build_hash": self._build.get("build_hash", ""),
            "rollback_commit": self._build.get("rollback_commit", ""),
            "git_head": self._build.get("git_head", ""),
            "build_file_hashes": self._build.get("file_hashes", {}),
            "physical_verification": PHYSICAL_NOTE,
        }
        try:
            return append_action_log(self.log_path, rec)
        except Exception as exc:
            return {"ok": sky.PHINARY_REST, "error": str(exc)[:160]}

    def _timeout_block(self, kind: str, elapsed: float) -> dict:
        return {
            "executed": False,
            "blocked": "skydive_timeout: %s took %.2fs over %.2fs limit" % (
                kind, elapsed, self.timeout_s),
            "elapsed_s": round(elapsed, 3),
            "timeout_s": self.timeout_s,
        }

    def execute(self, action: sky.Action) -> dict:
        start = time.monotonic()
        prior = self.last_snapshot
        if self.infoton is None:
            if self.golden_qubit is None:
                self._golden_index += 1
                info = sky.infoton_checker(self._golden_index)
            else:
                info = sky.infoton_checker(sky.GOLDEN_QUBIT_INDEX)
                info = {**info, "golden_qubit": self.golden_qubit,
                        "ok": bool(self.golden_qubit.get("ok") and info.get("ok"))}
            self.infoton = info
        else:
            info = self.infoton
        qb = info.get("golden_qubit") or {}
        infosum = sky.infoton_flow_summary(info)
        if not info.get("ok") or not qb.get("ok"):
            result = {"executed": False, "golden_qubit": qb, "infoton": infosum,
                      "blocked": "infoton_checker_failed: Born closure, manifest, or rung not exact"}
            self._log(action, result, "infoton_blocked", qb)
            return result
        try:
            result = self._execute(action, prior)
        except Exception as exc:
            result = {"executed": False, "blocked": "skydive_error: %s" % str(exc)[:200]}
        if isinstance(result, dict):
            result.setdefault("golden_qubit", qb)
            result.setdefault("infoton", infosum)
        elapsed = time.monotonic() - start
        if elapsed > self.timeout_s and not str(result.get("blocked", "")).startswith("skydive_timeout"):
            result = self._timeout_block(action.kind, elapsed)
            result["partial"] = True
        if isinstance(result, dict):
            result["golden_qubit"] = qb
            result["infoton"] = infosum
        self._log(action, result, "execute", qb)
        return result

    def _execute(self, action: sky.Action, prior: Optional[dict]) -> dict:
        kind = str(action.kind or "").strip().lower()
        if kind == "guide":
            hl = self.highlight(action)
            return {"executed": False, "guide": True, "highlight": hl,
                    "os_write": False, "os_input": False}
        if kind == "open_app":
            app = normalize_exact(action.target or action.app)
            allowed = {normalize_exact(a) for a in APP_LAUNCH_ALLOWLIST}
            if app not in allowed:
                return {"executed": False,
                        "blocked": "app_launch_not_allowlisted: %s" % (action.target or action.app)}
            exe = {"notepad": "notepad.exe", "calculator": "calc.exe",
                   "calc": "calc.exe", "paint": "mspaint.exe",
                   "mspaint": "mspaint.exe"}.get(app, app + ".exe")
            try:
                proc = subprocess.Popen([exe], shell=False)
                return {"executed": True, "method": "app_launch",
                        "launched": exe, "pid": proc.pid,
                        "verified": False,
                        "note": "Launched from allowlist; fresh window snapshot is separate."}
            except Exception as exc:
                return {"executed": False,
                        "blocked": "app_launch_failed: %s" % str(exc)[:160]}
        if kind == "hotkey":
            key = re.sub(r"\s+", "", str(action.text or "").lower())
            if key in CLIPBOARD_HOTKEYS and not self.allow_clipboard:
                return {"executed": False,
                        "blocked": "clipboard_untouched_unless_tyree_names_it: %s" % key}
            if key not in HOTKEY_ALLOWLIST:
                return {"executed": False, "blocked": "hotkey_not_allowlisted: %s" % key}
            fresh = self.snapshot()
            if fresh.get("blocked") or not (fresh.get("window") or {}).get("id"):
                return {"executed": False, "blocked": "exact app window missing: %s" % (
                    self.named_app or "")}
            auto = sky._uiautomation()
            mapping = {
                "ctrl+a": "^{a}", "ctrl+z": "^{z}", "ctrl+f": "^{f}",
                "ctrl+s": "^{s}", "ctrl+home": "^{Home}", "ctrl+end": "^{End}",
                "escape": "{Esc}", "esc": "{Esc}", "tab": "{Tab}",
                "shift+tab": "+{Tab}",
            }
            auto.SendKeys(mapping[key], waitTime=0.05)
            after = self.snapshot()
            return {"executed": True, "method": "send_keys", "hotkey": key,
                    "clipboard_touched": False,
                    "verified": after.get("snapshot_id") != fresh.get("snapshot_id"),
                    "snapshot_before": fresh.get("snapshot_id"),
                    "snapshot_after": after.get("snapshot_id")}
        if kind == "scroll":
            fresh, found, block = self._fresh_and_stale(action, prior)
            if block:
                return block
            row, ctrl = found
            try:
                ctrl.SetFocus()
            except Exception:
                pass
            sky._uiautomation().SendKeys("{PageDown}", waitTime=0.05)
            time.sleep(0.2)
            after = self.snapshot()
            row_after = self._find_element(after, action.target or "",
                                           getattr(action, "control_type", ""))
            rechecked = row_after is not None
            result = {
                "executed": True,
                "method": "scroll_page_down",
                "bounds_before": row.get("bounds"),
                "bounds_after": (row_after or {}).get("bounds"),
                "bounds_rechecked": rechecked,
                "stale_reread": True,
                "verified": rechecked and after.get("snapshot_id") != fresh.get("snapshot_id"),
                "snapshot_after": after.get("snapshot_id"),
            }
            if not rechecked:
                result["blocked"] = "bounds_recheck_failed: target missing after scroll"
            return result
        fresh, found, block = self._fresh_and_stale(action, prior)
        if block:
            return block
        row, ctrl = found
        if kind == "type":
            text = str(action.text or "")
            value_read = None
            method = ""
            try:
                ctrl.SetFocus()
            except Exception:
                pass
            try:
                pattern = ctrl.GetValuePattern()
                if pattern is not None:
                    pattern.SetValue(text)
                    value_read = pattern.GetValue()
                    method = "value_pattern"
            except Exception:
                value_read = None
            if not method:
                try:
                    ctrl.Click(simulateMove=False)
                except Exception:
                    pass
                sky._uiautomation().SendKeys(text, waitTime=0.03)
                method = "send_keys"
                try:
                    pattern = ctrl.GetValuePattern()
                    if pattern is not None:
                        value_read = pattern.GetValue()
                except Exception:
                    value_read = None
            focus_verified = bool(getattr(ctrl, "HasKeyboardFocus", False))
            value_verified = (value_read == text) if value_read is not None else True
            time.sleep(0.15)
            after = self.snapshot()
            result = {
                "executed": True,
                "method": method,
                "stale_reread": True,
                "focus_verified": focus_verified,
                "value_read": value_read,
                "value_verified": value_verified,
                "text_length": len(text),
                "verified": bool(focus_verified and value_verified),
                "snapshot_after": after.get("snapshot_id"),
            }
            if not (focus_verified and value_verified):
                result["executed"] = False
                result["blocked"] = "focus_verification_failed: focus=%s value_verified=%s" % (
                    focus_verified, value_verified)
            return result
        if kind == "focus":
            try:
                ctrl.SetFocus()
                time.sleep(0.1)
                focus_verified = bool(getattr(ctrl, "HasKeyboardFocus", False))
            except Exception as exc:
                return {"executed": False,
                        "blocked": "focus_verification_failed: %s" % str(exc)[:160]}
            return {"executed": True, "method": "set_focus",
                    "stale_reread": True, "focus_verified": focus_verified,
                    "verified": focus_verified,
                    "blocked": "" if focus_verified else "focus_verification_failed"}
        # click, send, delete, pay, install, publish share a checked click.
        method = ""
        try:
            invoke = ctrl.GetInvokePattern()
            if invoke is not None:
                invoke.Invoke()
                method = "invoke_pattern"
        except Exception:
            method = ""
        if not method:
            try:
                ctrl.Click(simulateMove=False)
                method = "click"
            except Exception as exc:
                return {"executed": False,
                        "blocked": "click_failed: %s" % str(exc)[:160],
                        "stale_reread": True}
        time.sleep(0.3)
        after = self.snapshot()
        changed = after.get("snapshot_id") != fresh.get("snapshot_id")
        result = {
            "executed": True,
            "method": method,
            "stale_reread": True,
            "bounds_checked": row.get("bounds"),
            "verified": bool(changed),
            "snapshot_before": fresh.get("snapshot_id"),
            "snapshot_after": after.get("snapshot_id"),
            "fresh_snapshot_windows": len(after.get("windows") or []),
        }
        if not changed:
            result["blocked"] = "post_action_not_verified: fresh snapshot unchanged"
        return result


def strict_match_any(row: dict, named_app: str) -> bool:
    want = normalize_exact(named_app)
    return normalize_exact(row.get("app", "")) == want or normalize_exact(
        row.get("title", "")) == want


# ---------------------------------------------------------------------------
# Flow runner with strict checker and add-only logs


class PcSnapshotFlow(SnapshotFlow):
    """SnapshotFlow with the strict checker and PC add-only action log."""

    def __init__(self, os_adapter, brain, mode: str = "guide", approved=None):
        super().__init__(os_adapter, brain, mode=mode, approved=approved)

    def _log(self, action, result: dict, event: str) -> None:
        if hasattr(self.os, "log_flow"):
            try:
                self.os.log_flow(action, result, event)
            except Exception:
                pass

    def run(self, intent: str, named_app: Optional[str] = None, actions=None) -> dict:
        self.index += 1
        if hasattr(self.os, "named_app"):
            self.os.named_app = named_app
        if hasattr(self.os, "mode"):
            self.os.mode = self.mode
        snapshot = self.os.snapshot()
        infoton_info = sky.infoton_checker(self.index)
        golden = infoton_info.get("golden_qubit") or sky.golden_qubit_check(self.index)
        infoton_summary = sky.infoton_flow_summary(infoton_info)
        if hasattr(self.os, "golden_qubit"):
            self.os.golden_qubit = golden
        if hasattr(self.os, "infoton"):
            self.os.infoton = infoton_info
        if hasattr(self.gate, "golden_qubit"):
            self.gate.golden_qubit = golden
        gq_fields = {
            "golden_qubit": golden,
            "infoton": infoton_summary,
            "phase_degrees": golden.get("phase_degrees"),
            "golden_angle_rung": golden.get("phase_rung"),
            "golden_qubit_checker_before_snapshot_plan": sky.PHINARY_ON,
            "golden_qubit_checker_before_action_execution": sky.PHINARY_ON,
            "infoton_checker_before_snapshot_plan": sky.PHINARY_ON,
            "infoton_checker_before_action_execution": sky.PHINARY_ON,
            "manifesto_checker_before_expression": sky.PHINARY_ON,
            "percent_share_rung_distinction": infoton_info.get(
                "percent_share_rung_distinction"),
            "swarm_cmb_echoes": infoton_info.get("swarm_cmb_echoes"),
            "swarm_cmb_echoes_ok": infoton_info.get("swarm_cmb_echoes_ok"),
            "cmb_temperature_k": infoton_info.get("cmb_temperature_k"),
            "cmb_rung": infoton_info.get("cmb_rung"),
            "light_speed_mps": infoton_info.get("light_speed_mps"),
            "light_speed_rung": infoton_info.get("light_speed_rung"),
            "exact_name_lane_home": sky.PHINARY_ON,
            "wrong_name_silence": sky.PHINARY_ON,
            "checker_before_expression": sky.PHINARY_ON,
            "golden_eye_cache": sky.PHINARY_ON,
            "exact_name_gate_governs_answering": sky.PHINARY_ON,
            "no_lane_answers_another": sky.PHINARY_ON,
            "exact_app_window_matching_unchanged": sky.PHINARY_ON,
        }
        if snapshot.get("blocked"):
            return {
                "ok": sky.PHINARY_REST,
                "lane": LANE,
                "lane_name": LANE_NAME,
                "intent": intent,
                "named_app": named_app,
                "mode": self.mode,
                "blocked": snapshot.get("blocked"),
                "blocker": snapshot.get("blocker", snapshot.get("blocked")),
                "results": [],
                "diamond_lock_rung": round(sky.DIAMOND_LOCK_RUNG, 6),
                "verified_snapshot_windows": len(snapshot.get("windows") or []),
                "physical_verification": PHYSICAL_NOTE,
                **gq_fields,
            }
        if not golden.get("ok") or not infoton_info.get("ok"):
            reason = ("golden_qubit_checker_failed" if not golden.get("ok")
                      else "infoton_checker_failed")
            blocker = ("golden_qubit_checker_failed: Born closure or trace not exact"
                       if not golden.get("ok") else
                       "infoton_checker_failed: Born closure, manifest, or rung not exact")
            return {
                "ok": sky.PHINARY_REST,
                "lane": LANE,
                "lane_name": LANE_NAME,
                "intent": intent,
                "named_app": named_app,
                "mode": self.mode,
                "blocked": reason,
                "blocker": blocker,
                "results": [],
                "diamond_lock_rung": round(sky.DIAMOND_LOCK_RUNG, 6),
                "verified_snapshot_windows": len(snapshot.get("windows") or []),
                "physical_verification": PHYSICAL_NOTE,
                **gq_fields,
            }
        if actions is None:
            try:
                plan_intent = (intent + "\n\n" + sky.golden_qubit_context_text(golden) +
                               "\n\n" + sky.infoton_context_text(infoton_info))
                actions = self.brain.plan(plan_intent, snapshot)
            except Exception as exc:
                return {
                    "ok": sky.PHINARY_REST,
                    "lane": LANE,
                    "lane_name": LANE_NAME,
                    "intent": intent,
                    "named_app": named_app,
                    "mode": self.mode,
                    "blocked": "brain_plan_failed",
                    "blocker": "brain_plan_failed: %s" % str(exc)[:240],
                    "results": [],
                    "diamond_lock_rung": round(sky.DIAMOND_LOCK_RUNG, 6),
                    "verified_snapshot_windows": len(snapshot.get("windows") or []),
                    "physical_verification": PHYSICAL_NOTE,
                    **gq_fields,
                }
        checked = strict_checker(actions, snapshot, named_app,
                                golden_qubit=golden, infoton=infoton_info)
        results = []
        for item, action in zip(checked, actions if isinstance(actions, list) else []):
            item = {**item, "golden_qubit": golden, "infoton": infoton_summary}
            if not item["ok"]:
                res = {**item, "allowed": False,
                       "result": {"blocked": "checker",
                                  "exact_blocker": "; ".join(item["errors"])}}
                results.append(res)
                self._log(action, res, "checker_blocked")
                continue
            if self.mode == "dry_run":
                why = "dry-run explains only; no OS write or input"
                res = {
                    **item,
                    "allowed": False,
                    "gate": why,
                    "result": {
                        "explained": True,
                        "guide": True,
                        "would_execute": asdict(action),
                        "os_write": False,
                        "os_input": False,
                        "blocker": "",
                    },
                }
                results.append(res)
                self._log(action, res, "dry_run")
                continue
            ok, why = self.gate.allow(action, self.mode)
            if not ok:
                res = {
                    **item,
                    "allowed": False,
                    "gate": why,
                    "result": {"blocked": "diamond_gate", "exact_blocker": why},
                }
                results.append(res)
                self._log(action, res, "gate_blocked")
                continue
            if self.mode in {"drive", "background"}:
                result = self.os.execute(action)
            else:
                highlight = (self.os.highlight(action)
                             if hasattr(self.os, "highlight") else None)
                result = {"guide": True, "highlight": highlight,
                          "os_write": False, "os_input": False}
                self._log(action, {**item, "result": result}, "guide")
            results.append({**item, "allowed": True, "gate": why, "result": result})
        verify = self.os.snapshot()
        build = sky._build_identity()
        blocked = ""
        for entry in results:
            result = entry.get("result") or {}
            exact = result.get("blocked") or result.get("exact_blocker")
            if exact:
                blocked = exact
                break
        return {
            "ok": sky.PHINARY_ON if not blocked else sky.PHINARY_REST,
            "lane": LANE,
            "lane_name": LANE_NAME,
            "intent": intent,
            "named_app": named_app,
            "mode": self.mode,
            "diamond_lock_rung": round(sky.DIAMOND_LOCK_RUNG, 6),
            "results": results,
            "verified_snapshot_windows": len(verify.get("windows") or []),
            "checker_before_execution": sky.PHINARY_ON,
            "snapshot_order": list(SNAPSHOT_ORDER),
            **gq_fields,
            "local_only": True,
            "uploaded": False,
            "screen_never_uploads": sky.PHINARY_ON,
            "blocked": blocked,
            "blocker": blocked,
            "build_hash": build.get("build_hash", ""),
            "rollback_hash": build.get("rollback_hash", ""),
            "rollback_commit": build.get("rollback_commit", ""),
            "git_head": build.get("git_head", ""),
            "physical_verification": PHYSICAL_NOTE,
        }


# ---------------------------------------------------------------------------
# Convenience runners and CLI


def run_voice_flow(audio_ref: str = "ptt", play: bool = False,
                   duration_s: float = 5.0, stt=None, brain=None, tts=None) -> dict:
    """Run voice flow with real local adapters unless injected.

    Exact name gate still runs first. Only after a correct name does the golden
    qubit checker run and pass index/phase/Born closure into Qwen3 and Piper.
    """
    actual_brain = brain or Qwen3Brain()
    actual_tts = tts or PiperTTS(play=play)
    state = {"golden_qubit": None, "infoton": None, "infoton_summary": None,
             "swarm_cmb_echoes": None, "cache_hit": False, "cache_miss": False,
             "golden_eye_cache_hit": None, "golden_eye_cache_miss": None,
             "response_elapsed_ms": None}

    def golden_brain(intent):
        with _LOG_LOCK:
            _VOICE_GOLDEN_INDEX["index"] += 1
            idx = _VOICE_GOLDEN_INDEX["index"]
        if sky.swarm_known_address(intent):
            respond_out = sky.swarm_cmb_echoes_respond(LANE_NAME, intent)
            if respond_out.get("ok") == sky.PHINARY_ON:
                state["golden_qubit"] = (respond_out.get("golden_qubit") or
                                         sky.golden_qubit_check(idx))
                state["infoton"] = None
                state["infoton_summary"] = respond_out.get("infoton")
                state["swarm_cmb_echoes"] = respond_out.get("swarm_cmb_echoes")
                state["cache_hit"] = bool(respond_out.get("cache_hit"))
                state["cache_miss"] = bool(respond_out.get("cache_miss"))
                state["golden_eye_cache_hit"] = respond_out.get("golden_eye_cache_hit")
                state["golden_eye_cache_miss"] = respond_out.get("golden_eye_cache_miss")
                state["response_elapsed_ms"] = respond_out.get("elapsed_ms")
                return respond_out.get("answer", "")
        info = sky.infoton_checker(idx)
        qb = info.get("golden_qubit") or {}
        if (not info.get("ok") or not qb.get("ok") or
                info.get("swarm_cmb_echoes_ok") not in (True, sky.PHINARY_ON)):
            raise RuntimeError(
                "infoton_checker_failed: Born closure, manifest, or rung not exact")
        state["golden_qubit"] = qb
        state["infoton"] = info
        state["infoton_summary"] = sky.infoton_flow_summary(info)
        state["swarm_cmb_echoes"] = info.get("swarm_cmb_echoes")
        context = (sky.golden_qubit_context_text(qb) + "\n\n" +
                   sky.infoton_context_text(info))
        return actual_brain(intent + "\n\n" + context)

    class GoldenSpeech:
        def speak(self, text):
            out = actual_tts.speak(text)
            qb = state.get("golden_qubit")
            info = state.get("infoton")
            summary = state.get("infoton_summary") or (
                sky.infoton_flow_summary(info) if info else None)
            if isinstance(out, dict) and qb:
                out = dict(out)
                out["golden_qubit"] = qb
                if summary:
                    out["infoton"] = summary
            return out

    flow = VoiceFlow(stt or WhisperSTT(duration_s), golden_brain, GoldenSpeech())
    try:
        result = flow.run(audio_ref)
    except Exception as exc:
        qb = state.get("golden_qubit")
        info = state.get("infoton")
        summary = state.get("infoton_summary") or (
            sky.infoton_flow_summary(info) if info else None)
        return {
            "ok": sky.PHINARY_REST,
            "lane": LANE,
            "lane_name": LANE_NAME,
            "allowed": False,
            "spoken": None,
            "blocked": "voice_flow_failed",
            "blocker": "voice_flow_failed: %s" % str(exc)[:240],
            "voice_order": list(VOICE_ORDER),
            "golden_qubit": qb,
            "infoton": summary,
            "swarm_cmb_echoes": state.get("swarm_cmb_echoes"),
            "swarm_cmb_echoes_ok": (state.get("swarm_cmb_echoes") or {}).get("ok"),
            "golden_eye_cache": sky.PHINARY_ON,
            "cache_hit": bool(state.get("cache_hit")),
            "cache_miss": bool(state.get("cache_miss")),
            "golden_eye_cache_hit": state.get("golden_eye_cache_hit"),
            "golden_eye_cache_miss": state.get("golden_eye_cache_miss"),
            "response_elapsed_ms": state.get("response_elapsed_ms"),
            "exact_name_lane_home": sky.PHINARY_ON,
            "wrong_name_silence": sky.PHINARY_ON,
            "checker_before_expression": sky.PHINARY_ON,
            "golden_qubit_checker_before_voice_answer": sky.PHINARY_ON,
            "infoton_checker_before_voice_answer": sky.PHINARY_ON,
            "manifesto_checker_before_expression": sky.PHINARY_ON,
            "percent_share_rung_distinction": (
                info.get("percent_share_rung_distinction") if info else
                (summary or {}).get("percent_share_rung_distinction")),
            "exact_name_gate_governs_answering": sky.PHINARY_ON,
            "no_lane_answers_another": sky.PHINARY_ON,
            "local_only": True,
            "uploaded": False,
            "physical_verification": PHYSICAL_NOTE,
        }
    allowed = bool(result.get("allowed"))
    blocker = ""
    if allowed:
        spoken = result.get("spoken") or {}
        if not spoken.get("piper") or spoken.get("blocker"):
            blocker = spoken.get("blocker") or "piper_failed"
    else:
        blocker = result.get("reason") or "wrong-name silence"
    qb = state.get("golden_qubit") or {}
    info = state.get("infoton")
    summary = state.get("infoton_summary") or (
        sky.infoton_flow_summary(info) if info else None)
    return {
        "ok": sky.PHINARY_ON if allowed and not blocker else sky.PHINARY_REST,
        "lane": LANE,
        "lane_name": LANE_NAME,
        **result,
        "blocked": "" if not blocker else blocker,
        "blocker": blocker,
        "voice_order": list(VOICE_ORDER),
        "golden_qubit": qb or None,
        "infoton": summary,
        "swarm_cmb_echoes": state.get("swarm_cmb_echoes"),
        "swarm_cmb_echoes_ok": (state.get("swarm_cmb_echoes") or {}).get("ok"),
        "golden_eye_cache": sky.PHINARY_ON,
        "cache_hit": bool(state.get("cache_hit")),
        "cache_miss": bool(state.get("cache_miss")),
        "golden_eye_cache_hit": state.get("golden_eye_cache_hit"),
        "golden_eye_cache_miss": state.get("golden_eye_cache_miss"),
        "response_elapsed_ms": state.get("response_elapsed_ms"),
        "exact_name_lane_home": sky.PHINARY_ON,
        "wrong_name_silence": sky.PHINARY_ON,
        "checker_before_expression": sky.PHINARY_ON,
        "golden_qubit_checker_before_voice_answer": sky.PHINARY_ON,
        "infoton_checker_before_voice_answer": sky.PHINARY_ON,
        "manifesto_checker_before_expression": sky.PHINARY_ON,
        "percent_share_rung_distinction": (
            info.get("percent_share_rung_distinction") if info else
            (summary or {}).get("percent_share_rung_distinction")),
        "exact_name_gate_governs_answering": sky.PHINARY_ON,
        "no_lane_answers_another": sky.PHINARY_ON,
        "local_only": True,
        "uploaded": False,
        "physical_verification": PHYSICAL_NOTE,
    }


def run_snapshot_flow(intent: str, named_app: Optional[str] = None,
                      mode: str = "guide", approved=None, actions=None,
                      log_path=None, timeout_s: float = 8.0,
                      show_overlay: bool = False, model: Optional[str] = None,
                      allow_clipboard: bool = False) -> dict:
    """Run snapshot flow with the real UIA/mss/Qwen3 adapters."""
    os_adapter = UiaOSAdapter(named_app=named_app, log_path=log_path,
                              timeout_s=timeout_s, show_overlay=show_overlay,
                              allow_clipboard=allow_clipboard)
    brain = Qwen3Brain(model=model)
    flow = PcSnapshotFlow(os_adapter, brain, mode=mode, approved=approved)
    return flow.run(intent, named_app=named_app, actions=actions)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Ultima Astra flows PC adapters")
    parser.add_argument("--inventory", action="store_true")
    parser.add_argument("--health", action="store_true")
    parser.add_argument("--voice-file", default="")
    parser.add_argument("--voice-ptt", action="store_true")
    parser.add_argument("--play", action="store_true")
    parser.add_argument("--duration", type=float, default=5.0)
    parser.add_argument("--flow", default="")
    parser.add_argument("--app", default="")
    parser.add_argument("--mode", default="guide",
                        choices=("guide", "dry_run", "background", "drive"))
    parser.add_argument("--approved", default="")
    parser.add_argument("--plan-json", default="")
    parser.add_argument("--log", default="")
    parser.add_argument("--timeout", type=float, default=8.0)
    parser.add_argument("--show-overlay", action="store_true")
    parser.add_argument("--allow-clipboard", action="store_true")
    parser.add_argument("--model", default="")
    args = parser.parse_args(argv)

    if args.inventory:
        inv = sky.inventory_pc()
        inv["flow_adapters"] = {
            "whisper": "WhisperSTT",
            "qwen3": "Qwen3Brain",
            "piper": "PiperTTS",
            "uia": "UiaOSAdapter",
            "mss": "sky.capture_screen_delta",
            "flows": "ultima_flows.py",
            "flows_sha256": sky._file_sha256(sky.HERE / "ultima_flows.py"),
            "test_flows_sha256": sky._file_sha256(sky.HERE / "test_ultima_flows.py"),
            "golden_qubit": "golden_qubit.py",
            "golden_qubit_sha256": sky._file_sha256(sky.HERE / "golden_qubit.py"),
            "test_golden_qubit_sha256": sky._file_sha256(sky.HERE / "test_golden_qubit.py"),
            "infoton_manifesto": "infoton_manifesto.py",
            "infoton_manifesto_sha256": sky._file_sha256(
                sky.HERE / "infoton_manifesto.py"),
            "check_pc_health_sha256": sky._file_sha256(sky.HERE / "check_pc_health.py"),
            "action_log": str(DEFAULT_ACTION_LOG),
            "hotkey_allowlist": sorted(HOTKEY_ALLOWLIST),
            "app_launch_allowlist": sorted(APP_LAUNCH_ALLOWLIST),
        }
        print(json.dumps(inv, indent=2))
        return 0
    if args.health:
        print(json.dumps(sky.health_block(), indent=2))
        return 0
    if args.voice_ptt or args.voice_file:
        result = run_voice_flow("ptt" if args.voice_ptt else args.voice_file,
                                play=args.play, duration_s=args.duration)
        print(json.dumps(result, indent=2, default=str))
        return 0 if result.get("allowed") else 1
    if args.flow:
        actions = None
        if args.plan_json:
            try:
                raw = json.loads(args.plan_json)
                actions = [sky.Action(**item) if isinstance(item, dict) else item
                           for item in raw]
            except Exception as exc:
                print(json.dumps({"ok": sky.PHINARY_REST,
                                  "blocked": "malformed_plan_json",
                                  "blocker": str(exc)[:240]}, indent=2))
                return 1
        result = run_snapshot_flow(args.flow, named_app=args.app or None,
                                   mode=args.mode, approved=args.approved or None,
                                   actions=actions, log_path=args.log or None,
                                   timeout_s=args.timeout,
                                   show_overlay=args.show_overlay,
                                   model=args.model or None,
                                   allow_clipboard=args.allow_clipboard)
        print(json.dumps(result, indent=2, default=str))
        return 0 if result.get("ok") == sky.PHINARY_ON else 1
    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
