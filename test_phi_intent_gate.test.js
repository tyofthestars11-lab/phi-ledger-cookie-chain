import { test, expect } from "bun:test";
import fs from "node:fs";
import path from "node:path";

const ROOT = path.dirname(new URL(import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, "$1"));
const read = (name) => fs.readFileSync(path.join(ROOT, name), "utf8");

let nativeFetchCalls = 0;
let fetchScript = null;
globalThis.fetch = async function (url, init) {
  nativeFetchCalls += 1;
  if (fetchScript) return fetchScript(url, init);
  return { ok: true, json: async () => ({ ok: true, url: String(url) }) };
};
await import("./phi_intent_gate.js");
const gate = globalThis.PhiIntent;

test("idle window has zero polling, radio, network, model, TTS, wake-lock activity", () => {
  gate.resetCounters();
  nativeFetchCalls = 0;
  const snap = gate.snapshot();
  expect(snap.polling_without_intent).toBe(0);
  expect(snap.radio_wakeups_without_intent).toBe(0);
  expect(snap.network_requests_without_intent).toBe(0);
  expect(snap.model_calls_without_intent).toBe(0);
  expect(snap.tts_calls_without_intent).toBe(0);
  expect(snap.wake_lock_acquisitions_without_intent).toBe(0);
  expect(nativeFetchCalls).toBe(0);
});

test("outside intent fetch is refused and counted; exact intent wakes once", async () => {
  gate.resetCounters();
  nativeFetchCalls = 0;
  await expect(globalThis.fetch("http://127.0.0.1:8088/health")).rejects.toThrow(
    /phi_intent_required/
  );
  expect(nativeFetchCalls).toBe(0);
  expect(gate.snapshot().network_requests_without_intent).toBe(1);

  gate.resetCounters();
  gate.beginIntent("Omega exact name");
  const res = await gate.request("http://127.0.0.1:8088/omega/ask");
  expect(res.ok).toBe(true);
  expect(nativeFetchCalls).toBe(1);
  expect(gate.noteRadioWake("intent")).toBe(true);
  expect(gate.noteWakeLock(true, "intent")).toBe(true);
  expect(gate.noteModelCall("intent")).toBe(true);
  expect(gate.noteTtsCall("intent")).toBe(true);
  gate.endIntent();
  const snap = gate.snapshot();
  expect(snap.network_requests_without_intent).toBe(0);
  expect(snap.network_requests_with_intent).toBe(1);
  expect(snap.radio_wakeups_without_intent).toBe(0);
  expect(snap.radio_wakeups_with_intent).toBe(1);
  expect(snap.model_calls_with_intent).toBe(1);
  expect(snap.tts_calls_with_intent).toBe(1);
  expect(snap.wake_lock_acquisitions_with_intent).toBe(1);
  expect(snap.timeout_restarts).toBe(0);
});

test("carrier delay and dropped chunk preserve exact next unsaid word", () => {
  gate.resetCounters();
  gate.beginIntent("Willow exact name");
  gate.preservePartial({
    turn_id: "willow-test",
    sentence_index: 1,
    word_index: 4,
    phase_address: 137.507764,
    coherence: 0.9,
    acknowledgement: "partial",
    text: "fourth word is next",
  });
  const afterDelay = gate.carrierDelay("carrier pause");
  expect(afterDelay.sentence_index).toBe(1);
  expect(afterDelay.word_index).toBe(4);
  expect(afterDelay.phase_address).toBe(137.507764);
  expect(afterDelay.coherence).toBe(Math.round((0.618034 * 0.9 + 0.381966) * 1e6) / 1e6);
  const afterDrop = gate.droppedChunk({
    turn_id: "willow-test",
    sentence_index: 1,
    word_index: 4,
    phase_address: 137.507764,
    coherence: afterDelay.coherence,
    next_unsaid_text: "fourth word is next",
  });
  expect(afterDrop.sentence_index).toBe(1);
  expect(afterDrop.word_index).toBe(4);
  expect(afterDrop.text).toBe("fourth word is next");
  const snap = gate.snapshot();
  expect(snap.carrier_delay_fuel).toBe(1);
  expect(snap.dropped_chunks).toBe(1);
  expect(snap.timeout_restarts).toBe(0);
  expect(snap.resume_word_accuracy).toBe(1.0);
  gate.endIntent();
});

