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

#include "muse_voice.h"
#include "muse_auto.h"

#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "esp_heap_caps.h"
#include "esp_log.h"
#include "esp_timer.h"
#include "freertos/idf_additions.h"
#include "freertos/task.h"
#include "sdkconfig.h"

#include "muse_adpcm.h"
#include "muse_audio.h"
#include "muse_board.h"
#include "muse_chat.h"
#include "muse_input.h"
#include "muse_mem.h"
#include "muse_settings.h"
#include "muse_state.h"
#include "muse_wifi.h"
#include "willow_talk.h"

static const char *TAG = "willow.voice";

#define MAX_SECS 120
#define TAIL_FRAMES (MUSE_AUDIO_RATE * 12 / 100)   /* capture lag + poll interval, stops before the release click */
#define MAX_FRAMES (MUSE_AUDIO_RATE * MAX_SECS)
#define MAX_KEPT_SECS 60   /* what the PSRAM note buffer holds: phase-2 listening streams
                            * live, and Willow talk records up to 60 s locally */
#define MAX_KEPT_FRAMES (MUSE_AUDIO_RATE * MAX_KEPT_SECS)
#define MIN_HELD_FRAMES (MUSE_AUDIO_RATE * 3 / 10)   /* shorter presses are taps, not speech */
#if CONFIG_MUSE_BOARD_M5STACK_CARDPUTER_ADV || CONFIG_MUSE_BOARD_AI_PASSPORT
#define PRE_CHUNKS 6                                   /* 120 ms; a 320 ms upload burst stalls on the ADV and C3 */
#else
#define PRE_CHUNKS 16                                  /* 320 ms of audio kept from before the press */
#endif
#define EAR_PHI 1.6180339887498949
#define SETTLE_CHUNKS 30   /* after Muse makes a sound, 600 ms of capture is its own tail */
#define REST_BACKSTOP_MS 0   /* no timer backstop: wait for Tyree intent only */

#if CONFIG_MUSE_HATCH
/* A note recorded while Hatch is out of reach is saved in PSRAM, and goes once it's back. */
#define HOLD_NOTES 1
#else
#define HOLD_NOTES 0   /* no PSRAM: a press needs Hatch */
#endif
#if CONFIG_MUSE_BOARD_AIPI
#define WILLOW_TALK 1   /* Willow OS: record locally, send to Willow's relay */
#else
#define WILLOW_TALK 0
#endif
#define HELD_MAX 4
#define HELD_TRIES 8                            /* then a saved note is dropped */
#define HELD_POLL_MS 0                          /* no periodic check; saved notes go on Tyree intent */
#define HELD_KEEP_US (30LL * 60 * 1000000)      /* muse_voice_notes_waiting() */
#define RETRY_MIN_US (15LL * 1000000)
#define RETRY_MAX_US (120LL * 1000000)
/* Diamond ratio: D^2 = 3, so the ratio is sqrt(3). Retry waits grow by
 * this ratio, never by binary doubling. */
#define DIAMOND_RATIO 1.7320508075688772
#define STALL_US (30LL * 1000000)               /* Hatch took none of a note this long: give up */
#define ACK_WAIT_US (30LL * 1000000)            /* asleep, waiting for the VM to have a note */

static QueueHandle_t s_queue;
static volatile bool s_monitor;
static volatile float s_monitor_db = -100.0f;
static volatile bool s_chirp;
static volatile bool s_loopback;
static volatile bool s_mp3test;

/*
 * A clip the autonomous receiver fetched (muse_voice_request_play_parts):
 * 16 kHz mono PCM in one or more PSRAM pieces, owned here once accepted.
 * The pieces are one continuous waveform and play without a gap.
 */
static muse_clip_part_t *volatile s_clip_parts;
static volatile size_t s_clip_count;
static char s_clip_caption[MUSE_CAPTION_MAX];
static portMUX_TYPE s_clip_mux = portMUX_INITIALIZER_UNLOCKED;

/* The auto receiver asks the voice task to free its idle note buffer before
 * it fetches one whole waveform. The hold pauses always-on ears until the
 * clip has played, then the ears allocate their buffer again on demand. */
static volatile bool s_auto_hold;
static volatile bool s_auto_ready;

/* ITU G.711 mu-law decode: 8-bit log PCM to linear PCM16 for playback. */
static inline int16_t ulaw_decode(uint8_t u)
{
    int t;
    u = (uint8_t)~u;
    t = ((u & 0x0F) << 3) + 0x84;
    t <<= (u & 0x70) >> 4;
    return (int16_t)((u & 0x80) ? (0x84 - t) : (t - 0x84));
}

/*
 * Pre-roll: while idle the mic keeps running into this ring, so a recording
 * can start a little before the press. People start talking as they press,
 * and the power key reports the press late.
 */
typedef struct {
#if MUSE_LOW_MEM
    muse_adpcm_t start;   /* encoder state before this chunk, to decode it alone */
    uint8_t adpcm[MUSE_AUDIO_CHUNK / 2];
#else
    int16_t pcm[MUSE_AUDIO_CHUNK];
#endif
} pre_chunk_t;

static pre_chunk_t *s_pre;   /* PRE_CHUNKS, a ring */
static size_t s_pre_next, s_pre_fill;
#if MUSE_LOW_MEM
static muse_adpcm_t s_pre_enc;
#endif
static int16_t s_chunk[MUSE_AUDIO_CHUNK];
static int s_settle;

/*
 * The note being recorded (HOLD_NOTES), kept whole in case it can't go now.
 * Streaming, Hatch has had s_sent frames of it.
 */
static int16_t *s_rec;   /* MAX_FRAMES */
static size_t s_rec_n, s_sent;
static bool s_live = true;
static bool s_tried;     /* it went to Hatch */

typedef struct {
    int16_t *pcm;
    size_t frames;
    int64_t at_us;   /* when it was recorded */
    int tries;
} held_note_t;

static int s_held_count;
static volatile bool s_waiting;        /* muse_voice_notes_waiting() */
#if HOLD_NOTES
static held_note_t s_held[HELD_MAX];   /* oldest first */
static int64_t s_next_send_us;
static int64_t s_send_backoff_us = RETRY_MIN_US;
#endif

/* The i-th oldest pre-roll chunk, into out. */
static void pre_get(size_t i, int16_t *out)
{
    const pre_chunk_t *c = &s_pre[(s_pre_next + PRE_CHUNKS - s_pre_fill + i) % PRE_CHUNKS];
#if MUSE_LOW_MEM
    muse_adpcm_t dec = c->start;
    muse_adpcm_decode_block(&dec, c->adpcm, MUSE_AUDIO_CHUNK, out);
#else
    memcpy(out, c->pcm, sizeof(c->pcm));
#endif
}

