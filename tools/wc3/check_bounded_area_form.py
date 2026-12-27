#!/usr/bin/env python3
"""check_bounded_area_form: bounded areas that work use a proven form, not camera-bounded discs
(research: well-rated bounded-area maps use real submaps with portal/fade/loading transitions, architecture such as walls,
doors and corridors, or one arena per minigame; camera bounds alone are not a boundary).

Applies to maps with separated bounded areas: per-area SetCameraBounds (more than one call, or a call outside main/config),
or a design note / map name that says level-based, bounded area, separated areas or discs.
The Design_Note*.md next to the map must declare the form:
  BOUNDED_AREA_FORM: submaps | architecture | arenas   (with a short explanation)
  BOUNDED_AREA_FORM: camera bounds   -> FAIL (camera bounds alone are not a boundary)
  bounded_form_missing  FAIL: no BOUNDED_AREA_FORM declaration.
  bounded_form_camera   FAIL: the declared form relies on camera bounds alone.
  bounded_form_unknown  FAIL: the declared form is none of submaps, architecture, arenas.
Exemption: 'BOUNDED_AREA_FORM_OK :: <reason>'.
Usage: check_bounded_area_form.py MAP.w3x|war3map.j [...]   Exit 1 on FAIL."""
import sys, os, re, glob
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

BOUNDED = re.compile(r'\blevel[- _](?:based|map|areas?)(?![a-z])|\bbounded[- _]areas?\b|\bseparated[- _]areas?\b|\bdiscs?\b', re.I)
FORMS = ('submap', 'architecture', 'arena')


def read_script(path):
    if path.endswith(('.w3x', '.w3m')):
        from w3common import open_map
        m, names = open_map(path)
        jn = 'war3map.j' if 'war3map.j' in names else 'scripts\\war3map.j'
        return (m.read(jn) or b'').decode('utf8', 'replace')
    return open(path, encoding='utf8', errors='replace').read()


def per_area_bounds(j):
    calls = []
    for m in re.finditer(r'\bcall\s+SetCameraBounds\s*\(', j):
        before = j[:m.start()]
        fn = re.findall(r'^\s*function\s+(\w+)\s+takes', before, re.M)
        calls.append(fn[-1] if fn else '?')
    return len(calls) > 1 or any(c not in ('main', 'config') for c in calls)


def check(path):
    j = read_script(path)
    d = os.path.dirname(os.path.abspath(path))
    doc = '\n'.join(open(x, encoding='utf8', errors='replace').read() for x in glob.glob(os.path.join(d, 'Design_Note*.md')))
    if 'BOUNDED_AREA_FORM_OK' in doc + j:
        print('RESULT PASS: %s (BOUNDED_AREA_FORM_OK exemption)' % path); return 0
    if not (per_area_bounds(j) or BOUNDED.search(doc + ' ' + os.path.basename(path))):
        print('RESULT PASS: %s (no separated bounded areas, skipped)' % path); return 0
    fail = 0
    m = re.search(r'BOUNDED_AREA_FORM\s*:\s*(.+)', doc)
    if not m:
        print('FAIL bounded_form_missing: map with separated bounded areas does not declare BOUNDED_AREA_FORM: submaps | architecture | arenas in the Design Note')
        fail += 1
    else:
        form = m.group(1).strip().lower()
        if not any(f in form for f in FORMS):
            if 'camera' in form or 'bound' in form:
                print('FAIL bounded_form_camera: BOUNDED_AREA_FORM is %r; camera bounds alone are not a boundary, use submaps, architecture or arenas' % m.group(1).strip())
            else:
                print('FAIL bounded_form_unknown: BOUNDED_AREA_FORM is %r; use submaps, architecture or arenas' % m.group(1).strip())
            fail += 1
    print('RESULT %s: %s (%d FAIL)' % ('FAIL' if fail else 'PASS', path, fail))
    return 1 if fail else 0


if __name__ == '__main__':
    rc = 0
    for p in sys.argv[1:]:
        rc |= check(p)
    sys.exit(rc)
