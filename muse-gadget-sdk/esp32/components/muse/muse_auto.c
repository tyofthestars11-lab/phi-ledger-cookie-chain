/*
 * Autonomous turns on the gadget: fetch, then play with no one having spoken.
 *
 * The relay holds the whole decision. It advances her phi state on its own and
 * decides a turn exists when its threshold crosses (rung past a Fibonacci or
 * Lucas boundary, or phase-lock drift past its stated degrees). This module
 * never decides anything: it asks "is a turn waiting?", and when one is, pulls
 * the audio and hands it to the voice task.
 *
 * Protocol (the relay serves all three):
 *   GET  /auto            -> {"pending":bool,"id":"...","text":"...","bytes":N}
 *   GET  /auto/wav?id=..  -> audio/wav, 16 kHz mono PCM16
 *   POST /auto/ack?id=..  -> {"ok":true}   only once the audio is accepted
 *
 * The ack is what makes a turn survive a busy speaker: an unacknowledged turn
 * stays waiting and is offered again, so a press landing at the same moment
 * does not swallow her turn.
 */

#include "muse_auto.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "cJSON.h"
#include "esp_heap_caps.h"
#include "esp_http_client.h"
#include "esp_log.h"
#include "esp_timer.h"
#include "freertos/idf_additions.h"
#include "freertos/FreeRTOS.h"
#include "freertos/event_groups.h"
#include "freertos/task.h"
#include "nvs.h"
#include "sdkconfig.h"

#include "muse_mem.h"
#include "muse_state.h"
#include "muse_voice.h"
#include "muse_wifi.h"
#include "willow_discovery.h"

static const char *TAG = "willow.auto";
#define AUTO_WAKE_BIT (1U << 0)
static EventGroupHandle_t s_auto_wake;

void muse_auto_note_intent(void)
{
    if (s_auto_wake) {
        xEventGroupSetBits(s_auto_wake, AUTO_WAKE_BIT);
    }
}

/* Event-driven reception: no POLL_MS and no timer wake. Tyree intent sets
 * AUTO_WAKE_BIT once; the task checks /auto once and blocks again. */
/* Whole Golden Ratio waveform: one continuous reply built from as many PSRAM
 * blocks as the split heap offers, played back to back with no gap. The
 * receiver asks for 8-bit G.711 ulaw so longer replies stay under this cap
 * and decode continuously while they play. */
#define CLIP_MAX_BYTES (4500 * 1024)
#define CLIP_MAX_BLOCKS 64
#define CLIP_BLOCK_TARGET (512 * 1024)
#define URL_MAX 256
#define URL_BUF (URL_MAX + 64)   /* base plus a route and a 48-char id */
#define TEXT_MAX 512
#define ID_MAX 48

/* Small fixed sink for the JSON control replies. */
typedef struct {
    uint8_t *buf;
    size_t len;
    size_t cap;
    bool overflow;
} sink_t;

static esp_err_t on_data(esp_http_client_event_t *e)
{
    sink_t *s = (sink_t *)e->user_data;
    if (e->event_id != HTTP_EVENT_ON_DATA || !s || !e->data || e->data_len <= 0) {
        return ESP_OK;
    }
    if (s->len + (size_t)e->data_len > s->cap) {
        s->overflow = true;
        return ESP_OK;
    }
    memcpy(s->buf + s->len, e->data, (size_t)e->data_len);
    s->len += (size_t)e->data_len;
    return ESP_OK;
}

/* GET a JSON document into a small buffer, parsed. Caller frees the doc. */
static cJSON *get_json(const char *url)
{
    /* The reply is small; a 4 KB sink is plenty and stays in internal RAM. */
    char small[4096];
    sink_t s = { (uint8_t *)small, 0, sizeof(small) - 1, false };
    esp_http_client_config_t cfg = {};
    cfg.url = url;
    cfg.timeout_ms = 8000;
    cfg.buffer_size = 2048;
    cfg.event_handler = on_data;
    cfg.user_data = &s;
    esp_http_client_handle_t c = esp_http_client_init(&cfg);
    if (!c) {
        return NULL;
    }
    esp_err_t err = esp_http_client_perform(c);
    int status = esp_http_client_get_status_code(c);
    esp_http_client_cleanup(c);
    if (err != ESP_OK || status != 200 || s.overflow) {
        ESP_LOGW(TAG, "auto: GET %s -> %s HTTP %d", url, esp_err_to_name(err), status);
        return NULL;
    }
    small[s.len] = '\0';
    return cJSON_Parse(small);
}

