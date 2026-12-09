// 依 project.json 產生提案簡報 .pptx（16:9、結構化：主題色、版面配置、標題/說明預留位置、章節）。
// 用法：node build_deck.js project.json 截圖資料夾 輸出.pptx [--renders 渲染資料夾]
// 圖片來源：渲染資料夾/<id>.jpg 優先，沒有就用 截圖資料夾/eye/<id>.png；鳥瞰同理（birdseye.jpg / birdseye.png）。
// 頁序：封面、業主需求、設計概念、風格定位、平面配置（+QR）、收納計畫、3D 鳥瞰、透視 N 頁、材質色彩、結語。
const pptxgen = require('pptxgenjs');
const sharp = require('sharp');
const React = require('react');
const RDS = require('react-dom/server');
const Lu = require('react-icons/lu');
const QRCode = require('qrcode');
const JSZip = require(require.resolve('jszip', { paths: [require.resolve('pptxgenjs')] }));
const fs = require('fs');
const path = require('path');

const [, , projArg, shotsArg, outArg, ...rest] = process.argv;
if (!projArg || !shotsArg || !outArg) { console.error('用法：node build_deck.js project.json 截圖資料夾 輸出.pptx [--renders 渲染資料夾]'); process.exit(1); }
const P = JSON.parse(fs.readFileSync(projArg, 'utf8'));
const SHOTS = path.resolve(shotsArg);
const RENDERS = rest.includes('--renders') ? path.resolve(rest[rest.indexOf('--renders') + 1]) : null;
const D = P.deck || {}, ST = P.style || {}, META = P.meta || {};
const FONT = (ST.deck && ST.deck.font) || 'Microsoft JhengHei';
const COLORS = Object.assign({
  dk1: '3A3633', lt1: 'F7F4EF', dk2: '6E665F', lt2: 'EDE6DB', accent1: 'C9A77C', accent2: '9C7A4E',
  accent3: '7A2E2E', accent4: 'F1EBE1', accent5: 'E3E2DE', accent6: 'D4B48C', hlink: '9C7A4E', folHlink: '6E665F',
}, (ST.deck && ST.deck.colors) || {});
const THEME = { name: (META.title || 'Proposal') + ' Theme', headFontFace: FONT, bodyFontFace: FONT, colors: COLORS };
const TITLE = D.title || `${META.title} 室內設計提案`;

/* ---------- 圖片工具 ---------- */
const exists = p => p && fs.existsSync(p);
function imgPath(id) {
  for (const p of [RENDERS && path.join(RENDERS, id + '.jpg'), RENDERS && path.join(RENDERS, id + '.png'),
    path.join(SHOTS, 'eye', id + '.png'), path.join(SHOTS, id + '.png')]) if (exists(p)) return p;
  throw new Error('找不到圖片：' + id);
}
const isRender = id => !!(RENDERS && (exists(path.join(RENDERS, id + '.jpg')) || exists(path.join(RENDERS, id + '.png'))));
async function img(file, w, h, pos = 'centre') {
  const meta = await sharp(file).metadata();
  const target = w / h, src = meta.width / meta.height;
  let cw = meta.width, ch = meta.height;
  if (src > target) cw = Math.round(meta.height * target); else ch = Math.round(meta.width / target);
  let left = Math.round((meta.width - cw) / 2), top = Math.round((meta.height - ch) / 2);
  if (pos === 'left') left = 0;
  if (pos === 'right') left = meta.width - cw;
  const buf = await sharp(file).extract({ left, top, width: cw, height: ch })
    .resize({ width: Math.min(cw, 2200) }).jpeg({ quality: 85 }).toBuffer();
  return 'image/jpeg;base64,' + buf.toString('base64');
}
async function icon(name, color, px = 256) {
  const Comp = Lu[name] || Lu.LuCircle;
  const svg = RDS.renderToStaticMarkup(React.createElement(Comp, { size: px, color: '#' + color }));
  return 'image/png;base64,' + (await sharp(Buffer.from(svg)).png().toBuffer()).toString('base64');
}
const roomOf = id => ((P.cameras || []).find(c => c.id === id) || {}).room || id.replace(/^\d+_/, '');

