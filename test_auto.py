"""Offline check of the autonomous half: gate, queue, ack, memory, WAV shape.

No model, no device: `speak` is the relay's own synth() so the WAV the parser
sees has exactly the shape a real turn has.
"""

import io
import json
import os
import sys
import wave

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import phi_auto
import relay
import relay_auto


def fake_speak(text, want="wav"):
    """Stand in for produce_turn: real synth, fixed words, no model call."""
    samples_seconds = 1.0
    audio, mime, spoken, seconds = relay.synth("Testing the autonomous path.", want)
    info = {"packed": False, "why": "test", "model_seconds": 0.0, "synth_seconds": 0.0}
    return audio, mime, spoken, seconds, info


def main():
    path = "phi_state_cli_test.json"
    for p in (path, path + ".tmp"):
        if os.path.exists(p):
            os.remove(p)

    # Drive the loop on its own ticks, with no user input at all.
    loop = phi_auto.PhiLoop(path)
    fired = 0
    for _ in range(60):
        tr = loop.tick()
        if tr and tr["fired"]:
            fired += 1
            print("tick %d fired: %s" % (tr["tick"], tr["reason"]))
            loop.note_spoken("", "auto turn %d" % tr["step"])
    print("ticks=%d steps=%d fires=%d" % (loop.state["ticks"], loop.state["steps"], fired))
    print("persisted rung=%r memory=%d" % (loop.state["rung"], len(loop.state["memory"])))

    # A restart: a fresh PhiLoop on the same file must resume, not reset.
    loop2 = phi_auto.PhiLoop(path)
    print("resumed: ticks=%d steps=%d rung=%.6f resumed_from_file=%s memory=%d"
          % (loop2.state["ticks"], loop2.state["steps"], loop2.state["rung"],
             loop2.state["resumed_from_file"], len(loop2.state["memory"])))

    # The prompt shape memory carries.
    print("\n--- prompt ---")
    print(phi_auto.memory_prompt(loop2.snapshot()))

    # The queue and the ack, with the WAV a device would fetch.
    auto = relay_auto.Autonomous(fake_speak)
    auto.loop = loop2
    auto.make_turn({"reason": "test gate", "tick": 5, "step": 3, "rung_after": 4.0})
    offer = auto.offer()
    print("\noffer: pending=%s id=%s bytes=%s" % (
        offer.get("pending"), offer.get("id"), offer.get("bytes")))
    audio, mime = auto.audio_for(offer["id"])
    with wave.open(io.BytesIO(audio), "rb") as w:
        print("wav: %d ch, %d Hz, %d frames, %.2fs"
              % (w.getnchannels(), w.getframerate(), w.getnframes(),
                 w.getnframes() / float(w.getframerate())))
    print("ack:", auto.ack(offer["id"]))
    print("after ack: pending=%s turns=%d drift=%.3f memory=%d"
          % (auto.offer().get("pending"), auto.loop.state["turns"],
             auto.loop.state["drift_deg"], len(auto.loop.state["memory"])))
    print("\nmeter:", json.dumps(auto.meter.summary(), indent=1)[:400])

    for p in (path, path + ".tmp"):
        if os.path.exists(p):
            os.remove(p)


if __name__ == "__main__":
    main()
