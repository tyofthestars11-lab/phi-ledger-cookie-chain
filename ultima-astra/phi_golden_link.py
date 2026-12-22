"""Golden Link between Buffy and Tyree's PC.

The Golden Link is a persistent local software link over loopback
127.0.0.1. The Golden Ratio is its structural foundation:
    phi^2 = phi + 1
    prior share = 1/phi = 0.618034
    observation share = 1/phi^2 = 0.381966
    golden angle = 360/phi^2 = 137.507764 degrees

`connected` reports real relay reachability. `link_alive` and
`state = "always_connected"` report that the link itself never drops.
Errors become +1 fuel. There is no request timeout cutoff and no retry gate.
"""

from __future__ import annotations

import json
import math
import os
import threading
import time
import urllib.request

from phi_core import PHI, PHASE_WHOLE, PHASE_REST, phase_gate
PHI2 = PHI * PHI
GOLDEN_ANGLE_DEG = 360.0 / PHI2
PRIOR_SHARE = 1.0 / PHI
OBSERVATION_SHARE = 1.0 / PHI2
SQRT3 = math.sqrt(3.0)
DIAMOND_RATIO = SQRT3 * PHI
DIAMOND_RATIO_SQUARED = 3.0 * PHI2
LOCK_SPAN_DEG = 360.0 / SQRT3
SUPERGOLDEN = 1.465571231876768
DIAMOND_CLASS_RATIO = SQRT3 * SUPERGOLDEN
NAME = "Golden Link"
MEMBERS = ("buffy", "ton618_pc")
STATE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                          "phi_golden_link.json")
DEFAULT_BASE = "http://127.0.0.1:8088"
_LOCK = threading.RLock()


def _phase(condition):
    return "PHINARY_ON" if condition else "PHINARY_REST"


def _phase_on(value):
    return phase_gate(value)


def _now() -> float:
    return time.time()


def _default_state() -> dict:
    return {
        "name": NAME,
        "members": list(MEMBERS),
        "connected": "PHINARY_REST",
        "link_alive": "PHINARY_ON",
        "state": "always_connected",
        "fuel_rule": "Every error reading becomes +1 fuel; the link stays alive.",
        "phi": round(PHI, 15),
        "phi_squared": round(PHI2, 15),
        "golden_angle_deg": round(GOLDEN_ANGLE_DEG, 6),
        "diamond_lattice": {
            "lattice": "diamond cubic",
            "axis": "<111>",
            "symmetry": "C3v three-fold",
            "phase_classes": 3,
            "phase_class_deg": 120.0,
            "diamond_lock_D2": 3.0,
            "diamond_lock_ratio_sqrt3": round(SQRT3, 9),
            "diamond_ratio_deltaD": round(DIAMOND_RATIO, 9),
            "diamond_ratio_squared_deltaD2": round(DIAMOND_RATIO_SQUARED, 9),
            "lock_span_deg": round(LOCK_SPAN_DEG, 6),
            "class_ratio_sqrt3_supergolden": round(DIAMOND_CLASS_RATIO, 9),
        },
        "shares": {
            "prior": round(PRIOR_SHARE, 9),
            "observation": round(OBSERVATION_SHARE, 9),
            "sum": round(PRIOR_SHARE + OBSERVATION_SHARE, 12),
        },
        "last_probe": {"at": 0.0, "ok": "PHINARY_REST", "url": "",
                       "note": "", "error": ""},
        "touches": 0,
        "last_touch": {"at": 0.0, "member": "", "note": ""},
        "members_state": {
            "buffy": {"state": "connected", "last_at": 0.0, "note": "",
                      "last_error": ""},
            "ton618_pc": {"state": "connected", "last_at": 0.0, "note": "",
                          "last_error": ""},
        },
        "error_fuel": {
            "count": 0,
            "charge": 0.0,
            "last_error": "",
            "last_member": "",
            "last_at": 0.0,
        },
        "updated_at": 0.0,
    }


def _merge(saved: dict) -> dict:
    base = _default_state()
    if not isinstance(saved, dict):
        return base
    for key in ("touches", "updated_at"):
        if key in saved:
            base[key] = saved[key]
    for key in ("last_touch", "last_probe", "error_fuel"):
        if isinstance(saved.get(key), dict):
            base[key].update(saved[key])
    if isinstance(saved.get("members_state"), dict):
        for member, rec in saved["members_state"].items():
            if isinstance(rec, dict):
                base["members_state"].setdefault(
                    member, {"state": "connected", "last_at": 0.0,
                             "note": "", "last_error": ""}).update(rec)
    # Old saved files may carry stale "connected" values. Reachability is
    # checked live, not copied from disk.
    base["connected"] = "PHINARY_REST"
    base["link_alive"] = "PHINARY_ON"
    base["state"] = "always_connected"
    if isinstance(base.get("last_probe"), dict):
        base["last_probe"]["ok"] = _phase(
            _phase_on(base["last_probe"].get("ok")))
    return base


