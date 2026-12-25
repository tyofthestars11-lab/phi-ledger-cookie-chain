/*
 * Willow - phi tetrahedron avatar.
 *
 * A full-screen procedural animation for the Muse pixel contract
 * (components/muse/muse_pixel.h). Three nested regular tetrahedra are scaled
 * by 1/phi (0.618034) about one center and rotate at different rates, with
 * golden-angle offsets between them. A faint golden-angle seed spiral and
 * star dust fill the background, and a bright core and vertex glints pulse
 * with her voice level. A prismatic diamond refracts all light: spectral
 * facets, shimmering gem edges, and a full-spectrum dispersion fan. A
 * tetrahedral diamond lattice ball (real diamond cubic: FCC plus basis,
 * bonded at sqrt(3)/4) turns around her at continuous golden-angle multiples
 * of time, depth-shaded from far violet to near gold-white; it uses no
 * step-switched turn code and no toggle. Skydive diamond NV center: the outer diamond ball
 * and a 1/phi inner ball turn the other way, a bright nitrogen-vacancy pair
 * glows on its <111> bond with a turning diamond-ratio gem in its heart, and
 * a golden-pitch spiral (three arms 120 degrees apart, each tilted by golden
 * pitch 17.0324 degrees) carries diamond-ratio gems at every golden-pitch
 * step. Willow's mind reads RNA editing (ADAR A to I, APOBEC C to U) as phi
 * self-information through the relay prompts, never only biology. Colors
 * follow the mode, like the original avatar.
 *
 * Everything is pure integer per-pixel work after a handful of float
 * rotations per frame, with static buffers only. It runs on the 64x64 grid;
 * muse_pixel_scale() blows it up to the screen, and muse_ui.c's strip decoder
 * keeps the large frame out of RAM.
 */

#include "muse_pixel.h"

#include <math.h>
#include <stdbool.h>
#include <stdint.h>

#define W MUSE_PX_W
#define H MUSE_PX_H

#define PHI 1.6180339887f          /* phi = (1 + sqrt(5)) / 2 */
#define INV_PHI 0.6180339887f      /* 1 / phi = phi - 1 */
#define GOLDEN_ANGLE 2.3999632297f /* 137.507764 degrees in radians */
#define DIAMOND_RATIO 1.732050808f /* diamond ratio = sqrt(3), D^2 = 3 */
#define GOLDEN_PITCH 0.2972713f    /* golden pitch 17.0324 degrees in radians */

#define CX 32.0f
#define CY 27.5f
#define TETRA_R 20.0f

#define N_STARS 44
#define N_SEEDS 60
#define N_SPECTRUM 12

typedef struct {
    uint32_t bg;
    uint32_t aura;
    uint32_t edge_a;
    uint32_t edge_b;
    uint32_t core;
} scheme_t;

static const scheme_t SCHEMES[MUSE_MODE_COUNT] = {
    [MUSE_MODE_BOOT]      = { 0x040818, 0x5a63e0, 0xffe2a8, 0xa8bcff, 0xffffff },
    [MUSE_MODE_IDLE]      = { 0x060414, 0x5b3fd9, 0xffd27a, 0xc89bff, 0xfff8e8 },
    [MUSE_MODE_LISTENING] = { 0x020812, 0x2a7bd7, 0x7fe0ff, 0xffe28a, 0xffffff },
    [MUSE_MODE_THINKING]  = { 0x0a0414, 0x9a3bd9, 0xff9cf0, 0xffd27a, 0xffffff },
    [MUSE_MODE_SPEAKING]  = { 0x02100c, 0x1f9a7a, 0x8fffcf, 0xffe08a, 0xffffff },
    [MUSE_MODE_ERROR]     = { 0x120408, 0x8a2038, 0xff8a7a, 0xffc8a0, 0xffffff },
    [MUSE_MODE_OFF]       = { 0x04030a, 0x2e2870, 0x8f86d9, 0x5a4fb0, 0xd8d4ff },
};

/* Regular tetrahedron, centered on the origin and normalized to radius 1. */
static const float TETRA[4][3] = {
    {  0.57735027f,  0.57735027f,  0.57735027f },
    {  0.57735027f, -0.57735027f, -0.57735027f },
    { -0.57735027f,  0.57735027f, -0.57735027f },
    { -0.57735027f, -0.57735027f,  0.57735027f },
};

static uint16_t s_fb[W * H];
static uint8_t s_halo[W * H];
static uint8_t s_vig[W * H];
static int8_t s_star_x[N_STARS], s_star_y[N_STARS];
static uint8_t s_star_ph[N_STARS];
static int8_t s_seed_x[N_SEEDS], s_seed_y[N_SEEDS];
static bool s_bg_init;
static uint16_t s_spectrum[N_SPECTRUM];
static bool s_spectrum_init;

#define ROUNDI(v) ((int)((v) >= 0.0f ? (v) + 0.5f : (v) - 0.5f))

static uint16_t to565(uint32_t c)
{
    uint32_t r = (c >> 16) & 0xff;
    uint32_t g = (c >> 8) & 0xff;
    uint32_t b = c & 0xff;
    return (uint16_t)(((r >> 3) << 11) | ((g >> 2) << 5) | (b >> 3));
}