/* Call after Muse plays anything: its own sound must not become pre-roll. */
static void pre_reset(void)
{
    s_pre_fill = 0;
    s_settle = SETTLE_CHUNKS;
}

/* One 20 ms idle read: feeds the pre-roll ring and the settings mic meter. */
static void idle_capture(void)
{
    if (muse_audio_read(s_chunk, MUSE_AUDIO_CHUNK) != ESP_OK) {
        vTaskDelay(pdMS_TO_TICKS(20));
        return;
    }
    if (s_monitor) {
        float db = muse_audio_dbfs(s_chunk, MUSE_AUDIO_CHUNK);
        s_monitor_db = db > s_monitor_db ? db : s_monitor_db * 0.9f + db * 0.1f;
    }
    if (s_settle > 0) {
        s_settle--;
        return;
    }
    pre_chunk_t *c = &s_pre[s_pre_next];
#if MUSE_LOW_MEM
    c->start = s_pre_enc;
    muse_adpcm_encode_block(&s_pre_enc, s_chunk, MUSE_AUDIO_CHUNK, c->adpcm);
#else
    memcpy(c->pcm, s_chunk, sizeof(c->pcm));
#endif
    s_pre_next = (s_pre_next + 1) % PRE_CHUNKS;
    s_pre_fill = s_pre_fill < PRE_CHUNKS ? s_pre_fill + 1 : PRE_CHUNKS;
}

/* Non-blocking: returns true if an event of `type` arrived (others dropped). */
static bool got_event(muse_ptt_t type)
{
    muse_input_event_t ev;
    bool hit = false;
    while (xQueueReceive(s_queue, &ev, 0) == pdTRUE) {
        muse_state_poke();
        hit |= ev.type == type;
    }
    return hit;
}

/* Level stats of a recording, gathered chunk by chunk for the log. */
typedef struct {
    double acc;
    size_t frames;
    int peak, clipped;
    float floor_db;
    float tail_db[25];   /* the last 0.5 s, to see where speech ends and the release click lands */
    size_t chunks;
} rec_stats_t;

/* Adds one captured chunk (up to MUSE_AUDIO_CHUNK frames) to the stats. */
static void keep(rec_stats_t *st, const int16_t *pcm, size_t n)
{
    for (size_t i = 0; i < n; i++) {
        int v = abs(pcm[i]);
        st->peak = v > st->peak ? v : st->peak;
        st->clipped += v >= 32000;
        st->acc += (double)pcm[i] * pcm[i];
    }
    st->frames += n;
    if (n == MUSE_AUDIO_CHUNK) {
        float db = muse_audio_dbfs(pcm, n);
        st->floor_db = db < st->floor_db ? db : st->floor_db;
        st->tail_db[st->chunks++ % 25] = db;
    }
}

/* Gives Hatch what it has room for of the note being recorded. */
static void feed_live(void)
{
#if HOLD_NOTES
    if (s_live && s_sent < s_rec_n) {
        s_sent += muse_hatch_turn_audio_wait(s_rec + s_sent, s_rec_n - s_sent, 0);
    }
#endif
}

/* Streams the note being recorded from its start, then the rest as it comes. */
static void go_live(void)
{
    muse_hatch_turn_begin();
    s_live = s_tried = true;
    s_sent = 0;
    feed_live();
}

/* One chunk of speech: into the stats, and on to Hatch, by way of the kept note if there is one. */
static void take(rec_stats_t *st, const int16_t *pcm)
{
    keep(st, pcm, MUSE_AUDIO_CHUNK);
    if (!s_rec) {
        if (s_live) {
            muse_hatch_turn_audio(pcm, MUSE_AUDIO_CHUNK);
        }
        return;
    }
    /* The kept copy is bounded: a note longer than the buffer keeps
     * streaming live but is not added to the copy kept for a later send. */
    if (s_rec_n + MUSE_AUDIO_CHUNK <= MAX_KEPT_FRAMES) {
        memcpy(s_rec + s_rec_n, pcm, MUSE_AUDIO_CHUNK * sizeof(int16_t));
        s_rec_n += MUSE_AUDIO_CHUNK;
        feed_live();
    } else if (s_live) {
        muse_hatch_turn_audio(pcm, MUSE_AUDIO_CHUNK);
    }
}

/*
 * Records speech until release or MAX_SECS, starting with the pre-roll; *held
 * gets the part after the press. It streams to Hatch as it goes if it can.
 * If not, the note is kept in s_rec to send later, and streams from partway
 * if Hatch comes within reach. Returns false if Hatch failed the turn with no
 * kept note to fall back on (why says what failed). There is no start chirp:
 * anything played now would land on top of the first words.
 */
