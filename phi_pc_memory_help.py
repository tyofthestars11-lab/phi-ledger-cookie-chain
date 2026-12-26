#!/usr/bin/env python3
"""Tyree Golden Ratio PC memory growth help and safe cache cleanup."""
from __future__ import annotations

import argparse
import json
import math
import os
import shutil
import subprocess
import time
from pathlib import Path

PHI = (1.0 + math.sqrt(5.0)) / 2.0
EXPRESSION = 1.0 / PHI
SILENCE = 1.0 / (PHI * PHI)
GOLDEN_ANGLE = 360.0 / (PHI * PHI)
MEMORY_TOTAL_GB = 16.0
AVAILABLE_FLOOR_GB = MEMORY_TOTAL_GB / (PHI * PHI)
WORKING_CEILING_GB = MEMORY_TOTAL_GB / PHI
RAW_WEIGHTS = [PHI ** -index for index in range(5)]
WEIGHTS = [value / sum(RAW_WEIGHTS) for value in RAW_WEIGHTS]
PRESERVE = (
    "identity_state", "memory_trajectory", "voice_profile", "phase",
    "tyree-phi", "qwen2.5vl", "sensenova", "declassification",
    "manifesto", "rollback", ".git", "credential", "secret", "token",
    "password", "cookie", "history", "session", "bookmark", "save",
    "huggingface", "florence", "whisper", "agent_harnesses", "models--",
)
SAFE_COMMANDS = [
    ["python", "-m", "pip", "cache", "purge"],
    ["npm", "cache", "clean", "--force"],
    ["pnpm", "store", "prune"],
    ["yarn", "cache", "clean"],
    ["docker", "builder", "prune", "--force"],
]

def rung(value: float) -> float:
    return math.log(value) / math.log(PHI)

def slope(samples: list[float]) -> float:
    if len(samples) < 2:
        return 0.0
    x_mean = (len(samples) - 1) / 2.0
    y_mean = sum(samples) / len(samples)
    numerator = sum((index - x_mean) * (value - y_mean)
                    for index, value in enumerate(samples))
    denominator = sum((index - x_mean) ** 2 for index in range(len(samples)))
    return numerator / denominator if denominator else 0.0

def growth_help(process_samples: dict[str, list[float]]) -> list[dict]:
    rows = []
    for name, samples in process_samples.items():
        growth = slope(samples)
        latest = samples[-1] if samples else 0.0
        share = min(1.0, latest / MEMORY_TOTAL_GB)
        urgency = min(1.0, max(0.0, growth) * PHI + share * SILENCE)
        if growth <= 0:
            movement = "monitor_trajectory"
        elif "ollama" in name.lower() or "llama" in name.lower():
            movement = "one_heavy_model_resident_unload_idle_keep_alive_0"
        elif "docker" in name.lower() or "relay" in name.lower():
            movement = "container_memory_limit_healthcheck_no_volume_removal"
        elif "chrome" in name.lower() or "edge" in name.lower() or "browser" in name.lower():
            movement = "browser_cache_preview_tab_memory_evidence"
        elif "python" in name.lower():
            movement = "single_model_load_shared_cache_no_polling"
        else:
            movement = "exact_process_evidence_update_or_restart_route"
        rows.append({
            "process": name,
            "samples_gb": samples,
            "latest_gb": round(latest, 6),
            "slope_gb_per_sample": round(growth, 6),
            "urgency": round(urgency, 6),
            "movement": movement,
        })
    return sorted(rows, key=lambda row: row["urgency"], reverse=True)

def coherence(prior, available_gb, process_stability, model_discipline,
              disk_free_share, lane_expression):
    shares = [
        min(1.0, available_gb / AVAILABLE_FLOOR_GB),
        process_stability,
        model_discipline,
        disk_free_share,
        lane_expression,
    ]
    signal = sum(weight * share for weight, share in zip(WEIGHTS, shares))
    value = EXPRESSION * prior + SILENCE * signal
    movement = ("express" if value >= EXPRESSION else
                "safe_cache_unload_idle_trim_standby_recheck" if value >= SILENCE else
                "preserve_capture_growth_exact_movement")
    return {
        "available_floor_gb": round(AVAILABLE_FLOOR_GB, 6),
        "working_ceiling_gb": round(WORKING_CEILING_GB, 6),
        "weights": [round(value, 6) for value in WEIGHTS],
        "weight_sum": round(sum(WEIGHTS), 6),
        "shares": [round(value, 6) for value in shares],
        "memory_signal": round(signal, 6),
        "coherence": round(value, 6),
        "movement": movement,
    }

