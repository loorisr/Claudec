// Vérifie la page de démonstration dans un navigateur sans fenêtre (Playwright).  node eval/page.js
const { chromium } = require('playwright');
(async () => {
  const b = await chromium.launch(); let mal = 0;
  for (const [nom, w, h] of [['téléphone', 390, 800], ['PC', 1280, 800]]) {
    const p = await b.newPage({ viewport: { width: w, height: h } }), e = []; p.on('pageerror', x => e.push(x.message));
    await p.goto('file://' + require('path').resolve(__dirname, '../web/claudec.html')); await p.waitForFunction(() => !document.querySelector('#go').disabled, null, { timeout: 30000 });
    for (const v of ['0', '4', '5', await p.getAttribute('#rate', 'max'), '1']) {                            // les deux modes, en changeant de débit pendant l'écoute
      await p.fill('#rate', v); if (v === '0') await p.click('#go'); await p.waitForTimeout(700);
      console.log(`  ${await p.inputValue('#rate')} : ${await p.textContent('#oR')}, ${await p.textContent('#fB')} ${await p.textContent('#fD')}`);
    }
    e.push(...[await p.textContent('#err')].filter(Boolean));
    const d = await p.evaluate(() => document.documentElement.scrollWidth - innerWidth), c = await p.textContent('#fC');
    console.log(`${nom} : ${await p.textContent('#go')}, calcul ${c}, débordement ${d} px, erreurs : ${e.length ? e.join(' | ') : 'aucune'}`); mal += e.length + (d > 0);
  }
  await b.close(); process.exit(mal ? 1 : 0);
})();
