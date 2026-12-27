#!/usr/bin/env python3
"""check_onattack_weapon: check on-attack passive procs against the unit weapon type; artillery splash carriers need
explicit scripted debuff application (playtest: a Slow Poison passive on an artillery siege weapon never applied its
slow buff, although the shots damaged enemies).

  onattack_passive_artillery  FAIL: a custom unit carries an on-attack passive (Slow Poison Aspo/Apo2, Envenomed Spears
                              Aven, Cold Arrows Acwa, Searing Arrows AHfa, Black Arrow ANba, orb effects) and its
                              effective weapon type (ua1t, else the stock base's weapTp1) is artillery, artillery line or
                              artillery splash, unless war3map.j applies the debuff itself (UnitAddAbility/IssueTargetOrder
                              of a slow/poison ability, or a comment/script naming the passive).
Usage: check_onattack_weapon.py MAP.w3x [...]   Exit 1 on FAIL."""
import sys, os, re
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, '..', 'lib', 'wc3'))
from w3common import open_map
from check_start_food import objs
import stockunits as SU

ONATTACK = {'Aspo', 'Apo2', 'Aven', 'Acwa', 'AHfa', 'ANba', 'Afak', 'Afor', 'AIfb', 'AIlb', 'AIsb', 'AIob', 'AIpb', 'AIcb'}
ARTILLERY = re.compile(r'^artillery', re.I)


def stock_chain(uid, seen=None):
    """weapon type and abilities of a stock unit"""
    C = SU.load()
    return C['weap'].get(uid, {}).get('weapTp1', ''), C['abil'].get(uid, {}).get('abilList', '')


def check(path):
    m, names = open_map(path)
    if 'war3map.w3u' not in names:
        print('RESULT PASS: %s (no custom units, skipped)' % path)
        return 0
    U = objs(m.read('war3map.w3u'))
    j = m.read('war3map.j').decode('utf8', 'replace') if 'war3map.j' in names else ''
    fail = 0
    for uid, (base, mods) in U.items():
        abil = str(mods.get('uabi', ''))
        sw, sa = stock_chain(base)
        if not abil or abil == '_':
            abil = sa
        carried = sorted(set(re.findall(r'\w{4}', abil)) & ONATTACK)
        if not carried:
            continue
        wt = str(mods.get('ua1t', '') or '')
        if not wt or wt == '_':
            wt = sw
        if not ARTILLERY.match(wt):
            continue
        scripted = any(re.search(r"'%s'" % a, j) for a in carried) and re.search(r'UnitAddAbility|IssueTargetOrder|IssuePointOrder|UnitApplyTimedLife', j)
        if scripted:
            print('INFO %s carries %s on an artillery weapon, and the script references the passive (scripted debuff assumed, not verified in game)' % (uid, ','.join(carried)))
            continue
        print('FAIL onattack_passive_artillery: unit %s (base %s) has weapon type %s and on-attack passive %s, which does not proc through artillery splash; apply the debuff explicitly from the damage script or use a missile weapon type' % (uid, base, wt, ','.join(carried)))
        fail += 1
    print('RESULT %s: %s (%d FAIL)' % ('FAIL' if fail else 'PASS', path, fail))
    return 1 if fail else 0


if __name__ == '__main__':
    rc = 0
    for p in sys.argv[1:]:
        rc |= check(p)
    sys.exit(rc)
