#!/usr/bin/env python3
"""check_dummy_casters: a dummy caster must be verified able to cast: ability exists, mana pool covers cost (prefer a
0-mana helper), targets include the victim (playtest: a stock summoned caster dummy with 0 mana was ordered to cast
stock Slow, the order failed silently and no debuff appeared; a silence helper used a nonexistent stock ability id).

Dummy casters are unit types created by script (CreateUnit) that receive a spell order (IssueTargetOrder/IssuePointOrder/
IssueImmediateOrder with a spell order string) or get a spell ability added (UnitAddAbility).
  dummy_ability_missing   FAIL: the script adds or orders an ability id that is neither stock nor defined in war3map.w3a.
  dummy_no_mana           FAIL: a spell ability the dummy carries or is ordered to cast costs more mana than the dummy
                          unit type's mana pool (custom umpm, else stock manaN).
  dummy_visible_stock     WARN: the dummy is a visible stock unit type (no Aloc locust ability).
  dummy_aloc_malformed    WARN: a custom Aloc helper has a visible model, collision or shadow, or attack damage.
Usage: check_dummy_casters.py MAP.w3x [...]   Exit 1 on FAIL."""
import sys, os, re, struct
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, '..', 'lib', 'wc3'))
from w3common import open_map
from check_start_food import objs
from check_icons import parse_w3a
import stockunits as SU

ORDER_ABIL = {'slow': 'Aslo', 'silence': 'ACsi', 'spellsteal': 'Aspb', 'innerfire': 'Ainf', 'cripple': 'Acri', 'faeriefire': 'Afae',
              'curse': 'Acrs', 'frostarmor': 'ACfa', 'bloodlust': 'Ablo', 'banish': 'Abns', 'soulburn': 'ANso', 'shadowstrike': 'AEsh',
              'entanglingroots': 'AEer', 'cyclone': 'Acyc', 'sleep': 'AUsl', 'doom': 'ANdo', 'frostnova': 'AHtb', 'thunderbolt': 'AHtb',
              'holybolt': 'AHhb', 'heal': 'Ahea', 'rejuvination': 'Arej', 'unholyfrenzy': 'Auhf', 'parasite': 'ANpa', 'charm': 'ANch'}
SPELL_ORDERS = set(ORDER_ABIL)


def num(x, d=0.0):
    try:
        return float(x)
    except (TypeError, ValueError):
        return d


def bodies(j):
    return [m.group(2) for m in re.finditer(r'^\s*function\s+(\w+)\b[^\n]*$(.*?)^\s*endfunction', j, re.M | re.S)]


def local_sets(created, j):
    """created types whose creating function (or a function using a global set from CreateUnit) also adds a spell
    ability or issues a spell order"""
    out = {}
    bs = bodies(j)
    glob = {}
    for b in bs:
        for v, t in re.findall(r"set\s+(\w+)\s*=\s*CreateUnit\w*\s*\([^,]+,\s*'(\w{4})'", b):
            glob.setdefault(v, set()).add(t)
    for b in bs:
        types = set(re.findall(r"CreateUnit\w*\s*\([^,]+,\s*'(\w{4})'", b))
        for v, ts in glob.items():
            if re.search(r'\b' + v + r'\b', b):
                types |= ts
        if not types:
            continue
        added = set(re.findall(r"UnitAddAbility\w*\s*\([^,]+,\s*'(\w{4})'", b))
        orders = {o.lower() for o in re.findall(r'Issue(?:Target|Point|Immediate)Order\w*\s*\([^,]+,\s*"(\w+)"', b)}
        for t in types:
            a, o = out.setdefault(t, (set(), set()))
            a |= added
            o |= orders
    return out


