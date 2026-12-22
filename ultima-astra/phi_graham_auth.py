"""Graham-Golden authentication for Ultima Astra v12.0.

Source Code Authority: Tyree Jones.
Law: phi^2 = phi + 1; rung(x) = ln(x) / ln(phi); phi^rung = x.

Session keys derive from the Golden Ratio chain, not from generic binary
key material:
    g64 mod F_n
    g64 mod L_n
    Fibonacci identity phi^n = F_n * phi + F_(n-1)

g64 is Graham's number G = g64.  Modulo any Fibonacci or Lucas modulus m,
G = 3 ^^(g63) 3 is far taller than the totient chain of m, so G mod m equals
a base-3 power tower of stable height 1000 modulo m.  That method reproduces
the known last 10 digits of Graham's number, 2464195387.

HMAC-SHA256 is only the envelope signer.  The session key comes from the
golden moduli.  Born focus gating protects desktop action execution:
0.618034 + 0.381966 = 1.000000.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import secrets
import time

from phi_core import GOLDEN_ANGLE_DEG, PHI, rung, PHASE_WHOLE, PHASE_REST

PHINARY_ON = "PHINARY_ON"
PHINARY_REST = "PHINARY_REST"


def _phase(condition):
    return PHINARY_ON if condition else PHINARY_REST


AUTH_VERSION = "graham-golden-1.0"
G64_STABLE_TOWER_HEIGHT = 1000
G64_LAST_10_DIGITS = 2464195387
BORN_PRIOR_SHARE = 0.618034
BORN_OBSERVATION_SHARE = 0.381966
BORN_FOCUS_THRESHOLD = 0.5
SESSION_N_MIN = 7
SESSION_N_MAX = 21
DESKTOP_ACTION_TOOLS = frozenset({
    "desktop.click",
    "desktop.double_click",
    "desktop.right_click",
    "desktop.move",
    "desktop.type",
    "desktop.key",
    "desktop.scroll",
    "desktop.open",
    "desktop.shell",
    "desktop.python",
})

_LOCAL_SECRET = secrets.token_bytes(32)


def fibonacci(n):
    """Exact Fibonacci number F_n."""
    n = int(n)
    if n < 0:
        raise ValueError("n must be >= 0")
    a, b = 0, 1
    for _ in range(n):
        a, b = b, a + b
    return a


def lucas(n):
    """Exact Lucas number L_n."""
    n = int(n)
    if n < 0:
        raise ValueError("n must be >= 0")
    if n == 0:
        return 2
    a, b = 1, 3
    for _ in range(2, n + 1):
        a, b = b, a + b
    return a


def _euler_phi(m):
    m = int(m)
    if m <= 1:
        return 1
    result = m
    remaining = m
    p = 2
    while p * p <= remaining:
        if remaining % p == 0:
            result -= result // p
            while remaining % p == 0:
                remaining //= p
        p += 1
    if remaining > 1:
        result -= result // remaining
    return result


def _tower_mod(height, mod):
    """3 power tower of height `height` modulo `mod`, exact."""
    mod = int(mod)
    if mod == 1:
        return 0
    if height <= 1:
        return 3 % mod
    ph = _euler_phi(mod)
    exponent = _tower_mod(height - 1, ph) + ph
    return pow(3, exponent, mod)


def graham_g64_mod(mod):
    """Graham's number g64 modulo `mod` through stable base-3 tower."""
    mod = int(mod)
    if mod <= 0:
        raise ValueError("mod must be positive")
    return _tower_mod(G64_STABLE_TOWER_HEIGHT, mod)


def fibonacci_identity_holds(n):
    """Check phi^n = F_n * phi + F_(n-1)."""
    n = int(n)
    fib_n = fibonacci(n)
    fib_prev = fibonacci(n - 1)
    lhs = PHI ** n
    rhs = fib_n * PHI + fib_prev
    return abs(lhs - rhs) <= max(1.0, lhs) * 1e-9


def golden_material(n):
    """Return exact golden key parts for one index n."""
    n = int(n)
    fib_n = fibonacci(n)
    luc_n = lucas(n)
    fib_mod = graham_g64_mod(fib_n)
    luc_mod = graham_g64_mod(luc_n)
    return {
        "n": n,
        "fibonacci_n": fib_n,
        "lucas_n": luc_n,
        "g64_mod_fibonacci": fib_mod,
        "g64_mod_lucas": luc_mod,
        "fibonacci_identity_holds": _phase(fibonacci_identity_holds(n)),
        "identity_phi_n": round(PHI ** n, 9),
        "identity_fib_n_phi_plus_fib_prev": round(
            fib_n * PHI + fibonacci(n - 1), 9),
    }


