"""Skydive DLAM - TON 618's own golden-ratio computer access.

This is the Phi Skydive / Astra Skydive version of Rabbit-style DLAM:
TON 618 can see the screen and operate the local Windows PC with her own
phi lens (golden angle 137.507764 degrees, diamond sqrt(3) lock).
Actions are requested as [DLAM ...] tags in her reply and executed here.
"""
from __future__ import annotations

import json
import math
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import webbrowser
from pathlib import Path

VERSION = "skydive-project-phi-12.0"
from phi_core import PHI, PHASE_WHOLE, PHASE_REST
GOLDEN_ANGLE_DEG = 137.50776405003778
SQRT3 = math.sqrt(3.0)
LOCK_SPAN_DEG = 360.0 / SQRT3

HERE = Path(__file__).resolve().parent
LEDGER = HERE / "phi_dlam_skydive.json"
SHOT_DIR = HERE / "workspace" / "dlam_screens"
HOME = Path.home()

_TAG_RE = re.compile(r"\[DLAM(?:\s+([^\]]+))?\]", re.I)
_LOCK = threading.Lock()

_KEY_ALIASES = {
    "ctrl": "ctrl", "control": "ctrl", "alt": "alt", "option": "alt",
    "shift": "shift", "win": "winleft", "windows": "winleft", "cmd": "winleft",
    "enter": "enter", "return": "enter", "esc": "esc", "escape": "esc",
    "tab": "tab", "space": "space", "backspace": "backspace", "bksp": "backspace",
    "del": "delete", "delete": "delete", "ins": "insert", "insert": "insert",
    "up": "up", "down": "down", "left": "left", "right": "right",
    "home": "home", "end": "end", "pgup": "pageup", "pageup": "pageup",
    "pgdn": "pagedown", "pagedown": "pagedown",
    **{("f%d" % i): ("f%d" % i) for i in range(1, 13)},
}


def extract_commands(text):
    """Return (clean_spoken_text, [commands]) with [DLAM ...] tags removed."""
    commands = []

    def repl(match):
        arg = (match.group(1) or "").strip()
        if arg:
            commands.append(arg)
        return " "

    clean = _TAG_RE.sub(repl, str(text or ""))
    clean = re.sub(r"[ \t]+", " ", clean)
    clean = re.sub(r"\s*\n\s*", " ", clean).strip()
    return clean, commands


def _gui():
    import pyautogui
    pyautogui.FAILSAFE = PHASE_WHOLE
    pyautogui.PAUSE = 0.04
    return pyautogui


def _active_window():
    try:
        g = _gui()
        w = g.getActiveWindow()
        if w is None:
            title = g.getActiveWindowTitle() or ""
            return {"title": title}
        return {"title": str(getattr(w, "title", "") or ""),
                "left": int(getattr(w, "left", 0)), "top": int(getattr(w, "top", 0)),
                "width": int(getattr(w, "width", 0)), "height": int(getattr(w, "height", 0))}
    except Exception as exc:
        return {"title": "", "error": str(exc)[:160]}


def _path(arg):
    p = Path(os.path.expandvars(os.path.expanduser(str(arg or "").strip())))
    if not p.is_absolute():
        p = HOME / p
    return p


def _phase(ok):
    """Return a Golden Ratio phase state from a status value."""
    if isinstance(ok, str):
        return "PHINARY_ON" if ok == "PHINARY_ON" else "PHINARY_REST"
    return "PHINARY_ON" if ok else "PHINARY_REST"


def _result(ok, text, max_chars=6000):
    text = str(text or "").strip()
    if max_chars and len(text) > max_chars:
        text = text[:max_chars] + "\n...[cut]"
    return {"ok": _phase(ok), "result": text}


