#!/usr/bin/env python3
"""check_fence_budget: fences dress declared enclosures; they do not mark map boundaries or paths.

Blocking for campaign and mission maps (the default). Groups the stock fence doodads VOfl, VOal, VOfs, VOas, NOfl and
NOal, and custom objects derived from or showing fences, into runs. Budgets per map and per playable map quarter are
calibrated on official campaign maps. Over budget, only runs declared as enclosures in the Design Note are discounted.
Ranked maps get warnings instead of failures; ranked maps and custom town maps may declare a town theme.

Design Note lines:
  FENCE_ENCLOSURE: area=x1,y1,x2,y2 :: owner=<who owns or keeps it> :: purpose=<what it encloses> :: opening=x,y <entrance>
  FENCE_THEME: town :: <concrete description of the town and its fenced properties>

Rule: docs/rules/wc3-fences.md
Usage: check_fence_budget.py MAP.w3x [--note Design_Note.md] [--ranked | --mission]
Exit 1 on FAIL, 2 on usage error.
"""
import argparse, glob, math, os, re, struct, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
sys.path[:0] = [HERE, os.path.join(ROOT, 'tools', 'lib', 'wc3'), os.path.join(ROOT, 'data', 'wc3', 'tech')]
from mpqread import MPQ
from check_doodads_present import Reader, parse_doo
from check_tech_wc3 import parse_obj

# id -> (native long axis in degrees, length in world units at scale 1), as in check_doodad_lines.py
FENCES = {
    'VOfl': (90.0, 252.0), 'NOfl': (90.0, 223.0), 'VOal': (135.0, 269.0),
    'NOal': (45.0, 223.0), 'VOfs': (90.0, 128.0), 'VOas': (135.0, 134.0),
}
# Highest use among the measured official campaign maps: Human05, 128 x 96 playable tiles,
# 34 fences / 9587 wu; its busiest quarter has 13 fences / 4196 wu.
REFERENCE_TILES = 128 * 96
MAP_FENCES = 34
QUARTER_FENCES = 13
MAP_LENGTH = 9600.0
QUARTER_LENGTH = 4200.0
FLOOR_MAP_FENCES = 12
FLOOR_QUARTER_FENCES = 8

# Largest measured ranked town map: MesonDeLaTaberna.
TOWN_MAP_FENCES = 451
TOWN_QUARTER_FENCES = 141
TOWN_MAP_LENGTH = 82500.0
TOWN_QUARTER_LENGTH = 24700.0

RANKED_FORMS = {'ranked', 'melee', 'competitive'}
NUM = r'[-+]?(?:\d+(?:\.\d*)?|\.\d+)'
PLACEHOLDER = re.compile(
    r'<[^>]*>|\b(?:TODO|TBD|FIXME|XXX|lorem|placeholder|unknown)\b|^\s*(?:none|no|n/?a|nothing|-+|\?+)\s*$', re.I)
BOUNDARY_PURPOSE = re.compile(
    r'\b(?:map|world|playable[- ]area)(?:\'s)?\s+(?:edge|edges|boundary|boundaries|border|borders|perimeter)\b'
    r'|\b(?:mark|marks|marking|line|lines|lining|guide|guides|guiding|outline|outlining|border|bordering|show|showing)'
    r'\s+(?:the\s+|a\s+|all\s+)?(?:paths?|roads?|routes?|boundaries|borders?|edges?)\b', re.I)
FENCE_WORD = re.compile(r'fence', re.I)


def budgets(area_tiles, town=False):
    """Count and length budgets for the map and for each quarter. Smaller maps get proportionally smaller budgets."""
    if town:
        return dict(map_count=TOWN_MAP_FENCES, quarter_count=TOWN_QUARTER_FENCES,
                    map_length=TOWN_MAP_LENGTH, quarter_length=TOWN_QUARTER_LENGTH)
    ratio = min(1.0, area_tiles / float(REFERENCE_TILES))

    def scaled(value, floor):
        return max(min(value, floor), math.ceil(value * ratio - 1e-9))
    return dict(map_count=scaled(MAP_FENCES, FLOOR_MAP_FENCES),
                quarter_count=scaled(QUARTER_FENCES, FLOOR_QUARTER_FENCES),
                map_length=float(scaled(MAP_LENGTH, FLOOR_MAP_FENCES * 300)),
                quarter_length=float(scaled(QUARTER_LENGTH, FLOOR_QUARTER_FENCES * 300)))


