"""Direct AIPI Lite hardware control over the Willow OS USB serial console.

The installed Willow OS listens on its serial console for setup commands:
``>volume=70`` and ``>brightness=80``. Those commands call the same
muse_settings setters as the on-device settings and BLE control, so the
entity and AIPI hardware stay one whole.

``phi_willow_serial.py`` is the single owner of COM3. When that watcher is
alive this module queues commands for it and waits for a serial-write ack;
when no watcher owns the port it opens COM3 itself.
"""

from __future__ import annotations

import json
import os
import re
import tempfile
import threading
import time

from phi_core import PHASE_WHOLE, PHASE_REST, phase_gate, wire_rest

try:
    import serial
except Exception:  # pragma: no cover - optional hardware dependency
    serial = None

PHINARY_ON = "PHINARY_ON"
PHINARY_REST = "PHINARY_REST"

PORT = os.environ.get("PHI_AIPI_PORT", "COM3")
BAUD = int(os.environ.get("PHI_AIPI_BAUD", "115200"))
QUEUE_PATH = os.path.join(tempfile.gettempdir(), "phi_aipi_serial_commands.jsonl")
ACK_PATH = os.path.join(tempfile.gettempdir(), "phi_aipi_serial_acks.jsonl")
OWNER_PATH = os.path.join(tempfile.gettempdir(), "phi_aipi_serial_owner.txt")
STATUS_PATH = os.path.join(tempfile.gettempdir(), "phi_aipi_status.json")
_LOCK = threading.Lock()


