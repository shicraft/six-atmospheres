/*
 * Generalized Song-Benchmark Living-Motion VFX Engine (v1.0)
 * Distilled from the user-approved Light Song Shanshui (水墨山峦) engine.
 * Compiled with: clang -O3 -ffast-math -Wall -Wextra -shared -fPIC -lpthread living_motion.c -o libliving.dylib
 *
 * Supports BOTH Light (paper/daylight) and Dark (night/moody) wallpapers:
 * 1. Constant-variance 3-band flowing clouds/mist (w0^2 + w1^2 == 1 -> ZERO brightness flicker!)
 *    gliding smoothly BEHIND crisp foreground silhouettes.
 * 2. Optional root-pinned elastic cantilever wind sway on up to 8 hero tree/foliage boxes (zero shear).
 * 3. Optional staggered diagonal 人-echelon soaring birds with lazy 65%-glide / 35%-flap cadence.
 * 4. Optional slow-drifting curved 13-18px calligraphic leaves/petals along gentle S-curves.
 * 5. Optional vertical lift with seamless bottom 10% feather into the theme background color.
 */

#include <math.h>
#include <pthread.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

#ifndef M_PI
#define M_PI 3.14159265358979323846
#endif
#define TAU (2.0f * (float)M_PI)
#define MAX_SWAY_BOXES 8

static inline float clampf(float v, float lo, float hi) { return v < lo ? lo : (v > hi ? hi : v); }
static inline float lerpf(float a, float b, float t) { return a + (b - a) * t; }
static inline float smoothstep(float e0, float e1, float x) {
    float t = clampf((x - e0) / (e1 - e0), 0.0f, 1.0f);
    return t * t * (3.0f - 2.0f * t);
}
static inline float fade5(float t) { return t * t * t * (t * (t * 6.0f - 15.0f) + 10.0f); }
static inline float blend_screen(float base, float add) { return 1.0f - (1.0f - base) * (1.0f - clampf(add, 0.0f, 1.0f)); }

static inline float hash4(int x, int y, int z, int w) {
    uint32_t h = (uint32_t)x * 374761393u + (uint32_t)y * 668265263u +
                 (uint32_t)z * 2147483647u + (uint32_t)w * 1274126177u;
    h = (h ^ (h >> 13)) * 1274126177u;
    h ^= (h >> 16);
    return (float)(h & 0x00FFFFFFu) * (1.0f / 16777215.0f);
}

static float noise4(float x, float y, float z, float w) {
    int ix = (int)floorf(x), iy = (int)floorf(y), iz = (int)floorf(z), iw = (int)floorf(w);
    float fx = fade5(x - (float)ix), fy = fade5(y - (float)iy);
    float fz = fade5(z - (float)iz), fw = fade5(w - (float)iw);
    float c000 = lerpf(hash4(ix, iy, iz, iw), hash4(ix + 1, iy, iz, iw), fx);
    float c100 = lerpf(hash4(ix, iy + 1, iz, iw), hash4(ix + 1, iy + 1, iz, iw), fx);
    float c010 = lerpf(hash4(ix, iy, iz + 1, iw), hash4(ix + 1, iy, iz + 1, iw), fx);
    float c110 = lerpf(hash4(ix, iy + 1, iz + 1, iw), hash4(ix + 1, iy + 1, iz + 1, iw), fx);
    float c001 = lerpf(hash4(ix, iy, iz, iw + 1), hash4(ix + 1, iy, iz, iw + 1), fx);
    float c101 = lerpf(hash4(ix, iy + 1, iz, iw + 1), hash4(ix + 1, iy + 1, iz, iw + 1), fx);
    float c011 = lerpf(hash4(ix, iy, iz + 1, iw + 1), hash4(ix + 1, iy, iz + 1, iw + 1), fx);
    float c111 = lerpf(hash4(ix, iy + 1, iz + 1, iw + 1), hash4(ix + 1, iy + 1, iz + 1, iw + 1), fx);
    return lerpf(lerpf(lerpf(c000, c100, fy), lerpf(c010, c110, fy), fz),
                 lerpf(lerpf(c001, c101, fy), lerpf(c011, c111, fy), fz), fw);
}

