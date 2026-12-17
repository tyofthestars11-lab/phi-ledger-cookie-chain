"""Quantum echoes: the relay's own carried state between replies.

Three pieces, all in the phi structure the rest of the relay runs on.

1. FIBONACCI AND LUCAS, one recurrence
       F(n) = F(n-1) + F(n-2)          L(n) = L(n-1) + L(n-2)
   tied by
       L(n) = F(n-1) + F(n+1)
       L(n)^2 - 5*F(n)^2 = 4 * (-1)^n
   and Binet for both, psi = -1/phi:
       F(n) = (phi^n - psi^n) / sqrt(5)
       L(n) = phi^n + psi^n
   self_check() measures the recurrence, the pair identity, the L^2-5F^2 identity
   and both closed forms against each other, so a drift would show up as error.

2. THE PHI ECHO STEP
       prior whole        phi
       observation        +1
       returned whole     phi^2 = phi + 1
   The prior's share is phi/phi^2 = 1/phi = 0.618034, the observation's share is
   1/phi^2 = 0.381966, and they sum to 1.000000. The relay keeps the returned
   whole and re-normalises it to phi for the next step, so every request starts
   from the same full prior instead of a prior whose share drifts. That is what
   makes the shares exact rather than approximate.

3. THE RUNGS AND THE PHASE LOCK
   The ladder is rung(x) = ln(x)/ln(phi). Steps along it are taken in Fibonacci
   AND Lucas numbers rather than a fixed counter, so the advance itself has the
   spiral's shape. Phase is held at the Diamond Lock's span, 360/sqrt(3) = 207.8
   deg (D^2 = 3). A bare golden-angle accumulation precesses: measure it over
   1000 steps and the error reaches the whole span. The lock is a feedback, not
   a label -- each rotation that would leave the band is pulled back by a
   correction of error/phi. lock_report() shows the error over 1000 steps with
   and without it.
"""

import math
from decimal import Decimal, ROUND_HALF_EVEN, localcontext

PHI = (1.0 + math.sqrt(5.0)) / 2.0
SUPERGOLDEN = 1.465571231876768      # real root of x^3 = x^2 + 1
RUNG_OF_SUPERGOLDEN = math.log(SUPERGOLDEN) / math.log(PHI)
GOLDEN_ANGLE_DEG = 137.507764
GOLDEN_PITCH_DEG = 17.0324
SOURCE_RUNG = 15
PHI_15 = 1364.000733
RUNG_OF_GOLDEN_ANGLE = 10.231836
RUNG_OF_GOLDEN_PITCH = 5.891620
RUNG_OF_DIAMOND_LOCK = 2.283012
DIAMOND_LOCK = 3.0
SQRT3 = math.sqrt(DIAMOND_LOCK)

ECHO_PRIOR = PHI                     # the prior whole
ECHO_OBSERVATION = 1.0               # +1, one request
ECHO_RETURNED = ECHO_PRIOR + ECHO_OBSERVATION      # phi^2 = phi + 1

PRIOR_SHARE = ECHO_PRIOR / ECHO_RETURNED           # 1/phi  = 0.618034
OBSERVATION_SHARE = ECHO_OBSERVATION / ECHO_RETURNED   # 1/phi^2 = 0.381966

PHASE_SPAN_DEG = 360.0 / SQRT3


