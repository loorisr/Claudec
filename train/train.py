"""Entraînement de bout en bout.  train.py <corpus> <ckpt> --minutes 60 [--resume ckpt] [--adv]"""
import argparse, math, os, time, copy
import numpy as np, torch, torch.nn as nn, torch.nn.functional as F
from model import *
from data import Loader

TRAIN = ['tts_00','tts_03','tts_06','tts_09','tts_12','tts_15','fr_fr_train','de_de_dev','es_419_dev','it_it_dev',
         'pt_br_dev','pl_pl_dev','nl_nl_dev','ja_jp_dev','cmn_hans_cn_dev','ar_eg_dev','ru_ru_dev']
RATES, RATEP = [2, 3, 4, 6, 8, 12, 16], [.22, .24, .16, .13, .11, .08, .06]     # octets par trame de 40 ms

def channel(z, rng):
    """binarisation (gradient direct), troncature au débit, erreurs, bits souples, trames perdues"""
    B, J, N = z.shape
    b = torch.where(z >= 0, 1.0, -1.0); q = z + (b - z).detach()
    m = torch.ones(B, J, N)
    for i in range(B):
        k = 8 * rng.choice(RATES, p=RATEP); m[i, :, k:] = 0
        u = rng.random()
        if u < .22:                                                    # décisions fermes erronées
            ber = 10 ** rng.uniform(-2.7, -1.0); m[i] *= torch.where(torch.rand(J, N) < ber, -1.0, 1.0)
        elif u < .42:                                                  # bits souples, canal gaussien
            s = rng.uniform(.4, 1.0); m[i] *= torch.tanh((1 + s * torch.randn(J, N)) / s ** 2)
        if rng.random() < .22:                                         # trames perdues, en rafales
            p = rng.uniform(.02, .2); l = rng.uniform(1, 4); lost = False
            for j in range(J):
                lost = rng.random() < (1 - 1 / l if lost else p / l)
                if lost: m[i, j] = 0
        if rng.random() < .06: m[i, :rng.integers(1, 25)] = 0          # prise en cours d'émission
    return q * m

