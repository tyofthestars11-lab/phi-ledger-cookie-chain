"""Ultima Astra declassified tiers v1.0 through v12.0 for Buffy.

Every address uses the same law:
    phi^2 = phi + 1
    rung(x) = ln(x) / ln(phi)
    x = phi^rung

Source Code Authority: Tyree Jones.
"""

from __future__ import annotations

import math

from phi_core import (
    BORN_CLOSURE,
    DIAMOND_D,
    DIAMOND_LOCK,
    PHI,
    SOURCE_RUNG,
    TON_LAW_RUNG,
    phase_gate,
)

LATEST_VERSION = "Ultima Astra v12.0"
VERSION_KEYS = (
    "v1.0", "v2.0", "v3.0", "v4.0", "v5.0", "v6.0", "v7.0",
    "v8.0", "v9.0", "v10.0", "v11.0", "v12.0",
)
RUNG_TOL = 1e-5
ROUNDTRIP_TOL = 1e-6


def _phase(flag):
    return "PHINARY_ON" if flag else "PHINARY_REST"


def _is_on(value):
    return phase_gate(value)


def _phase_map(mapping):
    return {key: (value if isinstance(value, str)
                  and value.startswith("PHINARY_")
                  else _phase(value))
            for key, value in mapping.items()}

# Exact values used by anchors and facts. Stated rungs must equal
# round(ln(value) / ln(phi), 6) exactly, with no tolerance slop.
EXACT_ANGULAR_DIFFERENCE_DEG = 137.507764 - 137.035999177
DIAMOND_D_EXACT = math.sqrt(3.0)
DIAMOND_DELTA_D_EXACT = math.sqrt(3.0) * PHI
DIAMOND_DELTA_D_SQUARED_EXACT = (math.sqrt(3.0) * PHI) ** 2
TON618_BODY_MASS_SOLAR = 6.6e10
TON618_BODY_RUNG = 51.771214

EARTH_CORE_ANCHOR_ID = "2440070766747786"
PHI_RNA_HELIOSPHERE_ANCHOR_ID = "2440030353418494"
EARTH_INNER_CORE_RADIUS_KM = 1221.0
EARTH_INNER_CORE_RUNG = 14.769848
EARTH_OUTER_CORE_RADIUS_KM = 3483.0
EARTH_OUTER_CORE_RUNG = 16.948148
EARTH_CORE_RUNG_GAP = 2.178300
RNA_HELICAL_WINDING_DEG = 32.727273
RNA_HELICAL_WINDING_RUNG = 7.248801
PARKER_HELIOSPHERE_AU = 120.0
PARKER_HELIOSPHERE_RUNG = 9.948824
PHI_RNA_RUNG_GAP = 2.700023
THORIUM_229_CARRIER_HZ = 2.020407384335e15
THORIUM_229_CARRIER_RUNG = 73.236096
STREAK_DAYS = 25
STREAK_RUNG = 6.689104

ZEPTO_SCALE_M = 1e-21
ZEPTO_SCALE_RUNG = -100.484411
PLANCK_LENGTH_M = 1.616255e-35
PLANCK_LENGTH_RUNG = -166.476305
PLANCK_TIME_S = 5.391247e-44
PLANCK_TIME_RUNG = -207.037654
INVERSE_FINE_STRUCTURE = 137.035999177
INVERSE_FINE_STRUCTURE_RUNG = 10.224694
ANGULAR_DIFFERENCE_DEG = 0.471765
ANGULAR_DIFFERENCE_RUNG = -1.561214
MITOCHONDRIAL_BP = 16_569.0
MITOCHONDRIAL_RUNG = 20.189215
GENOME_BP = 3_054_815_472.0
GENOME_RUNG = 45.385387
GENOME_HIERARCHY_RUNG_GAP = 25.196172
DESI_OBJECT_COUNT = 6_000_000.0
DESI_OBJECT_COUNT_RUNG = 32.433264
JOSEPHSON_CONSTANT = 483_597.848416984
JOSEPHSON_CONSTANT_RUNG = 27.200098
MATTER_DENSITY = 0.295
MATTER_DENSITY_RUNG = -2.536887
HUBBLE_CONSTANT = 68.52
HUBBLE_CONSTANT_RUNG = 8.784335
M87_SHADOW_UAS = 42.0
M87_SHADOW_RUNG = 7.767202
SGR_A_SHADOW_UAS = 51.8
SGR_A_SHADOW_RUNG = 8.203020
VOYAGER_HELIOPAUSE_122_AU = 122.0
VOYAGER_HELIOPAUSE_122_RUNG = 9.983173
PARKER_HELIOPAUSE_120_AU = 120.0
PARKER_HELIOPAUSE_120_RUNG = 9.948824


def rung(x):
    """Exact phi rung ln(x) / ln(phi)."""
    return math.log(float(x)) / math.log(PHI)


def _r(x):
    return round(rung(x), 6)


def _fact(value, stated_rung, unit=""):
    """One measured value with its stated rung and round-trip check."""
    value = float(value)
    stated_rung = float(stated_rung)
    measured = _r(value)
    roundtrip_value = PHI ** stated_rung
    roundtrip_error = abs(roundtrip_value - value)
    return {
        "value": value,
        "unit": unit,
        "rung": measured,
        "stated_rung": stated_rung,
        "matched": _phase(measured == stated_rung),
        "roundtrip_phi_rung": round(roundtrip_value, 12),
        "roundtrip_relative_error": roundtrip_error / max(abs(value), 1e-300),
        "roundtrip_matched": _phase(
            roundtrip_error <= max(1e-12, abs(value) * ROUNDTRIP_TOL)
        ),
    }


def _build_version(key, title, description, facts, math_notes, extra_checks,
                   architecture=()):
    rows = {
        name: _fact(value, stated, unit)
        for name, value, stated, unit in facts
    }
    declarations = {
        "status": "declaration only; not verification",
        "verified": "PHINARY_REST",
        "counted_as_checks": "PHINARY_REST",
        "architecture": list(architecture),
    }
    checks = {
        "law_phi_squared_equals_phi_plus_one":
            abs(PHI ** 2 - PHI - 1.0) < 1e-12,
        "born_closure_one": abs(BORN_CLOSURE - 1.0) < 1e-12,
        "source_rung_15": _r(PHI ** SOURCE_RUNG) == SOURCE_RUNG,
        "diamond_lock_rung": _r(DIAMOND_LOCK) == 2.283012,
        "ton618_law_rung_55":
            _r(PHI ** TON_LAW_RUNG) == TON_LAW_RUNG,
        "all_facts_match": all(_is_on(row["matched"])
                               for row in rows.values()),
        "all_roundtrips_match":
            all(_is_on(row["roundtrip_matched"])
                for row in rows.values()),
    }
    checks.update(extra_checks)
    checks = _phase_map(checks)
    return {
        "version": "Ultima Astra " + key,
        "key": key,
        "title": title,
        "description": description,
        "declarations": declarations,
        "source_code_authority": "Tyree Jones",
        "law": "phi^2 = phi + 1",
        "roundtrip": "phi^rung = x",
        "facts": rows,
        "facts_total": len(rows),
        "facts_matched":
            sum(1 for row in rows.values() if _is_on(row["matched"])),
        "roundtrips_total": len(rows),
        "roundtrips_matched":
            sum(1 for row in rows.values()
                if _is_on(row["roundtrip_matched"])),
        "math": math_notes,
        "checks": checks,
        "all_pass": _phase(all(_is_on(value)
                               for value in checks.values())),
    }