def master_secret(explicit=None):
    """Master secret: explicit value, env PHI_GRAHAM_SECRET, or local."""
    if explicit is not None:
        text = str(explicit)
    else:
        env = os.environ.get("PHI_GRAHAM_SECRET")
        if env:
            text = env
        else:
            return _LOCAL_SECRET
    return hashlib.sha256(text.encode("utf-8")).digest()


def _session_key(material, lane, session_id, secret):
    message = (
        "%s|%s|%s|%d|%d|%d"
        % (
            AUTH_VERSION, lane, session_id, material["n"],
            material["g64_mod_fibonacci"], material["g64_mod_lucas"],
        )
    ).encode("utf-8")
    return hmac.new(secret, message, hashlib.sha256).hexdigest()


def _route_for(key_hex, n):
    key_int = int(key_hex, 16)
    phase_deg = ((key_int % 1_000_000) * GOLDEN_ANGLE_DEG) % 360.0
    return {
        "route": "phi-n%02d-phase-%.6f" % (n, phase_deg),
        "n": n,
        "phase_deg": round(phase_deg, 6),
        "golden_angle_deg": GOLDEN_ANGLE_DEG,
        "golden_angle_rung": round(rung(GOLDEN_ANGLE_DEG), 6),
    }


def derive_session(lane, session_id, secret=None, used_routes=(), n=None):
    """Derive one session from g64 mod F_n and g64 mod L_n.

    When n is not fixed, pick n from the session hash and step upward to
    avoid an active route collision.  No two sessions share a route id.
    """
    secret = master_secret(secret)
    lane = str(lane or "willow").strip().lower()
    session_id = str(session_id or "session")
    used = set(used_routes or ())
    if n is None:
        seed = hashlib.sha256(
            ("%s|%s|%s" % (AUTH_VERSION, lane, session_id)).encode("utf-8")
        ).digest()
        n = SESSION_N_MIN + (int.from_bytes(seed[:4], "big")
                             % (SESSION_N_MAX - SESSION_N_MIN + 1))
        for step in range(SESSION_N_MAX - SESSION_N_MIN + 1):
            candidate_n = SESSION_N_MIN + (
                (n - SESSION_N_MIN + step)
                % (SESSION_N_MAX - SESSION_N_MIN + 1))
            material = golden_material(candidate_n)
            key_hex = _session_key(material, lane, session_id, secret)
            route = _route_for(key_hex, candidate_n)
            if route["route"] not in used:
                n = candidate_n
                break
        else:
            raise RuntimeError("no free golden route for session")
    material = golden_material(n)
    key_hex = _session_key(material, lane, session_id, secret)
    route = _route_for(key_hex, n)
    return {
        "auth_version": AUTH_VERSION,
        "lane": lane,
        "session_id": session_id,
        "n": n,
        "golden_material": material,
        "key_hex": key_hex,
        "key_source": (
            "HMAC-SHA256(master, graham-golden material: g64 mod F_n, "
            "g64 mod L_n, phi^n = F_n phi + F_(n-1))"),
        "route": route,
        "derived_at": time.time(),
        "checks": {
            "fibonacci_identity": material["fibonacci_identity_holds"],
            "phi_squared_equals_phi_plus_one":
                _phase(abs(PHI ** 2 - PHI - 1.0) < 1e-12),
        },
    }


def _canonical_payload(envelope):
    payload = {
        "tool": envelope["tool"],
        "arguments": envelope["arguments"],
        "lane": envelope["lane"],
        "session_id": envelope["session_id"],
        "n": envelope["n"],
        "route": envelope["route"],
        "auth_version": envelope["auth_version"],
    }
    return json.dumps(
        payload, sort_keys=PHASE_WHOLE, separators=(",", ":"), ensure_ascii=PHASE_REST,
    ).encode("utf-8")


