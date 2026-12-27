/* Claudec - voir include/claudec.h.  Transcription en C de train/model.py. */
#include "claudec.h"
#include <math.h>
#include <stdlib.h>
#include <string.h>

enum { HOP = 160, NFFT = 512, NBIN = NFFT / 2 + 1, NB = 40, NLAG = 96, NIN = NB + NLAG, NBITS = CLAUDEC_MAX_BITS,
       SUB = 4, LOOK = 2, NF0 = 160, EA = 160, EH = 320, DH = 320, DA = 192, NOUT = 2 * NB + NF0,
       LBITS = 8 * CLAUDEC_LOW_MAX_BYTES, LOUT = 64, LH = 320,              /* étage à 80 ms du mode lent */
       HIST = 640, MAXF = CLAUDEC_LOW_FRAME };  /* passé conservé par l'analyse ; plus grand paquet */
#define F0MIN 60.0f
#define F0MAX 500.0f
#define PI 3.14159265358979323846

/* ------------------------------------------------------------------ modèle embarqué */
extern const unsigned char claudec_model_data[];
extern const unsigned int claudec_model_size;
#ifdef CLAUDEC_WITH_LOW
extern const unsigned char claudec_model_low_data[];
extern const unsigned int claudec_model_low_size;
#else                                          /* compilé sans modèle lent : ce mode est refusé à la création */
static const unsigned char claudec_model_low_data[12] = {0};
static const unsigned int claudec_model_low_size = 0;
#endif

typedef struct { int no, ni; const float *scale, *bias; const int8_t *w; } dense;   /* w : blocs de 16 lignes */
typedef struct { int n; float keep; dense x, h; } gru;                              /* portes r, z, n empilées */

typedef struct {
    int ready;                                                                      /* 1 : chargé, -1 : illisible */
    dense ei, ec1, ed, ec2, eo, di, dc1, du, dc2, dout;
    gru eg1, eg2, dg1, dg2, dg3;
    dense ed2, ec3, dc4, du2;                                                       /* mode lent seulement */
    gru eg3, eg4, dg4, dg5;
} net;

static struct {
    int ready;
    net m[2];
    float tw512[2 * 256], tw1024[2 * 512];                                          /* exp(-2i pi k/N) */
    float w1[400], w2[640], ws[2 * HOP], band[NB + 2], lp[513], lagf[NLAG], sinc[256][16];
    int lagi[NLAG], ib[NBIN]; float ia[NBIN];
} G;

static uint32_t rd32(const unsigned char *p) { return p[0] | p[1] << 8 | p[2] << 16 | (uint32_t)p[3] << 24; }

static const unsigned char *load_dense(const unsigned char *p, dense *d, int no, int ni) {
    if (!p || (int)rd32(p) != no || (int)rd32(p + 4) != ni) return NULL;
    p += 8;
    d->no = no; d->ni = ni;
    d->scale = (const float *)p; p += 4 * no;
    d->bias = (const float *)p;  p += 4 * no;
    d->w = (const int8_t *)p;    p += (size_t)no * ni;
    return p;
}
static const unsigned char *load_gru(const unsigned char *p, gru *g, int n, int ni) {
    g->n = n;
    return load_dense(load_dense(p, &g->x, 3 * n, ni), &g->h, 3 * n, n);
}

/* ------------------------------------------------------------------ FFT réelle (N = 512 ou 1024) */
static const float *twiddle(int n) { return n == 512 ? G.tw512 : G.tw1024; }