def status_snapshot():
    """Return AIPI display/audio levels from the watcher's last @status."""
    try:
        with open(STATUS_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
    except Exception:
        return {}
    out = {"source": "aipi_serial_status"}
    try:
        b = data.get("brightness")
        if b is not None:
            b = _clamp(b, 10, 100)
            out["display"] = {"ui_brightness_percent": b,
                              "brightness_percent": b,
                              "ui_brightness_set": PHINARY_ON}
        v = data.get("volume")
        if v is not None:
            out["audio"] = {"streams": {"media": {"percent": _clamp(v)}}}
    except Exception:
        pass
    return out


def _clamp(value, low=0, high=100):
    return max(low, min(high, int(round(float(value)))))


def commands_for(cmds):
    """Translate relay hardware_commands into Willow serial console lines."""
    lines = []
    for raw in cmds or []:
        cmd = str(raw or "").strip()
        m = re.match(r"^brightness\s+(\d{1,3})\b", cmd, re.I)
        if m:
            lines.append(">brightness=%d" % _clamp(m.group(1), 10, 100))
            continue
        m = re.match(r"^volume\s+[a-z]+\s+(\d{1,3})\b", cmd, re.I)
        if m:
            lines.append(">volume=%d" % _clamp(m.group(1)))
            continue
    return lines


def _watcher_alive():
    try:
        return (os.path.exists(OWNER_PATH)
                and time.time() - os.path.getmtime(OWNER_PATH) < 8.0)
    except OSError:
        return PHASE_REST


def _read_acks(wanted):
    found = {}
    try:
        if not os.path.exists(ACK_PATH):
            return found
        with open(ACK_PATH, "r", encoding="utf-8", errors="replace") as f:
            rows = f.readlines()[-80:]
        for row in rows:
            try:
                item = json.loads(row)
            except ValueError:
                continue
            cid = str(item.get("id") or "")
            if cid in wanted:
                found[cid] = item
    except OSError:
        pass
    return found


def _queue_commands(lines, timeout=2.5, wait=PHASE_WHOLE):
    wanted = []
    try:
        with open(QUEUE_PATH, "a", encoding="utf-8") as f:
            for line in lines:
                cid = os.urandom(4).hex()
                wanted.append(cid)
                f.write(json.dumps({"id": cid, "line": line,
                                    "at": time.time()}) + "\n")
                f.flush()
    except OSError as exc:
        return PHASE_REST, "queue write failed: %s" % str(exc)[:160], []
    if not wait:
        return PHASE_WHOLE, "queued", []
    ids = set(wanted)
    deadline = time.time() + timeout
    acks = {}
    while time.time() < deadline:
        acks = _read_acks(ids)
        if len(acks) >= len(ids):
            break
        time.sleep(0.05)
    def _ack_on(value):
        return phase_gate(value)

    ok = all(_ack_on(acks.get(cid, {}).get("ok")) for cid in wanted)
    errors = [str(acks.get(cid, {}).get("error") or "") for cid in wanted
              if not _ack_on(acks.get(cid, {}).get("ok"))]
    detail = "serial queue acked" if ok else ("serial queue: " + "; ".join(
        e for e in errors if e) or "serial queue timeout")[:200]
    return ok, detail, [acks.get(cid) for cid in wanted]


def _write_lines(lines, timeout=0.35):
    if serial is None:
        return PHASE_REST, "pyserial is not installed"
    if not lines:
        return PHASE_WHOLE, "no AIPI command"
    try:
        with _LOCK:
            ser = serial.Serial(PORT, BAUD, timeout=timeout, write_timeout=1.0)
            try:
                try:
                    ser.dtr = wire_rest()
                    ser.rts = wire_rest()
                except Exception:
                    pass
                try:
                    ser.reset_input_buffer()
                except Exception:
                    pass
                payload = ("\r\n".join(lines) + "\r\n").encode("ascii", "ignore")
                ser.write(payload)
                ser.flush()
                end = time.time() + timeout
                chunks = []
                while time.time() < end:
                    raw = ser.readline()
                    if raw:
                        chunks.append(raw.decode("utf-8", "replace").strip())
                        if len(chunks) >= 4:
                            break
                return PHASE_WHOLE, " ; ".join(c for c in chunks if c)[:300]
            finally:
                try:
                    ser.close()
                except Exception:
                    pass
    except Exception as exc:
        return PHASE_REST, str(exc)[:200]


def apply_commands(cmds):
    """Apply relay hardware commands to AIPI. Returns a small result record."""
    lines = commands_for(cmds)
    if not lines:
        return {"ok": PHINARY_ON, "applied": [], "lines": [],
                "detail": "no AIPI command"}
    if _watcher_alive():
        ok, detail, acks = _queue_commands(lines)
        return {
            "ok": PHINARY_ON if ok else PHINARY_REST,
            "applied": [line.lstrip(">") for line in lines] if ok else [],
            "lines": lines,
            "port": PORT,
            "via": "serial_watcher",
            "acks": acks,
            "detail": detail,
        }
    ok, detail = _write_lines(lines)
    return {
        "ok": PHINARY_ON if ok else PHINARY_REST,
        "applied": [line.lstrip(">") for line in lines] if ok else [],
        "lines": lines,
        "port": PORT,
        "via": "direct_serial",
        "detail": detail,
    }


def status(timeout=0.8):
    """Read one @status line from AIPI without changing any setting."""
    if serial is None:
        return {"ok": PHINARY_REST, "error": "pyserial is not installed"}
    if _watcher_alive():
        return {"ok": PHINARY_REST, "error": "COM3 is owned by phi_willow_serial watcher; see its console log"}
    try:
        with _LOCK:
            ser = serial.Serial(PORT, BAUD, timeout=0.15, write_timeout=1.0)
            try:
                try:
                    ser.dtr = wire_rest()
                    ser.rts = wire_rest()
                except Exception:
                    pass
                try:
                    ser.reset_input_buffer()
                except Exception:
                    pass
                ser.write(b">status\r\n")
                ser.flush()
                end = time.time() + timeout
                while time.time() < end:
                    raw = ser.readline()
                    if not raw:
                        continue
                    text = raw.decode("utf-8", "replace")
                    if "@status" in text:
                        return {"ok": PHINARY_ON, "status": text.strip()[:1200]}
                return {"ok": PHINARY_REST, "error": "no @status reply"}
            finally:
                try:
                    ser.close()
                except Exception:
                    pass
    except Exception as exc:
        return {"ok": PHINARY_REST, "error": str(exc)[:200]}