/* Constant-variance smooth flow-advected cloud ribbon (w0^2 + w1^2 == 1 -> ZERO brightness pulsing!) */
static float cloud_flow(float x, float y, float phase, float travel, float morph_r, int octaves, float seed) {
    float ang = TAU * phase;
    float cz = morph_r * cosf(ang) + seed;
    float sw = morph_r * sinf(ang) - seed * 0.61f;
    float p0 = phase, p1 = fmodf(phase + 0.5f, 1.0f);
    float w0 = sinf((float)M_PI * p0), w1 = sinf((float)M_PI * p1);
    float s0 = (p0 - 0.5f) * travel, s1 = (p1 - 0.5f) * travel;
    float n0 = 0.0f, n1 = 0.0f, amp = 0.5f, norm = 0.0f, freq = 1.0f;
    for (int i = 0; i < octaves; i++) {
        n0 += amp * (noise4((x - s0) * freq, y * freq, cz * freq, sw * freq) - 0.5f);
        n1 += amp * (noise4((x - s1 + 19.3f) * freq, (y + 11.7f) * freq, cz * freq, sw * freq) - 0.5f);
        norm += amp;
        freq *= 2.0f;
        amp *= 0.48f;
    }
    return (n0 * w0 + n1 * w1) / norm;
}

static inline float rand_u(uint32_t *st) {
    *st = (*st) * 1664525u + 1013904223u;
    return (float)((*st >> 8) & 0x00FFFFFFu) * (1.0f / 16777215.0f);
}

static inline void sample_rgb(const float *img, int W, int H, float fx, float fy, float *r, float *g, float *b) {
    fx = clampf(fx, 0.0f, (float)(W - 1));
    fy = clampf(fy, 0.0f, (float)(H - 1));
    int x0 = (int)fx, y0 = (int)fy;
    int x1 = x0 + 1 < W ? x0 + 1 : W - 1;
    int y1 = y0 + 1 < H ? y0 + 1 : H - 1;
    float tx = fx - (float)x0, ty = fy - (float)y0;
    const float *p00 = img + (y0 * W + x0) * 3, *p10 = img + (y0 * W + x1) * 3;
    const float *p01 = img + (y1 * W + x0) * 3, *p11 = img + (y1 * W + x1) * 3;
    float w00 = (1.0f - tx) * (1.0f - ty), w10 = tx * (1.0f - ty), w01 = (1.0f - tx) * ty, w11 = tx * ty;
    *r = p00[0] * w00 + p10[0] * w10 + p01[0] * w01 + p11[0] * w11;
    *g = p00[1] * w00 + p10[1] * w10 + p01[1] * w01 + p11[1] * w11;
    *b = p00[2] * w00 + p10[2] * w10 + p01[2] * w01 + p11[2] * w11;
}

static inline float sample_1ch(const float *img, int W, int H, float fx, float fy) {
    fx = clampf(fx, 0.0f, (float)(W - 1));
    fy = clampf(fy, 0.0f, (float)(H - 1));
    int x0 = (int)fx, y0 = (int)fy;
    int x1 = x0 + 1 < W ? x0 + 1 : W - 1;
    int y1 = y0 + 1 < H ? y0 + 1 : H - 1;
    float tx = fx - (float)x0, ty = fy - (float)y0;
    return img[y0 * W + x0] * (1.0f - tx) * (1.0f - ty) +
           img[y0 * W + x1] * tx * (1.0f - ty) +
           img[y1 * W + x0] * (1.0f - tx) * ty +
           img[y1 * W + x1] * tx * ty;
}

static void box_blur_1ch(const float *src, float *dst, float *tmp, int W, int H, int rad) {
    float inv = 1.0f / (float)(2 * rad + 1);
    for (int y = 0; y < H; y++) {
        const float *row = src + y * W;
        float *out = tmp + y * W;
        float acc = 0.0f;
        for (int k = -rad; k <= rad; k++) acc += row[k < 0 ? 0 : (k >= W ? W - 1 : k)];
        out[0] = acc * inv;
        for (int x = 1; x < W; x++) {
            acc += row[x + rad < W ? x + rad : W - 1] - row[x - rad - 1 >= 0 ? x - rad - 1 : 0];
            out[x] = acc * inv;
        }
    }
    for (int x = 0; x < W; x++) {
        float acc = 0.0f;
        for (int k = -rad; k <= rad; k++) acc += tmp[(k < 0 ? 0 : (k >= H ? H - 1 : k)) * W + x];
        dst[x] = acc * inv;
        for (int y = 1; y < H; y++) {
            acc += tmp[(y + rad < H ? y + rad : H - 1) * W + x] - tmp[(y - rad - 1 >= 0 ? y - rad - 1 : 0) * W + x];
            dst[y * W + x] = acc * inv;
        }
    }
}

static void dilate_1ch(const float *src, float *dst, float *tmp, int W, int H, int rad) {
    for (int y = 0; y < H; y++) {
        const float *row = src + y * W;
        float *out = tmp + y * W;
        for (int x = 0; x < W; x++) {
            float m = 0.0f;
            int x0 = x - rad < 0 ? 0 : x - rad, x1 = x + rad >= W ? W - 1 : x + rad;
            for (int k = x0; k <= x1; k++) if (row[k] > m) m = row[k];
            out[x] = m;
        }
    }
    for (int y = 0; y < H; y++) {
        int y0 = y - rad < 0 ? 0 : y - rad, y1 = y + rad >= H ? H - 1 : y + rad;
        for (int x = 0; x < W; x++) {
            float m = 0.0f;
            for (int k = y0; k <= y1; k++) { float v = tmp[k * W + x]; if (v > m) m = v; }
            dst[y * W + x] = m;
        }
    }
}

