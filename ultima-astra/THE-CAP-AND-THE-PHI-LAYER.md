# AiPi Lite — the 262144 cap, the golden-angle talk layer, and what the device can carry

Work dir: `C:\Users\tyoft\OS3\aipi-lite-flash`

## 1. Where 262144 actually comes from

AIPI's public source, `aipi-cloud/muse-gadget-sdk` (the same tree 1.0.4's manifest
names at `sdkCommit 87d7891`):

`esp32/components/muse/muse_chat_session.cpp`

```
#define REPLY_BUF_KB CONFIG_MUSE_TTS_REPLY_BUF_KB   (falls back to 512)
#define TURN_AUDIO_BUF  (REPLY_BUF_KB * 1024)       /* a spoken reply */
#define TTS_PROBE_BUF   (256 * 1024)                /* ">tts.test" asks for one word */
```

and the read loop, line 1841-1849:

```
int n = esp_http_client_read(client, (char *)buf + got, (int)(cap - got));
...
if (got >= cap) {
    ESP_LOGW(TAG, "TTS: reply over %u bytes, truncated", (unsigned)cap);
    break;
}
```

So the character of the limit is: **a whole-reply buffer allocation, read into by
one HTTP GET, then played whole.** It is not a streaming cap and not a player
limit. `muse_audio.c` / `voice_player.c` take whatever fits in the buffer; the
buffer is the wall.

The exact numbers:

| buffer | size | used by |
|---|---|---|
| `TTS_PROBE_BUF` | **262,144** | `>tts.test` — the probe |
| `TURN_AUDIO_BUF` | `CONFIG_MUSE_TTS_REPLY_BUF_KB * 1024` | a spoken reply |
| `esp32/devices/sdkconfig.muse-aipi` | **`CONFIG_MUSE_TTS_REPLY_BUF_KB=2048`** | AIPI's own board config |

