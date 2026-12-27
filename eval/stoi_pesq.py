"""STOI et PESQ large bande, retard du codec retiré.  stoi_pesq.py <ref> <dossier>..."""
import glob, os, sys; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'train'))
import numpy as np, soundfile as sf; from pesq import pesq; from pystoi import stoi; from metrics import align
from multiprocessing import Pool
def job(a):
    f, d = a; r, _ = sf.read(f); y, _ = sf.read(f'{d}/{os.path.basename(f)}'); r, y = align(r, y); return stoi(r, y, 16000), pesq(16000, r, y, 'wb', on_error=1)
if __name__ == '__main__':
    with Pool(int(os.environ.get('FILS', os.cpu_count()))) as p:
        for d in sys.argv[2:]: v = p.map(job, [(f, d) for f in sorted(glob.glob(sys.argv[1] + '/*.wav')) if os.path.exists(f'{d}/{os.path.basename(f)}')]); s, q = np.mean(v, 0); print(f'{os.path.basename(d.rstrip("/")):24s} STOI {s:.3f}  PESQ {q:.3f}  ({len(v)} phrases)', flush=True)
