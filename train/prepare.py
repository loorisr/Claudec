"""Prépare le corpus : décode, passe en 16 kHz mono, calcule le pitch de référence (Praat).

usage: prepare.py <dossier des archives> <dossier de sortie>
Sortie, par archive : <nom>.pcm (int16), <nom>.f0 (float32, 1 valeur / 10 ms, 0 = non voisé),
<nom>.idx.npy (début, longueur en trames de chaque phrase).
"""
import io, os, sys, tarfile, glob
import multiprocessing as mp
import numpy as np, soundfile as sf
from scipy.signal import resample_poly
import parselmouth

FS, HOP = 16000, 160

def f0_track(x, nfr):
    """f0 aux instants 160*t, 0 si non voisé."""
    pad = FS // 10
    snd = parselmouth.Sound(np.pad(x, pad).astype(np.float64), FS)
    p = snd.to_pitch_ac(time_step=0.005, pitch_floor=62.0, pitch_ceiling=480.0,
                        voicing_threshold=0.40, octave_jump_cost=0.5)
    t, f = p.xs(), p.selected_array['frequency']
    want = pad / FS + np.arange(nfr) * HOP / FS
    return f[np.clip(np.round((want - t[0]) / 0.005).astype(int), 0, len(f) - 1)].astype(np.float32)

def process(raw):
    try:
        x, fs = sf.read(io.BytesIO(raw), dtype='float32')
    except Exception:
        return None
    if x.ndim > 1: x = x.mean(1)
    g = np.gcd(fs, FS)
    x = resample_poly(x, FS // g, fs // g).astype(np.float32)
    nfr = min(len(x), 15 * FS) // HOP // 4 * 4
    if nfr < 220: return None
    x = x[:nfr * HOP]
    x = x * (0.05 / (np.sqrt(np.mean(x ** 2)) + 1e-9))      # -26 dBFS
    x = x * min(1.0, 0.95 / np.abs(x).max())
    return (x * 32767).astype(np.int16), f0_track(x, nfr)

def raws(path):
    if path.endswith('.parquet'):
        import pyarrow.parquet as pq
        for b in pq.ParquetFile(path).iter_batches(64, columns=['audio']):
            for a in b['audio'].to_pylist(): yield a['bytes']
    else:
        with tarfile.open(path) as t:
            for m in t:
                if m.name.endswith('.wav'): yield t.extractfile(m).read()

if __name__ == '__main__':
    src, dst = sys.argv[1:3]
    os.makedirs(dst, exist_ok=True)
    with mp.Pool(4) as pool:
        for path in sorted(glob.glob(src + '/*.parquet') + glob.glob(src + '/*.tar.gz')):
            name = os.path.join(dst, os.path.basename(path).split('.')[0]); idx = []; pos = 0
            with open(name + '.pcm', 'wb') as fa, open(name + '.f0', 'wb') as fp:
                for r in pool.imap(process, raws(path), chunksize=8):
                    if r is None: continue
                    fa.write(r[0].tobytes()); fp.write(r[1].tobytes())
                    idx.append((pos, len(r[1]))); pos += len(r[1])
            np.save(name + '.idx.npy', np.array(idx))
            print(name, len(idx), 'phrases', round(pos / 360000, 2), 'h', flush=True)
