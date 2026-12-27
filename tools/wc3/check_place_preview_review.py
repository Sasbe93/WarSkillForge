#!/usr/bin/env python3
"""check_place_preview_review: before delivery, compare screenshots, preview and minimap against the intended town,
ford and bases (playtest: town, ford and enemy bases did not read as intended places; preview showed river/rock dominance
and bases as dots).

Applies to maps with preplaced town halls, start locations or gold mines.
  place_preview_review_missing  WARN: the Design Note lacks 'PLACE_PREVIEW_REVIEW: <what the preview/minimap/screenshots show
                                for the town, ford and each base>' (at least 12 words).
  place_preview_review_unreadable WARN: the review itself says a place is not readable / unreadable / not recognisable.
Static check of the recorded review only; it does not look at the images.
Usage: check_place_preview_review.py MAP.w3x [...]   Exit 0 (warnings only)."""
import sys, os, re, glob
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from w3common import open_map
import w3parse
import check_base_trees as BT

BAD = re.compile(r'\b(not readable|unreadable|not recognis\w*|not recogniz\w*|does not read|don\'t read|illegible)\b', re.I)


def check(path):
    m, names = open_map(path)
    U = w3parse.units(m.read('war3mapUnits.doo')) if 'war3mapUnits.doo' in names else []
    bases = [u for u in U if u['id'] in BT.HALLS or u['id'] in ('sloc', 'ngol')]
    warn = 0
    if bases:
        d = os.path.dirname(os.path.abspath(path))
        doc = '\n'.join(open(x, encoding='utf8', errors='replace').read() for x in glob.glob(os.path.join(d, 'Design_Note*.md')))
        r = re.search(r'PLACE_PREVIEW_REVIEW\s*:\s*(.+)', doc)
        if not r or len(r.group(1).split()) < 12:
            print('WARN place_preview_review_missing: base mission without a PLACE_PREVIEW_REVIEW line (at least 12 words) comparing preview, minimap and screenshots with the intended town, ford and bases')
            warn += 1
        elif BAD.search(r.group(1)):
            print('WARN place_preview_review_unreadable: PLACE_PREVIEW_REVIEW reports a place that does not read as intended: %s' % BAD.search(r.group(1)).group(1))
            warn += 1
    print('RESULT PASS: %s (%d base(s), %d WARN)' % (path, len(bases), warn))
    return 0


if __name__ == '__main__':
    rc = 0
    for p in sys.argv[1:]:
        rc |= check(p)
    sys.exit(rc)
