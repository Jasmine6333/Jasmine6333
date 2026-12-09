// 從 3D 模型 HTML 截圖並匯出網格。
// 用法：node capture.js 模型.html 輸出資料夾 [--only plan,birdseye,eye,mesh] [--ids 01_玄關,02_客廳]
// 產出：
//   overview.png      斜俯視（剖切、含標示）— 給人檢查用
//   birdseye.png      斜俯視（剖切、無標示）— 鳥瞰圖底圖
//   plan.png + plan.json  正俯視平面（無標示）與空間/收納標籤的相對座標（0–1）
//   eye/<id>.png      每個 cameras[] 的人視角（全高牆、加天花板）
//   scene_mesh.json   全高模型網格（給 export_dae.py 轉 SketchUp）
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');

const [, , htmlArg, outArg, ...rest] = process.argv;
if (!htmlArg || !outArg) { console.error('用法：node capture.js 模型.html 輸出資料夾 [--only ...] [--ids ...]'); process.exit(1); }
const flag = k => { const i = rest.indexOf(k); return i >= 0 ? rest[i + 1].split(',') : null; };
const ONLY = flag('--only') || ['plan', 'birdseye', 'eye', 'mesh'];
const IDS = flag('--ids');
const OUT = path.resolve(outArg);
fs.mkdirSync(path.join(OUT, 'eye'), { recursive: true });

const ARGS = ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'];

async function open(browser, w, h, scale = 1) {
  const page = await browser.newPage({ viewport: { width: w, height: h }, deviceScaleFactor: scale });
  const errors = [];
  page.on('pageerror', e => errors.push(String(e)));
  page.on('console', m => { if (m.type() === 'error' || m.type() === 'warning') errors.push(m.text()); });
  await page.goto('file://' + path.resolve(htmlArg));
  await page.waitForFunction(() => window.__ready, null, { timeout: 180000 });
  await page.evaluate(() => {
    document.querySelectorAll('.panel,.hint').forEach(e => (e.style.display = 'none'));
    const a = window.__api; a.controls.enableDamping = false; a.controls.maxDistance = 1e4;
  });
  return { page, errors };
}

