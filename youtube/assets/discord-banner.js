// Renders discord-banner.html to an animated GIF (and a still PNG) in youtube/assets/out/.
//   NODE_PATH=$(npm root -g) node youtube/assets/discord-banner.js
// Needs ffmpeg. 45 frames at 15 fps = a seamless 3-second loop.
const { chromium } = require('playwright');
const { execFileSync } = require('child_process');
const fs = require('fs'), os = require('os'), path = require('path');

(async () => {
  const dir = __dirname, out = path.join(dir, 'out'), FRAMES = 45, FPS = 15;
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'banner-'));
  fs.mkdirSync(out, { recursive: true });
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 960, height: 540 }, deviceScaleFactor: 1 });
  for (let i = 0; i < FRAMES; i++) {
    await page.goto('file://' + path.join(dir, 'discord-banner.html') + '?t=' + (i / FRAMES));
    await page.waitForSelector('body[data-ready="1"]');
    await page.screenshot({ path: path.join(tmp, `f${String(i).padStart(3, '0')}.png`) });
  }
  await browser.close();
  fs.copyFileSync(path.join(tmp, 'f000.png'), path.join(out, 'discord-banner.png'));
  const pal = path.join(tmp, 'pal.png');
  execFileSync('ffmpeg', ['-y', '-v', 'error', '-framerate', String(FPS), '-i', path.join(tmp, 'f%03d.png'),
    '-vf', 'palettegen=max_colors=128:stats_mode=full', pal]);
  execFileSync('ffmpeg', ['-y', '-v', 'error', '-framerate', String(FPS), '-i', path.join(tmp, 'f%03d.png'), '-i', pal,
    '-lavfi', 'paletteuse=dither=sierra2_4a', '-loop', '0', path.join(out, 'discord-banner.gif')]);
  fs.rmSync(tmp, { recursive: true, force: true });
  console.log('wrote out/discord-banner.gif and out/discord-banner.png');
})();
