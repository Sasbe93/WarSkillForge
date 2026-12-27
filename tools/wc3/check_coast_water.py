#!/usr/bin/env python3
"""check_coast_water: a coast place needs broad readable water, not token pools (playtest: harbor and lighthouse levels
did not read as coast because water was token pools hidden behind houses; the levels looked like similar green discs).

Applies to maps whose Design_Note*.md, war3map.j or map name names a coast place (coast, coastal, harbor, harbour, quay,
lighthouse, seaside, shore, island). Reads war3map.w3e:
  coast_water_share  FAIL: less than MIN_SHARE (10 %) of the playable tile points (outside the boundary area) carry water.
  coast_water_body   FAIL: no single connected water body covers at least MIN_BODY (5 %) of the playable tile points
                     (many small pools do not read as a sea).
Exemption: 'COAST_WATER_OK <reason>' in the Design Note or war3map.j. Maps that are not coast places are skipped (PASS).
Usage: check_coast_water.py MAP.w3x [...]   Exit 1 on FAIL."""
import sys, os, re, glob
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from w3common import open_map, w3e_grid
import numpy as np
from scipy import ndimage as nd

COAST = re.compile(r'\b(coast|coastal|coastline|harbou?r|quay|lighthouse|seaside|shore|island)\b', re.I)
MIN_SHARE = 0.10
MIN_BODY = 0.05


def check(path):
    m, names = open_map(path)
    jn = 'war3map.j' if 'war3map.j' in names else 'scripts\\war3map.j'
    doc = (m.read(jn) or b'').decode('utf8', 'replace')
    doc += ' '.join(open(x, encoding='utf8', errors='replace').read() for x in glob.glob(os.path.join(os.path.dirname(os.path.abspath(path)), 'Design_Note*.md')))
    if not COAST.search(doc + ' ' + os.path.basename(path)):
        print('RESULT PASS: %s (not a coast place, skipped)' % path); return 0
    if 'COAST_WATER_OK' in doc:
        print('RESULT PASS: %s (COAST_WATER_OK exemption)' % path); return 0
    if 'war3map.w3e' not in names:
        print('RESULT PASS: %s (no terrain)' % path); return 0
    g = w3e_grid(m.read('war3map.w3e'))
    play = ~g['boundary']
    n = int(play.sum()) or 1
    water = g['water'] & play
    share = float(water.sum()) / n
    lab, k = nd.label(water)
    sizes = nd.sum(water, lab, range(1, k + 1)) if k else []
    biggest = float(max(sizes)) / n if k else 0.0
    fail = 0
    if share < MIN_SHARE:
        print('FAIL coast_water_share: coast place with only %.1f %% water (%d of %d playable tile points, %d water bodies); a coast needs broad readable water at the quay and landmark, not token pools' % (share * 100, int(water.sum()), n, k))
        fail += 1
    if biggest < MIN_BODY:
        print('FAIL coast_water_body: largest water body covers only %.1f %% of the playable tile points (%d bodies); token pools do not read as a sea' % (biggest * 100, k))
        fail += 1
    print('RESULT %s: %s (water %.1f %%, largest body %.1f %%)' % ('FAIL' if fail else 'PASS', path, share * 100, biggest * 100))
    return 1 if fail else 0


if __name__ == '__main__':
    rc = 0
    for p in sys.argv[1:]:
        rc |= check(p)
    sys.exit(rc)
