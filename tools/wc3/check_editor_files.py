#!/usr/bin/env python3
"""Blocking check: maps keep the files the World Editor needs, and inspection maps are fully visible.

Usage: python3 tools/wc3/check_editor_files.py MAP.w3x [MAP2.w3x ...] [--showcase | --test | --derived]
       [--readme README.md]
Every delivered map is checked for editor files, including derived, showcase and test maps whose
units are created by script. Showcase and unit/race test maps must use the full visibility recipe.
Other test and derived maps must use it whenever their script disables fog or the black mask.
Exit code: 0 = pass, 1 = fail, 2 = usage error.
"""
import argparse, json, math, os, re, struct, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, '..', 'lib'), os.path.join(HERE, '..', 'lib', 'wc3'), HERE]
import check_doodads_present as CD

DERIVED = 'war3mapImported\\vwf_derived_map.json'
TEST_META = 'war3mapImported\\vwf_test_meta.json'
RECIPE = ('Call FogEnable(false) and FogMaskEnable(false), and start a visible modifier: '
          'call FogModifierStart(CreateFogModifierRect(Player(0), FOG_OF_WAR_VISIBLE, '
          'GetPlayableMapRect(), true, false)).')
REQUIRED = ('war3map.w3i', 'war3map.w3e', 'war3map.wpm', 'war3map.doo', 'war3mapUnits.doo',
            'war3map.wtg', 'war3map.wct', 'war3map.w3r', 'war3map.w3c')
OPTIONAL = ('war3map.j', 'scripts\\war3map.j', 'war3map.lua', DERIVED, TEST_META, '(listfile)')

class Reader:
    def __init__(self, data, name):
        self.data = data
        self.p = 0
        self.name = name

    def take(self, n):
        if n < 0 or self.p + n > len(self.data):
            raise ValueError('%s is truncated at byte %d' % (self.name, self.p))
        b = self.data[self.p:self.p + n]
        self.p += n
        return b

    def unpack(self, fmt):
        return struct.unpack('<' + fmt, self.take(struct.calcsize('<' + fmt)))

    def i(self):
        return self.unpack('i')[0]

    def count(self, size=1):
        n = self.i()
        if n < 0 or n * size > len(self.data) - self.p:
            raise ValueError('%s has an invalid count %d at byte %d' % (self.name, n, self.p - 4))
        return n


def _units(data, skin):
    r = Reader(data, 'war3mapUnits.doo')
    if r.take(4) != b'W3do':
        raise ValueError('war3mapUnits.doo does not start with W3do')
    version, sub = r.i(), r.i()
    if version not in (7, 8):
        raise ValueError('unsupported war3mapUnits.doo version %d' % version)
    out = []
    for _ in range(r.count(40)):
        uid = r.take(4).decode('latin1')
        if not all(33 <= ord(c) <= 126 for c in uid):
            raise ValueError('invalid unit id %r in war3mapUnits.doo' % uid)
        r.i()
        coords = r.unpack('7f')
        if not all(math.isfinite(v) for v in coords):
            raise ValueError('war3mapUnits.doo unit %s has a non-finite position, rotation or scale' % uid)
        if skin:
            r.take(4)
        r.take(1)
        owner = r.i()
        r.take(2 + 8)
        if version >= 8:
            r.i()
        # Reign of Chaos (version 7) stores drop sets as well, without the item-table pointer.
        for _ in range(r.count(4)):
            r.take(8 * r.count(8))
        r.take(12)
        if version >= 8:
            r.take(12)
        r.take(8 * r.count(8))
        r.take(12 * r.count(12))
        rf = r.i()
        if rf == -1:
            pass
        elif rf == 0:
            r.take(4)
        elif rf == 1:
            r.take(8)
        elif rf == 2:
            r.take(8 * r.count(8))
        else:
            raise ValueError('invalid random unit flag %d in war3mapUnits.doo' % rf)
        r.take(12)
        out.append(dict(id=uid, x=coords[0], y=coords[1], owner=owner))
    if r.p != len(data):
        raise ValueError('%d unexpected trailing bytes in war3mapUnits.doo' % (len(data) - r.p))
    return out


def parse_units(data, w3i=None):
    if not data:
        raise ValueError('war3mapUnits.doo is missing or empty')
    wi = struct.unpack_from('<i', w3i, 0)[0] if w3i and len(w3i) >= 4 else 0
    first = None
    for skin in ((True, False) if wi >= 28 else (False, True)):
        try:
            return _units(data, skin)
        except ValueError as e:
            if first is None:
                first = e
    raise first

