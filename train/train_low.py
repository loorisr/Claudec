"""Mode lent (300 à 700 bit/s, paquets de 80 ms) : entraînement pour l'intelligibilité.
train_low.py <corpus> <ckpt> <whisper.safetensors> --minutes 120 [--base ckpt_mode_normal | --resume ckpt]

Quatre objectifs sur le son produit, dont les gradients sont ramenés à une même échelle puis pondérés :
spectre, juge (traits de l'encodeur Whisper), discriminateur, et traits du discriminateur.
"""
import argparse, copy, math, os, time
import numpy as np, torch, torch.nn as nn, torch.nn.functional as F
from model import *
from data import Loader
from train import SpecLoss, Disc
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
    a = argparse.ArgumentParser(); a.add_argument('root'); a.add_argument('ckpt'); a.add_argument('juge')
    a.add_argument('--minutes', type=float, default=60); a.add_argument('--resume'); a.add_argument('--base'); a.add_argument('--seed', type=int, default=1)
    a.add_argument('-B', type=int, default=20); a.add_argument('-T', type=int, default=240); a.add_argument('-W', type=int, default=10)
    a.add_argument('--lr', type=float, default=8e-4); a.add_argument('--lrmin', type=float, default=.05); a.add_argument('--steps', type=int, default=0)
    a.add_argument('--taps', type=int, nargs='*', default=[]); a.add_argument('--wm', type=float, nargs=4, default=[1., 1., .25, .5], help='poids : spectre juge adversaire traits')
    a.add_argument('--sem', type=float, default=.5); a.add_argument('--dwarm', type=int, default=200)
    a = a.parse_args(); torch.manual_seed(a.seed); rng = np.random.default_rng(a.seed + 100)
    M = ClaudecLow(); L = SpecLoss(); D = Disc(); W = WhisperEnc(a.juge)
    if a.base: print('poids repris du mode normal :', M.load_base(torch.load(a.base, weights_only=True)['ema']))
    if a.resume: r = torch.load(a.resume, weights_only=True); M.load_state_dict(r['ema']); D.load_state_dict(r['disc'])
    ema = copy.deepcopy(M); t1 = 0; it = 0; og = torch.optim.AdamW(M.parameters(), a.lr, betas=(.8, .98), weight_decay=1e-3)
    od = torch.optim.AdamW(D.parameters(), 2e-4, betas=(.5, .9))
    names = [n for n in TRAIN if os.path.exists(f'{a.root}/{n}.idx.npy')]; print(len(names), 'corpus', flush=True)
    if os.path.exists(a.ckpt):                                            # reprise exacte après une coupure
        r = torch.load(a.ckpt, weights_only=True); M.load_state_dict(r['M']); ema.load_state_dict(r['ema']); D.load_state_dict(r['disc']); og.load_state_dict(r['og']); od.load_state_dict(r['od'])
        it, t1 = r['it'], r['t']; a.seed += it; rng = np.random.default_rng(a.seed + 100); print('reprise a', it, round(t1), 'min', flush=True)
    ld = Loader(a.root, names, a.B, a.T, seed=1000 * a.seed); acc = {}; nrm = {}; o0 = 40; amp = lambda: torch.autocast('cpu', dtype=torch.bfloat16)
    t0 = time.time() - 60 * t1
    while True:
        el = (time.time() - t0) / 60 / a.minutes
        if (a.steps and it >= a.steps) or el >= 1: break
        lr = a.lr * min(1, (it + 1) / 200) * (a.lrmin + (1 - a.lrmin) * .5 * (1 + math.cos(math.pi * el)))
        for g in og.param_groups: g['lr'] = lr
        X, Y, P, f0 = next(ld); log = {}
        z, he = M.encode(X, True); q = channel(z, rng); gv, gn, lf, hd = M.dec(q, True)
        yg = M.syn(gv, gn, P, torch.randn_like(P)); y = yg.detach()[:, o0 * HOP:].requires_grad_(); r = Y[:, o0 * HOP:]
        # objectifs sur le son : un gradient chacun
        G = {}; ls = L(y, r); G['spec'], = torch.autograd.grad(ls, y); log['spec'] = ls
        with torch.no_grad(), amp(): wr = [v.float() for v in W(r[:a.W], a.taps)]
        with amp(): wy = W(y[:a.W], a.taps)
        sd = [v.reshape(-1, v.shape[-1]).std(0).clamp_min(1e-2) for v in wr]
        lj = sum(F.smooth_l1_loss(u.float() / s, v / s) for u, v, s in zip(wy, wr, sd)) / len(wr); G['juge'], = torch.autograd.grad(lj, y); log['juge'] = lj
        if it % 2 == 0 or it >= a.dwarm:                                  # discriminateur : 8 extraits d'une seconde
            o = int(rng.integers(y.shape[1] - FS + 1)); I = torch.from_numpy(rng.permutation(a.B)[:8]); ys, rs = y[I, o:o + FS], r[I, o:o + FS]
            with amp(): dr, dg = D(rs), D(ys.detach())
            lod = sum(((1 - u[0].float()) ** 2).mean() + (v[0].float() ** 2).mean() for u, v in zip(dr, dg)) / 3; od.zero_grad(); lod.backward(); od.step(); log['D'] = lod
            if it >= a.dwarm:
                for p in D.parameters(): p.requires_grad_(False)
                with amp(): dg = D(ys)
                lg = sum(((1 - v[0].float()) ** 2).mean() for v in dg) / 3; fm = sum((u_.detach().float() - v_.float()).abs().mean() for u, v in zip(dr, dg) for u_, v_ in zip(u[1], v[1])) / 15
                G['adv'], = torch.autograd.grad(lg, y, retain_graph=True); G['fm'], = torch.autograd.grad(fm, y); log['G'], log['fm'] = lg, fm
                for p in D.parameters(): p.requires_grad_(True)
        gy = torch.zeros_like(y)
        for (k, g), w in zip(G.items(), a.wm):
            n = g.norm(); nrm[k] = n if k not in nrm else nrm[k] * .98 + n * .02; gy += w * nrm['spec'] / nrm[k] * g       # tout à l'échelle de la perte spectrale
        # objectifs internes
        v = (f0 > 0).float(); ce = lambda l: -((f0_target(f0) * torch.log_softmax(l, -1)).sum(-1) * v)[:, o0:].sum() / v[:, o0:].sum()
        la = M.aux(he).reshape(lf.shape); lp, lq = ce(lf), ce(la)
        ws = wr[-1] / sd[-1]; ws = ws - ws.mean((0, 1)); nw = ws.shape[1] // 2 * 2
        sm = lambda head, h: F.smooth_l1_loss(head(h[:a.W, o0 // 4:]).reshape(a.W, -1, ws.shape[-1])[:, :nw], ws[:, :nw])
        l1, l2 = sm(M.sem, hd), sm(M.sem2, he)
        bal = z.mean((0, 1)).square().mean(); zc = (z - z.mean((0, 1))).reshape(-1, LBITS); e = zc.square().sum(0).clamp_min(1e-3).sqrt(); C = zc.T @ zc / e.outer(e); cor = (C.square().sum() - LBITS) / LBITS ** 2
        uv = (F.max_pool1d(v[:, None], 5, 1, 2)[:, 0] == 0).float()[:, o0:]; luv = (F.relu(gv - gn + 2.0).mean(-1)[:, o0:] * uv).sum() / uv.sum().clamp_min(1)
        loss = .15 * lp + .1 * lq + .05 * bal + .3 * cor + .12 * luv + a.sem * (l1 + .5 * l2); log.update(f0=lp, f0e=lq, bal=bal, cor=cor, uv=luv, sem=l1, seme=l2)
        og.zero_grad(); torch.autograd.backward([loss, yg], [None, F.pad(gy, (o0 * HOP, 0))]); log['gn'] = nn.utils.clip_grad_norm_(M.parameters(), 1.0); og.step()
        with torch.no_grad():
            d = min(.999, (1 + it) / (10 + it))
            for p, s in zip(ema.parameters(), M.parameters()): p.lerp_(s, 1 - d)
        for k, x in log.items(): acc.setdefault(k, []).append(float(x.detach()))
        it += 1
        if it % 50 == 0: print(f'{it} {(time.time()-t0)/60:.1f}min lr={lr:.1e} ' + ' '.join(f'{k}={np.mean(x):.4f}' for k, x in acc.items()), flush=True); acc = {}
        if it % 200 == 0: save(a.ckpt, ema, D, M=M.state_dict(), og=og.state_dict(), od=od.state_dict(), it=it, t=(time.time() - t0) / 60)
        if it % 2000 == 0: save(a.ckpt[:-3] + f'_{it}.pt', ema, D)
    save(a.ckpt[:-3] + '_fin.pt', ema, D)

if __name__ == '__main__': main()
