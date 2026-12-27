"""Claudec : modèle de référence (PyTorch). Le code C (src/claudec.c) en est la transcription exacte.

Conventions : 16 kHz, trame de synthèse/analyse t centrée sur l'échantillon 160*t,
paquet j (40 ms) = trames 4j..4j+3, l'encodeur voit LOOK trames d'avance.
"""
import math
import numpy as np, torch, torch.nn as nn, torch.nn.functional as F

FS, HOP, NFFT, NB, NLAG = 16000, 160, 512, 40, 96
NBITS, LOOK, SUB = 128, 2, 4
LBITS, LLOOK, LSUB = 56, 5, 8          # mode lent : 24 à 56 bits par paquet de 80 ms = 300 à 700 bit/s, retard 150 ms
F0MIN, F0MAX, NF0 = 60.0, 500.0, 160

def band_centers():
    m = np.log1p(FS / 2 / 1000.0)
    return 1000.0 * np.expm1(np.arange(NB + 2) * m / (NB + 1))[1:-1]

def band_matrix():
    """filtres triangulaires (NB, 257), somme de chaque ligne = 1"""
    m = np.log1p(8.0); e = 1000.0 * np.expm1(np.arange(NB + 2) * m / (NB + 1))
    f = np.arange(NFFT // 2 + 1) * FS / NFFT
    w = np.stack([np.clip(np.minimum((f - e[i]) / (e[i+1] - e[i]), (e[i+2] - f) / (e[i+2] - e[i+1])), 0, None)
                  for i in range(NB)])
    return (w / w.sum(1, keepdims=True)).astype(np.float32)

def interp_matrix():
    """interpolation linéaire (257, NB) des gains de bande vers les raies de la FFT"""
    c = band_centers(); f = np.arange(NFFT // 2 + 1) * FS / NFFT
    return np.stack([np.interp(f, c, np.eye(NB)[i]) for i in range(NB)], 1).astype(np.float32)

def lag_matrix():
    """échantillonnage de l'autocorrélation (513 retards) sur NLAG retards logarithmiques"""
    lags = np.exp(np.linspace(np.log(FS / F0MAX), np.log(FS / F0MIN), NLAG))
    return np.stack([np.interp(lags, np.arange(513), np.eye(513)[i]) for i in range(513)], 0).astype(np.float32)

class Features(nn.Module):
    """log-énergies par bande + autocorrélation compressée ; x: (B, T*160) -> (B, T, NB+NLAG)"""
    def __init__(s):
        super().__init__()
        s.register_buffer('w1', torch.hann_window(400), False); s.register_buffer('w2', torch.hann_window(640), False)
        s.register_buffer('bm', torch.tensor(band_matrix().T), False)
        s.register_buffer('lm', torch.tensor(lag_matrix()), False)
        f = np.arange(513) * FS / 1024
        s.register_buffer('lp', torch.tensor(np.where(f < 1500, 1, np.where(f > 3000, 0, 0.5 + 0.5 * np.cos(np.pi * (f - 1500) / 1500))), dtype=torch.float32), False)
    def forward(s, x):
        T = x.shape[-1] // HOP
        a = F.pad(x, (200, 240)).unfold(-1, 400, HOP)[:, :T] * s.w1
        P = torch.fft.rfft(a, NFFT).abs().square() / 150.0
        mel = (torch.log(P @ s.bm + 1e-8) + 9.0) * 0.25
        a = F.pad(x, (320, 480)).unfold(-1, 640, HOP)[:, :T] * s.w2
        P = (torch.fft.rfft(a, 1024).abs().square() / 240.0 + 1e-8).pow(0.33) * s.lp
        r = torch.fft.irfft(P, 1024)[..., :513]
        return torch.cat([mel, (r @ s.lm) / r[..., :1]], -1)

class Conv(nn.Module):
    """convolution causale k=3 résiduelle"""
    def __init__(s, n):
        super().__init__(); s.c = nn.Linear(3 * n, n)
    def forward(s, x):
        p = F.pad(x, (0, 0, 2, 0))
        return x + F.silu(s.c(torch.cat([p[:, :-2], p[:, 1:-1], p[:, 2:]], -1)))

class Encoder(nn.Module):
    def __init__(s, a=160, h=320):
        super().__init__()
        s.i = nn.Linear(NB + NLAG, a); s.c1 = Conv(a)
        s.d = nn.Linear(SUB * a, h); s.g1 = nn.GRU(h, h, batch_first=True)
        s.c2 = Conv(h); s.g2 = nn.GRU(h, h, batch_first=True); s.o = nn.Linear(h, NBITS)
    def forward(s, f, hidden=False):
        """f: (B, 4J, .), déjà décalé de LOOK trames -> (B, J, NBITS) dans ]-1,1["""
        B, T, _ = f.shape
        x = s.c1(F.silu(s.i(f))).reshape(B, T // SUB, -1)
        x = F.silu(s.d(x)); x = x + s.g1(x)[0]; x = s.c2(x); x = x + s.g2(x)[0]
        return (torch.tanh(s.o(x)), x) if hidden else torch.tanh(s.o(x))

class Decoder(nn.Module):
    def __init__(s, h=320, a=192):
        super().__init__(); s.a = a
        s.i = nn.Linear(NBITS, h); s.g1 = nn.GRU(h, h, batch_first=True)
        s.c1 = Conv(h); s.g2 = nn.GRU(h, h, batch_first=True)
        s.u = nn.Linear(h, SUB * a); s.c2 = Conv(a); s.g3 = nn.GRU(a, a, batch_first=True)
        s.o = nn.Linear(a, 2 * NB + NF0)
    def forward(s, b):
        """b: (B, J, NBITS) bits souples dans [-1,1], 0 = inconnu -> log-gains voisé/bruit (B,4J,NB), logits f0"""
        x = F.silu(s.i(b)); x = x + s.g1(x)[0]; x = s.c1(x); x = x + s.g2(x)[0]
        x = F.silu(s.u(x)).reshape(b.shape[0], -1, s.a); x = s.c2(x); x = x + s.g3(x)[0]
        return s.gains(s.o(x))
    def gains(s, y):
        g = 12 * torch.tanh(y[..., :2 * NB] / 6) - 5.0
        return g[..., :NB], g[..., NB:], y[..., 2 * NB:]

class LowEncoder(Encoder):
    """mode lent (paquets de 80 ms) : l'encodeur de base, puis un étage à 12,5 Hz"""
    def __init__(s, h=320, H=320):
        super().__init__(); s.d2 = nn.Linear(2 * h, H); s.g3 = nn.GRU(H, H, batch_first=True); s.c3 = Conv(H)
        s.g4 = nn.GRU(H, H, batch_first=True); s.o = nn.Linear(H, LBITS)
    def forward(s, f, hidden=False):
        B, T, _ = f.shape
        x = s.c1(F.silu(s.i(f))).reshape(B, T // SUB, -1)
        x = F.silu(s.d(x)); x = x + s.g1(x)[0]; x = s.c2(x); h = x + s.g2(x)[0]
        x = F.silu(s.d2(h.reshape(B, T // LSUB, -1))); x = x + s.g3(x)[0]; x = s.c3(x); x = x + s.g4(x)[0]
        return (torch.tanh(s.o(x)), h) if hidden else torch.tanh(s.o(x))

class LowDecoder(Decoder):
    """mode lent : un étage à 12,5 Hz, puis le décodeur de base"""
    def __init__(s, h=320, H=320):
        super().__init__(); s.i = nn.Linear(LBITS, H); s.g4 = nn.GRU(H, H, batch_first=True); s.c4 = Conv(H)
        s.g5 = nn.GRU(H, H, batch_first=True); s.u2 = nn.Linear(H, 2 * h)
    def forward(s, b, hidden=False):
        B = b.shape[0]
        x = F.silu(s.i(b)); x = x + s.g4(x)[0]; x = s.c4(x); x = x + s.g5(x)[0]
        x = F.silu(s.u2(x)).reshape(B, 2 * b.shape[1], -1); x = x + s.g1(x)[0]; x = s.c1(x); h = x + s.g2(x)[0]
        x = F.silu(s.u(h)).reshape(B, -1, s.a); x = s.c2(x); x = x + s.g3(x)[0]
        g = s.gains(s.o(x)); return (*g, h) if hidden else g

class Synth(nn.Module):
    """filtrage à phase minimale de l'excitation (impulsions + bruit), recouvrement-addition"""
    def __init__(s):
        super().__init__()
        s.register_buffer('w', torch.hann_window(2 * HOP), False)
        s.register_buffer('im', torch.tensor(interp_matrix().T), False)
        fold = torch.zeros(NFFT); fold[0] = 1; fold[1:NFFT//2] = 2; fold[NFFT//2] = 1
        s.register_buffer('fold', fold, False)
    def minphase(s, g):
        c = torch.fft.irfft(g @ s.im, NFFT) * s.fold
        return torch.exp(torch.fft.rfft(c))
    def forward(s, gv, gn, pulses, noise):
        """gv, gn: (B,T,NB) ; pulses, noise: (B, T*160) -> (B, T*160)"""
        B, T, _ = gv.shape
        fr = lambda e: F.pad(e, (HOP, 0)).unfold(-1, 2 * HOP, HOP) * s.w      # trame t = [160(t-1),160(t+1)[
        Y = torch.fft.rfft(fr(pulses), NFFT) * s.minphase(gv) + torch.fft.rfft(fr(noise), NFFT) * s.minphase(gn)
        y = torch.fft.irfft(Y, NFFT)
        n = HOP * (T - 1) + NFFT
        out = F.fold(y.transpose(1, 2), (1, n), (1, NFFT), stride=(1, HOP)).reshape(B, n)
        return out[:, HOP:HOP + T * HOP]

F0_STEP = math.log(F0MAX / F0MIN) / (NF0 - 1)
def f0_decode(logits):
    """moyenne locale (±4 cases) autour du maximum"""
    k = logits.argmax(-1, keepdim=True)
    i = torch.arange(NF0).expand_as(logits)
    p = torch.softmax(logits.masked_fill((i - k).abs() > 4, -1e9), -1)
    return F0MIN * torch.exp((p * i).sum(-1) * F0_STEP)
def f0_target(f0, sigma=1.25):
    c = torch.log(f0.clamp(F0MIN, F0MAX) / F0MIN) / F0_STEP
    return torch.softmax(-0.5 * ((torch.arange(NF0) - c[..., None]) / sigma) ** 2, -1)

class Claudec(nn.Module):
    def __init__(s):
        super().__init__(); s.feat = Features(); s.enc = Encoder(); s.dec = Decoder(); s.syn = Synth()
        s.aux = nn.Linear(320, SUB * NF0)       # tête de pitch de l'encodeur : sert à l'entraînement seulement
    look = LOOK
    def encode(s, x, hidden=False):
        f = s.feat(F.pad(x, (0, s.look * HOP)))[:, s.look:]
        return s.enc(f, hidden)

class ClaudecLow(Claudec):
    look = LLOOK
    def __init__(s, sem=768):
        super().__init__(); s.enc = LowEncoder(); s.dec = LowDecoder()
        s.sem = nn.Linear(320, 2 * sem)         # têtes de sens (traits de Whisper) : entraînement seulement
        s.sem2 = nn.Linear(320, 2 * sem)
    def load_base(s, sd):
        """reprend les poids du mode normal là où les formes coïncident"""
        me = s.state_dict(); ok = {k: v for k, v in sd.items() if k in me and me[k].shape == v.shape and k not in ('enc.o.weight', 'enc.o.bias', 'dec.i.weight', 'dec.i.bias')}
        s.load_state_dict(ok, strict=False); return len(ok)
