"""Tirage de segments, augmentation (gain, égalisation, bande étroite, bruits de station radio), impulsions."""
import glob, os, threading, queue
import numpy as np, numba as nb, torch
FS, HOP = 16000, 160

K = np.arange(-8, 8)
def _sinc_table(n=256):
    t = K[None] + 1 - np.arange(n)[:, None] / n          # position fractionnaire
    return (np.sinc(t) * (0.5 + 0.5 * np.cos(np.pi * t / 9.0))).astype(np.float32)
SINC = _sinc_table()

@nb.njit(cache=True, fastmath=True)
def pulse_train(f0, phase, sinc):
    """f0 par trame (T,) -> train d'impulsions à bande limitée de spectre unitaire (T*160,)"""
    T = len(f0); n = T * 160; y = np.zeros(n + 16, np.float32); prev = f0[0]
    for t in range(T):
        for i in range(160):
            f = prev + (f0[t] - prev) * (i + 1) / 160
            phase += f / 16000
            if phase >= 1:
                phase -= 1
                k = int(phase / (f / 16000) * 256); k = 255 if k > 255 else k
                a = np.sqrt(16000 / f)
                for j in range(16): y[t * 160 + i + j] += a * sinc[k, j]
        prev = f0[t]
    return y[:n]

def fill_f0(f0):
    v = f0 > 0
    if not v.any(): return np.full_like(f0, 120.0)
    i = np.arange(len(f0))
    return np.exp(np.interp(i, i[v], np.log(f0[v]))).astype(np.float32)

class Corpus:
    def __init__(s, root, names, rng):
        s.rng = rng; s.src = []; w = []
        for n in names:
            b = os.path.join(root, n)
            s.src.append((np.memmap(b + '.pcm', np.int16, 'r'), np.memmap(b + '.f0', np.float32, 'r'), np.load(b + '.idx.npy')))
            w.append(s.src[-1][2][:, 1].sum() ** 0.7)        # surpondère les petites langues
        s.p = np.array(w) / sum(w)
    def segment(s, T):
        a, f, idx = s.src[s.rng.choice(len(s.src), p=s.p)]
        while True:
            o, n = idx[s.rng.integers(len(idx))]
            if n > T: break
        o += s.rng.integers(n - T)
        # f0 en avance d'une trame : la synthèse de la trame t s'étend jusqu'à l'instant t+1
        return a[o * HOP:(o + T) * HOP].astype(np.float32) / 32768, np.array(f[o + 1:o + 1 + T])

def smooth_gain(rng, n, db):
    f = np.fft.rfftfreq(n, 1 / FS); p = np.log1p(np.array([0, 150, 400, 1000, 2200, 4500, 8000]) / 500)
    return 10 ** (np.interp(np.log1p(f / 500), p, rng.uniform(-db, db, len(p))) / 20)

def make_noise(rng, n, corpus, T):
    kind = rng.integers(5); f = np.fft.rfftfreq(n, 1 / FS); t = np.arange(n) / FS
    if kind == 0 and corpus is not None:                    # brouhaha
        x = sum(corpus.segment(T)[0] for _ in range(4))
    else:                                                   # souffle coloré
        S = (rng.standard_normal(len(f)) + 1j * rng.standard_normal(len(f))) * (1 + f / 100) ** -rng.uniform(0, 1.2)
        x = np.fft.irfft(S * smooth_gain(rng, n, 8), n)
        x /= x.std() + 1e-9
        if kind == 1:                                       # secteur / ventilateur
            f1 = rng.choice([50, 60, rng.uniform(80, 250)])
            x = 0.3 * x + sum(rng.uniform(0, 1) / k * np.sin(2 * np.pi * (f1 * k * t + rng.random())) for k in range(1, 8))
        if kind == 2:                                       # porteuse / télégraphie
            key = np.repeat(rng.integers(0, 2, n // 960 + 1), 960)[:n] if rng.random() < .5 else 1
            x = 0.5 * x + key * np.sin(2 * np.pi * rng.uniform(300, 2500) * t)
    return x.astype(np.float32)

def make_batch(c, B, T, aug=True):
    rng = c.rng; n = T * HOP
    X = np.empty((B, n), np.float32); Y = np.empty_like(X); P = np.empty_like(X); F0 = np.empty((B, T), np.float32)
    f = np.fft.rfftfreq(n, 1 / FS)
    for b in range(B):
        y, f0 = c.segment(T)
        if aug:
            H = np.ones(len(f))
            if rng.random() < .5: H = H * smooth_gain(rng, n, 6)
            if rng.random() < .2:                           # audio venant d'un poste BLU / FM
                lo, hi = rng.uniform(100, 350), rng.choice([2400, 2700, 3000, 3400, 4000])
                H = H / np.sqrt(1 + (lo / np.maximum(f, 1)) ** 8) / np.sqrt(1 + (f / hi) ** 40)
            y = np.fft.irfft(np.fft.rfft(y) * H, n) * 10 ** (rng.uniform(-14, 8) / 20)
            y = (y * min(1, .98 / (np.abs(y).max() + 1e-9))).astype(np.float32)
        x = y
        if aug and rng.random() < .35:
            v = make_noise(rng, n, c, T)
            x = y + v * (0.05 * 10 ** (-rng.uniform(3, 35) / 20) / (v.std() + 1e-9)) * (y.std() / .05 + .05)
        X[b] = x; Y[b] = y; F0[b] = f0; P[b] = pulse_train(fill_f0(f0), rng.random(), SINC)
    return [torch.from_numpy(a) for a in (X, Y, P, F0)]

class Loader:
    def __init__(s, root, names, B, T, seed=0, workers=1, aug=True):
        s.q = queue.Queue(6)
        for w in range(workers):
            c = Corpus(root, names, np.random.default_rng(seed + w))
            threading.Thread(target=s.run, args=(c, B, T, aug), daemon=True).start()
    def run(s, *a):
        while True: s.q.put(make_batch(*a))
    def __next__(s): return s.q.get()