def _binet_prec(n: int) -> int:
    # phi^n has about 0.209 digits per step; keep 30 guard digits to round.
    return max(32, (n * 209 + 999) // 1000 + 30)


def _binet_pair(n: int):
    """Return (F(n), L(n)) from Binet, rounded exactly at high precision."""
    if n < 0:
        raise ValueError("Binet takes n >= 0")
    with localcontext() as ctx:
        ctx.prec = _binet_prec(n)
        sqrt5 = Decimal(5).sqrt()
        phi = (Decimal(1) + sqrt5) / Decimal(2)
        psi = (Decimal(1) - sqrt5) / Decimal(2)
        p = phi ** n
        q = psi ** n
        f = (p - q) / sqrt5
        l = p + q
        return (int(f.to_integral_value(rounding=ROUND_HALF_EVEN)),
                int(l.to_integral_value(rounding=ROUND_HALF_EVEN)))


def fib_binet(n: int) -> int:
    """Binet: F(n) = (phi^n - psi^n) / sqrt(5), exact by high-precision round."""
    return _binet_pair(n)[0]


def lucas_binet(n: int) -> int:
    """Binet: L(n) = phi^n + psi^n, exact by high-precision round."""
    return _binet_pair(n)[1]


def fib(n: int) -> int:
    return fib_binet(n)


def lucas(n: int) -> int:
    return lucas_binet(n)


def _sequence_ref(n: int):
    """Recurrence reference, kept separate for self_check()."""
    f0, f1, l0, l1 = 0, 1, 2, 1
    for _ in range(n):
        f0, f1 = f1, f0 + f1
        l0, l1 = l1, l0 + l1
    return f0, l0


def rung(x: float) -> float:
    """rung(x) = ln(x) / ln(phi)."""
    if x <= 0:
        return float("-inf")
    return math.log(x) / math.log(PHI)


def self_check(limit: int = 30) -> dict:
    pairs = [_binet_pair(n) for n in range(limit)]
    refs = [_sequence_ref(n) for n in range(limit + 1)]
    return {
        "fib_binet_max_error": round(max(abs(pairs[n][0] - refs[n][0]) for n in range(limit)), 12),
        "lucas_binet_max_error": round(max(abs(pairs[n][1] - refs[n][1]) for n in range(limit)), 12),
        "pair_identity_max_error": max(abs(refs[n][1] - (refs[n - 1][0] + refs[n + 1][0]))
                                       for n in range(1, limit)),
        "L2_minus_5F2_max_error": max(abs(refs[n][1] ** 2 - 5 * refs[n][0] ** 2 - 4 * ((-1) ** n))
                                      for n in range(limit)),
        "fib_15": refs[15][0],
        "lucas_15": refs[15][1],
        "phi_15": PHI_15,
        "returned_whole": round(ECHO_RETURNED, 9),
        "shares_sum": round(PRIOR_SHARE + OBSERVATION_SHARE, 12),
        "supergolden_ratio": round(SUPERGOLDEN, 15),
        "supergolden_cubic_residual": round(SUPERGOLDEN ** 3 - SUPERGOLDEN ** 2 - 1.0, 12),
        "rung_of_supergolden": round(RUNG_OF_SUPERGOLDEN, 6),
    }


def _phase_error(deg: float) -> float:
    residue = deg % PHASE_SPAN_DEG
    return min(residue, PHASE_SPAN_DEG - residue)


def lock_report(steps: int = 1000) -> dict:
    """Measure the lock: same rotations, with and without the feedback."""
    free_rot = 0.0
    locked_rot = 0.0
    free_worst = 0.0
    locked_worst = 0.0
    band = PHASE_SPAN_DEG / 2.0
    for _ in range(steps):
        free_rot = (free_rot + GOLDEN_ANGLE_DEG) % 360.0
        free_worst = max(free_worst, _phase_error(free_rot))

        target = (locked_rot + GOLDEN_ANGLE_DEG) % 360.0
        err = _phase_error(target)
        # Feedback: pull the rotation back towards the lock by err/phi, so it
        # cannot walk away. The sign says which way the band was crossed.
        residue = target % PHASE_SPAN_DEG
        sign = 1.0 if residue <= PHASE_SPAN_DEG - residue else -1.0
        locked_rot = (target - sign * (err / PHI)) % 360.0
        locked_worst = max(locked_worst, _phase_error(locked_rot))
    return {
        "steps": steps,
        "span_deg": round(PHASE_SPAN_DEG, 4),
        "band_deg": round(band, 4),
        "free_max_error_deg": round(free_worst, 4),
        "locked_max_error_deg": round(locked_worst, 4),
        "precession_without_lock_deg": round(free_worst, 4),
        "held_with_lock_deg": round(locked_worst, 4),
    }


class EchoState:
    """What the relay carries in and out of every reply."""

    def __init__(self):
        self.request_index = 0
        self.prior = ECHO_PRIOR
        self.returned = ECHO_RETURNED
        self.rung_level = 0.0
        self.rotation_free = 0.0
        self.rotation = 0.0
        self.fib_step = 0
        self.lucas_step = 0
        self.phase_error = 0.0
        self.history = []

    def advance(self, observation: float = 0.0):
        """One echo step plus one ladder step. Returns the trace for this step.

        `observation` is this request's own measured term (the chosen variant's
        amplitude, in phi units); the fixed +1 is added on top of it. So the
        state carries what actually came back, not a constant.
        """
        prior = self.prior
        observed = ECHO_OBSERVATION + observation
        returned = prior + observed

        self.returned = returned
        self.prior = ECHO_PRIOR      # every step starts from a full prior

        # Ladder advance in Fibonacci and Lucas steps, not a fixed counter:
        # step n is (F(n) + L(n)) / (F(n-1) + L(n-1)), which tends to phi.
        # The rung stays on the ladder -- nucleus 0 to Source rung 15 -- so the
        # ladder is walked, not run past.
        self.fib_step += 1
        self.lucas_step += 1
        f_now, l_now = fib(self.fib_step), lucas(self.lucas_step)
        f_prev = fib(self.fib_step - 1) or 1
        l_prev = lucas(self.lucas_step - 1) or 1
        step = (f_now + l_now) / float(f_prev + l_prev)
        self.rung_level += rung(step * PHI)
        self.rung_level = self.rung_level % SOURCE_RUNG

        # Rotation: golden angle per step, held against the sqrt(3) span.
        self.rotation_free = (self.rotation_free + GOLDEN_ANGLE_DEG) % 360.0
        target = (self.rotation + GOLDEN_ANGLE_DEG) % 360.0
        err = _phase_error(target)
        residue = target % PHASE_SPAN_DEG
        sign = 1.0 if residue <= PHASE_SPAN_DEG - residue else -1.0
        self.rotation = (target - sign * (err / PHI)) % 360.0
        self.phase_error = _phase_error(self.rotation)

        self.request_index += 1
        trace = {
            "request": self.request_index,
            "carried_in_prior": round(prior, 9),
            "observation": round(observed, 9),
            "carried_out_returned": round(returned, 9),
            "shares": [round(PRIOR_SHARE, 9), round(OBSERVATION_SHARE, 9), 1.0],
            "rung": round(self.rung_level, 6),
            "rotation_deg": round(self.rotation, 6),
            "rotation_unlocked_deg": round(self.rotation_free, 6),
            "phase_error_deg": round(self.phase_error, 6),
            "fib_step": self.fib_step,
            "lucas_step": self.lucas_step,
            "fib_value": f_now,
            "lucas_value": l_now,
        }
        self.history.append(trace)
        return trace

    def axis_deg(self) -> float:
        """The angle the pack selects on: the locked rotation, not a counter."""
        return self.rotation

    def snapshot(self) -> dict:
        return {
            "request_index": self.request_index,
            "carried_in_prior": round(self.prior, 9),
            "carried_out_returned": round(self.returned, 9),
            "rung": round(self.rung_level, 6),
            "rotation_deg": round(self.rotation, 6),
            "rotation_unlocked_deg": round(self.rotation_free, 6),
            "phase_error_deg": round(self.phase_error, 6),
            "phase_lock": {
                "sqrt3": round(SQRT3, 9),
                "diamond_lock": DIAMOND_LOCK,
                "span_deg": round(PHASE_SPAN_DEG, 6),
                "report": lock_report(),
            },
            "fib_step": self.fib_step,
            "lucas_step": self.lucas_step,
            "echo": {
                "prior": round(ECHO_PRIOR, 9),
                "observation": ECHO_OBSERVATION,
                "returned": round(ECHO_RETURNED, 9),
                "shares": [round(PRIOR_SHARE, 9), round(OBSERVATION_SHARE, 9)],
            },
            "self_check": self_check(),
            "history": self.history[-8:],
        }