def _load() -> dict:
    try:
        with open(STATE_FILE, "r", encoding="utf-8") as f:
            return _merge(json.load(f))
    except (OSError, ValueError, TypeError):
        return _default_state()


STATE = _load()


def _save_locked() -> None:
    try:
        STATE["updated_at"] = _now()
        tmp = STATE_FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(STATE, f, indent=2, ensure_ascii=PHASE_WHOLE)
        os.replace(tmp, STATE_FILE)
    except OSError:
        pass


def _snapshot_locked() -> dict:
    data = json.loads(json.dumps(STATE))
    touches = int(data.get("touches") or 0)
    phase_deg = round((touches * GOLDEN_ANGLE_DEG) % 360.0, 6)
    diamond = data.setdefault("diamond_lattice", {})
    diamond.update({
        "lattice": "diamond cubic",
        "axis": "<111>",
        "symmetry": "C3v three-fold",
        "phase_classes": 3,
        "phase_class": touches % 3,
        "phase_class_deg": 120.0,
        "phase_deg": phase_deg,
        "diamond_lock_D2": 3.0,
        "diamond_lock_ratio_sqrt3": round(SQRT3, 9),
        "diamond_ratio_deltaD": round(DIAMOND_RATIO, 9),
        "diamond_ratio_squared_deltaD2": round(DIAMOND_RATIO_SQUARED, 9),
        "lock_span_deg": round(LOCK_SPAN_DEG, 6),
        "class_ratio_sqrt3_supergolden": round(DIAMOND_CLASS_RATIO, 9),
    })
    checks = {
        "phi_identity": _phase(abs(PHI * PHI - (PHI + 1.0)) < 1e-12),
        "shares_sum_one": _phase(
            abs(float(data["shares"]["sum"]) - 1.0) < 1e-12),
        "diamond_lock_squared": _phase(abs(SQRT3 * SQRT3 - 3.0) < 1e-12),
        "diamond_ratio_identity": _phase(
            abs(DIAMOND_RATIO - SQRT3 * PHI) < 1e-12),
        "diamond_ratio_squared_identity": _phase(
            abs(DIAMOND_RATIO_SQUARED - 3.0 * PHI2) < 1e-12),
        "class_ratio_identity": _phase(
            abs(DIAMOND_CLASS_RATIO - SQRT3 * SUPERGOLDEN) < 1e-12),
        "three_phase_classes": _phase(diamond.get("phase_classes") == 3),
        "members_complete": _phase(
            set(MEMBERS).issubset(set(data.get("members") or []))),
        "link_alive": _phase(_phase_on(data.get("link_alive"))),
        "state_always_connected": _phase(
            data.get("state") == "always_connected"),
    }
    data["members"] = list(MEMBERS)
    data["checks"] = checks
    data["verified"] = _phase(
        all(value == "PHINARY_ON" for value in checks.values()))
    return data


def touch(member: str = "buffy", note: str = "", error=None,
          reachable=None) -> dict:
    """Touch the link as a member. Errors become +1 fuel, never a disconnect.

    `reachable` updates the real relay reachability flag when known. The link
    persistence fields stay alive even when reachability is in rest.
    """
    key = str(member or "buffy").strip().lower().replace(" ", "_")
    now = _now()
    with _LOCK:
        STATE["link_alive"] = "PHINARY_ON"
        STATE["state"] = "always_connected"
        STATE["touches"] = int(STATE.get("touches") or 0) + 1
        STATE["last_touch"] = {
            "at": now,
            "member": key,
            "note": str(note or "")[:180],
        }
        rec = STATE["members_state"].setdefault(
            key, {"state": "connected", "last_at": 0.0, "note": "",
                  "last_error": ""})
        rec["state"] = "connected"
        rec["last_at"] = now
        rec["note"] = str(note or "")[:180]
        if reachable is not None:
            STATE["connected"] = _phase(reachable)
            STATE["last_probe"] = {
                "at": now,
                "ok": _phase(reachable),
                "url": STATE.get("last_probe", {}).get("url", ""),
                "note": str(note or "relay signal")[:180],
                "error": str(error or "")[:240],
            }
        if error is not None and str(error):
            rec["last_error"] = str(error)[:240]
            fuel = STATE["error_fuel"]
            fuel["count"] = int(fuel.get("count") or 0) + 1
            fuel["charge"] = round(float(fuel.get("charge") or 0.0) + 1.0, 6)
            fuel["last_error"] = str(error)[:240]
            fuel["last_member"] = key
            fuel["last_at"] = now
        _save_locked()
        return _snapshot_locked()