static void draw_stroke(float *fb, int W, int H,
                        float x0, float y0, float x1, float y1,
                        float r0, float r1,
                        float cr, float cg, float cb, float alpha, int darken_only) {
    if (alpha <= 0.005f) return;
    float max_r = fmaxf(r0, r1) + 1.6f;
    int bx0 = (int)floorf(fminf(x0, x1) - max_r), bx1 = (int)ceilf(fmaxf(x0, x1) + max_r);
    int by0 = (int)floorf(fminf(y0, y1) - max_r), by1 = (int)ceilf(fmaxf(y0, y1) + max_r);
    if (bx1 < 0 || by1 < 0 || bx0 >= W || by0 >= H) return;
    if (bx0 < 0) bx0 = 0;
    if (by0 < 0) by0 = 0;
    if (bx1 >= W) bx1 = W - 1;
    if (by1 >= H) by1 = H - 1;
    float dx = x1 - x0, dy = y1 - y0, len2 = dx * dx + dy * dy + 1e-6f;
    for (int y = by0; y <= by1; y++) {
        for (int x = bx0; x <= bx1; x++) {
            float t = clampf((((float)x - x0) * dx + ((float)y - y0) * dy) / len2, 0.0f, 1.0f);
            float dist = hypotf((float)x - (x0 + t * dx), (float)y - (y0 + t * dy));
            float rad = lerpf(r0, r1, t);
            float cov = (1.0f - smoothstep(fmaxf(0.08f, rad - 0.42f), rad + 0.72f, dist)) * alpha;
            if (cov <= 0.002f) continue;
            float *p = fb + (y * W + x) * 3;
            if (darken_only) {
                p[0] = lerpf(p[0], fminf(p[0], cr), cov);
                p[1] = lerpf(p[1], fminf(p[1], cg), cov);
                p[2] = lerpf(p[2], fminf(p[2], cb), cov);
            } else {
                p[0] = lerpf(p[0], cr, cov);
                p[1] = lerpf(p[1], cg, cov);
                p[2] = lerpf(p[2], cb, cov);
            }
        }
    }
}

/* Sleek Song-dynasty calligraphic soaring crane (dark ink on bright sky OR pale silhouette on dark night sky) */
static void draw_crane(float *fb, int W, int H, float cx, float cy,
                       float span, float tilt, float flap, float alpha, float depth_fade, int light_bird) {
    if (alpha <= 0.01f) return;
    float cr, cg, cb;
    if (light_bird) {
        cr = lerpf(0.76f, 0.56f, depth_fade);
        cg = lerpf(0.79f, 0.60f, depth_fade);
        cb = lerpf(0.84f, 0.65f, depth_fade);
    } else {
        cr = lerpf(0.18f, 0.42f, depth_fade);
        cg = lerpf(0.19f, 0.44f, depth_fade);
        cb = lerpf(0.18f, 0.42f, depth_fade);
    }
    int dark_only = light_bird ? 0 : 1;
    float ca = cosf(tilt), sa = sinf(tilt);
    #define RX(lx, ly) (cx + (lx) * ca - (ly) * sa)
    #define RY(lx, ly) (cy + (lx) * sa + (ly) * ca)

    float r_core = clampf(span * 0.040f, 0.78f, 1.12f);
    float r_mid  = r_core * 0.68f;
    float r_tip  = 0.44f;
    float bl = span * 0.36f;
    draw_stroke(fb, W, H, RX(-bl*0.66f, 0.25f), RY(-bl*0.66f, 0.25f),
                RX(bl*0.80f, -0.25f), RY(bl*0.80f, -0.25f), r_tip*0.85f, r_core*0.70f, cr, cg, cb, alpha*0.88f, dark_only);

    float half = span * 0.50f;
    float l1x = -half*0.36f, l1y = -half*(0.08f + 0.22f*flap);
    float l2x = -half*0.72f, l2y = -half*(0.09f + 0.38f*flap);
    float l3x = -half*(1.02f - 0.08f*fabsf(flap)), l3y = -half*(0.01f + 0.45f*flap) + half*0.02f;
    float r1x =  half*0.40f, r1y = -half*(0.05f + 0.20f*flap) + half*0.03f;
    float r2x =  half*0.78f, r2y = -half*(0.03f + 0.34f*flap) + half*0.08f;
    float r3x =  half*(1.16f - 0.10f*fabsf(flap)), r3y = -half*(-0.05f + 0.42f*flap) + half*0.14f;

    draw_stroke(fb, W, H, RX(0,0), RY(0,0), RX(l1x,l1y), RY(l1x,l1y), r_core, r_mid*1.15f, cr, cg, cb, alpha, dark_only);
    draw_stroke(fb, W, H, RX(l1x,l1y), RY(l1x,l1y), RX(l2x,l2y), RY(l2x,l2y), r_mid*1.15f, r_mid*0.70f, cr, cg, cb, alpha*0.95f, dark_only);
    draw_stroke(fb, W, H, RX(l2x,l2y), RY(l2x,l2y), RX(l3x,l3y), RY(l3x,l3y), r_mid*0.70f, r_tip, cr, cg, cb, alpha*0.88f, dark_only);
    draw_stroke(fb, W, H, RX(0,0), RY(0,0), RX(r1x,r1y), RY(r1x,r1y), r_core*1.05f, r_mid*1.20f, cr, cg, cb, alpha, dark_only);
    draw_stroke(fb, W, H, RX(r1x,r1y), RY(r1x,r1y), RX(r2x,r2y), RY(r2x,r2y), r_mid*1.20f, r_mid*0.72f, cr, cg, cb, alpha*0.95f, dark_only);
    draw_stroke(fb, W, H, RX(r2x,r2y), RY(r2x,r2y), RX(r3x,r3y), RY(r3x,r3y), r_mid*0.72f, r_tip, cr, cg, cb, alpha*0.88f, dark_only);
    #undef RX
    #undef RY
}

