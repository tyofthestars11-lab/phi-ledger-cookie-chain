/*
 * Copyright (c) Meta Platforms, Inc. and affiliates.
 *
 * Licensed under the Apache License, Version 2.0 (the "License");
 * you may not use this file except in compliance with the License.
 * You may obtain a copy of the License at
 *
 *     http://www.apache.org/licenses/LICENSE-2.0
 *
 * Unless required by applicable law or agreed to in writing, software
 * distributed under the License is distributed on an "AS IS" BASIS,
 * WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
 * See the License for the specific language governing permissions and
 * limitations under the License.
 */

#pragma once

#include <stdbool.h>

#include "esp_err.h"
#include "freertos/FreeRTOS.h"
#include "freertos/queue.h"

/*
 * Push-to-talk turn loop: hold -> stream speech to Hatch, release -> think -> speak.
 * Out of Hatch's reach (Wi-Fi down, say) a note is saved to PSRAM and goes once
 * it's back, on boards with PSRAM. Consumes muse_input_event_t from `queue` and
 * drives muse_state for the UI.
 */
esp_err_t muse_voice_start(QueueHandle_t queue);

/* While on (settings' Sound page), idle mic audio feeds muse_voice_monitor_db(). */
void muse_voice_set_monitor(bool on);
/* Smoothed mic level in dBFS (fast attack, slow release). */
float muse_voice_monitor_db(void);

/* Plays a short chirp at the current volume (when idle). */
void muse_voice_request_chirp(void);

/* Runs muse_audio_loopback_test() at the current volume (when idle); results go to the log. */
void muse_voice_request_loopback(void);

/* Bench test: decodes and plays a built-in MP3 reply. */
void muse_voice_request_mp3test(void);

/* One PSRAM piece of a whole reply. The pieces play back to back with no
 * pause or boundary reset, so the waveform stays continuous even when the
 * free PSRAM is split into separate blocks. */
typedef struct {
    void *alloc;       /* allocation owned and freed by the voice task */
    int16_t *pcm;      /* PCM16 start inside alloc, or ulaw bytes when is_ulaw */
    size_t frames;     /* number of mono frames in this piece */
    bool is_ulaw;      /* true: pcm points to G.711 mu-law bytes, one per frame */
} muse_clip_part_t;

/* Plays a buffer of 16 kHz mono PCM the caller already owns: PSRAM allocated,
 * freed here once it has been played. Set from any task (the autonomous
 * receiver does), played by the voice task itself so it never collides with a
 * turn's own audio. False when a turn or another clip is already playing, or
 * the buffer is unusable; on false the caller keeps and frees it.
 */
bool muse_voice_request_play(int16_t *pcm, size_t frames, const char *caption);

/* Multi-piece version of the same request; parts array and allocations are
 * freed by the voice task after the whole continuum has played. */
bool muse_voice_request_play_parts(muse_clip_part_t *parts, size_t count,
                                   const char *caption);

/* Free the idle note buffer and hold always-on ears while the auto receiver
 * fetches one whole waveform into PSRAM; release restores the ears. */
bool muse_voice_auto_reserve(void);
void muse_voice_auto_release(void);

/* Asleep with nothing to play: codecs off, Wi-Fi dozing. */
bool muse_voice_resting(void);

/* Voice notes recorded out of Hatch's reach wait to go, the oldest from the
 * last half hour: worth keeping Wi-Fi up for. */
bool muse_voice_notes_waiting(void);