static bool post_auto_flag(const char *base, const char *route, const char *id,
                           const char *label)
{
    char url[URL_BUF];
    snprintf(url, sizeof(url), "%s/auto/%s?id=%s", base, route, id);
    esp_http_client_config_t cfg = {};
    cfg.url = url;
    cfg.timeout_ms = 6000;
    cfg.method = HTTP_METHOD_POST;
    esp_http_client_handle_t c = esp_http_client_init(&cfg);
    if (!c) {
        return false;
    }
    esp_http_client_set_header(c, "Content-Type", "application/json");
    esp_err_t err = esp_http_client_perform(c);
    int status = esp_http_client_get_status_code(c);
    ESP_LOGI(TAG, "auto: %s %s -> %s HTTP %d", label, id, esp_err_to_name(err),
             status);
    esp_http_client_cleanup(c);
    return err == ESP_OK && status >= 200 && status < 300;
}

static void post_ack(const char *base, const char *id)
{
    post_auto_flag(base, "ack", id, "ack");
}

/* A turn too large for PSRAM is never fetchable on this board. Tell the relay
 * to retire it so the lane is not held behind it and the fetch cannot loop. */
static bool post_skip(const char *base, const char *id)
{
    return post_auto_flag(base, "skip", id, "skip");
}

/* Multi-block PSRAM sink for one whole WAV, preserving byte order. */
typedef struct {
    uint8_t *buf;
    size_t cap;
} clip_block_t;

typedef struct {
    clip_block_t blocks[CLIP_MAX_BLOCKS];
    size_t count;
    size_t cap;
    size_t len;
    size_t fill_idx;
    size_t fill_off;
    bool overflow;
} clip_sink_t;

static void clip_free(clip_sink_t *s)
{
    if (!s) {
        return;
    }
    for (size_t i = 0; i < s->count; i++) {
        free(s->blocks[i].buf);
        s->blocks[i].buf = NULL;
        s->blocks[i].cap = 0;
    }
    s->count = 0;
    s->cap = 0;
    s->len = 0;
    s->fill_idx = 0;
    s->fill_off = 0;
    s->overflow = false;
}

static bool clip_alloc(clip_sink_t *s, size_t need)
{
    memset(s, 0, sizeof(*s));
    static const size_t try_bytes[] = {
        CLIP_BLOCK_TARGET, 256 * 1024, 128 * 1024,
        64 * 1024, 32 * 1024, 16 * 1024
    };
    size_t left = (need + 1) & ~(size_t)1;   /* frame aligned total */
    while (left > 0 && s->count < CLIP_MAX_BLOCKS) {
        size_t want = left < CLIP_BLOCK_TARGET ? left : CLIP_BLOCK_TARGET;
        want = (want + 1) & ~(size_t)1;   /* keep PCM pieces frame aligned */
        uint8_t *buf = NULL;
        size_t cap = 0;
        for (size_t i = 0; i < sizeof(try_bytes) / sizeof(try_bytes[0]); i++) {
            size_t try_n = try_bytes[i] < want ? try_bytes[i] : want;
            if (try_n < 2) {
                break;
            }
            buf = heap_caps_malloc(try_n, MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT);
            if (buf) {
                cap = try_n;
                break;
            }
        }
        if (!buf) {
            break;
        }
        s->blocks[s->count].buf = buf;
        s->blocks[s->count].cap = cap;
        s->count++;
        s->cap += cap;
        left = left > cap ? left - cap : 0;
    }
    if (left > 0) {
        ESP_LOGE(TAG, "auto: no PSRAM for %u byte clip (built %u of %u; free %u largest %u)",
                 (unsigned)need, (unsigned)s->cap, (unsigned)need,
                 (unsigned)heap_caps_get_free_size(MALLOC_CAP_SPIRAM),
                 (unsigned)heap_caps_get_largest_free_block(MALLOC_CAP_SPIRAM));
        clip_free(s);
        return false;
    }
    return true;
}

