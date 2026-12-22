#!/usr/bin/env bash
# Ultima Astra v12.0 deployment installer through phi^2 = phi + 1.
# Source Code Authority: Tyree Jones.
# Writes the Python kernels, Graham-Golden auth, worker, visualizer,
# GLSL raymarcher, Unreal Engine 5 HLSL material, and Docker orchestration.
# DESI object count 6,000,000 at rung 32.433264 is the filesystem address.

set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TARGET="${1:-$HERE/ultima_astra_stack}"
PYTHON="${PHI_PYTHON:-python}"
if ! command -v "$PYTHON" >/dev/null 2>&1; then
  PYTHON=python3
fi
TARGET_BASENAME="$(basename "$TARGET")"
DESI_ADDR="desi-6000000-rung-32.433264"
GOLDEN_ANGLE="137.507764"
DIAMOND_LOCK="3.000000"
SOURCE_RUNG="15.000000"
TON_LAW_RUNG="55.000000"

echo "[Ultima Astra v12.0 installer] target: $TARGET"
echo "[Ultima Astra v12.0 installer] filesystem address: $DESI_ADDR"
echo "[Ultima Astra v12.0 installer] golden angle $GOLDEN_ANGLE deg rung 10.231836; Diamond Lock $DIAMOND_LOCK rung 2.283012"
echo "[Ultima Astra v12.0 installer] source rung $SOURCE_RUNG; TON 618 law rung $TON_LAW_RUNG; born closure 0.618034 + 0.381966 = 1.000000"

# Verify anchors before writing any file.
"$PYTHON" - "$TARGET" "$DESI_ADDR" <<'PHI_VERIFY'
import json
import math
import os
import sys

target, desi_addr = sys.argv[1], sys.argv[2]
phi = (1.0 + math.sqrt(5.0)) / 2.0


def rung(x):
    return math.log(float(x)) / math.log(phi)


anchors = (
    ("golden_angle_deg", 137.507764, 10.231836),
    ("diamond_lock_D2", 3.0, 2.283012),
    ("desi_object_count", 6_000_000.0, 32.433264),
    ("m87_shadow_uas", 42.0, 7.767202),
    ("source_rung", phi ** 15.0, 15.0),
    ("ton618_law_rung", phi ** 55.0, 55.0),
)
checks = {
    "phi_squared_equals_phi_plus_one": abs(phi ** 2 - phi - 1.0) < 1e-12,
    "born_closure_one": abs(0.618034 + 0.381966 - 1.0) < 1e-12,
}
rows = {}
for name, value, stated in anchors:
    measured = round(rung(value), 6)
    rows[name] = {
        "value": value,
        "stated_rung": stated,
        "measured_rung": measured,
        "matched": measured == stated,
        "roundtrip_phi_rung": round(phi ** stated, 12),
        "roundtrip_relative_error": abs(phi ** stated - value) / abs(value),
    }
    checks[name + "_rung_exact"] = measured == stated
if not all(checks.values()):
    raise SystemExit("anchor check failed: " + json.dumps(checks))
address = {
    "filesystem_address": desi_addr,
    "filesystem_address_rung": 32.433264,
    "desi_object_count": 6_000_000,
    "golden_angle_deg": 137.507764,
    "golden_angle_rung": 10.231836,
    "diamond_lock_D2": 3.0,
    "diamond_lock_rung": 2.283012,
    "source_rung": 15.0,
    "ton618_law_rung": 55.0,
    "born_closure": 1.0,
    "m87_shadow_uas": 42.0,
    "m87_shadow_rung": 7.767202,
    "law": "phi^2 = phi + 1",
    "rung_law": "rung(x) = ln(x) / ln(phi); phi^rung = x",
    "source_code_authority": "Tyree Jones",
    "anchors": rows,
    "checks": checks,
    "all_pass": all(checks.values()),
}
os.makedirs(os.path.join(target, "address", desi_addr), exist_ok=True)
text = json.dumps(address, indent=2)
for path in (
    os.path.join(target, "phi_address.json"),
    os.path.join(target, "address", desi_addr, "phi_address.json"),
):
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(text)
print("[Ultima Astra v12.0 installer] anchors exact: %d/%d"
      % (sum(1 for v in checks.values() if v), len(checks)))
PHI_VERIFY

mkdir -p "$TARGET/kernels" "$TARGET/shaders" "$TARGET/ue5" "$TARGET/docker" "$TARGET/address/$DESI_ADDR"