def terrain_info(data):
    if not data or data[:4] != b'W3E!':
        raise ValueError('war3map.w3e does not start with W3E!')
    r = Reader(data, 'war3map.w3e')
    r.take(4)
    version = r.i()
    if version != 11:
        raise ValueError('unsupported war3map.w3e version %d' % version)
    r.take(5)
    r.take(4 * r.count(4))
    r.take(4 * r.count(4))
    w, h, ox, oy = r.unpack('iiff')
    if w < 2 or h < 2 or not math.isfinite(ox) or not math.isfinite(oy):
        raise ValueError('war3map.w3e has invalid dimensions or origin')
    if len(data) - r.p != 7 * w * h:
        raise ValueError('war3map.w3e tile data does not match its dimensions')
    return w, h, ox, oy


def map_info(data):
    if not data or len(data) < 12:
        raise ValueError('war3map.w3i is missing or truncated')
    v = struct.unpack_from('<i', data, 0)[0]
    if v not in (18, 25, 28, 29, 31, 32, 33, 34, 35, 36, 37, 38, 39, 40):
        raise ValueError('unsupported war3map.w3i version %d' % v)
    p = 12 + (16 if v >= 28 else 0)
    for _ in range(4):
        e = data.find(b'\0', p)
        if e < 0:
            raise ValueError('war3map.w3i header strings are truncated')
        p = e + 1
    if len(data) < p + 61:
        raise ValueError('war3map.w3i bounds are truncated')
    left, right, bottom, top, pw, ph = struct.unpack_from('<6i', data, p + 32)
    return left, bottom, pw, ph, data[p + 60:p + 61]


JASS_TOKEN = re.compile(r'"(?:\\[^\n]|[^"\\\n])*"|\'(?:\\[^\n]|[^\'\\\n])*\'|//[^\n]*')
LUA_TOKEN = re.compile(r'--\[(=*)\[.*?\]\1\]|--[^\n]*|\[(=*)\[.*?\]\2\]|"(?:\\[^\n]|[^"\\\n])*"|\'(?:\\[^\n]|[^\'\\\n])*\'', re.S)
IDENT = re.compile(r'[A-Za-z_]\w*')
JASS_FUNC = re.compile(r'(?:constant[ \t]+)?function[ \t]+([A-Za-z_]\w*)\b')
LUA_FUNC = re.compile(r'(?:local[ \t]+)?function[ \t]+([A-Za-z_]\w*)[ \t]*\(')


class Block:
    def __init__(self, code='', masked=''):
        self.code, self.masked = code, masked
        self._pairs = None

    def pairs(self):
        if self._pairs is None:
            out, stack = {}, []
            for m in re.finditer(r'[()]', self.masked):
                if m.group(0) == '(':
                    stack.append(m.start())
                elif stack:
                    out[stack.pop()] = m.start()
            self._pairs = out
        return self._pairs


def lex(text, lua=False):
    text = (text or '').replace('\r\n', '\n').replace('\r', '\n')
    code, masked = [], []
    p = 0
    for m in (LUA_TOKEN if lua else JASS_TOKEN).finditer(text):
        code.append(text[p:m.start()])
        masked.append(text[p:m.start()])
        s = m.group(0)
        blank = re.sub(r'[^\n]', ' ', s)
        comment = s.startswith('--') if lua else s.startswith('//')
        code.append(blank if comment else s)
        masked.append(blank)
        p = m.end()
    code += [text[p:]]
    masked += [text[p:]]
    return ''.join(code), ''.join(masked)