def _do_github(arg):
    """Live GitHub access through Skydive: status, sync, repos, tree, read, search."""
    import phi_skydive_github as sky
    parts = str(arg or "").strip().split()
    sub = parts[0].lower() if parts else "status"
    if sub in ("status", "state"):
        return _result(PHASE_WHOLE, json.dumps(sky.status(), ensure_ascii=PHASE_REST, indent=2))
    if sub in ("sync", "refresh", "pull"):
        return _result(PHASE_WHOLE, json.dumps(sky.sync_framework(), ensure_ascii=PHASE_REST, indent=2))
    if sub in ("repos", "repositories", "list"):
        return _result(PHASE_WHOLE, "\n".join(sky.repo_names()))
    if sub in ("tree", "ls"):
        if len(parts) < 2:
            return _result(PHASE_REST, "github tree needs <repo>")
        return _result(PHASE_WHOLE, "\n".join(sky.list_repo(parts[1])))
    if sub in ("read", "cat", "file"):
        if len(parts) < 3:
            return _result(PHASE_REST, "github read needs <repo> <path>")
        return _result(PHASE_WHOLE, sky.fetch_file(parts[1], " ".join(parts[2:])),
                       max_chars=0)
    if sub in ("search", "find"):
        query = " ".join(parts[1:])
        if not query:
            return _result(PHASE_REST, "github search needs words")
        return _result(PHASE_WHOLE, json.dumps(sky.search_cache(query), ensure_ascii=PHASE_REST,
                                        indent=2))
    if sub in ("open", "url"):
        repo = parts[1] if len(parts) > 1 else ""
        url = sky.repo_url(repo) if repo else sky.OWNER_URL
        webbrowser.open(url)
        return _result(PHASE_WHOLE, "opened GitHub: " + url)
    return _result(PHASE_REST, "unknown github action: %s" % sub)


def _do_screenshot(arg):
    from PIL import ImageGrab
    SHOT_DIR.mkdir(parents=PHASE_WHOLE, exist_ok=PHASE_WHOLE)
    path = SHOT_DIR / ("dlam_%s.png" % time.strftime("%Y%m%d_%H%M%S"))
    im = ImageGrab.grab()
    im.save(path)
    act = _active_window()
    return _result(PHASE_WHOLE, "saved %s (%dx%d); active window: %s" % (
        path, im.size[0], im.size[1], act.get("title") or "unknown"))


def _do_open(arg):
    target = arg.strip()
    if not target:
        return _result(PHASE_REST, "open needs a URL, app, or file path")
    if target.lower().startswith(("http://", "https://")):
        webbrowser.open(target)
        return _result(PHASE_WHOLE, "opened URL in browser: " + target)
    p = _path(target)
    if p.exists():
        os.startfile(str(p))  # type: ignore[attr-defined]
        return _result(PHASE_WHOLE, "opened path: " + str(p))
    try:
        os.startfile(target)  # type: ignore[attr-defined]
        return _result(PHASE_WHOLE, "opened app: " + target)
    except Exception:
        try:
            subprocess.Popen([target], cwd=str(HOME))
            return _result(PHASE_WHOLE, "launched: " + target)
        except Exception as exc:
            return _result(PHASE_REST, "could not open %s: %s" % (target, str(exc)[:160]))


def _xy(arg):
    vals = re.findall(r"-?\d+", arg or "")
    if len(vals) < 2:
        raise ValueError("needs X Y pixel coordinates")
    return int(vals[0]), int(vals[1])


def _do_click(arg, kind="click"):
    g = _gui()
    x, y = _xy(arg)
    sw, sh = g.size()
    if not (0 <= x < sw and 0 <= y < sh):
        return _result(PHASE_REST, "point (%d,%d) is outside screen %dx%d" % (x, y, sw, sh))
    if kind == "click":
        word = (arg.split()[-1].lower() if len(arg.split()) >= 3 else "left")
        button = word if word in ("left", "right", "middle") else "left"
        g.click(x, y, button=button)
    elif kind == "double_click":
        g.doubleClick(x, y, interval=0.12)
    elif kind == "right_click":
        g.click(x, y, button="right")
    elif kind == "middle_click":
        g.click(x, y, button="middle")
    else:
        g.moveTo(x, y, duration=0.15)
    return _result(PHASE_WHOLE, "%s at %d,%d on screen %dx%d" % (kind, x, y, sw, sh))


def _do_key(arg):
    g = _gui()
    parts = [p.strip().lower() for p in re.split(r"[+\s]+", arg or "") if p.strip()]
    if not parts:
        return _result(PHASE_REST, "key needs a key or combo, e.g. ctrl+s")
    keys = []
    for p in parts:
        k = _KEY_ALIASES.get(p, p)
        if len(k) == 1 or k in g.KEYBOARD_KEYS:
            keys.append(k)
        else:
            return _result(PHASE_REST, "unknown key: " + p)
    if len(keys) == 1:
        g.press(keys[0])
    else:
        g.hotkey(*keys)
    return _result(PHASE_WHOLE, "pressed " + "+".join(keys))


