"""Banc d'essai avec le binaire C (et c2enc/c2dec s'ils sont installés).
bench.py <claudec> <dossier de WAV 16 kHz> <sortie>   puis metrics.py sur les dossiers produits."""
import sys, os, glob, subprocess as sp, tempfile
from concurrent.futures import ThreadPoolExecutor
import numpy as np, soundfile as sf
from scipy.signal import resample_poly
exe, src, out = sys.argv[1:4]
CFG = {f'cld_{b}': ['-b', str(b)] for b in (400, 600, 800, 1200, 1600, 2400, 3200)}
CFG |= {'cld_600_ber3': ['-b', '600', '-e', '.03'], 'cld_600_perte10': ['-b', '600', '-p', '.1'], 'cld_600_bruit': ['-b', '600'], 'cld_1600_ber1': ['-b', '1600', '-e', '.01'], 'cld_1600_ber3': ['-b', '1600', '-e', '.03'], 'cld_1600_ber5': ['-b', '1600', '-e', '.05'],
        'cld_1600_perte10': ['-b', '1600', '-p', '.1'], 'cld_1600_0dB': ['-b', '1600', '-s', '0'], 'cld_1600_bruit': ['-b', '1600'], 'bruit': None}
C2 = {f'c2_{m}': (m, 0) for m in ('700C', '1300', '3200')} | {'c2_1300_ber1': ('1300', .01), 'c2_1300_ber3': ('1300', .03), 'c2_1300_bruit': ('1300', 0), 'c2_700C_ber3': ('700C', .03), 'c2_700C_bruit': ('700C', 0)}

def noisy(x, k):                                        # bruit rose à 10 dB de rapport signal à bruit
    g = np.random.default_rng(k); f = np.fft.rfftfreq(len(x), 1 / 16000)
    v = np.fft.irfft((g.standard_normal(len(f)) + 1j * g.standard_normal(len(f))) / np.sqrt(1 + f / 50), len(x))
    return x + v * x.std() / v.std() * 10 ** -.5
def job(a):
    i, f = a; x, _ = sf.read(f); n = os.path.basename(f); pcm = lambda v: np.round(np.clip(v, -1, 1) * 32767).astype('<i2').tobytes()
    for c, o in CFG.items():
        v = noisy(x, i) if c.endswith('bruit') else x
        y = v if o is None else np.frombuffer(sp.run([exe, 'sim', *o], input=pcm(v), stdout=sp.PIPE, check=True).stdout, '<i2') / 32768
        sf.write(f'{out}/{c}/{n}', y, 16000, subtype='PCM_16')
    for c, (m, ber) in C2.items():
        v = resample_poly(noisy(x, i) if c.endswith('bruit') else x, 1, 2)
        with tempfile.TemporaryDirectory() as t:
            open(t + '/a', 'wb').write(pcm(v)); q = dict(stdout=sp.DEVNULL, stderr=sp.DEVNULL)
            sp.run(['c2enc', m, t + '/a', t + '/b'], **q); sp.run(['c2dec', m, t + '/b', t + '/c', *(['--ber', str(ber)] if ber else [])], **q)
            sf.write(f'{out}/{c}/{n}', np.fromfile(t + '/c', '<i2') / 32768, 8000, subtype='PCM_16')
for c in [*CFG, *C2]: os.makedirs(f'{out}/{c}', exist_ok=True)
with ThreadPoolExecutor(4) as p: list(p.map(job, enumerate(sorted(glob.glob(src + '/*.wav')))))
print(*[f'{out}/{c}' for c in [*CFG, *C2]])
