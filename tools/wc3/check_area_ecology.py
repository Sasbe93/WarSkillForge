#!/usr/bin/env python3
"""check_area_ecology: before placement, declare each area's Warcraft region, ecology, faction history and visual palette;
every creep camp and doodad cluster needs a habitat or story reason (playtest: areas looked generic, camps and clusters
without a reason).

Applies to maps that have a Design Note and preplaced units or doodads.
  area_ecology_missing   WARN: the Design Note has no 'AREA_ECOLOGY: <area>: region ..., ecology ..., faction ..., palette ...'
                         line.
  area_ecology_incomplete WARN: an AREA_ECOLOGY line does not name region, ecology, faction and palette.
  camp_reason_missing    WARN: preplaced neutral hostile creeps exist but no 'CAMP_REASON: <camp>: <habitat or story reason>'
                         line exists.
Usage: check_area_ecology.py MAP.w3x [...]   Exit 0 (warnings only)."""
import sys, os, re, glob
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from w3common import open_map
import w3parse

FIELDS = ('region', 'ecology', 'faction', 'palette')


def check(path):
    d = os.path.dirname(os.path.abspath(path))
    notes = glob.glob(os.path.join(d, 'Design_Note*.md'))
    warn = 0
    if not notes:
        print('RESULT PASS: %s (no Design Note, skipped)' % path)
        return 0
    doc = '\n'.join(open(x, encoding='utf8', errors='replace').read() for x in notes)
    m, names = open_map(path)
    U = w3parse.units(m.read('war3mapUnits.doo')) if 'war3mapUnits.doo' in names else []
    D = w3parse.doo(m.read('war3map.doo')) if 'war3map.doo' in names else []
    if not U and not D:
        print('RESULT PASS: %s (nothing preplaced, skipped)' % path)
        return 0
    lines = re.findall(r'AREA_ECOLOGY\s*:\s*(.+)', doc)
    if not lines:
        print('WARN area_ecology_missing: Design Note has no AREA_ECOLOGY line declaring region, ecology, faction history and visual palette per area')
        warn += 1
    for ln in lines:
        miss = [f for f in FIELDS if f not in ln.lower()]
        if miss:
            print('WARN area_ecology_incomplete: AREA_ECOLOGY line does not name %s: %s' % (', '.join(miss), ln.strip()[:80]))
            warn += 1
    creeps = [u for u in U if u.get('o') == 12 and u['id'] != 'sloc']
    if not [u for u in U if u['id'] != 'sloc'] and not D:
        print('RESULT PASS: %s (nothing preplaced, skipped)' % path)
        return 0
    if creeps and not re.search(r'CAMP_REASON\s*:', doc):
        print('WARN camp_reason_missing: %d preplaced neutral creep(s) but no CAMP_REASON line giving a habitat or story reason per camp' % len(creeps))
        warn += 1
    print('RESULT PASS: %s (%d WARN)' % (path, warn))
    return 0


if __name__ == '__main__':
    rc = 0
    for p in sys.argv[1:]:
        rc |= check(p)
    sys.exit(rc)
