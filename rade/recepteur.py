"""Décodeur amélioré pour RADE v2 et canal radio simulé pour l'entraîner. L'émetteur de RADE ne change pas.
RADE = dépôt drowe67/radae construit (commit d0ab895)."""
import os, sys, numpy as np, torch, torch.nn as nn
from scipy.signal import lfilter
RADE = os.path.abspath(os.environ.get('RADE', '.')); sys.path.insert(0, RADE)
from radae import radae_base as RB
NC, M, FS = 14, 128, 8000; W = 2 * np.pi * (17 + np.arange(NC)) / M                     # porteuses, échantillons par symbole, pulsations

def origine():                                           # codeur et décodeur de RADE v2
    d = torch.load(RADE + '/250725/checkpoints/checkpoint_epoch_200.pth', map_location='cpu', weights_only=True)['state_dict']; e, r = RB.CoreEncoder(21, 56, bottleneck=0), RB.CoreDecoder(56, 21, w1=128)
    for m, p in ((e, 'core_encoder.module.'), (r, 'core_decoder.module.')): m.load_state_dict({k[len(p):]: v for k, v in d.items() if k.startswith(p)})
    return e.eval(), r.eval()

class Decodeur(nn.Module):
    """Décodeur d'origine réentraîné, qui voit D trames de 40 ms de plus, suivi d'un étage correcteur.
    (B, T + D, 56) symboles reçus -> (B, T, 4, 21) réglages du vocodeur, avec et sans l'étage correcteur."""
    def __init__(s, D=4, w=256, p=192):
        super().__init__(); s.D = D; s.b = origine()[1]; s.f1 = nn.Linear(56 * (D + 1), 256); s.f2 = nn.Linear(256, 256); s.f3 = nn.Linear(256, 128)
        s.pc = nn.Linear(928 + 256, 2 * p); s.g1 = nn.GRU(2 * p, w, batch_first=True); s.g2 = nn.GRU(w, w, batch_first=True); s.o = nn.Linear(2 * w, 84)
        for l in (s.f3, s.o): nn.init.zeros_(l.weight); nn.init.zeros_(l.bias)          # au départ : exactement le décodeur d'origine
    def forward(s, z):
        T = z.shape[1] - s.D; v = torch.tanh(s.f1(torch.cat([z[:, i:i + T] for i in range(s.D + 1)], -1))); v = torch.tanh(s.f2(v)); n = RB.n; b = s.b
        x = n(torch.tanh(b.dense_1(z[:, :T]) + s.f3(v)))                                 # la suite : CoreDecoder.forward, avec les trames d'avance en plus
        for i in range(1, 6): x = torch.cat([x, n(getattr(b, f'glu{i}')(n(getattr(b, f'gru{i}')(x)[0])))], -1); x = torch.cat([x, n(getattr(b, f'conv{i}')(x))], -1)
        f = b.output(x); a = s.g1(torch.tanh(s.pc(torch.cat([x, v], -1))))[0]; c = s.g2(a)[0]
        return (f + s.o(torch.cat([a, c], -1))).reshape(z.shape[0], T, 4, 21), f.reshape(z.shape[0], T, 4, 21)
def charge(pt):
    q = torch.load(pt, map_location='cpu', weights_only=True); d = Decodeur(q['D']); d.load_state_dict({k: v.float() for k, v in q['ema'].items()}); return d.eval()

