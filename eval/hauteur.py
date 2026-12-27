"""Combien de mots perd-on à cause de la hauteur de la voix ?  Mode normal, un débit.
hauteur.py <ckpt> <ref> <sortie> [octets par paquet = 3]

Écrit deux dossiers qui ne diffèrent que par la hauteur : « decodee » (celle des bits) et « vraie » (Praat, sur l'original).
Mesurer ensuite les deux avec wer_nemo.py, puis stats.py vraie-decodee."""
import glob, os, sys; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'train'))
import numpy as np, soundfile as sf, torch
from model import *; from data import SINC, fill_f0, pulse_train; from prepare import f0_track
ck, src, dst = sys.argv[1:4]; nb = int(sys.argv[4]) if len(sys.argv) > 4 else 3; torch.set_num_threads(int(os.environ.get('OMP_NUM_THREADS', '1'))); torch.manual_seed(0)
M = Claudec(); M.load_state_dict(torch.load(ck, weights_only=True)['ema'], strict=False); M.eval(); faux = []
for f in sorted(glob.glob(src + '/*.wav')):
    x, _ = sf.read(f, dtype='float32'); x = x[:len(x) // 640 * 640]; vraie = f0_track(x, len(x) // 160 + 1)[1:]; v = vraie > 0
    with torch.no_grad():
        gv, gn, lf = M.dec(torch.sign(M.encode(torch.from_numpy(x)[None])) * (torch.arange(NBITS) < 8 * nb)); dec = f0_decode(lf)[0].numpy().astype(np.float32); bruit = torch.randn(1, x.size)
        if v.any(): faux.append(np.mean(np.abs(np.log2(dec[v] / vraie[v])) > 1 / 12))
        for c, h in (('decodee', dec), ('vraie', fill_f0(vraie.astype(np.float32)))):
            y = M.syn(gv, gn, torch.from_numpy(pulse_train(h, 0., SINC))[None], bruit)[0].numpy(); os.makedirs(f'{dst}/{c}', exist_ok=True); sf.write(f'{dst}/{c}/{os.path.basename(f)}', np.clip(y, -1, 1), 16000, subtype='PCM_16')
print(f'trames voisées à plus d\'un demi-ton : {100 * np.mean(faux):.1f} %')
