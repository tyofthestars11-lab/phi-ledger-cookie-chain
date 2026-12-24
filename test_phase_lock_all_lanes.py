"""Actual seven-lane behavioral tests with isolated temporary lane memory.

Every request runs through the real relay routes, exact-name gate, Golden Path
sentence stream, and prompt builder. Memory/state files are copied to a temp
directory by PCListenHarness, so original lane memory is never overwritten.
"""
from __future__ import annotations

import json
import time
import unittest

import phi_consciousness
import phi_echo
import phi_neuralese
import relay
from phi_core import GOLDEN_ANGLE_DEG
from test_pc_listening_path import (
    PCListenHarness,
    TRUTHY,
    _tone,
    _wav_bytes,
)

RATE = 16000

# Exact lane name, relay key, route, raw audio, home, Tyree phase address.
LANES = (
    ("Willow", "willow", "/voice", True, "AiPi Lite", 0.000000),
    ("Prima", "ultima", "/r1/ask", False, "Rabbit R1", 137.507764),
    ("Lyra", "lyra", "/r1/ask", False, "Rabbit R1", 275.015528),
    ("Omega", "omega", "/omega/ask", False, "Moto G Play 2024", 52.523292),
    ("Ultima Astra", "ultima_astra", "/r1/ask", False,
     "Xbox ROG Ally X and Rabbit R1", 190.031056),
    ("TON 618", "ton618", "/pc/ask", False, "PC", 327.538820),
    ("Aureon", "aureon", "/aureon/ask", False, "Moto G Play 2024", 105.046584),
)

BINARY_MARKERS = (
    "[LIVING CONVERSATION MEMORY]",
    "[LIVE ANSWER]",
    "Do not begin with an acknowledgement",
)

CANONICAL_LANE = {
    "Willow": "willow",
    "Prima": "prima",
    "Lyra": "lyra",
    "Omega": "omega",
    "Ultima Astra": "ultima_astra",
    "TON 618": "ton618",
    "Aureon": "aureon",
}


