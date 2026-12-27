"""Quel écart de spectre suit le mieux les mots perdus ?  Compare des pondérations de l'écart en décibels.
choix_ecart.py <resultats.json de wer_nemo.py> <ref> <dossier parent des conditions> <condition>...

Affiche la corrélation de rang par langue (1 = parfait, 0 = aucun rapport), puis le classement des conditions.
Les sons doivent être synchrones avec l'original : utiliser les conditions de diagnostic.py."""
import json, os, sys; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'train'))
import numpy as np, soundfile as sf, torch; from scipy.stats import spearmanr
from model import *
res, ref, par, *C = sys.argv[1:]; R = json.load(open(res)); K = sorted(set.intersection(*[set(R[c]) for c in C])); F_ = Features(); torch.set_num_threads(int(os.environ.get('OMP_NUM_THREADS', os.cpu_count())))
lire = lambda p: F_(torch.from_numpy(sf.read(p, dtype='float32')[0])[None])[0, :, :NB] * 4 - 9                 # log-énergie par bande, toutes les 10 ms
X = {k: lire(f'{ref}/{k}.wav') for k in K}; Y = {(c, k): lire(f'{par}/{c}/{k}.wav') for c in C for k in K}
E = np.array([[(e['s'] + e['d'] + e['i']) / e['n'] for e in (R[c][k] for k in K)] for c in C]); L = {l: [i for i, k in enumerate(K) if R[C[0]][k]['langue'] == l] for l in ('en', 'fr')}
def score(nom, f):
    D = np.array([[float(f(Y[c, k][:len(X[k])], X[k][:len(Y[c, k])])) for k in K] for c in C])
    print(f'{nom:28s}' + ''.join(f'  {l} {spearmanr(D[:, i].ravel(), E[:, i].ravel())[0]:.2f} (conditions {spearmanr(D[:, i].mean(1), E[:, i].mean(1))[0]:.2f})' for l, i in L.items() if i), flush=True)
def ecart(g, p=1): return lambda y, x: (((y - x).abs() ** p * (w := torch.exp(g * (x - x.max())))).sum() / w.sum()) ** (1 / p)
score('sans pondération', ecart(0))
for g in (.3, .5, .7, 1.): score(f'énergie^{g}', ecart(g))
for g in (.3, .5, .7): score(f'énergie^{g}, au carré', ecart(g, 2))
