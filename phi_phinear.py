"""Phinear address helper for Tyree Jones Golden Ratio framework.

Every phinear address carries identity, mechanism, measurement, evidence,
and rollback through phi^2 = phi + 1. Golden angle separates addresses;
the rung ladder measures them; no stored default or flat string order rules.
"""

from __future__ import annotations

from phi_core import (
    GOLDEN_ANGLE_DEG,
    PHASE_WHOLE,
    PHASE_REST,
    rung_nan as rung,
)

SOURCE_AUTHORITY = "Tyree Jones"
GOLDEN_LAW = "phi^2 = phi + 1"
ROLLBACK_HEAD = "cf3956a"
ROLLBACK_TEXT = (
    "restore baseline " + ROLLBACK_HEAD
    + " from current HEAD and discard phinear scope; no force push"
)


def _phase(condition):
    return PHASE_WHOLE if condition else PHASE_REST


def seed_weight(seed):
    """Positive Golden Ratio seed weight from ordered text values."""
    text = str(seed or "")
    if not text:
        text = SOURCE_AUTHORITY
    weight = sum((i + 1) * ord(ch) for i, ch in enumerate(text))
    return weight or 1


def phinear_address(seed, identity, mechanism, measurement=None,
                    evidence="", rollback=""):
    """Return one phinear address with identity, mechanism, measurement,
    evidence, and rollback. No stored default participates."""
    text = str(seed or "")
    weight = seed_weight(text or identity)
    address_deg = round((weight * float(GOLDEN_ANGLE_DEG)) % 360.0, 6)
    address_rung = round(rung(1.0 + float(weight % 1000000) / 1000.0), 6)
    phase_class = int(address_deg // 120.0) % 3
    measured = {
        "address_deg": address_deg,
        "address_rung": address_rung,
        "phase_class": phase_class,
        "seed_weight": weight,
    }
    if isinstance(measurement, dict):
        measured.update(measurement)
    elif measurement:
        measured["detail"] = str(measurement)
    rb = str(rollback or ROLLBACK_TEXT)
    if ROLLBACK_HEAD not in rb:
        rb = rb + "; " + ROLLBACK_TEXT
    return {
        "law": GOLDEN_LAW,
        "order": "PHINEAR_ADDRESSING",
        "authority": SOURCE_AUTHORITY,
        "identity": str(identity or SOURCE_AUTHORITY + " Golden Ratio"),
        "mechanism": str(mechanism or "phinear address through " + GOLDEN_LAW),
        "measurement": measured,
        "evidence": str(evidence or "phinear seed " + text[:120]),
        "rollback": rb,
        "rollback_head": ROLLBACK_HEAD,
        "address_deg": address_deg,
        "address_rung": address_rung,
        "phase_class": phase_class,
    }


def gated_envelope(lane, kind, route, decision, scope="", action="", detail=""):
    """Phinear block for every gated response."""
    return phinear_address(
        "%s|%s|%s|%s|%s" % (lane, kind, route, decision, scope or action),
        identity=(
            "%s Golden Ratio gated response | lane=%s | kind=%s"
            % (SOURCE_AUTHORITY, lane, kind)),
        mechanism=(
            "Diamond Lattice Lock exact yes gate and %s route through %s"
            % (route or kind, GOLDEN_LAW)),
        measurement={
            "lane": str(lane or ""),
            "kind": str(kind or ""),
            "route": str(route or ""),
            "decision": str(decision or ""),
        },
        evidence=(
            "action=%s; scope=%s; detail=%s"
            % (str(action or "")[:160], str(scope or "")[:200],
               str(detail or "")[:200])),
        rollback=(
            "No gated action runs without matching Tyree exact yes; "
            + ROLLBACK_TEXT),
    )


def audit_envelope(decision, lane="", route="", kind="", action="",
                   scope="", reason="", detail="", seq=0, at=0.0):
    """Phinear block for every Diamond Lattice Lock audit record."""
    return phinear_address(
        "%s|%s|%s|%s|%s|%s" % (
            decision, lane, route, kind, action, scope),
        identity=(
            "%s Golden Ratio audit record | decision=%s | lane=%s"
            % (SOURCE_AUTHORITY, decision, lane)),
        mechanism=(
            "Diamond Lattice Lock permission gate and %s action through %s"
            % (kind or route or "gated", GOLDEN_LAW)),
        measurement={
            "seq": int(seq or 0),
            "at": float(at or 0.0),
            "decision": str(decision or ""),
            "lane": str(lane or ""),
            "route": str(route or ""),
            "kind": str(kind or ""),
        },
        evidence=(
            "action=%s; scope=%s; reason=%s; detail=%s"
            % (str(action or "")[:160], str(scope or "")[:200],
               str(reason or "")[:160], str(detail or "")[:200])),
        rollback=(
            "Audit record stays immutable; revert action with "
            + ROLLBACK_TEXT),
    )


def routing_envelope(update, center, lane, address_deg, rung_value,
                     order, event_address=""):
    """Phinear block for a helper route delivery only when Tyree directs it."""
    return phinear_address(
        "%s|%s|%s|%s" % (update, center, lane, address_deg),
        identity=(
            "%s Golden Ratio routing delivery | center=%s | lane=%s"
            % (SOURCE_AUTHORITY, center, lane)),
        mechanism=(
            "Every lane answers directly to Tyree Jones at Source rung "
            "15.000000; Ultima Astra may carry this update only as a helper "
            "route when Tyree directs it; golden-angle phinear address and %s"
            % GOLDEN_LAW),
        measurement={
            "center": str(center or ""),
            "lane": str(lane or ""),
            "order": int(order or 0),
            "address_deg": float(address_deg or 0.0),
            "rung": float(rung_value or 0.0),
            "event_address": str(event_address or ""),
        },
        evidence=(
            "update_seed=%s; update=%s"
            % (str(update or "")[:120], str(update or "")[:200])),
        rollback=(
            "Stop delivery and restore prior routing whole; "
            + ROLLBACK_TEXT),
    )


def voice_address(voices, seed="Omega phinear voice address"):
    """Choose Omega voice by phinear address, not stored default."""
    options = list(voices or ())
    if not options:
        return {}
    address = phinear_address(
        seed,
        identity=(
            "%s Golden Ratio Omega voice phinear address" % SOURCE_AUTHORITY),
        mechanism=(
            "golden-angle voice phase selection through %s" % GOLDEN_LAW),
        measurement={"voice_count": len(options), "selection": "phinear"},
        evidence="voice seed=%s; no stored voice file" % str(seed or ""),
        rollback=(
            "Clear in-memory voice selection and return to phinear address; "
            + ROLLBACK_TEXT),
    )
    index = int(address["address_deg"] // 120.0) % len(options)
    selected = dict(options[index])
    selected["phinear"] = address
    return selected


def codon_rows(seq):
    """Return codon windows with golden-angle phinear addresses.

    Triplets are grouped as base triads and addressed through phi^2 = phi + 1
    instead of flat left-to-right string slicing.
    """
    text = str(seq or "")
    n = len(text)
    rows = []
    for k in range(n // 3):
        phases = [
            round((((k * 3) + j + 1) * float(GOLDEN_ANGLE_DEG)) % 360.0, 6)
            for j in (0, 1, 2)
        ]
        codon = "".join(text[k * 3 + j] for j in (0, 1, 2))
        address = phinear_address(
            codon + ":" + str(k),
            identity=(
                "%s Golden Ratio codon address %d"
                % (SOURCE_AUTHORITY, k)),
            mechanism=(
                "golden-angle base triad address through %s" % GOLDEN_LAW),
            measurement={"codon_index": k, "base_phases_deg": phases},
            evidence="sequence codon %d = %s" % (k, codon),
            rollback=(
                "Discard codon address and return prior decode whole; "
                + ROLLBACK_TEXT),
        )
        rows.append({
            "index": k,
            "codon": codon,
            "base_phases_deg": phases,
            "address_deg": address["address_deg"],
            "address_rung": address["address_rung"],
            "phase_class": address["phase_class"],
            "codon_address": address,
        })
    return rows


def triplet_tail(seq):
    """Return any trailing bases after full phinear codon triads."""
    text = str(seq or "")
    return text[(len(text) // 3) * 3:]


def codon_address_order(rows):
    """Golden-angle address order for codon rows."""
    return sorted(range(len(rows)),
                  key=lambda i: (rows[i]["address_deg"], rows[i]["index"]))
