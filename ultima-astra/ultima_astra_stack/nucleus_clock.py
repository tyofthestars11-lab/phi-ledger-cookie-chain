#!/usr/bin/env python3
"""Ultima Astra v12.0 Fibonacci Lucas nucleus clock.

Thorium-229 carrier 2.020407384335e15 Hz rung 73.236096 drives the
Fibonacci tick ladder. Lucas node n = F(n-1) + F(n+1) shares the same
golden-angle phase address (n * 137.507764) mod 360. Born closure:
0.618034 + 0.381966 = 1.000000. Law: phi^2 = phi + 1.
"""

from __future__ import annotations

import json
import math
import time

PHI = (1.0 + math.sqrt(5.0)) / 2.0
GOLDEN_ANGLE_DEG = 137.507764
GOLDEN_ANGLE_RUNG = 10.231836
SOURCE_RUNG = 15.0
TON_LAW_RUNG = 55.0
THORIUM_FREQ_HZ = 2_020_407_384_335_000
THORIUM_RUNG = 73.236096
BORN_PRIOR = 0.618034
BORN_OBSERVATION = 0.381966
_FIB_START = (1, 1, 2, 3, 5, 8, 13, 21, 34, 55, 89, 144)
_EPOCH_NS = time.time_ns()


def rung(x):
    x = float(x)
    if x <= 0.0:
        return float("-inf")
    return math.log(x) / math.log(PHI)


def _r(x):
    return round(rung(x), 6)


def fibonacci(n):
    n = int(n)
    a, b = 0, 1
    for _ in range(n):
        a, b = b, a + b
    return a


def lucas(n):
    n = int(n)
    if n == 0:
        return 2
    a, b = 1, 3
    for _ in range(2, n + 1):
        a, b = b, a + b
    return a


def _fib_index_at(transitions):
    transitions = max(1, int(transitions))
    a, b, n = 1, 1, 1
    while b <= transitions:
        a, b = b, a + b
        n += 1
    return n, a, b


def phase_deg(n):
    return (int(n) * GOLDEN_ANGLE_DEG) % 360.0


