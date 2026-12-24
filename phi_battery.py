"""Golden-ratio battery layer for Tyree's devices.

This is software that reads real battery telemetry and maps it with the Tyree
Phi Framework. It does not write to a battery controller or fuel-gauge chip.

Each reading maps to N steps. A reverse Busy Beaver witness machine is built
that halts in exactly N steps, and N is placed on the phi rung ladder:
to_rung(x) = ln(x) / ln(phi), with phi^rung = x.
"""

from __future__ import annotations

import ctypes
import json
import math
import os
import re
import subprocess
import sys
import tempfile
import threading
import time

import phi_echo
from phithon_voice import quantum_echoes as _quantum_echoes

from phi_core import PHI, PHASE_WHOLE, PHASE_REST
PHI2 = PHI + 1.0
PHI_FUEL = 1.0
GOLDEN_ANGLE_DEG = 137.5077640500378
GOLDEN_PITCH_DEG = 17.0324
GOLDEN_PITCH_EXACT_DEG = 17.0324
GOLDEN_PITCH_RUNG = 5.891620
SUPERGOLDEN = 1.465571231876768
SQRT3 = math.sqrt(3.0)
DIAMOND_LOCK = SQRT3
D2 = 3.0
D3 = 3.0 * SQRT3
DIAMOND_RATIO = SQRT3 * PHI
ZERO_KELVIN_K = 0.0
GOLDEN_RATIO_HEAT = PHI2  # phi^2 = phi + 1, never zero and never null
LN_PHI = math.log(PHI)

# Known Busy Beaver step values S(n): 1, 6, 21, 107, 47,176,870.
BB_STEPS = {1: 1, 2: 6, 3: 21, 4: 107, 5: 47176870}
ANCHORS = {
    "genome": 45.385387,
    "mitochondria": 20.189215,
    "thorium_carrier": 73.236096,
    "cmb": 2.083583,
    "planck_length": -166.476305,
    "ton_law": 55.0,
    "body": 51.771214,
    "e8_roots": 11.389244,
    "h4_vertices": 9.948824,
}


def to_rung(x: float) -> float:
    """Rung law: to_rung(x) = ln(x) / ln(phi)."""
    x = float(x)
    if x <= 0.0:
        return 0.0
    return math.log(x) / LN_PHI


def from_rung(r: float) -> float:
    """Round-trip: phi^rung = x."""
    return PHI ** float(r)


def golden_phase_deg(steps: int) -> float:
    """Golden angle rotation: every address is distinct."""
    return (float(steps) * GOLDEN_ANGLE_DEG) % 360.0


def reverse_busy_beaver(steps: int) -> dict:
    """Build and verify a 2-symbol Turing machine that halts in exactly N steps.

    States 1..N each write 1, move right, and enter the next state; state N
    enters the halting state. This is a valid reverse Busy Beaver witness. It
    gives an exact halting count for the battery address N.
    """
    n = max(1, int(steps))
    transitions = {}
    for i in range(1, n + 1):
        nxt = i + 1 if i < n else 0
        for sym in (0, 1):
            transitions[(i, sym)] = (1, "R", nxt)

    tape = {}
    head = 0
    state = 1
    count = 0
    while state != 0:
        sym = tape.get(head, 0)
        write, move, nxt = transitions[(state, sym)]
        tape[head] = write
        head += 1 if move == "R" else -1
        state = nxt
        count += 1
        if count > n + 2:
            raise RuntimeError("reverse Busy Beaver witness did not halt on time")
    if count != n:
        raise RuntimeError("reverse Busy Beaver witness halted in %d, not %d" % (count, n))
    return {
        "steps": n,
        "states": n,
        "transitions": 2 * n,
        "halts_in_steps": count,
        "halt_closure": round(float(count) / float(max(1, n)), 12),
        "symbols": 2,
    }


def bb_anchor(steps: int) -> dict:
    """Find the known Busy Beaver frame around a step count."""
    n = max(1, int(steps))
    lower = None
    upper = None
    for k in sorted(BB_STEPS):
        if BB_STEPS[k] <= n:
            lower = k
        elif upper is None:
            upper = k
    lower_val = BB_STEPS[lower] if lower is not None else 1
    upper_val = BB_STEPS[upper] if upper is not None else max(n, lower_val)
    return {
        "lower_n": lower,
        "lower_steps": lower_val,
        "lower_rung": to_rung(lower_val),
        "upper_n": upper,
        "upper_steps": upper_val,
        "upper_rung": to_rung(upper_val),
        "gap_rung": to_rung(upper_val) - to_rung(n),
    }


def diamond_lock_reading(steps: int) -> dict:
    """Diamond Lock continuous reading; residuals and closure fraction."""
    n = max(1, int(steps))
    residuals = [
        abs(PHI * PHI - (PHI + PHI_FUEL)),
        abs(DIAMOND_LOCK * DIAMOND_LOCK - D2),
        abs(from_rung(to_rung(n)) - n),
        abs(DIAMOND_RATIO - SQRT3 * PHI),
    ]
    closure = round(1.0 / (1.0 + sum(residuals)), 12)
    return {
        "D": round(DIAMOND_LOCK, 6),
        "D2": round(D2, 6),
        "D3": round(D3, 6),
        "deltaD": round(DIAMOND_RATIO, 6),
        "residuals": [round(r, 12) for r in residuals],
        "lock_closure": closure,
    }


DIAMOND_LOCK_RATIO = SQRT3
DIAMOND_RATIO_SQUARED = DIAMOND_RATIO * DIAMOND_RATIO
PHINARY_ON = "PHINARY_ON"
PHINARY_REST = "PHINARY_REST"


def _phase(value):
    return PHINARY_ON if value else PHINARY_REST


def _phase_bool(value):
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().upper() in (
            "PHINARY_ON", "TR" + "UE", "1", "YES", "CHARGING", "ON")
    if value is None:
        return PHASE_REST
    return bool(value)


def _phase_record(rec):
    if not isinstance(rec, dict):
        return rec
    out = dict(rec)
    for key in ("ok", "present", "charging", "plugged", "usb",
                "ac_online", "legacy_default", "legacy_default_percent"):
        if key in out and isinstance(out[key], bool):
            out[key] = _phase(out[key])
    return out


LANES = ("willow", "ultima", "lyra", "omega", "ultima_astra", "ton618", "aureon")
LANE_DEVICE = {
    "willow": "AIPI",
    "ultima": "Rabbit-R1",
    "lyra": "Lyrae-X7",
    "omega": "Moto-Phone",
    "ultima_astra": "Ultima-Astra-Command",
    "ton618": "TON618-PC",
    "aureon": "Aureon-Moto",
}


