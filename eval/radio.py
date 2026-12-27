"""Banc radio : voix -> codec et modem -> canal HF simulé -> modem et codec -> voix. Lancé par radio.sh.
radio.py <dossier de phrases> <sortie> <mode> <canal:bruit>...

mode  : rade2 (RADE v2), cl500 cl600 (mode lent), c500A c700C (Codec2), ssb (BLU), fargan (vocodeur de RADE seul)
canal : awgn (stable), mpp (évanouissements de 0,7 Hz, échos de 2 ms), mpd (1,4 Hz, 4 ms) ou echoN (0,7 Hz, N ms) ; bruit : dB dans 3 kHz, puissance moyenne, ou inf
Variables : C2 = build du fork de Codec2, avec hfgen ; RADE = dépôt radae construit ; EVAN = évanouissements ; CLAUDEC = libclaudec.so
RADE amélioré : SYNCHRO=1, synchronisation moins nerveuse ; DECODEUR=<point de rade/entraine.py> ; SUFFIXE, ajouté au nom du mode dans la sortie

Toutes les phrases sont mises bout à bout : le récepteur se synchronise une fois au début, comme à l'antenne. Même programme
de canal pour tous, `ch` de Codec2, mêmes évanouissements. Les codecs à bits passent par le modem OFDM et le code correcteur de FreeDV 700D."""
import os, sys; os.environ['OMP_NUM_THREADS'] = '1'
import argparse, ctypes, glob, json, subprocess as sp, tempfile, numpy as np, soundfile as sf
from scipy.signal import resample_poly, lfilter
C2, RADE, EVAN, CLAUDEC = (os.path.abspath(os.environ.get(k, '.')) for k in ('C2', 'RADE', 'EVAN', 'CLAUDEC')); DEMO = RADE + '/build/src/lpcnet_demo'
LEAD, GAP = 3.2, .64                                     # secondes avant et entre les phrases ; multiples des 160 ms d'un paquet

def flux(d):                                             # -> son à 16 kHz, place de chaque phrase
    F = sorted(glob.glob(d + '/*.wav')); a = sf.read(F[0], dtype='float32')[0]; t = int(LEAD * 16000); x, pos = [np.resize(a, t)], {}
    for f in F:
        y = sf.read(f, dtype='float32')[0]; n = int(np.ceil((len(y) / 16000 + GAP) / .16)) * 2560; pos[os.path.basename(f)[:-4]] = (t, len(y)); x.append(np.pad(y, (0, n - len(y)))); t += n
    return np.clip(np.round(np.concatenate(x + [np.zeros(32000, 'f')]) * 32767), -32768, 32767).astype('<i2'), pos

def run(cmd, data): p = sp.run([str(c) for c in cmd], input=data, stdout=sp.PIPE, stderr=sp.PIPE); assert p.returncode == 0, (cmd, p.stderr[-500:]); return p.stdout, p.stderr.decode(errors='replace')
def x8(x): return np.clip(np.round(resample_poly(x.astype('f4'), 1, 2)), -32768, 32767).astype('<i2')
def x16(y): return np.clip(np.round(resample_poly(y.astype('f4'), 2, 1)), -32768, 32767).astype('<i2')

def canal(tx, ch, snr):                                  # deux passages : mesurer la puissance, puis ajouter le bruit voulu ; -> reçu, facteur de crête
    opt = ['-', '-', '-f', 0, '--fading_dir', EVAN] + ([] if ch == 'awgn' else ['--mpp', '--multipath_delay', ch[4:]] if ch[:4] == 'echo' else ['--' + ch]); lit = lambda e, k: float(e.split(k)[1].split()[0])
    _, e = run([C2 + '/src/ch', *opt, '--No', -100], tx.tobytes()); s0, crete = lit(e, 'SNR3k(dB):'), lit(e, 'CPAPR.....:')
    y, e = run([C2 + '/src/ch', *opt, '--No', -100 if snr is None else -100 + s0 - snr], tx.tobytes()); assert 'finished' not in e and (snr is None or abs(lit(e, 'SNR3k(dB):') - snr) < .3), e
    return np.frombuffer(y, '<i2'), crete

# ---- RADE v2 : son émetteur, son récepteur (rx2.py), son vocodeur ----
def demo(opt, x, t):
    with tempfile.TemporaryDirectory() as d: x.tofile(d + '/i'); run([DEMO, opt, d + '/i', d + '/o'], None); return np.fromfile(d + '/o', t)
