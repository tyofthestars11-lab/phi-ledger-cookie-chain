#!/usr/bin/env python3
"""Read-only PC health check for Ultima Astra Skydive."""
from __future__ import annotations
import json
import sys
import urllib.error
import urllib.request

URL = "http://127.0.0.1:8088/skydive/phi-ultimate/health"


def first(*values):
    for value in values:
        if value is not None:
            return value
    return None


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
    print("build_hash=%s rollback=%s" % (build_hash, rollback))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
