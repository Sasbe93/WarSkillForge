#!/usr/bin/env python3
"""check_ship_movement: custom ship units must move like ships (float), never amphibious by accident
(playtest: a ship based on the amphibious Giant Sea Turtle could move over land and cliffs).

Every custom unit type in war3map.w3u whose effective name (unam, TRIGSTR resolved via war3map.wts, else the stock base name)
names a ship or boat (ship, boat, barge, frigate, galleon, vessel, ferry, junk, sailboat, longship, warship, transport) must have
the effective movement type umvt = float (w3u umvt, else the stock base movetp from unitdata.slk; without stock data the base movement is unknown and an un-overridden
movement type is reported as WARN). Amphibious (amph) is FAIL; any other non-float movement is FAIL too.
Flying units named airship are ignored. Exemption: 'SHIP_MOVEMENT_OK <id> :: <reason>' in war3map.j or Design_Note*.md.
Usage: check_ship_movement.py MAP.w3x [...]   Exit 1 on FAIL."""
import sys, os, re, glob, json
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from w3common import open_map
from check_summon_food import objs

SHIP = re.compile(r'\b(\w*ship|\w*boat|sailboat|barge|frigate|galleon|vessel|ferry|junk|longship|warship)\b', re.I)
NOT_SHIP = re.compile(r'airship|shipyard|workshop', re.I)


def stock_dir():
    root = os.path.join(HERE, '..', '..')
    return os.environ.get('WC3_STOCK_DATA', os.path.join(root, 'external', 'wc3data', 'warpack-stock-data-0.0.1', 'data'))


def stock_units():
    """{id: (movetp, name)} from stock data; ({}, source) when missing."""
    D = stock_dir()
    U = os.path.join(D, 'units')
    f = os.path.join(U, 'unitdata.slk')
    if not os.path.isfile(f):
        return {}, 'missing'
    sys.path.insert(0, os.path.join(HERE, '..', 'lib', 'wc3'))
    import check_custom_race_inheritance as CI
    da = CI._slk(f)
    names = {}
    for p in sorted(glob.glob(os.path.join(D, 'units_en', '*unitstrings.txt'))):
        cur = None
        for l in open(p, encoding='latin1'):
            l = l.strip()
            m = re.match(r'^\[(\w{4})\]$', l)
            if m:
                cur = m.group(1); continue
            if cur and l.startswith('Name=') and cur not in names:
                names[cur] = l[5:].strip()
    return {k: (str(v.get('movetp', '')).strip().lower(), names.get(k, '')) for k, v in da.items()}, 'stock data'


def wts_strings(d):
    out = {}
    if not d:
        return out
    t = d.decode('utf8', 'replace')
    for m in re.finditer(r'STRING\s+(\d+)\s*(?://[^\n]*)?\s*\{(.*?)\}', t, re.S):
        out[int(m.group(1))] = m.group(2).strip()
    return out


def resolve(v, wts):
    v = str(v or '')
    m = re.match(r'TRIGSTR_(\d+)', v)
    return wts.get(int(m.group(1)), '') if m else v


def check(path):
    m, names = open_map(path)
    if 'war3map.w3u' not in names:
        print('RESULT PASS: %s (no war3map.w3u, no custom units)' % path); return 0
    w3u = objs(m.read('war3map.w3u'), False)
    wts = wts_strings(m.read('war3map.wts') if 'war3map.wts' in names else b'')
    jn = 'war3map.j' if 'war3map.j' in names else 'scripts\\war3map.j'
    doc = (m.read(jn) or b'').decode('utf8', 'replace')
    doc += ' '.join(open(x, encoding='utf8', errors='replace').read() for x in glob.glob(os.path.join(os.path.dirname(os.path.abspath(path)), 'Design_Note*.md')))
    SU, src = stock_units()
    print('INFO check_ship_movement: stock movement types and names from %s' % ('stock data ' + os.path.normpath(stock_dir()) if src == 'stock data' else 'nothing (stock data not installed; base movement types unknown)'))
    fail = warn = ships = 0
    for uid, (base, md) in sorted(w3u.items()):
        if base == uid and not md:
            continue
        bmov, bname = SU.get(base, ('', ''))
        name = resolve(md.get('unam'), wts) if 'unam' in md else bname
        if not name or NOT_SHIP.search(name) or not SHIP.search(name):
            continue
        ships += 1
        if 'umvt' in md:
            mv, msrc = str(md['umvt']).strip().lower(), 'override'
        elif bmov:
            mv, msrc = bmov, 'inherited from ' + base
        else:
            mv, msrc = '', 'unknown'
        if ('SHIP_MOVEMENT_OK ' + uid) in doc:
            print('INFO %s (%s): exempt by SHIP_MOVEMENT_OK' % (uid, name)); continue
        if mv == 'float':
            continue
        if not mv:
            print('WARN %s (%s) base %s: movement type unknown (stock data not installed and umvt not set); set umvt=float' % (uid, name, base)); warn += 1; continue
        print('FAIL %s (%s) base %s: ship with movement type %s (%s); ships must use umvt=float%s' % (uid, name, base, mv, msrc, ' (amphibious ships can cross land and cliffs)' if mv == 'amph' else ''))
        fail += 1
    print('RESULT %s: %s (%d ship unit(s), %d FAIL, %d WARN)' % ('FAIL' if fail else 'PASS', path, ships, fail, warn))
    return 1 if fail else 0


if __name__ == '__main__':
    rc = 0
    for p in sys.argv[1:]:
        rc |= check(p)
    sys.exit(rc)