static void cfft(float *a, int n, const float *tw, int step) {      /* complexe, radix 2, en place */
    for (int i = 1, j = 0; i < n; i++) {
        int b = n >> 1;
        for (; j & b; b >>= 1) j ^= b;
        j ^= b;
        if (i < j) { float r = a[2*i], m = a[2*i+1]; a[2*i] = a[2*j]; a[2*i+1] = a[2*j+1]; a[2*j] = r; a[2*j+1] = m; }
    }
    for (int len = 2; len <= n; len <<= 1) {
        int h = len / 2, s = step * (n / len);
        for (int i = 0; i < n; i += len)
            for (int k = 0; k < h; k++) {
                float wr = tw[2*k*s], wi = tw[2*k*s+1], *u = a + 2*(i+k), *v = u + 2*h;
                float r = v[0]*wr - v[1]*wi, m = v[0]*wi + v[1]*wr;
                v[0] = u[0] - r; v[1] = u[1] - m; u[0] += r; u[1] += m;
            }
    }
}
/* x[n] réel -> X[n/2+1] complexe (x et X distincts) */
static void rfft(const float *x, float *X, int n) {
    const float *tw = twiddle(n); int h = n / 2;
    memcpy(X, x, n * sizeof *x);
    cfft(X, h, tw, 2);
    float r0 = X[0], i0 = X[1];
    X[0] = r0 + i0; X[1] = 0; X[2*h] = r0 - i0; X[2*h+1] = 0;
    for (int k = 1; k <= h / 2; k++) {
        float *a = X + 2*k, *b = X + 2*(h-k), wr = tw[2*k], wi = tw[2*k+1];
        float er = .5f*(a[0]+b[0]), ei = .5f*(a[1]-b[1]), dr = .5f*(a[1]+b[1]), di = -.5f*(a[0]-b[0]);
        float tr = dr*wr - di*wi, ti = dr*wi + di*wr;
        a[0] = er + tr; a[1] = ei + ti; b[0] = er - tr; b[1] = ti - ei;
    }
}
/* X détruit ; résultat normalisé par 1/n */
static void irfft(float *X, float *x, int n) {
    const float *tw = twiddle(n); int h = n / 2; float s = 1.0f / h;
    float a0 = X[0], b0 = X[2*h];
    X[0] = .5f*(a0+b0); X[1] = -.5f*(a0-b0);                        /* conjugué : FFT directe = inverse */
    for (int k = 1; k <= h / 2; k++) {
        float *a = X + 2*k, *b = X + 2*(h-k), wr = tw[2*k], wi = -tw[2*k+1];
        float er = .5f*(a[0]+b[0]), ei = .5f*(a[1]-b[1]), tr = .5f*(a[0]-b[0]), ti = .5f*(a[1]+b[1]);
        float dr = tr*wr - ti*wi, di = tr*wi + ti*wr;
        a[0] = er - di; a[1] = -(ei + dr); b[0] = er + di; b[1] = ei - dr;
    }
    cfft(X, h, tw, 2);
    for (int i = 0; i < h; i++) { x[2*i] = X[2*i] * s; x[2*i+1] = -X[2*i+1] * s; }
}

/* ------------------------------------------------------------------ réseau */
static float fexp(float x) {                                        /* err. rel. < 3e-6 */
    x = x < -87.f ? -87.f : x > 87.f ? 87.f : x;
    float t = x * 1.44269504f; int i = (int)(t + (t < 0 ? -.5f : .5f));
    float f = (x - i * 0.693145752f) - i * 1.42860677e-6f;
    union { int32_t i; float f; } u; u.i = (i + 127) << 23;
    return u.f * (1.f + f * (1.f + f * (.5f + f * (.166666672f + f * (.0416664854f + f * .00833336077f)))));
}
static void vsigmoid(float *x, int n) { for (int i = 0; i < n; i++) x[i] = 1.f / (1.f + fexp(-x[i])); }
static void vtanh(float *x, int n)    { for (int i = 0; i < n; i++) x[i] = 1.f - 2.f / (1.f + fexp(2.f * x[i])); }
static void vsilu(float *x, int n)    { for (int i = 0; i < n; i++) x[i] = x[i] / (1.f + fexp(-x[i])); }

/* y = W x + b.  Les matrices sont rangées par blocs de 16 lignes, colonne par colonne : une itération
 * = 16 multiplications-additions (SSE/AVX, NEON ou WASM SIMD selon la cible). */
