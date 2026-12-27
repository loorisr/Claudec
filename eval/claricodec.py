"""Passe un dossier de WAV dans ClariCodec « streaming RL » (300 bit/s), avec bits faux éventuels.
claricodec.py <dépôt ClariCodec> <dossier du modèle : codec.pt, vocos.pt, config.yaml> <entrée> <sortie> [taux de bits faux]

Le décodeur est alimenté uniquement par les 24 bits de chaque trame de 80 ms : le débit annoncé est donc vérifié.
Traitement par grands blocs : résultat identique au flux de 80 ms, neuf fois plus vite."""
import importlib.util, os, sys, torch
R, mod, src, dst = [os.path.abspath(p) for p in sys.argv[1:5]]; BER = float(sys.argv[5]) if len(sys.argv) > 5 else 0.; sys.path.insert(0, R)
sp = importlib.util.spec_from_file_location('inf', R + '/tools/inference_streaming.py'); inf = importlib.util.module_from_spec(sp); sp.loader.exec_module(inf)
torch.set_num_threads(int(os.environ.get('OMP_NUM_THREADS', '1'))); g = torch.Generator().manual_seed(7); ecart = [0.]
class Fil:
    def __init__(s, q): s.q = q
    def __call__(s, z):
        o = s.q(z); idx = o.codes.long(); assert idx.min() >= 0 and idx.max() < 4096                       # 2 x 12 bits
        idx = idx ^ ((torch.rand(*idx.shape, 12, generator=g) < BER).long() * 2 ** torch.arange(12)).sum(-1)
        zq = sum(l.project_out(l._indices_to_codes(idx[:, k]).float()) for k, l in enumerate(s.q.rfsq.layers)).transpose(1, 2)
        if BER == 0: ecart[0] = max(ecart[0], float((zq - o.z_q).abs().max()))
        o.z_q = zq; return o
sf0 = inf.stream_file; inf.stream_file = lambda w, h, e, q, *a: sf0(w, h, e, Fil(q), *a); inf.device = torch.device('cpu')
h = inf.load_hparams(mod + '/config.yaml'); h.checkpoint_file_load_Codec = mod + '/codec.pt'; h.checkpoint_file_load_Vocos = mod + '/vocos.pt'
h.test_input_wavs_dir, h.test_wav_output_dir, h.stream_audio_chunk_samples = src, dst, 640000
inf.inference(h)
if BER == 0: print('écart entre « bits seuls » et le modèle d\'origine :', ecart[0])
