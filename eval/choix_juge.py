"""Quel juge différentiable prédit le mieux les mots perdus ?  Corrélation de rang entre la distance d'un juge
et les mots faux mesurés, phrase par phrase.
choix_juge.py <resultats.json de wer_nemo.py> <ref> <dossier parent des conditions> <whisper.safetensors> <condition>...

Les sons doivent être synchrones avec l'original : utiliser les conditions de diagnostic.py, pas des codecs avec retard."""
import json, os, sys; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'train'))
import numpy as np, soundfile as sf, torch; from scipy.stats import spearmanr
from juge import WhisperEnc; from train import SpecLoss
res, ref, par, wh, *C = sys.argv[1:]; R = json.load(open(res)); K = sorted(set.intersection(*[set(R[c]) for c in C]))[::2]; W = WhisperEnc(wh); L = SpecLoss(); T = tuple(t for t in (2, 4, 6, 8, 10) if t < len(W.b))
E = np.array([[(e['s'] + e['d'] + e['i']) / e['n'] for e in (R[c][k] for k in K)] for c in C])
def lire(p, n=None): x = torch.from_numpy(sf.read(p, dtype='float32')[0])[None]; return x[:, :n]
def score(nom, D): print(f'{nom:20s} global {spearmanr(D.ravel(), E.ravel())[0]:.2f}   à condition fixée {np.mean([spearmanr(a, b)[0] for a, b in zip(D, E)]):.2f}', flush=True)
Y = {(c, k): lire(f'{par}/{c}/{k}.wav') for c in C for k in K}; X = {k: lire(f'{ref}/{k}.wav') for k in K}; n = {k: min([X[k].shape[1]] + [Y[c, k].shape[1] for c in C]) for k in K}
score('écart de spectre', np.array([[float(L(Y[c, k][:, :n[k]], X[k][:, :n[k]])) for k in K] for c in C]))
with torch.no_grad(), torch.autocast('cpu', dtype=torch.bfloat16):
    fr = {k: [v[0].float() for v in W(X[k][:, :n[k]], T)] for k in K}; fy = {q: [v[0].float() for v in W(y[:, :n[q[1]]], T)] for q, y in Y.items()}
for l in range(len(T) + 1):
    s = torch.cat([fr[k][l] for k in K]).std(0).clamp_min(1e-2); score(f'Whisper, {f"couche {T[l]}" if l < len(T) else "sortie"}', np.array([[float(((fy[c, k][l] - fr[k][l]) / s).abs().clamp_max(3).mean()) for k in K] for c in C]))