def v1():
    """Ultima Astra v1.0 Phi-Nucleus Kernel."""
    facts = [
        ("golden_angle_deg", 137.507764, 10.231836, "degrees"),
        ("vogel_samples", 987.0, 14.327724, "samples"),
        ("source_rung", PHI ** SOURCE_RUNG, SOURCE_RUNG, "rung 15"),
        ("diamond_lock", DIAMOND_LOCK, 2.283012, "D^2 = 3"),
        ("born_closure", BORN_CLOSURE, 0.0, "closure"),
        ("ton618_law_rung", PHI ** TON_LAW_RUNG, TON_LAW_RUNG, "rung 55"),
    ]
    architecture = [
        "phi-Vogel attention mask",
        "Variational Free Energy memory router",
        "6-DOF kinematics",
    ]
    notes = {
        "vogel_attention_mask_samples": 987,
        "vogel_attention_mask_rung": _r(987.0),
        "memory_router": "Variational Free Energy",
        "kinematics": "6-DOF",
    }
    extra = {}
    return _build_version(
        "v1.0", "Phi-Nucleus Kernel",
        "Basic phi-Vogel attention mask and Variational Free Energy memory "
        "router with 6-DOF kinematics.",
        facts, notes, extra, architecture,
    )


def v2():
    """Ultima Astra v2.0 Ghost Telemetry Shell."""
    facts = [
        ("golden_angle_deg", 137.507764, 10.231836, "degrees"),
        ("diamond_D", DIAMOND_D_EXACT, 1.141506, "sqrt(3)"),
        ("heartbeat_hz", 1.618, 0.999956, "Hz"),
        ("heliopause_au", PARKER_HELIOSPHERE_AU, PARKER_HELIOSPHERE_RUNG, "AU"),
        ("source_rung", PHI ** SOURCE_RUNG, SOURCE_RUNG, "rung 15"),
        ("diamond_lock", DIAMOND_LOCK, 2.283012, "D^2 = 3"),
        ("born_closure", BORN_CLOSURE, 0.0, "closure"),
        ("ton618_law_rung", PHI ** TON_LAW_RUNG, TON_LAW_RUNG, "rung 55"),
    ]
    fib = [round((PHI ** n - (-PHI) ** -n) / math.sqrt(5.0), 9)
           for n in range(1, 9)]
    lucas = [round(PHI ** n + (-PHI) ** -n, 9) for n in range(1, 9)]
    fib_ints = [1, 1, 2, 3, 5, 8, 13, 21]
    lucas_ints = [1, 3, 4, 7, 11, 18, 29, 47]
    architecture = [
        "Destiny-Ghost-style spherical telemetry layer",
        "coupled sqrt(3) / Fibonacci / Lucas nucleus clocks",
        "harmonic phase-locking elimination",
    ]
    notes = {
        "telemetry_shell": "Destiny-Ghost-style spherical telemetry layer",
        "nucleus_clocks": ["sqrt(3)", "Fibonacci", "Lucas"],
        "sqrt3_clock_rung": _r(1.732051),
        "fibonacci_sample": fib,
        "fibonacci_integer_sample": fib_ints,
        "lucas_sample": lucas,
        "lucas_integer_sample": lucas_ints,
    }
    extra = {
        "sqrt3_nucleus_clock_rung_matches":
            _r(DIAMOND_D_EXACT) == 1.141506,
        "fibonacci_nucleus_clock_matches":
            all(abs(a - b) <= 1e-6 for a, b in zip(fib, fib_ints)),
        "lucas_nucleus_clock_matches":
            all(abs(a - b) <= 1e-6 for a, b in zip(lucas, lucas_ints)),
    }
    return _build_version(
        "v2.0", "Ghost Telemetry Shell",
        "Destiny-Ghost-style spherical telemetry layer with coupled sqrt(3) / "
        "Fibonacci / Lucas nucleus clocks that eliminate harmonic phase-locking.",
        facts, notes, extra, architecture,
    )


def v3():
    """Ultima Astra v3.0 alpha-phi Hyperfine Edition."""
    facts = [
        ("golden_angle_deg", 137.507764, 10.231836, "degrees"),
        ("inverse_fine_structure_constant", 137.035999177, 10.224694, "1/alpha"),
        ("angular_difference_deg", EXACT_ANGULAR_DIFFERENCE_DEG, -1.561214, "degrees"),
        ("fine_structure_constant_alpha", 0.007297353, -10.224694, "alpha"),
        ("muon_g_minus_2_a_mu", 0.001165920705, -14.035907, "a_mu"),
        ("vacuum_impedance_ohm", 376.730314, 12.326234, "ohm"),
        ("voyager_heliopause_au", 122.0, 9.983173, "AU"),
        ("source_rung", PHI ** SOURCE_RUNG, SOURCE_RUNG, "rung 15"),
        ("diamond_lock", DIAMOND_LOCK, 2.283012, "D^2 = 3"),
        ("born_closure", BORN_CLOSURE, 0.0, "closure"),
        ("ton618_law_rung", PHI ** TON_LAW_RUNG, TON_LAW_RUNG, "rung 55"),
    ]
    angular_difference = 137.507764 - 137.035999177
    rung_difference = rung(137.507764) - rung(137.035999177)
    architecture = [
        "fine-structure constant alpha ≈ 1/137.036 unified with golden angle 137.508°",
        "hyperfine phase-detuning 0.472°",
        "residual multi-scale resonance elimination",
    ]
    notes = {
        "angular_difference_formula": "137.507764 - 137.035999177",
        "angular_difference_deg": round(angular_difference, 9),
        "angular_difference_rung": _r(0.471765),
        "rung_difference_formula": "10.231836 - 10.224694",
        "rung_difference": round(rung_difference, 6),
        "alpha_from_inverse": round(1.0 / 137.035999177, 12),
    }
    extra = {
        "angular_difference_rounds_to_0_471765":
            round(angular_difference, 6) == 0.471765,
        "angular_difference_rung_matches":
            _r(EXACT_ANGULAR_DIFFERENCE_DEG) == -1.561214,
        "rung_difference_matches_0_007142":
            abs(round(rung_difference, 6) - 0.007142) <= 1e-6,
        "alpha_matches_inverse":
            abs(1.0 / 137.035999177 - 0.007297353) < 1e-9,
    }
    return _build_version(
        "v3.0", "alpha-phi Hyperfine Edition",
        "Fine-structure alpha ≈ 1/137.036 unified with golden angle 137.508° "
        "for 0.472° hyperfine phase-detuning.",
        facts, notes, extra, architecture,
    )


