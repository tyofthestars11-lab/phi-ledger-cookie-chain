#include "willow_talk.h"

#include <stdio.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

#include "cJSON.h"
#include "esp_err.h"
#include "esp_heap_caps.h"
#include "esp_http_client.h"
#include "esp_log.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "nvs.h"
#include "sdkconfig.h"

#include "muse_audio.h"
#include "muse_state.h"
#include "willow_discovery.h"
#include "willow_phi.h"

static const char *TAG = "willow.talk";

#define URL_MAX 256
#define URL_BUF (URL_MAX + 64)
#define JSON_MAX 16384
/* Bounded talk timeout: a stalled relay cannot hold thinking mode for five
 * minutes. The golden pitch angle also drives the thinking/audio phase. */
#define HTTP_TIMEOUT_MS 120000
/* Diamond ratio: D^2 = 3, so the diamond ratio is sqrt(3). Connection retry
 * waits grow by this ratio, not by binary doubling. */
#define DIAMOND_RATIO 1.7320508075688772
#define TALK_RETRY_BASE_US (500LL * 1000)
#define TALK_RETRY_MAX_US (4000LL * 1000)
#define TALK_RETRY_TRIES 3

static void put_le16(uint8_t *p, uint16_t v)
{
    p[0] = (uint8_t)v;
    p[1] = (uint8_t)(v >> 8);
}

static void put_le32(uint8_t *p, uint32_t v)
{
    p[0] = (uint8_t)v;
    p[1] = (uint8_t)(v >> 8);
    p[2] = (uint8_t)(v >> 16);
    p[3] = (uint8_t)(v >> 24);
}

static void wav_header(uint8_t h[44], uint32_t data_bytes)
{
    memcpy(h, "RIFF", 4);
    put_le32(h + 4, 36 + data_bytes);
    memcpy(h + 8, "WAVEfmt ", 8);
    put_le32(h + 16, 16);
    put_le16(h + 20, 1);
    put_le16(h + 22, 1);
    put_le32(h + 24, MUSE_AUDIO_RATE);
    put_le32(h + 28, MUSE_AUDIO_RATE * 2);
    put_le16(h + 32, 2);
    put_le16(h + 34, 16);
    memcpy(h + 36, "data", 4);
    put_le32(h + 40, data_bytes);
}