def split_script(text, lua=False):
    code, masked = lex(text, lua)
    cl, ml = code.split('\n'), masked.split('\n')
    parts = {}
    outside = [[], []]
    i = 0
    while i < len(ml):
        m = (LUA_FUNC if lua else JASS_FUNC).match(ml[i].lstrip())
        if not m:
            outside[0].append(cl[i])
            outside[1].append(ml[i])
            i += 1
            continue
        dst = parts.setdefault(m.group(1), [[], []])
        if lua:
            depth = 0
            while i < len(ml):
                for w in IDENT.findall(ml[i]):
                    if w in ('function', 'if', 'do', 'repeat'):
                        depth += 1
                    elif w in ('end', 'until'):
                        depth -= 1
                dst[0].append(cl[i])
                dst[1].append(ml[i])
                i += 1
                if depth <= 0:
                    break
        else:
            end = re.search(r'\bendfunction\b', ml[i])
            if end:
                sep = re.search(r'\breturns[ \t]+\w+', ml[i])
                a = sep.end() if sep else m.end()
                dst[0].append(cl[i][a:end.start()])
                dst[1].append(ml[i][a:end.start()])
                i += 1
                continue
            i += 1
            while i < len(ml) and not re.match(r'endfunction\b', ml[i].lstrip()):
                dst[0].append(cl[i])
                dst[1].append(ml[i])
                i += 1
            i += 1
    funcs = {n: Block('\n'.join(c), '\n'.join(k)) for n, (c, k) in parts.items()}
    return funcs, Block('\n'.join(outside[0]), '\n'.join(outside[1]))


def split_args(s):
    out, depth, cur = [], 0, []
    for ch in s:
        if ch in '([':
            depth += 1
        elif ch in ')]':
            depth -= 1
        if ch == ',' and depth == 0:
            out.append(''.join(cur).strip())
            cur = []
        else:
            cur.append(ch)
    tail = ''.join(cur).strip()
    if tail or out:
        out.append(tail)
    return out


def find_calls(block, names):
    out = []
    for m in IDENT.finditer(block.masked):
        name = m.group(0)
        if name not in names:
            continue
        p = m.end()
        while p < len(block.masked) and block.masked[p].isspace():
            p += 1
        if p < len(block.masked) and block.masked[p] == '(':
            end = block.pairs().get(p)
            if end is not None:
                out.append((name, m.start(), split_args(block.code[p + 1:end])))
    return out


def reachable(funcs, outside, lua=False):
    todo = [n for n in ('main', 'config') if n in funcs]
    seen = set()

    def refs(b):
        found = [w for w in set(IDENT.findall(b.masked)) if w in funcs]
        for _, _, args in find_calls(b, {'ExecuteFunc'}):
            if args and len(args[0]) >= 2 and args[0][1:-1] in funcs:
                found.append(args[0][1:-1])
        return found

    if lua:
        todo += refs(outside)
    while todo:
        n = todo.pop()
        if n not in seen:
            seen.add(n)
            todo += [x for x in refs(funcs[n]) if x not in seen]
    return seen


def compact(s):
    return re.sub(r'\s+', '', s or '')


def number(s):
    try:
        v = float(s.strip())
        return v if math.isfinite(v) else None
    except (ValueError, AttributeError):
        return None


def var_name(s):
    m = re.fullmatch(r'([A-Za-z_]\w*)(?:\[(.*)\])?', compact(s))
    if not m:
        return None
    return m.group(1) + ('[]' if m.group(2) is not None else '')


LHS = re.compile(r'(?:(?:set|local|constant)[ \t]+)*(?:[A-Za-z_]\w*[ \t]+(?:array[ \t]+)?)?'
                 r'([A-Za-z_]\w*(?:\[[^\]\n]*\])?)')
ASSIGN_EQ = re.compile(r'(?<![=<>!~])=(?!=)')


def assignments(block):
    out = {}
    offset = 0
    for code, masked in zip(block.code.split('\n'), block.masked.split('\n')):
        if '=' in masked:
            m = ASSIGN_EQ.search(masked)
            if m:
                left = LHS.fullmatch(masked[:m.start()].strip())
                if left:
                    out.setdefault(var_name(left.group(1)), []).append((offset + m.end(), code[m.end():].strip()))
        offset += len(code) + 1
    return out


FULL_RECTS = {'GetPlayableMapRect()', 'GetEntireMapRect()', 'GetWorldBounds()', 'bj_mapInitialPlayableArea'}


def expression_call(expr, names):
    expr = expr.strip()
    m = re.match(r'([A-Za-z_]\w*)[ \t]*\(', expr)
    if not m or m.group(1) not in names or not expr.endswith(')'):
        return None
    p = m.end() - 1
    if Block(expr, expr).pairs().get(p) != len(expr) - 1:
        return None
    return m.group(1), split_args(expr[p + 1:-1])


