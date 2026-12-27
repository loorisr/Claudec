"""Fabrique un jeu de phrases à partir d'un corpus Parquet (LibriSpeech, Multilingual LibriSpeech).
jeux.py <corpus.parquet> <langue en|fr> <sortie> [--n 120] [--min 5] [--max 14] [--graine 11] [--liste identifiants.txt]

Écrit <sortie>/ref/<identifiant>.wav, meta.json (textes, langue) et ref.trn (format de ClariCodec).
Relancer avec une autre langue sur le même dossier complète le jeu. --liste reprend des phrases précises."""
import argparse, io, json, os, random
import numpy as np, pyarrow.parquet as pq, soundfile as sf
from scipy.signal import resample_poly
a = argparse.ArgumentParser(); a.add_argument('corpus'); a.add_argument('langue'); a.add_argument('sortie')
a.add_argument('--n', type=int, default=120); a.add_argument('--min', type=float, default=5); a.add_argument('--max', type=float, default=14)
a.add_argument('--graine', type=int, default=11); a.add_argument('--liste'); a = a.parse_args()
t = pq.read_table(a.corpus); ids = [str(i) for i in t['id'].to_pylist()]; txt = 'text' if 'text' in t.column_names else 'transcript'
if a.liste: pos = {k: i for i, k in enumerate(ids)}; I = [pos[l.split()[0]] for l in open(a.liste) if l.strip()][:a.n]; a.min, a.max = 0, 1e9
else: I = list(range(t.num_rows)); random.Random(a.graine).shuffle(I)
os.makedirs(a.sortie + '/ref', exist_ok=True); mf = a.sortie + '/meta.json'; M = json.load(open(mf)) if os.path.exists(mf) else {}
n, sec, loc = 0, 0, set()
for i in I:
    r = t.slice(i, 1).to_pylist()[0]; x, fs = sf.read(io.BytesIO(r['audio']['bytes']))
    if not a.min <= len(x) / fs <= a.max: continue
    if fs != 16000: g = np.gcd(fs, 16000); x = resample_poly(x, 16000 // g, fs // g)
    x = x * min(1, .95 / np.abs(x).max()); sf.write(f'{a.sortie}/ref/{ids[i]}.wav', x, 16000, subtype='PCM_16')
    M[ids[i]] = dict(langue=a.langue, texte=r[txt].lower()); n += 1; sec += len(x) / 16000; loc.add(str(r['speaker_id']))
    if n == a.n: break
json.dump(M, open(mf, 'w'), ensure_ascii=False, indent=0)
open(a.sortie + '/ref.trn', 'w').write(''.join(f"{v['texte']} ({k})\n" for k, v in M.items()))
print(f'{n} phrases, {sec/60:.1f} min, {len(loc)} locuteurs')
