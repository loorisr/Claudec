"""Mesures objectives. metrics.py <réf> <sig_bak_ovr.onnx> <dossier>...
PESQ large bande et bande étroite, ESTOI (retard compensé), DNSMOS P.835 (SIG/OVRL prédits). Intelligibilité : voir wer.py."""
import sys, os, glob, json, re, unicodedata, warnings; warnings.filterwarnings('ignore')
import numpy as np, soundfile as sf, torch
from scipy.signal import resample_poly
from pesq import pesq; from pystoi import stoi

def align(r, y):
    n = min(len(r), len(y)); e = lambda v: np.convolve(np.abs(v[:n]), np.ones(80) / 80, 'same')[::8]
    a, b = e(r), e(y); a = a - a.mean(); b = b - b.mean(); N = 2 * len(a)
    c = np.fft.irfft(np.fft.rfft(b, N) * np.conj(np.fft.rfft(a, N))); c[2000 // 8 * 4:-2000 // 8] = -1e9
    d = int(np.argmax(c)); d = (d - N if d > N // 2 else d) * 8
    y = np.concatenate([np.zeros(max(0, -d)), y[max(0, d):]]); n = min(len(r), len(y)); return r[:n], y[:n]
SIG = np.poly1d([-0.08397278, 1.22083953, 0.0052439]); OVR = np.poly1d([-0.06766283, 1.11546468, 0.04602535])
def norm(s):
    return re.sub(r"[^\w]+", ' ', unicodedata.normalize('NFC', s.lower())).split()

if __name__ == '__main__':
    ref, um = sys.argv[1:3]; dirs = sys.argv[3:]
    torch.set_num_threads(int(os.environ.get('OMP_NUM_THREADS', 1)))
    import onnxruntime as ort; o = ort.SessionOptions(); o.intra_op_num_threads = 1
    U = ort.InferenceSession(um, o)
    for d in dirs:
        P, Q, S, M = [], [], [], []
        for f in sorted(glob.glob(ref + '/*.wav')):
            k = os.path.basename(f)[:-4]; r, _ = sf.read(f); y, fs = sf.read(f'{d}/{k}.wav')
            if fs == 8000:
                y = resample_poly(y, 2, 1)
            r, y = align(r, y)
            try: P.append(pesq(16000, r, y, 'wb')); Q.append(pesq(8000, resample_poly(r, 1, 2), resample_poly(y, 1, 2), 'nb'))
            except Exception: pass
            S.append(stoi(r, y, 16000, extended=True))
            v = np.tile(y * .05 / (y.std() + 1e-9), 3)[:144160].astype(np.float32)
            M.append(U.run(None, {U.get_inputs()[0].name: v[None]})[0][0])
        print(f'{d:28s} PESQ-WB {np.mean(P):.2f} NB {np.mean(Q):.2f}  ESTOI {np.mean(S):.3f}  DNSMOS sig {SIG(np.array(M)[:,0]).mean():.2f} ovrl {OVR(np.array(M)[:,2]).mean():.2f}' + (f'  PESQ sur {len(P)}/{len(S)} phrases' if len(P) < len(S) else ''), flush=True)