def find_note(path, explicit=None):
    if explicit:
        if not os.path.isfile(explicit):
            raise ValueError('design note not found: %s' % explicit)
        return explicit
    d = os.path.dirname(os.path.abspath(path))
    base = os.path.splitext(os.path.basename(path))[0]
    c = sorted(f for f in set(glob.glob(os.path.join(d, 'Design_Note*.md')) +
                              glob.glob(os.path.join(d, glob.escape(base) + '*Design_Note*.md')))
               if 'SECRET' not in os.path.basename(f).upper())
    best = [x for x in c if base.lower() in os.path.basename(x).lower()] or c
    return best[0] if best else None


def fence_types(m):
    """Stock fences plus custom doodads/destructibles that copy or display a fence."""
    types = dict(FENCES)
    objects = []
    for ext in ('war3map.w3d', 'war3map.w3b', 'war3mapSkin.w3d', 'war3mapSkin.w3b'):
        b = m.read(ext)
        if b:
            objects.extend(parse_obj(b, ext.endswith('w3d')))
    changed = True
    pending = list(objects)
    while changed and pending:
        changed = False
        rest = []
        for orig, new, fields, table in pending:
            text = [str(v) for k in ('dfil', 'bfil', 'dnam', 'bnam') for _lv, v in fields.get(k, [])]
            hit = None
            if orig in types:
                hit = types[orig]
            elif new in types:
                hit = types[new]
            elif any(FENCE_WORD.search(s) for s in text):
                hit = FENCES['VOfl']
            if hit is not None:
                types[new] = hit
                changed = True
            else:
                rest.append((orig, new, fields, table))
        pending = rest
    return types


def read_doodads(data, w3i):
    info = parse_doo(data, w3i)
    r = Reader(data)
    r.take(4)
    version = r.i()
    r.i()
    out = []
    for _ in range(r.i()):
        tid = r.take(4).decode('latin1')
        r.take(4)
        x, y, _z, angle, sx, sy, _sz = struct.unpack('<7f', r.take(28))
        skin = r.take(4).decode('latin1') if info['skin'] else ''
        if version >= 13:
            r.take(4)
        r.take(2)
        if version >= 8:
            r.take(4)
            for _ in range(r.i()):
                r.take(8 * r.i())
        if version >= 13:
            r.take(4)
        r.take(4)
        if version >= 13:
            r.take(8)
            r.take(36 * r.i())
        out.append(dict(id=tid, skin=skin, x=x, y=y, a=angle, sx=sx, sy=sy))
    return out


def playable_bounds(m):
    e = m.read('war3map.w3e')
    w = m.read('war3map.w3i')
    if not e or not w:
        raise ValueError('war3map.w3e or war3map.w3i is missing')
    nt = struct.unpack_from('<i', e, 13)[0]
    p = 17 + 4 * nt
    nc = struct.unpack_from('<i', e, p)[0]
    p += 4 + 4 * nc
    vw, vh, ox, oy = struct.unpack_from('<iiff', e, p)
    ver = struct.unpack_from('<i', w, 0)[0]
    o = 12 + (16 if ver >= 28 else 0)
    for _ in range(4):
        o = w.index(b'\0', o) + 1
    left, right, bottom, top = struct.unpack_from('<4i', w, o + 32)
    x0, x1 = ox + left * 128.0, ox + (vw - 1 - right) * 128.0
    y0, y1 = oy + bottom * 128.0, oy + (vh - 1 - top) * 128.0
    if not all(math.isfinite(v) for v in (x0, x1, y0, y1)) or x1 <= x0 or y1 <= y0:
        raise ValueError('invalid playable map bounds')
    return x0, y0, x1, y1


def fences_of(m):
    doodads = read_doodads(m.read('war3map.doo'), m.read('war3map.w3i'))
    types = fence_types(m)
    out = []
    for d in doodads:
        spec = types.get(d['id']) or types.get(d['skin'])
        if spec is None:
            continue
        if not all(math.isfinite(d[k]) for k in ('x', 'y', 'a', 'sx', 'sy')):
            raise ValueError('fence %s has a non-finite position, rotation or scale' % d['id'])
        scale = max(abs(d['sx']), abs(d['sy']))
        p = dict(d, axis=math.radians(spec[0]) + d['a'], len=spec[1] * scale)
        h = p['len'] / 2.0
        dx, dy = math.cos(p['axis']) * h, math.sin(p['axis']) * h
        p['ends'] = ((p['x'] - dx, p['y'] - dy), (p['x'] + dx, p['y'] + dy))
        out.append(p)
    return out