static bool record(bool barge_in, size_t *held, char *why, size_t cap)
{
    muse_state_set_mode(MUSE_MODE_LISTENING);
    muse_state_set_progress(0);
    s_rec_n = s_sent = 0;
    s_live = s_tried = false;
#if !WILLOW_TALK
    if (!s_rec || (muse_hatch_ready() && !s_held_count)) {
        go_live();
    }
#endif
    muse_state_set_caption((WILLOW_TALK || s_live) ? "LISTENING..." : "RECORDING...");
    bool heard = false, ok = true;
    bool gave_up = false;   /* Hatch failed this note: it's kept, and goes later */
    char text[96];
    rec_stats_t st = { 0 };

    size_t n = 0;
    if (barge_in) {
        /* Pressed during playback: the queued tail of the reply is still sounding. */
        for (int i = 0; i < SETTLE_CHUNKS; i++) {
            muse_audio_read(s_chunk, MUSE_AUDIO_CHUNK);
        }
    } else {
        for (size_t i = 0; i < s_pre_fill; i++) {
            pre_get(i, s_chunk);
            take(&st, s_chunk);
            n += MUSE_AUDIO_CHUNK;
        }
    }
    size_t pre = n;
    bool released = false;
    size_t limit = WILLOW_TALK ? MAX_KEPT_FRAMES : MAX_FRAMES;
    size_t stop_at = limit;
    while (n + MUSE_AUDIO_CHUNK <= stop_at) {
        if (muse_audio_read(s_chunk, MUSE_AUDIO_CHUNK) != ESP_OK) {
            break;
        }
        muse_state_set_level(muse_audio_level(s_chunk, MUSE_AUDIO_CHUNK));
        take(&st, s_chunk);
        /* Live transcript as the caption. A failure stops the streaming; the
         * kept note goes later, or without one the failure is the caption. */
        muse_hatch_ev_t ev;
        while (s_live && (ev = muse_hatch_turn_event(text, sizeof(text))) != MUSE_HATCH_EV_NONE) {
            if (ev == MUSE_HATCH_EV_HEARD && text[0]) {
                heard = true;
                muse_state_set_caption("%s", text);
            } else if (ev == MUSE_HATCH_EV_ERROR) {
                ESP_LOGW(TAG, "error: %s", text);
                muse_hatch_turn_cancel();
                s_live = false;
                gave_up = true;
                if (!s_rec) {
                    ok = false;
                    strlcpy(why, text, cap);
                    muse_state_set_caption("%s", text);
                }
            }
        }
        n += MUSE_AUDIO_CHUNK;
        bool tick = n % (MUSE_AUDIO_CHUNK * 5) == 0;
        if (tick && s_rec && !s_live && !gave_up && !s_held_count && !WILLOW_TALK && muse_hatch_ready()) {
            ESP_LOGI(TAG, "server in reach: streaming the note so far");
            go_live();
        }
        muse_state_set_progress((float)n / (WILLOW_TALK ? MAX_KEPT_FRAMES : MAX_FRAMES));
        if (!heard && ok && tick) {
            muse_state_set_caption("%s %.1fs", (WILLOW_TALK || s_live) ? "LISTENING" : "RECORDING",
                                   (double)n / MUSE_AUDIO_RATE);
        }
        /*
         * Capture runs 60-80 ms behind real time and people let go on their
         * last syllable, so keep going briefly after release.
         */
        if (!released && got_event(MUSE_PTT_UP)) {
            released = true;
            stop_at = n + TAIL_FRAMES < limit ? n + TAIL_FRAMES : limit;
        }
    }
    muse_state_set_level(0);
    *held = n - pre;

    char tail[160];
    int tl = 0;
    size_t shown = st.chunks < 25 ? st.chunks : 25;
    for (size_t i = st.chunks - shown; i < st.chunks; i++) {
        tl += snprintf(tail + tl, sizeof(tail) - tl, " %.0f", st.tail_db[i % 25]);
    }
    ESP_LOGI(TAG, "end levels:%s", tail);
    float rms_db = st.frames ? 10.0f * log10f((float)(st.acc / st.frames / (32768.0 * 32768.0)) + 1e-10f) : -100.0f;
    ESP_LOGI(TAG, "recorded %.2fs%s: rms %.1f dBFS, peak %.1f dBFS, floor %.1f dBFS, %d clipped, gain %d dB",
             (double)n / MUSE_AUDIO_RATE, released ? "" : " (max)", rms_db < -100.0f ? -100.0f : rms_db,
             20.0 * log10((st.peak + 1) / 32768.0), st.floor_db, st.clipped, muse_settings_mic_gain());
    return ok;
}

static void go_idle(const char *caption);

/*
 * Plays Hatch's reply as it arrives, with its text as the caption. Returns
 * true if interrupted by a new press. *delivered: the VM has the note.
 */
static bool hatch_reply(bool *delivered)
{
    muse_state_set_mode(MUSE_MODE_THINKING);
    muse_state_set_caption("SENDING VOICE NOTE");   /* until there's a transcript or reply */
    static int16_t buf[MUSE_AUDIO_CHUNK];
    static const int16_t silence[MUSE_AUDIO_CHUNK];
    char text[96];
    static char page[MUSE_CAPTION_MAX];
    bool done = false, speaking = false, replied = false;
    size_t played = 0;
    int64_t t0 = esp_timer_get_time();
    *delivered = false;
    for (;;) {
        muse_hatch_ev_t ev;
        while ((ev = muse_hatch_turn_event(text, sizeof(text))) != MUSE_HATCH_EV_NONE) {
            switch (ev) {
            case MUSE_HATCH_EV_HEARD:
                if (!speaking && !replied) {
                    muse_state_set_caption("\"%s\"", text);
                }
                break;
            case MUSE_HATCH_EV_SENT:
                *delivered = true;
                if (!speaking && !replied) {
                    muse_state_set_caption("NOTE SENT - WAITING FOR MUSE");
                }
                break;
            case MUSE_HATCH_EV_REPLY:
                replied = *delivered = true;
                /* Once speech starts, the caption follows it. The event only
                 * has room for the page's start; the page itself comes below. */
                if (!speaking && !muse_hatch_turn_caption(played, page, sizeof(page))) {
                    muse_state_set_caption("%s", text);
                }
                break;
            case MUSE_HATCH_EV_DONE:
                done = *delivered = true;
                break;
            case MUSE_HATCH_EV_ERROR:
                ESP_LOGW(TAG, "error: %s", text);
                muse_state_set_level(0);
                go_idle(text);
                return false;
            default:
                break;
            }
        }
        if (got_event(MUSE_PTT_DOWN)) {
            ESP_LOGI(TAG, "reply interrupted");
            muse_hatch_turn_cancel();
            muse_state_set_level(0);
            return true;
        }
        size_t n = muse_hatch_turn_read(buf, MUSE_AUDIO_CHUNK, speaking || done ? 0 : 20);
        if (n) {
            if (!speaking) {
                speaking = true;
                muse_state_set_mode(MUSE_MODE_SPEAKING);
                ESP_LOGI(TAG, "reply audio after %.2fs", (esp_timer_get_time() - t0) / 1e6);
            }
            muse_state_set_level(muse_audio_level(buf, n));
            muse_audio_write(buf, n);
            played += n;
        } else if (done) {
            break;
        } else if (speaking) {
            /* Between messages: keep the speaker fed so it doesn't replay stale DMA. */
            muse_state_set_level(0);
            muse_audio_write(silence, MUSE_AUDIO_CHUNK);
        }
        /* The page being said, or before the speech the reply's opening page. */
        if ((speaking || replied) && muse_hatch_turn_caption(played, page, sizeof(page))) {
            muse_state_set_caption("%s", page);
        }
    }
    muse_state_set_level(0);
    ESP_LOGI(TAG, "reply: %.2fs of audio, %.2fs total", (double)played / MUSE_AUDIO_RATE,
             (esp_timer_get_time() - t0) / 1e6);
    if (!played) {
        /* No speech (TTS unavailable): leave the reply text up for a moment. */
        vTaskDelay(pdMS_TO_TICKS(2500));
    }
    return false;
}

