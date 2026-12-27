"""Lance le script de mesure de ClariCodec (cal_wer.py), non modifié, en bf16.
wer_claricodec.py <dépôt ClariCodec> <juge.nemo> <jeu> <dossier de WAV> <sortie>      -> <sortie>/wer.csv"""
import os, runpy, sys, torch, yaml
R, nemo, jeu, wav, out = [os.path.abspath(p) for p in sys.argv[1:6]]; os.makedirs(out, exist_ok=True)
c = yaml.safe_load(open(R + '/configs/pretrained/streaming-rl.yaml')); c.update(test_wav_output_dir=wav, ref_path=jeu + '/ref.trn', hyp_path=out + '/hyp.trn', wer_log_file_path=out + '/wer.txt', wer_detailed_file_path=out + '/wer.csv')
yaml.safe_dump(c, open(out + '/config.yaml', 'w')); T = R + '/tools/cal_wer.py'; sys.path.insert(0, R)
sys.argv = [T, '--config', out + '/config.yaml', '--model_path', nemo, '--capacity', '100']; torch.set_num_threads(int(os.environ.get('OMP_NUM_THREADS', os.cpu_count())))
with torch.autocast('cpu', dtype=torch.bfloat16): runpy.run_path(T, run_name='__main__')
