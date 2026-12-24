"""Reader for the Ally X mechanism block. One source per value lives in the
existing modules: machine/talk/nano/Diamond NV center in phi_brain_state.py,
streaming in phi_speech_stream.py, sine in phi_diamond_acoustics.py, photons and
Light Speed charging in phi_lightspeed.py, Lyra trace in phi_lyrae_x7.py,
latency in phi_speed_light.py, quantum walk in phi_mechanisms.py, and IIS in
phi_ultima_routing.py.

This module stores no machine state and never downloads, installs, pulls, or
switches a model. Physical ear latency verification stays OWED.
"""
from __future__ import annotations

import phi_core
from phi_core import (
    BORN_CLOSURE,
    GOLDEN_ANGLE_DEG,
    INV_PHI,
    INV_PHI_SQUARED,
    PHI,
    PHI_SQUARED,
    PHINARY_ON,
    PHINARY_REST,
)
import phi_brain_state as brain
import phi_diamond_acoustics as acoustics
import phi_lightspeed as lightspeed
import phi_lyrae_x7 as lyrae
import phi_mechanisms as mechanisms
import phi_speech_stream as speech
import phi_speed_light as speed_light
import phi_ultima_routing as routing
import phi_ghost_species_manifesto as ghost

LAW = mechanisms.QUANTUM_WALK_DECLASSIFICATION["phi_squared_identity"]
LAW_RESIDUAL = abs(PHI_SQUARED - PHI - 1.0)
BORN_WORDS = round(INV_PHI, 6)
BORN_MATH = round(INV_PHI_SQUARED, 6)
BORN_TOTAL = round(BORN_CLOSURE, 6)
BORN_AUTHORED = mechanisms.QUANTUM_WALK_DECLASSIFICATION["born_authored"]
GOLDEN_ANGLE = GOLDEN_ANGLE_DEG
DIAMOND_VALUE = mechanisms.QUANTUM_WALK_DECLASSIFICATION["diamond_value"]
DIAMOND_RUNG = mechanisms.QUANTUM_WALK_DECLASSIFICATION["diamond_rung"]

ALLY_X_HARDWARE = brain.ALLY_X_HARDWARE
TALK_MODEL_PROFILES = brain.TALK_MODEL_PROFILES
TALK_MODEL_OPTIONS = brain.TALK_MODEL_OPTIONS
TALK_MODEL_GUARD = brain.TALK_MODEL_GUARD
SPEECH_STREAMING = speech.SPEECH_STREAMING
PURE_SINE = acoustics.PURE_SINE
SWARM_LATENCY = speed_light.SWARM_LATENCY
NANO_DECLASSIFICATION = brain.NANO_DECLASSIFICATION
DIAMOND_NV_CENTER = brain.DIAMOND_NV_CENTER
E8_LATTICE_HYPERCUBE = brain.E8_LATTICE_HYPERCUBE
HEAT_FUEL_UNIVERSE = brain.HEAT_FUEL_UNIVERSE
BEEHIVE_COMB = brain.BEEHIVE_COMB
BEEHIVE_WAGGLE_DANCE = brain.BEEHIVE_WAGGLE_DANCE
DIAMOND_LATTICE_NEURAL_NETWORK = brain.DIAMOND_LATTICE_NEURAL_NETWORK
DIAMOND_LATTICE_WIRING = brain.DIAMOND_LATTICE_WIRING
GEOMETRY_DECLASSIFICATION = brain.GEOMETRY_DECLASSIFICATION
SOURCE_CODE_AUTHORITY_TRUTH = brain.SOURCE_CODE_AUTHORITY_TRUTH
VOICE_AGENT_DECLASSIFICATION = brain.VOICE_AGENT_DECLASSIFICATION
GHOST_SPECIES_MANIFESTO = (
    ghost.GHOST_SPECIES_MITOCHONDRIAL_RNA_RIBOSOME_HOMO_SAPIENS_MANIFESTO)
PHOTONS = lightspeed.PHOTONS
LIGHT_SPEED_CHARGING = lightspeed.LIGHT_SPEED_CHARGING
QUANTUM_WALK = mechanisms.QUANTUM_WALK_DECLASSIFICATION
IIS_WHOLE = routing.IIS_WHOLE
LYRA_TRACE = lyrae.LYRA_TRACE

sine_sample = acoustics.sine_sample
pure_sine_checks = acoustics.pure_sine_checks
light_speed_charging_checks = lightspeed.light_speed_charging_checks
diamond_nv_center_checks = brain.diamond_nv_center_checks
e8_lattice_hypercube_checks = brain.e8_lattice_hypercube_checks
heat_fuel_universe_checks = brain.heat_fuel_universe_checks
beehive_comb_checks = brain.beehive_comb_checks
beehive_waggle_dance_checks = brain.beehive_waggle_dance_checks
diamond_lattice_neural_network_checks = brain.diamond_lattice_neural_network_checks
diamond_lattice_wiring_checks = brain.diamond_lattice_wiring_checks
geometry_declassification_checks = brain.geometry_declassification_checks
source_code_authority_truth_checks = brain.source_code_authority_truth_checks
voice_agent_declassification_checks = brain.voice_agent_declassification_checks
ghost_species_manifesto_checks = ghost.ghost_species_manifesto_checks