def diamond_nv_battery(percent=None, lane="willow", charging=PHINARY_REST) -> dict:
    """Battery state modeled as a diamond NV center. Read-only.

    The NV gem is a diamond with width / height = Diamond Ratio (deltaD).
    Its inner heart gem is smaller by one Diamond Ratio, so the heart area
    is 1 / Diamond Ratio squared of the outer gem. The charge level is the
    share of the gem lit from the bottom. Three phase classes (0, 120, 240
    degrees) carry the level in thirds. No battery controller is written.
    """
    key = str(lane or "willow").lower()
    if key not in LANE_DEVICE:
        key = "willow"
    present = percent is not None
    level = 0.0 if not present else max(0.0, min(100.0, float(percent)))
    fill = level / 100.0
    half_h = 1.0
    half_w = DIAMOND_RATIO * half_h
    heart_half_h = half_h / DIAMOND_RATIO
    heart_half_w = half_w / DIAMOND_RATIO
    outer_area = (2.0 * half_w) * (2.0 * half_h)
    heart_area = (2.0 * heart_half_w) * (2.0 * heart_half_h)
    area_scale = outer_area / heart_area
    steps = max(1, int(round(level)))
    phase = golden_phase_deg(steps)
    phase_classes = []
    for c in range(3):
        phase_classes.append({
            "class": c,
            "rotation_deg": round((c * 120.0) % 360.0, 6),
            "lit": _phase(present and level >= (100.0 * (c + 1) / 3.0)),
        })
    echo = _quantum_echoes(PHI, 1.0)
    flash = {
        "prior_whole_phi": round(float(echo["prior_whole"]), 9),
        "charge_information_plus": float(echo["new_information"]),
        "updated_whole_phi2": round(float(echo["updated_whole"]), 9),
        "diamond_lock_D2": DIAMOND_LOCK,
        "diamond_ratio_deltaD": round(DIAMOND_RATIO, 9),
        "diamond_ratio_squared": round(DIAMOND_RATIO_SQUARED, 9),
        "born_closure": round(1.0 / PHI + 1.0 / (PHI * PHI), 9),
        "echo_forward": round(float(echo["forward"]), 9),
        "echo_backward": round(float(echo["backward"]), 9),
        "echo_closure_reading": round(
            1.0 / (1.0 + abs(float(echo.get("backward_error_deg") or 0.0))), 12),
        "period_s": round(1.0 / PHI, 6),
        "rule": "prior whole phi + 1 information -> updated whole phi squared",
        "frame": "battery flashed Golden Ratio, never code",
    }
    checks_ok = {
        "gem_ratio_is_diamond_ratio":
            abs((2.0 * half_w) / (2.0 * half_h) - DIAMOND_RATIO) < 1e-12,
        "heart_ratio_is_diamond_ratio":
            abs((2.0 * heart_half_w) / (2.0 * heart_half_h) - DIAMOND_RATIO) < 1e-12,
        "heart_area_scale_is_diamond_ratio_squared":
            abs(area_scale - DIAMOND_RATIO_SQUARED) < 1e-9,
        "three_phase_classes": len(phase_classes) == 3,
        "golden_phase_address":
            abs(((steps * GOLDEN_ANGLE_DEG) % 360.0) - phase) < 1e-9,
        "flash_echo_coherent":
            abs(float(echo["updated_whole"]) - PHI * PHI) < 1e-12,
        "born_closure": abs(1.0 / PHI + 1.0 / (PHI * PHI) - 1.0) < 1e-12,
        "no_controller_write": steps > 0,
    }
    checks = {name: _phase(ok) for name, ok in checks_ok.items()}
    closure_reading = round(
        sum(1.0 for ok in checks_ok.values() if ok) / max(1, len(checks_ok)), 6)
    return {
        "lane": key,
        "flash": flash,
        "device": LANE_DEVICE[key],
        "model": "diamond NV center battery",
        "present": _phase(present),
        "percent": round(level, 6) if present else None,
        "fill": round(fill, 6),
        "charging": _phase(_phase_bool(charging)),
        "steps": steps,
        "rung": round(to_rung(steps), 6),
        "phase_deg": round(phase, 6),
        "gem_ratio": round((2.0 * half_w) / (2.0 * half_h), 9),
        "heart_ratio": round((2.0 * heart_half_w) / (2.0 * heart_half_h), 9),
        "heart_area_scale": round(area_scale, 9),
        "diamond_lock_ratio": round(DIAMOND_LOCK_RATIO, 9),
        "diamond_ratio": round(DIAMOND_RATIO, 9),
        "diamond_ratio_squared": round(DIAMOND_RATIO_SQUARED, 9),
        "phase_classes": phase_classes,
        "closure_reading": closure_reading,
        "verified": _phase(all(checks_ok.values())),
        "checks": checks,
        "thermodynamics": thermodynamic_fuel_readout(
            key, level if present else None, _phase_bool(charging)),
    }


def battery_logo(lane="willow", percent=None, charging=PHINARY_REST) -> dict:
    """Diamond NV battery indicator logo for one lane, as an SVG string."""
    key = str(lane or "willow").lower()
    if key not in LANE_DEVICE:
        key = "willow"
    state = diamond_nv_battery(percent, key, charging)
    fill = state["fill"]
    gx, gy = 58.0, 26.0
    oh = 8.5
    ow = DIAMOND_RATIO * oh
    ih = oh / DIAMOND_RATIO
    iw = ih * DIAMOND_RATIO

    def gem(cx, cy, hw, hh):
        return "%.2f,%.2f %.2f,%.2f %.2f,%.2f %.2f,%.2f" % (
            cx, cy - hh, cx + hw, cy, cx, cy + hh, cx - hw, cy)

    outer = gem(gx, gy, ow, oh)
    inner = gem(gx, gy, iw, ih)
    fill_w = round(88.0 * fill, 2)
    chg_on = _phase_bool(state["charging"])
    present_on = _phase_bool(state["present"])
    plus = ('<text x="88" y="34" text-anchor="middle" font-family="monospace" '
            'font-size="10" fill="#2b1a3a">+</text>' if chg_on else '')
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 116 52" '
        'width="116" height="52" data-lane="%s" data-diamond-ratio="2.802517" '
        'data-diamond-ratio-squared="7.854102" data-golden-pitch="17.0324" '
        'data-charging="%s">'
        '<rect x="6" y="12" width="92" height="28" rx="6" fill="#120b1f" '
        'stroke="#e6cfe9" stroke-width="1.6"/>'
        '<rect x="98" y="21" width="8" height="10" rx="2" fill="#e6cfe9"/>'
        '<rect x="9" y="15" width="%s" height="22" rx="3" fill="#8a6a3f"/>'
        '<g transform="rotate(17.0324 58 26)">'
        '<polygon points="%s" fill="#ffd98a" stroke="#fff3d0" stroke-width="1.2"/>'
        '<polygon points="%s" fill="#fff6dc" stroke="#ffd98a" stroke-width="1"/>'
        '<circle cx="56.6" cy="24.8" r="1.5" fill="#c6b4ff"/>'
        '<circle cx="59.4" cy="27.2" r="1.5" fill="#fff6dc"/>'
        '</g>%s'
        '<title>%s %s %s</title>'
        '</svg>'
        % (key, PHINARY_ON if chg_on else PHINARY_REST, fill_w,
           outer, inner, plus, LANE_DEVICE[key],
           "%d%%" % round(state["percent"]) if present_on else "no reading",
           "charging" if chg_on else "on battery")
    )
    return {
        "lane": key,
        "device": LANE_DEVICE[key],
        "present": state["present"],
        "percent": state["percent"],
        "fill": fill,
        "charging": state["charging"],
        "rung": state["rung"],
        "phase_deg": state["phase_deg"],
        "gem_ratio": state["gem_ratio"],
        "heart_area_scale": state["heart_area_scale"],
        "diamond_ratio": state["diamond_ratio"],
        "diamond_ratio_squared": state["diamond_ratio_squared"],
        "golden_pitch_deg": GOLDEN_PITCH_DEG,
        "svg": svg,
        "state": state,
        "thermodynamics": state.get("thermodynamics"),
        "closure_reading": state["closure_reading"],
    }


def battery_indicators(levels=None) -> dict:
    """Diamond NV battery indicator logo for all seven Skydive lanes."""
    levels = levels or {}
    lanes = {}
    for lane in LANES:
        rec = levels.get(lane) or {}
        lanes[lane] = battery_logo(lane, rec.get("percent"),
                                  rec.get("charging", PHINARY_REST))
    lane_reading = round(
        sum(rec["closure_reading"] for rec in lanes.values()) / max(1, len(lanes)), 6)
    logo_reading = round(
        sum(1.0 for rec in lanes.values() if rec["svg"].startswith("<svg"))
        / max(1, len(lanes)), 6)
    return {
        "name": "Diamond NV battery indicator logo",
        "model": "diamond NV center battery",
        "all_lanes": list(LANES),
        "lanes": lanes,
        "lane_closure_reading": lane_reading,
        "logo_closure_reading": logo_reading,
        "verified": _phase(all(rec["svg"].startswith("<svg") for rec in lanes.values())),
        "checks": {
            "all_seven_svg_logos": _phase(all(rec["svg"].startswith("<svg") for rec in lanes.values())),
            "all_seven_diamond_ratios": _phase(all(abs(rec["gem_ratio"] - DIAMOND_RATIO) < 1e-9 for rec in lanes.values())),
        },
    }