static void go_idle(const char *caption)
{
    muse_state_set_progress(0);
    muse_state_set_mode(MUSE_MODE_IDLE);
    muse_state_set_caption("%s", caption);
}

/* Why a press can't go to Hatch; voice notes only go there. */
#if !WILLOW_TALK
static const char *not_ready_reason(void)
{
    muse_hatch_status_t st;
    muse_hatch_status(&st);
    switch (st.state) {
    case MUSE_HATCH_NOT_SET: return "SET UP MUSE FIRST";
    case MUSE_HATCH_OFFLINE: return "NO WI-FI";
    default: return "CAN'T REACH MUSE";
    }
}
#endif

static volatile bool s_resting;

/*
 * Asleep on battery with nothing to do: power the codecs down (the loop rests
 * Wi-Fi alongside). They come back within one wait on waking, and a talk press
 * that woke Muse is kept for the loop (a note may follow). On USB power
 * nothing changes asleep.
 */
static void set_resting(bool rest)
{
    if (rest == s_resting) {
        return;
    }
    s_resting = rest;
    muse_audio_power(!rest);
#if !WILLOW_TALK
    muse_hatch_set_resting(rest);
#endif
    if (rest) {
        /* Presses from before sleeping are stale, but not one that just woke Muse. */
        muse_input_event_t ev;
        while (xQueueReceive(s_queue, &ev, 0) == pdTRUE) {
            if (ev.wake) {
                xQueueSendToFront(s_queue, &ev, 0);
                break;
            }
        }
    } else {
        pre_reset();
    }
    ESP_LOGI(TAG, "%s", rest ? "resting: codecs off, Wi-Fi modem sleep" : "awake: codecs on");
}

/*
 * A press that woke the screen: listen from now, into the pre-roll, and
 * record only if it's still held after a tap's length. False if it was let
 * go sooner: it only woke Muse.
 */
static bool held_on_waking(void)
{
    s_settle = 0;   /* nothing played: no tail of Muse's own to skip */
    for (size_t n = 0; n < MIN_HELD_FRAMES; n += MUSE_AUDIO_CHUNK) {
        if (got_event(MUSE_PTT_UP)) {
            return false;
        }
        idle_capture();
    }
    return !got_event(MUSE_PTT_UP);
}

static void drop_rec(void)
{
    free(s_rec);
    s_rec = NULL;
}

#if HOLD_NOTES
/* True if a press is queued, left there for the loop; releases ahead of it are dropped. */
static bool press_waiting(void)
{
    muse_input_event_t ev;
    while (xQueuePeek(s_queue, &ev, 0) == pdTRUE) {
        if (ev.type == MUSE_PTT_DOWN) {
            return true;
        }
        xQueueReceive(s_queue, &ev, 0);
    }
    return false;
}

static void back_off(void)
{
    s_next_send_us = esp_timer_get_time() + s_send_backoff_us;
    int64_t next = (int64_t)(s_send_backoff_us * DIAMOND_RATIO);
    s_send_backoff_us = next > RETRY_MAX_US ? RETRY_MAX_US : next;
}

/* Saves the note just recorded to send later. `tried`: Hatch failed it, so it waits out the backoff. */
static void hold_rec(bool tried)
{
    if (s_held_count >= HELD_MAX) {   /* can_record() leaves room: not expected */
        drop_rec();
        go_idle("COULDN'T SAVE THE NOTE");
        return;
    }
    if (!s_rec_n) {   /* nothing captured: realloc to 0 would free s_rec and return NULL */
        drop_rec();
        go_idle("HOLD LONGER TO TALK");
        return;
    }
    int16_t *pcm = heap_caps_realloc(s_rec, s_rec_n * sizeof(int16_t), MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT);
    s_held[s_held_count++] = (held_note_t){
        .pcm = pcm ? pcm : s_rec,
        .frames = s_rec_n,
        .at_us = esp_timer_get_time(),
        .tries = tried,
    };
    s_rec = NULL;
    if (tried) {
        back_off();
    }
    ESP_LOGI(TAG, "saved a %.1fs note to send later (%d waiting)", (double)s_rec_n / MUSE_AUDIO_RATE, s_held_count);
    go_idle(tried ? "SAVED, WILL TRY AGAIN" : "SAVED, SENDS WHEN ONLINE");
}

static void drop_oldest(void)
{
    free(s_held[0].pcm);
    s_held_count--;
    memmove(s_held, s_held + 1, s_held_count * sizeof(s_held[0]));
    if (!s_held_count) {
        s_next_send_us = 0;
        s_send_backoff_us = RETRY_MIN_US;
    }
}

typedef enum {
    FED,
    FEED_FAILED,    /* the turn failed, or Hatch stopped taking audio */
    FEED_PRESSED,   /* a press is queued: it goes first */
} feed_t;

/*
 * Gives Hatch a note from *sent on, waiting for room as it goes, then ends
 * the turn. Stops for a press only if `yield`.
 */
static feed_t feed_rest(const int16_t *pcm, size_t frames, size_t *sent, bool yield)
{
    char text[96];
    int64_t moved = esp_timer_get_time();
    for (;;) {
        muse_hatch_ev_t ev;
        while ((ev = muse_hatch_turn_event(text, sizeof(text))) != MUSE_HATCH_EV_NONE) {
            if (ev == MUSE_HATCH_EV_ERROR) {
                ESP_LOGW(TAG, "error: %s", text);
                return FEED_FAILED;
            }
        }
        if (*sent == frames) {
            break;
        }
        if (yield && press_waiting()) {
            return FEED_PRESSED;
        }
        size_t n = muse_hatch_turn_audio_wait(pcm + *sent, frames - *sent, 100);
        *sent += n;
        int64_t now = esp_timer_get_time();
        if (n) {
            moved = now;
        } else if (now - moved > STALL_US) {
            ESP_LOGW(TAG, "server stopped taking the note");
            return FEED_FAILED;
        }
    }
    muse_hatch_turn_end();
    return FED;
}

/* Asleep: waits for the VM to have the note just sent. */
static bool wait_delivered(void)
{
    char text[96];
    int64_t give_up = esp_timer_get_time() + ACK_WAIT_US;
    while (esp_timer_get_time() < give_up) {
        muse_hatch_ev_t ev;
        while ((ev = muse_hatch_turn_event(text, sizeof(text))) != MUSE_HATCH_EV_NONE) {
            if (ev == MUSE_HATCH_EV_SENT || ev == MUSE_HATCH_EV_REPLY || ev == MUSE_HATCH_EV_DONE) {
                return true;
            }
            if (ev == MUSE_HATCH_EV_ERROR) {
                ESP_LOGW(TAG, "error: %s", text);
                return false;
            }
        }
        vTaskDelay(pdMS_TO_TICKS(50));
    }
    ESP_LOGW(TAG, "no word that the note arrived");
    return false;
}