def group_runs(pieces):
    """Connected groups: centres no farther apart than both half lengths plus one piece length."""
    parent = list(range(len(pieces)))

    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    if pieces:
        cell = max(1.0, 2.0 * max(p['len'] for p in pieces))
        grid = {}
        for i, p in enumerate(pieces):
            key = (math.floor(p['x'] / cell), math.floor(p['y'] / cell))
            for gx in range(key[0] - 1, key[0] + 2):
                for gy in range(key[1] - 1, key[1] + 2):
                    for j in grid.get((gx, gy), ()):
                        q = pieces[j]
                        reach = (p['len'] + q['len']) / 2.0 + max(p['len'], q['len'])
                        if math.hypot(p['x'] - q['x'], p['y'] - q['y']) <= reach:
                            a, b = root(i), root(j)
                            if a != b:
                                parent[b] = a
            grid.setdefault(key, []).append(i)
    groups = {}
    for i, p in enumerate(pieces):
        groups.setdefault(root(i), []).append(p)
    runs = []
    for g in groups.values():
        box = (min(p['x'] for p in g), min(p['y'] for p in g),
               max(p['x'] for p in g), max(p['y'] for p in g))
        runs.append(dict(pieces=g, box=box, length=sum(p['len'] for p in g), declared=None))
    runs.sort(key=lambda r: (r['box'][0], r['box'][1]))
    return runs


def segment_distance(pt, a, b):
    ax, ay = a
    bx, by = b
    dx, dy = bx - ax, by - ay
    n = dx * dx + dy * dy
    t = 0.0 if n == 0 else max(0.0, min(1.0, ((pt[0] - ax) * dx + (pt[1] - ay) * dy) / n))
    return math.hypot(pt[0] - (ax + t * dx), pt[1] - (ay + t * dy))


def concrete(text):
    return bool(text and not PLACEHOLDER.search(text) and re.search(r'[A-Za-z]{2,}', text))


def declarations(note):
    note = re.sub(r'<!--.*?-->', '', note, flags=re.S)
    forms, enclosures, themes = [], [], []
    for raw in note.splitlines():
        line = raw.strip()
        m = re.match(r'^GAME_FORM\s*[:=]\s*(.+)$', line, re.I)
        if m:
            forms.append(m.group(1).split('::')[0].strip().lower())
        line = re.sub(r'^(?:[-*]\s+)', '', line)
        line = line.strip(chr(96))
        m = re.match(r'^(FENCE_ENCLOSURE|FENCE_THEME)\b\s*:?\s*(.*)$', line)
        if m:
            (enclosures if m.group(1) == 'FENCE_ENCLOSURE' else themes).append(m.group(2).strip())
    return forms, enclosures, themes


def parse_enclosure(text):
    fields = {}
    for part in text.split('::'):
        m = re.match(r'^\s*(area|owner|purpose|opening)\s*=\s*(.*?)\s*$', part, re.S)
        if not m:
            raise ValueError('unrecognised part %r' % part.strip())
        key = m.group(1)
        if key in fields:
            raise ValueError('duplicate %s' % key)
        fields[key] = m.group(2)
    missing = [k for k in ('area', 'owner', 'purpose', 'opening') if not fields.get(k)]
    if missing:
        raise ValueError('missing ' + ', '.join(missing))
    a = re.fullmatch(r'\s*(%s)\s*,\s*(%s)\s*,\s*(%s)\s*,\s*(%s)\s*' % (NUM, NUM, NUM, NUM), fields['area'])
    if not a:
        raise ValueError('area must be x1,y1,x2,y2')
    area = tuple(float(v) for v in a.groups())
    if area[2] <= area[0] or area[3] <= area[1]:
        raise ValueError('area must have x1 < x2 and y1 < y2')
    for k in ('owner', 'purpose'):
        if not concrete(fields[k]):
            raise ValueError('%s must be concrete, not %r' % (k, fields[k]))
    if BOUNDARY_PURPOSE.search(fields['purpose']):
        raise ValueError('purpose describes a map boundary or a path marker, not an enclosure')
    o = re.fullmatch(r'\s*(%s)\s*,\s*(%s)(?:\s+(.+?))?\s*' % (NUM, NUM), fields['opening'])
    if not o:
        raise ValueError('opening must give the entrance coordinates x,y and describe the entrance')
    if not concrete(o.group(3) or ''):
        raise ValueError('opening must describe the entrance after its coordinates')
    return dict(area=area, owner=fields['owner'], purpose=fields['purpose'],
                opening=(float(o.group(1)), float(o.group(2))), entrance=o.group(3))


