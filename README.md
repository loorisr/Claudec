# Claudec

Codec vocal à très bas débit pour la radio amateur : **300 à 3200 bit/s**, en flux, sur un téléphone de milieu de gamme ou un PC.

- **Deux modes.** Le mode lent, de 300 à 700 bit/s, vise la meilleure compréhension avec peu de bits. Le mode normal, de 400 à 3200 bit/s, a un retard plus court.
- **Un débit variable.** Les bits d'un paquet sont rangés par importance : couper la fin du paquet donne le débit inférieur, et l'on peut changer de débit à chaque paquet.
- **Pensé pour les mauvaises liaisons.** Le décodeur accepte les décisions souples du modem, masque les paquets perdus et reprend une émission en cours de route.
- **Son large bande.** 8 kHz de bande audio restituée, au lieu de 4 kHz pour Codec2 ou AMBE.
- **Léger.** 1 à 1,3 ms de calcul par paquet de 40 ms sur un cœur de PC en mode normal, 2,4 ms par paquet de 80 ms en mode lent. C99, sans dépendance, modèles inclus dans la bibliothèque (4 et 8 Mo).
- **80 ms de retard** au total en mode normal, 150 ms en mode lent, codeur et décodeur compris.

## Résultats

### Sous 700 bit/s

Part de mots mal reconnus par une reconnaissance vocale, une par langue, sur LibriSpeech (anglais) et Multilingual LibriSpeech (français), avec des phrases jamais utilisées à l'entraînement. Intervalles, écarts, méthode et limites : [COMPARAISON.md](COMPARAISON.md).

| Codec | Débit | Anglais | Français | Anglais, 3 % de bits faux | Français, 3 % de bits faux | Retard | Paramètres |
|---|---:|---:|---:|---:|---:|---:|---:|
| Original | | 1,4 % | 4,9 % | | | | |
| **Claudec, mode lent** | 700 | 5,9 % | **24,1 %** | | | 150 ms | 7,7 M |
| **Claudec, mode lent** | 600 | 6,5 % | 24,7 % | **9,3 %** | **32,1 %** | 150 ms | 7,7 M |
| **Claudec, mode lent** | 500 | 8,6 % | 30,2 % | 12,7 % | 37,0 % | 150 ms | 7,7 M |
| **Claudec, mode lent** | 400 | 10,3 % | 35,1 % | | | 150 ms | 7,7 M |
| **Claudec, mode lent** | 300 | 19,9 % | 48,4 % | | | 150 ms | 7,7 M |
| ClariCodec | 300 | **4,2 %** | 30,0 % | 23,9 % | | 374 ms | 297 M |
| Codec2 500A | 500 | 10,0 % | 35,1 % | 23,2 % | 56,4 % | 180 ms | 0,6 M |
| Codec2 700C | 700 | 8,4 % | 37,5 % | 69,0 % | 81,9 % | 70 ms | |
| Claudec, mode normal | 600 | 11,0 % | 39,7 % | 17,3 % | 48,1 % | 80 ms | 4,2 M |
| Claudec, mode normal | 400 | 17,6 % | 53,4 % | | | 80 ms | 4,2 M |