/*
 * Sends the oldest saved note. Awake, it's a turn like any other, reply and
 * all; asleep (quiet), it's done once the VM has the note, and the reply
 * waits in the app. A press while it goes up comes first, and the note stays
 * saved. Returns true if a press interrupted the reply.
 */
static bool send_held(bool quiet)
{
    held_note_t *h = &s_held[0];
    ESP_LOGI(TAG, "sending a saved note%s: %.1fs, from %llds ago, try %d", quiet ? " (asleep)" : "",
             (double)h->frames / MUSE_AUDIO_RATE, (long long)((esp_timer_get_time() - h->at_us) / 1000000),
             h->tries + 1);
    if (!quiet) {
        muse_state_set_mode(MUSE_MODE_THINKING);
        muse_state_set_caption("SENDING SAVED NOTE");
    }
    muse_hatch_turn_begin();
    size_t sent = 0;
    feed_t fed = feed_rest(h->pcm, h->frames, &sent, true);
    bool delivered = false, interrupted = false;
    if (fed == FED && quiet) {
        delivered = wait_delivered();
    } else if (fed == FED) {
        interrupted = hatch_reply(&delivered);
    }
    if (fed != FED || quiet) {
        muse_hatch_turn_cancel();   /* asleep, the reply is left for the app */
    }
    if (fed == FEED_PRESSED) {
        if (!quiet) {
            go_idle("");
        }
        return false;
    }
    const char *caption;
    if (delivered || interrupted) {
        drop_oldest();
        s_next_send_us = 0;   /* the next one right away */
        s_send_backoff_us = RETRY_MIN_US;
        if (quiet) {
            muse_state_set_caption("SAVED NOTE SENT");
        }
        return interrupted;
    } else if (++h->tries >= HELD_TRIES) {
        ESP_LOGW(TAG, "giving up on a saved note after %d tries", h->tries);
        drop_oldest();
        caption = "COULDN'T SEND A SAVED NOTE";
    } else {
        back_off();
        caption = "SAVED NOTE: WILL TRY AGAIN";
    }
    if (quiet) {
        muse_state_set_caption("%s", caption);
    } else {
        go_idle(caption);
    }
    return false;
}

/*
 * Whether to send a saved note now: Hatch within reach and the backoff over.
 * Coming within reach starts the backoff over. Keeps s_waiting too.
 */
static bool held_due(void)
{
    static bool was_ready = true;
    if (!s_held_count) {
        was_ready = true;
        s_waiting = false;
        return false;
    }
    int64_t now = esp_timer_get_time();
    s_waiting = now - s_held[0].at_us < HELD_KEEP_US;
    bool ready = muse_hatch_ready();
    if (ready && !was_ready) {
        s_next_send_us = 0;
        s_send_backoff_us = RETRY_MIN_US;
    }
    was_ready = ready;
    return ready && now >= s_next_send_us;
}
#endif

/*
 * After the release: the rest of the note goes to Hatch and the reply plays,
 * or if it can't go now it's saved to send later. Returns true if a press
 * interrupted the reply.
 */
static bool finish_note(void)
{
#if WILLOW_TALK
    if (s_rec_n < MIN_HELD_FRAMES) {
        drop_rec();
        go_idle("HOLD LONGER TO TALK");
        return false;
    }
    size_t played = 0;
    char text[MUSE_CAPTION_MAX] = "";
    char why[64] = "";
    muse_state_set_mode(MUSE_MODE_THINKING);
    muse_state_set_caption("THINKING...");
    bool ok = willow_talk_turn(&s_rec, s_rec_n, text, sizeof(text), &played, why, sizeof(why));
    drop_rec();
    if (!ok || !played) {
        go_idle(why[0] ? why : "WILLOW DIDN'T ANSWER");
        return false;
    }
    muse_state_set_level(0);
    ESP_LOGI(TAG, "willow reply: %.2fs audio, caption %.80s", (double)played / MUSE_AUDIO_RATE, text);
    return false;
#else
    bool delivered;
#if HOLD_NOTES
    if (s_rec) {
        bool fed = false, interrupted = false;
        delivered = false;
        if (s_live && s_sent == s_rec_n) {
            muse_hatch_turn_end();   /* before the chirp, which takes ~90 ms */
            fed = true;
        }
        muse_audio_chirp(0);
        if (s_live && !fed) {
            /* Hatch is behind (still connecting, say): the rest from the kept note. */
            muse_state_set_mode(MUSE_MODE_THINKING);
            muse_state_set_caption("SENDING VOICE NOTE");
            fed = feed_rest(s_rec, s_rec_n, &s_sent, false) == FED;
            if (!fed) {
                muse_hatch_turn_cancel();
            }
        }
        if (fed) {
            interrupted = hatch_reply(&delivered);
        }
        if (delivered || interrupted) {
            drop_rec();
        } else {
            hold_rec(s_tried);
        }
        return interrupted;
    }
#endif
    muse_hatch_turn_end();   /* before the chirp, which takes ~90 ms */
    muse_audio_chirp(0);
    return hatch_reply(&delivered);
#endif
}

/*
 * Whether a press can record: Hatch within reach, or (HOLD_NOTES) set up
 * with room to save the note. If not, the caption says why.
 */
static bool can_record(void)
{
#if WILLOW_TALK
    if (!muse_wifi_connected()) {
        muse_wifi_apply();
        go_idle("NO WI-FI");
        return false;
    }
    if (!s_rec) {
        s_rec = heap_caps_malloc(MAX_KEPT_FRAMES * sizeof(int16_t), MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT);
    }
    if (!s_rec) {
        go_idle("NO MEMORY");
        return false;
    }
    return true;
#else
    if (!muse_wifi_connected()) {
        muse_wifi_apply();   /* retry now, not after the backoff */
    }
    bool ready = muse_hatch_ready();
#if HOLD_NOTES
    muse_hatch_status_t st;
    muse_hatch_status(&st);
    if (st.state == MUSE_HATCH_NOT_SET) {
        go_idle("TALK NOT CONFIGURED");
        return false;
    }
    if ((!ready || s_held_count) && s_held_count >= HELD_MAX) {
        go_idle("NOTES STILL WAITING TO SEND");
        return false;
    }
    if (ready && s_held_count) {
        s_next_send_us = 0;   /* the saved ones go first, right after */
    }
    s_rec = heap_caps_malloc(MAX_KEPT_FRAMES * sizeof(int16_t), MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT);
    if (!s_rec) {
        ESP_LOGE(TAG, "no memory to keep a note");
    }
#endif
    if (!ready && !s_rec) {
        go_idle(not_ready_reason());
        return false;
    }
    return true;
#endif
}

