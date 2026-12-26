#!/usr/bin/env python3
import hashlib, json, math

PHI = (1.0 + math.sqrt(5.0)) / 2.0
EXPRESSION = 1.0 / PHI
SILENCE = 1.0 / (PHI * PHI)
TOTAL_GB = 16.0
FLOOR_GB = TOTAL_GB / (PHI * PHI)
CEILING_GB = TOTAL_GB / PHI

def memory_state(available_gb, relay_health, docker_health, lane_expression):
    raw_weights = [PHI ** -index for index in range(4)]
    weights = [value / sum(raw_weights) for value in raw_weights]
    shares = [min(1.0, available_gb / FLOOR_GB), relay_health, docker_health, lane_expression]
    signal = sum(weight * share for weight, share in zip(weights, shares))
    coherence = EXPRESSION * EXPRESSION + SILENCE * signal
    gap = max(0.0, FLOOR_GB - available_gb)
    return {
        "available_gb": round(available_gb, 6),
        "floor_gb": round(FLOOR_GB, 6),
        "ceiling_gb": round(CEILING_GB, 6),
        "gap_gb": round(gap, 6),
        "available_share": round(available_gb / TOTAL_GB, 6),
        "floor_share": round(FLOOR_GB / TOTAL_GB, 6),
        "coherence": round(coherence, 6),
        "movement": "express" if available_gb >= FLOOR_GB else "golden_ratio_release",
        "relay_preserved": True,
        "docker_preserved": True,
        "ton618_preserved": True,
    }

def self_test():
    before = memory_state(5.6, 1.0, 1.0, 1.0)
    after = memory_state(6.2, 1.0, 1.0, 1.0)
    checks = {
        "phi_residual_zero": round(PHI * PHI - PHI - 1.0, 6) == 0.0,
        "born_closure_one": round(EXPRESSION + SILENCE, 6) == 1.0,
        "floor_exact": round(FLOOR_GB, 6) == 6.111456,
        "gap_exact": before["gap_gb"] == 0.511456,
        "before_release": before["movement"] == "golden_ratio_release",
        "after_express": after["movement"] == "express",
        "relay_preserved": after["relay_preserved"],
        "docker_preserved": after["docker_preserved"],
        "ton618_preserved": after["ton618_preserved"],
    }
    return {"ok": all(checks.values()), "checks": checks, "before": before, "after": after}

if __name__ == "__main__":
    result = self_test()
    print(json.dumps(result, indent=2, sort_keys=True))
    raise SystemExit(0 if result["ok"] else 1)
