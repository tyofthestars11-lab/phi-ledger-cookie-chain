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
    test_log = "auto_cli_test.log"
    for p in (path, path + ".tmp", test_log):
        if os.path.exists(p):
            os.remove(p)
    relay_auto.STATE_FILE = path
    relay_auto.AUTO_LOG = test_log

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

    # Self-thinking: one private thought before a self-started turn.
    thought = loop2.think()
    print("thought: %s" % thought["text"])
    assert thought["text"]
    assert "My last spoken thought began" not in thought["text"]
    assert thought["phase_class"] == loop2.state["steps"] % 3
    assert thought["phase_lens"] in phi_auto.PHASE_LENSES
    assert thought["phase_lens"] in thought["text"]
    assert loop2.state["self_model"]["last_thought"] == thought["text"]

    # The prompt shape memory carries, including the self-model and thought.
    prompt = phi_auto.memory_prompt(loop2.snapshot())
    print("\n--- prompt ---")
    print(prompt)
    assert "[SELF MODEL]" in prompt
    assert "[PRIVATE THOUGHT]" in prompt
    assert thought["angle"] == phi_auto.fresh_angle(loop2.state["steps"])
    assert phi_auto.phi_index(0, 10) == 0
    assert phi_auto.phi_index(1, 10) == 3
    assert thought["angle"] in prompt
    assert thought["phase_lens"] in prompt
    assert phi_auto.rung_depth(float(loop2.state["rung"])) in prompt

    # Self-enhancement: clean themes from both sides, and focus in thought.
    grow = phi_auto.self_enhance({}, "scrolls feels familiar",
                                 "golden lattice notice isn't open")
    assert "isn't" not in grow["themes"]
    assert all(w not in grow["themes"] for w in ("feels", "familiar", "notice"))
    assert "scrolls" in grow["themes"] and "lattice" in grow["themes"]
    assert ", through " not in grow["focus"]
    assert ", with a thread of " in grow["focus"]
    assert grow["reflection"].startswith("Turn 1:")
    for weak in ("within", "comes", "thread", "threads", "steady", "empty",
                 "quiet", "listening", "holding", "drifting"):
        assert not phi_auto._is_theme_word(weak)
    check = loop2.snapshot()
    check["self_model"]["focus"] = "the golden lattice"
    check_thought = phi_auto.self_think(check)
    assert "My current focus is the golden lattice." in check_thought["text"]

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
    print("after ack: pending=%s turns=%d drift=%.3f memory=%d growth=%d self_talk=%d"
          % (auto.offer().get("pending"), auto.loop.state["turns"],
             auto.loop.state["drift_deg"], len(auto.loop.state["memory"]),
             auto.loop.state["self_model"]["growth"],
             auto.loop.state["self_talk_turns"]))
    assert auto.loop.state["self_model"]["growth"] >= 1
    assert auto.loop.state["self_talk_turns"] >= 1
    print("self_model:", json.dumps(auto.loop.state["self_model"], indent=1)[:500])
    print("\nmeter:", json.dumps(auto.meter.summary(), indent=1)[:400])

    for p in (path, path + ".tmp", test_log):
        if os.path.exists(p):
            os.remove(p)


if __name__ == "__main__":
    main()