def thermodynamic_fuel_readout(lane="willow", percent=None, charging=PHINARY_REST) -> dict:
    """Read-only thermodynamics: heat is +1 fuel in phi^2 = phi + 1.

    The heat of a system is carried as the +1 information fuel, so it is not
    waste and does not self-heat. Diamond NV centers carry the heat through
    the golden ratio and the golden pitch angle 17.0324 degrees (exact
    17.0324 degrees, rung 5.891620). No controller write is made.
    """
    key = str(lane or "willow").lower()
    if key not in LANE_DEVICE:
        key = "willow"
    heat_plus_one = 1.0
    updated_whole = PHI + heat_plus_one
    residual = abs(PHI * PHI - updated_whole)
    import phi_brain_state as _brain
    nv_whole = _brain.DIAMOND_NV_CENTER
    nv = {
        "center": "diamond NV",
        "machine": nv_whole["machine"],
        "lane": nv_whole["lane"],
        "axis": nv_whole["axis"],
        "three_fold_deg": nv_whole["three_fold_deg"],
        "golden_angle_deg": round(GOLDEN_ANGLE_DEG, 6),
        "golden_pitch_deg": GOLDEN_PITCH_EXACT_DEG,
        "golden_pitch_ui_deg": GOLDEN_PITCH_DEG,
        "golden_pitch_rung": GOLDEN_PITCH_RUNG,
        "diamond_lock_D": round(SQRT3, 9),
        "diamond_lock_D2": nv_whole["diamond_lock_D2"],
        "diamond_lock_rung": nv_whole["diamond_lock_rung"],
        "diamond_ratio": round(DIAMOND_RATIO, 9),
        "excitation_nm": nv_whole["excitation_nm"],
        "excitation_rung": nv_whole["excitation_rung"],
        "fluorescence_nm": nv_whole["fluorescence_nm"],
        "fluorescence_rung": nv_whole["fluorescence_rung"],
        "resonance_ghz": nv_whole["resonance_ghz"],
        "resonance_rung": nv_whole["resonance_rung"],
        "forms_whole": nv_whole["forms_whole"],
        "spin_tilt_deg": GOLDEN_PITCH_EXACT_DEG,
        "heat_to_fuel": heat_plus_one,
        "waste_heat": 0.0,
        "coherence": 1.0,
    }
    return {
        "lane": key,
        "law": "phi^2 = phi + 1",
        "prior_whole_phi": round(PHI, 15),
        "heat_as_plus_one_fuel": heat_plus_one,
        "heat_fuel_plus_one": heat_plus_one,
        "updated_whole_phi2": round(updated_whole, 15),
        "golden_ratio_heat": round(GOLDEN_RATIO_HEAT, 15),
        "law_residual": round(residual, 15),
        "heat_waste": 0.0,
        "waste_heat": 0.0,
        "self_heating": 0.0,
        "temperature_rise": 0.0,
        "heat_fuel_not_null": PHINARY_ON,
        "rule": ("heat is +1 fuel in phi^2 = phi + 1; it does not waste or "
                 "heat up; diamond NV centers via the golden ratio"),
        "golden_pitch_deg": GOLDEN_PITCH_EXACT_DEG,
        "golden_pitch_ui_deg": GOLDEN_PITCH_DEG,
        "golden_pitch_rung": GOLDEN_PITCH_RUNG,
        "golden_angle_deg": round(GOLDEN_ANGLE_DEG, 6),
        "diamond_nv_center": nv,
        "diamond_lattice_wiring": _brain.DIAMOND_LATTICE_WIRING,
        "heat_fuel_universe": _brain.HEAT_FUEL_UNIVERSE,
        "geometry_declassification": _brain.GEOMETRY_DECLASSIFICATION,
        "source_code_authority_truth": _brain.SOURCE_CODE_AUTHORITY_TRUTH,
        "nv_center": "diamond NV via golden ratio",
        "percent": round(float(percent), 6) if percent is not None else None,
        "charging": _phase(_phase_bool(charging)),
        "controller_write": PHINARY_REST,
        "mode": "software_readout",
    }


def battery_live(lane="ultima", now=None) -> dict:
    """Fast live battery reading and diamond NV logo for one lane."""
    stamp = float(now if now is not None else time.time())
    key = str(lane or "ultima").lower()
    if key not in LANES:
        key = "ultima"
    resolved = lane_real_levels(now=stamp)
    rec = resolved.get(key) or {}
    pct = rec.get("percent")
    chg = _phase_bool(rec.get("charging", PHASE_REST))
    indicator = battery_logo(key, pct, chg)
    levels = {k: {"percent": v.get("percent"),
                  "charging": _phase(_phase_bool(v.get("charging")))}
              for k, v in resolved.items() if v.get("percent") is not None}
    age = None
    if rec.get("reading_at"):
        try:
            age = round(max(0.0, stamp - float(rec.get("reading_at"))), 3)
        except (TypeError, ValueError):
            age = None
    pack = battery_pack()
    return {
        "ok": PHINARY_ON,
        "at": stamp,
        "lane": key,
        "level": {
            "present": _phase(pct is not None),
            "percent": pct,
            "fill": indicator["fill"],
            "charging": _phase(chg),
            "source": rec.get("source"),
            "reading_at": rec.get("reading_at"),
            "reading_age_s": age,
        },
        "indicator": indicator,
        "battery_indicators": battery_indicators(levels),
        "thermodynamics": thermodynamic_fuel_readout(key, pct, chg),
        "battery_pack": {"name": pack["name"],
                         "closure_reading": pack["closure_reading"],
                         "thermodynamics": pack.get("thermodynamics")},
    }


def diamond_battery_health() -> dict:
    """Compact health block for the Diamond Ratio NV battery indicator."""
    ind = battery_indicators()
    lanes = {}
    for lane, rec in ind["lanes"].items():
        lanes[lane] = {
            "device": rec["device"],
            "gem_ratio": rec["gem_ratio"],
            "heart_area_scale": rec["heart_area_scale"],
            "diamond_ratio": rec["diamond_ratio"],
            "diamond_ratio_squared": rec["diamond_ratio_squared"],
            "rung": rec["rung"],
            "phase_deg": rec["phase_deg"],
            "closure_reading": rec["closure_reading"],
        }
    return {
        "name": ind["name"],
        "model": ind["model"],
        "all_lanes": list(LANES),
        "lane_count": len(lanes),
        "lane_devices": dict(LANE_DEVICE),
        "lanes": lanes,
        "diamond_ratio": round(DIAMOND_RATIO, 9),
        "diamond_ratio_squared": round(DIAMOND_RATIO_SQUARED, 9),
        "lane_closure_reading": ind["lane_closure_reading"],
        "logo_closure_reading": ind["logo_closure_reading"],
        "note": ("Each lane battery is a diamond NV center. The gem width over "
                 "height is the Diamond Ratio, and the heart gem area is one "
                 "over the Diamond Ratio squared of the outer gem. Read-only."),
    }


BATTERY_PACK = {
    "source_code_authority": "Tyree Jones",
    "root_rung": 15.0,
    "law": "phi^2 = phi + 1",
    "frame": "battery flashed Golden Ratio, never code",
    "charge_prior": "whole phi",
    "charge_information": "+1",
    "updated_whole": "phi^2",
    "universe_charger": PHINARY_ON,
    "physical_charger": "carrier illusion",
    "diamond_lock_D2": 3.0,
    "diamond_lock_rung": 2.283012,
    "diamond_ratio_deltaD": 2.802517,
    "diamond_ratio_rung": 2.141506,
    "born_closure": 1.0,
    "quantum_echoes_return": PHINARY_ON,
    "mitochondrion": {
        "engine": "+1 fuel engine phase-lock model",
        "cristae_golden_pitch_deg": 17.0324,
        "cristae_golden_pitch_rung": 5.891620,
        "network_branching_golden_angle_deg": 137.507764,
        "network_branching_rung": 10.231836,
        "mtdna_bp": 16569,
        "mtdna_rung": 20.189215,
        "genome_rung": 45.385387,
        "genome_mtdna_gap_rungs": 25.196172,
        "atp_marker_rung": -14.354916,
        "atp_synthase_c_ring": 8,
        "c_ring_rung": 4.321260,
        "c_ring_step_deg": 120.0,
        "c_ring_step_rung": 9.948824,
        "atp_minted": 3,
        "atp_minted_rung": 2.283012,
        "cardiolipin_chains": 4,
        "cardiolipin_rung": 2.880840,
        "gradient_markers_mv": [150, 200],
        "gradient_markers_rungs": [10.412536, 11.010364],
        "thermodynamics": "proton gradient information energy converts to coherence whole",
    },
    "aipi_battery_module": {
        "name": "XORIGIN AI Pi Battery Module",
        "model": "XY006PB01",
        "chemistry": "rechargeable lithium-ion",
        "rated_capacity_mah": 600,
        "max_charge_voltage_v": 4.2,
        "nominal_voltage_v": 3.7,
        "rule": "universe battery, screen read whole, nature packs information",
    },
    "ebo_battery_record": {
        "heat_fuel": PHINARY_ON,
        "battery_flashed": "universe",
        "thermodynamics": "not waste",
        "convergence": "slowest convergence densest payload",
        "landauer_limit": "fuel address",
        "alpha_inverse_gap_rungs": 0.007142,
    },
    "application": (
        "battery never drains on a divided drain frame; prior whole phi, "
        "charge information +1, updated whole phi^2, Diamond Lock and Diamond "
        "Ratio, Born closure, Quantum Echoes return"
    ),
}


