"""Intelligibilité par reconnaissance vocale. wer.py <meta.json> <sortie.json> <dossier>...
Détaille substitutions/omissions/insertions par phrase et garde les transcriptions."""
import sys, os, json, glob, multiprocessing as mp
import numpy as np, soundfile as sf
from scipy.signal import resample_poly
from metrics import norm
W = None
def init():
    global W
    from faster_whisper import WhisperModel; W = WhisperModel('small', device='cpu', compute_type='int8', cpu_threads=1)
def job(f):
    y, fs = sf.read(f, dtype='float32'); y = resample_poly(y, 2, 1).astype('float32') if fs == 8000 else y
    k = os.path.basename(f)[:-4]
    return f, ' '.join(s.text for s in W.transcribe(y, language='fr' if k[:2] == 'fr' else 'en', beam_size=1, temperature=0.0, condition_on_previous_text=False)[0])
if __name__ == '__main__':
    import jiwer
    meta = json.load(open(sys.argv[1])); R = {}
    n = os.environ.get('ONLY', '')
    with mp.Pool(4, init) as p:
        for f, h in p.imap_unordered(job, [f for d in sys.argv[3:] for f in sorted(glob.glob(f'{d}/{n}*.wav'))]):
            d, k = os.path.split(f); k = k[:-4]; a = ' '.join(norm(meta[k])); o = jiwer.process_words(a, ' '.join(norm(h)) or '_')
            R.setdefault(d, {})[k] = dict(n=len(a.split()), s=o.substitutions, d=o.deletions, i=o.insertions, hyp=h)
    json.dump(R, open(sys.argv[2], 'w'), ensure_ascii=False, indent=0)
    for d in sys.argv[3:]:
        v = R[d].values(); N = sum(x['n'] for x in v); e = [x['s'] + x['d'] + x['i'] for x in v]
        print(f"{d:28s} WER {100*sum(e)/N:.1f}%  (S {100*sum(x['s'] for x in v)/N:.0f} O {100*sum(x['d'] for x in v)/N:.0f} I {100*sum(x['i'] for x in v)/N:.0f})"
              f"  plafonne a 100% par phrase {100*sum(min(a, x['n']) for a, x in zip(e, v))/N:.1f}%  phrases>100% : {sum(a > x['n'] for a, x in zip(e, v))}", flush=True)
