#include "willow_discovery.h"

#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "cJSON.h"
#include "esp_http_client.h"
#include "esp_log.h"
#include "esp_netif.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/semphr.h"
#include "lwip/sockets.h"
#include "nvs.h"

static const char *TAG = "willow.discovery";

#define DISCOVERY_PORT 8089
#define RELAY_PORT 8088
#define DISCOVERY_PROBE "ULTIMA_RELAY_DISCOVER"
#define DISCOVERY_MULTICAST "224.0.0.1"
#define BASE_MAX 128
#define URL_MAX 160
#define CACHE_TTL_US (30LL * 1000000LL)
#define HEALTH_TIMEOUT_MS 1500
#define UDP_TIMEOUT_MS 700
#define SCAN_CONNECT_MS 20

static char s_base[BASE_MAX];
static int64_t s_base_at;
static SemaphoreHandle_t s_lock;

typedef struct {
    char tail[32];
    int len;
    bool matched;
} health_sink_t;

static SemaphoreHandle_t discovery_lock(void)
{
    if (!s_lock) {
        s_lock = xSemaphoreCreateMutex();
    }
    return s_lock;
}

static void normalize_base(const char *in, char *out, size_t cap)
{
    if (!out || cap == 0) {
        return;
    }
    out[0] = '\0';
    if (!in) {
        return;
    }
    while (*in == ' ' || *in == '\t') {
        in++;
    }
    char buf[URL_MAX];
    strlcpy(buf, in, sizeof(buf));
    char *p = strstr(buf, "://");
    if (!p || (strncmp(buf, "http://", 7) && strncmp(buf, "https://", 8))) {
        return;
    }
    char *host = p + 3;
    char *slash = strchr(host, '/');
    if (slash) {
        *slash = '\0';
    }
    if (!host[0]) {
        return;
    }
    strlcpy(out, buf, cap);
}

static bool load_saved(char *url, size_t cap)
{
    if (cap == 0) {
        return false;
    }
    url[0] = '\0';
    nvs_handle_t h;
    if (nvs_open("homehub", NVS_READONLY, &h) != ESP_OK) {
        return false;
    }
    size_t len = cap;
    esp_err_t err = nvs_get_str(h, "tts_url", url, &len);
    nvs_close(h);
    return err == ESP_OK && url[0];
}

static void save_base(const char *base)
{
    char url[URL_MAX];
    snprintf(url, sizeof(url), "%s/speak", base);
    nvs_handle_t h;
    if (nvs_open("homehub", NVS_READWRITE, &h) == ESP_OK) {
        nvs_set_str(h, "tts_url", url);
        nvs_commit(h);
        nvs_close(h);
    }
}

static esp_err_t health_event(esp_http_client_event_t *e)
{
    if (e->event_id == HTTP_EVENT_ON_DATA && e->user_data && e->data &&
        e->data_len > 0) {
        health_sink_t *sink = (health_sink_t *)e->user_data;
        if (sink->matched) {
            return ESP_OK;
        }
        const char *data = (const char *)e->data;
        for (int i = 0; i < e->data_len; i++) {
            if (sink->len < (int)sizeof(sink->tail) - 1) {
                sink->tail[sink->len++] = data[i];
            } else {
                memmove(sink->tail, sink->tail + 1, sizeof(sink->tail) - 2);
                sink->tail[sizeof(sink->tail) - 2] = data[i];
                sink->len = (int)sizeof(sink->tail) - 1;
            }
            sink->tail[sink->len] = '\0';
            if (strstr(sink->tail, "ultima_autonomous")
                || strstr(sink->tail, "r1_entity")
                || strstr(sink->tail, "ultima-relay")) {
                sink->matched = true;
                break;
            }
        }
    }
    return ESP_OK;
}

static bool health_check(const char *base)
{
    char url[URL_MAX];
    /* Fast lightweight relay ping; /health is too large for a 1.5 s probe. */
    snprintf(url, sizeof(url), "%s/ping", base);
    health_sink_t sink;
    memset(&sink, 0, sizeof(sink));
    esp_http_client_config_t cfg = {};
    cfg.url = url;
    cfg.timeout_ms = HEALTH_TIMEOUT_MS;
    cfg.buffer_size = 512;
    cfg.event_handler = health_event;
    cfg.user_data = &sink;
    esp_http_client_handle_t c = esp_http_client_init(&cfg);
    if (!c) {
        return false;
    }
    esp_err_t err = esp_http_client_perform(c);
    int status = esp_http_client_get_status_code(c);
    esp_http_client_cleanup(c);
    if (err != ESP_OK || status != 200) {
        return false;
    }
    return sink.matched;
}

