/* Claudec - codec vocal neuronal à très bas débit pour la radio.  C99, sans dépendance.
 *
 * Audio : 16 kHz mono.  Deux modes, incompatibles entre eux :
 *   CLAUDEC_NORMAL : paquets de 40 ms, 2 à 16 octets (400 à 3200 bit/s), retard total 80 ms ;
 *   CLAUDEC_LOW    : paquets de 80 ms, 3 à 7 octets (300 à 700 bit/s), retard total 150 ms, mieux compris sous 700 bit/s ; absent sans model/claudec_low.bin.
 * Les bits sont rangés par importance : tronquer un paquet donne le paquet du débit inférieur.
 * Aucune allocation après la création ; un encodeur et un décodeur sont indépendants (un par fil au plus).
 * Créer le premier encodeur ou décodeur de chaque mode depuis un seul fil.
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

#define CLAUDEC_LOW_FRAME      1280  /* mode lent : échantillons par paquet (80 ms) */
#define CLAUDEC_LOW_MIN_BYTES  3     /* 300 bit/s */
#define CLAUDEC_LOW_MAX_BYTES  7     /* 700 bit/s */
#define CLAUDEC_LOW_BITRATE(nbytes) ((nbytes) * 100)

typedef enum { CLAUDEC_NORMAL = 0, CLAUDEC_LOW = 1 } claudec_mode;

typedef struct claudec_encoder claudec_encoder;
typedef struct claudec_decoder claudec_decoder;

/* NULL si la mémoire manque ou si le modèle du mode n'est pas inclus.  Sans mode : CLAUDEC_NORMAL. */
claudec_encoder *claudec_encoder_create(void);
claudec_encoder *claudec_encoder_create_mode(claudec_mode mode);
void claudec_encoder_reset(claudec_encoder *e);
void claudec_encoder_destroy(claudec_encoder *e);

claudec_decoder *claudec_decoder_create(void);
claudec_decoder *claudec_decoder_create_mode(claudec_mode mode);
void claudec_decoder_reset(claudec_decoder *d);
void claudec_decoder_destroy(claudec_decoder *d);

/* Échantillons par paquet : CLAUDEC_FRAME ou CLAUDEC_LOW_FRAME.  C'est la taille de tous les tableaux `pcm`. */
int claudec_frame_samples(claudec_mode mode);

/* Encode un paquet. `nbytes` peut changer à chaque paquet. Renvoie nbytes, ou -1 si la taille est invalide. */
int claudec_encode(claudec_encoder *e, const int16_t *pcm, uint8_t *packet, int nbytes);

/* Décode un paquet. packet == NULL ou nbytes == 0 : paquet perdu, le décodeur le masque.
 * Renvoie le nombre d'échantillons, ou -1 si la taille est invalide. */
int claudec_decode(claudec_decoder *d, const uint8_t *packet, int nbytes, int16_t *pcm);

/* Décode à partir des décisions souples du modem : un rapport de vraisemblance logarithmique par bit,
 * llr = ln(P(bit=1)/P(bit=0)), 0 = effacement. nbits de 0 à CLAUDEC_MAX_BITS (56 en mode lent).
 * Ordre : bit 7 (poids fort) de l'octet 0 en premier. */
int claudec_decode_soft(claudec_decoder *d, const float *llr, int nbits, int16_t *pcm);

/* Mêmes fonctions, audio en virgule flottante dans [-1, 1]. */
int claudec_encode_float(claudec_encoder *e, const float *pcm, uint8_t *packet, int nbytes);
int claudec_decode_float(claudec_decoder *d, const uint8_t *packet, int nbytes, float *pcm);

/* Identifiant du modèle : deux stations doivent avoir le même pour se comprendre. */
uint32_t claudec_model_id(void);
uint32_t claudec_model_id_mode(claudec_mode mode);

#ifdef __cplusplus
}
#endif
#endif
