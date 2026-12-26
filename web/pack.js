// Assemble web/claudec.html à partir de demo.html, claudec.js, claudec.wasm et des échantillons.
const fs = require('fs'), p = __dirname + '/', b64 = f => fs.readFileSync(p + f).toString('base64');
const smp = fs.existsSync(p + 'samples') ? fs.readdirSync(p + 'samples').filter(f => f.endsWith('.wav')).sort() : [];
let h = fs.readFileSync(p + 'demo.html', 'utf8');
h = h.replace('/*CLAUDEC_JS*/', () => fs.readFileSync(p + 'claudec.js', 'utf8'))
     .replace('/*WASM*/', () => b64('claudec.wasm'))
     .replace('/*SAMPLES*/', () => smp.map(f => JSON.stringify([f.replace('.wav', ''), b64('samples/' + f)])).join(','));
fs.writeFileSync(p + 'claudec.html', h);