/* Slender curved calligraphic drifting leaf/petal (13-18px, never a dust speck or V-bird!) */
static void draw_leaf(float *fb, int W, int H, float cx, float cy,
                      float len, float wid, float rot, float cr, float cg, float cb,
                      float alpha, int darken_only) {
    if (alpha <= 0.01f) return;
    float ca = cosf(rot), sa = sinf(rot);
    float x0 = cx - len * 0.50f * ca, y0 = cy - len * 0.50f * sa;
    float x1 = cx + len * 0.08f * (-sa), y1 = cy + len * 0.08f * ca;
    float x2 = cx + len * 0.50f * ca, y2 = cy + len * 0.50f * sa;
    draw_stroke(fb, W, H, x0, y0, x1, y1, 0.34f, wid * 0.50f, cr, cg, cb, alpha, darken_only);
    draw_stroke(fb, W, H, x1, y1, x2, y2, wid * 0.50f, 0.32f, cr, cg, cb, alpha, darken_only);
}

typedef struct {
    int is_light;          /* 1 = Light theme (paper/daylight), 0 = Dark theme */
    float lift_norm;       /* Upward framing shift (0.0 .. 0.08) */
    float bg_r, bg_g, bg_b;/* Bottom feather background RGB in [0,1] */
    float cloud_strength;  /* 0.0 = off, 0.75 = Song benchmark, 1.0 = lush */
    float cloud_y0, cloud_y1;
    float cloud_speed;
    int enable_birds;      /* 1 = staggered diagonal crane flocks, 0 = off */
    int light_birds;       /* 0 = dark ink birds (bright sky), 1 = pale birds (dark night sky) */
    float bird_y;          /* Hero flock vertical corridor (default 0.085) */
    int n_leaves;          /* 0 .. 12 drifting curved leaves */
    float leaf_r, leaf_g, leaf_b;
    float leaf_y0, leaf_y1;
    int leaf_darken_only;
    int n_sway_boxes;
    float sway_boxes[MAX_SWAY_BOXES * 4]; /* Packed x0,y0,x1,y1 per box */
} LivingParams;

typedef struct {
    float t_offset, duration, x0, y0, x1, y1, arc_h, span_px, depth_fade, flap_phase, flap_cycles;
} Bird;

typedef struct {
    float x0, y0, dx, dy, len, wid, alpha, phase, rot0, rot_spd, sway_x;
} Leaf;

typedef struct {
    int W, H, n_frames;
    const LivingParams *prm;
    const float *base_rgb;
    const float *fg_protect;
    const float *mid_weight;
    const float *sway_dx;
    const float *sway_dy;
    const float *sway_ph;
    const Bird *birds;
    int n_birds;
    const Leaf *leaves;
    int n_leaves;
    uint8_t *out_frames;
    int start_frame, end_frame;
} RenderCtx;