#if WILLOW_TALK
/*
 * Always-on golden-ratio hearing for Willow OS on AIPI. idle_capture keeps
 * the pre-roll ring full, and this listens over it for speech. No button is
 * needed; the talk button stays as a manual fallback.
 */
static double s_ear_floor = 40.0;
static int64_t s_ear_wait_until_us;

static double ear_rms(const int16_t *pcm, size_t frames)
{
    double acc = 0.0;
    for (size_t i = 0; i < frames; i++) {
        acc += (double)pcm[i] * pcm[i];
    }
    return frames ? sqrt(acc / frames) : 0.0;
}

/* Real-time ears: stay all ears through natural pauses and trim only to the
 * spoken utterance. The golden gate keeps natural onset and release; no
 * extra silence is sent. */
#define EAR_MAX_AUTO_SECS 30        /* turn ceiling; PSRAM holds 60 s (MAX_KEPT_SECS) */
#define EAR_LEAD_CHUNKS 8           /* 160 ms natural onset before speech */
#define EAR_TAIL_CHUNKS 8           /* 160 ms natural release after speech */
#define EAR_TRIM_FRACTION 0.08      /* keep soft word edges in the utterance */
#define EAR_GUARD_US ((int64_t)(EAR_PHI * 1000000.0))  /* 1618 ms own-echo guard */

static size_t trim_to_speech(int16_t *buf, size_t frames, double floor)
{
    size_t chunks = frames / MUSE_AUDIO_CHUNK;
    if (!chunks) {
        return 0;
    }
    double peak = floor;
    for (size_t i = 0; i < chunks; i++) {
        double rms = ear_rms(buf + i * MUSE_AUDIO_CHUNK, MUSE_AUDIO_CHUNK);
        if (rms > peak) {
            peak = rms;
        }
    }
    double keep = floor + (peak - floor) * EAR_TRIM_FRACTION;
    if (keep < floor * EAR_PHI + 20.0) {
        keep = floor * EAR_PHI + 20.0;
    }
    if (keep < 80.0) {
        keep = 80.0;
    }
    size_t first = chunks, last = chunks;
    for (size_t i = 0; i < chunks; i++) {
        double rms = ear_rms(buf + i * MUSE_AUDIO_CHUNK, MUSE_AUDIO_CHUNK);
        if (rms >= keep) {
            if (first == chunks) {
                first = i;
            }
            last = i;
        }
    }
    if (first == chunks) {
        return 0;
    }
    size_t start = first > EAR_LEAD_CHUNKS ? first - EAR_LEAD_CHUNKS : 0;
    size_t end = last + 1 + EAR_TAIL_CHUNKS;
    if (end > chunks) {
        end = chunks;
    }
    size_t start_f = start * MUSE_AUDIO_CHUNK;
    size_t keep_f = (end - start) * MUSE_AUDIO_CHUNK;
    if (start_f && keep_f) {
        memmove(buf, buf + start_f, keep_f * sizeof(int16_t));
    }
    return keep_f;
}

/* One automatic turn: capture in real time, trim to speech, send and play. */
static void always_turn(void)
{
    muse_state_set_mode(MUSE_MODE_LISTENING);
    muse_state_set_caption("LISTENING...");
    muse_state_set_progress(0);
    s_rec_n = 0;
    for (size_t i = 0; i < s_pre_fill; i++) {
        if (s_rec_n + MUSE_AUDIO_CHUNK > MAX_KEPT_FRAMES) {
            break;
        }
        pre_get(i, s_rec + s_rec_n);
        s_rec_n += MUSE_AUDIO_CHUNK;
    }
    size_t speech_frames = 0;
    size_t silence_frames = 0;
    double floor = s_ear_floor;
    double keep = floor * EAR_PHI + 60.0;
    if (keep < 140.0) {
        keep = 140.0;
    }
    double peak = keep;
    size_t release_frames = (size_t)(MUSE_AUDIO_RATE * EAR_PHI);
    size_t auto_limit = MUSE_AUDIO_RATE * EAR_MAX_AUTO_SECS;
    if (auto_limit > MAX_KEPT_FRAMES) {
        auto_limit = MAX_KEPT_FRAMES;
    }
    uint32_t chunks = 0;
    while (s_rec_n + MUSE_AUDIO_CHUNK <= auto_limit) {
        if (s_auto_hold) {
            /* An autonomous turn is waiting: give it the PSRAM now instead of
             * letting always-on ears keep it waiting forever. */
            muse_state_set_level(0);
            drop_rec();
            pre_reset();
            go_idle("");
            return;
        }
        if (muse_audio_read(s_chunk, MUSE_AUDIO_CHUNK) != ESP_OK) {
            break;
        }
        double rms = ear_rms(s_chunk, MUSE_AUDIO_CHUNK);
        memcpy(s_rec + s_rec_n, s_chunk, sizeof(s_chunk));
        s_rec_n += MUSE_AUDIO_CHUNK;
        muse_state_set_level(muse_audio_level(s_chunk, MUSE_AUDIO_CHUNK));
        if (rms > peak) {
            peak = rms;
        } else {
            peak = floor + (peak - floor) * 0.98;
        }
        double release = floor + (peak - floor) * 0.236068;
        if (rms >= release) {
            speech_frames += MUSE_AUDIO_CHUNK;
            silence_frames = 0;
        } else {
            silence_frames += MUSE_AUDIO_CHUNK;
        }
        chunks++;
        if ((chunks % 5) == 0) {
            muse_state_set_progress((float)s_rec_n / (float)MAX_KEPT_FRAMES);
            muse_state_set_caption("LISTENING %.1fs", (double)s_rec_n / MUSE_AUDIO_RATE);
        }
        if (silence_frames >= release_frames) {
            break;
        }
    }
    muse_state_set_level(0);
    size_t raw_frames = s_rec_n;
    size_t trimmed = trim_to_speech(s_rec, s_rec_n, floor);
    if (trimmed < MIN_HELD_FRAMES) {
        ESP_LOGI(TAG, "always ears: dropped short sound (%.2fs speech, %.2fs kept)",
                 (double)trimmed / MUSE_AUDIO_RATE, (double)raw_frames / MUSE_AUDIO_RATE);
        drop_rec();
        pre_reset();
        go_idle("");
        return;
    }
    s_rec_n = trimmed;
    ESP_LOGI(TAG, "always ears: heard %.2fs speech, sending %.2fs real-time (trimmed %.2fs)",
             (double)speech_frames / MUSE_AUDIO_RATE,
             (double)s_rec_n / MUSE_AUDIO_RATE,
             (double)(raw_frames - s_rec_n) / MUSE_AUDIO_RATE);
    muse_state_set_mode(MUSE_MODE_THINKING);
    muse_state_set_caption("THINKING...");
    size_t played = 0;
    char text[MUSE_CAPTION_MAX] = "";
    char why[64] = "";
    bool ok = willow_talk_turn(&s_rec, s_rec_n, text, sizeof(text), &played, why, sizeof(why));
    drop_rec();
    pre_reset();
    if (!ok || !played) {
        ESP_LOGW(TAG, "always ears: willow turn failed: %s", why[0] ? why : "no reply");
        /* Never let quiet room sound hold thinking mode in a fast loop. */
        s_ear_wait_until_us = esp_timer_get_time() + 4000000LL;
        go_idle(why[0] ? why : "WILLOW DIDN'T ANSWER");
        return;
    }
    s_ear_wait_until_us = esp_timer_get_time() + EAR_GUARD_US;
    ESP_LOGI(TAG, "always ears reply: %.2fs audio, caption %.80s",
             (double)played / MUSE_AUDIO_RATE, text);
    muse_state_make_happy();
    go_idle("");
}

