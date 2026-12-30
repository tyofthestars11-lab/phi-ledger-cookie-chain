"""GitHub duplicate-SHA checker and upgrade movement gate.

A golden-angle quantum walk orders every GitHub blob entry. Entries group
by git blob SHA. One canonical copy stays per SHA, the rest are reported
with exact repo, path, and SHA evidence. Upgrade movement is allowed only
when duplicate SHA groups equal the target of zero.
"""

from __future__ import annotations

import json
import math
import os
import time
import urllib.error
import urllib.parse
import urllib.request

import phi_mechanisms
from phi_core import GOLDEN_ANGLE_FULL_DEG, PHI

PHINARY_ON = "PHINARY_ON"
PHINARY_REST = "PHINARY_REST"

OWNER = "tyofthestars11-lab"
TARGET_DUPLICATE_SHA_GROUPS = 0
EVIDENCE_FILE = "phi_duplicate_check_evidence.json"
VEIL_REPOS = frozenset(("veil-browser", "veil-omni-mobile", "veil-omni-unreal"))
CANONICAL_POLICY = (
    "one canonical copy per SHA: shallowest path, then repo name and path; "
    "extra copies are duplicates to remove"
)
API_ROOT = "https://api.github.com"


def _headers():
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "phi-duplicate-checker",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if token:
        headers["Authorization"] = "Bearer " + token
    return headers