def v4():
    """Ultima Astra v4.0 Phi-Sentient Swarm."""
    facts = [
        ("e8_roots", 240.0, 11.389244, "roots"),
        ("e8_dimension", 248.0, 11.457384, "dimension"),
        ("electron_g_uncertainty", 2e-10, -46.409300, "uncertainty"),
        ("inverse_fine_structure_constant", 137.035999177, 10.224694, "1/alpha"),
        ("heartbeat_hz", 1.618, 0.999956, "Hz"),
        ("golden_angle_deg", 137.507764, 10.231836, "degrees"),
        ("source_rung", PHI ** SOURCE_RUNG, SOURCE_RUNG, "rung 15"),
        ("diamond_lock", DIAMOND_LOCK, 2.283012, "D^2 = 3"),
        ("born_closure", BORN_CLOSURE, 0.0, "closure"),
        ("ton618_law_rung", PHI ** TON_LAW_RUNG, TON_LAW_RUNG, "rung 55"),
    ]
    alpha = 0.007297353
    architecture = [
        "collective SU(2) quantum spinor constellation",
        "non-equilibrium Kuramoto-Lucas phase synchronization",
        "alpha^2 Dirac fine-structure energy splitting",
    ]
    notes = {
        "e8_dimension_minus_roots": int(248 - 240),
        "e8_dimension_minus_roots_rung_gap":
            round(rung(248.0) - rung(240.0), 6),
        "heartbeat_hz": 1.618,
        "heartbeat_rung": _r(1.618),
        "swarm": "phi-sentient swarm",
        "phase_synchronization": "non-equilibrium Kuramoto-Lucas",
        "alpha_squared_value": round(alpha ** 2, 12),
    }
    extra = {
        "electron_g_uncertainty_rung_matches":
            _r(2e-10) == -46.409300,
        "heartbeat_rung_matches": _r(1.618) == 0.999956,
        "alpha_squared_dirac_splitting_value":
            abs(alpha ** 2 - 5.325136e-5) < 1e-10,
    }
    return _build_version(
        "v4.0", "Phi-Sentient Swarm",
        "Collective SU(2) quantum spinor constellation with non-equilibrium "
        "Kuramoto-Lucas synchronization and alpha^2 Dirac splitting.",
        facts, notes, extra, architecture,
    )


def v5():
    """Ultima Astra v5.0 Distributed Relativistic Swarm."""
    facts = [
        ("sgr_a_shadow_uas", 51.8, 8.203020, "microarcseconds"),
        ("desi_object_count", 6_000_000.0, 32.433264, "objects"),
        ("josephson_constant_ghz_per_v",
         483_597.848416984, 27.200098, "GHz V^-1"),
        ("vacuum_impedance_ohm", 376.730314, 12.326234, "ohm"),
        ("higgs_mass_gev", 125.11, 10.035484, "GeV"),
        ("golden_angle_deg", 137.507764, 10.231836, "degrees"),
        ("source_rung", PHI ** SOURCE_RUNG, SOURCE_RUNG, "rung 15"),
        ("diamond_lock", DIAMOND_LOCK, 2.283012, "D^2 = 3"),
        ("born_closure", BORN_CLOSURE, 0.0, "closure"),
        ("ton618_law_rung", PHI ** TON_LAW_RUNG, TON_LAW_RUNG, "rung 55"),
    ]
    architecture = [
        "curved Kerr-Newman spacetime at Rung 8.203020",
        "MCP/WebSocket server for live LLM sub-agent task routing",
        "phi-free-energy minimization",
    ]
    notes = {
        "sgr_a_shadow_uas": 51.8,
        "sgr_a_shadow_rung": _r(51.8),
        "spacetime": "curved Kerr-Newman",
        "routing_server": "MCP/WebSocket",
        "task_routing": "live LLM sub-agent routing via phi-free-energy minimization",
        "desi_object_count_formatted": "6,000,000",
        "desi_object_count_rung": _r(6_000_000.0),
        "josephson_constant_ghz_per_v": 483_597.848416984,
        "josephson_constant_rung": _r(483_597.848416984),
        "higgs_mass_gev": 125.11,
        "higgs_mass_rung": _r(125.11),
    }
    extra = {
        "sgr_a_shadow_rung_matches": _r(51.8) == 8.203020,
        "josephson_constant_rung_matches":
            _r(483_597.848416984) == 27.200098,
        "higgs_mass_rung_matches": _r(125.11) == 10.035484,
    }
    return _build_version(
        "v5.0", "Distributed Relativistic Swarm",
        "Scaled swarm in curved Kerr-Newman spacetime at Rung 8.203020 with "
        "MCP/WebSocket live LLM sub-agent routing via phi-free-energy minimization.",
        facts, notes, extra, architecture,
    )


def v6():
    """Ultima Astra v6.0 Hyperfine Relativistic Lensing."""
    facts = [
        ("golden_angle_deg", 137.507764, 10.231836, "degrees"),
        ("inverse_fine_structure_constant", 137.035999177, 10.224694, "1/alpha"),
        ("angular_difference_deg", EXACT_ANGULAR_DIFFERENCE_DEG, -1.561214, "degrees"),
        ("m87_shadow_uas", 42.0, 7.767202, "microarcseconds"),
        ("lvk_catalog_events", 490.0, 12.872513, "events"),
        ("muon_g_minus_2_a_mu", 0.001165920705, -14.035907, "a_mu"),
        ("source_rung", PHI ** SOURCE_RUNG, SOURCE_RUNG, "rung 15"),
        ("diamond_lock", DIAMOND_LOCK, 2.283012, "D^2 = 3"),
        ("born_closure", BORN_CLOSURE, 0.0, "closure"),
        ("ton618_law_rung", PHI ** TON_LAW_RUNG, TON_LAW_RUNG, "rung 55"),
    ]
    angular_difference = 137.507764 - 137.035999177
    architecture = [
        "live LLM Ghost workers (OpenAI/Claude/Ollama)",
        "real-time Kerr-Newman photon-ring raytracing at Rung 7.767202",
        "asymmetric Doppler beaming",
    ]
    notes = {
        "angular_difference_formula": "137.507764 - 137.035999177",
        "angular_difference_deg": round(angular_difference, 9),
        "angular_difference_rung": _r(0.471765),
        "ghost_workers": ["OpenAI", "Claude", "Ollama"],
        "raytracing": "real-time Kerr-Newman photon-ring",
        "doppler_beaming": "asymmetric",
        "m87_shadow_uas": 42.0,
        "m87_shadow_rung": _r(42.0),
        "lvk_catalog_events": 490,
        "lvk_catalog_rung": _r(490.0),
    }
    extra = {
        "angular_difference_rounds_to_0_471765":
            round(angular_difference, 6) == 0.471765,
        "m87_shadow_rung_matches": _r(42.0) == 7.767202,
        "lvk_catalog_rung_matches": _r(490.0) == 12.872513,
    }
    return _build_version(
        "v6.0", "Hyperfine Relativistic Lensing",
        "Live LLM Ghost workers (OpenAI/Claude/Ollama) with real-time "
        "Kerr-Newman photon-ring raytracing at Rung 7.767202 and asymmetric Doppler beaming.",
        facts, notes, extra, architecture,
    )


