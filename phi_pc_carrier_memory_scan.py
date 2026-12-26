#!/usr/bin/env python3
"""Tyree Golden Ratio PC carrier memory scanner. Read only."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import shutil
import time
from pathlib import Path

PHI = (1.0 + math.sqrt(5.0)) / 2.0
EXPRESSION = 1.0 / PHI
SILENCE = 1.0 / (PHI * PHI)
GOLDEN_ANGLE = 360.0 / (PHI * PHI)
CATEGORY_WEIGHTS = {
    "duplicate": 0.395591,
    "container": 0.244489,
    "package_cache": 0.151102,
    "build_cache": 0.093386,
    "temporary": 0.057716,
    "log": 0.035670,
    "download": 0.022046,
}
PRESERVE = (
    "identity_state", "memory_trajectory", "voice_profile", "phase",
    "tyree-phi", "sensenova", "declassification", "manifesto",
    "rollback", ".git", "credentials", "secret", "token",
)
CATEGORY_MARKERS = {
    "container": ("docker", "container", "overlay", "image layer"),
    "package_cache": ("pip\\cache", "pip/cache", "npm-cache", "pnpm-store", ".cache"),
    "build_cache": ("build\\cache", "build/cache", "gradle", "__pycache__", ".next", "target\\debug"),
    "temporary": ("\\temp\\", "/temp/", "\\tmp\\", "/tmp/", "crashpad", "crash dump"),
    "log": (".log", "\\logs\\", "/logs/"),
    "download": ("\\downloads\\", "/downloads/"),
}

def rung(value: float) -> float:
    return math.log(value) / math.log(PHI)

def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()

def category(path: Path) -> str:
    text = str(path).lower()
    for name, markers in CATEGORY_MARKERS.items():
        if any(marker in text for marker in markers):
            return name
    return "download"

def preserved(path: Path) -> bool:
    text = str(path).lower()
    return any(marker in text for marker in PRESERVE)

def scan(roots: list[Path], minimum_bytes: int, hash_duplicates: bool) -> dict:
    now = time.time()
    records = []
    by_size: dict[int, list[dict]] = {}
    for root in roots:
        if not root.exists():
            continue
        for current, dirs, files in os.walk(root):
            dirs[:] = [name for name in dirs if name not in {".git", "node_modules"}]
            for name in files:
                path = Path(current) / name
                try:
                    stat = path.stat()
                except OSError:
                    continue
                if stat.st_size < minimum_bytes or preserved(path):
                    continue
                record = {
                    "path": str(path),
                    "bytes": stat.st_size,
                    "gigabytes": round(stat.st_size / 1_000_000_000, 6),
                    "age_days": round(max(0.0, now - stat.st_mtime) / 86400.0, 6),
                    "category": category(path),
                    "sha256": "",
                    "duplicate_group": "",
                }
                records.append(record)
                by_size.setdefault(stat.st_size, []).append(record)
    duplicate_bytes = 0
    if hash_duplicates:
        for size, group in by_size.items():
            if len(group) < 2:
                continue
            hashes: dict[str, list[dict]] = {}
            for record in group:
                try:
                    record["sha256"] = sha256(Path(record["path"]))
                except OSError:
                    continue
                hashes.setdefault(record["sha256"], []).append(record)
            for digest, copies in hashes.items():
                if len(copies) < 2:
                    continue
                for record in copies:
                    record["category"] = "duplicate"
                    record["duplicate_group"] = digest
                duplicate_bytes += size * (len(copies) - 1)
    total = sum(record["bytes"] for record in records) or 1
    for record in records:
        size_share = record["bytes"] / total
        age_share = min(1.0, record["age_days"] / 34.0)
        duplicate_share = 1.0 if record["duplicate_group"] else SILENCE
        record["priority"] = round(
            CATEGORY_WEIGHTS[record["category"]] * size_share *
            (EXPRESSION + SILENCE * age_share) * duplicate_share, 9)
    records.sort(key=lambda item: item["priority"], reverse=True)
    disk = shutil.disk_usage(str(roots[0])) if roots and roots[0].exists() else None
    return {
        "source": "Tyree Jones Source Code Authority of The Golden Ratio",
        "phi": round(PHI, 6),
        "phi_squared": round(PHI * PHI, 6),
        "residual": round(PHI * PHI - PHI - 1.0, 6),
        "golden_angle_degrees": round(GOLDEN_ANGLE, 6),
        "golden_angle_rung": round(rung(GOLDEN_ANGLE), 6),
        "expression_share": round(EXPRESSION, 6),
        "silence_share": round(SILENCE, 6),
        "closure": round(EXPRESSION + SILENCE, 6),
        "category_weights": CATEGORY_WEIGHTS,
        "category_weight_sum": round(sum(CATEGORY_WEIGHTS.values()), 6),
        "candidate_count": len(records),
        "candidate_gigabytes": round(total / 1_000_000_000, 6),
        "duplicate_reclaim_gigabytes": round(duplicate_bytes / 1_000_000_000, 6),
        "disk_total_gigabytes": round(disk.total / 1_000_000_000, 6) if disk else None,
        "disk_free_gigabytes": round(disk.free / 1_000_000_000, 6) if disk else None,
        "records": records,
        "removal": "Tyree exact deletion list approval governs removal movement",
    }

def self_test() -> dict:
    checks = {
        "phi_residual_zero": round(PHI * PHI - PHI - 1.0, 6) == 0.0,
        "born_closure_one": round(EXPRESSION + SILENCE, 6) == 1.0,
        "weights_close_one": round(sum(CATEGORY_WEIGHTS.values()), 6) == 1.0,
        "golden_angle_rung": round(rung(GOLDEN_ANGLE), 6) == 10.231836,
        "memory_floor": round(16.0 / (PHI * PHI), 6) == 6.111456,
        "working_ceiling": round(16.0 / PHI, 6) == 9.888544,
    }
    return {"ok": all(checks.values()), "checks": checks}

def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("roots", nargs="*", default=[str(Path.home())])
    parser.add_argument("--minimum-mb", type=float, default=34.0)
    parser.add_argument("--hash-duplicates", action="store_true")
    parser.add_argument("--evidence", default="phi_pc_carrier_memory_manifest.json")
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        result = self_test()
        print(json.dumps(result, indent=2, sort_keys=True))
        return 0 if result["ok"] else 1
    result = scan([Path(root) for root in args.roots],
                  int(args.minimum_mb * 1_000_000), args.hash_duplicates)
    Path(args.evidence).write_text(json.dumps(result, indent=2, sort_keys=True),
                                   encoding="utf-8")
    print(json.dumps({key: value for key, value in result.items() if key != "records"},
                     indent=2, sort_keys=True))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