(async () => {
  const browser = await chromium.launch({ args: ARGS });
  const report = { errors: [] };

  if (ONLY.includes('birdseye') || ONLY.includes('plan')) {
    const { page, errors } = await open(browser, 1600, 900, 2);
    if (ONLY.includes('birdseye')) {
      await page.evaluate(() => {
        const a = window.__api, off = a.POS0.clone().sub(a.TARGET0).multiplyScalar(0.8);
        a.camera.position.copy(a.TARGET0.clone().add(off)); a.controls.target.copy(a.TARGET0); a.controls.update();
      });
      await page.waitForTimeout(2000);
      await page.screenshot({ path: path.join(OUT, 'overview.png') });
      await page.evaluate(() => window.__api.showLabels(false));
      await page.waitForTimeout(800);
      await page.screenshot({ path: path.join(OUT, 'birdseye.png') });
      console.log('birdseye ok');
    }
    if (ONLY.includes('plan')) {
      await page.setViewportSize({ width: 1500, height: 1200 });
      const info = await page.evaluate(() => {
        const a = window.__api, T = a.THREE, D = a.DATA;
        a.showLabels(false);
        a.camera.aspect = 1500 / 1200; a.camera.fov = 10; a.camera.updateProjectionMatrix();
        // 涵蓋建築＋陽台的範圍
        let [x0, x1, y0, y1] = D.building.extent;
        for (const b of D.balconies || []) { x0 = Math.min(x0, b.rect[0]); x1 = Math.max(x1, b.rect[1]); y0 = Math.min(y0, b.rect[2]); y1 = Math.max(y1, b.rect[3]); }
        x0 -= 0.3; x1 += 0.3; y0 -= 0.3; y1 += 0.3;
        const cx = (x0 + x1) / 2, cy = (y0 + y1) / 2;
        const half = Math.max((x1 - x0) / 1.25, (y1 - y0)) / 2 * 1.08;
        const dist = half / Math.tan(T.MathUtils.degToRad(5));
        a.camera.position.set(cx, dist, -cy + 0.001); a.controls.target.set(cx, 0, -cy); a.controls.update();
        a.camera.updateMatrixWorld();
        const pr = (X, Y, h = 1.2) => { const v = new T.Vector3(X, h, -Y).project(a.camera); return [(v.x + 1) / 2 * 1500, (1 - v.y) / 2 * 1200]; };
        const [l, t] = pr(x0, y1, 0), [r, b] = pr(x1, y0, 0);
        const clip = { x: Math.max(0, l), y: Math.max(0, t), width: Math.min(1500, r) - Math.max(0, l), height: Math.min(1200, b) - Math.max(0, t) };
        const norm = ([px, py]) => [+((px - clip.x) / clip.width).toFixed(4), +((py - clip.y) / clip.height).toFixed(4)];
        const rooms = (D.rooms || []).filter(r => !/陽台/.test(r.name) || r.tag).map(r => {
          const [rx0, rx1, ry0, ry1] = r.rects[0];
          const at = r.tagAt || r.at || [(rx0 + rx1) / 2, (ry0 + ry1) / 2];
          return { name: r.name, pos: norm(pr(at[0], at[1])) };
        });
        const storage = (D.storage || []).map(s => ({ name: s.name, pos: norm(pr(s.at[0], s.at[1])) }));
        return { clip, aspect: clip.width / clip.height, rooms, storage };
      });
      await page.waitForTimeout(2500);
      await page.screenshot({ path: path.join(OUT, 'plan.png'), clip: info.clip });
      fs.writeFileSync(path.join(OUT, 'plan.json'), JSON.stringify(info, null, 1));
      console.log('plan ok');
    }
    report.errors.push(...errors);
    await page.close();
  }

  if (ONLY.includes('eye')) {
    const { page, errors } = await open(browser, 1600, 900, 1);
    const cams = await page.evaluate(() => {
      const a = window.__api, D = a.DATA;
      a.setCut(false); a.showLabels(false);
      const [x0, x1, y0, y1] = D.building.extent;
      const c = a.mk(new a.THREE.BoxGeometry(x1 - x0, 0.05, y1 - y0), a.M.wall, a.scene, false);
      c.position.set((x0 + x1) / 2, a.H + 0.025, -(y0 + y1) / 2);
      a.controls.maxPolarAngle = Math.PI; a.controls.minDistance = 0.05;
      return D.cameras || [];
    });
    for (const c of cams) {
      if (IDS && !IDS.includes(c.id)) continue;
      await page.evaluate(c => {
        const a = window.__api, eh = c.eyeHeight ?? 1.5, lh = c.lookHeight ?? 1.3;
        a.camera.fov = c.fov || 68; a.camera.updateProjectionMatrix();
        a.camera.position.set(c.eye[0], eh, -c.eye[1]); a.controls.target.set(c.look[0], lh, -c.look[1]); a.controls.update();
      }, c);
      await page.waitForTimeout(1200);
      await page.screenshot({ path: path.join(OUT, 'eye', c.id + '.png') });
      console.log('eye', c.id);
    }
    report.errors.push(...errors);
    await page.close();
  }

  if (ONLY.includes('mesh')) {
    const { page, errors } = await open(browser, 800, 600, 1);
    const mesh = await page.evaluate(() => {
      const a = window.__api, T = a.THREE;
      a.setCut(false);
      a.scene.updateMatrixWorld(true);
      const mats = {}, nodes = [];
      const r4 = v => Math.round(v * 1e4) / 1e4;
      const matKey = m => {
        const hex = m.userData && m.userData.hex ? new T.Color(m.userData.hex).getHexString() : m.color.getHexString();
        const op = m.transparent ? m.opacity : 1;
        const key = (m.name || 'c' + hex) + (op < 1 ? '_glass' : '');
        if (!mats[key]) mats[key] = { hex, opacity: op };
        return key;
      };
      const v = new T.Vector3();
      function collect(root, nodeName) {
        const buckets = {};
        root.traverse(o => {
          if (!o.isMesh || o.name === 'ground' || !o.visible) return;
          const g = o.geometry, pos = g.attributes.position, idx = g.index;
          const groups = g.groups.length ? g.groups : [{ start: 0, count: idx ? idx.count : pos.count, materialIndex: 0 }];
          for (const gr of groups) {
            const m = Array.isArray(o.material) ? o.material[gr.materialIndex] : o.material;
            const k = matKey(m);
            const b = buckets[k] || (buckets[k] = { p: [], i: [], map: new Map() });
            const base = b.p.length / 3, local = new Map();
            for (let n = gr.start; n < gr.start + gr.count; n++) {
              const vi = idx ? idx.getX(n) : n;
              let ni = local.get(vi);
              if (ni === undefined) {
                v.fromBufferAttribute(pos, vi).applyMatrix4(o.matrixWorld);
                // three (x, y上, z=-Y) → SketchUp (X, Y, Z上)
                ni = b.p.length / 3; b.p.push(r4(v.x), r4(-v.z), r4(v.y)); local.set(vi, ni);
              }
              b.i.push(ni);
            }
          }
        });
        for (const [k, b] of Object.entries(buckets)) if (b.i.length) nodes.push({ node: nodeName, material: k, positions: b.p, indices: b.i });
      }
      collect(a.statics, 'site');
      collect(a.arch, 'architecture');
      a.furn.children.forEach((g, i) => collect(g, `furniture/${String(i + 1).padStart(2, '0')}_${g.name}`));
      return { unit: 'meter', up: 'Z', title: a.DATA.meta.title, materials: mats, meshes: nodes };
    });
    fs.writeFileSync(path.join(OUT, 'scene_mesh.json'), JSON.stringify(mesh));
    const tris = mesh.meshes.reduce((s, m) => s + m.indices.length / 3, 0);
    console.log('mesh ok', mesh.meshes.length, 'parts,', tris, 'triangles');
    report.errors.push(...errors);
    await page.close();
  }

  await browser.close();
  const errs = [...new Set(report.errors)].filter(e => !/GPU stall|swiftshader|WebGL/i.test(e));
  if (errs.length) { console.log('頁面訊息（請檢查）：'); errs.forEach(e => console.log('  -', e)); }
})().catch(e => { console.error(e); process.exit(1); });
