#!/usr/bin/env python3
"""End-to-end Ultima Astra flows: voice and snapshot/action.
Adapters are seams for Buffy PC wiring: whisper STT, Qwen3 Ollama, Piper TTS,
pywinauto UIA snapshot/execute. Checker runs before execution, never after.
"""
from __future__ import annotations
import re
from dataclasses import asdict
from ultima_astra_skydive import Action, DiamondGate, phase, rung, GOLDEN_ANGLE, DIAMOND_LOCK_RUNG

NAME = "ultima astra"
RISKS = {"read","write","send","delete","pay","return","install","publish"}
KINDS = {"guide","click","type","scroll","open_app","hotkey","focus"}

def normalize(text: str) -> str:
    return re.sub(r"[^a-z0-9 ]+", " ", text.lower()).strip()

def name_gate(transcript: str) -> tuple[bool, str]:
    """Exact name call only. Returns allowed and intent after name."""
    t = normalize(transcript)
    if t == NAME:
        return True, ""
    if t.startswith(NAME + " "):
        return True, t[len(NAME)+1:].strip()
    return False, ""

def exact_app_window(snapshot: dict, named_app: str) -> dict | None:
    """Tightened matching: exact normalized app/window title only, no substring."""
    want = normalize(named_app)
    for w in snapshot.get("windows", []):
        if normalize(w.get("app","")) == want or normalize(w.get("title","")) == want:
            return w
    return None

def checker(actions: list[Action], snapshot: dict, named_app: str | None = None) -> list[dict]:
    """Quantum Echoes checker before execution: schema, risk, exact app window."""
    out = []
    window = exact_app_window(snapshot, named_app) if named_app else None
    elements = {(normalize(e.get("name","")), e.get("window_id")) for e in snapshot.get("elements", [])}
    for a in actions:
        errors = []
        if a.kind not in KINDS: errors.append(f"kind {a.kind}")
        if a.risk not in RISKS: errors.append(f"risk {a.risk}")
        if named_app and window is None: errors.append(f"exact app window missing: {named_app}")
        if a.kind in {"click","type","focus"} and a.target:
            wid = window.get("id") if window else None
            if elements and (normalize(a.target), wid) not in elements and named_app:
                errors.append(f"target not in exact app window: {a.target}")
        if a.kind == "type" and not a.text: errors.append("type text empty")
        out.append({"action": asdict(a), "ok": not errors, "errors": errors})
    return out

class VoiceFlow:
    """push-to-talk -> transcription -> name gate -> Qwen3 answer -> Piper speech"""
    def __init__(self, stt, brain_answer, tts):
        self.stt, self.brain_answer, self.tts = stt, brain_answer, tts
    def run(self, audio_ref: str) -> dict:
        transcript = self.stt.transcribe(audio_ref)
        allowed, intent = name_gate(transcript)
        if not allowed:
            return {"transcript": transcript, "allowed": False, "spoken": None,
                    "reason": "wrong-name silence"}
        answer = self.brain_answer(intent or "hello")
        spoken = self.tts.speak(answer)
        return {"transcript": transcript, "allowed": True, "intent": intent,
                "answer": answer, "spoken": spoken}

class SnapshotFlow:
    """snapshot -> brain plan -> checker -> Diamond Gate -> execution -> verify"""
    def __init__(self, os_adapter, brain, mode="guide", approved=None):
        self.os, self.brain, self.mode = os_adapter, brain, mode
        self.gate = DiamondGate(approved)
        self.index = 0
    def run(self, intent: str, named_app: str | None = None, actions=None) -> dict:
        self.index += 1
        snapshot = self.os.snapshot()
        planned = actions if actions is not None else self.brain.plan(intent, snapshot)
        checked = checker(planned, snapshot, named_app)
        results = []
        for item, action in zip(checked, planned):
            if not item["ok"]:
                results.append({**item, "allowed": False, "result": {"blocked": "checker"}})
                continue
            ok, why = self.gate.allow(action, self.mode)
            result = self.os.execute(action) if ok and self.mode in {"drive","background"} else {"guide": True}
            results.append({**item, "allowed": ok, "gate": why, "result": result})
        verify = self.os.snapshot()
        return {"intent": intent, "named_app": named_app, "mode": self.mode,
                "phase_degrees": round(phase(self.index),6),
                "golden_angle_rung": round(rung(GOLDEN_ANGLE),6),
                "diamond_lock_rung": round(DIAMOND_LOCK_RUNG,6),
                "results": results, "verified_snapshot_windows": len(verify.get("windows",[]))}