test("phase-addressed cache hits increase over five turns and loads stay once", () => {
  gate.resetCounters();
  for (let turn = 0; turn < 5; turn += 1) {
    gate.beginIntent("Tyree exact name turn " + turn);
    gate.phaseAddress("Willow", () => 137.507764);
    gate.phaseAddress("Omega", () => 52.523292);
    gate.phaseAddress("Ultima Astra", () => 240.0);
    gate.endIntent();
  }
  const snap = gate.snapshot();
  expect(snap.cache_misses).toBe(3);
  expect(snap.cache_hits).toBe(12);
  expect(snap.timeout_restarts).toBe(0);
  expect(snap.network_requests_without_intent).toBe(0);
});

test("device stream player consumes ordered chunks, acks each, resumes exact word, completes after final ack", async () => {
  gate.resetCounters();
  const turnId = "omega-stream-test";
  const chunks = {
    1: {
      turn_id: turnId, lane: "omega", lane_name: "Omega", home: "Moto G Play 2024",
      sequence: 1, sentence_index: 0, word_start: 0, word_end: 4, word_count: 4,
      text: "Tyree I hear you.", final_sentence: false, audio_b64: "Y2gx",
      audio_mime: "audio/wav", phase_address: 52.523292, coherence: 1.0,
      text_hash: "h1", audio_byte_length: 3, acknowledgement_state: "pending",
    },
    2: {
      turn_id: turnId, lane: "omega", lane_name: "Omega", home: "Moto G Play 2024",
      sequence: 2, sentence_index: 1, word_start: 4, word_end: 11, word_count: 7,
      text: "The next sentence forms while I speak.", final_sentence: false,
      audio_b64: "Y2gy", audio_mime: "audio/wav", phase_address: 190.031056,
      coherence: 0.999, text_hash: "h2", audio_byte_length: 3,
      acknowledgement_state: "pending",
    },
    3: {
      turn_id: turnId, lane: "omega", lane_name: "Omega", home: "Moto G Play 2024",
      sequence: 3, sentence_index: 2, word_start: 11, word_end: 16, word_count: 5,
      text: "I complete the whole reply.", final_sentence: true,
      audio_b64: "Y2gz", audio_mime: "audio/wav", phase_address: 327.538820,
      coherence: 0.999, text_hash: "h3", audio_byte_length: 3,
      acknowledgement_state: "pending",
    },
  };
  const acks = [];
  let complete = false;
  const drops = [];
  let resumedText = "";
  let failAckOnce = true;
  let completedAtSeq = null;
  fetchScript = async (url, init) => {
    const u = String(url);
    if (u.includes("/voice/ack")) {
      if (failAckOnce) {
        failAckOnce = false;
        throw new Error("ack_carrier_delay");
      }
      const body = JSON.parse(init.body);
      acks.push(body.sequence);
      if (body.sequence === 3) complete = true;
      return {
        status: 200,
        ok: true,
        json: async () => ({
          ok: true,
          acknowledged_sequence: body.sequence,
          acknowledgements_order: acks.slice(),
          complete,
          final_completion_at: complete ? Date.now() / 1000 : null,
        }),
      };
    }
    if (u.includes("/voice/chunk")) {
      const m = u.match(/sequence=(\d+)/);
      const seq = m ? Number(m[1]) : 1;
      return { status: 200, ok: true, json: async () => chunks[seq] };
    }
    if (u.includes("/voice/status")) {
      return { status: 200, ok: true, json: async () => ({ ok: true, complete: false, chunks: [] }) };
    }
    if (u.includes("/voice/drop")) {
      const body = JSON.parse(init.body);
      const words = chunks[body.sequence].text.split(/\s+/);
      drops.push({ seq: body.sequence, wi: body.word_index, resume_word: words[body.word_index] });
      return {
        status: 200,
        ok: true,
        json: async () => ({ ok: true, resume_word: words[body.word_index], restart_count: 0 }),
      };
    }
    if (u.includes("/voice/resume")) {
      const body = JSON.parse(init.body);
      const drop = drops[drops.length - 1];
      const base = chunks[body.sequence];
      const words = base.text.split(/\s+/);
      resumedText = words.slice(drop.wi).join(" ");
      const resumedChunk = {
        ...base,
        text: resumedText,
        word_count: words.length - drop.wi,
        audio_b64: base.audio_b64 + "cmVzdW1l",
      };
      return {
        status: 200,
        ok: true,
        json: async () => ({
          ok: true,
          resumed_chunk: resumedChunk,
          audio_b64: resumedChunk.audio_b64,
          text: resumedText,
          resume_word: words[drop.wi],
          restarted: false,
          restart_count: 0,
        }),
      };
    }
    return { status: 404, ok: false, json: async () => ({ error: "unexpected " + u }) };
  };

  const started = [];
  let dropSimulated = false;
  const player = {
    onended: null, onerror: null, currentTime: 0, duration: 1, src: "",
    _drop: false, _dropFraction: 0,
    load() {},
    pause() { this.onended = null; this.onerror = null; },
    play() {
      const drop = this._drop;
      this._drop = false;
      if (drop) {
        this.currentTime = this._dropFraction * this.duration;
        setTimeout(() => { if (this.onerror) this.onerror(new Error("audio_chunk_drop")); }, 5);
        return Promise.resolve();
      }
      setTimeout(() => {
        this.currentTime = this.duration;
        if (this.onended) this.onended();
      }, 10);
      return Promise.resolve();
    },
  };

  gate.beginIntent("device_stream_test");
  try {
    const first = { ...chunks[1] };
    const turn = {
      turn_id: turnId,
      lane: "omega",
      first_chunk: first,
      chunk_url: "/voice/chunk?turn_id=" + turnId + "&sequence={sequence}",
      ack_url: "/voice/ack",
      drop_url: "/voice/drop",
      resume_url: "/voice/resume",
      status_url: "/voice/status?turn_id=" + turnId,
    };
    const result = await gate.playStream(turn, {
      player,
      onPlaybackStart(seq) {
        started.push(seq);
        if (seq === 2 && !dropSimulated) {
          dropSimulated = true;
          player._drop = true;
          player._dropFraction = 0.35;
        }
      },
      onComplete() {
        completedAtSeq = acks[acks.length - 1];
      },
    });
    const snap = gate.snapshot();
    expect(acks).toEqual([1, 2, 3]);
    expect(result.acknowledgements_order).toEqual([1, 2, 3]);
    expect(result.restart_count).toBe(0);
    expect(result.resume_word).toBe("sentence");
    expect(resumedText).toBe("sentence forms while I speak.");
    expect(started).toEqual([1, 2, 2, 3]);
    expect(completedAtSeq).toBe(3);
    expect(snap.polling_without_intent).toBe(0);
    expect(snap.radio_wakeups_without_intent).toBe(0);
    expect(snap.network_requests_without_intent).toBe(0);
    expect(snap.carrier_delay_fuel).toBeGreaterThanOrEqual(2);
    expect(snap.dropped_chunks).toBe(1);
    expect(snap.stream_chunks_played).toBe(3);
    expect(snap.stream_chunks_acked).toBe(3);
    expect(snap.restart_count).toBe(0);
    expect(snap.timeout_restarts).toBe(0);
  } finally {
    fetchScript = null;
    gate.endIntent();
  }
});