def quarter_of(p, bounds):
    x0, y0, x1, y1 = bounds
    east = p['x'] >= (x0 + x1) / 2.0
    north = p['y'] >= (y0 + y1) / 2.0
    return ('north' if north else 'south') + '-' + ('east' if east else 'west')


def violations(pieces, bounds, limit, label):
    out = []
    groups = [('map', pieces)]
    for q in ('north-west', 'north-east', 'south-west', 'south-east'):
        groups.append((q, [p for p in pieces if quarter_of(p, bounds) == q]))
    for name, ps in groups:
        prefix = 'map' if name == 'map' else 'quarter'
        n = len(ps)
        length = sum(p['len'] for p in ps)
        maxn, maxl = limit[prefix + '_count'], limit[prefix + '_length']
        if n > maxn or length > maxl + 1e-6:
            out.append('fence_%s_budget: %s has %d %s fence pieces and %.0f wu of fence; budget %d pieces and %.0f wu'
                       % (prefix, name, n, label, length, maxn, maxl))
    return out


def runs_near(a, b, distance=1024.0):
    ax0, ay0, ax1, ay1 = a['box']
    bx0, by0, bx1, by1 = b['box']
    dx = max(0.0, bx0 - ax1, ax0 - bx1)
    dy = max(0.0, by0 - ay1, ay0 - by1)
    if math.hypot(dx, dy) > distance:
        return False
    return any(math.hypot(p['x'] - q['x'], p['y'] - q['y']) <= distance
               for p in a['pieces'] for q in b['pieces'])


def apply_enclosures(runs, texts):
    errors = []
    every = [p for r in runs for p in r['pieces']]
    for text in texts:
        try:
            e = parse_enclosure(text)
            x0, y0, x1, y1 = e['area']
            matched = [r for r in runs if all(x0 <= p['x'] <= x1 and y0 <= p['y'] <= y1 for p in r['pieces'])]
            if not matched:
                raise ValueError('area contains no complete fence run')
            opening = e['opening']
            ox, oy = opening
            if not (x0 - 128 <= ox <= x1 + 128 and y0 - 128 <= oy <= y1 + 128):
                raise ValueError('opening is outside the declared area')
            if any(segment_distance(opening, *p['ends']) < 48.0 for p in every):
                raise ValueError('opening lies on a fence; leave a clear gap or gate entrance')
            own = [p for r in matched for p in r['pieces']]
            if min(segment_distance(opening, *p['ends']) for p in own) > 512.0:
                raise ValueError('opening is more than 512 wu from this enclosure\'s fences')
            # Separate distant fence groups are not one enclosure.
            remaining = list(range(1, len(matched)))
            linked = [0]
            while remaining:
                found = next((j for j in remaining if any(runs_near(matched[i], matched[j]) for i in linked)), None)
                if found is None:
                    raise ValueError('area combines separate fence groups more than 1024 wu apart; '
                                     'declare each enclosure separately')
                remaining.remove(found)
                linked.append(found)
        except ValueError as ex:
            errors.append('fence_declaration: FENCE_ENCLOSURE %s: %s' % (text, ex))
            continue
        for r in matched:
            r['declared'] = e['owner']
    return errors