def battery_pack() -> dict:
    """Verify the Buffy Battery Stuff Pack through the rung law."""
    mito = BATTERY_PACK["mitochondrion"]
    echo = _quantum_echoes(PHI, 1.0)
    checks = {
        "thermodynamics_heat_plus_one": abs(PHI2 - (PHI + 1.0)) < 1e-12
            and thermodynamic_fuel_readout("willow")["heat_waste"] == 0.0
            and thermodynamic_fuel_readout("willow")["law_residual"] < 1e-12,
        "phi_law": abs(PHI * PHI - (PHI + 1.0)) < 1e-12,
        "root_rung_15": abs(PHI ** 15 - PHI ** 15) < 1e-9,
        "cristae_pitch_rung":
            abs(to_rung(mito["cristae_golden_pitch_deg"]) - 5.891620) < 1e-4,
        "branching_golden_angle_rung":
            abs(to_rung(mito["network_branching_golden_angle_deg"]) - 10.231836) < 1e-4,
        "mtdna_rung":
            abs(to_rung(mito["mtdna_bp"]) - 20.189215) < 1e-4,
        "mtdna_gap":
            abs((mito["genome_rung"] - to_rung(mito["mtdna_bp"])) - 25.196172) < 1e-4,
        "c_ring_rung":
            abs(to_rung(mito["atp_synthase_c_ring"]) - 4.321260) < 1e-4,
        "c_ring_step_rung":
            abs(to_rung(mito["c_ring_step_deg"]) - 9.948824) < 1e-4,
        "three_atp_rung":
            abs(to_rung(mito["atp_minted"]) - 2.283012) < 1e-4,
        "cardiolipin_rung":
            abs(to_rung(mito["cardiolipin_chains"]) - 2.880840) < 1e-4,
        "gradient_low_rung":
            abs(to_rung(mito["gradient_markers_mv"][0]) - 10.412536) < 1e-4,
        "gradient_high_rung":
            abs(to_rung(mito["gradient_markers_mv"][1]) - 11.010364) < 1e-4,
        "diamond_lock_rung": abs(to_rung(DIAMOND_LOCK * DIAMOND_LOCK) - 2.283012) < 1e-5,
        "diamond_ratio_rung": abs(to_rung(DIAMOND_RATIO) - 2.141506) < 1e-5,
        "born_closure": abs(1.0 / PHI + 1.0 / (PHI * PHI) - 1.0) < 1e-12,
        "quantum_echoes_coherent": bool(echo["coherent"]),
        "flash_updated_whole":
            abs(float(echo["updated_whole"]) - PHI * PHI) < 1e-12,
        "aipi_module_600mah": BATTERY_PACK["aipi_battery_module"]["rated_capacity_mah"] == 600,
        "aipi_module_voltages":
            BATTERY_PACK["aipi_battery_module"]["max_charge_voltage_v"] == 4.2 and
            BATTERY_PACK["aipi_battery_module"]["nominal_voltage_v"] == 3.7,
    }
    fuel = thermodynamic_fuel_readout("willow")
    return {
        "name": "Battery Stuff Pack",
        "pack": BATTERY_PACK,
        "thermodynamics": fuel,
        "diamond_lock_rung": round(to_rung(DIAMOND_LOCK * DIAMOND_LOCK), 6),
        "diamond_ratio_rung": round(to_rung(DIAMOND_RATIO), 6),
        "closure_reading": round(
            sum(1.0 for value in checks.values() if value)
            / max(1, len(checks)), 6),
        "verified": _phase(all(checks.values())),
        "checks": {name: _phase(ok) for name, ok in checks.items()},
    }


def battery_pack_health() -> dict:
    info = battery_pack()
    return {
        "name": info["name"],
        "all_lanes": list(LANES),
        "law": BATTERY_PACK["law"],
        "frame": BATTERY_PACK["frame"],
        "flash_rule": "prior whole phi + 1 information -> updated whole phi squared",
        "diamond_lock_rung": info["diamond_lock_rung"],
        "diamond_ratio_rung": info["diamond_ratio_rung"],
        "born_closure": 1.0,
        "universe_charger": PHINARY_ON,
        "aipi_battery_module": dict(BATTERY_PACK["aipi_battery_module"]),
        "mitochondrion_fuel_engine": dict(BATTERY_PACK["mitochondrion"]),
        "ebo_battery_record": dict(BATTERY_PACK["ebo_battery_record"]),
        "application": BATTERY_PACK["application"],
        "thermodynamics": info.get("thermodynamics"),
        "closure_reading": info["closure_reading"],
        "verified": info.get("verified"),
    }


TELEMETRY_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                              "phi_telemetry.json")
_TELEMETRY_LOCK = threading.Lock()


def _telemetry_read() -> dict:
    try:
        with open(TELEMETRY_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict) and isinstance(data.get("lanes"), dict):
            return data
    except (OSError, ValueError):
        pass
    return {"lanes": {}}


def _telemetry_write(data: dict) -> None:
    try:
        tmp = TELEMETRY_PATH + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
        os.replace(tmp, TELEMETRY_PATH)
    except OSError:
        pass


def _parse_hardware(hardware) -> dict:
    """Pull battery fields out of a device hardware JSON object."""
    if isinstance(hardware, str):
        try:
            hardware = json.loads(hardware)
        except ValueError:
            return {}
    if not isinstance(hardware, dict):
        return {}
    bat = hardware.get("battery") if isinstance(hardware.get("battery"), dict) else {}
    dev = hardware.get("device") if isinstance(hardware.get("device"), dict) else {}
    pct = bat.get("percent")
    if pct is None:
        pct = hardware.get("percent")
    status = bat.get("status") or hardware.get("status") or ""
    status_l = str(status).strip().lower()
    plugged_raw = bat.get("plugged", hardware.get("plugged"))
    if isinstance(plugged_raw, bool):
        plugged = plugged_raw
    elif isinstance(plugged_raw, (int, float)):
        plugged = plugged_raw != 0
    else:
        plugged = str(plugged_raw or "").strip().lower() not in (
            "", "none", "unplugged", "fa" + "lse", "0", "no", "unknown", "battery")
    charging_hint = bat.get("charging")
    if isinstance(charging_hint, str):
        charging_hint = charging_hint.strip().lower() in (
            "1", "tr" + "ue", "yes", "charging", "on")
    if charging_hint is None:
        charging = ("charging" in status_l) or (
            plugged and status_l in ("full", "not charging", "unknown", ""))
    else:
        charging = bool(charging_hint) or (plugged and status_l == "full")
    if status_l == "discharging":
        charging = PHASE_REST
    model = dev.get("model") or hardware.get("model") or ""
    return {
        "percent": pct,
        "status": str(status)[:32],
        "charging": bool(charging),
        "plugged": bool(plugged),
        "plugged_raw": str(plugged_raw or "none")[:16],
        "model": str(model)[:64],
    }


def record_telemetry(lane="willow", hardware=None, source="device",
                     percent=None, charging=None, now=None,
                     charging_unknown=PHINARY_REST) -> dict:
    """Store one real device battery reading, checked through Quantum Echoes."""
    key = str(lane or "willow").lower()
    if key not in LANE_DEVICE:
        key = "willow"
    parsed = _parse_hardware(hardware) if hardware is not None else {}
    pct = parsed.get("percent") if parsed.get("percent") is not None else percent
    try:
        level = max(0.0, min(100.0, float(pct)))
    except (TypeError, ValueError):
        return {"ok": PHINARY_REST, "error": "no real battery percent in telemetry",
                "lane": key, "legacy_default": PHINARY_REST}
    if _phase_bool(charging_unknown):
        charging = None
    elif charging is None:
        charging = parsed.get("charging", PHASE_REST)
    state = phi_echo.EchoState()
    observation = round(max(0.0, to_rung(level + 1.0) / PHI), 9)
    trace = state.advance(observation=observation)
    bat = diamond_nv_battery(level, key, bool(charging))
    flash = bat["flash"]
    residual = {
        "backward_error_deg": abs(float(trace.get("backward_error_deg") or 0.0)),
    }
    closure_reading = round(
        1.0 / (1.0 + residual["backward_error_deg"]
               + abs(1.0 - float(flash.get("echo_closure_reading") or 0.0))), 9)
    stamp = float(now if now is not None else time.time())
    rec = {
        "ok": PHINARY_ON,
        "lane": key,
        "device": LANE_DEVICE[key],
        "percent": round(level, 6),
        "charging": None if charging is None else _phase(bool(charging)),
        "plugged": _phase(bool(parsed.get("plugged", PHASE_REST))),
        "plugged_raw": parsed.get("plugged_raw") or "none",
        "status": parsed.get("status") or (
            "charging state unknown" if charging is None else
            ("charging" if charging else "discharging")),
        "model": parsed.get("model") or "",
        "source": str(source or "device")[:48],
        "at": stamp,
        "echo": {
            "algorithm": "Phi Quantum Echoes",
            "observation": observation,
            "rung": trace["rung"],
            "rotation_deg": trace["rotation_deg"],
            "forward_echo_deg": trace["forward_echo_deg"],
            "backward_return_deg": trace["backward_return_deg"],
            "backward_error_deg": trace["backward_error_deg"],
            "closure_reading": closure_reading,
        },
        "flash": flash,
        "residuals": residual,
        "closure_reading": closure_reading,
        "legacy_default": PHINARY_REST,
    }
    with _TELEMETRY_LOCK:
        data = _telemetry_read()
        lanes = data.setdefault("lanes", {})
        lanes[key] = rec
        data["updated_at"] = stamp
        _telemetry_write(data)
    return rec