static void always_listen_step(void)
{
    idle_capture();
    if (s_monitor || s_settle > 0) {
        return;
    }
    if (muse_state_mode(NULL) == MUSE_MODE_OFF) {
        return;
    }
    if (s_auto_hold) {
        return;
    }
    int64_t now = esp_timer_get_time();
    double rms = ear_rms(s_chunk, MUSE_AUDIO_CHUNK);
    double floor = s_ear_floor;
    double keep = floor * EAR_PHI + 60.0;
    if (keep < 140.0) {
        keep = 140.0;
    }
    if (rms < keep) {
        s_ear_floor += (rms - floor) * (1.0 / (EAR_PHI * EAR_PHI));
    }
    if (now < s_ear_wait_until_us) {
        return;
    }
    double trigger = s_ear_floor * EAR_PHI + 120.0;
    if (trigger < 240.0) {
        trigger = 240.0;
    }
    if (rms < trigger) {
        return;
    }
    if (!muse_wifi_connected()) {
        muse_wifi_apply();
        go_idle("NO WI-FI");
        s_ear_wait_until_us = now + 5000000;
        return;
    }
    muse_wifi_power(MUSE_WIFI_FULL);
    muse_auto_note_intent();
    if (muse_state_asleep()) {
        muse_state_set_asleep(false);
    }
    muse_state_poke();
    ESP_LOGI(TAG, "always ears: speech onset rms %.0f (floor %.0f, trigger %.0f)",
             rms, s_ear_floor, trigger);
    if (!can_record()) {
        s_ear_wait_until_us = now + 2000000;
        return;
    }
    always_turn();
}
#endif

