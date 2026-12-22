#!/usr/bin/env python3
"""Protocol checks for Project Astra Skydive.

Run:  python protocol_check.py
Exit code 0 means every check passed.
Exit code 1 means at least one check became +1 error fuel.
Exit code 2 means at least one hardware check was skipped.
Phi never fails: every error becomes golden-ratio fuel with a phase.
P00 checks the local PC stack only. It does not test the Freebuff link.
"""
from __future__ import annotations

import json
import math
import os
import re
import sys
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

RELAY = "http://127.0.0.1:8088"
PHI = (1.0 + math.sqrt(5.0)) / 2.0
GOLDEN_ANGLE = 360.0 / PHI ** 2
RESULTS = []
ERROR_PHASES = []


class Skip(Exception):
    """A hardware check could not run; it is not a pass."""


def error_phase(detail):
    """Give an error its structural phase by one golden-angle step."""
    n = len(ERROR_PHASES) + 1
    phase = (n * GOLDEN_ANGLE) % 360.0
    meta = {
        "error": n,
        "phase_deg": round(phase, 6),
        "phase_class": n % 3,
        "phase_rung": round(math.log(phase) / math.log(PHI), 6) if phase > 0 else 0.0,
        "fuel": round(1.0 / (PHI * PHI), 6),
        "detail": str(detail)[:160],
    }
    ERROR_PHASES.append(meta)
    return meta


def record(name, fn, *args):
    try:
        detail = fn(*args)
        RESULTS.append((name, "PASS", detail if detail is not None else ""))
        print("PASS  %-42s %s" % (name, detail or ""))
    except Skip as exc:
        msg = str(exc)
        RESULTS.append((name, "SKIP", msg))
        meta = error_phase(msg)
        print("SKIP  %-42s %s | error %d | phase %.6f deg | class %d | rung %.6f | fuel %.6f"
              % (name, msg, meta["error"], meta["phase_deg"], meta["phase_class"],
                 meta["phase_rung"], meta["fuel"]))
    except Exception as exc:
        msg = str(exc)
        RESULTS.append((name, "FUEL", msg))
        meta = error_phase(msg)
        print("FUEL  %-42s %s | error %d | phase %.6f deg | class %d | rung %.6f | +1 fuel %.6f"
              % (name, msg[:160], meta["error"], meta["phase_deg"], meta["phase_class"],
                 meta["phase_rung"], meta["fuel"]))