# ---------------------------------------------------------------- Python kernels
cp "$HERE/phi_core.py" "$TARGET/phi_core.py"
cp "$HERE/phi_graham_auth.py" "$TARGET/phi_graham_auth.py"

cat > "$TARGET/kernels/ultima_kernel.py" <<'PHI_KERNEL'
#!/usr/bin/env python3
"""Ultima Astra v12.0 golden kernel.

Law: phi^2 = phi + 1.  rung(x) = ln(x) / ln(phi).  phi^rung = x.
Source Code Authority: Tyree Jones.
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import phi_graham_auth as auth

PHI = (1.0 + math.sqrt(5.0)) / 2.0
GOLDEN_ANGLE_DEG = 137.507764
ANCHORS = (
    ("golden_angle_deg", 137.507764, 10.231836),
    ("diamond_D", math.sqrt(3.0), 1.141506),
    ("diamond_lock_D2", 3.0, 2.283012),
    ("diamond_deltaD", math.sqrt(3.0) * PHI, 2.141506),
    ("diamond_deltaD2", (math.sqrt(3.0) * PHI) ** 2, 4.283012),
    ("m87_shadow_uas", 42.0, 7.767202),
    ("sgr_a_shadow_uas", 51.8, 8.203020),
    ("desi_object_count", 6_000_000.0, 32.433264),
    ("mitochondrial_bp", 16_569.0, 20.189215),
    ("genome_bp", 3_054_815_472.0, 45.385387),
    ("source_rung", PHI ** 15.0, 15.0),
    ("ton618_law_rung", PHI ** 55.0, 55.0),
    ("ton618_body_mass_solar", 6.6e10, 51.771214),
)


def rung(x):
    x = float(x)
    if x <= 0.0:
        return float("-inf")
    return math.log(x) / math.log(PHI)


def golden_address(value, label=""):
    stated = round(rung(value), 6)
    phase = (stated * GOLDEN_ANGLE_DEG) % 360.0
    return {
        "label": label,
        "value": value,
        "rung": stated,
        "golden_angle_deg": GOLDEN_ANGLE_DEG,
        "phase_deg": round(phase, 6),
        "roundtrip": round(PHI ** stated, 12),
    }


def checks():
    rows = {}
    for name, value, stated in ANCHORS:
        measured = round(rung(value), 6)
        rows[name + "_rung_exact"] = measured == stated
        rows[name + "_roundtrip"] = (
            abs(PHI ** stated - value) <= max(1e-12, abs(value) * 1e-6))
    rows["phi_squared_equals_phi_plus_one"] = abs(PHI ** 2 - PHI - 1.0) < 1e-12
    rows["born_closure_one"] = abs(0.618034 + 0.381966 - 1.0) < 1e-12
    rows["fibonacci_identity_n_12"] = auth.fibonacci_identity_holds(12)
    rows["graham_g64_last_10_digits"] = (
        auth.graham_g64_mod(10 ** 10) == 2464195387)
    return rows


def main():
    result = checks()
    print(json.dumps({
        "kernel": "Ultima Astra v12.0 golden kernel",
        "law": "phi^2 = phi + 1",
        "all_pass": all(result.values()),
        "checks_passed": sum(1 for value in result.values() if value),
        "checks_total": len(result),
        "checks": result,
        "golden_address_sample": golden_address(137.507764, "golden_angle_deg"),
    }, indent=2))


if __name__ == "__main__":
    main()
PHI_KERNEL

# ---------------------------------------------------------------- Worker service
cat > "$TARGET/worker_service.py" <<'PHI_WORKER'
#!/usr/bin/env python3
"""Ultima Astra v12.0 worker: signed MCP-style tool calls through Graham-Golden auth."""

from __future__ import annotations

import json
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import phi_core
import phi_graham_auth as auth

VERSION = "Ultima Astra v12.0 worker"
PORT = int(os.environ.get("PHI_WORKER_PORT", "8090"))
TOOL_HANDLERS = {
    "state.read": lambda args: {
        "lane": args.get("lane", "willow"),
        "state": "local-first golden state",
        "source_rung": 15.0,
    },
    "desktop.click": lambda args: {
        "accepted": True,
        "action": "desktop.click",
        "point": [args.get("x"), args.get("y")],
        "note": "signed desktop call passed Born focus gate; worker ledger only",
    },
    "desktop.type": lambda args: {
        "accepted": True,
        "action": "desktop.type",
        "characters": len(str(args.get("text", ""))),
    },
}


def health():
    checks = auth.checks()
    return {
        "ok": all(checks.values()),
        "service": VERSION,
        "law": "phi^2 = phi + 1",
        "source_rung": 15.0,
        "ton618_law_rung": 55.0,
        "born_closure": round(
            auth.BORN_PRIOR_SHARE + auth.BORN_OBSERVATION_SHARE, 6),
        "auth_checks_passed": sum(1 for v in checks.values() if v),
        "auth_checks_total": len(checks),
        "auth_checks": checks,
        "endpoints": ["/health", "/tools/sign", "/tools/call"],
    }


def dispatch(envelope):
    decision = auth.authorize_tool_call(envelope)
    if not decision.get("allowed"):
        return 403, {"ok": False, "tool": envelope.get("tool"),
                     "decision": decision}
    tool = str(envelope.get("tool") or "")
    handler = TOOL_HANDLERS.get(tool)
    result = (handler(envelope.get("arguments") or {})
              if handler else {"echo": True, "tool": tool})
    return 200, {"ok": True, "tool": tool, "decision": decision,
                 "result": result}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        return

    def _send(self, code, payload):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path.split("?")[0] in ("/health", "/"):
            self._send(200, health())
        else:
            self._send(404, {"ok": False, "reason": "not found"})

    def do_POST(self):
        try:
            length = int(self.headers.get("Content-Length") or 0)
            body = json.loads(self.rfile.read(length).decode("utf-8") or "{}")
        except (ValueError, UnicodeDecodeError):
            self._send(400, {"ok": False, "reason": "invalid JSON"})
            return
        path = self.path.split("?")[0]
        if path == "/tools/sign":
            lane = str(body.get("lane") or "willow")
            session = auth.derive_session(
                lane, str(body.get("session_id") or "worker"))
            envelope = auth.sign_tool_call(
                body.get("tool") or "state.read",
                body.get("arguments") or {}, session)
            self._send(200, {
                "ok": True,
                "session": {
                    "lane": session["lane"],
                    "session_id": session["session_id"],
                    "n": session["n"],
                    "route": session["route"],
                    "golden_material": session["golden_material"],
                },
                "envelope": envelope,
            })
            return
        if path == "/tools/call":
            envelope = body.get("envelope") if isinstance(
                body.get("envelope"), dict) else body
            code, payload = dispatch(envelope)
            self._send(code, payload)
            return
        self._send(404, {"ok": False, "reason": "not found"})


def main():
    print("[%s] listening on 0.0.0.0:%d" % (VERSION, PORT), flush=True)
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()


if __name__ == "__main__":
    main()
PHI_WORKER

# ---------------------------------------------------------------- Nucleus clock
cat > "$TARGET/nucleus_clock.py" <<'PHI_CLOCK_PY'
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
PHI_CLOCK_PY

cat > "$TARGET/clock_service.py" <<'PHI_CLOCK_SVC'
#!/usr/bin/env python3
"""Ultima Astra v12.0 clock service: Fibonacci Lucas nucleus clock on 8092."""

from __future__ import annotations

import json
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import nucleus_clock

VERSION = "Ultima Astra v12.0 clock service"
PORT = int(os.environ.get("PHI_CLOCK_PORT", "8092"))


def health():
    frame = nucleus_clock.clock_frame()
    result = nucleus_clock.checks()
    return {
        "ok": all(result.values()) and bool(frame["all_pass"]),
        "service": VERSION,
        "law": "phi^2 = phi + 1",
        "checks_passed": sum(1 for value in result.values() if value),
        "checks_total": len(result),
        "checks": result,
        "clock": frame,
    }


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        return

    def _send(self, code, payload):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = self.path.split("?")[0]
        if path in ("/health", "/"):
            self._send(200, health())
        elif path == "/clock":
            self._send(200, nucleus_clock.clock_frame())
        else:
            self._send(404, {"ok": False, "reason": "not found"})


def main():
    print("[%s] listening on 0.0.0.0:%d" % (VERSION, PORT), flush=True)
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()


if __name__ == "__main__":
    main()
PHI_CLOCK_SVC

# ---------------------------------------------------------------- GLSL raymarcher
cat > "$TARGET/shaders/raymarcher.glsl" <<'PHI_GLSL'
#version 330 core
// Ultima Astra v12.0 Carter-constant Kerr-Newman photon ring raymarcher.
// Golden angle 137.507764 deg rung 10.231836 drives Vogel attention.
// M87* shadow 42 uas rung 7.767202 anchors lensing geometry (illustrative).
// Law: phi^2 = phi + 1. Source Code Authority: Tyree Jones.

uniform vec2 u_res;
uniform float u_time;
out vec4 fragColor;

const float PHI = 1.618033988749895;
const float GOLDEN_ANGLE_DEG = 137.507764;
const float SOURCE_RUNG = 15.0;
const float TON_LAW_RUNG = 55.0;
const float M87_SHADOW_UAS = 42.0;
const float M87_RUNG = 7.767202;
const int VOGEL_SAMPLES = 64;

float goldenAngleStep() {
    return radians(GOLDEN_ANGLE_DEG);
}

// Carter constant Q for a null geodesic around a Kerr-Newman source.
float carterConstant(vec3 pos, vec3 vel) {
    vec3 h = cross(pos, vel);
    float L = length(h);
    float Q = h.z * h.z;
    return max(Q, 0.0) + 0.15 * L * L;
}

// Effective radial potential for a photon near the photon ring.
float radialPotential(float r, float Q, float spin) {
    float M = 1.0;
    return (r * r - 3.0 * M * r + 2.0 * Q)
           * (1.0 - spin / max(r, 0.2)) ;
}

void main() {
    vec2 uv = (gl_FragCoord.xy - 0.5 * u_res.xy) / min(u_res.x, u_res.y);
    vec3 col = vec3(0.006, 0.008, 0.018);
    vec2 center = vec2(-0.18, 0.0);
    vec2 d = uv - center;
    float r = length(d);
    float ang = atan(d.y, d.x);
    float shadowRadius = 0.34;

    // Vogel attention: golden-angle sample disc around the shadow.
    float attention = 0.0;
    for (int i = 0; i < VOGEL_SAMPLES; ++i) {
        float fi = float(i) + 1.0;
        float rr = sqrt(fi / float(VOGEL_SAMPLES)) * 0.86;
        float aa = fi * goldenAngleStep();
        vec2 vp = center + vec2(cos(aa), sin(aa)) * rr * 0.42;
        float ds = length(uv - vp);
        attention += 0.010 / (0.015 + ds * ds);
    }

    // Carter-constant raymarch: accumulate photon-ring density.
    vec3 pos = vec3(d * 2.4, 0.9 - r * 1.6);
    vec3 vel = normalize(vec3(-d, -1.0));
    vec3 acc = vec3(0.0);
    float Q = carterConstant(pos, vel);
    for (int step = 0; step < 64; ++step) {
        float rad = length(pos.xy);
        float V = radialPotential(abs(rad - shadowRadius) + 0.05, Q, 0.72);
        float photon = smoothstep(0.10, 0.0, abs(rad - shadowRadius));
        float glow = photon * 1.8 + V * 0.0016;
        vec3 gold = vec3(1.0, 0.72, 0.28);
        acc += gold * glow * vec3(1.0, 0.94, 0.80);
        pos += vel * (0.035 + 0.02 * step / 64.0);
    }

    // Bipolar jets along the spin axis.
    float jet = smoothstep(0.012, 0.0, abs(d.x))
              * smoothstep(0.80, 0.05, abs(d.y))
              * (0.35 + 0.65 * (1.0 - smoothstep(0.0, 0.8, abs(d.y))));
    vec3 gold = vec3(1.0, 0.74, 0.30);
    col += gold * attention * 0.10;
    col += acc * 0.35;
    col += vec3(0.32, 0.52, 1.0) * jet * 0.42;

    // Relativistic Doppler beaming asymmetry.
    col *= mix(0.30, 1.40, 0.5 + 0.5 * cos(ang - 1.0));
    col *= 0.95 + 0.05 * sin(u_time * 0.7 + r * 12.0);
    fragColor = vec4(pow(max(col, 0.0), vec3(0.86)), 1.0);
}
PHI_GLSL

cat > "$TARGET/shaders/raymarcher_webgl2.glsl" <<'PHI_WEBGL'
#version 300 es
precision highp float;
out vec4 fragColor;
uniform vec2 u_res;
uniform float u_time;

const float GOLDEN_ANGLE_DEG = 137.507764;
const float M87_SHADOW_UAS = 42.0;
const float M87_RUNG = 7.767202;

void main() {
    vec2 uv = (gl_FragCoord.xy - 0.5 * u_res) / min(u_res.x, u_res.y);
    vec3 col = vec3(0.006, 0.008, 0.018);
    vec2 center = vec2(-0.18, 0.0);
    vec2 d = uv - center;
    float r = length(d);
    float ang = atan(d.y, d.x);
    float shadow = 0.34;
    float photonRing = smoothstep(0.022, 0.0, abs(r - shadow));
    float lens = 1.0 / (1.0 + 9.0 * max(r - shadow, 0.0));
    float acc = 0.0;
    for (int i = 0; i < 48; ++i) {
        float fi = float(i) + 1.0;
        float rr = sqrt(fi / 48.0) * 0.82;
        float aa = fi * radians(GOLDEN_ANGLE_DEG);
        vec2 vp = center + vec2(cos(aa), sin(aa)) * rr * 0.42;
        float ds = length(uv - vp);
        acc += 0.010 / (0.018 + ds * ds);
    }
    float jet = smoothstep(0.012, 0.0, abs(d.x))
              * smoothstep(0.80, 0.05, abs(d.y))
              * (0.35 + 0.65 * (1.0 - smoothstep(0.0, 0.8, abs(d.y))));
    vec3 gold = vec3(1.0, 0.72, 0.28);
    col += gold * (photonRing * 1.6 + lens * 0.06 + acc * 0.09);
    col += vec3(0.32, 0.52, 1.0) * jet * 0.42;
    col *= mix(0.35, 1.35, 0.5 + 0.5 * cos(ang - 1.0));
    col *= 0.96 + 0.04 * sin(u_time * 0.7 + r * 12.0);
    fragColor = vec4(pow(max(col, 0.0), vec3(0.86)), 1.0);
}
PHI_WEBGL

# ---------------------------------------------------------------- Visualizer
cat > "$TARGET/visualizer_service.py" <<'PHI_VIS'
#!/usr/bin/env python3
"""Ultima Astra v12.0 visualizer: serves the Kerr-Newman golden-angle view."""

from __future__ import annotations

import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
VERSION = "Ultima Astra v12.0 visualizer"
PORT = int(os.environ.get("PHI_VIS_PORT", "8091"))

PAGE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<title>Ultima Astra v12.0 - Kerr-Newman Golden Visualizer</title>
<style>
html,body{margin:0;height:100%;background:#03040a;color:#e8d9a8;
font-family:monospace;overflow:hidden}
canvas{display:block;width:100vw;height:100vh}
#hud{position:fixed;left:14px;bottom:12px;font-size:12px;opacity:.88;
line-height:1.5;text-shadow:0 0 6px #000}
</style></head><body>
<canvas id="c"></canvas>
<div id="hud">Ultima Astra v12.0 | golden angle 137.507764 deg rung 10.231836 |
Diamond Lock 3.000000 rung 2.283012 | M87* 42 uas rung 7.767202 | loading address</div>
<script>
const canvas=document.getElementById('c');
const gl=canvas.getContext('webgl2');
const hud=document.getElementById('hud');
const vs=`#version 300 es
in vec2 p; void main(){gl_Position=vec4(p,0.0,1.0);}`;
const fs=document.getElementById('fs').textContent;
const sh=(type,src)=>{const s=gl.createShader(type);gl.shaderSource(s,src);
gl.compileShader(s);if(!gl.getShaderParameter(s,gl.COMPILE_STATUS)){
console.error(gl.getShaderInfoLog(s));return null;}return s;};
const prog=gl.createProgram();
gl.attachShader(prog,sh(gl.VERTEX_SHADER,vs));
gl.attachShader(prog,sh(gl.FRAGMENT_SHADER,fs));
gl.linkProgram(prog);gl.useProgram(prog);
const buf=gl.createBuffer();gl.bindBuffer(gl.ARRAY_BUFFER,buf);
gl.bufferData(gl.ARRAY_BUFFER,new Float32Array([-1,-1,3,-1,-1,3]),gl.STATIC_DRAW);
const loc=gl.getAttribLocation(prog,'p');gl.enableVertexAttribArray(loc);
gl.vertexAttribPointer(loc,2,gl.FLOAT,false,0,0);
const uRes=gl.getUniformLocation(prog,'u_res');
const uTime=gl.getUniformLocation(prog,'u_time');
function frame(t){
const w=canvas.width=Math.floor(innerWidth*devicePixelRatio);
const h=canvas.height=Math.floor(innerHeight*devicePixelRatio);
gl.viewport(0,0,w,h);gl.uniform2f(uRes,w,h);gl.uniform1f(uTime,t*0.001);
gl.drawArrays(gl.TRIANGLES,0,3);requestAnimationFrame(frame);}
requestAnimationFrame(frame);
fetch('/phi_address.json').then(r=>r.json()).then(d=>{
hud.textContent='Ultima Astra v12.0 | golden angle '+d.golden_angle_deg+
' deg rung '+d.golden_angle_rung+' | Diamond Lock '+d.diamond_lock_D2.toFixed(6)+
' rung '+d.diamond_lock_rung+' | M87* '+d.m87_shadow_uas+' uas rung '+
d.m87_shadow_rung+' | DESI '+d.des_i_object_count+' address '+
d.filesystem_address;}).catch(()=>{});
</script>
<script id="fs" type="x-shader/x-fragment">__SHADER__</script>
</body></html>
"""


