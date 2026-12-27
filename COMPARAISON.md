# Comparaison des codecs vocaux sous 700 bit/s

Mesures du 27 décembre 2026. Quatre codecs, les mêmes phrases, les mêmes juges.

| Codec | Débit | Source |
|---|---:|---|
| Claudec 400 et 600 | 400, 600 bit/s | ce dépôt, modèle `30ff8039` |
| Codec2 700C | 700 bit/s | [Codec2](https://github.com/drowe67/codec2) de David Rowe |
| Codec2 500A | 500 bit/s | [loorisr/codec2](https://github.com/loorisr/codec2), commit `8733074` : mode à réseau de neurones ajouté dans ce fork |
| ClariCodec | 300 bit/s | [demo941/ClariCodec](https://github.com/demo941/ClariCodec), modèle « streaming RL » |

## Intelligibilité

Part de mots mal reconnus par une reconnaissance vocale, plus c'est bas, mieux c'est. Entre crochets, l'intervalle à 95 %.

| Codec | Débit | Anglais | Français | Anglais, 3 % de bits faux | Français, 3 % de bits faux |
|---|---:|---:|---:|---:|---:|
| Original | | 1,4 % [1,0 ; 1,9] | 4,9 % [3,5 ; 6,4] | | |
| ClariCodec | 300 | **4,2 %** [3,5 ; 5,0] | **30,0 %** [27 ; 33] | 23,9 % | non mesuré |
| Codec2 700C | 700 | 8,4 % [6,8 ; 10,2] | 37,5 % [34 ; 41] | 69,0 % | 81,9 % |
| Codec2 500A | 500 | 10,0 % [8,3 ; 11,9] | 35,1 % [32 ; 39] | 23,2 % | 56,4 % |
| Claudec | 600 | 11,0 % [9,4 ; 12,7] | 39,7 % [36 ; 43] | **17,3 %** | **48,1 %** |
| Claudec | 400 | 17,6 % [15,6 ; 20,0] | 53,4 % [50 ; 57] | non mesuré | non mesuré |

Les écarts entre deux codecs, calculés phrase par phrase, sont plus précis que ces intervalles :

- **500A contre Claudec 600** : 500A devance Claudec de 4,6 points en français [1,7 ; 7,4], avec 100 bit/s de moins. En anglais, l'écart d'un point n'est pas significatif.
- **500A contre 700C** : aucun écart net. 700C a 1,6 point d'avance en anglais, à la limite du significatif ; en français, 500A a 2,4 points d'avance, non significatifs.
- **Claudec 600 contre 700C** : 700C devance Claudec de 2,6 points en anglais [0,9 ; 4,3]. En français l'écart n'est pas significatif.
- **Avec 3 % de bits faux**, sans code correcteur, Claudec 600 devance 500A de 8,3 points en français [4,9 ; 11,7]. 700C ne laisse presque plus rien à reconnaître.

## Mode lent de Claudec : résultats provisoires

Le mode lent (paquets de 80 ms, 7,7 M de paramètres, 150 ms de retard) est en cours d'entraînement. Ces chiffres viennent d'une étape intermédiaire, au tiers de la première phase, et son modèle, `c878ed87`, est **provisoire** : il est dans le dépôt (`model/claudec_low.bin`) et sera remplacé.

**Ne pas comparer ce tableau au précédent.** Il porte sur les phrases de réglage, qui servent à guider l'entraînement, et non sur les phrases de test. Liaison sans erreur, 80 phrases par langue.

| Codec | Débit | Anglais | Français |
|---|---:|---:|---:|
| Original | | 2,0 % | 6,3 % |
| **Claudec, mode lent, étape 1 500** | **600** | **14,2 %** | **37,0 %** |
| Claudec, mode normal | 600 | 18,2 % | 47,4 % |
| Claudec, premier essai du mode lent, abandonné | 600 | 23,7 % | 51,8 % |
| Codec2 700C | 700 | 12,3 % | 42,6 % |
| Codec2 500A | 500 | 13,7 % | 40,4 % |
| **Claudec, mode lent, étape 1 500** | **400** | **19,4 %** | **47,5 %** |
| Claudec, mode normal | 400 | 29,5 % | 58,3 % |
| **Claudec, mode lent, étape 1 500** | **300** | **26,6 %** | **59,2 %** |

Écarts phrase par phrase, en points, avec leur intervalle à 95 % :

| Mode lent contre | Anglais | Français |
|---|---:|---:|
| 600 contre mode normal 600 | **-4,1** [-7,2 ; -0,8] | **-10,4** [-13,4 ; -7,4] |
| 400 contre mode normal 400 | **-10,1** [-14,0 ; -6,2] | **-10,8** [-14,8 ; -6,7] |
| 400 contre mode normal 600 | +1,1 [-1,9 ; +4,2] | +0,1 [-3,3 ; +3,6] |
| 600 contre Codec2 700C | +1,9 [-1,1 ; +5,1] | **-5,7** [-10,6 ; -0,5] |
| 600 contre Codec2 500A | +0,5 [-2,3 ; +3,3] | -3,4 [-7,3 ; +0,6] |
| 400 contre Codec2 500A | **+5,7** [+2,7 ; +8,5] | **+7,1** [+2,9 ; +11,4] |

Un chiffre négatif veut dire moins de mots faux pour le mode lent ; en gras, les écarts significatifs.

Ces mesures viennent du modèle PyTorch. Converti pour le code C, à 600 bit/s, il donne 13,6 % en anglais et 38,5 % en français : pas de différence significative.

Avec 3 % de bits faux au hasard, sans code correcteur, programme C, mêmes phrases :

| Codec | Débit | Anglais | Français |
|---|---:|---:|---:|
| **Claudec, mode lent, étape 1 500** | 600 | **21,4 %** | **46,2 %** |
| Claudec, mode normal | 600 | 24,0 % | 53,8 % |
| Codec2 500A | 500 | 29,7 % | 60,4 % |

Le mode lent devance 500A de 8,4 points en anglais [3,9 ; 13,2] et de 14,1 en français [10,0 ; 18,2]. Il devance le mode normal de 7,5 points en français [3,5 ; 11,8] ; en anglais l'écart n'est pas significatif.

- **Le mode lent fait nettement mieux que le mode normal**, dans les deux langues. À 400 bit/s, il se fait comprendre à peu près comme le mode normal à 600.
- **Sur une liaison propre, il n'a pas dépassé Codec2 500A** : à 600 bit/s l'écart n'est pas démontré, et à 400 il est derrière.
- **Pas encore mesuré** : la qualité (STOI, PESQ) et les phrases de test.
- En anglais, 500A est peut-être avantagé ici : il a été entraîné sur Mini LibriSpeech `dev-clean-2`, extrait du corpus d'où viennent ces phrases de réglage. Les phrases de test n'ont pas ce problème.

## Qualité, retard et coût

| Codec | Débit | STOI ↑ | PESQ-WB ↑ | Bande audio | Retard | Paramètres | Calcul pour 10 s de voix |
|---|---:|---:|---:|---:|---:|---:|---:|
| ClariCodec | 300 | **0,85** | **1,65** | 8 kHz | 374 ms (annoncé) | 297 M | 34 s |
| Codec2 700C | 700 | 0,74 | 1,35 | 4 kHz | **70 ms** | aucun réseau | **0,03 s** |
| Codec2 500A | 500 | 0,78 | 1,45 | 4 kHz | 180 ms | 0,6 M | 0,08 s |
| Claudec | 600 | 0,82 | 1,42 | 8 kHz | 80 ms | 4,2 M | 0,3 s |
| Claudec | 400 | 0,80 | 1,34 | 8 kHz | 80 ms | 4,2 M | 0,3 s |

Le retard comprend le remplissage d'un paquet et l'attente du codeur et du décodeur, pas le calcul ni la transmission. Le calcul est mesuré sur un cœur de PC, codeur et décodeur ensemble ; pour ClariCodec, avec son code PyTorch par blocs de 80 ms, qui n'est pas optimisé.

## Ce qu'il faut en retenir

- **ClariCodec est le plus intelligible**, dans les deux langues et avec le moins de bits. Il est aussi 70 fois plus gros que Claudec, et ne tourne pas en direct sur un PC tel quel.
- **Codec2 500A est le plus efficace des petits.** Avec sept fois moins de paramètres que Claudec, il fait aussi bien en anglais et mieux en français, avec moins de bits. Son retard est plus long.
- **Claudec 600 résiste le mieux aux bits faux**, avec une bande audio deux fois plus large et un retard court. Sur une liaison propre, il n'est pas le plus intelligible.
- **Claudec 400 est nettement derrière.** C'est l'objet du [mode lent](#mode-lent-de-claudec--résultats-provisoires), dont les premiers résultats sont encourageants.

## Méthode

Pour refaire ces mesures : [`eval/tout.sh`](eval/tout.sh), expliqué dans le [tutoriel](TUTORIEL.md).

- **Anglais** : LibriSpeech test-clean, 200 phrases tirées au hasard (4 372 mots), 100 pour les bits faux, 300 pour STOI et PESQ. Reconnaissance : NVIDIA `stt_en_conformer_transducer_xlarge`, avec les scripts de ClariCodec, exécutés en bf16.
- **Français** : Multilingual LibriSpeech, partie test, 120 phrases tirées au hasard de 18 locuteurs (3 971 mots). Reconnaissance : NVIDIA `stt_fr_fastconformer_hybrid_large_pc`, sortie CTC.
- **Phrases de réglage** (mode lent) : 80 phrases de LibriSpeech dev-clean (1 672 mots) et 80 de Multilingual LibriSpeech français, partie dev (2 334 mots). Reconnaissance : NVIDIA `stt_en_fastconformer_ctc_large` et le même juge français.
- **Entraînement** : aucune de ces phrases n'a servi à entraîner Claudec. ClariCodec a été entraîné sur 50 000 h d'anglais, sans français ; 500A sur 28 h de onze langues.
- **Bits faux** : tirés au hasard, décisions fermes, sans code correcteur. En pratique, un débit plus bas laisse plus de place au code correcteur, ce que ce tableau ne montre pas.
- **Codec2 sort en 8 kHz** : le son est converti en 16 kHz avant la mesure, ce qui pénalise un peu son PESQ large bande.
- **STOI et PESQ** sont calculés après avoir retiré le retard.

## Limites

- Une reconnaissance vocale n'est pas une oreille. Aucun test d'écoute humaine n'a été fait, et le français des livres audio lus n'est pas une conversation radio.
- Les pourcentages dépendent beaucoup du juge. Avec Whisper small sur 50 autres phrases, Claudec 600 passait devant 700C (voir le [README](README.md#résultats)) ; les juges utilisés ici sont plus fiables, et c'est leur classement qu'il faut retenir.
- Rien n'a été essayé sur l'air ni sur un vrai téléphone.