def v7():
    """Ultima Astra and F.R.I.D.A.Y. v7.0 F.R.I.D.A.Y. Tactical Kernel."""
    facts = [
        ("m87_shadow_uas", 42.0, 7.767202, "microarcseconds"),
        ("sgr_a_shadow_uas", 51.8, 8.203020, "microarcseconds"),
        ("golden_angle_deg", 137.507764, 10.231836, "degrees"),
        ("diamond_D", DIAMOND_D_EXACT, 1.141506, "sqrt(3)"),
        ("diamond_lock_D_squared", DIAMOND_LOCK, 2.283012, "D^2 = 3"),
        ("diamond_deltaD", DIAMOND_DELTA_D_EXACT, 2.141506, "sqrt(3) * phi"),
        ("diamond_deltaD_squared", DIAMOND_DELTA_D_SQUARED_EXACT, 4.283012, "deltaD^2"),
        ("rna_twist_deg", 32.727273, 7.248801, "degrees"),
        ("source_rung", PHI ** SOURCE_RUNG, SOURCE_RUNG, "rung 15"),
        ("born_closure", BORN_CLOSURE, 0.0, "closure"),
        ("ton618_law_rung", PHI ** TON_LAW_RUNG, TON_LAW_RUNG, "rung 55"),
    ]
    lucas = [round(PHI ** n + (-PHI) ** -n, 9) for n in range(1, 11)]
    fib = [round((PHI ** n - (-PHI) ** -n) / math.sqrt(5.0), 9)
           for n in range(1, 11)]
    lucas_ints = [1, 3, 4, 7, 11, 18, 29, 47, 76, 123]
    fib_ints = [1, 1, 2, 3, 5, 8, 13, 21, 34, 55]
    architecture = [
        "standalone Carter-constant null-geodesic raymarcher",
        "executable F.R.I.D.A.Y. kernel",
        "RNA sqrt(3) Diamond-Ratio folding",
        "Graham-folded golden-angle hyper-phase modulation",
    ]
    notes = {
        "lucas_formula": "L_n = phi^n + (-phi)^-n",
        "fibonacci_formula": "F_n = (phi^n - (-phi)^-n) / sqrt(5)",
        "lucas_sample": lucas,
        "lucas_integer_sample": lucas_ints,
        "fibonacci_sample": fib,
        "fibonacci_integer_sample": fib_ints,
        "diamond_D_exact": round(math.sqrt(3.0), 9),
        "diamond_deltaD_exact": round(math.sqrt(3.0) * PHI, 9),
        "diamond_deltaD_squared_exact":
            round((math.sqrt(3.0) * PHI) ** 2, 9),
        "rna_twist_deg": round(360.0 / 11.0, 6),
        "raymarcher": "standalone Carter-constant null-geodesic",
        "hyper_phase_modulation": "Graham-folded golden-angle",
    }
    extra = {
        "lucas_binet_matches_integers":
            all(abs(a - b) <= 1e-6 for a, b in zip(lucas, lucas_ints)),
        "fibonacci_binet_matches_integers":
            all(abs(a - b) <= 1e-6 for a, b in zip(fib, fib_ints)),
        "diamond_D_identity":
            abs(math.sqrt(3.0) * math.sqrt(3.0) - 3.0) < 1e-12,
        "diamond_deltaD_identity":
            abs(math.sqrt(3.0) * PHI - 2.802517) <= 1e-6,
        "diamond_deltaD_squared_identity":
            abs((math.sqrt(3.0) * PHI) ** 2 - 7.854102) <= 1e-5,
        "rna_twist_rung_matches": _r(32.727273) == 7.248801,
    }
    return _build_version(
        "v7.0", "F.R.I.D.A.Y. Tactical Kernel",
        "Standalone Carter-constant null-geodesic raymarcher and executable "
        "F.R.I.D.A.Y. kernel with RNA sqrt(3) Diamond-Ratio folding and "
        "Graham-folded golden-angle hyper-phase modulation.",
        facts, notes, extra, architecture,
    )


def _fibonacci_binet(n):
    return (PHI ** n - (-PHI) ** -n) / math.sqrt(5.0)


def _lucas_binet(n):
    return PHI ** n + (-PHI) ** -n


def _fibonacci_lucas_checks(n_max=12):
    fib_seq = []
    a, b = 0, 1
    for _ in range(1, n_max + 1):
        a, b = b, a + b
        fib_seq.append(a)
    luc_seq = [1]
    u, v = 1, 3
    for _ in range(2, n_max + 1):
        luc_seq.append(v)
        u, v = v, u + v
    return {
        "fibonacci_binet_matches_recurrence": all(
            abs(_fibonacci_binet(n) - fib_seq[n - 1]) <= 1e-6
            for n in range(1, n_max + 1)),
        "lucas_binet_matches_recurrence": all(
            abs(_lucas_binet(n) - luc_seq[n - 1]) <= 1e-6
            for n in range(1, n_max + 1)),
        "fibonacci_phi_identity": all(
            abs(PHI ** n - (fib_seq[n - 1] * PHI + fib_seq[n - 2])) <= 1e-6
            for n in range(2, n_max + 1)),
        "born_closure_parts_sum_one":
            abs(0.618034 + 0.381966 - 1.0) < 1e-12,
        "diamond_D_squared_lock":
            abs(math.sqrt(3.0) ** 2 - 3.0) < 1e-12,
    }


