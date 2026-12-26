import fs from 'node:fs';
import path from 'node:path';
import { launchChromium } from '../skill/scripts/lib/browser.mjs';
import { serveDir } from '../skill/scripts/lib/server.mjs';

const dir = path.resolve(process.env.CHECK_DIR || 'tutorial');
const out = path.join(dir, 'check');
fs.mkdirSync(out, { recursive: true });
const times = process.argv.slice(2).map(Number);
const ts = times.length ? times : [2.5, 6.5, 12.6, 15.6, 21.9, 24.2, 30.9, 35.0, 40.8, 46.0, 50.8, 56.8];

const { server, url } = await serveDir(dir);
const browser = await launchChromium({ headless: true });
try {
  const page = await browser.newPage({ viewport: { width: 1920, height: 1080 } });
  page.on('pageerror', (e) => console.error('pageerror:', e.message));
  page.on('console', (m) => { if (m.type() === 'error') console.error('console:', m.text()); });
  await page.goto(`${url}index.html?render=1`, { waitUntil: 'load', timeout: 60000 });
  await page.evaluate(() => window.__film.ready);
  for (const t of ts) {
    await page.evaluate((tt) => window.__film.seek(tt), t);
    await page.screenshot({ path: path.join(out, `t-${t.toFixed(1).padStart(4, '0')}.png`) });
  }
  console.log('shots:', ts.length);
} finally {
  await browser.close();
  server.closeAllConnections?.();
  server.close();
}
process.exit(0);