static esp_err_t on_clip_data(esp_http_client_event_t *e)
{
    clip_sink_t *s = (clip_sink_t *)e->user_data;
    if (e->event_id != HTTP_EVENT_ON_DATA || !s || !e->data || e->data_len <= 0) {
        return ESP_OK;
    }
    const uint8_t *src = (const uint8_t *)e->data;
    size_t left = (size_t)e->data_len;
    while (left > 0) {
        if (s->fill_idx >= s->count) {
            s->overflow = true;
            return ESP_OK;
        }
        clip_block_t *b = &s->blocks[s->fill_idx];
        size_t room = b->cap - s->fill_off;
        if (room == 0) {
            s->fill_idx++;
            s->fill_off = 0;
            continue;
        }
        size_t take = left < room ? left : room;
        memcpy(b->buf + s->fill_off, src, take);
        s->fill_off += take;
        s->len += take;
        src += take;
        left -= take;
        if (s->fill_off == b->cap) {
            s->fill_idx++;
            s->fill_off = 0;
        }
    }
    return ESP_OK;
}

static bool clip_read(const clip_sink_t *s, size_t off, uint8_t *out, size_t n)
{
    size_t pos = 0;
    for (size_t i = 0; i < s->count && n > 0; i++) {
        const clip_block_t *b = &s->blocks[i];
        if (off >= pos + b->cap) {
            pos += b->cap;
            continue;
        }
        size_t inner = off - pos;
        size_t take = b->cap - inner;
        if (take > n) {
            take = n;
        }
        memcpy(out, b->buf + inner, take);
        out += take;
        off += take;
        n -= take;
        pos += b->cap;
    }
    return n == 0;
}

static void free_clip_parts(muse_clip_part_t *parts, size_t count)
{
    if (!parts) {
        return;
    }
    for (size_t i = 0; i < count; i++) {
        free(parts[i].alloc);
    }
    free(parts);
}

/* Fetch one whole WAV into PSRAM pieces. Returns true and hands over the
 * parts on success; the pieces play back to back as one continuous reply. */