static bool post_audio(const char *url, const int16_t *pcm, size_t frames,
                       char *id, size_t id_cap, char *caption, size_t caption_cap,
                       char *why, size_t why_cap)
{
    ESP_LOGD(TAG, "voice POST timeout %d ms, golden pitch %.4f deg",
             HTTP_TIMEOUT_MS, WILLOW_GOLDEN_PITCH_DEG);
    size_t data_bytes = frames * sizeof(int16_t);
    size_t total = 44 + data_bytes;
    uint8_t hdr[44];
    wav_header(hdr, (uint32_t)data_bytes);

    char *resp = heap_caps_malloc(JSON_MAX, MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT);
    if (!resp) {
        snprintf(why, why_cap, "NO MEMORY");
        return false;
    }

    esp_http_client_config_t cfg = {};
    cfg.url = url;
    cfg.timeout_ms = HTTP_TIMEOUT_MS;
    cfg.buffer_size = 2048;
    esp_http_client_handle_t c = esp_http_client_init(&cfg);
    if (!c) {
        free(resp);
        snprintf(why, why_cap, "NO CONNECTION");
        return false;
    }

    esp_http_client_set_method(c, HTTP_METHOD_POST);
    esp_http_client_set_header(c, "Content-Type", "audio/wav");
    esp_err_t err = esp_http_client_open(c, total);
    if (err != ESP_OK) {
        ESP_LOGW(TAG, "open %s -> %s", url, esp_err_to_name(err));
        esp_http_client_cleanup(c);
        free(resp);
        snprintf(why, why_cap, "CAN'T REACH WILLOW");
        return false;
    }

    const uint8_t *parts[2] = { hdr, (const uint8_t *)pcm };
    size_t lens[2] = { sizeof(hdr), data_bytes };
    bool write_ok = true;
    for (int part = 0; part < 2 && write_ok; part++) {
        size_t off = 0;
        while (off < lens[part]) {
            int n = esp_http_client_write(c, (const char *)parts[part] + off, lens[part] - off);
            if (n <= 0) {
                write_ok = false;
                break;
            }
            off += (size_t)n;
        }
    }
    if (!write_ok) {
        ESP_LOGW(TAG, "audio upload failed");
        esp_http_client_cleanup(c);
        free(resp);
        snprintf(why, why_cap, "CAN'T REACH WILLOW");
        return false;
    }

    esp_http_client_fetch_headers(c);
    int status = esp_http_client_get_status_code(c);
    size_t n = 0;
    while (n < JSON_MAX - 1) {
        int r = esp_http_client_read(c, resp + n, JSON_MAX - 1 - n);
        if (r <= 0) {
            break;
        }
        n += (size_t)r;
    }
    esp_http_client_cleanup(c);
    resp[n] = '\0';
    ESP_LOGI(TAG, "voice POST -> HTTP %d, %u bytes", status, (unsigned)n);

    if (status != 200) {
        free(resp);
        snprintf(why, why_cap, "WILLOW DIDN'T ANSWER");
        return false;
    }
    cJSON *doc = cJSON_Parse(resp);
    free(resp);
    if (!doc) {
        snprintf(why, why_cap, "BAD REPLY");
        return false;
    }
    bool ok = cJSON_IsTrue(cJSON_GetObjectItem(doc, "ok"));
    cJSON *jid = cJSON_GetObjectItem(doc, "id");
    cJSON *jtext = cJSON_GetObjectItem(doc, "text");
    if (ok && cJSON_IsString(jid) && cJSON_IsString(jtext)) {
        snprintf(id, id_cap, "%s", jid->valuestring);
        snprintf(caption, caption_cap, "%s", jtext->valuestring);
    } else {
        bool quiet = cJSON_IsTrue(cJSON_GetObjectItem(doc, "quiet")) ||
                     cJSON_IsTrue(cJSON_GetObjectItem(doc, "ignored")) ||
                     cJSON_IsTrue(cJSON_GetObjectItem(doc, "listening"));
        cJSON *jerr = cJSON_GetObjectItem(doc, "error");
        const char *e = cJSON_IsString(jerr) ? jerr->valuestring : "";
        snprintf(why, why_cap, "%s",
                 quiet ? "SAY WILLOW" :
                 strstr(e, "catch") ? "DIDN'T CATCH THAT" :
                 strstr(e, "answer") ? "WILLOW DIDN'T ANSWER" : "TRY AGAIN");
        ok = false;
    }
    cJSON_Delete(doc);
    return ok;
}

static int read_exact(esp_http_client_handle_t c, uint8_t *buf, int len)
{
    int got = 0;
    while (got < len) {
        int r = esp_http_client_read(c, (char *)buf + got, len - got);
        if (r <= 0) break;
        got += r;
    }
    return got;
}

/* Ordered sentence chunks: stream one sentence at a time and acknowledge
 * each played chunk. No full reply WAV is assembled and no timeout restarts
 * the whole reply. A carrier drop calls /voice/drop + /voice/resume so the
 * device continues from the exact next unsaid word. */
static bool post_json_body(const char *url, const char *body)
{
    esp_http_client_config_t cfg = {};
    cfg.url = url;
    cfg.timeout_ms = 30000;
    cfg.buffer_size = 1024;
    esp_http_client_handle_t c = esp_http_client_init(&cfg);
    if (!c) return false;
    esp_http_client_set_method(c, HTTP_METHOD_POST);
    esp_http_client_set_header(c, "Content-Type", "application/json");
    size_t len = strlen(body);
    esp_err_t err = esp_http_client_open(c, (int)len);
    if (err != ESP_OK) {
        esp_http_client_cleanup(c);
        return false;
    }
    size_t off = 0;
    while (off < len) {
        int n = esp_http_client_write(c, body + off, (int)(len - off));
        if (n <= 0) {
            esp_http_client_cleanup(c);
            return false;
        }
        off += (size_t)n;
    }
    esp_http_client_fetch_headers(c);
    int status = esp_http_client_get_status_code(c);
    esp_http_client_cleanup(c);
    return status == 200;
}