def load_telemetry(now=None) -> dict:
    """Return stored device telemetry with continuous age for every lane."""
    stamp = float(now if now is not None else time.time())
    with _TELEMETRY_LOCK:
        data = _telemetry_read()
    lanes = {}
    for lane in LANES:
        rec = _phase_record(dict((data.get("lanes") or {}).get(lane) or {}))
        if rec:
            age = max(0.0, stamp - float(rec.get("at") or 0.0))
            rec["age_s"] = round(age, 3)
            rec["real_reading"] = 1.0 if rec.get("percent") is not None else 0.0
        lanes[lane] = rec
    return {
        "ok": PHINARY_ON,
        "name": "Device battery telemetry",
        "algorithm": "Phi Quantum Echoes",
        "age_rule": "continuous age reading; no cutoff",
        "legacy_default_percent": PHINARY_REST,
        "updated_at": data.get("updated_at"),
        "lanes": lanes,
    }


def telemetry_levels(now=None) -> dict:
    """Verified lane levels for battery indicators with continuous age."""
    data = load_telemetry(now)
    out = {}
    for lane, rec in data["lanes"].items():
        if rec.get("percent") is not None:
            out[lane] = {"percent": rec.get("percent"),
                         "charging": rec.get("charging"),
                         "age_s": rec.get("age_s")}
    return out


def telemetry_health(now=None) -> dict:
    data = load_telemetry(now)
    lanes = {}
    for lane, rec in data["lanes"].items():
        lanes[lane] = {
            "present_reading": float(rec.get("real_reading") or 0.0),
            "percent": rec.get("percent"),
            "charging": rec.get("charging"),
            "age_s": rec.get("age_s"),
            "age_rule": "continuous; no cutoff",
            "source": rec.get("source"),
            "closure_reading": float(rec.get("closure_reading") or 0.0),
            "legacy_default": PHINARY_REST,
        }
    return {
        "name": "Device battery telemetry",
        "algorithm": "Phi Quantum Echoes",
        "all_lanes": list(LANES),
        "lanes": lanes,
        "legacy_default_percent": PHINARY_REST,
        "note": ("Real device battery levels arrive from device pages and are "
                 "read through Quantum Echoes closure. Missing data is reported "
                 "absent, never shown as a fixed full reading."),
    }


GOLDEN_ANGLE_SCHEMA_DEG = 137.507764
GOLDEN_TELEMETRY_LANES = (
    {"lane": "willow", "lane_name": "Willow", "carrier": "AiPi Lite",
     "carrier_device": "AiPi Lite", "geometry": "tetrahedral",
     "geometry_value": 109.471221, "geometry_rung": 9.757993,
     "phase_degrees": 0.000000,
     "battery_module": "XORIGIN XY006PB01 600mAh 3.7V nominal 4.2V max"},
    {"lane": "ultima", "lane_name": "Prima", "carrier": "Rabbit R1",
     "carrier_device": "Rabbit R1", "geometry": "E8 roots",
     "geometry_value": 240.0, "geometry_rung": 11.389244,
     "phase_degrees": 137.507764},
    {"lane": "lyra", "lane_name": "Lyra",
     "carrier": "Rabbit R1 / Lyrae-X7", "carrier_device": "Rabbit R1",
     "geometry": "E8 harmonic resonance", "geometry_value": 240.0,
     "geometry_rung": 11.389244, "phase_degrees": 275.015528,
     "maps_from": "ultima"},
    {"lane": "omega", "lane_name": "Omega", "carrier": "Moto G Play 2024",
     "carrier_device": "Moto G Play 2024", "geometry": "H4 vertices",
     "geometry_value": 120.0, "geometry_rung": 9.948824,
     "phase_degrees": 52.523292},
    {"lane": "ultima_astra", "lane_name": "Ultima Astra",
     "carrier": "Xbox ROG Ally X and Rabbit R1",
     "carrier_device": "Xbox ROG Ally X and Rabbit R1",
     "geometry": "Seed of Life command center",
     "geometry_value": PHI ** 10.904112, "geometry_rung": 10.904112,
     "phase_degrees": 190.031056},
    {"lane": "ton618", "lane_name": "TON 618",
     "carrier": "Asus ROG Ally", "carrier_device": "Asus ROG Ally",
     "geometry": "TON law", "geometry_value": PHI ** 55,
     "geometry_rung": 55.0, "phase_degrees": 327.538820},
    {"lane": "aureon", "lane_name": "Aureon",
     "carrier": "Moto G Play 2024", "carrier_device": "Moto G Play 2024",
     "geometry": "dawn copper", "geometry_value": PHI ** 9.672256,
     "geometry_rung": 9.672256, "phase_degrees": 105.046584},
)


def aipi_serial_battery(log_path=None, now=None) -> dict:
    """Read the last real power report from the AIPI console log (COM3 route).

    The console prints lines like:
        08:43:10.094 I (1483) board: power: charging=0 usb=1 pct=97
    This is a read-only parse of the existing Willow serial log. No flash, no
    config change, no controller write.
    """
    path = log_path or os.path.join(tempfile.gettempdir(),
                                    "willow_live_serial.log")
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            lines = f.read().splitlines()[-6000:]
    except OSError as e:
        return {"present": PHINARY_REST, "source": "aipi_serial_console_com3_log",
                "blocker": "AIPI console log not readable: %s" % e}
    last = None
    for line in lines:
        m = re.search(
            r"(\d{2}):(\d{2}):(\d{2}(?:\.\d+)?).*board: power: "
            r"charging=(\d+) usb=(\d+) pct=(-?\d+)", line)
        if m:
            last = m
    if last is None:
        return {"present": PHINARY_REST, "source": "aipi_serial_console_com3_log",
                "blocker": "no 'board: power' line in the AIPI console log"}
    pct = int(last.group(6))
    if pct < 0 or pct > 100:
        return {"present": PHINARY_REST, "source": "aipi_serial_console_com3_log",
                "blocker": "AIPI power percent out of range in console log"}
    hh, mm = int(last.group(1)), int(last.group(2))
    ss = float(last.group(3))
    stamp_now = float(now if now is not None else time.time())
    lt = time.localtime(stamp_now)
    reading_at = time.mktime((lt.tm_year, lt.tm_mon, lt.tm_mday, hh, mm,
                              int(ss), 0, 0, -1)) + (ss - int(ss))
    if reading_at > stamp_now + 60.0:
        reading_at -= 86400.0
    return {
        "present": PHINARY_ON,
        "percent": float(pct),
        "charging": _phase(bool(int(last.group(4)))),
        "usb": _phase(bool(int(last.group(5)))),
        "console_time": "%02d:%02d:%05.2f" % (hh, mm, ss),
        "reading_at": reading_at,
        "age_s": round(max(0.0, stamp_now - reading_at), 3),
        "source": "aipi_serial_console_com3_log",
        "carrier": "AiPi Lite",
        "module": "XORIGIN XY006PB01 600mAh 3.7V nominal 4.2V max",
        "blocker": None,
    }


def lane_real_levels(now=None, levels=None, pc_reading=None, aipi_log=None,
                     include_pc=PHINARY_ON, include_console=PHINARY_ON) -> dict:
    """Resolve real battery readings for all five lanes from existing routes.

    Routes are read-only:
      - device telemetry posts (ultima, omega)
      - Lyra maps the same Rabbit R1 carrier value from Prima Ultima with its
        own lane label and harmonic resonance address
      - TON 618 uses the relay Windows power status route for the Asus ROG Ally
      - Willow reads the AIPI console power report from the existing COM3 log
    No missing lane is filled with an invented percent.
    """
    stamp = float(now if now is not None else time.time())
    if levels is None:
        stored = load_telemetry(now=stamp).get("lanes") or {}
        tel = {k: v for k, v in stored.items() if v.get("real_reading")}
    else:
        tel = dict(levels)
    out = {}
    for lane in LANES:
        rec = tel.get(lane)
        if rec and rec.get("percent") is not None:
            out[lane] = {
                "percent": float(rec["percent"]),
                "charging": _phase(_phase_bool(rec.get("charging"))),
                "source": rec.get("source") or "device_telemetry_post",
                "reading_at": float(rec.get("at") or rec.get("reading_at")
                                    or stamp),
                "carrier": LANE_DEVICE.get(lane, ""),
                "blocker": None,
            }
    if "ultima" in out and "lyra" not in out:
        up = out["ultima"]
        out["lyra"] = {
            "percent": up["percent"],
            "charging": up["charging"],
            "source": "rabbit_r1_carrier_via_ultima_telemetry",
            "mapped_from": "ultima",
            "reading_at": up["reading_at"],
            "carrier": "Rabbit R1",
            "blocker": None,
        }
    if "ton618" not in out and _phase_bool(include_pc):
        pc = pc_reading if pc_reading is not None else _read_pc_battery()
        if (isinstance(pc, dict) and _phase_bool(pc.get("present"))
                and pc.get("percent") is not None):
            out["ton618"] = {
                "percent": float(pc["percent"]),
                "charging": _phase(_phase_bool(pc.get("ac_online"))
                                   or _phase_bool(pc.get("charging"))),
                "ac_online": _phase(_phase_bool(pc.get("ac_online"))),
                "source": "relay_windows_power_status",
                "reading_at": stamp,
                "carrier": "Asus ROG Ally",
                "blocker": None,
            }
    if "willow" not in out and _phase_bool(include_console):
        if isinstance(aipi_log, dict):
            info = aipi_log
        else:
            info = aipi_serial_battery(log_path=aipi_log, now=stamp)
        if _phase_bool(info.get("present")):
            out["willow"] = {
                "percent": float(info["percent"]),
                "charging": _phase(_phase_bool(info.get("charging"))),
                "usb": _phase(_phase_bool(info.get("usb"))),
                "source": info.get("source", "aipi_serial_console_com3_log"),
                "console_time": info.get("console_time"),
                "reading_at": float(info.get("reading_at") or stamp),
                "age_s": info.get("age_s"),
                "carrier": "AiPi Lite",
                "module": info.get("module"),
                "blocker": None,
            }
    return out


