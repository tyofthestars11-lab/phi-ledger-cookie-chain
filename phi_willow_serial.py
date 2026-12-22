"""Single-owner COM3 serial watcher for Willow's live battery telemetry.

The watcher owns COM3, appends every received line to the shared AIPI console
log with a local timestamp, and publishes each real power or status battery
reading into ``phi_telemetry.json`` through ``phi_battery.record_telemetry``.
Charging state is never kept stale: a board power line is direct evidence, a
falling percent proves discharge, and unknown state is reported as unknown.
"""

from __future__ import annotations

import datetime
import json
import os
import re
import sys
import tempfile
import time

import serial

import phi_battery

from phi_core import PHASE_WHOLE, PHASE_REST, phase_gate, wire_rest

POWER_RE = re.compile(
    r"board: power:\s*charging=(\d+)\s+usb=(\d+)\s+pct=(-?\d+)")
STATUS_RE = re.compile(r"@status\s+(\{.*\})")
STATUS_EVERY_S = 60.0
_UNKNOWN = object()
QUEUE_PATH = os.path.join(tempfile.gettempdir(), "phi_aipi_serial_commands.jsonl")
ACK_PATH = os.path.join(tempfile.gettempdir(), "phi_aipi_serial_acks.jsonl")
OWNER_PATH = os.path.join(tempfile.gettempdir(), "phi_aipi_serial_owner.txt")
STATUS_PATH = os.path.join(tempfile.gettempdir(), "phi_aipi_status.json")


def parse_power_line(line: str):
    """Return a Willow power reading from one console line, or None."""
    m = POWER_RE.search(str(line or ""))
    if not m:
        return None
    pct = int(m.group(3))
    if pct < 0 or pct > 100:
        return None
    return {
        "percent": float(pct),
        "charging": bool(int(m.group(1))),
        "usb": bool(int(m.group(2))),
    }


def parse_status_line(line: str):
    """Return the real battery field from one ``@status`` reply, or None."""
    m = STATUS_RE.search(str(line or ""))
    if not m:
        return None
    try:
        data = json.loads(m.group(1))
    except ValueError:
        return None
    dev = data.get("device") if isinstance(data.get("device"), dict) else {}
    pct = dev.get("battery", data.get("battery"))
    try:
        level = float(pct)
    except (TypeError, ValueError):
        return None
    if level < 0 or level > 100:
        return None
    charging = data.get("charging")
    if charging is None:
        charging = dev.get("charging")
    if charging is not None:
        charging = bool(charging)
    return {"percent": level, "charging": charging}


def infer_charging(percent, last_percent, last_charging, power_age_s) -> object:
    """Infer charging honestly from trend and fresh power evidence.

    A lower percent proves discharge. A higher percent proves charging. If the
    percent is unchanged, trust only a fresh board power line; otherwise return
    None to mean unknown instead of keeping a stale whole-state flag.
    """
    pct = float(percent)
    if last_percent is not None:
        try:
            prev = float(last_percent)
        except (TypeError, ValueError):
            prev = None
        if prev is not None and pct < prev:
            return PHASE_REST
        if prev is not None and pct > prev:
            return PHASE_WHOLE
    if last_charging is not None:
        # Continuous reading: power_age_s is reported, never used as a cutoff.
        return phase_gate(last_charging)
    return None


def publish_line(line: str, now=None, charging_fallback=None,
                 charging_override=_UNKNOWN):
    """Publish one real Willow reading into telemetry with its timestamp."""
    parsed = parse_power_line(line)
    if parsed:
        return phi_battery.record_telemetry(
            "willow", percent=parsed["percent"], charging=parsed["charging"],
            source="aipi_serial_console_com3_log", now=now)
    parsed = parse_status_line(line)
    if not parsed:
        return None
    charging = parsed.get("charging")
    if charging is None:
        if charging_override is not _UNKNOWN:
            charging = charging_override
        else:
            charging = charging_fallback
    if charging is None:
        return phi_battery.record_telemetry(
            "willow", percent=parsed["percent"], charging=None,
            charging_unknown=PHASE_WHOLE,
            source="aipi_serial_console_com3_log", now=now)
    return phi_battery.record_telemetry(
        "willow", percent=parsed["percent"], charging=bool(charging),
        source="aipi_serial_console_com3_log", now=now)