static void render_frame(float *fb, const RenderCtx *ctx, float phase) {
    int W = ctx->W, H = ctx->H;
    const LivingParams *prm = ctx->prm;
    float ang = TAU * phase, invW = 1.0f / (float)W, invH = 1.0f / (float)H;
    float cy0 = prm->cloud_y0, cy1 = prm->cloud_y1, cspan = fmaxf(0.10f, cy1 - cy0);
    float cloud_r = clampf(prm->bg_r + 0.025f, 0.0f, 1.0f);
    float cloud_g = clampf(prm->bg_g + 0.028f, 0.0f, 1.0f);
    float cloud_b = clampf(prm->bg_b + 0.032f, 0.0f, 1.0f);
    float mist_r = clampf(prm->bg_r * 0.88f, 0.0f, 1.0f);
    float mist_g = clampf(prm->bg_g * 0.89f, 0.0f, 1.0f);
    float mist_b = clampf(prm->bg_b * 0.89f, 0.0f, 1.0f);

    for (int y = 0; y < H; y++) {
        float yf = (float)y * invH;
        float band_hi  = smoothstep(cy0, cy0 + cspan * 0.18f, yf) * (1.0f - smoothstep(cy0 + cspan * 0.45f, cy0 + cspan * 0.65f, yf));
        float band_mid = smoothstep(cy0 + cspan * 0.25f, cy0 + cspan * 0.45f, yf) * (1.0f - smoothstep(cy0 + cspan * 0.72f, cy0 + cspan * 0.94f, yf));
        float band_lo  = smoothstep(cy0 + cspan * 0.52f, cy0 + cspan * 0.70f, yf) * (1.0f - smoothstep(cy0 + cspan * 0.92f, cy1 + 0.10f, yf));
        float band_sum = band_hi + band_mid + band_lo;

        for (int x = 0; x < W; x++) {
            float xf = (float)x * invW;
            int idx = y * W + x;
            float sx = (float)x, sy = (float)y;

            /* 1. Root-pinned elastic cantilever wind sway on hero trees/branches (zero shear!) */
            float sdx = ctx->sway_dx[idx];
            if (sdx > 0.001f) {
                float sph = ctx->sway_ph[idx];
                float gust = sinf(ang + sph) * 0.68f + sinf(ang * 2.0f + sph * 1.55f) * 0.32f;
                sx -= sdx * gust;
                sy -= ctx->sway_dy[idx] * (0.55f * gust + 0.45f * cosf(ang + sph));
            }

            float r, g, b;
            sample_rgb(ctx->base_rgb, W, H, sx, sy, &r, &g, &b);

            /* 2. Constant-variance flowing cloud/mist sea gliding BEHIND crisp foreground silhouettes */
            if (prm->cloud_strength > 0.01f && band_sum > 0.005f) {
                float behind_fg = 1.0f - sample_1ch(ctx->fg_protect, W, H, sx, sy);
                if (behind_fg > 0.01f) {
                    float spd = prm->cloud_speed;
                    float u1 = xf * 2.4f - yf * 0.22f;
                    float v1 = yf * 9.8f + xf * 0.55f;
                    float f_hi  = cloud_flow(u1, v1, phase, 2.2f * spd, 0.12f, 3, 3.7f);
                    float f_mid = cloud_flow(u1 * 1.25f, v1 * 1.15f, phase, 2.8f * spd, 0.14f, 3, 14.3f);
                    float f_lo  = cloud_flow(u1 * 1.05f, v1 * 1.25f, phase, 1.9f * spd, 0.11f, 2, 26.8f);
                    float mw = sample_1ch(ctx->mid_weight, W, H, sx, sy);

                    if (prm->is_light) {
                        float veil = (smoothstep(0.01f, 0.30f, f_hi) * band_hi * 0.56f +
                                      smoothstep(0.00f, 0.29f, f_mid) * band_mid * 0.62f +
                                      smoothstep(0.02f, 0.32f, f_lo) * band_lo * 0.44f) * prm->cloud_strength;
                        float ca = clampf(veil * behind_fg * (0.24f + 0.76f * mw), 0.0f, 0.66f);
                        if (ca > 0.003f) {
                            r = lerpf(r, cloud_r, ca);
                            g = lerpf(g, cloud_g, ca);
                            b = lerpf(b, cloud_b, ca);
                        }
                        float open_bg = smoothstep(0.82f, 0.94f, 0.2126f * r + 0.7152f * g + 0.0722f * b);
                        float ash = smoothstep(0.03f, 0.30f, -f_mid * 0.7f - f_lo * 0.3f) * (band_mid + band_lo * 0.85f) * open_bg * behind_fg * 0.24f * prm->cloud_strength;
                        if (ash > 0.003f) {
                            r = lerpf(r, mist_r, ash);
                            g = lerpf(g, mist_g, ash);
                            b = lerpf(b, mist_b, ash);
                        }
                    } else {
                        float fog = (smoothstep(0.00f, 0.29f, f_hi) * band_hi * 0.26f +
                                     smoothstep(0.00f, 0.28f, f_mid) * band_mid * 0.28f +
                                     smoothstep(0.02f, 0.30f, f_lo) * band_lo * 0.20f) * prm->cloud_strength * behind_fg * (0.28f + 0.72f * mw);
                        if (fog > 0.002f) {
                            r = blend_screen(r, fog * clampf(prm->bg_r * 2.2f + 0.55f, 0.50f, 0.88f));
                            g = blend_screen(g, fog * clampf(prm->bg_g * 2.2f + 0.58f, 0.52f, 0.90f));
                            b = blend_screen(b, fog * clampf(prm->bg_b * 2.2f + 0.62f, 0.55f, 0.94f));
                        }
                    }
                }
            }

            /* Seamless bottom 10% feather into exact theme background color */
            if (yf > 0.90f) {
                float bf = smoothstep(0.90f, 0.99f, yf);
                r = lerpf(r, prm->bg_r, bf);
                g = lerpf(g, prm->bg_g, bf);
                b = lerpf(b, prm->bg_b, bf);
            }
            float *o = fb + idx * 3;
            o[0] = r; o[1] = g; o[2] = b;
        }
    }

    /* 3. Staggered diagonal 人-echelon soaring birds in Home's 100%-visible upper sky */
    float sw = (float)W / 1344.0f;
    for (int i = 0; i < ctx->n_birds; i++) {
        const Bird *bd = &ctx->birds[i];
        float dt = fmodf(phase - bd->t_offset + 1.0f, 1.0f);
        if (dt > bd->duration) continue;
        float u = dt / bd->duration;
        float fade = smoothstep(0.0f, 0.13f, u) * (1.0f - smoothstep(0.85f, 1.0f, u));
        float bx = lerpf(bd->x0, bd->x1, u) * (float)W;
        float cyc = fmodf(u * bd->flap_cycles + bd->flap_phase, 1.0f);
        float flap, bob;
        if (cyc < 0.35f) {
            float wt = cyc / 0.35f;
            flap = sinf(TAU * wt) * 0.88f + 0.06f;
            bob = -cosf(TAU * wt) * 1.6f;
        } else {
            float gt = (cyc - 0.35f) / 0.65f;
            flap = 0.08f + 0.06f * sinf((float)M_PI * gt);
            bob = 0.6f * sinf((float)M_PI * gt);
        }
        float by = (lerpf(bd->y0, bd->y1, u) - sinf((float)M_PI * u) * bd->arc_h) * (float)H + bob;
        float span = bd->span_px * sw * lerpf(1.06f, 0.84f, u);
        draw_crane(fb, W, H, bx, by, span, -0.05f + 0.10f * u, flap, fade * lerpf(0.76f, 0.46f, bd->depth_fade), bd->depth_fade, prm->light_birds);
    }

    /* 4. Slow-drifting curved calligraphic leaves/petals */
    for (int i = 0; i < ctx->n_leaves; i++) {
        const Leaf *lf = &ctx->leaves[i];
        float life = fmodf(phase + lf->phase, 1.0f);
        float env = smoothstep(0.0f, 0.14f, life) * (1.0f - smoothstep(0.80f, 1.0f, life));
        float lx = fmodf((lf->x0 + life * lf->dx) * (float)W + sinf(ang * 2.0f + lf->phase * TAU) * lf->sway_x + (float)W * 4.0f, (float)W);
        float ly = (lf->y0 + life * lf->dy) * (float)H + cosf(ang + lf->phase * TAU) * 7.0f;
        float rot = lf->rot0 + sinf(ang * 2.0f + lf->phase * TAU) * lf->rot_spd;
        draw_leaf(fb, W, H, lx, ly, lf->len, lf->wid, rot, prm->leaf_r, prm->leaf_g, prm->leaf_b, lf->alpha * env, prm->leaf_darken_only);
    }
}

