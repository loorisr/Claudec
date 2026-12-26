"""Exporte un point de contrôle en modèle int8 : export.py <ckpt> <model/claudec.bin>"""
import sys, struct, zlib, numpy as np, torch
from model import Claudec

def dense(W, b):
    W = W.detach().numpy().astype(np.float64); no, ni = W.shape; assert no % 16 == 0
    s = np.abs(W).max(1) / 127 + 1e-12
    q = np.clip(np.round(W / s[:, None]), -127, 127).astype(np.int8)
    blocks = q.reshape(no // 16, 16, ni).transpose(0, 2, 1)                 # bloc, colonne, 16 lignes
    return struct.pack('<II', no, ni) + s.astype('<f4').tobytes() + b.detach().numpy().astype('<f4').tobytes() + blocks.tobytes()
def lin(l): return dense(l.weight, l.bias)
def gru(g): return dense(g.weight_ih_l0, g.bias_ih_l0) + dense(g.weight_hh_l0, g.bias_hh_l0)

M = Claudec(); M.load_state_dict(torch.load(sys.argv[1], weights_only=True)["ema"], strict=False); e, d = M.enc, M.dec
body = b''.join([lin(e.i), lin(e.c1.c), lin(e.d), gru(e.g1), lin(e.c2.c), gru(e.g2), lin(e.o),
                 lin(d.i), gru(d.g1), lin(d.c1.c), gru(d.g2), lin(d.u), lin(d.c2.c), gru(d.g3), lin(d.o)])
crc = zlib.crc32(body)
open(sys.argv[2], 'wb').write(b'CLDC' + struct.pack('<III', 1, crc, 0) + body)
print(f'{len(body)+16} octets, identifiant {crc:08x}')
