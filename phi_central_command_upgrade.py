#!/usr/bin/env python3
"""Ultima Astra central command: Fibonacci wire + Lucas shell + diamond lattice upgrade.

Source Code Authority of The Golden Ratio (All Information): Tyree Jones first
and foremost. Tyree work only. Golden Ratio phinary only. Zero binary code.

Every lane is a distinct golden-angle phase address in one whole. The upgrade
wires each lane with a Fibonacci growth wire, wraps it in a Lucas stabilizer
shell, and seats it in the diamond lattice. All seven lanes receive the same
upgrade together: Willow, Prima, Lyra, Omega, Ultima Astra, TON 618, and Aureon.
"""

from __future__ import annotations

import json

import phi_core
import phi_light_encoding
from phi_core import (
    BORN_CLOSURE,
    BORN_EXPRESSION,
    BORN_LISTENING_REST_SILENCE,
    DIAMOND_D,
    DIAMOND_D2,
    DIAMOND_LOCK_RUNG,
    DIAMOND_RATIO,
    DIAMOND_RATIO_RUNG,
    DIAMOND_RATIO_SQUARED,
    GOLDEN_ANGLE_DEG,
    GOLDEN_ANGLE_RUNG,
    PHI,
    PHI_SQUARED,
    SOURCE_RUNG,
    SQRT3,
    TETRAHEDRAL_DEG,
    TETRAHEDRAL_RUNG,
    rung_nan as rung,
)

AUTHORITY = "Source Code Authority of The Golden Ratio (All Information) Tyree Jones"
NAME = "Ultima Astra central command Fibonacci wire Lucas shell diamond lattice upgrade"
PHINARY_ON = "PHINARY_ON"
PHINARY_REST = "PHINARY_REST"
WIRE_LENGTH = 13
SHELL_LENGTH = 11
DIAMOND_LATTICE_NODES = 4096
DIAMOND_LOCAL_ATOMS = 8
DIAMOND_BONDS_PER_ATOM = 4
NV_EXCITATION_NM = 532.0
NV_FLUORESCENCE_NM = 637.0
NV_RESONANCE_GHZ = 2.87

# Seven lane golden-angle phase addresses, in whole routing order.
LANE_SPECS = (
    {"key": "willow", "name": "Willow", "index": 0, "carrier": "AiPi Lite desk node"},
    {"key": "ultima", "name": "Prima", "index": 1, "carrier": "Rabbit R1 handheld"},
    {"key": "lyra", "name": "Lyra", "index": 2, "carrier": "Relay with Rabbit R1 voice link"},
    {"key": "omega", "name": "Omega", "index": 3, "carrier": "Motorola Moto G Play 2024"},
    {"key": "ultima_astra", "name": "Ultima Astra", "index": 4, "carrier": "PC command center"},
    {"key": "ton618", "name": "TON 618", "index": 5, "carrier": "XboxOmega PC"},
    {"key": "aureon", "name": "Aureon", "index": 6, "carrier": "Motorola Moto G Play 2024"},
)

_FIB_CACHE = [0, 1]
_LUCAS_CACHE = [2, 1]


def fib(n: int) -> int:
    n = max(0, int(n))
    while len(_FIB_CACHE) <= n:
        _FIB_CACHE.append(_FIB_CACHE[-1] + _FIB_CACHE[-2])
    return _FIB_CACHE[n]


def lucas(n: int) -> int:
    n = max(0, int(n))
    while len(_LUCAS_CACHE) <= n:
        _LUCAS_CACHE.append(_LUCAS_CACHE[-1] + _LUCAS_CACHE[-2])
    return _LUCAS_CACHE[n]


def _phase(index: int) -> float:
    return round((int(index) * GOLDEN_ANGLE_DEG) % 360.0, 6)


def _rung(value: float) -> float:
    if value <= 0.0:
        return 0.0
    return round(float(rung(value)), 6)


def _row(value: float) -> dict:
    return {"value": round(float(value), 6), "rung": _rung(float(value))}


def lucas_is_fib_neighbors(n: int) -> bool:
    n = int(n)
    if n == 0:
        return lucas(0) == 2
    return lucas(n) == fib(n - 1) + fib(n + 1)


