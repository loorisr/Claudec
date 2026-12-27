// Enveloppe JavaScript de Claudec (navigateur, AudioWorklet, Node).
//   const m = await Claudec.compile(octetsWasm);
//   const enc = new Claudec.Encoder(m), dec = new Claudec.Decoder(m);
//   const paquet = enc.encode(float32_640, 8);      // 40 ms à 16 kHz -> 8 octets (1600 bit/s)
//   const audio  = dec.decode(paquet);              // null = paquet perdu
//   new Claudec.Encoder(m, 'lent') : paquets de 80 ms (1280 échantillons), 3 à 7 octets (300 à 700 bit/s)
const Claudec = (() => {
  const FRAME = 640, FRAME_LENT = 1280, RATE = 16000;
  const faits = new WeakMap();                      // une seule instance par module : le modèle n'est en mémoire qu'une fois
  function imports(module) {
    const imp = {};
    for (const i of WebAssembly.Module.imports(module)) (imp[i.module] ||= {})[i.name] = () => 0;
    return imp;
  }
  function inst(module) {
    if (faits.has(module)) return faits.get(module);
    const x = new WebAssembly.Instance(module, imports(module)).exports; faits.set(module, x); return x;
  }
  // démarrage asynchrone : les navigateurs refusent le démarrage synchrone au-delà de 8 Mo dans une page
  async function compile(bytes) {
    const m = await WebAssembly.compile(bytes); faits.set(m, (await WebAssembly.instantiate(m, imports(m))).exports); return m;
  }
  class Base {
    constructor(module, mode) { this.x = inst(module); this.lent = +(mode === 'lent'); this.frame = this.lent ? FRAME_LENT : FRAME; this.pcm = this.x.malloc(4 * this.frame); this.pkt = this.x.malloc(16); }
    f32() { return new Float32Array(this.x.memory.buffer, this.pcm, this.frame); }
    u8(n) { return new Uint8Array(this.x.memory.buffer, this.pkt, n); }
    taille() { return RangeError(this.lent ? '3 à 7 octets par paquet' : '2 à 16 octets par paquet'); }
  }
  class Encoder extends Base {
    constructor(m, mode) { super(m, mode); this.h = this.x.claudec_encoder_create_mode(this.lent); if (!this.h) throw Error('modèle invalide'); }
    reset() { this.x.claudec_encoder_reset(this.h); }
    encode(pcm, nbytes) {
      this.f32().set(pcm);
      if (this.x.claudec_encode_float(this.h, this.pcm, this.pkt, nbytes) < 0) throw this.taille();
      return this.u8(nbytes).slice();
    }
  }
  class Decoder extends Base {
    constructor(m, mode) { super(m, mode); this.h = this.x.claudec_decoder_create_mode(this.lent); if (!this.h) throw Error('modèle invalide'); }
    reset() { this.x.claudec_decoder_reset(this.h); }
    decode(packet) {
      const n = packet ? packet.length : 0;
      if (n) this.u8(n).set(packet);
      if (this.x.claudec_decode_float(this.h, n ? this.pkt : 0, n, this.pcm) < 0) throw this.taille();
      return this.f32().slice();
    }
  }
  return { FRAME, FRAME_LENT, RATE, compile, Encoder, Decoder };
})();
if (typeof module !== 'undefined') module.exports = Claudec;