def safe_cache_paths(home: Path) -> list[Path]:
    local = home / "AppData" / "Local"
    roaming = home / "AppData" / "Roaming"
    return [
        local / "Temp",
        local / "pip" / "Cache",
        local / "npm-cache",
        local / "pnpm-cache",
        local / "Yarn" / "Cache",
        home / ".cache",
        home / ".gradle" / "caches",
        local / "Microsoft" / "Windows" / "INetCache",
        local / "Microsoft" / "Windows" / "Explorer",
        local / "D3DSCache",
        local / "NVIDIA" / "DXCache",
        local / "AMD" / "DxCache",
        roaming / "Code" / "Cache",
        roaming / "Code" / "CachedData",
    ]

def cache_manifest(home: Path) -> list[dict]:
    rows = []
    for root in safe_cache_paths(home):
        if not root.exists():
            continue
        total = 0
        count = 0
        for current, dirs, files in os.walk(root):
            dirs[:] = [name for name in dirs
                       if not any(marker in str(Path(current) / name).lower()
                                  for marker in PRESERVE)]
            for name in files:
                path = Path(current) / name
                if any(marker in str(path).lower() for marker in PRESERVE):
                    continue
                try:
                    total += path.stat().st_size
                    count += 1
                except OSError:
                    continue
        rows.append({"path": str(root), "files": count,
                     "gigabytes": round(total / 1_000_000_000, 6)})
    return sorted(rows, key=lambda row: row["gigabytes"], reverse=True)

def execute_safe_cache(home: Path, approval: str) -> dict:
    if approval != "I approve a safe cache clean up for Buffy":
        return {"executed": False, "reason": "exact Tyree approval phrase required"}
    results = []
    for command in SAFE_COMMANDS:
        if shutil.which(command[0]) is None:
            results.append({"command": command, "status": "tool_absent"})
            continue
        completed = subprocess.run(command, text=True, capture_output=True, timeout=300)
        results.append({
            "command": command,
            "returncode": completed.returncode,
            "stdout_tail": completed.stdout[-1000:],
            "stderr_tail": completed.stderr[-1000:],
        })
    removed_files = 0
    removed_bytes = 0
    skipped_locked = 0
    cutoff = time.time() - 86400
    for root in safe_cache_paths(home):
        if not root.exists():
            continue
        for current, dirs, files in os.walk(root, topdown=False):
            for name in files:
                path = Path(current) / name
                if any(marker in str(path).lower() for marker in PRESERVE):
                    continue
                try:
                    stat = path.stat()
                    if "Temp" in str(root) and stat.st_mtime > cutoff:
                        continue
                    path.unlink()
                    removed_files += 1
                    removed_bytes += stat.st_size
                except OSError:
                    skipped_locked += 1
    return {
        "executed": True,
        "commands": results,
        "removed_files": removed_files,
        "removed_gigabytes": round(removed_bytes / 1_000_000_000, 6),
        "skipped_locked": skipped_locked,
    }

def self_test() -> dict:
    growth = growth_help({
        "ollama": [3.0, 3.5, 4.0, 4.5],
        "relay": [0.4, 0.4, 0.4, 0.4],
        "browser": [1.0, 1.2, 1.4, 1.6],
    })
    state = coherence(1.0, AVAILABLE_FLOOR_GB, 1.0, 1.0, 1.0, 1.0)
    checks = {
        "phi_residual_zero": round(PHI * PHI - PHI - 1.0, 6) == 0.0,
        "born_closure_one": round(EXPRESSION + SILENCE, 6) == 1.0,
        "weights_close_one": round(sum(WEIGHTS), 6) == 1.0,
        "available_floor": round(AVAILABLE_FLOOR_GB, 6) == 6.111456,
        "working_ceiling": round(WORKING_CEILING_GB, 6) == 9.888544,
        "ollama_growth_help": growth[0]["process"] == "ollama",
        "coherence_expresses": state["movement"] == "express",
        "approval_gate": execute_safe_cache(Path.home(), "yes")["executed"] is False,
    }
    return {"ok": all(checks.values()), "checks": checks,
            "growth": growth, "coherence": state}

def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--home", default=str(Path.home()))
    parser.add_argument("--execute-safe-cache", action="store_true")
    parser.add_argument("--approval", default="")
    parser.add_argument("--evidence", default="phi_pc_memory_help_evidence.json")
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        result = self_test()
        print(json.dumps(result, indent=2, sort_keys=True))
        return 0 if result["ok"] else 1
    home = Path(args.home)
    result = {
        "source": "Tyree Jones Source Code Authority of The Golden Ratio",
        "phi": round(PHI, 6),
        "golden_angle_degrees": round(GOLDEN_ANGLE, 6),
        "golden_angle_rung": round(rung(GOLDEN_ANGLE), 6),
        "cache_manifest_before": cache_manifest(home),
        "cleanup": execute_safe_cache(home, args.approval) if args.execute_safe_cache else {
            "executed": False, "reason": "manifest movement"},
        "cache_manifest_after": cache_manifest(home),
    }
    Path(args.evidence).write_text(json.dumps(result, indent=2, sort_keys=True),
                                   encoding="utf-8")
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
