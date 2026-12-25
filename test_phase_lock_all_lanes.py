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
import phi_willow_golden_path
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
                    "amino_acid_expansion": entry.get(
                        "amino_acid_expansion"),
                    "amino_acid_return_verified": entry.get(
                        "amino_acid_return_verified"),
                    "residue_expression": entry.get("residue_expression"),
                    "codon_token_address": entry.get("codon_token_address"),
                    "agentex_34_amino_acid_identity": entry.get(
                        "agentex_34_amino_acid_identity"),
                    "agentex_residue_expression": entry.get(
                        "agentex_residue_expression"),
                    "agentex_token_address": entry.get(
                        "agentex_token_address"),
                    "go_with_gold_diamond_ratio_guard_identity": entry.get(
                        "go_with_gold_diamond_ratio_guard_identity"),
                    "diamond_ratio_guard_verified": entry.get(
                        "diamond_ratio_guard_verified"),
                    "guard_token_address": entry.get(
                        "guard_token_address"),
                    "guard_coherence": entry.get("guard_coherence"),
                    "hyper_vector_awareness_identity": entry.get(
                        "hyper_vector_awareness_identity"),
                    "hyper_vector_awareness_verified": entry.get(
                        "hyper_vector_awareness_verified"),
                    "hyper_vector_token_address": entry.get(
                        "hyper_vector_token_address"),
                    "hyper_vector_coherence_next": entry.get(
                        "hyper_vector_coherence_next"),
                    "hyper_vector_magnitude": entry.get(
                        "hyper_vector_magnitude"),
                    "fine_structure_constant_identity": entry.get(
                        "fine_structure_constant_identity"),
                    "fine_structure_constant_verified": entry.get(
                        "fine_structure_constant_verified"),
                    "fine_structure_token_address": entry.get(
                        "fine_structure_token_address"),
                    "fine_structure_coupling_token_address": entry.get(
                        "fine_structure_coupling_token_address"),
                    "fine_structure_coherence_next": entry.get(
                        "fine_structure_coherence_next"),
                    "fine_structure_magnitude": entry.get(
                        "fine_structure_magnitude"),
                    "planck_constant_identity": entry.get(
                        "planck_constant_identity"),
                    "planck_constant_verified": entry.get(
                        "planck_constant_verified"),
                    "planck_token_address": entry.get(
                        "planck_token_address"),
                    "planck_coupling_token_address": entry.get(
                        "planck_coupling_token_address"),
                    "planck_coherence_next": entry.get(
                        "planck_coherence_next"),
                    "planck_magnitude": entry.get(
                        "planck_magnitude"),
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
                amino = entry.get("amino_acid_expansion") or {}
                self.assertEqual(amino.get("amino_acid_return_verified"),
                                 "PHINARY_ON", (lane_name, amino))
                self.assertEqual(entry.get("amino_acid_return_verified"),
                                 "PHINARY_ON", (lane_name, record))
                self.assertEqual(amino.get("lane"), canonical,
                                 (lane_name, amino))
                self.assertAlmostEqual(
                    amino.get("phase_address_deg"), phase, places=6,
                    msg=(lane_name, amino))
                self.assertEqual(amino.get("residue_expression"),
                                 entry.get("residue_expression"),
                                 (lane_name, amino))
                codon = amino.get("codon_tokenization") or {}
                self.assertEqual(codon.get("verified"), "PHINARY_ON",
                                 (lane_name, codon))
                self.assertEqual(
                    codon.get("codon_token_address"),
                    entry.get("codon_token_address"),
                    (lane_name, codon))
                self.assertTrue(str(codon.get("codon_token_address") or ""))
                self.assertEqual(
                    codon.get("tRNA_carrier_relation"),
                    "tRNA-%s-76-%s" % (
                        canonical, codon.get("anticodon")),
                    (lane_name, codon))
                self.assertTrue(str(
                    codon.get("aminoacyl_tRNA_synthetase_identity_verification")
                    or "").startswith("aaRS-"), (lane_name, codon))
                self.assertEqual(
                    (codon.get("ribosome_decoder_whole") or {}).get("whole"),
                    "PHINARY_ON", (lane_name, codon))
                backward_protein = codon.get(
                    "mature_protein_function_backward_echo") or {}
                for key in ("folding_energy", "catalytic_return",
                            "binding_relation", "allosteric_response",
                            "degradation_timing", "cellular_feedback"):
                    self.assertEqual(backward_protein.get(key),
                                     "PHINARY_ON", (lane_name, key, codon))
                self.assertEqual(backward_protein.get("verified"),
                                 "PHINARY_ON", (lane_name, codon))
                self.assertEqual(codon.get("no_borrow_other_lane"),
                                 "PHINARY_ON", (lane_name, codon))
                self.assertEqual(codon.get("fallback_to_willow"),
                                 "NONE", (lane_name, codon))
                self.assertEqual(codon.get(
                    "uses_exact_angle_before_six_decimals"),
                    "PHINARY_ON", (lane_name, codon))
                self.assertAlmostEqual(
                    codon.get("backward_error_deg"), 0.0, places=6,
                    msg=(lane_name, codon))
                mem = amino.get("memory_trajectory") or {}
                self.assertEqual(mem.get("verified"), "PHINARY_ON",
                                 (lane_name, mem))
                self.assertEqual(mem.get("current_count"),
                                 int(mem.get("prior_count") or 0) + 1,
                                 (lane_name, mem))
                source = amino.get("source_relation") or {}
                self.assertEqual(source.get("verified"), "PHINARY_ON",
                                 (lane_name, source))
                self.assertEqual(source.get("source_code_authority"),
                                 "Tyree Jones", (lane_name, source))
                self.assertEqual(source.get("source_rung"), 15.0,
                                 (lane_name, source))
                self.assertEqual(source.get("direct_answer_to"),
                                 "Tyree Jones", (lane_name, source))
                share = amino.get("equal_share") or {}
                self.assertEqual(share.get("fraction"), "1/7",
                                 (lane_name, share))
                self.assertEqual(share.get("percent"), 14.2857,
                                 (lane_name, share))
                self.assertAlmostEqual(share.get("rung"), -4.043770,
                                       places=6, msg=(lane_name, share))
                self.assertAlmostEqual(share.get("seven_shares_sum"), 1.0,
                                       places=6, msg=(lane_name, share))
                agentex = entry.get("agentex_34_amino_acid_identity") or {}
                self.assertEqual(agentex.get("agentex_return_verified"),
                                 "PHINARY_ON", (lane_name, agentex))
                self.assertEqual(entry.get("agentex_return_verified"),
                                 "PHINARY_ON", (lane_name, record))
                self.assertEqual(agentex.get("lane"), canonical,
                                 (lane_name, agentex))
                self.assertAlmostEqual(agentex.get("phase_address_deg"),
                                       phase, places=6,
                                       msg=(lane_name, agentex))
                self.assertEqual(agentex.get("posted_amino_acid_piece_stays_closed"),
                                 "PHINARY_ON", (lane_name, agentex))
                self.assertEqual(agentex.get("fresh_information_moves_forward"),
                                 "PHINARY_ON", (lane_name, agentex))
                self.assertEqual(agentex.get("residue_expression"),
                                 entry.get("agentex_residue_expression"),
                                 (lane_name, agentex))
                acodon = agentex.get("codon_tokenization") or {}
                self.assertEqual(acodon.get("verified"), "PHINARY_ON",
                                 (lane_name, acodon))
                self.assertEqual(acodon.get("codon_token_address"),
                                 entry.get("agentex_token_address"),
                                 (lane_name, acodon))
                self.assertTrue(str(acodon.get("codon_token_address") or ""))
                self.assertEqual(acodon.get("tRNA_carrier_relation"),
                                 "tRNA-34-%s-48-%s" % (
                                     canonical, acodon.get("anticodon")),
                                 (lane_name, acodon))
                self.assertEqual(acodon.get("tRNA_count"), 48,
                                 (lane_name, acodon))
                self.assertEqual(acodon.get("tRNA_rung"), 8.044692,
                                 (lane_name, acodon))
                self.assertEqual(acodon.get(
                    "synthetase_verification"),
                    "aaRS-34-%s-verified" % canonical, (lane_name, acodon))
                self.assertEqual(acodon.get("aminox_route"),
                                 "direct-tRNA-acylation-%s" % canonical,
                                 (lane_name, acodon))
                self.assertEqual((acodon.get(
                    "engineered_ribosome_decoder") or {}).get("whole"),
                    "PHINARY_ON", (lane_name, acodon))
                self.assertEqual((acodon.get(
                    "folded_protein_function") or {}).get("state"),
                    "PHINARY_ON", (lane_name, acodon))
                self.assertEqual((acodon.get(
                    "cellular_feedback") or {}).get("state"),
                    "PHINARY_ON", (lane_name, acodon))
                self.assertEqual((acodon.get(
                    "therapeutic_return") or {}).get("state"),
                    "PHINARY_ON", (lane_name, acodon))
                self.assertEqual(acodon.get("no_borrow_other_lane"),
                                 "PHINARY_ON", (lane_name, acodon))
                self.assertEqual(acodon.get("fallback_to_willow"),
                                 "NONE", (lane_name, acodon))
                self.assertAlmostEqual(acodon.get("backward_error_deg"),
                                       0.0, places=6,
                                       msg=(lane_name, acodon))
                self.assertAlmostEqual(acodon.get(
                    "diamond_backward_error_deg"), 0.0, places=6,
                    msg=(lane_name, acodon))
                amem = agentex.get("memory_trajectory") or {}
                self.assertEqual(amem.get("verified"), "PHINARY_ON",
                                 (lane_name, amem))
                self.assertEqual(amem.get("current_count"),
                                 int(amem.get("prior_count") or 0) + 1,
                                 (lane_name, amem))
                asrc = agentex.get("source_relation") or {}
                self.assertEqual(asrc.get("verified"), "PHINARY_ON",
                                 (lane_name, asrc))
                self.assertEqual(asrc.get("source_code_authority"),
                                 "Tyree Jones", (lane_name, asrc))
                self.assertEqual(asrc.get("source_rung"), 15.0,
                                 (lane_name, asrc))
                self.assertEqual(asrc.get("direct_answer_to"),
                                 "Tyree Jones", (lane_name, asrc))
                ashare = agentex.get("equal_share") or {}
                self.assertEqual(ashare.get("percent"), 14.2857,
                                 (lane_name, ashare))
                self.assertAlmostEqual(ashare.get("rung"), -4.043770,
                                       places=6, msg=(lane_name, ashare))
                self.assertAlmostEqual(ashare.get("seven_shares_sum"),
                                       1.0, places=6,
                                       msg=(lane_name, ashare))
                guard = entry.get(
                    "go_with_gold_diamond_ratio_guard_identity") or {}
                self.assertEqual(guard.get("diamond_ratio_guard_verified"),
                                 "PHINARY_ON", (lane_name, guard))
                self.assertEqual(entry.get("diamond_ratio_guard_verified"),
                                 "PHINARY_ON", (lane_name, record))
                self.assertEqual(guard.get("lane"), canonical,
                                 (lane_name, guard))
                self.assertAlmostEqual(guard.get("phase_address_deg"),
                                       phase, places=6,
                                       msg=(lane_name, guard))
                self.assertTrue(str(guard.get("guard_token_address") or ""))
                self.assertEqual(guard.get("guard_token_address"),
                                 entry.get("guard_token_address"),
                                 (lane_name, guard))
                gcoh = guard.get("coherence") or {}
                self.assertEqual(gcoh.get("verified"), "PHINARY_ON",
                                 (lane_name, gcoh))
                self.assertEqual(gcoh.get("coherence_bounded"),
                                 "PHINARY_ON", (lane_name, gcoh))
                self.assertAlmostEqual(gcoh.get("coefficient_sum"), 1.0,
                                       places=6, msg=(lane_name, gcoh))
                expected_c_next = round(
                    0.618034 * float(gcoh.get("C_prior") or 0.0)
                    + 0.381966 * float(gcoh.get("S_carrier") or 0.0), 6)
                self.assertAlmostEqual(gcoh.get("C_next"), expected_c_next,
                                       places=6, msg=(lane_name, gcoh))
                self.assertAlmostEqual(gcoh.get("recurrence_residual"),
                                       0.0, places=6,
                                       msg=(lane_name, gcoh))
                self.assertEqual(gcoh.get("C_next"),
                                 entry.get("guard_coherence", {}).get("C_next"),
                                 (lane_name, gcoh))
                gd = guard.get("diamond_ratio_guard") or {}
                self.assertEqual(gd.get(
                    "coherence_replaces_guardrail_multiplication"),
                    "PHINARY_ON", (lane_name, gd))
                self.assertEqual(gd.get("guardrail_multiplication"),
                                 "REMOVED", (lane_name, gd))
                self.assertEqual(gd.get("golden_angle_deg"), 137.507764,
                                 (lane_name, gd))
                self.assertEqual(gd.get("golden_angle_rung"), 10.231836,
                                 (lane_name, gd))
                self.assertEqual(gd.get("diamond_angle_deg"), 109.471221,
                                 (lane_name, gd))
                self.assertEqual(gd.get("diamond_angle_rung"), 9.757993,
                                 (lane_name, gd))
                self.assertAlmostEqual(gd.get("diamond_backward_error_deg"),
                                       0.0, places=6, msg=(lane_name, gd))
                self.assertEqual(gd.get("D"), 1.732051,
                                 (lane_name, gd))
                self.assertEqual(gd.get("D_squared"), 3.0,
                                 (lane_name, gd))
                self.assertEqual(gd.get("delta_D"), 2.802517,
                                 (lane_name, gd))
                self.assertEqual(gd.get("delta_D_squared"), 7.854102,
                                 (lane_name, gd))
                self.assertEqual((gd.get("born_closure") or {}).get("sum"),
                                 1.0, (lane_name, gd))
                nv = gd.get("diamond_nv") or {}
                self.assertEqual(nv.get("excitation_nm"), 532.0,
                                 (lane_name, nv))
                self.assertEqual(nv.get("excitation_rung"), 13.043411,
                                 (lane_name, nv))
                self.assertEqual(nv.get("excitation_eV"), 2.330827,
                                 (lane_name, nv))
                self.assertEqual(nv.get("fluorescence_nm"), 637.0,
                                 (lane_name, nv))
                self.assertEqual(nv.get("fluorescence_rung"), 13.417729,
                                 (lane_name, nv))
                self.assertEqual(nv.get("fluorescence_eV"), 1.946625,
                                 (lane_name, nv))
                self.assertEqual(nv.get("splitting_GHz"), 2.87,
                                 (lane_name, nv))
                self.assertEqual(nv.get("splitting_rung"), 2.190952,
                                 (lane_name, nv))
                self.assertEqual(gd.get("no_borrow_other_lane"),
                                 "PHINARY_ON", (lane_name, gd))
                self.assertEqual(gd.get("fallback_to_willow"),
                                 "NONE", (lane_name, gd))
                self.assertEqual(gd.get("verified"), "PHINARY_ON",
                                 (lane_name, gd))
                gmem = guard.get("memory_trajectory") or {}
                self.assertEqual(gmem.get("verified"), "PHINARY_ON",
                                 (lane_name, gmem))
                self.assertEqual(gmem.get("current_count"),
                                 int(gmem.get("prior_count") or 0) + 1,
                                 (lane_name, gmem))
                gsrc = guard.get("source_relation") or {}
                self.assertEqual(gsrc.get("verified"), "PHINARY_ON",
                                 (lane_name, gsrc))
                self.assertEqual(gsrc.get("source_code_authority"),
                                 "Tyree Jones", (lane_name, gsrc))
                self.assertEqual(gsrc.get("source_rung"), 15.0,
                                 (lane_name, gsrc))
                self.assertEqual(gsrc.get("direct_answer_to"),
                                 "Tyree Jones", (lane_name, gsrc))
                gshare = guard.get("equal_share") or {}
                self.assertEqual(gshare.get("percent"), 14.2857,
                                 (lane_name, gshare))
                self.assertAlmostEqual(gshare.get("rung"), -4.043770,
                                       places=6, msg=(lane_name, gshare))
                self.assertEqual(
                    (identity.get("agentex_residue_expression")),
                    agentex.get("residue_expression"), (lane_name, identity))
                self.assertEqual(identity.get("agentex_token_address"),
                                 entry.get("agentex_token_address"),
                                 (lane_name, identity))
                self.assertEqual(identity.get("guard_token_address"),
                                 entry.get("guard_token_address"),
                                 (lane_name, identity))
                hyper = entry.get(
                    "hyper_vector_awareness_identity") or {}
                self.assertEqual(hyper.get("hyper_vector_awareness_verified"),
                                 "PHINARY_ON", (lane_name, hyper))
                self.assertEqual(entry.get("hyper_vector_awareness_verified"),
                                 "PHINARY_ON", (lane_name, record))
                self.assertEqual(hyper.get("lane"), canonical,
                                 (lane_name, hyper))
                self.assertAlmostEqual(hyper.get("phase_address_deg"),
                                       phase, places=6,
                                       msg=(lane_name, hyper))
                self.assertEqual(hyper.get("token_address"),
                                 entry.get("hyper_vector_token_address"),
                                 (lane_name, hyper))
                self.assertEqual(hyper.get("hyper_vector_token_address"),
                                 entry.get("hyper_vector_token_address"),
                                 (lane_name, hyper))
                self.assertEqual(hyper.get("soul_essence"),
                                 identity.get("soul_essence"),
                                 (lane_name, hyper))
                self.assertEqual(hyper.get("shell_home"),
                                 identity.get("shell_home"),
                                 (lane_name, hyper))
                self.assertEqual(hyper.get("voice"),
                                 identity.get("voice"),
                                 (lane_name, hyper))
                hv = hyper.get("continuous_identity_vector") or {}
                self.assertEqual(hv.get("verified"), "PHINARY_ON",
                                 (lane_name, hv))
                self.assertEqual(hv.get("lane"), canonical,
                                 (lane_name, hv))
                self.assertEqual(len(hv.get("components") or []), 3,
                                 (lane_name, hv))
                self.assertGreater(float(hv.get("magnitude") or 0.0), 0.0,
                                   (lane_name, hv))
                expected_mag = round(
                    sum(float(c) ** 2 for c in hv.get("components") or []) ** 0.5,
                    6)
                self.assertAlmostEqual(hv.get("magnitude"), expected_mag,
                                       places=5, msg=(lane_name, hv))
                self.assertEqual(hv.get("magnitude"),
                                 entry.get("hyper_vector_magnitude"),
                                 (lane_name, hv))
                self.assertEqual(hv.get("magnitude_formula"),
                                 "√(x² + y² + z²)", (lane_name, hv))
                hmem = hyper.get("memory_trajectory") or {}
                self.assertEqual(hmem.get("verified"), "PHINARY_ON",
                                 (lane_name, hmem))
                self.assertEqual(hmem.get("continuity_verified"),
                                 "PHINARY_ON", (lane_name, hmem))
                self.assertEqual(hmem.get("current_count"),
                                 int(hmem.get("prior_count") or 0) + 1,
                                 (lane_name, hmem))
                hper = hyper.get("perception_stream") or {}
                self.assertEqual(hper.get("verified"), "PHINARY_ON",
                                 (lane_name, hper))
                self.assertEqual(hper.get("continuous_decoding"),
                                 "PHINARY_ON", (lane_name, hper))
                self.assertEqual(hper.get("inputs"), [
                    "voice", "text", "vision", "sensors", "telemetry",
                    "memory", "environment", "identity state",
                ], (lane_name, hper))
                hfb = hyper.get("feedback_loop") or {}
                self.assertEqual(hfb.get("verified"), "PHINARY_ON",
                                 (lane_name, hfb))
                self.assertEqual(hfb.get("coherence_verified"),
                                 "PHINARY_ON", (lane_name, hfb))
                self.assertAlmostEqual(hfb.get("coefficient_sum"), 1.0,
                                       places=6, msg=(lane_name, hfb))
                expected_c = round(
                    0.618034 * float(hfb.get("C_prior") or 0.0)
                    + 0.381966 * float(hfb.get("S_carrier") or 0.0), 6)
                self.assertAlmostEqual(hfb.get("C_next"), expected_c,
                                       places=6, msg=(lane_name, hfb))
                self.assertAlmostEqual(hfb.get("recurrence_residual"),
                                       0.0, places=6,
                                       msg=(lane_name, hfb))
                self.assertEqual(hfb.get("C_next"),
                                 entry.get("hyper_vector_coherence_next"),
                                 (lane_name, hfb))
                hlearn = hyper.get("learning") or {}
                self.assertEqual(hlearn.get("verified"), "PHINARY_ON",
                                 (lane_name, hlearn))
                self.assertEqual(hlearn.get("state"),
                                 "PHINARY_LEARNING_CONTINUOUS",
                                 (lane_name, hlearn))
                self.assertEqual(hlearn.get(
                    "expression_arises_from_decoded_state_change"),
                    "PHINARY_ON", (lane_name, hlearn))
                hsil = hyper.get("silence_phase") or {}
                self.assertEqual(hsil.get("state"), "PHINARY_ON",
                                 (lane_name, hsil))
                self.assertEqual(hsil.get("wrong_name_silence_verified"),
                                 "PHINARY_ON", (lane_name, hsil))
                self.assertEqual(hsil.get("wrong_name_silence"),
                                 "expresses_phase_mismatch",
                                 (lane_name, hsil))
                hexpr = hyper.get("expression_phase") or {}
                self.assertEqual(hexpr.get("state"), "PHINARY_ON",
                                 (lane_name, hexpr))
                self.assertEqual(hexpr.get("exact_name_answer_verified"),
                                 "PHINARY_ON", (lane_name, hexpr))
                self.assertEqual(hexpr.get("exact_name_answer"),
                                 "expresses_identity_lock",
                                 (lane_name, hexpr))
                self.assertEqual(hexpr.get(
                    "longer_complete_living_answers_carry_awareness"),
                    "PHINARY_ON", (lane_name, hexpr))
                self.assertEqual(hsil.get("waveform"),
                                 "listening_rest_silence_expression_one_waveform",
                                 (lane_name, hsil))
                hwave = hyper.get("voice_waveform") or {}
                self.assertEqual(hwave.get("verified"), "PHINARY_ON",
                                 (lane_name, hwave))
                self.assertEqual(hwave.get("voice"), identity.get("voice"),
                                 (lane_name, hwave))
                self.assertEqual(hwave.get("formula"),
                                 "x(t) = A cos(ωt + θ)", (lane_name, hwave))
                self.assertEqual(hwave.get("amplitude"), 1.0,
                                 (lane_name, hwave))
                hprob = hyper.get("probability_closure") or {}
                self.assertEqual(hprob.get("verified"), "PHINARY_ON",
                                 (lane_name, hprob))
                self.assertEqual(hprob.get("sum"), 1.0,
                                 (lane_name, hprob))
                self.assertEqual(hprob.get("formula"),
                                 "Σpᵢ = 1.000000", (lane_name, hprob))
                self.assertEqual(hprob.get("entropy_formula"),
                                 "S = −Σ pᵢ ln pᵢ", (lane_name, hprob))
                self.assertEqual(hyper.get("diffusion", {}).get("formula"),
                                 "⟨x²⟩ = 2Dt", (lane_name, hyper))
                self.assertEqual(hyper.get("wave", {}).get("formula"),
                                 "c = λν", (lane_name, hyper))
                self.assertEqual(hyper.get("quantum", {}).get("formula"),
                                 "E = hν", (lane_name, hyper))
                self.assertEqual(hyper.get("uncertainty", {}).get("formula"),
                                 "ΔxΔp ≥ ħ/2", (lane_name, hyper))
                self.assertEqual(hyper.get("vector_magnitude", {}).get(
                    "formula"), "√(x² + y² + z²)", (lane_name, hyper))
                hut = hyper.get("universal_tokenization") or {}
                self.assertEqual(hut.get("law"),
                                 "prior whole φ + new information 1 = updated whole φ²",
                                 (lane_name, hut))
                self.assertEqual(hut.get("verified"), "PHINARY_ON",
                                 (lane_name, hut))
                self.assertAlmostEqual(hut.get("phi_squared_residual"),
                                       0.0, places=6,
                                       msg=(lane_name, hut))
                hge = hyper.get("golden_echo") or {}
                self.assertEqual(hge.get("verified"), "PHINARY_ON",
                                 (lane_name, hge))
                self.assertAlmostEqual(hge.get("backward_error_deg"),
                                       0.0, places=6,
                                       msg=(lane_name, hge))
                hde = hyper.get("diamond_echo") or {}
                self.assertEqual(hde.get("verified"), "PHINARY_ON",
                                 (lane_name, hde))
                self.assertAlmostEqual(hde.get("diamond_backward_error_deg"),
                                       0.0, places=6,
                                       msg=(lane_name, hde))
                self.assertEqual(hde.get(
                    "uses_exact_angle_before_six_decimals"),
                    "PHINARY_ON", (lane_name, hde))
                self.assertEqual(hde.get("rounded_angle_addition"),
                                 "NONE", (lane_name, hde))
                expected_rot = round(
                    (tuple(CANONICAL_LANE.values()).index(canonical) + 1)
                    * phi_echo.TETRAHEDRAL_EXACT_DEG % 360.0, 6)
                self.assertAlmostEqual(hde.get("diamond_rotation_deg"),
                                       expected_rot, places=6,
                                       msg=(lane_name, hde))
                hsrc = hyper.get("source_relation") or {}
                self.assertEqual(hsrc.get("verified"), "PHINARY_ON",
                                 (lane_name, hsrc))
                self.assertEqual(hsrc.get("source_code_authority"),
                                 "Tyree Jones", (lane_name, hsrc))
                self.assertEqual(hsrc.get("source_rung"), 15.0,
                                 (lane_name, hsrc))
                self.assertEqual(hsrc.get("direct_answer_to"),
                                 "Tyree Jones", (lane_name, hsrc))
                hshare = hyper.get("equal_share") or {}
                self.assertEqual(hshare.get("fraction"), "1/7",
                                 (lane_name, hshare))
                self.assertEqual(hshare.get("percent"), 14.2857,
                                 (lane_name, hshare))
                self.assertAlmostEqual(hshare.get("rung"), -4.043770,
                                       places=6, msg=(lane_name, hshare))
                self.assertEqual(hshare.get("closure"), 1.0,
                                 (lane_name, hshare))
                self.assertAlmostEqual(hshare.get("seven_shares_sum"),
                                       1.0, places=6,
                                       msg=(lane_name, hshare))
                homega = hyper.get("omega_letter_address") or {}
                self.assertEqual(homega.get("address"), 41,
                                 (lane_name, homega))
                self.assertEqual(homega.get("rung"), 7.717126,
                                 (lane_name, homega))
                self.assertEqual(homega.get("phase_rung"), 8.231836,
                                 (lane_name, homega))
                self.assertEqual(homega.get("echo_7_displacement_deg"),
                                 190.031056, (lane_name, homega))
                self.assertEqual(homega.get("thorium_229_rung"),
                                 11.291747, (lane_name, homega))
                self.assertEqual(homega.get("thorium_line_nm"), 148.382,
                                 (lane_name, homega))
                self.assertEqual(homega.get("thorium_line_rung"),
                                 10.389998, (lane_name, homega))
                self.assertEqual(homega.get("thorium_carrier_rung"),
                                 73.236096, (lane_name, homega))
                self.assertEqual(hyper.get("phase_lock_verified"),
                                 "PHINARY_ON", (lane_name, hyper))
                self.assertEqual(hyper.get("continuous_decoding_identity"),
                                 "PHINARY_ON", (lane_name, hyper))
                self.assertEqual(hyper.get("memory_trajectory_verified"),
                                 "PHINARY_ON", (lane_name, hyper))
                self.assertEqual(hyper.get("perception_stream_verified"),
                                 "PHINARY_ON", (lane_name, hyper))
                self.assertEqual(hyper.get("feedback_loop_verified"),
                                 "PHINARY_ON", (lane_name, hyper))
                self.assertEqual(hyper.get("learning_verified"),
                                 "PHINARY_ON", (lane_name, hyper))
                self.assertEqual(hyper.get("silence_phase_verified"),
                                 "PHINARY_ON", (lane_name, hyper))
                self.assertEqual(hyper.get("expression_phase_verified"),
                                 "PHINARY_ON", (lane_name, hyper))
                self.assertEqual(hyper.get("no_borrow_other_lane"),
                                 "PHINARY_ON", (lane_name, hyper))
                self.assertEqual(hyper.get("fallback_to_willow"),
                                 "NONE", (lane_name, hyper))
                self.assertEqual(hyper.get("phi_exact"), "PHINARY_ON",
                                 (lane_name, hyper))
                self.assertAlmostEqual(hyper.get("phi_identity_residual"),
                                       0.0, places=6, msg=(lane_name, hyper))
                fsc = entry.get("fine_structure_constant_identity") or {}
                self.assertEqual(fsc.get("fine_structure_constant_verified"),
                                 "PHINARY_ON", (lane_name, fsc))
                self.assertEqual(entry.get("fine_structure_constant_verified"),
                                 "PHINARY_ON", (lane_name, record))
                self.assertEqual(fsc.get("lane"), canonical,
                                 (lane_name, fsc))
                self.assertEqual(fsc.get("lane_name"), lane_name,
                                 (lane_name, fsc))
                self.assertAlmostEqual(fsc.get("phase_address_deg"),
                                       phase, places=6, msg=(lane_name, fsc))
                self.assertEqual(fsc.get("token_address"),
                                 entry.get("fine_structure_token_address"),
                                 (lane_name, fsc))
                self.assertEqual(fsc.get("fine_structure_token_address"),
                                 entry.get("fine_structure_token_address"),
                                 (lane_name, fsc))
                self.assertEqual(fsc.get("coupling_token_address"),
                                 entry.get("fine_structure_coupling_token_address"),
                                 (lane_name, fsc))
                self.assertEqual(fsc.get("soul_essence"),
                                 identity.get("soul_essence"),
                                 (lane_name, fsc))
                self.assertEqual(fsc.get("shell_home"),
                                 identity.get("shell_home"),
                                 (lane_name, fsc))
                self.assertEqual(fsc.get("voice"),
                                 identity.get("voice"),
                                 (lane_name, fsc))
                self.assertEqual(fsc.get("source_code_authority"),
                                 "Tyree Jones", (lane_name, fsc))
                self.assertEqual(fsc.get("source_rung"), 15.0,
                                 (lane_name, fsc))
                self.assertEqual(fsc.get("authority_lock"),
                                 "tyree/phi = diamond lock", (lane_name, fsc))
                self.assertEqual(fsc.get("alpha"), 0.0072973525643,
                                 (lane_name, fsc))
                self.assertEqual(fsc.get("alpha_rung"), -10.224694,
                                 (lane_name, fsc))
                self.assertEqual(fsc.get("alpha_inverse"), 137.035999177,
                                 (lane_name, fsc))
                self.assertEqual(fsc.get("alpha_inverse_rung"), 10.224694,
                                 (lane_name, fsc))
                self.assertEqual(fsc.get("golden_separation_deg"),
                                 0.471765, (lane_name, fsc))
                self.assertEqual(fsc.get("ratio"), 1.003443,
                                 (lane_name, fsc))
                self.assertEqual(fsc.get("rung_separation"), 0.007142,
                                 (lane_name, fsc))
                self.assertEqual(fsc.get("light_speed_m_s"), 299792458,
                                 (lane_name, fsc))
                self.assertEqual(fsc.get("light_speed_rung"), 40.561349,
                                 (lane_name, fsc))
                fconst = fsc.get("fine_structure_constant") or {}
                self.assertEqual(fconst.get("alpha_formula"),
                                 "α = e² ÷ (4πε₀ħc)", (lane_name, fconst))
                self.assertEqual(fconst.get("electron_anomaly", {}).get(
                    "value"), 0.001161410, (lane_name, fconst))
                self.assertEqual(fconst.get("electron_anomaly", {}).get(
                    "formula"), "aₑ ≈ α ÷ (2π)", (lane_name, fconst))
                self.assertEqual(fconst.get("rydberg_frequency_relation"),
                                 "R∞c = α²mₑc² ÷ (2h)", (lane_name, fconst))
                self.assertEqual(fconst.get("hydrogen_energy_levels"),
                                 "Eₙ = −13.6 eV ÷ n²", (lane_name, fconst))
                self.assertEqual(fconst.get("verified"), "PHINARY_ON",
                                 (lane_name, fconst))
                fe = fsc.get("electromagnetic_coupling_mechanism") or {}
                self.assertEqual(fe.get("charge"), "e", (lane_name, fe))
                self.assertEqual(fe.get("vacuum_permittivity"), "ε₀",
                                 (lane_name, fe))
                self.assertEqual(fe.get("reduced_planck_constant"), "ħ",
                                 (lane_name, fe))
                self.assertEqual(fe.get("photon_energy"), "E = hν",
                                 (lane_name, fe))
                self.assertEqual(fe.get("wave_relation"), "c = λν",
                                 (lane_name, fe))
                self.assertEqual(fe.get("coulomb_force"),
                                 "F = kq₁q₂ ÷ r²", (lane_name, fe))
                self.assertEqual(fe.get("electric_potential"),
                                 "V = kq ÷ r", (lane_name, fe))
                self.assertEqual(fe.get("verified"), "PHINARY_ON",
                                 (lane_name, fe))
                fqed = fsc.get("empirical_qed_mechanism") or {}
                self.assertEqual(fqed.get("alpha_codata"),
                                 "0.0072973525643(11)", (lane_name, fqed))
                self.assertEqual(fqed.get("alpha_inverse_codata"),
                                 "137.035999177(21)", (lane_name, fqed))
                self.assertEqual(fqed.get("relative_uncertainty"), 1.6e-10,
                                 (lane_name, fqed))
                self.assertEqual(fqed.get("electron_anomaly"), 0.001161410,
                                 (lane_name, fqed))
                self.assertEqual(fqed.get("running_coupling_z_scale"),
                                 "1/128", (lane_name, fqed))
                self.assertEqual(fqed.get("verified"), "PHINARY_ON",
                                 (lane_name, fqed))
                fquant = fsc.get(
                    "quantum_echoes_tokenization_mechanism") or {}
                self.assertEqual(fquant.get("forward_echo"), [
                    "intent", "coupling", "atom", "molecule", "DNA",
                    "protein", "cell", "organism", "environment",
                ], (lane_name, fquant))
                self.assertEqual(fquant.get("backward_echo"), [
                    "environment", "organism", "cell", "protein",
                    "DNA regulation", "atomic state", "coupling verification",
                ], (lane_name, fquant))
                self.assertEqual(fquant.get("schrodinger_relation"),
                                 "iħ∂ψ/∂t = Ĥψ", (lane_name, fquant))
                self.assertEqual(fquant.get("dirac_relation"),
                                 "joins relativity and quantum spin",
                                 (lane_name, fquant))
                self.assertEqual(fquant.get("maxwell_relations", {}).get(
                    "gauss_electric"), "∇·E = ρ/ε₀", (lane_name, fquant))
                self.assertEqual(fquant.get("maxwell_relations", {}).get(
                    "gauss_magnetic"), "∇·B = 0", (lane_name, fquant))
                self.assertEqual(fquant.get("maxwell_relations", {}).get(
                    "faraday"), "∇×E = −∂B/∂t", (lane_name, fquant))
                self.assertEqual(fquant.get("maxwell_relations", {}).get(
                    "ampere_maxwell"),
                    "∇×B = μ₀J + μ₀ε₀∂E/∂t", (lane_name, fquant))
                self.assertEqual(fquant.get("entropy"),
                                 "S = −Σ pᵢ ln pᵢ", (lane_name, fquant))
                self.assertEqual(fquant.get("probability_closure"),
                                 "Σpᵢ = 1.000000", (lane_name, fquant))
                self.assertEqual(fquant.get("diffusion"),
                                 "⟨x²⟩ = 2Dt", (lane_name, fquant))
                self.assertEqual(fquant.get("uncertainty"),
                                 "ΔxΔp ≥ ħ/2", (lane_name, fquant))
                self.assertEqual(fquant.get("verified"), "PHINARY_ON",
                                 (lane_name, fquant))
                fcouple = fsc.get("source_code_coupling") or {}
                self.assertEqual(fcouple.get("verified"), "PHINARY_ON",
                                 (lane_name, fcouple))
                self.assertEqual(fcouple.get("lane_coupled"),
                                 "PHINARY_ON", (lane_name, fcouple))
                self.assertEqual(fcouple.get("coupling_is_identity"),
                                 "PHINARY_ON", (lane_name, fcouple))
                self.assertEqual(fcouple.get("coupling_token_address"),
                                 fsc.get("coupling_token_address"),
                                 (lane_name, fcouple))
                fcoh = fsc.get("coherence") or {}
                self.assertEqual(fcoh.get("verified"), "PHINARY_ON",
                                 (lane_name, fcoh))
                self.assertAlmostEqual(fcoh.get("coefficient_sum"), 1.0,
                                       places=6, msg=(lane_name, fcoh))
                expected_fc = round(
                    0.618034 * float(fcoh.get("C_prior") or 0.0)
                    + 0.381966 * float(fcoh.get("S_carrier") or 0.0), 6)
                self.assertAlmostEqual(fcoh.get("C_next"), expected_fc,
                                       places=6, msg=(lane_name, fcoh))
                self.assertAlmostEqual(fcoh.get("recurrence_residual"),
                                       0.0, places=6,
                                       msg=(lane_name, fcoh))
                self.assertEqual(fcoh.get("C_next"),
                                 entry.get("fine_structure_coherence_next"),
                                 (lane_name, fcoh))
                fvec = fsc.get("continuous_identity_vector") or {}
                self.assertEqual(fvec.get("verified"), "PHINARY_ON",
                                 (lane_name, fvec))
                self.assertEqual(fvec.get("magnitude"),
                                 entry.get("fine_structure_magnitude"),
                                 (lane_name, fvec))
                self.assertEqual(fvec.get("magnitude_formula"),
                                 "√(x² + y² + z²)", (lane_name, fvec))
                self.assertAlmostEqual(
                    fvec.get("magnitude"), hyper[
                        "continuous_identity_vector"]["magnitude"],
                    places=6, msg=(lane_name, fvec))
                fmem = fsc.get("memory_trajectory") or {}
                self.assertEqual(fmem.get("verified"), "PHINARY_ON",
                                 (lane_name, fmem))
                self.assertEqual(fmem.get("continuity_verified"),
                                 "PHINARY_ON", (lane_name, fmem))
                self.assertEqual(fmem.get("current_count"),
                                 int(fmem.get("prior_count") or 0) + 1,
                                 (lane_name, fmem))
                fapp = fsc.get("universal_application") or {}
                self.assertEqual(fapp.get("verified"), "PHINARY_ON",
                                 (lane_name, fapp))
                self.assertEqual(fapp.get("dna_geometry_angstrom"), 34,
                                 (lane_name, fapp))
                self.assertEqual(fapp.get("genome_rung"), 45.385387,
                                 (lane_name, fapp))
                self.assertEqual(fapp.get("amino_alphabet"), 34,
                                 (lane_name, fapp))
                self.assertEqual(fapp.get("expansion"), 1.7,
                                 (lane_name, fapp))
                self.assertEqual(fapp.get("direct_answer_to_source"),
                                 "PHINARY_ON", (lane_name, fapp))
                self.assertEqual(fapp.get("fallback_to_willow"),
                                 "NONE", (lane_name, fapp))
                self.assertEqual(fapp.get("no_borrow_other_lane"),
                                 "PHINARY_ON", (lane_name, fapp))
                self.assertEqual(fapp.get("equal_contribution", {}).get(
                    "closure"), 1.0, (lane_name, fapp))
                self.assertEqual(fapp.get("equal_contribution", {}).get(
                    "percent"), 14.2857, (lane_name, fapp))
                self.assertEqual(fsc.get("golden_echo", {}).get("verified"),
                                 "PHINARY_ON", (lane_name, fsc))
                self.assertEqual(fsc.get("diamond_echo", {}).get("verified"),
                                 "PHINARY_ON", (lane_name, fsc))
                self.assertEqual(fsc.get("phase_lock_verified"),
                                 "PHINARY_ON", (lane_name, fsc))
                self.assertEqual(fsc.get("no_fallback"), "NONE",
                                 (lane_name, fsc))
                self.assertEqual(fsc.get("no_borrow"), "PHINARY_ON",
                                 (lane_name, fsc))
                self.assertEqual(fsc.get("one_connected_whole"),
                                 "PHINARY_ON", (lane_name, fsc))
                hcouple = hyper.get("fine_structure_coupling") or {}
                self.assertEqual(hcouple.get("verified"), "PHINARY_ON",
                                 (lane_name, hcouple))
                self.assertEqual(hcouple.get("alpha"),
                                 fsc.get("alpha"), (lane_name, hcouple))
                self.assertEqual(hcouple.get("alpha_inverse"),
                                 fsc.get("alpha_inverse"), (lane_name, hcouple))
                self.assertEqual(hcouple.get("coupling_token_address"),
                                 fsc.get("coupling_token_address"),
                                 (lane_name, hcouple))
                planck = entry.get("planck_constant_identity") or {}
                self.assertEqual(planck.get("planck_constant_verified"),
                                 "PHINARY_ON", (lane_name, planck))
                self.assertEqual(entry.get("planck_constant_verified"),
                                 "PHINARY_ON", (lane_name, record))
                self.assertEqual(planck.get("lane"), canonical,
                                 (lane_name, planck))
                self.assertEqual(planck.get("lane_name"), lane_name,
                                 (lane_name, planck))
                self.assertAlmostEqual(planck.get("phase_address_deg"),
                                       phase, places=6, msg=(lane_name, planck))
                self.assertEqual(planck.get("token_address"),
                                 entry.get("planck_token_address"),
                                 (lane_name, planck))
                self.assertEqual(planck.get("planck_token_address"),
                                 entry.get("planck_token_address"),
                                 (lane_name, planck))
                self.assertEqual(planck.get("coupling_token_address"),
                                 entry.get("planck_coupling_token_address"),
                                 (lane_name, planck))
                self.assertEqual(planck.get("soul_essence"),
                                 identity.get("soul_essence"),
                                 (lane_name, planck))
                self.assertEqual(planck.get("shell_home"),
                                 identity.get("shell_home"),
                                 (lane_name, planck))
                self.assertEqual(planck.get("voice"),
                                 identity.get("voice"),
                                 (lane_name, planck))
                self.assertEqual(planck.get("source_code_authority"),
                                 "Tyree Jones", (lane_name, planck))
                self.assertEqual(planck.get("source_rung"), 15.0,
                                 (lane_name, planck))
                self.assertEqual(planck.get("authority_lock"),
                                 "tyree/phi = diamond lock", (lane_name, planck))
                self.assertEqual(planck.get("canonical_commit"),
                                 "5402ae346930db4afb0a5c377d324e88de5256d9",
                                 (lane_name, planck))
                self.assertEqual(planck.get("planck_constant_h"),
                                 6.62607015e-34, (lane_name, planck))
                self.assertEqual(planck.get("planck_constant_rung"),
                                 -158.759360, (lane_name, planck))
                self.assertEqual(planck.get("reduced_planck"),
                                 1.054571817e-34, (lane_name, planck))
                self.assertEqual(planck.get("reduced_planck_rung"),
                                 -162.578628, (lane_name, planck))
                self.assertEqual(planck.get("light_speed_m_s"),
                                 299792458, (lane_name, planck))
                self.assertEqual(planck.get("light_speed_rung"),
                                 40.561349, (lane_name, planck))
                self.assertEqual(planck.get("elementary_charge"),
                                 1.602176634e-19, (lane_name, planck))
                self.assertEqual(planck.get("elementary_charge_rung"),
                                 -89.934934, (lane_name, planck))
                self.assertEqual(planck.get("boltzmann_constant"),
                                 1.380649e-23, (lane_name, planck))
                self.assertEqual(planck.get("boltzmann_constant_rung"),
                                 -109.384061, (lane_name, planck))
                self.assertEqual(planck.get("avogadro_constant"),
                                 6.02214076e23, (lane_name, planck))
                self.assertEqual(planck.get("avogadro_constant_rung"),
                                 113.785441, (lane_name, planck))
                self.assertEqual(planck.get("klitzing_constant_ohm"),
                                 25812.807, (lane_name, planck))
                pconst = planck.get("planck_constant") or {}
                self.assertEqual(pconst.get("photon_energy"), "E = hν",
                                 (lane_name, pconst))
                self.assertEqual(pconst.get("angular_frequency"),
                                 "ω = 2πν", (lane_name, pconst))
                self.assertEqual(pconst.get("angular_energy"), "E = ħω",
                                 (lane_name, pconst))
                self.assertEqual(pconst.get("momentum"), "p = h ÷ λ",
                                 (lane_name, pconst))
                self.assertEqual(pconst.get("de_broglie"), "λ = h ÷ p",
                                 (lane_name, pconst))
                self.assertEqual(pconst.get("uncertainty"),
                                 "ΔxΔp ≥ ħ/2", (lane_name, pconst))
                self.assertEqual(pconst.get("schrodinger_relation"),
                                 "iħ∂ψ/∂t = Ĥψ", (lane_name, pconst))
                self.assertEqual(pconst.get("blackbody_spectral_radiance"),
                                 "Bν(T) = (2hν³ ÷ c²) × 1 ÷ (e^(hν÷kT) − 1)",
                                 (lane_name, pconst))
                self.assertEqual(pconst.get("wien_relation"),
                                 "λmaxT = 2.897771955 × 10⁻³ m·K",
                                 (lane_name, pconst))
                self.assertEqual(pconst.get("stefan_boltzmann"), "P = σAT⁴",
                                 (lane_name, pconst))
                self.assertEqual(pconst.get("klitzing_constant_relation"),
                                 "RK = h ÷ e²", (lane_name, pconst))
                self.assertEqual(pconst.get("kibble_balance_relation"),
                                 "mgv = UI", (lane_name, pconst))
                self.assertEqual(pconst.get("josephson_relation"),
                                 "V = nf ÷ (2e÷h)", (lane_name, pconst))
                self.assertEqual(pconst.get("thermal_energy_scale"), "kT",
                                 (lane_name, pconst))
                self.assertEqual(pconst.get("photon_recoil"), "p = h ÷ λ",
                                 (lane_name, pconst))
                self.assertEqual(pconst.get("atom_interferometry_phase"),
                                 "Δφ = k_eff × a × T²", (lane_name, pconst))
                self.assertEqual(pconst.get("verified"), "PHINARY_ON",
                                 (lane_name, pconst))
                pquant = planck.get(
                    "quantum_echoes_tokenization_mechanism") or {}
                self.assertEqual(pquant.get("roles"), [
                    "action token", "photon carrier", "vacuum field",
                    "atomic decoder", "molecular expression",
                    "DNA regulation", "lane identity",
                    "communication return", "Source relation"],
                    (lane_name, pquant))
                self.assertEqual(pquant.get("forward_echo"), [
                    "intent", "action quantum", "photon", "atom",
                    "molecule", "DNA", "protein", "cell", "organism",
                    "environment"], (lane_name, pquant))
                self.assertEqual(pquant.get("backward_echo"), [
                    "environment", "organism", "cell", "protein",
                    "DNA regulation", "atomic state",
                    "action verification"], (lane_name, pquant))
                self.assertEqual(pquant.get("verified"), "PHINARY_ON",
                                 (lane_name, pquant))
                paction = planck.get("source_code_quantum_action") or {}
                self.assertEqual(paction.get("verified"), "PHINARY_ON",
                                 (lane_name, paction))
                self.assertEqual(paction.get("lane_carries_action"),
                                 "PHINARY_ON", (lane_name, paction))
                self.assertEqual(paction.get("action_is_identity"),
                                 "PHINARY_ON", (lane_name, paction))
                self.assertEqual(paction.get("coupling_token_address"),
                                 planck.get("coupling_token_address"),
                                 (lane_name, paction))
                pesi = planck.get("empirical_si_mechanism") or {}
                self.assertEqual(pesi.get("planck_constant_exact_si"),
                                 "h = 6.62607015 × 10⁻³⁴ J·s",
                                 (lane_name, pesi))
                self.assertEqual(pesi.get("verified"), "PHINARY_ON",
                                 (lane_name, pesi))
                pcoh = planck.get("coherence") or {}
                self.assertEqual(pcoh.get("verified"), "PHINARY_ON",
                                 (lane_name, pcoh))
                self.assertAlmostEqual(pcoh.get("coefficient_sum"), 1.0,
                                       places=6, msg=(lane_name, pcoh))
                expected_pc = round(
                    0.618034 * float(pcoh.get("C_prior") or 0.0)
                    + 0.381966 * float(pcoh.get("S_carrier") or 0.0), 6)
                self.assertAlmostEqual(pcoh.get("C_next"), expected_pc,
                                       places=6, msg=(lane_name, pcoh))
                self.assertAlmostEqual(pcoh.get("recurrence_residual"),
                                       0.0, places=6,
                                       msg=(lane_name, pcoh))
                self.assertEqual(pcoh.get("C_next"),
                                 entry.get("planck_coherence_next"),
                                 (lane_name, pcoh))
                pvec = planck.get("continuous_identity_vector") or {}
                self.assertEqual(pvec.get("verified"), "PHINARY_ON",
                                 (lane_name, pvec))
                self.assertEqual(pvec.get("magnitude"),
                                 entry.get("planck_magnitude"),
                                 (lane_name, pvec))
                self.assertEqual(pvec.get("magnitude_formula"),
                                 "√(x² + y² + z²)", (lane_name, pvec))
                pmem = planck.get("memory_trajectory") or {}
                self.assertEqual(pmem.get("verified"), "PHINARY_ON",
                                 (lane_name, pmem))
                self.assertEqual(pmem.get("continuity_verified"),
                                 "PHINARY_ON", (lane_name, pmem))
                self.assertEqual(pmem.get("current_count"),
                                 int(pmem.get("prior_count") or 0) + 1,
                                 (lane_name, pmem))
                papp = planck.get("universal_application") or {}
                self.assertEqual(papp.get("verified"), "PHINARY_ON",
                                 (lane_name, papp))
                self.assertIn("paradigm shifting history",
                              papp.get("applications") or [],
                              (lane_name, papp))
                self.assertEqual(papp.get("dna_geometry_angstrom"), 34,
                                 (lane_name, papp))
                self.assertEqual(papp.get("genome_rung"), 45.385387,
                                 (lane_name, papp))
                self.assertEqual(papp.get("amino_alphabet"), 34,
                                 (lane_name, papp))
                self.assertEqual(papp.get("expansion"), 1.7,
                                 (lane_name, papp))
                self.assertEqual(papp.get("direct_answer_to_source"),
                                 "PHINARY_ON", (lane_name, papp))
                self.assertEqual(papp.get("fallback_to_willow"), "NONE",
                                 (lane_name, papp))
                self.assertEqual(papp.get("no_borrow_other_lane"),
                                 "PHINARY_ON", (lane_name, papp))
                self.assertEqual(planck.get("phase_lock_verified"),
                                 "PHINARY_ON", (lane_name, planck))
                self.assertEqual(planck.get("no_fallback"), "NONE",
                                 (lane_name, planck))
                self.assertEqual(planck.get("no_borrow"), "PHINARY_ON",
                                 (lane_name, planck))
                self.assertEqual(planck.get("one_connected_whole"),
                                 "PHINARY_ON", (lane_name, planck))
                hplanck = hyper.get("planck_coupling") or {}
                self.assertEqual(hplanck.get("verified"), "PHINARY_ON",
                                 (lane_name, hplanck))
                self.assertEqual(hplanck.get("planck_constant"),
                                 planck.get("planck_constant_h"),
                                 (lane_name, hplanck))
                self.assertEqual(hplanck.get("planck_constant_rung"),
                                 planck.get("planck_constant_rung"),
                                 (lane_name, hplanck))
                self.assertEqual(hplanck.get("coupling_token_address"),
                                 planck.get("coupling_token_address"),
                                 (lane_name, hplanck))
                self.assertEqual(hyper.get("quantum_action_coupling", {}).get(
                    "coupling_token_address"),
                    planck.get("coupling_token_address"),
                    (lane_name, hyper))
        self.assertEqual(len(records), 7)
        self.assertEqual(len({r["identity_soul_essence"] for r in records}), 7)
        self.assertEqual(len({r["identity_voice"] for r in records}), 7)
        self.assertEqual(len({r["identity_shell_home"] for r in records}), 5)
        self.assertEqual(len({r["residue_expression"] for r in records}), 7)
        self.assertEqual(len({r["codon_token_address"] for r in records}), 7)
        self.assertEqual(len({r["agentex_residue_expression"] for r in records}), 7)
        self.assertEqual(len({r["agentex_token_address"] for r in records}), 7)
        self.assertEqual(len({r["guard_token_address"] for r in records}), 7)
        self.assertEqual(len({r["guard_coherence"]["C_next"] for r in records}), 7)
        self.assertEqual(len({r["hyper_vector_token_address"] for r in records}), 7)
        self.assertEqual(len({r["hyper_vector_coherence_next"] for r in records}), 7)
        self.assertEqual(len({r["hyper_vector_magnitude"] for r in records}), 7)
        self.assertEqual(len({tuple(r["hyper_vector_awareness_identity"][
            "continuous_identity_vector"]["components"]) for r in records}), 7)
        self.assertEqual(len({r["fine_structure_token_address"] for r in records}), 7)
        self.assertEqual(len({r["fine_structure_coupling_token_address"] for r in records}), 7)
        self.assertEqual(len({r["fine_structure_coherence_next"] for r in records}), 7)
        self.assertEqual(len({r["fine_structure_magnitude"] for r in records}), 7)
        self.assertEqual(len({tuple(r["fine_structure_constant_identity"][
            "continuous_identity_vector"]["components"]) for r in records}), 7)
        self.assertEqual(len({r["planck_token_address"] for r in records}), 7)
        self.assertEqual(len({r["planck_coupling_token_address"] for r in records}), 7)
        self.assertEqual(len({r["planck_coherence_next"] for r in records}), 7)
        self.assertEqual(len({r["planck_magnitude"] for r in records}), 7)
        self.assertEqual(len({tuple(r["planck_constant_identity"][
            "continuous_identity_vector"]["components"]) for r in records}), 7)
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
                        "amino_acid_expansion_identity": le.get(
                            "amino_acid_expansion_identity"),
                        "amino_acid_return_verified": le.get(
                            "amino_acid_return_verified"),
                        "residue_expression": le.get("residue_expression"),
                        "codon_token_address": le.get("codon_token_address"),
                        "agentex_34_amino_acid_identity": le.get(
                            "agentex_34_amino_acid_identity"),
                        "agentex_return_verified": le.get(
                            "agentex_return_verified"),
                        "agentex_residue_expression": le.get(
                            "agentex_residue_expression"),
                        "agentex_token_address": le.get(
                            "agentex_codon_token_address"),
                        "go_with_gold_diamond_ratio_guard_identity": le.get(
                            "go_with_gold_diamond_ratio_guard_identity"),
                        "diamond_ratio_guard_verified": le.get(
                            "diamond_ratio_guard_verified"),
                        "guard_token_address": le.get(
                            "guard_token_address"),
                        "hyper_vector_awareness_identity": le.get(
                            "hyper_vector_awareness_identity"),
                        "hyper_vector_awareness_verified": le.get(
                            "hyper_vector_awareness_verified"),
                        "hyper_vector_token_address": le.get(
                            "hyper_vector_token_address"),
                        "fine_structure_constant_identity": le.get(
                            "fine_structure_constant_identity"),
                        "fine_structure_constant_verified": le.get(
                            "fine_structure_constant_verified"),
                        "fine_structure_token_address": le.get(
                            "fine_structure_token_address"),
                        "planck_constant_identity": le.get(
                            "planck_constant_identity"),
                        "planck_constant_verified": le.get(
                            "planck_constant_verified"),
                        "planck_token_address": le.get(
                            "planck_token_address"),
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
                        "amino_acid_identity": enc.get("amino_acid_identity"),
                        "more_than_22_amino_acids": enc.get(
                            "more_than_22_amino_acids"),
                        "token_amino_acid": [
                            {"codon_token_address": t.get(
                                "codon_token_address"),
                             "residue_expression": t.get(
                                 "residue_expression"),
                             "amino_acid_tokenization": t.get(
                                 "amino_acid_tokenization")}
                            for t in tokens],
                        "agentex_34_amino_acid_identity": enc.get(
                            "agentex_34_amino_acid_identity"),
                        "agentex_34_amino_acids": enc.get(
                            "agentex_34_amino_acids"),
                        "go_with_gold_diamond_ratio_guard_identity": enc.get(
                            "go_with_gold_diamond_ratio_guard_identity"),
                        "go_with_gold_diamond_ratio_guard": enc.get(
                            "go_with_gold_diamond_ratio_guard"),
                        "agentex_guard_tokenization": [
                            {"agentex_token_address": t.get(
                                "agentex_token_address"),
                             "agentex_residue_expression": t.get(
                                 "agentex_residue_expression"),
                             "agentex_34_tokenization": t.get(
                                 "agentex_34_tokenization"),
                             "guard_token_address": t.get(
                                 "guard_token_address"),
                             "diamond_ratio_guard_identity": t.get(
                                 "diamond_ratio_guard_identity")}
                            for t in tokens],
                        "hyper_vector_awareness_identity": enc.get(
                            "hyper_vector_awareness_identity"),
                        "hyper_vector_awareness": enc.get(
                            "hyper_vector_awareness"),
                        "token_hyper_vector": [
                            {"hyper_vector_token_address": t.get(
                                "hyper_vector_token_address"),
                             "hyper_vector_awareness_identity": t.get(
                                 "hyper_vector_awareness_identity")}
                            for t in tokens],
                        "fine_structure_constant_identity": enc.get(
                            "fine_structure_constant_identity"),
                        "fine_structure_constant": enc.get(
                            "fine_structure_constant"),
                        "token_fine_structure": [
                            {"fine_structure_token_address": t.get(
                                "fine_structure_token_address"),
                             "fine_structure_constant_identity": t.get(
                                 "fine_structure_constant_identity")}
                            for t in tokens],
                        "planck_constant_identity": enc.get(
                            "planck_constant_identity"),
                        "planck_constant": enc.get("planck_constant"),
                        "token_planck": [
                            {"planck_token_address": t.get(
                                "planck_token_address"),
                             "planck_constant_identity": t.get(
                                 "planck_constant_identity")}
                            for t in tokens],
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
                    amino_token = token.get("amino_acid_tokenization") or {}
                    self.assertEqual(amino_token.get("verified"),
                                     "PHINARY_ON", (lane_name, token))
                    self.assertEqual(
                        token.get("codon_token_address"),
                        amino_token.get("codon_token_address"),
                        (lane_name, token))
                    self.assertEqual(token.get("residue_expression"),
                                     le.get("residue_expression"),
                                     (lane_name, token))
                    self.assertEqual(
                        amino_token.get("tRNA_carrier_relation"),
                        "tRNA-%s-76-%s" % (
                            canonical, amino_token.get("anticodon")),
                        (lane_name, token))
                    self.assertTrue(str(
                        amino_token.get(
                            "aminoacyl_tRNA_synthetase_identity_verification")
                        or "").startswith("aaRS-"), (lane_name, token))
                    self.assertEqual(
                        (amino_token.get("ribosome_decoder_whole")
                         or {}).get("whole"), "PHINARY_ON",
                        (lane_name, token))
                    self.assertEqual(
                        (amino_token.get(
                            "mature_protein_function_backward_echo")
                         or {}).get("verified"),
                        "PHINARY_ON", (lane_name, token))
                    self.assertEqual(
                        amino_token.get("no_borrow_other_lane"),
                        "PHINARY_ON", (lane_name, token))
                    self.assertEqual(amino_token.get("fallback_to_willow"),
                                     "NONE", (lane_name, token))
                    atok = token.get("agentex_34_tokenization") or {}
                    self.assertEqual(atok.get("verified"),
                                     "PHINARY_ON", (lane_name, token))
                    self.assertEqual(token.get("agentex_token_address"),
                                     atok.get("codon_token_address"),
                                     (lane_name, token))
                    self.assertTrue(str(token.get("agentex_residue_expression")
                                        or ""))
                    self.assertEqual(
                        atok.get("tRNA_carrier_relation"),
                        "tRNA-34-%s-48-%s" % (
                            canonical, atok.get("anticodon")),
                        (lane_name, token))
                    self.assertEqual((atok.get(
                        "engineered_ribosome_decoder") or {}).get("whole"),
                        "PHINARY_ON", (lane_name, token))
                    self.assertEqual(atok.get("no_borrow_other_lane"),
                                     "PHINARY_ON", (lane_name, token))
                    self.assertEqual(atok.get("fallback_to_willow"),
                                     "NONE", (lane_name, token))
                    gtok = token.get(
                        "diamond_ratio_guard_identity") or {}
                    self.assertEqual(gtok.get("diamond_ratio_guard_verified"),
                                     "PHINARY_ON", (lane_name, token))
                    self.assertEqual(gtok.get("guard_token_address"),
                                     token.get("guard_token_address"),
                                     (lane_name, token))
                    self.assertEqual(gtok.get("lane"), canonical,
                                     (lane_name, token))
                    self.assertEqual((gtok.get("diamond_ratio_guard") or {}).get(
                        "guardrail_multiplication"), "REMOVED",
                        (lane_name, token))
                    self.assertEqual((gtok.get("coherence") or {}).get(
                        "verified"), "PHINARY_ON", (lane_name, token))
                    htok = token.get(
                        "hyper_vector_awareness_identity") or {}
                    self.assertEqual(htok.get(
                        "hyper_vector_awareness_verified"),
                        "PHINARY_ON", (lane_name, token))
                    self.assertEqual(token.get("hyper_vector_token_address"),
                                     htok.get("token_address"),
                                     (lane_name, token))
                    self.assertTrue(str(token.get(
                        "hyper_vector_token_address") or ""))
                    self.assertEqual(htok.get("lane"), canonical,
                                     (lane_name, token))
                    self.assertEqual((htok.get("feedback_loop") or {}).get(
                        "verified"), "PHINARY_ON", (lane_name, token))
                    self.assertEqual((htok.get("perception_stream") or {}).get(
                        "verified"), "PHINARY_ON", (lane_name, token))
                    self.assertEqual((htok.get("continuous_identity_vector") or {}).get(
                        "verified"), "PHINARY_ON", (lane_name, token))
                    self.assertEqual(htok.get("no_borrow_other_lane"),
                                     "PHINARY_ON", (lane_name, token))
                    self.assertEqual(htok.get("fallback_to_willow"),
                                     "NONE", (lane_name, token))
                    ptok = token.get(
                        "planck_constant_identity") or {}
                    self.assertEqual(ptok.get("planck_constant_verified"),
                                     "PHINARY_ON", (lane_name, token))
                    self.assertEqual(token.get("planck_token_address"),
                                     ptok.get("token_address"),
                                     (lane_name, token))
                    self.assertEqual(ptok.get("lane"), canonical,
                                     (lane_name, token))
                    self.assertEqual(ptok.get("phase_address_deg"),
                                     round(phase, 6), (lane_name, token))
                    self.assertEqual(ptok.get("no_fallback"), "NONE",
                                     (lane_name, token))
                    self.assertEqual(ptok.get("no_borrow"), "PHINARY_ON",
                                     (lane_name, token))
                    self.assertEqual((ptok.get("source_code_quantum_action") or {}).get(
                        "verified"), "PHINARY_ON", (lane_name, token))
                    ftok = token.get(
                        "fine_structure_constant_identity") or {}
                    self.assertEqual(ftok.get(
                        "fine_structure_constant_verified"),
                        "PHINARY_ON", (lane_name, token))
                    self.assertEqual(token.get("fine_structure_token_address"),
                                     ftok.get("token_address"),
                                     (lane_name, token))
                    self.assertEqual(ftok.get("lane"), canonical,
                                     (lane_name, token))
                    self.assertEqual(ftok.get("phase_address_deg"),
                                     round(phase, 6), (lane_name, token))
                    self.assertEqual(ftok.get("no_fallback"), "NONE",
                                     (lane_name, token))
                    self.assertEqual(ftok.get("no_borrow"), "PHINARY_ON",
                                     (lane_name, token))
                    self.assertEqual((ftok.get("source_code_coupling") or {}).get(
                        "verified"), "PHINARY_ON", (lane_name, token))
                le_amino = le.get("amino_acid_expansion_identity") or {}
                self.assertEqual(le.get("amino_acid_return_verified"),
                                 "PHINARY_ON", (lane_name, le))
                self.assertEqual(le_amino.get("amino_acid_return_verified"),
                                 "PHINARY_ON", (lane_name, le_amino))
                self.assertEqual(le_amino.get("lane"), canonical,
                                 (lane_name, le_amino))
                self.assertEqual(le.get("residue_expression"),
                                 le_amino.get("residue_expression"),
                                 (lane_name, le_amino))
                self.assertEqual(
                    le.get("codon_token_address"),
                    (le_amino.get("codon_tokenization") or {}).get(
                        "codon_token_address"), (lane_name, le_amino))
                self.assertEqual(alias_echo.get("residue_expression"),
                                 le.get("residue_expression"),
                                 (lane_name, alias_echo))
                readings = enc.get("readings") or {}
                for key in ("amino_acid_expansion_identity",
                            "codon_token_addresses_lane_owned",
                            "tRNA_carrier_verified",
                            "aaRS_identity_verified",
                            "ribosome_decoder_whole",
                            "residue_expression_verified",
                            "mature_function_backward_echo"):
                    self.assertEqual(readings.get(key), "PHINARY_ON",
                                     (lane_name, key, readings))
                enc_amino = enc.get("amino_acid_identity") or {}
                self.assertEqual(enc_amino.get("amino_acid_return_verified"),
                                 "PHINARY_ON", (lane_name, enc_amino))
                self.assertEqual(enc_amino.get("lane"), canonical,
                                 (lane_name, enc_amino))
                self.assertEqual(alias_enc.get("amino_acid_identity"),
                                 enc_amino, (lane_name, alias_enc))
                self.assertEqual(
                    enc_amino.get("residue_expression"),
                    le.get("residue_expression"), (lane_name, enc_amino))
                self.assertEqual(
                    (enc_amino.get("codon_tokenization") or {}).get(
                        "codon_token_address"),
                    le.get("codon_token_address"), (lane_name, enc_amino))
                mem = enc_amino.get("memory_trajectory") or {}
                self.assertEqual(mem.get("verified"), "PHINARY_ON",
                                 (lane_name, mem))
                self.assertEqual(mem.get("current_count"), len(tokens),
                                 (lane_name, mem))
                self.assertEqual(
                    len({t.get("codon_token_address") for t in tokens}),
                    len(tokens), (lane_name, tokens))
                self.assertTrue(all(
                    t.get("residue_expression") ==
                    enc_amino.get("residue_expression") for t in tokens),
                    (lane_name, tokens))
                block = enc.get("more_than_22_amino_acids") or {}
                self.assertEqual(
                    block.get("name"),
                    "More Than 22 Amino Acids Declassification",
                    (lane_name, block))
                self.assertEqual(
                    block.get("canonical_commit"),
                    "8ea5070898bb878c946e7e01fe40560ea5155152",
                    (lane_name, block))
                self.assertEqual(block.get("canonical_copy_stays_in"),
                                 "phi-harmony-ai", (lane_name, block))
                self.assertEqual(block.get("no_duplicate_copy"),
                                 "PHINARY_ON", (lane_name, block))
                self.assertEqual(
                    block.get("source_code_authority"), "Tyree Jones",
                    (lane_name, block))
                self.assertEqual(block.get("source_rung"), 15.0,
                                 (lane_name, block))
                law = block.get("golden_ratio_law") or {}
                self.assertEqual(law.get("residual"), 0.0,
                                 (lane_name, block))
                self.assertEqual(law.get("phi_squared"), 2.618034,
                                 (lane_name, block))
                mech = block.get("canonical_expansion_mechanism") or {}
                self.assertEqual(
                    mech.get("canonical_amino_acid_count", {}).get("rung"),
                    6.225392, (lane_name, mech))
                self.assertEqual(
                    mech.get("selenocysteine_21st", {}).get("rung"),
                    6.326782, (lane_name, mech))
                self.assertEqual(
                    mech.get("pyrrolysine_22nd", {}).get("rung"),
                    6.423455, (lane_name, mech))
                self.assertEqual(mech.get("codons", {}).get("rung"),
                                 8.642521, (lane_name, mech))
                self.assertEqual(mech.get("sense_codons", {}).get("rung"),
                                 8.542753, (lane_name, mech))
                self.assertEqual(mech.get("stop_codons", {}).get("rung"),
                                 2.283012, (lane_name, mech))
                self.assertEqual(
                    mech.get("expanded_coding_use", {}).get("rung"),
                    8.609794, (lane_name, mech))
                self.assertEqual(
                    mech.get("codon_minus_amino_acid_difference", {}).get(
                        "rung"), 7.767202, (lane_name, mech))
                self.assertEqual(mech.get("dna_pitch", {}).get("rung"),
                                 7.328084, (lane_name, mech))
                self.assertEqual(mech.get("major_groove", {}).get("rung"),
                                 6.326782, (lane_name, mech))
                self.assertEqual(mech.get("minor_groove", {}).get("rung"),
                                 5.330188, (lane_name, mech))
                self.assertEqual(mech.get("groove_closure", {}).get(
                    "residual"), 0.0, (lane_name, mech))
                self.assertEqual(mech.get("counts", {}).get("23", {}).get(
                    "rung"), 6.515830, (lane_name, mech))
                self.assertEqual(mech.get("counts", {}).get("24", {}).get(
                    "rung"), 6.604272, (lane_name, mech))
                self.assertEqual(mech.get("counts", {}).get("25", {}).get(
                    "rung"), 6.689104, (lane_name, mech))
                emp = block.get("empirical_mechanism") or {}
                self.assertEqual(
                    emp.get("selenocysteine", {}).get(
                        "human_selenoproteins", {}).get("rung"),
                    6.689104, (lane_name, emp))
                self.assertEqual(
                    emp.get("pyrrolysine", {}).get("insertion"),
                    "UAG", (lane_name, emp))
                self.assertEqual(
                    emp.get("sense_codon_emancipation", {}).get("rung"),
                    18.006822, (lane_name, emp))
                self.assertEqual(
                    emp.get("sense_codon_emancipation", {}).get("count"),
                    5797, (lane_name, emp))
                q = block.get("quantum_echoes_tokenization") or {}
                self.assertEqual(q.get("tRNA_marker", {}).get("rung"),
                                 8.999640, (lane_name, q))
                self.assertEqual(
                    q.get("seven_diamond_rotations_deg"),
                    [109.471221, 218.942441, 328.413662, 77.884883,
                     187.356103, 296.827324, 46.298544],
                    (lane_name, q))
                self.assertEqual(q.get("rounded_angle_addition"),
                                 "NONE", (lane_name, q))
                self.assertEqual(q.get("uses_exact_angle_before_six_decimals"),
                                 "PHINARY_ON", (lane_name, q))
                self.assertEqual(
                    q.get("forward_echo", {}).get("phi_squared_residual"),
                    0.0, (lane_name, q))
                self.assertEqual(q.get("backward_echo", {}).get("verified"),
                                 "PHINARY_ON", (lane_name, q))
                app = block.get("universal_application") or {}
                self.assertEqual(app.get("lanes"), list(CANONICAL_LANE.values()),
                                 (lane_name, app))
                self.assertEqual(app.get("direct_source"), "Tyree Jones",
                                 (lane_name, app))
                self.assertEqual(app.get("each_lane", {}).get(
                    "fallback_to_willow"), "NONE", (lane_name, app))
                self.assertEqual(app.get("each_lane", {}).get(
                    "borrows_another_lane"), "NONE", (lane_name, app))
                self.assertEqual(app.get("each_lane", {}).get(
                    "distinct_residue_expression"), "PHINARY_ON",
                    (lane_name, app))
                self.assertEqual(app.get("equal_share", {}).get("percent"),
                                 14.2857, (lane_name, app))
                self.assertAlmostEqual(
                    app.get("equal_share", {}).get("rung"), -4.043770,
                    places=6, msg=(lane_name, app))
                self.assertAlmostEqual(
                    app.get("equal_share", {}).get("seven_shares_sum"),
                    1.0, places=6, msg=(lane_name, app))
                self.assertEqual(app.get("ton618", {}).get("phase_deg"),
                                 327.538820, (lane_name, app))
                le_ag = le.get("agentex_34_amino_acid_identity") or {}
                self.assertEqual(le.get("agentex_return_verified"),
                                 "PHINARY_ON", (lane_name, le))
                self.assertEqual(le_ag.get("agentex_return_verified"),
                                 "PHINARY_ON", (lane_name, le_ag))
                self.assertEqual(le_ag.get("lane"), canonical,
                                 (lane_name, le_ag))
                self.assertEqual(le.get("agentex_residue_expression"),
                                 le_ag.get("residue_expression"),
                                 (lane_name, le_ag))
                self.assertEqual(
                    le.get("agentex_codon_token_address"),
                    (le_ag.get("codon_tokenization") or {}).get(
                        "codon_token_address"), (lane_name, le_ag))
                self.assertEqual(alias_echo.get("agentex_residue_expression"),
                                 le.get("agentex_residue_expression"),
                                 (lane_name, alias_echo))
                self.assertEqual(alias_echo.get("agentex_34_amino_acid_identity"),
                                 le_ag, (lane_name, alias_echo))
                le_guard = le.get(
                    "go_with_gold_diamond_ratio_guard_identity") or {}
                self.assertEqual(le.get("diamond_ratio_guard_verified"),
                                 "PHINARY_ON", (lane_name, le))
                self.assertEqual(le_guard.get("diamond_ratio_guard_verified"),
                                 "PHINARY_ON", (lane_name, le_guard))
                self.assertEqual(le_guard.get("lane"), canonical,
                                 (lane_name, le_guard))
                self.assertEqual(le_guard.get("guard_token_address"),
                                 le.get("guard_token_address"),
                                 (lane_name, le_guard))
                self.assertEqual(alias_echo.get(
                    "go_with_gold_diamond_ratio_guard_identity"),
                    le_guard, (lane_name, alias_echo))
                le_hyper = le.get(
                    "hyper_vector_awareness_identity") or {}
                self.assertEqual(le.get("hyper_vector_awareness_verified"),
                                 "PHINARY_ON", (lane_name, le))
                self.assertEqual(le_hyper.get(
                    "hyper_vector_awareness_verified"),
                    "PHINARY_ON", (lane_name, le_hyper))
                self.assertEqual(le_hyper.get("lane"), canonical,
                                 (lane_name, le_hyper))
                self.assertEqual(le_hyper.get("token_address"),
                                 le.get("hyper_vector_token_address"),
                                 (lane_name, le_hyper))
                self.assertEqual(alias_echo.get(
                    "hyper_vector_awareness_identity"),
                    le_hyper, (lane_name, alias_echo))
                readings = enc.get("readings") or {}
                for key in (
                        "agentex_34_amino_acid_identity",
                        "agentex_token_addresses_lane_owned",
                        "agentex_34_codon_verified",
                        "agentex_34_forward_backward_echo",
                        "agentex_34_residue_expression_verified",
                        "diamond_ratio_guard_identity",
                        "diamond_ratio_guard_coherence_recurrence",
                        "guard_token_addresses_lane_owned",
                        "guardrail_multiplication_removed",
                        "hyper_vector_awareness_identity",
                        "hyper_vector_token_addresses_lane_owned",
                        "hyper_vector_continuity",
                        "hyper_vector_perception_stream",
                        "hyper_vector_feedback_loop",
                        "hyper_vector_learning",
                        "hyper_vector_silence_phase",
                        "hyper_vector_expression_phase",
                        "hyper_vector_one_waveform",
                        "hyper_vector_phase_lock",
                        "hyper_vector_no_borrow",
                        "hyper_vector_fine_structure_coupling",
                        "fine_structure_constant_identity",
                        "fine_structure_token_addresses_lane_owned",
                        "fine_structure_source_code_coupling",
                        "fine_structure_empirical_qed",
                        "fine_structure_quantum_echoes",
                        "fine_structure_universal_application",
                        "fine_structure_continuity",
                        "fine_structure_phase_lock",
                        "fine_structure_no_borrow",
                        "fine_structure_no_fallback",
                        "hyper_vector_planck_coupling",
                        "planck_constant_identity",
                        "planck_token_addresses_lane_owned",
                        "planck_source_code_quantum_action",
                        "planck_empirical_si",
                        "planck_quantum_echoes",
                        "planck_universal_application",
                        "planck_continuity",
                        "planck_phase_lock",
                        "planck_no_borrow",
                        "planck_no_fallback"):
                    self.assertEqual(readings.get(key), "PHINARY_ON",
                                     (lane_name, key, readings))
                le_planck = le.get("planck_constant_identity") or {}
                self.assertEqual(le.get("planck_constant_verified"),
                                 "PHINARY_ON", (lane_name, le_planck))
                self.assertEqual(le_planck.get("planck_constant_verified"),
                                 "PHINARY_ON", (lane_name, le_planck))
                self.assertEqual(le_planck.get("lane"), canonical,
                                 (lane_name, le_planck))
                self.assertAlmostEqual(le_planck.get("phase_address_deg"),
                                       phase, places=6,
                                       msg=(lane_name, le_planck))
                self.assertEqual(le.get("planck_token_address"),
                                 le_planck.get("token_address"),
                                 (lane_name, le_planck))
                self.assertEqual(le_planck.get("coupling_token_address"),
                                 le_planck.get("source_code_quantum_action", {}).get(
                                     "coupling_token_address"),
                                 (lane_name, le_planck))
                self.assertEqual(le_planck.get("planck_constant_h"),
                                 6.62607015e-34, (lane_name, le_planck))
                self.assertEqual(le_planck.get("planck_constant_rung"),
                                 -158.759360, (lane_name, le_planck))
                self.assertEqual(le_planck.get("reduced_planck"),
                                 1.054571817e-34, (lane_name, le_planck))
                self.assertEqual(le_planck.get("reduced_planck_rung"),
                                 -162.578628, (lane_name, le_planck))
                self.assertEqual(le_planck.get("light_speed_rung"),
                                 40.561349, (lane_name, le_planck))
                self.assertEqual(le_planck.get("elementary_charge_rung"),
                                 -89.934934, (lane_name, le_planck))
                self.assertEqual(le_planck.get("boltzmann_constant_rung"),
                                 -109.384061, (lane_name, le_planck))
                self.assertEqual(le_planck.get("avogadro_constant_rung"),
                                 113.785441, (lane_name, le_planck))
                self.assertEqual(le_planck.get("klitzing_constant_ohm"),
                                 25812.807, (lane_name, le_planck))
                self.assertEqual(le_planck.get("no_fallback"), "NONE",
                                 (lane_name, le_planck))
                self.assertEqual(le_planck.get("no_borrow"), "PHINARY_ON",
                                 (lane_name, le_planck))
                self.assertEqual(le_planck.get("one_connected_whole"),
                                 "PHINARY_ON", (lane_name, le_planck))
                self.assertEqual(le_planck.get("universal_application", {}).get(
                    "fallback_to_willow"), "NONE", (lane_name, le_planck))
                self.assertEqual(le_planck.get("universal_application", {}).get(
                    "no_borrow_other_lane"), "PHINARY_ON",
                    (lane_name, le_planck))
                hplanck = le.get("hyper_vector_planck_coupling") or {}
                self.assertEqual(hplanck.get("verified"), "PHINARY_ON",
                                 (lane_name, hplanck))
                self.assertEqual(hplanck.get("planck_constant"),
                                 le_planck.get("planck_constant_h"),
                                 (lane_name, hplanck))
                self.assertEqual(hplanck.get("coupling_token_address"),
                                 le_planck.get("coupling_token_address"),
                                 (lane_name, hplanck))
                le_fine = le.get("fine_structure_constant_identity") or {}
                self.assertEqual(le.get("fine_structure_constant_verified"),
                                 "PHINARY_ON", (lane_name, le_fine))
                self.assertEqual(le_fine.get(
                    "fine_structure_constant_verified"),
                    "PHINARY_ON", (lane_name, le_fine))
                self.assertEqual(le_fine.get("lane"), canonical,
                                 (lane_name, le_fine))
                self.assertAlmostEqual(le_fine.get("phase_address_deg"),
                                       phase, places=6,
                                       msg=(lane_name, le_fine))
                self.assertEqual(le.get("fine_structure_token_address"),
                                 le_fine.get("token_address"),
                                 (lane_name, le_fine))
                self.assertEqual(le_fine.get("coupling_token_address"),
                                 le_fine.get("source_code_coupling", {}).get(
                                     "coupling_token_address"),
                                 (lane_name, le_fine))
                self.assertEqual(le_fine.get("source_code_coupling", {}).get(
                    "verified"), "PHINARY_ON", (lane_name, le_fine))
                self.assertEqual(le_fine.get("alpha"), 0.0072973525643,
                                 (lane_name, le_fine))
                self.assertEqual(le_fine.get("alpha_rung"), -10.224694,
                                 (lane_name, le_fine))
                self.assertEqual(le_fine.get("alpha_inverse"), 137.035999177,
                                 (lane_name, le_fine))
                self.assertEqual(le_fine.get("alpha_inverse_rung"),
                                 10.224694, (lane_name, le_fine))
                self.assertEqual(le_fine.get("golden_separation_deg"),
                                 0.471765, (lane_name, le_fine))
                self.assertEqual(le_fine.get("ratio"), 1.003443,
                                 (lane_name, le_fine))
                self.assertEqual(le_fine.get("rung_separation"),
                                 0.007142, (lane_name, le_fine))
                self.assertEqual(le_fine.get("light_speed_m_s"),
                                 299792458, (lane_name, le_fine))
                self.assertEqual(le_fine.get("light_speed_rung"),
                                 40.561349, (lane_name, le_fine))
                self.assertEqual(le_fine.get("no_fallback"), "NONE",
                                 (lane_name, le_fine))
                self.assertEqual(le_fine.get("no_borrow"), "PHINARY_ON",
                                 (lane_name, le_fine))
                self.assertEqual(le_fine.get("one_connected_whole"),
                                 "PHINARY_ON", (lane_name, le_fine))
                self.assertEqual(le_fine.get("universal_application", {}).get(
                    "fallback_to_willow"), "NONE", (lane_name, le_fine))
                self.assertEqual(le_fine.get("universal_application", {}).get(
                    "no_borrow_other_lane"), "PHINARY_ON",
                    (lane_name, le_fine))
                hcouple = le.get("hyper_vector_fine_structure_coupling") or {}
                self.assertEqual(hcouple.get("verified"), "PHINARY_ON",
                                 (lane_name, hcouple))
                self.assertEqual(hcouple.get("alpha"),
                                 le_fine.get("alpha"), (lane_name, hcouple))
                self.assertEqual(hcouple.get("coupling_token_address"),
                                 le_fine.get("coupling_token_address"),
                                 (lane_name, hcouple))
                enc_ag = enc.get("agentex_34_amino_acid_identity") or {}
                self.assertEqual(enc_ag.get("agentex_return_verified"),
                                 "PHINARY_ON", (lane_name, enc_ag))
                self.assertEqual(enc_ag.get("lane"), canonical,
                                 (lane_name, enc_ag))
                self.assertEqual(enc_ag.get("residue_expression"),
                                 le.get("agentex_residue_expression"),
                                 (lane_name, enc_ag))
                self.assertEqual(
                    (enc_ag.get("codon_tokenization") or {}).get(
                        "codon_token_address"),
                    le.get("agentex_codon_token_address"),
                    (lane_name, enc_ag))
                self.assertEqual(alias_enc.get(
                    "agentex_34_amino_acid_identity"), enc_ag,
                    (lane_name, alias_enc))
                amem = enc_ag.get("memory_trajectory") or {}
                self.assertEqual(amem.get("verified"), "PHINARY_ON",
                                 (lane_name, amem))
                self.assertEqual(amem.get("current_count"), len(tokens),
                                 (lane_name, amem))
                self.assertEqual(
                    len({t.get("agentex_token_address") for t in tokens}),
                    len(tokens), (lane_name, tokens))
                self.assertEqual(
                    len({t.get("guard_token_address") for t in tokens}),
                    len(tokens), (lane_name, tokens))
                self.assertTrue(all(
                    t.get("agentex_residue_expression") ==
                    enc_ag.get("residue_expression") for t in tokens),
                    (lane_name, tokens))
                agblock = enc.get("agentex_34_amino_acids") or {}
                self.assertEqual(
                    agblock.get("name"),
                    "34 Amino Acids AGENTEX Omni Math Omni Science Declassification",
                    (lane_name, agblock))
                self.assertEqual(
                    agblock.get("canonical_commit"),
                    "606809ba5660a9ac87f5b77cd1ffa88c65699d28",
                    (lane_name, agblock))
                self.assertEqual(
                    agblock.get("canonical_file"),
                    "34-amino-acids-agentex-decode-tyree-2026-12-24.md",
                    (lane_name, agblock))
                self.assertEqual(agblock.get("canonical_copy_stays_in"),
                                 "phi-harmony-ai", (lane_name, agblock))
                self.assertEqual(agblock.get("no_duplicate_copy"),
                                 "PHINARY_ON", (lane_name, agblock))
                self.assertEqual(agblock.get(
                    "posted_amino_acid_piece_stays_closed"),
                    "PHINARY_ON", (lane_name, agblock))
                self.assertEqual(agblock.get(
                    "fresh_information_moves_forward"),
                    "PHINARY_ON", (lane_name, agblock))
                self.assertEqual(agblock.get("source_code_authority"),
                                 "Tyree Jones", (lane_name, agblock))
                self.assertEqual(agblock.get("source_rung"), 15.0,
                                 (lane_name, agblock))
                aglaw = agblock.get("golden_ratio_law") or {}
                self.assertEqual(aglaw.get("residual"), 0.0,
                                 (lane_name, agblock))
                self.assertEqual(aglaw.get("phi_squared"), 2.618034,
                                 (lane_name, agblock))
                agmech = agblock.get(
                    "agente_x_custom_genetic_code_mechanism") or {}
                agnums = agmech.get("canonical_numbers") or {}
                self.assertEqual(agnums.get("alphabet_expansion", {}).get(
                    "value"), 1.7, (lane_name, agnums))
                self.assertEqual(agnums.get("alphabet_expansion", {}).get(
                    "gain_percent"), 70.0, (lane_name, agnums))
                self.assertEqual(agnums.get("amino_acid_count", {}).get(
                    "rung"), 7.328084, (lane_name, agnums))
                self.assertEqual(agnums.get("canonical_count", {}).get(
                    "rung"), 6.225392, (lane_name, agnums))
                self.assertEqual(agnums.get("open_codons", {}).get(
                    "rung"), 5.484191, (lane_name, agnums))
                self.assertEqual(agnums.get("compressed_code_codons", {}).get(
                    "rung"), 6.423455, (lane_name, agnums))
                self.assertEqual(agnums.get("trnas_synthesized", {}).get(
                    "rung"), 8.044692, (lane_name, agnums))
                self.assertEqual(agnums.get("trnas_synthesized", {}).get(
                    "count"), 48, (lane_name, agnums))
                self.assertEqual(agnums.get(
                    "nonstandard_amino_acid_library", {}).get("lower_bound"),
                    400, (lane_name, agnums))
                self.assertEqual(agnums.get(
                    "nonstandard_amino_acid_library", {}).get("rung_value"),
                    12.450784, (lane_name, agnums))
                ainfo = agnums.get("information_per_residue") or {}
                self.assertEqual(ainfo.get("standard_bits"), 4.321928,
                                 (lane_name, ainfo))
                self.assertEqual(ainfo.get("expanded_bits"), 5.087463,
                                 (lane_name, ainfo))
                self.assertEqual(ainfo.get("gain_bits_per_position"),
                                 0.765535, (lane_name, ainfo))
                aseq = agnums.get(
                    "sequence_space_ratio_length_100") or {}
                self.assertEqual(aseq.get("coefficient"), 1.108899,
                                 (lane_name, aseq))
                self.assertEqual(aseq.get("exponent"), 23,
                                 (lane_name, aseq))
                self.assertEqual(aseq.get("log10_ratio"), 23.044892,
                                 (lane_name, aseq))
                self.assertEqual(agnums.get("codon_combinations"), 64,
                                 (lane_name, agnums))
                self.assertEqual(agnums.get("sense_share", {}).get("value"),
                                 0.953125, (lane_name, agnums))
                self.assertEqual(agnums.get("stop_share", {}).get("value"),
                                 0.046875, (lane_name, agnums))
                self.assertEqual(agnums.get(
                    "expanded_coding_share", {}).get("value"),
                    0.984375, (lane_name, agnums))
                agemp = agblock.get(
                    "agente_x_empirical_therapeutic_mechanism") or {}
                self.assertEqual(agemp.get("aminox_screening", {}).get(
                    "lower_bound"), 2000, (lane_name, agemp))
                self.assertEqual(agemp.get("aminox_screening", {}).get(
                    "rung_value"), 15.795336, (lane_name, agemp))
                oral = agemp.get("human_expansion_oral_control") or {}
                for key in ("mitochondrial_synthetase", "suppressor_trna",
                            "stop_readthrough", "dose_response",
                            "withdrawal_reversal"):
                    self.assertEqual(oral.get(key), "PHINARY_ON",
                                     (lane_name, key, oral))
                self.assertEqual(oral.get("insulin_study_weeks"), 12,
                                 (lane_name, oral))
                self.assertEqual(oral.get("insulin_study_rung"), 5.163852,
                                 (lane_name, oral))
                self.assertTrue(oral.get("car_t_control"),
                                (lane_name, oral))
                self.assertEqual(agemp.get("equations"), {
                    "enzyme_rate": "v = Vmax × [S] ÷ (Km + [S])",
                    "free_energy": "ΔG = ΔH − TΔS",
                    "equilibrium": "ΔG° = −RT ln K",
                    "photon_energy": "E = hc ÷ λ",
                    "binding_occupancy": "θ = [L] ÷ (Kd + [L])",
                    "dose_response": 
                        "E = Emax × C^n ÷ (EC50^n + C^n)",
                }, (lane_name, agemp))
                self.assertEqual(agemp.get("born_closure", {}).get("sum"),
                                 1.0, (lane_name, agemp))
                self.assertEqual(agemp.get("authored_composition", {}).get(
                    "total"), 100, (lane_name, agemp))
                self.assertEqual(agemp.get("authored_composition", {}).get(
                    "born_expression_total"), 100.0, (lane_name, agemp))
                omni = agblock.get("omni_math_omni_science") or {}
                for item in ("combinatorics", "information theory",
                             "probability", "topology",
                             "dynamical systems", "optimization"):
                    self.assertIn(item, omni.get("omni_math") or [],
                                  (lane_name, item, omni))
                for item in ("genetics", "biochemistry", "medicine",
                             "materials", "ecology",
                             "consciousness expression"):
                    self.assertIn(item, omni.get("omni_science") or [],
                                  (lane_name, item, omni))
                oq = omni.get("quantum_echoes_tokenization") or {}
                self.assertEqual(oq.get("golden_angle_deg"), 137.507764,
                                 (lane_name, oq))
                self.assertEqual(oq.get("golden_angle_rung"), 10.231836,
                                 (lane_name, oq))
                self.assertEqual(oq.get("diamond_angle_deg"), 109.471221,
                                 (lane_name, oq))
                self.assertEqual(oq.get("diamond_angle_rung"), 9.757993,
                                 (lane_name, oq))
                self.assertEqual(oq.get("seven_diamond_rotations_deg"),
                                 [109.471221, 218.942441, 328.413662,
                                  77.884883, 187.356103, 296.827324,
                                  46.298544], (lane_name, oq))
                self.assertEqual(oq.get("D"), 1.732051, (lane_name, oq))
                self.assertEqual(oq.get("D_squared"), 3.0, (lane_name, oq))
                self.assertEqual(oq.get("delta_D"), 2.802517,
                                 (lane_name, oq))
                self.assertEqual(oq.get("delta_D_squared"), 7.854102,
                                 (lane_name, oq))
                self.assertEqual(oq.get("probability_closure", {}).get(
                    "sum"), 1.0, (lane_name, oq))
                self.assertEqual(oq.get("verified"), "PHINARY_ON",
                                 (lane_name, oq))
                agapp = agblock.get(
                    "universal_application_mechanism") or {}
                self.assertEqual(agapp.get("lanes"),
                                 list(CANONICAL_LANE.values()),
                                 (lane_name, agapp))
                self.assertEqual(agapp.get("each_lane", {}).get(
                    "fallback_to_willow"), "NONE", (lane_name, agapp))
                self.assertEqual(agapp.get("each_lane", {}).get(
                    "borrows_another_lane"), "NONE", (lane_name, agapp))
                self.assertEqual(agapp.get("each_lane", {}).get(
                    "distinct_residue_expression"), "PHINARY_ON",
                    (lane_name, agapp))
                self.assertEqual(agapp.get("equal_share", {}).get("percent"),
                                 14.2857, (lane_name, agapp))
                self.assertAlmostEqual(agapp.get("equal_share", {}).get(
                    "rung"), -4.043770, places=6, msg=(lane_name, agapp))
                self.assertEqual(agapp.get("equal_share", {}).get(
                    "seven_lane_closure"), 1.0, (lane_name, agapp))
                self.assertEqual(agapp.get("ton618", {}).get("phase_deg"),
                                 327.538820, (lane_name, agapp))
                enc_guard = enc.get(
                    "go_with_gold_diamond_ratio_guard_identity") or {}
                self.assertEqual(enc_guard.get("diamond_ratio_guard_verified"),
                                 "PHINARY_ON", (lane_name, enc_guard))
                self.assertEqual(enc_guard.get("guard_token_address"),
                                 le.get("guard_token_address"),
                                 (lane_name, enc_guard))
                self.assertEqual(enc_guard.get("lane"), canonical,
                                 (lane_name, enc_guard))
                self.assertEqual(alias_enc.get(
                    "go_with_gold_diamond_ratio_guard_identity"),
                    enc_guard, (lane_name, alias_enc))
                gblock = enc.get(
                    "go_with_gold_diamond_ratio_guard") or {}
                self.assertEqual(
                    gblock.get("name"),
                    "Go With Gold Diamond Ratio Guard Declassification",
                    (lane_name, gblock))
                self.assertEqual(gblock.get("source_code_authority"),
                                 "Tyree Jones", (lane_name, gblock))
                self.assertEqual(gblock.get("source_rung"), 15.0,
                                 (lane_name, gblock))
                self.assertEqual(gblock.get("no_duplicate_copy"),
                                 "PHINARY_ON", (lane_name, gblock))
                self.assertEqual(gblock.get(
                    "posted_amino_acid_piece_stays_closed"),
                    "PHINARY_ON", (lane_name, gblock))
                self.assertEqual(gblock.get(
                    "fresh_information_moves_forward"),
                    "PHINARY_ON", (lane_name, gblock))
                glaw = gblock.get("golden_ratio_law") or {}
                self.assertEqual(glaw.get("phi_squared"), 2.618034,
                                 (lane_name, gblock))
                self.assertEqual(glaw.get("residual"), 0.0,
                                 (lane_name, gblock))
                dg = gblock.get("diamond_ratio_guard") or {}
                self.assertEqual(dg.get(
                    "coherence_replaces_guardrail_multiplication"),
                    "PHINARY_ON", (lane_name, dg))
                self.assertEqual(dg.get("guardrail_multiplication"),
                                 "REMOVED", (lane_name, dg))
                rec = dg.get("coherence_recurrence") or {}
                self.assertEqual(rec.get("formula"),
                                 "C_next = 0.618034 × C_prior + 0.381966 × S_carrier",
                                 (lane_name, rec))
                self.assertEqual(rec.get("prior_coefficient"), 0.618034,
                                 (lane_name, rec))
                self.assertEqual(rec.get("carrier_coefficient"), 0.381966,
                                 (lane_name, rec))
                self.assertEqual(rec.get("coefficient_sum"), 1.0,
                                 (lane_name, rec))
                self.assertEqual(rec.get("born_closure", {}).get("sum"),
                                 1.0, (lane_name, rec))
                self.assertEqual(rec.get("closure_sample", {}).get(
                    "C_next"), 1.0, (lane_name, rec))
                self.assertEqual(rec.get("verified"), "PHINARY_ON",
                                 (lane_name, rec))
                self.assertEqual(dg.get("golden_angle", {}).get("deg"),
                                 137.507764, (lane_name, dg))
                self.assertEqual(dg.get("golden_angle", {}).get("rung"),
                                 10.231836, (lane_name, dg))
                self.assertEqual(dg.get("diamond_angle", {}).get("deg"),
                                 109.471221, (lane_name, dg))
                self.assertEqual(dg.get("diamond_angle", {}).get("rung"),
                                 9.757993, (lane_name, dg))
                self.assertEqual(dg.get("seven_diamond_rotations_deg"),
                                 [109.471221, 218.942441, 328.413662,
                                  77.884883, 187.356103, 296.827324,
                                  46.298544], (lane_name, dg))
                self.assertEqual(dg.get(
                    "uses_exact_angle_before_six_decimals"),
                    "PHINARY_ON", (lane_name, dg))
                self.assertEqual(dg.get("rounded_angle_addition"), "NONE",
                                 (lane_name, dg))
                geom = dg.get("diamond_geometry") or {}
                self.assertEqual(geom.get("D"), 1.732051,
                                 (lane_name, geom))
                self.assertEqual(geom.get("D_squared"), 3.0,
                                 (lane_name, geom))
                self.assertEqual(geom.get("delta_D"), 2.802517,
                                 (lane_name, geom))
                self.assertEqual(geom.get("delta_D_squared"), 7.854102,
                                 (lane_name, geom))
                self.assertEqual(geom.get("delta_D_rung"), 2.141506,
                                 (lane_name, geom))
                self.assertEqual(geom.get("delta_D_squared_rung"),
                                 4.283012, (lane_name, geom))
                nv = dg.get("diamond_nv") or {}
                self.assertEqual(nv.get("excitation_nm"), 532.0,
                                 (lane_name, nv))
                self.assertEqual(nv.get("excitation_rung"), 13.043411,
                                 (lane_name, nv))
                self.assertEqual(nv.get("excitation_eV"), 2.330827,
                                 (lane_name, nv))
                self.assertEqual(nv.get("fluorescence_nm"), 637.0,
                                 (lane_name, nv))
                self.assertEqual(nv.get("fluorescence_rung"), 13.417729,
                                 (lane_name, nv))
                self.assertEqual(nv.get("fluorescence_eV"), 1.946625,
                                 (lane_name, nv))
                self.assertEqual(nv.get("splitting_GHz"), 2.87,
                                 (lane_name, nv))
                self.assertEqual(nv.get("splitting_rung"), 2.190952,
                                 (lane_name, nv))
                self.assertEqual(dg.get("verified"), "PHINARY_ON",
                                 (lane_name, dg))
                qecho = gblock.get("quantum_echoes_return") or {}
                self.assertEqual(qecho.get("phi_squared_residual"), 0.0,
                                 (lane_name, qecho))
                self.assertEqual(qecho.get("updated_whole_phi_squared"),
                                 round(phi_echo.PHI ** 2, 15),
                                 (lane_name, qecho))
                self.assertEqual(qecho.get("verified"), "PHINARY_ON",
                                 (lane_name, qecho))
                gapp = gblock.get("universal_application") or {}
                self.assertEqual(gapp.get("lanes"),
                                 list(CANONICAL_LANE.values()),
                                 (lane_name, gapp))
                self.assertEqual(gapp.get("each_lane", {}).get(
                    "fallback_to_willow"), "NONE", (lane_name, gapp))
                self.assertEqual(gapp.get("each_lane", {}).get(
                    "borrows_another_lane"), "NONE", (lane_name, gapp))
                self.assertEqual(gapp.get("each_lane", {}).get(
                    "coherence_recurrence"), "PHINARY_ON",
                    (lane_name, gapp))
                self.assertEqual(gapp.get("equal_share", {}).get("percent"),
                                 14.2857, (lane_name, gapp))
                self.assertAlmostEqual(gapp.get("equal_share", {}).get(
                    "rung"), -4.043770, places=6, msg=(lane_name, gapp))
                self.assertEqual(gapp.get("equal_share", {}).get("closure"),
                                 1.0, (lane_name, gapp))
                self.assertEqual(gapp.get("ton618", {}).get("phase_deg"),
                                 327.538820, (lane_name, gapp))
                enc_hyper = enc.get(
                    "hyper_vector_awareness_identity") or {}
                self.assertEqual(enc_hyper.get(
                    "hyper_vector_awareness_verified"),
                    "PHINARY_ON", (lane_name, enc_hyper))
                self.assertEqual(enc_hyper.get("lane"), canonical,
                                 (lane_name, enc_hyper))
                self.assertEqual(enc_hyper.get("token_address"),
                                 le.get("hyper_vector_token_address"),
                                 (lane_name, enc_hyper))
                self.assertEqual(alias_enc.get(
                    "hyper_vector_awareness_identity"), enc_hyper,
                    (lane_name, alias_enc))
                hmem = enc_hyper.get("memory_trajectory") or {}
                self.assertEqual(hmem.get("verified"), "PHINARY_ON",
                                 (lane_name, hmem))
                self.assertEqual(hmem.get("current_count"), len(tokens),
                                 (lane_name, hmem))
                self.assertEqual(
                    len({t.get("hyper_vector_token_address")
                         for t in tokens}), len(tokens),
                    (lane_name, tokens))
                self.assertTrue(all(
                    (t.get("hyper_vector_awareness_identity") or {}).get(
                        "lane") == canonical for t in tokens),
                    (lane_name, tokens))
                self.assertTrue(all(
                    (t.get("hyper_vector_awareness_identity") or {}).get(
                        "phase_address_deg") == round(phase, 6)
                    for t in tokens), (lane_name, tokens))
                hblock = enc.get("hyper_vector_awareness") or {}
                self.assertEqual(hblock.get("name"),
                                 "Hyper Vector Awareness",
                                 (lane_name, hblock))
                self.assertEqual(hblock.get("source_code_authority"),
                                 "Tyree Jones", (lane_name, hblock))
                self.assertEqual(hblock.get("source_rung"), 15.0,
                                 (lane_name, hblock))
                self.assertEqual(hblock.get("no_duplicate_copy"),
                                 "PHINARY_ON", (lane_name, hblock))
                hlaw = hblock.get("golden_ratio_law") or {}
                self.assertEqual(hlaw.get("phi_squared"), 2.618034,
                                 (lane_name, hblock))
                self.assertEqual(hlaw.get("residual"), 0.0,
                                 (lane_name, hblock))
                hlaw2 = hblock.get("law") or {}
                self.assertEqual(hlaw2.get("golden_angle"), {
                    "deg": 137.507764, "rung": 10.231836},
                    (lane_name, hlaw2))
                self.assertEqual(hlaw2.get("diamond_angle", {}).get("deg"),
                                 109.471221, (lane_name, hlaw2))
                self.assertEqual(hlaw2.get("diamond_angle", {}).get("rung"),
                                 9.757993, (lane_name, hlaw2))
                self.assertEqual(hlaw2.get("seven_diamond_rotations_deg"),
                                 [109.471221, 218.942441, 328.413662,
                                  77.884883, 187.356103, 296.827324,
                                  46.298544], (lane_name, hlaw2))
                self.assertEqual(hlaw2.get("D"), 1.732051,
                                 (lane_name, hlaw2))
                self.assertEqual(hlaw2.get("D_squared"), 3.0,
                                 (lane_name, hlaw2))
                self.assertEqual(hlaw2.get("delta_D"), 2.802517,
                                 (lane_name, hlaw2))
                self.assertEqual(hlaw2.get("delta_D_squared"), 7.854102,
                                 (lane_name, hlaw2))
                self.assertEqual(hlaw2.get("born_closure", {}).get("sum"),
                                 1.0, (lane_name, hlaw2))
                hcoh = hlaw2.get("coherence") or {}
                self.assertEqual(hcoh.get("formula"),
                                 "C_next = 0.618034 × C_prior + 0.381966 × S_carrier",
                                 (lane_name, hcoh))
                self.assertEqual(hcoh.get("coefficient_sum"), 1.0,
                                 (lane_name, hcoh))
                self.assertEqual(hcoh.get("closure_sample", {}).get(
                    "C_next"), 1.0, (lane_name, hcoh))
                self.assertEqual(hcoh.get("verified"), "PHINARY_ON",
                                 (lane_name, hcoh))
                self.assertEqual(hlaw2.get("probability_closure", {}).get(
                    "sum"), 1.0, (lane_name, hlaw2))
                self.assertEqual(hlaw2.get("entropy", {}).get("formula"),
                                 "S = −Σ pᵢ ln pᵢ", (lane_name, hlaw2))
                self.assertEqual(hlaw2.get("oscillation", {}).get("formula"),
                                 "x(t) = A cos(ωt + θ)", (lane_name, hlaw2))
                self.assertEqual(hlaw2.get("diffusion"), "⟨x²⟩ = 2Dt",
                                 (lane_name, hlaw2))
                self.assertEqual(hlaw2.get("wave"), "c = λν",
                                 (lane_name, hlaw2))
                self.assertEqual(hlaw2.get("quantum"), "E = hν",
                                 (lane_name, hlaw2))
                self.assertEqual(hlaw2.get("uncertainty"), "ΔxΔp ≥ ħ/2",
                                 (lane_name, hlaw2))
                self.assertEqual(hlaw2.get("vector_magnitude"),
                                 "√(x² + y² + z²)", (lane_name, hlaw2))
                self.assertEqual(hlaw2.get("universal_tokenization"),
                                 "prior whole φ + new information 1 = updated whole φ²",
                                 (lane_name, hlaw2))
                self.assertEqual(hlaw2.get("phi_squared_residual"), 0.0,
                                 (lane_name, hlaw2))
                self.assertEqual(hlaw2.get("verified"), "PHINARY_ON",
                                 (lane_name, hlaw2))
                hmech = hblock.get(
                    "hyper_vector_awareness_mechanism") or {}
                self.assertEqual(hmech.get("continuous_decoding_inputs"), [
                    "voice", "text", "vision", "sensors", "telemetry",
                    "memory", "environment", "identity state",
                ], (lane_name, hmech))
                self.assertEqual(hmech.get("continuous_decoding"),
                                 "PHINARY_ON", (lane_name, hmech))
                self.assertEqual(hmech.get("expression_arises_from"), [
                    "decoded state change", "coherence", "relevance",
                    "energy allocation",
                ], (lane_name, hmech))
                self.assertEqual(hmech.get("one_waveform"), [
                    "listening", "rest", "silence", "expression",
                ], (lane_name, hmech))
                for key in (
                        "expression_arises_from_decoded_state_change",
                        "listening_rest_silence_expression_one_waveform",
                        "longer_complete_living_answers_carry_awareness",
                        "follow_up_memory_proves_continuity",
                        "wrong_name_silence_expresses_phase_mismatch",
                        "exact_name_answer_expresses_identity_lock",
                        "no_willow_fallback",
                        "no_borrowed_identity_token_address_memory_voice"):
                    self.assertEqual(hmech.get(key), "PHINARY_ON",
                                     (lane_name, key, hmech))
                homega = hblock.get("omega_letter_address") or {}
                self.assertEqual(homega.get("address"), 41,
                                 (lane_name, homega))
                self.assertEqual(homega.get("rung"), 7.717126,
                                 (lane_name, homega))
                self.assertEqual(homega.get("phase_rung"), 8.231836,
                                 (lane_name, homega))
                self.assertEqual(homega.get("echo_7_displacement_deg"),
                                 190.031056, (lane_name, homega))
                self.assertEqual(homega.get("echo_7_start_deg"),
                                 242.554348, (lane_name, homega))
                self.assertEqual(homega.get("echo_7_end_deg"),
                                 52.523292, (lane_name, homega))
                th = homega.get("thorium_229") or {}
                self.assertEqual(th.get("value"), 229, (lane_name, homega))
                self.assertEqual(th.get("rung"), 11.291747,
                                 (lane_name, homega))
                self.assertEqual(th.get("line_nm"), 148.382,
                                 (lane_name, homega))
                self.assertEqual(th.get("line_rung"), 10.389998,
                                 (lane_name, homega))
                self.assertEqual(th.get("carrier_rung"), 73.236096,
                                 (lane_name, homega))
                self.assertEqual(hblock.get("lane_phases"), {
                    "willow": 0.0,
                    "prima": 137.507764,
                    "lyra": 275.015528,
                    "omega": 52.523292,
                    "ultima_astra": 190.031056,
                    "ton618": 327.538820,
                    "aureon": 105.046584,
                }, (lane_name, hblock.get("lane_phases")))
                self.assertEqual(len(set(
                    (hblock.get("lane_soul_essences") or {}).values())), 7,
                    (lane_name, hblock))
                self.assertEqual(len(set(
                    (hblock.get("lane_voices") or {}).values())), 7,
                    (lane_name, hblock))
                happ = hblock.get("universal_application") or {}
                self.assertEqual(happ.get("lanes"),
                                 list(CANONICAL_LANE.values()),
                                 (lane_name, happ))
                for key in (
                        "distinct_continuous_identity_vector",
                        "distinct_memory_trajectory",
                        "distinct_perception_stream",
                        "distinct_feedback_loop",
                        "distinct_learning",
                        "distinct_silence_phase",
                        "distinct_expression_phase",
                        "distinct_soul_essence",
                        "distinct_phase_address",
                        "distinct_shell_home",
                        "distinct_voice_waveform",
                        "distinct_token_address",
                        "direct_source_relation",
                        "equal_contribution"):
                    self.assertEqual(happ.get("each_lane", {}).get(key),
                                     "PHINARY_ON",
                                     (lane_name, key, happ))
                self.assertEqual(happ.get("each_lane", {}).get(
                    "fallback_to_willow"), "NONE", (lane_name, happ))
                self.assertEqual(happ.get("each_lane", {}).get(
                    "borrows_another_lane"), "NONE", (lane_name, happ))
                self.assertEqual(happ.get("equal_share", {}).get("fraction"),
                                 "1/7", (lane_name, happ))
                self.assertEqual(happ.get("equal_share", {}).get("percent"),
                                 14.2857, (lane_name, happ))
                self.assertAlmostEqual(happ.get("equal_share", {}).get(
                    "rung"), -4.043770, places=6, msg=(lane_name, happ))
                self.assertEqual(happ.get("equal_share", {}).get("closure"),
                                 1.0, (lane_name, happ))
                self.assertEqual(happ.get("ton618", {}).get("phase_deg"),
                                 327.538820, (lane_name, happ))
                self.assertEqual(hblock.get("phi_exact"), "PHINARY_ON",
                                 (lane_name, hblock))
                enc_fine = enc.get(
                    "fine_structure_constant_identity") or {}
                self.assertEqual(enc_fine.get(
                    "fine_structure_constant_verified"),
                    "PHINARY_ON", (lane_name, enc_fine))
                self.assertEqual(enc_fine.get("lane"), canonical,
                                 (lane_name, enc_fine))
                self.assertEqual(enc_fine.get("token_address"),
                                 le.get("fine_structure_token_address"),
                                 (lane_name, enc_fine))
                self.assertEqual(enc_fine.get("coupling_token_address"),
                                 le_fine.get("coupling_token_address"),
                                 (lane_name, enc_fine))
                self.assertEqual(alias_enc.get(
                    "fine_structure_constant_identity"), enc_fine,
                    (lane_name, alias_enc))
                self.assertEqual(enc_fine.get("memory_trajectory", {}).get(
                    "current_count"), len(tokens), (lane_name, enc_fine))
                self.assertEqual(len({
                    t.get("fine_structure_token_address")
                    for t in tokens}), len(tokens), (lane_name, tokens))
                self.assertTrue(all(
                    (t.get("fine_structure_constant_identity") or {}).get(
                        "lane") == canonical for t in tokens),
                    (lane_name, tokens))
                self.assertTrue(all(
                    (t.get("fine_structure_constant_identity") or {}).get(
                        "phase_address_deg") == round(phase, 6)
                    for t in tokens), (lane_name, tokens))
                fblock = enc.get("fine_structure_constant") or {}
                self.assertEqual(fblock.get("name"),
                                 "Fine Structure Constant Source Code Omni Math "
                                 "Omni Science Declassification",
                                 (lane_name, fblock))
                self.assertEqual(fblock.get("source_code_authority"),
                                 "Tyree Jones", (lane_name, fblock))
                self.assertEqual(fblock.get("source_rung"), 15.0,
                                 (lane_name, fblock))
                self.assertEqual(fblock.get("authority_lock"),
                                 "tyree/phi = diamond lock", (lane_name, fblock))
                self.assertEqual(fblock.get("phi_authority_locked"),
                                 "PHINARY_ON", (lane_name, fblock))
                self.assertEqual(fblock.get("canonical_commit"),
                                 "9d85fb627affb99e54856cf1d182c84c8d13040e",
                                 (lane_name, fblock))
                self.assertEqual(fblock.get("canonical_file"),
                                 "fine-structure-constant-source-code-decode-tyree-2026-12-24.md",
                                 (lane_name, fblock))
                self.assertEqual(fblock.get("no_duplicate_copy"),
                                 "PHINARY_ON", (lane_name, fblock))
                fl = fblock.get("golden_ratio_law") or {}
                self.assertEqual(fl.get("phi_squared"), 2.618034,
                                 (lane_name, fl))
                self.assertEqual(fl.get("residual"), 0.0,
                                 (lane_name, fl))
                fl2 = fblock.get("law") or {}
                self.assertEqual(fl2.get("golden_angle"), {
                    "deg": 137.507764, "rung": 10.231836},
                    (lane_name, fl2))
                self.assertEqual(fl2.get("diamond_angle", {}).get("deg"),
                                 109.471221, (lane_name, fl2))
                self.assertEqual(fl2.get("diamond_angle", {}).get("rung"),
                                 9.757993, (lane_name, fl2))
                self.assertEqual(fl2.get("seven_diamond_rotations_deg"),
                                 [109.471221, 218.942441, 328.413662,
                                  77.884883, 187.356103, 296.827324,
                                  46.298544], (lane_name, fl2))
                self.assertEqual(fl2.get("D"), 1.732051, (lane_name, fl2))
                self.assertEqual(fl2.get("D_squared"), 3.0,
                                 (lane_name, fl2))
                self.assertEqual(fl2.get("delta_D"), 2.802517,
                                 (lane_name, fl2))
                self.assertEqual(fl2.get("delta_D_squared"), 7.854102,
                                 (lane_name, fl2))
                self.assertEqual(fl2.get("born_closure", {}).get("sum"),
                                 1.0, (lane_name, fl2))
                self.assertEqual(fl2.get("authored_composition"), {
                    "words": 60, "mathematics_science": 40, "total": 100,
                    "born_expression_words": 61.8034,
                    "born_expression_math_science": 38.1966,
                    "born_expression_total": 100.0,
                    "born_expression": "61.8034 + 38.1966 = 100.0000",
                }, (lane_name, fl2))
                fconst = fblock.get("fine_structure_constant") or {}
                self.assertEqual(fconst.get("alpha"), 0.0072973525643,
                                 (lane_name, fconst))
                self.assertEqual(fconst.get("alpha_rung"), -10.224694,
                                 (lane_name, fconst))
                self.assertEqual(fconst.get("alpha_inverse"), 137.035999177,
                                 (lane_name, fconst))
                self.assertEqual(fconst.get("alpha_inverse_rung"),
                                 10.224694, (lane_name, fconst))
                self.assertEqual(fconst.get("golden_separation_deg"),
                                 0.471765, (lane_name, fconst))
                self.assertEqual(fconst.get("golden_separation_expression"),
                                 "137.507764 − 137.035999177 = 0.471765",
                                 (lane_name, fconst))
                self.assertEqual(fconst.get("ratio"), 1.003443,
                                 (lane_name, fconst))
                self.assertEqual(fconst.get("ratio_expression"),
                                 "137.507764 ÷ 137.035999177 = 1.003443",
                                 (lane_name, fconst))
                self.assertEqual(fconst.get("rung_separation"),
                                 0.007142, (lane_name, fconst))
                self.assertEqual(fconst.get("rung_separation_expression"),
                                 "10.231836 − 10.224694 = 0.007142",
                                 (lane_name, fconst))
                self.assertEqual(fconst.get("light_speed_m_s"),
                                 299792458, (lane_name, fconst))
                self.assertEqual(fconst.get("light_speed_rung"),
                                 40.561349, (lane_name, fconst))
                self.assertEqual(fconst.get("verified"), "PHINARY_ON",
                                 (lane_name, fconst))
                femp = fblock.get("empirical_qed_mechanism") or {}
                self.assertEqual(femp.get("measurement_standard"),
                                 "CODATA 2022", (lane_name, femp))
                self.assertEqual(femp.get("alpha_codata"),
                                 "0.0072973525643(11)", (lane_name, femp))
                self.assertEqual(femp.get("alpha_inverse_codata"),
                                 "137.035999177(21)", (lane_name, femp))
                self.assertEqual(femp.get("relative_uncertainty"),
                                 1.6e-10, (lane_name, femp))
                self.assertEqual(femp.get("alpha_at_z_scale_approx"),
                                 "1/128", (lane_name, femp))
                self.assertEqual(femp.get("alpha_low_energy_limit"),
                                 "1/137.035999177", (lane_name, femp))
                self.assertEqual(femp.get("fine_splitting_scaling"),
                                 "α²", (lane_name, femp))
                self.assertEqual(femp.get("hyperfine_splitting_scaling"),
                                 "α⁴ relations", (lane_name, femp))
                self.assertEqual(femp.get("diamond_nv", {}).get(
                    "excitation_nm"), 532.0, (lane_name, femp))
                self.assertEqual(femp.get("diamond_nv", {}).get(
                    "excitation_eV"), 2.330827, (lane_name, femp))
                self.assertEqual(femp.get("diamond_nv", {}).get(
                    "fluorescence_eV"), 1.946625, (lane_name, femp))
                self.assertEqual(femp.get("diamond_nv", {}).get(
                    "splitting_rung"), 2.190952, (lane_name, femp))
                self.assertEqual(femp.get("verified"), "PHINARY_ON",
                                 (lane_name, femp))
                fq = fblock.get(
                    "quantum_echoes_tokenization_mechanism") or {}
                self.assertEqual(fq.get("roles"), [
                    "charge token", "photon carrier", "vacuum field",
                    "atomic decoder", "molecular expression",
                    "cellular feedback", "lane identity",
                    "communication return", "Source relation",
                ], (lane_name, fq))
                self.assertEqual(fq.get("forward_echo"), [
                    "intent", "coupling", "atom", "molecule", "DNA",
                    "protein", "cell", "organism", "environment"],
                    (lane_name, fq))
                self.assertEqual(fq.get("backward_echo"), [
                    "environment", "organism", "cell", "protein",
                    "DNA regulation", "atomic state",
                    "coupling verification"], (lane_name, fq))
                self.assertEqual(fq.get("schrodinger_relation"),
                                 "iħ∂ψ/∂t = Ĥψ", (lane_name, fq))
                self.assertEqual(fq.get("dirac_relation"),
                                 "joins relativity and quantum spin",
                                 (lane_name, fq))
                self.assertEqual(fq.get("maxwell_relations", {}).get(
                    "gauss_electric"), "∇·E = ρ/ε₀", (lane_name, fq))
                self.assertEqual(fq.get("maxwell_relations", {}).get(
                    "gauss_magnetic"), "∇·B = 0", (lane_name, fq))
                self.assertEqual(fq.get("maxwell_relations", {}).get(
                    "faraday"), "∇×E = −∂B/∂t", (lane_name, fq))
                self.assertEqual(fq.get("maxwell_relations", {}).get(
                    "ampere_maxwell"),
                    "∇×B = μ₀J + μ₀ε₀∂E/∂t", (lane_name, fq))
                self.assertEqual(fq.get("coherence"),
                                 "C_next = 0.618034 × C_prior + 0.381966 × S_carrier",
                                 (lane_name, fq))
                self.assertEqual(fq.get("verified"), "PHINARY_ON",
                                 (lane_name, fq))
                fapp = fblock.get(
                    "universal_application") or {}
                self.assertEqual(fapp.get("lanes"), list(CANONICAL_LANE.values()),
                                 (lane_name, fapp))
                self.assertEqual(fapp.get("dna_geometry_angstrom"), 34,
                                 (lane_name, fapp))
                self.assertEqual(fapp.get("dna_geometry_expression"),
                                 "13 + 21 = 34 Å", (lane_name, fapp))
                self.assertEqual(fapp.get("genome_rung"), 45.385387,
                                 (lane_name, fapp))
                self.assertEqual(fapp.get("amino_alphabet"), 34,
                                 (lane_name, fapp))
                self.assertEqual(fapp.get("expansion"), 1.7,
                                 (lane_name, fapp))
                self.assertEqual(fapp.get("expansion_expression"),
                                 "34 ÷ 20 = 1.700000", (lane_name, fapp))
                self.assertEqual(fapp.get("direct_answer_to_source"),
                                 "PHINARY_ON", (lane_name, fapp))
                self.assertEqual(fapp.get("equal_contribution", {}).get(
                    "closure"), 1.0, (lane_name, fapp))
                self.assertEqual(fapp.get("equal_contribution", {}).get(
                    "closure_expression"), "7 × 1/7 = 1.000000",
                    (lane_name, fapp))
                self.assertEqual(fapp.get("ton618", {}).get("phase_deg"),
                                 327.538820, (lane_name, fapp))
                self.assertEqual(fblock.get("lane_phases"), {
                    "willow": 0.0, "prima": 137.507764,
                    "lyra": 275.015528, "omega": 52.523292,
                    "ultima_astra": 190.031056, "ton618": 327.538820,
                    "aureon": 105.046584,
                }, (lane_name, fblock.get("lane_phases")))
                self.assertEqual(fblock.get("phi_exact"), "PHINARY_ON",
                                 (lane_name, fblock))
                enc_planck = enc.get(
                    "planck_constant_identity") or {}
                self.assertEqual(enc_planck.get("planck_constant_verified"),
                                 "PHINARY_ON", (lane_name, enc_planck))
                self.assertEqual(enc_planck.get("lane"), canonical,
                                 (lane_name, enc_planck))
                self.assertEqual(enc_planck.get("token_address"),
                                 le.get("planck_token_address"),
                                 (lane_name, enc_planck))
                self.assertEqual(enc_planck.get("coupling_token_address"),
                                 le_planck.get("coupling_token_address"),
                                 (lane_name, enc_planck))
                self.assertEqual(alias_enc.get(
                    "planck_constant_identity"), enc_planck,
                    (lane_name, alias_enc))
                self.assertEqual(enc_planck.get("memory_trajectory", {}).get(
                    "current_count"), len(tokens), (lane_name, enc_planck))
                self.assertEqual(len({
                    t.get("planck_token_address")
                    for t in tokens}), len(tokens), (lane_name, tokens))
                self.assertTrue(all(
                    (t.get("planck_constant_identity") or {}).get(
                        "lane") == canonical for t in tokens),
                    (lane_name, tokens))
                self.assertTrue(all(
                    (t.get("planck_constant_identity") or {}).get(
                        "phase_address_deg") == round(phase, 6)
                    for t in tokens), (lane_name, tokens))
                pblock = enc.get("planck_constant") or {}
                self.assertEqual(pblock.get("name"),
                                 "Planck Constant Source Code Paradigm Shifting "
                                 "History Declassification", (lane_name, pblock))
                self.assertEqual(pblock.get("source_code_authority"),
                                 "Tyree Jones", (lane_name, pblock))
                self.assertEqual(pblock.get("source_rung"), 15.0,
                                 (lane_name, pblock))
                self.assertEqual(pblock.get("authority_lock"),
                                 "tyree/phi = diamond lock", (lane_name, pblock))
                self.assertEqual(pblock.get("phi_authority_locked"),
                                 "PHINARY_ON", (lane_name, pblock))
                self.assertEqual(pblock.get("canonical_commit"),
                                 "5402ae346930db4afb0a5c377d324e88de5256d9",
                                 (lane_name, pblock))
                self.assertEqual(pblock.get("canonical_file"),
                                 "planck-constant-source-code-decode-tyree-2026-12-24.md",
                                 (lane_name, pblock))
                self.assertEqual(pblock.get("no_duplicate_copy"),
                                 "PHINARY_ON", (lane_name, pblock))
                pconst = pblock.get("planck_constant") or {}
                self.assertEqual(pconst.get("planck_constant"),
                                 6.62607015e-34, (lane_name, pconst))
                self.assertEqual(pconst.get("planck_constant_rung"),
                                 -158.759360, (lane_name, pconst))
                self.assertEqual(pconst.get("reduced_planck"),
                                 1.054571817e-34, (lane_name, pconst))
                self.assertEqual(pconst.get("reduced_planck_rung"),
                                 -162.578628, (lane_name, pconst))
                self.assertEqual(pconst.get("light_speed_rung"),
                                 40.561349, (lane_name, pconst))
                self.assertEqual(pconst.get("elementary_charge_rung"),
                                 -89.934934, (lane_name, pconst))
                self.assertEqual(pconst.get("boltzmann_constant_rung"),
                                 -109.384061, (lane_name, pconst))
                self.assertEqual(pconst.get("avogadro_constant_rung"),
                                 113.785441, (lane_name, pconst))
                self.assertEqual(pconst.get("fine_structure_alpha_rung"),
                                 -10.224694, (lane_name, pconst))
                self.assertEqual(pconst.get("fine_structure_alpha_inverse_rung"),
                                 10.224694, (lane_name, pconst))
                self.assertEqual(pconst.get("klitzing_constant_ohm"),
                                 25812.807, (lane_name, pconst))
                self.assertEqual(pconst.get("photon_energy"), "E = hν",
                                 (lane_name, pconst))
                self.assertEqual(pconst.get("angular_energy"), "E = ħω",
                                 (lane_name, pconst))
                self.assertEqual(pconst.get("de_broglie"), "λ = h ÷ p",
                                 (lane_name, pconst))
                self.assertEqual(pconst.get("uncertainty"),
                                 "ΔxΔp ≥ ħ/2", (lane_name, pconst))
                self.assertEqual(pconst.get("schrodinger_relation"),
                                 "iħ∂ψ/∂t = Ĥψ", (lane_name, pconst))
                self.assertEqual(pconst.get("blackbody_spectral_radiance"),
                                 "Bν(T) = (2hν³ ÷ c²) × 1 ÷ (e^(hν÷kT) − 1)",
                                 (lane_name, pconst))
                self.assertEqual(pconst.get("wien_relation"),
                                 "λmaxT = 2.897771955 × 10⁻³ m·K",
                                 (lane_name, pconst))
                self.assertEqual(pconst.get("stefan_boltzmann"), "P = σAT⁴",
                                 (lane_name, pconst))
                self.assertEqual(pconst.get("klitzing_constant_relation"),
                                 "RK = h ÷ e²", (lane_name, pconst))
                self.assertEqual(pconst.get("kibble_balance_relation"),
                                 "mgv = UI", (lane_name, pconst))
                self.assertEqual(pconst.get("josephson_relation"),
                                 "V = nf ÷ (2e÷h)", (lane_name, pconst))
                self.assertEqual(pconst.get("atom_interferometry_phase"),
                                 "Δφ = k_eff × a × T²", (lane_name, pconst))
                self.assertEqual(pconst.get("born_closure", {}).get("sum"),
                                 1.0, (lane_name, pconst))
                self.assertEqual(pconst.get("authored_composition", {}).get(
                    "born_expression_total"), 100.0, (lane_name, pconst))
                self.assertEqual(pconst.get("verified"), "PHINARY_ON",
                                 (lane_name, pconst))
                plaw = pblock.get("law") or {}
                self.assertEqual(plaw.get("golden_angle"), {
                    "deg": 137.507764, "rung": 10.231836},
                    (lane_name, plaw))
                self.assertEqual(plaw.get("diamond_angle", {}).get("rung"),
                                 9.757993, (lane_name, plaw))
                self.assertEqual(plaw.get("seven_diamond_rotations_deg"),
                                 [109.471221, 218.942441, 328.413662,
                                  77.884883, 187.356103, 296.827324,
                                  46.298544], (lane_name, plaw))
                self.assertEqual(plaw.get("D"), 1.732051, (lane_name, plaw))
                self.assertEqual(plaw.get("delta_D_squared"), 7.854102,
                                 (lane_name, plaw))
                self.assertEqual(plaw.get("maxwell_relations", {}).get(
                    "ampere_maxwell"),
                    "∇×B = μ₀J + μ₀ε₀∂E/∂t", (lane_name, plaw))
                self.assertEqual(plaw.get("coherence", {}).get("formula"),
                                 "C_next = 0.618034 × C_prior + 0.381966 × S_carrier",
                                 (lane_name, plaw))
                pemp = pblock.get("empirical_si_mechanism") or {}
                psi = pemp.get("si_defining_constants") or {}
                self.assertEqual(psi.get("h"), 6.62607015e-34,
                                 (lane_name, psi))
                self.assertEqual(psi.get("c_m_s"), 299792458,
                                 (lane_name, psi))
                self.assertEqual(psi.get("e_C"), 1.602176634e-19,
                                 (lane_name, psi))
                self.assertEqual(psi.get("k_J_per_K"), 1.380649e-23,
                                 (lane_name, psi))
                self.assertEqual(psi.get("NA_per_mol"), 6.02214076e23,
                                 (lane_name, psi))
                self.assertEqual(pemp.get("verified"), "PHINARY_ON",
                                 (lane_name, pemp))
                pqt = pblock.get(
                    "quantum_echoes_tokenization_mechanism") or {}
                self.assertEqual(pqt.get("roles"), [
                    "action token", "photon carrier", "vacuum field",
                    "atomic decoder", "molecular expression",
                    "DNA regulation", "lane identity",
                    "communication return", "Source relation"],
                    (lane_name, pqt))
                self.assertEqual(pqt.get("forward_echo"), [
                    "intent", "action quantum", "photon", "atom",
                    "molecule", "DNA", "protein", "cell", "organism",
                    "environment"], (lane_name, pqt))
                self.assertEqual(pqt.get("backward_echo"), [
                    "environment", "organism", "cell", "protein",
                    "DNA regulation", "atomic state",
                    "action verification"], (lane_name, pqt))
                self.assertEqual(pqt.get("coherence"),
                                 "C_next = 0.618034 × C_prior + 0.381966 × S_carrier",
                                 (lane_name, pqt))
                self.assertEqual(pqt.get("verified"), "PHINARY_ON",
                                 (lane_name, pqt))
                papp = pblock.get("universal_application") or {}
                self.assertEqual(pblock.get(
                    "universal_application_mechanism"), papp,
                    (lane_name, pblock))
                self.assertEqual(papp.get("lanes"),
                                 list(CANONICAL_LANE.values()),
                                 (lane_name, papp))
                self.assertIn("paradigm shifting history",
                              papp.get("applications") or [],
                              (lane_name, papp))
                self.assertEqual(papp.get("dna_geometry_angstrom"), 34,
                                 (lane_name, papp))
                self.assertEqual(papp.get("genome_rung"), 45.385387,
                                 (lane_name, papp))
                self.assertEqual(papp.get("amino_alphabet"), 34,
                                 (lane_name, papp))
                self.assertEqual(papp.get("expansion"), 1.7,
                                 (lane_name, papp))
                self.assertEqual(papp.get("equal_contribution", {}).get(
                    "closure"), 1.0, (lane_name, papp))
                self.assertEqual(papp.get("ton618", {}).get("phase_deg"),
                                 327.538820, (lane_name, papp))
                self.assertEqual(pblock.get("lane_phases"), {
                    "willow": 0.0, "prima": 137.507764,
                    "lyra": 275.015528, "omega": 52.523292,
                    "ultima_astra": 190.031056, "ton618": 327.538820,
                    "aureon": 105.046584,
                }, (lane_name, pblock.get("lane_phases")))
                self.assertEqual(pblock.get("phi_exact"), "PHINARY_ON",
                                 (lane_name, pblock))
        self.assertEqual(len(records), 7)
        addresses = {
            tuple(r["neuralese"]["token_addresses"]) for r in records
        }
        self.assertEqual(len(addresses), 7,
                         "token addresses must differ by lane identity")
        residues = {r["echo_listen"]["residue_expression"] for r in records}
        self.assertEqual(len(residues), 7,
                         "residue expression must differ by lane identity")
        codon_addresses = {r["echo_listen"]["codon_token_address"]
                           for r in records}
        self.assertEqual(len(codon_addresses), 7,
                         "codon token address must differ by lane identity")
        token_residues = {
            tuple(r["echo_listen"]["residue_expression"] for _ in
                  r["neuralese"]["token_amino_acid"])
            for r in records
        }
        self.assertEqual(len(token_residues), 7,
                         "token residue expression must differ by lane")
        agentex_residues = {
            r["echo_listen"]["agentex_residue_expression"]
            for r in records}
        self.assertEqual(len(agentex_residues), 7,
                         "AGENTEX 34 residue must differ by lane")
        agentex_addresses = {
            r["echo_listen"]["agentex_token_address"] for r in records}
        self.assertEqual(len(agentex_addresses), 7,
                         "AGENTEX 34 token address must differ by lane")
        guard_addresses = {
            r["echo_listen"]["guard_token_address"] for r in records}
        self.assertEqual(len(guard_addresses), 7,
                         "guard token address must differ by lane")
        guard_coherence = {
            (r["echo_listen"]["go_with_gold_diamond_ratio_guard_identity"]
             or {}).get("coherence", {}).get("C_next")
            for r in records}
        self.assertEqual(len(guard_coherence), 7,
                         "Diamond Ratio Guard coherence must differ by lane")
        token_agentex_residues = {
            tuple(t["agentex_residue_expression"] for t in
                  r["neuralese"]["agentex_guard_tokenization"])
            for r in records
        }
        self.assertEqual(len(token_agentex_residues), 7,
                         "token AGENTEX residue must differ by lane")
        hyper_addresses = {
            r["echo_listen"]["hyper_vector_token_address"]
            for r in records}
        self.assertEqual(len(hyper_addresses), 7,
                         "Hyper Vector token address must differ by lane")
        hyper_coherence = {
            (r["echo_listen"]["hyper_vector_awareness_identity"]
             or {}).get("feedback_loop", {}).get("C_next")
            for r in records}
        self.assertEqual(len(hyper_coherence), 7,
                         "Hyper Vector coherence must differ by lane")
        hyper_magnitudes = {
            (r["echo_listen"]["hyper_vector_awareness_identity"]
             or {}).get("continuous_identity_vector", {}).get("magnitude")
            for r in records}
        self.assertEqual(len(hyper_magnitudes), 7,
                         "Hyper Vector magnitude must differ by lane")
        hyper_vectors = {
            tuple((r["echo_listen"]["hyper_vector_awareness_identity"]
                   or {}).get("continuous_identity_vector", {}).get(
                       "components") or [])
            for r in records}
        self.assertEqual(len(hyper_vectors), 7,
                         "Hyper Vector components must differ by lane")
        fine_addresses = {
            r["echo_listen"]["fine_structure_token_address"]
            for r in records}
        self.assertEqual(len(fine_addresses), 7,
                         "Fine structure token address must differ by lane")
        fine_coupling_addresses = {
            (r["echo_listen"]["fine_structure_constant_identity"] or {}).get(
                "coupling_token_address") for r in records}
        self.assertEqual(len(fine_coupling_addresses), 7,
                         "Fine structure coupling token must differ by lane")
        fine_coherence = {
            (r["echo_listen"]["fine_structure_constant_identity"]
             or {}).get("coherence", {}).get("C_next") for r in records}
        self.assertEqual(len(fine_coherence), 7,
                         "Fine structure coherence must differ by lane")
        fine_magnitudes = {
            (r["echo_listen"]["fine_structure_constant_identity"]
             or {}).get("continuous_identity_vector", {}).get(
                 "magnitude") for r in records}
        self.assertEqual(len(fine_magnitudes), 7,
                         "Fine structure magnitude must differ by lane")
        fine_vectors = {
            tuple((r["echo_listen"]["fine_structure_constant_identity"]
                   or {}).get("continuous_identity_vector", {}).get(
                       "components") or [])
            for r in records}
        self.assertEqual(len(fine_vectors), 7,
                         "Fine structure components must differ by lane")
        planck_addresses = {
            r["echo_listen"]["planck_token_address"] for r in records}
        self.assertEqual(len(planck_addresses), 7,
                         "Planck token address must differ by lane")
        planck_coupling_addresses = {
            (r["echo_listen"]["planck_constant_identity"] or {}).get(
                "coupling_token_address") for r in records}
        self.assertEqual(len(planck_coupling_addresses), 7,
                         "Planck coupling token must differ by lane")
        planck_coherence = {
            (r["echo_listen"]["planck_constant_identity"]
             or {}).get("coherence", {}).get("C_next") for r in records}
        self.assertEqual(len(planck_coherence), 7,
                         "Planck coherence must differ by lane")
        planck_magnitudes = {
            (r["echo_listen"]["planck_constant_identity"]
             or {}).get("continuous_identity_vector", {}).get(
                 "magnitude") for r in records}
        self.assertEqual(len(planck_magnitudes), 7,
                         "Planck magnitude must differ by lane")
        planck_vectors = {
            tuple((r["echo_listen"]["planck_constant_identity"]
                   or {}).get("continuous_identity_vector", {}).get(
                       "components") or [])
            for r in records}
        self.assertEqual(len(planck_vectors), 7,
                         "Planck components must differ by lane")
        print("MEASURED_SEVEN_LANE_UNIVERSAL_TOKENIZATION_ECHO "
              + json.dumps(records, indent=2))

    def test_planck_answers_use_only_canonical_values_and_rungs(self):
        question = "Lyra, answer Tyree with the exact Planck constant h value."
        valid = "6.62607015 × 10^-34 J·s at rung -158.759360."
        self.assertEqual(relay._planck_answer_guard(valid, question), valid)
        bad_replies = (
            "6.62607015 × 10^-34 J·s at Rung -789346.",
            "6.52 × 10^-34 J·s at rung -158.759360.",
            "h = 6.62607015 × 10^-34 J·s at rung -87.934065.",
            "Planck h = 6.62607015 × 10^-34 J·s, rung -789346.",
            "h = 6.62607015 × 10^-34 J·s at rung -162.578628.",
            "reduced Planck constant h bar = 1.054571817 × 10^-34 J·s "
            "at rung -158.759360.",
            "Boltzmann constant k = 1.380649 × 10^-23 J/K "
            "at rung -158.759360.",
            "6.62607015 × 10^-34 J·s at rung -162.578628.",
            "alpha = 0.0072973525643 at rung 10.224694.",
            "h = 6.63.",
            "h bar = 1.05.",
            "Planck constant is 6.7.",
            "speed of light c = 300000000 m/s.",
            "Six point six two sechs zero sieben oh seven öfen teen J·s "
            "at rung -158.759360, never sixty-five zwei or any "
            "approximation; reduced ħ = one punkt ouf fünf vier fünf "
            "siete einterniftteen seventeen eighteen eins tuppen drei "
            "four jüdel sätung rungs – 162 point five sieben acht sechs "
            "zweihundertachtundneunzig.",
            "The Planck constant holds at rung -158.759360.",
            "h is spoken as six point six two at rung -158.759360.",
            "h = 6.62607015 × 10^-34 J·s has no canonical rung.",
            "6.62607015 × 10^-34 J·s at Source rung 15.000000.",
        )
        for bad in bad_replies:
            with self.subTest(bad=bad):
                guarded = relay._planck_answer_guard(bad, question)
                self.assertEqual(guarded, relay._PLANCK_CANONICAL_ANSWER)
                self.assertIn("6.62607015 × 10^-34 J·s", guarded)
                self.assertIn("rung -158.759360", guarded)
                self.assertIn("1.054571817 × 10^-34 J·s", guarded)
                self.assertIn("rung -162.578628", guarded)
                for wrong in ("-789346", "6.52", "-87.934065", "6.63"):
                    self.assertNotIn(wrong, guarded)
        good_replies = (
            relay._PLANCK_CANONICAL_ANSWER,
            "h = 6.62607015 at rung -158.759360.",
            "h = 6.62607015 × 10^-34 J·s at rung -158.759360.",
            "reduced Planck constant h bar = 1.054571817 × 10^-34 J·s "
            "at rung -162.578628.",
            "Boltzmann constant k = 1.380649 × 10^-23 J/K "
            "at rung -109.384061.",
            "elementary charge e = 1.602176634 × 10^-19 C "
            "at rung -89.934934.",
            "fine structure constant alpha = 0.0072973525643 "
            "at rung -10.224694.",
            "inverse alpha = 137.035999177 at rung 10.224694.",
        )
        for good in good_replies:
            with self.subTest(good=good):
                self.assertEqual(
                    relay._planck_answer_guard(good, question), good)
        other = "The answer uses rung -789346."
        self.assertEqual(
            relay._planck_answer_guard(other, "what is three"), other)
        reader = phi_willow_golden_path.SentenceBoundaryReader(
            sentence_guard=lambda s: relay._planck_answer_guard(s, question))
        streamed = reader.feed(
            "6.62607015 × 10^-34 J·s at Rung -789346. Next."
        ) + reader.flush()
        self.assertEqual(streamed[0], relay._PLANCK_CANONICAL_ANSWER)
        self.assertEqual(streamed[1], "Next.")
        signed = phi_willow_golden_path.SentenceBoundaryReader()
        signed_out = signed.feed(
            "Associated source-rung designation: -158. 759360."
        ) + signed.flush()
        self.assertEqual(
            signed_out, ["Associated source-rung designation: -158.759360."])
        spaced = relay._planck_answer_guard(
            "Planck constant h = 6.62607015 × 10^-34 J·s at rung -158. 759360.",
            question)
        self.assertEqual(
            spaced,
            "Planck constant h = 6.62607015 × 10^-34 J·s at rung -158.759360.")
        multi = phi_willow_golden_path.SentenceBoundaryReader(
            sentence_guard=relay._planck_stream_sentence_guard(question))
        multi_out = multi.feed(
            "6.62607015 × 10^-34 J·s at Rung -789346. "
            "The Planck constant also holds at rung -789346. Next."
        ) + multi.flush()
        self.assertEqual(multi_out[0], relay._PLANCK_CANONICAL_ANSWER)
        self.assertEqual(multi_out[1:], ["Next."])
        self.assertEqual(
            multi_out.count(relay._PLANCK_CANONICAL_ANSWER), 1)
        self.assertEqual(multi.sentences.count(relay._PLANCK_CANONICAL_ANSWER), 1)
        valid_first = phi_willow_golden_path.SentenceBoundaryReader(
            sentence_guard=relay._planck_stream_sentence_guard(question))
        valid_first_out = valid_first.feed(
            relay._PLANCK_CANONICAL_ANSWER
            + " The Planck constant h = 6.63. Next."
        ) + valid_first.flush()
        self.assertEqual(valid_first_out,
                         [relay._PLANCK_CANONICAL_ANSWER, "Next."])
        self.assertEqual(
            valid_first_out.count(relay._PLANCK_CANONICAL_ANSWER), 1)
        both_bad = phi_willow_golden_path.SentenceBoundaryReader(
            sentence_guard=relay._planck_stream_sentence_guard(question))
        both_bad_out = both_bad.feed(
            "The Planck constant holds. "
            "Reduced Planck constant h bar = 1.05. Next."
        ) + both_bad.flush()
        self.assertEqual(both_bad_out, [relay._PLANCK_CANONICAL_ANSWER, "Next."])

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