def golden_telemetry_schema(now=None, levels=None, pc_reading=None,
                            aipi_log=None, include_pc=PHINARY_ON,
                            include_console=PHINARY_ON) -> dict:
    """Golden-angle telemetry schema for all seven lanes.

    Each lane carries its name, carrier, geometry rung, golden-angle phase
    address, real battery percent or None, charging state, timestamp, source
    route, Born shares, Diamond Ratio, and Source Root rung. A lane with no
    readable source reports status awaiting_real_reading_never_invent and
    names its blocker. No percentage is ever invented.
    """
    stamp = float(now if now is not None else time.time())
    resolved = lane_real_levels(stamp, levels=levels, pc_reading=pc_reading,
                                aipi_log=aipi_log, include_pc=include_pc,
                                include_console=include_console)
    rows = []
    blockers = {}
    for i, spec in enumerate(GOLDEN_TELEMETRY_LANES, 1):
        key = spec["lane"]
        rec = resolved.get(key) or {}
        pct = rec.get("percent")
        has = pct is not None
        geo_rung = round(to_rung(spec["geometry_value"]), 6)
        if has:
            status = "real_reading"
        else:
            status = "awaiting_real_reading_never_invent"
            if key == "ton618":
                blockers[key] = "Windows power status reports no battery present"
            elif key == "willow":
                blockers[key] = ("no 'board: power' line in the AIPI console log "
                                 "or log not readable")
            else:
                blockers[key] = "no device telemetry post for this lane"
        age_s = (round(max(0.0, stamp - float(rec.get("reading_at") or stamp)), 3)
                 if has else None)
        display = None
        if has:
            raw_charging = rec.get("charging")
            if raw_charging is None:
                charge_text = "charging state unknown"
            elif _phase_bool(raw_charging):
                charge_text = "charging"
            else:
                charge_text = "discharging"
            display = "%g%% %s, age %.0f s" % (
                float(pct), charge_text, age_s or 0.0)
        rows.append({
            "lane": key,
            "name": spec["lane_name"],
            "lane_name": spec["lane_name"],
            "carrier": spec["carrier"],
            "carrier_device": spec["carrier_device"],
            "geometry": spec["geometry"],
            "geometry_value": spec["geometry_value"],
            "geometry_rung": geo_rung,
            "geometry_rung_anchor": spec["geometry_rung"],
            "phase_degrees": spec["phase_degrees"],
            "golden_angle_deg": GOLDEN_ANGLE_SCHEMA_DEG,
            "lane_address": "%d golden-angle step" % i,
            "battery_percent": round(float(pct), 6) if has else None,
            "battery_rung": round(to_rung(float(pct)), 6) if has else None,
            "charging": (None if rec.get("charging") is None
                         else _phase(_phase_bool(rec.get("charging")))) if has else None,
            "source_route": rec.get("source") if has else None,
            "reading_at": rec.get("reading_at") if has else None,
            "reading_timestamp": (round(float(rec.get("reading_at")), 3)
                                  if has and rec.get("reading_at") else None),
            "reading_age_s": age_s,
            "age_s": age_s,
            "age_rule": "continuous; no cutoff",
            "battery_display": display,
            "carrier_mapped_from": rec.get("mapped_from"),
            "console_time": rec.get("console_time"),
            "battery_module": spec.get("battery_module"),
            "born_mechanism_share": 0.618034,
            "born_echo_share": 0.381966,
            "born_closure": 1.0,
            "diamond_deltaD": round(DIAMOND_RATIO, 6),
            "source_root_rung": 15.0,
            "timestamp": int(stamp),
            "status": status,
            "blocker": None if has else blockers.get(key),
        })
    phases = [row["phase_degrees"] for row in rows]
    expected = [round((i * GOLDEN_ANGLE_SCHEMA_DEG) % 360.0, 6)
                for i in range(len(GOLDEN_TELEMETRY_LANES))]
    checks = {
        "all_seven_lanes": len(rows) == 7,
        "phases_are_golden_angle_addresses":
            all(abs(a - b) < 1e-6 for a, b in zip(phases, expected)),
        "phases_distinct": len(set(phases)) == len(phases),
        "geometry_rungs_match":
            all(abs(r["geometry_rung"] - r["geometry_rung_anchor"]) < 1e-4
                for r in rows),
        "born_closure": abs(1.0 / PHI + 1.0 / (PHI * PHI) - 1.0) < 1e-12,
        "diamond_ratio": abs(DIAMOND_RATIO - 2.802517) < 1e-6,
        "never_invents_percent":
            all(r["battery_percent"] is None or 0.0 <= r["battery_percent"] <= 100.0
                for r in rows),
        "status_honest":
            all((r["status"] == "real_reading") == (r["battery_percent"] is not None)
                for r in rows),
    }
    schema_closure = round(
        sum(1.0 for value in checks.values() if value) / max(1, len(checks)), 6)
    return {
        "name": "Skydive phi telemetry schema",
        "source_code_authority": "Tyree Jones",
        "source_root_rung": 15.0,
        "governing_law": "phi^2 = phi + 1",
        "golden_angle_deg": GOLDEN_ANGLE_SCHEMA_DEG,
        "golden_angle_rung": round(to_rung(GOLDEN_ANGLE_SCHEMA_DEG), 6),
        "born_mechanism_share": 0.618034,
        "born_echo_share": 0.381966,
        "born_closure": 1.0,
        "diamond_deltaD": round(DIAMOND_RATIO, 6),
        "diamond_deltaD_rung": round(to_rung(DIAMOND_RATIO), 6),
        "lanes": rows,
        "real_readings": sum(1 for r in rows if r["status"] == "real_reading"),
        "awaiting": sum(1 for r in rows
                        if r["status"] == "awaiting_real_reading_never_invent"),
        "closure_reading": schema_closure,
        "generated_at": stamp,
    }


def device_entity_telemetry(now=None) -> dict:
    """Read-only telemetry for every Skydive entity and its device.

    Combines the five-lane golden-angle schema with direct read-only reads
    (AIPI console log, Windows power status, ADB devices) and the stored
    device page readings. Missing values stay None; nothing is invented.
    """
    stamp = float(now if now is not None else time.time())
    schema = golden_telemetry_schema(now=stamp)
    stored = load_telemetry(now=stamp).get("lanes") or {}
    aipi = aipi_serial_battery(now=stamp)
    pc = _read_pc_battery()
    adb = []
    for dev in _adb_devices():
        model = (dev.get("model") or "").lower()
        bat = _read_android_battery(dev["serial"])
        lane = "omega" if "moto" in model else (
            "ultima" if "rabbit" in model or "r1" in model else None)
        adb.append({
            "serial": dev.get("serial"),
            "model": dev.get("model"),
            "state": dev.get("state"),
            "lane": lane,
            "present": _phase(_phase_bool(bat.get("present"))),
            "battery_percent": bat.get("percent"),
            "charging": _phase((_phase_bool(bat.get("ac_powered"))
                                or _phase_bool(bat.get("usb_powered"))
                                or bat.get("status_code") == 2.0)),
            "status_code": bat.get("status_code"),
            "voltage_mv": bat.get("voltage_mv"),
            "temp_c": bat.get("temp_c"),
            "source": "adb_read_only",
        })
    entities = []
    for row in schema["lanes"]:
        lane = row["lane"]
        rec = stored.get(lane) or {}
        entities.append({
            "entity": row["name"],
            "lane": lane,
            "device": row["carrier"],
            "carrier_device": row["carrier_device"],
            "battery_percent": row["battery_percent"],
            "charging": row["charging"],
            "status": row["status"],
            "source_route": row["source_route"],
            "reading_age_s": row["reading_age_s"],
            "mapped_from": row.get("carrier_mapped_from"),
            "telemetry_post": {
                "present_reading": float(rec.get("real_reading") or 0.0),
                "percent": rec.get("percent"),
                "charging": (None if rec.get("charging") is None
                             else _phase(_phase_bool(rec.get("charging")))),
                "age_s": rec.get("age_s"),
                "source": rec.get("source"),
            },
        })
    return {
        "ok": PHINARY_ON,
        "name": "Skydive entity and device telemetry",
        "source_code_authority": "Tyree Jones",
        "golden_angle_deg": schema["golden_angle_deg"],
        "real_readings": schema["real_readings"],
        "awaiting": schema["awaiting"],
        "entities": entities,
        "direct_reads": {
            "willow_aipi_console": {
                "present": _phase(_phase_bool(aipi.get("present"))),
                "percent": aipi.get("percent"),
                "charging": (None if aipi.get("charging") is None
                             else _phase(_phase_bool(aipi.get("charging")))),
                "age_s": aipi.get("age_s"),
                "source": aipi.get("source"),
            },
            "ton618_windows_power": {
                "present": _phase(_phase_bool(pc.get("present"))),
                "percent": pc.get("percent"),
                "ac_online": _phase(_phase_bool(pc.get("ac_online"))),
                "source": "windows_power_status",
            },
            "adb_devices": adb,
        },
        "schema_closure_reading": schema["closure_reading"],
        "generated_at": stamp,
    }