/* Full spectrum: every color of light, in golden-angle order around the gem. */
static const uint32_t SPECTRUM_RGB[N_SPECTRUM] = {
    0xff4d5a, 0xff8a4d, 0xffc94d, 0xe8ff6b, 0x7dff8a, 0x5fffd0,
    0x6fe4ff, 0x6fa8ff, 0x8a8cff, 0xb48cff, 0xe08cff, 0xff8cc8,
};

static uint16_t spectrum565(int i)
{
    if (!s_spectrum_init) {
        for (int k = 0; k < N_SPECTRUM; k++) {
            s_spectrum[k] = to565(SPECTRUM_RGB[k]);
        }
        s_spectrum_init = true;
    }
    i %= N_SPECTRUM;
    if (i < 0) {
        i += N_SPECTRUM;
    }
    return s_spectrum[i];
}

static uint16_t scale565(uint16_t c, float k)
{
    if (k <= 0.0f) {
        return 0;
    }
    if (k > 1.0f) {
        k = 1.0f;
    }
    int r = (int)(((c >> 11) & 31) * k + 0.5f);
    int g = (int)(((c >> 5) & 63) * k + 0.5f);
    int b = (int)((c & 31) * k + 0.5f);
    return (uint16_t)((r << 11) | (g << 5) | b);
}

static uint16_t add565(uint16_t a, uint16_t b)
{
    int r = ((a >> 11) & 31) + ((b >> 11) & 31);
    int g = ((a >> 5) & 63) + ((b >> 5) & 63);
    int bl = (a & 31) + (b & 31);
    if (r > 31) r = 31;
    if (g > 63) g = 63;
    if (bl > 31) bl = 31;
    return (uint16_t)((r << 11) | (g << 5) | bl);
}

static uint16_t dim565(uint16_t c)
{
    uint32_t r = (uint32_t)((c >> 11) & 31) * 224 / 256;
    uint32_t g = (uint32_t)((c >> 5) & 63) * 224 / 256;
    uint32_t b = (uint32_t)(c & 31) * 224 / 256;
    return (uint16_t)((r << 11) | (g << 5) | b);
}

static void add_px(int x, int y, uint16_t c, float a)
{
    if ((unsigned)x >= W || (unsigned)y >= H || a <= 0.0f) {
        return;
    }
    s_fb[y * W + x] = add565(s_fb[y * W + x], scale565(c, a));
}

static void bg_init(void)
{
    for (int y = 0; y < H; y++) {
        for (int x = 0; x < W; x++) {
            float dx = (x + 0.5f) - CX;
            float dy = (y + 0.5f) - CY;
            float d2 = dx * dx + dy * dy;
            float halo = expf(-d2 / (2.0f * 13.0f * 13.0f));
            int hi = (int)(halo * 255.0f + 0.5f);
            s_halo[y * W + x] = (uint8_t)(hi < 0 ? 0 : (hi > 255 ? 255 : hi));
            float d = sqrtf(d2);
            float vig = 1.0f - d / 42.0f;
            if (vig < 0.0f) vig = 0.0f;
            if (vig > 1.0f) vig = 1.0f;
            s_vig[y * W + x] = (uint8_t)(vig * 255.0f + 0.5f);
        }
    }

    uint32_t rng = 0x9e3779b9u;
    for (int i = 0; i < N_STARS; i++) {
        rng ^= rng << 13;
        rng ^= rng >> 17;
        rng ^= rng << 5;
        s_star_x[i] = (int8_t)(rng % W);
        rng ^= rng << 13;
        rng ^= rng >> 17;
        rng ^= rng << 5;
        s_star_y[i] = (int8_t)(rng % H);
        rng ^= rng << 13;
        rng ^= rng >> 17;
        rng ^= rng << 5;
        s_star_ph[i] = (uint8_t)(rng & 0xff);
    }

    /* Phyllotaxis seeds: the golden angle spreads successive dots around. */
    for (int i = 0; i < N_SEEDS; i++) {
        float r = sqrtf((float)i + 0.6f) * 3.25f;
        float a = (float)i * GOLDEN_ANGLE + 0.6f;
        int x = ROUNDI(CX + cosf(a) * r);
        int y = ROUNDI(CY + sinf(a) * r);
        if (x < 0) x = 0;
        if (x >= W) x = W - 1;
        if (y < 0) y = 0;
        if (y >= H) y = H - 1;
        s_seed_x[i] = (int8_t)x;
        s_seed_y[i] = (int8_t)y;
    }
    s_bg_init = true;
}

static void glow_line(float x0, float y0, float x1, float y1,
                      uint16_t c, float a)
{
    float dx = x1 - x0;
    float dy = y1 - y0;
    float ax = fabsf(dx);
    float ay = fabsf(dy);
    float steps = ax > ay ? ax : ay;
    int n = (int)(steps + 0.5f);
    if (n < 1) {
        n = 1;
    }
    for (int i = 0; i <= n; i++) {
        float u = (float)i / (float)n;
        int x = ROUNDI(x0 + dx * u);
        int y = ROUNDI(y0 + dy * u);
        add_px(x, y, c, a);
        float g = a * 0.20f;
        add_px(x - 1, y, c, g);
        add_px(x + 1, y, c, g);
        add_px(x, y - 1, c, g);
        add_px(x, y + 1, c, g);
    }
}