#if defined(__GNUC__)                                                /* GCC, clang : vecteurs portables de 4 flottants */
typedef float v4f __attribute__((vector_size(16)));
typedef int32_t v4i __attribute__((vector_size(16)));
typedef int16_t v8s __attribute__((vector_size(16)));
typedef int8_t v16b __attribute__((vector_size(16)));
#if defined(__clang__)
#define SHUF(a, b, ...) __builtin_shufflevector(a, b, __VA_ARGS__)
#else
#define SHUF(a, b, ...) __extension__({ __typeof__(a) m_ = {__VA_ARGS__}; __builtin_shuffle(a, b, m_); })
#endif
static void block16(const int8_t *w, const float *x, int ni, float *y) {
    v4f a0 = {0}, a1 = {0}, a2 = {0}, a3 = {0};
    for (int j = 0; j < ni; j++, w += 16) {
        v16b q; memcpy(&q, w, 16);
        v4f v = {x[j], x[j], x[j], x[j]};
        /* extension de signe : octet dupliqué puis décalage arithmétique */
        v8s l = (v8s)SHUF(q, q, 0, 0, 1, 1, 2, 2, 3, 3, 4, 4, 5, 5, 6, 6, 7, 7);
        v8s h = (v8s)SHUF(q, q, 8, 8, 9, 9, 10, 10, 11, 11, 12, 12, 13, 13, 14, 14, 15, 15);
        a0 += v * __builtin_convertvector((v4i)SHUF(l, l, 0, 0, 1, 1, 2, 2, 3, 3) >> 24, v4f);
        a1 += v * __builtin_convertvector((v4i)SHUF(l, l, 4, 4, 5, 5, 6, 6, 7, 7) >> 24, v4f);
        a2 += v * __builtin_convertvector((v4i)SHUF(h, h, 0, 0, 1, 1, 2, 2, 3, 3) >> 24, v4f);
        a3 += v * __builtin_convertvector((v4i)SHUF(h, h, 4, 4, 5, 5, 6, 6, 7, 7) >> 24, v4f);
    }
    memcpy(y, &a0, 16); memcpy(y + 4, &a1, 16); memcpy(y + 8, &a2, 16); memcpy(y + 12, &a3, 16);
}
#else
static void block16(const int8_t *w, const float *x, int ni, float *y) {
    for (int i = 0; i < 16; i++) y[i] = 0;
    for (int j = 0; j < ni; j++, w += 16) for (int i = 0; i < 16; i++) y[i] += x[j] * (float)w[i];
}
#endif
static void dense_run(const dense *d, const float *x, float *y) {
    for (int o = 0; o < d->no; o += 16) {
        block16(d->w + (size_t)o * d->ni, x, d->ni, y + o);
        for (int i = o; i < o + 16; i++) y[i] = y[i] * d->scale[i] + d->bias[i];
    }
}
/* x += GRU(x) (connexion résiduelle) ; convention PyTorch, plus un oubli lent de l'état (voir load_net) */
static void gru_res(const gru *g, float *s, float *x) {
    int n = g->n; float a[3 * EH], b[3 * EH];
    dense_run(&g->x, x, a); dense_run(&g->h, s, b);
    for (int i = 0; i < 2 * n; i++) a[i] += b[i];
    vsigmoid(a, 2 * n);
    for (int i = 0; i < n; i++) a[2*n+i] += a[i] * b[2*n+i];
    vtanh(a + 2 * n, n);
    for (int i = 0; i < n; i++) { s[i] = a[n+i] * s[i] + (1.f - a[n+i]) * a[2*n+i]; x[i] += s[i]; s[i] *= g->keep; }
}
/* x += silu(conv causale k=3) ; m : 2 derniers x */
static void conv_res(const dense *d, float *m, float *x) {
    int n = d->no; float in[3 * EH], y[EH];
    memcpy(in, m, 2 * n * sizeof *x); memcpy(in + 2 * n, x, n * sizeof *x);
    memcpy(m, in + n, 2 * n * sizeof *x);
    dense_run(d, in, y); vsilu(y, n);
    for (int i = 0; i < n; i++) x[i] += y[i];
}

/* ------------------------------------------------------------------ tables */
static double warp(double i) { return 1000.0 * expm1(i * log1p(8.0) / (NB + 1)); }

