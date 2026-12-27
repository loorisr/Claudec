"""Encodeur Whisper (poids officiels), différentiable, segments courts : sert de « juge » d'intelligibilité pendant l'entraînement."""
import numpy as np, torch, torch.nn as nn, torch.nn.functional as F
from safetensors.torch import load_file

def mel_bank(n=80, fs=16000, nfft=400):
    """banc de Mel de Slaney, identique à celui de Whisper (librosa)"""
    h2m = lambda f: np.where(f < 1000, f * 3 / 200, 15 + np.log(np.maximum(f, 1e-9) / 1000) * 27 / np.log(6.4))
    m2h = lambda m: np.where(m < 15, m * 200 / 3, 1000 * np.exp((m - 15) * np.log(6.4) / 27))
    e = m2h(np.linspace(h2m(np.array(0.)), h2m(np.array(fs / 2)), n + 2)); f = np.arange(nfft // 2 + 1) * fs / nfft
    w = np.stack([np.clip(np.minimum((f - e[i]) / (e[i+1] - e[i]), (e[i+2] - f) / (e[i+2] - e[i+1])), 0, None) * 2 / (e[i+2] - e[i]) for i in range(n)])
    return torch.tensor(w, dtype=torch.float32)

class Block(nn.Module):
    def __init__(s, d, h):
        super().__init__(); s.h = h
        s.q, s.k, s.v, s.o = nn.Linear(d, d), nn.Linear(d, d, bias=False), nn.Linear(d, d), nn.Linear(d, d)
        s.n1, s.n2, s.f1, s.f2 = nn.LayerNorm(d), nn.LayerNorm(d), nn.Linear(d, 4 * d), nn.Linear(4 * d, d)
    def forward(s, x):
        B, T, C = x.shape; y = s.n1(x); r = lambda v: v.reshape(B, T, s.h, C // s.h).transpose(1, 2)
        y = F.scaled_dot_product_attention(r(s.q(y)), r(s.k(y)), r(s.v(y))).transpose(1, 2).reshape(B, T, C)
        x = x + s.o(y); return x + s.f2(F.gelu(s.f1(s.n2(x))))

class WhisperEnc(nn.Module):
    def __init__(s, path, layers=None):
        super().__init__(); W = {k[14:]: v.float() for k, v in load_file(path).items() if k.startswith('model.encoder.')}
        d = W['conv1.weight'].shape[0]; n = 1 + max(int(k.split('.')[1]) for k in W if k.startswith('layers.'))
        s.c1, s.c2 = nn.Conv1d(80, d, 3, padding=1), nn.Conv1d(d, d, 3, stride=2, padding=1); s.b = nn.ModuleList(Block(d, d // 64) for _ in range(n)); s.ln = nn.LayerNorm(d)
        s.register_buffer('pos', W['embed_positions.weight'], False); s.register_buffer('mb', mel_bank().T, False); s.register_buffer('w', torch.hann_window(400), False)
        T = {'self_attn.q_proj': 'q', 'self_attn.k_proj': 'k', 'self_attn.v_proj': 'v', 'self_attn.out_proj': 'o', 'self_attn_layer_norm': 'n1', 'final_layer_norm': 'n2', 'fc1': 'f1', 'fc2': 'f2'}
        S = {}
        for k, v in W.items():
            if k.startswith('layers.'):
                _, i, m = k.split('.', 2); m, p = m.rsplit('.', 1); S[f'b.{i}.{T[m]}.{p}'] = v
            elif k.startswith('conv'): S['c' + k[4:]] = v
            elif k.startswith('layer_norm'): S['ln' + k[10:]] = v
        s.load_state_dict(S)
        if layers: s.b = s.b[:layers]
        s.requires_grad_(False)
    def logmel(s, x):
        P = torch.stft(x, 400, 160, window=s.w, return_complex=True).abs().square()[..., :-1]
        m = torch.log10((P.transpose(1, 2) @ s.mb).clamp_min(1e-10))
        return ((torch.maximum(m, m.amax((1, 2), keepdim=True).detach() - 8) + 4) / 4).transpose(1, 2)
    def forward(s, x, taps=()):
        x = F.gelu(s.c2(F.gelu(s.c1(s.logmel(x))))).transpose(1, 2); x = x + s.pos[:x.shape[1]]; out = []
        for i, b in enumerate(s.b, 1):
            x = b(x)
            if i in taps: out.append(x)
        return out + [s.ln(x)]
