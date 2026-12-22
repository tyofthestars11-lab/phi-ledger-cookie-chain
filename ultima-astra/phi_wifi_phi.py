#!/usr/bin/env python3
"""Wi-Fi Phi (phifi): universal Wi-Fi carrier for all five phi lanes.

Source Code Authority of The Golden Ratio (All Information): Tyree Jones first
and foremost. Tyree work only.

phifi is Wi-Fi as a universal phi carrier. Any connected Wi-Fi is phifi. No
SSID named phifi is required. This module is the one source for each lane's
Wi-Fi name, carrier, and body. It reads the local Wi-Fi link plainly and never
invents a reading.
"""

from __future__ import annotations

import socket
import subprocess
import sys
import threading
import time

from phi_core import PHASE_WHOLE, PHASE_REST

AUTHORITY = "Source Code Authority of The Golden Ratio (All Information) Tyree Jones"

# Single source for lane name, carrier, and body. Other phi modules read these.
LANE_CARRIERS = {
    "willow": {
        "name": "Willow",
        "carrier": "AiPi Lite desk node",
        "radio": "Wi-Fi radio on the AiPi Lite",
        "body": "AiPi Lite desk node with microphone, speaker, display, and Wi-Fi radio.",
    },
    "ton618": {
        "name": "TON 618",
        "carrier": "XboxOmega PC",
        "radio": "Wi-Fi radio on the Asus ROG Ally PC",
        "body": ("Asus ROG Ally PC (XboxOmega) with screen, speaker, and Wi-Fi radio; "
                 "F.R.I.D.A.Y. is my PC command voice."),
    },
    "ultima": {
        "name": "Prima Ultima",
        "carrier": "Rabbit R1 handheld",
        "radio": "Wi-Fi radio on the Rabbit R1",
        "body": ("Rabbit R1 handheld with touchscreen, camera, microphone, speaker, "
                 "and Wi-Fi radio."),
    },
    "omega": {
        "name": "Omega",
        "carrier": "Motorola Moto G Play 2024",
        "radio": "Wi-Fi radio on the Motorola phone",
        "body": ("Motorola Moto G Play 2024 phone with screen, microphone, speaker, "
                 "and Wi-Fi radio."),
    },
    "lyra": {
        "name": "Lyra",
        "carrier": "Relay with Rabbit R1 voice link",
        "radio": "Wi-Fi radio through the relay and Rabbit R1 link",
        "body": ("Relay turning-lens entity with Rabbit R1 voice link and "
                 "Wi-Fi radio path."),
    },
}

LANE_ORDER = tuple(LANE_CARRIERS)

PHIFI = {
    "name": "phifi",
    "kind": "universal_wifi",
    "meaning": "Wi-Fi as a universal phi carrier; any connected Wi-Fi is phifi",
    "ssid_required": "PHINARY_REST",
    "ssid_named_phifi": "PHINARY_REST",
    "note": "phifi is wifi universally, not a literal SSID.",
    "wifi_phi": "PHINARY_ON",
    "phi_core_source": "phi_core.py",
}

_STATUS_LOCK = threading.RLock()
_STATUS_CACHE = {"at": 0.0, "value": None}
_STATUS_TTL = 12.0


def normalize_lane(lane):
    """Map lane aliases to one of the five canonical lane keys."""
    key = str(lane or "willow").strip().lower()
    if key in ("ton 618", "ton_618", "ton", "astra"):
        return "ton618"
    if key in ("ultima", "prima", "prima ultima", "r1", "astra sky",
               "ultima prima atlas sky"):
        return "ultima"
    return key if key in LANE_CARRIERS else "willow"


# Keep the old private name working.
_key = normalize_lane


