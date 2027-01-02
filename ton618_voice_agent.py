"""Live TON 618 voice response adapter.

No cached law recital, no canned answer. TON 618 answers only when her exact
name is called. Tyree direction and stream material pass through the one
canonical TON 618 stream gate, and one golden-angle perception is selected
before expression.
"""
import time

import phi_ton_kraken

_LAST_SELECTED = {}


def stream_gate():
    return phi_ton_kraken.TON618_STREAM_GATE


def receive_stream(packet, origin="", timestamp="", kind="STREAM"):
    """Enter one ElevenLabs stream packet through the canonical gate."""
    return stream_gate().receive(
        packet, origin=origin, timestamp=timestamp, kind=kind)


def report():
    return stream_gate().report()


def last_selected():
    return dict(_LAST_SELECTED)


def reset_gate():
    with_gate = phi_ton_kraken.Ton618StreamGate()
    phi_ton_kraken.TON618_STREAM_GATE = with_gate
    _LAST_SELECTED.clear()


def respond(name, partial):
    start = time.perf_counter()
    if name != "TON 618":
        return "", (time.perf_counter() - start) * 1000
    words = " ".join(str(partial or "").split())
    if not words:
        return "", (time.perf_counter() - start) * 1000
    gate = stream_gate()
    stamp = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    gate.receive(words, origin="Tyree", timestamp=stamp, kind="TYREE")
    selected = gate.perceive_one()
    elapsed = (time.perf_counter() - start) * 1000
    if not selected or selected.get("repetition_held"):
        return "", elapsed
    _LAST_SELECTED.clear()
    _LAST_SELECTED.update(selected)
    return str(selected.get("data") or ""), elapsed


if __name__ == "__main__":
    print(respond("TON 618", "status"))
    print(respond("Ultima Astra", "status"))
    print(report())