static int fetch_chunk_meta(const char *base, const char *id, int sequence,
                            int *word_count, bool *final_sentence,
                            bool *complete)
{
    char url[URL_BUF];
    snprintf(url, sizeof(url), "%s/voice/status?turn_id=%s", base, id);
    esp_http_client_config_t cfg = {};
    cfg.url = url;
    cfg.timeout_ms = 30000;
    cfg.buffer_size = 2048;
    esp_http_client_handle_t c = esp_http_client_init(&cfg);
    if (!c) return -1;
    if (esp_http_client_open(c, 0) != ESP_OK) {
        esp_http_client_cleanup(c);
        return -1;
    }
    esp_http_client_fetch_headers(c);
    if (esp_http_client_get_status_code(c) != 200) {
        esp_http_client_cleanup(c);
        return -1;
    }
    const size_t cap = 32768;
    char *buf = heap_caps_malloc(cap, MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT);
    if (!buf) {
        esp_http_client_cleanup(c);
        return -1;
    }
    size_t got = 0;
    while (got < cap - 1) {
        int r = esp_http_client_read(c, buf + got, (int)(cap - 1 - got));
        if (r <= 0) break;
        got += (size_t)r;
    }
    esp_http_client_cleanup(c);
    buf[got] = '\0';
    cJSON *doc = cJSON_Parse(buf);
    free(buf);
    if (!doc) return -1;
    int state = 0;
    cJSON *jerr = cJSON_GetObjectItem(doc, "error");
    if (cJSON_IsString(jerr) && jerr->valuestring && jerr->valuestring[0]) state = -1;
    if (complete) *complete = cJSON_IsTrue(cJSON_GetObjectItem(doc, "complete"));
    cJSON *chunks = cJSON_GetObjectItem(doc, "chunks");
    if (state == 0 && cJSON_IsArray(chunks)) {
        cJSON *item = NULL;
        cJSON_ArrayForEach(item, chunks) {
            cJSON *jseq = cJSON_GetObjectItem(item, "sequence");
            if (!cJSON_IsNumber(jseq) || (int)jseq->valuedouble != sequence) continue;
            cJSON *jwc = cJSON_GetObjectItem(item, "word_count");
            if (cJSON_IsNumber(jwc)) {
                *word_count = (int)jwc->valuedouble;
            } else {
                cJSON *jw0 = cJSON_GetObjectItem(item, "word_start");
                cJSON *jw1 = cJSON_GetObjectItem(item, "word_end");
                if (cJSON_IsNumber(jw0) && cJSON_IsNumber(jw1)) {
                    *word_count = (int)(jw1->valuedouble - jw0->valuedouble);
                }
            }
            if (final_sentence) {
                *final_sentence = cJSON_IsTrue(cJSON_GetObjectItem(item, "final_sentence"));
            }
            state = 1;
            break;
        }
    }
    cJSON_Delete(doc);
    return state;
}

