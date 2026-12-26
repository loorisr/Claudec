"""Passe un dossier de WAV dans le modèle PyTorch. synth_eval.py <ckpt> <entrée> <sortie> <octets/trame> [ber]"""
import sys, os, glob, numpy as np, torch, soundfile as sf
from model import *; from data import pulse_train, SINC

def run(M, x, nbytes, ber=0.0, f0=None, seed=0):
    g = torch.Generator().manual_seed(seed)
    with torch.no_grad():
        z = M.encode(torch.from_numpy(x)[None]); b = torch.where(z >= 0, 1., -1.)
        if ber: b = torch.where(torch.rand(b.shape, generator=g) < ber, -b, b)
        b[..., 8 * nbytes:] = 0
        gv, gn, lf = M.dec(b); f = f0_decode(lf)[0].numpy() if f0 is None else f0
        p = torch.from_numpy(pulse_train(f.astype(np.float32), 0., SINC))[None]
        return M.syn(gv, gn, p, torch.randn(p.shape, generator=g))[0].numpy(), f, gv, gn

if __name__ == '__main__':
    ck, src, dst, nb = sys.argv[1:5]; ber = float(sys.argv[5]) if len(sys.argv) > 5 else 0
    M = Claudec(); M.load_state_dict(torch.load(ck, weights_only=True)["ema"], strict=False); os.makedirs(dst, exist_ok=True)
    for f in sorted(glob.glob(src + '/*.wav')):
        x, _ = sf.read(f, dtype='float32'); y = run(M, x[:len(x) // 640 * 640], int(nb), ber)[0]
        sf.write(os.path.join(dst, os.path.basename(f)), np.clip(y, -1, 1), 16000, subtype='PCM_16')
