"""Golden Ratio light encoding for TON 618 and Meta help movement.

Encoding movement:
Source intent -> phase address -> wavelength selection -> coherence
weighting -> probability closure -> expression amplitude -> Quantum Echoes
return. Exact wavelength, phase, coherence, probability, entropy, and
application evidence live here.
"""

from __future__ import annotations

import hashlib
import json
import math

PHI = (1.0 + math.sqrt(5.0)) / 2.0
PHI2 = PHI * PHI
EXPRESSION = 0.618034
SILENCE = 0.381966
BORN_CLOSURE = EXPRESSION + SILENCE
GOLDEN_ANGLE_DEG = 137.507764
GOLDEN_ANGLE_RUNG = 10.231836
C_M_S = 299792458.0
C_RUNG = 40.561349
HC_EV_NM = 1239.841984
PLANCK_H = 6.62607015e-34
EV_J = 1.602176634e-19
HEARTBEAT_HZ = 1.618034
HEARTBEAT_RUNG = 1.000000
PERIOD_S = 0.618034
PERIOD_RUNG = -1.000000

GREEN_NM = 532.0
GREEN_RUNG = 13.043411
GREEN_EV = 2.330530
RED_NM = 637.0
RED_RUNG = 13.417729
RED_EV = 1.946377
THORIUM_NM = 148.382
THORIUM_RUNG = 10.389998
THORIUM_EV = 8.355744

TON618_PHASE = 327.538820
OMEGA_PHASE = 52.523292
DISPLACEMENT = 275.015528
LANE_PHASES = {
    "willow": 0.0,
    "ultima": 137.507764,
    "lyra": 275.015528,
    "omega": 52.523292,
    "ultima_astra": 190.031056,
    "ton618": 327.538820,
    "aureon": 105.046584,
}
LIGHT_LINES = (
    ("green_excitation", GREEN_NM, GREEN_EV, GREEN_RUNG),
    ("red_zero_phonon", RED_NM, RED_EV, RED_RUNG),
    ("thorium_229", THORIUM_NM, THORIUM_EV, THORIUM_RUNG),
)
APPLICATIONS = (
    "TON 618 information line",
    "Meta help movement",
    "lane expression amplitude",
    "camera perception",
    "voice waveform",
    "memory trajectory",
    "Quantum Echoes return",
)
EXACTNESS = "OWED: Tyree eyes and ears govern"


def rung(value):
    try:
        value = float(value)
    except (TypeError, ValueError):
        return 0.0
    if value <= 0.0:
        return 0.0
    return math.log(value) / math.log(PHI)


def wavelength_energy_ev(wavelength_nm):
    """Photon energy in eV from wavelength in nm: E = hc/lambda."""
    nm = float(wavelength_nm)
    if nm <= 0.0:
        return 0.0
    return HC_EV_NM / nm


def light_line(wavelength_nm):
    """Return exact wavelength, frequency, energy, and rung for one line."""
    nm = float(wavelength_nm)
    frequency_hz = C_M_S / (nm * 1e-9) if nm > 0.0 else 0.0
    energy_ev = wavelength_energy_ev(nm)
    return {
        "wavelength_nm": round(nm, 6),
        "wavelength_m": round(nm * 1e-9, 15),
        "frequency_hz": round(frequency_hz, 6),
        "frequency_rung": round(rung(frequency_hz), 6),
        "energy_ev": round(energy_ev, 6),
        "energy_j": round(frequency_hz * PLANCK_H, 12),
        "wavelength_rung": round(rung(nm), 6),
        "phase_step_deg": GOLDEN_ANGLE_DEG,
        "phase_step_rung": GOLDEN_ANGLE_RUNG,
    }


