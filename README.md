# Claudec

Codec vocal à très bas débit pour la radio amateur : **400 à 3200 bit/s**, en flux, sur un téléphone de milieu de gamme ou un PC.

- **Un seul modèle, tous les débits.** Les bits d'un paquet sont rangés par importance : couper la fin du paquet donne le débit inférieur, et l'on peut changer de débit à chaque paquet.
- **Pensé pour les mauvaises liaisons.** Le décodeur accepte les décisions souples du modem, masque les paquets perdus et reprend une émission en cours de route.
- **Son large bande.** 8 kHz de bande audio restituée, au lieu de 4 kHz pour Codec2 ou AMBE.
- **Léger.** Environ 1 ms de calcul par paquet de 40 ms sur un cœur de PC. C99, sans dépendance, modèle de 4 Mo inclus dans la bibliothèque.
- **80 ms de retard** au total, codeur et décodeur compris.

<!--RESULTATS-->

## Essayer

**Sur téléphone ou PC, sans rien installer** : ouvrir [`web/claudec.html`](web/claudec.html) dans un navigateur. La page contient tout (codec, modèle, échantillons) et fonctionne hors ligne. On y règle le débit, les erreurs et les pertes pendant l'écoute, et elle affiche la charge de calcul de l'appareil. Pour le micro, le navigateur d'un téléphone exige que la page soit servie en `https` ou depuis `localhost`.

**En ligne de commande** :

```sh
cmake -S . -B build && cmake --build build -j && ctest --test-dir build

# coder puis décoder un fichier (PCM 16 bits mono)
ffmpeg -i voix.wav -ar 16000 -ac 1 -f s16le - | build/claudec enc -b 1600 > voix.cldc
build/claudec dec -b 1600 < voix.cldc | ffmpeg -f s16le -ar 16000 -ac 1 -i - sortie.wav

# en direct, du micro au réseau
arecord -q -t raw -f S16_LE -r 16000 | build/claudec enc -b 1600 | nc -u station.exemple 4000
nc -u -l 4000 | build/claudec dec -b 1600 | aplay -q -t raw -f S16_LE -r 16000

# simuler une liaison : Eb/N0 de 2 dB, 5 % de paquets perdus
build/claudec sim -b 1600 -s 2 -p 0.05 < voix.s16 > recu.s16
```

`-r 8000` ou `-r 48000` convertit pour les cartes son et interfaces de poste.

## Intégrer

```c
#include "claudec.h"

claudec_encoder *enc = claudec_encoder_create();
claudec_decoder *dec = claudec_decoder_create();
int16_t pcm[CLAUDEC_FRAME];               /* 640 échantillons : 40 ms à 16 kHz */
uint8_t paquet[8];                        /* 8 octets / 40 ms = 1600 bit/s */

claudec_encode(enc, pcm, paquet, 8);
claudec_decode(dec, paquet, 8, pcm);      /* paquet reçu */
claudec_decode(dec, NULL, 0, pcm);        /* paquet perdu */
claudec_decode_soft(dec, llr, 64, pcm);   /* décisions souples du modem */
```

- **Android** : `add_subdirectory(claudec)` dans le `CMakeLists.txt` du NDK. Le code a été vérifié en ARM 64 bits, avec des paquets identiques à ceux du PC.
- **iOS, Windows** : le même CMake ; aucun appel système.
- **Web, Node** : [`web/claudec.js`](web/claudec.js), à construire avec `sh web/build.sh`.

### Sur l'air

| Octets par paquet | Débit | Usage |
|---:|---:|---|
| 3 | 600 bit/s | HF difficile, liaisons très faibles |
| 6 | 1200 bit/s | HF courante |
| 8 | 1600 bit/s | bon compromis ; laisse la moitié d'une trame M17 pour des données ou un code correcteur |
| 12 | 2400 bit/s | VHF/UHF, équivalent en débit à l'AMBE du DMR |
| 16 | 3200 bit/s | exactement la charge utile d'une trame M17 (128 bits toutes les 40 ms) |

Claudec est un codec : le modem, la synchronisation et le code correcteur restent à votre charge.

- **Protection inégale** : protéger d'abord les premiers octets, ce sont les plus importants.
- **Décisions souples** : passer `llr = ln(P(1)/P(0))` pour chaque bit, 0 pour un bit effacé. L'ordre commence par le poids fort de l'octet 0.
- **Compatibilité** : deux stations doivent avoir le même `claudec_model_id()`. À vérifier à l'établissement de la liaison.
- **Réglementation** : ce n'est pas du chiffrement. Le format et le modèle sont publics, tout le monde peut décoder.

## Comment ça marche

```
micro 16 kHz ─► 40 bandes + autocorrélation ─► réseau récurrent ─► 128 signes ─► paquet (les 8·n premiers)
                      toutes les 10 ms           25 fois/s          ±1

paquet ─► bits souples dans [-1, 1] ─► réseau récurrent ─► enveloppes « voisé » et « bruit », hauteur ─► synthèse
          0 = inconnu ou perdu           25 puis 100 fois/s      toutes les 10 ms
```

1. **Analyse.** Énergie dans 40 bandes et autocorrélation sur 96 retards, qui porte la hauteur de la voix.
2. **Codage.** Un réseau de 1,9 M de paramètres produit 128 nombres par paquet, dont on ne transmet que le signe. À l'entraînement, on coupe au hasard la fin des paquets : le réseau apprend à ranger l'essentiel au début.
3. **Canal.** L'entraînement subit aussi des bits faux, des bits souples bruités, des paquets perdus et des prises en cours d'émission. Un bit inconnu vaut 0 : débit réduit, effacement et perte sont le même mécanisme.
4. **Synthèse.** Un réseau de 2,2 M de paramètres pilote un synthétiseur classique : impulsions à la hauteur de la voix et bruit, chacun passé dans un filtre à phase minimale. Le réseau ne calcule jamais d'échantillons, d'où la légèreté.

L'entrée d'entraînement est bruitée (souffle, secteur, porteuses, brouhaha) mais la cible est propre : le codec atténue donc aussi le bruit de la station.

[`train/model.py`](train/model.py) est la référence ; [`src/claudec.c`](src/claudec.c) en est la transcription, vérifiée par `train/check_c.py`.

## Réentraîner

```sh
pip install torch numpy scipy numba soundfile praat-parselmouth pyarrow
python train/prepare.py archives/ corpus/                                   # FLEURS-R et LibriTTS-R
python train/train.py corpus/ a.pt --minutes 50 --lr 1.2e-3                 # 4 cœurs suffisent
python train/train.py corpus/ b.pt --resume a.pt --adv --minutes 70 --lr 5e-4 -B 16
python train/export.py b.pt model/claudec.bin && sh web/build.sh
```

Corpus : [LibriTTS-R](https://www.openslr.org/141/) (anglais) et [FLEURS-R](https://huggingface.co/datasets/google/fleurs-r) (français, allemand, espagnol, italien, portugais, polonais, néerlandais, russe, arabe, japonais, chinois), tous deux sous CC BY 4.0.

<!--LIMITES-->
