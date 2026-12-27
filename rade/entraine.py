"""Entraîne le décodeur amélioré de RADE v2, codeur d'origine figé.
entraine.py <dossier de reglages.py> <dossier de prepare.py> <sortie.pt> [--minutes 45] [--reprend x.pt]      RADE = dépôt radae construit"""
import argparse, copy, glob, os, queue, threading, time, numpy as np, torch
from recepteur import *
class Donnees:
    def __init__(s, reg, idx, seed):
        s.g = np.random.default_rng(seed); N = sorted(os.path.basename(f)[:-4] for f in glob.glob(reg + '/*.f16')); s.c = [(np.memmap(f'{reg}/{n}.f16', '<f2', 'r').reshape(-1, 20), np.load(f'{idx}/{n}.idx.npy')) for n in N]
        p = np.array([i[:, 1].sum() for _, i in s.c]) ** .7; s.p = p / p.sum()                                   # les petites langues un peu plus souvent
    def lot(s, B, T):                                    # T trames de 10 ms, prises dans une même phrase
        o = np.zeros((B, T, 21), 'f4')
        for b in range(B):
            f, i = s.c[s.g.choice(len(s.c), p=s.p)]; i = i[i[:, 1] > T]; d, n = i[s.g.integers(len(i))]; d += s.g.integers(n - T); o[b, :, :20] = f[d:d + T]
        o[..., 20] = s.g.choice([-1., 1.], (B, T // 4)).repeat(4, 1); return torch.from_numpy(o)                 # bit auxiliaire de RADE
if __name__ == '__main__':
    p = argparse.ArgumentParser(); p.add_argument('reg'); p.add_argument('idx'); p.add_argument('o'); p.add_argument('--minutes', type=float, default=45); p.add_argument('--reprend'); p.add_argument('--D', type=int, default=4)
    p.add_argument('--B', type=int, default=48); p.add_argument('--T', type=int, default=100); p.add_argument('--lr', type=float, default=1e-3); p.add_argument('--lrb', type=float, default=5e-4); p.add_argument('--fils', type=int, default=4); a = p.parse_args(); torch.set_num_threads(a.fils)
    enc, vieux = origine(); m = charge(a.reprend).train() if a.reprend else Decodeur(a.D); ema = copy.deepcopy(m); D, C = Donnees(a.reg, a.idx, 1), Canal(2); torch.manual_seed(3); Q = queue.Queue(6)
    opt = torch.optim.Adam([dict(params=[q for n, q in m.named_parameters() if n[:2] != 'b.'], lr=a.lr), dict(params=m.b.parameters(), lr=a.lrb)], betas=(.8, .99)); lr0 = [a.lr, a.lrb]
    def prod():
        while True:
            x = D.lot(a.B, 4 * (a.T + m.D))
            with torch.inference_mode(): Q.put((x, C(enc(x))))
    threading.Thread(target=prod, daemon=True).start(); t0 = time.time(); it = n = 0; S = np.zeros(3)
    while (e := (time.time() - t0) / 60) < a.minutes:
        for g, l in zip(opt.param_groups, lr0): g['lr'] = l * min(1, it / 200) * (.5 * (1 + np.cos(np.pi * e / a.minutes)) * .95 + .05)
        x, r = (v.clone() for v in Q.get()); y = m(r); x = x[:, :4 * a.T].reshape(a.B, a.T, 4, 21); L = perte(y, x); aux = (y[..., 20] - x[..., 20]).square() / 72
        opt.zero_grad(); (L + aux)[:, 5:].mean().backward(); torch.nn.utils.clip_grad_norm_(m.parameters(), 1.); opt.step(); it += 1
        with torch.no_grad():
            for u, v in zip(ema.parameters(), m.parameters()): u.lerp_(v, 1 - min(.999, it / (it + 20)))
            S[0] += L[:, 5:].mean().item(); n += 1
            if it % 10 == 0: S[1:] += L[:, 5:].mean().item(), perte(vieux(r)[:, :4 * a.T].reshape(a.B, a.T, 4, 21), x)[:, 5:].mean().item()
        if it % 100 == 0: print(f'{it} {e:.1f} min  erreur {S[0] / n:.4f} ; mêmes lots : nouveau {S[1] / n * 10:.4f}, origine {S[2] / n * 10:.4f}', flush=True); S[:] = n = 0
        if it % 500 == 0: torch.save(dict(ema=ema.state_dict(), it=it, D=m.D), a.o)
    torch.save(dict(ema={k: v.half() for k, v in ema.state_dict().items()}, it=it, D=m.D), a.o); print('fini', it)                        # demi-précision : 3,3 Mo
