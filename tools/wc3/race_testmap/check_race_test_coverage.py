#!/usr/bin/env python3
"""WC3-RACE-TEST-COVERAGE: list every custom unit, building and ability without a race test.

  python3 tools/wc3/race_testmap/check_race_test_coverage.py --race RACE.json --pack PACKDIR [--hints HINTS.json]

gen_testmap.py runs the same gate on its final test plan before writing the map. The inventory is the custom table of
the pack's war3map.w3u (units, heroes, buildings) and war3map.w3a (abilities), plus the units in the race JSON.
A unit or building is covered when a planned test selects, creates or uses it as the tested caster, or trains or builds it.
An ability is covered when a planned test casts it or measures its passive effect; learning a hero skill alone does not count.
A hints "extra" test may declare additional measured objects with "covers": ["id", ...].
Exemptions go in the hints JSON as "coverage_allowlist": {"id": "specific reason"}.
Skipped tests never count. Exit 1 on missing coverage. Static only; the in-game run proves the behaviour.
"""
import argparse, json, os, struct, sys

HERE = os.path.dirname(os.path.abspath(__file__))


def custom_ids(data, levels):
    """Ids in the second (custom) table of a WC3 object data file."""
    p = 4
    ver = struct.unpack_from('<i', data, 0)[0]
    out = []
    for tab in range(2):
        n = struct.unpack_from('<i', data, p)[0]; p += 4
        for _ in range(n):
            old = data[p:p+4].decode('latin1'); new = data[p+4:p+8].decode('latin1'); p += 8
            if ver >= 3:
                p += 4
            k = struct.unpack_from('<i', data, p)[0]; p += 4
            for _ in range(k):
                typ = struct.unpack_from('<i', data, p+4)[0]; p += 8
                if levels:
                    p += 8
                if typ == 3:
                    p = data.index(b'\0', p) + 1
                else:
                    p += 4
                p += 4
            if tab == 1 and new != '\0\0\0\0':
                out.append(new)
        if p > len(data):
            raise ValueError('truncated object data')
    return out


def inventory(race, pack):
    units, abilities = [], []
    for fn, levels, dest in (('war3map.w3u', False, units), ('war3map.w3a', True, abilities)):
        with open(os.path.join(pack, fn), 'rb') as f:
            dest.extend(custom_ids(f.read(), levels))
    for u in race.get('units', []):
        if u.get('id') and u['id'] not in units:
            units.append(u['id'])
    return {'unit/building': sorted(set(units)), 'ability': sorted(set(abilities))}


def coverage(inv, tests, hints=None):
    hints = hints or {}
    allowed = hints.get('coverage_allowlist', {})
    units, abilities = set(), set()
    explicit = set()
    for t in tests:
        if t.get('skip') or hints.get('skip_' + str(t.get('label'))):
            continue
        mode = t.get('mode')
        if t.get('caster'):
            units.add(str(t['caster']))
        ab = [x.strip() for x in str(t.get('abil') or '').split(',') if x.strip()]
        if mode in ('TRAIN', 'BUILD', 'CSEL'):
            units.update(ab)
        elif mode not in ('LEARN', 'SELECT', 'RESEARCH'):
            abilities.update(ab)
        covers = t.get('covers', [])
        if isinstance(covers, str):
            covers = [covers]
        explicit.update(str(x) for x in covers)
    lines, missing = [], []
    known = set()
    if not isinstance(allowed, dict):
        return False, ['FAIL coverage_allowlist must map object ids to reasons']
    bad = False
    for cat, ids in inv.items():
        for i in ids:
            known.add(i)
            covered = i in explicit or i in (units if cat == 'unit/building' else abilities)
            if covered:
                continue
            reason = allowed.get(i)
            if isinstance(reason, str) and reason.strip() and reason.strip().lower() not in ('todo', 'tbd', 'none', 'n/a', '-') and any(c.isalpha() for c in reason):
                lines.append('ALLOWLIST %s %s :: %s' % (cat, i, reason.strip()))
            elif i in allowed:
                bad = True
                lines.append('FAIL coverage_allowlist %s has no specific reason' % i)
            else:
                missing.append((cat, i))
    for cat, i in missing:
        lines.append('FAIL untested %s: %s' % (cat, i))
    for i in sorted(set(allowed) - known):
        bad = True
        lines.append('FAIL coverage_allowlist %s names no inventoried object' % i)
    total = sum(len(v) for v in inv.values())
    ok = not missing and not bad
    lines.append('%s race test coverage: %d objects, %d untested (static; verify the results in game)' % ('PASS' if ok else 'FAIL', total, len(missing)))
    return ok, lines


def gate(race, pack, tests, hints=None):
    try:
        ok, lines = coverage(inventory(race, pack), tests, hints)
    except (OSError, ValueError, struct.error) as e:
        raise SystemExit('FAIL race test coverage: cannot read object data: %s' % e)
    for line in lines:
        print(line)
    if not ok:
        raise SystemExit('race test coverage failed: add tests for the listed object ids or record a specific reason in hints coverage_allowlist')


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--race', required=True)
    ap.add_argument('--pack', required=True)
    ap.add_argument('--hints', default='')
    a = ap.parse_args()
    sys.path.insert(0, HERE)
    import objread, plan
    with open(a.race) as f:
        race = json.load(f)
    hints = {}
    if a.hints:
        with open(a.hints) as f:
            hints = json.load(f)
    try:
        A = objread.read(os.path.join(a.pack, 'war3map.w3a'), True)
        U = objread.read(os.path.join(a.pack, 'war3map.w3u'), False)
    except (OSError, ValueError, struct.error) as e:
        print('FAIL race test coverage: cannot read object data: %s' % e)
        return 1
    tests = [t for t in plan.build(race, A, U, None, hints) if not hints.get('skip_' + t['label'])]
    gate(race, a.pack, tests, hints)
    return 0


if __name__ == '__main__':
    sys.exit(main())