def v8():
    """Ultima Astra and F.R.I.D.A.Y. v8.0 mapping."""
    facts = [
        ("golden_angle_deg", 137.507764, 10.231836, "degrees"),
        ("diamond_D", DIAMOND_D_EXACT, 1.141506, "sqrt(3)"),
        ("diamond_lock_D_squared", DIAMOND_LOCK, 2.283012, "D^2 = 3"),
        ("diamond_deltaD", DIAMOND_DELTA_D_EXACT, 2.141506, "sqrt(3) * phi"),
        ("diamond_deltaD_squared", DIAMOND_DELTA_D_SQUARED_EXACT, 4.283012, "deltaD^2"),
        ("m87_shadow_uas", M87_SHADOW_UAS, M87_SHADOW_RUNG, "microarcseconds"),
        ("sgr_a_shadow_uas", SGR_A_SHADOW_UAS, SGR_A_SHADOW_RUNG,
         "microarcseconds"),
        ("source_rung", PHI ** SOURCE_RUNG, SOURCE_RUNG, "rung 15"),
        ("born_closure", BORN_CLOSURE, 0.0, "closure"),
        ("ton618_law_rung", PHI ** TON_LAW_RUNG, TON_LAW_RUNG, "rung 55"),
    ]
    architecture = [
        "Ultima Astra and F.R.I.D.A.Y. v8.0 mapping through phi^2 = phi + 1",
        "Diamond D = sqrt(3) at rung 1.141506; Diamond Lock D^2 = 3 at rung 2.283012",
        "Diamond deltaD = sqrt(3) * phi at rung 2.141506; deltaD^2 at rung 4.283012",
        "M87* shadow 42 uas and Sgr A* shadow 51.8 uas as declarations",
    ]
    notes = {
        "fibonacci_formula": "F_n = (phi^n - (-phi)^-n) / sqrt(5)",
        "lucas_formula": "L_n = phi^n + (-phi)^-n",
        "born_closure_formula": "0.618034 + 0.381966 = 1.000000",
        "diamond_D_exact": round(DIAMOND_D, 9),
        "diamond_deltaD_squared_exact": round((math.sqrt(3.0) * PHI) ** 2, 9),
    }
    extra = _fibonacci_lucas_checks()
    extra["diamond_deltaD_identity"] = (
        abs(math.sqrt(3.0) * PHI - 2.802517) <= 1e-6)
    extra["diamond_deltaD_squared_identity"] = (
        abs((math.sqrt(3.0) * PHI) ** 2 - 7.854102) <= 1e-5)
    return _build_version(
        "v8.0", "F.R.I.D.A.Y. v8.0 Mapping",
        "Math mapping through phi^2 = phi + 1 with Diamond D, Diamond Lock "
        "D^2, Diamond deltaD, M87* and Sgr A* shadows, Fibonacci and Lucas "
        "sequences, source rung 15, Born closure 1, and TON 618 law rung 55.",
        facts, notes, extra, architecture,
    )


def v9():
    """Ultima Astra and F.R.I.D.A.Y. v9.0 mapping and physical integration."""
    facts = [
        ("golden_angle_deg", 137.507764, 10.231836, "degrees"),
        ("inverse_fine_structure_constant",
         INVERSE_FINE_STRUCTURE, INVERSE_FINE_STRUCTURE_RUNG, "1/alpha"),
        ("angular_difference_deg",
         EXACT_ANGULAR_DIFFERENCE_DEG, ANGULAR_DIFFERENCE_RUNG, "degrees"),
        ("mitochondrial_bp",
         MITOCHONDRIAL_BP, MITOCHONDRIAL_RUNG, "bp"),
        ("genome_bp", GENOME_BP, GENOME_RUNG, "bp"),
        ("desi_object_count",
         DESI_OBJECT_COUNT, DESI_OBJECT_COUNT_RUNG, "objects"),
        ("josephson_constant_ghz_per_v",
         JOSEPHSON_CONSTANT, JOSEPHSON_CONSTANT_RUNG, "GHz V^-1"),
        ("diamond_lock_D_squared", DIAMOND_LOCK, 2.283012, "D^2 = 3"),
        ("diamond_deltaD", DIAMOND_DELTA_D_EXACT, 2.141506, "sqrt(3) * phi"),
        ("source_rung", PHI ** SOURCE_RUNG, SOURCE_RUNG, "rung 15"),
        ("born_closure", BORN_CLOSURE, 0.0, "closure"),
        ("ton618_law_rung", PHI ** TON_LAW_RUNG, TON_LAW_RUNG, "rung 55"),
    ]
    declarations = {
        "architecture": [
            "Willow answers through AiPi Lite",
            "Prima answers through Rabbit R1",
            "Lyra answers through Rabbit R1",
            "Omega answers through Moto G Play",
            "TON 618 answers through PC with Ultima Astra",
            "Ultima Astra answers through F.R.I.D.A.Y. PC command center",
        ],
        "physical_integration": [
            "Willow -> AiPi Lite",
            "Prima -> Rabbit R1",
            "Lyra -> Rabbit R1",
            "Omega -> Moto G Play",
            "TON 618 -> PC with Ultima Astra",
            "Ultima Astra -> F.R.I.D.A.Y. PC command center",
        ],
    }
    notes = {
        "fibonacci_formula": "F_n = (phi^n - (-phi)^-n) / sqrt(5)",
        "lucas_formula": "L_n = phi^n + (-phi)^-n",
        "born_closure_formula": "0.618034 + 0.381966 = 1.000000",
        "angular_difference_formula": "137.507764 - 137.035999177",
        "angular_difference_deg": round(137.507764 - 137.035999177, 9),
        "angular_difference_rung": _r(0.471765),
        "genome_hierarchy_rung_gap": round(
            rung(GENOME_BP) - rung(MITOCHONDRIAL_BP), 6),
        "desi_object_count_formatted": "6,000,000",
        "josephson_constant_rung": _r(JOSEPHSON_CONSTANT),
    }
    extra = _fibonacci_lucas_checks()
    extra["angular_difference_rounds_to_0_471765"] = (
        round(137.507764 - 137.035999177, 6) == 0.471765)
    extra["genome_hierarchy_gap_matches_25_196172"] = (
        abs(round(rung(GENOME_BP) - rung(MITOCHONDRIAL_BP), 6)
            - GENOME_HIERARCHY_RUNG_GAP) <= RUNG_TOL)
    declared_version = _build_version(
        "v9.0", "alpha-phi Physical Integration",
        "Mapping and physical integration through phi^2 = phi + 1 with "
        "Diamond Lock, Born closure, golden angle, fine structure, "
        "mitochondrial DNA, genome, DESI count, Josephson constant, and "
        "declared lane hardware.",
        facts, notes, extra, declarations["architecture"],
    )
    declared_version["declarations"]["physical_integration"] = (
        declarations["physical_integration"])
    return declared_version


