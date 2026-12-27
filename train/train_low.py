"""Mode lent (300 à 700 bit/s, paquets de 80 ms), seconde phase : affinage pour l'intelligibilité.
train_low.py <corpus> <ckpt> <whisper.safetensors> --resume <ckpt de train_feat.py> --minutes 90

L'objectif de la phase rapide (énergie attendue, sur tout le lot) reste la référence. On y ajoute, sur quelques
extraits dont on fabrique le son : le juge (traits de l'encodeur Whisper), un discriminateur et ses traits.
Chaque objectif donne une correction sur les réglages du synthétiseur ; elles sont ramenées à la taille de celle de
référence, puis pondérées (--wm). Un poids de 1 veut donc dire « autant que la référence ».
"""
import argparse, copy, math, os, time
import numpy as np, torch, torch.nn as nn, torch.nn.functional as F
from model import *
from data import Loader
from train import Disc
from juge import WhisperEnc

BIG = ['mls_fr_00', 'mls_fr_17', 'ls360_0000', 'ls360_0012', 'ls360_0024', 'ls360_0036']
TRAIN = BIG + ['tts_00','tts_03','tts_06','tts_09','tts_12','tts_15','fr_fr_train','de_de_dev','es_419_dev','it_it_dev',
         'pt_br_dev','pl_pl_dev','nl_nl_dev','ja_jp_dev','cmn_hans_cn_dev','ar_eg_dev','ru_ru_dev']
RATES, RATEP = [24, 32, 40, 48, 56], [.18, .30, .14, .26, .12]              # bits par paquet de 80 ms

def channel(z, rng):
    B, J, N = z.shape
    b = torch.where(z >= 0, 1.0, -1.0); q = z + (b - z).detach(); m = torch.ones(B, J, N)
    for i in range(B):
        m[i, :, rng.choice(RATES, p=RATEP):] = 0; u = rng.random()
        if u < .18:   ber = 10 ** rng.uniform(-2.7, -1.0); m[i] *= torch.where(torch.rand(J, N) < ber, -1.0, 1.0)
        elif u < .34: s = rng.uniform(.4, 1.0); m[i] *= torch.tanh((1 + s * torch.randn(J, N)) / s ** 2)
        if rng.random() < .15: m[i, torch.rand(J) < rng.uniform(.02, .15)] = 0    # paquets perdus
        if rng.random() < .05: m[i, :rng.integers(1, 12)] = 0                     # prise en cours d'émission
    return q * m

def save(path, ema, D, **k):
    torch.save(dict(ema=ema.state_dict(), disc=D.state_dict(), **k), path + '.tmp'); os.replace(path + '.tmp', path)