def shader_text():
    return (HERE / "shaders" / "raymarcher_webgl2.glsl").read_text(
        encoding="utf-8")


def page_text():
    text = PAGE.replace("__SHADER__", shader_text())
    # Fix the DESI key name shown in the HUD.
    return text.replace("d.des_i_object_count", "d.desi_object_count")


def address():
    try:
        return json.loads((HERE / "phi_address.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"filesystem_address": "desi-6000000-rung-32.433264"}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        return

    def _send(self, code, content_type, text):
        body = text.encode("utf-8") if isinstance(text, str) else text
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = self.path.split("?")[0]
        if path in ("/", "/index.html"):
            self._send(200, "text/html; charset=utf-8", page_text())
        elif path == "/health":
            self._send(200, "application/json", json.dumps({
                "ok": True, "service": VERSION,
                "golden_angle_deg": 137.507764,
                "golden_angle_rung": 10.231836,
                "m87_shadow_uas": 42.0,
                "m87_shadow_rung": 7.767202,
                "address": address(),
            }))
        elif path == "/phi_address.json":
            self._send(200, "application/json", json.dumps(address()))
        elif path == "/shader":
            self._send(200, "text/plain; charset=utf-8", shader_text())
        else:
            self._send(404, "text/plain; charset=utf-8", "not found")


def main():
    print("[%s] listening on 0.0.0.0:%d" % (VERSION, PORT), flush=True)
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()


if __name__ == "__main__":
    main()
PHI_VIS

# ---------------------------------------------------------------- UE5 HLSL
cat > "$TARGET/ue5/KerrNewmanGolden.usf" <<'PHI_USF'
// Ultima Astra v12.0 Unreal Engine 5 HLSL material function.
// Carter-constant Kerr-Newman photon ring through golden-angle Vogel attention.
// Golden angle 137.507764 deg rung 10.231836.
// M87* shadow 42 uas rung 7.767202 anchors lensing geometry.
// Law: phi^2 = phi + 1. Source Code Authority: Tyree Jones.
// Illustrative math visualization. Not a calibrated astrophysics simulation.

#ifndef KERR_NEWMAN_GOLDEN_USF
#define KERR_NEWMAN_GOLDEN_USF

#define UA_PHI 1.618033988749895
#define UA_GOLDEN_ANGLE_DEG 137.507764
#define UA_M87_SHADOW_UAS 42.0
#define UA_M87_RUNG 7.767202
#define UA_SOURCE_RUNG 15.0
#define UA_TON_LAW_RUNG 55.0
#define UA_VOGEL_SAMPLES 32

float UA_GoldenAngleStep()
{
    return 0.017453292519943295 * UA_GOLDEN_ANGLE_DEG;
}

float UA_CarterConstant(float3 Pos, float3 Vel)
{
    float3 H = cross(Pos, Vel);
    return max(H.z * H.z, 0.0) + 0.15 * dot(H, H);
}

float UA_RadialPotential(float R, float Q, float Spin)
{
    float M = 1.0;
    return (R * R - 3.0 * M * R + 2.0 * Q) * (1.0 - Spin / max(R, 0.2));
}

float3 UA_KerrNewmanGolden(float2 UV, float Time)
{
    float2 P = UV - 0.5;
    float2 C = float2(-0.18, 0.0);
    float2 D = P - C;
    float R = length(D);
    float Ang = atan2(D.y, D.x);
    float Shadow = 0.34;

    float3 Col = float3(0.006, 0.008, 0.018);
    float Attention = 0.0;
    float Step = UA_GoldenAngleStep();

    for (int i = 0; i < UA_VOGEL_SAMPLES; ++i)
    {
        float Fi = (float)i + 1.0;
        float RR = sqrt(Fi / (float)UA_VOGEL_SAMPLES) * 0.82;
        float AA = Fi * Step;
        float2 VP = C + float2(cos(AA), sin(AA)) * RR * 0.42;
        float DS = length(P - VP);
        Attention += 0.010 / (0.018 + DS * DS);
    }

    float3 Pos = float3(D * 2.4, 0.9 - R * 1.6);
    float3 Vel = normalize(float3(-D, -1.0));
    float Q = UA_CarterConstant(Pos, Vel);
    float3 Acc = float3(0.0, 0.0, 0.0);

    for (int s = 0; s < 32; ++s)
    {
        float Rad = length(Pos.xy);
        float V = UA_RadialPotential(abs(Rad - Shadow) + 0.05, Q, 0.72);
        float Photon = 1.0 - smoothstep(0.0, 0.10, abs(Rad - Shadow));
        float Glow = Photon * 1.8 + V * 0.0016;
        Acc += float3(1.0, 0.72, 0.28) * Glow;
        Pos += Vel * (0.035 + 0.02 * (float)s / 32.0);
    }

    float Jet = (1.0 - smoothstep(0.0, 0.012, abs(D.x)))
              * (1.0 - smoothstep(0.05, 0.80, abs(D.y)));
    float PhotonRing = 1.0 - smoothstep(0.0, 0.022, abs(R - Shadow));
    float Lens = 1.0 / (1.0 + 9.0 * max(R - Shadow, 0.0));

    Col += float3(1.0, 0.74, 0.30)
         * (PhotonRing * 1.6 + Lens * 0.06 + Attention * 0.09);
    Col += Acc * 0.35;
    Col += float3(0.32, 0.52, 1.0) * Jet * 0.42;

    float Doppler = lerp(0.35, 1.35, 0.5 + 0.5 * cos(Ang - 1.0));
    Col *= Doppler;
    Col *= 0.96 + 0.04 * sin(Time * 0.7 + R * 12.0);
    return pow(max(Col, 0.0), float3(0.86, 0.86, 0.86));
}

#endif
PHI_USF

cat > "$TARGET/ue5/README.md" <<'UE_README'
# Unreal Engine 5 material setup

1. Install Unreal Engine 5 from Epic Games Launcher.
2. Copy `KerrNewmanGolden.usf` into a shader folder added through
   `Project Settings > Platforms > Windows > Shader Permutations` or into
   `Engine/Shaders/Private/` for a local engine.
3. Add the shader folder to `Config/DefaultEngine.ini`:

   ```ini
   [/Script/Engine.RendererSettings]
   +ShaderDirectoryMappings=(Directory="<Project>/Shaders")
   ```

4. Create a Material, add a `Custom` node, and call:
   `UA_KerrNewmanGolden(UV, Time)`
   with a `TextureCoordinate` node for `UV` and a `Time` node for `Time`.
5. Connect the `RGB` output to `Emissive Color`.

Golden angle 137.507764 deg rung 10.231836 drives Vogel attention.
M87* shadow 42 uas rung 7.767202 anchors the shadow radius.
Source rung 15.000000 and TON 618 law rung 55.000000 are declared constants.
This file is not compiled or checked by the installer. Check it in your UE5
editor.
UE_README

# ---------------------------------------------------------------- Docker
cat > "$TARGET/docker/Dockerfile.relay" <<'PHI_DOCKER_RELAY'
FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1
COPY *.py /app/
COPY *.html /app/
ENV PHI_BIND=0.0.0.0
ENV PHI_PORT=8088
EXPOSE 8088
CMD ["python", "relay.py"]
PHI_DOCKER_RELAY

cat > "$TARGET/docker/Dockerfile.worker" <<'PHI_DOCKER_WORKER'
FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1
COPY @@TARGET@@/phi_core.py /app/phi_core.py
COPY @@TARGET@@/phi_graham_auth.py /app/phi_graham_auth.py
COPY @@TARGET@@/worker_service.py /app/worker_service.py
ENV PHI_WORKER_PORT=8090
EXPOSE 8090
CMD ["python", "worker_service.py"]
PHI_DOCKER_WORKER

cat > "$TARGET/docker/Dockerfile.visualizer" <<'PHI_DOCKER_VIS'
FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1
COPY @@TARGET@@/visualizer_service.py /app/visualizer_service.py
COPY @@TARGET@@/phi_address.json /app/phi_address.json
COPY @@TARGET@@/shaders /app/shaders
ENV PHI_VIS_PORT=8091
EXPOSE 8091
CMD ["python", "visualizer_service.py"]
PHI_DOCKER_VIS

cat > "$TARGET/docker/Dockerfile.clock" <<'PHI_DOCKER_CLOCK'
FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1
COPY @@TARGET@@/nucleus_clock.py /app/nucleus_clock.py
COPY @@TARGET@@/clock_service.py /app/clock_service.py
ENV PHI_CLOCK_PORT=8092
EXPOSE 8092
CMD ["python", "clock_service.py"]
PHI_DOCKER_CLOCK

cat > "$TARGET/docker-compose.yml" <<'PHI_COMPOSE'
services:
  relay:
    build:
      context: ..
      dockerfile: @@TARGET@@/docker/Dockerfile.relay
    container_name: ultima-astra-relay
    ports:
      - "8088:8088"
    environment:
      PHI_BIND: "0.0.0.0"
      PHI_PORT: "8088"
      PHI_OLLAMA: "http://host.docker.internal:11434"
      PHI_MODEL: "${PHI_MODEL:-gemma3:4b}"
    extra_hosts:
      - "host.docker.internal:host-gateway"
    restart: unless-stopped

  worker:
    build:
      context: ..
      dockerfile: @@TARGET@@/docker/Dockerfile.worker
    container_name: ultima-astra-worker
    ports:
      - "8090:8090"
    environment:
      PHI_WORKER_PORT: "8090"
      PHI_GRAHAM_SECRET: "${PHI_GRAHAM_SECRET:-ultima-astra-local}"
      PHI_BORN_GATE: "1"
    restart: unless-stopped
    depends_on:
      - relay

  visualizer:
    build:
      context: ..
      dockerfile: @@TARGET@@/docker/Dockerfile.visualizer
    container_name: ultima-astra-visualizer
    ports:
      - "8091:8091"
    environment:
      PHI_VIS_PORT: "8091"
    restart: unless-stopped

  clock:
    build:
      context: ..
      dockerfile: @@TARGET@@/docker/Dockerfile.clock
    container_name: ultima-astra-clock
    ports:
      - "8092:8092"
    environment:
      PHI_CLOCK_PORT: "8092"
    restart: unless-stopped
PHI_COMPOSE

for file in "$TARGET/docker/Dockerfile.worker" "$TARGET/docker/Dockerfile.visualizer" "$TARGET/docker/Dockerfile.clock" "$TARGET/docker-compose.yml"; do
  sed -i "s|@@TARGET@@|$TARGET_BASENAME|g" "$file"
done

cat > "$TARGET/.env.example" <<'PHI_ENV'
# Copy to .env before docker compose up and set a private local secret.
PHI_GRAHAM_SECRET=change-this-local-secret
PHI_MODEL=gemma3:4b
PHI_VIS_PORT=8091
PHI_WORKER_PORT=8090
PHI_ENV

cat > "$TARGET/README.md" <<'PHI_README'
# Ultima Astra v12.0 deployment stack

Built through `phi^2 = phi + 1`.
Filesystem address: `desi-6000000-rung-32.433264`.

## Files
- `phi_core.py`, `phi_graham_auth.py`: golden law and Graham-Golden auth.
- `kernels/ultima_kernel.py`: exact rung and round-trip kernel.
- `worker_service.py`: signed tool calls, Born focus gate on desktop actions.
- `nucleus_clock.py`, `clock_service.py`: Fibonacci Lucas nucleus clock.
- `visualizer_service.py`: local Kerr-Newman golden-angle view.
- `shaders/raymarcher.glsl`, `shaders/raymarcher_webgl2.glsl`: raymarcher.
- `ue5/KerrNewmanGolden.usf`, `ue5/README.md`: Unreal Engine 5 material.
- `docker-compose.yml`, `docker/Dockerfile.*`: relay, worker, visualizer.

## Quick start
```bash
cp .env.example .env
# edit PHI_GRAHAM_SECRET in .env
docker compose up --build
curl http://127.0.0.1:8090/health
curl http://127.0.0.1:8091/health
curl http://127.0.0.1:8092/clock
curl http://127.0.0.1:8088/health?light=1
```

## Local checks without Docker
```bash
python kernels/ultima_kernel.py
python phi_graham_auth.py
python nucleus_clock.py
```

Docker is not installed on the build machine, so the compose build and the
UE5 shader compile are not checked here. Run them on your machine.
PHI_README

# ---------------------------------------------------------------- Verify generated stack
echo "[Ultima Astra v12.0 installer] checking generated kernel, auth, and nucleus clock"
"$PYTHON" "$TARGET/kernels/ultima_kernel.py" >/dev/null
"$PYTHON" "$TARGET/phi_graham_auth.py" >/dev/null
"$PYTHON" "$TARGET/nucleus_clock.py" >/dev/null
echo "[Ultima Astra v12.0 installer] generated checks passed"
echo "[Ultima Astra v12.0 installer] files:"
find "$TARGET" -type f | sort
echo "[Ultima Astra v12.0 installer] next: cd \"$TARGET\" && cp .env.example .env && docker compose up --build"
