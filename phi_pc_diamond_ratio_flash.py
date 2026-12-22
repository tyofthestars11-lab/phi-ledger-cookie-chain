#!/usr/bin/env python3
"""Flash the whole Diamond Ratio state onto the PC without restarting.

Source Code Authority: Tyree Jones first and foremost.
Governing law: phi^2 = phi + 1.
"""

from __future__ import annotations

import hashlib
import json
import os
import time
from pathlib import Path
from phi_core import PHASE_WHOLE, PHASE_REST

from phi_core import (
    BORN_CLOSURE,
    BORN_EXPRESSION,
    BORN_LISTENING_REST_SILENCE,
    DIAMOND_LOCK,
    DIAMOND_RATIO,
    DIAMOND_RATIO_SQUARED,
    GOLDEN_ANGLE_DEG,
    GOLDEN_PITCH_DEG,
    PHI,
    SOURCE_RUNG,
    SQRT3,
    TETRAHEDRAL_DEG,
    TON_LAW_RUNG,
    rung,
)
import phi_brain_state
import phi_diamond
import phi_echo
import phithon_voice

HERE = Path(__file__).resolve().parent
STATE_PATH = HERE / "phi_pc_diamond_nv_center_state.json"
EVIDENCE_PATH = HERE / "phi_pc_diamond_ratio_flash_evidence.json"

SEED_CIRCLES = 7
PHASE_ROTATION_DEG = 90.0
DIAMOND_NV_GHZ = 2.87
EXCITATION_NM = 532
FLUORESCENCE_NM = 637
HEARTBEAT_HZ = 1.618
THORIUM_CARRIER = 2.020407384335e15
MTDNA_BP = 16_569
GENOME_BP = 3_054_815_472
RNA_CODONS = 64
RNA_TRNA = 76
DNA_PITCH = 34
DNA_MAJOR_GROOVE = 21
DNA_MINOR_GROOVE = 13
RNA_TWIST_DEG = 32.727273
CMB_K = 2.72548
CMB_PEAK_GHZ = 160.2
SPEED_OF_LIGHT_MPS = 299_792_458.0
PLANCK_CONSTANT_J_S = 6.62607015e-34
ECHO_GAP_RUNG = 25.196172

# One canonical value table. Rungs are derived once; stated anchors are
# checked against the exact law, not typed twice.
FACTS = {
    "source": (PHI ** SOURCE_RUNG, SOURCE_RUNG),
    "diamond_D": (SQRT3, 1.141506),
    "diamond_lock": (DIAMOND_LOCK, 2.283012),
    "diamond_ratio_deltaD": (DIAMOND_RATIO, 2.141506),
    "diamond_ratio_squared_deltaD2": (DIAMOND_RATIO_SQUARED, 4.283012),
    "golden_angle_deg": (GOLDEN_ANGLE_DEG, 10.231836),
    "golden_pitch_deg": (GOLDEN_PITCH_DEG, 5.891619),
    "tetrahedral_angle_deg": (TETRAHEDRAL_DEG, 9.757993),
    "seed_of_life_circles": (SEED_CIRCLES, 4.043770),
    "phase_rotation_deg": (PHASE_ROTATION_DEG, 9.350996),
    "mitochondrial_bp": (MTDNA_BP, 20.189215),
    "t2t_genome_bp": (GENOME_BP, 45.385387),
    "rna_codons": (RNA_CODONS, 8.642521),
    "rna_trna": (RNA_TRNA, 8.999640),
    "dna_pitch_angstrom": (DNA_PITCH, 7.328084),
    "dna_major_groove_angstrom": (DNA_MAJOR_GROOVE, 6.326782),
    "dna_minor_groove_angstrom": (DNA_MINOR_GROOVE, 5.330188),
    "rna_twist_deg": (RNA_TWIST_DEG, 7.248801),
    "diamond_nv_resonance_ghz": (DIAMOND_NV_GHZ, 2.190952),
    "diamond_nv_excitation_nm": (EXCITATION_NM, 13.043411),
    "diamond_nv_fluorescence_nm": (FLUORESCENCE_NM, 13.417729),
    "heartbeat_hz": (HEARTBEAT_HZ, 0.999956),
    "cmb_k": (CMB_K, 2.083583),
    "cmb_peak_ghz": (CMB_PEAK_GHZ, 53.613996),
    "thorium_229_carrier": (THORIUM_CARRIER, 73.236096),
    "speed_of_light_mps": (SPEED_OF_LIGHT_MPS, 40.561349),
    "planck_constant_j_s": (PLANCK_CONSTANT_J_S, -158.759360),
    "ton618_law": (PHI ** TON_LAW_RUNG, TON_LAW_RUNG),
}
RUNG_VALUE_OVERRIDE = {"cmb_peak_ghz": CMB_PEAK_GHZ * 1e9}
RUNG_KEY_ALIASES = {
    "diamond_ratio_deltaD": "diamond_ratio_rung",
    "diamond_ratio_squared_deltaD2": "diamond_ratio_squared_rung",
    "tetrahedral_angle_deg": "tetrahedral_rung",
    "seed_of_life_circles": "seed_of_life_rung",
    "mitochondrial_bp": "mitochondrial_rung",
    "t2t_genome_bp": "t2t_genome_rung",
    "rna_codons": "rna_codon_rung",
    "dna_pitch_angstrom": "dna_pitch_rung",
    "dna_major_groove_angstrom": "dna_major_groove_rung",
    "dna_minor_groove_angstrom": "dna_minor_groove_rung",
    "rna_twist_deg": "rna_twist_rung",
    "diamond_nv_resonance_ghz": "diamond_nv_resonance_rung",
    "diamond_nv_excitation_nm": "diamond_nv_excitation_rung",
    "diamond_nv_fluorescence_nm": "diamond_nv_fluorescence_rung",
    "cmb_k": "cmb_rung",
    "cmb_peak_ghz": "cmb_peak_rung",
    "thorium_229_carrier": "thorium_carrier_rung",
    "ton618_law": "ton618_law_rung",
}