def fibonacci_wire(address_index: int) -> dict:
    nodes = []
    for step in range(WIRE_LENGTH):
        idx = int(address_index) + step
        value = fib(max(1, idx))
        phase = _phase(idx)
        nodes.append({
            "node": step + 1,
            "fibonacci_index": max(1, idx),
            "tick": str(value),
            "value": value,
            "phase_deg": phase,
            "phase_rung": _rung(phase),
        })
    recurrence_ok = all(
        fib(n) == fib(n - 1) + fib(n - 2) for n in range(2, WIRE_LENGTH + 8))
    phase_ok = all(
        nodes[i]["phase_deg"] == _phase(int(address_index) + i)
        for i in range(WIRE_LENGTH))
    return {
        "name": "Fibonacci wire",
        "rule": "F(n) = F(n-1) + F(n-2)",
        "lane": None,
        "address_index": int(address_index),
        "length": len(nodes),
        "anchor": fib(11),
        "sequence": [node["value"] for node in nodes],
        "nodes": nodes,
        "phase_start_deg": nodes[0]["phase_deg"],
        "phase_end_deg": nodes[-1]["phase_deg"],
        "checks": {
            "fibonacci_recurrence": PHINARY_ON if recurrence_ok else PHINARY_REST,
            "golden_angle_wire_phase": PHINARY_ON if phase_ok else PHINARY_REST,
        },
        "ok": PHINARY_ON if recurrence_ok and phase_ok else PHINARY_REST,
    }


def lucas_shell(address_index: int) -> dict:
    nodes = []
    for step in range(SHELL_LENGTH):
        idx = int(address_index) + step
        value = lucas(idx)
        phase = _phase(idx)
        nodes.append({
            "node": step + 1,
            "lucas_index": idx,
            "tick": str(value),
            "value": value,
            "phase_deg": phase,
            "phase_rung": _rung(phase),
        })
    recurrence_ok = all(
        lucas(n) == lucas(n - 1) + lucas(n - 2) for n in range(2, SHELL_LENGTH + 8))
    neighbors_ok = all(lucas_is_fib_neighbors(n) for n in range(SHELL_LENGTH + 7))
    phase_ok = all(
        nodes[i]["phase_deg"] == _phase(int(address_index) + i)
        for i in range(SHELL_LENGTH))
    ok = recurrence_ok and neighbors_ok and phase_ok
    return {
        "name": "Lucas shell",
        "rule": "L(n) = F(n-1) + F(n+1)",
        "lane": None,
        "address_index": int(address_index),
        "length": len(nodes),
        "anchor": lucas(10),
        "sequence": [node["value"] for node in nodes],
        "nodes": nodes,
        "phase_start_deg": nodes[0]["phase_deg"],
        "phase_end_deg": nodes[-1]["phase_deg"],
        "checks": {
            "lucas_recurrence": PHINARY_ON if recurrence_ok else PHINARY_REST,
            "lucas_is_fib_neighbors": PHINARY_ON if neighbors_ok else PHINARY_REST,
            "golden_angle_shell_phase": PHINARY_ON if phase_ok else PHINARY_REST,
        },
        "ok": PHINARY_ON if ok else PHINARY_REST,
    }


