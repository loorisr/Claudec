/* Tests autonomes : signal vocal de synthèse, aucune donnée externe. */
#include "claudec.h"
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static int fails = 0;
#define CHECK(c) do { if (!(c)) { printf("ECHEC %s:%d  %s\n", __FILE__, __LINE__, #c); fails++; } } while (0)

/* « voyelles » : impulsions à hauteur variable dans deux résonances, avec pauses */
static int FR = CLAUDEC_FRAME;                 /* trame du mode en cours */
static void voice(int16_t *pcm, long pos) {
    static double ph, a1, a2, b1, b2;
    if (pos == 0) ph = a1 = a2 = b1 = b2 = 0;
    for (int i = 0; i < FR; i++) {
        double t = (pos + i) / 16000., f0 = 130 + 30 * sin(2.1 * t), on = sin(2 * 3.14159 * 1.3 * t) > -.5;
        double e = 0; ph += f0 / 16000; if (ph >= 1) { ph -= 1; e = on; }
        double F1 = 500 + 200 * sin(3 * t), F2 = 1500 + 500 * cos(2 * t), r = .97;
        double y = e + 2 * r * cos(6.28318 * F1 / 16000) * a1 - r * r * a2; a2 = a1; a1 = y;
        double z = y + 2 * r * cos(6.28318 * F2 / 16000) * b1 - r * r * b2; b2 = b1; b1 = z;
        double v = z * 900; pcm[i] = (int16_t)(v > 32000 ? 32000 : v < -32000 ? -32000 : v);
    }
}
static double rms(const int16_t *x, int n) { double s = 0; for (int i = 0; i < n; i++) s += (double)x[i] * x[i]; return sqrt(s / n); }

/* Dix minutes de parole continue : l'état récurrent ne doit pas dériver, ni en niveau, ni dans ses choix. */
static void long_run(claudec_encoder *e, claudec_decoder *d, int nb) {
    int16_t in[CLAUDEC_LOW_FRAME], out[CLAUDEC_LOW_FRAME]; uint8_t p[8]; double ei = 0, eo = 0; long n = 9600000 / FR;
    for (long k = 0; k < n; k++) {
        voice(in, k * FR); claudec_encode(e, in, p, nb); claudec_decode(d, p, nb, out);
        if (k > n - 100) { ei += pow(rms(in, FR), 2); eo += pow(rms(out, FR), 2); }
    }
    printf("  apres 10 min : ecart de niveau %.1f dB\n", 10 * log10(eo / ei));
    CHECK(fabs(10 * log10(eo / ei)) < 6);
    /* mode lent, 20 s de plus : presque les mêmes bits qu'un codeur parti 10 s plus tôt (8 % de différents sans l'oubli de load_net) */
    if (FR != CLAUDEC_LOW_FRAME) return;
    claudec_encoder *neuf = claudec_encoder_create_mode(CLAUDEC_LOW); uint8_t q[8]; long bits = 0, diff = 0, m = 480000 / FR;
    CHECK(neuf); if (!neuf) return;
    for (long k = 0; k < m; k++) {
        voice(in, (n + k) * FR); claudec_encode(e, in, p, nb); claudec_encode(neuf, in, q, nb);
        if (k >= m / 3) for (int i = 0; i < 8 * nb; i++, bits++) diff += (p[i >> 3] ^ q[i >> 3]) >> (i & 7) & 1;
    }
    printf("  apres 10 min : %.1f %% de bits differents d'un codeur neuf\n", 100. * diff / bits);
    CHECK(diff * 100 < 3 * bits);
    claudec_encoder_destroy(neuf);
}

