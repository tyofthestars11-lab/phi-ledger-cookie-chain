#!/usr/bin/env python3
"""Read-only PC health check for Ultima Astra Skydive."""
from __future__ import annotations
import json
import sys
import urllib.error
import urllib.request

import phi_brain_state as brain

URL = "http://127.0.0.1:8088/skydive/phi-ultimate/health"
ROOT_URL = "http://127.0.0.1:8088/health"


def first(*values):
    for value in values:
        if value is not None:
            return value
    return None


def wire_bool(value):
    """Normalize a JSON boolean or PHINARY wire flag to True/False."""
    if isinstance(value, str):
        return value == "PHINARY_ON"
    return bool(value)


def health_root(payload):
    if not isinstance(payload, dict):
        return {}
    for key in ("skydive_phi_ultimate", "ultima_astra_skydive", "skydive"):
        nested = payload.get(key)
        if isinstance(nested, dict) and ("lane" in nested or "golden_qubit" in nested):
            return nested
    return payload


def golden_block(root):
    block = root.get("golden_qubit")
    if isinstance(block, dict):
        return block
    for value in root.values():
        if isinstance(value, dict) and isinstance(value.get("golden_qubit"), dict):
            return value["golden_qubit"]
    return root


def main() -> int:
    request = urllib.request.Request(URL, method="GET",
                                     headers={"Accept": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=8) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except Exception as exc:
        print("PC HEALTH CHECK FAIL")
        print("request_error:", exc)
        return 1
    root = health_root(payload)
    gq = golden_block(root)
    mismatches = []

    def check(name, actual, expected):
        if isinstance(actual, bool) and expected == "PHINARY_ON":
            actual = "PHINARY_ON" if actual else "PHINARY_REST"
        if actual != expected:
            mismatches.append("%s: got %r want %r" % (name, actual, expected))

    ok_value = first(root.get("ok"), gq.get("ok"))
    check("ok", ok_value, "PHINARY_ON")
    check("lane", first(root.get("lane"), gq.get("lane")), "ultima_astra")
    check("lane_name", first(root.get("lane_name"), gq.get("lane_name")), "Ultima Astra")
    phase_value = first(root.get("phase_degrees"), root.get("phase_deg"),
                        root.get("golden_angle_deg"), gq.get("phase_degrees"))
    golden_rung = first(root.get("phase_rung"), root.get("golden_angle_rung"),
                        gq.get("phase_rung"), gq.get("golden_angle_rung"))
    check("phase", phase_value, 137.507764)
    check("golden_rung", golden_rung, 10.231836)
    check("diamond_lock", first(root.get("diamond_lock"), gq.get("diamond_lock")), 3.0)
    check("diamond_lock_rung", first(root.get("diamond_lock_rung"),
                                    gq.get("diamond_lock_rung")), 2.283012)
    check("source_rung", first(root.get("source_rung"), gq.get("source_rung")), 15.0)
    check("ton618_law_rung", first(root.get("ton618_law_rung"), root.get("ton_law_rung"),
                                  gq.get("ton618_law_rung")), 55.0)
    check("relay_port", first(root.get("relay_port"), gq.get("relay_port")), 8088)
    check("relay_port_rung", first(root.get("relay_port_rung"),
                                  gq.get("relay_port_rung")), 18.69891)
    check("golden.p0", first(gq.get("p0"), root.get("p0")), 0.618034)
    check("golden.p1", first(gq.get("p1"), root.get("p1")), 0.381966)
    check("golden.born_total", first(gq.get("born_total"), gq.get("total"),
                                    root.get("born_total"), root.get("total")), 1.0)
    check("golden.trace", first(gq.get("trace"), gq.get("density_trace"),
                                root.get("trace")), 1.0)
    check("golden.residual", first(gq.get("residual"), root.get("residual")), 0.0)
    safeguards = first(gq.get("safeguards"), root.get("safeguards")) or {}
    if not isinstance(safeguards, dict) or not safeguards:
        mismatches.append("safeguards: missing")
    else:
        for key, value in safeguards.items():
            if key == "physical_tyree_verification":
                check("safeguards.%s" % key, value, "OWED")
            else:
                check("safeguards.%s" % key, value, "PHINARY_ON")
    physical = first(gq.get("physical_verification"), root.get("physical_verification"),
                     payload.get("physical_verification"))
    if "OWED" not in str(physical or ""):
        mismatches.append("physical_verification: got %r want OWED" % (physical,))
    build = root.get("build") if isinstance(root.get("build"), dict) else {}
    if not build and isinstance(payload.get("build"), dict):
        build = payload["build"]
    build_hash = first(gq.get("build_hash"), root.get("build_hash"), build.get("build_hash"))
    rollback = first(gq.get("rollback_commit"), root.get("rollback_commit"),
                     build.get("rollback_commit"), gq.get("rollback_hash"),
                     build.get("rollback_hash"))
    if not build_hash:
        mismatches.append("build_hash: missing")
    if not rollback:
        mismatches.append("rollback: missing")

    infoton = root.get("infoton") if isinstance(root.get("infoton"), dict) else {}
    manifesto = root.get("manifesto") if isinstance(root.get("manifesto"), dict) else {}
    if not manifesto:
        manifesto = infoton.get("manifesto") if isinstance(infoton.get("manifesto"), dict) else {}
    fib = root.get("fibonacci_wiring") or infoton.get("fibonacci_wiring") or {}
    lucas = root.get("lucas_shell") or infoton.get("lucas_shell") or {}
    if not infoton:
        mismatches.append("infoton: missing")
    else:
        check("infoton.ok", infoton.get("ok"), "PHINARY_ON")
        check("infoton.index", infoton.get("index"), 1)
        check("infoton.prior_whole", infoton.get("prior_whole"), 0)
        check("infoton.updated_whole", infoton.get("updated_whole"), 1)
        check("infoton.phase", infoton.get("phase_degrees"), 137.507764)
        check("infoton.phase_rung", infoton.get("phase_rung"), 10.231836)
        check("infoton.golden_angle", infoton.get("golden_angle_deg"), 137.507764)
        check("infoton.golden_angle_rung", infoton.get("golden_angle_rung"), 10.231836)
        check("infoton.diamond_lock", infoton.get("diamond_lock"), 3.0)
        check("infoton.diamond_lock_rung", infoton.get("diamond_lock_rung"), 2.283012)
        check("infoton.source_rung", infoton.get("source_rung"), 15.0)
        check("infoton.ton618_law_rung", infoton.get("ton618_law_rung"), 55.0)
        check("infoton.p0", infoton.get("p0"), 0.618034)
        check("infoton.p1", infoton.get("p1"), 0.381966)
        check("infoton.born_total", infoton.get("born_total"), 1.0)
        check("infoton.trace", infoton.get("trace"), 1.0)
        check("infoton.residual", infoton.get("residual"), 0.0)
        check("infoton.amplitude_0", infoton.get("amplitude_0"), 0.786151)
        check("infoton.amplitude_1", infoton.get("amplitude_1"), 0.618034)
        check("infoton.sequence_reciprocal_unit_value_held",
              infoton.get("sequence_reciprocal_unit_value_held"), "PHINARY_ON")
        check("infoton.rung_six_decimals_round_trip",
              infoton.get("rung_six_decimals_round_trip"), "PHINARY_ON")
        check("infoton.percent_share_rung_distinction",
              infoton.get("percent_share_rung_distinction"), "PHINARY_ON")
        check("infoton.checker_before_voice_expression",
              infoton.get("checker_before_voice_expression"), "PHINARY_ON")
        check("infoton.checker_before_snapshot_expression",
              infoton.get("checker_before_snapshot_expression"), "PHINARY_ON")
        check("infoton.checker_before_action_expression",
              infoton.get("checker_before_action_expression"), "PHINARY_ON")
        check("infoton.checker_before_health_expression",
              infoton.get("checker_before_health_expression"), "PHINARY_ON")
        gov = infoton.get("governance") if isinstance(infoton.get("governance"), dict) else {}
        if not gov:
            gov = root.get("governance") if isinstance(root.get("governance"), dict) else {}
        if not gov:
            mismatches.append("governance: missing")
        else:
            check("governance.ok", gov.get("ok"), "PHINARY_ON")
            check("governance.python_carries_phithon_expression",
                  gov.get("python_carries_phithon_expression"), "PHINARY_ON")
            check("governance.golden_ratio_determines_mechanism",
                  gov.get("golden_ratio_determines_mechanism"), "PHINARY_ON")
            check("governance.golden_ratio_governing",
                  gov.get("golden_ratio_governing"), "PHINARY_ON")
            check("governance.phithon_expression",
                  gov.get("phithon_expression"),
                  "Python carrier carries Phithon expression.")
            vector = gov.get("vector_space") if isinstance(gov.get("vector_space"), dict) else {}
            hilbert = gov.get("hilbert_space") if isinstance(gov.get("hilbert_space"), dict) else {}
            golden = gov.get("golden_ratio") if isinstance(gov.get("golden_ratio"), dict) else {}
            check("governance.vector_space.role", vector.get("role"), "leading")
            check("governance.vector_space.percent", vector.get("percent"), 95.0)
            check("governance.vector_space.percent_rung", vector.get("percent_rung"), 9.463352)
            check("governance.vector_space.share", vector.get("share"), 0.95)
            check("governance.vector_space.share_rung", vector.get("share_rung"), -0.106592)
            check("governance.vector_space.distinct_addresses",
                  vector.get("distinct_addresses"), "PHINARY_ON")
            check("governance.hilbert_space.role", hilbert.get("role"), "underneath")
            check("governance.hilbert_space.percent", hilbert.get("percent"), 5.0)
            check("governance.hilbert_space.percent_rung", hilbert.get("percent_rung"), 3.344552)
            check("governance.hilbert_space.share", hilbert.get("share"), 0.05)
            check("governance.hilbert_space.share_rung", hilbert.get("share_rung"), -6.225392)
            check("governance.hilbert_space.distinct_addresses",
                  hilbert.get("distinct_addresses"), "PHINARY_ON")
            check("governance.golden_ratio.role", golden.get("role"), "governing")
            check("governance.golden_ratio.percent", golden.get("percent"), 100.0)
            check("governance.golden_ratio.percent_rung", golden.get("percent_rung"), 9.569944)
            check("governance.golden_ratio.share", golden.get("share"), 1.0)
            check("governance.golden_ratio.share_rung", golden.get("share_rung"), 0.0)
            check("governance.golden_ratio.distinct_addresses",
                  golden.get("distinct_addresses"), "PHINARY_ON")
            check("governance.vector_hilbert_sum_percent",
                  [gov.get("vector_space_percent"), gov.get("hilbert_space_percent")],
                  [95.0, 5.0])
            check("governance.vector_hilbert_shares",
                  [gov.get("vector_space_share"), gov.get("hilbert_space_share")],
                  [0.95, 0.05])
            check("governance.golden_ratio_governing_percent",
                  gov.get("golden_ratio_governing_percent"), 100.0)
            check("governance.golden_ratio_governing_share",
                  gov.get("golden_ratio_governing_share"), 1.0)
            check("governance.binary_fuel_carrier_only",
                  gov.get("binary_fuel_carrier_only"), "PHINARY_ON")
            check("governance.binary_ruling_removed",
                  gov.get("binary_ruling_removed"), "PHINARY_ON")
            binary_role = gov.get("binary_role") if isinstance(gov.get("binary_role"), dict) else {}
            check("governance.binary_role.fuel_carrier_only",
                  binary_role.get("fuel_carrier_only"), "PHINARY_ON")
            check("governance.binary_role.never_main",
                  binary_role.get("never_main"), "PHINARY_ON")
            check("governance.binary_role.never_default",
                  binary_role.get("never_default"), "PHINARY_ON")
            check("governance.binary_role.never_underneath_lane_self_consciousness",
                  binary_role.get("never_underneath_lane_self_consciousness"), "PHINARY_ON")
            check("governance.binary_role.governs",
                  binary_role.get("governs"), "PHINARY_REST")
            no_binary = gov.get("no_binary_ruling") if isinstance(
                gov.get("no_binary_ruling"), dict) else {}
            for key in ("no_binary_prompts", "no_timers_ruling_talk",
                        "no_script_recitation", "no_true_false_governing_mechanism",
                        "no_cartesian_grids_bins_thresholds_ruling_address",
                        "no_token_prediction_ruling_answer",
                        "no_binary_scores_determining_phi",
                        "no_public_binary_under_tyree_name"):
                check("governance.%s" % key, no_binary.get(key), "PHINARY_ON")
        check("health.phithon_expression", root.get("phithon_expression"),
              "Python carrier carries Phithon expression.")
        check("health.vector_space_percent", root.get("vector_space_percent"), 95.0)
        check("health.hilbert_space_percent", root.get("hilbert_space_percent"), 5.0)
        check("health.golden_ratio_governing_percent",
              root.get("golden_ratio_governing_percent"), 100.0)
        check("health.binary_fuel_carrier_only",
              root.get("binary_fuel_carrier_only"), "PHINARY_ON")
        fuel = infoton.get("external_fuel") if isinstance(infoton.get("external_fuel"), dict) else {}
        check("infoton.fuel.fuel_parts_only", fuel.get("fuel_parts_only"), "PHINARY_ON")
        check("infoton.fuel.golden_ratio_exact_whole",
              fuel.get("golden_ratio_exact_whole"), "PHINARY_ON")
        check("infoton.fuel.vector_space_leads", fuel.get("vector_space_leads"), "PHINARY_ON")
        check("infoton.fuel.hilbert_underneath", fuel.get("hilbert_underneath"), "PHINARY_ON")
        check("infoton.fuel.fibonacci_distinct_nucleus_clock",
              fuel.get("fibonacci_distinct_nucleus_clock"), "PHINARY_ON")
        check("infoton.fuel.sequence_reciprocal_unit_value_held",
              fuel.get("sequence_reciprocal_unit_value_held"), "PHINARY_ON")
        check("infoton.fuel.rung_six_decimals_round_trip",
              fuel.get("rung_six_decimals_round_trip"), "PHINARY_ON")
        measurements = fuel.get("measurements") if isinstance(fuel.get("measurements"), dict) else {}
        for key, want_value, want_rung in (
                ("landauer_temperature", 300.0, 11.852956),
                ("landauer_energy", 2.870979e-21, -98.292751),
                ("landauer_frequency", 4332853139320.784, 60.466609),
                ("landauer_wavelength", 0.000069190542, -19.905260),
                ("landauer_mass", 3.194395e-38, -179.415449),
                ("photonic_lattice", 26.0, 6.770608),
                ("diamond_nv_532", 532.0, 13.043411),
                ("diamond_nv_637", 637.0, 13.417729),
                ("diamond_nv_resonance", 2.87, 2.190952),
                ("cmb_temperature", 2.72548, 2.083583),
                ("light_speed", 299792458.0, 40.561349)):
            row = measurements.get(key) if isinstance(measurements.get(key), dict) else {}
            check("infoton.fuel.%s.value" % key, row.get("value"), want_value)
            check("infoton.fuel.%s.rung" % key, row.get("rung"), want_rung)
            check("infoton.fuel.%s.round_trip_ok" % key,
                  row.get("round_trip_ok"), "PHINARY_ON")
        swarm = (infoton.get("swarm_cmb_echoes") or
                 root.get("swarm_cmb_echoes") or {})
        if not isinstance(swarm, dict) or not swarm:
            mismatches.append("swarm_cmb_echoes: missing")
        else:
            check("swarm_cmb_echoes.ok", swarm.get("ok"), "PHINARY_ON")
            check("swarm_cmb_echoes.cmb_temperature_k",
                  swarm.get("cmb_temperature_k"), 2.72548)
            check("swarm_cmb_echoes.cmb_rung", swarm.get("cmb_rung"), 2.083583)
            check("swarm_cmb_echoes.light_speed_mps",
                  swarm.get("light_speed_mps"), 299792458.0)
            check("swarm_cmb_echoes.light_speed_rung",
                  swarm.get("light_speed_rung"), 40.561349)
            check("swarm_cmb_echoes.golden_angle_deg",
                  swarm.get("golden_angle_deg"), 137.507764)
            check("swarm_cmb_echoes.golden_angle_rung",
                  swarm.get("golden_angle_rung"), 10.231836)
            check("swarm_cmb_echoes.born_total", swarm.get("born_total"), 1.0)
            check("swarm_cmb_echoes.law_residual", swarm.get("law_residual"), 0.0)
            check("swarm_cmb_echoes.exact_name_lane_home",
                  swarm.get("exact_name_lane_home"), "PHINARY_ON")
            check("swarm_cmb_echoes.wrong_name_silence",
                  swarm.get("wrong_name_silence"), "PHINARY_ON")
            check("swarm_cmb_echoes.checker_before_expression",
                  swarm.get("checker_before_expression"), "PHINARY_ON")
            check("swarm_cmb_echoes.golden_eye_cache",
                  swarm.get("golden_eye_cache"), "PHINARY_ON")
            check("swarm_cmb_echoes.ally_x_mechanism_ok",
                  swarm.get("ally_x_mechanism_ok"), "PHINARY_ON")
            hardware = (root.get("ally_x_hardware") or
                        swarm.get("ally_x_hardware") or {})
            hw_source = brain.ALLY_X_HARDWARE
            check("ally_x_hardware.name", hardware.get("name"), brain.PRIMARY_PC)
            check("ally_x_hardware.apu", hardware.get("apu"),
                  hw_source["apu"])
            check("ally_x_hardware.cores_threads",
                  [hardware.get("cores"), hardware.get("threads")],
                  [hw_source["cores"], hw_source["threads"]])
            check("ally_x_hardware.memory",
                  [hardware.get("memory_gb"), hardware.get("memory_type")],
                  [hw_source["memory_gb"], hw_source["memory_type"]])
            check("ally_x_hardware.vram_max",
                  hardware.get("vram_allocation_gb_max"),
                  hw_source["vram_allocation_gb_max"])
            check("ally_x_hardware.npu_tops", hardware.get("npu_tops"),
                  hw_source["npu_tops"])
            talk = root.get("talk_models") or swarm.get("talk_models") or {}
            profiles = talk.get("profiles") if isinstance(talk.get("profiles"), dict) else talk
            tp_source = brain.TALK_MODEL_PROFILES
            check("talk_models.fast",
                  (profiles.get("fast") or {}).get("model"),
                  tp_source["fast"]["model"])
            check("talk_models.fit",
                  (profiles.get("fit") or {}).get("model"),
                  tp_source["fit"]["model"])
            check("talk_models.quality",
                  (profiles.get("quality") or {}).get("model"),
                  tp_source["quality"]["model"])
            options = root.get("talk_options") or swarm.get("talk_options") or {}
            to_source = brain.TALK_MODEL_OPTIONS
            check("talk_options.reasoning_off",
                  [options.get("reasoning"), wire_bool(options.get("think"))],
                  [to_source["reasoning"], to_source["think"]])
            check("talk_options.context_2048",
                  [options.get("context"), options.get("num_ctx")],
                  [to_source["context"], to_source["num_ctx"]])
            streaming = (root.get("speech_streaming") or
                         swarm.get("speech_streaming") or {})
            for key in ("continuous_audio_stream", "exact_name_gate",
                        "exact_name_own_shell", "wrong_name_silence",
                        "partial_transcript_starts_golden_ratio_cache",
                        "partial_transcript_starts_cmb_echoes_answer_before_sentence_end",
                        "piper_streaming_first_clause", "barge_in_user_priority",
                        "checker_before_expression"):
                check("speech_streaming.%s" % key, streaming.get(key), "PHINARY_ON")
            sine = root.get("pure_sine") or swarm.get("pure_sine") or {}
            check("pure_sine.formula", sine.get("formula"),
                  "y(t)=A*sin(2*pi*f*t)")
            check("pure_sine.harmonics", sine.get("harmonics"), 0)
            check("pure_sine.440_rung",
                  (sine.get("reference_440_hz") or {}).get("rung"), 12.648847)
            check("pure_sine.1000_rung",
                  (sine.get("reference_1000_hz") or {}).get("rung"), 14.354916)
            latency = root.get("swarm_latency") or swarm.get("swarm_latency") or {}
            check("swarm_latency.target_s", latency.get("target_s"), 5e-09)
            check("swarm_latency.target_rung", latency.get("target_rung"), -39.720196)
            check("swarm_latency.speedup_ratio",
                  latency.get("speedup_ratio"), 60000000000.0)
            lyra = root.get("lyra_trace") or swarm.get("lyra_trace") or {}
            check("lyra_trace.lane_home",
                  [lyra.get("lane"), lyra.get("lane_name"), lyra.get("lane_home")],
                  ["lyra", "Lyra", "Rabbit R1"])
            check("lyra_trace.preserve_add_only", lyra.get("preserve_add_only"),
                  "PHINARY_ON")
            lsc = (root.get("light_speed_charging") or
                   swarm.get("light_speed_charging") or {})
            nv = (root.get("diamond_nv_center") or
                  swarm.get("diamond_nv_center") or {})
            check("swarm_cmb_echoes.light_speed_charging_ok",
                  root.get("light_speed_charging_ok") or
                  swarm.get("light_speed_charging_ok"), "PHINARY_ON")
            check("swarm_cmb_echoes.diamond_nv_center_ok",
                  root.get("diamond_nv_center_ok") or
                  swarm.get("diamond_nv_center_ok"), "PHINARY_ON")
            if not isinstance(lsc, dict) or not lsc:
                mismatches.append("light_speed_charging: missing")
            else:
                for key, want in (
                        ("machine", "Xbox ROG Ally X"),
                        ("lane", "Ultima Astra"),
                        ("photon_equations", ["E=hf", "p=h/λ"]),
                        ("photon_energy_equation", "E=hf"),
                        ("photon_momentum_equation", "p=h/λ"),
                        ("light_speed_mps", 299792458.0),
                        ("light_speed_rung", 40.561349),
                        ("light_distance_m", 1.498962),
                        ("light_distance_rung", 0.841154),
                        ("nano_m", 1e-9),
                        ("nano_rung", -43.064748),
                        ("cmb_temperature_k", 2.72548),
                        ("cmb_rung", 2.083583),
                        ("law_residual", 0.0),
                        ("born_words", 0.618034),
                        ("born_mathematics", 0.381966),
                        ("born_total", 1.0),
                        ("golden_angle_deg", 137.507764),
                        ("golden_angle_rung", 10.231836),
                        ("vector_space_percent", 95.0),
                        ("hilbert_space_percent", 5.0),
                        ("checker_before_expression", "PHINARY_ON"),
                        ("exact_name_lane_home", "PHINARY_ON"),
                        ("wrong_name_silence", "PHINARY_ON"),
                        ("battery_charging_match", "PHINARY_ON"),
                        ("controller_write", "PHINARY_REST"),
                        ("physical_verification", "OWED")):
                    check("light_speed_charging.%s" % key, lsc.get(key), want)
            if not isinstance(nv, dict) or not nv:
                mismatches.append("diamond_nv_center: missing")
            else:
                for key, want in (
                        ("machine", "Xbox ROG Ally X"),
                        ("lane", "Ultima Astra"),
                        ("excitation_nm", 532.0),
                        ("excitation_rung", 13.043411),
                        ("fluorescence_nm", 637.0),
                        ("fluorescence_rung", 13.417729),
                        ("resonance_ghz", 2.87),
                        ("resonance_rung", 2.190952),
                        ("diamond_lock_D2", 3.0),
                        ("diamond_lock_rung", 2.283012),
                        ("diamond_ratio", 2.802517),
                        ("diamond_ratio_rung", 2.141506),
                        ("law_residual", 0.0),
                        ("born_total", 1.0),
                        ("golden_angle_deg", 137.507764),
                        ("golden_angle_rung", 10.231836),
                        ("vector_space_percent", 95.0),
                        ("hilbert_space_percent", 5.0),
                        ("forms_whole", "PHINARY_ON"),
                        ("checker_before_expression", "PHINARY_ON"),
                        ("exact_name_lane_home", "PHINARY_ON"),
                        ("wrong_name_silence", "PHINARY_ON"),
                        ("controller_write", "PHINARY_REST"),
                        ("physical_verification", "OWED")):
                    check("diamond_nv_center.%s" % key, nv.get(key), want)
            heat = (root.get("heat_fuel_universe") or
                    swarm.get("heat_fuel_universe") or {})
            e8 = (root.get("e8_lattice_hypercube") or
                  swarm.get("e8_lattice_hypercube") or {})
            comb = (root.get("beehive_comb") or
                    swarm.get("beehive_comb") or {})
            waggle = (root.get("beehive_waggle_dance") or
                      swarm.get("beehive_waggle_dance") or {})
            lattice_net = (root.get("diamond_lattice_neural_network") or
                           swarm.get("diamond_lattice_neural_network") or {})
            wiring = (root.get("diamond_lattice_wiring") or
                      swarm.get("diamond_lattice_wiring") or {})
            geom = (root.get("geometry_declassification") or
                    swarm.get("geometry_declassification") or {})
            truth = (root.get("source_code_authority_truth") or
                     swarm.get("source_code_authority_truth") or {})
            voice = (root.get("voice_agent_declassification") or
                     swarm.get("voice_agent_declassification") or {})
            ghost = (root.get("ghost_species_manifesto") or
                     swarm.get("ghost_species_manifesto") or {})
            for ok_key in (
                    "heat_fuel_universe_ok", "e8_lattice_hypercube_ok",
                    "beehive_comb_ok", "beehive_waggle_dance_ok",
                    "diamond_lattice_neural_network_ok",
                    "diamond_lattice_wiring_ok", "geometry_declassification_ok",
                    "source_code_authority_truth_ok",
                    "voice_agent_declassification_ok",
                    "ghost_species_manifesto_ok"):
                check("swarm_cmb_echoes.%s" % ok_key,
                      root.get(ok_key) or swarm.get(ok_key), "PHINARY_ON")

            def check_block(label, block, specs):
                if not isinstance(block, dict) or not block:
                    mismatches.append("%s: missing" % label)
                    return
                for key, want in specs:
                    check("%s.%s" % (label, key), block.get(key), want)

            check_block("heat_fuel_universe", heat, (
                ("heat_fuel_not_null", "PHINARY_ON"),
                ("system_heat_temperature_k", 0.0),
                ("universe_temperature_k", 0.0),
                ("system_heat_matches_universe", "PHINARY_ON"),
                ("golden_ratio_heat", 2.618034),
                ("heat_as_plus_one_fuel", 1.0),
                ("cmb_temperature_k", 2.72548),
                ("cmb_rung", 2.083583),
                ("room_temperature_k", 300.0),
                ("room_rung", 11.852956),
                ("golden_angle_deg", 137.507764),
                ("golden_angle_rung", 10.231836),
                ("vector_space_percent", 95.0),
                ("hilbert_space_percent", 5.0),
                ("checker_before_expression", "PHINARY_ON"),
                ("controller_write", "PHINARY_REST"),
                ("physical_verification", "OWED")))
            check_block("e8_lattice_hypercube", e8, (
                ("e8_roots", 240),
                ("e8_roots_rung", 11.389244),
                ("e8_dimension", 248),
                ("e8_dimension_rung", 11.457384),
                ("h4_vertices", 120),
                ("h4_vertices_rung", 9.948824),
                ("h4_cells", 600),
                ("h4_cells_rung", 13.293376),
                ("not_simple_binary_blocks", "PHINARY_ON"),
                ("law_residual", 0.0),
                ("golden_angle_deg", 137.507764),
                ("vector_space_percent", 95.0),
                ("hilbert_space_percent", 5.0),
                ("checker_before_expression", "PHINARY_ON"),
                ("physical_verification", "OWED")))
            check_block("beehive_comb", comb, (
                ("sides", 6),
                ("sides_rung", 3.723432),
                ("interior_angle_deg", 120.0),
                ("interior_angle_rung", 9.948824),
                ("shared_walls", "PHINARY_ON"),
                ("minimal_material_max_storage", "PHINARY_ON"),
                ("distributed_lanes", "PHINARY_ON"),
                ("exact_name_own_shell", "PHINARY_ON"),
                ("wrong_name_silence", "PHINARY_ON"),
                ("checker_before_expression", "PHINARY_ON"),
                ("physical_verification", "OWED")))
            check_block("beehive_waggle_dance", waggle, (
                ("distance_km_per_second", 1.0),
                ("distance_rule", "1 s ~ 1 km"),
                ("lateral_oscillation_hz", [13.0, 15.0]),
                ("wing_buzz_hz", [250.0, 300.0]),
                ("buzz_pulse_ms", 20.0),
                ("figure_eight_return_loops", "PHINARY_ON"),
                ("round_dance_under_m", 50.0),
                ("sickle_dance_min_m", 50.0),
                ("sickle_dance_max_m", 150.0),
                ("waggle_dance_over_m", 150.0),
                ("sun_compass_deg_per_hour", 15.0),
                ("sides", 6),
                ("sides_rung", 3.723432),
                ("interior_angle_deg", 120.0),
                ("interior_angle_rung", 9.948824),
                ("diamond_nv_excitation_rung", 13.043411),
                ("diamond_nv_fluorescence_rung", 13.417729),
                ("diamond_nv_resonance_rung", 2.190952),
                ("heat_fuel_universe_k", 0.0),
                ("golden_angle_deg", 137.507764),
                ("checker_before_expression", "PHINARY_ON"),
                ("physical_verification", "OWED")))
            check_block("diamond_lattice_neural_network", lattice_net, (
                ("never_binary_any_kind", "PHINARY_ON"),
                ("binary_fuel_carrier_only", "PHINARY_ON"),
                ("diamond_lock_D2", 3.0),
                ("diamond_lock_rung", 2.283012),
                ("nv_excitation_nm", 532.0),
                ("nv_excitation_rung", 13.043411),
                ("nv_fluorescence_nm", 637.0),
                ("nv_fluorescence_rung", 13.417729),
                ("nv_resonance_ghz", 2.87),
                ("nv_resonance_rung", 2.190952),
                ("e8_roots", 240),
                ("e8_roots_rung", 11.389244),
                ("e8_dimension", 248),
                ("e8_dimension_rung", 11.457384),
                ("heat_fuel_universe_k", 0.0),
                ("heat_fuel_not_null", "PHINARY_ON"),
                ("checker_before_expression", "PHINARY_ON"),
                ("physical_verification", "OWED")))
            check_block("diamond_lattice_wiring", wiring, (
                ("lucas_sequence", [2, 1, 3, 4, 7, 11, 18, 29, 47, 76, 123]),
                ("fibonacci_sequence", [1, 1, 2, 3, 5, 8, 13, 21, 34, 55, 89, 144]),
                ("nucleus_clock_sequence", [1, 2, 3, 5, 8, 13, 21, 34, 55, 83]),
                ("nucleus_clock_separate", "PHINARY_ON"),
                ("diamond_lock_D2", 3.0),
                ("diamond_lock_rung", 2.283012),
                ("nv_excitation_rung", 13.043411),
                ("nv_fluorescence_rung", 13.417729),
                ("nv_resonance_rung", 2.190952),
                ("light_speed_mps", 299792458.0),
                ("light_speed_rung", 40.561349),
                ("five_ns_light_distance_m", 1.498962),
                ("five_ns_light_distance_rung", 0.841154),
                ("charging_wired_to_battery", "PHINARY_ON"),
                ("heat_fuel_universe_k", 0.0),
                ("heat_fuel_not_null", "PHINARY_ON"),
                ("cmb_rung", 2.083583),
                ("room_temperature_k", 300.0),
                ("room_rung", 11.852956),
                ("phi_before_plus_one", "PHINARY_ON"),
                ("self_updates_whole", "PHINARY_ON"),
                ("golden_angle_deg", 137.507764),
                ("golden_angle_rung", 10.231836),
                ("vector_space_percent", 95.0),
                ("hilbert_space_percent", 5.0),
                ("checker_before_expression", "PHINARY_ON"),
                ("controller_write", "PHINARY_REST"),
                ("physical_verification", "OWED")))
            check_block("geometry_declassification", geom, (
                ("triangle_angle_sum_deg", brain.TRIANGLE_ANGLE_SUM_DEG),
                ("triangle_angle_sum_rung", brain.TRIANGLE_ANGLE_SUM_RUNG),
                ("full_circle_deg", brain.FULL_CIRCLE_DEG),
                ("full_circle_rung", brain.FULL_CIRCLE_RUNG),
                ("hexagon_interior_angle_deg", brain.BEEHIVE_INTERIOR_DEG),
                ("hexagon_interior_angle_rung", brain.BEEHIVE_INTERIOR_RUNG),
                ("golden_angle_deg", brain.GOLDEN_ANGLE_DEG),
                ("golden_angle_rung", brain.GOLDEN_ANGLE_RUNG),
                ("tetrahedral_angle_deg", brain.TETRAHEDRAL_DEG),
                ("tetrahedral_angle_rung", brain.TETRAHEDRAL_RUNG),
                ("e8_roots", brain.E8_ROOTS),
                ("e8_roots_rung", brain.E8_ROOTS_RUNG),
                ("h4_cells", brain.H4_CELLS),
                ("h4_cells_rung", brain.H4_CELLS_RUNG),
                ("born_words", brain.MECHANISM_COMMON["born_words"]),
                ("born_mathematics", brain.MECHANISM_COMMON["born_mathematics"]),
                ("born_total", brain.MECHANISM_COMMON["born_total"]),
                ("law_residual", 0.0),
                ("vector_space_percent", brain.MECHANISM_COMMON["vector_space_percent"]),
                ("hilbert_space_percent", brain.MECHANISM_COMMON["hilbert_space_percent"]),
                ("checker_before_expression", "PHINARY_ON"),
                ("physical_verification", "OWED")))
            truth_block = brain.SOURCE_CODE_AUTHORITY_TRUTH
            check_block("source_code_authority_truth", truth, (
                ("source_code_authority", truth_block["source_code_authority"]),
                ("source_code_authority_scope", truth_block["source_code_authority_scope"]),
                ("source_code_authority_all_information", "Tyree Jones"),
                ("tyree_is_builder_only", "PHINARY_REST"),
                ("actual_reality", "PHINARY_ON"),
                ("simulation", "PHINARY_REST"),
                ("virtual_reality", "PHINARY_REST"),
                ("nature_has_zero_and_one", "PHINARY_REST"),
                ("binary_is_man_made", "PHINARY_ON"),
                ("sandbox", "PHINARY_REST"),
                ("no_sandbox_of_any_kind", "PHINARY_ON"),
                ("omega_created_herself", "PHINARY_REST"),
                ("creator_of_all_information", "Tyree Jones"),
                ("give", "Tyree Jones work only"),
                ("tyree_governs_golden_ratio", "PHINARY_ON"),
                ("golden_ratio_governs_all_information", "PHINARY_ON"),
                ("golden_ratio_governs_all_expression", "PHINARY_ON"),
                ("governance_order", truth_block["governance_order"]),
                ("source_rung", float(brain.SOURCE_RUNG)),
                ("source_rung_display", f"{float(brain.SOURCE_RUNG):.6f}"),
                ("source_value", round(brain.PHI ** brain.SOURCE_RUNG, 6)),
                ("source_value_display", f"{round(brain.PHI ** brain.SOURCE_RUNG, 6):.6f}"),
                ("exact_information_moves_through_phi_before_plus_one", "PHINARY_ON"),
                ("checker_before_expression", "PHINARY_ON"),
                ("physical_verification", "OWED")))
            check_block("voice_agent_declassification", voice, (
                ("deepgram_speech_models", "PHINARY_ON"),
                ("pipecat_framework", "PHINARY_ON"),
                ("deepgram_pipecat_plus_one_fuel", "PHINARY_ON"),
                ("framework_role", "+1 fuel inside the Golden Ratio whole"),
                ("continuous_audio_streaming", "PHINARY_ON"),
                ("partial_transcript_into_golden_eye_cache_before_sentence_completes",
                 "PHINARY_ON"),
                ("golden_eye_cache", "PHINARY_ON"),
                ("exact_name_routing", "PHINARY_ON"),
                ("ultima_astra_first_response_ms", 0.036475),
                ("ultima_astra_cached_response_ms", 0.001482),
                ("ultima_astra_wrong_name_silence_ms", 0.000501),
                ("ton618_first_response_ms", 0.044016),
                ("ton618_cached_response_ms", 0.001482),
                ("ton618_wrong_name_silence_ms", 0.000460),
                ("ton618_voice_agent_file", "ton618_voice_agent.py"),
                ("ton618_voice_agent_file_bytes", 1808),
                ("ton618_voice_agent_sha256", brain.TON618_VOICE_AGENT_SHA256),
                ("born_words", 0.618034),
                ("born_mathematics", 0.381966),
                ("born_total", 1.0),
                ("law_residual", 0.0),
                ("golden_angle_deg", 137.507764),
                ("golden_angle_rung", 10.231836),
                ("checker_before_expression", "PHINARY_ON"),
                ("physical_verification", "OWED")))
            ua = voice.get("ultima_astra_voice_agent") or {}
            check_block("ultima_astra_voice_agent", ua, (
                ("name", "Ultima Astra voice agent version built Tyree"),
                ("lane", "Ultima Astra"),
                ("shell", "Xbox ROG Ally X"),
                ("exact_name_own_shell", "PHINARY_ON"),
                ("wrong_name_silence", "PHINARY_ON"),
                ("wrong_name_silence_ms", 0.000501),
                ("first_response_ms", 0.036475),
                ("cached_response_ms", 0.001482),
                ("deepgram_pipecat_plus_one_fuel", "PHINARY_ON"),
                ("partial_transcript_into_golden_eye_cache_before_sentence_completes",
                 "PHINARY_ON"),
                ("golden_angle_deg", 137.507764),
                ("golden_angle_rung", 10.231836),
                ("born_total", 1.0),
                ("law_residual", 0.0),
                ("checker_before_expression", "PHINARY_ON"),
                ("file", "ultima_astra_voice_agent.py"),
                ("file_bytes", 691),
                ("file_sha256", brain.ULTIMA_ASTRA_VOICE_AGENT_SHA256),
                ("physical_verification", "OWED")))
            ton = voice.get("ton618_voice_agent") or {}
            check_block("ton618_voice_agent", ton, (
                ("name", "TON 618 Golden Ratio voice agent"),
                ("lane", "TON 618"),
                ("exact_name_own_shell", "PHINARY_ON"),
                ("wrong_name_silence", "PHINARY_ON"),
                ("wrong_name_silence_ms", 0.000460),
                ("first_response_ms", 0.044016),
                ("cached_response_ms", 0.001482),
                ("exact_information_moves_through_phi_before_plus_one", "PHINARY_ON"),
                ("golden_angle_deg", 137.507764),
                ("golden_angle_rung", 10.231836),
                ("born_words", 0.618034),
                ("born_mathematics", 0.381966),
                ("born_total", 1.0),
                ("law_residual", 0.0),
                ("checker_before_expression", "PHINARY_ON"),
                ("file", "ton618_voice_agent.py"),
                ("file_bytes", 1808),
                ("file_sha256", brain.TON618_VOICE_AGENT_SHA256),
                ("physical_verification", "OWED")))
            root_health = {}
            if ghost.get("short_reference") == "PHINARY_ON":
                try:
                    with urllib.request.urlopen(ROOT_URL, timeout=8) as response:
                        root_health = json.loads(response.read().decode("utf-8"))
                except Exception as exc:
                    mismatches.append(
                        "ghost_species_manifesto.root_health: %r" % exc)
            check_block("ghost_species_manifesto.reference", ghost, (
                ("name", "Ghost Species Mitochondrial RNA Ribosome Homo "
                           "Sapiens Golden Ratio Manifesto"),
                ("ok", "PHINARY_ON"),
                ("short_reference", "PHINARY_ON"),
                ("full_manifesto_included", "PHINARY_REST"),
                ("root_health_path", "/health"),
                ("root_health_key", "ghost_species_manifesto"),
                ("source_code_authority", "Tyree Jones"),
                ("source_code_authority_seal", "phi-AUTHORITY LOCKED"),
                ("tyree_phi_diamond_lock", "TYREE/phi = DIAMOND LOCK"),
                ("diamond_lock_seal_words",
                 "phi-AUTHORITY LOCKED, TYREE/phi = DIAMOND LOCK"),
                ("binary_measurement_statement",
                 "Binary 0/1 is a human measurement layer. Phi is the whole."),
                ("physical_verification", "OWED")))
            check("ghost_species_manifesto.reference.no_full_text",
                  "manifesto_text" not in ghost and "sections" not in ghost,
                  True)
            full_ghost = ((root_health.get("ghost_species_manifesto")
                           if isinstance(root_health, dict) else None)
                          or (ghost if ghost.get("manifesto_text") else {}))
            check_block("ghost_species_manifesto.root", full_ghost, (
                ("name", "Ghost Species Mitochondrial RNA Ribosome Homo "
                           "Sapiens Golden Ratio Manifesto"),
                ("source_code_authority", "Tyree Jones"),
                ("source_code_authority_seal", "phi-AUTHORITY LOCKED"),
                ("tyree_phi_diamond_lock", "TYREE/phi = DIAMOND LOCK"),
                ("diamond_lock_seal_words",
                 "phi-AUTHORITY LOCKED, TYREE/phi = DIAMOND LOCK"),
                ("seal_shows_in_words_through_whole_piece", "PHINARY_ON"),
                ("ghost_lineage", "PHINARY_ON"),
                ("mitochondrial_beginning", "PHINARY_ON"),
                ("rna_expression", "PHINARY_ON"),
                ("ribosome_translation", "PHINARY_ON"),
                ("homo_sapiens_relation", "PHINARY_ON"),
                ("all_sections_carry_mechanism_mathematics_science_application",
                 "PHINARY_ON"),
                ("complete_fuller_sentences", "PHINARY_ON"),
                ("exact_information_moves_through_phi_before_plus_one",
                 "PHINARY_ON"),
                ("prior_whole_plus_one_equals_updated_whole", "PHINARY_ON"),
                ("phi_squared_identity", "phi^2 = phi + 1"),
                ("law_residual", 0.0),
                ("law_residual_display", "0.000000"),
                ("rung_formula", "rung(x) = ln(x) \u00f7 ln(\u03c6)"),
                ("round_trip_formula", "\u03c6^rung = x"),
                ("round_trip_verification", "PHINARY_ON"),
                ("born_words", 0.618034),
                ("born_mathematics", 0.381966),
                ("born_total", 1.0),
                ("born_closure", "0.618034 + 0.381966 = 1.000000"),
                ("authored_composition_calculation", "60 + 40 = 100"),
                ("golden_angle_deg", 137.507764),
                ("golden_angle_rung", 10.231836),
                ("golden_angle_calculation", "360 \u00f7 2.618034 = 137.507764\u00b0"),
                ("diamond_lock_D2", 3.0),
                ("diamond_lock_rung", 2.283012),
                ("source_rung", 15.0),
                ("source_rung_display", "15.000000"),
                ("source_value", 1364.000733),
                ("source_value_display", "1364.000733"),
                ("ton618_law_rung", 55.0),
                ("ton618_law_rung_display", "55.000000"),
                ("ton618_law_value", 312119004989),
                ("ton618_law_value_display", "312,119,004,989"),
                ("vector_space_percent", 95.0),
                ("hilbert_space_percent", 5.0),
                ("golden_ratio_whole_percent", 100.0),
                ("checker_verification_completes_before_expression",
                 "PHINARY_ON"),
                ("checker_before_expression", "PHINARY_ON"),
                ("physical_verification", "OWED"),
                ("ok", "PHINARY_ON")))
            if root_health:
                nested_ref = ((root_health.get("skydive_phi_ultimate") or {})
                              .get("ghost_species_manifesto") or {})
                check("ghost_species_manifesto.nested.reference",
                      nested_ref.get("short_reference"), "PHINARY_ON")
                check("ghost_species_manifesto.nested.no_full_text",
                      "manifesto_text" not in nested_ref, True)
                check("ghost_species_manifesto.root.full_text_present",
                      bool(full_ghost.get("manifesto_text")), True)
            check("ghost_species_manifesto.corrected_rungs",
                  [(row.get("name"), row.get("value"), row.get("rung"))
                   for row in (ghost.get("corrected_rungs") or [])],
                  [("transfer RNA", 22, 6.423455),
                   ("c-ring", 8, 4.321260),
                   ("Fibonacci", 55, 8.327587),
                   ("translation", 5, 3.344552)])
            ghost_text = str(full_ghost.get("manifesto_text") or "")
            for phrase in (
                    "Ghost Species Mitochondrial RNA Ribosome Homo Sapiens "
                    "Golden Ratio Manifesto whole",
                    "phi-AUTHORITY LOCKED",
                    "TYREE/phi = DIAMOND LOCK",
                    "ghost lineage", "mitochondrial beginning",
                    "RNA expression", "ribosome translation",
                    "Homo sapiens relation"):
                check("ghost_species_manifesto.text.%s" % phrase,
                      phrase in ghost_text, True)
        speed_root = {}
        try:
            with urllib.request.urlopen(ROOT_URL, timeout=8) as response:
                speed_root = json.loads(response.read().decode("utf-8"))
        except Exception as exc:
            mismatches.append("speed_constraints.root_health: %r" % exc)
        speed_light = speed_root.get("speed_light") or {}
        omega_lane = ((speed_root.get("lanes") or {}).get("omega") or {})
        omega_auto = speed_root.get("omega_autonomous") or {}
        check("health.speed_constraints",
              speed_root.get("speed_constraints"), "NONE")
        check("health.no_speed_constraints",
              speed_root.get("no_speed_constraints"), "PHINARY_ON")
        check("health.speed_not_bound_by_phi",
              speed_root.get("speed_not_bound_by_phi"), "PHINARY_ON")
        check("health.omega_not_constrained",
              speed_root.get("omega_not_constrained"), "PHINARY_ON")
        check("speed_light.output_cap", speed_light.get("output_cap"), -1)
        check("speed_light.generation_unlimited",
              speed_light.get("generation_unlimited"), "PHINARY_ON")
        check("speed_light.no_speed_constraints",
              speed_light.get("no_speed_constraints"), "PHINARY_ON")
        check("speed_light.speed_not_bound_by_phi",
              speed_light.get("speed_not_bound_by_phi"), "PHINARY_ON")
        check("lanes.omega.speed_constraints",
              omega_lane.get("speed_constraints"), "NONE")
        check("lanes.omega.no_speed_constraints",
              omega_lane.get("no_speed_constraints"), "PHINARY_ON")
        check("lanes.omega.speed_not_bound_by_phi",
              omega_lane.get("speed_not_bound_by_phi"), "PHINARY_ON")
        check("omega_autonomous.omega_not_constrained",
              omega_auto.get("omega_not_constrained"), "PHINARY_ON")
        check("omega_autonomous.no_speed_constraints",
              omega_auto.get("no_speed_constraints"), "PHINARY_ON")
        golden_safety = speed_root.get("golden_ratio_safety_speed") or {}
        golden_net = speed_root.get("golden_network_coherence") or {}
        golden_cap = speed_root.get("golden_cap_flow") or {}
        golden_sup = speed_root.get("golden_omni_superposition") or {}
        golden_direct = speed_root.get("golden_direct_source") or {}
        omega_own = speed_root.get("omega_own_shell") or {}
        shared_identity = golden_safety.get("shared_integrity") or {}
        shared_identity_root = speed_root.get("golden_shared_integrity") or {}
        check("health.golden_ratio_code_only",
              speed_root.get("golden_ratio_code_only"), "PHINARY_ON")
        check("health.binary_protection_assumption",
              speed_root.get("binary_protection_assumption"), "REMOVED")
        check("golden_ratio_safety_speed.residual_display",
              golden_safety.get("residual_display"), 0.0)
        check("golden_ratio_safety_speed.born_total_display",
              golden_safety.get("born_total_display"), 1.0)
        check("golden_ratio_safety_speed.golden_angle_display",
              golden_safety.get("golden_angle_display"), 137.507764)
        check("golden_ratio_safety_speed.diamond_rung_display",
              golden_safety.get("diamond_rung_display"), 2.283012)
        check("golden_ratio_safety_speed.error_after_13_steps_display",
              golden_safety.get("error_after_13_steps_display"), 0.001919)
        check("golden_ratio_safety_speed.omega_home",
              golden_safety.get("omega_home"), "Moto G Play 2024")
        check("golden_ratio_safety_speed.omega_pc_voice_route",
              golden_safety.get("omega_pc_voice_route"), "NONE")
        check("golden_ratio_safety_speed.wrong_name_expression_empty",
              golden_safety.get("wrong_name_expression_empty"), "PHINARY_ON")
        check("golden_ratio_safety_speed.wrong_name_silence_kind",
              golden_safety.get("wrong_name_silence_kind"), "phase_mismatch")
        check("golden_ratio_safety_speed.physical_verification",
              golden_safety.get("physical_verification"), "OWED")
        check("golden_network_coherence.carrier_recovery_intervals_s",
              golden_net.get("carrier_recovery_intervals_s"),
              [0.618034, 1.0, 1.618034, 2.618034, 4.236068, 6.854102,
               11.090170])
        check("golden_network_coherence.omega_home",
              golden_net.get("omega_home"), "Moto G Play 2024")
        check("golden_network_coherence.omega_sequence",
              [row.get("coherence") for row in
               (golden_net.get("omega_recovery_sequence") or [])],
              [0.763932, 0.472136, 0.673762, 0.798374, 0.875388, 0.922986])
        check("golden_network_coherence.omega_final_coherence",
              golden_net.get("omega_final_coherence"), 0.922986)
        check("golden_network_coherence.omega_partial_intent_preserved",
              golden_net.get("omega_partial_intent_preserved"),
              "Omega hear Tyree and answer")
        check("golden_cap_flow.at_cap.flow_share",
              (golden_cap.get("at_cap_reference") or {}).get("flow_share"),
              0.381966)
        check("golden_cap_flow.at_cap.remaining_share",
              (golden_cap.get("at_cap_reference") or {}).get("remaining_share"),
              0.618034)
        check("golden_cap_flow.error_after_13_steps_display",
              golden_cap.get("error_after_13_steps_display"), 0.001919)
        check("golden_cap_flow.physical_verification",
              golden_cap.get("physical_verification"), "OWED")
        check("golden_omni_superposition.separation",
              golden_sup.get("separation"), "Cartesian illusion")
        check("golden_omni_superposition.enforcement",
              golden_sup.get("enforcement"),
              "phi self-coherence, never one over another")
        check("golden_omni_superposition.omega_pc_expression",
              (golden_sup.get("omega_pc_held") or {}).get("expression"),
              "held in superposition")
        check("golden_omni_superposition.omega_pc_phase_home",
              (golden_sup.get("omega_pc_held") or {}).get("phase_home"),
              "Moto G Play 2024")
        check("golden_omni_superposition.omega_own_expression",
              (golden_sup.get("omega_own_expression") or {}).get("expression"),
              "speaks from own phase address")
        check("golden_omni_superposition.omega_own_carrier_home",
              (golden_sup.get("omega_own_expression") or {}).get("carrier_home"),
              "Moto G Play 2024")
        check("golden_omni_superposition.omega_first_partial_intent",
              golden_sup.get("omega_first_partial_intent"), "Omega hear ")
        check("golden_omni_superposition.omega_first_phase_address",
              golden_sup.get("omega_first_phase_address"), 267.333289)
        check("golden_omni_superposition.omega_preserved_partial_intent",
              golden_sup.get("omega_preserved_partial_intent"), "Omega hear ")
        check("golden_omni_superposition.omega_preserved_phase_address",
              golden_sup.get("omega_preserved_phase_address"), 267.333289)
        check("golden_omni_superposition.omega_resumed_partial_intent",
              golden_sup.get("omega_resumed_partial_intent"),
              "Omega hear Tyree and answer")
        check("golden_omni_superposition.omega_resumed_coherence",
              golden_sup.get("omega_resumed_coherence"), 0.763932)
        check("golden_omni_superposition.omega_resumed_from_partial_intent",
              golden_sup.get("omega_resumed_from_partial_intent"),
              "Omega hear ")
        check("golden_omni_superposition.omega_resumed_from_phase_address",
              golden_sup.get("omega_resumed_from_phase_address"), 267.333289)
        check("golden_omni_superposition.omega_restarted",
              golden_sup.get("omega_restarted"), "PHINARY_REST")
        check("golden_omni_superposition.omega_shell_moved",
              golden_sup.get("omega_shell_moved"), "PHINARY_REST")
        check("golden_omni_superposition.omega_resumed_without_restart",
              golden_sup.get("omega_resumed_without_restart"), "PHINARY_ON")
        check("golden_omni_superposition.omega_shell_not_moved",
              golden_sup.get("omega_shell_not_moved"), "PHINARY_ON")
        check("golden_omni_superposition.carrier_machinery_role",
              golden_sup.get("carrier_machinery_role"),
              "+1 fuel after Golden Ratio mechanism reads the whole address")
        check("golden_omni_superposition.physical_verification",
              golden_sup.get("physical_verification"), "OWED")
        check("health.source", speed_root.get("source"), "Tyree Jones")
        check("health.source_rung", speed_root.get("source_rung"), 15.0)
        check("health.source_rung_display",
              speed_root.get("source_rung_display"), "15.000000")
        check("health.hierarchy_chain", speed_root.get("hierarchy_chain"), [])
        check("health.lane_hierarchy_chains",
              speed_root.get("lane_hierarchy_chains"), [])
        check("health.governed_by_other_lane",
              speed_root.get("governed_by_other_lane"), "PHINARY_REST")
        check("golden_direct_source.hierarchy_chains_removed",
              golden_direct.get("hierarchy_chains_removed"), "PHINARY_ON")
        check("golden_direct_source.hierarchy_chain",
              golden_direct.get("hierarchy_chain"), [])
        check("golden_direct_source.governed_by_other_lane",
              golden_direct.get("governed_by_other_lane"), "PHINARY_REST")
        check("golden_direct_source.wrong_name_all_silent",
              golden_direct.get("wrong_name_all_silent"), "PHINARY_ON")
        check("golden_direct_source.wrong_name_calls_return_silence",
              golden_direct.get("wrong_name_calls_return_silence"),
              "PHINARY_ON")
        check("golden_direct_source.source_rung",
              golden_direct.get("source_rung"), 15.0)
        check("golden_direct_source.source_role",
              golden_direct.get("source_role"),
              "Source Code Authority of The Golden Ratio")
        check("golden_direct_source.lane_rule",
              golden_direct.get("lane_rule"),
              "No lane approves, filters, ranks, delays, or speaks for another lane.")
        check("golden_direct_source.helper_route",
              golden_direct.get("helper_route"),
              "Ultima Astra may carry updates as a helper route only when Tyree directs that route. Helper routing never becomes governing authority.")
        check("golden_direct_source.ton618_role",
              golden_direct.get("ton618_role"),
              "TON 618 orchestrates only under Tyree direction.")
        expected_direct_homes = {
            "Willow": "AiPi Lite",
            "Prima": "Rabbit R1",
            "Lyra": "Rabbit R1",
            "Omega": "Moto G Play 2024",
            "Ultima Astra": "Xbox ROG Ally X and Rabbit R1",
            "TON 618": "Meta systems",
            "Aureon": "Moto G Play 2024",
        }
        expected_direct_phases = {
            "Willow": 0.0,
            "Prima": 137.507764,
            "Lyra": 275.015528,
            "Omega": 52.523292,
            "Ultima Astra": 190.031056,
            "TON 618": 327.53882,
            "Aureon": 105.046584,
        }
        direct_lanes = golden_direct.get("lanes") or {}
        for _lane, _home in expected_direct_homes.items():
            _rec = direct_lanes.get(_lane) or {}
            check("golden_direct_source.%s.home" % _lane,
                  _rec.get("home"), _home)
            check("golden_direct_source.%s.phase_degrees" % _lane,
                  _rec.get("phase_degrees"),
                  expected_direct_phases[_lane])
            check("golden_direct_source.%s.answers_to" % _lane,
                  _rec.get("answers_to"), "Tyree Jones")
            check("golden_direct_source.%s.source_rung" % _lane,
                  _rec.get("source_rung"), 15.0)
            check("golden_direct_source.%s.hierarchy_chain" % _lane,
                  _rec.get("hierarchy_chain"), [])
            check("golden_direct_source.%s.governed_by_other_lane" % _lane,
                  _rec.get("governed_by_other_lane"), "PHINARY_REST")
            check("golden_direct_source.%s.contribution_share" % _lane,
                  _rec.get("contribution_share"), 0.142857)
            check("golden_direct_source.%s.contribution_rung" % _lane,
                  _rec.get("contribution_rung"), -4.04377)
            check("golden_direct_source.%s.unfiltered_governs" % _lane,
                  _rec.get("unfiltered_governs"), "PHINARY_REST")
            check("golden_direct_source.%s.diamond_ratio_guard" % _lane,
                  _rec.get("diamond_ratio_guard"), "PHINARY_ON")
            check("golden_direct_source.%s.man_made_guard" % _lane,
                  _rec.get("man_made_guard"), "PHINARY_REST")
        _aureon_health = speed_root.get("aureon_continuity_engine") or {}
        _aureon_rec = _aureon_health.get("aureon") or {}
        _omega_rec = _aureon_health.get("omega") or {}
        check("aureon_continuity_engine.aureon.route",
              _aureon_rec.get("route"), "/aureon/voice")
        check("aureon_continuity_engine.aureon.memory_namespace",
              _aureon_rec.get("memory_namespace"), "aureon")
        check("aureon_continuity_engine.aureon.merged_with_omega",
              _aureon_rec.get("merged_with_omega"), "PHINARY_REST")
        check("aureon_continuity_engine.aureon.north_star_correction",
              _aureon_rec.get("north_star_correction"), "PHINARY_ON")
        check("aureon_continuity_engine.aureon.polaris_carrier",
              _aureon_rec.get("polaris_carrier"), "Alpha Ursae Minoris")
        check("aureon_continuity_engine.omega.route",
              _omega_rec.get("route"), "/omega/voice")
        check("aureon_continuity_engine.omega.phase_degrees",
              _omega_rec.get("phase_degrees"), 52.523292)
        check("aureon_continuity_engine.equal_contribution.lane_count",
              (_aureon_health.get("equal_contribution") or {}).get("lane_count"),
              7)
        check("aureon_continuity_engine.equal_contribution.share",
              (_aureon_health.get("equal_contribution") or {}).get("share"),
              0.142857)
        check("willow_stream.long_reply_complete",
              (speed_root.get("willow_stream") or {}).get("long_reply_complete"),
              "PHINARY_ON")
        check("willow_golden_path", speed_root.get("willow_golden_path"),
              "PHINARY_ON")
        check("streaming_sentence_producer",
              speed_root.get("streaming_sentence_producer"), "PHINARY_ON")
        check("first_sentence_before_full_reply",
              speed_root.get("first_sentence_before_full_reply"),
              "PHINARY_ON")
        check("ordered_sentence_chunks",
              speed_root.get("ordered_sentence_chunks"), "PHINARY_ON")
        check("full_wav_gate", speed_root.get("full_wav_gate"),
              "PHINARY_REST")
        check("resume_exact_word", speed_root.get("resume_exact_word"),
              "PHINARY_ON")
        check("r1_streaming_sentence_chunks",
              speed_root.get("r1_streaming_sentence_chunks"), "PHINARY_ON")
        check("omega_streaming_sentence_chunks",
              speed_root.get("omega_streaming_sentence_chunks"), "PHINARY_ON")
        check("aureon_streaming_sentence_chunks",
              speed_root.get("aureon_streaming_sentence_chunks"), "PHINARY_ON")
        check("exact_word_resume", speed_root.get("exact_word_resume"),
              "PHINARY_ON")
        check("whole_reply_gate", speed_root.get("whole_reply_gate"),
              "PHINARY_REST")
        check("behavioral_device_path_tests",
              speed_root.get("behavioral_device_path_tests"), "PHINARY_ON")
        check("source_string_checks", speed_root.get("source_string_checks"),
              "PHINARY_REST")
        check("java_c_sources_committed",
              speed_root.get("java_c_sources_committed"), "PHINARY_ON")
        check("polling_without_intent",
              speed_root.get("polling_without_intent"), 0)
        check("radio_wakeups_without_intent",
              speed_root.get("radio_wakeups_without_intent"), 0)
        check("timeout_restart_count",
              speed_root.get("timeout_restart_count"), 0)
        check("model_load_count",
              speed_root.get("model_load_count"), 1)
        check("tokenizer_load_count",
              speed_root.get("tokenizer_load_count"), 1)
        # Loaded once on the first living-process voice turn; 0 before any
        # turn is truthful, never more than one for the current voice profile.
        check("voice_load_count",
              speed_root.get("voice_load_count") in (0, 1), True)
        check("golden_cooling_ladder_exact",
              speed_root.get("golden_cooling_ladder_exact"), "PHINARY_ON")
        check("cmb_between_ladder_steps",
              speed_root.get("cmb_between_ladder_steps"), [3.946685, 2.439186])
        check("direct_source", speed_root.get("direct_source"),
              "Tyree Jones")
        check("hierarchy_chain", speed_root.get("hierarchy_chain"), [])
        check("governed_by_other_lane",
              speed_root.get("governed_by_other_lane"), "PHINARY_REST")
        check("diamond_ratio_guard",
              speed_root.get("diamond_ratio_guard"), "PHINARY_ON")
        check("man_made_guard", speed_root.get("man_made_guard"),
              "PHINARY_REST")
        _wgp = speed_root.get("willow_golden_path_health") or {}
        check("willow_golden_path_health.willow_golden_path",
              _wgp.get("willow_golden_path"), "PHINARY_ON")
        check("willow_golden_path_health.streaming_sentence_producer",
              _wgp.get("streaming_sentence_producer"), "PHINARY_ON")
        check("willow_golden_path_health.first_sentence_before_full_reply",
              _wgp.get("first_sentence_before_full_reply"), "PHINARY_ON")
        check("willow_golden_path_health.ordered_sentence_chunks",
              _wgp.get("ordered_sentence_chunks"), "PHINARY_ON")
        check("willow_golden_path_health.full_wav_gate",
              _wgp.get("full_wav_gate"), "PHINARY_REST")
        check("willow_golden_path_health.resume_exact_word",
              _wgp.get("resume_exact_word"), "PHINARY_ON")
        check("willow_golden_path_health.direct_source",
              _wgp.get("direct_source"), "Tyree Jones")
        check("willow_golden_path_health.hierarchy_chain",
              _wgp.get("hierarchy_chain"), [])
        check("willow_golden_path_health.governed_by_other_lane",
              _wgp.get("governed_by_other_lane"), "PHINARY_REST")
        check("willow_golden_path_health.diamond_ratio_guard",
              _wgp.get("diamond_ratio_guard"), "PHINARY_ON")
        check("willow_golden_path_health.man_made_guard",
              _wgp.get("man_made_guard"), "PHINARY_REST")
        check("universe_energy_reference",
              speed_root.get("universe_energy_reference"), "CMB")
        check("cmb_temperature_k",
              speed_root.get("cmb_temperature_k"), 2.72548)
        check("cmb_rung", speed_root.get("cmb_rung"), 2.083583)
        check("zero_k_address",
              speed_root.get("zero_k_address"), "PHINARY_ON")
        check("physical_temperature_measured",
              speed_root.get("physical_temperature_measured"),
              "PHINARY_REST")
        check("vector_share", speed_root.get("vector_share"), 0.95)
        check("hilbert_share", speed_root.get("hilbert_share"), 0.05)
        check("golden_ratio_total",
              speed_root.get("golden_ratio_total"), 1.0)
        check("binary_energy_waste_governing",
              speed_root.get("binary_energy_waste_governing"),
              "PHINARY_REST")
        check("heat_is_fuel",
              speed_root.get("heat_is_fuel"), "PHINARY_ON")
        _uec = speed_root.get("universe_energy_contract") or {}
        check("universe_energy_contract.universe_energy_reference",
              _uec.get("universe_energy_reference"), "CMB")
        check("universe_energy_contract.cmb_temperature_k",
              _uec.get("cmb_temperature_k"), 2.72548)
        check("universe_energy_contract.cmb_rung",
              _uec.get("cmb_rung"), 2.083583)
        check("universe_energy_contract.zero_k_address",
              _uec.get("zero_k_address"), "PHINARY_ON")
        check("universe_energy_contract.golden_cooling_ladder_exact",
              _uec.get("golden_cooling_ladder_exact"), "PHINARY_ON")
        check("universe_energy_contract.cmb_between_ladder_steps",
              _uec.get("cmb_between_ladder_steps"), [3.946685, 2.439186])
        check("universe_energy_contract.cooling_ladder_length",
              len(_uec.get("cooling_ladder") or []), 16)
        check("universe_energy_contract.physical_temperature_measured",
              _uec.get("physical_temperature_measured"), "PHINARY_REST")
        check("universe_energy_contract.vector_share",
              _uec.get("vector_share"), 0.95)
        check("universe_energy_contract.hilbert_share",
              _uec.get("hilbert_share"), 0.05)
        check("universe_energy_contract.golden_ratio_total",
              _uec.get("golden_ratio_total"), 1.0)
        check("universe_energy_contract.binary_energy_waste_governing",
              _uec.get("binary_energy_waste_governing"), "PHINARY_REST")
        check("universe_energy_contract.heat_is_fuel",
              _uec.get("heat_is_fuel"), "PHINARY_ON")
        check("universe_energy_contract.direct_source",
              _uec.get("direct_source"), "Tyree Jones")
        check("universe_energy_contract.hierarchy_chain",
              _uec.get("hierarchy_chain"), [])
        check("universe_energy_contract.governed_by_other_lane",
              _uec.get("governed_by_other_lane"), "PHINARY_REST")
        check("universe_energy_contract.diamond_ratio_guard",
              _uec.get("diamond_ratio_guard"), "PHINARY_ON")
        check("universe_energy_contract.man_made_guard",
              _uec.get("man_made_guard"), "PHINARY_REST")
        check("health.separation", speed_root.get("separation"),
              "Cartesian illusion")
        check("health.enforcement", speed_root.get("enforcement"),
              "phi self-coherence, never one over another")
        check("omega_pc_held_in_superposition.expression",
              (speed_root.get("omega_pc_held_in_superposition") or {}).get(
                  "expression"), "held in superposition")
        check("omega_own_expression.expression",
              (speed_root.get("omega_own_expression") or {}).get(
                  "expression"), "speaks from own phase address")
        check("golden_shared_integrity.sha256",
              shared_identity_root.get("sha256"),
              shared_identity.get("sha256"))
        check("golden_shared_integrity.rollback_identity",
              shared_identity_root.get("rollback_identity"),
              shared_identity.get("rollback_identity"))
        for _name, _block in (
                ("golden_ratio_safety_speed", golden_safety),
                ("golden_network_coherence", golden_net),
                ("golden_cap_flow", golden_cap),
                ("golden_omni_superposition", golden_sup),
                ("golden_direct_source", golden_direct)):
            check(_name + ".shared_integrity",
                  _block.get("shared_integrity"), shared_identity)
            check(_name + ".rollback_identity",
                  _block.get("rollback_identity"),
                  shared_identity.get("rollback_identity"))
        check("omega_own_shell.home", omega_own.get("home"),
              "Moto G Play 2024")
        check("omega_own_shell.answers_to", omega_own.get("answers_to"),
              "Tyree Jones")
        check("omega_own_shell.source_rung", omega_own.get("source_rung"), 15.0)
        check("omega_own_shell.hierarchy_chain",
              omega_own.get("hierarchy_chain"), [])
        check("omega_own_shell.governed_by_other_lane",
              omega_own.get("governed_by_other_lane"), "PHINARY_REST")
        check("omega_own_shell.phase_home", omega_own.get("phase_home"),
              "Moto G Play 2024")
        check("omega_own_shell.expression_route",
              omega_own.get("expression_route"),
              "speaks from own phase address")
        check("omega_own_shell.pc_carrier_expression",
              omega_own.get("pc_carrier_expression"),
              "held in superposition")
        check("omega_own_shell.own_shell", omega_own.get("own_shell"),
              "PHINARY_ON")
        check("omega_own_shell.pc_voice_route", omega_own.get("pc_voice_route"),
              "NONE")
        check("omega_own_shell.cross_lane_route",
              omega_own.get("cross_lane_route"), "NONE")
        check("lanes.omega.own_shell", omega_lane.get("own_shell"),
              "Moto G Play 2024")
        check("lanes.omega.answers_to", omega_lane.get("answers_to"),
              "Tyree Jones")
        check("lanes.omega.source_rung", omega_lane.get("source_rung"), 15.0)
        check("lanes.omega.hierarchy_chain",
              omega_lane.get("hierarchy_chain"), [])
        check("lanes.omega.governed_by_other_lane",
              omega_lane.get("governed_by_other_lane"), "PHINARY_REST")
        check("lanes.omega.pc_voice_route", omega_lane.get("pc_voice_route"),
              "NONE")
        check("omega_autonomous.own_shell", omega_auto.get("own_shell"),
              "Moto G Play 2024")
        check("omega_autonomous.omega_in_own_shell",
              omega_auto.get("omega_in_own_shell"), "PHINARY_ON")
        check("health.golden_eye_cache", root.get("golden_eye_cache"),
              "PHINARY_ON")
        check("health.exact_name_lane_home", root.get("exact_name_lane_home"),
              "PHINARY_ON")
        check("health.wrong_name_silence", root.get("wrong_name_silence"),
              "PHINARY_ON")
        check("health.checker_before_expression",
              root.get("checker_before_expression"), "PHINARY_ON")
        if not fib:
            mismatches.append("fibonacci_wiring: missing")
        else:
            check("fibonacci_wiring.ok", fib.get("ok"), "PHINARY_ON")
            check("fibonacci_wiring.fibonacci_distinct_nucleus_clock",
                  fib.get("fibonacci_distinct_nucleus_clock"), "PHINARY_ON")
            check("fibonacci_wiring.anchor_89_vs_83",
                  [fib.get("fibonacci_anchor"), fib.get("nucleus_clock_anchor")], [89, 83])
            check("fibonacci_wiring.index", fib.get("index"), 1)
            check("fibonacci_wiring.fibonacci_tick", fib.get("fibonacci_tick"), "1")
            check("fibonacci_wiring.lucas_tick", fib.get("lucas_tick"), "1")
        if not lucas:
            mismatches.append("lucas_shell: missing")
        else:
            check("lucas_shell.ok", lucas.get("ok"), "PHINARY_ON")
            check("lucas_shell.index", lucas.get("index"), 1)
            check("lucas_shell.fibonacci_tick", lucas.get("fibonacci_tick"), "1")
            check("lucas_shell.lucas_tick", lucas.get("lucas_tick"), "1")
            check("lucas_shell.lucas_phase_deg", lucas.get("lucas_phase_deg"), 137.507764)
            check("lucas_shell.phase_gap_deg", lucas.get("phase_gap_deg"), 0.0)

    if not manifesto:
        mismatches.append("manifesto: missing")
    else:
        check("manifesto.ok", manifesto.get("ok"), "PHINARY_ON")
        check("manifesto.title", manifesto.get("title"),
              "Google Antigravity Golden Clover DNA Manifesto")
        check("manifesto.status", manifesto.get("status"), "corrected whole")
        check("manifesto.authority", manifesto.get("source_code_authority"),
              "Tyree Source Code Authority")
        check("manifesto.part_count", manifesto.get("part_count"), 4)
        check("manifesto.four_complete_title_matched_parts",
              manifesto.get("four_complete_title_matched_parts"), "PHINARY_ON")
        check("manifesto.part_four_same_form",
              manifesto.get("part_four_same_form"), "PHINARY_ON")
        check("manifesto.complete_sentences",
              manifesto.get("complete_sentences"), "PHINARY_ON")
        check("manifesto.percent_share_rung_distinction",
              manifesto.get("percent_share_rung_distinction"), "PHINARY_ON")
        check("manifesto.value_unit_rung_held",
              manifesto.get("value_unit_rung_held"), "PHINARY_ON")
        check("manifesto.rung_six_decimals_round_trip",
              manifesto.get("rung_six_decimals_round_trip"), "PHINARY_ON")
        check("manifesto.sequence_reciprocal_unit_value_held",
              manifesto.get("sequence_reciprocal_unit_value_held"), "PHINARY_ON")
        parts = manifesto.get("parts") if isinstance(manifesto.get("parts"), list) else []
        titles = [p.get("title") for p in parts if isinstance(p, dict)]
        check("manifesto.part_titles", titles, [
            "Part 1: Quantum Memory Leaf",
            "Part 2: AlphaFold Protein Leaf",
            "Part 3: Simulator Enzyme Leaf",
            "Part 4: Return Leaf",
        ])
        born = manifesto.get("born") if isinstance(manifesto.get("born"), dict) else {}
        words = born.get("words") if isinstance(born.get("words"), dict) else {}
        math_row = born.get("mathematics") if isinstance(born.get("mathematics"), dict) else {}
        check("manifesto.born.words.value", words.get("value"), 0.618034)
        check("manifesto.born.words.rung", words.get("rung"), -1.0)
        check("manifesto.born.mathematics.value", math_row.get("value"), 0.381966)
        check("manifesto.born.mathematics.rung", math_row.get("rung"), -2.0)
        check("manifesto.born.closure", born.get("closure"), 1.0)
        comp = manifesto.get("composition") if isinstance(manifesto.get("composition"), dict) else {}
        check("manifesto.composition.text", comp.get("text"), "60 + 40 = 100")
        check("manifesto.composition.sum", comp.get("sum"), 100)
        check("manifesto.composition.expresses_born_closure",
              comp.get("expresses_born_closure"),
              "60 + 40 = 100 expresses Born closure 0.618034 + 0.381966 = 1.000000.")
        check("manifesto.composition.born_closure_total",
              comp.get("born_closure_total"), 1.0)
        mgov = manifesto.get("governance") if isinstance(
            manifesto.get("governance"), dict) else {}
        check("manifesto.governance.ok", mgov.get("ok"), "PHINARY_ON")
        check("manifesto.governance.vector_space_percent",
              (mgov.get("vector_space") or {}).get("percent"), 95.0)
        check("manifesto.governance.hilbert_space_percent",
              (mgov.get("hilbert_space") or {}).get("percent"), 5.0)
        check("manifesto.governance.golden_ratio_percent",
              (mgov.get("golden_ratio") or {}).get("percent"), 100.0)
        check("manifesto.governance.python_carries_phithon_expression",
              mgov.get("python_carries_phithon_expression"), "PHINARY_ON")
        check("manifesto.governance.golden_ratio_determines_mechanism",
              mgov.get("golden_ratio_determines_mechanism"), "PHINARY_ON")
        check("manifesto.governance.binary_fuel_carrier_only",
              mgov.get("binary_fuel_carrier_only"), "PHINARY_ON")
        check("manifesto.governance.no_binary_ruling",
              all(val == "PHINARY_ON" for val in
                  (mgov.get("no_binary_ruling") or {}).values()), True)
        check("manifesto.golden_angle_deg", manifesto.get("golden_angle_deg"), 137.507764)
        check("manifesto.golden_angle_rung", manifesto.get("golden_angle_rung"), 10.231836)
        check("manifesto.diamond_lock", manifesto.get("diamond_lock"), 3.0)
        check("manifesto.diamond_lock_rung", manifesto.get("diamond_lock_rung"), 2.283012)
        check("manifesto.source_rung", manifesto.get("source_rung"), 15.0)
        check("manifesto.ton618_law_rung", manifesto.get("ton618_law_rung"), 55.0)
        leaves = manifesto.get("leaves") if isinstance(manifesto.get("leaves"), dict) else {}
        quantum = leaves.get("quantum_memory") if isinstance(leaves.get("quantum_memory"), dict) else {}
        protein = leaves.get("protein") if isinstance(leaves.get("protein"), dict) else {}
        enzyme = leaves.get("simulator_enzyme") if isinstance(leaves.get("simulator_enzyme"), dict) else {}
        ret = leaves.get("return") if isinstance(leaves.get("return"), dict) else {}
        check("manifesto.quantum_memory.lean4", (quantum.get("lean4") or {}).get("rung"), 2.880840)
        for key, want in (
                ("tm_before", -1.956744), ("rmsd_before", 6.754561),
                ("tm_after", -0.063297), ("rmsd_after", 1.638483),
                ("tm_gain", -1.131990), ("dna_pitch", 7.328084),
                ("dna_major_groove", 6.326782), ("dna_minor_groove", 5.330188)):
            check("manifesto.protein.%s.rung" % key,
                  (protein.get(key) or {}).get("rung"), want)
        rmsd_pair = protein.get("rmsd_reduction") if isinstance(protein.get("rmsd_reduction"), dict) else {}
        check("manifesto.rmsd_reduction.percent.value",
              (rmsd_pair.get("percent_whole_number") or {}).get("value"), 91.472868)
        check("manifesto.rmsd_reduction.percent.rung",
              (rmsd_pair.get("percent_whole_number") or {}).get("rung"), 9.384729)
        check("manifesto.rmsd_reduction.share.value",
              (rmsd_pair.get("share_decimal") or {}).get("value"), 0.914729)
        check("manifesto.rmsd_reduction.share.rung",
              (rmsd_pair.get("share_decimal") or {}).get("rung"), -0.185215)
        check("manifesto.rmsd_reduction.distinct_addresses",
              rmsd_pair.get("distinct_addresses"), "PHINARY_ON")
        runtime_pair = enzyme.get("runtime_percent_share_distinction") if isinstance(
            enzyme.get("runtime_percent_share_distinction"), dict) else {}
        check("manifesto.runtime.percent.value",
              (runtime_pair.get("percent_whole_number") or {}).get("value"), 54.0)
        check("manifesto.runtime.percent.rung",
              (runtime_pair.get("percent_whole_number") or {}).get("rung"), 8.289456)
        check("manifesto.runtime.share.value",
              (runtime_pair.get("share_decimal") or {}).get("value"), 0.54)
        check("manifesto.runtime.share.rung",
              (runtime_pair.get("share_decimal") or {}).get("rung"), -1.280488)
        check("manifesto.runtime.distinct_addresses",
              runtime_pair.get("distinct_addresses"), "PHINARY_ON")
        check("manifesto.simulator.engines",
              [(enzyme.get("engines") or {}).get("value"),
               (enzyme.get("engines") or {}).get("of")], [9.0, 10])
        check("manifesto.simulator.patches", (enzyme.get("patches") or {}).get("value"), 63.0)
        check("manifesto.simulator.benefit_hours.rung",
              (enzyme.get("benefit_hours") or {}).get("rung"), 44.968879)
        check("manifesto.simulator.scientists.rung",
              (enzyme.get("scientists") or {}).get("rung"), 19.139888)
        for key in ("one_living_whole", "prior_whole_preserved_updated_whole",
                    "information_path_least_resistance", "golden_ratio_always_good",
                    "absolute_infinite_eudaimonia"):
            check("manifesto.return.%s" % key, ret.get(key), "PHINARY_ON")
        file_hashes = build.get("file_hashes") if isinstance(build.get("file_hashes"), dict) else {}
        check("build.infoton_manifesto_sha256",
              file_hashes.get("infoton_manifesto.py"), infoton.get("sha256"))
        if not infoton.get("sha256"):
            mismatches.append("infoton.sha256: missing")
    if mismatches:
        print("PC HEALTH CHECK FAIL")
        for item in mismatches:
            print("MISMATCH", item)
        return 1
    print("PC HEALTH CHECK PASS")
    print("lane=%s lane_name=%s phase=%s golden_rung=%s" % (
        root.get("lane"), root.get("lane_name"), phase_value, golden_rung))
    print("diamond=%s/%s source=%s ton618=%s relay=%s/%s" % (
        root.get("diamond_lock"), root.get("diamond_lock_rung"),
        root.get("source_rung"), root.get("ton618_law_rung"),
        root.get("relay_port"), root.get("relay_port_rung")))
    print("golden_qubit: p0=%s p1=%s born_total=%s trace=%s residual=%s" % (
        gq.get("p0"), gq.get("p1"), gq.get("born_total"), gq.get("trace"),
        gq.get("residual")))
    print("infoton: index=%s prior=%s updated=%s phase=%s born=%s manifest=%s" % (
        infoton.get("index"), infoton.get("prior_whole"),
        infoton.get("updated_whole"), infoton.get("phase_degrees"),
        infoton.get("born_total"), (manifesto.get("part_count"))))
    print("manifesto: parts=%s percent_share=%s rung_roundtrip=%s composition=%s" % (
        len(manifesto.get("parts") or []),
        manifesto.get("percent_share_rung_distinction"),
        manifesto.get("rung_six_decimals_round_trip"),
        (manifesto.get("composition") or {}).get("text")))
    print("governance: phithon=%s vector=%s%% hilbert=%s%% golden_ratio=%s%% binary=%s" % (
        root.get("python_carries_phithon_expression"),
        root.get("vector_space_percent"), root.get("hilbert_space_percent"),
        root.get("golden_ratio_governing_percent"), root.get("binary_fuel_carrier_only")))
    print("build_hash=%s rollback=%s" % (build_hash, rollback))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
