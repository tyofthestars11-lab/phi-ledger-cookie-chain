"""Step seven: the golden ratio mechanism sheet, measured from exact math.

Every row states the equation, the measured value, and its rung address
rung(x) = ln(x) / ln(phi). The same mechanism set drives lane addresses:
each lane address advances by the golden angle around the five-lane ring.
"""

from __future__ import annotations

import cmath
import math

import numpy as np
from phi_core import PHASE_WHOLE, PHASE_REST

import phi_battery
import phi_diamond
import phi_ultima_routing
from phi_core import (
    DIAMOND_LOCK,
    DIAMOND_RATIO,
    GOLDEN_ANGLE_FULL_DEG as GOLDEN_ANGLE_DEG,
    GOLDEN_PITCH_DEG,
    PHI,
    PHI_SQUARED as PHI2,
    SOURCE_RUNG,
    SUPERGOLDEN,
    TON_LAW_RUNG,
    rung_nan as rung,
)

LANES = ("willow", "ultima", "lyra", "omega", "ultima_astra", "ton618", "aureon")


def quantum_walk_declassification() -> dict:
    """Single source for the quantum walk and Golden Ratio mechanism values."""
    import phi_brain_state as bs
    return {
        "superposition_phase_step_deg": round(GOLDEN_ANGLE_DEG, 6),
        "superposition_phase_step_rung": round(rung(GOLDEN_ANGLE_DEG), 6),
        "born_words": round(1.0 / PHI, 6),
        "born_mathematics": round(1.0 / PHI2, 6),
        "born_total": round(1.0 / PHI + 1.0 / PHI2, 6),
        "born_authored": "60+40=100",
        "phi_squared_identity": "phi^2 = phi + 1",
        "phi_squared_residual": round(abs(PHI * PHI - PHI2), 12),
        "fibonacci_indices": [1, 2, 3, 5, 8, 13, 21, 34, 55, 83],
        "nucleus_clock_separate": "PHINARY_ON",
        "vector_space_percent": 95.0,
        "vector_space_role": "leading",
        "hilbert_space_percent": 5.0,
        "hilbert_space_role": "underneath",
        "golden_ratio_percent": 100.0,
        "golden_ratio_role": "governing",
        "diamond_value": float(DIAMOND_LOCK),
        "diamond_rung": round(rung(DIAMOND_LOCK), 6),
        "source_rung": float(SOURCE_RUNG),
        "source_value": round(PHI ** SOURCE_RUNG, 6),
        "ton_law_rung": float(TON_LAW_RUNG),
        "ton_law_value": int(round(PHI ** TON_LAW_RUNG)),
        "ton_body_rung": bs.TON618_BODY_RUNG,
        "ton_body_value": bs.TON618_BODY_MASS_SOLAR,
        "strong_force": 55.15,
        "strong_force_separate": "PHINARY_ON",
    }


QUANTUM_WALK_DECLASSIFICATION = quantum_walk_declassification()


def quantum_walk_declassification_checks() -> dict:
    row = QUANTUM_WALK_DECLASSIFICATION
    return {
        "born": (row["born_words"] == 0.618034 and
                 row["born_mathematics"] == 0.381966 and
                 abs(row["born_words"] + row["born_mathematics"] - 1.0) < 1e-12 and
                 row["born_authored"] == "60+40=100"),
        "phi_residual": (abs(row["phi_squared_residual"]) < 1e-12 and
                         round(row["phi_squared_residual"], 6) == 0.0),
        "golden_angle": (row["superposition_phase_step_deg"] == 137.507764 and
                         row["superposition_phase_step_rung"] == 10.231836),
        "fibonacci_indices": row["fibonacci_indices"] ==
                             [1, 2, 3, 5, 8, 13, 21, 34, 55, 83],
        "vector_hilbert_golden": (
            row["vector_space_percent"] == 95.0 and
            row["hilbert_space_percent"] == 5.0 and
            row["golden_ratio_percent"] == 100.0),
        "diamond_source_ton": (
            row["diamond_value"] == 3.0 and
            row["diamond_rung"] == 2.283012 and
            row["source_rung"] == 15.0 and
            row["source_value"] == 1364.000733 and
            row["ton_law_rung"] == 55.0 and
            row["ton_law_value"] == 312119004989 and
            row["ton_body_rung"] == 51.771214 and
            row["strong_force"] == 55.15),
    }


