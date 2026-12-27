#!/bin/sh
# Télécharge les juges, les phrases de test et les corpus d'entraînement (environ 15 Go en tout).
# telecharger.sh <dossier> [juges|test|corpus|claricodec]...      sans choix : juges et test
set -e
D=${1:?dossier}; shift; [ $# -gt 0 ] || set -- juges test
H=https://huggingface.co; LS=$H/datasets/openslr/librispeech_asr/resolve/main/all; MLS=$H/datasets/facebook/multilingual_librispeech/resolve/main/french
get() { mkdir -p "$(dirname "$D/$1")"; [ -f "$D/$1" ] || { echo "$1"; curl -fsSL --retry 4 -o "$D/$1.part" "$2" && mv "$D/$1.part" "$D/$1"; }; }
for quoi in "$@"; do case $quoi in
juges)                                             # reconnaissances vocales
  get juges/en_xl.nemo   $H/nvidia/stt_en_conformer_transducer_xlarge/resolve/main/stt_en_conformer_transducer_xlarge.nemo
  get juges/en_ctc.nemo  $H/nvidia/stt_en_fastconformer_ctc_large/resolve/main/stt_en_fastconformer_ctc_large.nemo
  get juges/fr.nemo      $H/nvidia/stt_fr_fastconformer_hybrid_large_pc/resolve/main/stt_fr_fastconformer_hybrid_large_pc.nemo
  get juges/whisper_small.safetensors $H/openai/whisper-small/resolve/main/model.safetensors ;;
test)                                              # test : ne jamais s'en servir pour régler quoi que ce soit
  get test/ls_test.parquet     $LS/test.clean/0000.parquet
  get test/mls_fr_test.parquet $MLS/test-00000-of-00001.parquet
  get reglage/ls_dev.parquet     $LS/validation.clean/0000.parquet
  get reglage/mls_fr_dev.parquet $MLS/dev-00000-of-00001.parquet ;;
corpus)
  for i in 00 17; do get corpus/mls_fr_$i.parquet $MLS/train-000$i-of-00034.parquet; done
  for i in 0000 0012 0024 0036; do get corpus/ls360_$i.parquet $LS/train.clean.360/$i.parquet; done
  for i in 00 03 06 09 12 15; do get corpus/tts_$i.parquet $H/datasets/mythicinfinity/libritts_r/resolve/main/data/train.clean.100/train.clean.100-000$i-of-00018.parquet; done
  F=$H/datasets/google/fleurs-r/resolve/main/data
  get corpus/fr_fr_train.tar.gz $F/fr_fr/audio/train.tar.gz
  for l in de_de es_419 it_it pt_br pl_pl nl_nl ja_jp cmn_hans_cn ar_eg ru_ru; do get corpus/${l}_dev.tar.gz $F/$l/audio/dev.tar.gz; done ;;
claricodec)
  get claricodec/m.tar https://github.com/demo941/ClariCodec/releases/download/v1.0.0/claricodec-300bps-streaming-rl.tar
  tar xf "$D/claricodec/m.tar" -C "$D/claricodec" --strip-components=1 ;;
*) echo "inconnu : $quoi" >&2; exit 2 ;;
esac; done
