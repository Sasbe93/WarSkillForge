#!/usr/bin/env python3
"""Blocking check: the map author matches the agent and model in the provenance record.

Usage: python3 tools/wc3/check_map_author.py MAP.w3x [--showcase] [--source SOURCE.w3x]
Derived maps carry vwf_derived_map.json; their name, description and recommended players must
differ from the source map. A derived showcase (kind "showcase") also needs preplaced units,
doodads/destructables and the full daylight recipe. --showcase forces those checks.
"""
import argparse, json, math, os, re, struct, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, '..', 'lib'), os.path.join(HERE, '..', 'lib', 'wc3'), HERE]
import forge_provenance as P
import map_author as A
import check_doodads_present as CD

TOKEN = re.compile(r'"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])\'|//[^\n]*')
CREATE = re.compile(r"\b(?:CreateUnit|CreateUnitAtLoc|BlzCreateUnitWithSkin|CreateUnitAtLocSaveLast|CreateNUnitsAtLoc|"
                    r"CreateNUnitsAtLocFacingLocBJ|CreateUnitAtLocByName|BlzCreateUnitAtLocWithSkin)\s*\(")


class R:
    def __init__(self, b):
        self.b, self.p = b, 0

    def take(self, n):
        if n < 0 or self.p + n > len(self.b):
            raise ValueError('war3mapUnits.doo truncated at byte %d' % self.p)
        x = self.b[self.p:self.p + n]
        self.p += n
        return x

    def u(self, f):
        return struct.unpack('<' + f, self.take(struct.calcsize('<' + f)))

    def i(self):
        return self.u('i')[0]

    def count(self, size=1):
        n = self.i()
        if n < 0 or n * size > len(self.b) - self.p:
            raise ValueError('invalid count in war3mapUnits.doo at byte %d' % (self.p - 4))
        return n


def _units(data, skin):
    r = R(data)
    if r.take(4) != b'W3do':
        raise ValueError('war3mapUnits.doo does not start with W3do')
    v, sub = r.i(), r.i()
    if v not in (7, 8, 13):
        raise ValueError('unsupported war3mapUnits.doo version %d' % v)
    out = []
    for _ in range(r.count(40)):
        start = r.p
        uid = r.take(4).decode('latin1')
        if not all(33 <= ord(c) <= 126 for c in uid):
            raise ValueError('invalid unit id %r' % uid)
        r.i()
        x, y, z, ang = r.u('ffff')
        scale = r.u('fff')
        if skin:
            r.take(4)
        flags = r.take(1)[0]
        owner = r.i()
        r.take(2 + 8)
        if v >= 8:
            r.i()
            for _ in range(r.count(4)):
                r.take(8 * r.count(8))
        r.take(4 + 4 + 4)
        if v >= 8:
            r.take(12)
        r.take(8 * r.count(8))
        r.take(12 * r.count(12))
        rf = r.i()
        if rf == 0:
            r.take(4)
        elif rf == 1:
            r.take(8)
        elif rf == 2:
            r.take(8 * r.count(8))
        else:
            raise ValueError('invalid random unit flag %d' % rf)
        r.take(8)
        cid = r.i()
        if v >= 13:
            raise ValueError('unsupported war3mapUnits.doo version 13')
        out.append(dict(id=uid, x=x, y=y, z=z, angle=ang, scale=scale, flags=flags, owner=owner,
                        creation=cid, record=data[start:r.p]))
    if r.p != len(data):
        raise ValueError('trailing bytes in war3mapUnits.doo')
    return dict(version=v, subversion=sub, skin=skin, units=out)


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


def strip_comments(j):
    return TOKEN.sub(lambda m: '' if m.group(0).startswith('//') else m.group(0), j or '')


def functions(j):
    out = {}
    for m in re.finditer(r'^\s*(?:constant\s+)?function\s+(\w+)\b[^\n]*\n(.*?)^\s*endfunction\b', strip_comments(j), re.S | re.M):
        out[m.group(1)] = m.group(2)
    return out


