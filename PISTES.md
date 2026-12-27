# Pistes : un codec inspiré de Codec2, en mieux

État au 27 décembre 2026 : **idée notée, rien n'est lancé.**

> **Mise à jour.** Ce document a été écrit avant la fin de l'entraînement du mode lent. Depuis, le [mode lent](COMPARAISON.md) devance 500A à débit égal en français (30,2 % contre 35,1 %) et avec des bits faux dans les deux langues. L'intérêt de cette piste est donc surtout la taille : faire aussi bien avec environ 1 M de paramètres. Il faudrait maintenant battre le mode lent, pas seulement 500A.

## Pourquoi cette piste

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