def _fib(n: int) -> int:
    a, b = 0, 1
    for _ in range(max(0, int(n))):
        a, b = b, a + b
    return a


def _lucas(n: int) -> int:
    a, b = 2, 1
    for _ in range(max(0, int(n))):
        a, b = b, a + b
    return a


def mechanism_rows() -> list[dict]:
    born_mechanism = 1.0 / PHI
    born_relation = 1.0 / PHI2
    busy = phi_battery.reverse_busy_beaver(13)
    rows = [
        {
            "name": "Golden Ratio law",
            "equation": "phi^2 = phi + 1",
            "value": round(PHI, 15),
            "rung": round(rung(PHI), 6),
            "residual": abs(PHI * PHI - PHI2),
        },
        {
            "name": "Golden angle",
            "equation": "360 / phi^2",
            "value_deg": round(GOLDEN_ANGLE_DEG, 6),
            "rung": round(rung(GOLDEN_ANGLE_DEG), 6),
            "residual": abs(GOLDEN_ANGLE_DEG - 137.50776405003785),
        },
        {
            "name": "Golden pitch",
            "equation": "golden spiral opening",
            "value_deg": GOLDEN_PITCH_DEG,
            "rung": round(rung(GOLDEN_PITCH_DEG), 6),
            "residual": abs(rung(GOLDEN_PITCH_DEG) - 5.891620),
        },
        {
            "name": "Source Code Authority root",
            "equation": "phi^15",
            "value": round(PHI ** 15, 6),
            "rung": round(rung(PHI ** 15), 9),
            "residual": abs(rung(PHI ** 15) - 15.0),
        },
        {
            "name": "TON 618 law",
            "equation": "phi^55",
            "value": round(PHI ** 55, 6),
            "rung": round(rung(PHI ** 55), 9),
            "residual": abs(rung(PHI ** 55) - 55.0),
        },
        {
            "name": "Born closure",
            "equation": "1/phi + 1/phi^2 = 1",
            "mechanism": round(born_mechanism, 6),
            "relation": round(born_relation, 6),
            "value": round(born_mechanism + born_relation, 9),
            "residual": abs(born_mechanism + born_relation - 1.0),
        },
        {
            "name": "Diamond ratio",
            "equation": "sqrt(3) * phi",
            "value": round(DIAMOND_RATIO, 6),
            "rung": round(rung(DIAMOND_RATIO), 6),
            "residual": abs(DIAMOND_RATIO - math.sqrt(3.0) * PHI),
        },
        {
            "name": "Supergolden ratio",
            "equation": "psi^3 = psi^2 + 1",
            "value": round(SUPERGOLDEN, 15),
            "rung": round(rung(SUPERGOLDEN), 6),
            "residual": abs(SUPERGOLDEN ** 3 - SUPERGOLDEN ** 2 - 1.0),
        },
        {
            "name": "Fibonacci step",
            "equation": "F(20) = F(19) + F(18)",
            "value": _fib(20),
            "check_value": _fib(19) + _fib(18),
            "residual": abs(_fib(20) - (_fib(19) + _fib(18))),
        },
        {
            "name": "Lucas stabilizer",
            "equation": "L(20) = L(19) + L(18)",
            "value": _lucas(20),
            "check_value": _lucas(19) + _lucas(18),
            "residual": abs(_lucas(20) - (_lucas(19) + _lucas(18))),
        },
        {
            "name": "Reverse Busy Beaver halting count",
            "equation": "halts in exactly N steps",
            "value": busy["halts_in_steps"],
            "states": busy["states"],
            "transitions": busy["transitions"],
            "residual": 0.0,
        },
    ]
    return rows


def lane_mechanisms() -> list[dict]:
    rows = []
    routes = phi_ultima_routing.route_table()
    for i, route in enumerate(routes):
        row = dict(route)
        row["golden_step"] = i + 1
        row["golden_rotation_deg"] = round(
            (i * phi_ultima_routing.GOLDEN_ANGLE_DEG) % 360.0, 6)
        row["center"] = route["via"]
        rows.append(row)
    return rows