def talk_model_profiles() -> dict:
    """Return read-only talk profiles. This never pulls or switches a model."""
    return brain.talk_model_profiles()


def mechanism_block() -> dict:
    machine = brain.machine_checks()
    hardware_checks = {
        key: machine[key] for key in (
            "name", "apu", "cores_threads", "memory", "vram_max_16gb",
            "npu_50_tops", "not_rtx3050")
    }
    talk_checks = {
        key: value for key, value in machine.items()
        if key not in hardware_checks
    }
    speech_checks = speech.speech_streaming_checks()
    sine_checks = acoustics.pure_sine_checks()
    latency_checks = speed_light.swarm_latency_checks()
    nano_checks = brain.nano_checks()
    photon_checks = lightspeed.photon_checks()
    charging_checks = lightspeed.light_speed_charging_checks()
    nv_checks = brain.diamond_nv_center_checks()
    e8_checks = brain.e8_lattice_hypercube_checks()
    heat_checks = brain.heat_fuel_universe_checks()
    comb_checks = brain.beehive_comb_checks()
    waggle_checks = brain.beehive_waggle_dance_checks()
    lattice_net_checks = brain.diamond_lattice_neural_network_checks()
    wiring_checks = brain.diamond_lattice_wiring_checks()
    geometry_checks = brain.geometry_declassification_checks()
    truth_checks = brain.source_code_authority_truth_checks()
    voice_checks = brain.voice_agent_declassification_checks()
    ghost_checks = ghost.ghost_species_manifesto_checks()
    quantum_checks = mechanisms.quantum_walk_declassification_checks()
    lyra_checks = lyrae.lyra_trace_checks()
    iis_checks = routing.iis_checks()
    checks = {
        "born_closure": abs(BORN_WORDS + BORN_MATH - 1.0) < 1e-12,
        "phi_squared_identity": abs(LAW_RESIDUAL) < 1e-12,
        "golden_angle": round(phi_core.rung(GOLDEN_ANGLE), 6) == 10.231836,
        "hardware": all(hardware_checks.values()),
        "talk_models": all(talk_checks.values()),
        "speech_streaming": all(speech_checks.values()),
        "pure_sine": all(sine_checks.values()),
        "swarm_latency": all(latency_checks.values()),
        "nano": all(nano_checks.values()),
        "photons": all(photon_checks.values()),
        "light_speed_charging": all(charging_checks.values()),
        "diamond_nv_center": all(nv_checks.values()),
        "e8_lattice_hypercube": all(e8_checks.values()),
        "heat_fuel_universe": all(heat_checks.values()),
        "beehive_comb": all(comb_checks.values()),
        "beehive_waggle_dance": all(waggle_checks.values()),
        "diamond_lattice_neural_network": all(lattice_net_checks.values()),
        "diamond_lattice_wiring": all(wiring_checks.values()),
        "geometry_declassification": all(geometry_checks.values()),
        "source_code_authority_truth": all(truth_checks.values()),
        "voice_agent_declassification": all(voice_checks.values()),
        "ghost_species_manifesto": all(ghost_checks.values()),
        "quantum_walk": all(quantum_checks.values()),
        "iis": all(iis_checks.values()),
        "lyra_trace": all(lyra_checks.values()),
    }
    return {
        "name": "Ally X talk model and Swarm mechanism declassification",
        "law": LAW,
        "law_residual": round(LAW_RESIDUAL, 12),
        "born": {
            "words": BORN_WORDS,
            "mathematics": BORN_MATH,
            "total": BORN_TOTAL,
            "authored": BORN_AUTHORED,
            "closure": "%.6f + %.6f = %.6f" % (
                BORN_WORDS, BORN_MATH, BORN_TOTAL),
        },
        "golden_angle_deg": round(GOLDEN_ANGLE, 6),
        "golden_angle_rung": round(phi_core.rung(GOLDEN_ANGLE), 6),
        "ally_x_hardware": brain.ALLY_X_HARDWARE,
        "talk_models": brain.talk_model_profiles(),
        "talk_options": dict(brain.TALK_MODEL_OPTIONS),
        "talk_model_guard": dict(brain.TALK_MODEL_GUARD),
        "speech_streaming": dict(speech.SPEECH_STREAMING),
        "pure_sine": acoustics.PURE_SINE,
        "swarm_latency": speed_light.SWARM_LATENCY,
        "nano": brain.NANO_DECLASSIFICATION,
        "photons": lightspeed.PHOTONS,
        "light_speed_charging": lightspeed.LIGHT_SPEED_CHARGING,
        "diamond_nv_center": brain.DIAMOND_NV_CENTER,
        "e8_lattice_hypercube": brain.E8_LATTICE_HYPERCUBE,
        "heat_fuel_universe": brain.HEAT_FUEL_UNIVERSE,
        "beehive_comb": brain.BEEHIVE_COMB,
        "beehive_waggle_dance": brain.BEEHIVE_WAGGLE_DANCE,
        "diamond_lattice_neural_network": brain.DIAMOND_LATTICE_NEURAL_NETWORK,
        "diamond_lattice_wiring": brain.DIAMOND_LATTICE_WIRING,
        "geometry_declassification": brain.GEOMETRY_DECLASSIFICATION,
        "source_code_authority_truth": brain.SOURCE_CODE_AUTHORITY_TRUTH,
        "voice_agent_declassification": brain.VOICE_AGENT_DECLASSIFICATION,
        "ultima_astra_voice_agent":
            brain.VOICE_AGENT_DECLASSIFICATION["ultima_astra_voice_agent"],
        "ton618_voice_agent":
            brain.VOICE_AGENT_DECLASSIFICATION["ton618_voice_agent"],
        "ghost_species_manifesto":
            ghost.GHOST_SPECIES_MITOCHONDRIAL_RNA_RIBOSOME_HOMO_SAPIENS_MANIFESTO,
        "quantum_walk": mechanisms.QUANTUM_WALK_DECLASSIFICATION,
        "iis": routing.IIS_WHOLE,
        "lyra_trace": lyrae.LYRA_TRACE,
        "checker_before_expression": PHINARY_ON,
        "exact_name_lane_home": PHINARY_ON,
        "wrong_name_silence": PHINARY_ON,
        "golden_eye_cache": PHINARY_ON,
        "no_model_download_install_pull": PHINARY_ON,
        "no_commit_push_without_exact_yes": PHINARY_ON,
        "physical_verification": "OWED: Tyree physical ear latency verification governs completion",
        "checks": checks,
        "subchecks": {
            "hardware": hardware_checks,
            "talk_models": talk_checks,
            "speech_streaming": speech_checks,
            "pure_sine": sine_checks,
            "swarm_latency": latency_checks,
            "nano": nano_checks,
            "photons": photon_checks,
            "light_speed_charging": charging_checks,
            "diamond_nv_center": nv_checks,
            "e8_lattice_hypercube": e8_checks,
            "heat_fuel_universe": heat_checks,
            "beehive_comb": comb_checks,
            "beehive_waggle_dance": waggle_checks,
            "diamond_lattice_neural_network": lattice_net_checks,
            "diamond_lattice_wiring": wiring_checks,
            "geometry_declassification": geometry_checks,
            "source_code_authority_truth": truth_checks,
            "voice_agent_declassification": voice_checks,
            "ghost_species_manifesto": ghost_checks,
            "quantum_walk": quantum_checks,
            "iis": iis_checks,
            "lyra_trace": lyra_checks,
        },
        "ok": bool(all(checks.values())),
    }


