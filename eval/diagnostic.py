"""Où l'intelligibilité se perd-elle : dans les bits, dans le réseau ou dans la synthèse ?
diagnostic.py <ckpt> <ref> <sortie> [nombre de phrases pour la synthèse idéale = 20]

Écrit un dossier par condition : chaque débit, « sansquant » (réseau sans quantification) et « ideale » (synthèse
pilotée par des paramètres ajustés directement sur le signal, sans réseau). Mesurer ensuite avec wer_nemo.py."""
import glob, os, sys; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'train'))
import numpy as np, torch, soundfile as sf
from model import *; from data import pulse_train, fill_f0, SINC; from prepare import f0_track; from train import SpecLoss
ck, src, dst = sys.argv[1:4]; NI = int(sys.argv[4]) if len(sys.argv) > 4 else 20; torch.set_num_threads(int(os.environ.get('OMP_NUM_THREADS', os.cpu_count()))); torch.manual_seed(0)
sd = torch.load(ck, weights_only=True)['ema']; low = 'enc.d2.weight' in sd; M = ClaudecLow() if low else Claudec(); M.load_state_dict(sd, strict=False); M.eval(); L = SpecLoss()
N, B = (LBITS, {r: r * 8 // 100 for r in (300, 400, 600)}) if low else (NBITS, {r: r // 25 for r in (400, 600, 1600, 3200)})
imp = lambda f: torch.from_numpy(pulse_train(fill_f0(f.astype(np.float32)), 0., SINC))[None]
def ecrire(c, k, y): os.makedirs(f'{dst}/{c}', exist_ok=True); sf.write(f'{dst}/{c}/{k}.wav', np.clip(y[0].numpy(), -1, 1), 16000, subtype='PCM_16')
for j, f in enumerate(sorted(glob.glob(src + '/*.wav'))):
    k = os.path.basename(f)[:-4]; x, _ = sf.read(f, dtype='float32'); x = x[:len(x) // 1280 * 1280]; X = torch.from_numpy(x)[None]
    with torch.no_grad():
        z = M.encode(X)
        for c, q in {**{str(r): torch.sign(z) * (torch.arange(N) < b) for r, b in B.items()}, 'sansquant': z}.items():
            gv, gn, lf = M.dec(q); ecrire(c, k, M.syn(gv, gn, imp(f0_decode(lf)[0].numpy()), torch.randn(1, len(x))))
    if j >= NI: continue
    P = imp(f0_track(x, len(x) // 160 + 1)[1:]); gv, gn = gv.clone().requires_grad_(), gn.clone().requires_grad_(); o = torch.optim.Adam([gv, gn], .25)
    for _ in range(60): l = L(M.syn(gv, gn, P, torch.randn(1, len(x))), X); o.zero_grad(); l.backward(); o.step()
    with torch.no_grad(): ecrire('ideale', k, M.syn(gv, gn, P, torch.randn(1, len(x))))
