// Enveloppe JavaScript de Claudec (navigateur, AudioWorklet, Node).
//   const m = await Claudec.compile(octetsWasm);
//   const enc = new Claudec.Encoder(m), dec = new Claudec.Decoder(m);
//   const paquet = enc.encode(float32_640, 8);      // 40 ms à 16 kHz -> 8 octets (1600 bit/s)
//   const audio  = dec.decode(paquet);              // null = paquet perdu
const Claudec = (() => {
  const FRAME = 640, RATE = 16000;
  const compile = bytes => WebAssembly.compile(bytes);
  function inst(module) {
    const imp = {};
    for (const i of WebAssembly.Module.imports(module)) (imp[i.module] ||= {})[i.name] = () => 0;
    return new WebAssembly.Instance(module, imp).exports;
  }
  class Base {
    constructor(module) { this.x = inst(module); this.pcm = this.x.malloc(4 * FRAME); this.pkt = this.x.malloc(16); }
    f32() { return new Float32Array(this.x.memory.buffer, this.pcm, FRAME); }
    u8(n) { return new Uint8Array(this.x.memory.buffer, this.pkt, n); }
  }
  class Encoder extends Base {
    constructor(m) { super(m); this.h = this.x.claudec_encoder_create(); if (!this.h) throw Error('modèle invalide'); }
    reset() { this.x.claudec_encoder_reset(this.h); }
    encode(pcm, nbytes) {
      this.f32().set(pcm);
      if (this.x.claudec_encode_float(this.h, this.pcm, this.pkt, nbytes) < 0) throw RangeError('2 à 16 octets par paquet');
      return this.u8(nbytes).slice();
    }
  }
  class Decoder extends Base {
    constructor(m) { super(m); this.h = this.x.claudec_decoder_create(); if (!this.h) throw Error('modèle invalide'); }
    reset() { this.x.claudec_decoder_reset(this.h); }
    decode(packet) {
      const n = packet ? packet.length : 0;
      if (n) this.u8(n).set(packet);
      if (this.x.claudec_decode_float(this.h, n ? this.pkt : 0, n, this.pcm) < 0) throw RangeError('2 à 16 octets par paquet');
      return this.f32().slice();
    }
  }
  return { FRAME, RATE, compile, Encoder, Decoder };
})();
if (typeof module !== 'undefined') module.exports = Claudec;
