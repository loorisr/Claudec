# Pistes

Ce document contient deux choses : l'[architecture recommandée](#architecture-recommandée) d'après nos essais, puis une idée de [codec plus petit, inspiré de Codec2](#la-variante-plus-petite--pourquoi-cette-piste).

État de cette idée au 27 décembre 2026 : **notée, rien n'est lancé.**

> **Mise à jour.** Cette idée a été écrite avant la fin de l'entraînement du mode lent. Depuis, le [mode lent](COMPARAISON.md) devance 500A à débit égal en français (30,2 % contre 35,1 %) et avec des bits faux dans les deux langues. L'intérêt de cette piste est donc surtout la taille : faire aussi bien avec environ 1 M de paramètres. Il faudrait maintenant battre le mode lent, pas seulement 500A.

## Architecture recommandée

Recommandation tirée de tous les essais, au 27 décembre 2026. C'est pour l'essentiel celle du [mode lent](README.md#sous-700-bits). La suite du document décrit une variante plus petite, pas encore essayée. Sauf mention contraire, les chiffres sont des mots faux sur les phrases de test (anglais / français) ; détails dans [COMPARAISON.md](COMPARAISON.md).

| Choix | Pourquoi |
|---|---|
| **Synthèse classique**, impulsions et bruit filtrés, pilotée par un réseau | Avec des réglages idéaux, elle ne perd rien de mesurable sur 20 phrases ([ci-dessous](#où-se-perdent-les-mots)). Le codec entier tient dans 3 % d'un cœur de PC. |
| **Petit réseau récurrent**, de 1 à 8 M de paramètres | Le mode lent en a 7,7 M. 500A va déjà loin avec 0,6 M. |
| **Paquets de 80 ms**, environ 150 ms de retard | Le mode lent et 500A font ce choix. Le retard reste acceptable en alternat. |
| **500 à 600 bit/s de voix** | 600 : 6,5 % / 24,7 %. 700 n'apporte rien de démontré. 300 perd trop de mots : 19,9 % / 48,4 %. |
| **Bits rangés par importance**, décodeur à décisions souples | On protège mieux les premiers bits et on change de débit d'un paquet à l'autre. |
| **Erreurs radio simulées pendant l'entraînement** | Avec 3 % de bits faux, le mode lent à 600 bit/s reste à 9,3 % / 32,1 %. |
| **Entraînement en deux phases** : les réglages, puis le son avec un juge | Un premier essai sans cette méthode donnait 23,7 % / 51,8 % à 600 bit/s sur les phrases de réglage. Avec elle, le modèle final y donne 10,0 % / 30,4 %. |

### Sur l'air

**Envoyer 500 à 600 bit/s de voix et donner le reste du débit à un code correcteur**, plutôt qu'à plus de voix.

Le fork [loorisr/codec2](https://github.com/loorisr/codec2#500a-over-hf-radio-channels) l'a déjà vérifié en simulation : même modem, même puissance, même largeur de bande, donc plus de protection pour 500A que pour 700C. Sur un mauvais canal HF (MPP : évanouissements de 0,7 Hz, échos de 2 ms), 500A à 2 dB de rapport signal sur bruit obtient les mêmes notes de qualité que 700C à 12 dB.

Entre 500 et 600 bit/s, 600 l'emporte dès que le signal n'est pas très faible : jusqu'à -1 dB sur canal stable, 3 dB avec évanouissements ([mesures](COMPARAISON.md#sur-lair-face-à-rade)).

### Ce qu'on ne sait pas

- **La part de chaque choix.** Entre le mode normal et le mode lent, la durée des paquets, la taille du réseau et l'entraînement ont changé en même temps. Le mode normal progresserait peut-être beaucoup avec la même méthode.
- **D'où vient la résistance aux erreurs.** Le décodeur de 500A a lui aussi appris avec des bits faux, et il monte pourtant à 23,2 % / 56,4 %. L'entraînement n'explique donc pas tout. Deux différences possibles, non testées : le codeur de Claudec apprend lui aussi avec les erreurs, et chacun de ses bits est indépendant. Dans le fork, entraîner le codeur avec des erreurs avait donné un moins bon résultat.
- **La hauteur codée à part**, comme dans Codec2. Elle n'aide pas à comprendre les mots, mais serait plus facile à protéger.
- **L'écoute humaine et l'essai sur l'air.** Ni l'un ni l'autre n'a été fait.

### L'autre voie : RADE

[RADE](https://freedv.org/radio-autoencoder/), dans FreeDV, ne passe pas par des bits : le réseau produit directement les symboles radio, avec des [valeurs continues](https://arxiv.org/abs/2505.06671). Le projet annonce une voix de 8 kHz de bande audio, dans 820 Hz de bande radio pour la version 2, jusqu'à -5 dB de rapport signal sur bruit.

**Testé depuis, il gagne nettement** sur canal HF simulé ([mesures](COMPARAISON.md#sur-lair-face-à-rade)) : avec évanouissements à 3 dB, 7,2 % / 16,9 % de mots faux, contre 17,2 % / 33,3 % pour le mode lent à 600 bit/s.

- **RADE** est donc le meilleur choix si le seul but est la phonie en HF, avec un modem dédié.
- **Un codec à bits** comme Claudec reste nécessaire pour passer par un modem existant, un réseau numérique, un relais ou un enregistrement.

### Par quoi continuer

1. **Écouter** le mode lent sur de vraies voix de radio, avec micro et bruit de station.
2. **Porter plus loin le récepteur de RADE amélioré.** Un décodeur réentraîné corrige déjà [son défaut sur les échos longs](COMPARAISON.md#améliorer-rade-v2--les-échos-longs), sans toucher à l'émetteur. Restent l'essai sur l'air, une version C pour FreeDV et des échos de plus de 5 ms. Sur les canaux habituels, le gain est faible : là, il faudrait sans doute changer aussi le signal émis, par exemple étaler chaque son plus longtemps contre les évanouissements.
3. Ensuite seulement, décider si la variante plus petite décrite ci-dessous vaut l'effort.

## La variante plus petite : pourquoi cette piste

Le mode 500A du fork [loorisr/codec2](https://github.com/loorisr/codec2) se fait mieux comprendre que Claudec 600, avec un débit plus faible et un réseau sept fois plus petit. Mots faux sur les phrases de test, liaison propre (intervalles à 95 %, détails dans [COMPARAISON.md](COMPARAISON.md)) :

| Codec | Débit | Paramètres | Anglais | Français |
|---|---:|---:|---:|---:|
| Original | | | 1,4 % | 4,9 % |
| ClariCodec streaming RL | 300 bit/s | 297 M | 4,2 % [3,5 ; 5,0] | 30,0 % [27 ; 33] |
| Codec2 700C | 700 bit/s | aucun réseau | 8,4 % [6,8 ; 10,2] | 37,5 % [33,7 ; 41,3] |
| Codec2 500A (fork) | 500 bit/s | 0,6 M | 10,0 % [8,3 ; 11,9] | 35,1 % [31,8 ; 38,5] |
| Claudec, mode normal | 600 bit/s | 4,2 M | 11,0 % [9,4 ; 12,7] | 39,7 % [36,2 ; 43,2] |

Comparé phrase par phrase, 500A devance Claudec 600 de 4,6 points en français [1,7 ; 7,4]. En anglais, l'écart d'un point n'est pas significatif.

**Mais 500A résiste moins bien aux erreurs.** Avec 3 % de bits faux et sans code correcteur, Claudec 600 repasse devant en français, de 8,3 points [4,9 ; 11,7]. Pour la radio, c'est essentiel : la nouvelle version devra garder cette résistance.

Son entraînement est aussi très court : 1 500 puis 420 secondes d'après ses commandes. Il apprend sur les réglages du synthétiseur, jamais sur le son.

## Où se perdent les mots

Trois mesures orientent la conception.

1. **Pas dans la synthèse.** Avec des réglages idéaux, le synthétiseur de Claudec donne 9,7 % de mots faux sur 20 phrases françaises, contre 9,9 % pour l'original. Script : [`eval/diagnostic.py`](eval/diagnostic.py).
2. **Pas dans la hauteur de la voix.** À 600 bit/s, 8 % des trames voisées sont à plus d'un demi-ton. Les corriger ne change presque rien, sur 40 phrases par langue. Script : [`eval/hauteur.py`](eval/hauteur.py).

   | Hauteur utilisée | Anglais | Français |
   |---|---:|---:|
   | Décodée des bits | 16,6 % | 48,7 % |
   | Vraie, mesurée sur l'original | 15,8 % | 48,4 % |
   | Écart, intervalle à 95 % | -0,8 [-3,5 ; +1,5] | -0,2 [-2,7 ; +2,2] |

3. **Dans l'enveloppe**, donc : la forme du son, qui distingue les voyelles et les consonnes. C'est là qu'il faut mettre les bits et l'effort d'apprentissage.

Ces trois mesures viennent du jeu de réglage, plus difficile que le jeu de test : ne pas les comparer au premier tableau.

## La conception proposée

### Ce qu'on garde de Codec2 et du fork

- **Des réglages explicites.** Hauteur, enveloppe et voisement sont séparés, au lieu d'être mélangés dans les bits.
- **La hauteur sur 7 bits, à part.** Elle ne fait pas gagner de mots, mais elle se protège facilement avec un code correcteur, et une erreur de hauteur s'entend.
- **Un petit réseau** pour l'enveloppe seulement, avec des nombres codés sur plusieurs bits en code Gray.
- **Un entraînement sur les réglages**, sans fabriquer le son, avec plus de poids sur les trames fortes et les pics.
- **Un codeur figé, puis un décodeur entraîné seul aux erreurs.** On peut ensuite améliorer le décodeur sans changer le sens des bits : les anciennes stations restent compatibles.

### Ce qu'on améliore

| | Codec2 500A | Proposition |
|---|---|---|
| Bande audio | 4 kHz, 20 amplitudes | 8 kHz, 40 bandes : le haut du spectre porte les « s », « f » et « ch » |
| Voisement | oui ou non pour toute la trame | par bande : une voix soufflée ou un « z » mêlent les deux |
| Débit | 500 bit/s fixe | 300 à 700 bit/s, paquets qu'on peut couper |
| Parole d'entraînement | environ 28 h | environ 120 h, dont 66 h de français |
| Erreurs de transmission | 56 % de mots faux en français à 3 % de bits faux | au moins aussi bien que Claudec 600 (48 %) |
| Finition du décodeur | erreurs de transmission | erreurs, puis juge Whisper |
| Paramètres | 0,6 M | environ 1 M |
| Retard total | environ 180 ms | moins de 200 ms |

Répartition envisagée, par paquet de 80 ms :

| Débit | Hauteur | Enveloppe et voisement |
|---:|---:|---:|
| 300 bit/s | 7 bits | 17 bits |
| 500 bit/s | 7 bits | 33 bits, comme 500A |
| 700 bit/s | 7 bits | 49 bits |

### Ce qu'on peut en attendre

- **Objectif :** faire mieux que 700C et 500A dans les deux langues, sur les phrases de test, avec et sans bits faux.
- **Peu probable :** rejoindre ClariCodec, qui a 300 fois plus de paramètres.
- **Risques :** à débit égal, une bande audio deux fois plus large demande de décrire plus de choses avec les mêmes bits, et les paquets qu'on peut couper coûtent un peu de qualité au débit le plus haut. Il faudra mesurer les deux choix séparément.

## Si on se lance

1. Arrêter ou finir le mode lent : la machine d'entraînement n'a que 4 cœurs, deux entraînements se gêneraient.
2. Extraire les réglages des 120 h de parole, une seule fois.
3. Entraîner codeur et décodeur sans erreurs de transmission, puis le décodeur seul avec erreurs.
4. Mesurer sur le jeu de réglage. Essayer 4 et 8 kHz, débit fixe et variable.
5. Affiner le décodeur avec le juge.
6. Une seule mesure finale sur le jeu de test, puis version C si le résultat est bon.

**Condition d'arrêt :** si, à 500 bit/s, l'étape 4 ne bat pas 500A sur le jeu de réglage (13,7 % en anglais, 40,4 % en français), la piste est abandonnée. Attention à l'anglais : 500A a été entraîné sur Mini LibriSpeech `dev-clean-2`, extrait du corpus d'où vient ce jeu de réglage. Il peut donc y être avantagé. Le jeu de test n'a pas ce problème.

## De quoi s'inspire l'entraînement du mode lent ?

Le mode lent emprunte aux deux :

| Élément | Origine |
|---|---|
| Synthèse : impulsions et bruit dans un filtre | vocodeurs classiques, même famille que Codec2 |
| Première phase, sur les réglages et sans fabriquer le son | Codec2 500A |
| Écart pondéré vers les sons forts | Codec2 500A ; pondération choisie avec [`eval/choix_ecart.py`](eval/choix_ecart.py) |
| Paquets de 80 ms | 500A et ClariCodec font ce choix tous les deux |
| Deuxième phase : viser les mots compris, avec un juge | l'idée vient de ClariCodec, la méthode est différente |
| Bits rangés par importance, un signe par bit | propre à Claudec |
| Hauteur et enveloppe mélangées dans les mêmes bits | propre à Claudec ; c'est ce que cette piste changerait |

ClariCodec compte les mots faux d'une reconnaissance vocale et apprend par renforcement. Le mode lent compare plutôt ce que Whisper perçoit dans l'original et dans le son décodé, ce qui demande beaucoup moins de calcul.