def split_args(s):
    out, depth, cur, quote = [], 0, [], None
    esc = False
    for c in s:
        if quote:
            cur.append(c)
            if esc:
                esc = False
            elif c == '\\':
                esc = True
            elif c == quote:
                quote = None
            continue
        if c in ('"', "'"):
            quote = c
        elif c in '([':
            depth += 1
        elif c in ')]':
            depth -= 1
        if c == ',' and depth == 0:
            out.append(''.join(cur).strip())
            cur = []
        else:
            cur.append(c)
    if cur or out:
        out.append(''.join(cur).strip())
    return out


def calls(body, name):
    """Arguments of every call to name, ignoring text inside strings."""
    masked = TOKEN.sub(lambda m: m.group(0)[0] + ' ' * (len(m.group(0)) - 2) + m.group(0)[-1] if len(m.group(0)) >= 2 else m.group(0), body)
    out = []
    for m in re.finditer(r'\b' + re.escape(name) + r'\s*\(', masked):
        depth, p = 1, m.end()
        while p < len(masked) and depth:
            if masked[p] == '(':
                depth += 1
            elif masked[p] == ')':
                depth -= 1
            p += 1
        if depth == 0:
            out.append((m.start(), split_args(body[m.end():p - 1])))
    return out


def num(s):
    try:
        v = float(s.strip())
        return v if math.isfinite(v) else None
    except (ValueError, AttributeError):
        return None


def terrain(w3e):
    if not w3e or w3e[:4] != b'W3E!':
        raise ValueError('war3map.w3e missing or invalid')
    p = 13
    nt = struct.unpack_from('<i', w3e, p)[0]
    p += 4 + 4 * nt
    nc = struct.unpack_from('<i', w3e, p)[0]
    p += 4 + 4 * nc
    vw, vh, ox, oy = struct.unpack_from('<iiff', w3e, p)
    return dict(vw=vw, vh=vh, ox=ox, oy=oy, data=p + 16)


def bounds(files):
    info = A.parse_w3i(files['war3map.w3i'])
    w = files['war3map.w3i']
    left, right, bottom, top, pw, ph = struct.unpack_from('<6i', w, info['end'] + 32)
    t = terrain(files.get('war3map.w3e'))
    x0, y0 = t['ox'] + left * 128.0, t['oy'] + bottom * 128.0
    return (x0, y0, x0 + pw * 128.0, y0 + ph * 128.0)


def inside(u, b):
    return all(math.isfinite(u[k]) for k in ('x', 'y')) and b[0] <= u['x'] <= b[2] and b[1] <= u['y'] <= b[3]


def visible_units(parsed, b):
    return [u for u in parsed['units'] if u['id'] != 'sloc' and inside(u, b)
            and all(math.isfinite(s) and s > 0 for s in u['scale'])]


def startup(F):
    """Functions that run during initialization or from timers started there.
    Returns ({name: delayed}, ordered list). Functions unreachable from main do not count."""
    seen = {}
    order = []

    def walk(name, delayed):
        if name not in F or (name in seen and (seen[name] <= delayed)):
            return
        seen[name] = delayed
        order.append(name)
        body = F[name]
        callbacks = set()
        for _, args in calls(body, 'TimerStart'):
            if len(args) == 4 and args[3].startswith('function ') and (num(args[1]) or 0) > 0:
                callbacks.add(args[3].split()[1])
        # Direct calls, in source order.
        masked = TOKEN.sub(lambda m: ' ' * len(m.group(0)), body)
        for m in re.finditer(r'\b(function\s+)?(\w+)\b', masked):
            n = m.group(2)
            if m.group(1):
                if n in callbacks:
                    walk(n, 1)
            else:
                rest = masked[m.end():]
                if n in F and re.match(r'\s*\(', rest):
                    walk(n, delayed)
        for _, args in calls(body, 'ExecuteFunc'):
            if args and len(args[0]) >= 2:
                walk(args[0][1:-1], delayed)

    walk('main', 0)
    return seen, order