def main():
    from train_feat import ParamLoss
    a = argparse.ArgumentParser(); a.add_argument('root'); a.add_argument('ckpt'); a.add_argument('juge')
    a.add_argument('--minutes', type=float, default=90); a.add_argument('--resume'); a.add_argument('--seed', type=int, default=1)
    a.add_argument('-B', type=int, default=40); a.add_argument('-T', type=int, default=320); a.add_argument('-W', type=int, default=10, help='extraits synthétisés pour le juge'); a.add_argument('--tj', type=int, default=240)
    a.add_argument('--lr', type=float, default=5e-4); a.add_argument('--lrmin', type=float, default=.04); a.add_argument('--steps', type=int, default=0); a.add_argument('--fin', type=float, default=.3)
    a.add_argument('--taps', type=int, nargs='*', default=[4, 8]); a.add_argument('--wm', type=float, nargs=3, default=[1., .15, .3], help='poids : juge adversaire traits')
    a.add_argument('--sem', type=float, default=.1); a.add_argument('--dwarm', type=int, default=200); a = a.parse_args()
    torch.manual_seed(a.seed); rng = np.random.default_rng(a.seed + 100); M = ClaudecLow(); L = ParamLoss(); D = Disc(); W = WhisperEnc(a.juge)
    if a.resume: r = torch.load(a.resume, weights_only=True); M.load_state_dict(r['ema']); r.get('disc') and D.load_state_dict(r['disc'])
    ema = copy.deepcopy(M); t1 = 0; it = 0; og = torch.optim.AdamW(M.parameters(), a.lr, betas=(.9, .98), weight_decay=1e-3); od = torch.optim.AdamW(D.parameters(), 2e-4, betas=(.5, .9)); nrm = {}
    names = [n for n in TRAIN if os.path.exists(f'{a.root}/{n}.idx.npy')]
    if os.path.exists(a.ckpt):                                            # reprise exacte après une coupure
        r = torch.load(a.ckpt, weights_only=True); M.load_state_dict(r['M']); ema.load_state_dict(r['ema']); D.load_state_dict(r['disc']); og.load_state_dict(r['og']); od.load_state_dict(r['od'])
        it, t1 = r['it'], r['t']; nrm = {k: torch.tensor(v) for k, v in r['nrm'].items()}; rng = np.random.default_rng(a.seed + it + 100); print('reprise à', it, round(t1), 'min', flush=True)
    ld = Loader(a.root, names, a.B, a.T, seed=1000 * (a.seed + it)); acc = {}; o = 40; amp = lambda: torch.autocast('cpu', dtype=torch.bfloat16)
    j0, j1 = o, o + a.tj; tp = time.time()                                # t1 : minutes de calcul ; un gel de la machine n'y compte pas
    while True:
        now = time.time(); t1 += min(now - tp, 10) / 60; tp = now; el = t1 / a.minutes
        if (a.steps and it >= a.steps) or el >= 1: break
        for g in og.param_groups: g['lr'] = a.lr * min(1, (it + 1) / 200) * (a.lrmin + (1 - a.lrmin) * .5 * (1 + math.cos(math.pi * el)))
        X, Y, P, f0 = next(ld); log = {}; z, he = M.encode(X, True); gv, gn, lf, hd = M.dec(channel(z, rng), True)
        u, w = gv.detach().requires_grad_(), gn.detach().requires_grad_(); G = {}
        la, lb = L(u, w, L.cibles(Y, P), o); G['ref'] = torch.autograd.grad(la + a.fin * lb, (u, w)); log.update(env=la, fin=lb)
        # extraits dont on fabrique le son
        y = M.syn(u[:a.W, j0:j1], w[:a.W, j0:j1], P[:a.W, j0 * HOP:j1 * HOP], torch.randn(a.W, a.tj * HOP)); r = Y[:a.W, j0 * HOP:j1 * HOP]; yd = y.detach().requires_grad_(); S = {}
        with torch.no_grad(), amp(): wr = [v.float() for v in W(r, a.taps)]
        with amp(): wy = W(yd, a.taps)
        sd = [v.reshape(-1, v.shape[-1]).std(0).clamp_min(1e-2) for v in wr]
        lj = sum(F.smooth_l1_loss(p.float() / s, v / s) for p, v, s in zip(wy, wr, sd)) / len(wr); S['juge'], = torch.autograd.grad(lj, yd); log['juge'] = lj
        k = int(rng.integers(yd.shape[1] - FS + 1)); I = torch.from_numpy(rng.permutation(a.W)[:8]); ys, rs = yd[I, k:k + FS], r[I, k:k + FS]
        with amp(): dr, dg = D(rs), D(ys.detach())
        lod = sum(((1 - p[0].float()) ** 2).mean() + (q[0].float() ** 2).mean() for p, q in zip(dr, dg)) / 3; od.zero_grad(); lod.backward(); od.step(); log['D'] = lod
        if it >= a.dwarm:
            for p in D.parameters(): p.requires_grad_(False)
            with amp(): dg = D(ys)
            lg = sum(((1 - q[0].float()) ** 2).mean() for q in dg) / 3; fm = sum((p_.detach().float() - q_.float()).abs().mean() for p, q in zip(dr, dg) for p_, q_ in zip(p[1], q[1])) / 15
            S['adv'], = torch.autograd.grad(lg, yd, retain_graph=True); S['fm'], = torch.autograd.grad(fm, yd); log['G'], log['fm'] = lg, fm
            for p in D.parameters(): p.requires_grad_(True)
        for q, (n, g) in enumerate(S.items()): G[n] = torch.autograd.grad(y, (u, w), g, retain_graph=q < len(S) - 1)
        for n, g in G.items(): v = sum(p.square().sum() for p in g).sqrt(); nrm[n] = v if n not in nrm else nrm[n] * .98 + v * .02
        gu, gw = [sum((1. if n == 'ref' else dict(zip(('juge', 'adv', 'fm'), a.wm))[n]) * nrm['ref'] / nrm[n] * g[q] for n, g in G.items()) for q in (0, 1)]
        # objectifs internes
        v = (f0 > 0).float(); ce = lambda l: -((f0_target(f0) * torch.log_softmax(l, -1)).sum(-1) * v)[:, o:].sum() / v[:, o:].sum(); lp, lq = ce(lf), ce(M.aux(he).reshape(lf.shape))
        ws = wr[-1] / sd[-1]; ws = ws - ws.mean((0, 1)); nw = ws.shape[1] // 2 * 2
        sm = lambda head, h: F.smooth_l1_loss(head(h[:a.W, j0 // 4:j1 // 4]).reshape(a.W, -1, ws.shape[-1])[:, :nw], ws[:, :nw]); l1, l2 = sm(M.sem, hd), sm(M.sem2, he)
        bal = z.mean((0, 1)).square().mean(); zc = (z - z.mean((0, 1))).reshape(-1, LBITS); e = zc.square().sum(0).clamp_min(1e-3).sqrt(); C = zc.T @ zc / e.outer(e); cor = (C.square().sum() - LBITS) / LBITS ** 2
        uv = (F.max_pool1d(v[:, None], 5, 1, 2)[:, 0] == 0).float()[:, o:]; luv = (F.relu(gv - gn + 2.0).mean(-1)[:, o:] * uv).sum() / uv.sum().clamp_min(1)
        loss = .06 * lp + .03 * lq + .03 * bal + .1 * cor + .05 * luv + a.sem * (l1 + .5 * l2); log.update(f0=lp, cor=cor, uv=luv, sem=l1, seme=l2)
        og.zero_grad(); torch.autograd.backward([loss, gv, gn], [None, gu, gw]); log['gn'] = nn.utils.clip_grad_norm_(M.parameters(), 1.0); og.step()
        with torch.no_grad():
            d = min(.999, (1 + it) / (10 + it))
            for p, s in zip(ema.parameters(), M.parameters()): p.lerp_(s, 1 - d)
        for n, x in log.items(): acc.setdefault(n, []).append(float(x.detach()))
        it += 1
        if it % 50 == 0: print(f'{it} {t1:.1f}min ' + ' '.join(f'{n}={np.mean(x):.4f}' for n, x in acc.items()), flush=True); acc = {}
        if it % 250 == 0: save(a.ckpt, ema, D, M=M.state_dict(), og=og.state_dict(), od=od.state_dict(), it=it, t=t1, nrm={n: float(x) for n, x in nrm.items()})
        if it % 1000 == 0: save(a.ckpt[:-3] + f'_{it}.pt', ema, D)
    save(a.ckpt[:-3] + '_fin.pt', ema, D)

if __name__ == '__main__': main()