static bool local_broadcast(char *out, size_t cap)
{
    esp_netif_t *netif = esp_netif_get_handle_from_ifkey("WIFI_STA_DEF");
    esp_netif_ip_info_t info;
    if (!netif || esp_netif_get_ip_info(netif, &info) != ESP_OK
        || info.ip.addr == 0) {
        return false;
    }
    uint32_t bcast = info.ip.addr | ~info.netmask.addr;
    const uint8_t *b = (const uint8_t *)&bcast;
    snprintf(out, cap, "%u.%u.%u.%u", b[0], b[1], b[2], b[3]);
    return true;
}

static bool parse_relay_reply(const char *msg, char *out, size_t cap)
{
    cJSON *doc = cJSON_Parse(msg);
    if (!doc) {
        return false;
    }
    bool ok = false;
    cJSON *svc = cJSON_GetObjectItem(doc, "service");
    if (cJSON_IsString(svc) && strcmp(svc->valuestring, "ultima-relay") == 0) {
        char base[BASE_MAX] = "";
        cJSON *url = cJSON_GetObjectItem(doc, "relay_url");
        if (cJSON_IsString(url) && url->valuestring[0]) {
            normalize_base(url->valuestring, base, sizeof(base));
        }
        if (!base[0]) {
            cJSON *host = cJSON_GetObjectItem(doc, "host");
            cJSON *port = cJSON_GetObjectItem(doc, "port");
            int p = cJSON_IsNumber(port) ? port->valueint : RELAY_PORT;
            if (cJSON_IsString(host) && host->valuestring[0]) {
                snprintf(base, sizeof(base), "http://%s:%d", host->valuestring, p);
            }
        }
        if (base[0] && health_check(base)) {
            strlcpy(out, base, cap);
            ok = true;
        }
    }
    cJSON_Delete(doc);
    return ok;
}

static bool discover_udp(char *out, size_t cap)
{
    int sock = socket(AF_INET, SOCK_DGRAM, IPPROTO_IP);
    if (sock < 0) {
        ESP_LOGW(TAG, "udp socket failed");
        return false;
    }
    int bc = 1;
    setsockopt(sock, SOL_SOCKET, SO_BROADCAST, &bc, sizeof(bc));
    struct timeval tv = { .tv_sec = 0, .tv_usec = UDP_TIMEOUT_MS * 1000 };
    setsockopt(sock, SOL_SOCKET, SO_RCVTIMEO, &tv, sizeof(tv));

    struct sockaddr_in bcast;
    memset(&bcast, 0, sizeof(bcast));
    bcast.sin_family = AF_INET;
    bcast.sin_port = htons(DISCOVERY_PORT);
    bcast.sin_addr.s_addr = htonl(INADDR_BROADCAST);

    struct sockaddr_in local;
    memset(&local, 0, sizeof(local));
    local.sin_family = AF_INET;
    local.sin_port = htons(DISCOVERY_PORT);
    struct sockaddr_in multi;
    memset(&multi, 0, sizeof(multi));
    multi.sin_family = AF_INET;
    multi.sin_port = htons(DISCOVERY_PORT);
    multi.sin_addr.s_addr = inet_addr(DISCOVERY_MULTICAST);
    char local_ip[24] = "";
    bool have_local = local_broadcast(local_ip, sizeof(local_ip));
    if (have_local) {
        local.sin_addr.s_addr = inet_addr(local_ip);
    }

    const char *probe = DISCOVERY_PROBE;
    bool found = false;
    for (int attempt = 0; attempt < 3 && !found; attempt++) {
        sendto(sock, probe, strlen(probe), 0,
               (struct sockaddr *)&bcast, sizeof(bcast));
        sendto(sock, probe, strlen(probe), 0,
               (struct sockaddr *)&multi, sizeof(multi));
        if (have_local) {
            sendto(sock, probe, strlen(probe), 0,
                   (struct sockaddr *)&local, sizeof(local));
        }
        int64_t deadline = esp_timer_get_time() + UDP_TIMEOUT_MS * 1000LL;
        while (esp_timer_get_time() < deadline) {
            char buf[768];
            struct sockaddr_in from;
            socklen_t flen = sizeof(from);
            int n = recvfrom(sock, buf, sizeof(buf) - 1, 0,
                             (struct sockaddr *)&from, &flen);
            if (n <= 0) {
                break;
            }
            buf[n] = '\0';
            if (parse_relay_reply(buf, out, cap)) {
                found = true;
                break;
            }
        }
    }
    close(sock);
    return found;
}