def author_errors(path, files, env=None):
    env = os.environ if env is None else env
    E = []
    h = A.headers(files)
    embedded = P.record_from_wc3_files(files)
    led = P.load_ledger(path) if path else None
    if not embedded or not embedded.get('prompts'):
        return ['author_no_provenance: no prompt with agent and model is embedded in the map; log the prompt before building']
    rec = A.merge(embedded, led)
    last = rec['prompts'][-1]
    problem = A.identity_problem(last.get('agent'), last.get('model'))
    expected = A.format_author(last.get('agent'), last.get('model'))
    if problem:
        E.append('author_unknown_provenance: ' + problem)
    author = h['author'].strip()
    if author != expected:
        E.append('author_mismatch: war3map.w3i author %r does not match provenance %r' % (author, expected))
    ea, em = env.get('VIBEFORGE_AGENT', '').strip(), env.get('VIBEFORGE_MODEL', '').strip()
    if ea or em:
        if not ea or not em:
            E.append('author_env_incomplete: set both VIBEFORGE_AGENT and VIBEFORGE_MODEL')
        elif author != A.format_author(ea, em) or expected != A.format_author(ea, em):
            E.append('author_env_mismatch: map author %r / recorded %r differs from current agent/model %r'
                     % (author, expected, A.format_author(ea, em)))
    builds = [e for e in embedded.get('events', []) if e.get('type') == 'build']
    ids = [p.get('id') for p in embedded.get('prompts', [])]
    if builds:
        # The last build must have had the recorded prompt available; a later stamp alone is not a pre-build log.
        n = builds[-1].get('prompt_n_upto', 0)
        built_ids = ids[:n]
        if last.get('id') not in built_ids:
            E.append('author_prompt_not_before_build: the latest prompt was not logged before the last build; rebuild the map')
    else:
        E.append('author_no_build: provenance contains no build')
    return E


def derived_errors(path, files, source=None):
    E = []
    meta = None
    if A.DERIVED in files:
        meta = json.loads(files[A.DERIVED].decode('utf8'))
    src = None
    if source:
        src = A.headers(P.read_wc3_files(open(source, 'rb').read()))
    elif meta:
        src = meta.get('source_headers')
    if src is None:
        if A.TEST_META in files:
            E.append('derived_metadata_missing: derived test map has no record of rewritten headers; regenerate it')
        return E
    h = A.headers(files)
    for k in A.FIELDS:
        if not h[k].strip():
            E.append('derived_header_empty: %s is empty' % k)
        if k != 'author' and h[k].strip() == str(src.get(k, '')).strip():
            E.append('derived_header_inherited: %s %r is unchanged from the source map' % (k, h[k]))
    # The same agent may legitimately build both maps; the author check below ties it to the target's own prompt.
    rec = P.record_from_wc3_files(files) or {}
    if meta is not None:
        inherited = set(meta.get('source_prompt_ids', []))
        own = [p for p in rec.get('prompts', []) if p.get('id') not in inherited]
        if not own:
            E.append('derived_no_own_prompt: no prompt was logged for the derived map itself; source provenance does not count')
        src_author = str(src.get('author', '')).strip()
        if h['author'].strip() == src_author and own:
            current = A.format_author(own[-1].get('agent'), own[-1].get('model'))
            if current != h['author'].strip():
                E.append('derived_author_inherited: author %r comes from the source map' % src_author)
        if not own and h['author'].strip() == src_author:
            E.append('derived_author_inherited: author %r comes from the source map' % src_author)
    return E


def doodad_records(files):
    return CD.parse_doo(files.get('war3map.doo'), files.get('war3map.w3i'))