static int load_net(net *n, const unsigned char *data, unsigned size, int low) {
    const unsigned char *p = data;
    if (n->ready) return n->ready > 0;
    n->ready = -1;
    if (size < 16 || memcmp(p, low ? "CLDL" : "CLDC", 4)) return 0;
    p += 16;                                                        /* magie, version, somme, réserve */
    p = load_dense(p, &n->ei, EA, NIN);      p = load_dense(p, &n->ec1, EA, 3 * EA);
    p = load_dense(p, &n->ed, EH, SUB * EA); p = load_gru(p, &n->eg1, EH, EH);
    p = load_dense(p, &n->ec2, EH, 3 * EH);  p = load_gru(p, &n->eg2, EH, EH);
    if (low) {
        p = load_dense(p, &n->ed2, LH, 2 * EH);  p = load_gru(p, &n->eg3, LH, LH);
        p = load_dense(p, &n->ec3, LH, 3 * LH);  p = load_gru(p, &n->eg4, LH, LH);
        p = load_dense(p, &n->eo, LOUT, LH);     p = load_dense(p, &n->di, LH, LBITS);
        p = load_gru(p, &n->dg4, LH, LH);        p = load_dense(p, &n->dc4, LH, 3 * LH);
        p = load_gru(p, &n->dg5, LH, LH);        p = load_dense(p, &n->du2, 2 * DH, LH);
    } else {
        p = load_dense(p, &n->eo, NBITS, EH);    p = load_dense(p, &n->di, DH, NBITS);
    }
    p = load_gru(p, &n->dg1, DH, DH);
    p = load_dense(p, &n->dc1, DH, 3 * DH);  p = load_gru(p, &n->dg2, DH, DH);
    p = load_dense(p, &n->du, SUB * DA, DH); p = load_dense(p, &n->dc2, DA, 3 * DA);
    p = load_gru(p, &n->dg3, DA, DA);        p = load_dense(p, &n->dout, NOUT, DA);
    if (!p || p != data + size) return 0;
    /* Oubli lent, en mode lent seulement.  Ce réseau a appris sur des extraits de quelques secondes ; sans oubli, son état dérive
     * en moins d'une minute de parole continue : de 36 à 43 % de mots faux en français, de 12 à 20 % en anglais.  OUBLI est la
     * constante de temps en secondes ; de 2 à 12 s, le résultat est le même. */
#define OUBLI 12.f
    { gru *g[] = { &n->eg1, &n->eg2, &n->dg1, &n->dg2, &n->dg3, &n->eg3, &n->eg4, &n->dg4, &n->dg5 };
      for (int i = 0; i < (low ? 9 : 5); i++) g[i]->keep = low ? expf(-(i < 4 ? .04f : i == 4 ? .01f : .08f) / OUBLI) : 1.f; }
    n->ready = 1;
    return 1;
}

