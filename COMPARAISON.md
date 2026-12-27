# Comparaison des codecs vocaux sous 700 bit/s

Mesures du 27 décembre 2026. Quatre codecs, les mêmes phrases, les mêmes juges.

| Codec | Débit | Source |
|---|---:|---|
| Claudec, mode lent | 300 à 700 bit/s | ce dépôt, modèle `4f61f839`, option `-l` |
| Claudec, mode normal | 400, 600 bit/s | ce dépôt, modèle `30ff8039` |
| Codec2 700C | 700 bit/s | [Codec2](https://github.com/drowe67/codec2) de David Rowe |
| Codec2 500A | 500 bit/s | [loorisr/codec2](https://github.com/loorisr/codec2), commit `8733074` : mode à réseau de neurones ajouté dans ce fork |
| ClariCodec | 300 bit/s | [demo941/ClariCodec](https://github.com/demo941/ClariCodec), modèle « streaming RL » |

## Intelligibilité

Part de mots mal reconnus par une reconnaissance vocale, plus c'est bas, mieux c'est. Entre crochets, l'intervalle à 95 %.

| Codec | Débit | Anglais | Français | Anglais, 3 % de bits faux | Français, 3 % de bits faux |
|---|---:|---:|---:|---:|---:|
| Original | | 1,4 % [1,0 ; 1,9] | 4,9 % [3,5 ; 6,4] | | |
| **Claudec, mode lent** | 700 | 5,9 % [4,8 ; 7,0] | **24,1 %** [21 ; 27] | non mesuré | non mesuré |
| **Claudec, mode lent** | 600 | 6,5 % [5,4 ; 7,7] | **24,7 %** [22 ; 28] | **9,3 %** | **32,1 %** |
| **Claudec, mode lent** | 500 | 8,6 % [7,3 ; 10,1] | 30,2 % [27 ; 33] | 12,7 % | 37,0 % |
| **Claudec, mode lent** | 400 | 10,3 % [8,9 ; 11,8] | 35,1 % [32 ; 39] | non mesuré | non mesuré |
| **Claudec, mode lent** | 300 | 19,9 % [17,7 ; 22,3] | 48,4 % [45 ; 52] | non mesuré | non mesuré |
| ClariCodec | 300 | **4,2 %** [3,5 ; 5,0] | 30,0 % [27 ; 33] | 23,9 % | non mesuré |
| Codec2 700C | 700 | 8,4 % [6,8 ; 10,2] | 37,5 % [34 ; 41] | 69,0 % | 81,9 % |
| Codec2 500A | 500 | 10,0 % [8,3 ; 11,9] | 35,1 % [32 ; 39] | 23,2 % | 56,4 % |
| Claudec, mode normal | 600 | 11,0 % [9,4 ; 12,7] | 39,7 % [36 ; 43] | 17,3 % | 48,1 % |
| Claudec, mode normal | 400 | 17,6 % [15,6 ; 20,0] | 53,4 % [50 ; 57] | non mesuré | non mesuré |

Les écarts entre deux codecs, calculés phrase par phrase, sont plus précis que ces intervalles. En points ; un chiffre négatif veut dire moins de mots faux pour le mode lent, en gras si l'écart est significatif :

| Mode lent contre | Anglais | Français |
|---|---:|---:|
| **À débit égal** | | |
| 700, contre Codec2 700C | **-2,5** [-3,9 ; -1,1] | **-13,4** [-16,5 ; -10,2] |
| 500, contre Codec2 500A | -1,4 [-3,2 ; +0,4] | **-5,0** [-7,8 ; -2,0] |
| 600, contre mode normal 600 | **-4,4** [-5,9 ; -3,1] | **-15,0** [-17,4 ; -12,5] |
| 300, contre ClariCodec | **+15,6** [+13,6 ; +18,0] | **+18,4** [+15,6 ; +21,3] |
| **Avec moins de bits** | | |
| 500, contre Codec2 700C | +0,3 [-1,3 ; +1,8] | **-7,3** [-10,4 ; -4,3] |
| 400, contre Codec2 500A | +0,3 [-1,5 ; +2,0] | 0,0 [-3,2 ; +3,1] |
| 400, contre mode normal 600 | -0,7 [-2,1 ; +0,7] | **-4,6** [-7,1 ; -1,9] |
| **Avec plus de bits** | | |
| 600, contre Codec2 500A | **-3,5** [-5,2 ; -1,9] | **-10,4** [-13,2 ; -7,8] |
| 600, contre ClariCodec 300 | **+2,3** [+1,3 ; +3,4] | **-5,3** [-7,4 ; -3,2] |
| **Avec 3 % de bits faux** | | |
| 500, contre Codec2 500A | **-10,5** [-14,5 ; -6,4] | **-19,4** [-22,4 ; -16,3] |
| 600, contre mode normal 600 | **-7,9** [-11,0 ; -5,2] | **-16,0** [-18,5 ; -13,5] |

Entre les autres codecs :

- **500A contre le mode normal à 600** : 500A devance de 4,6 points en français [1,7 ; 7,4]. En anglais, l'écart n'est pas significatif. Avec 3 % de bits faux, c'est l'inverse : le mode normal devance de 8,3 points en français [4,9 ; 11,7].
- **500A contre 700C** : aucun écart net.

## Qualité, retard et coût

| Codec | Débit | STOI ↑ | PESQ-WB ↑ | Bande audio | Retard | Paramètres | Calcul pour 10 s de voix |
|---|---:|---:|---:|---:|---:|---:|---:|
| ClariCodec | 300 | **0,85** | **1,65** | 8 kHz | 374 ms (annoncé) | 297 M | 34 s |
| **Claudec, mode lent** | 700 | **0,85** | 1,53 | 8 kHz | 150 ms | 7,7 M | 0,3 s |
| **Claudec, mode lent** | 600 | 0,84 | 1,50 | 8 kHz | 150 ms | 7,7 M | 0,3 s |
| **Claudec, mode lent** | 400 | 0,82 | 1,39 | 8 kHz | 150 ms | 7,7 M | 0,3 s |
| Codec2 700C | 700 | 0,74 | 1,35 | 4 kHz | **70 ms** | aucun réseau | **0,03 s** |
| Codec2 500A | 500 | 0,78 | 1,45 | 4 kHz | 180 ms | 0,6 M | 0,08 s |
| Claudec, mode normal | 600 | 0,82 | 1,42 | 8 kHz | 80 ms | 4,2 M | 0,3 s |
| Claudec, mode normal | 400 | 0,80 | 1,34 | 8 kHz | 80 ms | 4,2 M | 0,3 s |

Le retard comprend le remplissage d'un paquet et l'attente du codeur et du décodeur, pas le calcul ni la transmission. Le calcul est mesuré sur un cœur de PC, codeur et décodeur ensemble ; pour ClariCodec, avec son code PyTorch par blocs de 80 ms, qui n'est pas optimisé.

## Ce qu'il faut en retenir

- **Parmi les petits codecs, le mode lent de Claudec est le plus intelligible sur ces phrases.** Il devance Codec2 700C à débit égal dans les deux langues. Il devance Codec2 500A à débit égal en français ; en anglais l'écart n'est pas démontré.
- **Il résiste bien aux erreurs.** Avec 3 % de bits faux et sans code correcteur, à 500 bit/s, il fait presque deux fois moins de mots faux que 500A en anglais, et un tiers de moins en français.
- **ClariCodec reste loin devant à 300 bit/s**, et devant tous en anglais. Il est aussi 40 fois plus gros que le mode lent, et ne tourne pas en direct sur un PC tel quel. En français, qu'il n'a pas appris, le mode lent à 500 bit/s l'égale et à 600 le dépasse.
- **600 bit/s est le bon débit du mode lent.** 700 n'apporte rien de démontré ; 300 perd beaucoup de mots.
- **Codec2 500A reste le plus petit** des codecs à réseau : 0,6 M de paramètres, trois à quatre fois moins de calcul.
- **Le mode normal de Claudec** garde l'avantage du retard : 80 ms au lieu de 150.

## Méthode

Pour refaire ces mesures : [`eval/tout.sh`](eval/tout.sh), expliqué dans le [tutoriel](TUTORIEL.md).

- **Anglais** : LibriSpeech test-clean, 200 phrases tirées au hasard (4 372 mots), 100 pour les bits faux, 300 pour STOI et PESQ (200 pour le mode lent). Reconnaissance : NVIDIA `stt_en_conformer_transducer_xlarge`, avec les scripts de ClariCodec, exécutés en bf16. Le mode lent est mesuré avec [`eval/wer_nemo.py`](eval/wer_nemo.py), même juge ; sur un essai de 100 phrases, les deux donnent 11,2 % et 11,1 %.
- **Français** : Multilingual LibriSpeech, partie test, 120 phrases tirées au hasard de 18 locuteurs (3 971 mots). Reconnaissance : NVIDIA `stt_fr_fastconformer_hybrid_large_pc`, sortie CTC.
- **Mode lent** : mesuré une seule fois sur les phrases de test, après avoir figé le modèle, avec le programme C.
- **Phrases de réglage** (annexe) : 80 phrases de LibriSpeech dev-clean (1 672 mots) et 80 de Multilingual LibriSpeech français, partie dev (2 334 mots). Reconnaissance : NVIDIA `stt_en_fastconformer_ctc_large` et le même juge français.
- **Entraînement** : aucune de ces phrases n'a servi à entraîner Claudec. ClariCodec a été entraîné sur 50 000 h d'anglais, sans français ; 500A sur 28 h de onze langues.
- **Bits faux** : tirés au hasard, décisions fermes, sans code correcteur. En pratique, un débit plus bas laisse plus de place au code correcteur, ce que ce tableau ne montre pas.
- **Codec2 sort en 8 kHz** : le son est converti en 16 kHz avant la mesure, ce qui pénalise un peu son PESQ large bande.
- **STOI et PESQ** sont calculés après avoir retiré le retard.

## Limites

- **Le mode lent joue un peu à domicile.** Il a été entraîné en partie sur LibriSpeech et sur Multilingual LibriSpeech français : d'autres locuteurs et d'autres phrases, mais le même genre d'enregistrements, des livres audio. Ce n'est pas le cas du français pour les autres codecs. L'écart pourrait être plus faible sur une autre voix ou un autre micro.
- Une reconnaissance vocale n'est pas une oreille. Aucun test d'écoute humaine n'a été fait, et le français des livres audio lus n'est pas une conversation radio.
- Les pourcentages dépendent beaucoup du juge. Avec Whisper small sur 50 autres phrases, Claudec 600 passait devant 700C (voir le [README](README.md#résultats)) ; les juges utilisés ici sont plus fiables, et c'est leur classement qu'il faut retenir.
- Rien n'a été essayé sur l'air ni sur un vrai téléphone.

## Annexe : le mode lent pendant son entraînement

Trois étapes intermédiaires ont été mesurées sur les **phrases de réglage**, qui servent à guider l'entraînement. Ces chiffres ne se comparent pas à ceux des phrases de test.

| Étape | Où en était l'entraînement |
|---|---|
| **A** | un tiers de la phase rapide (étape 1 500), modèle provisoire `c878ed87` |
| **B** | fin de la phase rapide (étape 5 000) |
| **C** | un quart de l'affinage avec le juge (étape 1 000) |
| **Finale** | fin de l'affinage (étape 3 950), modèle `4f61f839` |

Mots faux, anglais / français, liaison sans erreur, modèle PyTorch, 80 phrases par langue :

| Débit | A | B | C | Finale | Mode normal | Codec2 |
|---:|---:|---:|---:|---:|---:|---:|
| 700 | | 9,9 % / 33,2 % | | **8,9 % / 28,4 %** | | 700C : 12,3 % / 42,6 % |
| 600 | 14,2 % / 37,0 % | 11,2 % / 33,1 % | 11,2 % / 31,6 % | **10,0 % / 30,4 %** | 18,2 % / 47,4 % | |
| 500 | | 13,6 % / 40,9 % | | **12,5 % / 36,8 %** | | 500A : 13,7 % / 40,4 % |
| 400 | 19,4 % / 47,5 % | 17,6 % / 43,7 % | 18,4 % / 39,9 % | **14,5 % / 40,7 %** | 29,5 % / 58,3 % | |
| 300 | 26,6 % / 59,2 % | 29,1 % / 58,3 % | | **27,2 % / 54,8 %** | | |

Original : 2,0 % / 6,3 %. Un premier essai du mode lent, abandonné, donnait 23,7 % / 51,8 % à 600 bit/s.

**Ce que l'affinage avec le juge a apporté**, en points, étape finale contre étape B (un chiffre négatif est un progrès, en gras s'il est significatif) :

| Débit | Anglais | Français |
|---:|---:|---:|
| 700 | -1,0 [-2,8 ; +0,7] | **-4,9** [-7,6 ; -2,1] |
| 600 | -1,3 [-3,4 ; +0,7] | -2,7 [-5,2 ; 0,0] |
| 500 | -1,1 [-3,6 ; +1,2] | **-4,1** [-7,0 ; -1,3] |
| 400 | **-3,2** [-5,7 ; -0,8] | -2,9 [-6,0 ; 0,0] |
| 300 | -2,0 [-5,4 ; +1,2] | **-3,4** [-6,4 ; -0,4] |