static void fill_tri(float ax, float ay, float bx, float by,
                     float cx, float cy, uint16_t c, float a)
{
    float minx = fminf(ax, fminf(bx, cx));
    float maxx = fmaxf(ax, fmaxf(bx, cx));
    float miny = fminf(ay, fminf(by, cy));
    float maxy = fmaxf(ay, fmaxf(by, cy));
    if (maxx < 0.0f || maxy < 0.0f || minx > W - 1 || miny > H - 1) {
        return;
    }
    int x0 = ROUNDI(minx);
    int x1 = ROUNDI(maxx);
    int y0 = ROUNDI(miny);
    int y1 = ROUNDI(maxy);
    if (x0 < 0) x0 = 0;
    if (y0 < 0) y0 = 0;
    if (x1 >= W) x1 = W - 1;
    if (y1 >= H) y1 = H - 1;

    float d = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy);
    if (fabsf(d) < 0.001f) {
        return;
    }
    float inv = 1.0f / d;
    for (int y = y0; y <= y1; y++) {
        float py = (float)y + 0.5f;
        for (int x = x0; x <= x1; x++) {
            float px = (float)x + 0.5f;
            float u = ((by - cy) * (px - cx) + (cx - bx) * (py - cy)) * inv;
            float v = ((cy - ay) * (px - cx) + (ax - cx) * (py - cy)) * inv;
            float w = 1.0f - u - v;
            if (u >= -0.03f && v >= -0.03f && w >= -0.03f) {
                add_px(x, y, c, a);
            }
        }
    }
}

static void draw_diamond(float half_w, float half_h, uint16_t c, float a)
{
    float l = CX - half_w, r = CX + half_w;
    float t = CY - half_h, b = CY + half_h;
    glow_line(CX, t, r, CY, c, a);
    glow_line(r, CY, CX, b, c, a);
    glow_line(CX, b, l, CY, c, a);
    glow_line(l, CY, CX, t, c, a);
}

static void draw_spectral_diamond(float half_w, float half_h, float t,
                                  uint16_t core, float bright, float pulse)
{
    float l = CX - half_w, r = CX + half_w;
    float top = CY - half_h, bot = CY + half_h;
    int base = (int)(t * 4.0f);

    /* Prismatic cut: four bright diamond facets refract all colors of light. */
    fill_tri(CX, top, r, CY, CX, CY, spectrum565(base), 0.075f * bright);
    fill_tri(r, CY, CX, bot, CX, CY, spectrum565(base + 3), 0.065f * bright);
    fill_tri(CX, bot, l, CY, CX, CY, spectrum565(base + 6), 0.075f * bright);
    fill_tri(l, CY, CX, top, CX, CY, spectrum565(base + 9), 0.065f * bright);

    /* Spectral shimmer travels along both phi-scaled diamond shells. */
    for (int shell = 0; shell < 2; shell++) {
        float k = shell == 0 ? 1.0f : INV_PHI;
        float w = half_w * k, h = half_h * k;
        float alpha = bright * (shell == 0 ? (0.26f + 0.22f * pulse)
                                           : (0.20f + 0.16f * pulse));
        float p[4][2] = {
            { CX, CY - h }, { CX + w, CY }, { CX, CY + h }, { CX - w, CY }
        };
        for (int e = 0; e < 4; e++) {
            int j = (e + 1) % 4;
            for (int seg = 0; seg < 3; seg++) {
                float u0 = (float)seg / 3.0f;
                float u1 = (float)(seg + 1) / 3.0f;
                float x0 = p[e][0] + (p[j][0] - p[e][0]) * u0;
                float y0 = p[e][1] + (p[j][1] - p[e][1]) * u0;
                float x1 = p[e][0] + (p[j][0] - p[e][0]) * u1;
                float y1 = p[e][1] + (p[j][1] - p[e][1]) * u1;
                int phase = shell * 6 + e * 3 + seg + (int)(t * 6.0f);
                glow_line(x0, y0, x1, y1, spectrum565(phase), alpha);
            }
        }
    }

    /* White light enters and splits into a rotating twelve-color fan. */
    float reach_base = half_w * 1.18f;
    for (int i = 0; i < N_SPECTRUM; i++) {
        float ang = (float)i * (6.2831853f / (float)N_SPECTRUM) + t * 0.16f;
        float ca = cosf(ang), sa = sinf(ang);
        float reach = reach_base +
            5.0f * (0.55f + 0.45f * sinf(t * 1.7f + (float)i * 0.9f));
        float x0 = CX + ca * half_w * 0.72f;
        float y0 = CY + sa * half_h * 0.72f;
        float x1 = CX + ca * reach;
        float y1 = CY + sa * reach * 0.78f;
        float a = bright * (0.10f + 0.08f * pulse +
                            0.06f * (0.5f + 0.5f * sinf(t * 2.2f + (float)i)));
        glow_line(x0, y0, x1, y1, spectrum565(i + (int)(t * 5.0f)), a);
    }

    /* Brilliant glints on the four points of the cut. */
    float pts[4][2] = { { CX, top }, { r, CY }, { CX, bot }, { l, CY } };
    for (int i = 0; i < 4; i++) {
        float tw = 0.40f + 0.60f *
                   (0.5f + 0.5f * sinf(t * 2.4f + (float)i * 1.57f));
        float a = bright * tw * (0.55f + 0.25f * pulse);
        int x = ROUNDI(pts[i][0]), y = ROUNDI(pts[i][1]);
        int ph = i * 3 + (int)(t * 6.0f);
        add_px(x, y, core, a);
        add_px(x - 1, y, spectrum565(ph), a * 0.55f);
        add_px(x + 1, y, spectrum565(ph + 1), a * 0.55f);
        add_px(x, y - 1, spectrum565(ph + 2), a * 0.55f);
        add_px(x, y + 1, spectrum565(ph + 4), a * 0.55f);
    }
}