static int init(claudec_mode mode) {
    if (!(mode == CLAUDEC_LOW ? load_net(&G.m[1], claudec_model_low_data, claudec_model_low_size, 1)
                              : load_net(&G.m[0], claudec_model_data, claudec_model_size, 0))) return 0;
    if (G.ready) return 1;
    for (int k = 0; k < 256; k++) { G.tw512[2*k] = (float)cos(2*PI*k/512); G.tw512[2*k+1] = (float)-sin(2*PI*k/512); }
    for (int k = 0; k < 512; k++) { G.tw1024[2*k] = (float)cos(2*PI*k/1024); G.tw1024[2*k+1] = (float)-sin(2*PI*k/1024); }
    for (int i = 0; i < 400; i++) G.w1[i] = (float)(.5 - .5 * cos(2*PI*i/400));
    for (int i = 0; i < 640; i++) G.w2[i] = (float)(.5 - .5 * cos(2*PI*i/640));
    for (int i = 0; i < 2 * HOP; i++) G.ws[i] = (float)(.5 - .5 * cos(2*PI*i/(2*HOP)));
    for (int i = 0; i < NB + 2; i++) G.band[i] = (float)warp(i);
    for (int k = 0; k < 513; k++) {
        double f = k * 16000.0 / 1024;
        G.lp[k] = f < 1500 ? 1.f : f > 3000 ? 0.f : (float)(.5 + .5 * cos(PI * (f - 1500) / 1500));
    }
    for (int i = 0; i < NLAG; i++) {
        double a = log(16000.0 / F0MAX), b = log(16000.0 / F0MIN), l = exp(a + (b - a) * i / (NLAG - 1));
        G.lagi[i] = (int)l; G.lagf[i] = (float)(l - (int)l);
    }
    for (int k = 0; k < NBIN; k++) {                                /* bandes -> raies */
        double f = k * 16000.0 / NFFT; int b = 0;
        while (b < NB - 2 && f >= G.band[b + 2]) b++;
        double a = (f - G.band[b + 1]) / (G.band[b + 2] - G.band[b + 1]);
        G.ib[k] = b; G.ia[k] = (float)(a < 0 ? 0 : a > 1 ? 1 : a);
    }
    for (int n = 0; n < 256; n++)
        for (int j = 0; j < 16; j++) {
            double t = j - 7 - n / 256.0, s = fabs(t) < 1e-9 ? 1 : sin(PI * t) / (PI * t);
            G.sinc[n][j] = (float)(s * (.5 + .5 * cos(PI * t / 9)));
        }
    G.ready = 1;
    return 1;
}
uint32_t claudec_model_id(void) { return rd32(claudec_model_data + 8); }
uint32_t claudec_model_id_mode(claudec_mode mode) { return rd32((mode == CLAUDEC_LOW ? claudec_model_low_data : claudec_model_data) + 8); }
int claudec_frame_samples(claudec_mode mode) { return mode == CLAUDEC_LOW ? CLAUDEC_LOW_FRAME : CLAUDEC_FRAME; }
static int size_ok(claudec_mode mode, int nbytes) {
    return mode == CLAUDEC_LOW ? nbytes >= CLAUDEC_LOW_MIN_BYTES && nbytes <= CLAUDEC_LOW_MAX_BYTES : nbytes >= CLAUDEC_MIN_BYTES && nbytes <= CLAUDEC_MAX_BYTES;
}

/* ------------------------------------------------------------------ encodeur */
struct claudec_encoder {
    claudec_mode mode;
    float pcm[HIST + MAXF];                                          /* seuls les HIST + trame premiers servent */
    float c1[2 * EA], c2[2 * EH], g1[EH], g2[EH];
    float c3[2 * LH], g3[LH], g4[LH];
};

/* trame d'analyse centrée sur x[0] */
static void features(const float *x, float *out) {
    float t[1024], X[1026], P[513];
    memset(t, 0, sizeof t);
    for (int i = 0; i < 400; i++) t[i] = x[i - 200] * G.w1[i];
    rfft(t, X, 512);
    for (int k = 0; k < NBIN; k++) P[k] = (X[2*k]*X[2*k] + X[2*k+1]*X[2*k+1]) * (1.f / 150);
    for (int b = 0; b < NB; b++) {
        float lo = G.band[b], mi = G.band[b+1], hi = G.band[b+2], s = 0, n = 0;
        for (int k = (int)(lo / 31.25f); k < NBIN && k * 31.25f < hi; k++) {
            float f = k * 31.25f, w = f < mi ? (f - lo) / (mi - lo) : (hi - f) / (hi - mi);
            if (w > 0) { s += w * P[k]; n += w; }
        }
        out[b] = (logf(s / n + 1e-8f) + 9.f) * .25f;
    }
    memset(t, 0, sizeof t);
    for (int i = 0; i < 640; i++) t[i] = x[i - 320] * G.w2[i];
    rfft(t, X, 1024);
    for (int k = 0; k <= 512; k++) {
        float p = G.lp[k] > 0 ? powf((X[2*k]*X[2*k] + X[2*k+1]*X[2*k+1]) * (1.f / 240) + 1e-8f, .33f) * G.lp[k] : 0;
        X[2*k] = p; X[2*k+1] = 0;
    }
    irfft(X, t, 1024);
    for (int i = 0; i < NLAG; i++) {
        int l = G.lagi[i];
        out[NB + i] = (t[l] + G.lagf[i] * (t[l+1] - t[l])) / t[0];
    }
}