def showcase_errors(files):
    E = []
    b = bounds(files)
    try:
        d = doodad_records(files)
        if d['regular'] == 0:
            E.append('showcase_no_doodads: war3map.doo has no regular doodads or destructables')
    except Exception as e:
        E.append('showcase_no_doodads: %s' % e)
    parsed = None
    try:
        parsed = parse_units(files.get('war3mapUnits.doo'), files.get('war3map.w3i'))
    except Exception as e:
        E.append('showcase_units_unreadable: %s' % e)
    units = visible_units(parsed, b) if parsed else []
    placed = {u['id'] for u in units}
    if not units:
        E.append('showcase_no_units: war3mapUnits.doo has no visible model inside the playable area (start locations do not count)')
    j = strip_comments((files.get('war3map.j') or b'').decode('utf8', 'replace'))
    F = functions(j)
    meta = json.loads(files[A.DERIVED].decode('utf8')) if A.DERIVED in files else {}
    required = set(meta.get('models', []))
    for m in CREATE.finditer(j):
        for _, args in [calls(j[m.start():m.start() + 600], re.match(r'\w+', m.group(0)).group(0))[0]]:
            for arg in args:
                if re.fullmatch(r"'[ -~]{4}'", arg):
                    required.add(arg[1:-1])
                    break
    for uid in sorted(required):
        if uid not in placed:
            E.append('showcase_script_only: model %s is not preplaced in war3mapUnits.doo inside the playable area' % uid)

    flags = A.parse_w3i(files['war3map.w3i'])['flags']
    if flags & 0x2000:
        E.append('showcase_terrain_fog: war3map.w3i terrain-fog flag 0x2000 is set')

    seen, order = startup(F)
    # Initial functions first, delayed callbacks afterwards.
    ordered = [n for n in order if not seen[n]] + [n for n in order if seen[n]]

    def all_calls(name):
        return [(n, pos, args) for n in ordered for pos, args in calls(F[n], name)]

    dnc = all_calls('SetDayNightModels')
    def good_dnc(args):
        if len(args) != 2:
            return False
        vals = [a.strip('"') for a in args]
        return all(a.startswith('"') and a.endswith('"') and len(a) > 2 for a in args) and \
            not any(re.search(r'underground|dungeon|cave', v, re.I) for v in vals)
    if not dnc or not all(good_dnc(a) for _, _, a in dnc):
        E.append('showcase_daynight: SetDayNightModels with daylight terrain and unit models is missing or overridden')

    times = all_calls('SetTimeOfDay')
    if not times or not all(len(a) == 1 and num(a[0]) == 12.0 for _, _, a in times):
        E.append('showcase_time: SetTimeOfDay(12) is missing or the time is set to another hour')
    for n in ordered:
        for _, args in calls(F[n], 'SetFloatGameState'):
            if len(args) == 2 and args[0] == 'GAME_STATE_TIME_OF_DAY' and num(args[1]) != 12.0:
                E.append('showcase_time: %s changes the time of day away from 12' % n)

    for name in ('SuspendTimeOfDay', 'SetTimeOfDayScale'):
        for n, pos, args in all_calls(name):
            freeze = (name == 'SuspendTimeOfDay' and args == ['true']) or (name == 'SetTimeOfDayScale' and args and num(args[0]) == 0)
            if not freeze:
                continue
            if not seen[n]:
                E.append('showcase_freeze_before_start: %s freezes time during initialization; freeze it from a timer after the start' % n)
            elif not any(p < pos and len(a) == 1 and num(a[0]) == 12.0 for p, a in calls(F[n], 'SetTimeOfDay')):
                E.append('showcase_freeze_order: %s must call SetTimeOfDay(12) before freezing time' % n)

    for name in ('FogEnable', 'FogMaskEnable'):
        c = all_calls(name)
        if not c or not all(a == ['false'] for _, _, a in c):
            E.append('showcase_%s: %s(false) is missing or overridden' % ('fog' if name == 'FogEnable' else 'mask', name))

    if not fog_modifier_ok(F, ordered, b):
        E.append('showcase_fog_modifier: no started FOG_OF_WAR_VISIBLE fog modifier covers the playable rectangle for player 0')
    for n in ordered:
        if calls(F[n], 'FogModifierStop') or calls(F[n], 'DestroyFogModifier'):
            E.append('showcase_fog_modifier: %s stops or destroys a fog modifier' % n)
        for terrain_name in ('SetTerrainFog', 'SetTerrainFogEx'):
            for _, args in calls(F[n], terrain_name):
                if terrain_name == 'SetTerrainFog' or not args or num(args[0]) != 0:
                    E.append('showcase_terrain_fog: %s enables terrain fog in the script' % n)
    return E


