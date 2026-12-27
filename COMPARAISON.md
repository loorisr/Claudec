# Comparaison des codecs vocaux sous 700 bit/s

Mesures du 27 décembre 2026. Quatre codecs, les mêmes phrases, les mêmes juges. **RADE v2**, qui n'envoie pas de bits, est comparé à part : [sur l'air, face à RADE](#sur-lair-face-à-rade).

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

## Sur l'air, face à RADE

[RADE v2](https://github.com/drowe67/radae) est le mode vocal à réseau de neurones de FreeDV. Il n'envoie pas de bits : le réseau produit directement les symboles radio. Pour le comparer aux codecs à bits, il faut donc tout faire passer par le même canal radio. Ici ce canal est **simulé**, rien n'a été émis.

Mots faux en pour cent, **anglais / français**, le meilleur en gras, « – » si non mesuré :

| Canal | Signal sur bruit | RADE v2 | Claudec lent 600 | Claudec lent 500 | Codec2 500A | Codec2 700C |
|---|---:|---:|---:|---:|---:|---:|
| Stable | sans bruit | **2,5** / **6,5** | 10,3 / 25,0 | 12,8 / 30,1 | 16,1 / 37,2 | 13,2 / 36,5 |
| Stable | 2 dB | **3,6** / **11,3** | 10,3 / 25,4 | 12,8 / 30,1 | 16,1 / 37,2 | 13,2 / 36,8 |
| Stable | -1 dB | **5,7** / **17,5** | 10,4 / 25,0 | 13,0 / 29,8 | 16,6 / 38,6 | 14,5 / 39,8 |
| Stable | -3 dB | **9,8** / **25,7** | 12,2 / 31,1 | 13,3 / 31,3 | 20,5 / 42,5 | 73,9 / 83,3 |
| Stable | -5 dB | **20,7** / **42,5** | 38,7 / 60,3 | 33,7 / 54,5 | 68,4 / 78,9 | 99,9 / 97,2 |
| Stable | -7 dB | **60,1** / **74,8** | 94,1 / 92,7 | 87,2 / 89,8 | 98,2 / 95,6 | – |
| Évanouissements | 12 dB | **3,3** / **8,1** | 11,2 / 27,2 | 13,5 / 31,1 | 17,8 / 38,9 | 16,5 / 40,9 |
| Évanouissements | 6 dB | **4,6** / **11,5** | 12,8 / 29,3 | 15,0 / 33,0 | 21,2 / 41,0 | 22,5 / 48,4 |
| Évanouissements | 3 dB | **7,2** / **16,9** | 17,2 / 33,3 | 19,1 / 36,2 | 27,5 / 48,1 | 37,6 / 58,9 |
| Évanouissements | 0 dB | **13,8** / **28,7** | 28,0 / 47,5 | 29,6 / 47,8 | 41,4 / 60,2 | 65,9 / 77,4 |
| Évanouissements | -3 dB | **30,7** / **48,5** | 61,1 / 72,9 | 59,5 / 73,2 | 75,0 / 80,1 | – |

- **RADE v2 gagne partout, et de loin.** L'écart avec chaque codec à bits est significatif dans toutes les conditions mesurées et dans les deux langues. Les échos y sont de 2 ms ; au-delà de 3 ms, il [s'effondre](#améliorer-rade-v2--les-échos-longs).
- **RADE à 3 dB fait nettement mieux que Claudec 600 à 12 dB**, sur le canal à évanouissements : 7,2 / 16,9 contre 11,2 / 27,2. Sur canal stable, RADE à -3 dB ne se distingue pas de Claudec 600 sans aucun bruit.
- **RADE lâche entre -5 et -7 dB**, les codecs à bits entre -3 et -5 dB, Codec2 700C dès -3 dB.
- **Sans bruit, RADE v2 perd très peu** : 2,5 / 6,5, dont 1,8 / 5,3 pour son seul vocodeur. L'original donne 1,8 / 4,9.
- **Entre codecs à bits, le mode lent est le meilleur.** À 500 bit/s, il devance 500A à débit égal dans toutes les conditions et dans les deux langues : de 3 à 35 points en anglais, de 6 à 24 en français. À 600, il devance 700C partout où les deux ont été mesurés.
- **600 plutôt que 500 bit/s** pour le mode lent jusqu'à -1 dB sur canal stable et 3 dB avec évanouissements. En dessous, 500 fait aussi bien, et mieux à -5 dB sur canal stable.

La BLU, avec le compresseur que RADE utilise dans ses propres comparaisons :

| BLU, signal sur bruit | sans bruit | 20 dB | 12 dB | 10 dB | 6 dB | 5 dB | 3 dB | 2 dB |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Canal stable | 3,5 / 8,3 | 3,9 / 10,6 | – | 7,6 / 23,2 | – | 16,0 / 39,8 | – | 26,9 / 56,5 |
| Évanouissements | – | 5,8 / 17,7 | 12,8 / 31,9 | – | 29,3 / 56,7 | – | 44,1 / 69,0 | – |

À compréhension égale, **RADE v2 demande environ 12 dB de moins que la BLU** en puissance moyenne : à -3 dB sur canal stable, il fait presque aussi bien que la BLU à 10 dB. L'écart serait d'environ 18 dB à puissance de crête égale : les crêtes de la BLU sont à 10 dB au-dessus de la moyenne, celles de RADE et du modem à 4 dB.

| | RADE v2 | Codecs à bits, avec ce modem |
|---|---:|---:|
| Largeur des porteuses | 875 Hz | 1 050 Hz |
| Retard total, estimé | 0,1 s | 0,6 s |
| Paramètres | 3,2 M, vocodeur compris | 0,6 M (500A), 7,7 M (mode lent) |

### Améliorer RADE v2 : les échos longs

**RADE v2 s'effondre quand l'écho radio est long.** À 6 dB, un écho de 3 ms double les mots faux par rapport à 2 ms. Avec 4 ms, environ la moitié des mots sont perdus, même avec un bon signal. Un récepteur réentraîné corrige l'essentiel **sans rien changer à l'émission**.

Mots faux en pour cent, anglais / français :

| Canal | Signal sur bruit | RADE v2 | Décodeur et synchronisation améliorés |
|---|---:|---:|---:|
| Perturbé : échos de 4 ms, 1,4 Hz | 12 dB | 45,0 / 60,3 | **7,9** / **21,1** |
| Perturbé : échos de 4 ms, 1,4 Hz | 6 dB | 52,1 / 66,5 | **11,9** / **29,6** |
| Échos de 3 ms | 6 dB | 11,3 / 24,5 | **6,5** / **15,7** |
| Évanouissements habituels, 2 ms | 12 dB | 3,3 / **8,1** | 3,2 / 8,9 |
| Évanouissements habituels, 2 ms | 3 dB | 7,2 / 16,9 | 7,2 / **15,6** |
| Évanouissements habituels, 2 ms | 0 dB | 13,8 / 28,7 | 13,4 / 27,5 |
| Évanouissements habituels, 2 ms | -3 dB | 30,7 / 48,5 | **26,7** / **46,0** |
| Stable | -1 dB | 5,7 / 17,5 | 5,5 / 16,8 |
| Stable | -5 dB | 20,7 / 42,5 | **18,9** / 41,2 |

En gras : le meilleur, quand l'écart est significatif.

- **Ailleurs, presque rien ne change.** Le gain est faible, et n'apparaît guère que quand le signal est très mauvais. Le seul recul significatif est de 0,9 point, en français, à 12 dB avec les évanouissements habituels.
- **La cause.** RADE v2 a été entraîné avec un écho de 2 ms seulement. Le test « canal perturbé » de ses auteurs annonce un écho de 4 ms, mais leur simulateur le laisse à 2 ms (`multipath_delay = 0.002` dans `radae.py`, jamais modifié) : seule la vitesse des évanouissements change. Avec leurs propres scripts, l'erreur de décodage est de 0,22 à 2 ms et de 1,11 à 4 ms.
- **Le nouveau décodeur** part de l'original, réentraîné environ 1 h 15 sur PC avec des échos jusqu'à 5 ms. Il compte 1,6 M de paramètres au lieu de 1,5, pour le même temps de calcul, et attend 160 ms de plus.
- **La synchronisation plus patiente** ne lâche plus au moindre doute : sur les canaux à échos, 1 à 5 synchronisations par demi-heure au lieu de 11 à 71. Seule, elle aide surtout l'anglais à -3 dB avec évanouissements, de 30,7 à 27,1. Elle ne corrige pas le défaut des échos longs.
- **Limites.** Canal simulé, rien n'a été essayé sur l'air. Aucun écho de plus de 4 ms n'a été mesuré avec le vrai récepteur. Les codecs à bits n'ont pas été mesurés sur ces échos longs. C'est un prototype en Python, qui n'est pas intégré à FreeDV.

Le décodeur, son entraînement et le mode d'emploi sont dans [`rade/`](rade/README.md).

### Ce que ce test a révélé sur Claudec

**Le mode lent se dégradait quand il tournait longtemps sans repartir à zéro. C'est corrigé.** Les autres tableaux de ce document sont mesurés phrase par phrase, codec remis à zéro à chaque fois, ce qui cachait le défaut. Ici tout s'enchaîne pendant près d'une demi-heure.

| Mode lent, parole enchaînée | avant | après |
|---|---:|---:|
| 600 bit/s, canal stable à -1 dB | 14,1 / 36,0 | **10,4** / **25,0** |
| 600 bit/s, évanouissements à 12 dB | 15,7 / 36,4 | **11,2** / **27,2** |
| 500 bit/s, sans bruit | 17,9 / 40,9 | **12,8** / **30,1** |

- **La cause** : le réseau a appris sur des extraits de quelques secondes. En parole continue, sa mémoire s'écartait en moins d'une minute de ce qu'il avait connu, au codeur comme au décodeur.
- **Le remède** : cette mémoire oublie maintenant un peu à chaque trame, avec une constante de temps de 12 secondes. Le réglage a été choisi sur les phrases de réglage. Le modèle et le format des paquets ne changent pas, et le calcul non plus.
- **Sans effet démontré sur une phrase isolée** : 12,1 / 34,9 contre 11,8 / 36,2 sur les phrases de réglage. Les autres tableaux du mode lent datent d'avant la correction et restent valables.
- RADE, Codec2 et le mode normal n'ont jamais montré ce défaut.

## Ce qu'il faut en retenir

- **Pour parler en HF, RADE v2 est nettement meilleur que tous ces codecs**, Claudec compris, en compréhension et en retard. Un codec à bits garde son intérêt pour passer par un modem existant, un réseau numérique, un relais ou un enregistrement.
- **Parmi les petits codecs à bits, le mode lent de Claudec est le plus intelligible sur ces phrases**. Il devance Codec2 700C à débit égal dans les deux langues. Il devance Codec2 500A à débit égal en français ; en anglais l'écart n'est pas démontré.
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
- **Test radio** : [`eval/radio.sh`](eval/radio.sh). RADE v2 est au commit `d0ab895`, modèle `250725`, avec son propre récepteur ; seuls deux calculs ont été accélérés, sans changer la sortie. Les codecs à bits passent par le modem OFDM et le code correcteur (224,112) de FreeDV 700D, en paquets de 160 ms. Pour 500A, c'est la chaîne `hf500a` du fork. Le mode lent à 500 bit/s utilise exactement la même.
- **Canal radio** : programme `ch` de Codec2, le même pour tous. Le rapport signal sur bruit est mesuré dans 3 kHz, sur la puissance moyenne. « Évanouissements » est le canal MPP : 0,7 Hz de vitesse, deux trajets décalés de 2 ms, le même tirage pour tous. Les phrases sont mises bout à bout : 26 minutes en français, 29 en anglais.
- **Juges du test radio** : le même juge français ; en anglais, `stt_en_fastconformer_ctc_large`, plus rapide. Les chiffres anglais de cette section ne se comparent donc pas à ceux des autres tableaux.

## Limites

- **Le mode lent joue un peu à domicile.** Il a été entraîné en partie sur LibriSpeech et sur Multilingual LibriSpeech français : d'autres locuteurs et d'autres phrases, mais le même genre d'enregistrements, des livres audio. Ce n'est pas le cas du français pour les autres codecs. L'écart pourrait être plus faible sur une autre voix ou un autre micro.
- Une reconnaissance vocale n'est pas une oreille. Aucun test d'écoute humaine n'a été fait, et le français des livres audio lus n'est pas une conversation radio.
- Les pourcentages dépendent beaucoup du juge. Avec Whisper small sur 50 autres phrases, Claudec 600 passait devant 700C (voir le [README](README.md#résultats)) ; les juges utilisés ici sont plus fiables, et c'est leur classement qu'il faut retenir.
- Rien n'a été essayé sur l'air ni sur un vrai téléphone. Le canal simulé n'a ni brouillage, ni parasites, ni ampli saturé, et les stations y sont parfaitement calées en fréquence.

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