/* ---------- 主題寫入（pptxgenjs 只寫字型，色票要自己寫進 theme1.xml） ---------- */
async function applyTheme(file) {
  const zip = await JSZip.loadAsync(fs.readFileSync(file));
  const part = 'ppt/theme/theme1.xml';
  const slots = ['dk1', 'lt1', 'dk2', 'lt2', 'accent1', 'accent2', 'accent3', 'accent4', 'accent5', 'accent6', 'hlink', 'folHlink'];
  const name = THEME.name.replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  for (const k of slots) if (!/^[0-9A-Fa-f]{6}$/.test(COLORS[k])) throw new Error(`style.deck.colors.${k} 需為 6 位 hex（不含 #）`);
  const scheme = `<a:clrScheme name="${name}">` + slots.map(k => `<a:${k}><a:srgbClr val="${COLORS[k].toUpperCase()}"/></a:${k}>`).join('') + '</a:clrScheme>';
  let xml = await zip.file(part).async('string');
  xml = xml.replace(/<a:clrScheme\b[\s\S]*?<\/a:clrScheme>/, () => scheme).replace(/(<a:(?:theme|fontScheme)\b[^>]*?\bname=")[^"]*"/g, (_, h) => `${h}${name}"`);
  zip.file(part, xml);
  // 重新打包、只放檔案不放資料夾項目（資料夾項目會讓雲端開檔失敗；JSZip 的 remove(資料夾) 會連內容一起刪，不能用）
  const out = new JSZip();
  for (const [n, f] of Object.entries(zip.files)) if (!f.dir) out.file(n, await f.async('nodebuffer'), { createFolders: false });
  fs.writeFileSync(file, await out.generateAsync({ type: 'nodebuffer', compression: 'DEFLATE' }));
  const check = await JSZip.loadAsync(fs.readFileSync(file));
  const n = Object.keys(check.files).filter(k => /^ppt\/slides\/slide\d+\.xml$/.test(k)).length;
  if (!n) throw new Error('輸出的 pptx 沒有投影片，打包失敗');
}

(async () => {
  const pres = new pptxgen();
  pres.layout = 'LAYOUT_16x9'; // 10 × 5.625 in
  pres.theme = { headFontFace: FONT, bodyFontFace: FONT };
  pres.title = TITLE;
  pres.author = META.designer || '室內設計提案';
  const C = pres.SchemeColor;
  const SC = { dk1: C.text1, dk2: C.text2, lt1: C.background1, lt2: C.background2, accent1: C.accent1, accent2: C.accent2, accent3: C.accent3, accent4: C.accent4, accent5: C.accent5, accent6: C.accent6 };
  const color = v => SC[v] || String(v).replace('#', '');

  const footer = [{ text: { text: TITLE, options: { x: 0.55, y: 5.25, w: 5, h: 0.25, fontSize: 9, color: C.text2, margin: 0 } } }];
  pres.defineSlideMaster({ title: 'COVER', background: { color: C.background1 }, objects: [] });
  pres.defineSlideMaster({
    title: 'CONTENT', background: { color: C.background1 },
    objects: [...footer,
      { placeholder: { options: { name: 'title', type: 'title', x: 0.55, y: 0.3, w: 8.9, h: 0.6, fontSize: 26, bold: true, color: C.text1, margin: 0, valign: 'middle', align: 'left' }, text: '' } },
      { placeholder: { options: { name: 'caption', type: 'body', x: 0.55, y: 4.93, w: 8.0, h: 0.3, fontSize: 13, color: C.text2, margin: 0, valign: 'middle', align: 'left' }, text: '' } }],
    slideNumber: { x: 9.0, y: 5.25, w: 0.45, h: 0.25, fontSize: 9, color: C.text2, align: 'right' },
  });
  pres.defineSlideMaster({
    title: 'SPLIT', background: { color: C.background1 },
    objects: [...footer,
      { placeholder: { options: { name: 'title', type: 'title', x: 0.55, y: 0.3, w: 3.8, h: 0.6, fontSize: 26, bold: true, color: C.text1, margin: 0, valign: 'middle', align: 'left' }, text: '' } }],
  });
  const sec = t => pres.addSection({ title: t });
  const S = (layout, section) => pres.addSlide({ masterName: layout, sectionTitle: section });
  const tag = (s, text, x, y) => {
    const w = 0.22 + text.length * 0.17;
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h: 0.3, fill: { color: C.background1, transparency: 8 }, line: { type: 'none' }, rectRadius: 0.06, objectName: 'tag-bg ' + text });
    s.addText(text, { x, y, w, h: 0.3, fontSize: 11, color: C.text1, align: 'center', valign: 'middle', margin: 0, isTextBox: true, objectName: 'tag ' + text });
  };
  const note = (s, t) => t && s.addNotes(t);
  const cams = (P.cameras || []).map(c => c.id);
  const pick = (want, i) => (want && cams.includes(want)) ? want : cams[i % Math.max(1, cams.length)];

  /* 1 封面 */
  sec('開場');
  let s = S('COVER', '開場');
  const cover = pick(D.coverImage, 1);
  s.addImage({ data: await img(imgPath(cover), 6.3, 5.625), x: 0, y: 0, w: 6.3, h: 5.625, altText: roomOf(cover) + '透視圖', objectName: 'cover-image' });
  s.addText(TITLE, { x: 6.8, y: 1.4, w: 2.9, h: 0.5, fontSize: 13, color: C.accent2, margin: 0, isTextBox: true, fit: 'shrink' });
  const cpt = D.concept || ST.name || '';
  s.addText(cpt, { x: 6.8, y: 1.95, w: 3.0, h: 0.8, fontSize: cpt.length <= 6 ? 30 : cpt.length <= 8 ? 24 : 20, bold: true, color: C.text1, margin: 0, isTextBox: true, fit: 'shrink' });
  s.addText(D.subtitle || ST.name || '', { x: 6.8, y: 2.8, w: 2.9, h: 0.35, fontSize: 15, color: C.text2, margin: 0, isTextBox: true });
  s.addShape(pres.shapes.OVAL, { x: 6.8, y: 4.62, w: 0.16, h: 0.16, fill: { color: C.accent1 }, line: { type: 'none' }, objectName: 'dot' });
  s.addText(`${META.date || ''}　設計提案`, { x: 7.05, y: 4.55, w: 2.6, h: 0.3, fontSize: 11, color: C.text2, margin: 0, isTextBox: true });
  note(s, D.coverNotes || `封面：以${roomOf(cover)}情境開場，點出設計概念「${D.concept || ''}」。`);

  /* 2 業主需求 */
  s = S('CONTENT', '開場');
  s.addText(D.needsTitle || '業主需求', { placeholder: 'title' });
  const needs = (D.needs || []).slice(0, 4);
  const nw = needs.length === 4 ? 2.07 : 2.8, gap = (8.9 - nw * needs.length) / Math.max(1, needs.length - 1);
  for (let i = 0; i < needs.length; i++) {
    const x = 0.55 + i * (nw + (needs.length > 1 ? gap : 0));
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y: 1.25, w: nw, h: 3.3, fill: { color: C.background2 }, line: { type: 'none' }, rectRadius: 0.12, objectName: 'need-card ' + (i + 1) });
    s.addShape(pres.shapes.OVAL, { x: x + nw / 2 - 0.45, y: 1.75, w: 0.9, h: 0.9, fill: { color: C.accent1 }, line: { type: 'none' }, objectName: 'need-icon-bg ' + (i + 1) });
    s.addImage({ data: await icon(needs[i].icon, 'FFFFFF'), x: x + nw / 2 - 0.23, y: 1.97, w: 0.46, h: 0.46, altText: needs[i].text, objectName: 'need-icon ' + (i + 1) });
    s.addText(needs[i].text, { x, y: 2.95, w: nw, h: 0.5, fontSize: 22, bold: true, color: C.text1, align: 'center', margin: 0, isTextBox: true, fit: 'shrink' });
    s.addText(String(i + 1).padStart(2, '0'), { x, y: 3.6, w: nw, h: 0.4, fontSize: 14, color: C.accent2, align: 'center', margin: 0, isTextBox: true });
  }
  if (D.needsCaption) s.addText(D.needsCaption, { placeholder: 'caption' });
  note(s, D.needsNotes);

  /* 3 設計概念 */
  sec('設計');
  s = S('SPLIT', '設計');
  s.addText('設計概念', { placeholder: 'title' });
  const cimg = pick(D.conceptImage, 4);
  s.addImage({ data: await img(imgPath(cimg), 5.2, 5.625), x: 4.8, y: 0, w: 5.2, h: 5.625, altText: roomOf(cimg) + '透視圖', objectName: 'concept-image' });
  s.addText(D.concept || '', { x: 0.55, y: 1.9, w: 3.9, h: 0.75, fontSize: (D.concept || '').length <= 8 ? 30 : 24, bold: true, color: C.accent2, margin: 0, isTextBox: true, fit: 'shrink' });
  s.addText(D.conceptText || '', { x: 0.55, y: 2.8, w: 3.7, h: 1.0, fontSize: 15, color: C.text1, margin: 0, isTextBox: true, lineSpacingMultiple: 1.3 });
  note(s, D.conceptNotes);

  /* 4 風格定位 */
  s = S('CONTENT', '設計');
  s.addText(D.styleTitle || `風格定位：${ST.name || ''}`, { placeholder: 'title' });
  let bx = 0.55; const small = [];
  for (const [n, pct, c] of D.ratio || []) {
    const w = 8.9 * pct / 100, col = color(c), light = ['accent4', 'lt1', 'lt2', 'accent5'].includes(c);
    s.addShape(pres.shapes.RECTANGLE, { x: bx, y: 1.2, w, h: 0.9, fill: { color: col }, line: { color: light ? C.accent5 : col, width: 0.75 }, objectName: 'ratio ' + n });
    if (w >= 1.6) s.addText(`${n} ${pct}%`, { x: bx + 0.2, y: 1.2, w: w - 0.3, h: 0.9, fontSize: 16, bold: true, color: light ? C.text1 : C.background1, valign: 'middle', margin: 0, isTextBox: true });
    else small.push(`${n} ${pct}%`);
    bx += w;
  }
  if (small.length) s.addText(small.join('　'), { x: 4.5, y: 2.18, w: 4.95, h: 0.3, fontSize: 11, color: C.text2, align: 'right', margin: 0, isTextBox: true });
  const moods = (D.moods || []).slice(0, 3);
  for (let i = 0; i < moods.length; i++) {
    const x = 0.55 + i * 3.05;
    s.addImage({ data: await img(imgPath(moods[i][0]), 2.8, 2.15), x, y: 2.62, w: 2.8, h: 2.15, altText: moods[i][1], objectName: 'mood ' + (i + 1) });
    tag(s, moods[i][1], x + 0.12, 2.62 + 2.15 - 0.42);
  }
  if (D.styleCaption) s.addText(D.styleCaption, { placeholder: 'caption' });
  note(s, D.styleNotes);

  /* 5 平面配置 + 6 收納計畫 */
  sec('配置');
  const plan = JSON.parse(fs.readFileSync(path.join(SHOTS, 'plan.json'), 'utf8'));
  const ph = 3.85, pw = Math.min(ph * plan.aspect, 5.4);
  const php = pw / plan.aspect;
  const planData = await img(path.join(SHOTS, 'plan.png'), pw, php);
  s = S('CONTENT', '配置');
  s.addText('平面配置', { placeholder: 'title' });
  s.addImage({ data: planData, x: 0.55, y: 1.0, w: pw, h: php, altText: `${META.title} 平面配置圖`, objectName: 'plan' });
  for (const r of plan.rooms) {
    const w = 0.18 + r.name.length * 0.15, x = 0.55 + r.pos[0] * pw - w / 2, y = 1.0 + r.pos[1] * php - 0.13;
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h: 0.26, fill: { color: C.background1, transparency: 5 }, line: { color: C.accent1, width: 0.75 }, rectRadius: 0.13, objectName: 'room-bg ' + r.name });
    s.addText(r.name, { x, y, w, h: 0.26, fontSize: 10, bold: true, color: C.text1, align: 'center', valign: 'middle', margin: 0, isTextBox: true, objectName: 'room ' + r.name });
  }
  const rx = 0.55 + pw + 0.35, rw = 9.45 - rx;
  if (META.modelUrl) {
    const qr = await QRCode.toBuffer(META.modelUrl, { width: 600, margin: 1, color: { dark: '#' + COLORS.dk1, light: '#FFFFFF' } });
    const qx = rx + (rw - 2.2) / 2;
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: qx, y: 1.3, w: 2.2, h: 2.2, fill: { color: 'FFFFFF' }, line: { color: C.accent1, width: 1.25 }, rectRadius: 0.1, objectName: 'qr-card' });
    s.addImage({ data: 'image/png;base64,' + qr.toString('base64'), x: qx + 0.15, y: 1.45, w: 1.9, h: 1.9, altText: '3D 模型 QR Code', objectName: 'qr-code', hyperlink: { url: META.modelUrl, tooltip: '開啟 3D 模型' } });
    s.addText('掃描瀏覽 3D 模型', { x: rx, y: 3.65, w: rw, h: 0.35, fontSize: 15, bold: true, color: C.text1, align: 'center', margin: 0, isTextBox: true });
    s.addText('可旋轉、縮放，切換剖切與俯視', { x: rx, y: 4.0, w: rw, h: 0.3, fontSize: 10, color: C.text2, align: 'center', margin: 0, isTextBox: true });
  } else {
    const area = (P.rooms || []).filter(r => !/陽台/.test(r.name)).reduce((a, r) => a + r.rects.reduce((b, [x0, x1, y0, y1]) => b + (x1 - x0) * (y1 - y0), 0), 0);
    s.addText((area / 3.3058).toFixed(1), { x: rx, y: 1.5, w: rw, h: 1.0, fontSize: 54, bold: true, color: C.accent2, align: 'center', margin: 0, isTextBox: true });
    s.addText('坪室內面積（約）', { x: rx, y: 2.5, w: rw, h: 0.4, fontSize: 14, color: C.text1, align: 'center', margin: 0, isTextBox: true });
  }
  if (D.planCaption) s.addText(D.planCaption, { placeholder: 'caption' });
  note(s, (D.planNotes || '') + (META.modelUrl ? `\n3D 模型：${META.modelUrl}` : ''));

  if ((plan.storage || []).length) {
    s = S('CONTENT', '配置');
    s.addText('收納計畫', { placeholder: 'title' });
    s.addImage({ data: planData, x: 0.55, y: 1.0, w: pw, h: php, altText: '收納位置平面圖', objectName: 'storage-plan' });
    plan.storage.forEach((c, i) => {
      const w = 0.5 + c.name.length * 0.16, cx = 0.55 + c.pos[0] * pw, cy = 1.0 + c.pos[1] * php;
      const x = Math.min(Math.max(cx - w / 2, 0.6), 0.55 + pw - w - 0.05), y = Math.min(Math.max(cy - 0.15, 1.05), 1.0 + php - 0.35);
      s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h: 0.3, fill: { color: C.accent2 }, line: { color: C.background1, width: 1 }, rectRadius: 0.15, objectName: 'storage-chip ' + c.name });
      s.addText(`${i + 1} ${c.name}`, { x, y, w, h: 0.3, fontSize: 10, bold: true, color: C.background1, align: 'center', valign: 'middle', margin: 0, isTextBox: true, objectName: 'storage-label ' + c.name });
    });
    const n = String(plan.storage.length);
    s.addText(n, { x: rx, y: 1.3, w: 0.75 * n.length + 0.2, h: 1.3, fontSize: 80, bold: true, color: C.accent2, margin: 0, isTextBox: true });
    s.addText('處收納', { x: rx + 0.75 * n.length + 0.25, y: 1.85, w: 1.6, h: 0.6, fontSize: 22, bold: true, color: C.text1, margin: 0, isTextBox: true });
    s.addText(D.storageHeadline || '', { x: rx, y: 2.8, w: rw, h: 0.7, fontSize: 15, color: C.text1, margin: 0, isTextBox: true });
    s.addText(D.storageCaption || `全室 ${n} 處收納`, { placeholder: 'caption' });
    note(s, D.storageNotes || `${n} 處收納：${plan.storage.map(c => c.name).join('、')}。`);
  }

  /* 7 3D 鳥瞰 */
  sec('空間情境');
  s = S('CONTENT', '空間情境');
  s.addText('3D 鳥瞰圖', { placeholder: 'title' });
  const bird = (RENDERS && ['birdseye.jpg', 'birdseye.png'].map(f => path.join(RENDERS, f)).find(exists)) || path.join(SHOTS, 'birdseye.png');
  s.addImage({ data: await img(bird, 8.9, 3.85), x: 0.55, y: 1.0, w: 8.9, h: 3.85, altText: `${META.title} 整層 3D 鳥瞰圖（去除天花板）`, objectName: 'birdseye' });
  s.addText(D.birdseyeCaption || '整層去天花板鳥瞰，看懂空間關係與尺度', { placeholder: 'caption' });
  note(s, D.birdseyeNotes || '整層 3D 鳥瞰圖，去除天花板，呈現隔間、柱位、門窗與家具配置。');

  /* 8.. 空間透視 */
  const pages = D.perspectivePages || [];
  for (const pg of pages) {
    s = S('CONTENT', '空間情境');
    s.addText(pg.title, { placeholder: 'title' });
    const ims = pg.images || [];
    const put = async (id, x, y, w, h, small) => {
      s.addImage({ data: await img(imgPath(id), w, h), x, y, w, h, altText: roomOf(id) + '透視圖', objectName: 'persp ' + id });
      tag(s, roomOf(id), x + (small ? 0.1 : 0.12), y + h - (small ? 0.38 : 0.42));
    };
    if (pg.layout === 'grid' || ims.length === 2) {
      const cols = ims.length <= 2 ? ims.length : 2, rows = Math.ceil(ims.length / cols);
      const w = (8.9 - 0.2 * (cols - 1)) / cols, h = (3.85 - 0.19 * (rows - 1)) / rows;
      for (let i = 0; i < ims.length; i++) await put(ims[i], 0.55 + (i % cols) * (w + 0.2), 1.0 + Math.floor(i / cols) * (h + 0.19), w, h);
    } else if (ims.length === 1) {
      await put(ims[0], 0.55, 1.0, 8.9, 3.85);
    } else {
      const left = pg.layout !== 'bigRight', side = ims.slice(1, 4);
      const sh = (3.85 - 0.2 * (side.length - 1)) / side.length;
      await put(ims[0], left ? 0.55 : 3.75, 1.0, 5.7, 3.85);
      for (let i = 0; i < side.length; i++) await put(side[i], left ? 6.45 : 0.55, 1.0 + i * (sh + 0.2), 3.0, sh, true);
    }
    if (pg.caption) s.addText(pg.caption, { placeholder: 'caption' });
    note(s, pg.notes);
  }

  /* 材質與色彩 */
  sec('收尾');
  s = S('CONTENT', '收尾');
  s.addText('材質與色彩計畫', { placeholder: 'title' });
  const mats = (D.materials || []).slice(0, 6);
  const mw = (8.9 - 0.2 * (mats.length - 1)) / Math.max(1, mats.length);
  for (let i = 0; i < mats.length; i++) {
    const [name, use, c] = mats[i], x = 0.55 + i * (mw + 0.2);
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y: 1.15, w: mw, h: 2.3, fill: { color: color(c) }, line: { color: C.accent5, width: 0.75 }, rectRadius: 0.1, objectName: 'swatch ' + name });
    s.addText(name, { x, y: 3.6, w: mw, h: 0.35, fontSize: 13, bold: true, color: C.text1, margin: 0, isTextBox: true, fit: 'shrink' });
    s.addText(use, { x, y: 3.95, w: mw, h: 0.5, fontSize: 11, color: C.text2, margin: 0, isTextBox: true, valign: 'top' });
  }
  if (D.materialsCaption) s.addText(D.materialsCaption, { placeholder: 'caption' });
  note(s, D.materialsNotes);

  /* 結語 */
  s = S('COVER', '收尾');
  const cl = pick(D.closingImage, 2);
  s.addImage({ data: await img(imgPath(cl), 10, 5.625), x: 0, y: 0, w: 10, h: 5.625, altText: roomOf(cl) + '透視圖', objectName: 'closing-image' });
  s.addShape(pres.shapes.RECTANGLE, { x: 0, y: 3.35, w: 10, h: 2.275, fill: { color: C.text1, transparency: 18 }, line: { type: 'none' }, objectName: 'closing-panel' });
  s.addText(D.closing || '謝謝聆聽', { x: 0.55, y: 3.6, w: 8.9, h: 0.7, fontSize: 28, bold: true, color: C.background1, margin: 0, isTextBox: true, fit: 'shrink' });
  const steps = (D.steps || ['確認平面', '施工圖', '報價', '施工']).slice(0, 5);
  for (let i = 0; i < steps.length; i++) {
    const x = 0.55 + i * 2.05;
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y: 4.55, w: 1.55, h: 0.45, fill: { color: C.accent1 }, line: { type: 'none' }, rectRadius: 0.22, objectName: 'step ' + steps[i] });
    s.addText(`${i + 1}　${steps[i]}`, { x, y: 4.55, w: 1.55, h: 0.45, fontSize: 13, bold: true, color: C.text1, align: 'center', valign: 'middle', margin: 0, isTextBox: true, fit: 'shrink' });
    if (i < steps.length - 1) s.addImage({ data: await icon('LuArrowRight', COLORS.lt1), x: x + 1.65, y: 4.63, w: 0.3, h: 0.3, altText: '下一步', objectName: 'arrow ' + i });
  }
  s.addText('圖面僅供參考，以實際施工為準', { x: 6.5, y: 5.2, w: 3.0, h: 0.25, fontSize: 9, color: C.background1, align: 'right', margin: 0, isTextBox: true });
  note(s, D.closingNotes || '結語與下一步。');

  await pres.writeFile({ fileName: outArg });
  await applyTheme(outArg);
  const used = cams.filter(isRender).length;
  console.log(`wrote ${outArg}（透視圖：${used ? used + ' 張渲染圖' : '全部為模型截圖'}）`);
})().catch(e => { console.error(e); process.exit(1); });