static void voice_task(void *arg)
{
    bool pending_down = false;
    muse_audio_selftest();
    for (;;) {
        bool wake = false;
        if (!pending_down) {
            if (s_auto_hold) {
                if (s_rec) {
                    free(s_rec);
                    s_rec = NULL;
                    s_rec_n = s_sent = 0;
                }
                s_auto_ready = true;
            }
            muse_input_event_t ev;
            bool asleep = muse_state_asleep();
            bool battery = muse_state_on_battery();
            bool rest = asleep && battery && !s_chirp && !s_mp3test && !s_loopback && !s_clip_parts;
#if WILLOW_TALK
            rest = false;   /* always-on ears keep the codecs live, even asleep on battery */
#endif
#if HOLD_NOTES
            /* A press goes first: send_held() leaves it queued and returns
             * without backing off, so retrying before it's read would spin. */
            if (held_due() && !press_waiting()) {
                set_resting(false);   /* full power while it goes, even asleep */
                muse_wifi_power(MUSE_WIFI_FULL);
                pending_down = send_held(asleep);
                pre_reset();
                if (!pending_down && !asleep && muse_state_mode(NULL) != MUSE_MODE_IDLE) {
                    muse_state_make_happy();
                    go_idle("");
                }
                continue;
            }
#endif
            set_resting(rest);
            /* Idle radio rests/dozes between turns. It goes FULL only from
             * Tyree intent (speech onset or press), never from a timer. */
            muse_wifi_power(rest ? MUSE_WIFI_REST : MUSE_WIFI_DOZE);
            if (rest) {
                /* Wait with no timeout for Tyree intent, press, or USB wake.
                 * No periodic backstop and no saved-note poll timer. */
                (void)HELD_POLL_MS;
                muse_state_wait_awake(REST_BACKSTOP_MS);
                continue;
            }
            if (s_chirp) {
                s_chirp = false;
                muse_audio_chirp(1);
                pre_reset();
            }
            if (s_mp3test) {
                s_mp3test = false;
                int16_t *pcm = NULL;
                size_t n = muse_hatch_mp3_selftest(&pcm);
                for (size_t i = 0; i < n; i += MUSE_AUDIO_CHUNK) {
                    muse_audio_write(pcm + i, n - i < MUSE_AUDIO_CHUNK ? n - i : MUSE_AUDIO_CHUNK);
                }
                free(pcm);
                pre_reset();
            }
            if (s_clip_parts) {
                /* The autonomous turn: fetched off the relay, played like any
                 * reply, captioned with what she said. All PSRAM pieces play
                 * back to back as one continuous waveform, no join gap. */
                muse_clip_part_t *parts;
                size_t count;
                taskENTER_CRITICAL(&s_clip_mux);
                parts = s_clip_parts;
                count = s_clip_count;
                s_clip_parts = NULL;
                s_clip_count = 0;
                taskEXIT_CRITICAL(&s_clip_mux);
                muse_state_set_mode(MUSE_MODE_SPEAKING);
                muse_state_set_caption("%s", s_clip_caption);
                size_t total = 0;
                int16_t ulaw_buf[MUSE_AUDIO_CHUNK];
                for (size_t k = 0; k < count; k++) {
                    size_t n = parts[k].frames;
                    total += n;
                    if (parts[k].is_ulaw) {
                        const uint8_t *src = (const uint8_t *)parts[k].pcm;
                        for (size_t i = 0; i < n; i += MUSE_AUDIO_CHUNK) {
                            size_t m = n - i < MUSE_AUDIO_CHUNK ? n - i : MUSE_AUDIO_CHUNK;
                            for (size_t j = 0; j < m; j++) {
                                ulaw_buf[j] = ulaw_decode(src[i + j]);
                            }
                            if (muse_audio_write(ulaw_buf, m) != ESP_OK) {
                                break;
                            }
                        }
                    } else {
                        int16_t *pcm = parts[k].pcm;
                        for (size_t i = 0; i < n; i += MUSE_AUDIO_CHUNK) {
                            if (muse_audio_write(pcm + i, n - i < MUSE_AUDIO_CHUNK ? n - i : MUSE_AUDIO_CHUNK) != ESP_OK) {
                                break;
                            }
                        }
                    }
                }
                ESP_LOGI(TAG, "played autonomous turn: %u frames (%.2f s) in %u pieces",
                         (unsigned)total, total / (double)MUSE_AUDIO_RATE, (unsigned)count);
                for (size_t k = 0; k < count; k++) {
                    free(parts[k].alloc);
                }
                free(parts);
                pre_reset();
                s_ear_wait_until_us = esp_timer_get_time() + EAR_GUARD_US;
                s_auto_hold = false;
                s_auto_ready = false;
                go_idle("");
                muse_state_make_happy();
            }
            if (s_loopback) {
                s_loopback = false;
                muse_audio_loopback_test(muse_settings_volume());
                pre_reset();
            }
            /* The 20 ms read paces this loop. */
#if WILLOW_TALK
            always_listen_step();
#else
            idle_capture();
#endif
            if (xQueueReceive(s_queue, &ev, 0) != pdTRUE) {
                continue;
            }
            muse_state_poke();
            if (ev.type != MUSE_PTT_DOWN) {
                continue;
            }
            wake = ev.wake;
        }
        if (wake && !held_on_waking()) {
            continue;   /* a tap: it only woke Muse */
        }
        muse_wifi_power(MUSE_WIFI_FULL);
        muse_auto_note_intent();
        if (!can_record()) {
            pending_down = false;
            continue;
        }
        size_t held;
        char why[96];
        bool ok = record(pending_down, &held, why, sizeof(why));
        pending_down = false;
        if (held < MIN_HELD_FRAMES && !wake) {
#if !WILLOW_TALK
            muse_hatch_turn_cancel();
#endif
            drop_rec();
            pre_reset();
            go_idle("HOLD LONGER TO TALK");
            continue;
        }
        if (!ok) {
            pre_reset();
            go_idle(why);   /* Hatch failed it while recording */
            continue;
        }
        pending_down = finish_note();
        pre_reset();
        if (!pending_down && muse_state_mode(NULL) != MUSE_MODE_IDLE) {
            muse_state_make_happy();
            go_idle("");
        }
    }
}

esp_err_t muse_voice_start(QueueHandle_t queue)
{
    s_queue = queue;
    s_pre = heap_caps_malloc(PRE_CHUNKS * sizeof(pre_chunk_t), MUSE_BIG_CAPS);
    if (!s_pre || muse_audio_init(muse_settings_volume(), muse_settings_mic_gain()) != ESP_OK) {
        muse_state_set_mode(MUSE_MODE_ERROR);
        muse_state_set_caption("AUDIO INIT FAILED");
        return ESP_FAIL;
    }
    /* Stack in PSRAM if there is any (this task never writes flash) to spare internal RAM for Wi-Fi/BLE. */
    if (xTaskCreatePinnedToCoreWithCaps(voice_task, "willow_voice", 12288, NULL, 6, NULL, MUSE_AUDIO_CORE,
                                        MUSE_BIG_CAPS) != pdPASS) {
        return ESP_ERR_NO_MEM;
    }
#if WILLOW_TALK
    ESP_LOGI(TAG, "always-on golden-ratio ears enabled (no button needed)");
#endif
    return ESP_OK;
}

void muse_voice_set_monitor(bool on)
{
    s_monitor_db = -100.0f;
    s_monitor = on;
}

float muse_voice_monitor_db(void)
{
    return s_monitor_db;
}

void muse_voice_request_chirp(void)
{
    s_chirp = true;
    muse_state_nudge();
}

void muse_voice_request_loopback(void)
{
    s_loopback = true;
    muse_state_nudge();
}

void muse_voice_request_mp3test(void)
{
    s_mp3test = true;
    muse_state_nudge();
}

bool muse_voice_auto_reserve(void)
{
    s_auto_hold = true;
    s_auto_ready = false;
    muse_state_nudge();
    for (int i = 0; i < 60; i++) {
        if (s_auto_ready) {
            return true;
        }
        vTaskDelay(pdMS_TO_TICKS(10));
    }
    s_auto_hold = false;
    return false;
}

void muse_voice_auto_release(void)
{
    s_auto_hold = false;
    s_auto_ready = false;
    muse_state_nudge();
}

bool muse_voice_request_play_parts(muse_clip_part_t *parts, size_t count,
                                   const char *caption)
{
    if (!parts || !count) {
        return false;
    }
    bool took = false;
    taskENTER_CRITICAL(&s_clip_mux);
    if (!s_clip_parts) {
        s_clip_parts = parts;
        s_clip_count = count;
        snprintf(s_clip_caption, sizeof(s_clip_caption), "%s", caption ? caption : "");
        took = true;
    }
    taskEXIT_CRITICAL(&s_clip_mux);
    if (took) {
        muse_state_poke();
        muse_state_nudge();
    }
    return took;
}

bool muse_voice_request_play(int16_t *pcm, size_t frames, const char *caption)
{
    if (!pcm || !frames) {
        return false;
    }
    muse_clip_part_t *one = calloc(1, sizeof(*one));
    if (!one) {
        return false;
    }
    one->alloc = pcm;
    one->pcm = pcm;
    one->frames = frames;
    if (muse_voice_request_play_parts(one, 1, caption)) {
        return true;
    }
    free(one);
    return false;
}

bool muse_voice_resting(void)
{
    return s_resting;
}

bool muse_voice_notes_waiting(void)
{
    return s_waiting;
}
