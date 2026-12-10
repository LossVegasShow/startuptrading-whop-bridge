// Renders the banner: node render.js [still|frames] [scale] [fps] [outdir]
const { chromium } = require('playwright');
const path = require('path'), fs = require('fs');
(async () => {
  const [mode = 'still', scale = '1', fps = '30', out = path.join(__dirname, 'out')] = process.argv.slice(2);
  fs.mkdirSync(out, { recursive: true });
  const browser = await chromium.launch();
  const page = await (await browser.newContext({ viewport: { width: 1920, height: 480 }, deviceScaleFactor: Number(scale) })).newPage();
  page.on('console', m => console.log('page:', m.text()));
  page.on('pageerror', e => console.log('ERR:', e.message));
  await page.goto('file://' + path.join(__dirname, 'banner.html') + '?scale=' + scale);
  await page.evaluate(() => window.ready);
  console.log('fonts ok:', await page.evaluate(() => document.fonts.check('800 70px Archivo') && document.fonts.check('500 15px "Geist Mono"')));
  const T = await page.evaluate(() => window.T);
  const canvas = await page.$('canvas');
  if (mode === 'still') {
    await page.evaluate(() => window.draw(2.4));
    await canvas.screenshot({ path: path.join(out, `still@${scale}x.png`) });
  } else {
    const n = Math.round(T * Number(fps));
    for (let f = 0; f < n; f++) {
      await page.evaluate(t => window.draw(t), f / Number(fps));
      await canvas.screenshot({ path: path.join(out, 'f' + String(f).padStart(4, '0') + '.png') });
    }
    console.log('frames:', n);
  }
  await browser.close();
})();