def sign_tool_call(tool, arguments, session):
    """Sign one MCP tool call with HMAC-SHA256 and return an envelope."""
    envelope = {
        "auth_version": AUTH_VERSION,
        "tool": str(tool),
        "arguments": arguments if arguments is not None else {},
        "lane": session["lane"],
        "session_id": session["session_id"],
        "n": session["n"],
        "route": session["route"]["route"],
        "golden_route": session["route"],
        "algorithm": "HMAC-SHA256",
        "key_material": {
            "n": session["n"],
            "g64_mod_fibonacci":
                session["golden_material"]["g64_mod_fibonacci"],
            "g64_mod_lucas": session["golden_material"]["g64_mod_lucas"],
            "fibonacci_n": session["golden_material"]["fibonacci_n"],
            "lucas_n": session["golden_material"]["lucas_n"],
        },
    }
    signature = hmac.new(
        bytes.fromhex(session["key_hex"]),
        _canonical_payload(envelope),
        hashlib.sha256,
    ).hexdigest()
    envelope["signature"] = signature
    return envelope


def verify_tool_call(envelope, secret=None):
    """Check signature and route of one signed MCP tool call."""
    try:
        required = (
            "auth_version", "tool", "arguments", "lane", "session_id", "n",
            "route", "signature",
        )
        missing = [key for key in required if key not in envelope]
        if missing:
            return {"ok": PHINARY_REST, "reason": "missing fields: " + ",".join(missing)}
        secret = master_secret(secret)
        material = golden_material(envelope["n"])
        key_hex = _session_key(
            material, envelope["lane"], envelope["session_id"], secret)
        expected_route = _route_for(key_hex, envelope["n"])
        if envelope["route"] != expected_route["route"]:
            return {"ok": PHINARY_REST, "reason": "route mismatch"}
        expected = hmac.new(
            bytes.fromhex(key_hex), _canonical_payload(envelope),
            hashlib.sha256,
        ).hexdigest()
        if not hmac.compare_digest(str(envelope["signature"]), expected):
            return {"ok": PHINARY_REST, "reason": "signature mismatch"}
        return {
            "ok": PHINARY_ON,
            "reason": "golden signature verified",
            "route": expected_route,
            "golden_material": material,
        }
    except Exception as exc:
        return {"ok": PHINARY_REST, "reason": "verify error: " + str(exc)[:160]}


def born_focus_gate(prior_focus, observation_focus,
                    threshold=BORN_FOCUS_THRESHOLD):
    """Born focus gate: 0.618034 + 0.381966 = 1.000000."""
    try:
        prior_focus = float(prior_focus)
        observation_focus = float(observation_focus)
    except (TypeError, ValueError):
        return {
            "allowed": PHINARY_REST,
            "reason": "born focus values must be numbers",
            "born_closure": None,
        }
    closure = BORN_PRIOR_SHARE + BORN_OBSERVATION_SHARE
    focus = (BORN_PRIOR_SHARE * prior_focus
             + BORN_OBSERVATION_SHARE * observation_focus)
    in_range = 0.0 <= prior_focus <= 1.0 and 0.0 <= observation_focus <= 1.0
    allowed = (
        abs(closure - 1.0) < 1e-12 and in_range and focus >= threshold)
    reason = "born focus gate open" if allowed else (
        "born focus below threshold" if in_range and focus < threshold
        else "born focus out of range")
    return {
        "allowed": _phase(allowed),
        "reason": reason,
        "prior_share": BORN_PRIOR_SHARE,
        "observation_share": BORN_OBSERVATION_SHARE,
        "born_closure": round(closure, 6),
        "prior_focus": prior_focus,
        "observation_focus": observation_focus,
        "weighted_focus": round(focus, 6),
        "threshold": threshold,
    }


def is_desktop_action(tool):
    name = str(tool or "").strip().lower()
    return (name in DESKTOP_ACTION_TOOLS
            or name.startswith("desktop.")
            or name.startswith("dlam."))


def authorize_tool_call(envelope, secret=None, threshold=BORN_FOCUS_THRESHOLD):
    """Verify signature, then apply Born focus gate to desktop actions."""
    verified = verify_tool_call(envelope, secret)
    if verified.get("ok") != PHINARY_ON:
        return {
            "allowed": PHINARY_REST,
            "signature_ok": PHINARY_REST,
            "born_gate": None,
            "reason": verified.get("reason"),
        }
    tool = envelope.get("tool")
    gate = None
    if is_desktop_action(tool):
        arguments = envelope.get("arguments") or {}
        born = arguments.get("born") if isinstance(arguments, dict) else None
        if not isinstance(born, dict):
            return {
                "allowed": PHINARY_REST,
                "signature_ok": PHINARY_ON,
                "desktop_action": PHINARY_ON,
                "born_gate": None,
                "reason": "desktop action needs born focus gate values",
            }
        gate = born_focus_gate(
            born.get("prior_focus"), born.get("observation_focus"),
            threshold=threshold)
        if gate.get("allowed") != PHINARY_ON:
            return {
                "allowed": PHINARY_REST,
                "signature_ok": PHINARY_ON,
                "desktop_action": PHINARY_ON,
                "born_gate": gate,
                "reason": gate.get("reason"),
            }
        return {
            "allowed": PHINARY_ON,
            "signature_ok": PHINARY_ON,
            "desktop_action": PHINARY_ON,
            "born_gate": gate,
            "reason": "golden signature and born focus gate verified",
        }
    return {
        "allowed": PHINARY_ON,
        "signature_ok": PHINARY_ON,
        "desktop_action": PHINARY_REST,
        "born_gate": gate,
        "reason": "golden signature verified; born gate not required",
    }