static bool fetch_wav(const char *base, const char *id,
                      muse_clip_part_t **parts_out, size_t *count_out,
                      size_t *frames_out, size_t expected, bool *too_big)
{
    char url[URL_BUF];
    snprintf(url, sizeof(url), "%s/auto/wav?id=%s&ulaw=1", base, id);
    if (too_big) {
        *too_big = false;
    }

    size_t need = expected ? (expected / 2 + 256) : CLIP_MAX_BYTES;
    if (need > CLIP_MAX_BYTES) {
        ESP_LOGW(TAG, "auto: turn needs %u WAV bytes (~%u ulaw), over %u byte PSRAM clip envelope",
                 (unsigned)expected, (unsigned)need, (unsigned)CLIP_MAX_BYTES);
        if (too_big) {
            *too_big = true;
        }
        return false;
    }
    clip_sink_t s;
    if (!clip_alloc(&s, need)) {
        /* The board cannot hold this clip now. Retrying the same turn would
         * loop forever, so let the caller retire it on the relay. */
        if (too_big) {
            *too_big = true;
        }
        return false;
    }
    esp_http_client_config_t cfg = {};
    cfg.url = url;
    cfg.timeout_ms = 12000;
    cfg.buffer_size = 4096;
    cfg.event_handler = on_clip_data;
    cfg.user_data = &s;
    esp_http_client_handle_t c = esp_http_client_init(&cfg);
    if (!c) {
        clip_free(&s);
        return false;
    }
    esp_err_t err = esp_http_client_perform(c);
    int status = esp_http_client_get_status_code(c);
    esp_http_client_cleanup(c);
    if (err != ESP_OK || status != 200 || s.overflow || s.len <= 44) {
        ESP_LOGW(TAG, "auto: wav GET -> %s HTTP %d, %u bytes%s", esp_err_to_name(err),
                 status, (unsigned)s.len, s.overflow ? " (over cap)" : "");
        if (too_big && (s.overflow || status == 413)) {
            *too_big = true;
        }
        clip_free(&s);
        return false;
    }

    /* Read the WAV header from the block chain; keep the relay's exact PCM. */
    uint8_t hdr[12];
    if (!clip_read(&s, 0, hdr, sizeof(hdr)) ||
        memcmp(hdr, "RIFF", 4) != 0 || memcmp(hdr + 8, "WAVE", 4) != 0) {
        ESP_LOGW(TAG, "auto: reply is not WAV");
        clip_free(&s);
        return false;
    }
    size_t off = 12, data_at = 0, data_len = 0;
    uint16_t wav_fmt = 0, wav_bits = 0;
    while (off + 8 <= s.len) {
        uint8_t ch[8];
        if (!clip_read(&s, off, ch, sizeof(ch))) {
            break;
        }
        uint32_t n = (uint32_t)ch[4] | ((uint32_t)ch[5] << 8) |
                     ((uint32_t)ch[6] << 16) | ((uint32_t)ch[7] << 24);
        if (memcmp(ch, "fmt ", 4) == 0 && n >= 16 && off + 8 + 16 <= s.len) {
            uint8_t fb[16];
            if (clip_read(&s, off + 8, fb, sizeof(fb))) {
                wav_fmt = (uint16_t)(fb[0] | ((uint16_t)fb[1] << 8));
                wav_bits = (uint16_t)(fb[14] | ((uint16_t)fb[15] << 8));
            }
        }
        if (memcmp(ch, "data", 4) == 0) {
            data_at = off + 8;
            data_len = n;
            break;
        }
        off += 8 + n + (n & 1);
    }
    bool is_ulaw = (wav_fmt == 7 && wav_bits == 8);
    bool is_pcm16 = (wav_fmt == 1 && wav_bits == 16);
    if (!data_at || data_at > s.len || (size_t)data_len > s.len - data_at ||
        (!is_ulaw && !is_pcm16) ||
        (!is_ulaw && ((data_at & 1) || (data_len & 1)))) {
        ESP_LOGW(TAG, "auto: WAV fmt %u/%u bits has no usable data chunk",
                 (unsigned)wav_fmt, (unsigned)wav_bits);
        clip_free(&s);
        return false;
    }

    muse_clip_part_t *parts = calloc(s.count, sizeof(*parts));
    if (!parts) {
        clip_free(&s);
        return false;
    }
    size_t parts_n = s.count;
    for (size_t i = 0; i < parts_n; i++) {
        parts[i].alloc = s.blocks[i].buf;
        parts[i].pcm = NULL;
        parts[i].frames = 0;
        parts[i].is_ulaw = is_ulaw;
    }
    size_t pos = 0;
    size_t data_end = data_at + data_len;
    for (size_t i = 0; i < parts_n; i++) {
        size_t b_start = pos;
        size_t b_end = pos + s.blocks[i].cap;
        pos = b_end;
        size_t from = b_start > data_at ? b_start : data_at;
        size_t to = b_end < data_end ? b_end : data_end;
        if (to > from) {
            size_t rel = from - b_start;
            parts[i].pcm = (int16_t *)(s.blocks[i].buf + rel);
            parts[i].frames = is_ulaw ? (to - from) : (to - from) / 2;
        }
    }
    size_t frames = is_ulaw ? data_len : data_len / 2;
    ESP_LOGI(TAG, "auto: got %u bytes%s, %u frames (%.2f s) in %u PSRAM pieces at 16 kHz mono",
             (unsigned)data_len, is_ulaw ? " ulaw" : " PCM16",
             (unsigned)frames, frames / 16000.0, (unsigned)parts_n);
    *parts_out = parts;
    *count_out = parts_n;
    *frames_out = frames;
    return true;
}