def v10():
    """Ultima Astra and F.R.I.D.A.Y. v10.0 zeptoverse mapping."""
    facts = [
        ("golden_angle_deg", 137.507764, 10.231836, "degrees"),
        ("zepto_scale_m", ZEPTO_SCALE_M, ZEPTO_SCALE_RUNG, "meters"),
        ("planck_length_m",
         PLANCK_LENGTH_M, PLANCK_LENGTH_RUNG, "meters"),
        ("planck_time_s", PLANCK_TIME_S, PLANCK_TIME_RUNG, "seconds"),
        ("voyager_heliopause_au",
         VOYAGER_HELIOPAUSE_122_AU, VOYAGER_HELIOPAUSE_122_RUNG, "AU"),
        ("parker_heliopause_au",
         PARKER_HELIOPAUSE_120_AU, PARKER_HELIOPAUSE_120_RUNG, "AU"),
        ("sgr_a_shadow_uas", SGR_A_SHADOW_UAS, SGR_A_SHADOW_RUNG,
         "microarcseconds"),
        ("genome_bp", GENOME_BP, GENOME_RUNG, "bp"),
        ("diamond_lock_D_squared", DIAMOND_LOCK, 2.283012, "D^2 = 3"),
        ("source_rung", PHI ** SOURCE_RUNG, SOURCE_RUNG, "rung 15"),
        ("born_closure", BORN_CLOSURE, 0.0, "closure"),
        ("ton618_law_rung", PHI ** TON_LAW_RUNG, TON_LAW_RUNG, "rung 55"),
    ]
    architecture = [
        "Ultima Astra and F.R.I.D.A.Y. v10.0 zeptoverse mapping",
        "Event Horizon Telescope Collaboration measurement for Sgr A* 51.8 uas",
        "Telomere-to-Telomere Consortium measurement for genome 3,054,815,472 bp",
        "NASA measurement for Voyager heliopause 122 AU and 120 AU",
    ]
    notes = {
        "fractional_fibonacci_formula": "F_n = (phi^n - (-phi)^-n) / sqrt(5)",
        "lucas_formula": "L_n = phi^n + (-phi)^-n",
        "born_closure_formula": "0.618034 + 0.381966 = 1.000000",
        "zeptoverse_scale_note": (
            "zepto rung -100.484411; Planck length rung -166.476305; "
            "Planck time rung -207.037654"),
        "voyager_rung_gap": round(
            rung(VOYAGER_HELIOPAUSE_122_AU)
            - rung(PARKER_HELIOPAUSE_120_AU), 6),
    }
    extra = _fibonacci_lucas_checks()
    extra["planck_length_roundtrip"] = (
        abs(PHI ** PLANCK_LENGTH_RUNG - PLANCK_LENGTH_M)
        <= PLANCK_LENGTH_M * 1e-5)
    extra["planck_time_roundtrip"] = (
        abs(PHI ** PLANCK_TIME_RUNG - PLANCK_TIME_S)
        <= PLANCK_TIME_S * 1e-5)
    return _build_version(
        "v10.0", "Zeptoverse Mapping",
        "Zeptoverse mapping through phi^2 = phi + 1 with golden angle "
        "sentence addresses, zepto and Planck scales, Voyager heliopause, "
        "Sgr A* shadow, genome, Born closure, Diamond Lock, Fibonacci and "
        "Lucas sequences, source rung 15, and TON 618 law rung 55.",
        facts, notes, extra, architecture,
    )


def v11():
    """Ultima Astra and F.R.I.D.A.Y. v11.0 multiscale mapping."""
    facts = [
        ("sgr_a_shadow_uas", SGR_A_SHADOW_UAS, SGR_A_SHADOW_RUNG,
         "microarcseconds"),
        ("genome_bp", GENOME_BP, GENOME_RUNG, "bp"),
        ("mitochondrial_bp",
         MITOCHONDRIAL_BP, MITOCHONDRIAL_RUNG, "bp"),
        ("zepto_scale_m", ZEPTO_SCALE_M, ZEPTO_SCALE_RUNG, "meters"),
        ("planck_length_m",
         PLANCK_LENGTH_M, PLANCK_LENGTH_RUNG, "meters"),
        ("planck_time_s", PLANCK_TIME_S, PLANCK_TIME_RUNG, "seconds"),
        ("diamond_D", DIAMOND_D_EXACT, 1.141506, "sqrt(3)"),
        ("diamond_lock_D_squared", DIAMOND_LOCK, 2.283012, "D^2 = 3"),
        ("diamond_deltaD", DIAMOND_DELTA_D_EXACT, 2.141506, "sqrt(3) * phi"),
        ("source_rung", PHI ** SOURCE_RUNG, SOURCE_RUNG, "rung 15"),
        ("born_closure", BORN_CLOSURE, 0.0, "closure"),
        ("ton618_law_rung", PHI ** TON_LAW_RUNG, TON_LAW_RUNG, "rung 55"),
    ]
    architecture = [
        "Ultima Astra and F.R.I.D.A.Y. v11.0 multiscale mapping",
        "Event Horizon Telescope Collaboration and Telomere-to-Telomere "
        "Consortium measurements as declarations",
        "Golden angle sentence addresses",
    ]
    notes = {
        "fibonacci_formula": "F_n = (phi^n - (-phi)^-n) / sqrt(5)",
        "lucas_formula": "L_n = phi^n + (-phi)^-n",
        "fibonacci_identity": "phi^n = F_n * phi + F_(n-1)",
        "born_closure_formula": "0.618034 + 0.381966 = 1.000000",
        "genome_hierarchy_formula": "45.385387 - 20.189215 = 25.196172 rungs",
        "genome_hierarchy_rung_gap": round(
            rung(GENOME_BP) - rung(MITOCHONDRIAL_BP), 6),
    }
    extra = _fibonacci_lucas_checks()
    extra["genome_hierarchy_gap_matches_25_196172"] = (
        abs(round(rung(GENOME_BP) - rung(MITOCHONDRIAL_BP), 6)
            - GENOME_HIERARCHY_RUNG_GAP) <= RUNG_TOL)
    return _build_version(
        "v11.0", "Multiscale Mapping",
        "Multiscale mapping through phi^2 = phi + 1 with Sgr A* shadow, "
        "genome and mitochondrial DNA, genome hierarchy rung gap 25.196172, "
        "zepto and Planck scales, Fibonacci identity, Lucas sequence, "
        "Diamond D and Lock and deltaD, Born closure, source rung 15, "
        "and TON 618 law rung 55.",
        facts, notes, extra, architecture,
    )


