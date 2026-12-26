/* Claudec - codec vocal neuronal à très bas débit pour la radio.  C99, sans dépendance.
 *
 * Audio : 16 kHz mono.  Un paquet = 40 ms = CLAUDEC_FRAME échantillons.
 * Débit = octets par paquet x 200 bit/s ; toute taille de 2 à 16 octets est valable (400 à 3200 bit/s).
 * Les bits sont rangés par importance : tronquer un paquet donne le paquet du débit inférieur.
 * Retard algorithmique total (encodeur + décodeur) : 80 ms.
 * Aucune allocation après la création ; un encodeur et un décodeur sont indépendants (un par fil au plus).
 */
#ifndef CLAUDEC_H
#define CLAUDEC_H
#include <stddef.h>
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif

#define CLAUDEC_RATE       16000
#define CLAUDEC_FRAME      640     /* échantillons par paquet (40 ms) */
#define CLAUDEC_MIN_BYTES  2       /*  400 bit/s */
#define CLAUDEC_MAX_BYTES  16      /* 3200 bit/s */
#define CLAUDEC_MAX_BITS   (8 * CLAUDEC_MAX_BYTES)
#define CLAUDEC_BITRATE(nbytes) ((nbytes) * 200)

typedef struct claudec_encoder claudec_encoder;
typedef struct claudec_decoder claudec_decoder;

/* NULL si la mémoire manque. */
claudec_encoder *claudec_encoder_create(void);
void claudec_encoder_reset(claudec_encoder *e);
void claudec_encoder_destroy(claudec_encoder *e);

claudec_decoder *claudec_decoder_create(void);
void claudec_decoder_reset(claudec_decoder *d);
void claudec_decoder_destroy(claudec_decoder *d);

/* Encode 40 ms. `nbytes` peut changer à chaque paquet. Renvoie nbytes, ou -1 si la taille est invalide. */
int claudec_encode(claudec_encoder *e, const int16_t pcm[CLAUDEC_FRAME], uint8_t *packet, int nbytes);

/* Décode 40 ms. packet == NULL ou nbytes == 0 : paquet perdu, le décodeur le masque.
 * Renvoie CLAUDEC_FRAME, ou -1 si la taille est invalide. */
int claudec_decode(claudec_decoder *d, const uint8_t *packet, int nbytes, int16_t pcm[CLAUDEC_FRAME]);

/* Décode à partir des décisions souples du modem : un rapport de vraisemblance logarithmique par bit,
 * llr = ln(P(bit=1)/P(bit=0)), 0 = effacement. nbits de 0 à CLAUDEC_MAX_BITS.
 * Ordre : bit 7 (poids fort) de l'octet 0 en premier. */
int claudec_decode_soft(claudec_decoder *d, const float *llr, int nbits, int16_t pcm[CLAUDEC_FRAME]);

/* Mêmes fonctions, audio en virgule flottante dans [-1, 1]. */
int claudec_encode_float(claudec_encoder *e, const float *pcm, uint8_t *packet, int nbytes);
int claudec_decode_float(claudec_decoder *d, const uint8_t *packet, int nbytes, float *pcm);

/* Identifiant du modèle : deux stations doivent avoir le même pour se comprendre. */
uint32_t claudec_model_id(void);

#ifdef __cplusplus
}
#endif
#endif