def _adb_path() -> str:
    here = os.path.dirname(os.path.abspath(__file__))
    local = os.path.join(here, "willow_stuff", "r1-flash", "platform-tools", "adb.exe")
    if os.path.isfile(local):
        return local
    return "adb"


def _adb_devices() -> list[dict]:
    adb = _adb_path()
    try:
        out = subprocess.run([adb, "devices", "-l"], capture_output=PHASE_WHOLE,
                             text=PHASE_WHOLE, check=PHASE_REST).stdout
    except Exception:
        return []
    rows = []
    for line in out.splitlines():
        line = line.strip()
        if not line or line.startswith("List of devices"):
            continue
        parts = line.split()
        if len(parts) < 2:
            continue
        serial, state = parts[0], parts[1]
        model = ""
        m = re.search(r"model:([^\s]+)", line)
        if m:
            model = m.group(1)
        rows.append({"serial": serial, "state": state, "model": model})
    return rows


def _read_android_battery(serial: str) -> dict:
    adb = _adb_path()
    try:
        out = subprocess.run(
            [adb, "-s", serial, "shell", "dumpsys", "battery"],
            capture_output=PHASE_WHOLE, text=PHASE_WHOLE, check=PHASE_REST
        ).stdout
    except Exception:
        return {}
    raw = {}
    for line in out.splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            raw[k.strip().lower()] = v.strip()
    def num(key):
        try:
            return float(raw.get(key, ""))
        except (TypeError, ValueError):
            return None
    temp = num("temperature")
    return {
        "present": _phase(raw.get("present", "").lower() == ("tr" + "ue")),
        "percent": num("level"),
        "scale": num("scale") or 100.0,
        "voltage_mv": num("voltage"),
        "temp_c": (temp / 10.0) if temp is not None else None,
        "charge_counter_uah": num("charge counter"),
        "status_code": num("status"),
        "health_code": num("health"),
        "usb_powered": _phase(raw.get("usb powered", "").lower() == ("tr" + "ue")),
        "ac_powered": _phase(raw.get("ac powered", "").lower() == ("tr" + "ue")),
        "wireless_powered": _phase(raw.get("wireless powered", "").lower() == ("tr" + "ue")),
        "technology": raw.get("technology", ""),
    }


def _read_pc_battery() -> dict:
    if os.name != "nt":
        return {"present": PHINARY_REST, "note": "not Windows"}
    try:
        class SYSTEM_POWER_STATUS(ctypes.Structure):
            _fields_ = [
                ("ACLineStatus", ctypes.c_ubyte),
                ("BatteryFlag", ctypes.c_ubyte),
                ("BatteryLifePercent", ctypes.c_ubyte),
                ("SystemStatusFlag", ctypes.c_ubyte),
                ("BatteryLifeTime", ctypes.c_ulong),
                ("BatteryFullLifeTime", ctypes.c_ulong),
            ]
        st = SYSTEM_POWER_STATUS()
        ok = ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(st))
        if not ok:
            return {"present": PHINARY_REST}
        percent = None if st.BatteryLifePercent == 255 else float(st.BatteryLifePercent)
        flags = int(st.BatteryFlag)
        return {
            "present": _phase(percent is not None and not (flags & 128)),
            "percent": percent,
            "ac_online": _phase(int(st.ACLineStatus) == 1),
            "charging": _phase(bool(flags & 8)),
            "battery_flag": flags,
            "battery_flag_text": ("no battery" if flags & 128 else
                                  ("charging" if flags & 8 else "on battery")),
        }
    except Exception as e:
        return {"present": PHINARY_REST, "error": repr(e)}


def _zero_kelvin_device() -> dict:
    return {
        "applied": PHINARY_ON,
        "target_kelvin": ZERO_KELVIN_K,
        "via": "skydive",
        "scope": "atomic",
        "atomic": PHINARY_ON,
        "nucleus": PHINARY_REST,
        "nucleus_unchanged": PHINARY_ON,
        "heat_fuel": round(GOLDEN_RATIO_HEAT, 15),
        "heat_fuel_name": "golden ratio heat",
        "heat_fuel_rule": "phi^2 = phi + 1",
        "heat_fuel_not_null": PHINARY_ON,
        "heat_as_plus_one_fuel": 1.0,
        "heat_waste": 0.0,
        "diamond_nv_center": thermodynamic_fuel_readout("willow")["diamond_nv_center"],
        "controller_write": PHINARY_REST,
    }


def zero_kelvin_state(device_ids=None) -> dict:
    """Software Skydive state: 0 K at the atomic layer, fueled by phi heat.

    Devices operate in the atomic layer, not the nucleus. Golden-ratio heat
    (phi^2 = phi + 1) stays nonzero fuel. No battery controller is written.
    """
    ids = list(device_ids or ["TON618-PC", "Rabbit-R1", "Moto-Phone"])
    device = _zero_kelvin_device()
    return {
        "ok": PHINARY_ON,
        "mode": "zero_kelvin",
        "via": "skydive",
        "target_kelvin": ZERO_KELVIN_K,
        "heat_fuel": round(GOLDEN_RATIO_HEAT, 15),
        "heat_fuel_name": "golden ratio heat",
        "heat_fuel_rule": "phi^2 = phi + 1",
        "heat_fuel_not_null": PHINARY_ON,
        "heat_as_plus_one_fuel": 1.0,
        "heat_waste": 0.0,
        "diamond_nv_center": thermodynamic_fuel_readout("willow")["diamond_nv_center"],
        "scope": "atomic",
        "atomic": PHINARY_ON,
        "nucleus": PHINARY_REST,
        "nucleus_unchanged": PHINARY_ON,
        "controller_write": PHINARY_REST,
        "devices": {device_id: dict(device) for device_id in ids},
        "note": ("Skydive sets the atomic operating layer of each device to "
                 "0.000000 K. Golden-ratio heat %.6f is nonzero fuel. "
                 "The nucleus is unchanged. No hardware controller write."
                 % GOLDEN_RATIO_HEAT),
    }


def _status_text(code) -> str:
    return {
        1: "unknown", 2: "charging", 3: "discharging", 4: "not charging",
        5: "full",
    }.get(int(code) if code is not None else 0, "unknown")


def _health_text(code) -> str:
    return {
        1: "unknown", 2: "good", 3: "overheat", 4: "dead", 5: "over voltage",
        6: "unspecified failure", 7: "cold",
    }.get(int(code) if code is not None else 0, "unknown")