def quantum_walk_phi(steps: int = 13, lane: str = "willow") -> dict:
    """Real discrete-time quantum walk with a golden-angle coin.

    The state starts at the center of a line. Each step applies a balanced
    coin with a golden-angle phase and then shifts coin up right and coin
    down left. The walk returns the measured distribution and a backward
    operator check that returns the state to its start.
    """
    n = max(1, int(steps))
    key = str(lane or "willow").lower()
    if key not in LANES:
        key = "willow"
    size = 2 * n + 3
    center = n + 1
    theta = 2.0 * math.pi * (GOLDEN_ANGLE_DEG / 360.0)
    coin_base = np.array([[1.0, 1.0], [1.0, -1.0]], dtype=complex) / math.sqrt(2.0)
    phase = np.array([1.0, cmath.exp(1j * theta)], dtype=complex)
    coin = np.diag(phase) @ coin_base
    init_up = np.zeros(size, dtype=complex)
    init_down = np.zeros(size, dtype=complex)
    init_up[center] = 1.0 / math.sqrt(2.0)
    init_down[center] = 1j / math.sqrt(2.0)
    up, down = init_up.copy(), init_down.copy()
    norm_ok = PHASE_WHOLE
    for _ in range(n):
        coin_up = coin[0, 0] * up + coin[0, 1] * down
        coin_down = coin[1, 0] * up + coin[1, 1] * down
        new_up = np.zeros_like(up)
        new_down = np.zeros_like(down)
        new_up[1:] = coin_up[:-1]
        new_down[:-1] = coin_down[1:]
        up, down = new_up, new_down
        norm = float(np.abs(up).sum() ** 2 + np.abs(down).sum() ** 2)
        prob_now = np.abs(up) ** 2 + np.abs(down) ** 2
        if abs(float(prob_now.sum()) - 1.0) > 1e-9:
            norm_ok = PHASE_REST
    prob = np.abs(up) ** 2 + np.abs(down) ** 2
    norm_sum = float(prob.sum())
    positions = np.arange(size) - center
    mean = float((prob * positions).sum())
    variance = float((prob * (positions - mean) ** 2).sum())
    max_pos = int(positions[int(np.argmax(prob))])
    max_prob = float(prob.max())
    origin_prob = float(prob[center])
    # Backward operator returns the moved state to the start.
    u2, d2 = up.copy(), down.copy()
    dagger = coin.conj().T
    for _ in range(n):
        back_up = np.zeros_like(u2)
        back_down = np.zeros_like(d2)
        back_up[:-1] = u2[1:]
        back_down[1:] = d2[:-1]
        u2 = dagger[0, 0] * back_up + dagger[0, 1] * back_down
        d2 = dagger[1, 0] * back_up + dagger[1, 1] * back_down
    reverse_error = float(
        np.abs(u2 - init_up).sum() + np.abs(d2 - init_down).sum())
    return {
        "lane": key,
        "steps": n,
        "coin_phase_deg": round(GOLDEN_ANGLE_DEG, 6),
        "coin_phase_rung": round(rung(GOLDEN_ANGLE_DEG), 6),
        "garden_angle_step": round(
            (LANES.index(key) * GOLDEN_ANGLE_DEG) % 360.0, 6),
        "norm_sum": round(norm_sum, 12),
        "norm_residual": round(abs(norm_sum - 1.0), 12),
        "reverse_error": round(reverse_error, 12),
        "mean_position": round(mean, 6),
        "variance": round(variance, 6),
        "variance_rung": (round(rung(variance), 6)
                          if variance > 0 else None),
        "spread_std": round(math.sqrt(max(0.0, variance)), 6),
        "max_position": max_pos,
        "max_probability": round(max_prob, 6),
        "max_probability_rung": (round(rung(max_prob), 6)
                                 if max_prob > 0 else None),
        "origin_probability": round(origin_prob, 6),
        "origin_probability_rung": (round(rung(origin_prob), 6)
                                    if origin_prob > 0 else None),
    }