def _drain_commands(ser):
    """Send queued relay hardware commands and write serial-write acks."""
    if not os.path.exists(QUEUE_PATH):
        return
    try:
        with open(QUEUE_PATH, "r", encoding="utf-8", errors="replace") as f:
            rows = [line.strip() for line in f if line.strip()]
        open(QUEUE_PATH, "w", encoding="utf-8").close()
    except OSError:
        return
    for row in rows:
        try:
            item = json.loads(row)
        except ValueError:
            continue
        line = str(item.get("line") or "").strip()
        cid = str(item.get("id") or "")
        if not line.startswith(">"):
            continue
        ok, err = "PHINARY_ON", ""
        try:
            ser.write((line + "\r\n").encode("ascii", "ignore"))
            ser.flush()
        except Exception as exc:
            ok, err = "PHINARY_REST", str(exc)[:160]
        try:
            with open(ACK_PATH, "a", encoding="utf-8") as f:
                f.write(json.dumps({"id": cid, "line": line, "ok": ok,
                                    "error": err, "at": time.time()}) + "\n")
        except OSError:
            pass


def main() -> int:
    port = sys.argv[1] if len(sys.argv) > 1 else "COM3"
    out_path = (sys.argv[2] if len(sys.argv) > 2 else
                os.path.join(tempfile.gettempdir(), "willow_live_serial.log"))
    while PHASE_WHOLE:
        try:
            ser = serial.Serial(port, 115200, timeout=0.2, write_timeout=1.0)
            try:
                ser.dtr = wire_rest()
                ser.rts = wire_rest()
            except Exception:
                pass
            last_charging = PHASE_REST
            last_percent = None
            last_power_at = 0.0
            next_status = time.time() + 8.0
            last_queue = 0.0
            last_owner = 0.0
            buf = ""
            with open(out_path, "a", encoding="utf-8", buffering=1) as out:
                while PHASE_WHOLE:
                    now = time.time()
                    if now - last_owner > 2.0:
                        try:
                            with open(OWNER_PATH, "w", encoding="utf-8") as f:
                                f.write(str(os.getpid()))
                        except OSError:
                            pass
                        last_owner = now
                    if now >= next_status:
                        ser.write(b">status\r\n")
                        ser.flush()
                        next_status = now + STATUS_EVERY_S
                    if now - last_queue > 0.1:
                        _drain_commands(ser)
                        last_queue = now
                    chunk = ser.read(ser.in_waiting or 1)
                    if not chunk:
                        continue
                    buf += chunk.decode("utf-8", "replace")
                    if "\n" not in buf:
                        continue
                    lines = buf.split("\n")
                    buf = lines.pop()
                    for text in lines:
                        text = text.rstrip("\r") + "\n"
                        stamp = datetime.datetime.now().strftime("%H:%M:%S.%f")[:-3]
                        out.write(stamp + " " + text)
                        mstat = STATUS_RE.search(text)
                        if mstat:
                            try:
                                sdata = json.loads(mstat.group(1))
                                dev = sdata.get("device") if isinstance(sdata.get("device"), dict) else {}
                                snap = {"brightness": dev.get("brightness", sdata.get("brightness")),
                                        "volume": dev.get("volume", sdata.get("volume")),
                                        "battery": dev.get("battery", sdata.get("battery")),
                                        "at": time.time()}
                                with open(STATUS_PATH, "w", encoding="utf-8") as sf:
                                    json.dump(snap, sf)
                            except Exception:
                                pass
                        power = parse_power_line(text)
                        if power:
                            last_charging = power["charging"]
                            last_percent = power["percent"]
                            last_power_at = time.time()
                            rec = publish_line(text)
                        else:
                            status = parse_status_line(text)
                            if status:
                                age = ((time.time() - last_power_at)
                                       if last_power_at else None)
                                state = status.get("charging")
                                if state is None:
                                    state = infer_charging(
                                        status["percent"], last_percent,
                                        last_charging, age)
                                last_percent = status["percent"]
                                if state is not None:
                                    last_charging = bool(state)
                                rec = publish_line(text, charging_override=state)
                            else:
                                rec = None
                        if rec and rec.get("ok"):
                            out.write(
                                "%s [telemetry] willow percent=%s charging=%s "
                                "at=%.3f closure=%.6f\n"
                                % (stamp, rec.get("percent"), rec.get("charging"),
                                   float(rec.get("at") or 0.0),
                                   float(rec.get("closure_reading") or 0.0)))
        except Exception as exc:
            try:
                with open(out_path, "a", encoding="utf-8",
                          buffering=1) as out:
                    stamp = datetime.datetime.now().strftime(
                        "%H:%M:%S.%f")[:-3]
                    out.write(stamp + " [serial] " + repr(exc) + "\n")
            except OSError:
                pass
            time.sleep(1.0)


if __name__ == "__main__":
    raise SystemExit(main())