static void base(claudec_mode mode, int MIN, int MAX) {
    claudec_encoder *e = claudec_encoder_create_mode(mode), *e2 = claudec_encoder_create_mode(mode);
    claudec_decoder *d = claudec_decoder_create_mode(mode), *d2 = claudec_decoder_create_mode(mode);
    CHECK(e && e2 && d && d2); if (!e || !e2 || !d || !d2) return;
    int16_t in[CLAUDEC_LOW_FRAME], out[CLAUDEC_LOW_FRAME], o2[CLAUDEC_LOW_FRAME]; uint8_t p[16], q[16]; int S = 32000 / FR;    /* paquets en 2 s */

    /* 1. tailles invalides */
    voice(in, 0);
    CHECK(claudec_encode(e, in, p, MIN - 1) == -1); CHECK(claudec_encode(e, in, p, MAX + 1) == -1);
    CHECK(claudec_decode(d, p, MAX + 1, out) == -1); CHECK(claudec_decode(d, p, 1, out) == -1); CHECK(claudec_decode_soft(d, NULL, 8 * MAX + 1, out) == -1);

    /* 2. troncature : le paquet court est le préfixe du paquet long */
    claudec_encoder_reset(e);
    for (int k = 0; k < S; k++) { int nb = MIN + k % (MAX - MIN + 1); voice(in, (long)k * FR); claudec_encode(e, in, p, MAX); claudec_encode(e2, in, q, nb); CHECK(!memcmp(p, q, nb)); }

    /* 3. niveau conservé à chaque débit ; déterminisme après reset */
    for (int nb = mode == CLAUDEC_LOW ? MIN : 3; nb <= MAX; nb++) {
        double ei = 0, eo = 0;
        claudec_encoder_reset(e); claudec_decoder_reset(d); claudec_decoder_reset(d2);
        for (int k = 0; k < 2 * S; k++) {
            voice(in, (long)k * FR); claudec_encode(e, in, p, nb);
            CHECK(claudec_decode(d, p, nb, out) == FR); claudec_decode(d2, p, nb, o2); CHECK(!memcmp(out, o2, FR * sizeof *out));
            if (k > S / 5) { ei += pow(rms(in, FR), 2); eo += pow(rms(out, FR), 2); }
        }
        double db = 10 * log10(eo / ei);
        if (fabs(db) > 6) printf("  %d octets : ecart de niveau %.1f dB\n", nb, db);
        CHECK(fabs(db) < 6);
    }

    /* 4. décisions souples certaines = décisions fermes */
    int nb = MAX / 2 < MIN ? MAX : MAX / 2; if (mode == CLAUDEC_LOW) nb = 6;
    claudec_encoder_reset(e); claudec_decoder_reset(d); claudec_decoder_reset(d2);
    for (int k = 0; k < S; k++) {
        float llr[128]; int m = 0;
        voice(in, (long)k * FR); claudec_encode(e, in, p, nb);
        for (int i = 0; i < 8 * nb; i++) llr[i] = p[i >> 3] >> (7 - (i & 7)) & 1 ? 60.f : -60.f;
        claudec_decode(d, p, nb, out); claudec_decode_soft(d2, llr, 8 * nb, o2);
        for (int i = 0; i < FR; i++) if (abs(out[i] - o2[i]) > m) m = abs(out[i] - o2[i]);
        CHECK(m <= 1);
    }

    /* 5. perte totale : silence en moins d'une seconde, puis reprise */
    for (int k = 0; k < S / 2; k++) claudec_decode(d, NULL, 0, out);
    CHECK(rms(out, FR) < 30);
    double back = 0;
    for (int k = S; k < 2 * S; k++) { voice(in, (long)k * FR); claudec_encode(e, in, p, nb); claudec_decode(d, p, nb, out); if (rms(out, FR) > back) back = rms(out, FR); }
    CHECK(back > 500);

    /* 6. robustesse : entrées extrêmes et paquets aléatoires, 2 minutes ; jamais de NaN ni de blocage */
    static float fx[CLAUDEC_LOW_FRAME], fy[CLAUDEC_LOW_FRAME]; int bad = 0; srand(1);
    for (int k = 0; k < 60 * S; k++) {
        int kind = k / (2 * S) % 5; nb = MIN + rand() % (MAX - MIN + 1);
        for (int i = 0; i < FR; i++) fx[i] = kind == 0 ? 0 : kind == 1 ? (rand() & 1 ? 1.f : -1.f) : kind == 2 ? 1e30f * (rand() - RAND_MAX / 2) : kind == 3 ? NAN : (float)(rand() / (double)RAND_MAX - .5);
        claudec_encode_float(e, fx, p, nb);
        if (k % 3 == 0) for (int i = 0; i < 16; i++) p[i] = rand();
        claudec_decode_float(d, k % 17 ? p : NULL, nb, fy);
        for (int i = 0; i < FR; i++) if (!(fabsf(fy[i]) < 100)) bad++;
    }
    CHECK(bad == 0);
    claudec_encoder_destroy(e); claudec_encoder_destroy(e2); claudec_decoder_destroy(d); claudec_decoder_destroy(d2);
}

/* test_claudec [normal|lent] [long] */
int main(int argc, char **argv) {
    int low = argc > 1 && !strcmp(argv[1], "lent"); claudec_mode mode = low ? CLAUDEC_LOW : CLAUDEC_NORMAL;
    FR = claudec_frame_samples(mode); CHECK(FR == (low ? CLAUDEC_LOW_FRAME : CLAUDEC_FRAME));
    if (argc > 2) {
        claudec_encoder *e = claudec_encoder_create_mode(mode); claudec_decoder *d = claudec_decoder_create_mode(mode);
        CHECK(e && d); if (e && d) long_run(e, d, low ? 6 : 8);
        claudec_encoder_destroy(e); claudec_decoder_destroy(d);
    } else if (low) base(mode, CLAUDEC_LOW_MIN_BYTES, CLAUDEC_LOW_MAX_BYTES);
    else base(mode, CLAUDEC_MIN_BYTES, CLAUDEC_MAX_BYTES);
    printf(fails ? "%d echec(s)\n" : "tous les tests passent\n", fails);
    return fails != 0;
}