def check(path):
    m, names = open_map(path)
    j = m.read('war3map.j').decode('utf8', 'replace') if 'war3map.j' in names else ''
    U = objs(m.read('war3map.w3u')) if 'war3map.w3u' in names else {}
    A = {new: (orig, mods) for orig, new, mods in parse_w3a(m.read('war3map.w3a'))} if 'war3map.w3a' in names else {}
    C = SU.load()
    stock_abil = set(SU.slk('abilitydata.slk'))
    created = set(re.findall(r"CreateUnit\w*\s*\([^,]+,\s*'(\w{4})'", j))
    added = set(re.findall(r"UnitAddAbility\w*\s*\([^,]+,\s*'(\w{4})'", j))
    orders = {o.lower() for o in re.findall(r'Issue(?:Target|Point|Immediate)Order\w*\s*\([^,]+,\s*"(\w+)"', j)}
    ordered_abils = {ORDER_ABIL[o] for o in orders if o in ORDER_ABIL}
    fail = warn = 0
    if not created:
        print('RESULT PASS: %s (no script-created units, skipped)' % path)
        return 0
    for a in sorted(added):
        if a not in stock_abil and a not in A:
            print('FAIL dummy_ability_missing: script adds ability %s, which is neither a stock ability nor defined in war3map.w3a' % a)
            fail += 1

    def mana_pool(uid):
        if uid in U:
            base, mods = U[uid]
            if 'umpm' in mods:
                return num(mods['umpm'])
            uid = base
        return num(C['bal'].get(uid, {}).get('manaN'))

    def abilities_of(uid):
        out = set()
        base = uid
        if uid in U:
            base, mods = U[uid]
            for k in ('uabi', 'uhab'):
                if k in mods and mods[k] != '_':
                    out |= set(re.findall(r'\w{4}', str(mods[k])))
        if not out:
            ab = C['abil'].get(base, {})
            out |= set(re.findall(r'\w{4}', str(ab.get('abilList', '')) + ',' + str(ab.get('heroAbilList', ''))))
        return out, base

    def cost(a):
        if a in A:
            base, mods = A[a]
            if 'amcs' in mods:
                return num(mods['amcs'])
            a = base
        return num(SU.slk('abilitydata.slk').get(a, {}).get('Cost1'))

    local = local_sets(created, j)
    for uid in sorted(created):
        if uid not in local:
            continue
        added = local[uid][0]
        ordered_abils = {ORDER_ABIL[o] for o in local[uid][1] if o in ORDER_ABIL}
        abils, base = abilities_of(uid)
        helper = uid in U or 'Aloc' in abils or mana_pool(uid) == 0
        spells = set(abils & added)
        if helper and (added or ordered_abils):
            spells |= {a for a in added if a in stock_abil or a in A} | ordered_abils
        spells = {s for s in spells if s in stock_abil or s in A}
        if not spells:
            continue
        pool = mana_pool(uid)
        for s in sorted(spells):
            c = cost(s)
            if c > pool:
                print('FAIL dummy_no_mana: script-created caster %s has mana pool %g but ability %s costs %g mana; the order fails silently. Use a custom helper with a real mana pool and a 0-mana helper ability' % (uid, pool, s, c))
                fail += 1
        if uid not in U and 'Aloc' not in abils:
            print('WARN dummy_visible_stock: script-created caster %s is a visible stock unit type (no Aloc)' % uid)
            warn += 1
        if uid in U and 'Aloc' in abils:
            base_, mods = U[uid]
            bad = []
            if num(mods.get('ucol', 0)) > 0: bad.append('collision')
            if str(mods.get('ushu', '')).strip() not in ('', '_'): bad.append('shadow')
            if num(mods.get('ua1b', 0)) > 0: bad.append('attack damage')
            if bad:
                print('WARN dummy_aloc_malformed: custom Aloc helper %s has %s' % (uid, ', '.join(bad)))
                warn += 1
    print('RESULT %s: %s (%d FAIL, %d WARN)' % ('FAIL' if fail else 'PASS', path, fail, warn))
    return 1 if fail else 0


if __name__ == '__main__':
    rc = 0
    for p in sys.argv[1:]:
        rc |= check(p)
    sys.exit(rc)
