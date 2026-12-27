"""Retard ajouté par un codec : décalage entre l'original et le son décodé, plus la durée d'un paquet.
latence.py <ref> <dossier> <durée du paquet en ms>"""
import glob, os, sys, numpy as np, soundfile as sf
env = lambda v: np.log(np.sqrt(np.convolve(v ** 2, np.ones(160) / 160)[:len(v)][::16]) + 1e-3); D = []
for f in sorted(glob.glob(sys.argv[1] + '/*.wav'))[:40]:
    a, b = [env(sf.read(p)[0][:64000]) for p in (f, f'{sys.argv[2]}/{os.path.basename(f)}')]; n = min(len(a), len(b)); a, b = a[:n] - a[:n].mean(), b[:n] - b[:n].mean()
    D.append(int(np.argmax([np.dot(a[:n - k], b[k:]) for k in range(400)])))
print(f'décalage {np.median(D):.0f} ms + paquet {sys.argv[3]} ms = {np.median(D) + float(sys.argv[3]):.0f} ms')
