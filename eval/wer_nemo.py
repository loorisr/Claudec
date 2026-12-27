"""Mots faux selon les reconnaissances vocales de NVIDIA (NeMo).
wer_nemo.py <jeu> <sortie.json> --en juges/en_xl.nemo --fr juges/fr.nemo <dossier>...

<jeu> vient de jeux.py. Les phrases passent dans le juge de leur langue. bf16 : mêmes transcriptions qu'en 32 bits
sur nos essais, plus vite sur les processeurs récents (--fp32 pour s'en passer)."""
import argparse, json, logging, os, re, unicodedata, warnings; warnings.filterwarnings('ignore'); os.environ.setdefault('HF_HUB_OFFLINE', '1')
import torch; from jiwer import process_words
from nemo.utils import logging as nl; nl.setLevel(logging.ERROR)
import nemo.collections.asr as A
a = argparse.ArgumentParser(); a.add_argument('jeu'); a.add_argument('json'); a.add_argument('dossiers', nargs='+'); a.add_argument('--en'); a.add_argument('--fr'); a.add_argument('--fp32', action='store_true'); a.add_argument('-B', type=int, default=8); a = a.parse_args()
torch.set_num_threads(int(os.environ.get('OMP_NUM_THREADS', os.cpu_count()))); M = json.load(open(a.jeu + '/meta.json'))
def mots(s, l):
    if l == 'en':
        try: from whisper_normalizer.english import EnglishTextNormalizer as N; mots.n = getattr(mots, 'n', None) or N(); return mots.n(s).split()
        except ImportError: pass
    return re.sub(r'[^\w]+', ' ', unicodedata.normalize('NFC', s.lower())).split()
R = {}
for l, f in (('en', a.en), ('fr', a.fr)):
    K = [k for k in M if M[k]['langue'] == l and all(os.path.exists(f'{d}/{k}.wav') for d in a.dossiers)]
    if not f or not K: continue
    m = A.models.ASRModel.restore_from(f, map_location='cpu').eval()
    if hasattr(m, 'ctc_decoder'): m.change_decoding_strategy(decoder_type='ctc')
    for d in a.dossiers:
        with torch.inference_mode(), torch.autocast('cpu', dtype=torch.bfloat16, enabled=not a.fp32): H = m.transcribe([f'{d}/{k}.wav' for k in K], batch_size=a.B, verbose=False)
        H = H[0] if isinstance(H, tuple) else H; c = os.path.basename(d.rstrip('/'))
        for k, h in zip(K, H):
            h = h.text if hasattr(h, 'text') else h; r = mots(M[k]['texte'], l); o = process_words(' '.join(r), ' '.join(mots(h, l)) or '_')
            R.setdefault(c, {})[k] = dict(langue=l, n=len(r), s=o.substitutions, d=o.deletions, i=o.insertions, hyp=h)
        v = [x for x in R[c].values() if x['langue'] == l]; print(f"{c:24s} {l}  {100 * sum(x['s'] + x['d'] + x['i'] for x in v) / sum(x['n'] for x in v):5.1f} %  ({len(v)} phrases)", flush=True)
json.dump(R, open(a.json, 'w'), ensure_ascii=False, indent=0)
