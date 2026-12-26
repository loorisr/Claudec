/* Tests autonomes : signal vocal de synthèse, aucune donnée externe. */
#include "claudec.h"
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static int fails = 0;
#define CHECK(c) do { if (!(c)) { printf("ECHEC %s:%d  %s\n", __FILE__, __LINE__, #c); fails++; } } while (0)

/* « voyelles » : impulsions à hauteur variable dans deux résonances, avec pauses */
static void voice(int16_t *pcm, long pos) {
    static double ph, a1, a2, b1, b2;
    if (pos == 0) ph = a1 = a2 = b1 = b2 = 0;
    for (int i = 0; i < CLAUDEC_FRAME; i++) {
        double t = (pos + i) / 16000., f0 = 130 + 30 * sin(2.1 * t), on = sin(2 * 3.14159 * 1.3 * t) > -.5;
        double e = 0; ph += f0 / 16000; if (ph >= 1) { ph -= 1; e = on; }
        double F1 = 500 + 200 * sin(3 * t), F2 = 1500 + 500 * cos(2 * t), r = .97;
        double y = e + 2 * r * cos(6.28318 * F1 / 16000) * a1 - r * r * a2; a2 = a1; a1 = y;
        double z = y + 2 * r * cos(6.28318 * F2 / 16000) * b1 - r * r * b2; b2 = b1; b1 = z;
        double v = z * 900; pcm[i] = (int16_t)(v > 32000 ? 32000 : v < -32000 ? -32000 : v);
    }
}
static double rms(const int16_t *x, int n) { double s = 0; for (int i = 0; i < n; i++) s += (double)x[i] * x[i]; return sqrt(s / n); }

/* Dix minutes de parole continue : l'état récurrent ne doit pas dériver. */
static void long_run(claudec_encoder *e, claudec_decoder *d) {
    int16_t in[CLAUDEC_FRAME], out[CLAUDEC_FRAME]; uint8_t p[8]; double ei = 0, eo = 0;
    for (long k = 0; k < 15000; k++) {
        voice(in, k * 640L); claudec_encode(e, in, p, 8); claudec_decode(d, p, 8, out);
        if (k > 14900) { ei += pow(rms(in, 640), 2); eo += pow(rms(out, 640), 2); }
    }
    printf("  apres 10 min : ecart de niveau %.1f dB\n", 10 * log10(eo / ei));
    CHECK(fabs(10 * log10(eo / ei)) < 6);
}

int main(int argc, char **argv) {
    claudec_encoder *e = claudec_encoder_create(); claudec_decoder *d = claudec_decoder_create(), *d2 = claudec_decoder_create();
    CHECK(e && d && d2); if (!e || !d || !d2) return 1;
    if (argc > 1 && !strcmp(argv[1], "long")) { long_run(e, d); printf(fails ? "echec\n" : "test long : ok\n"); return fails != 0; }
    int16_t in[CLAUDEC_FRAME], out[CLAUDEC_FRAME], o2[CLAUDEC_FRAME]; uint8_t p[16], q[16];

    /* 1. tailles invalides */
    voice(in, 0);
    CHECK(claudec_encode(e, in, p, 1) == -1); CHECK(claudec_encode(e, in, p, 17) == -1);
    CHECK(claudec_decode(d, p, 17, out) == -1); CHECK(claudec_decode(d, p, 1, out) == -1); CHECK(claudec_decode_soft(d, NULL, 129, out) == -1);

    /* 2. troncature : le paquet court est le préfixe du paquet long */
    claudec_encoder *e2 = claudec_encoder_create();
    claudec_encoder_reset(e);
    for (int k = 0; k < 50; k++) { voice(in, k * 640L); claudec_encode(e, in, p, 16); claudec_encode(e2, in, q, 2 + k % 15); CHECK(!memcmp(p, q, 2 + k % 15)); }

    /* 3. niveau conservé à chaque débit ; déterminisme après reset */
    for (int nb = 3; nb <= 16; nb++) {
        double ei = 0, eo = 0;
        claudec_encoder_reset(e); claudec_decoder_reset(d); claudec_decoder_reset(d2);
        for (int k = 0; k < 100; k++) {
            voice(in, k * 640L); claudec_encode(e, in, p, nb);
            CHECK(claudec_decode(d, p, nb, out) == CLAUDEC_FRAME); claudec_decode(d2, p, nb, o2); CHECK(!memcmp(out, o2, sizeof out));
            if (k > 10) { ei += pow(rms(in, 640), 2); eo += pow(rms(out, 640), 2); }
        }
        double db = 10 * log10(eo / ei);
        if (fabs(db) > 6) printf("  %d bit/s : ecart de niveau %.1f dB\n", CLAUDEC_BITRATE(nb), db);
        CHECK(fabs(db) < 6);
    }

    /* 4. décisions souples certaines = décisions fermes */
    claudec_encoder_reset(e); claudec_decoder_reset(d); claudec_decoder_reset(d2);
    for (int k = 0; k < 50; k++) {
        float llr[64]; int m = 0;
        voice(in, k * 640L); claudec_encode(e, in, p, 8);
        for (int i = 0; i < 64; i++) llr[i] = p[i >> 3] >> (7 - (i & 7)) & 1 ? 60.f : -60.f;
        claudec_decode(d, p, 8, out); claudec_decode_soft(d2, llr, 64, o2);
        for (int i = 0; i < 640; i++) if (abs(out[i] - o2[i]) > m) m = abs(out[i] - o2[i]);
        CHECK(m <= 1);
    }

    /* 5. perte totale : silence en moins de 0,5 s, puis reprise */
    for (int k = 0; k < 25; k++) claudec_decode(d, NULL, 0, out);
    CHECK(rms(out, 640) < 30);
    double back = 0;
    for (int k = 50; k < 80; k++) { voice(in, k * 640L); claudec_encode(e, in, p, 8); claudec_decode(d, p, 8, out); if (rms(out, 640) > back) back = rms(out, 640); }
    CHECK(back > 500);

    /* 6. robustesse : entrées extrêmes et paquets aléatoires, 2 minutes ; jamais de NaN ni de blocage */
    float fx[CLAUDEC_FRAME], fy[CLAUDEC_FRAME]; int bad = 0; srand(1);
    for (int k = 0; k < 3000; k++) {
        int kind = k / 100 % 5, nb = 2 + rand() % 15;
        for (int i = 0; i < 640; i++) fx[i] = kind == 0 ? 0 : kind == 1 ? (rand() & 1 ? 1.f : -1.f) : kind == 2 ? 1e30f * (rand() - RAND_MAX / 2) : kind == 3 ? NAN : (float)(rand() / (double)RAND_MAX - .5);
        claudec_encode_float(e, fx, p, nb);
        if (k % 3 == 0) for (int i = 0; i < 16; i++) p[i] = rand();
        claudec_decode_float(d, k % 17 ? p : NULL, nb, fy);
        for (int i = 0; i < 640; i++) if (!(fabsf(fy[i]) < 100)) bad++;
    }
    CHECK(bad == 0);

    claudec_encoder_destroy(e); claudec_encoder_destroy(e2); claudec_decoder_destroy(d); claudec_decoder_destroy(d2);
    printf(fails ? "%d echec(s)\n" : "tous les tests passent\n", fails);
    return fails != 0;
}
