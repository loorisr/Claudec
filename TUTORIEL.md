# Tutoriel : l'algorithme et les juges

Ce document explique comment Claudec transforme la voix en quelques dizaines de bits par paquet, comment on l'entraîne, et comment on mesure s'il se fait comprendre. Aucune connaissance des réseaux de neurones n'est nécessaire pour les parties 1 et 2.

1. [L'idée](#1-lidée)
2. [L'algorithme, étape par étape](#2-lalgorithme-étape-par-étape)
3. [Entraîner le réseau](#3-entraîner-le-réseau)
4. [Les juges](#4-les-juges)
5. [Refaire l'entraînement et les mesures](#5-refaire-lentraînement-et-les-mesures)
6. [Les pièges rencontrés](#6-les-pièges-rencontrés)
7. [Tous les scripts](#7-tous-les-scripts)

## 1. L'idée

À 600 bit/s, on ne peut pas transmettre le son lui-même : il n'y aurait qu'un seul bit pour vingt-sept échantillons. On transmet donc une **description** de la voix, et le récepteur en fabrique une nouvelle qui y ressemble. Codec2 fait la même chose avec des règles écrites à la main. Dans Claudec, un petit réseau de neurones apprend seul quelle description envoyer, à partir de dizaines d'heures de parole.

Trois principes guident tout le reste :

- **Le réseau ne calcule jamais d'échantillons sonores.** Il pilote un synthétiseur classique et peu coûteux. C'est ce qui permet de tourner sur un téléphone.
- **Un bit inconnu vaut 0.** Débit réduit, bit effacé et paquet perdu sont le même mécanisme, et le réseau s'y entraîne.
- **On optimise ce qu'on veut vraiment.** Pour la radio, c'est être compris, pas avoir un beau spectre. D'où les juges de la partie 4.

## 2. L'algorithme, étape par étape

```
 micro 16 kHz
   │  toutes les 10 ms
   ▼
 A. analyse ──► 40 énergies de bande + 96 valeurs d'autocorrélation
   │
   ▼
 B. codeur (réseau récurrent) ──► des nombres entre -1 et 1, un paquet toutes les 40 ou 80 ms
   │  on ne garde que le signe
   ▼
 C. bits ──► modem, canal ──► bits reçus, entre -1 et 1 (0 = inconnu)
   │
   ▼
 D. décodeur (réseau récurrent) ──► toutes les 10 ms : hauteur, enveloppe « voisée », enveloppe « bruit »
   │
   ▼
 E. synthèse ──► haut-parleur
```

**A. Analyse.** Toutes les 10 ms, on mesure l'énergie de la voix dans 40 bandes de fréquence, serrées dans le grave et larges dans l'aigu, comme l'oreille. On ajoute l'autocorrélation du signal sur 96 retards, de 2 à 17 ms : elle présente un pic à la période de vibration des cordes vocales, donc elle porte la hauteur de la voix (60 à 500 Hz).

**B. Codeur.** Un réseau récurrent (des couches GRU, qui gardent une mémoire de ce qui précède) résume ces mesures en quelques dizaines de nombres entre -1 et 1. On ne transmet que leur signe : un nombre, un bit.

**C. Bits rangés par importance.** À l'entraînement, on efface au hasard la fin des paquets. Le réseau apprend ainsi à mettre l'essentiel au début : couper un paquet donne directement le paquet du débit inférieur. À la réception, un bit sûr vaut +1 ou -1, un bit douteux une valeur intermédiaire (`tanh(llr/2)`), un bit perdu 0.

**D. Décodeur.** Un second réseau récurrent transforme les bits en réglages du synthétiseur, toutes les 10 ms : la hauteur de la voix, 40 niveaux pour la partie vibrante, 40 niveaux pour la partie soufflée.

**E. Synthèse.** Le modèle est celui des vocodeurs classiques. Une suite d'impulsions à la hauteur de la voix imite les cordes vocales, un bruit blanc imite le souffle des consonnes. Chacun passe dans un filtre qui imite la bouche, calculé à partir des 40 niveaux (filtre à phase minimale, obtenu par le cepstre), et on additionne les deux.

Deux modes partagent ces étapes :

| | Mode normal | Mode lent |
|---|---|---|
| Paquet | 40 ms, 2 à 16 octets | 80 ms, 3 à 7 octets |
| Débit | 400 à 3200 bit/s | 300 à 700 bit/s |
| Retard total | 80 ms | 150 ms |
| Paramètres | 4,2 M | 7,7 M |
| État | disponible | disponible |

Le mode lent reprend le réseau du mode normal et ajoute un étage qui travaille toutes les 80 ms. Il voit la voix 50 ms en avance au lieu de 20. Coder deux syllabes voisines ensemble coûte moins de bits que les coder séparément.

Le code de référence est [`train/model.py`](train/model.py), environ 200 lignes. [`src/claudec.c`](src/claudec.c) en est la transcription, et [`train/check_c.py`](train/check_c.py) vérifie que les deux produisent les mêmes bits.

## 3. Entraîner le réseau

### Le principe

On répète des milliers de fois la même boucle :

1. tirer au hasard une vingtaine d'extraits de parole de 2 secondes ;
2. les abîmer : bruit de station, bande étroite, niveau variable ;
3. les passer dans le codeur, un canal radio simulé, le décodeur et la synthèse ;
4. mesurer l'écart entre le son obtenu et l'original **propre** ;
5. corriger légèrement tous les paramètres dans le sens qui réduit cet écart.

L'étape 5 demande que toute la chaîne soit dérivable, synthétiseur compris. Un seul maillon ne l'est pas : la prise du signe. On triche de façon classique, en faisant comme si elle n'existait pas au moment du calcul de la correction (*straight-through*).

### Le canal simulé

Chaque extrait reçoit un débit au hasard, puis, avec une certaine probabilité, des bits faux (0,2 à 10 %), des bits douteux de canal gaussien, des paquets perdus ou une prise en cours d'émission. Voir `channel()` dans [`train/train.py`](train/train.py) et [`train/train_low.py`](train/train_low.py).

### Ce qu'on mesure à l'étape 4

| Objectif | À quoi il sert |
|---|---|
| Écart de spectre | que les énergies soient au bon endroit, à trois résolutions |
| Juge (mode lent) | que les mots soient reconnaissables, voir la partie 4 |
| Discriminateur | un second réseau apprend à distinguer le vrai du décodé ; le codec apprend à le tromper, ce qui évite un son étouffé |
| Hauteur de la voix | trouver la bonne note, comparée à l'analyse du logiciel Praat |
| Trames soufflées | utiliser du bruit, pas des impulsions, pour les « s » et les « f » |
| Bits équilibrés et décorrélés | que chaque bit apporte une information nouvelle |

Pendant l'affinage du mode lent, ces objectifs n'ont pas la même échelle. On calcule donc séparément la correction que chacun demande **sur les réglages du synthétiseur**, on les ramène toutes à la même taille, puis on les additionne avec des poids choisis (`--wm`). Un poids de 1 veut alors vraiment dire « autant que l'écart de spectre ».

### Mode lent : deux phases

Un premier essai, avec tous les objectifs ci-dessus d'emblée, a été arrêté au bout de 45 minutes : à 600 bit/s, il donnait 23,7 % de mots faux en anglais et 51,8 % en français sur le jeu de réglage, contre 18,2 % et 47,4 % pour le mode normal. Deux causes probables : trop peu de parole vue par minute, et un écart de spectre qui comptait autant les passages faibles que les forts.

1. **Phase rapide**, [`train/train_feat.py`](train/train_feat.py). Les réglages du synthétiseur suffisent pour calculer l'énergie que le son aura, sans le fabriquer. On la compare à l'original en décibels, avec un poids proportionnel à l'amplitude. Cette pondération suit mieux les mots perdus : corrélation de 0,47 en anglais et 0,44 en français, contre 0,25 et 0,11 sans elle ([`eval/choix_ecart.py`](eval/choix_ecart.py)). On traite environ quatre fois plus de parole par minute.
2. **Affinage**, [`train/train_low.py`](train/train_low.py). L'écart pondéré de la phase rapide reste la référence ; on y ajoute le juge et le discriminateur, sur quelques extraits dont on fabrique le son.

À la fin de la phase rapide : 11,2 % de mots faux en anglais et 33,1 % en français à 600 bit/s, contre 18,2 % et 47,4 % pour le mode normal. Après l'affinage : 10,0 % et 30,4 %. Détails dans [COMPARAISON.md](COMPARAISON.md#annexe--le-mode-lent-pendant-son-entraînement).

Sur les phrases de test, jamais utilisées, le mode lent final donne 6,5 % en anglais et 24,7 % en français à 600 bit/s, contre 11,0 % et 39,7 % pour le mode normal. Attention : entre les deux modes, la durée des paquets, la taille du réseau et l'entraînement ont changé en même temps. On ne sait pas ce que chacun a apporté.

## 4. Les juges

« Juge » désigne ici un programme de reconnaissance vocale qui dit si la parole décodée reste compréhensible. On s'en sert à deux moments, et **ce ne doit pas être le même**.

### 4.1 Le juge d'entraînement

L'écart de spectre est un mauvais guide : il punit autant une voyelle un peu trop forte, sans conséquence, qu'un « p » devenu « t », qui change le mot. On ajoute donc un auditeur artificiel : l'encodeur de **Whisper small**, d'OpenAI, multilingue et entraîné à reconnaître la parole.

On ne lui demande pas de transcrire. On compare ce qui se passe **à l'intérieur** du réseau quand il entend l'original et quand il entend le son décodé :

```
 original ──► Whisper ──► activations R ┐
                                        ├──► écart = ce que le codec doit réduire
 décodé   ──► Whisper ──► activations Y ┘
```

En pratique ([`train/juge.py`](train/juge.py), `WhisperEnc`, et la boucle de [`train/train_low.py`](train/train_low.py)) :

1. on prend les activations à trois profondeurs : couche 4 (les sons), couche 8 et sortie (les mots) ;
2. on divise chacune par son écart-type, car certaines sont mille fois plus grandes que d'autres ;
3. on fait la moyenne des écarts (perte L1 adoucie) ;
4. la correction traverse Whisper, qui reste figé, puis le synthétiseur, jusqu'aux réseaux du codec.

En plus, deux petites têtes apprennent à deviner la sortie de Whisper directement depuis l'intérieur du codeur et du décodeur. Elles poussent les bits à porter du sens, et sont jetées après l'entraînement.

**Rien de Whisper n'est embarqué dans Claudec.** Il ne sert qu'à l'entraînement : la taille du codec ne change pas.

**Comment l'a-t-on choisi ?** On a décodé 80 phrases dans quatre conditions, compté les mots réellement perdus avec un autre programme, et cherché quelle distance les prédisait le mieux (corrélation de rang : 1 = parfait, 0 = aucun rapport) :

| Distance | Corrélation avec les mots perdus |
|---|---:|
| Écart de spectre, l'ancien objectif | 0,35 |
| Whisper base, sortie | 0,68 |
| Whisper small, couche 4 | 0,52 |
| **Whisper small, sortie** | **0,73** |

Script : [`eval/choix_juge.py`](eval/choix_juge.py).

ClariCodec fait autrement : il compte directement les mots faux et utilise l'apprentissage par renforcement. C'est plus fidèle au but, mais il faut des centaines d'essais par phrase et plusieurs GPU. Comparer des activations donne une correction exacte à chaque extrait, sur un simple processeur.

### 4.2 Le juge de mesure

Pour savoir si le codec est bon, on passe des phrases inconnues dans le codec, puis dans une reconnaissance vocale, et on compte :

> mots faux = (mots remplacés + mots oubliés + mots inventés) / mots de la phrase

Script : [`eval/wer_nemo.py`](eval/wer_nemo.py). Les juges sont ceux de NVIDIA, un par langue. Règles suivies :

- **Un juge différent de celui de l'entraînement.** Sinon on mesure l'art de plaire à Whisper, pas d'être compris.
- **Un juge par langue.** Un juge moyen en français se trompe déjà sur l'original et masque les différences entre codecs.
- **Toujours mesurer l'original.** Il donne le plancher : 1,4 % en anglais, 4,9 % en français.
- **Deux jeux de phrases.** Le jeu de *réglage* sert à choisir entre deux réglages. Le jeu de *test* ne sert qu'au résultat final.
- **Les mêmes phrases pour tous les codecs, et un intervalle d'incertitude.** [`eval/stats.py`](eval/stats.py) retire les phrases au hasard 5 000 fois. Si l'intervalle d'un écart contient 0, l'écart n'est pas démontré.

### 4.3 Trouver ce qui bloque

Avant d'entraîner plus longtemps, on cherche où les mots se perdent. [`eval/diagnostic.py`](eval/diagnostic.py) remplace les étages un par un. Résultat pour le mode normal, sur 20 phrases françaises :

| Condition | Mots faux |
|---|---:|
| Original | 9,9 % |
| Synthèse seule, réglages idéaux, sans réseau | 9,7 % |
| Réseau, sans la mise en bits | 21 % |
| Réseau, 3200 bit/s | 26 % |

La synthèse ne perd rien : inutile de la remplacer par un gros réseau. C'est le réseau, trop peu entraîné, puis les bits, qui coûtent des mots. C'est ce tableau qui a décidé du travail sur le mode lent.

## 5. Refaire l'entraînement et les mesures

Un PC à 4 cœurs suffit. Un processeur récent (AVX-512 ou AMX, bf16) accélère beaucoup le juge. Prévoir 40 Go de disque.

```sh
# 0. outils
cmake -S . -B build && cmake --build build -j
pip install torch numpy scipy numba soundfile praat-parselmouth pyarrow safetensors          # entraînement
pip install "nemo_toolkit[asr]==2.6.0" jiwer whisper-normalizer pesq pystoi "pyarrow<20" "numpy<2"   # mesures : autre environnement Python

# 1. données et juges
sh eval/telecharger.sh donnees juges test corpus
python train/prepare.py donnees/corpus corpus/              # 16 kHz, et hauteur de la voix par Praat

# 2. mode normal, environ 3 h
python train/train.py corpus/ a.pt --minutes 50 --lr 1.2e-3
python train/train.py corpus/ b.pt --resume a.pt --adv --minutes 70 --lr 5e-4 -B 16
python train/train.py corpus/ c.pt --resume b.pt --adv --minutes 45 --lr 4e-4 -B 16

# 3. mode lent, à partir du mode normal : phase rapide, puis affinage avec le juge (en cours de mise au point)
#    relancer la même commande reprend après une coupure
python train/train_feat.py corpus/ rapide.pt --base c.pt --minutes 90
python train/train_low.py corpus/ lent.pt donnees/juges/whisper_small.safetensors --resume rapide_fin.pt --minutes 90

# 4. où en est-on ? jeu de réglage, jamais le jeu de test
python eval/jeux.py donnees/reglage/ls_dev.parquet en reglage/ --n 80
python eval/jeux.py donnees/reglage/mls_fr_dev.parquet fr reglage/ --n 80
python eval/diagnostic.py lent.pt reglage/ref reglage/
python eval/wer_nemo.py reglage/ reglage/wer.json --en donnees/juges/en_ctc.nemo --fr donnees/juges/fr.nemo reglage/ref reglage/400 reglage/600 reglage/sansquant

# 5. vers le C, et vérification
python train/export.py c.pt model/claudec.bin
python train/export.py lent_fin.pt model/claudec_low.bin corpus/      # sans ce fichier, le mode lent n'est pas compilé
cmake --build build && python train/check_c.py c.pt build/claudec phrase.wav

# 6. comparaison finale avec les autres codecs, sur le jeu de test
sh eval/tout.sh donnees/ build/claudec chemin/codec2/build_linux/src chemin/ClariCodec comparaison/
```

Les phrases de test exactes sont dans [`eval/phrases_en.txt`](eval/phrases_en.txt) (les 200 premières pour les mots faux) et [`eval/phrases_fr.txt`](eval/phrases_fr.txt).

### Lire le journal d'entraînement

`spec` et `juge` doivent baisser lentement. `f0` descend vers 2 puis stagne, c'est normal. `D` autour de 0,3 et `G` autour de 0,5 montrent un discriminateur équilibré ; `D` près de 0 veut dire qu'il a gagné et n'apprend plus rien au codec. Ces chiffres ne remplacent pas l'étape 4 : seuls les mots faux disent si la parole est comprise.

## 6. Les pièges rencontrés

- **Whisper s'emballe.** Sur une phrase très dégradée, il répète parfois le même mot en boucle et compte 300 % d'erreurs. Un même son a donné 81 %, puis 55 %. Parades : température nulle, plafond de 100 % par phrase, ou mieux, un juge qui ne boucle pas.
- **Un juge médiocre inverse les classements.** Avec Whisper small, Claudec 600 passait devant Codec2 700C. Avec les juges de NVIDIA, c'est l'inverse en anglais. La première conclusion était fausse.
- **Trop peu de phrases.** Sur 24 phrases françaises, ClariCodec semblait mauvais en français. Sur 120, il est premier.
- **Le retard fausse STOI et PESQ.** Il faut recaler les deux sons avant de les comparer (`align()` dans [`train/metrics.py`](train/metrics.py)). Les mots faux n'ont pas ce problème.
- **Les métriques de qualité ne disent pas si l'on comprend.** Claudec 600 a un meilleur STOI que Codec2 700C, mais plus de mots faux en anglais.
- **Passer les poids sur 8 bits peut changer les paquets.** Après l'affinage du mode lent, 2,4 % des bits différaient entre le C et PyTorch, contre 0,4 % avant : quelques poids de la couche de sortie étaient devenus bien plus grands que les autres. [`train/export.py`](train/export.py) arrondit maintenant cette couche en compensant chaque erreur sur les poids suivants, d'après des extraits d'entraînement. Il reste 1,5 % d'écart, sans effet démontré sur les mots faux. Toujours lancer [`train/check_c.py`](train/check_c.py) après un export, et mesurer avec le programme C, pas avec PyTorch.
- **Une machine qui se bloque fausse un entraînement réglé sur l'horloge.** `train_low.py` compte les minutes de calcul, pas les minutes écoulées.
- **Mesurer pendant l'entraînement le ralentit**, et peut saturer la mémoire : le juge anglais en occupe 5 Go.
- **Mesurer phrase par phrase cache les dérives.** Le mode lent a appris sur des extraits courts et repartait de zéro à chaque phrase de test : tout semblait bon. En parole continue, il perdait 11 points en français au bout d'une minute. Toujours mesurer aussi un flux continu de plusieurs minutes, comme le fait [`eval/radio.py`](eval/radio.py).
- **Un test ne vérifie que ce qu'il fait vraiment.** Le test « canal perturbé » de RADE v2 annonce un écho de 4 ms, mais son simulateur reste à 2 ms. Le défaut n'est apparu qu'avec un second simulateur, celui de Codec2. En cas de désaccord entre deux bancs, chercher la cause avant de conclure.
- **Une phrase n'est pas une preuve.** Écouter reste indispensable, mais on choisit toujours sans le vouloir les exemples qui arrangent.

## 7. Tous les scripts

### Algorithme et entraînement, `train/`

| Script | Rôle |
|---|---|
| `model.py` | le codec : analyse, réseaux, synthèse, modes normal et lent |
| `data.py` | tirage des extraits, bruits de station, train d'impulsions |
| `prepare.py` | corpus vers PCM 16 kHz et hauteur de référence |
| `train.py` | entraînement du mode normal |
| `train_feat.py` | mode lent, phase rapide, sans synthétiser le son |
| `train_low.py` | mode lent, affinage avec le juge |
| `juge.py` | juge d'entraînement : encodeur Whisper dérivable |
| `export.py` | modèle PyTorch vers le fichier int8 du code C |
| `check_c.py` | le C et PyTorch donnent-ils les mêmes bits ? |
| `synth_eval.py` | passe un dossier dans le modèle PyTorch du mode normal |
| `bench.py`, `metrics.py`, `wer.py` | premier banc : 50 phrases, PESQ, ESTOI, DNSMOS, Whisper |

### Récepteur de RADE amélioré, `rade/`

Décodeur, canal simulé et entraînement : voir [`rade/README.md`](rade/README.md).

### Mesures, `eval/`

| Script | Rôle |
|---|---|
| `telecharger.sh` | juges, phrases de test, corpus, modèle ClariCodec |
| `jeux.py` | fabrique un jeu de phrases avec ses textes |
| `jeu50.py` | le premier jeu de 50 phrases |
| `coder.py` | passe un dossier dans Claudec ou Codec2, avec bits faux éventuels |
| `claricodec.py` | la même chose pour ClariCodec, en ne donnant au décodeur que les bits transmis |
| `wer_nemo.py` | juge de mesure : mots faux par langue |
| `wer_claricodec.py` | le script de mesure de ClariCodec, tel quel (anglais seulement) |
| `stats.py` | intervalles à 95 % et écarts phrase par phrase |
| `stoi_pesq.py`, `latence.py` | qualité et retard |
| `diagnostic.py` | où se perdent les mots : bits, réseau ou synthèse |
| `choix_juge.py` | quel juge prédit le mieux les mots perdus |
| `choix_ecart.py` | quel écart de spectre suit le mieux les mots perdus |
| `hauteur.py` | combien de mots coûte une hauteur de voix mal décodée |
| `page.js` | vérifie la page de démonstration dans un navigateur |
| `tout.sh` | toute la comparaison d'un seul coup |
| `radio.py`, `hfgen.patch` | banc radio : RADE v2, Claudec, Codec2 et BLU à travers le même canal HF simulé |
| `radio.sh` | toute la comparaison radio d'un seul coup |

Ces scripts sont ceux des mesures publiées, remis au propre : chemins en arguments, commandes de lancement regroupées dans `tout.sh` et `radio.sh`.