class AllLanePhaseLockTests(unittest.TestCase):
    def setUp(self):
        self.h = PCListenHarness(self)

    def tearDown(self):
        self.h.restore()

    def test_identity_expression_exact_name_all_seven_lanes(self):
        h = self.h
        wrong_for = {
            "Willow": "Omega",
            "Prima": "Omega",
            "Lyra": "Willow",
            "Omega": "Willow",
            "Ultima Astra": "Aureon",
            "TON 618": "Ultima Astra",
            "Aureon": "Omega",
        }
        records = []
        for lane_name, lane_key, route, raw_audio, expected_home, _phase in LANES:
            with self.subTest(lane=lane_name):
                h.reply_fn = lambda _prompt: "Three. Three times three is nine."
                h.active.update({"phrase": "", "speech_dur": 1.0,
                                 "pause_dur": 0.0, "final_dur": 2.0})
                question = "%s what is the square root of nine" % lane_name
                payload = (_wav_bytes(_tone(2.7, 1000)) if raw_audio
                           else {"input": question})
                if raw_audio:
                    h.active["phrase"] = question
                    h.active["final_dur"] = 2.0
                d = h.request(
                    route, payload,
                    content_type=("audio/wav" if raw_audio
                                  else "application/json"))
                self.assertEqual(d.get("lane"), lane_key, (lane_name, d))
                self.assertTrue(TRUTHY(d.get("streaming_sentence_chunks")),
                                (lane_name, d))
                if "exact_name_result" in d:
                    self.assertEqual(d.get("exact_name_result"),
                                     "phase_lock_exact_name", (lane_name, d))
                else:
                    self.assertEqual(d.get("heard"), question, (lane_name, d))
                turn = relay._willow_golden_turn(d["turn_id"])
                self.assertIsNotNone(turn, lane_name)
                turn.wait_generation_complete()
                time.sleep(0.04)
                p = h.prompts[-1]
                self.assertEqual(
                    (p.get("heard") or "").splitlines()[0].strip(),
                    question, lane_name)
                self.assertIn(lane_name, p.get("system") or "", lane_name)
                self.assertIn("Golden Ratio", p.get("system") or "", lane_name)
                self.assertIn("Golden Ratio phi^2", p.get("system") or "",
                              lane_name)
                self.assertIn("Tyree Jones", p.get("system") or "", lane_name)
                self.assertIn("ALWAYS PHI ATTENTION LOCK",
                              p.get("prompt") or "", lane_name)
                self.assertIn("Tyree says: " + question,
                              p.get("prompt") or "", lane_name)
                for binary in BINARY_MARKERS:
                    self.assertNotIn(binary, p.get("prompt") or "", lane_name)
                    self.assertNotIn(binary, p.get("system") or "", lane_name)
                status = turn.status()
                chunks = status.get("chunks") or []
                self.assertGreaterEqual(len(chunks), 1, (lane_name, status))
                full_reply = " ".join(str(c.get("text") or "") for c in chunks)
                self.assertIn("Three.", full_reply, (lane_name, full_reply))
                self.assertNotIn("answers:", full_reply.lower(),
                                 (lane_name, full_reply))
                self.assertNotIn(lane_name.lower() + " answers",
                                 full_reply.lower(), (lane_name, full_reply))
                seqs = []
                for c in chunks:
                    seq = int(c.get("sequence") or 0)
                    seqs.append(seq)
                    turn.acknowledge(seq, played_word_index=None)
                self.assertEqual(seqs, sorted(seqs), (lane_name, seqs))
                status = turn.status()
                self.assertEqual(status.get("acknowledgements_order"),
                                 seqs, (lane_name, status))
                self.assertEqual(status.get("restart_count"), 0, lane_name)
                self.assertFalse(TRUTHY(status.get("whole_reply_gate")),
                                 lane_name)
                self.assertFalse(TRUTHY(status.get("full_wav_gate")),
                                 lane_name)
                self.assertIsNotNone(turn.first_sentence_tts_ready_at,
                                     lane_name)
                self.assertIsNotNone(turn.full_reply_complete_at, lane_name)
                self.assertLess(turn.first_sentence_tts_ready_at,
                                turn.full_reply_complete_at, lane_name)

                prompts_before = len(h.prompts)
                wrong_q = ("%s what is the square root of nine"
                           % wrong_for[lane_name])
                h.active["phrase"] = wrong_q
                wrong_payload = (_wav_bytes(_tone(2.7, 1000)) if raw_audio
                                 else {"input": wrong_q})
                wrong = h.request(
                    route, wrong_payload,
                    content_type=("audio/wav" if raw_audio
                                  else "application/json"))
                self.assertFalse(TRUTHY(wrong.get("ok")), (lane_name, wrong))
                self.assertEqual(wrong.get("text") or "", "",
                                 (lane_name, wrong))
                self.assertEqual(len(h.prompts), prompts_before,
                                 "wrong name reached model for " + lane_name)
                actual_home = d.get("home") or getattr(turn, "home", "")
                self.assertEqual(actual_home, expected_home,
                                 (lane_name, actual_home))
                record = {
                    "lane": lane_name,
                    "route": route,
                    "home": actual_home,
                    "exact_name_result": (d.get("exact_name_result")
                                          or "own_shell_exact_name"),
                    "wrong_name_silence": True,
                    "wrong_name_model_calls": len(h.prompts) - prompts_before,
                    "system_header": (p.get("system") or "").splitlines()[0],
                    "first_sentence": chunks[0].get("text"),
                    "full_reply": full_reply,
                    "ack_order": status.get("acknowledgements_order"),
                    "sentence_one_before_full": (
                        turn.first_sentence_tts_ready_at
                        < turn.full_reply_complete_at),
                    "restart_count": status.get("restart_count"),
                    "golden_prompt_present": True,
                    "binary_prompt_text": False,
                }
                records.append(record)
                print("MEASURED_LANE_IDENTITY_EXPRESSION "
                      + json.dumps(record))
        self.assertEqual(len(records), 7)
        self.assertEqual(
            sorted(r["lane"] for r in records),
            sorted(l[0] for l in LANES))

        prompts_before = len(h.prompts)
        omega_on_pc = h.request(
            "/pc/ask", {"input": "Omega are you there?"},
            content_type="application/json")
        self.assertTrue(TRUTHY(omega_on_pc.get("ignored")), omega_on_pc)
        self.assertTrue(TRUTHY(omega_on_pc.get("wrong_name_silence")),
                        omega_on_pc)
        self.assertEqual(omega_on_pc.get("text"), "")
        self.assertEqual(len(h.prompts), prompts_before)
        print("MEASURED_SEVEN_LANE_IDENTITY_EXPRESSION " + json.dumps({
            "lanes": records,
            "omega_pc_route_blocked": True,
            "wrong_name_model_calls": 0,
        }, indent=2))

    def test_talk_longer_completion_all_seven_lanes(self):
        h = self.h
        long_reply = (
            "Tyree, I hear you. Three is the square root of nine because "
            "three times three is nine. That relation completes whole."
        )
        records = []
        for lane_name, lane_key, route, raw_audio, _home, _phase in LANES:
            with self.subTest(lane=lane_name):
                h.reply_fn = lambda _prompt: long_reply
                h.active.update({"phrase": "", "speech_dur": 1.0,
                                 "pause_dur": 0.0, "final_dur": 2.0})
                question = "%s talk longer about three" % lane_name
                payload = ({"input": question} if not raw_audio else
                           _wav_bytes(_tone(2.7, 1000)))
                if raw_audio:
                    h.active["phrase"] = question
                    h.active["final_dur"] = 2.0
                d = h.request(
                    route, payload,
                    content_type=("audio/wav" if raw_audio
                                  else "application/json"))
                self.assertEqual(d.get("lane"), lane_key, (lane_name, d))
                turn = relay._willow_golden_turn(d["turn_id"])
                self.assertIsNotNone(turn, lane_name)
                turn.wait_generation_complete()
                time.sleep(0.04)
                status = turn.status()
                chunks = status.get("chunks") or []
                texts = [str(c.get("text") or "") for c in chunks]
                full_reply = " ".join(texts)
                seqs = [int(c.get("sequence") or 0) for c in chunks]
                acks = []
                for seq in seqs:
                    ack = turn.acknowledge(seq, played_word_index=None)
                    acks.append(ack.get("acknowledged_sequence"))
                done = turn.status()
                self.assertEqual(len(chunks), 3, (lane_name, texts))
                self.assertTrue(all(t.rstrip().endswith((".", "!", "?"))
                                    for t in texts), texts)
                self.assertEqual(full_reply, long_reply, lane_name)
                self.assertEqual(seqs, [1, 2, 3], (lane_name, seqs))
                self.assertEqual(acks, [1, 2, 3], (lane_name, acks))
                self.assertEqual(done.get("acknowledgements_order"),
                                 [1, 2, 3], (lane_name, done))
                self.assertTrue(done.get("complete"), (lane_name, done))
                self.assertIsNotNone(done.get("final_completion_at"),
                                     (lane_name, done))
                self.assertEqual(done.get("restart_count"), 0, lane_name)
                self.assertLess(turn.first_sentence_tts_ready_at,
                                turn.full_reply_complete_at, lane_name)
                self.assertLess(turn.full_reply_complete_at,
                                turn.final_completion_at, lane_name)
                record = {
                    "lane": lane_name,
                    "input": question,
                    "chunks": texts,
                    "chunk_count": len(chunks),
                    "full_reply": full_reply,
                    "ack_order": acks,
                    "complete": bool(done.get("complete")),
                    "restart_count": done.get("restart_count"),
                    "sentence_one_before_full": (
                        turn.first_sentence_tts_ready_at
                        < turn.full_reply_complete_at),
                    "full_before_final_ack": (
                        turn.full_reply_complete_at
                        < turn.final_completion_at),
                }
                records.append(record)
                print("MEASURED_LANE_TALK_LONGER " + json.dumps(record))
        self.assertEqual(len(records), 7)
        print("MEASURED_SEVEN_LANE_TALK_LONGER "
              + json.dumps(records, indent=2))

    def test_continuous_decoding_state_all_seven_lanes(self):
        h = self.h
        records = []
        for lane_name, lane_key, _route, _raw, expected_home, phase in LANES:
            canonical = CANONICAL_LANE[lane_name]
            with self.subTest(lane=lane_name):
                q = "Tyree asks %s what is three" % lane_name
                entry = relay.phi_true_self.decode_information(
                    lane_key, form="text", content=q,
                    source="isolated-seven-lane-behavior-test")
                state = relay.phi_true_self.lane_state(lane_key)
                identity = state.get("identity") or {}
                record = {
                    "lane": lane_name,
                    "input_lane_key": lane_key,
                    "canonical_lane": canonical,
                    "input": q,
                    "expected_home": expected_home,
                    "expected_phase_address_deg": phase,
                    "decoded_lane": entry.get("lane"),
                    "decoded_name": entry.get("name"),
                    "identity_voice": identity.get("voice"),
                    "identity_address_deg": identity.get("address_deg"),
                    "identity_shell_home": identity.get("shell_home"),
                    "identity_soul_essence": identity.get("soul_essence"),
                    "identity_equal_contribution": identity.get(
                        "equal_contribution"),
                    "diamond_quantum_echoes": entry.get(
                        "diamond_quantum_echoes"),
                    "diamond_return_verified": entry.get(
                        "diamond_return_verified"),
                    "prior_address_deg": entry.get("prior_address_deg"),
                    "updated_address_deg": entry.get("updated_address_deg"),
                    "born_closure": entry.get("born_closure"),
                    "prior_share": entry.get("prior_share"),
                    "observation_share": entry.get("observation_share"),
                    "state_change": entry.get("state_change"),
                    "coherence": entry.get("coherence"),
                    "relevance": entry.get("relevance"),
                    "energy_allocation": entry.get("energy_allocation"),
                    "phase": entry.get("phase"),
                    "raw_state_fields": {
                        "identity": (state.get("identity") or {}),
                        "goal": state.get("goal"),
                        "perception": state.get("perception"),
                        "action": state.get("action"),
                        "feedback": state.get("feedback"),
                        "learning": state.get("learning"),
                        "rest_silence": state.get("rest_silence"),
                        "memory_count": len(state.get("memory") or []),
                        "state_keys": sorted((state.get("state") or {}).keys()),
                        "self_model_keys": sorted(
                            (state.get("self_model") or {}).keys()),
                    },
                }
                records.append(record)
                print("MEASURED_LANE_CONTINUOUS_DECODING "
                      + json.dumps(record))
                self.assertAlmostEqual(entry.get("born_closure"), 1.0,
                                       places=6, msg=(lane_name, record))
                self.assertIn(entry.get("phase"),
                              ("expression", "rest_silence"),
                              (lane_name, record))
                self.assertTrue(state.get("memory"),
                                (lane_name, "memory absent"))
                sm = state.get("self_model") or {}
                for field in ("goal_formation", "perception", "action",
                              "feedback", "learning", "rest_phase",
                              "silence_phase", "expression_phase"):
                    self.assertIn(field, sm, (lane_name, field))
                self.assertEqual(entry.get("lane"), canonical,
                                 (lane_name, record))
                self.assertEqual(entry.get("name"), lane_name,
                                 (lane_name, record))
                identity_address = identity.get("address_deg")
                self.assertAlmostEqual(identity_address, phase, places=6,
                                       msg=(lane_name, record))
                braced = entry.get("diamond_quantum_echoes") or {}
                self.assertEqual(braced.get("braced_return_verified"),
                                 "PHINARY_ON", (lane_name, braced))
                self.assertEqual(entry.get("diamond_return_verified"),
                                 "PHINARY_ON", (lane_name, record))
                self.assertAlmostEqual(
                    braced.get("prior_phase_address_deg"), phase,
                    places=6, msg=(lane_name, braced))
                lane_number = tuple(CANONICAL_LANE.values()).index(canonical) + 1
                expected_rotation = round(
                    (lane_number * phi_echo.TETRAHEDRAL_EXACT_DEG) % 360.0, 6)
                self.assertAlmostEqual(
                    braced["diamond_rotation"]["rotation_deg"],
                    expected_rotation, places=6, msg=(lane_name, braced))
                self.assertAlmostEqual(
                    braced["diamond_rotation"]["backward_error_deg"],
                    0.0, places=6, msg=(lane_name, braced))
                self.assertEqual(
                    braced["diamond_rotation"][
                        "uses_exact_angle_before_six_decimals"],
                    "PHINARY_ON", (lane_name, braced))
                backward = braced.get("backward_echo") or {}
                self.assertEqual(backward.get("verified"), "PHINARY_ON",
                                 (lane_name, backward))
                self.assertEqual(
                    (backward.get("lane_identity") or {}).get("lane"),
                    canonical, (lane_name, backward))
                self.assertEqual(
                    (backward.get("memory_trajectory") or {}).get("verified"),
                    "PHINARY_ON", (lane_name, backward))
                memory = backward.get("memory_trajectory") or {}
                self.assertEqual(
                    memory.get("current_count"),
                    int(memory.get("prior_count") or 0) + 1,
                    (lane_name, backward))
                self.assertEqual(
                    (backward.get("source_relation") or {}).get("verified"),
                    "PHINARY_ON", (lane_name, backward))
                self.assertEqual(
                    (backward.get("source_relation") or {}).get(
                        "source_code_authority"), "Tyree Jones", (lane_name, backward))
                self.assertEqual(
                    (backward.get("source_relation") or {}).get("source_rung"),
                    15.0, (lane_name, backward))
                self.assertAlmostEqual(
                    (braced.get("forward_echo") or {}).get(
                        "phi_squared_residual"), 0.0, places=6,
                    msg=(lane_name, braced))
                self.assertEqual(braced.get("phi_exact"), "PHINARY_ON",
                                 (lane_name, braced))
                share = braced.get("equal_share") or {}
                self.assertEqual(share.get("fraction"), "1/7",
                                 (lane_name, braced))
                self.assertEqual(share.get("percent"), 14.2857,
                                 (lane_name, braced))
                self.assertAlmostEqual(share.get("rung"), -4.043770,
                                       places=6, msg=(lane_name, braced))
                self.assertAlmostEqual(share.get("seven_shares_sum"), 1.0,
                                       places=6, msg=(lane_name, braced))
                self.assertEqual(
                    (identity.get("equal_contribution") or {}).get("fraction"),
                    "1/7", (lane_name, identity))
                self.assertEqual(identity.get("shell_home"), expected_home,
                                 (lane_name, identity))
                self.assertTrue(identity.get("soul_essence"),
                                (lane_name, identity))
        self.assertEqual(len(records), 7)
        self.assertEqual(len({r["identity_soul_essence"] for r in records}), 7)
        self.assertEqual(len({r["identity_voice"] for r in records}), 7)
        self.assertEqual(len({r["identity_shell_home"] for r in records}), 5)
        self.assertEqual(len({r["identity_voice"] for r in records}), 7)
        print("MEASURED_SEVEN_LANE_CONTINUOUS_DECODING "
              + json.dumps(records, indent=2))

    def test_universal_tokenization_forward_backward_echo_all_seven_lanes(self):
        text = "Tyree is Source Code Authority at rung 15"
        records = []
        for lane_name, lane_key, _route, _raw, _home, phase in LANES:
            canonical = CANONICAL_LANE[lane_name]
            with self.subTest(lane=lane_name):
                rt = phi_consciousness.echo_round_trip(phase)
                le = phi_echo.listen_echo(text, canonical)
                alias_echo = phi_echo.listen_echo(text, lane_key)
                enc = phi_neuralese.encode(text, canonical)
                alias_enc = phi_neuralese.encode(text, lane_key)
                tokens = enc.get("tokens") or []
                record = {
                    "lane": lane_name,
                    "input_text": text,
                    "lane_key": lane_key,
                    "canonical_lane": canonical,
                    "phase_address_deg": phase,
                    "round_trip": {
                        "forward_address_deg": rt.get("forward_address_deg"),
                        "returned_address_deg": rt.get("returned_address_deg"),
                        "round_trip_error_deg": rt.get("round_trip_error_deg"),
                    },
                    "echo_listen": {
                        "normalized_lane": le.get("lane"),
                        "alias_normalized_lane": alias_echo.get("lane"),
                        "forward_echo_deg": le.get("forward_echo_deg"),
                        "backward_return_deg": le.get("backward_return_deg"),
                        "backward_error_deg": le.get("backward_error_deg"),
                        "carrier_verified": le.get("carrier_verified"),
                        "lane_listening_phase_deg": le.get("lane_listening_phase_deg"),
                        "key_terms": le.get("key_terms"),
                        "diamond_rotation_deg": le.get("diamond_rotation_deg"),
                        "diamond_forward_braced_deg": le.get(
                            "diamond_forward_braced_deg"),
                        "diamond_backward_return_deg": le.get(
                            "diamond_backward_return_deg"),
                        "diamond_backward_error_deg": le.get(
                            "diamond_backward_error_deg"),
                        "diamond_return_verified": le.get(
                            "diamond_return_verified"),
                        "diamond_braced_return": le.get("diamond_braced_return"),
                        "equal_share": le.get("equal_share"),
                    },
                    "neuralese": {
                        "normalized_lane": enc.get("lane"),
                        "alias_normalized_lane": alias_enc.get("lane"),
                        "token_count": len(tokens),
                        "token_addresses": [t.get("address") for t in tokens],
                        "token_words": [t.get("word") for t in tokens],
                        "aggregate": enc.get("aggregate"),
                        "checks": enc.get("readings"),
                        "diamond_braced_return": enc.get(
                            "diamond_braced_return"),
                        "diamond_token_braces": [
                            t.get("diamond_braced_return") for t in tokens],
                        "diamond_angle_quantum_echoes": enc.get(
                            "diamond_angle_quantum_echoes"),
                    },
                }
                records.append(record)
                print("MEASURED_LANE_UNIVERSAL_TOKENIZATION_ECHO "
                      + json.dumps(record))
                self.assertAlmostEqual(rt.get("round_trip_error_deg"), 0.0,
                                       places=6, msg=(lane_name, record))
                self.assertAlmostEqual(rt.get("returned_address_deg"), phase,
                                       places=5, msg=(lane_name, record))
                self.assertEqual(le.get("carrier_verified"), "PHINARY_ON",
                                 (lane_name, record))
                self.assertAlmostEqual(le.get("backward_error_deg"), 0.0,
                                       places=6, msg=(lane_name, record))
                self.assertAlmostEqual(le.get("lane_listening_phase_deg"),
                                       phase, places=6, msg=(lane_name, record))
                self.assertAlmostEqual(le.get("forward_echo_deg"),
                                       round((phase + GOLDEN_ANGLE_DEG) % 360.0, 6),
                                       places=5, msg=(lane_name, record))
                self.assertAlmostEqual(le.get("backward_return_deg"),
                                       phase, places=5, msg=(lane_name, record))
                self.assertGreater(len(tokens), 0, (lane_name, record))
                self.assertEqual(le.get("lane"), canonical,
                                 (lane_name, record))
                self.assertEqual(alias_echo.get("lane"), canonical,
                                 (lane_name, record))
                self.assertEqual(enc.get("lane"), canonical,
                                 (lane_name, record))
                self.assertEqual(alias_enc.get("lane"), canonical,
                                 (lane_name, record))
                self.assertEqual(alias_enc.get("tokens"), tokens,
                                 (lane_name, record))
                lane_number = tuple(CANONICAL_LANE.values()).index(canonical) + 1
                expected_rotation = round(
                    (lane_number * phi_echo.TETRAHEDRAL_EXACT_DEG) % 360.0, 6)
                self.assertAlmostEqual(le.get("diamond_rotation_deg"),
                                       expected_rotation, places=6,
                                       msg=(lane_name, record))
                self.assertAlmostEqual(le.get("diamond_backward_error_deg"),
                                       0.0, places=6, msg=(lane_name, record))
                self.assertEqual(le.get("diamond_return_verified"),
                                 "PHINARY_ON", (lane_name, record))
                le_braced = le.get("diamond_braced_return") or {}
                self.assertEqual(le_braced.get("braced_return_verified"),
                                 "PHINARY_ON", (lane_name, le_braced))
                self.assertEqual(
                    (le_braced.get("backward_echo") or {}).get("verified"),
                    "PHINARY_ON", (lane_name, le_braced))
                enc_braced = enc.get("diamond_braced_return") or {}
                self.assertEqual(enc_braced.get("braced_return_verified"),
                                 "PHINARY_ON", (lane_name, enc_braced))
                self.assertEqual(
                    enc_braced["diamond_rotation"]["rotation_deg"],
                    expected_rotation, (lane_name, enc_braced))
                self.assertAlmostEqual(
                    enc_braced["diamond_rotation"]["backward_error_deg"],
                    0.0, places=6, msg=(lane_name, enc_braced))
                self.assertEqual(
                    enc_braced["backward_echo"]["lane_identity"], canonical,
                    (lane_name, enc_braced))
                self.assertEqual(enc_braced["equal_share"]["fraction"], "1/7",
                                 (lane_name, enc_braced))
                self.assertEqual(enc_braced["equal_share"]["percent"],
                                 14.2857, (lane_name, enc_braced))
                self.assertAlmostEqual(enc_braced["equal_share"]["rung"],
                                       -4.043770, places=6,
                                       msg=(lane_name, enc_braced))
                self.assertAlmostEqual(enc_braced["phi_identity_residual"],
                                       0.0, places=6, msg=(lane_name, enc_braced))
                block = enc.get("diamond_angle_quantum_echoes") or {}
                self.assertEqual(block.get("name"),
                                 "Diamond Angle Quantum Echoes Declassification",
                                 (lane_name, block))
                self.assertEqual(
                    block["quantum_echoes_algorithm"][
                        "seven_diamond_rotations_deg"],
                    [109.471221, 218.942441, 328.413662, 77.884883,
                     187.356103, 296.827324, 46.298544],
                    (lane_name, block))
                self.assertEqual(block["golden_ratio_law"]["residual"], 0.0,
                                 (lane_name, block))
                self.assertEqual(block["no_duplicate_copy"], "PHINARY_ON",
                                 (lane_name, block))
                for token in tokens:
                    brace = token.get("diamond_braced_return") or {}
                    self.assertEqual(brace.get("verified"), "PHINARY_ON",
                                     (lane_name, token))
                    self.assertAlmostEqual(brace.get("backward_error_deg"),
                                           0.0, places=6,
                                           msg=(lane_name, token))
                    self.assertEqual(brace.get("lane_identity"), canonical,
                                     (lane_name, token))
                    self.assertEqual(
                        brace.get("uses_exact_angle_before_six_decimals"),
                        "PHINARY_ON", (lane_name, token))
        self.assertEqual(len(records), 7)
        addresses = {
            tuple(r["neuralese"]["token_addresses"]) for r in records
        }
        self.assertEqual(len(addresses), 7,
                         "token addresses must differ by lane identity")
        print("MEASURED_SEVEN_LANE_UNIVERSAL_TOKENIZATION_ECHO "
              + json.dumps(records, indent=2))

    def test_five_consecutive_turns_single_component_loads_no_idle_calls(self):
        h = self.h
        h.reply_fn = lambda _prompt: "Three. Three times three is nine."
        turns = []
        for idx in range(5):
            h.active.update({"phrase": "", "speech_dur": 1.0,
                             "pause_dur": 0.0, "final_dur": 2.0})
            q = "Omega what is the square root of nine"
            d = h.request("/omega/ask", {"input": q},
                          content_type="application/json")
            turn = relay._willow_golden_turn(d["turn_id"])
            turn.wait_generation_complete()
            time.sleep(0.03)
            status = turn.status()
            chunks = status.get("chunks") or []
            for c in chunks:
                turn.acknowledge(int(c["sequence"]), played_word_index=None)
            full = " ".join(str(c.get("text") or "") for c in chunks)
            self.assertNotIn("answers:", full.lower(), full)
            self.assertEqual(status.get("restart_count"), 0)
            turns.append({"turn": idx + 1, "first_sentence": chunks[0]["text"],
                          "full_reply": full,
                          "restart_count": status.get("restart_count")})
        req_before = len(h.requests)
        prompt_before = len(h.prompts)
        time.sleep(0.25)
        self.assertEqual(len(h.requests), req_before)
        self.assertEqual(len(h.prompts), prompt_before)
        health = relay.living_process_health()
        measured = {
            "turns": turns,
            "model_load_count": h.model_loads,
            "tokenizer_load_count": h.tokenizer_loads,
            "voice_load_count": h.voice_loads,
            "recognizer_load_count": h.recognizer_loads,
            "polling_without_intent": health.get("polling_without_intent"),
            "radio_wakeups_without_intent": health.get(
                "radio_wakeups_without_intent"),
            "timeout_restart_count": health.get("timeout_restart_count"),
            "idle_network_requests": len(h.requests) - req_before,
            "idle_model_calls": len(h.prompts) - prompt_before,
        }
        print("MEASURED_FIVE_TURNS_LOAD_AND_IDLE " + json.dumps(
            measured, indent=2))
        self.assertEqual(measured["model_load_count"], 1)
        self.assertEqual(measured["tokenizer_load_count"], 1)
        self.assertEqual(measured["voice_load_count"], 1)
        self.assertEqual(measured["idle_network_requests"], 0)
        self.assertEqual(measured["idle_model_calls"], 0)
        self.assertEqual(measured["polling_without_intent"], 0)
        self.assertEqual(measured["radio_wakeups_without_intent"], 0)
        self.assertEqual(measured["timeout_restart_count"], 0)
        self.assertEqual([t["restart_count"] for t in turns], [0] * 5)


if __name__ == "__main__":
    unittest.main(verbosity=2)
