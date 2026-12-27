"""Exporte un point de contrôle en modèle int8 : export.py <ckpt> <model/claudec.bin> [dossier du corpus]

Avec un corpus, les couches de sortie du codeur et du décodeur sont arrondies avec soin (voir ajuste) : quelques poids
y sont bien plus grands que les autres, et l'arrondi simple change alors environ 2 % des bits du mode lent."""
import os, sys, struct, zlib, numpy as np, torch
from model import Claudec, ClaudecLow

def dense(W, b):
    W = W.detach().numpy().astype(np.float64); no, ni = W.shape; assert no % 16 == 0
    s = np.abs(W).max(1) / 127 + 1e-12
    q = np.clip(np.round(W / s[:, None]), -127, 127).astype(np.int8)
    blocks = q.reshape(no // 16, 16, ni).transpose(0, 2, 1)                 # bloc, colonne, 16 lignes
    return struct.pack('<II', no, ni) + s.astype('<f4').tobytes() + b.detach().numpy().astype('<f4').tobytes() + blocks.tobytes()
def lin(l): return dense(l.weight, l.bias)
def gru(g): return dense(g.weight_ih_l0, g.bias_ih_l0) + dense(g.weight_hh_l0, g.bias_hh_l0)

def pad(l):                                                          # sorties complétées à un multiple de 16
    W, b = l.weight.detach(), l.bias.detach(); k = -W.shape[0] % 16
    return dense(torch.cat([W, torch.zeros(k, W.shape[1])]), torch.cat([b, torch.zeros(k)]))

def ajuste(l, X):
    """arrondit colonne par colonne ; chaque erreur est compensée par les colonnes suivantes, d'après les entrées X (N, ni)"""
    W = l.weight.detach().double().numpy().copy(); W0 = W.copy(); X = X.double().numpy(); m = X.mean(0); H = (X - m).T @ (X - m) / len(X)
    s = np.abs(W).max(1) / 127 + 1e-12; o = np.argsort(-np.diag(H)); H = H[np.ix_(o, o)]; W = W[:, o]
    U = np.linalg.cholesky(np.linalg.inv(H + .003 * np.diag(H).mean() * np.eye(len(o)))).T; Q = np.zeros_like(W)
    for i in range(len(o)):
        Q[:, i] = np.clip(np.round(W[:, i] / s), -127, 127) * s; W[:, i:] -= np.outer((W[:, i] - Q[:, i]) / U[i, i], U[i, i:])
    k = np.argmax(np.abs(W0[:, o]), 1); R = np.empty_like(Q); R[:, o] = Q; j = o[k]; n = np.arange(len(R)); R[n, j] = np.sign(W0[n, j]) * 127 * s                 # garde l'échelle de la ligne
    l.bias.data += torch.from_numpy((W0 - R) @ m).float(); l.weight.data = torch.from_numpy(R).float()

def calibre(M, corpus):
    from data import Corpus, make_batch; from train_low import TRAIN, channel
    X = {}; h = [l.register_forward_pre_hook(lambda _, a, n=n: X.setdefault(n, []).append(a[0].detach().reshape(-1, a[0].shape[-1])[::1 if n == 'e' else 8])) for n, l in (('e', M.enc.o), ('d', M.dec.o))]
    c = Corpus(corpus, [n for n in TRAIN if os.path.exists(f'{corpus}/{n}.idx.npy')], np.random.default_rng(5)); torch.manual_seed(5); g = np.random.default_rng(6)
    with torch.no_grad():
        for _ in range(12):
            z = M.encode(make_batch(c, 32, 480)[0]); M.dec(channel(z, g) if low else torch.sign(z))
    for t in h: t.remove()
    ajuste(M.enc.o, torch.cat(X['e'])); ajuste(M.dec.o, torch.cat(X['d']))

sd = torch.load(sys.argv[1], weights_only=True)["ema"]; low = 'enc.d2.weight' in sd
M = ClaudecLow() if low else Claudec(); M.load_state_dict(sd, strict=False); e, d = M.enc, M.dec
if len(sys.argv) > 3: calibre(M, sys.argv[3])
body = [lin(e.i), lin(e.c1.c), lin(e.d), gru(e.g1), lin(e.c2.c), gru(e.g2)]
if low: body += [lin(e.d2), gru(e.g3), lin(e.c3.c), gru(e.g4), pad(e.o), lin(d.i), gru(d.g4), lin(d.c4.c), gru(d.g5), lin(d.u2)]
else: body += [lin(e.o), lin(d.i)]
body = b''.join(body + [gru(d.g1), lin(d.c1.c), gru(d.g2), lin(d.u), lin(d.c2.c), gru(d.g3), lin(d.o)])
crc = zlib.crc32(body)
open(sys.argv[2], 'wb').write((b'CLDL' if low else b'CLDC') + struct.pack('<III', 1, crc, 0) + body)
print(f'{len(body)+16} octets, identifiant {crc:08x}')