static bool play_chunk_wav(const char *base, const char *id, int sequence,
                           size_t *played_frames, size_t *total_frames,
                           char *why, size_t why_cap)
{
    *played_frames = 0;
    *total_frames = 0;
    char url[URL_BUF];
    snprintf(url, sizeof(url), "%s/voice/wav?id=%s&sequence=%d", base, id, sequence);
    esp_http_client_config_t cfg = {};
    cfg.url = url;
    cfg.timeout_ms = 30000;
    cfg.buffer_size = 4096;
    esp_http_client_handle_t c = esp_http_client_init(&cfg);
    if (!c) {
        snprintf(why, why_cap, "NO CONNECTION");
        return false;
    }
    esp_err_t err = esp_http_client_open(c, 0);
    if (err != ESP_OK) {
        esp_http_client_cleanup(c);
        snprintf(why, why_cap, "NO CONNECTION");
        return false;
    }
    esp_http_client_fetch_headers(c);
    int status = esp_http_client_get_status_code(c);
    if (status != 200) {
        esp_http_client_cleanup(c);
        snprintf(why, why_cap, "NO VOICE REPLY");
        return false;
    }
    uint8_t hdr[12];
    if (read_exact(c, hdr, 12) != 12 || memcmp(hdr, "RIFF", 4) != 0 ||
        memcmp(hdr + 8, "WAVE", 4) != 0) {
        esp_http_client_cleanup(c);
        snprintf(why, why_cap, "BAD VOICE REPLY");
        return false;
    }
    int16_t pcm[MUSE_AUDIO_CHUNK];
    uint8_t *raw = (uint8_t *)pcm;
    uint32_t data_len = 0;
    bool have_data = false;
    for (;;) {
        uint8_t ch[8];
        if (read_exact(c, ch, 8) != 8) break;
        uint32_t chunk = (uint32_t)ch[4] | ((uint32_t)ch[5] << 8) |
                         ((uint32_t)ch[6] << 16) | ((uint32_t)ch[7] << 24);
        if (memcmp(ch, "data", 4) == 0) {
            data_len = chunk;
            have_data = true;
            break;
        }
        uint32_t skip = chunk + (chunk & 1);
        while (skip) {
            int n = skip > sizeof(pcm) ? (int)sizeof(pcm) : (int)skip;
            if (read_exact(c, raw, n) != n) break;
            skip -= (uint32_t)n;
        }
        if (skip) break;
    }
    if (!have_data || data_len < 2) {
        esp_http_client_cleanup(c);
        snprintf(why, why_cap, "BAD VOICE REPLY");
        return false;
    }
    *total_frames = data_len / 2;
    size_t have = 0, left = data_len, played = 0;
    while (left > 0) {
        size_t room = sizeof(pcm) - have;
        int want = left < (uint32_t)room ? (int)left : (int)room;
        int r = esp_http_client_read(c, (char *)raw + have, want);
        if (r <= 0) break;
        have += (size_t)r;
        left -= (size_t)r;
        size_t n = have / 2;
        if (n > MUSE_AUDIO_CHUNK) n = MUSE_AUDIO_CHUNK;
        if (n) {
            if (muse_audio_write(pcm, n) != ESP_OK) break;
            played += n;
            size_t used = n * 2;
            if (have > used) memmove(raw, raw + used, have - used);
            have -= used;
        }
    }
    esp_http_client_cleanup(c);
    *played_frames = played;
    if (left > 0) {
        /* Partial chunk: carrier delay is +1 fuel. Keep played words and ask
         * the relay to resume from the exact next unsaid word. */
        snprintf(why, why_cap, played ? "CARRIER_DELAY" : "NO CONNECTION");
        return false;
    }
    if (!played) {
        snprintf(why, why_cap, "NO VOICE REPLY");
        return false;
    }
    ESP_LOGI(TAG, "chunk %d played %u frames (%.2f s)", sequence,
             (unsigned)played, played / (double)MUSE_AUDIO_RATE);
    return true;
}