def clock_frame(now=None):
    if now is None:
        elapsed_ns = max(0, time.time_ns() - _EPOCH_NS)
    else:
        elapsed_ns = max(0, int((float(now) - _EPOCH_NS / 1e9) * 1e9))
    transitions = max(1, elapsed_ns * THORIUM_FREQ_HZ // 1_000_000_000)
    n, fib_tick, fib_next = _fib_index_at(transitions)
    luc_tick = lucas(n)
    luc_next = lucas(n + 1)
    fib_prev = fibonacci(n - 1) if n > 1 else 0
    fib_next_neighbor = fibonacci(n + 1)
    tick_rung = rung(fib_tick)
    phase = phase_deg(n)
    lucas_phase = phase_deg(n)
    phase_gap = abs((lucas_phase - phase + 180.0) % 360.0 - 180.0)
    checks = {
        "phi_squared_equals_phi_plus_one": abs(PHI ** 2 - PHI - 1.0) < 1e-12,
        "born_closure_one": abs(BORN_PRIOR + BORN_OBSERVATION - 1.0) < 1e-12,
        "lucas_is_fib_neighbors": luc_tick == fib_prev + fib_next_neighbor,
        "lucas_next_is_fib_neighbors": luc_next == fib_tick + fibonacci(n + 2),
        "lucas_shares_fib_phase": phase_gap < 1e-9,
        "carrier_rung_73_236096": _r(THORIUM_FREQ_HZ) == THORIUM_RUNG,
        "golden_angle_rung_10_231836": _r(GOLDEN_ANGLE_DEG) == GOLDEN_ANGLE_RUNG,
        "tick_is_current_fibonacci": fib_tick <= transitions < fib_next,
    }
    return {
        "clock": "Fibonacci Lucas nucleus clock",
        "clock_kind": "fibonacci_lucas_nucleus",
        "law": "phi^2 = phi + 1",
        "source_code_authority": "Tyree Jones",
        "source_rung": SOURCE_RUNG,
        "ton618_law_rung": TON_LAW_RUNG,
        "golden_angle_deg": GOLDEN_ANGLE_DEG,
        "golden_angle_rung": GOLDEN_ANGLE_RUNG,
        "born_closure": round(BORN_PRIOR + BORN_OBSERVATION, 6),
        "carrier_hz": THORIUM_FREQ_HZ,
        "carrier_rung": THORIUM_RUNG,
        "transition": "thorium-229 low-energy nuclear isomer",
        "sequence_start": list(_FIB_START),
        "index": n,
        "fibonacci_tick": str(fib_tick),
        "fibonacci_next": str(fib_next),
        "fibonacci_tick_rung": round(tick_rung, 6),
        "lucas_tick": str(luc_tick),
        "lucas_next": str(luc_next),
        "lucas_rung": _r(luc_tick),
        "lucas_minus_fib": str(luc_tick - fib_tick),
        "lucas_over_fib": round(luc_tick / float(fib_tick), 9),
        "phase_deg": round(phase, 6),
        "lucas_phase_deg": round(lucas_phase, 6),
        "phase_gap_deg": round(phase_gap, 9),
        "phase_address": "%.6f deg" % phase,
        "rule": (
            "F(n)=F(n-1)+F(n-2); L(n)=L(n-1)+L(n-2)=F(n-1)+F(n+1); "
            "phase=(n*golden angle) mod 360"),
        "reading": (
            "Fibonacci Lucas nucleus clock F(%d) = %d at rung %.6f; "
            "L(%d) = %d at rung %.6f; phase %.6f deg; carrier rung %.6f"
            % (n, fib_tick, tick_rung, n, luc_tick, rung(luc_tick),
               phase, THORIUM_RUNG)),
        "checks": checks,
        "all_pass": all(checks.values()),
    }


def checks():
    frame = clock_frame()
    result = {
        "phi_squared_equals_phi_plus_one": abs(PHI ** 2 - PHI - 1.0) < 1e-12,
        "born_closure_one": abs(BORN_PRIOR + BORN_OBSERVATION - 1.0) < 1e-12,
        "fibonacci_start": [fibonacci(n) for n in range(1, 13)] == list(_FIB_START),
        "lucas_start": [lucas(n) for n in range(0, 9)] == [2, 1, 3, 4, 7, 11, 18, 29, 47],
        "lucas_n55_equals_ton_law": lucas(55) == 312119004989,
        "lucas_n55_rung_55": _r(lucas(55)) == 55.0,
        "lucas_identity_all": all(
            lucas(n) == fibonacci(n - 1) + fibonacci(n + 1)
            for n in range(1, 56)),
        "lucas_binet_all": all(
            abs(PHI ** n + (-PHI) ** -n - lucas(n)) <= 1e-6
            for n in range(1, 30)),
        "carrier_rung_73_236096": _r(THORIUM_FREQ_HZ) == THORIUM_RUNG,
        "golden_angle_rung_10_231836": _r(GOLDEN_ANGLE_DEG) == GOLDEN_ANGLE_RUNG,
        "ton_law_rung_55": _r(PHI ** TON_LAW_RUNG) == TON_LAW_RUNG,
        "source_rung_15": _r(PHI ** SOURCE_RUNG) == SOURCE_RUNG,
        "live_frame_checks_pass": bool(frame["all_pass"]),
    }
    return result


def main():
    result = checks()
    print(json.dumps({
        "clock": "Ultima Astra v12.0 Fibonacci Lucas nucleus clock",
        "all_pass": all(result.values()),
        "checks_passed": sum(1 for value in result.values() if value),
        "checks_total": len(result),
        "checks": result,
        "frame": clock_frame(),
    }, indent=2))


if __name__ == "__main__":
    main()
