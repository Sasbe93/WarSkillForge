#!/usr/bin/env python3
"""check_hero_identity: hero object data keeps class and identity separate (playtest: a stock-class hero showed the
character's proper name as both unit name and proper name, a duplicated identity line in the hero panel).

For every custom unit in war3map.w3u that is a hero (has upro, or its stock base has a hero ability list):
  hero_name_equals_proper  FAIL: effective unam equals effective upro (TRIGSTR resolved via war3map.wts), case-insensitive.
  stock_class_renamed      FAIL: the hero is based on a stock hero class and keeps that class's stock hero abilities
                           (effective uhab equals the base heroAbilList), but unam is overridden to something other than
                           the stock class name (e.g. Paladin). Only upro should carry the character name.
Stock class names and hero ability lists come from the installed stock data; without it the stock-class test is skipped
and an INFO line says so. Exemption: 'HERO_IDENTITY_OK <id> :: <reason>' in war3map.j or Design_Note*.md.
Usage: check_hero_identity.py MAP.w3x [...]   Exit 1 on FAIL."""
import sys, os, re, glob
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from w3common import open_map
from check_summon_food import objs


def stock():
    root = os.path.join(HERE, '..', '..')
    D = os.environ.get('WC3_STOCK_DATA', os.path.join(root, 'external', 'wc3data', 'warpack-stock-data-0.0.1', 'data'))
    f = os.path.join(D, 'units', 'unitabilities.slk')
    if not os.path.isfile(f):
        return None, D
    import check_custom_race_inheritance as CI
    ab = CI._slk(f)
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
    out = {}
    for k, v in ab.items():
        h = CI._clean(v.get('heroAbilList'))
        out[k] = (names.get(k, ''), h)
    return out, D


def wts_strings(d):
    out = {}
    if d:
        for m in re.finditer(r'STRING\s+(\d+)\s*(?://[^\n]*)?\s*\{(.*?)\}', d.decode('utf8', 'replace'), re.S):
            out[int(m.group(1))] = m.group(2).strip()
    return out


def resolve(v, wts):
    v = str(v or '').strip()
    m = re.match(r'TRIGSTR_(\d+)', v)
    if m:
        v = wts.get(int(m.group(1)), '')
    return re.sub(r'\|c[0-9a-fA-F]{8}|\|r', '', v).strip()


def norm_list(s):
    return sorted(x.strip() for x in str(s or '').split(',') if x.strip() and x.strip() != '_')


def check(path):
    m, names = open_map(path)
    if 'war3map.w3u' not in names:
        print('RESULT PASS: %s (no war3map.w3u)' % path); return 0
    w3u = objs(m.read('war3map.w3u'), False)
    wts = wts_strings(m.read('war3map.wts') if 'war3map.wts' in names else b'')
    jn = 'war3map.j' if 'war3map.j' in names else 'scripts\\war3map.j'
    doc = (m.read(jn) or b'').decode('utf8', 'replace')
    doc += ' '.join(open(x, encoding='utf8', errors='replace').read() for x in glob.glob(os.path.join(os.path.dirname(os.path.abspath(path)), 'Design_Note*.md')))
    SU, D = stock()
    print('INFO check_hero_identity: stock hero classes from %s' % ('stock data ' + os.path.normpath(D) if SU is not None else 'nothing (stock data not installed; stock-class test skipped)'))
    fail = 0
    heroes = 0
    for uid, (base, md) in sorted(w3u.items()):
        bname, bhab = (SU or {}).get(base, ('', ''))
        if 'upro' not in md and not bhab:
            continue
        heroes += 1
        if ('HERO_IDENTITY_OK ' + uid) in doc:
            continue
        unam = resolve(md.get('unam'), wts) if 'unam' in md else bname
        upro = resolve(md.get('upro'), wts) if 'upro' in md else ''
        if unam and upro and unam.lower() == upro.lower():
            print('FAIL hero_name_equals_proper: %s: unam and upro are both %r; unam is the class/role, upro the character name' % (uid, unam))
            fail += 1
        if SU is not None and bhab and 'unam' in md and unam and bname and unam.lower() != bname.lower():
            uhab = md.get('uhab')
            if uhab is None or norm_list(uhab) == norm_list(bhab):
                print('FAIL stock_class_renamed: %s base %s: stock class hero keeps the stock hero abilities but unam is %r instead of the stock class name %r; keep the class name in unam and set only upro' % (uid, base, unam, bname))
                fail += 1
    print('RESULT %s: %s (%d hero(es), %d FAIL)' % ('FAIL' if fail else 'PASS', path, heroes, fail))
    return 1 if fail else 0


if __name__ == '__main__':
    rc = 0
    for p in sys.argv[1:]:
        rc |= check(p)
    sys.exit(rc)