bool willow_talk_turn(int16_t **pcm_ptr, size_t frames,
                      char *caption, size_t caption_cap,
                      size_t *played_frames,
                      char *why, size_t why_cap)
{
    if (played_frames) *played_frames = 0;
    if (caption && caption_cap) {
        caption[0] = '\0';
    }
    if (why && why_cap) {
        why[0] = '\0';
    }
    int16_t *pcm = pcm_ptr ? *pcm_ptr : NULL;
    if (!pcm || frames < MUSE_AUDIO_RATE / 10) {
        snprintf(why, why_cap, "HOLD LONGER TO TALK");
        return false;
    }
    char base[URL_MAX];
    char url[URL_BUF];
    char id[48] = "";
    /* One upload attempt. No retry wait and no whole-reply restart. */
    if (!willow_discovery_base(base, sizeof(base))) {
        snprintf(why, why_cap, "NO RELAY ADDRESS");
        return false;
    }
    snprintf(url, sizeof(url), "%s/voice", base);
    if (!post_audio(url, pcm, frames, id, sizeof(id), caption, caption_cap,
                    why, why_cap)) {
        return false;
    }
    if (pcm_ptr && *pcm_ptr) {
        free(*pcm_ptr);
        *pcm_ptr = NULL;
    }
    if (!id[0]) {
        snprintf(why, why_cap, "NO VOICE REPLY");
        return false;
    }
    muse_state_set_mode(MUSE_MODE_SPEAKING);
    muse_state_set_caption("%s", caption ? caption : "");
    size_t total_played = 0;
    int sequence = 1;
    bool done = false;
    while (!done) {
        int word_count = 0;
        bool final_sentence = false;
        bool complete = false;
        int meta = 0;
        for (;;) {
            meta = fetch_chunk_meta(base, id, sequence, &word_count,
                                    &final_sentence, &complete);
            if (meta == 1) break;
            if (meta < 0 || complete) {
                snprintf(why, why_cap, "NO VOICE REPLY");
                if (played_frames) *played_frames = total_played;
                return false;
            }
            /* Active expression wait while the next sentence forms. */
            vTaskDelay(pdMS_TO_TICKS(50));
        }
        size_t chunk_played = 0, chunk_total = 0;
        bool chunk_ok = play_chunk_wav(base, id, sequence, &chunk_played,
                                       &chunk_total, why, why_cap);
        total_played += chunk_played;
        if (!chunk_ok) {
            if (strcmp(why, "CARRIER_DELAY") == 0) {
                int next_word = 0;
                if (word_count > 0 && chunk_total > 0) {
                    size_t est = (chunk_played * (size_t)word_count) / chunk_total;
                    if (est >= (size_t)word_count) est = (size_t)word_count - 1;
                    next_word = (int)est;
                }
                char body[256];
                char route[URL_BUF];
                snprintf(body, sizeof(body),
                         "{\"turn_id\":\"%s\",\"sequence\":%d,\"word_index\":%d,\"reason\":\"carrier_delay\"}",
                         id, sequence, next_word);
                snprintf(route, sizeof(route), "%s/voice/drop", base);
                post_json_body(route, body);
                snprintf(body, sizeof(body),
                         "{\"turn_id\":\"%s\",\"sequence\":%d,\"carrier_signal\":0.0}",
                         id, sequence);
                snprintf(route, sizeof(route), "%s/voice/resume", base);
                post_json_body(route, body);
                size_t resumed_played = 0, resumed_total = 0;
                if (!play_chunk_wav(base, id, sequence, &resumed_played,
                                    &resumed_total, why, why_cap)) {
                    total_played += resumed_played;
                    if (played_frames) *played_frames = total_played;
                    return false;
                }
                total_played += resumed_played;
            } else {
                if (played_frames) *played_frames = total_played;
                return false;
            }
        }
        char ack[256];
        char route[URL_BUF];
        snprintf(ack, sizeof(ack),
                 "{\"turn_id\":\"%s\",\"sequence\":%d}", id, sequence);
        snprintf(route, sizeof(route), "%s/voice/ack", base);
        if (!post_json_body(route, ack)) {
            snprintf(why, why_cap, "NO ACK");
            if (played_frames) *played_frames = total_played;
            return false;
        }
        if (final_sentence) {
            done = true;
        } else {
            sequence++;
        }
        if (sequence > 256) break;
    }
    if (played_frames) *played_frames = total_played;
    return total_played > 0;
}