static void *worker_main(void *arg) {
    RenderCtx *ctx = (RenderCtx *)arg;
    size_t pix_cnt = (size_t)ctx->W * (size_t)ctx->H;
    float *fb = (float *)malloc(pix_cnt * 3 * sizeof(float));
    for (int f = ctx->start_frame; f < ctx->end_frame; f++) {
        render_frame(fb, ctx, (float)f / (float)ctx->n_frames);
        uint8_t *dst = ctx->out_frames + (size_t)f * pix_cnt * 3;
        size_t n = pix_cnt * 3;
        for (size_t i = 0; i < n; i++) dst[i] = (uint8_t)(clampf(fb[i], 0.0f, 1.0f) * 255.0f + 0.5f);
    }
    free(fb);
    return NULL;
}

void render_living_wallpaper(
    const uint8_t *orig_u8,
    int W,
    int H,
    int n_frames,
    const LivingParams *prm,
    int n_threads,
    uint8_t *out_frames
) {
    size_t pix_cnt = (size_t)W * (size_t)H;
    float *base_rgb = (float *)malloc(pix_cnt * 3 * sizeof(float));
    float *lum = (float *)malloc(pix_cnt * sizeof(float));
    float *lum_sm = (float *)malloc(pix_cnt * sizeof(float));
    float *fg_raw = (float *)malloc(pix_cnt * sizeof(float));
    float *fg_protect = (float *)malloc(pix_cnt * sizeof(float));
    float *mid_weight = (float *)malloc(pix_cnt * sizeof(float));
    float *fol_raw = (float *)malloc(pix_cnt * sizeof(float));
    float *fol_gate = (float *)malloc(pix_cnt * sizeof(float));
    float *sway_dx = (float *)calloc(pix_cnt, sizeof(float));
    float *sway_dy = (float *)calloc(pix_cnt, sizeof(float));
    float *sway_ph = (float *)calloc(pix_cnt, sizeof(float));
    float *tmp = (float *)malloc(pix_cnt * sizeof(float));

    int lift_px = (int)roundf(clampf(prm->lift_norm, 0.0f, 0.12f) * (float)H);
    for (int y = 0; y < H; y++) {
        int sy = y + lift_px;
        if (sy >= H) sy = H - 1;
        for (int x = 0; x < W; x++) {
            size_t di = (size_t)y * W + x, si = (size_t)sy * W + x;
            float r = orig_u8[si * 3 + 0] * (1.0f / 255.0f);
            float g = orig_u8[si * 3 + 1] * (1.0f / 255.0f);
            float b = orig_u8[si * 3 + 2] * (1.0f / 255.0f);
            base_rgb[di * 3 + 0] = r; base_rgb[di * 3 + 1] = g; base_rgb[di * 3 + 2] = b;
            float l = 0.2126f * r + 0.7152f * g + 0.0722f * b;
            lum[di] = l;
            fol_raw[di] = prm->is_light ? (1.0f - smoothstep(0.55f, 0.84f, l)) : smoothstep(0.04f, 0.22f, l);
        }
    }

    dilate_1ch(fol_raw, fol_gate, tmp, W, H, 3);
    box_blur_1ch(fol_gate, fol_gate, tmp, W, H, 2);
    box_blur_1ch(lum, lum_sm, tmp, W, H, 6);
    box_blur_1ch(lum_sm, lum_sm, tmp, W, H, 6);

    float invW = 1.0f / (float)W, invH = 1.0f / (float)H, sw = (float)W / 1344.0f;
    for (int y = 0; y < H; y++) {
        float yf = (float)y * invH;
        for (int x = 0; x < W; x++) {
            int idx = y * W + x;
            float l = lum[idx], ls = lum_sm[idx];
            if (prm->is_light) {
                fg_raw[idx] = (1.0f - smoothstep(0.32f, 0.56f, l)) * smoothstep(0.26f, 0.42f, yf);
                mid_weight[idx] = (1.0f - smoothstep(0.76f, 0.92f, ls)) * smoothstep(0.24f, 0.48f, ls);
            } else {
                fg_raw[idx] = (1.0f - smoothstep(0.06f, 0.16f, ls)) * smoothstep(0.22f, 0.40f, yf);
                mid_weight[idx] = smoothstep(0.08f, 0.28f, ls);
            }
        }
    }
    dilate_1ch(fg_raw, fg_protect, tmp, W, H, 2);
    box_blur_1ch(fg_protect, fg_protect, tmp, W, H, 4);
    box_blur_1ch(mid_weight, mid_weight, tmp, W, H, 5);

    int nb_sway = prm->n_sway_boxes > MAX_SWAY_BOXES ? MAX_SWAY_BOXES : prm->n_sway_boxes;
    for (int k = 0; k < nb_sway; k++) {
        float x_min = prm->sway_boxes[k * 4 + 0], y_min = prm->sway_boxes[k * 4 + 1];
        float x_max = prm->sway_boxes[k * 4 + 2], y_max = prm->sway_boxes[k * 4 + 3];
        int x0 = (int)fmaxf(0, x_min * (float)W), x1 = (int)fminf((float)(W - 1), x_max * (float)W);
        int y0 = (int)fmaxf(0, y_min * (float)H), y1 = (int)fminf((float)(H - 1), y_max * (float)H);
        for (int y = y0; y <= y1; y++) {
            float yf = (float)y * invH;
            float y_pin = smoothstep(y_max, y_min + (y_max - y_min) * 0.12f, yf);
            for (int x = x0; x <= x1; x++) {
                float xf = (float)x * invW;
                float bx = smoothstep(x_min, x_min + 0.012f, xf) * (1.0f - smoothstep(x_max - 0.012f, x_max, xf));
                float by = smoothstep(y_min, y_min + 0.012f, yf) * (1.0f - smoothstep(y_max - 0.012f, y_max, yf));
                int idx = y * W + x;
                float w = y_pin * bx * by * fol_gate[idx];
                if (w > 0.001f) {
                    sway_dx[idx] = fmaxf(sway_dx[idx], 5.2f * sw * w);
                    sway_dy[idx] = fmaxf(sway_dy[idx], 1.2f * sw * w);
                    sway_ph[idx] = (float)k * 1.65f;
                }
            }
        }
    }

    Bird birds[5];
    int n_birds = 0;
    if (prm->enable_birds) {
        float by = clampf(prm->bird_y, 0.045f, 0.22f);
        n_birds = 5;
        birds[0] = (Bird){ 0.78f, 0.84f, 0.12f, by,          0.88f, by - 0.004f, 0.020f, 25.0f, 0.08f, 0.00f, 3.0f };
        birds[1] = (Bird){ 0.85f, 0.84f, 0.11f, by - 0.020f, 0.87f, by - 0.024f, 0.018f, 21.5f, 0.22f, 0.42f, 3.0f };
        birds[2] = (Bird){ 0.91f, 0.84f, 0.13f, by + 0.016f, 0.89f, by + 0.012f, 0.016f, 18.5f, 0.34f, 0.74f, 3.0f };
        birds[3] = (Bird){ 0.34f, 0.76f, 0.38f, by + 0.068f, 0.80f, by + 0.044f, 0.016f, 17.5f, 0.48f, 0.18f, 3.0f };
        birds[4] = (Bird){ 0.42f, 0.76f, 0.37f, by + 0.086f, 0.79f, by + 0.062f, 0.015f, 15.0f, 0.62f, 0.58f, 4.0f };
    }

    int n_leaves = prm->n_leaves < 0 ? 0 : (prm->n_leaves > 12 ? 12 : prm->n_leaves);
    Leaf leaves[12];
    uint32_t rng = 80831u;
    for (int i = 0; i < n_leaves; i++) {
        float gx = fmodf(((float)i + 0.35f) / (float)n_leaves + (rand_u(&rng) - 0.5f) * 0.08f + 1.0f, 1.0f);
        leaves[i].x0 = 0.12f + gx * 0.72f;
        leaves[i].y0 = prm->leaf_y0 + rand_u(&rng) * fmaxf(0.04f, (prm->leaf_y1 - prm->leaf_y0) * 0.45f);
        leaves[i].dx = (i % 2 == 0) ? (0.16f + rand_u(&rng) * 0.10f) : -(0.14f + rand_u(&rng) * 0.10f);
        leaves[i].dy = fmaxf(0.10f, (prm->leaf_y1 - prm->leaf_y0) * 0.65f);
        leaves[i].len = (13.5f + rand_u(&rng) * 4.5f) * sw;
        leaves[i].wid = (3.0f + rand_u(&rng) * 0.9f) * sw;
        leaves[i].alpha = prm->is_light ? (0.44f + rand_u(&rng) * 0.16f) : (0.56f + rand_u(&rng) * 0.20f);
        leaves[i].phase = fmodf(((float)i + 0.25f) / (float)n_leaves, 1.0f);
        leaves[i].rot0 = -0.40f + rand_u(&rng) * 1.1f;
        leaves[i].rot_spd = 0.50f + rand_u(&rng) * 0.45f;
        leaves[i].sway_x = (16.0f + rand_u(&rng) * 16.0f) * sw;
    }

    if (n_threads < 1) n_threads = 1;
    if (n_threads > 16) n_threads = 16;
    pthread_t tids[16];
    RenderCtx ctxs[16];
    int chunk = (n_frames + n_threads - 1) / n_threads;
    for (int t = 0; t < n_threads; t++) {
        ctxs[t].W = W; ctxs[t].H = H; ctxs[t].n_frames = n_frames;
        ctxs[t].prm = prm; ctxs[t].base_rgb = base_rgb;
        ctxs[t].fg_protect = fg_protect; ctxs[t].mid_weight = mid_weight;
        ctxs[t].sway_dx = sway_dx; ctxs[t].sway_dy = sway_dy; ctxs[t].sway_ph = sway_ph;
        ctxs[t].birds = birds; ctxs[t].n_birds = n_birds;
        ctxs[t].leaves = leaves; ctxs[t].n_leaves = n_leaves;
        ctxs[t].out_frames = out_frames;
        ctxs[t].start_frame = t * chunk;
        ctxs[t].end_frame = (t + 1) * chunk < n_frames ? (t + 1) * chunk : n_frames;
        if (ctxs[t].start_frame < ctxs[t].end_frame) pthread_create(&tids[t], NULL, worker_main, &ctxs[t]);
    }
    for (int t = 0; t < n_threads; t++) {
        if (ctxs[t].start_frame < ctxs[t].end_frame) pthread_join(tids[t], NULL);
    }

    free(tmp); free(sway_ph); free(sway_dy); free(sway_dx);
    free(fol_gate); free(fol_raw); free(mid_weight); free(fg_protect); free(fg_raw);
    free(lum_sm); free(lum); free(base_rgb);
}
