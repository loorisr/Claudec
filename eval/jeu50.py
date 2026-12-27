"""Premier jeu de test (50 phrases, tableau principal du README) : 13 LibriTTS-R test-clean, 24 FLEURS-R français, 13 anglais.
jeu50.py <dossier : ttstest.parquet, {fr_fr,en_us}_test.tar.gz et .tsv> <sortie>      à mesurer avec train/metrics.py et train/wer.py"""
import csv, io, json, os, sys, tarfile, numpy as np, pyarrow.parquet as pq, soundfile as sf
from scipy.signal import resample_poly
src, out = sys.argv[1:3]; meta = {}; vus = set(); os.makedirs(out + '/ref', exist_ok=True)
def put(nom, raw, txt):
    x, fs = sf.read(io.BytesIO(raw)); g = np.gcd(fs, 16000); x = resample_poly(x, 16000 // g, fs // g)
    if not 4.5 * 16000 < len(x) < 11 * 16000: return False
    x *= .05 / x.std(); x *= min(1, .95 / abs(x).max()); sf.write(f'{out}/ref/{nom}.wav', x[:len(x) // 640 * 640], 16000, subtype='PCM_16'); meta[nom] = txt; return True
for b in pq.ParquetFile(src + '/ttstest.parquet').iter_batches(64):
    for r in b.to_pylist():
        if len(vus) < 13 and r['speaker_id'] not in vus and put(f'tts{len(vus)}', r['audio']['bytes'], r['text_normalized']): vus.add(r['speaker_id'])
for l, la in (('fr_fr', 'fr'), ('en_us', 'en')):
    T = {r[1]: (r[2], r[6]) for r in csv.reader(open(f'{src}/{l}_test.tsv'), delimiter='\t', quoting=csv.QUOTE_NONE)}; n = k = 0; genre = {}
    with tarfile.open(f'{src}/{l}_test.tar.gz') as t:
        for m in t:
            f = m.name.split('/')[-1]
            if n == 24: break
            if f not in T: continue
            k += 1
            if k % 5 or genre.get(T[f][1], 0) >= 12 and k < 260: continue
            if put(f'{la}{n}', t.extractfile(m).read(), T[f][0]): n += 1; genre[T[f][1]] = genre.get(T[f][1], 0) + 1
json.dump(meta, open(out + '/meta.json', 'w'), ensure_ascii=False, indent=0); print(len(meta), 'phrases')