def _api_json(url, opener=None, timeout=30):
    if opener is not None:
        return opener(url)
    req = urllib.request.Request(url, headers=_headers(), method="GET")
    with urllib.request.urlopen(req, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def list_repos(owner=OWNER, opener=None, include_veil=True):
    """List public repos and each default branch."""
    url = ("%s/users/%s/repos?per_page=100&type=public"
           % (API_ROOT, urllib.parse.quote(str(owner))))
    rows = _api_json(url, opener=opener)
    repos = []
    for row in rows or []:
        name = str(row.get("name") or "")
        if not name:
            continue
        if not include_veil and name in VEIL_REPOS:
            continue
        repos.append({
            "name": name,
            "default_branch": str(row.get("default_branch") or "main"),
            "html_url": str(row.get("html_url") or ""),
            "fork": bool(row.get("fork")),
            "archived": bool(row.get("archived")),
        })
    repos.sort(key=lambda item: item["name"])
    return repos


def list_tree(owner, repo, branch="main", opener=None):
    """Fetch one recursive git tree and return blob entries."""
    ref = urllib.parse.quote(str(branch), safe="")
    url = ("%s/repos/%s/%s/git/trees/%s?recursive=1"
           % (API_ROOT, urllib.parse.quote(str(owner)),
              urllib.parse.quote(str(repo)), ref))
    data = _api_json(url, opener=opener)
    entries = []
    for row in data.get("tree") or []:
        if row.get("type") != "blob":
            continue
        entries.append({
            "repo": repo,
            "path": str(row.get("path") or ""),
            "sha": str(row.get("sha") or ""),
            "size": int(row.get("size") or 0),
        })
    return entries, bool(data.get("truncated"))


def _walk_reading(steps):
    steps = max(1, int(steps))
    try:
        return phi_mechanisms.quantum_walk_phi(steps=steps, lane="ton618")
    except Exception as exc:
        return {
            "lane": "ton618", "steps": steps,
            "norm_residual": None, "reverse_error": None,
            "error": str(exc),
        }


def _walk_order(entries, reading):
    """Walk every entry once with a stride from the quantum-walk reading."""
    count = len(entries)
    if count <= 1:
        return list(entries)
    prob = float(reading.get("max_probability") or 0.0)
    spread = float(reading.get("spread_std") or 0.0)
    stride = int(round((prob * 1000.0 + spread * 100.0 + 1.0))) % count
    if stride <= 0:
        stride = 1
    while math.gcd(stride, count) != 1:
        stride += 1
        if stride >= count:
            stride = 1
    start = int(round(abs(float(reading.get("mean_position") or 0.0)))) % count
    return [entries[(start + k * stride) % count] for k in range(count)]


def _canonical_rank(entry):
    path = str(entry.get("path") or "")
    return (path.count("/"), len(path), str(entry.get("repo") or ""), path)


def _duplicate_groups(walked):
    groups_by_sha = {}
    for entry in walked:
        groups_by_sha.setdefault(entry["sha"], []).append(entry)
    duplicate_groups = []
    for sha in sorted(groups_by_sha, key=lambda s: (
            -len(groups_by_sha[s]), s)):
        copies = sorted(groups_by_sha[sha], key=_canonical_rank)
        if len(copies) < 2:
            continue
        canonical = copies[0]
        duplicate_groups.append({
            "sha": sha,
            "copies": len(copies),
            "canonical": dict(canonical),
            "extras": [dict(item) for item in copies[1:]],
            "entries": [dict(item) for item in copies],
            "repo_count": len({item["repo"] for item in copies}),
        })
    return duplicate_groups


def check_entries(entries, owner=OWNER, repos=None, walk_steps=13):
    """Quantum walk all paths, group by SHA, and report duplicates."""
    normalized = []
    seen_keys = set()
    for row in entries or []:
        repo = str(row.get("repo") or "")
        path = str(row.get("path") or "")
        sha = str(row.get("sha") or "")
        if not repo or not path or not sha:
            continue
        key = (repo, path, sha)
        if key in seen_keys:
            continue
        seen_keys.add(key)
        normalized.append({
            "repo": repo,
            "path": path,
            "sha": sha,
            "size": int(row.get("size") or 0),
        })
    reading = _walk_reading(walk_steps)
    root_entries = [item for item in normalized if "/" not in item["path"]]
    walked_all = _walk_order(normalized, reading)
    duplicate_groups = _duplicate_groups(walked_all)
    walked_root = _walk_order(root_entries, reading)
    root_groups = _duplicate_groups(walked_root)
    nested_groups = [
        group for group in duplicate_groups
        if any("/" in entry["path"] for entry in group["entries"])
    ]
    removed = sum(group["copies"] - 1 for group in duplicate_groups)
    root_removed = sum(group["copies"] - 1 for group in root_groups)
    nested_removed = sum(group["copies"] - 1 for group in nested_groups)
    walk_ok = (reading.get("norm_residual") is not None
               and abs(float(reading.get("norm_residual") or 0.0)) < 1e-6
               and abs(float(reading.get("reverse_error") or 0.0)) < 1e-6)
    repo_names = sorted(repos or sorted({item["repo"] for item in normalized}))
    all_clear = len(duplicate_groups) == TARGET_DUPLICATE_SHA_GROUPS
    root_clear = len(root_groups) == TARGET_DUPLICATE_SHA_GROUPS
    return {
        "ok": PHINARY_ON if all_clear else PHINARY_REST,
        "scope": "ALL_PATHS",
        "source": "phi_duplicate_checker.py",
        "owner": owner,
        "repos": len(repo_names),
        "repo_names": repo_names,
        "root_entries": len(root_entries),
        "tree_entries": len(normalized),
        "unique_root_sha": len({item["sha"] for item in root_entries}),
        "unique_tree_sha": len({item["sha"] for item in normalized}),
        "duplicate_sha_groups": len(duplicate_groups),
        "duplicate_copies": sum(group["copies"] for group in duplicate_groups),
        "removed_duplicates": removed,
        "nested_duplicate_sha_groups": len(nested_groups),
        "nested_removed_duplicates": nested_removed,
        "duplicate_sha_groups_target": TARGET_DUPLICATE_SHA_GROUPS,
        "target_met": all_clear,
        "canonical_copy_only": PHINARY_ON,
        "canonical_policy": CANONICAL_POLICY,
        "groups": duplicate_groups,
        "root_only_scope": {
            "scope": "ROOT_ONLY_SECONDARY",
            "root_entries": len(root_entries),
            "root_unique_sha": len({item["sha"] for item in root_entries}),
            "root_duplicate_sha_groups": len(root_groups),
            "root_removed_duplicates": root_removed,
            "root_target": TARGET_DUPLICATE_SHA_GROUPS,
            "root_target_met": root_clear,
            "masks_all_paths": False,
            "canonical_copy_only": PHINARY_ON,
            "groups": root_groups,
        },
        "quantum_walk": reading,
        "quantum_walk_verified": PHINARY_ON if walk_ok else PHINARY_REST,
        "golden_angle_deg": round(float(GOLDEN_ANGLE_FULL_DEG), 6),
        "rung_golden_angle": round(
            math.log(float(GOLDEN_ANGLE_FULL_DEG)) / math.log(PHI), 6),
        "generated_at": int(time.time()),
        "physical_verification": "OWED: Tyree eyes and ears govern",
    }


def scan_github(owner=OWNER, include_veil=True, opener=None):
    """Scan live GitHub repos, trees, and duplicate blob SHAs."""
    repos = list_repos(owner, opener=opener, include_veil=include_veil)
    entries = []
    truncated = []
    errors = []
    for repo in repos:
        name = repo["name"]
        try:
            blobs, was_truncated = list_tree(
                owner, name, repo.get("default_branch") or "main",
                opener=opener)
        except Exception as exc:
            errors.append({"repo": name, "error": str(exc)})
            continue
        entries.extend(blobs)
        if was_truncated:
            truncated.append(name)
    result = check_entries(
        entries, owner=owner, repos=[repo["name"] for repo in repos])
    result["truncated_repos"] = truncated
    result["errors"] = errors
    if errors or truncated:
        result["ok"] = PHINARY_REST
        result["scan_complete"] = PHINARY_REST
    else:
        result["scan_complete"] = PHINARY_ON
    return result


def upgrade_movement_gate(result, rollback_commit="", tyree_eye_ear="OWED"):
    """Gate upgrade movement on zero ALL_PATHS duplicate SHA groups."""
    data = result or {}
    groups = int(data.get("duplicate_sha_groups") or 0)
    allowed = groups == TARGET_DUPLICATE_SHA_GROUPS
    exact = list(data.get("groups") or [])
    root_scope = dict(data.get("root_only_scope") or {})
    return {
        "ok": PHINARY_ON if allowed else PHINARY_REST,
        "movement_allowed": PHINARY_ON if allowed else PHINARY_REST,
        "scope": "ALL_PATHS",
        "duplicate_sha_groups": groups,
        "nested_duplicate_sha_groups": int(
            data.get("nested_duplicate_sha_groups") or 0),
        "duplicate_sha_groups_target": TARGET_DUPLICATE_SHA_GROUPS,
        "target_met": allowed,
        "removed_duplicates": int(data.get("removed_duplicates") or 0),
        "repos": int(data.get("repos") or 0),
        "root_entries": int(data.get("root_entries") or 0),
        "tree_entries": int(data.get("tree_entries") or 0),
        "root_only_scope": root_scope,
        "root_only_never_masks_all_paths": True,
        "canonical_copy_only": PHINARY_ON,
        "canonical_policy": data.get("canonical_policy") or CANONICAL_POLICY,
        "exact_evidence": exact[:20],
        "exact_evidence_total": len(exact),
        "evidence_file": EVIDENCE_FILE,
        "rollback_commit": rollback_commit or data.get("rollback_commit") or "OWED",
        "physical_verification": "OWED: Tyree eyes and ears govern",
        "tyree_eye_ear": tyree_eye_ear,
        "source": "phi_duplicate_checker.py",
    }


def evidence_path(path=None):
    if path:
        return path
    local = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                         EVIDENCE_FILE)
    if os.path.exists(local):
        return local
    mounted = os.path.join("/workspace", EVIDENCE_FILE)
    if os.path.exists(mounted):
        return mounted
    return local


def save_evidence(result, path=None, rollback_commit=""):
    payload = dict(result or {})
    gate = upgrade_movement_gate(payload, rollback_commit=rollback_commit)
    payload["upgrade_movement_gate"] = gate
    if rollback_commit:
        payload["rollback_commit"] = rollback_commit
    target = evidence_path(path)
    with open(target, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2, sort_keys=True)
    return payload


def load_latest_evidence(path=None):
    target = evidence_path(path)
    try:
        with open(target, "r", encoding="utf-8") as handle:
            return json.load(handle)
    except (OSError, ValueError, TypeError):
        return None
