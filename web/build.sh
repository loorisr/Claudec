#!/bin/sh
# Construit web/claudec.html : page autonome (WebAssembly + modèle inclus), utilisable sur téléphone et PC.
# Paquets Debian/Ubuntu : clang lld wasi-libc libclang-rt-dev-wasm32
set -e
cd "$(dirname "$0")/.."
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
cmake -DIN=model/claudec.bin -DOUT="$T/model.c" -DNAME=claudec_model -P tools/embed.cmake
LOW=""; if [ -f model/claudec_low.bin ]; then                        # mode lent, si son modèle est là
    cmake -DIN=model/claudec_low.bin -DOUT="$T/low.c" -DNAME=claudec_model_low -P tools/embed.cmake; LOW="-DCLAUDEC_WITH_LOW $T/low.c"
fi
X=""; for f in malloc free claudec_encoder_create_mode claudec_encoder_reset claudec_encode_float claudec_decoder_create_mode \
    claudec_decoder_reset claudec_decode_float claudec_decode_soft claudec_model_id_mode; do X="$X -Wl,--export=$f"; done
${CLANG:-clang} --target=wasm32-wasi -O3 -msimd128 -ffp-contract=fast -fno-math-errno -std=c99 -Iinclude \
    -nostartfiles -Wl,--no-entry -Wl,--strip-all -Wl,-z,stack-size=262144 $X src/claudec.c "$T/model.c" $LOW -o web/claudec.wasm
node web/pack.js
ls -la web/claudec.wasm web/claudec.html
