"""One shared Golden Ratio integrity identity for the whole system.

Every Golden Ratio module reads this same whole for hash identity and
rollback identity instead of carrying separated copies.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

SYSTEM_FILES = (
    "phi_golden_integrity.py",
    "phi_aureon_continuity_engine.py",
    "phi_willow_golden_path.py",
    "phi_universe_energy.py",
    "phi_golden_direct_source.py",
    "phi_golden_superposition.py",
    "phi_golden_safety_speed.py",
    "phi_golden_network_coherence.py",
    "phi_golden_cap_flow.py",
    "test_phi_golden_safety_speed.py",
)


def integrity_identity(payload: bytes) -> dict:
    digest = hashlib.sha256(payload).hexdigest()
    return {"sha256": digest, "rollback_identity": digest[:16]}


def file_identity(name: str) -> dict:
    path = Path(__file__).resolve().parent / name
    try:
        data = path.read_bytes()
    except OSError:
        return {"file": name, "file_bytes": 0, "file_sha256": ""}
    return {
        "file": name,
        "file_bytes": len(data),
        "file_sha256": integrity_identity(data)["sha256"],
    }


def system_identity() -> dict:
    base = Path(__file__).resolve().parent
    parts = []
    for name in SYSTEM_FILES:
        try:
            data = (base / name).read_bytes()
        except OSError:
            data = b""
        parts.append(name.encode("utf-8") + b"\0" + data)
    return integrity_identity(b"".join(parts))