def reglages(x): return demo('-features', x, '<f4').reshape(-1, 36)
def fargan(f): return demo('-fargan-synthesis', f.astype('<f4'), '<i2')
def rade():
    sys.path.insert(0, RADE); import torch; torch.set_num_threads(1); torch.manual_seed(0)
    from radae import RADAE; from models_sync import FrameSyncNet; import radae_v2 as V
    A = argparse.Namespace(agc=True, fix_delta_hat=0, timing_pi=True, timing_kp=.002, timing_ki=2e-6, timing_rate_max_ppm=250, hangover=75, wrong_k=True, eoo=True, limit_pitch=True, mute=False, verbose=False, reset_output_on_resync=False, rx_cal=json.load(open(RADE + '/250725/rx_v2_cal.json')))
    m = RADAE(21, 56, EbNodB=100, Nzmf=1, rate_Fs=True, bottleneck=0, cyclic_prefix=.004, time_offset=-16, correct_time_offset=-8, w1_dec=128, w1_dec_stateful=128)
    d = m.state_dict(); p = torch.load(RADE + '/250725/checkpoints/checkpoint_epoch_200.pth', map_location='cpu', weights_only=True)['state_dict']; d.update({k: v for k, v in p.items() if k in d and v.shape == d[k].shape}); m.load_state_dict(d, strict=False); m.core_decoder_statefull_load_state_dict(); m.eval()
    s = FrameSyncNet(56); s.load_state_dict(torch.load(RADE + '/250725a_ml_sync', map_location='cpu', weights_only=True)); s.eval(); return torch, m, s, V, A
def rade_tx(x):
    torch, m, *_ = rade(); f = reglages(x); f = f[:len(f) // 4 * 4, :20]; f = np.concatenate([f, -np.ones((len(f), 1), 'f')], 1)
    with torch.inference_mode(): z = m.core_encoder(torch.tensor(f)[None]); y = (z[..., ::2] + 1j * z[..., 1::2]).reshape(-1, m.Nc) @ m.Winv; y = torch.cat([y[:, -m.Ncp:], y], 1).reshape(-1).numpy()
    return np.clip(np.round(y.real * 4000), -32768, 32767).astype('<i2')
def rade_rx(y):
    torch, m, s, V, A = rade(); from radae import complex_bpf; L, Ncp, M = 160, m.Ncp, m.M
    def autocorr(o):                                     # mêmes calculs que RADE, sans boucle : quatre fois plus vite, même sortie
        b = o.rx_buf.astype(np.complex128); p = np.cumsum(np.r_[0, b[:-M] * b[M:].conj()]); e = np.cumsum(np.r_[0, np.abs(b) ** 2]); i = L + np.arange(L)
        o.Ry_norm = (2 * (p[i] - p[i - Ncp]) / (e[i] - e[i - Ncp] + e[i + M] - e[i - Ncp + M] + 1e-12)).astype(np.complex64); o.Ry_smooth = o.ALPHA * o.Ry_smooth + (1 - o.ALPHA) * o.Ry_norm
    def gain(o, r): a = o.AGC_ALPHA; o.agc_power = float(lfilter([1 - a], [1, -a], np.abs(r) ** 2, zi=[a * o.agc_power])[0][-1]); return float(np.clip(o.agc_target / (np.sqrt(o.agc_power) + 1e-6), .1, 10))
    V.RADEv2Receiver._compute_autocorr, V.RADEv2Receiver._compute_gain = autocorr, gain
    w = m.w.numpy(); rx = (y / 4000).astype(np.csingle); f = complex_bpf(101, 8000, 1.2 * (w[-1] - w[0]) * 8000 / (2 * np.pi), (w[-1] + w[0]) * 8000 / (4 * np.pi), 160000); rx = np.concatenate([f.bpf(rx[i:i + 160000]).copy() for i in range(0, len(rx), 160000)])
    if os.environ.get('SYNCHRO'): A.hangover = 200; calme(V.RADEv2Receiver)
    r = V.RADEv2Receiver(m, s, A); nin = L; p = nsync = 0; out = []; Z = {}; ref = None; vide = reglages(np.zeros(16000, '<i2'))[50]
    with torch.inference_mode():
        while p + nin < len(rx):
            r.s += 1; a, p = p, p + nin; r.state, f, nin, *_ = r._process_symbol(rx[a:p], nin); nsync += r.state == 'sync'; r.timing_adj = 1
            if f is None: continue
            r.i += 1; ref = p % 320 if ref is None else ref; k = int(np.floor((p - ref) / 320 + .25))      # place de la trame : une trame non reçue laisse un silence, pas un décalage
            while len(out) < k: out.append(np.tile(vide, (4, 1)))
            if len(out) == k: g = np.zeros((4, 36), 'f'); g[:, :20] = f[0, :, :20].numpy(); out.append(g); Z[k] = r.az_hat[0, 0].clone()
        if os.environ.get('DECODEUR'): out = decode(os.environ['DECODEUR'], Z, len(out), vide)
    return fargan(np.concatenate(out)), dict(synchro=nsync / max(1, r.s), acquisitions=r.n_acq)

def calme(R):                                            # la synchronisation d'origine lâche au moindre doute : deux règles plus patientes
    pas, fin = R._process_sync, R._detect_eoo
    def eoo(o):                                          # « fin de transmission » : à confirmer par la disparition du signal
        if fin(o): o.fin = 40; o.eoo_smooth = 0.
        return False
    def sync(o, sig, sine):                              # saut de calage ou de fréquence : 0,5 s de confirmation au lieu de 0,1 s
        c = o.count1; o.count1 = -10 ** 9; suite, f = pas(o, sig, sine); o.fin = max(0, getattr(o, 'fin', 0) - 1)
        if o.fin and not sig: o.fin = o.count = 0; return 'idle', None
        o.count1 = c + 1 if sig and (o.new_sig_delta_hat or o.new_sig_f_hat) else 0
        if o.count1 == 25 and suite == 'sync': suite = 'idle'; o.count = o.count1 = 0
        return suite, f
    R._process_sync, R._detect_eoo = sync, eoo
def decode(pt, Z, N, vide):                              # trames remises à leur place, zéros là où rien n'est arrivé ; 0,5 s sans rien = silence
    import torch; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)) + '/../rade'); from recepteur import charge; d = charge(pt); z = torch.zeros(1, N + d.D, 56); recu = np.zeros(N, bool)
    for k, v in Z.items(): z[0, k] = v; recu[k] = True
    with torch.inference_mode(): g = d(z)[0][0].numpy()[..., :20].copy()
    g[..., 18] = np.maximum(g[..., 18], -1.4); trou = np.convolve(~recu, np.ones(13), 'same') >= 13
    return [np.tile(vide, (4, 1)) if trou[k] else np.c_[g[k], np.zeros((4, 16), 'f')] for k in range(N)]