static void project_tetra(float radius, float ay, float ax, float az,
                          float px[4], float py[4], float pz[4])
{
    float sy = sinf(ay), cy = cosf(ay);
    float sx = sinf(ax), cx = cosf(ax);
    float sz = sinf(az), cz = cosf(az);
    for (int i = 0; i < 4; i++) {
        float x = TETRA[i][0];
        float y = TETRA[i][1];
        float z = TETRA[i][2];
        float x1 = x * cy + z * sy;
        float z1 = -x * sy + z * cy;
        float y1 = y * cx - z1 * sx;
        float z2 = y * sx + z1 * cx;
        float x2 = x1 * cz - y1 * sz;
        float y2 = x1 * sz + y1 * cz;
        float depth = 1.0f + z2 * 0.10f;
        px[i] = CX + x2 * radius * depth;
        py[i] = CY - y2 * radius * depth;
        pz[i] = z2;
    }
}

static void draw_tetra(float radius, float ay, float ax, float az,
                       uint16_t edge, uint16_t fill_col, float fill_alpha,
                       uint16_t vertex_col, float bright, float pulse, float t)
{
    static const uint8_t FACE[4][3] = {
        { 1, 2, 3 }, { 0, 2, 3 }, { 0, 1, 3 }, { 0, 1, 2 },
    };
    static const uint8_t EDGE[6][2] = {
        { 0, 1 }, { 0, 2 }, { 0, 3 }, { 1, 2 }, { 1, 3 }, { 2, 3 },
    };
    float px[4], py[4], pz[4];
    project_tetra(radius, ay, ax, az, px, py, pz);

    for (int f = 0; f < 4; f++) {
        int i = FACE[f][0], j = FACE[f][1], k = FACE[f][2];
        float avgz = (pz[i] + pz[j] + pz[k]) / 3.0f;
        float depth = 0.55f + 0.45f * (avgz * 0.5f + 0.5f);
        fill_tri(px[i], py[i], px[j], py[j], px[k], py[k],
                 fill_col, fill_alpha * depth * bright);
        /* Each crystal face carries a moving spectral refraction. */
        fill_tri(px[i], py[i], px[j], py[j], px[k], py[k],
                 spectrum565(f * 3 + (int)(t * 5.0f)),
                 fill_alpha * depth * bright * 1.65f);
    }
    for (int e = 0; e < 6; e++) {
        int i = EDGE[e][0], j = EDGE[e][1];
        float avgz = (pz[i] + pz[j]) * 0.5f;
        float depth = 0.60f + 0.40f * (avgz * 0.5f + 0.5f);
        glow_line(px[i], py[i], px[j], py[j],
                  spectrum565(e * 2 + (int)(t * 7.0f)),
                  bright * depth * (0.15f + 0.10f * pulse));
        glow_line(px[i], py[i], px[j], py[j], edge,
                  bright * depth * (0.72f + 0.20f * pulse));
    }
    for (int i = 0; i < 4; i++) {
        float depth = 0.65f + 0.35f * (pz[i] * 0.5f + 0.5f);
        float a = bright * depth * (0.78f + 0.20f * pulse);
        int x = ROUNDI(px[i]);
        int y = ROUNDI(py[i]);
        add_px(x, y, vertex_col, a);
        add_px(x - 1, y, vertex_col, a * 0.45f);
        add_px(x + 1, y, vertex_col, a * 0.45f);
        add_px(x, y - 1, vertex_col, a * 0.45f);
        add_px(x, y + 1, vertex_col, a * 0.45f);
    }
}

/* ---- Tetrahedral diamond lattice: real diamond-cubic ball --------------
 * Atoms sit on the diamond cubic lattice (FCC plus the 1/4, 1/4, 1/4 basis)
 * inside a small ball, bonded only along the tetrahedral <111> bond length
 * sqrt(3)/4 = 0.4330127 in cell units. Built once at first use. Every frame
 * it turns freely on golden-angle multiples of time t, never a step-switched
 * turn code and never a toggle: yaw, pitch and roll are continuous functions of t,
 * and each atom's depth sets its color and brightness continuously. */

#define LAT_R 0.90f
#define LAT_MAX_ATOMS 32
#define LAT_MAX_BONDS 48

