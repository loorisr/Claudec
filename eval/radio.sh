#!/bin/sh
# Refait les tableaux « Sur l'air » et « Améliorer RADE v2 » de COMPARAISON.md.
# radio.sh <build du fork de Codec2> <source du fork> <dépôt radae construit> <libclaudec.so> <jeu, voir tout.sh> <en|fr> <juge .nemo> <sortie>
# Le fork : loorisr/codec2, avec cmake -DUNITTEST=1. RADE : drowe67/radae, commit d0ab895. libclaudec.so : cmake -DBUILD_SHARED_LIBS=ON.
# Long : plus d'une heure par langue sur 4 cœurs, 4 Go de sons.
set -e
E=$(cd "$(dirname "$0")" && pwd); S=$(realpath "$2"); JEU=$5 L=$6 JUGE=$7 O=$8 PY=${PY:-python3} PYN=${PYN:-${PY:-python3}}
export C2=$(realpath "$1") RADE=$(realpath "$3") CLAUDEC=$(realpath "$4") EVAN=$(realpath -m "$O/evanouissements"); mkdir -p "$O/$L" "$EVAN"
if [ ! -x "$C2/unittest/hfgen" ]; then                                         # hf500a du fork, ouvert à d'autres débits que 500 et 700
  patch -o "$C2/unittest/hfgen.c" "$S/unittest/hf500a.c" "$E/hfgen.patch"; cc -O2 -I"$S/src" -I"$C2" "$C2/unittest/hfgen.c" -o "$C2/unittest/hfgen" -L"$C2/src" -Wl,-rpath,"$C2/src" -lcodec2 -lm
fi
[ -f "$EVAN/faster_fading_samples.float" ] || $PY - "$S/train_500a/evaluate_hf.py" "$EVAN" <<'P'
import re, sys; s = open(sys.argv[1]).read(); n = {}                          # générateur d'évanouissements du fork, sans le reste de son script
exec('import numpy as np\nfrom scipy.signal import firwin2, lfilter, resample_poly\n' + re.search(r'FADING = .*', s)[0] + '\n' + s[s.index('def doppler_spread'):s.index('def transmit')], n); [n['write_fading']((sys.argv[2], c, 8000 * 1900)) for c in ('mpp', 'mpd')]
P
A="inf 2 -1 -3 -5 -7" M="12 6 3 0 -3" X="mpd:12 mpd:6 echo3:6" ME="env SYNCHRO=1 DECODEUR=$E/../rade/decodeur.pt SUFFIXE=_n $PY"
{ echo fargan awgn:inf
  for m in rade2 cl500 cl600 c500A c700C; do echo $m $(printf 'awgn:%s ' $A); echo $m $(printf 'mpp:%s ' $M); done
  echo ssb awgn:inf awgn:20 awgn:10 awgn:5 awgn:2; echo ssb mpp:20 mpp:12 mpp:6 mpp:3
  echo rade2 $X
} | xargs -P ${N:-4} -L 1 $PY "$E/radio.py" "$JEU/ref" "$O/$L"
printf 'rade2 %s\n' $X mpp:12 mpp:3 mpp:0 mpp:-3 awgn:-1 awgn:-5 | xargs -P ${N:-4} -L 1 $ME "$E/radio.py" "$JEU/ref" "$O/$L"      # RADE v2 avec le décodeur de rade/
$PYN "$E/wer_nemo.py" "$JEU" "$O/$L.json" --$L "$JUGE" $(ls -d "$O/$L"/*/)
$PY "$E/stats.py" "$O/$L.json" $(for c in $(printf 'awgn_%s ' $A) $(printf 'mpp_%s ' $M); do c=$(echo $c | tr - m); for m in cl500 cl600 c500A c700C; do echo rade2_$c-${m}_$c; done; done) $(for c in $(echo $X mpp:12 mpp:3 mpp:0 mpp:-3 awgn:-1 awgn:-5 | tr ':-' '_m'); do echo rade2_n_$c-rade2_$c; done)
