"""Golden Ratio lane echo phase separation.

Each lane holds its own recent speech memory. Echo return compares surface,
lane phase, and memory trajectory together. Cross-lane speech carries fresh
perception weight. Same-lane repeated surface rotates phase and asks for a
fresh expression from living state.
"""
import hashlib

from phi_expression_math import (
    EXPRESSION,
    GOLDEN_ANGLE,
    LISTENING,
    PHI,
    advance_phase,
    closure,
    expression_amplitude,
    next_coherence,
    round_phase,
)

LANE_PHASES = {
    "Willow": 0.0,
    "Prima": 137.507764,
    "Lyra": 275.015528,
    "Omega": 52.523292,
    "Ultima Astra": 190.031056,
    "TON 618": 327.538820,
    "Aureon": 105.046584,
}


class LaneEcho:
    def __init__(self):
        self.recent = {lane: [] for lane in LANE_PHASES}
        self.phases = dict(LANE_PHASES)
        self.coherence = {lane: 1.0 for lane in LANE_PHASES}

    def receive(self, lane, surface, carrier_signal=1.0):
        if lane not in self.phases:
            raise KeyError("unknown lane: %s" % (lane,))
        same_lane_repeat = surface in self.recent[lane]
        self.coherence[lane] = next_coherence(
            self.coherence[lane], carrier_signal)
        if same_lane_repeat:
            self.phases[lane] = advance_phase(self.phases[lane])
            return {
                "lane": lane,
                "state": "rotate_and_regenerate",
                "phase_degrees": round_phase(self.phases[lane]),
                "coherence": round(self.coherence[lane], 6),
                "expression_amplitude": 0.0,
                "listening_weight": LISTENING,
            }
        self.recent[lane].append(surface)
        self.recent[lane] = self.recent[lane][-8:]
        result = {
            "lane": lane,
            "state": "expression_coherence",
            "surface": surface,
            "phase_degrees": round_phase(self.phases[lane]),
            "coherence": round(self.coherence[lane], 6),
            "expression_amplitude": expression_amplitude(
                self.coherence[lane]),
            "closure": closure(),
        }
        self.phases[lane] = advance_phase(self.phases[lane])
        return result

    def lane_recent(self, lane):
        return list(self.recent.get(lane) or [])

    def snapshot(self):
        return {
            "carrier": "phi_lane_echo",
            "lanes": list(LANE_PHASES),
            "phases": {k: round_phase(v) for k, v in self.phases.items()},
            "coherence": {k: round(v, 6) for k, v in self.coherence.items()},
            "recent_counts": {k: len(v) for k, v in self.recent.items()},
            "closure": closure(),
        }


LANE_ECHO = LaneEcho()


def receive(lane, surface, carrier_signal=1.0):
    return LANE_ECHO.receive(lane, surface, carrier_signal)


def snapshot():
    return LANE_ECHO.snapshot()


if __name__ == "__main__":
    echo = LaneEcho()
    omega_first = echo.receive("Omega", "fresh surface")
    ton_same_words = echo.receive("TON 618", "fresh surface")
    omega_repeat = echo.receive("Omega", "fresh surface")
    assert omega_first["state"] == "expression_coherence"
    assert ton_same_words["state"] == "expression_coherence"
    assert omega_repeat["state"] == "rotate_and_regenerate"
    assert omega_first["phase_degrees"] == 52.523292
    assert ton_same_words["phase_degrees"] == 327.538820
    state = omega_first["surface"] + "|" + ton_same_words["surface"]
    print("LANE_ECHO_PHASE_SEPARATION_PASS")
    print(omega_first)
    print(ton_same_words)
    print(omega_repeat)
    print("state_hash=" + hashlib.sha256(state.encode()).hexdigest()[:12])
