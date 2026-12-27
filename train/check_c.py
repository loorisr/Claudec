"""Vérifie que le C et PyTorch concordent : check_c.py <ckpt> <binaire claudec> <wav 16 kHz>"""
import sys, subprocess, numpy as np, torch, soundfile as sf
from model import *; from synth_eval import run
ck, exe, wav = sys.argv[1:4]
sd = torch.load(ck, weights_only=True)["ema"]; low = 'enc.d2.weight' in sd; N, opt, sh = (56, ['-l', '-b', '700'], 960) if low else (128, ['-b', '3200'], 480)
x, _ = sf.read(wav, dtype='float32'); x = x[:len(x) // 1280 * 1280]; pcm = np.round(x * 32767).astype('<i2'); x = pcm / np.float32(32768)
M = ClaudecLow() if low else Claudec(); M.load_state_dict(sd, strict=False)
if low:                                                               # l'oubli lent du C (load_net dans claudec.c), absent de l'entraînement
    def oubli(g, garde):
        def f(x, h=None):
            o = []
            for t in range(x.shape[1]): y, h = torch.nn.GRU.forward(g, x[:, t:t + 1], h); h = h * garde; o.append(y)
            return torch.cat(o, 1), h
        g.forward = f
    pas = dict(enc=dict(g1=.04, g2=.04, g3=.08, g4=.08), dec=dict(g1=.04, g2=.04, g3=.01, g4=.08, g5=.08))
    for q, d in pas.items():
        for nom, t in d.items(): oubli(getattr(getattr(M, q), nom), np.exp(-t / 12))
x = np.concatenate([np.zeros(sh, np.float32), x])[:len(x)]            # le C reçoit l'audio 3 trames plus tard (6 en mode lent)
with torch.no_grad(): z = M.encode(torch.from_numpy(x)[None])[0].numpy()
bits = subprocess.run([exe, 'enc', *opt], input=pcm.tobytes(), stdout=subprocess.PIPE, check=True).stdout
b = np.unpackbits(np.frombuffer(bits, np.uint8)).reshape(-1, N); n = min(len(b), len(z)) - 1
print('bits identiques : %.3f %%' % (100 * np.mean((z[:n] >= 0) == b[:n])))
# décodage des mêmes bits : comparaison des spectres (le bruit de synthèse diffère)
y = np.frombuffer(subprocess.run([exe, 'dec', *opt], input=bits, stdout=subprocess.PIPE, check=True).stdout, '<i2')[160:] / 32768          # le C sort 10 ms plus tard
with torch.no_grad():
    from data import pulse_train, SINC
    gv, gn, lf = M.dec(torch.from_numpy(b.astype(np.float32) * 2 - 1)[None]); f = f0_decode(lf)[0].numpy().astype(np.float32)
    p = torch.from_numpy(pulse_train(f, 0., SINC))[None]; yp, yq = [M.syn(gv, gn, p, torch.randn(p.shape))[0].numpy() for _ in range(2)]
def sp(v):
    v = torch.from_numpy(np.ascontiguousarray(v[:len(yp) - 160])).float(); return torch.stft(v, 512, 160, window=torch.hann_window(512), return_complex=True).abs().square().numpy()
bm = band_matrix().T; E = [10 * np.log10(sp(v).T @ bm + 1e-6) for v in (y, yp, yq)]
for nom, d in (('C / PyTorch', E[0] - E[1]), ('PyTorch / PyTorch, autre bruit', E[2] - E[1])):
    print(f'ecart spectral {nom} : biais {d.mean():.2f} dB, ecart-type {d.std():.2f} dB')