static void encode_frame(claudec_encoder *e, int frame, float *z) {
    const net *n = &G.m[e->mode]; int low = e->mode == CLAUDEC_LOW, nt = frame / HOP;
    float f[NIN], a[SUB * EA], h[2 * EH], *hb = h;
    /* pcm[] finit au dernier échantillon reçu ; la dernière trame utilisable est centrée 320 avant la fin */
    const float *c = e->pcm + HIST + frame - 320 - (nt - 1) * HOP;
    for (int t = 0; t < nt; t++) {
        float *u = a + t % SUB * EA;
        features(c + t * HOP, f);
        dense_run(&n->ei, f, u); vsilu(u, EA);
        conv_res(&n->ec1, e->c1, u);
        if (t % SUB != SUB - 1) continue;                           /* étage à 40 ms */
        dense_run(&n->ed, a, hb); vsilu(hb, EH);
        gru_res(&n->eg1, e->g1, hb); conv_res(&n->ec2, e->c2, hb); gru_res(&n->eg2, e->g2, hb);
        hb += EH;
    }
    if (!low) { dense_run(&n->eo, h, z); return; }
    float x[LH];                                                    /* étage à 80 ms */
    dense_run(&n->ed2, h, x); vsilu(x, LH);
    gru_res(&n->eg3, e->g3, x); conv_res(&n->ec3, e->c3, x); gru_res(&n->eg4, e->g4, x);
    dense_run(&n->eo, x, z);
}

int claudec_encode_float(claudec_encoder *e, const float *pcm, uint8_t *packet, int nbytes) {
    if (!size_ok(e->mode, nbytes)) return -1;
    float z[NBITS]; int frame = claudec_frame_samples(e->mode);
    memmove(e->pcm, e->pcm + frame, HIST * sizeof(float));
    for (int i = 0; i < frame; i++) {                               /* NaN et valeurs folles -> bornés */
        float v = pcm[i];
        e->pcm[HIST + i] = v > -1.f ? (v < 1.f ? v : 1.f) : v <= -1.f ? -1.f : 0.f;
    }
    encode_frame(e, frame, z);
    memset(packet, 0, nbytes);
    for (int i = 0; i < 8 * nbytes; i++) if (z[i] >= 0) packet[i >> 3] |= 0x80 >> (i & 7);
    return nbytes;
}
int claudec_encode(claudec_encoder *e, const int16_t *pcm, uint8_t *packet, int nbytes) {
    float x[MAXF];
    for (int i = 0; i < claudec_frame_samples(e->mode); i++) x[i] = pcm[i] * (1.f / 32768);
    return claudec_encode_float(e, x, packet, nbytes);
}

/* ------------------------------------------------------------------ décodeur */
struct claudec_decoder {
    claudec_mode mode;
    float c4[2 * LH], g4[LH], g5[LH];
    float g1[DH], g2[DH], g3[DA], c1[2 * DH], c2[2 * DA];
    float ola[NFFT], pul[2 * HOP + 16], noi[2 * HOP];
    float f0, phase, fade;
    uint32_t rng; int lost;
};