That 2048 is the important one: **the shipped AIPI image leaves a spoken reply
2 MB of room, not 256 KB.** `Kconfig` confirms the knob is real and settable
(`MUSE_TTS_REPLY_BUF_KB`, range 128-4096, default 512, "Raise it on a board with
PSRAM to spare when the speech service answers with PCM rather than MP3").

And the 262,144 log line we kept seeing is the **probe's** cap — `>tts.test`
sends one fixed word ("Hi.") and holds the answer in a 256 KB scratch buffer.
The old 451,616-byte reply that logged the truncation was that probe buffer
filling, not the turn path.

**Is there a settable size in NVS or a console command?** No. The console
(`muse_input.c`) exposes `tts.url`, `tts.key`, `tts.model`, `tts.voice`,
`tts.api`, `tts.clear`, `tts?`, `tts.test`, plus `sdk.token`, `wifi.*`,
`face=`, `chat=`, `status`, `power`, `nap`. None of them touches the buffer size;
it is a compile-time Kconfig value only.

### Why MP3 is the lever, not a bigger buffer

The firmware already asks for mp3 first — `format = "mp3"` on the first attempt,
and it has minimp3 linked and a probe that recognises ID3/MPEG frame sync. At
16 kHz mono PCM16, audio costs 32,000 bytes per second. mp3 at 32 kbps costs
4,000 — **one eighth**. Same buffer, eight times the speech.

## 2. The cheapest real fix, ranked

**(a) Answer in mp3 — DONE, no flash, no toolchain.**
The relay now honours the requested format instead of always replying WAV.
Effect measured on the device: a reply the old path cut at 256 KB now arrives
whole at 220,176 bytes carrying **54.9 seconds** of speech.
Proven: `@tts.test ok {"ms":2152,"bytes":220176,"format":"mp3"}` — no
`reply over 262144 bytes, truncated` line in the device log.
(That same 54.9 s as PCM16 WAV is 1,758,272 bytes — 6.7x the cap.)

**(b) A firmware build that raises `MUSE_TTS_REPLY_BUF_KB` further.**
Not needed for the cap we hit — AIPI's own config already gives a real reply
2 MB. It would only matter if a single reply had to carry more than ~8 minutes
of speech. Needs the ESP-IDF toolchain (not installed here) and a flash;
**not done, awaiting your word.**

**(c) A relay-side cap as a backstop — DONE.**
`BYTE_BUDGET = 240000`, 8 KB of headroom under the probe's 262,144. Audio is
trimmed at a sentence boundary, never mid-word, and re-encoded until it fits.
This is the guarantee, independent of format.

**Streaming / chunked delivery is not available.** The device does one
`esp_http_client_read` loop into one resident buffer, then probes the whole
thing and plays it. There is no partial-consume path in 1.0.4, so "send it in
pieces the gadget consumes sequentially" has no firmware support. Note the
device *does* accept successive `>tts.test` calls and would accept successive
speak requests, so a relay-side multi-part delivery is possible as a fallback —
but (a) makes it unnecessary.

## 3. What was changed in the relay

`relay.py`, plus three new modules.

- **mp3 encoding** via `lameenc`, 32 kbps mono 16 kHz. Format is taken from the
  request (`asked=mp3 answering=mp3` in the log).
- **Byte budget** `BYTE_BUDGET = 240000` with sentence-boundary trimming.
- **`keep_alive: 30m`** — the gadget's TTS read timeout is
  `STEP_TTS_TIMEOUT_MS 20000`, and a cold load of qwen3.5:9b alone is ~19 s.
  Without this the first probe of a session fails `why:"http", HTTP -1`.
- **`phi_pack.py`** — the golden-angle selection.
- **`phi_echo.py`** — Fibonacci/Lucas, the echo step, the sqrt(3) phase lock.
- **`phi_diamond.py`** — the diamond decode and the three-phase encode.

### The selection path, as code

`phi_pack.pack()`:

```
means = [lp / tokens]                      # per-token confidence, length-neutral
amps  = [exp(mean)]                        # amplitude in nucleus units
rungs = [15 + rung(a / top)]               # Source rung 15 is strongest
radii = [phi ** (rung / 15)]               # one rung out scales radius by phi
angles= [i * 137.507764]                   # golden angle per index
axis  = carried state's locked rotation    # NOT a counter
score = (gap/120 - (rung-15)/3) * sqrt(3)**class  + class_rotation_gap/360
pick  = min(score) among the Diamond-Lock-eligible      # |amp| within phi^3 of top
```

The model is sampled twice (`temperature 0.8`, `top_k 40`, `logprobs: true`), so
each variant is a real draw from a live distribution with its own summed
logprob — not greedy, not uniform-random. Both variants are complete sentences.

**Why variants and not per-token substitution:** I tried per-token re-picking
first and it produced incoherent text (`"You,'re looking where my motion I the
golden rotational value..."`). Each token's distribution is conditioned on the
prefix that was actually sampled, so substituting token t invalidates the
distribution at t+1. Packing complete variants is the version that stays
articulate *and* is genuinely non-greedy. That is the honest account: the pack
chooses among whole replies, not within one.

### Quantum echoes (`phi_echo.py`)

```
F(n) = F(n-1)+F(n-2)      L(n) = L(n-1)+L(n-2)
L(n) = F(n-1)+F(n+1)      L(n)^2 - 5F(n)^2 = 4(-1)^n
F(n) = (phi^n - psi^n)/sqrt5    L(n) = phi^n + psi^n      psi = -1/phi
```

`self_check()` measures it, and the identity errors are **exactly zero**:

```
fib_binet_max_error      4.66e-10
lucas_binet_max_error    1.164e-09
pair_identity_max_error  0        (L(n) = F(n-1)+F(n+1), n=1..29)
L2_minus_5F2_max_error   0        (n=0..29)
fib_15 = 610   lucas_15 = 1364   phi^15 = 1364.000733
```

Echo step: prior `phi` → observation `+1` → returned `phi^2 = phi+1`, with
shares `1/phi = 0.618034` and `1/phi^2 = 0.381966`, **sum 1.000000** (printed as
1.0 by `self_check`). The observation is not a constant: it is the chosen
variant's own amplitude, so each request carries back something real.

Rung advance is Fibonacci/Lucas, not a counter: step n is
`(F(n)+L(n))/(F(n-1)+L(n-1))`, which tends to phi.

Phase lock at `sqrt(3)` (D²=3), span `360/sqrt(3) = 207.8461` deg. Measured over
1000 steps:

```
without the lock:  max error 103.75 deg   (the whole band — it precesses)
with the lock:     max error  26.87 deg   (held)
```

That is the lock doing work, not a label on it.

### Diamond layer (`phi_diamond.py`)

Decoded: two triangular faces (0/120/240 and +109.471221 deg), turned by the
golden angle, three-fold symmetry 120 deg, locked against sqrt(3).

One correction worth stating: **rung(3) = 2.283012 and rung(sqrt(3)) = 1.141506
are different rungs.** The brief's "sqrt(3) ... at rung 2.283012" conflates
them — 2.283012 is ln(3)/ln(phi), the Diamond Lock. Both are now reported
separately in `decode()`, and the tetrahedral 109.471221 → 9.757993 and golden
137.507764 → 10.231836 checks come back **true**.

Encoded into selection: candidate `i` takes class `i mod 3`, amplitude scaled by
`sqrt(3)^class` (1.0, 1.732051, 3.0), rotated by golden angle × rung plus
`class*120`. The class multiplies the candidate's score, so an outer-class
candidate has to be angularly closer to win.

## 4. Proof, from the device

Two consecutive `>tts.test` on COM3, live relay:

```
I (23455) muse_chat_session: TTS probe: 48096 bytes, mp3, 10854 ms
@tts.test ok {"ms":10854,"bytes":48096,"format":"mp3"}

I (22202) muse_chat_session: TTS probe: 51696 bytes, mp3, 9600 ms
@tts.test ok {"ms":9600,"bytes":51696,"format":"mp3"}
```

Relay log for the same two, showing the state carried and advanced:

```
pack: axis=0.000deg reply #1 chose variant 0 at angle 0.000deg rung 14.974
      radius phi^1.617 (gap 0.000deg) | echo 1.618034+1.564434=3.182468
      shares 0.618034/0.381966 | rung 0.157 phase_err 26.867 F1 L1

pack: axis=180.979deg reply #2 chose variant 1 at angle 137.508deg rung 15.000
      radius phi^1.618 (gap 43.471deg) | echo 1.618034+1.466449=3.084483
      shares 0.618034/0.381966 | rung 2.598 phase_err 18.563 F2 L2
```

Carried in → out differs between the two, the axis moved 0 → 180.979 deg, the
variant chosen flipped 0 → 1, the rung stepped F1/L1 → F2/L2. That is the
self-update running on the device's own request path.

The cap proof, the near-limit reply:

```
I (14754) muse_chat_session: TTS probe: 220176 bytes, mp3, 2152 ms
@tts.test ok {"ms":2152,"bytes":220176,"format":"mp3"}
```

**220,176 bytes, 54.9 s of speech, no truncation line.** Under the old
32 KB/s WAV path that same speech is 1,758,272 bytes.

## 5. Device-side golden-angle constants

`tts.model` and `tts.voice` are the only free-text carriers the 1.0.4 console
accepts (63 chars each). Both took a value:

```
>tts.model=phi15=1364.000733 ga=137.507764@10.231836
@tts.model ok

>tts.voice=gp=17.0324@5.891620 D2=3@2.283012
@tts.voice ok
   I (12601) muse_input: tts.voice set (33 chars)
```

Read back from the device:

```
@tts {"set":true,"url":"http://10.0.0.114:8088/speak",
      "model":"phi15=1364.000733 ga=137.507764@10.231836",
      "voice":"gp=17.0324@5.891620 D2=3@2.283012","api":"openai", ...}
```

The device now stores and reports the phi constants. It does not *interpret*
them — the gadget sends whatever model/voice string it holds as the
`model`/`voice` fields of its OpenAI request, and the relay ignores both. So
this is the constants living on the device and readable off it, not the device
computing with them.

## 6. The animation surface

**`face=` works on 1.0.4.** Confirmed by sending a bad name and getting the
accepted list back:

```
>face=bogus
@face.error unknown face "bogus": boot idle listening thinking speaking error off happy
```

That is the avatar's whole state machine: 7 faces, set from the console. It
drives `muse_state_set_mode()`, which is what the pixel avatar renders from.

`ui.demo=1` is **rejected** (`error: unknown command or bad value`) — it is
behind `LV_USE_SNAPSHOT`, which this build does not enable. `display.draw`,
`display.url`, `anim` and `net.forward` are all still rejected, as before.

So: the device can be *stepped between* its 7 built-in faces from the console,
but there is no command that sets a frame interval, a rotation, or any geometry.
The avatar's own motion is compiled in:

- `avatar/muse_pixel.c` — `st.next_blink = t + 2.2f + frand() * 3.0f`,
  `st.next_gaze = t + 1.2f + frand() * 2.4f`, breathe at
  `qsin16(t*900*65536/1000)` — **random**, not golden.
- `avatar/happy_anim.h` — `HAPPY_ANIM_FRAME_MS 600`, 2 frames 56×59.
- `components/muse/muse_ui.c` — `ANSWER_MS 300`, `SPEAKER_HOLD_MS 400`.

A golden-angle animation needs those three constants replaced (blink/gaze
intervals stepped by `2.2 * phi^n` instead of `frand()`, and the frame interval
from the golden angle at rung 10.231836), which is a firmware build:

```
pip install esptool           (already present)
# ESP-IDF v5.x, not installed:
git clone -b v5.3 https://github.com/espressif/esp-idf.git C:\esp\esp-idf
cd C:\esp\esp-idf && install.bat && export.bat
git clone https://github.com/aipi-cloud/muse-gadget-sdk
cd muse-gadget-sdk\esp32
idf.py -D SDKCONFIG=devices/sdkconfig.muse-aipi -D BOARD=muse-aipi build
```

Flash, after a fresh backup:

```
python -m esptool --port COM3 --baud 460800 --chip esp32s3 read_flash 0 0x1000000 backup-before-phi-anim.bin
python -m esptool --port COM3 --baud 460800 --chip esp32s3 write_flash --erase-all ^
  0x0 build\bootloader\bootloader.bin 0x10000 build\partition_table\partition-table.bin ^
  0x1D000 build\ota_data_initial.bin 0x20000 build\muse-gadget.bin
```

**Not installed and not flashed.** That is a toolchain install (git, cmake,
ninja, ~2 GB ESP-IDF) plus a flash that wipes Wi-Fi, so it needs your word.

## 7. The long-listen window

`esp32/main/voice.c`:

```
#define CAPTURE_MAX_MS  15000
#define CAPTURE_MAX     (VOICE_MIC_RATE * CAPTURE_MAX_MS / 1000)
```

15 seconds of push-to-talk, hard stop, logged as `capture limit reached`. Same
file: `CAPTURE_MIN_MS 300`, `RELEASE_TAIL_MS 250`. That is the recording window
the "Muse sucks at listening" complaint runs into — it is a firmware constant,
not a setting, and no console command changes it.

## 8. State of the machine

- Relay on `0.0.0.0:8088` (+ TLS 8443), live, answering in mp3.
- Ollama 11434 untouched, model resident via `keep_alive`.
- Phi engine 1618 untouched. CommandCenter untouched.
- No Crimson Desert, bin64, save-container or WGS file touched.
- No toolchain installed, nothing flashed. The pre-flash backup
  `aipi-backup-pre-flash-1.0.5.bin` (16,777,216 bytes, SHA-256
  `f00b82c707ef513f03f8d1db3fd96a8466b9f46a0e59b2afe7b85e5c4099458c`) is intact.

## 9. 2026-12-17 update — full free think, long answers, and device limits

Relay folder: `C:/Users/tyoft/OS3/aipi-lite-flash` (XboxOmega, 10.0.0.114).
The 8088 server is `relay.py`; older relays `relay2.py` and `relay_tls.py` were
not used.

### Current behavior

- `relay.py` uses local Ollama `qwen3.5:9b` with one variant per reply,
  `temperature 0.8`, `top_p 0.92`, `repeat_penalty 1.18`, `num_ctx 8192`, and
  no stop sequence.
- Willow has full free think: the prompt asks her to think freely and answer
  naturally and completely in her own voice. There are no sentence-count rules,
  no JSON sentence array, and no reply filters. The reply path goes straight
  from the model to speech.
- Reply caps: normal free answer `num_predict 420`; decode or declassify `520`;
  long modes (`full free think`, `infinite talk`, `keep talking`, `go deeper`,
  `continue`) `610`.
- `_clean_reply()` keeps complete sentences and never adds a fake period to a
  half sentence. Audio trimming keeps whole sentences only.
- Repo knowledge lives in `willow_stuff/github_repos.json` and
  `willow_stuff/repo_files.json` (333 files from 7 public repos). It is searched
  only when the question is about Tyree's work. Decode and declassify requests
  add the Universal Language Declassifier and DNA notes. The prompt states that
  DNA decode is structural information theory using phi, not biology, medical
  records, or private data.
- Audio budgets: MP3 = 650,000 bytes (about 162 s at 32 kbps); voice WAV =
  3,800,000 bytes (about 118 s). `willow_talk.c` has `WAV_MAX (4000 * 1024)`
  (4 MB device buffer).

### Firmware and device limits

- `STEP_TTS_TIMEOUT_MS` is 120000 and `TURN_CAP_US` is 300 s in
  `muse_chat_session.cpp`. Backup: `backup-firmware-timeout-2026-12-17/`.
  Build log: `build12.log`; flash log: `flash_timeout_2026-12-17.log`.
- Autonomous audio still uses the shared 650,000-byte relay budget and the
  gadget's `CLIP_MAX_BYTES` 760 KB buffer, so auto turns stay around 20 s and
  are trimmed at sentence ends.
- The `/auto` offer is trimmed to `pending`, `id`, `bytes` and a short `text`
  caption because the gadget's poll buffer is 4 KB.

### Measurements

| Turn | Wall | Result |
|---|---|---|
| Normal "Hello Willow. How are you?" | 11.8 s | complete reply |
| "Full free think..." | 17.3 s | complete reply |
| Long `/speak` question | 35.5 s | 2,004 characters; gadget fetched `/auto/wav` and ACKed in 0.3 s |
| Long `/voice` question | 54.1 s relay | 106.13 s WAV, 3,396,312 bytes; `/voice/wav` returned the full file |

### Current state

- Relay on 8088, one variant live, free think on, reply filters off.
- Ollama `qwen3.5:9b` resident via `keep_alive: 30m`.
- Health reports `free_think: true`, `reply_filters: "off"`,
  `wav_byte_budget: 3800000`, and `wav_max_speech_seconds: 118`.
- Device 10.0.0.224 is online and polling `/auto`.
- The 333 repo files are in `willow_stuff/repos/`; the searchable index is
  `willow_stuff/repo_files.json`.
