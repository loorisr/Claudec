/* claudec enc|dec|sim : codage en flux sur l'entrée et la sortie standard.  PCM 16 bits petit-boutiste mono. */
#include "claudec.h"
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#endif
#include <time.h>

/* Conversion de fréquence 8 / 16 / 48 kHz : montée ou descente entière, FIR à sinus cardinal fenêtré. */
#define TAPS 96
typedef struct { int up, down; float h[TAPS * 3 + 1], x[2 * TAPS + 48 * 80 + 8]; int len, hist; } resampler;

static void rs_init(resampler *r, int up, int down) {
    int f = up > down ? up : down; r->up = up; r->down = down; r->len = f == 1 ? 1 : 32 * f; r->hist = up > 1 ? r->len / up : r->len;
    double c = 0.92 / f, sum = 0;
    for (int i = 0; i < r->len; i++) {
        double t = i - (r->len - 1) / 2.0, w = .5 + .5 * cos(3.14159265358979 * t / (r->len / 2.0));
        r->h[i] = (float)((fabs(t) < 1e-9 ? c : sin(3.14159265358979 * c * t) / (3.14159265358979 * t)) * w); sum += r->h[i];
    }
    for (int i = 0; i < r->len; i++) r->h[i] *= (float)(up / sum);
    memset(r->x, 0, sizeof r->x);
}
static int rs_run(resampler *r, const float *in, int n, float *out) {
    int m = 0;
    if (r->len == 1) { memcpy(out, in, n * sizeof *in); return n; }
    memcpy(r->x + r->hist, in, n * sizeof *in);
    if (r->up > 1) {
        for (int i = 0; i < n; i++) for (int p = 0; p < r->up; p++) {
            float a = 0; for (int k = 0; k * r->up + p < r->len; k++) a += r->h[k * r->up + p] * r->x[r->hist + i - k];
            out[m++] = a;
        }
    } else for (int i = 0; i < n; i += r->down) {
        float a = 0; for (int k = 0; k < r->len; k++) a += r->h[k] * r->x[r->hist + i - k];
        out[m++] = a;
    }
    memmove(r->x, r->x + n, r->hist * sizeof(float));
    return m;
}

static int usage(void) {
    fputs("claudec enc [-b debit] [-r freq]          < audio.s16   > paquets\n"
          "claudec dec [-b debit] [-r freq]          < paquets     > audio.s16\n"
          "claudec sim [-b debit] [-r freq] [options]< audio.s16   > audio.s16   (codeur + canal + decodeur)\n"
          "  -b debit   400 a 3200 bit/s par pas de 200 (defaut 1600) ; un paquet = debit/200 octets = 40 ms\n"
          "  -l         mode lent : 300 a 700 bit/s par pas de 100 (defaut 600) ; un paquet = debit/100 octets = 80 ms ; experimental\n"
          "  -r freq    8000, 16000 (defaut) ou 48000 Hz\n"
          "  -e taux    sim : taux d'erreur binaire (decisions fermes), ex. 0.02\n"
          "  -s ebn0    sim : canal gaussien BPSK a Eb/N0 donne en dB, decisions souples\n"
          "  -p taux    sim : taux de paquets perdus, ex. 0.05\n"
          "  -t         affiche la charge processeur\n", stderr);
    return 2;
}
static double rnd(void) { return (rand() + .5) / (RAND_MAX + 1.); }
static double gauss(void) { return sqrt(-2 * log(rnd())) * cos(6.283185307179586 * rnd()); }

