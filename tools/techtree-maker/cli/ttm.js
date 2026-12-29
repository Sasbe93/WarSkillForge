#!/usr/bin/env node
/* Tech-Tree Maker CLI - agent-friendly.
 *   ttm validate <tree.json...> [--strict] [--json]     schema + reference checks, plus layout check (--layout; --strict also runs the layout check and the r4 layout rules)
 *   ttm export-pdf <tree.json> [out.pdf] [--strict]     PDF page = exact tree size (grows right/down, vector)
 *   ttm export-png <tree.json> [out.png] [--scale 2]
 *   ttm export-svg <tree.json> [out.svg]
 *   ttm new <out.json> [--preset medieval|temple|space|demonic|alien|night|blood|bones|barbarian|water|fire|ice|wind|earth]
 *   ttm presets                                          list presets, node types, edge kinds
 * Rendering uses the exact web renderer (web/export.html) in headless Chromium/Chrome via playwright-core.
 * Browser: $TTM_CHROME, else an installed Chrome/Chromium/Edge, else Playwright's own Chromium. */
'use strict';
const fs = require('fs'), path = require('path');
const ROOT = path.join(__dirname, '..');
const T = require(path.join(ROOT, 'lib', 'ttm-core.js'));

function usage(code) {
  console.log(fs.readFileSync(__filename, 'utf8').split('\n').slice(1, 10).map((l) => l.replace(/^ ?\*\/? ?/, '')).join('\n'));
  process.exit(code);
}
const argv = process.argv.slice(2);
const flags = {}, pos = [];
for (let i = 0; i < argv.length; i++) {
  const a = argv[i];
  if (a.startsWith('--')) { const k = a.slice(2); if (['scale', 'preset', 'chrome'].includes(k)) flags[k] = argv[++i]; else flags[k] = true; }
  else pos.push(a);
}
const cmd = pos.shift();
if (!cmd || cmd === 'help' || flags.help) usage(0);

function loadDoc(file) {
  const txt = fs.readFileSync(file, 'utf8');
  let doc;
  try { doc = JSON.parse(txt); } catch (e) { throw new Error(file + ': invalid JSON: ' + e.message); }
  return doc;
}
/** relative image/frame paths are resolved against the JSON file and inlined as data URIs */
function inlineAssets(doc, file) {
  const dir = path.dirname(path.resolve(file));
  const mime = { '.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.webp': 'image/webp', '.svg': 'image/svg+xml', '.gif': 'image/gif' };
  const fix = (s) => {
    if (!s || typeof s !== 'string' || /^(data:|https?:|blob:)/.test(s)) return s;
    const p = path.resolve(dir, s);
    if (!fs.existsSync(p)) { console.warn('warning: image not found: ' + s); return s; }
    return 'data:' + (mime[path.extname(p).toLowerCase()] || 'application/octet-stream') + ';base64,' + fs.readFileSync(p).toString('base64');
  };
  const d = JSON.parse(JSON.stringify(doc));
  (d.nodes || []).forEach((n) => { n.image = fix(n.image); });
  if (d.title) d.title.emblem = fix(d.title.emblem);
  if (typeof d.titleIcon === 'string' && d.titleIcon && !/^[a-z0-9-]+$/.test(d.titleIcon)) d.titleIcon = fix(d.titleIcon);
  Object.values(d.frames || {}).forEach((f) => { f.src = fix(f.src); });
  return d;
}
function findChrome() {
  if (flags.chrome) return flags.chrome;
  if (process.env.TTM_CHROME) return process.env.TTM_CHROME;
  const c = ['/usr/bin/google-chrome', '/usr/bin/google-chrome-stable', '/usr/bin/chromium', '/usr/bin/chromium-browser', '/snap/bin/chromium',
    '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', '/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge',
    'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe', 'C:\\Program Files (x86)\\Google\\Chrome\\Application\\chrome.exe',
    'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe', 'C:\\Program Files\\Microsoft\\Edge\\Application\\msedge.exe'];
  return c.find((p) => { try { return fs.existsSync(p); } catch (e) { return false; } });
}
async function withPage(scale, fn) {
  let pw;
  try { pw = require('playwright-core'); } catch (e) { throw new Error('playwright-core is missing: run "npm install" in ' + ROOT); }
  const exe = findChrome();
  const browser = await pw.chromium.launch(exe ? { executablePath: exe, args: ['--allow-file-access-from-files'] } : { args: ['--allow-file-access-from-files'] });
  try {
    const ctx = await browser.newContext({ deviceScaleFactor: scale || 1, viewport: { width: 1200, height: 900 } });
    const page = await ctx.newPage();
    page.on('pageerror', (e) => console.error('page error:', e.message));
    await page.goto('file://' + path.join(ROOT, 'export.html').replace(/\\/g, '/'));
    await page.waitForFunction(() => document.body.getAttribute('data-ready') === '1');
    return await fn(page);
  } finally { await browser.close(); }
}
async function renderIn(page, doc) {
  return page.evaluate((d) => window.ttmExport(d), doc);
}
function report(file, res, extra) {
  const probs = (res.warnings || []).concat(res.problems || []);
  if (flags.json) console.log(JSON.stringify(Object.assign({ file: file, width: res.width, height: res.height, warnings: res.warnings, problems: res.problems }, extra || {})));
  else {
    console.log(file + ': ' + res.width + ' x ' + res.height + ' px' + (extra && extra.out ? ' -> ' + extra.out : ''));
    probs.forEach((p) => console.log('  ! ' + p));
    if (!probs.length) console.log('  layout OK (no overlaps, no edge crossing a node, all text fits)');
  }
  return probs.length;
}
function checkValid(file, doc) {
  const v = T.validate(doc);
  if (!v.ok) {
    if (flags.json) console.log(JSON.stringify({ file: file, ok: false, errors: v.errors, warnings: v.warnings }));
    else { console.error(file + ': INVALID'); v.errors.forEach((e) => console.error('  x ' + e)); v.warnings.forEach((w) => console.error('  ! ' + w)); }
    process.exit(2);
  }
  return v;
}