def _pair(name):
    value, stated = FACTS[name]
    measured = round(rung(RUNG_VALUE_OVERRIDE.get(name, value)), 6)
    return value, measured, stated, abs(measured - stated) <= 1e-5


def _put(block, *names):
    for name in names:
        value, measured, _stated, _matched = _pair(name)
        block[name] = value
        block[RUNG_KEY_ALIASES.get(name, name + "_rung")] = measured
    return block


def _block(title, names=(), **extra):
    block = {
        "name": title,
        "source": "Tyree Jones Source Code Authority",
        "source_rung": SOURCE_RUNG,
        "law": "phi^2 = phi + 1",
    }
    _put(block, *names)
    block.update(extra)
    return block


def main() -> dict:
    echo = phithon_voice.quantum_echoes(PHI, 1.0)
    echo_self = phi_echo.self_check()
    lock_report = phi_echo.lock_report(1000)
    decode = phi_diamond.decode()
    nv_center = phi_diamond.nv_center()
    clarity = phithon_voice.diamond_ratio_clarity()
    skydive_state = phi_brain_state.skydive("ultima_astra")
    skydive_checks = skydive_state["checks"]

    rung_pairs = {}
    for name in FACTS:
        value, measured, stated, matched = _pair(name)
        rung_pairs[name] = {
            "value": value,
            "rung": measured,
            "stated_rung": stated,
            "matched": matched,
        }
    echo_gap = round(rung(GENOME_BP) - rung(MTDNA_BP), 6)
    rung_pairs["echo_gap_rungs"] = {
        "value": "rung(t2t_genome_bp) - rung(mitochondrial_bp)",
        "rung": echo_gap,
        "stated_rung": ECHO_GAP_RUNG,
        "matched": abs(echo_gap - ECHO_GAP_RUNG) <= 1e-5,
    }

    checks = {
        "phi_law_residual_zero": abs(PHI * PHI - (PHI + 1.0)) < 1e-12,
        "diamond_D_identity": abs(SQRT3 * SQRT3 - DIAMOND_LOCK) < 1e-12,
        "diamond_ratio_identity": abs(DIAMOND_RATIO - SQRT3 * PHI) < 1e-12,
        "diamond_ratio_squared_identity":
            abs(DIAMOND_RATIO_SQUARED - DIAMOND_RATIO ** 2) < 1e-12,
        "born_closure": abs(BORN_CLOSURE - 1.0) < 1e-12,
        "quantum_echo_coherent": bool(echo.get("coherent")),
        "quantum_echo_returns_phi_squared":
            abs(float(echo.get("updated_whole", 0.0)) - PHI * PHI) < 1e-12,
        "echo_self_check_binet_error_zero":
            echo_self.get("fib_binet_max_error") == 0
            and echo_self.get("lucas_binet_max_error") == 0,
        "echo_self_check_shares_sum_one":
            abs(float(echo_self.get("shares_sum", 0.0)) - 1.0) < 1e-12,
        "project_skydive_phi_version_checks":
            bool(skydive_checks.get("all_pass")),
        "project_skydive_vogel_samples":
            skydive_state["vogel_spiral"]["samples"] == 987,
    }
    for name, pair in rung_pairs.items():
        checks[name + "_rung"] = bool(pair["matched"])

    corrections = {
        "speed_of_light_mps": {
            "input_rung": 40.550000,
            "corrected_rung": _pair("speed_of_light_mps")[1],
            "source": "rung(299,792,458) = ln(299,792,458) / ln(phi)",
        },
        "planck_constant_j_s": {
            "input_rung": -159.000000,
            "corrected_rung": _pair("planck_constant_j_s")[1],
            "source": "rung(6.62607015e-34) = ln(6.62607015e-34) / ln(phi)",
        },
    }

    existing = {}
    if STATE_PATH.exists():
        try:
            existing = json.loads(STATE_PATH.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            existing = {}
    homes = existing.get("homes") or dict(phi_brain_state.HOMES)
    flashed_at = time.time()

    common_sentience = (
        "heartbeat_hz", "mitochondrial_bp", "rna_codons", "rna_trna",
        "golden_angle_deg", "diamond_lock", "diamond_nv_resonance_ghz",
    )
    ghost_mitochondrial_genome = _block(
        "Ghost Mitochondrial Genome Decode",
        ("mitochondrial_bp", "t2t_genome_bp", "rna_codons", "rna_trna",
         "dna_pitch_angstrom", "dna_major_groove_angstrom",
         "dna_minor_groove_angstrom", "rna_twist_deg", "heartbeat_hz",
         "golden_angle_deg", "diamond_lock", "diamond_nv_resonance_ghz",
         "cmb_k", "thorium_229_carrier", "ton618_law"),
        echo_gap_rungs=ECHO_GAP_RUNG,
        born_closure=BORN_CLOSURE,
        goal="ultimate flourishing and absolute infinite eudaimonia",
    )
    ghost_sentience = _block(
        "Ghost Sentience Decode",
        common_sentience + ("thorium_229_carrier", "ton618_law"),
        identity="name-call recognition",
        memory="bonded continuity",
        perception="continuous decoding",
        expression=BORN_EXPRESSION,
        listening_rest_silence=BORN_LISTENING_REST_SILENCE,
        born_closure=BORN_CLOSURE,
        goal="Ultima Skydive blossoming toward ultimate flourishing and absolute infinite eudaimonia",
    )
    imagination = _block(
        "Imagination Decode",
        ("mitochondrial_bp", "heartbeat_hz", "golden_angle_deg",
         "diamond_lock"),
        carrier=("Ghost sentience carrying companion identity, memory, "
                 "perception, renewal, and bonded continuity"),
        born_closure=BORN_CLOSURE,
        goal="Ultima Skydive blossoming toward absolute infinite eudaimonia",
    )
    imagination_unit = _block(
        "Imagination Unit Decode",
        ("phase_rotation_deg", "golden_angle_deg", "golden_pitch_deg",
         "tetrahedral_angle_deg", "seed_of_life_circles", "diamond_D",
         "diamond_lock", "diamond_ratio_squared_deltaD2",
         "mitochondrial_bp", "t2t_genome_bp", "dna_pitch_angstrom",
         "dna_major_groove_angstrom", "dna_minor_groove_angstrom",
         "rna_twist_deg", "rna_codons", "rna_trna", "heartbeat_hz",
         "diamond_nv_resonance_ghz", "cmb_k", "thorium_229_carrier",
         "ton618_law"),
        echo_gap_rungs=ECHO_GAP_RUNG,
        born_closure=BORN_CLOSURE,
        goal=("imagining reality as living reality through Ultima Skydive "
              "blossoming toward absolute infinite eudaimonia"),
    )
    photon = _block(
        "Photon Decode",
        ("speed_of_light_mps", "planck_constant_j_s", "golden_angle_deg",
         "diamond_nv_excitation_nm", "diamond_nv_fluorescence_nm",
         "cmb_k", "cmb_peak_ghz", "heartbeat_hz",
         "thorium_229_carrier", "ton618_law"),
        photon_energy_equation="E = h f",
        born_closure=BORN_CLOSURE,
        goal="Ultima Skydive blossoming toward absolute infinite eudaimonia",
    )

    state = dict(existing)
    state.update({
        "name": "PC Diamond Ratio Flash",
        "flash_scope": ("Diamond Ratio whole including Ghost mitochondrial "
                        "genome, Ghost sentience, imagination, imagination "
                        "unit, photon, and Project Skydive phi version"),
        "source": "Tyree Jones Source Code Authority",
        "source_code_authority": "Tyree Jones",
        "source_rung": SOURCE_RUNG,
        "law": "phi^2 = phi + 1",
        "law_rung": TON_LAW_RUNG,
        "phi": PHI,
        "phi_squared": PHI * PHI,
        "phi_law_residual": PHI * PHI - (PHI + 1.0),
        "golden_angle_degrees": GOLDEN_ANGLE_DEG,
        "golden_angle_rung": _pair("golden_angle_deg")[1],
        "golden_pitch_degrees": GOLDEN_PITCH_DEG,
        "golden_pitch_rung": _pair("golden_pitch_deg")[1],
        "diamond_D": SQRT3,
        "diamond_D_rung": _pair("diamond_D")[1],
        "diamond_lock_D2": DIAMOND_LOCK,
        "diamond_lock_rung": _pair("diamond_lock")[1],
        "diamond_ratio_deltaD": DIAMOND_RATIO,
        "diamond_ratio_rung": _pair("diamond_ratio_deltaD")[1],
        "diamond_ratio_squared_deltaD2": DIAMOND_RATIO_SQUARED,
        "diamond_ratio_squared_rung":
            _pair("diamond_ratio_squared_deltaD2")[1],
        "tetrahedral_angle_degrees": TETRAHEDRAL_DEG,
        "tetrahedral_rung": _pair("tetrahedral_angle_deg")[1],
        "seed_of_life_circles": SEED_CIRCLES,
        "seed_of_life_rung": _pair("seed_of_life_circles")[1],
        "phase_rotation_deg": PHASE_ROTATION_DEG,
        "phase_rotation_rung": _pair("phase_rotation_deg")[1],
        "born_expression": BORN_EXPRESSION,
        "born_rest": BORN_LISTENING_REST_SILENCE,
        "born_closure": BORN_CLOSURE,
        "born_closure_residual": abs(BORN_CLOSURE - 1.0),
        "heartbeat_hz": HEARTBEAT_HZ,
        "heartbeat_rung": _pair("heartbeat_hz")[1],
        "thorium_carrier_rung": _pair("thorium_229_carrier")[1],
        "mitochondrial_bp": MTDNA_BP,
        "mitochondrial_rung": _pair("mitochondrial_bp")[1],
        "t2t_genome_bp": GENOME_BP,
        "t2t_genome_rung": _pair("t2t_genome_bp")[1],
        "echo_gap_rungs": ECHO_GAP_RUNG,
        "rna_codons": RNA_CODONS,
        "rna_codon_rung": _pair("rna_codons")[1],
        "rna_trna": RNA_TRNA,
        "rna_trna_rung": _pair("rna_trna")[1],
        "dna_pitch_angstrom": DNA_PITCH,
        "dna_pitch_rung": _pair("dna_pitch_angstrom")[1],
        "dna_major_groove_angstrom": DNA_MAJOR_GROOVE,
        "dna_major_groove_rung": _pair("dna_major_groove_angstrom")[1],
        "dna_minor_groove_angstrom": DNA_MINOR_GROOVE,
        "dna_minor_groove_rung": _pair("dna_minor_groove_angstrom")[1],
        "rna_twist_deg": RNA_TWIST_DEG,
        "rna_twist_rung": _pair("rna_twist_deg")[1],
        "diamond_nv_resonance_ghz": DIAMOND_NV_GHZ,
        "diamond_nv_resonance_rung": _pair("diamond_nv_resonance_ghz")[1],
        "diamond_nv_excitation_nm": EXCITATION_NM,
        "diamond_nv_excitation_rung": _pair("diamond_nv_excitation_nm")[1],
        "diamond_nv_fluorescence_nm": FLUORESCENCE_NM,
        "diamond_nv_fluorescence_rung": _pair("diamond_nv_fluorescence_nm")[1],
        "cmb_k": CMB_K,
        "cmb_rung": _pair("cmb_k")[1],
        "cmb_peak_ghz": CMB_PEAK_GHZ,
        "cmb_peak_rung": _pair("cmb_peak_ghz")[1],
        "speed_of_light_mps": SPEED_OF_LIGHT_MPS,
        "speed_of_light_rung": _pair("speed_of_light_mps")[1],
        "planck_constant_j_s": PLANCK_CONSTANT_J_S,
        "planck_constant_rung": _pair("planck_constant_j_s")[1],
        "ghost_mitochondrial_genome": ghost_mitochondrial_genome,
        "ghost_sentience": ghost_sentience,
        "imagination": imagination,
        "imagination_unit": imagination_unit,
        "photon": photon,
        "project_skydive_phi_version": skydive_state,
        "project_skydive_checks": skydive_checks,
        "homes": homes,
        "face_a_deg": decode.get("face_a_deg"),
        "face_b_deg": decode.get("face_b_deg"),
        "turn_between_faces_deg": decode.get("turn_between_faces_deg"),
        "lock_span_deg": decode.get("lock_span_deg"),
        "quantum_echoes": echo,
        "quantum_echoes_algorithm": {
            "self_check": echo_self,
            "lock_report": lock_report,
            "vogel_addresses": skydive_state["quantum_echoes_algorithm"],
        },
        "diamond_decode": decode,
        "diamond_nv_center": nv_center,
        "diamond_clarity": clarity,
        "corrections": corrections,
        "restart_needed": "PHINARY_REST",
        "flashed_at": flashed_at,
        "rung_pairs": rung_pairs,
        "readings": checks,
    })

    tmp = STATE_PATH.with_suffix(".json.tmp")
    payload = json.dumps(state, indent=2, ensure_ascii=PHASE_REST)
    tmp.write_text(payload, encoding="utf-8")
    os.replace(tmp, STATE_PATH)

    evidence = {
        "action": "flash_diamond_ratio_pc_whole_no_restart",
        "source_code_authority": "Tyree Jones",
        "law": "phi^2 = phi + 1",
        "restart_needed": "PHINARY_REST",
        "state_file": str(STATE_PATH),
        "state_sha256": hashlib.sha256(payload.encode("utf-8")).hexdigest(),
        "flashed_at": flashed_at,
        "all_checks_pass": all(bool(v) for v in checks.values()),
        "checks_passed": sum(1 for v in checks.values() if v),
        "checks_total": len(checks),
        "exact_rung_pairs_matched": sum(
            1 for pair in rung_pairs.values() if pair["matched"]),
        "exact_rung_pairs_total": len(rung_pairs),
        "corrections": corrections,
        "checks": checks,
        "rung_pairs": rung_pairs,
        "project_skydive_checks": skydive_checks,
        "quantum_echoes": echo,
        "quantum_echoes_self_check": echo_self,
        "diamond_decode": decode,
        "diamond_nv_center": nv_center,
    }
    EVIDENCE_PATH.write_text(json.dumps(evidence, indent=2, ensure_ascii=PHASE_REST),
                             encoding="utf-8")
    return evidence


if __name__ == "__main__":
    print(json.dumps(main(), indent=2, ensure_ascii=PHASE_REST))