def visibility_errors(script, files=None, lua=False, mandatory=False, parsed=None):
    files = files or {}
    funcs, outside = parsed or split_script(script, lua)
    live = reachable(funcs, outside, lua)
    blocks = [(n, b) for n, b in funcs.items() if n in live]
    if lua:
        blocks.append(('<top level>', outside))
    disabled, off = [], set()
    for n, b in blocks:
        for name, _, args in find_calls(b, {'FogEnable', 'FogMaskEnable', 'FogEnableOff', 'FogMaskEnableOff'}):
            if name in ('FogEnableOff', 'FogMaskEnableOff') or (args and compact(args[0]) == 'false'):
                off.add('mask' if name.startswith('FogMask') else 'fog')
                disabled.append('%s in %s' % (name, n))
    if not mandatory and not off:
        return []

    bounds = None
    try:
        _, _, ox, oy = terrain_info(files.get('war3map.w3e'))
        left, bottom, pw, ph, _ = map_info(files.get('war3map.w3i'))
        x0, y0 = ox + left * 128.0, oy + bottom * 128.0
        bounds = (x0, y0, x0 + pw * 128.0, y0 + ph * 128.0)
    except (ValueError, struct.error, TypeError):
        pass
    assigns = {n: assignments(b) for n, b in blocks}
    global_assign = {} if lua else assignments(outside)

    def resolve(n, expr, pos=None):
        v = var_name(expr)
        if not v:
            return []
        own = assigns.get(n, {}).get(v)
        if own:
            if pos is not None:
                before = [x for p, x in own if p < pos]
                if before:
                    return [(n, before[-1])]
            return [(n, x) for _, x in own][:16]
        found = [(n, x) for _, x in global_assign.get(v, [])]
        for other, _ in blocks:
            found += [(other, x) for _, x in assigns[other].get(v, [])]
        return found[:16]

    def full_rect(n, expr, pos=None, depth=0):
        if depth > 6:
            return False
        expr = compact(expr)
        if expr in FULL_RECTS:
            return True
        c = expression_call(expr, {'Rect'})
        if c and len(c[1]) == 4:
            v = [number(x) for x in c[1]]
            return bounds is not None and None not in v and \
                v[0] <= bounds[0] and v[1] <= bounds[1] and v[2] >= bounds[2] and v[3] >= bounds[3]
        return any(full_rect(k, x, None, depth + 1) for k, x in resolve(n, expr, pos))

    def visible(n, expr, pos=None, depth=0):
        if depth > 6:
            return False
        c = expression_call(expr, {'CreateFogModifierRect', 'CreateFogModifierRectSimple'})
        if c:
            a = c[1]
            want = 5 if c[0] == 'CreateFogModifierRect' else 4
            if len(a) != want:
                return False
            return compact(a[0]) in ('Player(0)', 'GetLocalPlayer()') and \
                compact(a[1]) == 'FOG_OF_WAR_VISIBLE' and full_rect(n, a[2], pos)
        return any(compact(x) not in ('null', 'nil') and visible(k, x, None, depth + 1)
                   for k, x in resolve(n, expr, pos))

    modifier = False
    for n, b in blocks:
        for name, pos, a in find_calls(b, {'FogModifierStart', 'CreateFogModifierRectBJ'}):
            if name == 'FogModifierStart' and len(a) == 1:
                modifier = visible(n, a[0], pos)
            elif name == 'CreateFogModifierRectBJ' and len(a) == 4:
                modifier = compact(a[0]) == 'true' and compact(a[1]) in ('Player(0)', 'GetLocalPlayer()') and \
                    compact(a[2]) == 'FOG_OF_WAR_VISIBLE' and full_rect(n, a[3], pos)
            if modifier:
                break
        if modifier:
            break

    missing = []
    if 'fog' not in off:
        missing.append('FogEnable(false)')
    if 'mask' not in off:
        missing.append('FogMaskEnable(false)')
    if not modifier:
        missing.append('a started FOG_OF_WAR_VISIBLE fog modifier over the whole playable map for the viewing player')
    if not missing:
        return []
    why = 'the script disables fog (%s)' % ', '.join(disabled[:3]) if disabled else 'this map must be fully visible'
    return ['inspection_visibility: %s, but the shipped script lacks %s. %s' % (why, ', '.join(missing), RECIPE)]