class Canal:
    """Canal HF et réception de RADE v2, calculés directement par porteuse et par symbole de 20 ms : assez rapide pour entraîner sur PC."""
    def __init__(s, seed=0): s.g = np.random.default_rng(seed); s.Winv = torch.tensor(np.exp(1j * np.outer(W, np.arange(M))) / M, dtype=torch.complex64)
    def doppler(s, B, T, fd):                            # évanouissements : 32 sinusoïdes tirées dans un spectre gaussien
        f = s.g.standard_normal((B, 32, 1)) * fd[:, None, None] / 2; a = (s.g.standard_normal((B, 32, 1)) + 1j * s.g.standard_normal((B, 32, 1))) / 8
        return (a * np.exp(2j * np.pi * f * np.arange(T)[None, None] / 50)).sum(1)
    def __call__(s, z, snr=None, ch=None):
        """z : (B, T, 56) ; snr : dB dans 3 kHz ; ch : awgn, mpp (0,7 Hz, 2 ms), mpd (1,4 Hz, 4 ms), echoN (0,7 Hz, N ms) ; None = au hasard"""
        B, T, _ = z.shape; g = s.g; n = 2 * T; q = torch.complex(z[..., ::2], z[..., 1::2]).reshape(B, n, NC); P = (q @ s.Winv).abs().square().mean((1, 2)).numpy()
        if ch is None:                                   # entraînement
            mp = g.random(B) < .75; fd = np.where(g.random(B) < .4, .71, g.uniform(.05, 1.6, B)); dl = np.where(g.random(B) < .35, .002, g.uniform(.0002, .0052, B))
            snr = np.where(g.random(B) < .05, 40, np.where(mp, g.uniform(-4, 13, B), g.uniform(-7, 4, B)))
        else: mp = np.full(B, ch != 'awgn'); fd = np.full(B, 1.41 if ch == 'mpd' else .71); dl = np.full(B, .004 if ch == 'mpd' else float(ch[4:]) / 1000 if ch[:4] == 'echo' else .002); snr = np.zeros(B) + snr
        dl = np.where(mp, dl, 0)
        # Le récepteur se cale quelque part entre les deux trajets ; sa correction de phase (-8 échantillons, -16 à l'entraînement de RADE) ajoute 1 ms.
        dt = .001 - dl * (g.uniform(0, 1, B) + g.uniform(0, 1, B)) / 2 + g.uniform(-.0004, .0004, B); df = g.uniform(-.8, .8, B); ph = g.uniform(0, 2 * np.pi, B)
        hors = lambda u: np.clip(np.maximum(-.001 - u, u - .003) * FS, 0, M) / M; e1, e2 = hors(dt), hors(dt + dl)                      # part du symbole hors du préfixe cyclique
        G1, G2 = s.doppler(B, n, fd), s.doppler(B, n, fd); m = mp[:, None]; G1, G2 = np.where(m, G1 / np.sqrt(2), 1), np.where(m, G2 / np.sqrt(2), 0)
        I = np.abs(G1) ** 2 * (e1 * (2 - e1))[:, None] + np.abs(G2) ** 2 * (e2 * (2 - e2))[:, None]                                      # interférence entre symboles, vue comme un bruit
        H = G1[..., None] * (1 - e1)[:, None, None] + G2[..., None] * (1 - e2)[:, None, None] * np.exp(-1j * W * FS * dl[:, None])[:, None]
        H = H * np.exp(-1j * W * FS * dt[:, None])[:, None] * np.exp(1j * (ph[:, None] + 2 * np.pi * df[:, None] * np.arange(n) / 50))[..., None]
        N0 = P / 3000 / 10 ** (snr / 10); sig = torch.tensor(np.sqrt(N0[:, None] * FS * M / 2 + I * q.abs().square().mean((1, 2)).numpy()[:, None] / 2)[..., None], dtype=torch.float32)
        y = q * torch.tensor(H, dtype=torch.complex64) + torch.complex(sig * torch.randn(q.shape), sig * torch.randn(q.shape))
        p = (y.abs().square().sum(-1) / M ** 2 + torch.tensor(N0 * 100., dtype=torch.float32)[:, None]).numpy(); a = .99875 ** 160       # contrôle de gain du récepteur
        p = lfilter([1 - a], [1, -a], p, axis=1, zi=a * p[:, :8].mean(1, keepdims=True))[0]; y = y * torch.tensor(np.clip(10 ** (-3 / 20) / np.sqrt(p + 1e-12), .1, 10), dtype=torch.float32)[..., None]
        y = y.reshape(B, T, 28); return torch.stack([y.real, y.imag], -1).reshape(B, T, 56)

def perte(y, x):                                         # distorsion de RADE entre réglages : timbre, hauteur, voisement
    v = torch.relu(x[..., 19] + .5) ** 2; return (y[..., :18] - x[..., :18]).square().mean(-1) + 3 * (10 / 18) * (y[..., 18] - x[..., 18]).abs() * 2 * v + (y[..., 19] - x[..., 19]).square() / 18