(async () => {
  if (cmd === 'presets') {
    console.log(JSON.stringify({ presets: Object.keys(T.PRESETS), nodeTypes: T.NODE_TYPES, edgeKinds: Object.keys(T.EDGE_KINDS), frames: Object.keys(T.BUILTIN_FRAMES), resources: Object.keys(T.RESOURCE_COLORS) }, null, 2));
    return;
  }
  if (cmd === 'new') {
    const out = pos[0] || 'tech-tree.json';
    const d = { format: 'tech-tree-maker', version: 1, title: { text: 'New Tech Tree', subtitle: '' }, theme: { preset: flags.preset || 'medieval' },
      grid: { colWidth: 250, rowHeight: 120, gapX: 64, gapY: 56 }, techLevels: { show: true, levels: [{ id: 'L1', name: 'Tier 1', rowSpan: 1 }] },
      nodes: [{ id: 'hall', type: 'building', name: 'Town Hall', col: 0, row: 0 }], edges: [], boxes: [] };
    fs.writeFileSync(out, JSON.stringify(d, null, 2)); console.log('wrote ' + out); return;
  }
  if (cmd === 'validate') {
    if (!pos.length) usage(1);
    let bad = 0;
    for (const f of pos) {
      const doc = loadDoc(f); const v = T.validate(doc);
      if (!v.ok) { bad++; if (flags.json) console.log(JSON.stringify({ file: f, ok: false, errors: v.errors, warnings: v.warnings })); else { console.log(f + ': INVALID'); v.errors.forEach((e) => console.log('  x ' + e)); } continue; }
      if (flags.layout || flags.strict) {
        const res = await withPage(1, (p) => renderIn(p, inlineAssets(doc, f)));
        if (flags.strict) res.problems = (res.problems || []).concat(T.checkRules(doc));
        const n = report(f, res, { ok: true });
        if (n && flags.strict) bad++;
      } else {
        if (flags.json) console.log(JSON.stringify({ file: f, ok: true, warnings: v.warnings }));
        else { console.log(f + ': valid (' + (doc.nodes || []).length + ' nodes, ' + (doc.edges || []).length + ' connections)'); v.warnings.forEach((w) => console.log('  ! ' + w)); }
        if (v.warnings.length && flags.strict) bad++;
      }
    }
    process.exit(bad ? 1 : 0);
  }
  if (['export-pdf', 'export-png', 'export-svg'].includes(cmd)) {
    const f = pos[0]; if (!f) usage(1);
    const ext = cmd.slice(7);
    const out = pos[1] || f.replace(/\.json$/i, '') + '.' + ext;
    const doc = loadDoc(f); checkValid(f, doc);
    const d = inlineAssets(doc, f);
    const scale = parseFloat(flags.scale) || (ext === 'png' ? 2 : 1);
    const res = await withPage(scale, async (page) => {
      const r = await renderIn(page, d);
      if (ext === 'pdf') {
        await page.emulateMedia({ media: 'print' });
        await page.pdf({ path: out, width: r.width + 'px', height: r.height + 'px', printBackground: true, preferCSSPageSize: true, pageRanges: '1' });
      } else if (ext === 'png') {
        await page.setViewportSize({ width: r.width, height: r.height });
        const el = await page.$('#out svg');
        await el.screenshot({ path: out });
      } else fs.writeFileSync(out, r.svg);
      delete r.svg; return r;
    });
    const n = report(f, res, { out: out });
    process.exit(n && flags.strict ? 1 : 0);
  }
  usage(1);
})().catch((e) => { console.error('error: ' + e.message); process.exit(3); });