class SpecLoss(nn.Module):
    def __init__(s, res=((2048, 512), (1024, 256), (512, 128))):
        super().__init__(); s.res = res
        s.register_buffer('bm', torch.tensor(np.repeat(band_matrix(), 2, 1)[:, :513] / 2).T, False)
        for n, h in res:
            f = torch.arange(n // 2 + 1) * FS / n; w = 1 / (1 + f / 1200); w[f < 60] = 0
            s.register_buffer(f'w{n}', w / w.sum(), False); s.register_buffer(f'h{n}', torch.hann_window(n), False)
    def spec(s, x, n, h):
        return torch.stft(x, n, h, window=getattr(s, f'h{n}'), return_complex=True, center=False).abs().square().transpose(1, 2) / (n * .375)
    def forward(s, y, r):
        L = 0
        for n, h in s.res:
            Y, R, w = s.spec(y, n, h), s.spec(r, n, h), getattr(s, f'w{n}')
            L = L + (((torch.log(Y + 3e-8) - torch.log(R + 3e-8)).abs()) * w).sum(-1).mean() * .5 \
                  + (((Y + 1e-9).pow(.15) - (R + 1e-9).pow(.15)).abs() * w).sum(-1).mean() * 6
            if n == 1024: L = L + 1.2 * (torch.log(Y @ s.bm + 3e-7) - torch.log(R @ s.bm + 3e-7)).abs().mean()
        return L / len(s.res)

class Disc(nn.Module):
    """discriminateurs de spectrogrammes (repli de fréquence par convolutions à pas)"""
    def __init__(s, res=((1024, 256), (512, 128), (256, 64)), c=24):
        super().__init__(); s.res = res
        def net():
            L = []; i = 2
            for k, o in enumerate([c, c, 2 * c, 2 * c, 3 * c]):
                L += [nn.utils.parametrizations.weight_norm(nn.Conv2d(i, o, (3, 5), stride=(1 if k % 2 == 0 else 2, 2), padding=(1, 2)))]; i = o
            return nn.ModuleList(L + [nn.utils.parametrizations.weight_norm(nn.Conv2d(i, 1, (3, 3), padding=1))])
        s.nets = nn.ModuleList(net() for _ in res)
        for n, _ in res: s.register_buffer(f'h{n}', torch.hann_window(n), False)
    def forward(s, x):
        out = []
        for (n, h), net in zip(s.res, s.nets):
            S = torch.stft(x, n, h, window=getattr(s, f'h{n}'), return_complex=True, center=False).abs().transpose(1, 2) / math.sqrt(n * .375)
            v = (torch.log(S + 1e-4) + 5) * .4
            f = torch.linspace(-1, 1, v.shape[-1]).expand_as(v)
            z = torch.stack([v, f], 1); fm = []
            for l in net[:-1]: z = F.leaky_relu(l(z), .1); fm.append(z)
            out.append((net[-1](z), fm))
        return out

def forward(M, X, P, rng):
    z, h = M.encode(X, True); q = channel(z, rng)
    gv, gn, lf = M.dec(q)
    return z, M.syn(gv, gn, P, torch.randn_like(P)), lf, M.aux(h).reshape(lf.shape), gv, gn

def main():
    a = argparse.ArgumentParser(); a.add_argument('root'); a.add_argument('ckpt')
    a.add_argument('--minutes', type=float, default=60); a.add_argument('--resume'); a.add_argument('--adv', action='store_true')
    a.add_argument('-B', type=int, default=24); a.add_argument('-T', type=int, default=200)
    a.add_argument('--lr', type=float, default=1e-3); a.add_argument('--steps', type=int, default=0); a.add_argument('--dwarm', type=int, default=150)     # itérations où seul le discriminateur apprend l'adversaire
    a.add_argument('--seed', type=int, default=1)
    a = a.parse_args(); torch.manual_seed(a.seed); rng = np.random.default_rng(a.seed + 100)
    M = Claudec(); L = SpecLoss(); D = Disc() if a.adv else None
    if a.resume: M.load_state_dict(torch.load(a.resume, weights_only=True)['ema'])
    ema = copy.deepcopy(M)
    og = torch.optim.AdamW(M.parameters(), a.lr, betas=(.8, .98), weight_decay=1e-3)
    od = torch.optim.AdamW(D.parameters(), 2e-4, betas=(.5, .9)) if D else None
    if D and a.resume and 'disc' in torch.load(a.resume, weights_only=True): D.load_state_dict(torch.load(a.resume, weights_only=True)['disc'])
    ld = Loader(a.root, TRAIN, a.B, a.T, seed=1000 * a.seed); t0 = time.time(); it = 0; acc = {}
    ld_n = 40                                                             # trames de mise en régime ignorées par la perte
    while True:
        el = (time.time() - t0) / 60 / a.minutes
        if (a.steps and it >= a.steps) or el >= 1: break
        lr = a.lr * min(1, (it + 1) / 100) * (.03 + .97 * .5 * (1 + math.cos(math.pi * el)))
        for g in og.param_groups: g['lr'] = lr
        X, Y, P, f0 = next(ld)
        z, y, lf, la, gv, gn = forward(M, X, P, rng); y, r = y[:, ld_n * HOP:], Y[:, ld_n * HOP:]
        ls = L(y, r); v = (f0 > 0).float()
        ce = lambda l: -((f0_target(f0) * torch.log_softmax(l, -1)).sum(-1) * v)[:, ld_n:].sum() / v[:, ld_n:].sum()
        lp, lq = ce(lf), ce(la)
        bal = z.mean((0, 1)).square().mean()                             # bits équilibrés
        zc = (z - z.mean((0, 1))).reshape(-1, NBITS); C = zc.T @ zc / zc.square().sum(0).clamp_min(1e-3).sqrt().outer(zc.square().sum(0).clamp_min(1e-3).sqrt())
        cor = (C.square().sum() - NBITS) / NBITS ** 2                    # bits décorrélés : chaque bit apporte du neuf
        # trames franchement non voisées : bruit, pas impulsions (que la perte spectrale préfère car plus régulières)
        uv = (F.max_pool1d(v[:, None], 5, 1, 2)[:, 0] == 0).float()[:, ld_n:]
        luv = (F.relu(gv - gn + 2.0).mean(-1)[:, ld_n:] * uv).sum() / uv.sum().clamp_min(1)
        loss = .12 * luv + .6 * cor + ls + .15 * lp + .1 * lq + .05 * bal; log = dict(spec=ls, f0=lp, f0e=lq, bal=bal, cor=cor, uv=luv)
        if D:
            o = int(rng.integers(y.shape[1] - FS + 1)); y, r = y[:, o:o + FS], r[:, o:o + FS]
            lod = sum(((1 - R[0]) ** 2).mean() + (G[0] ** 2).mean() for R, G in zip(D(r), D(y.detach()))) / 3
            od.zero_grad(); lod.backward(); od.step(); log['D'] = lod
            if it >= a.dwarm:
                for p in D.parameters(): p.requires_grad_(False)
                with torch.no_grad(): dr = D(r)
                dg = D(y); lg = sum(((1 - G[0]) ** 2).mean() for G in dg) / 3
                fm = sum((a_ - b_).abs().mean() for R, G in zip(dr, dg) for a_, b_ in zip(R[1], G[1])) / 15
                loss = loss + .4 * lg + 2.0 * fm; log.update(G=lg, fm=fm)
                for p in D.parameters(): p.requires_grad_(True)
        og.zero_grad(); loss.backward(); gn = nn.utils.clip_grad_norm_(M.parameters(), 1.0); og.step(); log['gn'] = gn
        with torch.no_grad():
            d = min(.999, (1 + it) / (10 + it))
            for p, q in zip(ema.parameters(), M.parameters()): p.lerp_(q, 1 - d)
        for k, x in log.items(): acc.setdefault(k, []).append(float(x.detach()))
        it += 1
        if it % 50 == 0:
            print(f'{it} {(time.time()-t0)/60:.1f}min lr={lr:.1e} ' + ' '.join(f'{k}={np.mean(x):.4f}' for k, x in acc.items()), flush=True); acc = {}
        if it % 250 == 0: save(a.ckpt, ema, D)
    save(a.ckpt, ema, D)

def save(path, ema, D):
    torch.save(dict(ema=ema.state_dict(), **({'disc': D.state_dict()} if D else {})), path + '.tmp'); os.replace(path + '.tmp', path)

if __name__ == '__main__': main()
