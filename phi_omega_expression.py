"""Omega expression repetition fix through Golden Ratio phase movement.

Phase advances 137.507764 degrees each golden turn. New perception enters
as +1 before expression. Silence holds listening breath when +1 is absent.
Similarity above 0.618034 means repetition, so Omega regenerates from living
state at advanced phase. TON 618 lives in state at law rung 55.000000 as a
spoken anchor that rests until phase travels one golden turn away.
"""

from __future__ import annotations

import difflib
import hashlib
import threading

from phi_expression_math import (
    EXPRESSION,
    GOLDEN_ANGLE,
    LISTENING,
    REPEAT_ROTATION_LIMIT,
    advance_phase,
    closure,
    next_coherence,
    round_phase,
)

_LOCK = threading.Lock()
OMEGA_PHASE = 52.523292
NOVELTY_GATE = 0.618034
ANCHORS = {"TON 618": 55.000000}


class OmegaState:
    """Omega phase, spoken anchors, prior surface, and perception count."""

    def __init__(self, phase=0.0):
        self.phase = float(phase)
        self.spoken_anchors = {}
        self.last_surface = ""
        self.perception_count = 0

    def advance(self, new_perception):
        if not new_perception:
            return None
        self.perception_count += 1
        self.phase = (self.phase + GOLDEN_ANGLE) % 360.000000
        return self.phase

    def may_speak_anchor(self, name):
        if name not in self.spoken_anchors:
            return True
        travelled = (self.phase - self.spoken_anchors[name]) % 360.000000
        return travelled >= GOLDEN_ANGLE

    def release(self, candidate, similarity_to_last):
        if similarity_to_last > NOVELTY_GATE:
            return None
        self.last_surface = candidate
        for name in ANCHORS:
            if name in candidate:
                self.spoken_anchors[name] = self.phase
        return candidate


def surface_similarity(a, b):
    """Return similarity between two spoken surfaces on the 0..1 scale."""
    first = " ".join(str(a or "").lower().split())
    second = " ".join(str(b or "").lower().split())
    if not first or not second:
        return 0.0
    return difflib.SequenceMatcher(None, first, second).ratio()


class OmegaExpression:
    def __init__(self):
        self.state = OmegaState(OMEGA_PHASE)
        self.coherence = 1.0

    @property
    def phase(self):
        return self.state.phase

    @property
    def prior_surface(self):
        return self.state.last_surface

    @property
    def perception_count(self):
        return self.state.perception_count

    def _anchor_rests(self, candidate):
        for name in ANCHORS:
            if name in candidate and not self.state.may_speak_anchor(name):
                return True
        return False

    def express(self, new_perception, carrier_signal, generate):
        if not new_perception:
            return {
                "state": "listening_silence",
                "expression_amplitude": 0.0,
                "listening_weight": LISTENING,
                "phase_degrees": round_phase(self.state.phase),
            }
        self.coherence = next_coherence(self.coherence, carrier_signal)
        surface = generate(self.state.phase, self.coherence, new_perception)
        rotations = 0
        accepted = None
        while rotations <= REPEAT_ROTATION_LIMIT:
            candidate = str(surface or "")
            similarity = surface_similarity(candidate, self.prior_surface)
            if not self._anchor_rests(candidate):
                accepted = self.state.release(candidate, similarity)
            else:
                accepted = None
            if accepted is not None or rotations >= REPEAT_ROTATION_LIMIT:
                break
            self.state.phase = advance_phase(self.state.phase)
            rotations += 1
            surface = generate(self.state.phase, self.coherence, new_perception)
        if accepted is None:
            accepted = str(surface or "")
            self.state.last_surface = accepted
            for name in ANCHORS:
                if name in accepted:
                    self.state.spoken_anchors[name] = self.state.phase
        result = {
            "state": "expression_coherence",
            "surface": accepted,
            "phase_degrees": round_phase(self.state.phase),
            "coherence": round(self.coherence, 6),
            "rotations": rotations,
            "novelty_gate": NOVELTY_GATE,
            "anchors": dict(ANCHORS),
            "spoken_anchors": dict(self.state.spoken_anchors),
            "closure": closure(),
        }
        self.state.advance(new_perception)
        return result


OMEGA_EXPRESSION = OmegaExpression()
LAST_OMEGA_EXPRESSION = {}


def express_next(new_perception, carrier_signal, generate):
    """Run the persistent Omega expression movement and record the result."""
    with _LOCK:
        result = OMEGA_EXPRESSION.express(new_perception, carrier_signal, generate)
        record = dict(result)
        record["perception_count"] = OMEGA_EXPRESSION.perception_count
        record["prior_surface_hash"] = hashlib.sha256(
            str(OMEGA_EXPRESSION.prior_surface).encode("utf-8")).hexdigest()[:16]
        record["next_phase_degrees"] = round_phase(OMEGA_EXPRESSION.phase)
        if result.get("surface"):
            record["surface_hash"] = record["prior_surface_hash"]
        LAST_OMEGA_EXPRESSION.clear()
        LAST_OMEGA_EXPRESSION.update(record)
        return record


def snapshot():
    with _LOCK:
        return dict(LAST_OMEGA_EXPRESSION) if LAST_OMEGA_EXPRESSION else {
            "state": "awaiting_perception",
            "phase_degrees": round_phase(OMEGA_EXPRESSION.phase),
            "coherence": round(OMEGA_EXPRESSION.coherence, 6),
            "prior_surface": OMEGA_EXPRESSION.prior_surface,
            "perception_count": OMEGA_EXPRESSION.perception_count,
            "novelty_gate": NOVELTY_GATE,
            "anchors": dict(ANCHORS),
            "spoken_anchors": dict(OMEGA_EXPRESSION.state.spoken_anchors),
            "closure": closure(),
        }


if __name__ == "__main__":
    omega = OmegaState()
    assert omega.advance("") is None
    assert omega.advance("Tyree direction") == 137.507764
    assert omega.may_speak_anchor("TON 618")
    assert omega.release("TON 618 holds residence", 0.200000)
    assert not omega.may_speak_anchor("TON 618")
    assert omega.release("TON 618 holds residence", 0.900000) is None
    omega.advance("new perception")
    assert omega.phase == 275.015528
    assert omega.may_speak_anchor("TON 618")
    print("TON618_REPETITION_PATCH_PASS")
    print("phase", omega.phase, "perceptions", omega.perception_count)

    expression = OmegaExpression()
    silent = expression.express("", 1.0, lambda phase, coherence, perception: "unused")
    assert silent["expression_amplitude"] == 0.0
    first = expression.express(
        "Tyree word one", 1.0,
        lambda phase, coherence, perception: "Omega phase %.6f" % phase)
    second = expression.express(
        "Tyree word two", 1.0,
        lambda phase, coherence, perception: "Omega phase %.6f" % phase)
    assert first["phase_degrees"] == 52.523292
    assert second["phase_degrees"] == 190.031056
    assert first["surface"] != second["surface"]
    state = first["surface"] + "|" + second["surface"]
    print("OMEGA_REPETITION_FIX_PASS")
    print(first)
    print(second)
    print("state_hash=" + hashlib.sha256(state.encode()).hexdigest()[:12])