def claims_full_visibility(text):
    for line in (text or '').splitlines():
        s = line.lower().replace(chr(96), '').replace('*', '').replace('_', ' ')
        raw = line.lower()
        if re.search(r'fogenable[ \t]*\([ \t]*false[ \t]*\)', raw) or re.search(r'fogmaskenable[ \t]*\([ \t]*false[ \t]*\)', raw):
            return True
        for part in re.split(r'[.;!?]', s):
            if re.search(r'\b(not|never|no longer|without)\b', part):
                continue
            if re.search(r'\bfog(?:[ \t]+of[ \t]+war)?(?:[ \t]+and[ \t]+(?:the[ \t]+)?(?:black[ \t]+)?mask)?'
                         r'[ \t]*(?:is|are|:|=)?[ \t]*(?:off|disabled|turned[ \t]+off)\b', part):
                return True
    return False


def documentation(path, readmes=()):
    docs, paths = [], []
    if path:
        base = os.path.splitext(os.path.abspath(path))[0]
        d, stem = os.path.dirname(base), os.path.basename(base)
        paths = [p for p in (os.path.join(d, 'Design_Note_' + stem + '.md'), base + '.md', base + '_README.md')
                 if os.path.isfile(p)]
    for p in paths + list(readmes or ()):
        with open(p, encoding='utf8', errors='replace') as f:
            docs.append((p, f.read()))
    return docs


def classify(path, files, funcs=None, forced=None, docs=()):
    kinds = []
    for name in (DERIVED, TEST_META):
        if files.get(name) is not None:
            try:
                meta = json.loads(files[name].decode('utf8'))
                if not isinstance(meta, dict):
                    raise ValueError('not an object')
            except (ValueError, UnicodeDecodeError) as e:
                raise ValueError('%s is invalid: %s' % (name, e))
            kinds.append(str(meta.get('kind') or 'derived'))
    if forced:
        kinds.append(forced)
    funcs = funcs or {}
    if 'RT_Start' in funcs:
        kinds.append('race_test')
    if 'TT_Start' in funcs or 'AIT_Begin' in funcs:
        kinds.append('test')
    stem = os.path.splitext(os.path.basename(path or ''))[0]
    words = re.sub(r'([a-z0-9])([A-Z])', r'\1 \2', stem)
    words = [w.lower() for w in re.split(r'[^A-Za-z]+', words) if w]
    if 'showcase' in stem.lower():
        kinds.append('showcase')
    if any(w in ('test', 'tests', 'testmap', 'testkarte') for w in words):
        kinds.append('test')
    for _, text in docs:
        for line in text.splitlines():
            m = re.fullmatch(r'[ \t]*MAP_KIND:[ \t]*(showcase|test|derived)[ \t]*', line, re.I)
            if m:
                kinds.append(m.group(1).lower())
    for k in kinds:
        if k in ('showcase', 'race_test'):
            return k, True
    return (kinds[0], False) if kinds else (None, False)


