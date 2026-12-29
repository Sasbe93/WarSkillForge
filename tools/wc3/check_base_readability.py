#!/usr/bin/env python3
"""check_base_readability: every base and expansion needs a readable built-ground area, readable roads and river
crossing, and sufficient harvestable tree lines behind the base (playtest: town, ford and enemy bases were not readable
and tree lines near bases were insufficient).

Applies to maps with preplaced town halls, start locations or gold mines (base-building missions).
  base_few_trees     FAIL: from check_base_trees.py, fewer than 20 harvestable trees within 1500 of a base or expansion.
  base_ground_audit  WARN: the Design Note lacks 'BASE_READABILITY: <base>: built ground ..., roads ..., crossing ..., tree lines ...'
                     recording the readable built-ground area, roads, river crossing and tree lines per base.
Usage: check_base_readability.py MAP.w3x [...]   Exit 1 on FAIL."""
import sys, os, re, glob
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import check_base_trees as BT


def check(path):
    rc = BT.check(path)
    d = os.path.dirname(os.path.abspath(path))
    doc = ' '.join(open(x, encoding='utf8', errors='replace').read() for x in glob.glob(os.path.join(d, 'Design_Note*.md')))
    from w3common import open_map
    import w3parse
    m, names = open_map(path)
    U = w3parse.units(m.read('war3mapUnits.doo')) if 'war3mapUnits.doo' in names else []
    bases = [u for u in U if u['id'] in BT.HALLS or u['id'] in ('sloc', 'ngol')]
    halls = [u for u in U if u['id'] in BT.HALLS or u['id'] == 'sloc']
    warn = 0
    if bases and not re.search(r'BASE_READABILITY\s*:', doc):
        print('WARN base_ground_audit: %d base(s)/expansion(s) but the Design Note has no BASE_READABILITY line (built-ground area, roads, river crossing, tree lines per base)' % len(bases))
        warn += 1
    # #104 mine lookalikes near main bases: non-mine buildings reusing burrow/mine silhouettes
    MINE_IDS = {'ngol', 'ugol', 'egol'}
    LOOKALIKE_BASES = {'otrb', 'ocbw'}
    MINE_MODEL_RE = re.compile(r'goldmine|orcburrow', re.I)
    look_ok = set(re.findall(r'MINE_LOOKALIKE_OK\s+(\w{4})', doc))
    w3u = {}
    if 'war3map.w3u' in names:
        from check_ability_balance import objs_lv
        w3u = objs_lv(m.read('war3map.w3u'), False)
    for u in U:
        uid = u['id']
        if uid in MINE_IDS or uid in look_ok:
            continue
        base, md = w3u.get(uid, (uid, {}))
        if base in MINE_IDS:
            continue
        umdl = ''
        if 'umdl' in md and md['umdl']:
            umdl = str(next(iter(md['umdl'].values())) or '')
        is_look = (uid in LOOKALIKE_BASES or base in LOOKALIKE_BASES) and not (umdl and not MINE_MODEL_RE.search(umdl))
        if not is_look and umdl and MINE_MODEL_RE.search(umdl):
            is_look = True
        if is_look and any(((u['x'] - h['x'])**2 + (u['y'] - h['y'])**2)**0.5 <= 1500.0 for h in halls):
            print('FAIL base_mine_lookalike: %s (base %s) placed near a main base uses a gold-mine/burrow silhouette that can read as a second mine (use a distinct building model or document MINE_LOOKALIKE_OK %s :: reason)' % (uid, base, uid))
            rc = 1
    print('RESULT %s: %s base readability (%d WARN)' % ('FAIL' if rc else 'PASS', path, warn))
    return rc


if __name__ == '__main__':
    rc = 0
    for p in sys.argv[1:]:
        rc |= check(p)
    sys.exit(rc)