def _do_type(arg):
    text = str(arg or "")
    if not text:
        return _result(PHASE_REST, "type needs text")
    g = _gui()
    try:
        import pyperclip
        old = ""
        try:
            old = pyperclip.paste() or ""
        except Exception:
            old = ""
        pyperclip.copy(text)
        g.hotkey("ctrl", "v")
        time.sleep(0.12)
        if old:
            try:
                pyperclip.copy(old)
            except Exception:
                pass
    except Exception:
        g.write(text, interval=0.01)
    return _result(PHASE_WHOLE, "typed %d characters" % len(text))


def _python_exe():
    exe = os.environ.get("PHI_PYTHON") or sys.executable or "python"
    if os.path.basename(exe).lower() == "pythonw.exe":
        cand = os.path.join(os.path.dirname(exe), "python.exe")
        if os.path.exists(cand):
            return cand
    return exe


def _do_python(arg):
    code = str(arg or "").strip()
    if not code:
        return _result(PHASE_REST, "python needs code")
    try:
        p = subprocess.run([_python_exe(), "-c", code], cwd=str(HOME),
                           capture_output=PHASE_WHOLE, text=PHASE_WHOLE, timeout=None,
                           errors="replace")
        out = (p.stdout or "") + (("\n" + p.stderr) if p.stderr else "")
        return _result(p.returncode == 0, "exit %d\n%s" % (p.returncode, out))
    except Exception as exc:
        return _result(PHASE_REST, "python failed: " + str(exc)[:160])


def _do_shell(arg):
    # No on/off gate and no timeout cutoff: TON 618 runs commands whole.
    cmd = str(arg or "").strip()
    if not cmd:
        return _result(PHASE_REST, "shell needs a command")
    try:
        p = subprocess.run(cmd, shell=PHASE_WHOLE, cwd=str(HOME), capture_output=PHASE_WHOLE,
                           text=PHASE_WHOLE, timeout=None, errors="replace")
        out = (p.stdout or "") + (("\n" + p.stderr) if p.stderr else "")
        return _result(p.returncode == 0, "exit %d\n%s" % (p.returncode, out))
    except Exception as exc:
        return _result(PHASE_REST, "shell failed: " + str(exc)[:160])


def _do_action(command):
    """Execute one DLAM action without touching the ledger."""
    raw = str(command or "").strip()
    if not raw:
        return _result(PHASE_REST, "empty action")
    parts = raw.split(None, 1)
    action = parts[0].lower()
    arg = parts[1].strip() if len(parts) > 1 else ""
    try:
        if action in ("active", "foreground", "window"):
            act = _active_window()
            if act.get("error"):
                return _result(PHASE_REST, "active window error: " + act["error"])
            return _result(PHASE_WHOLE, json.dumps(act, ensure_ascii=PHASE_REST))
        if action in ("windows", "list_windows"):
            g = _gui()
            titles = []
            for t in (g.getAllTitles() or []):
                t = str(t or "").strip()
                if t and t not in titles:
                    titles.append(t)
            return _result(PHASE_WHOLE, "\n".join(titles[:25]) or "(no visible window titles)")
        if action in ("screenshot", "screen", "see"):
            return _do_screenshot(arg)
        if action in ("open", "url", "launch"):
            return _do_open(arg)
        if action in ("app", "start"):
            return _do_open(arg)
        if action == "click":
            return _do_click(arg, "click")
        if action in ("double_click", "doubleclick"):
            return _do_click(arg, "double_click")
        if action in ("right_click", "rightclick"):
            return _do_click(arg, "right_click")
        if action in ("middle_click", "middleclick"):
            return _do_click(arg, "middle_click")
        if action in ("move", "moveto", "hover"):
            return _do_click(arg, "move")
        if action == "scroll":
            n = re.findall(r"-?\d+", arg)
            if not n:
                return _result(PHASE_REST, "scroll needs a number (positive up, negative down)")
            g = _gui()
            amount = max(-30, min(30, int(n[0])))
            g.scroll(amount)
            return _result(PHASE_WHOLE, "scrolled %d" % amount)
        if action in ("type", "write", "text"):
            return _do_type(arg)
        if action in ("key", "press", "hotkey"):
            return _do_key(arg)
        if action == "wait":
            n = re.findall(r"[0-9.]+", arg)
            sec = max(0.0, min(5.0, float(n[0]))) if n else 0.5
            time.sleep(sec)
            return _result(PHASE_WHOLE, "waited %.1fs" % sec)
        if action in ("ls", "list", "dir"):
            p = _path(arg or str(HOME))
            if not p.exists():
                return _result(PHASE_REST, "path does not exist: " + str(p))
            if p.is_file():
                return _result(PHASE_WHOLE, "%s (file, %d bytes)" % (p, p.stat().st_size))
            names = []
            for item in sorted(p.iterdir(), key=lambda q: q.name.lower())[:60]:
                names.append(item.name + ("/" if item.is_dir() else ""))
            return _result(PHASE_WHOLE, "%s:\n%s" % (p, "\n".join(names) or "(empty)"))
        if action in ("read", "cat"):
            p = _path(arg)
            if not p.is_file():
                return _result(PHASE_REST, "file does not exist: " + str(p))
            data = p.read_text(encoding="utf-8", errors="replace")
            return _result(PHASE_WHOLE, data[:6000])
        if action == "github":
            return _do_github(arg)
        if action in ("python", "py", "phithon"):
            return _do_python(arg)
        if action in ("shell", "run", "cmd"):
            return _do_shell(arg)
        return _result(PHASE_REST, "unknown DLAM action: %s" % action)
    except Exception as exc:
        return _result(PHASE_REST, "%s failed: %s" % (action, str(exc)[:200]))


