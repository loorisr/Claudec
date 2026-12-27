"""Mode lent, première phase : entraînement rapide, sans synthétiser le son.
train_feat.py <corpus> <ckpt> --minutes 90 [--base ckpt_mode_normal | --resume ckpt]

Les réglages du synthétiseur suffisent pour connaître l'énergie attendue du son décodé :
|impulsions|² · gain_voisé² + gain_bruit². On la compare à celle de l'original, en décibels, et on pondère par
l'amplitude : un écart sur une voyelle compte plus qu'un écart dans un silence. De toutes les mesures simples
essayées, c'est celle qui prédit le mieux les mots perdus.
"""
import argparse, copy, math, os, time
import numpy as np, torch, torch.nn as nn, torch.nn.functional as F
from model import *
from data import Loader
from train_low import TRAIN, RATES, RATEP, channel

class ParamLoss(nn.Module):
    def __init__(s):
        super().__init__(); s.w1, s.w2 = torch.hann_window(400), torch.hann_window(640); s.bm = torch.tensor(band_matrix().T); s.im = torch.tensor(interp_matrix().T); s.im2 = s.im[:, :129].repeat_interleave(2, 1)[:, :256]
    def wide(s, x): T = x.shape[-1] // HOP; return torch.fft.rfft(F.pad(x, (200, 240)).unfold(-1, 400, HOP)[:, :T] * s.w1, NFFT).abs().square() / 150
    def fine(s, x): T = x.shape[-1] // HOP; return torch.fft.rfft(F.pad(x, (320, 480)).unfold(-1, 640, HOP)[:, :T][:, ::2] * s.w2, 1024)[..., :256].abs().square() / 240
    def cibles(s, y, p):
        with torch.no_grad(): return torch.log(s.wide(y) @ s.bm + 1e-8), s.wide(p), torch.log(s.fine(y) + 1e-8), s.fine(p)
    def forward(s, gv, gn, c, o):
        a, pw, b, pf = [v[:, o // (1 + (i > 1)):] for i, v in enumerate(c)]; gv, gn = gv[:, o:], gn[:, o:]
        w = torch.exp(.5 * (a - a.amax((1, 2), keepdim=True))) + .03; w = w / w.sum((1, 2), keepdim=True)
        A = torch.log((pw * torch.exp(2 * gv @ s.im) + torch.exp(2 * gn @ s.im)) @ s.bm + 1e-8); la = ((A - a).abs() * w).sum((1, 2)).mean()
        w = torch.exp(.5 * (b - b.amax((1, 2), keepdim=True))) + .01; w = w / w.sum((1, 2), keepdim=True)       # raies fines : partage voisé / bruit
        B = torch.log(pf * torch.exp(2 * gv[:, ::2] @ s.im2) + torch.exp(2 * gn[:, ::2] @ s.im2) + 1e-8); return la, ((B - b - .37).abs() * w).sum((1, 2)).mean()

def save(path, ema, **k): torch.save(dict(ema=ema.state_dict(), **k), path + '.tmp'); os.replace(path + '.tmp', path)

def main():
    a = argparse.ArgumentParser(); a.add_argument('root'); a.add_argument('ckpt'); a.add_argument('--minutes', type=float, default=90); a.add_argument('--resume'); a.add_argument('--base'); a.add_argument('--seed', type=int, default=1)
    a.add_argument('-B', type=int, default=48); a.add_argument('-T', type=int, default=320); a.add_argument('--lr', type=float, default=1.5e-3); a.add_argument('--lrmin', type=float, default=.03)
    a.add_argument('--fin', type=float, default=.3, help='poids des raies fines'); a.add_argument('--steps', type=int, default=0); a = a.parse_args()
    torch.manual_seed(a.seed); rng = np.random.default_rng(a.seed + 100); M = ClaudecLow(); L = ParamLoss()
    if a.base: print('poids repris du mode normal :', M.load_base(torch.load(a.base, weights_only=True)['ema']))
    if a.resume: M.load_state_dict(torch.load(a.resume, weights_only=True)['ema'])
    ema = copy.deepcopy(M); it = 0; t1 = 0; P = [p for n, p in M.named_parameters() if not n.startswith('sem')]; opt = torch.optim.AdamW(P, a.lr, betas=(.9, .98), weight_decay=1e-3)
    if os.path.exists(a.ckpt): r = torch.load(a.ckpt, weights_only=True); M.load_state_dict(r['M']); ema.load_state_dict(r['ema']); opt.load_state_dict(r['opt']); it, t1 = r['it'], r['t']; rng = np.random.default_rng(a.seed + it + 100); print('reprise à', it)
    ld = Loader(a.root, [n for n in TRAIN if os.path.exists(f'{a.root}/{n}.idx.npy')], a.B, a.T, seed=1000 * (a.seed + it)); acc = {}; o = 40; t0 = time.time() - 60 * t1
    while True:
        el = (time.time() - t0) / 60 / a.minutes
        if (a.steps and it >= a.steps) or el >= 1: break
        for g in opt.param_groups: g['lr'] = a.lr * min(1, (it + 1) / 200) * (a.lrmin + (1 - a.lrmin) * .5 * (1 + math.cos(math.pi * el)))
        X, Y, Q, f0 = next(ld); z, he = M.encode(X, True); gv, gn, lf = M.dec(channel(z, rng)); la, lb = L(gv, gn, L.cibles(Y, Q), o)
        v = (f0 > 0).float(); ce = lambda l: -((f0_target(f0) * torch.log_softmax(l, -1)).sum(-1) * v)[:, o:].sum() / v[:, o:].sum(); lp, lq = ce(lf), ce(M.aux(he).reshape(lf.shape))
        bal = z.mean((0, 1)).square().mean(); zc = (z - z.mean((0, 1))).reshape(-1, LBITS); e = zc.square().sum(0).clamp_min(1e-3).sqrt(); C = zc.T @ zc / e.outer(e); cor = (C.square().sum() - LBITS) / LBITS ** 2
        uv = (F.max_pool1d(v[:, None], 5, 1, 2)[:, 0] == 0).float()[:, o:]; luv = (F.relu(gv - gn + 2.0).mean(-1)[:, o:] * uv).sum() / uv.sum().clamp_min(1)
        loss = la + a.fin * lb + .06 * lp + .03 * lq + .03 * bal + .1 * cor + .05 * luv; opt.zero_grad(); loss.backward(); gn_ = nn.utils.clip_grad_norm_(P, 1.0); opt.step()
        with torch.no_grad():
            d = min(.999, (1 + it) / (10 + it))
            for p, s in zip(ema.parameters(), M.parameters()): p.lerp_(s, 1 - d)
        for k, x in dict(env=la, fin=lb, f0=lp, f0e=lq, bal=bal, cor=cor, uv=luv, gn=gn_).items(): acc.setdefault(k, []).append(float(x.detach()))
        it += 1
        if it % 100 == 0: print(f'{it} {(time.time() - t0) / 60:.1f}min ' + ' '.join(f'{k}={np.mean(x):.4f}' for k, x in acc.items()), flush=True); acc = {}
        if it % 500 == 0: save(a.ckpt, ema, M=M.state_dict(), opt=opt.state_dict(), it=it, t=(time.time() - t0) / 60)
        if it % 4000 == 0: save(a.ckpt[:-3] + f'_{it}.pt', ema)
    save(a.ckpt[:-3] + '_fin.pt', ema)
if __name__ == '__main__': main()
