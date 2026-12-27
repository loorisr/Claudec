"""Mots faux avec intervalles à 95 %, et écarts entre codecs mesurés sur les mêmes phrases.
stats.py <resultats.json de wer_nemo.py> [codecA-codecB]...          ou  stats.py nom=<wer.csv> ... [nomA-nomB]...

Rééchantillonnage : on retire 5 000 fois les phrases au hasard, avec remise. Un écart est significatif si son
intervalle ne contient pas 0. Comparer deux codecs phrase par phrase est bien plus précis que comparer deux intervalles."""
import csv, json, sys, numpy as np
R, P = {}, []
for x in sys.argv[1:]:
    if x.endswith('.json'):
        for c, v in json.load(open(x)).items(): R.setdefault(c, {}).update({k: (e['langue'], e['s'] + e['d'] + e['i'], e['n']) for k, e in v.items()})
    elif x.endswith('.csv'):
        c, f = x.split('=', 1)
        for r in csv.DictReader(open(f, encoding='utf-8-sig')): s, d, i, h = [int(r[k]) for k in 'SDIH']; R.setdefault(c, {})[r['Filename']] = ('en', s + d + i, s + d + h)
    else: P.append(x)
def tirage(K): return np.random.default_rng(0).integers(0, len(K), (5000, len(K)))
def wer(c, K, I): e, n = np.array([R[c][k][1:] for k in K], float).T; return 100 * e.sum() / n.sum(), 100 * e[I].sum(1) / n[I].sum(1)
q = lambda b: '[{:.1f} ; {:.1f}]'.format(*np.percentile(b, [2.5, 97.5]))
for c in R:
    for l in sorted({v[0] for v in R[c].values()}):
        K = sorted(k for k in R[c] if R[c][k][0] == l); w, b = wer(c, K, tirage(K)); print(f'{c:24s} {l}  {w:5.1f} %  {q(b):16s} {len(K)} phrases')
for p in P:
    a, b = p.split('-')
    for l in sorted({v[0] for v in R[a].values()}):
        K = sorted(k for k in set(R[a]) & set(R[b]) if R[a][k][0] == l)
        if K: I = tirage(K); (wa, ba), (wb, bb) = wer(a, K, I), wer(b, K, I); d = ba - bb; print(f'{a} - {b} {l}  {wa - wb:+.1f} points  {q(d)}', '' if np.percentile(d, 2.5) * np.percentile(d, 97.5) > 0 else '(non significatif)')