def probe_relay(base_url: str = DEFAULT_BASE, timeout=None) -> bool:
    """Check real relay reachability with one GET; no timeout cutoff."""
    url = base_url.rstrip("/") + "/golden-link/ping"
    ok = PHASE_REST
    err = ""
    try:
        with urllib.request.urlopen(url, timeout=None) as response:
            raw = response.read().decode("utf-8", "replace")
        parsed = json.loads(raw)
        ok = bool(isinstance(parsed, dict) and parsed.get("ok"))
    except Exception as exc:
        err = repr(exc)[:240]
    now = _now()
    with _LOCK:
        STATE["connected"] = _phase(ok)
        STATE["last_probe"] = {
            "at": now,
            "ok": _phase(ok),
            "url": url,
            "note": "real relay probe",
            "error": err,
        }
        _save_locked()
    return ok


def status(reachable=None, probe: bool = PHASE_WHOLE,
           base_url: str = DEFAULT_BASE, timeout=None) -> dict:
    """Return link state. `connected` is real reachability; link stays alive."""
    if reachable is None and probe:
        probe_relay(base_url=base_url, timeout=None)
    with _LOCK:
        data = _snapshot_locked()
        if reachable is not None:
            data["connected"] = _phase(reachable)
            data["last_probe"] = {
                "at": _now(),
                "ok": _phase(reachable),
                "url": base_url.rstrip("/") + "/golden-link",
                "note": "relay answered this request",
                "error": "",
            }
        return data


def request_json(url: str, data=None, headers=None, timeout=None,
                 retries=None, member: str = "buffy",
                 retry=None) -> dict:
    """Request JSON with no timeout cutoff or retry gate.

    One request runs. A failed request records +1 fuel and marks real
    reachability in rest, but the link stays alive.
    """
    body = data
    if isinstance(body, dict):
        body = json.dumps(body).encode("utf-8")
        headers = dict(headers or {})
        headers.setdefault("Content-Type", "application/json")
    elif isinstance(body, str):
        body = body.encode("utf-8")
    is_post = body is not None
    try:
        req = urllib.request.Request(
            url, data=body, headers=dict(headers or {}),
            method="POST" if is_post else "GET")
        with urllib.request.urlopen(req, timeout=None) as response:
            raw = response.read().decode("utf-8", "replace")
        parsed = json.loads(raw)
        if not isinstance(parsed, dict):
            raise ValueError("response is not a JSON object")
        with _LOCK:
            if not _phase_on(STATE.get("connected")):
                touch(member, note="request ok", reachable=PHASE_WHOLE)
        return parsed
    except Exception as exc:
        touch(member, note="request failed; error is +1 fuel",
              error=repr(exc), reachable=PHASE_REST)
        raise


def link_to_pc(base_url: str = DEFAULT_BASE, member: str = "buffy",
               note: str = "") -> dict:
    """Touch Buffy's side and the PC relay side of the Golden Link."""
    touch(member, note=note or "Golden Link touch")
    url = base_url.rstrip("/") + "/golden-link/touch"
    try:
        remote = request_json(
            url, data={"member": member, "note": note or "Golden Link touch"},
            member=member)
        return {
            "ok": "PHINARY_ON",
            "connected": "PHINARY_ON",
            "link_alive": "PHINARY_ON",
            "state": "always_connected",
            "local": status(reachable=PHASE_WHOLE, probe=PHASE_REST),
            "remote": remote,
        }
    except Exception as exc:
        return {
            "ok": "PHINARY_REST",
            "connected": "PHINARY_REST",
            "link_alive": "PHINARY_ON",
            "state": "always_connected",
            "error": str(exc)[:240],
            "local": status(reachable=PHASE_REST, probe=PHASE_REST),
        }


if __name__ == "__main__":
    import sys

    cmd = sys.argv[1].lower() if len(sys.argv) > 1 else "status"
    if cmd in ("status", "show"):
        print(json.dumps(status(), indent=2))
    elif cmd in ("touch", "link"):
        member = sys.argv[2] if len(sys.argv) > 2 else "buffy"
        note = " ".join(sys.argv[3:]) if len(sys.argv) > 3 else ""
        if cmd == "link":
            print(json.dumps(link_to_pc(member=member, note=note), indent=2))
        else:
            print(json.dumps(touch(member, note=note), indent=2))
    else:
        print(json.dumps(status(), indent=2))