int main(int argc, char **argv) {
    int rate = 16000, br = 0, timing = 0, low = 0; double ber = 0, plr = 0, ebn0 = 1e9;
    if (argc < 2) return usage();
    int mode = !strcmp(argv[1], "enc") ? 1 : !strcmp(argv[1], "dec") ? 2 : !strcmp(argv[1], "sim") ? 3 : 0;
    if (!mode) return usage();
    for (int i = 2; i < argc; i++) {
        if (!strcmp(argv[i], "-t")) { timing = 1; continue; }
        if (!strcmp(argv[i], "-l")) { low = 1; continue; }
        if (i + 1 >= argc || argv[i][0] != '-') return usage();
        const char *v = argv[++i];
        switch (argv[i-1][1]) {
            case 'b': br = atoi(v); break;    case 'r': rate = atoi(v); break;
            case 'e': ber = atof(v); break;   case 'p': plr = atof(v); break;
            case 's': ebn0 = atof(v); break;  default: return usage();
        }
    }
    if (!br) br = low ? 600 : 1600;
    int step = low ? 100 : 200, nb = br / step;
    if (br % step || nb < (low ? CLAUDEC_LOW_MIN_BYTES : CLAUDEC_MIN_BYTES) || nb > (low ? CLAUDEC_LOW_MAX_BYTES : CLAUDEC_MAX_BYTES) || (rate != 8000 && rate != 16000 && rate != 48000)) return usage();
#ifdef _WIN32
    _setmode(_fileno(stdin), _O_BINARY); _setmode(_fileno(stdout), _O_BINARY);
#endif
    claudec_mode cm = low ? CLAUDEC_LOW : CLAUDEC_NORMAL; int frame = claudec_frame_samples(cm);
    claudec_encoder *e = claudec_encoder_create_mode(cm); claudec_decoder *d = claudec_decoder_create_mode(cm);
    if (!e || !d) { fputs(low ? "claudec : mode lent absent de ce programme (model/claudec_low.bin manquait a la compilation)\n" : "claudec : modele illisible ou memoire insuffisante\n", stderr); return 1; }
    static resampler ri, ro;
    rs_init(&ri, rate == 8000 ? 2 : 1, rate == 48000 ? 3 : 1); rs_init(&ro, rate == 48000 ? 3 : 1, rate == 8000 ? 2 : 1);
    int ns = rate / 1000 * (frame / 16); static int16_t s[3840]; static float x[3840], y[3840]; uint8_t pk[CLAUDEC_MAX_BYTES]; long frames = 0; clock_t cpu = 0;
    for (;;) {
        int n;
        if (mode == 2) { if (fread(pk, 1, nb, stdin) != (size_t)nb) break; }
        else {
            uint8_t raw[7680];
            if ((n = (int)fread(raw, 2, ns, stdin)) == 0) break;
            memset(raw + 2 * n, 0, 2 * (ns - n));
            for (int i = 0; i < ns; i++) x[i] = (int16_t)(raw[2*i] | raw[2*i+1] << 8) / 32768.f;
            rs_run(&ri, x, ns, y);
            clock_t c = clock(); claudec_encode_float(e, y, pk, nb); cpu += clock() - c;
        }
        if (mode == 1) { fwrite(pk, 1, nb, stdout); fflush(stdout); frames++; continue; }
        clock_t c = clock();
        if (mode == 3 && rnd() < plr) claudec_decode_float(d, NULL, 0, y);
        else if (mode == 3 && ebn0 < 1e8) {
            float llr[CLAUDEC_MAX_BITS]; double sg = sqrt(.5 * pow(10, -ebn0 / 10));
            for (int i = 0; i < 8 * nb; i++) llr[i] = (float)(2 * ((pk[i >> 3] >> (7 - (i & 7)) & 1 ? 1 : -1) + sg * gauss()) / (sg * sg));
            claudec_decode_soft(d, llr, 8 * nb, s);
            for (int i = 0; i < frame; i++) y[i] = s[i] / 32768.f;
        } else {
            for (int i = 0; mode == 3 && i < 8 * nb; i++) if (rnd() < ber) pk[i >> 3] ^= 0x80 >> (i & 7);
            claudec_decode_float(d, pk, nb, y);
        }
        cpu += clock() - c; frames++;
        n = rs_run(&ro, y, frame, x);
        uint8_t raw[7680];
        for (int i = 0; i < n; i++) {
            float v = x[i] * 32768.f; int q = (int)lrintf(v < -32768.f ? -32768.f : v > 32767.f ? 32767.f : v);
            raw[2*i] = q & 255; raw[2*i+1] = q >> 8 & 255;
        }
        fwrite(raw, 2, n, stdout); fflush(stdout);
    }
    if (timing && frames) fprintf(stderr, "%ld paquets, %.3f ms de calcul par paquet de %d ms (%.2f %% d'un coeur)\n",
        frames, 1e3 * cpu / CLOCKS_PER_SEC / frames, frame / 16, 1e2 * cpu / CLOCKS_PER_SEC / frames / (frame / 16e3));
    claudec_encoder_destroy(e); claudec_decoder_destroy(d);
    return 0;
}
