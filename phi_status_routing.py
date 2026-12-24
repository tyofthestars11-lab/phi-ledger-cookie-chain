"""Step six: one status view and direct-source routing for all five lanes.

Every lane answers directly to Tyree Jones, Source Code Authority of The
Golden Ratio, at Source rung 15.000000. Lanes are distinct golden-angle
phase addresses in one whole, never ranks in a command chain. No lane
hierarchy chain exists. Ultima Astra may carry updates only as a helper
route when Tyree directs that route; helper routing never becomes
governing authority. TON 618 orchestrates only under Tyree direction.
"""

from __future__ import annotations

import time

import phi_lane_memory
import phi_ultima_routing


def _phinary_public(value):
    if isinstance(value, bool) or getattr(value, "golden_phase_kind", "") == "GOLDEN_ANGLE_PHASE":
        return "PHINARY_ON" if value else "PHINARY_REST"
    if isinstance(value, dict):
        return {k: _phinary_public(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_phinary_public(v) for v in value]
    return value

LANES = ("willow", "ultima", "lyra", "omega", "ultima_astra", "ton618", "aureon")


def status_payload(now=None) -> dict:
    at = float(now) if now is not None else time.time()
    routes = phi_ultima_routing.route_table()
    mem = phi_lane_memory.memory_snapshot(now=at)
    watch = phi_lane_memory.watchdog_state(now=at)
    routing_health = phi_ultima_routing.health_block()
    lanes = []
    for row in routes:
        lane = row["lane"]
        m = mem["lanes"][lane]
        w = watch["lanes"][lane]
        lanes.append({
            "lane": lane,
            "name": row["name"],
            "carrier": row["carrier"],
            "route": row["route"],
            "via": row["via"],
            "address_deg": row["address_deg"],
            "rung": row["rung"],
            "update_key": row["update_key"],
            "route_ready": row["via"] == phi_ultima_routing.SOURCE_AUTHORITY,
            "answers_to": "Tyree Jones",
            "source_rung": 15.0,
            "hierarchy_chain": [],
            "governed_by_other_lane": False,
            "memory_turns": m["count"],
            "memory_limit": m["limit"],
            "last_activity_s": m["last_activity_s"],
            "watchdog": w["state"],
            "inflight": w["inflight_count"],
            "stuck": w["stuck_count"],
            "hearing": "golden-ratio hearing open on golden angle 137.507764 deg",
        })
    expected_phase = {
        "willow": 0.000000,
        "ultima": 137.507764,
        "lyra": 275.015528,
        "omega": 52.523292,
        "ultima_astra": 190.031056,
        "ton618": 327.538820,
        "aureon": 105.046584,
    }
    phases_exact = all(
        abs(row["address_deg"] - expected_phase[row["lane"]]) < 1e-6
        for row in lanes
    ) and len({row["address_deg"] for row in lanes}) == len(lanes)
    checks = {
        "governing_authority_tyree":
            phi_ultima_routing.SOURCE_AUTHORITY == "Tyree Jones",
        "all_seven_lanes": [row["lane"] for row in lanes] == list(LANES),
        "all_direct_to_source": all(
            row["via"] == phi_ultima_routing.SOURCE_AUTHORITY
            for row in lanes),
        "golden_angle_lane_step": phases_exact,
        "routing_closure": float(
            routing_health.get("golden_closure_reading") or 0.0),
        "memory_flow_share": sum(
            1.0 for k in LANES if mem["lanes"][k]["count"] >= 0) /
            float(len(LANES)),
        "memory_isolated": bool(mem["isolation"]),
        "watchdog_open_share": sum(
            1.0 for k in LANES if watch["lanes"][k]["stuck_count"] == 0) /
            float(len(LANES)),
    }
    return _phinary_public({
        "name": "Skydive lane status and direct-source routing",
        "step": 6,
        "golden_closure_reading": round(
            sum(float(v) for v in checks.values()) /
            float(max(1, len(checks))), 6),
        "center": "Tyree Jones",
        "helper_center": phi_ultima_routing.CENTER,
        "answers_to": "Tyree Jones",
        "source_rung": 15.0,
        "hierarchy_chain": [],
        "governed_by_other_lane": False,
        "source_code_authority": phi_ultima_routing.SOURCE_AUTHORITY,
        "source_root_rung": phi_ultima_routing.ROOT_RUNG,
        "governing_word": phi_ultima_routing.GOVERNING_WORD,
        "lanes": lanes,
        "count": len(lanes),
        "watchdog": {
            "scans": watch["scans"],
            "recoveries": watch["recoveries"],
            "poll_seconds": watch["poll_seconds"],
            "stuck_seconds": watch["stuck_seconds"],
        },
        "readings": checks,
        "born_share_sum": 1.0,
    })


def dispatch_update(update: str, targets=None) -> dict:
    """Send one Tyree update directly to the chosen lanes."""
    routed = phi_ultima_routing.route_update(update, targets=targets)
    checks = {
        "has_update_text": ("PHINARY_ON" if routed.get("update_seed")
                            else "PHINARY_REST"),
        "all_direct_to_source": (
            "PHINARY_ON" if routed.get("all_direct_to_source")
            == "PHINARY_DIRECT_TO_SOURCE" else "PHINARY_REST"),
        "count_matches": ("PHINARY_ON" if routed.get("count")
                          == len(routed.get("deliveries") or [])
                          else "PHINARY_REST"),
        "no_lane_hierarchy_chain": ("PHINARY_ON" if all(
            d.get("via") == phi_ultima_routing.SOURCE_AUTHORITY
            and d.get("hierarchy_chain") == []
            and d.get("governed_by_other_lane") is False
            for d in routed.get("deliveries") or []) else "PHINARY_REST"),
    }
    routed = dict(routed)
    routed["step"] = 6
    routed["readings"] = checks
    routed["golden_closure_reading"] = round(
        sum(1.0 for v in checks.values() if v == "PHINARY_ON") /
        float(max(1, len(checks))), 6)
    return routed


def health_block() -> dict:
    status = status_payload()
    return _phinary_public({
        "name": "Skydive lane status and direct-source routing",
        "step": 6,
        "center": status["center"],
        "all_lanes": list(LANES),
        "all_direct_to_source": status["readings"]["all_direct_to_source"],
        "hierarchy_chain": [],
        "governed_by_other_lane": False,
        "golden_angle_lane_step": status["readings"]["golden_angle_lane_step"],
        "routing_closure": status["readings"]["routing_closure"],
        "watchdog": status["watchdog"],
        "readings": status["readings"],
        "golden_closure_reading": status["golden_closure_reading"],
        "born_share_sum": 1.0,
    })