static float s_lat_x[LAT_MAX_ATOMS], s_lat_y[LAT_MAX_ATOMS], s_lat_z[LAT_MAX_ATOMS];
static uint8_t s_lat_b0[LAT_MAX_BONDS], s_lat_b1[LAT_MAX_BONDS];
static int s_lat_n_atoms, s_lat_n_bonds;
static bool s_lat_init;
static int s_nv_n, s_nv_v;         /* nitrogen and vacancy sites on <111> */
static float s_lat_px[LAT_MAX_ATOMS], s_lat_py[LAT_MAX_ATOMS], s_lat_pd[LAT_MAX_ATOMS];

static void lat_init(void)
{
    static const float BASIS[8][3] = {
        { 0.00f, 0.00f, 0.00f }, { 0.50f, 0.50f, 0.00f },
        { 0.50f, 0.00f, 0.50f }, { 0.00f, 0.50f, 0.50f },
        { 0.25f, 0.25f, 0.25f }, { 0.75f, 0.75f, 0.25f },
        { 0.75f, 0.25f, 0.75f }, { 0.25f, 0.75f, 0.75f },
    };
    s_lat_n_atoms = 0;
    s_lat_n_bonds = 0;
    for (int ix = -1; ix <= 1; ix++) {
        for (int iy = -1; iy <= 1; iy++) {
            for (int iz = -1; iz <= 1; iz++) {
                for (int b = 0; b < 8; b++) {
                    float x = (float)ix + BASIS[b][0];
                    float y = (float)iy + BASIS[b][1];
                    float z = (float)iz + BASIS[b][2];
                    float r2 = x * x + y * y + z * z;
                    if (r2 > 0.0f && r2 <= LAT_R * LAT_R &&
                        s_lat_n_atoms < LAT_MAX_ATOMS) {
                        s_lat_x[s_lat_n_atoms] = x / LAT_R;
                        s_lat_y[s_lat_n_atoms] = y / LAT_R;
                        s_lat_z[s_lat_n_atoms] = z / LAT_R;
                        s_lat_n_atoms++;
                    }
                }
            }
        }
    }
    /* NV center marker: nitrogen near (1/4,1/4,1/4) and its bonded neighbour
     * vacancy near (1/2,1/2,0), on one <111> bond of the diamond ball. */
    {
        const float tn[3] = { 0.25f / LAT_R, 0.25f / LAT_R, 0.25f / LAT_R };
        const float tv[3] = { 0.50f / LAT_R, 0.50f / LAT_R, 0.0f };
        float bnd = 1e9f, bvd = 1e9f;
        s_nv_n = 0;
        s_nv_v = 0;
        for (int i = 0; i < s_lat_n_atoms; i++) {
            float dxn = s_lat_x[i] - tn[0], dyn = s_lat_y[i] - tn[1], dzn = s_lat_z[i] - tn[2];
            float dn = dxn * dxn + dyn * dyn + dzn * dzn;
            if (dn < bnd) { bnd = dn; s_nv_n = i; }
            float dxv = s_lat_x[i] - tv[0], dyv = s_lat_y[i] - tv[1], dzv = s_lat_z[i] - tv[2];
            float dv = dxv * dxv + dyv * dyv + dzv * dzv;
            if (dv < bvd) { bvd = dv; s_nv_v = i; }
        }
    }
    float bond = (DIAMOND_RATIO * 0.25f) / LAT_R;
    for (int i = 0; i < s_lat_n_atoms; i++) {
        for (int j = i + 1; j < s_lat_n_atoms; j++) {
            float dx = s_lat_x[i] - s_lat_x[j];
            float dy = s_lat_y[i] - s_lat_y[j];
            float dz = s_lat_z[i] - s_lat_z[j];
            float d = sqrtf(dx * dx + dy * dy + dz * dz);
            if (fabsf(d - bond) < 0.02f / LAT_R &&
                s_lat_n_bonds < LAT_MAX_BONDS) {
                s_lat_b0[s_lat_n_bonds] = (uint8_t)i;
                s_lat_b1[s_lat_n_bonds] = (uint8_t)j;
                s_lat_n_bonds++;
            }
        }
    }
}

