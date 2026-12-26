#!/bin/sh
# Construit web/claudec.html : page autonome (WebAssembly + modèle inclus), utilisable sur téléphone et PC.
# Paquets Debian/Ubuntu : clang lld wasi-libc libclang-rt-dev-wasm32
set -e
cd "$(dirname "$0")/.."
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
cmake -DIN=model/claudec.bin -DOUT="$T/model.c" -P tools/embed.cmake
X=""; for f in malloc free claudec_encoder_create claudec_encoder_reset claudec_encode_float claudec_decoder_create \
    claudec_decoder_reset claudec_decode_float claudec_decode_soft claudec_model_id; do X="$X -Wl,--export=$f"; done
${CLANG:-clang} --target=wasm32-wasi -O3 -msimd128 -ffp-contract=fast -fno-math-errno -std=c99 -Iinclude \
    -nostartfiles -Wl,--no-entry -Wl,--strip-all -Wl,-z,stack-size=262144 $X src/claudec.c "$T/model.c" -o web/claudec.wasm
node web/pack.js
ls -la web/claudec.wasm web/claudec.html
