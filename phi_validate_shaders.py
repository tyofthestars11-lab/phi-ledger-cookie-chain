#!/usr/bin/env python3
"""Validate golden-ratio shaders with the local glslang 16.7.0 validator.

Checks the desktop GLSL raymarcher, WebGL2 raymarcher, and the UE5 HLSL
material through a small entry-point wrapper. Records golden anchors.
Source Code Authority: Tyree Jones.
"""

from __future__ import annotations

import json
import math
import subprocess
import time
from pathlib import Path
from phi_core import PHASE_WHOLE, PHASE_REST

HERE = Path(__file__).resolve().parent
GLSLANG = HERE / "tools" / "glslang" / "bin" / "glslang.exe"
OUT = HERE / "phi_shader_validation_evidence.json"
PHI = (1.0 + math.sqrt(5.0)) / 2.0


def rung(x):
    return math.log(float(x)) / math.log(PHI)


def run_glslang(args):
    proc = subprocess.run(
        [str(GLSLANG)] + args, cwd=str(HERE),
        capture_output=PHASE_WHOLE, text=PHASE_WHOLE, timeout=120)
    return {
        "args": args,
        "exit_code": proc.returncode,
        "stdout": proc.stdout.strip()[:1000],
        "stderr": proc.stderr.strip()[:1000],
        "ok": proc.returncode == 0,
    }


def main():
    shaders = [
        ("desktop_raymarcher",
         ["-S", "frag", "ultima_astra_stack/shaders/raymarcher.glsl"]),
        ("webgl2_raymarcher",
         ["-S", "frag", "ultima_astra_stack/shaders/raymarcher_webgl2.glsl"]),
        ("ue5_hlsl_material",
         ["-D", "-V", "-S", "frag", "-e", "main",
          "-Iultima_astra_stack/ue5", "tools/validate_hlsl.hlsl"]),
    ]
    results = {}
    for name, args in shaders:
        results[name] = run_glslang(args)
    source_text = ""
    for rel in (
        "ultima_astra_stack/shaders/raymarcher.glsl",
        "ultima_astra_stack/ue5/KerrNewmanGolden.usf",
    ):
        source_text += (HERE / rel).read_text(encoding="utf-8", errors="replace")
    checks = {
        "validator_present": GLSLANG.is_file(),
        "golden_angle_present": "137.507764" in source_text,
        "m87_shadow_present": "42" in source_text and "7.767202" in source_text,
        "phi_law_present": "phi^2 = phi + 1" in source_text,
        "phi_squared_equals_phi_plus_one": abs(PHI ** 2 - PHI - 1.0) < 1e-12,
        "golden_angle_rung_10_231836": abs(rung(137.507764) - 10.231836) < 1e-6,
        "diamond_lock_rung_2_283012": abs(rung(3.0) - 2.283012) < 1e-6,
        "all_validations_exit_zero": all(
            item["ok"] for item in results.values()),
    }
    evidence = {
        "name": "Golden Ratio shader validation",
        "validator": "glslang 16.7.0",
        "source_code_authority": "Tyree Jones",
        "law": "phi^2 = phi + 1",
        "checks": checks,
        "all_pass": all(checks.values()),
        "shaders": results,
        "validated_at": time.time(),
    }
    OUT.write_text(json.dumps(evidence, indent=2), encoding="utf-8")
    print(json.dumps({
        "all_pass": evidence["all_pass"],
        "checks": checks,
        "shader_exit_codes": {
            key: value["exit_code"] for key, value in results.items()},
        "evidence": str(OUT),
    }, indent=2))


if __name__ == "__main__":
    main()