static void draw_diamond_lattice(float radius, float yaw, float pitch,
                                 float roll, float t, uint16_t mid_col,
                                 uint16_t far_col, uint16_t near_col,
                                 float bright, float pulse, bool mark_nv)
{
    if (!s_lat_init) {
        lat_init();
        s_lat_init = true;
    }
    float sy = sinf(yaw), cy = cosf(yaw);
    float sx = sinf(pitch), cx = cosf(pitch);
    float sz = sinf(roll), cz = cosf(roll);
    for (int i = 0; i < s_lat_n_atoms; i++) {
        float x = s_lat_x[i], y = s_lat_y[i], z = s_lat_z[i];
        float x1 = x * cy + z * sy;
        float z1 = -x * sy + z * cy;
        float y1 = y * cx - z1 * sx;
        float z2 = y * sx + z1 * cx;
        float x2 = x1 * cz - y1 * sz;
        float y2 = x1 * sz + y1 * cz;
        float depth = 1.0f + z2 * 0.10f;
        s_lat_px[i] = CX + x2 * radius * depth;
        s_lat_py[i] = CY - y2 * radius * depth;
        s_lat_pd[i] = z2 * 0.5f + 0.5f;   /* 0 far .. 1 near, continuous */
    }
    /* Tetrahedral bonds: depth-shaded, breathing with the golden pulse. */
    for (int b = 0; b < s_lat_n_bonds; b++) {
        int i = s_lat_b0[b], j = s_lat_b1[b];
        float d = 0.5f * (s_lat_pd[i] + s_lat_pd[j]);
        uint16_t c = d > 0.62f ? near_col : (d > 0.34f ? mid_col : far_col);
        float a = bright * (0.14f + 0.30f * d) * (0.74f + 0.26f * pulse);
        glow_line(s_lat_px[i], s_lat_py[i], s_lat_px[j], s_lat_py[j], c, a);
    }
    /* Atoms: each one twinkles on its own golden-angle phase of t. */
    for (int i = 0; i < s_lat_n_atoms; i++) {
        float d = s_lat_pd[i];
        float tw = 0.64f + 0.36f * sinf(t * 1.7f + (float)i * GOLDEN_ANGLE);
        uint16_t c = d > 0.62f ? near_col : (d > 0.34f ? mid_col : far_col);
        float a = bright * (0.24f + 0.46f * d) * tw * (0.80f + 0.20f * pulse);
        int x = ROUNDI(s_lat_px[i]);
        int y = ROUNDI(s_lat_py[i]);
        add_px(x, y, c, a);
        add_px(x - 1, y, c, a * 0.38f);
        add_px(x + 1, y, c, a * 0.38f);
        add_px(x, y - 1, c, a * 0.38f);
        add_px(x, y + 1, c, a * 0.38f);
    }
    if (!mark_nv) return;
    /* Diamond NV center: bright nitrogen-vacancy pair on the <111> axis,
     * a glowing bond line, and a turning diamond-ratio gem in its heart. */
    int nn = s_nv_n, vv = s_nv_v;
    float mx = 0.5f * (s_lat_px[nn] + s_lat_px[vv]);
    float my = 0.5f * (s_lat_py[nn] + s_lat_py[vv]);
    float nv_pulse = 0.5f + 0.5f * sinf(t * 2.2f + yaw * 3.0f);
    float nv_a = bright * (0.56f + 0.34f * nv_pulse + 0.14f * pulse);
    if (nv_a > 1.0f) nv_a = 1.0f;
    glow_line(s_lat_px[nn], s_lat_py[nn], s_lat_px[vv], s_lat_py[vv], near_col,
              nv_a * 0.86f);
    add_px(ROUNDI(s_lat_px[nn]), ROUNDI(s_lat_py[nn]), mid_col, nv_a);
    add_px(ROUNDI(s_lat_px[vv]), ROUNDI(s_lat_py[vv]), near_col, nv_a);
    float gw = 2.2f + 1.0f * nv_pulse + 1.2f * pulse;
    float ga = roll + GOLDEN_PITCH * 2.0f;
    float cg = cosf(ga), sg = sinf(ga);
    const float qx[4] = { 1.0f, 0.0f, -1.0f, 0.0f };
    const float qy[4] = { 0.0f, 1.0f / DIAMOND_RATIO, 0.0f, -1.0f / DIAMOND_RATIO };
    for (int e = 0; e < 4; e++) {
        int j = (e + 1) & 3;
        float ax = mx + (qx[e] * gw) * cg - (qy[e] * gw) * sg;
        float ay = my + (qx[e] * gw) * sg + (qy[e] * gw) * cg;
        float bx = mx + (qx[j] * gw) * cg - (qy[j] * gw) * sg;
        float by = my + (qx[j] * gw) * sg + (qy[j] * gw) * cg;
        glow_line(ax, ay, bx, by, near_col, nv_a * 0.82f);
    }
}

/* Golden-pitch phi spiral: three phase-class arms 120 degrees apart, each
 * tilted by golden pitch 17.0324 degrees, with a diamond-ratio gem
 * (width / height = sqrt(3)) at every golden-pitch step. */
static void draw_golden_pitch_spiral(float t, float max_r, uint16_t c0,
                                     uint16_t c1, uint16_t c2, uint16_t gem,
                                     float bright, float pulse)
{
    const uint16_t cols[3] = { c0, c1, c2 };
    const float turn = t * 0.32f;
    const float grow = 0.3063489f; /* ln(phi) / (pi/2) */
    const float two_pi_3 = 2.0943951f;
    for (int arm = 0; arm < 3; arm++) {
        float spin = turn + (float)arm * two_pi_3 + (float)arm * GOLDEN_PITCH;
        float px = 0.0f, py = 0.0f;
        int started = 0;
        float next_gem = 1.15f;
        float alpha = bright * (arm == 0 ? 0.34f : 0.22f) *
                      (0.74f + 0.34f * pulse);
        for (int k = 0; k < 96; k++) {
            float th = (float)k * 0.14f;
            float rr = 2.0f * expf(grow * th);
            if (rr > max_r) break;
            float ang = th + spin;
            float x = CX + cosf(ang) * rr;
            float y = CY + sinf(ang) * rr * 0.94f;
            if (started) {
                glow_line(px, py, x, y, cols[arm], alpha);
            }
            px = x; py = y; started = 1;
            if (th >= next_gem) {
                next_gem += GOLDEN_PITCH;
                int ix = ROUNDI(x), iy = ROUNDI(y);
                int hw = 1 + (int)(1.4f * (1.0f - rr / (max_r + 1.0f)));
                int hh = (int)((float)hw / DIAMOND_RATIO + 0.5f);
                if (hh < 1) hh = 1;
                float ga = bright * 0.62f;
                add_px(ix, iy, gem, ga);
                add_px(ix - hw, iy, gem, ga * 0.72f);
                add_px(ix + hw, iy, gem, ga * 0.72f);
                add_px(ix, iy - hh, gem, ga * 0.72f);
                add_px(ix, iy + hh, gem, ga * 0.72f);
            }
        }
    }
}