/* gains de bande (log) -> réponse complexe à phase minimale */
static void minphase(const float *g, float *H) {
    float c[NFFT], X[NFFT + 2];
    for (int k = 0; k < NBIN; k++) { int b = G.ib[k]; X[2*k] = g[b] + G.ia[k] * (g[b+1] - g[b]); X[2*k+1] = 0; }
    irfft(X, c, NFFT);
    for (int i = 1; i < NFFT / 2; i++) c[i] *= 2;
    for (int i = NFFT / 2 + 1; i < NFFT; i++) c[i] = 0;
    rfft(c, X, NFFT);
    for (int k = 0; k < NBIN; k++) {
        float m = fexp(X[2*k]), p = X[2*k+1];
        H[2*k] = m * cosf(p); H[2*k+1] = m * sinf(p);
    }
}
static float decode_f0(const float *l) {
    int k = 0; float s = 0, m = 0;
    for (int i = 1; i < NF0; i++) if (l[i] > l[k]) k = i;
    for (int i = k - 4; i <= k + 4; i++) if (i >= 0 && i < NF0) { float p = fexp(l[i] - l[k]); s += p; m += p * i; }
    return F0MIN * expf(m / s * logf(F0MAX / F0MIN) / (NF0 - 1));
}
/* 10 ms : excitation, filtrage, recouvrement-addition */
static void synth(claudec_decoder *d, const float *gv, const float *gn, float f0, float *out) {
    float t[NFFT], A[NFFT + 2], B[NFFT + 2], H[NFFT + 2];
    memmove(d->pul, d->pul + HOP, (HOP + 16) * sizeof(float)); memset(d->pul + HOP + 16, 0, HOP * sizeof(float));
    memmove(d->noi, d->noi + HOP, HOP * sizeof(float));
    if (d->f0 <= 0) d->f0 = f0;
    for (int i = 0; i < HOP; i++) {
        float f = (d->f0 + (f0 - d->f0) * (i + 1) / HOP) * (1.f / CLAUDEC_RATE);
        d->phase += f;
        if (d->phase >= 1) {
            d->phase -= 1;
            int k = (int)(d->phase / f * 256); if (k > 255) k = 255;
            float a = sqrtf(1.f / f);
            for (int j = 0; j < 16; j++) d->pul[HOP + i + j] += a * G.sinc[k][j];
        }
        d->rng ^= d->rng << 13; d->rng ^= d->rng >> 17; d->rng ^= d->rng << 5;
        d->noi[HOP + i] = (float)(int32_t)d->rng * (1.7320508f / 2147483648.f);
    }
    d->f0 = f0;
    memset(t, 0, sizeof t);
    for (int i = 0; i < 2 * HOP; i++) t[i] = d->pul[i] * G.ws[i];
    rfft(t, A, NFFT); minphase(gv, H);
    for (int k = 0; k < NBIN; k++) { float r = A[2*k]*H[2*k] - A[2*k+1]*H[2*k+1]; A[2*k+1] = A[2*k]*H[2*k+1] + A[2*k+1]*H[2*k]; A[2*k] = r; }
    for (int i = 0; i < 2 * HOP; i++) t[i] = d->noi[i] * G.ws[i];
    rfft(t, B, NFFT); minphase(gn, H);
    for (int k = 0; k < NBIN; k++) { A[2*k] += B[2*k]*H[2*k] - B[2*k+1]*H[2*k+1]; A[2*k+1] += B[2*k]*H[2*k+1] + B[2*k+1]*H[2*k]; }
    irfft(A, t, NFFT);
    for (int i = 0; i < NFFT; i++) d->ola[i] += t[i];
    memcpy(out, d->ola, HOP * sizeof(float));
    memmove(d->ola, d->ola + HOP, (NFFT - HOP) * sizeof(float)); memset(d->ola + NFFT - HOP, 0, HOP * sizeof(float));
}

/* étages communs : h (40 ms) -> audio */
static void decode_core(claudec_decoder *d, const net *n, float *h, float *pcm) {
    float u[SUB * DA], y[NOUT];
    gru_res(&n->dg1, d->g1, h); conv_res(&n->dc1, d->c1, h); gru_res(&n->dg2, d->g2, h);
    dense_run(&n->du, h, u); vsilu(u, SUB * DA);
    for (int t = 0; t < SUB; t++) {
        float *a = u + t * DA;
        conv_res(&n->dc2, d->c2, a); gru_res(&n->dg3, d->g3, a);
        dense_run(&n->dout, a, y);
        for (int i = 0; i < 2 * NB; i++) y[i] *= 1.f / 6;
        vtanh(y, 2 * NB);
        /* au-delà de 80 ms de perte : fondu vers le silence ; retour en 20 ms */
        d->fade += d->lost > 2 ? .35f : -4.f; d->fade = d->fade < 0 ? 0 : d->fade > 9 ? 9 : d->fade;
        for (int i = 0; i < 2 * NB; i++) y[i] = 12.f * y[i] - 5.f - d->fade;
        synth(d, y, y + NB, decode_f0(y + 2 * NB), pcm + t * HOP);
    }
}
static void decode_bits(claudec_decoder *d, const float *bits, int lost, float *pcm) {
    const net *n = &G.m[d->mode]; float h[2 * DH], x[LH];
    if (d->mode != CLAUDEC_LOW) {
        d->lost = lost ? d->lost + 1 : 0;
        dense_run(&n->di, bits, h); vsilu(h, DH);
        decode_core(d, n, h, pcm);
        return;
    }
    dense_run(&n->di, bits, x); vsilu(x, LH);
    gru_res(&n->dg4, d->g4, x); conv_res(&n->dc4, d->c4, x); gru_res(&n->dg5, d->g5, x);
    dense_run(&n->du2, x, h); vsilu(h, 2 * DH);
    for (int k = 0; k < 2; k++) {
        d->lost = lost ? d->lost + 1 : 0;                           /* compté par 40 ms */
        decode_core(d, n, h + k * DH, pcm + k * CLAUDEC_FRAME);
    }
}

