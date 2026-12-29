#!/usr/bin/env python3
"""Selftest (#128): Tech-Tree-Maker draws producer -> trained unit/hero and research -> upgrade lines, keeps them out of the edge budget, and flags heroes not placed at the Tier 1 altar."""
import json, os, shutil, subprocess, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TTM = os.path.join(ROOT, 'tools', 'techtree-maker')
JS = r'''
const T = require(process.argv[2]); const fs = require('fs'), path = require('path');
const dir = process.argv[3];
let fails = 0;
function ok(c, msg) { console.log((c ? 'ok   ' : 'FAIL ') + msg); if (!c) fails++; }
function load(f) { return JSON.parse(fs.readFileSync(path.join(dir, 'examples', f))); }
function drawnEdges(doc) {
  const d = T.normalize(doc); const s = T.render(d, { editor: true }).svg; const out = new Set();
  const re = /<g class="([^"]*)" data-kind="edge" data-id="(\d+)"/g; let m;
  while ((m = re.exec(s))) if (!/ttm-edge-implied/.test(m[1])) out.add(+m[2]);
  return { d, out };
}
for (const f of fs.readdirSync(path.join(dir, 'examples'))) {
  const { d, out } = drawnEdges(load(f));
  const by = {}; d.nodes.forEach(n => by[n.id] = n);
  let missing = [];
  d.edges.forEach((e, i) => {
    const k = e.kind || 'unlocks', a = by[e.from], b = by[e.to];
    if (!a) return;
    const prod = (k === 'trains' && a.type === 'building') || (k === 'researches' && b && (b.type === 'ability' || a.type === 'ability'));
    if (prod && !out.has(i)) missing.push(a.name + ' -> ' + (b ? b.name : e.to));
  });
  ok(missing.length === 0, f + ': producer/research lines drawn' + (missing.length ? ' (missing: ' + missing.join(', ') + ')' : ''));
  const hero = T.checkRules(d).filter(x => /hero-altar-tier1/.test(x));
  ok(hero.length === 0, f + ': stock hero placement passes hero-altar-tier1' + (hero.length ? ' ' + JSON.stringify(hero) : ''));
}
const base = load('wc3_human.json');
function heroRules(mut) { const d = JSON.parse(JSON.stringify(base)); mut(d); return T.checkRules(T.normalize(d)).filter(x => /hero-altar-tier1/.test(x)); }
ok(heroRules(d => { d.nodes.find(n => n.id === 'amg').row = 6; }).some(x => /Tier 2/.test(x)), 'known-bad: hero placed in Tier 2 is flagged');
ok(heroRules(d => { d.nodes.find(n => n.id === 'amg').col = 12; }).length > 0, 'known-bad: hero placed away from the altar is flagged');
ok(heroRules(d => { d.edges = d.edges.filter(e => !(e.from === 'alt' && e.to === 'bm')); }).some(x => /no trains line/.test(x)), 'known-bad: hero without a line from the altar is flagged');
// edge budget: removing the explicit producer/research lines must not be needed; budget result is identical with them hidden
const shown = T.checkRules(T.normalize(base)).filter(x => /r8-edge-budget/.test(x));
ok(shown.length === 1 && /explicit producer\/research lines excluded/.test(shown[0]), 'edge budget excludes explicit producer/research lines');
// Naga layout: mandatory research lines are short because the research nodes and their buildings are close together
const naga = load('wc3_naga.json');
const nagaProblems = T.checkRules(T.normalize(naga));
ok(nagaProblems.length === 0, 'wc3_naga.json: all strict rules pass with producer/research lines drawn' + (nagaProblems.length ? ' ' + JSON.stringify(nagaProblems) : ''));
for (const [id, col] of [['sub', 9], ['ens', 14]]) {
  const d = load('wc3_naga.json');
  d.nodes.find(n => n.id === id).col = col;
  const long = T.checkRules(T.normalize(d)).filter(x => /r8-long-edge/.test(x));
  const name = d.nodes.find(n => n.id === id).name;
  ok(long.some(x => x.indexOf(' -> ' + name + ' spans ') >= 0), 'known-bad: long mandatory research line to ' + name + ' is still flagged');
}
console.log(fails ? 'RESULT FAIL (' + fails + ')' : 'RESULT PASS');
process.exit(fails ? 1 : 0);
'''
def main():
    if not shutil.which('node'):
        print('SKIP node not installed; Tech-Tree-Maker selftest not run'); return 0
    with tempfile.NamedTemporaryFile('w', suffix='.js', delete=False) as fh:
        fh.write(JS); p = fh.name
    try:
        return subprocess.call(['node', p, os.path.join(TTM, 'lib', 'ttm-core.js'), TTM])
    finally:
        os.unlink(p)
if __name__ == '__main__':
    sys.exit(main())