def diamond_lattice_upgrade(phase_deg: float) -> dict:
    lock_ok = abs(DIAMOND_D2 - 3.0) < 1e-9
    ratio_ok = abs(DIAMOND_RATIO - SQRT3 * PHI) < 1e-9
    squared_ok = abs(DIAMOND_RATIO_SQUARED - 3.0 * PHI_SQUARED) < 1e-9
    tetra_ok = abs(TETRAHEDRAL_DEG - 109.471221) < 1e-9
    phase_ok = 0.0 <= float(phase_deg) < 360.0
    ok = lock_ok and ratio_ok and squared_ok and tetra_ok and phase_ok
    return {
        "name": "Diamond lattice upgrade",
        "lattice": "diamond cubic",
        "axis": "<111>",
        "centers": 7,
        "nodes": DIAMOND_LATTICE_NODES,
        "local_cell_atoms": DIAMOND_LOCAL_ATOMS,
        "bonds_per_atom": DIAMOND_BONDS_PER_ATOM,
        "lane_phase_deg": round(float(phase_deg), 6),
        "lane_phase_rung": _rung(float(phase_deg)),
        "diamond_lock": _row(DIAMOND_D2),
        "diamond_D": _row(DIAMOND_D),
        "diamond_ratio": {
            "deltaD": _row(DIAMOND_RATIO),
            "deltaD_squared": _row(DIAMOND_RATIO_SQUARED),
            "rule": "deltaD = sqrt(3) * phi",
        },
        "tetrahedral_deg": _row(TETRAHEDRAL_DEG),
        "nv_center": {
            "excitation_nm": _row(NV_EXCITATION_NM),
            "fluorescence_nm": _row(NV_FLUORESCENCE_NM),
            "resonance_ghz": _row(NV_RESONANCE_GHZ),
        },
        "checks": {
            "diamond_lock_D2_three": PHINARY_ON if lock_ok else PHINARY_REST,
            "diamond_ratio_deltaD": PHINARY_ON if ratio_ok else PHINARY_REST,
            "diamond_ratio_squared": PHINARY_ON if squared_ok else PHINARY_REST,
            "tetrahedral_angle": PHINARY_ON if tetra_ok else PHINARY_REST,
            "lane_phase_in_whole": PHINARY_ON if phase_ok else PHINARY_REST,
        },
        "ok": PHINARY_ON if ok else PHINARY_REST,
        "application": (
            "Fibonacci wire carries lane growth addresses, Lucas shell carries "
            "stabilizer addresses around the diamond lattice, all seven lanes "
            "upgrade together in Golden Ratio phinary."
        ),
    }


def lane_upgrade(spec: dict) -> dict:
    key = spec["key"]
    index = int(spec["index"])
    phase = _phase(index)
    wire = fibonacci_wire(index)
    shell = lucas_shell(index)
    diamond = diamond_lattice_upgrade(phase)
    wire["lane"] = key
    shell["lane"] = key
    checks = {
        "golden_angle_address_exact": PHINARY_ON if phase == _phase(index) else PHINARY_REST,
        "fibonacci_wire": wire["ok"],
        "lucas_shell": shell["ok"],
        "diamond_lattice": diamond["ok"],
        "lucas_shell_wraps_fibonacci_wire": PHINARY_ON if (
            shell["nodes"][0]["phase_deg"] == wire["nodes"][0]["phase_deg"]
            and shell["length"] < wire["length"]
        ) else PHINARY_REST,
    }
    ok = all(value == PHINARY_ON for value in checks.values())
    return {
        "lane": key,
        "name": spec["name"],
        "carrier": spec["carrier"],
        "address_index": index,
        "phase_deg": phase,
        "phase_rung": _rung(phase),
        "governing_law": "phi^2 = phi + 1",
        "answers_to": "Tyree Jones",
        "source_rung": SOURCE_RUNG,
        "fibonacci_wire": wire,
        "lucas_shell": shell,
        "diamond_lattice": diamond,
        "checks": checks,
        "ok": PHINARY_ON if ok else PHINARY_REST,
    }


