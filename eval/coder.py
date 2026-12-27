"""Passe un dossier de WAV 16 kHz dans un codec (codage puis décodage) ; sortie en 16 kHz.
coder.py claudec <binaire claudec> <entrée> <sortie> [options de « claudec sim » : -b 600 -e .03 ou -l -b 500 ...]
coder.py codec2 <dossier de c2enc et c2dec> <entrée> <sortie> <mode : 700C, 500A...> [taux de bits faux]"""
import glob, os, subprocess as sp, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
import numpy as np, soundfile as sf
from scipy.signal import resample_poly
quoi, exe, src, dst, *opt = sys.argv[1:]; os.makedirs(dst, exist_ok=True); FIN = 3840          # 240 ms de silence : rien n'est coupé par le retard du codec
pcm = lambda v: np.round(np.clip(v, -1, 1) * 32767).astype('<i2')
def claudec(x): return np.frombuffer(sp.run([exe, 'sim', *opt], input=pcm(x).tobytes(), stdout=sp.PIPE, check=True).stdout, '<i2') / 32768
def codec2(x):
    with tempfile.TemporaryDirectory() as t:
        pcm(resample_poly(x, 1, 2)).tofile(t + '/a'); q = dict(stdout=sp.DEVNULL, stderr=sp.DEVNULL, check=True)
        sp.run([exe + '/c2enc', opt[0], t + '/a', t + '/b'], **q); sp.run([exe + '/c2dec', opt[0], t + '/b', t + '/c', *(['--ber', opt[1]] if len(opt) > 1 else [])], **q)
        return resample_poly(np.fromfile(t + '/c', '<i2') / 32768, 2, 1)
def job(f):
    x, fs = sf.read(f); assert fs == 16000
    sf.write(f'{dst}/{os.path.basename(f)}', np.clip({'claudec': claudec, 'codec2': codec2}[quoi](np.pad(x, (0, FIN))), -1, 1), 16000, subtype='PCM_16')
with ThreadPoolExecutor(int(os.environ.get('FILS', os.cpu_count()))) as p: print(dst, len(list(p.map(job, sorted(glob.glob(src + '/*.wav'))))), 'phrases')