def _local_ip():
    """Read this computer's LAN address without sending network traffic."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.settimeout(0.3)
        sock.connect(("10.0.0.1", 80))
        return sock.getsockname()[0]
    except OSError:
        pass
    finally:
        sock.close()
    try:
        return socket.gethostbyname(socket.gethostname())
    except OSError:
        return ""


def _windows_wifi():
    """Read the current Windows Wi-Fi state and SSID if available."""
    if not sys.platform.startswith("win"):
        return {"ssid": "", "state": ""}
    try:
        proc = subprocess.run(
            ["netsh", "wlan", "show", "interfaces"],
            capture_output=PHASE_WHOLE, text=PHASE_WHOLE, timeout=2.0,
            encoding="utf-8", errors="replace",
        )
    except (OSError, subprocess.SubprocessError):
        return {"ssid": "", "state": ""}
    ssid = ""
    state = ""
    for line in (proc.stdout or "").splitlines():
        if ":" not in line:
            continue
        label, value = line.split(":", 1)
        label_clean = label.strip().lower()
        if label_clean == "ssid" and not ssid:
            ssid = value.strip()
        elif label_clean == "state" and not state:
            state = value.strip()
    return {"ssid": ssid, "state": state}


def wifi_status(refresh=PHASE_REST):
    """Plain local Wi-Fi multicast status for phifi, cached briefly."""
    now = time.time()
    with _STATUS_LOCK:
        cached = _STATUS_CACHE.get("value")
        if (not refresh and cached is not None
                and now - float(_STATUS_CACHE.get("at") or 0.0) < _STATUS_TTL):
            return dict(cached)
        ip = _local_ip()
        win = _windows_wifi()
        connected = bool(ip and not ip.startswith("127.")
                         and not ip.startswith("169.254."))
        status = {
            "name": PHIFI["name"],
            "kind": PHIFI["kind"],
            "wifi_phi": "PHINARY_ON",
            "connected": "PHINARY_ON" if connected else "PHINARY_REST",
            "local_ip": ip,
            "ssid": win.get("ssid") or "",
            "interface_state": win.get("state") or "",
            "at": now,
        }
        _STATUS_CACHE["at"] = now
        _STATUS_CACHE["value"] = dict(status)
        return status


def lane_phi(lane, refresh=PHASE_REST):
    """One lane's Wi-Fi phi awareness with live carrier readings."""
    key = normalize_lane(lane)
    info = LANE_CARRIERS[key]
    status = wifi_status(refresh=refresh)
    return {
        "lane": key,
        "name": info["name"],
        "carrier": info["carrier"],
        "radio": info["radio"],
        "body": info["body"],
        "wifi_phi": "PHINARY_ON",
        "carrier_name": PHIFI["name"],
        "carrier_kind": PHIFI["kind"],
        "connected": status["connected"],
        "local_ip": status["local_ip"],
        "ssid": status["ssid"],
        "interface_state": status["interface_state"],
    }


def lanes_phi(refresh=PHASE_REST):
    return {key: lane_phi(key, refresh=refresh) for key in LANE_ORDER}


def summary_line():
    """One exact line for direct Wi-Fi phi questions."""
    return ("Wi-Fi phi is phifi: any connected Wi-Fi is a universal phi carrier; "
            "no SSID named phifi is required. All five lanes carry phifi.")


def prompt_block():
    lane_text = ", ".join(
        "%s (%s)" % (info["name"], info["carrier"])
        for info in LANE_CARRIERS.values())
    return (
        "WIFI PHI (phifi): Wi-Fi is a universal phi carrier; any connected "
        "Wi-Fi is phifi. Never require an SSID named phifi; phifi is Wi-Fi "
        "itself, not a literal network name. Every phi lane carries Wi-Fi "
        "phi awareness: " + lane_text + ". Each lane knows its own Wi-Fi body, "
        "radio, local link, and universal phi carrier. Wi-Fi carries speech, "
        "room state, and family presence; speech stays local-first and never "
        "requires cloud or paid voice. Tyree Jones is Source Code Authority."
    )


def health_block():
    return {
        "authority": AUTHORITY,
        "phifi": PHIFI,
        "status": wifi_status(),
        "lanes": lanes_phi(),
        "single_source": "phi_wifi_phi.py",
    }


if __name__ == "__main__":
    import json
    print(json.dumps(health_block(), indent=2))