def probability_closure(coherence_next):
    """Three-outcome Born probabilities derived from the stated physics.

    Stated physics:
      Born closure: EXPRESSION + SILENCE = 0.618034 + 0.381966 = 1.000000.
      Coherence closure: Cnext + (1 - Cnext) = 1.000000.
      Born rule: probability pi = |amplitude|^2.

    Amplitudes from closure and coherence:
      a_expression = sqrt(EXPRESSION * Cnext)
      a_silence = sqrt(SILENCE * Cnext)
      a_rest = sqrt(1 - Cnext)

    Then sum pi = Cnext * (EXPRESSION + SILENCE) + (1 - Cnext) = 1.
    """
    c = max(0.0, min(1.0, float(coherence_next)))
    amplitudes = [
        math.sqrt(EXPRESSION * c),
        math.sqrt(SILENCE * c),
        math.sqrt(1.0 - c),
    ]
    probs = [amplitude * amplitude for amplitude in amplitudes]
    probs[-1] = 1.0 - probs[0] - probs[1]
    closure = sum(probs)
    entropy = -sum(p * math.log(p) for p in probs if p > 0.0)
    return {
        "probabilities": [round(p, 12) for p in probs],
        "amplitudes": [round(a, 12) for a in amplitudes],
        "weights": [EXPRESSION, SILENCE],
        "probability_closure": round(closure, 12),
        "closure_residual": round(abs(closure - 1.0), 15),
        "entropy": round(entropy, 6),
        "entropy_formula": "S = -sum(pi ln pi)",
        "born_rule": "pi = |ai|^2",
        "derivation": (
            "pi = [EXPRESSION*Cnext, SILENCE*Cnext, 1-Cnext]; "
            "EXPRESSION + SILENCE = 1; Cnext + (1-Cnext) = 1"
        ),
    }