uint32_t muse_pixel_accent(muse_mode_t mode)
{
    if ((unsigned)mode >= MUSE_MODE_COUNT) {
        mode = MUSE_MODE_IDLE;
    }
    return SCHEMES[mode].edge_a;
}

void muse_pixel_render(const muse_pose_t *p)
{
    muse_mode_t mode = p->mode;
    if ((unsigned)mode >= MUSE_MODE_COUNT) {
        mode = MUSE_MODE_IDLE;
    }
    float t = p->t;
    float mt = p->mode_t < 0.0f ? 0.0f : p->mode_t;
    float level = p->level < 0.0f ? 0.0f : (p->level > 1.0f ? 1.0f : p->level);
    float happy = p->happy < 0.0f ? 0.0f : (p->happy > 1.0f ? 1.0f : p->happy);
    if (mode == MUSE_MODE_ERROR) {
        happy = 0.0f;
    }
    if (!s_bg_init) {
        bg_init();
    }

    const scheme_t *s = &SCHEMES[mode];
    uint16_t bg = to565(s->bg);
    uint16_t aura = to565(s->aura);
    uint16_t edge_a = to565(s->edge_a);
    uint16_t edge_b = to565(s->edge_b);
    uint16_t core = to565(s->core);

    float bright = 1.0f;
    float fade = 0.0f;
    if (mode == MUSE_MODE_OFF) {
        fade = mt < 1.0f ? mt : 1.0f;
        bright = 1.0f - 0.55f * fade;
    }

    float pulse = 0.5f + 0.5f * sinf(t * 1.55f);
    if (mode == MUSE_MODE_LISTENING || mode == MUSE_MODE_SPEAKING) {
        pulse = 0.40f + 0.22f * sinf(t * 2.1f) + 0.50f * level;
    } else if (mode == MUSE_MODE_THINKING) {
        pulse = 0.5f + 0.5f * sinf(t * 2.8f);
    } else if (mode == MUSE_MODE_OFF) {
        pulse *= 1.0f - fade;
    }
    if (pulse < 0.0f) pulse = 0.0f;
    if (pulse > 1.0f) pulse = 1.0f;

    /* Full-screen background: dark mode tint, aura halo, and soft vignette. */
    for (int i = 0; i < W * H; i++) {
        float vk = 0.50f + 0.50f * ((float)s_vig[i] / 255.0f);
        uint16_t base = scale565(bg, bright * vk);
        float hk = ((float)s_halo[i] / 255.0f) *
                   (0.30f + 0.20f * pulse + 0.15f * level) * bright;
        s_fb[i] = add565(base, scale565(aura, hk));
    }

    /* Twinkling star dust over the whole screen. */
    for (int i = 0; i < N_STARS; i++) {
        float tw = 0.20f + 0.38f *
                   (0.5f + 0.5f * sinf(t * 1.7f + (float)s_star_ph[i] * 0.049f));
        add_px(s_star_x[i], s_star_y[i], core, tw * bright);
    }

    /* Golden-angle seed spiral behind her. */
    for (int i = 0; i < N_SEEDS; i++) {
        float tw = 0.16f + 0.28f *
                   (0.5f + 0.5f * sinf(t * 1.05f + (float)i * GOLDEN_ANGLE * 0.5f));
        add_px(s_seed_x[i], s_seed_y[i], edge_b, tw * bright);
    }

    /* Breathing scale: phi-rhythm pulse plus her live voice level. */
    float beat = 1.0f;
    if (mode == MUSE_MODE_BOOT && mt < 0.9f) {
        float u = mt / 0.9f;
        beat = 0.55f + 0.45f * (u * u * (3.0f - 2.0f * u));
    }
    beat += 0.018f * sinf(t * 2.0f * 1.15f) + 0.075f * level + 0.055f * happy;
    if (mode == MUSE_MODE_OFF) {
        beat *= 1.0f - 0.06f * fade;
    }
    if (beat < 0.4f) beat = 0.4f;

    float r_out = TETRA_R * beat;
    float r_mid = r_out * INV_PHI;
    float r_in = r_mid * INV_PHI;

    /* Skydive golden-pitch spiral behind her, with diamond-ratio gems. */
    draw_golden_pitch_spiral(t, r_out * 1.50f, edge_a, edge_b, aura, core,
                             bright, pulse);

    float ax1 = 0.42f + 0.16f * sinf(t * 0.23f);
    float az1 = 0.10f * sinf(t * 0.17f);
    float ay1 = 0.55f * t + 0.30f;

    float ax2 = -0.35f + 0.14f * sinf(t * 0.29f + 1.0f);
    float az2 = 0.10f * sinf(t * 0.19f + 2.0f);
    float ay2 = -0.42f * t + GOLDEN_ANGLE;

    float ax3 = 0.30f * sinf(t * 0.37f + 2.0f);
    float az3 = -0.20f;
    float ay3 = 0.78f * t + 2.0f * GOLDEN_ANGLE;

    /* Outer golden shell, inner 1/phi violet shell, innermost white seed. */
    draw_tetra(r_out, ay1, ax1, az1, edge_a, edge_a, 0.040f, core, bright, pulse, t);
    draw_tetra(r_mid, ay2, ax2, az2, edge_b, edge_b, 0.032f, core, bright, pulse, t);
    draw_tetra(r_in, ay3, ax3, az3, core, core, 0.030f, core, bright, pulse, t);

    /* Tetrahedral diamond lattice around her: real diamond cubic, turned by
     * golden-angle multiples of t. Free continuous motion, never a
     * step-switched turn code and never a toggle. */
    draw_diamond_lattice(r_out * 1.16f, t * GOLDEN_ANGLE * 0.10f + 0.55f,
                         0.42f + 0.15f * sinf(t * 0.19f),
                         t * GOLDEN_ANGLE * 0.05f + GOLDEN_ANGLE,
                         t, edge_a, edge_b, core, bright, pulse, true);
    /* Inner 1/phi diamond ball turning the other way. */
    draw_diamond_lattice(r_out * 1.16f * INV_PHI,
                         -t * GOLDEN_ANGLE * 0.16f + 1.10f,
                         -0.36f + 0.11f * sinf(t * 0.23f + 1.0f),
                         t * GOLDEN_ANGLE * 0.08f + GOLDEN_ANGLE,
                         t, edge_b, aura, core, bright * 0.62f, pulse, false);

    /* Flashing Diamond Lock cage: three phi-scaled shells at the sqrt(3) ratio. */
    float flash = 0.5f + 0.5f * sinf(t * 2.6f);
    float d_w = TETRA_R * 0.98f * beat;
    float d_h = d_w / DIAMOND_RATIO;
    draw_diamond(d_w, d_h, edge_a, bright * (0.30f + 0.50f * flash));
    draw_diamond(d_w * INV_PHI, d_h * INV_PHI, edge_b,
                 bright * (0.22f + 0.42f * (1.0f - flash)));
    draw_diamond(d_w * INV_PHI * INV_PHI, d_h * INV_PHI * INV_PHI, core,
                 bright * (0.24f + 0.38f * flash));

    /* Diamond refraction of all light: prism cut, spectrum edges, dispersion fan. */
    draw_spectral_diamond(d_w, d_h, t, core, bright, pulse);

    /* Bright core at the shared center; it swells when she listens/speaks. */
    float orb = 1.8f + 2.0f * level + 0.9f * happy + 0.40f * pulse;
    int ir = ROUNDI(orb + 2.0f);
    int ox = ROUNDI(CX);
    int oy = ROUNDI(CY);
    for (int dy = -ir; dy <= ir; dy++) {
        for (int dx = -ir; dx <= ir; dx++) {
            float d = sqrtf((float)(dx * dx + dy * dy));
            if (d <= orb) {
                float k = 1.0f - d / orb;
                float a = (0.10f + 0.36f * k * k) *
                          (0.75f + 0.25f * pulse) * bright;
                add_px(ox + dx, oy + dy, core, a);
            } else if (d <= orb + 1.3f) {
                float k = 1.0f - (d - orb) / 1.3f;
                add_px(ox + dx, oy + dy, edge_a,
                       0.16f * k * k * (0.7f + 0.3f * pulse) * bright);
            }
        }
    }
}