int claudec_decode_float(claudec_decoder *d, const uint8_t *packet, int nbytes, float *pcm) {
    float b[NBITS] = {0};
    if (nbytes && !size_ok(d->mode, nbytes)) return -1;
    if (!packet) nbytes = 0;
    for (int i = 0; i < 8 * nbytes; i++) b[i] = packet[i >> 3] >> (7 - (i & 7)) & 1 ? 1.f : -1.f;
    decode_bits(d, b, nbytes == 0, pcm);
    return claudec_frame_samples(d->mode);
}
static void to_pcm16(const float *x, int16_t *y, int n) {
    for (int i = 0; i < n; i++) {
        float v = x[i] * 32768.f;
        y[i] = (int16_t)lrintf(v < -32768.f ? -32768.f : v > 32767.f ? 32767.f : v);
    }
}
int claudec_decode(claudec_decoder *d, const uint8_t *packet, int nbytes, int16_t *pcm) {
    float x[MAXF]; int r = claudec_decode_float(d, packet, nbytes, x);
    if (r > 0) to_pcm16(x, pcm, r);
    return r;
}
int claudec_decode_soft(claudec_decoder *d, const float *llr, int nbits, int16_t *pcm) {
    float b[NBITS] = {0}, x[MAXF]; int known = 0, frame = claudec_frame_samples(d->mode);
    if (nbits < 0 || nbits > (d->mode == CLAUDEC_LOW ? LBITS : NBITS)) return -1;
    for (int i = 0; i < nbits; i++) { b[i] = llr[i] == llr[i] ? tanhf(.5f * llr[i]) : 0.f; known |= fabsf(b[i]) > .05f; }
    decode_bits(d, b, !known, x);
    to_pcm16(x, pcm, frame);
    return frame;
}

/* ------------------------------------------------------------------ cycle de vie */
void claudec_encoder_reset(claudec_encoder *e) { claudec_mode m = e->mode; memset(e, 0, sizeof *e); e->mode = m; }
void claudec_decoder_reset(claudec_decoder *d) { claudec_mode m = d->mode; memset(d, 0, sizeof *d); d->mode = m; d->rng = 0x9E3779B9u; }
claudec_encoder *claudec_encoder_create_mode(claudec_mode mode) {
    claudec_encoder *e = init(mode) ? malloc(sizeof *e) : NULL;
    if (e) { e->mode = mode; claudec_encoder_reset(e); }
    return e;
}
claudec_decoder *claudec_decoder_create_mode(claudec_mode mode) {
    claudec_decoder *d = init(mode) ? malloc(sizeof *d) : NULL;
    if (d) { d->mode = mode; claudec_decoder_reset(d); }
    return d;
}
claudec_encoder *claudec_encoder_create(void) { return claudec_encoder_create_mode(CLAUDEC_NORMAL); }
claudec_decoder *claudec_decoder_create(void) { return claudec_decoder_create_mode(CLAUDEC_NORMAL); }
void claudec_encoder_destroy(claudec_encoder *e) { free(e); }
void claudec_decoder_destroy(claudec_decoder *d) { free(d); }