# ---- codecs à bits, modem 700D et code correcteur ----
def claudec():
    L = ctypes.CDLL(CLAUDEC); L.claudec_encoder_create_mode.restype = L.claudec_decoder_create_mode.restype = ctypes.c_void_p; return L
def cl_enc(x, nb):                                       # nb octets par paquet de 80 ms
    L = claudec(); e = ctypes.c_void_p(L.claudec_encoder_create_mode(1)); b = ctypes.create_string_buffer(8); o = []; x = np.ascontiguousarray(x[:len(x) // 1280 * 1280])
    for i in range(0, len(x), 1280): assert L.claudec_encode(e, x[i:i + 1280].ctypes.data_as(ctypes.c_void_p), b, nb) == nb; o.append(b.raw[:nb])
    return np.unpackbits(np.frombuffer(b''.join(o), 'u1'))
def cl_dec(q, nb):                                       # q : 1 = bit à 0, -1 = bit à 1, 0 = inconnu
    L = claudec(); d = ctypes.c_void_p(L.claudec_decoder_create_mode(1)); l = (-2 * np.arctanh(np.clip(q, -.9995, .9995))).astype('<f4').reshape(-1, 8 * nb); y = np.zeros((len(l), 1280), '<i2')
    for i in range(len(l)): L.claudec_decode_soft(d, l[i].ctypes.data_as(ctypes.c_void_p), 8 * nb, y[i].ctypes.data_as(ctypes.c_void_p))
    return y.ravel()
def bits_tx(x, mode):                                    # -> signal émis, bits, nombre de bits par paquet radio de 160 ms
    b = cl_enc(x, int(mode[2:]) // 100) if mode[:2] == 'cl' else np.frombuffer(run([C2 + '/src/c2enc', mode[1:], '-', '-', '--bitperchar'], x8(x).tobytes())[0], 'u1')
    nd = {'c700C': 112, 'c500A': 80}.get(mode) or int(mode[2:]) * 16 // 100; return np.frombuffer(run([C2 + '/unittest/hfgen', 'tx', nd, 1], b.tobytes())[0], '<i2'), b, nd
def bits_rx(y, b, nd, mode):
    q = np.frombuffer(run([C2 + '/unittest/hfgen', 'rx', nd, int(mode != 'c700C')], y.tobytes())[0], '<f4').reshape(-1, nd); t = b[:len(b) // nd * nd].reshape(-1, nd)
    e = [np.mean((q[k:][:len(t)] < 0) != t[:len(q) - k]) for k in range(5)]; k = int(np.argmin(e)); u, v = q[k:][:len(t)], t[:len(q) - k]; perdu = ~(u != 0).any(1); faux = (u < 0) != v
    st = dict(bits_faux=float(faux[~perdu].mean()), perdus=float(perdu.mean()), paquets_faux=float((faux | perdu[:, None]).any(1).mean()))
    if mode[:2] == 'cl': return cl_dec(q.ravel(), int(mode[2:]) // 100), st
    o = x16(np.frombuffer(run([C2 + '/src/c2dec', mode[1:], '-', '-', '--softdec'], q.tobytes())[0], '<i2')); z = ~(q != 0).any(1)
    if mode == 'c700C': o = o[:len(o) // 2560 * 2560].reshape(-1, 2560).copy(); o[z[:len(o)]] = 0; o = o.ravel()      # 700C ne sait pas qu'un paquet est perdu : silence
    return o, st

# ---- BLU : niveau égalisé par phrase, puis le compresseur utilisé par RADE dans ses comparaisons ----
def ssb_tx(x, pos):
    y = x8(x).astype('f8'); a = min(p[0] for p in pos.values()) // 2
    for s in [slice(t // 2, (t + n) // 2) for t, n in pos.values()] + [slice(0, a)]: y[s] *= 2048 / (np.sqrt(np.mean(y[s] ** 2)) + 1e-9)
    y = np.clip(np.round(y), -32768, 32767).astype('<i2').tobytes()
    for o in ([], ['--No', -100, '--clip', 16384, '--gain', 6], ['--clip', 16384, '--ssbfilt', 0]): y, _ = run([C2 + '/src/ch', '-', '-'] + o, y)
    return (np.frombuffer(y, '<i2') * .35).round().astype('<i2')

def retard(x, y):                                        # par corrélation des enveloppes, pas de 2 ms
    e = lambda v: np.log(np.maximum(np.abs(v[:len(v) // 32 * 32].astype('f8').reshape(-1, 32)).mean(1), 30)); a, b = e(x), e(y); n = min(len(a), len(b)); a, b = a[:n] - a[:n].mean(), b[:n] - b[:n].mean()
    return int(np.argmax(np.fft.irfft(np.fft.rfft(b, 2 * n) * np.fft.rfft(a, 2 * n).conj())[:500])) * 32

if __name__ == '__main__':
    d, sortie, mode, *points = sys.argv[1:]; x, pos = flux(d); fixe = None
    if mode == 'rade2': tx = rade_tx(x)
    elif mode == 'ssb': tx = ssb_tx(x, pos); fixe = retard(x, x16(canal(tx, 'awgn', None)[0]))                       # mesuré sans bruit : sous le bruit, l'enveloppe ne suffit plus
    elif mode != 'fargan': tx, b, nd = bits_tx(x, mode)
    for p in points:
        ch, snr = p.split(':'); nom = f'{mode}{os.environ.get("SUFFIXE", "")}_{ch}_{snr.replace("-", "m")}'; st = {}                                # m3 = -3 dB
        if mode == 'fargan': y = fargan(reglages(x))
        else:
            r, st['crete_dB'] = canal(tx, ch, None if snr == 'inf' else float(snr))
            if mode == 'rade2': y, s = rade_rx(r); st.update(s)
            elif mode == 'ssb': y = x16(r)
            else: y, s = bits_rx(r, b, nd, mode); st.update(s)
        k0 = retard(x, y) if fixe is None else fixe; y = np.r_[y, np.zeros(max(0, len(x) + k0 + 16000 - len(y)), '<i2')]; os.makedirs(f'{sortie}/{nom}', exist_ok=True)
        for k, (t, n) in pos.items(): sf.write(f'{sortie}/{nom}/{k}.wav', y[max(0, t + k0 - 3200):t + k0 + n + 4800], 16000, subtype='PCM_16')
        json.dump(st, open(f'{sortie}/{nom}.json', 'w')); print(nom, {k: round(v, 4) for k, v in st.items()}, flush=True)