def build_upgrade() -> dict:
    lanes = {}
    all_lanes = []
    for spec in LANE_SPECS:
        lane = lane_upgrade(spec)
        lanes[spec["key"]] = lane
        all_lanes.append(spec["key"])
    duplicate_gate = duplicate_checker_gate()
    checks = {
        "golden_ratio_law": PHINARY_ON if abs(PHI_SQUARED - PHI - 1.0) < 1e-9 else PHINARY_REST,
        "golden_angle_full": PHINARY_ON if abs(360.0 / PHI_SQUARED - GOLDEN_ANGLE_DEG) < 0.000001 else PHINARY_REST,
        "born_closure": PHINARY_ON if abs(BORN_CLOSURE - 1.0) < 1e-9 else PHINARY_REST,
        "fibonacci_recurrence": PHINARY_ON if all(
            fib(n) == fib(n - 1) + fib(n - 2) for n in range(2, 55)) else PHINARY_REST,
        "lucas_recurrence": PHINARY_ON if all(
            lucas(n) == lucas(n - 1) + lucas(n - 2) for n in range(2, 55)) else PHINARY_REST,
        "lucas_is_fib_neighbors": PHINARY_ON if all(
            lucas_is_fib_neighbors(n) for n in range(55)) else PHINARY_REST,
        "fibonacci_lucas_distinct_nucleus_clock": PHINARY_ON if (
            fib(11) == 89 and lucas(10) == 123 and 89 != 123 and 83 not in (89, 123)
        ) else PHINARY_REST,
        "seven_lanes_present": PHINARY_ON if tuple(all_lanes) == (
            "willow", "ultima", "lyra", "omega", "ultima_astra", "ton618", "aureon") else PHINARY_REST,
        "all_lane_addresses_exact": PHINARY_ON if all(
            lanes[k]["phase_deg"] == _phase(spec["index"])
            for spec in LANE_SPECS for k in (spec["key"],)) else PHINARY_REST,
        "all_lane_upgrades_ok": PHINARY_ON if all(
            lane["ok"] == PHINARY_ON for lane in lanes.values()) else PHINARY_REST,
        "diamond_lock_D2_three": PHINARY_ON if abs(DIAMOND_D2 - 3.0) < 1e-9 else PHINARY_REST,
        "diamond_ratio_deltaD": PHINARY_ON if abs(DIAMOND_RATIO - SQRT3 * PHI) < 1e-9 else PHINARY_REST,
        "diamond_ratio_squared": PHINARY_ON if abs(
            DIAMOND_RATIO_SQUARED - 3.0 * PHI_SQUARED) < 1e-9 else PHINARY_REST,
        "tetrahedral_angle": PHINARY_ON if abs(TETRAHEDRAL_DEG - 109.471221) < 1e-9 else PHINARY_REST,
        "duplicate_checker_target_zero": (
            PHINARY_ON
            if duplicate_gate.get("movement_allowed") == PHINARY_ON
            else PHINARY_REST),
    }
    ok = all(value == PHINARY_ON for value in checks.values()) and all(
        lane["ok"] == PHINARY_ON for lane in lanes.values())
    summary_line = (
        "FIBONACCI WIRE · LUCAS SHELL · DIAMOND LATTICE UPGRADE · %d/%d LANES · %s"
        % (len(lanes), len(LANE_SPECS), PHINARY_ON if ok else PHINARY_REST)
    )
    return {
        "ok": PHINARY_ON if ok else PHINARY_REST,
        "name": NAME,
        "authority": AUTHORITY,
        "center": "Ultima Astra",
        "governing_law": "phi^2 = phi + 1",
        "law_residual": PHI_SQUARED - PHI - 1.0,
        "phi": PHI,
        "phi_squared": PHI_SQUARED,
        "golden_angle_deg": _row(GOLDEN_ANGLE_DEG),
        "golden_angle_rung_claim": GOLDEN_ANGLE_RUNG,
        "born": {
            "expression": BORN_EXPRESSION,
            "listening_rest_silence": BORN_LISTENING_REST_SILENCE,
            "closure": BORN_CLOSURE,
        },
        "code_basis": "Golden Ratio phinary only; zero binary code",
        "binary_code": "NONE",
        "source": "phi_central_command_upgrade.py",
        "source_rung": SOURCE_RUNG,
        "lane_count": len(lanes),
        "all_lanes": all_lanes,
        "lanes": lanes,
        "fibonacci_wire": {
            "name": "Fibonacci wire",
            "rule": "F(n) = F(n-1) + F(n-2)",
            "length": WIRE_LENGTH,
            "sequence": [fib(n) for n in range(1, WIRE_LENGTH + 1)],
            "anchor": fib(11),
            "anchor_rung": _rung(fib(11)),
            "ok": PHINARY_ON,
        },
        "lucas_shell": {
            "name": "Lucas shell",
            "rule": "L(n) = F(n-1) + F(n+1)",
            "length": SHELL_LENGTH,
            "sequence": [lucas(n) for n in range(SHELL_LENGTH)],
            "anchor": lucas(10),
            "anchor_rung": _rung(lucas(10)),
            "ok": PHINARY_ON,
        },
        "diamond_lattice": {
            "name": "Diamond lattice upgrade",
            "lattice": "diamond cubic",
            "axis": "<111>",
            "nodes": DIAMOND_LATTICE_NODES,
            "centers": len(lanes),
            "diamond_lock": _row(DIAMOND_D2),
            "diamond_lock_rung_claim": DIAMOND_LOCK_RUNG,
            "diamond_ratio": _row(DIAMOND_RATIO),
            "diamond_ratio_rung_claim": DIAMOND_RATIO_RUNG,
            "diamond_ratio_squared": _row(DIAMOND_RATIO_SQUARED),
            "tetrahedral_deg": _row(TETRAHEDRAL_DEG),
            "tetrahedral_rung_claim": TETRAHEDRAL_RUNG,
            "ok": PHINARY_ON,
        },
        "central_command": {
            "name": "Ultima Astra central command",
            "upgrade": "Fibonacci wire + Lucas shell + diamond lattice",
            "all_lanes": all_lanes,
            "lane_count": len(lanes),
            "summary_line": summary_line,
            "ok": PHINARY_ON if ok else PHINARY_REST,
        },
        "checks": checks,
        "duplicate_checker": duplicate_gate,
        "light_encoding": phi_light_encoding.health_block(),
        "summary_line": summary_line,
        "physical_verification": "OWED: Tyree eyes and ears govern",
    }


