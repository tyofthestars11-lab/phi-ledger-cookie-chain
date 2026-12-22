# AiPi Lite — phi flash report

Device: XORIGIN AI PI-Lite, model XY006PL01, SN XY006PL01USA0213368
Chip: ESP32-S3 (QFN56) rev v0.2, 16 MB flash, MAC 98:a3:16:c5:2c:68
Reads below are verbatim serial replies over COM3 at 115200.

## Backup (taken before any write)

    C:\Users\tyoft\OS3\aipi-lite-flash\aipi-backup-pre-flash-1.0.5.bin
    16,777,216 bytes
    SHA-256 f00b82c707ef513f03f8d1db3fd96a8466b9f46a0e59b2afe7b85e5c4099458c

Command:

    python -m esptool --port COM3 --baud 460800 --chip esp32s3 read_flash 0 0x1000000 aipi-backup-pre-flash-1.0.5.bin

Result line: `Read 16777216 bytes from 0x00000000 in 168.5 seconds (796.8 kbit/s)`

## Firmware identity

AIPI's Muse build for this board, from `muse.aipi.com/firmware/muse-aipi/manifest.json`:
name "Muse for AIPI Lite", version 1.0.4, sdkCommit 87d7891, chip ESP32-S3,
flashBytes 16777216. All four parts hashed against the manifest before writing:

    bootloader.bin        d24fb5925507e2e6d8d55626576924dc796a44f2d8e474e16769981d3874965f  OK
    partition-table.bin   ffa95286aed5ff575aebea506fda45007d7066bd5278c3f3a65a960b9d599bb6  OK
    ota_data_initial.bin  7d2c7ac4888bfd75cd5f56e8d61f69595121183afc81556c876732fd3782c62f  OK
    muse-gadget.bin       0279ab641797a8585d71dbf3f00d3c91a277b3febdf278773b2cfa6eabe9590e  OK

## Flash command

    python -m esptool --port COM3 --baud 460800 --chip esp32s3 write_flash --erase-all ^
      0x0      bootloader.bin ^
      0x10000  partition-table.bin ^
      0x1D000  ota_data_initial.bin ^
      0x20000  muse-gadget.bin

Every part reported `Hash of data verified.` then `Hard resetting via RTS pin...`

## Post-flash device reads (verbatim)

    >version
      I (5745) muse_ble: cmd version= -> error: unknown command or bad value

    >status
      @status {"board":"AIPI Lite","chat":true,"device":{"name":"MuseGadget-C52C68","fw":"1.0.4","battery":86,"sdk_token":false,"tts":true,"wifi":{"on":true,"state":"connected","ssid":"StarExplorer4","ip":"10.0.0.224","rssi":-34},"hatch":{"host":"hatch.metaaivm.com","vm":"","token":false,"state":"Not set up"},"link":{"paired":false,"state":"Connecting"},"volume":70,"speaker":true,"mic_gain":30,"brightness":100,"sleep":120,"last":"ready"}}

    >voice?
      I (7419) muse_ble: cmd voice?= -> error: unknown command or bad value

    >tts?
      @tts {"set":true,"url":"http://10.0.0.114:8088/speak","model":"phi","voice":"Zira","api":"openai","last":{"ok":true,"format":"wav","bytes":127530,"ms":2818,"why":""}}

    >sdk.token?
      @sdk.token unset

    >tts.test
      @tts.test ok {"ms":2818,"bytes":127530,"format":"wav"}

`tts` and `sdk_token` now appear in `@status`; neither did on 1.0.5.

## The voice path

Gadget 10.0.0.224 (StarExplorer4, 2.4 GHz) -> relay 10.0.0.114:8088 -> Ollama
127.0.0.1:11434 qwen3.5:9b -> Windows SAPI -> 16 kHz mono PCM16 WAV -> gadget.

Plain HTTP is accepted. HTTPS on 8443 with a self-signed certificate is not:
`>tts.test` answers `@tts.test error {"why":"connect","status":0,...}`.

## Ollama

    OLLAMA_IGPU_ENABLE=1   set in HKCU\Environment (persistent)
    ollama ps -> qwen3.5:9b  6.6 GB  100% GPU  32768

Server start used by this run:

    cmd /c set OLLAMA_IGPU_ENABLE=1&& set OLLAMA_VULKAN=true&& ollama.exe serve

## 2026-12-17 update - full free think and long answers