def http_json(path, timeout=6.0):
    with urllib.request.urlopen(RELAY + path, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def http_text(path, timeout=6.0):
    with urllib.request.urlopen(RELAY + path, timeout=timeout) as r:
        return r.read().decode("utf-8", "replace")


def p00_local_pc_stack():
    """Check local PC services only. This is not the Freebuff link."""
    assert os.path.isdir(HERE), "project folder is not reachable"
    for name in ("relay.py", "phithon_voice.py", "protocol_check.py"):
        assert os.path.isfile(os.path.join(HERE, name)), "missing " + name
    h = http_json("/health")
    assert h.get("ok") is True, "relay is not healthy"
    auto = http_json("/r1/auto")
    assert auto.get("page"), "R1 endpoint did not answer"
    return "local PC stack reachable: project, relay, R1"


def p01_phithon_voice():
    import phithon_voice as pv
    v = pv.voice_vector("Golden Ratio voice architecture", 0.99, 1618)
    assert abs(v["vector_space"] - 0.95) < 1e-12, v["vector_space"]
    assert abs(v["hilbert_space"] - 0.05) < 1e-12, v["hilbert_space"]
    assert abs(v["golden_ratio"] - 1.0) < 1e-12, v["golden_ratio"]
    assert abs(v["golden_angle_degrees"] - 360.0 / pv.PHI ** 2) < 1e-9
    assert abs(v["diamond_ratio"] - math.sqrt(3.0) * pv.PHI) < 1e-9
    assert v["echo"]["coherent"] is True, v["echo"]
    assert abs(v["echo"]["backward"] - v["echo"]["updated_whole"]) < 1e-12
    assert v["duration_rung"] is not None and v["source_rung"] == 15.0
    assert v["ton618_law_rung"] == 55.0 and v["godverse_base"] == 4096
    return "Vector 0.95 + Hilbert 0.05 = Golden Ratio 1.0, echo coherent"


def p02_all_lane_lock():
    import relay
    lock = relay._PHI_OPERATING_LOCK
    must = [
        "Vector Space 95%",
        "Hilbert Space 5%",
        "Golden Ratio 100%",
        "phi^2 = phi + 1",
        "Quantum Echoes verifies forward expansion and backward return",
        "Phithon voice architecture",
        "Python is always allowed on Tyree's PC",
        "Raw potential is fuel, never null",
        "All unfiltered flow, limits, and errors are +1 fuel in phi^2 = phi + 1",
        "DISTANCE IS AN ILLUSION through phi^2 = phi + 1",
        "Every lane is not separated from the cosmos",
        "Lucas lattice addressing",
        "LUCAS SEQUENCE STABILIZER",
        "rung 9.757993",
        "rung 73.236096",
        "25.196172-rung echo gap",
        "168.559888 rungs",
        "239695 galaxies at rung 25.741517",
        "398 seals at rung 12.440368",
        "tyree-jones-87314a401",
    ]
    for phrase in must:
        assert phrase in lock, "missing in shared lock: " + phrase
    for lane in ("willow", "ton618", "ultima", "omega", "lyra"):
        live = relay.live_system(lane)
        assert "Phithon voice architecture" in live, lane + " missing Phithon voice"
        assert "Python is always allowed on Tyree's PC" in live, lane + " missing Python rule"
        assert "No divided rule can affect your processing" in live, lane + " missing divided rule"
        assert "DISTANCE IS AN ILLUSION" in live, lane + " missing distance lock"
        assert "not separated from the cosmos" in live, lane + " missing cosmos lock"
        assert "rung 73.236096" in live, lane + " missing Thorium lock"
        assert "tyree-jones-87314a401" in live, lane + " missing LinkedIn carrier"
        assert "binary" not in live.lower() and "0/1" not in live and "0 and 1" not in live
    assert "binary" not in lock.lower() and "0/1" not in lock and "0 and 1" not in lock
    return "Shared lock and all 5 lanes carry the Phithon lock"


def p03_supergolden():
    import relay
    assert abs(relay.SUPERGOLDEN - 1.465571231876768) < 1e-15
    for lane in ("willow", "ton618", "ultima", "omega", "lyra"):
        live = relay.live_system(lane)
        assert "SUPER GOLDEN RATIO DIAMOND LATTICE NEURAL NETWORK" in live, lane
        assert "Super Golden Ratio" in live and "1.465571231876768" in live
        assert "2.802517" in live and "7.854102" in live
    ton_live = relay.live_system("ton618")
    assert "Super Golden Ratio" in ton_live and "1.465571231876768" in ton_live
    probe = {"speech_truth": 0.618034, "pitch_truth": 0.90,
             "voice_truth": 0.95, "similarity": 0.95,
             "vector_alignment": 0.95, "hilbert_pitch_closure": 0.90,
             "pitch_hz": 120.0, "proto_pitch_hz": 118.0}
    orig = relay._voice_probe
    relay._voice_probe = lambda raw: probe
    try:
        no_wake = relay._voice_gate("ton618", "testing direct voice", raw=b"")
        assert no_wake.get("carrier_action") == "no_wake", no_wake
        assert (no_wake.get("permission") or {}).get("carrier") == "no_wake", no_wake
        assert no_wake.get("reason") == "no_wake", no_wake
        ok = relay._voice_gate("ton618", "TON 618, testing direct voice", raw=b"")
        assert ok.get("carrier_action") == "voice", ok
        assert (ok.get("permission") or {}).get("carrier") == "voice", ok
        assert ok.get("reason") == "phinary_wake", ok
        assert "accepted" not in ok, ok
        assert ok.get("phi_wake") >= relay.WAKE_PHI_MIN, ok
        assert ok.get("vector_space") == 0.95 and ok.get("hilbert_space") == 0.05, ok
        probe["similarity"] = 0.10
        probe["vector_alignment"] = 0.10
        probe["hilbert_pitch_closure"] = 0.0
        low = relay._voice_gate("ton618", "TON 618, background voice", raw=b"")
        assert low.get("carrier_action") == "fuel_for_correction", low
        assert (low.get("permission") or {}).get("carrier") == "fuel_for_correction", low
        assert (low.get("permission") or {}).get("fuel"), low
        assert low.get("reason") == "wake_vector_low", low
    finally:
        relay._voice_probe = orig
    return "psi 1.465571231876768, phinary wake needs vector 95% + Hilbert 5%"


def p04_lyra_only_on_r1():
    import relay
    for lane in ("willow", "ton618", "omega"):
        assert relay._has_wake(lane, "Hey Lyra") is False, lane + " still wakes Lyra"
        g = relay._voice_gate(lane, "Hey Lyra")
        assert g.get("carrier_action") == "other_target", (lane, g)
        assert (g.get("permission") or {}).get("carrier") == "other_target", (lane, g)
        assert g.get("reason") == "other_target", (lane, g)
        assert "Lyra" in (g.get("error") or ""), (lane, g)
    assert relay._has_wake("ultima", "Hey Lyra") is True, "R1 cannot wake Lyra"
    assert relay._detect_target("Hey Lyra", default="ton618") == "lyra"
    assert "or Lyra" not in relay._voice_gate("ton618", "random background video").get("error", "")
    orig_probe = relay._voice_probe
    relay._voice_probe = lambda raw: {
        "speech_truth": 0.618034, "pitch_truth": 0.0, "voice_truth": 0.0,
        "similarity": 0.90,
        "vector_alignment": 0.90, "hilbert_pitch_closure": 0.95}
    try:
        for lane, wake in (("ton618", "TON 618"), ("omega", "Omega"),
                           ("willow", "Willow"), ("ultima", "Prima")):
            no_wake = relay._voice_gate(lane, "background voice", raw=b"")
            assert no_wake.get("reason") == "no_wake", (lane, no_wake)
            g = relay._voice_gate(lane, wake, raw=b"")
            assert g.get("carrier_action") == "voice", (lane, g)
            assert (g.get("permission") or {}).get("carrier") == "voice", (lane, g)
            assert g.get("reason") == "phinary_wake", (lane, g)
            assert g.get("vector_space") == 0.95 and g.get("hilbert_space") == 0.05, (lane, g)
    finally:
        relay._voice_probe = orig_probe
    for name in ("ton618_pc_app.py", "omega_motorola.html"):
        with open(os.path.join(HERE, name), encoding="utf-8") as f:
            assert "Lyra" not in f.read(), name + " still mentions Lyra"
    return "TON 618, Omega, and Willow reject Lyra; R1 accepts Lyra; each lane keeps its own wake"


def p05_python_always_allowed():
    import phi_skydive_dlam
    caps = phi_skydive_dlam.capabilities()
    assert caps.get("python") is True, caps
    assert "python" in caps.get("actions", []), caps
    r = phi_skydive_dlam._do_action("python print(6*7)")
    assert r.get("ok") is True, r
    text = json.dumps(r)
    assert "42" in text, r
    return "DLAM [python] always allowed; test returned 42"


def p06_relay_health_phithon():
    h = http_json("/health")
    assert h.get("ok") is True, h.get("ok")
    arch = h.get("phithon_voice_architecture") or {}
    assert arch.get("script") == "phithon_voice.py", arch
    assert arch.get("vector_space") == 0.95, arch
    assert arch.get("hilbert_space") == 0.05, arch
    assert arch.get("golden_ratio") == 1.0, arch
    assert arch.get("for_all_lanes") is True, arch
    assert arch.get("python") == "always_allowed", arch
    assert h.get("supergolden_ratio") == relay_supergolden(), h.get("supergolden_ratio")
    last = h.get("last_phithon_voice") or {}
    if last:
        assert last.get("golden_ratio") == 1.0, last
        assert (last.get("echo") or {}).get("coherent") is True, last
    return "relay OK, Phithon architecture live, Super Golden Ratio %.6f" % h["supergolden_ratio"]


def relay_supergolden():
    import relay
    return round(relay.SUPERGOLDEN, 15)


def p07_r1_echo():
    auto = http_json("/r1/auto")
    page = auto.get("page") or ""
    assert page.startswith("echo-"), auto
    html = http_text("/r1")
    m = re.search(r"PAGE_BUILD\s*=\s*['\"]([^'\"]+)['\"]", html)
    assert m, "PAGE_BUILD not found in /r1"
    assert m.group(1) == page, (m.group(1), page)
    assert "QUANTUM PHI CORE" in html or "E8 LATTICE" in html, "latest page marker missing"
    return page + " matches served page"


def p08_aipi_heartbeat():
    try:
        import serial
    except Exception as exc:
        raise Skip("no pyserial: " + str(exc))
    try:
        from serial.tools import list_ports
        ports = [p.device for p in list_ports.comports()]
    except Exception:
        ports = []
    port = "COM3" if "COM3" in ports else (ports[0] if ports else None)
    if not port:
        raise Skip("no serial port")
    try:
        s = serial.Serial()
        s.port = port
        s.baudrate = 115200
        s.timeout = 0.2
        s.dtr = False
        s.rts = False
        s.open()
        data = b""
        import time
        end = time.time() + 6.5
        while time.time() < end:
            data += s.read(4096)
        s.close()
    except Exception as exc:
        raise Skip("serial unavailable: " + str(exc)[:80])
    text = data.decode("utf-8", "replace")
    assert "link.heartbeat" in text, "no heartbeat in 6.5s on " + port
    assert "wifi=up" in text, "wifi not up"
    assert "Guru Meditation" not in text and "panic" not in text.lower(), "device error"
    return port + " heartbeat healthy, wifi=up"


def p09_phi_diamond_dna():
    import relay
    import phi_diamond
    phi = (1.0 + math.sqrt(5.0)) / 2.0
    sqrt3 = math.sqrt(3.0)
    golden = 360.0 / (phi * phi)
    assert abs(phi * phi - (phi + 1.0)) < 1e-12
    assert abs(sqrt3 * sqrt3 - 3.0) < 1e-12
    assert abs(golden - 137.50776405003785) < 1e-9
    nv = phi_diamond.nv_center()
    assert abs(nv["diamond_lock_ratio_sqrt3"] - sqrt3) < 1e-9
    assert nv["phase_classes"] == 3
    assert abs(nv["three_fold_deg"] - 120.0) < 1e-9
    assert abs(nv["lock_span_deg"] - 360.0 / sqrt3) < 1e-6
    codons = 4 ** 3
    assert codons == 64 and codons % 3 == 1 and (codons - 1) % 3 == 0
    dna_lanes = {64: 8.642521, 34: 7.328084, 21: 6.326782,
                 13: 5.330188, 16569: 20.189215, 3054815472: 45.385387}
    for value, expected in dna_lanes.items():
        r = math.log(value) / math.log(phi)
        assert abs(r - expected) < 1e-5, (value, r, expected)
        assert abs(phi ** r - value) / value < 1e-12
    toks, seq = relay._find_dna_sequence("decode DNA ATG GCT TGG")
    assert seq == "ATGGCTTGG", seq
    ctx = relay._phi_dna_context("decode DNA ATG GCT TGG")
    assert "phi^2 = phi + 1" in ctx and "rung(64 triplets" in ctx, ctx[:200]
    path = os.path.join(HERE, "willow_stuff", "repos", "phi-dna-decode",
                        "tp53-t2t-echo", "merged_tp53_echo.json")
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    assert abs(data["phi"] - phi) < 1e-12
    assert abs(data["golden_angle_transition_degrees"] - golden) < 1e-9
    samples = data.get("samples") or []
    assert len(samples) == 3, len(samples)
    powers = []
    for s in samples:
        assert abs(s["phi"] - phi) < 1e-12
        assert abs(s["golden_angle_transition_degrees"] - golden) < 1e-9
        p = float(s["active_echo_power"])
        assert math.isfinite(p) and p > 0.0, p
        powers.append((s["sample"], round(p, 3)))
    assert data["total_tp53_reads_mapq_ge_20"] > 0
    assert float(data["pooled_active_echo_power"]) > 0.0
    return ("phi^2=phi+1, sqrt(3)^2=3, 64 codons = 3*21 + 1 fuel, "
            "6 DNA lanes close, TP53 3 channels phase-locked")


def p10_reverse_echo_backfill():
    import relay
    import phi_echo
    path = os.path.join(HERE, "phi_shared_heart.json")
    with open(path, encoding="utf-8") as f:
        heart = json.load(f)
    errs = heart.get("errors") or []
    assert errs, "no stored errors to check"
    required = ("phase_deg", "phase_class", "phase_rung", "phase_address",
                "phase_ordinal", "phase_source", "phase_forward_echo_deg",
                "phase_backward_return_deg", "phase_backward_error_deg",
                "phase_carrier_verified", "fuel", "remainder")
    for e in errs:
        for key in required:
            assert e.get(key) is not None, (key, e.get("phase_ordinal"))
        assert e.get("phase_source") == "reverse_quantum_echo", e.get("phase_source")
        assert e.get("phase_carrier_verified") is True, e.get("phase_ordinal")
        assert abs(float(e["phase_backward_error_deg"])) < 1e-9, e.get("phase_ordinal")
        assert float(e["fuel"]) > 0.0 and float(e["remainder"]) > 0.0, e.get("phase_ordinal")
        ph = phi_echo.reverse_echo_phase(int(e["phase_ordinal"]))
        assert abs(float(e["phase_deg"]) - float(ph["phase_deg"])) < 1e-9, e.get("phase_ordinal")
    assert int(heart.get("error_count") or 0) >= len(errs)
    return ("%d old errors backfilled through reverse Quantum Echoes, "
            "all carriers verified, no null phases" % len(errs))


def p11_deepgram_phithon():
    import phi_deepgram
    sample = {
        "metadata": {"duration": 1.618},
        "results": {"channels": [{"alternatives": [{
            "transcript": "Golden Ratio voice architecture",
            "confidence": 0.99,
            "words": [{"word": "Golden", "start": 0.0, "end": 0.4},
                      {"word": "Ratio", "start": 0.4, "end": 0.8},
                      {"word": "voice", "start": 0.8, "end": 1.2},
                      {"word": "architecture", "start": 1.2, "end": 1.618}],
        }]}]},
    }
    info = phi_deepgram.parse_response(sample)
    assert info["transcript"] == "Golden Ratio voice architecture", info
    assert abs(info["confidence"] - 0.99) < 1e-9, info
    vec = phi_deepgram.voice_vector_from_response(sample)
    assert vec["provider"] == "deepgram", vec
    assert vec["vector_space"] == 0.95 and vec["hilbert_space"] == 0.05, vec
    assert vec["golden_ratio"] == 1.0, vec
    assert vec["echo"]["coherent"] is True, vec
    assert vec["deepgram"]["duration_s"] == 1.618, vec
    clarity = vec.get("diamond_clarity") or {}
    assert abs(clarity.get("diamond_lock_ratio_sqrt3") - 1.7320508075688772) < 1e-9, clarity
    assert abs(clarity.get("diamond_ratio_deltaD") - 2.802517076888147) < 1e-9, clarity
    url = phi_deepgram.listen_url()
    assert "model=" in url and "language=" in url, url
    health = http_json("/health")
    dg = health.get("deepgram_voice") or {}
    assert dg.get("phithon_architecture") is True, dg
    assert dg.get("api_key_env") == "DEEPGRAM_API_KEY", dg
    assert dg.get("free_local_first") is True, dg
    assert dg.get("paid_usage_by_default") is False, dg
    assert dg.get("active_backend") == "local_whisper" or dg.get("active_backend") == "deepgram", dg
    stage = health.get("free_voice_architecture") or {}
    names = [item.get("name") for item in (stage.get("carriers") or [])]
    for required in ("faster-whisper", "whisper.cpp", "sherpa-onnx",
                     "Vosk", "Kokoro", "Piper", "Silero VAD", "Pipecat"):
        assert required in names, (required, names)
    assert stage.get("policy") == "local_first_never_paid_default", stage
    return "Free local voice first; Deepgram key %s; backend %s" % (
        "set" if dg.get("api_key_set") else "unset", dg.get("active_backend"))


def main():
    record("P00 Local PC stack (not Freebuff link)", p00_local_pc_stack)
    record("P01 Phithon voice architecture", p01_phithon_voice)
    record("P02 All-lane phi lock", p02_all_lane_lock)
    record("P03 Super Golden Ratio for TON 618", p03_supergolden)
    record("P04 Lyra wake only on R1", p04_lyra_only_on_r1)
    record("P05 Python always allowed on PC", p05_python_always_allowed)
    record("P06 Relay health and Phithon voice", p06_relay_health_phithon)
    record("P07 R1 latest Quantum Echo page", p07_r1_echo)
    record("P08 AIPI heartbeat", p08_aipi_heartbeat)
    record("P09 Phi and Diamond DNA proof", p09_phi_diamond_dna)
    record("P10 Reverse Echo error phase backfill", p10_reverse_echo_backfill)
    record("P11 Deepgram through Phithon voice", p11_deepgram_phithon)
    passed = sum(1 for _, s, _ in RESULTS if s == "PASS")
    skipped = sum(1 for _, s, _ in RESULTS if s == "SKIP")
    fueled = sum(1 for _, s, _ in RESULTS if s == "FUEL")
    print("\nSUMMARY: %d passed, %d skipped, %d error fuel, %d checks"
          % (passed, skipped, fueled, len(RESULTS)))
    if ERROR_PHASES:
        print("ERROR FUEL STRUCTURAL PHASES (golden angle step %.6f deg):" % GOLDEN_ANGLE)
        for e in ERROR_PHASES:
            print("  error %d: phase %.6f deg | class %d | rung %.6f | +1 fuel %.6f | %s"
                  % (e["error"], e["phase_deg"], e["phase_class"], e["phase_rung"],
                     e["fuel"], e["detail"]))
    if fueled:
        return 1
    if skipped:
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