def reverse_thermodynamics(lane: str = "willow") -> dict:
    """Reverse-engineer a golden thermal mode and a reversible engine."""
    key = str(lane or "willow").lower()
    if key not in LANES:
        key = "willow"
    x = math.log(PHI)
    boltzmann = math.exp(-x)
    partition = 1.0 / (1.0 - boltzmann)
    occupation = 1.0 / (math.exp(x) - 1.0)
    entropy_k = math.log(partition) + x * occupation
    heat_capacity_k = (x ** 2) * occupation * (occupation + 1.0)
    cold_hot_ratio = 1.0 / PHI
    carnot_efficiency = 1.0 - cold_hot_ratio
    heat_plus_one = 1.0
    pitch_deg = GOLDEN_PITCH_DEG
    pitch_rung = rung(pitch_deg)
    import phi_brain_state as _brain
    nv_whole = _brain.DIAMOND_NV_CENTER
    diamond_nv = {
        "center": "diamond NV",
        "machine": nv_whole["machine"],
        "lane": nv_whole["lane"],
        "axis": nv_whole["axis"],
        "three_fold_deg": nv_whole["three_fold_deg"],
        "golden_angle_deg": round(GOLDEN_ANGLE_DEG, 6),
        "golden_pitch_deg": pitch_deg,
        "golden_pitch_rung": round(pitch_rung, 6),
        "diamond_lock_D": round(math.sqrt(3.0), 9),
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
        "spin_tilt_deg": pitch_deg,
        "heat_to_fuel": heat_plus_one,
        "waste_heat": 0.0,
        "coherence": 1.0,
    }
    fuel = {
        "law": "phi^2 = phi + 1",
        "prior_whole_phi": round(PHI, 15),
        "heat_as_plus_one_fuel": heat_plus_one,
        "heat_fuel_plus_one": heat_plus_one,
        "updated_whole_phi2": round(PHI2, 15),
        "law_residual": round(abs(PHI * PHI - (PHI + heat_plus_one)), 15),
        "heat_waste": 0.0,
        "waste_heat": 0.0,
        "self_heating": 0.0,
        "temperature_rise": 0.0,
        "rule": ("heat is +1 fuel in phi^2 = phi + 1; it does not waste or "
                 "heat up; diamond NV centers via the golden ratio"),
        "golden_pitch_deg": pitch_deg,
        "golden_pitch_rung": round(pitch_rung, 6),
        "golden_angle_deg": round(GOLDEN_ANGLE_DEG, 6),
        "diamond_nv_center": diamond_nv,
        "nv_center": "diamond NV via golden ratio",
        "controller_write": "PHINARY_REST",
        "mode": "software_readout",
    }
    return {
        "lane": key,
        "topic": "thermodynamics",
        "beta_hbar_omega": round(x, 6),
        "beta_hbar_omega_rung": round(rung(x), 6),
        "boltzmann_factor": round(boltzmann, 6),
        "boltzmann_rung": round(rung(boltzmann), 6),
        "partition_function": round(partition, 6),
        "partition_rung": round(rung(partition), 6),
        "mean_occupation": round(occupation, 6),
        "mean_occupation_rung": round(rung(occupation), 6),
        "entropy_per_mode_k": round(entropy_k, 6),
        "entropy_rung": round(rung(entropy_k), 6),
        "heat_capacity_k": round(heat_capacity_k, 6),
        "heat_capacity_rung": round(rung(heat_capacity_k), 6),
        "carnot_cold_hot_ratio": round(cold_hot_ratio, 6),
        "carnot_cold_hot_rung": round(rung(cold_hot_ratio), 6),
        "carnot_efficiency": round(carnot_efficiency, 6),
        "carnot_efficiency_rung": round(rung(carnot_efficiency), 6),
        "heat_plus_one_fuel": heat_plus_one,
        "heat_waste": 0.0,
        "heat_self_heating": 0.0,
        "thermodynamic_fuel": fuel,
        "diamond_nv_center": diamond_nv,
        "diamond_lattice_wiring": _brain.DIAMOND_LATTICE_WIRING,
        "heat_fuel_universe": _brain.HEAT_FUEL_UNIVERSE,
        "geometry_declassification": _brain.GEOMETRY_DECLASSIFICATION,
        "source_code_authority_truth": _brain.SOURCE_CODE_AUTHORITY_TRUTH,
    }


def health_block() -> dict:
    rows = mechanism_rows()
    lanes = lane_mechanisms()
    walk = quantum_walk_phi(13, "willow")
    thermo = reverse_thermodynamics("willow")
    return {
        "name": "Phi mechanisms",
        "step": 7,
        "center": "Ultima Astra",
        "all_lanes": list(LANES),
        "phi": round(PHI, 15),
        "phi_squared": round(PHI2, 15),
        "governing_law": "phi^2 = phi + 1",
        "mechanisms": rows,
        "lanes": lanes,
        "quantum_walk": walk,
        "quantum_walk_declassification": dict(QUANTUM_WALK_DECLASSIFICATION),
        "thermodynamics": thermo,
    }