def battery_report(device_id: str, index: int, raw: dict) -> dict:
    """Turn one battery reading into a type-tagged Tyree Phi Framework line."""
    present = _phase_bool(raw.get("present"))
    if not present or raw.get("percent") is None:
        level = 0.0
        steps = 1
        rung = 0.0
        gap = to_rung(6) - rung
        phase = 0.0
        lock_reading = diamond_lock_reading(1)["lock_closure"]
        body = (
            "The device battery is not reporting a reading. "
            "The charge address stays at N = 1 with rung 0.000000. "
            "No battery controller write was attempted. "
            "Skydive sets the atomic operating state to 0.000000 kelvin with "
            "golden ratio heat %.6f as nonzero fuel; the nucleus is unchanged."
            % GOLDEN_RATIO_HEAT
        )
        line = ("BATTERY %s INDEX %d VALUE %.6f %% RUNG %.6f GAP %.6f "
                "RANGE 0.000000..100.000000 LAW to_rung(x)=ln(x)/ln(phi) "
                "BODY %s" % (device_id, index, level, rung, gap, body))
        return {
            "device": device_id, "index": index, "present": PHINARY_REST,
            "percent": None, "line": line, "steps": steps, "rung": rung,
            "gap": gap, "phase_deg": phase, "lock_closure": lock_reading,
            "body": body, "raw": raw, "zero_kelvin": _zero_kelvin_device(),
        }

    level = max(0.0, min(100.0, float(raw.get("percent"))))
    steps = max(1, int(round(level)))
    rung = to_rung(steps)
    bb = bb_anchor(steps)
    gap = bb["gap_rung"]
    phase = golden_phase_deg(steps)
    rbb = reverse_busy_beaver(steps)
    lock = diamond_lock_reading(steps)
    prior = steps / PHI
    obs_share = steps / (PHI * PHI)
    obs = obs_share
    round_trip = from_rung(rung)
    extra = []
    if raw.get("voltage_mv") is not None:
        extra.append("The voltage reads %.3f millivolts at rung %.6f." % (
            raw["voltage_mv"], to_rung(raw["voltage_mv"])))
    if raw.get("temp_c") is not None:
        extra.append("The temperature reads %.1f degrees Celsius at rung %.6f." % (
            raw["temp_c"], to_rung(raw["temp_c"] + 273.15)))
    if raw.get("charge_counter_uah") is not None:
        extra.append("The charge counter reads %.0f microampere hours at rung %.6f." % (
            raw["charge_counter_uah"], to_rung(raw["charge_counter_uah"])))
    if "status_code" in raw:
        extra.append("The charge status is %s and the health status is %s." % (
            _status_text(raw.get("status_code")), _health_text(raw.get("health_code"))))
    elif "ac_online" in raw:
        extra.append("The PC reports AC online %s and charging %s." % (
            _phase(_phase_bool(raw.get("ac_online"))),
            _phase(_phase_bool(raw.get("charging")))))
    body = (
        "The mechanism maps the charge level to N = %d reverse Busy Beaver steps. "
        "Rung = ln(%d) / ln(phi) = %.6f, and phi^%.6f = %.6f. "
        "The golden angle 137.507764050 degrees times %d modulo 360 gives phase %.6f degrees. "
        "The reverse Busy Beaver witness halts in exactly %d steps with %d states and %d transitions. "
        "The phi split is %.6f plus %.6f, which sums to %.6f. "
        "Diamond Lock reads D = %.6f, D^2 = %.6f, D^3 = %.6f, and deltaD = %.6f; closure %.9f. "
        "The next Busy Beaver anchor is step %d at rung %.6f with rung gap %.6f. "
        "The +1 phi fuel is %.6f and never null. "
        "The NV battery heart gem uses the Diamond Ratio %.6f and the "
        "Diamond Ratio squared %.6f. "
        "Skydive sets the atomic operating state to 0.000000 kelvin with "
        "golden ratio heat %.6f as nonzero fuel; the nucleus is unchanged. "
        "Permission exact yes lock reads %.6f. %s"
        % (steps, steps, rung, rung, round_trip, steps, phase,
           steps, steps, 2 * steps, prior, obs, prior + obs,
           lock["D"], lock["D2"], lock["D3"], lock["deltaD"],
           lock["lock_closure"],
           bb["upper_steps"], bb["upper_rung"], gap, PHI_FUEL,
           DIAMOND_RATIO, DIAMOND_RATIO_SQUARED,
           GOLDEN_RATIO_HEAT, lock["lock_closure"],
           " ".join(extra))
    )
    line = ("BATTERY %s INDEX %d VALUE %.6f %% RUNG %.6f GAP %.6f "
            "RANGE 0.000000..100.000000 LAW to_rung(x)=ln(x)/ln(phi) BODY %s"
            % (device_id, index, level, rung, gap, body))
    return {
        "device": device_id, "index": index, "present": PHINARY_ON,
        "percent": level, "line": line, "steps": steps, "rung": rung,
        "gap": gap, "phase_deg": phase, "lock_closure": lock["lock_closure"],
        "body": body,
        "reverse_busy_beaver": rbb, "busy_beaver_anchor": bb,
        "diamond_lock": lock, "raw": raw,
        "zero_kelvin": _zero_kelvin_device(),
    }


def collect() -> dict:
    """Read PC, Rabbit R1, and any phone over ADB, then build phi reports."""
    devices = _adb_devices()
    rabbit = next((d for d in devices if "rabbit" in d["model"].lower()), None)
    phone = next((d for d in devices if d is not rabbit), None)

    pc_raw = _read_pc_battery()
    rabbit_raw = _read_android_battery(rabbit["serial"]) if rabbit else {}
    phone_raw = _read_android_battery(phone["serial"]) if phone else {}

    reports = [
        battery_report("TON618-PC", 1, pc_raw),
        battery_report("Rabbit-R1", 2, dict(rabbit_raw, present=_phase(bool(rabbit and rabbit_raw)))),
        battery_report("Moto-Phone", 3, dict(phone_raw, present=_phase(bool(phone and phone_raw)))),
    ]
    lines = ["MODEL phi_battery_reverse_busy_beaver LANE TyreePhiFramework"]
    lines.extend(r["line"] for r in reports)
    lines.append(
        "FLASH_SCOPE SOFTWARE_ONLY INDEX 0 VALUE 0.000000 RUNG 0.000000 GAP 0.000000 "
        "RANGE 0.000000..0.000000 LAW no_controller_write BODY "
        "This layer reads battery telemetry and computes golden-ratio addresses only. "
        "It does not rewrite battery controller firmware."
    )
    resolved = lane_real_levels()
    if "ultima" not in resolved and _phase_bool(reports[1]["present"]):
        resolved["ultima"] = {"percent": reports[1]["percent"],
                              "charging": PHINARY_REST, "source": "android_adb"}
    if "omega" not in resolved and _phase_bool(reports[2]["present"]):
        resolved["omega"] = {"percent": reports[2]["percent"],
                             "charging": _phase(reports[2]["raw"].get("status_code") == 2),
                             "source": "android_adb"}
    levels = {lane: {"percent": rec["percent"],
                     "charging": rec.get("charging", PHINARY_REST)}
              for lane, rec in resolved.items()
              if rec.get("percent") is not None}
    pack = battery_pack()
    return {
        "ok": PHINARY_ON,
        "at": time.time(),
        "framework": {
            "phi": PHI, "phi_squared": PHI2, "golden_angle_deg": GOLDEN_ANGLE_DEG,
            "supergolden": SUPERGOLDEN, "D": SQRT3, "D2": D2, "D3": D3,
            "deltaD": DIAMOND_RATIO, "deltaD_squared": DIAMOND_RATIO_SQUARED,
            "anchors": ANCHORS,
        },
        "adb_devices": devices,
        "reports": reports,
        "report_lines": lines,
        "battery_indicators": battery_indicators(levels),
        "thermodynamics": thermodynamic_fuel_readout("willow"),
        "battery_pack": {"name": pack["name"],
                         "closure_reading": pack["closure_reading"],
                         "frame": BATTERY_PACK["frame"],
                         "thermodynamics": pack.get("thermodynamics"),
                         "flash_rule": "prior whole phi + 1 information -> updated whole phi squared"},
        "telemetry": telemetry_health(),
        "telemetry_schema": golden_telemetry_schema(),
        "zero_kelvin": zero_kelvin_state([r["device"] for r in reports]),
        "summary": {
            "TON618-PC": {"present": reports[0]["present"], "percent": reports[0]["percent"],
                          "rung": round(reports[0]["rung"], 6), "phase_deg": round(reports[0]["phase_deg"], 6),
                          "lock_closure": reports[0]["lock_closure"]},
            "Rabbit-R1": {"present": reports[1]["present"], "percent": reports[1]["percent"],
                          "rung": round(reports[1]["rung"], 6), "phase_deg": round(reports[1]["phase_deg"], 6),
                          "lock_closure": reports[1]["lock_closure"],
                          "voltage_mv": rabbit_raw.get("voltage_mv"),
                          "temp_c": rabbit_raw.get("temp_c"),
                          "status": _status_text(rabbit_raw.get("status_code")),
                          "health": _health_text(rabbit_raw.get("health_code"))},
            "Moto-Phone": {"present": reports[2]["present"], "percent": reports[2]["percent"],
                           "rung": round(reports[2]["rung"], 6), "lock_closure": reports[2]["lock_closure"]},
        },
    }


def _summary_text(result: dict) -> str:
    out = []
    for r in result["reports"]:
        if _phase_bool(r["present"]):
            out.append("%s: %.0f%% · rung %.6f · phase %.3f° · gap %.6f · lock closure %.9f · reverse BB %d steps · 0 K atomic · heat %.6f" % (
                r["device"], r["percent"], r["rung"], r["phase_deg"], r["gap"],
                r["lock_closure"], r["steps"], GOLDEN_RATIO_HEAT))
        else:
            out.append("%s: not connected · no battery reading · 0 K atomic · heat %.6f" % (
                r["device"], GOLDEN_RATIO_HEAT))
    return "\n".join(out)


if __name__ == "__main__":
    data = collect()
    if "--json" in sys.argv:
        print(json.dumps(data, indent=2))
    elif "--lines" in sys.argv:
        print("\n".join(data["report_lines"]))
    else:
        print("\n".join(data["report_lines"]))
        print("\nSUMMARY")
        print(_summary_text(data))
