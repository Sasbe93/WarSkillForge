#!/usr/bin/env python3
"""check_level_camera_bounds: per-level camera bounds must give a usable bounded area (playtest: level maps with
camera-bound discs were unplayable; SetCameraBounds limits the camera TARGET, not the visible frustum).

Applies to maps whose script calls SetCameraBounds with literal coordinates at least once outside the map init
(per-area bounds), or that call it more than once. For every literal SetCameraBounds(x1, y1, x2, y2, x3, y3, x4, y4):
  bounds_area_small    FAIL: the bounds rectangle is not well over 8x4 tiles (needs width > 8 tiles and height > 4 tiles,
                       1 tile = 128), so the camera cannot move usefully inside it.
  bounds_margin_twice  FAIL: the rectangle leaves more than the native margin to the map edge on a side where the area is
                       meant to reach the playable edge is not checked; instead FAIL when a call adds the native margins
                       (512 left/right, 256 bottom/top) on top of coordinates that already are camera bounds, i.e. an argument
                       expression containing '+ 512' / '- 512' / '+ 256' / '- 256' next to GetCameraBound or a bounds variable.
  bounds_buffer        FAIL: less than BUFFER (512) units of map terrain beyond the bounds rectangle on a side that is not the
                       map edge margin, so the frustum shows the black void or a neighbour without buffer scenery.
  bounds_no_centre     FAIL: a per-area SetCameraBounds that is not followed (in the same function) by a camera centre
                       (SetCameraPosition / PanCameraTo / SetCameraTargetController / CameraSetupApply).
  bounds_minimap       FAIL: per-area bounds without MINIMAP_DISABLED / MINIMAP_CUSTOM / MINIMAP_PER_AREA declared.
Non-literal bounds are reported as INFO. Exemption: 'LEVEL_BOUNDS_OK <reason>' in war3map.j or Design_Note*.md.
Usage: check_level_camera_bounds.py MAP.w3x [...]   Exit 1 on FAIL."""
import sys, os, re, glob
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from w3common import open_map, w3e_grid

TILE = 128.0
BUFFER = 512.0
NUM = r'[-+]?(?:\d+\.?\d*|\.\d+)'
CENTRE = re.compile(r'\b(SetCameraPosition|PanCameraTo|PanCameraToTimed|SetCameraTargetController|CameraSetupApply|SetCameraQuickPosition)\w*\s*\(')


def split_args(s):
    out, depth, cur = [], 0, ''
    for ch in s:
        if ch == '(':
            depth += 1
        elif ch == ')':
            depth -= 1
        if ch == ',' and depth == 0:
            out.append(cur.strip()); cur = ''
        else:
            cur += ch
    out.append(cur.strip())
    return out


def call_args(src, start):
    depth, i = 0, start
    while i < len(src):
        if src[i] == '(':
            depth += 1
        elif src[i] == ')':
            depth -= 1
            if depth == 0:
                return src[start + 1:i], i
        i += 1
    return '', len(src)


def functions(src):
    return [(m.group(1), m.start(2), m.end(2)) for m in re.finditer(r'^\s*function\s+(\w+)\s+takes\b.*?\n(.*?)\n\s*endfunction', src, re.S | re.M)]


def check(path):
    m, names = open_map(path)
    jn = 'war3map.j' if 'war3map.j' in names else 'scripts\\war3map.j'
    j = (m.read(jn) or b'').decode('utf8', 'replace')
    doc = ' '.join(open(x, encoding='utf8', errors='replace').read() for x in glob.glob(os.path.join(os.path.dirname(os.path.abspath(path)), 'Design_Note*.md')))
    calls = []
    for fm in re.finditer(r'\bcall\s+SetCameraBounds\s*\(', j):
        a, end = call_args(j, fm.end() - 1)
        fn = next((f for f, s, e in functions(j) if s <= fm.start() <= e), '?')
        calls.append((fn, split_args(a), fm.start(), end))
    per_area = [c for c in calls if c[0] not in ('main', 'config')] 
    if not calls or (not per_area and len(calls) <= 1):
        print('RESULT PASS: %s (no per-area camera bounds)' % path); return 0
    if 'LEVEL_BOUNDS_OK' in j + doc:
        print('RESULT PASS: %s (LEVEL_BOUNDS_OK exemption)' % path); return 0
    g = w3e_grid(m.read('war3map.w3e')) if 'war3map.w3e' in names else None
    fail = 0
    for fn, args, pos, end in calls:
        if fn in ('main', 'config') and len(calls) <= 1:
            continue
        if len(args) != 8 or not all(re.fullmatch(NUM, a) for a in args):
            if any(re.search(r'[+-]\s*(512|256)(\.0*)?\b', a) for a in args):
                print('FAIL bounds_margin_twice: SetCameraBounds in %s adds a 512/256 margin in its arguments (%s); the engine already applies the native margins 512 left/right and 256 bottom/top once' % (fn, ', '.join(args)))
                fail += 1
            else:
                print('INFO SetCameraBounds in %s has non-literal arguments, not measured: %s' % (fn, ', '.join(args)))
            continue
        v = [float(a) for a in args]
        xs, ys = v[0::2], v[1::2]
        x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
        w, h = (x1 - x0) / TILE, (y1 - y0) / TILE
        if not (w > 8.0 and h > 4.0):
            print('FAIL bounds_area_small: SetCameraBounds in %s spans %.1f x %.1f tiles; a bounded area must be well over 8x4 tiles' % (fn, w, h))
            fail += 1
        if g is not None:
            mx0, my0 = g['ox'], g['oy']
            mx1, my1 = g['ox'] + (g['VW'] - 1) * TILE, g['oy'] + (g['VH'] - 1) * TILE
            gaps = {'left': x0 - mx0, 'right': mx1 - x1, 'bottom': y0 - my0, 'top': my1 - y1}
            for side, gap in gaps.items():
                native = 512.0 if side in ('left', 'right') else 256.0
                # a side at the map edge keeps only the map margin; otherwise require buffer terrain beyond the bounds
                if gap < BUFFER:
                    print('FAIL bounds_buffer: SetCameraBounds in %s has only %.0f units of map beyond its %s side; the frustum sees past the target bounds, so buffer scenery is needed beyond the rectangle' % (fn, gap, side))
                    fail += 1
        if fn not in ('main', 'config'):
            body_after = j[end:]
            fend = next((e for f, s, e in functions(j) if s <= pos <= e), len(j))
            if not CENTRE.search(j[end:fend]):
                print('FAIL bounds_no_centre: SetCameraBounds in %s is not followed by centring the camera in the new area' % fn)
                fail += 1
    # honest minimap: with per-area bounds the minimap still shows the whole map, so neighbouring areas show there
    if per_area and not re.search(r'MINIMAP_(?:PER_AREA|DISABLED|CUSTOM)\b', j + ' ' + doc) and not os.path.isfile(
            os.path.join(os.path.dirname(os.path.abspath(path)), 'war3mapMap.blp.per_area')):
        print('FAIL bounds_minimap: per-area camera bounds but no honest minimap declared (MINIMAP_DISABLED, MINIMAP_CUSTOM or MINIMAP_PER_AREA in the script or Design Note); the minimap otherwise shows neighbouring areas')
        fail += 1
    print('RESULT %s: %s (%d SetCameraBounds call(s), %d FAIL)' % ('FAIL' if fail else 'PASS', path, len(calls), fail))
    return 1 if fail else 0


if __name__ == '__main__':
    rc = 0
    for p in sys.argv[1:]:
        rc |= check(p)
    sys.exit(rc)
