#!/bin/sh
# Refait la comparaison de COMPARAISON.md.
# tout.sh <données de telecharger.sh> <claudec> <dossier c2enc/c2dec du fork> <dépôt ClariCodec> <sortie>
# PY : Python avec NeMo ; PYC : Python avec torch 2.6 et torchaudio pour ClariCodec
set -e
D=$1 CL=$2 C2=$3 CC=$4 O=$5; E=$(dirname "$0"); PY=${PY:-python3} PYC=${PYC:-$PY}
[ -d $O/ref ] || { $PY $E/jeux.py $D/test/ls_test.parquet en $O --liste $E/phrases_en.txt --n 200; $PY $E/jeux.py $D/test/mls_fr_test.parquet fr $O --liste $E/phrases_fr.txt; }
for b in 400 600; do $PY $E/coder.py claudec $CL $O/ref $O/claudec_$b -b $b; done
$PY $E/coder.py claudec $CL $O/ref $O/claudec_600_ber3 -b 600 -e .03
if $CL sim -l < /dev/null 2> /dev/null; then                                   # binaire avec le mode lent
  for b in 400 600; do $PY $E/coder.py claudec $CL $O/ref $O/claudec_lent_$b -l -b $b; done
  $PY $E/coder.py claudec $CL $O/ref $O/claudec_lent_600_ber3 -l -b 600 -e .03; LENT="claudec_lent_600-codec2_700C claudec_lent_400-codec2_500A claudec_lent_600-claricodec"
fi
for m in 700C 500A; do $PY $E/coder.py codec2 $C2 $O/ref $O/codec2_$m $m; $PY $E/coder.py codec2 $C2 $O/ref $O/codec2_${m}_ber3 $m .03; done
$PYC $E/claricodec.py $CC $D/claricodec $O/ref $O/claricodec; $PYC $E/claricodec.py $CC $D/claricodec $O/ref $O/claricodec_ber3 .03
L=$(ls -d $O/*/); $PY $E/wer_nemo.py $O $O/wer.json --en $D/juges/en_xl.nemo --fr $D/juges/fr.nemo $L
$PY $E/stats.py $O/wer.json claudec_600-codec2_500A claudec_600-codec2_700C claudec_600_ber3-codec2_500A_ber3 $LENT
$PY $E/stoi_pesq.py $O/ref $L