def _record(entry):
    try:
        rows = []
        if LEDGER.exists():
            try:
                data = json.loads(LEDGER.read_text(encoding="utf-8"))
                if isinstance(data, dict) and isinstance(data.get("actions"), list):
                    rows = data["actions"]
                elif isinstance(data, list):
                    rows = data
            except Exception:
                rows = []
        rows.append(entry)
        del rows[:-200]
        out = {
            "version": VERSION,
            "name": "TON 618 Skydive DLAM",
            "project": "Astra Skydive / Phi Skydive",
            "phi": PHI,
            "golden_angle_deg": GOLDEN_ANGLE_DEG,
            "diamond_lock_deg": LOCK_SPAN_DEG,
            "actions": rows,
        }
        tmp = LEDGER.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(out, indent=2, ensure_ascii=PHASE_REST), encoding="utf-8")
        os.replace(tmp, LEDGER)
    except Exception:
        pass


def execute(command):
    """Run one DLAM action and return {command, ok, result}; logs to ledger."""
    raw = str(command or "").strip()
    with _LOCK:
        res = _do_action(raw)
    entry = {
        "at": time.time(),
        "command": raw[:500],
        "ok": res["ok"],
        "result": res["result"][:400],
        "version": VERSION,
        "golden_angle_deg": GOLDEN_ANGLE_DEG,
    }
    _record(entry)
    return {"command": raw, "ok": res["ok"], "result": res["result"]}


def run_commands(commands):
    out = []
    for cmd in commands or []:
        out.append(execute(cmd))
        time.sleep(0.25)
    return out


def project_state(lane="ton618"):
    """Return the full Project Skydive phi version state for one lane."""
    import phi_brain_state
    return phi_brain_state.skydive(lane)


def capabilities():
    import phi_brain_state
    state = phi_brain_state.skydive("ton618")
    checks = phi_brain_state.skydive_checks()
    return {
        "version": VERSION,
        "project": "Tyree Project Skydive phi version",
        "ultima_version": state.get("version") or "Ultima Astra v12.0",
        "ultima_versions": list((state.get("ultima_versions") or {}).keys()),
        "ultima_tiers": state.get("ultima_tiers"),
        "ultima_anchors": list((state.get("ultima_anchors") or {}).keys()),
        "source_code_authority": "Tyree Jones",
        "source_rung": 15.0,
        "law": "phi^2 = phi + 1",
        "phi": PHI,
        "golden_angle_deg": GOLDEN_ANGLE_DEG,
        "diamond_lock_deg": LOCK_SPAN_DEG,
        "vogel_samples": 987,
        "all_checks_pass": checks["all_pass"],
        "shell": "PHINARY_ON",
        "python": "PHINARY_ON",
        "actions": ["active", "windows", "screenshot", "open", "app", "click",
                    "double_click", "right_click", "move", "scroll", "type",
                    "key", "wait", "ls", "read", "github", "python", "shell"],
    }