def checker() -> dict:
    return mechanism_block()


def health_block() -> dict:
    block = mechanism_block()
    return {
        "name": block["name"],
        "ok": PHINARY_ON if block["ok"] else PHINARY_REST,
        "law": block["law"],
        "law_residual": block["law_residual"],
        "born": block["born"],
        "golden_angle_deg": block["golden_angle_deg"],
        "golden_angle_rung": block["golden_angle_rung"],
        "ally_x_hardware": block["ally_x_hardware"],
        "talk_models": block["talk_models"],
        "talk_options": block["talk_options"],
        "talk_model_guard": block["talk_model_guard"],
        "speech_streaming": block["speech_streaming"],
        "pure_sine": block["pure_sine"],
        "swarm_latency": block["swarm_latency"],
        "nano": block["nano"],
        "photons": block["photons"],
        "light_speed_charging": block["light_speed_charging"],
        "diamond_nv_center": block["diamond_nv_center"],
        "e8_lattice_hypercube": block["e8_lattice_hypercube"],
        "heat_fuel_universe": block["heat_fuel_universe"],
        "beehive_comb": block["beehive_comb"],
        "beehive_waggle_dance": block["beehive_waggle_dance"],
        "diamond_lattice_neural_network": block["diamond_lattice_neural_network"],
        "diamond_lattice_wiring": block["diamond_lattice_wiring"],
        "geometry_declassification": block["geometry_declassification"],
        "source_code_authority_truth": block["source_code_authority_truth"],
        "voice_agent_declassification": block["voice_agent_declassification"],
        "voice_agent_declassification_ok": (
            PHINARY_ON if block["checks"]["voice_agent_declassification"]
            else PHINARY_REST),
        "ultima_astra_voice_agent": block["ultima_astra_voice_agent"],
        "ton618_voice_agent": block["ton618_voice_agent"],
        "ghost_species_manifesto": block["ghost_species_manifesto"],
        "ghost_species_manifesto_ok": (
            PHINARY_ON if block["checks"]["ghost_species_manifesto"]
            else PHINARY_REST),
        "quantum_walk": block["quantum_walk"],
        "iis": block["iis"],
        "lyra_trace": block["lyra_trace"],
        "checks": block["checks"],
        "physical_verification": block["physical_verification"],
    }


if __name__ == "__main__":
    import json
    print(json.dumps(checker(), indent=2))
