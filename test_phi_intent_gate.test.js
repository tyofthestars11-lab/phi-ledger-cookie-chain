import { test, expect } from "bun:test";
import fs from "node:fs";
import path from "node:path";

const ROOT = path.dirname(new URL(import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, "$1"));
const read = (name) => fs.readFileSync(path.join(ROOT, name), "utf8");

let nativeFetchCalls = 0;
globalThis.fetch = async function (url, init) {
  nativeFetchCalls += 1;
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

test("actual device pages and native/C paths have no idle polling timers or timeout restarts", () => {
  const omega = read("omega_motorola.html");
  const r1 = read("ultima_prima_atlas_sky.html");
  const sky = read("skydive_nv.js");
  const javaOmega = read("willow_stuff/motorola-flash/omega_app/MainActivity.java");
  const javaR1 = read("willow_stuff/r1-flash/ultima_app/MainActivity.java");
  const autoC = read("muse-gadget-sdk/esp32/components/muse/muse_auto.c");
  const voiceC = read("muse-gadget-sdk/esp32/components/muse/muse_voice.c");
  const stateC = read("muse-gadget-sdk/esp32/components/muse/muse_state.c");
  const talkC = read("muse-gadget-sdk/esp32/components/muse/willow_talk.c");
  const relaySrc = read("relay.py");

  for (const page of [omega, r1]) {
    expect(page).toContain('<script src="phi_intent_gate.js"></script>');
    expect(page).not.toMatch(/setInterval\(localAnyonAdvance/);
    expect(page).not.toMatch(/setInterval\(loadRoom/);
    expect(page).not.toMatch(/setInterval\(loadBattery/);
    expect(page).not.toMatch(/setInterval\(pollPageBuild/);
    expect(page).not.toMatch(/setInterval\(r1SelfUpdate/);
    expect(page).not.toMatch(/setInterval\(batteryLoop/);
    expect(page).not.toMatch(/setInterval\(function\(\)\{\s*if \(relayDown/);
    expect(page).not.toMatch(/setTimeout\(loadHealth/);
    expect(page).not.toMatch(/askCtrl\.abort/);
    expect(page).not.toMatch(/nativeWatchdog = setTimeout/);
  }
  expect(omega).not.toContain("setInterval(loadRoom, 1200)");
  expect(r1).not.toContain("setTimeout(batteryLoop");
  expect(sky).not.toContain("setInterval(poll, 1000)");
  expect(sky).not.toContain("function poll()");
  expect(sky).toContain("refreshBattery");

  for (const java of [javaOmega, javaR1]) {
    expect(java).not.toContain("VOICE_RETRIES");
    expect(java).not.toContain("Thread.sleep(backoffMs)");
    expect(java).not.toContain("scheduleWithFixedDelay");
    expect(java).not.toContain("mainHandler.postDelayed(this, 3000)");
    expect(java).not.toContain("mainHandler.postDelayed(earsWatchdog, 3000)");
    expect(java).toContain("acquireIntentLocks");
    expect(java).toContain("releaseIntentLocks");
    expect(java).toContain("markTyreeIntent");
  }
  expect(javaOmega).not.toMatch(/wifiLock\.acquire\(\);\s*\n\s*\} catch/);
  expect(javaOmega).toContain("No boot discovery poll");

  expect(autoC).not.toContain("vTaskDelay(pdMS_TO_TICKS(POLL_MS))");
  expect(autoC).not.toContain("#define POLL_MS 1000");
  expect(autoC).toContain("portMAX_DELAY");
  expect(autoC).toContain("muse_auto_note_intent");
  expect(autoC).toContain("xEventGroupWaitBits");

  expect(voiceC).not.toContain("muse_state_wait_awake(s_waiting ? HELD_POLL_MS : REST_BACKSTOP_MS)");
  expect(voiceC).toContain("#define REST_BACKSTOP_MS 0");
  expect(voiceC).toContain("muse_wifi_power(rest ? MUSE_WIFI_REST : MUSE_WIFI_DOZE)");
  expect(voiceC).toContain("muse_auto_note_intent()");

  expect(stateC).toContain("portMAX_DELAY");
  expect(talkC).not.toContain("for (int attempt = 0; attempt < TALK_RETRY_TRIES");
  expect(talkC).not.toContain("retry_wait(");
  expect(talkC).not.toContain("play_wav(base, id");
  expect(talkC).toMatch(/\/voice\/(wav\?id=%s&sequence=|status\?turn_id=)/);
  expect(talkC).toContain("/voice/ack");
  expect(talkC).toContain("/voice/drop");
  expect(talkC).toContain("/voice/resume");

  expect(relaySrc).toContain("phi_intent_gate.js");
  expect(relaySrc).toContain("def living_process_health");
  expect(relaySrc).toContain("golden_cooling_ladder_exact");
});