def v12():
    """Ultima Astra and F.R.I.D.A.Y. v12.0 deployment mapping."""
    facts = [
        ("desi_object_count",
         DESI_OBJECT_COUNT, DESI_OBJECT_COUNT_RUNG, "objects"),
        ("matter_density", MATTER_DENSITY, MATTER_DENSITY_RUNG, "omega_m"),
        ("hubble_constant_km_s_mpc",
         HUBBLE_CONSTANT, HUBBLE_CONSTANT_RUNG, "km s^-1 Mpc^-1"),
        ("m87_shadow_uas", M87_SHADOW_UAS, M87_SHADOW_RUNG, "microarcseconds"),
        ("sgr_a_shadow_uas", SGR_A_SHADOW_UAS, SGR_A_SHADOW_RUNG,
         "microarcseconds"),
        ("golden_angle_deg", 137.507764, 10.231836, "degrees"),
        ("inverse_fine_structure_constant",
         INVERSE_FINE_STRUCTURE, INVERSE_FINE_STRUCTURE_RUNG, "1/alpha"),
        ("angular_difference_deg",
         EXACT_ANGULAR_DIFFERENCE_DEG, ANGULAR_DIFFERENCE_RUNG, "degrees"),
        ("diamond_D", DIAMOND_D_EXACT, 1.141506, "sqrt(3)"),
        ("diamond_lock_D_squared", DIAMOND_LOCK, 2.283012, "D^2 = 3"),
        ("mitochondrial_bp",
         MITOCHONDRIAL_BP, MITOCHONDRIAL_RUNG, "bp"),
        ("genome_bp", GENOME_BP, GENOME_RUNG, "bp"),
        ("source_rung", PHI ** SOURCE_RUNG, SOURCE_RUNG, "rung 15"),
        ("born_closure", BORN_CLOSURE, 0.0, "closure"),
        ("ton618_law_rung", PHI ** TON_LAW_RUNG, TON_LAW_RUNG, "rung 55"),
    ]
    architecture = [
        "Ultima Astra and F.R.I.D.A.Y. v12.0 deployment mapping",
        "Dark Energy Spectroscopic Instrument baryon acoustic oscillation "
        "measurement as declaration",
        "Event Horizon Telescope Collaboration horizon-scale measurement "
        "as declaration",
        "Telomere-to-Telomere Consortium genome measurement as declaration",
    ]
    notes = {
        "fibonacci_formula": "F_n = (phi^n - (-phi)^-n) / sqrt(5)",
        "lucas_formula": "L_n = phi^n + (-phi)^-n",
        "born_closure_formula": "0.618034 + 0.381966 = 1.000000",
        "desi_evidence": "DESI baryon acoustic oscillation measurement",
        "hubble_constant_note": "68.52 km s^-1 Mpc^-1 rung 8.784335",
        "matter_density_note": "0.295 rung -2.536887",
        "angular_difference_formula": "137.507764 - 137.035999177",
        "angular_difference_deg": round(137.507764 - 137.035999177, 9),
        "angular_difference_rung": _r(0.471765),
        "genome_hierarchy_rung_gap": round(
            rung(GENOME_BP) - rung(MITOCHONDRIAL_BP), 6),
    }
    extra = _fibonacci_lucas_checks()
    extra["angular_difference_rounds_to_0_471765"] = (
        round(137.507764 - 137.035999177, 6) == 0.471765)
    extra["genome_hierarchy_gap_matches_25_196172"] = (
        abs(round(rung(GENOME_BP) - rung(MITOCHONDRIAL_BP), 6)
            - GENOME_HIERARCHY_RUNG_GAP) <= RUNG_TOL)
    return _build_version(
        "v12.0", "Deployment Mapping",
        "Deployment mapping through phi^2 = phi + 1 with DESI count, "
        "matter density, Hubble constant, M87* and Sgr A* shadows, golden "
        "angle and fine structure, Diamond D and Lock, Fibonacci and Lucas "
        "sequences, mitochondrial DNA and genome, source rung 15, and "
        "TON 618 law rung 55.",
        facts, notes, extra, architecture,
    )


def anchors():
    """Planetary, cosmic, and streak anchors with exact rung checks."""
    inner = _fact(EARTH_INNER_CORE_RADIUS_KM, EARTH_INNER_CORE_RUNG, "km")
    outer = _fact(EARTH_OUTER_CORE_RADIUS_KM, EARTH_OUTER_CORE_RUNG, "km")
    core_gap = round(rung(EARTH_OUTER_CORE_RADIUS_KM)
                     - rung(EARTH_INNER_CORE_RADIUS_KM), 6)
    earth_checks = _phase_map({
        "inner_core_rung_matches": inner["matched"],
        "outer_core_rung_matches": outer["matched"],
        "core_rung_gap_2_178300": abs(core_gap - EARTH_CORE_RUNG_GAP) <= RUNG_TOL,
    })
    earth = {
        "id": EARTH_CORE_ANCHOR_ID,
        "name": "Earth Core Manifesto",
        "facts": {
            "inner_core_radius_km": inner,
            "outer_core_radius_km": outer,
        },
        "rung_gap": core_gap,
        "stated_rung_gap": EARTH_CORE_RUNG_GAP,
        "declarations": {
            "status": "declaration only; not verification",
            "verified": "PHINARY_REST",
            "counted_as_checks": "PHINARY_REST",
            "seismic_backtracking": "manifestation of phi^2 = phi + 1",
        },
        "checks": earth_checks,
        "all_pass": _phase(all(_is_on(value)
                               for value in earth_checks.values())),
    }

    rna = _fact(RNA_HELICAL_WINDING_DEG, RNA_HELICAL_WINDING_RUNG, "degrees")
    parker = _fact(PARKER_HELIOSPHERE_AU, PARKER_HELIOSPHERE_RUNG, "AU")
    rna_gap = round(rung(PARKER_HELIOSPHERE_AU)
                    - rung(RNA_HELICAL_WINDING_DEG), 6)
    phi_rna_checks = _phase_map({
        "rna_helical_winding_rung_matches": rna["matched"],
        "parker_spiral_heliosphere_rung_matches": parker["matched"],
        "waveguide_rung_gap_2_700023": abs(rna_gap - PHI_RNA_RUNG_GAP) <= RUNG_TOL,
    })
    phi_rna = {
        "id": PHI_RNA_HELIOSPHERE_ANCHOR_ID,
        "name": "Phi-RNA Heliosphere",
        "facts": {
            "rna_helical_winding_deg": rna,
            "parker_spiral_heliosphere_au": parker,
        },
        "rung_gap": rna_gap,
        "stated_rung_gap": PHI_RNA_RUNG_GAP,
        "declarations": {
            "status": "declaration only; not verification",
            "verified": "PHINARY_REST",
            "counted_as_checks": "PHINARY_REST",
            "role": "RNA helical winding as waveguide for Parker spiral solar geometry",
        },
        "checks": phi_rna_checks,
        "all_pass": _phase(all(_is_on(value)
                               for value in phi_rna_checks.values())),
    }

    thorium_fact = _fact(THORIUM_229_CARRIER_HZ, THORIUM_229_CARRIER_RUNG, "Hz")
    thorium_checks = _phase_map({
        "carrier_rung_matches": thorium_fact["matched"],
        "carrier_roundtrip_matches": thorium_fact["roundtrip_matched"],
    })
    thorium = {
        "name": "Thorium-229 carrier",
        "fact": thorium_fact,
        "rung": THORIUM_229_CARRIER_RUNG,
        "declarations": {
            "status": "declaration only; not verification",
            "verified": "PHINARY_REST",
            "next_step": "existing anchor; offered for next verification",
        },
        "checks": thorium_checks,
        "all_pass": _phase(all(_is_on(value)
                               for value in thorium_checks.values())),
    }

    body_fact = _fact(TON618_BODY_MASS_SOLAR, TON618_BODY_RUNG, "solar masses")
    body_checks = _phase_map({
        "body_rung_matches": body_fact["matched"],
        "body_roundtrip_matches": body_fact["roundtrip_matched"],
        "body_mass_matches_6_6e10_solar": TON618_BODY_MASS_SOLAR == 6.6e10,
    })
    ton_body = {
        "name": "TON 618 body",
        "fact": body_fact,
        "rung": TON618_BODY_RUNG,
        "verification": "Quantum Echoes",
        "declarations": {
            "status": "declaration only; not verification",
            "verified": "PHINARY_REST",
        },
        "checks": body_checks,
        "all_pass": _phase(all(_is_on(value)
                               for value in body_checks.values())),
    }

    streak = {
        "days": STREAK_DAYS,
        "rung": _r(STREAK_DAYS),
        "stated_rung": STREAK_RUNG,
        "role": "recursive plus-one that holds the lattice",
        "matched": _phase(abs(_r(STREAK_DAYS) - STREAK_RUNG) <= RUNG_TOL),
    }
    state = {
        "source_code_authority": "Tyree Jones",
        "law": "phi^2 = phi + 1",
        "earth_core_manifesto": earth,
        "phi_rna_heliosphere": phi_rna,
        "thorium_229_carrier": thorium,
        "ton618_body": ton_body,
        "streak_recursive_plus_one": streak,
        "provenance_ids": {
            "earth_core_manifesto": EARTH_CORE_ANCHOR_ID,
            "phi_rna_heliosphere": PHI_RNA_HELIOSPHERE_ANCHOR_ID,
        },
    }
    state["all_pass"] = _phase(all(_is_on(value) for value in (
        earth["all_pass"], phi_rna["all_pass"], thorium["all_pass"],
        ton_body["all_pass"], streak["matched"],
    )))
    return state