def fog_modifier_ok(F, ordered, b):
    ok = False
    for n in ordered:
        body = F[n]
        assigns = {m.group(1): m.group(2).strip() for m in
                   re.finditer(r'(?:\bset\s+|\blocal\s+\w+(?:\s+array)?\s+)(\w+)\s*=\s*([^\n]+)', body)}

        def resolve(s, depth=0):
            s = s.strip()
            if depth < 5 and s in assigns and assigns[s] != s:
                return resolve(assigns[s], depth + 1)
            return s

        for _, args in calls(body, 'FogModifierStart'):
            if len(args) != 1:
                continue
            expr = resolve(args[0])
            c = calls(expr, 'CreateFogModifierRect')
            if not c or c[0][0] != 0:
                continue
            a = c[0][1]
            if len(a) != 5 or a[0] != 'Player(0)' or a[1] != 'FOG_OF_WAR_VISIBLE':
                continue
            rect = resolve(a[2])
            if rect in ('bj_mapInitialPlayableArea', 'GetWorldBounds()'):
                ok = True
                continue
            rc = calls(rect, 'Rect')
            if rc and rc[0][0] == 0 and len(rc[0][1]) == 4:
                v = [num(x) for x in rc[0][1]]
                if None not in v and v[0] <= b[0] and v[1] <= b[1] and v[2] >= b[2] and v[3] >= b[3]:
                    ok = True
    return ok


def check(path, showcase=False, source=None, env=None):
    E = []
    try:
        data = open(path, 'rb').read()
        files = P.read_wc3_files(data)
        E += author_errors(path, files, env)
        E += derived_errors(path, files, source)
        meta = json.loads(files[A.DERIVED].decode('utf8')) if A.DERIVED in files else {}
        import check_showcase_control as SC
        original = meta.get('kind') == 'showcase' or showcase or (
                not meta and not A.TEST_META in files and re.search(r'showcase', os.path.basename(path), re.I))
        if original or SC.is_showcase(path, files, showcase):
            E += showcase_errors(files)
            E += SC.errors(files)
            if data[:4] == b'HM3W':
                e = data.index(b'\0', 8)
                hf = struct.unpack_from('<i', data, e + 1)[0]
                if hf & 0x2000:
                    E.append('showcase_terrain_fog: HM3W header terrain-fog flag 0x2000 is set')
    except Exception as e:
        E.append('unreadable: %s: %s' % (type(e).__name__, e))
    return E


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('maps', nargs='+')
    ap.add_argument('--showcase', action='store_true', help='also require preplaced showcase models, doodads and daylight')
    ap.add_argument('--source', help='source map the derived map was built from')
    a = ap.parse_args(argv)
    bad = 0
    for p in a.maps:
        E = check(p, showcase=a.showcase, source=a.source)
        for e in E:
            print('FAIL %s: %s' % (p, e))
        if not E:
            print('PASS %s' % p)
        bad += bool(E)
    print('RESULT %s (%d FAIL)' % ('FAIL' if bad else 'OK', bad))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