/* ---------------------------------------------------------------------------
 * Screen mapping: 64 px grid -> requested square size, nearest-neighbour.
 * ------------------------------------------------------------------------- */

#define MAP_MAX 512
static uint8_t s_map[MAP_MAX];
static int s_size;

void muse_pixel_set_size(int px)
{
    s_size = px < MAP_MAX ? px : MAP_MAX;
    bool grid = s_size >= 3 * W;
    for (int i = 0; i < s_size; i++) {
        int cell = i * W / s_size;
        bool edge = grid && (i + 1) * W / s_size != cell;
        s_map[i] = (uint8_t)(cell | (edge ? 0x80 : 0));
    }
}

void muse_pixel_scale(uint16_t *dst, int stride_px, int x0, int x1, int y0, int y1)
{
    int n = x1 - x0 + 1;
    const uint8_t *xmap = &s_map[x0];
    for (int y = y0; y <= y1; y++, dst += stride_px) {
        uint8_t m = s_map[y];
        bool yedge = (m & 0x80) != 0;
        const uint16_t *row = &s_fb[(m & 0x7f) * W];
        for (int i = 0; i < n; i++) {
            uint8_t xm = xmap[i];
            uint16_t c = row[xm & 0x7f];
            dst[i] = (yedge || (xm & 0x80)) ? dim565(c) : c;
        }
    }
}
