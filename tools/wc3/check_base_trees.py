#!/usr/bin/env python3
"""check_base_trees: plenty of choppable trees near every base and expansion (WC3-PLENTY-OF-TREES-NEAR-BASE,
previously manual; playtest: a base-building campaign map shipped with hardly any harvestable trees near the bases).

Bases = preplaced town halls (stock hall ids) and start locations; expansions = preplaced gold mines not within 1500 of a base.
For each base/expansion the check counts harvestable trees (tree doodads) within RANGE (1500) and prints the number.
  base_few_trees  FAIL: fewer than MIN_TREES (20) harvestable trees within RANGE of a base or expansion.
Maps without preplaced halls, start locations or gold mines are skipped. Exemption: 'BASE_TREES_OK <x,y|map> :: <reason>'
in war3map.j or Design_Note*.md (e.g. a treeless desert design).
Usage: check_base_trees.py MAP.w3x [...]   Exit 1 on FAIL."""
import sys, os, re, glob, math
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, '..', 'lib', 'wc3'))
from w3common import open_map
import w3parse
from ai_timeline import TREES, HALLS

RANGE = 1500.0
MIN_TREES = 20


def check(path):
    m, names = open_map(path)
    U = w3parse.units(m.read('war3mapUnits.doo')) if 'war3mapUnits.doo' in names else []
    D = w3parse.doo(m.read('war3map.doo')) if 'war3map.doo' in names else []
    jn = 'war3map.j' if 'war3map.j' in names else 'scripts\\war3map.j'
    doc = (m.read(jn) or b'').decode('utf8', 'replace')
    doc += ' '.join(open(x, encoding='utf8', errors='replace').read() for x in glob.glob(os.path.join(os.path.dirname(os.path.abspath(path)), 'Design_Note*.md')))
    bases = [(u['id'], u['x'], u['y']) for u in U if u['id'] in HALLS or u['id'] == 'sloc']
    mines = [(u['id'], u['x'], u['y']) for u in U if u['id'] == 'ngol']
    for mn in mines:
        if all(math.hypot(mn[1] - b[1], mn[2] - b[2]) > RANGE for b in bases):
            bases.append(mn)
    if not bases:
        print('RESULT PASS: %s (no preplaced bases or expansions, skipped)' % path); return 0
    trees = [(d['x'], d['y']) for d in D if d['id'] in TREES]
    fail = 0
    for bid, x, y in bases:
        n = sum(1 for tx, ty in trees if math.hypot(tx - x, ty - y) <= RANGE)
        kind = 'expansion' if bid == 'ngol' else 'base'
        line = '%s %s at %.0f,%.0f: %d harvestable trees within %.0f' % (kind, bid, x, y, n, RANGE)
        if n < MIN_TREES:
            if 'BASE_TREES_OK map' in doc or ('BASE_TREES_OK %d,%d' % (round(x), round(y))) in doc:
                print('INFO ' + line + ' (BASE_TREES_OK)'); continue
            print('FAIL base_few_trees: ' + line + ' (need at least %d); add tree lines behind the %s, clear of halls and mines' % (MIN_TREES, kind))
            fail += 1
        else:
            print('OK ' + line)
    print('RESULT %s: %s (%d base(s)/expansion(s), %d FAIL)' % ('FAIL' if fail else 'PASS', path, len(bases), fail))
    return 1 if fail else 0


if __name__ == '__main__':
    rc = 0
    for p in sys.argv[1:]:
        rc |= check(p)
    sys.exit(rc)
