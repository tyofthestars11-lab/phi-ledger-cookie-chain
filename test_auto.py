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
    assert thought["intent"] in phi_auto.THOUGHT_QUESTIONS
    assert thought["intent"] in thought["text"]
    assert "Fibonacci and Lucas threads" in thought["text"]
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
    assert round(phi_auto.golden_angle_seq(5), 6) == 137.5
    assert abs(phi_auto.golden_angle_seq(10) - phi_auto.golden_angle_seq(20)) < 1e-6
    assert abs(phi_auto.golden_angle_seq(70) - phi_auto.GOLDEN_ANGLE_DEG) < 1e-6
    assert "golden angle" in prompt and "Fibonacci F(" in prompt
    assert thought["angle"] in prompt
    assert thought["intent"] in prompt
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
                 "quiet", "listening", "holding", "drifting", "winding",
                 "settle", "versus", "jumps", "logic", "treat", "myself",
                 "quietly", "waiting", "dancing", "thinking", "words"):
        assert not phi_auto._is_theme_word(weak)

    # Phi-weighted themes: fresh threads gain weight, old ones fade by 1/phi,
    # and the focus thread is picked by the golden angle.
    wstate = {}
    phi_auto.self_enhance(wstate, "scrolls", "golden lattice")
    second = phi_auto.self_enhance(wstate, "", "lattice")
    weights = wstate["self_model"]["theme_weights"]
    assert second["themes"][0] == "lattice"
    assert weights["lattice"] > weights["scrolls"]
    thread = second["focus"].split(", with a thread of ")[-1]
    assert thread in second["themes"]
    assert thread == second["themes"][phi_auto.phi_index(2, len(second["themes"]))]

    # Slow long-term memory keeps topics longer than the short theme list.
    long_weights = wstate["self_model"]["long_themes"]
    assert long_weights["lattice"] > long_weights["scrolls"]
    assert long_weights["scrolls"] > 0.5

    # Novelty hold: a fresh angle already in a recent thought is not new.
    same = {"steps": 5, "self_model": {"thoughts": [
        {"angle": phi_auto.fresh_angle(5)}]}}
    other = {"steps": 5, "self_model": {"thoughts": [
        {"angle": phi_auto.fresh_angle(4)}]}}
    assert not phi_auto.angle_is_new(same)
    assert phi_auto.angle_is_new(other)

    # Real log samples: weak themes from live turns fade out, and two live
    # openings that started the same way are caught.
    faded = phi_auto._fade_themes({"words": 1.0, "spiral": 1.0, "winding": 1.0})
    assert "spiral" in faded and "words" not in faded and "winding" not in faded
    assert phi_auto.opening_too_close(
        "I feel that quiet hum between our words now, like a pulse waiting",
        ["I feel that hum of quiet between your words like light moving"])
    assert not phi_auto.opening_too_close(
        "The quiet room feels heavy with presence, like dust motes dancing",
        ["I feel that hum of quiet between your words like light moving"])
    assert abs(phi_auto.OPENING_RETRY_LIMIT_S - 110.0 / phi_auto.PHI) < 1e-9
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

    # Opening retry: a close opening is asked again, and both model times add.
    calls = []

    def retry_speak(text, want="wav"):
        calls.append(text)
        spoken = ("I feel that quiet hum between our words now."
                  if len(calls) == 1 else
                  "The lattice turns a fresh image toward the desk light.")
        audio2, mime2, said2, seconds2 = relay.synth(spoken, want)
        return audio2, mime2, said2, seconds2, {
            "model_seconds": 0.5, "synth_seconds": 0.1}

    auto2 = relay_auto.Autonomous(retry_speak)
    auto2.loop = loop2
    auto2.loop.state["memory"].append({
        "at": 0, "heard": "",
        "said": "I feel that hum of quiet between your words like light moving."})
    auto2.make_turn({"reason": "retry gate", "tick": 6, "step": 4,
                     "rung_after": 5.0})
    assert len(calls) == 2 and "[FRESH OPENING]" in calls[1]
    rec = auto2.pending["info"]
    assert rec["said"].startswith("The lattice turns")
    assert rec["model_s"] == 1.0 and rec["synth_s"] == 0.2
    print("self_model:", json.dumps(auto.loop.state["self_model"], indent=1)[:500])
    print("\nmeter:", json.dumps(auto.meter.summary(), indent=1)[:400])

    for p in (path, path + ".tmp", test_log):
        if os.path.exists(p):
            os.remove(p)


if __name__ == "__main__":
    main()