def check(path, note_path=None, mode=None):
    """Return (exit code, output lines). mode is None (from the Design Note), 'mission' or 'ranked'."""
    try:
        with open(path, 'rb') as f:
            m = MPQ(f.read())
        pieces = fences_of(m)
        if note_path is None:
            note_path = os.environ.get('VWF_FENCE_NOTE') or None
        nf = find_note(path, note_path)
        note = ''
        if nf:
            with open(nf, encoding='utf8', errors='replace') as f:
                note = f.read()
        bounds = playable_bounds(m) if pieces else None
    except Exception as ex:
        return 1, ['FAIL fence_data: cannot check %s: %s' % (path, ex), 'RESULT FAIL (1 FAIL, 0 WARN)']

    forms, enclosure_texts, themes = declarations(note)
    if mode == 'mission':
        kind = 'mission'
    elif mode == 'ranked':
        kind = 'ranked'
    elif forms and all(f in RANKED_FORMS for f in forms):
        kind = 'ranked'
    elif forms and all(f == 'custom' for f in forms):
        kind = 'custom'
    else:
        kind = 'mission'
    if 'campaign' in forms:
        kind = 'mission'

    problems = []
    town = False
    if themes:
        t = themes[0]
        m2 = re.match(r'^town\s*::\s*(.+)$', t, re.I)
        if len(themes) > 1:
            problems.append('fence_theme: declare only one FENCE_THEME')
        elif not m2 or not concrete(m2.group(1)) or len(re.findall(r'[A-Za-z]{2,}', m2.group(1))) < 4:
            problems.append('fence_theme: use FENCE_THEME: town :: <at least four words describing the town and its fences>')
        elif kind == 'mission':
            problems.append('fence_theme: a town theme is allowed only for ranked maps and custom town maps; '
                            'campaign and mission maps must declare individual enclosures')
        else:
            town = True

    runs = group_runs(pieces)
    problems.extend(apply_enclosures(runs, enclosure_texts))
    lines = []
    if pieces:
        x0, y0, x1, y1 = bounds
        limit = budgets((x1 - x0) * (y1 - y0) / (128.0 * 128.0), town=town)
        if town:
            problems.extend(violations(pieces, bounds, limit, 'town'))
        else:
            if violations(pieces, bounds, limit, 'total'):
                rest = [p for r in runs if r['declared'] is None for p in r['pieces']]
                remaining = violations(rest, bounds, limit, 'undeclared')
                problems.extend(remaining)
                if not remaining:
                    lines.append('INFO declared enclosures account for the fences above the base budget')
        lines.insert(0, 'INFO %d fence pieces, %.0f wu, %d runs (%d declared); mode %s%s; '
                     'map budget %d pieces/%.0f wu, quarter budget %d pieces/%.0f wu'
                     % (len(pieces), sum(p['len'] for p in pieces), len(runs),
                        sum(r['declared'] is not None for r in runs), kind, ' with town theme' if town else '',
                        limit['map_count'], limit['map_length'], limit['quarter_count'], limit['quarter_length']))
        for i, r in enumerate(runs, 1):
            bx0, by0, bx1, by1 = r['box']
            lines.append('INFO run %d: %d pieces, %.0f wu, area=%d,%d,%d,%d, %s'
                         % (i, len(r['pieces']), r['length'], math.floor(bx0) - 1, math.floor(by0) - 1,
                            math.ceil(bx1) + 1, math.ceil(by1) + 1,
                            'enclosure of ' + r['declared'] if r['declared'] else 'not declared'))
    else:
        lines.append('INFO no fence pieces; mode %s' % kind)

    severity = 'WARN' if kind == 'ranked' else 'FAIL'
    out = ['%s %s' % (severity, p) for p in problems]
    if any(p.startswith('fence_map_budget') or p.startswith('fence_quarter_budget') for p in problems):
        out.append('INFO Remove boundary and path fences or replace them with hedges, walls, trees, rocks or open ground. '
                   'For a real enclosure declare its owner, purpose and opening in the Design Note '
                   '(docs/rules/wc3-fences.md).')
    out.extend(lines)
    fails = len(problems) if severity == 'FAIL' else 0
    warns = len(problems) - fails
    out.append('RESULT %s (%d FAIL, %d WARN)' % ('FAIL' if fails else ('WARN' if warns else 'OK'), fails, warns))
    return (1 if fails else 0), out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('map')
    ap.add_argument('--note')
    g = ap.add_mutually_exclusive_group()
    g.add_argument('--ranked', action='store_true')
    g.add_argument('--mission', action='store_true')
    a = ap.parse_args(argv)
    mode = 'ranked' if a.ranked else ('mission' if a.mission else None)
    rc, out = check(a.map, a.note, mode)
    print('\n'.join(out))
    return rc


if __name__ == '__main__':
    sys.exit(main())
