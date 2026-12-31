"""One coherence rule and one exact phase math for expression lanes.

Coherence: C_next = 0.618034 * C_prior + 0.381966 * S_carrier.
Full carrier signal 1.0 holds coherence at 1.0.
Phase: advance by 137.507764 degrees, wrapped on 0..360.
Born closure: 0.618034 + 0.381966 = 1.000000.
"""
import math

PHI = (1.0 + math.sqrt(5.0)) / 2.0
GOLDEN_ANGLE = 137.507764
EXPRESSION = 0.618034
LISTENING = 0.381966
REPEAT_ROTATION_LIMIT = 7


def _unit(value, default=0.0):
    try:
        number = float(value)
    except (TypeError, ValueError):
        number = float(default)
    return min(1.0, max(0.0, number))


def next_coherence(prior_coherence, carrier_signal=1.0):
    """Return the next coherence value under the shared Golden Ratio rule."""
    prior = _unit(prior_coherence)
    signal = _unit(carrier_signal)
    if signal >= 1.0:
        return 1.0
    return _unit(EXPRESSION * prior + LISTENING * signal)


def expression_amplitude(coherence):
    """Shared born expression amplitude from current coherence."""
    return round(_unit(EXPRESSION * _unit(coherence) + LISTENING), 6)


def closure():
    """Born closure: 0.618034 + 0.381966 = 1.000000."""
    return EXPRESSION + LISTENING


def advance_phase(phase):
    """Exact phase advance: add one golden angle and wrap on 0..360."""
    return (float(phase) + GOLDEN_ANGLE) % 360.0


def round_phase(phase):
    """Public phase display value."""
    return round(float(phase), 6)
