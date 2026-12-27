"""Réglages du vocodeur de RADE pour tout le corpus : 20 valeurs par trame de 10 ms, en demi-précision.
reglages.py <dossier de train/prepare.py> <sortie> <archive>...      RADE = dépôt radae construit"""
import os, sys, subprocess as sp, tempfile, numpy as np
D, O, *noms = sys.argv[1:]; os.makedirs(O, exist_ok=True); C = 60000
for n in noms:
    a = np.memmap(f'{D}/{n}.pcm', np.int16, 'r'); N = len(a) // 160
    with open(f'{O}/{n}.f16.tmp', 'wb') as g, tempfile.TemporaryDirectory(dir=O) as t:
        for i in range(0, N, C):                         # par morceaux de 10 minutes, avec 20 trames de reprise
            p = min(i, 20); a[(i - p) * 160:min(N, i + C) * 160].tofile(t + '/i'); sp.run([os.environ['RADE'] + '/build/src/lpcnet_demo', '-features', t + '/i', t + '/o'], check=True, stderr=sp.DEVNULL)
            f = np.fromfile(t + '/o', '<f4').reshape(-1, 36)[p:, :20]; k = min(N, i + C) - i; np.pad(f, ((0, max(0, k - len(f))), (0, 0)), 'edge')[:k].astype('<f2').tofile(g)
    os.replace(f'{O}/{n}.f16.tmp', f'{O}/{n}.f16'); print(n, N, 'trames', flush=True)