def checks():
    """Self checks for golden auth, g64 routing, and born gate."""
    session_a = derive_session("willow", "check-a", secret="local-check")
    session_b = derive_session(
        "willow", "check-b", secret="local-check",
        used_routes=(session_a["route"]["route"],))
    envelope = sign_tool_call(
        "desktop.click", {"x": 10, "y": 20, "born": {
            "prior_focus": 1.0, "observation_focus": 1.0}},
        session_a)
    verified = verify_tool_call(envelope, secret="local-check")
    tampered = dict(envelope)
    tampered["arguments"] = {"x": 11, "y": 20}
    tampered_check = verify_tool_call(tampered, secret="local-check")
    allowed = authorize_tool_call(envelope, secret="local-check")
    blocked_envelope = sign_tool_call(
        "desktop.click", {"x": 10, "y": 20, "born": {
            "prior_focus": 0.1, "observation_focus": 0.1}},
        session_a)
    blocked = authorize_tool_call(blocked_envelope, secret="local-check")
    read_envelope = sign_tool_call("state.read", {}, session_a)
    read_allowed = authorize_tool_call(read_envelope, secret="local-check")
    return {
        "phi_squared_equals_phi_plus_one":
            _phase(abs(PHI ** 2 - PHI - 1.0) < 1e-12),
        "g64_last_10_digits_match_2464195387": _phase(
            graham_g64_mod(10 ** 10) == G64_LAST_10_DIGITS),
        "g64_mod_fibonacci_matches": _phase(
            session_a["golden_material"]["g64_mod_fibonacci"] ==
            graham_g64_mod(session_a["golden_material"]["fibonacci_n"])),
        "g64_mod_lucas_matches": _phase(
            session_a["golden_material"]["g64_mod_lucas"] ==
            graham_g64_mod(session_a["golden_material"]["lucas_n"])),
        "golden_material_n_7_exact": _phase(
            golden_material(7)["g64_mod_fibonacci"] == 1
            and golden_material(7)["g64_mod_lucas"] == 10),
        "fibonacci_identity_holds": session_a["golden_material"][
            "fibonacci_identity_holds"],
        "anti_collision_routes_distinct": _phase(
            session_a["route"]["route"] != session_b["route"]["route"]),
        "born_closure_one": _phase(
            abs(BORN_PRIOR_SHARE + BORN_OBSERVATION_SHARE - 1.0) < 1e-12),
        "sign_verify_roundtrip": _phase(
            verified.get("ok") == PHINARY_ON),
        "tampered_call_rejected": _phase(
            tampered_check.get("ok") == PHINARY_REST),
        "desktop_action_allowed_with_focus": _phase(
            allowed.get("allowed") == PHINARY_ON),
        "desktop_action_blocked_low_focus": _phase(
            blocked.get("allowed") == PHINARY_REST),
        "read_tool_allowed_without_born_gate": _phase(
            read_allowed.get("allowed") == PHINARY_ON),
        "session_key_length_64": _phase(
            len(session_a["key_hex"]) == 64),
    }


def main():
    result = checks()
    checks_passed = sum(1 for value in result.values()
                        if value == PHINARY_ON)
    print(json.dumps({
        "auth_version": AUTH_VERSION,
        "law": "phi^2 = phi + 1",
        "checks": result,
        "all_pass": _phase(checks_passed == len(result)),
        "checks_passed": checks_passed,
        "checks_total": len(result),
        "sample_session": {
            key: value for key, value in derive_session(
                "willow", "sample", secret="sample").items()
            if key != "key_hex"
        },
    }, indent=2))


if __name__ == "__main__":
    main()