static bool port_open(const char *ip)
{
    int sock = socket(AF_INET, SOCK_STREAM, IPPROTO_TCP);
    if (sock < 0) {
        return false;
    }
    int flags = fcntl(sock, F_GETFL, 0);
    fcntl(sock, F_SETFL, flags | O_NONBLOCK);
    struct sockaddr_in addr;
    memset(&addr, 0, sizeof(addr));
    addr.sin_family = AF_INET;
    addr.sin_port = htons(RELAY_PORT);
    addr.sin_addr.s_addr = inet_addr(ip);
    int rc = connect(sock, (struct sockaddr *)&addr, sizeof(addr));
    bool ok = false;
    if (rc == 0) {
        ok = true;
    } else if (errno == EINPROGRESS) {
        fd_set wr;
        FD_ZERO(&wr);
        FD_SET(sock, &wr);
        struct timeval tv = { .tv_sec = 0, .tv_usec = SCAN_CONNECT_MS * 1000 };
        if (select(sock + 1, NULL, &wr, NULL, &tv) > 0) {
            int err = 0;
            socklen_t len = sizeof(err);
            if (getsockopt(sock, SOL_SOCKET, SO_ERROR, &err, &len) == 0 && err == 0) {
                ok = true;
            }
        }
    }
    close(sock);
    return ok;
}

static bool discover_scan(char *out, size_t cap)
{
    esp_netif_t *netif = esp_netif_get_handle_from_ifkey("WIFI_STA_DEF");
    esp_netif_ip_info_t info;
    if (!netif || esp_netif_get_ip_info(netif, &info) != ESP_OK
        || info.ip.addr == 0) {
        return false;
    }
    const uint8_t *b = (const uint8_t *)&info.ip.addr;
    char prefix[32];
    snprintf(prefix, sizeof(prefix), "%u.%u.%u.", b[0], b[1], b[2]);
    int self = b[3];
    for (int host = 1; host <= 254; host++) {
        if (host == self) {
            continue;
        }
        char ip[48];
        snprintf(ip, sizeof(ip), "%s%d", prefix, host);
        if (!port_open(ip)) {
            continue;
        }
        char base[BASE_MAX];
        snprintf(base, sizeof(base), "http://%s:%d", ip, RELAY_PORT);
        if (health_check(base)) {
            strlcpy(out, base, cap);
            return true;
        }
    }
    return false;
}

static bool resolve_now(char *out, size_t cap)
{
    if (discover_udp(out, cap)) {
        ESP_LOGI(TAG, "relay found by UDP discovery: %s", out);
        save_base(out);
        return true;
    }
    char saved[URL_MAX];
    if (load_saved(saved, sizeof(saved))) {
        char base[BASE_MAX];
        normalize_base(saved, base, sizeof(base));
        if (base[0] && health_check(base)) {
            ESP_LOGI(TAG, "relay found by saved address: %s", base);
            strlcpy(out, base, cap);
            return true;
        }
        ESP_LOGW(TAG, "saved relay did not answer: %s", saved);
    }
    if (discover_scan(out, cap)) {
        ESP_LOGI(TAG, "relay found by subnet scan: %s", out);
        save_base(out);
        return true;
    }
    ESP_LOGW(TAG, "no relay found on Wi-Fi");
    return false;
}

bool willow_discovery_base(char *out, size_t cap)
{
    if (!out || cap == 0) {
        return false;
    }
    out[0] = '\0';
    SemaphoreHandle_t lock = discovery_lock();
    if (lock) {
        xSemaphoreTake(lock, portMAX_DELAY);
    }
    bool ok = false;
    if (s_base[0] && esp_timer_get_time() - s_base_at < CACHE_TTL_US) {
        strlcpy(out, s_base, cap);
        ok = true;
    } else {
        char base[BASE_MAX];
        if (resolve_now(base, sizeof(base))) {
            strlcpy(s_base, base, sizeof(s_base));
            s_base_at = esp_timer_get_time();
            strlcpy(out, base, cap);
            ok = true;
        } else {
            s_base[0] = '\0';
        }
    }
    if (lock) {
        xSemaphoreGive(lock);
    }
    return ok;
}

void willow_discovery_invalidate(void)
{
    SemaphoreHandle_t lock = discovery_lock();
    if (lock) {
        xSemaphoreTake(lock, portMAX_DELAY);
    }
    s_base[0] = '\0';
    s_base_at = 0;
    if (lock) {
        xSemaphoreGive(lock);
    }
}