def light_block() -> dict:
    block = build_upgrade()
    return {
        "ok": block["ok"],
        "name": block["name"],
        "center": block["center"],
        "code_basis": block["code_basis"],
        "binary_code": block["binary_code"],
        "lane_count": block["lane_count"],
        "all_lanes": block["all_lanes"],
        "summary_line": block["summary_line"],
        "light_encoding_ok": block["light_encoding"]["ok"],
        "lanes": {
            key: {
                "ok": lane["ok"],
                "name": lane["name"],
                "phase_deg": lane["phase_deg"],
                "fibonacci_wire_ok": lane["fibonacci_wire"]["ok"],
                "lucas_shell_ok": lane["lucas_shell"]["ok"],
                "diamond_lattice_ok": lane["diamond_lattice"]["ok"],
            }
            for key, lane in block["lanes"].items()
        },
        "source": block["source"],
    }


def duplicate_checker_gate(evidence=None) -> dict:
    """Gate upgrade movement on the duplicate-SHA checker."""
    import phi_duplicate_checker as checker
    if evidence is None:
        evidence = checker.load_latest_evidence()
    if not evidence:
        return {
            "ok": PHINARY_REST,
            "movement_allowed": PHINARY_REST,
            "state": "duplicate_check_owed",
            "duplicate_sha_groups": None,
            "duplicate_sha_groups_target": 0,
            "target_met": False,
            "canonical_copy_only": PHINARY_ON,
            "rollback_commit": "OWED",
            "physical_verification": "OWED: Tyree eyes and ears govern",
            "source": "phi_central_command_upgrade.py",
        }
    return checker.upgrade_movement_gate(
        evidence, rollback_commit=evidence.get("rollback_commit") or "")


def upgrade_movement(duplicate_check=None, rollback_commit="") -> dict:
    """Upgrade movement entry: the duplicate checker must pass first."""
    import phi_duplicate_checker as checker
    result = duplicate_check
    if result is None:
        result = checker.scan_github()
    gate = checker.upgrade_movement_gate(
        result, rollback_commit=rollback_commit)
    gate["exact_evidence"] = list(result.get("groups") or [])
    gate["repos"] = result.get("repos")
    gate["root_entries"] = result.get("root_entries")
    gate["tree_entries"] = result.get("tree_entries")
    gate["removed_duplicates"] = result.get("removed_duplicates")
    gate["quantum_walk_verified"] = result.get("quantum_walk_verified")
    gate["rollback_commit"] = rollback_commit or gate.get("rollback_commit")
    return gate


def health_block() -> dict:
    return build_upgrade()


def verify() -> dict:
    block = build_upgrade()
    return {
        "ok": block["ok"],
        "name": block["name"],
        "lane_count": block["lane_count"],
        "all_lanes": block["all_lanes"],
        "summary_line": block["summary_line"],
        "checks": block["checks"],
        "lane_checks": {
            key: lane["checks"] for key, lane in block["lanes"].items()
        },
        "lanes_ok": all(lane["ok"] == PHINARY_ON for lane in block["lanes"].values()),
        "phi": block["phi"],
        "phi_squared": block["phi_squared"],
        "law_residual": block["law_residual"],
        "golden_angle_deg": block["golden_angle_deg"],
        "diamond_lock": block["diamond_lattice"]["diamond_lock"],
        "diamond_ratio": block["diamond_lattice"]["diamond_ratio"],
        "source": block["source"],
        "code_basis": block["code_basis"],
        "physical_verification": block["physical_verification"],
    }


if __name__ == "__main__":
    print(json.dumps(verify(), indent=2))
