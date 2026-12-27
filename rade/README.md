# Décodeur amélioré pour RADE v2

[RADE v2](https://github.com/drowe67/radae) s'effondre quand l'écho radio dépasse environ 3 ms : son décodeur n'a appris qu'avec des échos de 2 ms. `decodeur.pt` est ce décodeur réentraîné avec des échos jusqu'à 5 ms. Mesures : [COMPARAISON.md](../COMPARAISON.md#améliorer-rade-v2--les-échos-longs).

- **Rien ne change à l'émission.** Le signal est celui de RADE v2 ; seul le récepteur change.
- **1,6 M de paramètres**, contre 1,5 M pour l'original. Le fichier pèse 3,3 Mo.
- **160 ms de retard en plus** : le décodeur attend quatre trames de 40 ms avant de répondre.
- **Prototype en Python.** Il décode ici des enregistrements entiers. Il n'est pas intégré à FreeDV et n'a pas été essayé sur l'air.

| Fichier | Rôle |
|---|---|
| `decodeur.pt` | poids en demi-précision |
| `recepteur.py` | le décodeur, et un canal HF simulé assez rapide pour entraîner sur PC |
| `reglages.py` | prépare le corpus : réglages du vocodeur de RADE |
| `entraine.py` | l'entraînement, codeur d'origine figé |
| `message-auteurs.md` | message en anglais pour signaler le défaut aux auteurs de RADE ; pas encore envoyé |
| `LICENCE-RADE` | licence de RADE (BSD, 2 clauses), dont ces poids sont dérivés |

## L'essayer

Il faut RADE, construit au commit `d0ab895`, et les outils de [`eval/radio.sh`](../eval/radio.sh).

```sh
C2=... RADE=... EVAN=... SYNCHRO=1 DECODEUR=rade/decodeur.pt SUFFIXE=_n \
  python3 eval/radio.py phrases/ sortie/ rade2 mpd:6 echo4:6 mpp:3
```

`SYNCHRO=1` rend aussi la synchronisation plus patiente. Sans `SYNCHRO` ni `DECODEUR`, le banc utilise le récepteur d'origine.

## Le réentraîner

```sh
export RADE=/chemin/vers/radae
python3 rade/reglages.py corpus/ reglages/ mls_fr_00 ls360_0000      # archives de train/prepare.py
python3 rade/entraine.py reglages/ corpus/ decodeur.pt --minutes 45
```

Le décodeur fourni a été obtenu en deux temps, environ 1 h 15 au total sur 4 cœurs sans carte graphique : 500 pas avec un canal plus simple et un juge de compréhension, puis 45 minutes avec ce script. Un étage de correction supplémentaire, présent pendant l'entraînement, a été retiré : il ne changeait pas l'erreur. `entraine.py` refait la seconde partie depuis le décodeur d'origine et donnera un résultat proche, pas identique.