def check_files(files, path='', forced=None, readmes=()):
    scripts = OPTIONAL[:3]
    script_name = next((n for n in scripts if files.get(n)), None)
    script = files[script_name].decode('utf8', 'replace') if script_name else ''
    lua = script_name == 'war3map.lua'
    parsed = split_script(script, lua)
    docs = documentation(path, readmes)
    kind, mandatory = classify(path, files, parsed[0], forced, docs)
    E = []
    for name in REQUIRED:
        if not files.get(name):
            extra = (' Keep this file even when every unit is created by script; include the start locations.'
                     if name == 'war3mapUnits.doo' else '')
            E.append('editor_file_missing: %s is missing or empty.%s' % (name, extra))
    if script_name is None:
        E.append('editor_file_missing: no map script (%s)' % ', '.join(scripts))
    listing = files.get('(listfile)')
    if listing is None:
        E.append('editor_file_missing: (listfile) is missing')
    else:
        listed = {x.strip().replace('/', chr(92)).lower() for x in listing.decode('latin1').splitlines()}
        absent = [n for n in REQUIRED + ((script_name,) if script_name else ())
                  if files.get(n) and n.lower() not in listed]
        if absent:
            E.append('editor_listfile: (listfile) does not name %s' % ', '.join(absent))

    t = info = units = None
    for name, parse in (('war3map.w3i', map_info), ('war3map.w3e', terrain_info),
                        ('war3map.doo', lambda d: CD.parse_doo(d, files.get('war3map.w3i'))),
                        ('war3mapUnits.doo', lambda d: parse_units(d, files.get('war3map.w3i')))):
        if files.get(name):
            try:
                value = parse(files[name])
            except (ValueError, struct.error) as e:
                E.append('editor_file_invalid: %s' % e)
                continue
            if name == 'war3map.w3i':
                info = value
            elif name == 'war3map.w3e':
                t = value
            elif name == 'war3mapUnits.doo':
                units = value
    if t and info and files['war3map.w3e'][8:9] != info[4]:
        E.append('editor_file_invalid: war3map.w3i and war3map.w3e use different tilesets')
    wp = files.get('war3map.wpm')
    if wp:
        if len(wp) < 16 or wp[:4] != b'MP3W':
            E.append('editor_file_invalid: war3map.wpm is truncated or does not start with MP3W')
        else:
            pw, ph = struct.unpack_from('<ii', wp, 8)
            if pw <= 0 or ph <= 0 or len(wp) != 16 + pw * ph:
                E.append('editor_file_invalid: war3map.wpm data does not match its dimensions')
            elif t and (pw, ph) != (4 * (t[0] - 1), 4 * (t[1] - 1)):
                E.append('editor_file_invalid: war3map.wpm dimensions do not match war3map.w3e')
    wtg = files.get('war3map.wtg')
    if wtg and (len(wtg) < 8 or wtg[:4] != b'WTG!'):
        E.append('editor_file_invalid: war3map.wtg is truncated or does not start with WTG!')
    for name in ('war3map.wct', 'war3map.w3r', 'war3map.w3c'):
        if files.get(name) and len(files[name]) < 4:
            E.append('editor_file_invalid: %s is truncated' % name)

    if units is not None:
        defined = set()
        for b in list(parsed[0].values()) + [parsed[1]]:
            for _, _, args in find_calls(b, {'DefineStartLocation', 'DefineStartLocationLoc'}):
                if args:
                    defined.add(compact(args[0]))
        starts = sum(1 for u in units if u['id'] == 'sloc')
        need = max(1, len(defined)) if kind is not None else 0
        if starts < need:
            E.append('editor_start_locations: war3mapUnits.doo has %d start-location record(s), need %d. '
                     'Add an sloc record for every player start location.' % (starts, need))

    claimed = [os.path.basename(p) for p, text in docs if claims_full_visibility(text)
               and (kind is not None or p in (readmes or ()))]
    if script_name and (kind is not None or claimed):
        ve = visibility_errors(script, files, lua=lua, mandatory=mandatory or bool(claimed), parsed=parsed)
        if ve and claimed:
            ve = [v + ' Full visibility is claimed in %s.' % ', '.join(claimed) for v in ve]
        E.extend(ve)
    return E


def load(path):
    from mpqread import MPQ
    with open(path, 'rb') as f:
        data = f.read()
    o = 0
    while o + 4 <= len(data) and data[o:o + 4] != b'MPQ\x1a':
        o += 512
    if o + 4 > len(data):
        raise ValueError('not an MPQ map archive')
    m = MPQ(data)
    files, errors = {}, []
    for name in REQUIRED + OPTIONAL:
        if m.find(name) is None:
            continue
        try:
            value = m.read(name)
            if value is not None:
                files[name] = value
        except Exception as e:
            errors.append('editor_file_unreadable: %s: %s' % (name, e))
    return files, errors


def check(path, forced=None, readmes=()):
    try:
        files, errors = load(path)
        return errors + check_files(files, path, forced=forced, readmes=readmes)
    except Exception as e:
        return ['editor_check_unreadable: cannot check %s: %s: %s' % (path, type(e).__name__, e)]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('maps', nargs='+')
    g = ap.add_mutually_exclusive_group()
    g.add_argument('--showcase', dest='forced', action='store_const', const='showcase',
                   help='require the full visibility recipe')
    g.add_argument('--test', dest='forced', action='store_const', const='test', help='treat the map as a test map')
    g.add_argument('--derived', dest='forced', action='store_const', const='derived',
                   help='treat the map as a derived map')
    ap.add_argument('--readme', action='append', default=[],
                    help='verify any claim in this document that fog is disabled against the shipped script')
    a = ap.parse_args(argv)
    bad = 0
    for p in a.maps:
        errors = check(p, forced=a.forced, readmes=a.readme)
        for e in errors:
            print('FAIL %s: %s' % (p, e))
        if not errors:
            print('PASS %s' % p)
        bad += bool(errors)
    print('RESULT %s (%d FAIL)' % ('FAIL' if bad else 'OK', bad))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