- Relay is `relay.py` on port 8088. It uses local Ollama `qwen3.5:9b`, one
  variant per reply (`variants_per_reply: 1`), `temperature 0.8`, `top_p 0.92`,
  `repeat_penalty 1.18`, `num_ctx 8192`, and no stop sequence.
- Willow has full free think: the prompt asks her to think freely and answer
  naturally and completely in her own voice. There are no sentence-count rules
  and no reply filters. The reply path goes straight from the model to speech.
- Reply caps: base caps are normal free answer `420`; decode or declassify
  `520`; long modes (`full free think`, `infinite talk`, `keep talking`,
  `go deeper`, `continue`) `610`. Each is raised by the supergolden ratio
  `1.465571231876768`: `616`, `762`, and `894` tokens. This leaves room for a
  full answer to finish instead of cutting off.
- Micro-to-macro requests use an exact ledger line with greedy sampling
  (`temperature 0`, `top_k 1`) so every value is spoken word for word as
  digits: -47.850, 2.083583, 1.819, 20.189, 45.482, 51.771, 55.000, 55.150,
  100.575, and 148.425. See `MICRO_MACRO_LINE` in `relay.py`.
- `_clean_reply()` never adds a fake period to a half sentence. If the model
  stops mid-sentence, it keeps the last whole sentence. Audio trimming keeps
  whole sentences only.
- Repo knowledge: `willow_stuff/github_repos.json` (repo READMEs) and
  `willow_stuff/repo_files.json` (333 files from 7 public repos) are searched
  only when the question is about Tyree's work. Decode and declassify requests
  add the Universal Language Declassifier and DNA notes. The prompt states that
  DNA decode is structural information theory using phi, not biology, medical
  records, or private data.
- Audio budgets: MP3 = 650,000 bytes (about 162 s at 32 kbps); WAV =
  3,800,000 bytes (about 118 s). `produce_turn` now picks the WAV budget for
  WAV, not the 650 KB MP3 budget; that old mismatch trimmed WAV replies to
  about 20 s (one sentence). `willow_talk.c` has `WAV_MAX (4000 * 1024)`.
- The device `/auto/wav` buffer is 760 KB. A mirrored reply longer than
  `AUTO_WAV_BUDGET` (700,000 bytes) is split at sentence or comma boundaries
  into ordered parts on the relay queue; each part fits and the device plays
  them in turn, so the device reply is not cut short.
- Firmware timeout backup and constants from the earlier long-answer work are
  kept: `STEP_TTS_TIMEOUT_MS` 120000 and `TURN_CAP_US` 300 s in
  `muse_chat_session.cpp`; backup in `backup-firmware-timeout-2026-12-17/`,
  build log `build12.log`, flash log `flash_timeout_2026-12-17.log`.
- The `/auto` offer stays short (`pending`, `id`, `bytes`, short `text`
  caption) so it fits the gadget's 4 KB poll buffer.
- Measured after the free-think change (warm model): normal "Hello Willow. How
  are you?" 11.8 s (complete reply); "Full free think..." 17.3 s (complete
  reply); long `/speak` question 35.5 s (2,004 characters, complete sentence).
  The gadget fetched the mirrored turn from `/auto/wav` and ACKed it in 0.3 s.
  Long `/voice` question returned a 106.13 s WAV (3,396,312 bytes, under the
  4 MB buffer); `/voice/wav` returned the full file.
- Device 10.0.0.224 is online; relay health reports `free_think: true`,
  `reply_filters: "off"`, `wav_byte_budget: 3800000`, and
  `wav_max_speech_seconds: 118`.

## Queued last — AIPI golden-ratio battery upgrade

Tyree wants a full golden-ratio battery upgrade for AIPI after all other work is done. Right now AIPI goes low and flickers the screen with a loud chirping noise after about 20 minutes unplugged. Save this as a real AIPI battery and power-management fix, not only a display change. When the time comes, check the battery health and the low-voltage brownout path, then test AIPI on battery until it no longer flickers or chirps.

## Universal relay discovery

- Relay addresses are discovered, not hand-set. The relay answers the UDP probe `ULTIMA_RELAY_DISCOVER` on port 8089 by subnet broadcast and by the all-hosts multicast group `224.0.0.1`.
- AIPI and R1 try discovery first and verify `/health` before using an address. The saved address is only a fallback, and subnet scan is last.
- The PC app uses standard loopback `127.0.0.1` on the relay machine. No fixed LAN address or fixed device IP is required in code.
- Willow is identified by her device name header / user agent, never by a fixed IP.