- **Le mode lent devance Codec2 700C à débit égal**, dans les deux langues. Il devance Codec2 500A à débit égal en français ; en anglais l'écart n'est pas démontré.
- **À 300 bit/s, ClariCodec reste loin devant**, avec un réseau 40 fois plus gros.
- **Pour la phonie en HF, [RADE v2](https://github.com/drowe67/radae) fait nettement mieux** que tous ces codecs sur un canal radio simulé ([mesures](COMPARAISON.md#sur-lair-face-à-rade)). Il s'effondre pourtant quand l'écho dépasse environ 3 ms ; [`rade/`](rade/README.md) contient un décodeur réentraîné qui y résiste, sans changer l'émission.
- **En parole continue, le mode lent garde ce niveau** : 25,0 % en français à 600 bit/s sur près d'une demi-heure enchaînée. Les versions précédentes se dégradaient au bout de quelques dizaines de secondes ([détails](COMPARAISON.md#ce-que-ce-test-a-révélé-sur-claudec)).
- **Le mode lent joue un peu à domicile** : il a appris en partie sur le même genre d'enregistrements, avec d'autres locuteurs.

### Mode normal, de 400 à 3200 bit/s

Mesure plus ancienne, avec un autre juge : ne pas la comparer au tableau précédent. 50 phrases de test (24 en français, 26 en anglais), passées dans le binaire C, comparées à Codec2 1.2.0. Aucune n'a servi à l'entraînement ; les locuteurs de LibriTTS-R sont inédits, ceux de FLEURS-R peuvent être communs.

| Codec | Débit | Mots faux ↓ | avec 3 % de bits faux ↓ | ESTOI ↑ | PESQ-NB ↑ | PESQ-WB ↑ | DNSMOS ↑ |
|---|---:|---:|---:|---:|---:|---:|---:|
| Original | | 11 % | | 1,00 | 4,55 | 4,64 | 3,36 |
| **Claudec** | 400 | 60 % | | 0,69 | 1,94 | 1,44 | 3,24 |
| **Claudec** | 600 | 54 % | 60 % | 0,73 | 2,08 | 1,54 | 3,21 |
| Codec2 700C | 700 | 61 % | 93 % | 0,63 | 1,93 | 1,32 | 2,76 |
| **Claudec** | 800 | 47 % | | 0,74 | 2,21 | 1,64 | 3,25 |
| Codec2 1300 | 1300 | 40 % | 69 % | 0,66 | 2,00 | 1,32 | 2,87 |
| **Claudec** | 1600 | 38 % | 42 % | 0,77 | 2,37 | 1,74 | 3,23 |
| **Claudec** | 3200 | 37 % | | 0,77 | 2,39 | 1,77 | 3,22 |
| Codec2 3200 | 3200 | 19 % | | 0,78 | 2,66 | 1,51 | 2,90 |

« Mots faux » : erreurs de la reconnaissance vocale Whisper small, plafonnées à 100 % par phrase, car Whisper part en boucle sur certaines phrases dégradées et compte alors des dizaines de mots en trop. L'incertitude est d'environ ± 9 points par valeur ; les écarts entre codecs, mesurés sur les mêmes phrases, sont plus précis (± 5). Ces chiffres servent à comparer les codecs entre eux ; aucun test d'écoute humaine n'a été fait.

Ce qu'il faut en retenir :

- **Sous 700 bit/s, préférer le mode lent.** À 600 bit/s le mode normal devance ici Codec2 700C de 7 points, mais une reconnaissance vocale plus fiable ne confirme pas cette avance.
- **Il encaisse les erreurs.** Avec 3 % de bits faux et sans code correcteur, il perd 3 à 6 points ; Codec2 en perd environ 30.
- **Au-delà de 1600 bit/s il plafonne.** Codec2 3200 reste nettement plus intelligible sur une liaison propre. Mieux vaut alors envoyer 1600 bit/s et consacrer le reste à un code correcteur.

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

### Mode lent

De 300 à 700 bit/s, par paquets de 80 ms, avec `-l` des deux côtés :

```sh
build/claudec enc -l -b 600 < voix.s16 > voix.cldl
build/claudec dec -l -b 600 < voix.cldl > sortie.s16
```

À débit égal, il se fait mieux comprendre que le mode normal, au prix de 150 ms de retard au lieu de 80 ([mesures](#sous-700-bits)). En C : `claudec_encoder_create_mode(CLAUDEC_LOW)` et `claudec_decoder_create_mode(CLAUDEC_LOW)`.

Le modèle est `4f61f839`. Il ne décode pas les paquets du modèle provisoire `c878ed87`, qui l'a précédé dans ce dépôt.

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
| 2 | 400 bit/s | plutôt le mode lent, sauf si le retard compte plus que la compréhension |
| 3 | 600 bit/s | idem |
| 6 | 1200 bit/s | HF courante |
| 8 | 1600 bit/s | bon compromis ; laisse la moitié d'une trame M17 pour des données ou un code correcteur |
| 16 | 3200 bit/s | charge utile complète d'une trame M17 (128 bits toutes les 40 ms), pour un gain minime sur 1600 |

Claudec est un codec : le modem, la synchronisation et le code correcteur restent à votre charge.

En mode lent, 600 bit/s (6 octets toutes les 80 ms) est le bon réglage : 700 n'apporte presque rien, 300 perd beaucoup de mots.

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

Explications pas à pas, choix des juges et tous les scripts : [TUTORIEL.md](TUTORIEL.md). Suite envisagée : [PISTES.md](PISTES.md).

```sh
pip install torch numpy scipy numba soundfile praat-parselmouth pyarrow
python train/prepare.py archives/ corpus/                                   # FLEURS-R et LibriTTS-R
python train/train.py corpus/ a.pt --minutes 50 --lr 1.2e-3                 # 4 cœurs suffisent
python train/train.py corpus/ b.pt --resume a.pt --adv --minutes 70 --lr 5e-4 -B 16
python train/train.py corpus/ c.pt --resume b.pt --adv --minutes 45 --lr 4e-4 -B 16
python train/export.py c.pt model/claudec.bin && sh web/build.sh
python train/bench.py build/claudec phrases/ sorties/                       # puis metrics.py et wer.py
```

Le modèle fourni a été obtenu en quatre reprises d'environ 2 h au total, pendant lesquelles la fonction de coût a été ajustée ; la recette ci-dessus en est l'équivalent simplifié et donnera un modèle proche, pas identique.

Corpus : [LibriTTS-R](https://www.openslr.org/141/) (anglais) et [FLEURS-R](https://huggingface.co/datasets/google/fleurs-r) (français, allemand, espagnol, italien, portugais, polonais, néerlandais, russe, arabe, japonais, chinois), tous deux sous CC BY 4.0.

## Limites connues

- **Entraînement court** : environ 2 h sur un processeur à 4 cœurs. Les consonnes manquent de netteté, d'où le plafond au-delà de 1600 bit/s. C'est la première piste d'amélioration, sans toucher au code.
- **Bruit fort à l'entrée** : avec un bruit rose à 10 dB sous la voix, 84 % de mots faux à 600 bit/s (93 % pour Codec2 700C, 26 % sans codec). Parler près du micro.
- **Non essayé sur un vrai téléphone ni sur l'air.** La charge est mesurée sur PC, le code ARM vérifié sous émulateur. La page de démonstration affiche la charge réelle de votre appareil.
- **Parole uniquement** : ni musique, ni télégraphie, ni modes numériques.
- **Changer de modèle change le format** : `claudec_model_id()` sert à s'en apercevoir.