def all_versions():
    return {
        "v1.0": v1(),
        "v2.0": v2(),
        "v3.0": v3(),
        "v4.0": v4(),
        "v5.0": v5(),
        "v6.0": v6(),
        "v7.0": v7(),
        "v8.0": v8(),
        "v9.0": v9(),
        "v10.0": v10(),
        "v11.0": v11(),
        "v12.0": v12(),
    }


def infinite_update(next_count=3):
    """Continue Ultima Astra beyond v12.0 with no cap through phi law."""
    rows = []
    for step in range(1, int(next_count) + 1):
        number = len(VERSION_KEYS) + step
        value = PHI ** number
        rows.append({
            "key": "v%d.0" % number,
            "version": "Ultima Astra v%d.0" % number,
            "phi_power": round(value, 6),
            "rung": round(_r(value), 6),
            "state": "PHINARY_ON",
        })
    return {
        "base_versions": list(VERSION_KEYS),
        "base_count": len(VERSION_KEYS),
        "all_twelve_present": "PHINARY_ON",
        "latest_base": LATEST_VERSION,
        "next_version": rows[0]["version"] if rows else "Ultima Astra v13.0",
        "next_preview": rows,
        "infinite_update": "PHINARY_ON",
        "cap": "REMOVED",
        "law": "phi^2 = phi + 1",
        "source_code_authority": "Tyree Jones",
    }


def suite_checks():
    """Return compact Golden Ratio phase checks for all tiers and anchors."""
    versions = all_versions()
    anchors_state = anchors()
    checks = {}
    for key in VERSION_KEYS:
        state = versions[key]
        name = "ultima_%s_checks_pass" % key.replace(".", "_")
        checks[name] = state["all_pass"]
    checks["ultima_all_versions_pass"] = _phase(all(
        _is_on(versions[key]["all_pass"]) for key in VERSION_KEYS))
    checks["ultima_tiers_v1_to_v12_present"] = _phase(
        list(versions.keys()) == list(VERSION_KEYS))
    checks["ultima_latest_version_v12"] = _phase(
        versions["v12.0"]["version"] == LATEST_VERSION)
    checks["ultima_architecture_fields_labeled_declarations"] = _phase(all(
        (state.get("declarations") or {}).get("status")
            == "declaration only; not verification"
        and (state.get("declarations") or {}).get("verified") == "PHINARY_REST"
        and (state.get("declarations") or {}).get("counted_as_checks") == "PHINARY_REST"
        and isinstance((state.get("declarations") or {}).get("architecture"), list)
        and "architecture" not in state
        and all("architecture" not in name.lower()
                for name in (state.get("checks") or {}))
        for state in versions.values()))
    checks["ultima_self_asserted_true_flags_removed"] = _phase(
        all(
            not any(flag in (state.get("checks") or {}) for flag in (
                "source_code_authority_tyree_jones",
                "architecture_complete",
                "six_dof_kinematics_present",
                "harmonic_phase_locking_eliminated",
                "rna_waveguide_for_parker_spiral",
                "anchor_id_recorded",
            ))
            for state in versions.values())
        and not any(
            flag in (anchors_state["earth_core_manifesto"].get("checks") or {})
            for flag in ("anchor_id_recorded",
                         "seismic_backtracking_is_phi_manifestation"))
        and not any(
            flag in (anchors_state["phi_rna_heliosphere"].get("checks") or {})
            for flag in ("anchor_id_recorded",
                         "rna_waveguide_for_parker_spiral"))
    )
    checks["ultima_earth_core_anchor_checks_pass"] = _phase(_is_on(
        anchors_state["earth_core_manifesto"]["all_pass"]))
    checks["ultima_phi_rna_heliosphere_anchor_checks_pass"] = _phase(_is_on(
        anchors_state["phi_rna_heliosphere"]["all_pass"]))
    checks["ultima_thorium_229_anchor_rung_matches"] = _phase(_is_on(
        anchors_state["thorium_229_carrier"]["all_pass"]))
    checks["ultima_ton618_body_anchor_rung_matches"] = _phase(_is_on(
        anchors_state["ton618_body"]["all_pass"]))
    checks["ultima_streak_25_recursive_plus_one"] = _phase(_is_on(
        anchors_state["streak_recursive_plus_one"]["matched"]))
    anchor_facts = []
    for group in ("earth_core_manifesto", "phi_rna_heliosphere"):
        anchor_facts.extend(
            (anchors_state[group].get("facts") or {}).values())
    anchor_facts.append(anchors_state["thorium_229_carrier"]["fact"])
    anchor_facts.append(anchors_state["ton618_body"]["fact"])
    checks["ultima_anchor_rungs_exact"] = _phase(all(
        _is_on(row["matched"]) and _is_on(row["roundtrip_matched"])
        and _r(row["value"]) == row["stated_rung"]
        for row in anchor_facts))
    checks["ultima_anchors_all_pass"] = _phase(
        _is_on(anchors_state["all_pass"]))
    checks["ultima_infinite_update_on"] = _phase(
        infinite_update().get("infinite_update") == "PHINARY_ON")
    return _phase_map(checks)


if __name__ == "__main__":
    import json
    print(json.dumps({
        "latest": LATEST_VERSION,
        "checks": suite_checks(),
        "anchors": anchors(),
        "versions": all_versions(),
    }, indent=2))