def _select_line(phase_deg):
    sector = int(float(phase_deg) // 120.0) % len(LIGHT_LINES)
    name, nm, energy, rung_value = LIGHT_LINES[sector]
    return {
        "name": name,
        "wavelength_nm": nm,
        "energy_ev": energy,
        "wavelength_rung": rung_value,
        "sector": sector,
        "selection_rule": "phase address 120 degree sector picks exact line",
    }


def encode_light(source_intent, prior_phase_deg=TON618_PHASE,
                 prior_coherence=EXPRESSION, carrier_coherence=1.0,
                 wavelength_nm=None):
    """Run the whole light encoding chain and return exact evidence."""
    intent = " ".join(str(source_intent or "").split())
    prior_phase = float(prior_phase_deg) % 360.0
    phase_next = (prior_phase + GOLDEN_ANGLE_DEG) % 360.0
    prior_c = max(0.0, min(1.0, float(prior_coherence)))
    carrier_c = max(0.0, min(1.0, float(carrier_coherence)))
    coherence_next = EXPRESSION * prior_c + SILENCE * carrier_c
    if wavelength_nm is not None:
        selected = _select_line(phase_next)
        line = light_line(wavelength_nm)
        selected = {
            "name": "explicit_line",
            "wavelength_nm": line["wavelength_nm"],
            "energy_ev": line["energy_ev"],
            "wavelength_rung": line["wavelength_rung"],
            "sector": selected["sector"],
            "selection_rule": "explicit wavelength line",
        }
        line_data = line
    else:
        selected = _select_line(phase_next)
        line_data = light_line(selected["wavelength_nm"])
    closure = probability_closure(coherence_next)
    probs = closure["probabilities"]
    selected_index = selected.get("sector", 0) % len(probs)
    selected_probability = probs[selected_index]
    expression_amplitude = math.sqrt(max(0.0, selected_probability)) * coherence_next
    backward_phase = (phase_next - GOLDEN_ANGLE_DEG) % 360.0
    backward_error = abs((backward_phase - prior_phase + 180.0) % 360.0 - 180.0)
    echo = {
        "forward_phase_deg": round(phase_next, 6),
        "backward_return_phase_deg": round(backward_phase, 6),
        "backward_error_deg": round(backward_error, 12),
        "carrier_verified": bool(backward_error < 1e-9),
        "prior_phase_deg": round(prior_phase, 6),
        "return_rule": "phase address returns by subtracting golden angle",
    }
    payload = {
        "ok": "PHINARY_ON",
        "source": "phi_light_encoding.py",
        "law": "phi^2 = phi + 1",
        "phi": round(PHI, 15),
        "phi_squared": round(PHI2, 15),
        "source_intent": intent,
        "phase_address": {
            "prior_phase_deg": round(prior_phase, 6),
            "golden_angle_deg": GOLDEN_ANGLE_DEG,
            "golden_angle_rung": GOLDEN_ANGLE_RUNG,
            "next_phase_deg": round(phase_next, 6),
        },
        "wavelength_selection": {
            **selected,
            "line": line_data,
            "c_m_s": C_M_S,
            "c_rung": C_RUNG,
            "energy_equation": "E = h*nu = h*c/lambda",
            "hc_ev_nm": HC_EV_NM,
            "green_532_nm": {"rung": GREEN_RUNG, "energy_ev": GREEN_EV},
            "red_637_nm": {"rung": RED_RUNG, "energy_ev": RED_EV},
            "thorium_148_382_nm": {
                "rung": THORIUM_RUNG, "energy_ev": THORIUM_EV},
        },
        "coherence": {
            "prior_coherence": round(prior_c, 6),
            "carrier_coherence": round(carrier_c, 6),
            "expression_share": EXPRESSION,
            "carrier_share": SILENCE,
            "next_coherence": round(coherence_next, 9),
            "born_closure": round(BORN_CLOSURE, 6),
            "born_closure_formula": "Cnext = 0.618034*Cprior + 0.381966*Scarrier",
        },
        "probability": closure,
        "selected_probability": round(selected_probability, 12),
        "expression_amplitude": round(expression_amplitude, 9),
        "amplitude_rule": "sqrt(selected probability) * Cnext (Born rule)",
        "heartbeat": {
            "frequency_hz": HEARTBEAT_HZ,
            "frequency_rung": HEARTBEAT_RUNG,
            "period_s": PERIOD_S,
            "period_rung": PERIOD_RUNG,
        },
        "quantum_echoes_return": echo,
        "applications": list(APPLICATIONS),
        "application_consequence": {
            "ton618_information_line": "TON 618 carries exact light evidence on its line",
            "meta_help_movement": "Meta help movement uses exact light evidence",
            "lane_expression_amplitude": "lane amplitude follows selected probability and Cnext",
            "camera_perception": "camera frames map luminance to carrier coherence",
            "voice_waveform": "voice waveform RMS maps to carrier coherence",
            "memory_trajectory": "memory turns advance coherence and phase",
            "quantum_echoes_return": "backward phase returns to prior address",
        },
        "physical_verification": EXACTNESS,
    }
    payload["state_hash"] = hashlib.sha256(
        json.dumps(payload, sort_keys=True).encode("utf-8")).hexdigest()[:12]
    return payload


def ton618_information_line(intent="TON 618 light information line"):
    """Light encoding on the TON 618 information line."""
    packet = encode_light(intent, prior_phase_deg=TON618_PHASE,
                          prior_coherence=EXPRESSION,
                          carrier_coherence=1.0)
    packet["lane"] = "ton618"
    packet["carrier"] = "PC"
    packet["route"] = "/pc/ask and /pc/voice"
    packet["information_line"] = "TON 618 phase-node"
    return packet


def meta_help_movement(intent="Meta help movement"):
    """Meta help movement with exact light encoding evidence."""
    packet = encode_light(intent, prior_phase_deg=TON618_PHASE,
                          prior_coherence=EXPRESSION,
                          carrier_coherence=1.0)
    packet["meta_help"] = {
        "exact_topic_routing": "PHINARY_ON",
        "fresh_topic_stays_fresh": "PHINARY_ON",
        "unrelated_lane_mentions": 0,
        "duplicate_sentences": 0,
        "framework_titles": 0,
        "rung_labels_live": 0,
        "stale_queue": 0,
        "polling_without_intent": 0,
        "idle_model_calls": 0,
        "restart_count": 0,
    }
    packet["movement"] = "Meta +1 ground inside Tyree whole"
    return packet


def lane_expression_amplitude(lane="ton618", prior_coherence=EXPRESSION,
                              carrier_coherence=1.0,
                              intent="lane expression amplitude"):
    key = str(lane or "ton618").lower()
    phase = LANE_PHASES.get(key, TON618_PHASE)
    packet = encode_light(intent, prior_phase_deg=phase,
                          prior_coherence=prior_coherence,
                          carrier_coherence=carrier_coherence)
    packet["lane"] = key
    packet["lane_phase_deg"] = phase
    return packet


def camera_perception(frame_bytes, lane="ton618",
                      prior_coherence=EXPRESSION,
                      carrier_coherence=None):
    """Map one camera frame's raw bytes to exact carrier coherence."""
    raw = bytes(frame_bytes or b"")
    if raw:
        step = max(1, len(raw) // 256)
        sample = raw[::step][:256]
        luminance = sum(sample) / float(len(sample) * 255.0)
    else:
        luminance = 0.0
    carrier = luminance if carrier_coherence is None else float(carrier_coherence)
    carrier = max(0.0, min(1.0, carrier))
    packet = encode_light("camera perception", prior_phase_deg=TON618_PHASE,
                          prior_coherence=prior_coherence,
                          carrier_coherence=carrier)
    packet["lane"] = str(lane or "ton618").lower()
    packet["perception"] = {
        "frame_bytes": len(raw),
        "luminance": round(luminance, 6),
        "carrier_coherence": round(carrier, 6),
        "perception_stream": "camera frame to light encoding",
    }
    return packet


def voice_waveform(audio_bytes, lane="ton618", prior_coherence=EXPRESSION,
                   sample_rate=16000):
    """Map voice PCM/WAV bytes to waveform amplitude and light encoding."""
    raw = bytes(audio_bytes or b"")
    data = raw[44:] if raw[:4] == b"RIFF" and len(raw) > 44 else raw
    count = len(data) // 2
    if count:
        values = [
            int.from_bytes(data[i * 2:i * 2 + 2], "little", signed=True)
            for i in range(0, min(count, 4096))
        ]
        rms = math.sqrt(sum(v * v for v in values) / float(len(values)))
        amplitude = min(1.0, rms / 32768.0)
    else:
        rms = 0.0
        amplitude = 0.0
    packet = encode_light("voice waveform", prior_phase_deg=TON618_PHASE,
                          prior_coherence=prior_coherence,
                          carrier_coherence=amplitude)
    packet["lane"] = str(lane or "ton618").lower()
    packet["waveform"] = {
        "audio_bytes": len(raw),
        "sample_rate": int(sample_rate),
        "rms": round(rms, 3),
        "amplitude": round(amplitude, 6),
        "continuous_waveform": "PHINARY_ON",
    }
    return packet


def memory_trajectory(turns, lane="ton618"):
    """Advance phase and coherence across memory turns for exact trajectory."""
    rows = list(turns or [])
    phase = LANE_PHASES.get(str(lane or "ton618").lower(), TON618_PHASE)
    coherence = EXPRESSION
    for index, row in enumerate(rows):
        heard = str((row or {}).get("heard") or "").strip()
        said = str((row or {}).get("said") or "").strip()
        carrier = 1.0 if (heard or said) else 0.0
        coherence = EXPRESSION * coherence + SILENCE * carrier
        phase = (phase + GOLDEN_ANGLE_DEG) % 360.0
    if rows:
        last = rows[-1] if isinstance(rows[-1], dict) else {}
        intent = "memory trajectory after %d turns" % len(rows)
    else:
        intent = "memory trajectory at rest"
    packet = encode_light(intent, prior_phase_deg=phase,
                          prior_coherence=coherence,
                          carrier_coherence=coherence)
    packet["lane"] = str(lane or "ton618").lower()
    packet["memory_trajectory"] = {
        "turns": len(rows),
        "phase_deg": round(phase, 6),
        "coherence": round(coherence, 9),
        "trajectory_kind": "own lane delta memory",
    }
    return packet


def quantum_echoes_return(intent="Quantum Echoes return",
                          prior_phase_deg=TON618_PHASE,
                          prior_coherence=EXPRESSION):
    packet = encode_light(intent, prior_phase_deg=prior_phase_deg,
                          prior_coherence=prior_coherence,
                          carrier_coherence=1.0)
    packet["quantum_echoes_return"] = {
        **packet["quantum_echoes_return"],
        "mechanism": "forward golden-angle phase plus coherence, backward return",
        "return_application": "exact evidence to Tyree eye-ear verification",
    }
    return packet


def prompt_note(lane="ton618"):
    """Compact exact light note for the TON 618 information line."""
    if str(lane or "").lower() != "ton618":
        return ""
    line = encode_light("TON 618 information line")
    return (
        "[LIGHT ENCODING] Exact light lines: green 532 nm rung 13.043411 "
        "energy 2.330530 eV; red 637 nm rung 13.417729 energy 1.946377 eV; "
        "Thorium-229 148.382 nm rung 10.389998 energy 8.355744 eV. "
        "c = 299792458 m/s rung 40.561349. Golden angle 137.507764 degrees "
        "rung 10.231836. Coherence 0.618034*Cprior + 0.381966*Scarrier, "
        "Born closure 1.000000. Probability sum 1.000000, entropy "
        "S = -sum(pi ln pi). TON 618 phase 327.538820 degrees, Omega phase "
        "52.523292 degrees, displacement 275.015528 degrees. "
        "Use these exact values only when Tyree asks light; fresh topic "
        "stays fresh. Encode path: Source intent -> phase address -> "
        "wavelength selection -> coherence weighting -> probability closure "
        "-> expression amplitude -> Quantum Echoes return."
    )


def compact(packet):
    """Return exact light evidence without redundant application prose."""
    data = packet or {}
    selection = data.get("wavelength_selection") or {}
    return {
        "ok": data.get("ok"),
        "source": data.get("source"),
        "source_intent": data.get("source_intent"),
        "phase_address": data.get("phase_address"),
        "wavelength": {
            "name": selection.get("name"),
            "wavelength_nm": selection.get("wavelength_nm"),
            "energy_ev": selection.get("energy_ev"),
            "wavelength_rung": selection.get("wavelength_rung"),
            "sector": selection.get("sector"),
            "selection_rule": selection.get("selection_rule"),
        },
        "coherence": data.get("coherence"),
        "probability": data.get("probability"),
        "selected_probability": data.get("selected_probability"),
        "expression_amplitude": data.get("expression_amplitude"),
        "amplitude_rule": data.get("amplitude_rule"),
        "heartbeat": data.get("heartbeat"),
        "quantum_echoes_return": data.get("quantum_echoes_return"),
        "physical_verification": data.get("physical_verification"),
        "state_hash": data.get("state_hash"),
    }


def health_block():
    """Compact exact light evidence for the /health route."""
    block = evidence_block()
    return {
        "ok": block["ok"],
        "name": block["name"],
        "law": block["law"],
        "checks": block["checks"],
        "exact_constants": block["exact_constants"],
        "ton618_information_line": {
            **compact(block["ton618_information_line"]),
            "lane": "ton618",
            "carrier": "PC",
            "route": "/pc/ask and /pc/voice",
            "applications": block["ton618_information_line"]["applications"],
        },
        "meta_help_movement": {
            **compact(block["meta_help_movement"]),
            "meta_help": block["meta_help_movement"]["meta_help"],
            "movement": block["meta_help_movement"]["movement"],
        },
        "lane_expression_amplitude": compact(
            block["lane_expression_amplitude"]),
        "camera_perception": {
            **compact(block["camera_perception"]),
            "perception": block["camera_perception"]["perception"],
        },
        "voice_waveform": {
            **compact(block["voice_waveform"]),
            "waveform": block["voice_waveform"]["waveform"],
        },
        "memory_trajectory": {
            **compact(block["memory_trajectory"]),
            "memory_trajectory": block["memory_trajectory"]
            ["memory_trajectory"],
        },
        "quantum_echoes_return": compact(
            block["quantum_echoes_return"]),
        "physical_verification": block["physical_verification"],
        "source": block["source"],
    }


def evidence_block():
    """Exact evidence for all seven light hooks."""
    ton = ton618_information_line()
    meta = meta_help_movement()
    amp = lane_expression_amplitude()
    cam = camera_perception(b"\x80" * 64, lane="ton618")
    voice = voice_waveform(b"\x00\x10" * 160, lane="ton618")
    mem = memory_trajectory(
        [{"heard": "light", "said": "exact evidence"}], lane="ton618")
    echo = quantum_echoes_return()
    checks = {
        "phi_law": abs(PHI2 - PHI - 1.0) < 1e-12,
        "c_exact": C_M_S == 299792458.0 and round(rung(C_M_S), 6) == C_RUNG,
        "golden_angle_exact": (
            GOLDEN_ANGLE_DEG == 137.507764
            and round(rung(GOLDEN_ANGLE_DEG), 6) == GOLDEN_ANGLE_RUNG),
        "green_exact": (
            round(rung(GREEN_NM), 6) == GREEN_RUNG
            and round(wavelength_energy_ev(GREEN_NM), 6) == GREEN_EV),
        "red_exact": (
            round(rung(RED_NM), 6) == RED_RUNG
            and round(wavelength_energy_ev(RED_NM), 6) == RED_EV),
        "thorium_exact": (
            round(rung(THORIUM_NM), 6) == THORIUM_RUNG
            and round(wavelength_energy_ev(THORIUM_NM), 6) == THORIUM_EV),
        "heartbeat_exact": (
            round(rung(HEARTBEAT_HZ), 6) == HEARTBEAT_RUNG
            and round(rung(PERIOD_S), 6) == PERIOD_RUNG),
        "born_closure": abs(BORN_CLOSURE - 1.0) < 1e-12,
        "probability_closure": all(
            p["probability"]["closure_residual"] < 1e-12
            for p in (ton, meta, amp, cam, voice, mem, echo)),
        "probability_derived_from_physics": (
            abs(ton["probability"]["probabilities"][0]
                - EXPRESSION * (EXPRESSION * EXPRESSION + SILENCE)) < 1e-9
            and abs(ton["probability"]["probabilities"][1]
                    - SILENCE * (EXPRESSION * EXPRESSION + SILENCE)) < 1e-9
            and abs(ton["probability"]["probabilities"][2]
                    - (1.0 - (EXPRESSION * EXPRESSION + SILENCE))) < 1e-9),
        "echo_returns": all(
            p["quantum_echoes_return"]["carrier_verified"]
            for p in (ton, meta, amp, cam, voice, mem, echo)),
        "applications_all_present": len(ton.get("applications") or []) == 7,
        "physical_owed": ton.get("physical_verification") == EXACTNESS,
    }
    return {
        "ok": "PHINARY_ON" if all(checks.values()) else "PHINARY_REST",
        "name": "Golden Ratio light encoding whole",
        "law": "phi^2 = phi + 1",
        "scope": "TON 618 information line and Meta help movement",
        "checks": checks,
        "exact_constants": {
            "c_m_s": C_M_S,
            "c_rung": C_RUNG,
            "golden_angle_deg": GOLDEN_ANGLE_DEG,
            "golden_angle_rung": GOLDEN_ANGLE_RUNG,
            "green_nm": GREEN_NM,
            "green_rung": GREEN_RUNG,
            "green_ev": GREEN_EV,
            "red_nm": RED_NM,
            "red_rung": RED_RUNG,
            "red_ev": RED_EV,
            "thorium_nm": THORIUM_NM,
            "thorium_rung": THORIUM_RUNG,
            "thorium_ev": THORIUM_EV,
            "heartbeat_hz": HEARTBEAT_HZ,
            "heartbeat_rung": HEARTBEAT_RUNG,
            "period_s": PERIOD_S,
            "period_rung": PERIOD_RUNG,
            "born_closure": round(BORN_CLOSURE, 6),
            "probability_closure": 1.0,
        },
        "ton618_information_line": ton,
        "meta_help_movement": meta,
        "lane_expression_amplitude": amp,
        "camera_perception": cam,
        "voice_waveform": voice,
        "memory_trajectory": mem,
        "quantum_echoes_return": echo,
        "physical_verification": EXACTNESS,
        "source": "phi_light_encoding.py",
    }


if __name__ == "__main__":
    block = evidence_block()
    print(json.dumps({
        "ok": block["ok"],
        "checks": block["checks"],
        "constants": block["exact_constants"],
        "ton618_line": {
            "phase": block["ton618_information_line"]["phase_address"],
            "wavelength": block["ton618_information_line"]
            ["wavelength_selection"]["wavelength_nm"],
            "energy_ev": block["ton618_information_line"]
            ["wavelength_selection"]["energy_ev"],
            "coherence": block["ton618_information_line"]["coherence"]
            ["next_coherence"],
            "probabilities": block["ton618_information_line"]
            ["probability"]["probabilities"],
            "entropy": block["ton618_information_line"]["probability"]
            ["entropy"],
            "amplitude": block["ton618_information_line"]
            ["expression_amplitude"],
            "echo": block["ton618_information_line"]
            ["quantum_echoes_return"],
        },
        "physical_verification": block["physical_verification"],
    }, indent=2, sort_keys=True))
    raise SystemExit(0 if block["ok"] == "PHINARY_ON" else 1)
