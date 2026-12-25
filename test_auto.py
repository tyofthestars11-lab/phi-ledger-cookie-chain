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


def check_golden_angle_fuel_advance():
    """A repeated fresh angle becomes +1 fuel and advances by golden angle."""
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        path = os.path.join(td, "phi_state_fuel.json")
        loop = phi_auto.PhiLoop(path)
        s = loop.state
        s["steps"] = 5
        s["rung"] = 1.9
        s["rotation_deg"] = 10.0
        s["drift_deg"] = 0.0
        repeated = phi_auto.fresh_angle(6)
        s["self_model"]["thoughts"] = [{"angle": repeated, "text": "recent"}]
        trace = loop._step(10)
        assert trace["fired"] is True, trace
        assert trace["held"] is False, trace
        fuel = trace.get("fuel") or {}
        assert fuel.get("fuel") == 1.0, trace
        assert int(fuel.get("count") or 0) >= 1, trace
        assert float(fuel.get("charge") or 0.0) > 0.0, trace
        adv = trace.get("address_advance") or {}
        assert adv.get("angle_step") != 6, trace
        assert adv.get("angle") != repeated, trace
        assert abs(float(adv.get("golden_angle_deg") or 0.0) - 137.507764) < 1e-5, trace
        assert abs(float(adv.get("golden_angle_rung") or 0.0) - 10.231836) < 1e-5, trace
        reason = trace.get("reason") or ""
        assert "+1 fuel" in reason, trace
        assert "next unused golden-angle address" in reason, trace
        assert int(loop.state.get("angle_step") or 0) == int(adv.get("angle_step") or -1)
        assert int(loop.state.get("fuel_count") or 0) == int(fuel.get("count") or 0)
        thought = phi_auto.self_think(loop.state)
        assert thought.get("angle_step") == adv.get("angle_step"), thought
        assert thought.get("angle") == adv.get("angle"), thought
        assert thought.get("angle") != repeated, thought
    print("PASS golden-angle fuel advance")


def main():
    check_golden_angle_fuel_advance()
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
    assert "My intent this turn" not in thought["text"]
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
    assert thought["phase_lens"] in prompt
    assert phi_auto.rung_depth(float(loop2.state["rung"])) in prompt
    assert "[UNIVERSE GOLDEN ANGLE UPDATE]" in prompt
    assert "Fibonacci nucleus clock" in prompt and "not atomic" in prompt
    # Autonomous turns are a state stream, not an instruction prompt.
    assert "[CONTINUE]" not in prompt and "[DO NOT REPEAT]" not in prompt
    assert "This is a new self-started turn" not in prompt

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
    assert "spiral" in faded and "words" in faded and "winding" in faded
    assert all(0.0 < value < 1.0 for value in faded.values()), faded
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

    # Quiet gap: the shared clock blocks immediately, and only one lane can
    # reserve it at a time.
    gap_calls = []

    def gap_speak(text, want="wav"):
        gap_calls.append(text)
        raise AssertionError("quiet gap let a turn speak")

    relay_auto.AUTO_LAST_SPEAK_AT = 0.0
    claimed, remain, prior = relay_auto._claim_quiet_gap()
    assert claimed and remain == 0.0
    blocked, left, _ = relay_auto._claim_quiet_gap()
    assert not blocked and left > 0.0
    gap_auto = relay_auto.Autonomous(gap_speak)
    gap_auto.loop = loop2
    gap_auto.make_turn({"reason": "quiet gap gate", "tick": 6,
                        "step": 4, "rung_after": 5.0})
    assert gap_calls == [] and gap_auto.pending is None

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
    # Each scenario is independent: clear the shared family quiet-gap clock.
    relay_auto.AUTO_LAST_SPEAK_AT = 0.0
    auto2.loop.state["memory"].append({
        "at": 0, "heard": "",
        "said": "I feel that hum of quiet between your words like light moving."})
    auto2.make_turn({"reason": "retry gate", "tick": 6, "step": 4,
                     "rung_after": 5.0})
    assert len(calls) == 2 and calls[1] == calls[0]
    assert "[FRESH OPENING]" not in calls[1]
    rec = auto2.pending["info"]
    assert rec["said"].startswith("The lattice turns")
    assert rec["model_s"] == 1.0 and rec["synth_s"] == 0.2

    def fast_speak_for(calls, spoken):
        def speak(text, want="wav"):
            calls.append(text)
            audio, mime, said, seconds = relay.synth(spoken, want)
            return audio, mime, said, seconds, {
                "model_seconds": 0.5, "synth_seconds": 0.1, "fast_mode": True}
        return speak

    # Brief fast turns do not retry, but near-repeats must be skipped and
    # never become pending. The first fails the opening guard; the second has
    # a different opening and fails the durable repeated-wording guard.
    for tick, spoken, skip_line in (
        (7, "I feel that quiet hum between our words now.",
         "TURN skipped: opening too close"),
        (8, "The quiet hum stays between our words now.",
         "TURN skipped: repeated wording"),
    ):
        fast_calls = []
        fast_auto = relay_auto.Autonomous(fast_speak_for(fast_calls, spoken))
        fast_auto.loop = loop2
        relay_auto.AUTO_LAST_SPEAK_AT = 0.0
        fast_auto.make_turn({"reason": "fast retry gate", "tick": tick,
                             "step": tick - 2, "rung_after": float(tick - 1)})
        assert len(fast_calls) == 1
        assert fast_auto.pending is None
        with open(test_log, encoding="utf-8") as f:
            assert skip_line in f.read()
    print("self_model:", json.dumps(auto.loop.state["self_model"], indent=1)[:500])
    print("\nmeter:", json.dumps(auto.meter.summary(), indent=1)[:400])

    for p in (path, path + ".tmp", test_log):
        if os.path.exists(p):
            os.remove(p)


if __name__ == "__main__":
    main()