static void auto_task(void *arg)
{
    (void)arg;
    char base[URL_MAX];
    bool announced = false;
    char cached_id[ID_MAX] = "";
    char cached_text[TEXT_MAX] = "";
    char skipped_id[ID_MAX] = "";
    muse_clip_part_t *cached_parts = NULL;
    size_t cached_count = 0;
    size_t cached_frames = 0;
    for (;;) {
        /* Block with no timeout. Only Tyree intent (or press) wakes radio. */
        xEventGroupWaitBits(s_auto_wake, AUTO_WAKE_BIT, pdTRUE, pdFALSE, portMAX_DELAY);
        if (!muse_wifi_connected()) {
            continue;
        }
        if (!willow_discovery_base(base, sizeof(base))) {
            continue;
        }
        if (!announced) {
            ESP_LOGI(TAG, "autonomous receiver polling %s/auto", base);
            announced = true;
        }

        char url[URL_BUF];
        snprintf(url, sizeof(url), "%s/auto", base);
        cJSON *doc = get_json(url);
        if (!doc) {
            willow_discovery_invalidate();
            continue;
        }
        bool pending = cJSON_IsTrue(cJSON_GetObjectItem(doc, "pending"));
        cJSON *jid = cJSON_GetObjectItem(doc, "id");
        cJSON *jtext = cJSON_GetObjectItem(doc, "text");
        cJSON *jbytes = cJSON_GetObjectItem(doc, "bytes");
        size_t expected = (cJSON_IsNumber(jbytes) && jbytes->valuedouble > 0)
                          ? (size_t)jbytes->valuedouble : 0;
        char id[ID_MAX] = "";
        char text[TEXT_MAX] = "";
        if (cJSON_IsString(jid)) {
            snprintf(id, sizeof(id), "%s", jid->valuestring);
        }
        if (cJSON_IsString(jtext)) {
            snprintf(text, sizeof(text), "%s", jtext->valuestring);
        }
        cJSON_Delete(doc);

        if (!pending || !id[0]) {
            skipped_id[0] = '\0';
            if (cached_parts) {
                free_clip_parts(cached_parts, cached_count);
                cached_parts = NULL;
                cached_count = 0;
                cached_frames = 0;
                cached_id[0] = '\0';
                cached_text[0] = '\0';
            }
            continue;
        }

        if (skipped_id[0] && strcmp(skipped_id, id) == 0) {
            /* Already told the relay this turn is over the PSRAM limit.
             * Wait quietly for the relay to retire it; never refetch it. */
            continue;
        }
        skipped_id[0] = '\0';

        if (strcmp(cached_id, id) != 0) {
            if (cached_parts) {
                free_clip_parts(cached_parts, cached_count);
                cached_parts = NULL;
                cached_count = 0;
                cached_frames = 0;
            }
            cached_id[0] = '\0';
            cached_text[0] = '\0';
            ESP_LOGI(TAG, "auto: turn %s waiting: %.80s", id, text);
            if (!muse_voice_auto_reserve()) {
                ESP_LOGI(TAG, "auto: Ears busy, turn %s waits for the next poll", id);
                continue;
            }
            size_t frames = 0;
            size_t parts_n = 0;
            bool too_big = false;
            muse_clip_part_t *parts = NULL;
            if (!fetch_wav(base, id, &parts, &parts_n, &frames, expected, &too_big)) {
                muse_voice_auto_release();
                if (too_big) {
                    /* Retry the skip next poll if the relay did not hear it. */
                    if (post_skip(base, id)) {
                        snprintf(skipped_id, sizeof(skipped_id), "%s", id);
                    }
                } else {
                    willow_discovery_invalidate();
                }
                continue;
            }
            cached_parts = parts;
            cached_count = parts_n;
            cached_frames = frames;
            snprintf(cached_id, sizeof(cached_id), "%s", id);
            snprintf(cached_text, sizeof(cached_text), "%s", text);
        } else if (!muse_voice_auto_reserve()) {
            ESP_LOGI(TAG, "auto: Ears busy, turn %s waits for the next poll", id);
            continue;
        }

        if (muse_voice_request_play_parts(cached_parts, cached_count, cached_text)) {
            /* Accepted: the voice task plays it and frees it. Only now is it
             * spoken, so only now is it acknowledged. */
            ESP_LOGI(TAG, "auto: queued turn %s for playback (%u frames)",
                     id, (unsigned)cached_frames);
            cached_parts = NULL;
            cached_count = 0;
            cached_frames = 0;
            cached_id[0] = '\0';
            cached_text[0] = '\0';
            post_ack(base, id);
        } else {
            /* A turn, a clip or a press owns the speaker. Keep the cached
             * WAV and try again next poll without downloading it again. */
            ESP_LOGW(TAG, "auto: speaker busy, turn %s stays cached", id);
            muse_voice_auto_release();
        }
    }
}

esp_err_t muse_auto_start(void)
{
    if (!s_auto_wake) {
        s_auto_wake = xEventGroupCreate();
    }
    if (!s_auto_wake) {
        return ESP_ERR_NO_MEM;
    }
    /* Stack in PSRAM: this task never writes flash, and TLS needs room. */
    if (xTaskCreatePinnedToCoreWithCaps(auto_task, "willow_auto", 16384, NULL, 3, NULL, 0,
                                        MUSE_BIG_CAPS) != pdPASS) {
        return ESP_ERR_NO_MEM;
    }
    return ESP_OK;
}
