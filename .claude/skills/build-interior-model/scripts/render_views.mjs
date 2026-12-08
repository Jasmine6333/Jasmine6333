// 以無頭瀏覽器開啟 export_model.py 產生的 HTML，逐一輸出每個空間的人視角渲染圖 PNG。
// 用法：node render_views.mjs 案名.html 輸出目錄 [--size 1920x1080] [--three 本機three目錄] [--chromium 瀏覽器路徑]
// 需要 Node 與 playwright。Three.js 預設從 CDN 載入；若環境無法連 CDN，
// 可先 npm install three@0.160.1，再以 --three 指向 node_modules/three（或在含該套件的目錄執行，會自動找到）。
import { createRequire } from 'node:module';
import { existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { basename, dirname, join, resolve } from 'node:path';
import { pathToFileURL } from 'node:url';

const loadPlaywright = () => {
  for (const base of [join(process.cwd(), 'x.js'), import.meta.url]) { try { return createRequire(base)('playwright'); } catch {} }
  console.error('找不到 playwright：請先 npm install playwright（或使用已預裝的環境）。'); process.exit(2);
};
const { chromium } = loadPlaywright();
const args = process.argv.slice(2);
const opt = (k) => { const i = args.indexOf(k); if (i < 0) return; const v = args[i + 1]; args.splice(i, 2); return v; };
const [w, h] = (opt('--size') || '1920x1080').split('x').map(Number);
let threeDir = opt('--three');
const executablePath = opt('--chromium');
const [htmlArg, outArg] = args;
if (!htmlArg || !outArg) { console.error('用法：node render_views.mjs 案名.html 輸出目錄'); process.exit(2); }
if (!threeDir) { try { threeDir = dirname(createRequire(join(process.cwd(), 'x.js')).resolve('three/package.json')); } catch {} }

const html = resolve(htmlArg), out = resolve(outArg), stem = basename(html).replace(/\.html?$/i, '');
mkdirSync(out, { recursive: true });
const browser = await chromium.launch({ executablePath, args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
try {
  const page = await browser.newPage({ viewport: { width: 1280, height: 800 } });
  if (threeDir) {
    await page.route('https://cdn.jsdelivr.net/npm/three@*/**', (route) => {
      const rel = new URL(route.request().url()).pathname.replace(/^\/npm\/three@[^/]+\//, '');
      const file = join(threeDir, rel);
      if (!existsSync(file)) return route.continue();
      route.fulfill({ body: readFileSync(file), contentType: 'text/javascript' });
    });
  }
  const errors = [];
  page.on('pageerror', (e) => errors.push(String(e)));
  await page.goto(pathToFileURL(html).href);
  await page.waitForFunction(() => window.roomViews?.ready || document.getElementById('status')?.textContent.startsWith('模型未能載入'), null, { timeout: 120000 });
  const names = await page.evaluate(() => window.roomViews?.names);
  if (!names) throw new Error('網頁未能載入三維模型：' + (await page.textContent('#status')) + ' ' + errors.join(' '));
  const safe = (s) => s.replace(/[\\/:*?"<>|\s]+/g, '_');
  for (const [i, name] of names.entries()) {
    const url = await page.evaluate(async ([i, w, h]) => {
      window.roomViews.show(i);
      await new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)));
      return window.roomViews.capture(w, h);
    }, [i, w, h]);
    const file = join(out, `${stem}_人視角_${String(i + 1).padStart(2, '0')}_${safe(name)}.png`);
    writeFileSync(file, Buffer.from(url.split(',')[1], 'base64'));
    console.log(file);
  }
} finally {
  await browser.close();
}
