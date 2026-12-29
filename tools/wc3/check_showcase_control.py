#!/usr/bin/env python3
"""Blocking check: model showcases contain no tests and show labelled, freely controllable models.

Usage: python3 tools/wc3/check_showcase_control.py MAP.w3x [...] [--showcase]
Runs automatically for derived showcases, maps whose file or displayed name contains "showcase",
and maps that declare the showcase contract. --showcase forces it for any other inspection map.
tools/wc3/check_map_author.py runs this check at delivery.
"""
import argparse, json, os, re, struct, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, '..', 'lib'), os.path.join(HERE, '..', 'lib', 'wc3'), HERE]
import forge_provenance as P
import map_author as A
import check_map_author as C

CONTRACT = 'MODEL_SHOWCASE: no tests; every model is visible, labelled and freely controllable'
HIDDEN_ABILITIES = {'Aloc', 'Apiv'}
CREATE_OWNER = {
    'CreateUnit': (0, 1), 'CreateUnitAtLoc': (0, 1), 'BlzCreateUnitWithSkin': (0, 1),
    'CreateUnitAtLocSaveLast': (0, 1), 'CreateUnitAtLocByName': (0, 1),
    'BlzCreateUnitAtLocWithSkin': (0, 1), 'CreateNUnitsAtLoc': (2, 1),
    'CreateNUnitsAtLocFacingLocBJ': (2, 1),
}
FUNC = re.compile(r'(?:constant[ \t]+)?function[ \t]+(\w+)[ \t]+takes[ \t]+(.*?)[ \t]+returns\b')
IDENT_CALL = re.compile(r'\b([A-Za-z_]\w*)[ \t]*\(')
ASSIGN = re.compile(r'(?:\bset[ \t]+|\blocal[ \t]+\w+[ \t]+)([A-Za-z_]\w*(?:\[[^\]\n]*\])?)[ \t]*=[ \t]*([^\n]*)')
_STOCK = {}


def norm(s):
    return re.sub(r'[ \t\r]+', '', s or '')


def script_of(files):
    for n in ('war3map.j', 'scripts\\war3map.j'):
        if files.get(n):
            return files[n].decode('utf8', 'replace')
    return ''


def comments(j):
    return [m.group(0) for m in C.TOKEN.finditer(j) if m.group(0).startswith('//')]


def has_contract(j):
    return any(c[2:].strip() == CONTRACT for c in comments(j))


def word_showcase(s):
    return bool(re.search(r'showcase', s or '', re.I))


def is_showcase(path, files, force=False):
    meta = json.loads(files[A.DERIVED].decode('utf8')) if A.DERIVED in files else {}
    if meta.get('kind') == 'showcase' or force:
        return True
    if meta or A.TEST_META in files:
        return False
    if path and word_showcase(os.path.basename(path)):
        return True
    if has_contract(script_of(files)):
        return True
    try:
        return word_showcase(A.headers(files)['name'])
    except (ValueError, KeyError, struct.error):
        return False


def stock_data():
    sd = os.environ.get('WC3_STOCK_DATA') or os.path.join(HERE, '..', '..', 'external', 'wc3data', 'warpack-stock-data-0.0.1', 'data')
    return sd


def stock(name, key, value=None):
    path = os.path.join(stock_data(), 'units', name + '.slk')
    ck = (path, key, value)
    if ck not in _STOCK:
        out = {}
        if os.path.isfile(path):
            import slk
            for r in slk.read_slk(path):
                if r.get(key):
                    out[r[key]] = r.get(value, '') if value else True
        _STOCK[ck] = out
    return _STOCK[ck]


def objects(files, name):
    if not files.get(name):
        return {}
    sys.path.insert(0, os.path.join(HERE, 'race_testmap'))
    import objread
    return objread.read(files[name], name == 'war3map.w3a')


def item_ids(files):
    out = set(stock('itemdata', 'itemID'))
    custom_units = objects(files, 'war3map.w3u')
    out.update(objects(files, 'war3map.w3t'))
    if A.DERIVED in files:
        meta = json.loads(files[A.DERIVED].decode('utf8'))
        out.update(meta.get('items', []))
    return out - set(custom_units)


def field(mods, name):
    vals = mods.get(name)
    if not vals:
        return None
    return vals[sorted(vals)[0]]


def ability_list(v):
    if v is None:
        return set()
    return {x.strip() for x in str(v).split(',') if x.strip() and x.strip() not in ('_', '-')}


def effective(uid, custom, name, stock_values=None, default=None):
    seen = set()
    cur = uid
    while cur in custom and cur not in seen:
        seen.add(cur)
        base, mods = custom[cur]
        v = field(mods, name)
        if v is not None:
            return v
        if base == cur:
            cur = base
            break
        cur = base
    if stock_values is not None:
        return stock_values.get(cur, default)
    return default


def hidden_abilities(files):
    out = set(HIDDEN_ABILITIES)
    abilities = objects(files, 'war3map.w3a')
    changed = True
    while changed:
        changed = False
        for uid, (base, _) in abilities.items():
            if base in out and uid not in out:
                out.add(uid)
                changed = True
    return out


def placed_abilities(parsed, u):
    """Ability ids explicitly added to one preplaced unit."""
    r = C.R(u['record'])
    r.take(36 + (4 if parsed['skin'] else 0))
    r.take(1 + 4 + 2 + 8)
    v = parsed['version']
    if v >= 8:
        r.i()
        for _ in range(r.count(4)):
            r.take(8 * r.count(8))
        r.take(12 + 12)
    else:
        r.take(12)
    r.take(8 * r.count(8))
    out = set()
    for _ in range(r.count(12)):
        aid = r.take(4).decode('latin1')
        r.i()
        level = r.i()
        if level > 0:
            out.add(aid)
    return out


def mask_text(j):
    def sub(m):
        s = m.group(0)
        fill = ''.join('\n' if ch == '\n' else ' ' for ch in s)
        if s.startswith('//'):
            return fill
        return s[0] + fill[1:-1] + s[-1]
    return C.TOKEN.sub(sub, j)


class Func:
    def __init__(self, name, params):
        self.name = name
        self.params = []
        for p in params.split(','):
            bits = p.split()
            if len(bits) == 2:
                self.params.append(bits[1])
        self.lines = []
        self.line = 0

    def finish(self):
        self.body = '\n'.join(self.lines)
        self.masked = mask_text(self.body)
        self.calls = []
        for m in IDENT_CALL.finditer(self.masked):
            depth, p = 1, m.end()
            while p < len(self.masked) and depth:
                ch = self.masked[p]
                if ch == '(':
                    depth += 1
                elif ch == ')':
                    depth -= 1
                p += 1
            if depth == 0:
                self.calls.append((m.group(1), C.split_args(C.strip_comments(self.body[m.end():p - 1])), m.start()))
        self.assigns = {}
        for m in ASSIGN.finditer(self.masked):
            expr = C.strip_comments(self.body[m.start(2):m.end(2)]).strip()
            self.assigns.setdefault(norm(m.group(1)), []).append(expr)

    def get(self, name):
        return [a for n, a, _ in self.calls if n == name]


def parse_script(j):
    F = {}
    cur = None
    masked = mask_text(j)
    for no, (line, ml) in enumerate(zip(j.split('\n'), masked.split('\n')), 1):
        s = ml.strip()
        if cur is None:
            m = FUNC.match(s)
            if m:
                cur = Func(m.group(1), m.group(2))
                cur.line = no
                if cur.name in F:
                    # Duplicate function names are invalid JASS; keep both for inspection.
                    F[cur.name + '#%d' % no] = cur
                else:
                    F[cur.name] = cur
        elif re.match(r'endfunction\b', s):
            cur.finish()
            cur = None
        else:
            cur.lines.append(line)
    if cur is not None:
        cur.finish()
    return F


def startup(F):
    seen, todo = set(), ['main']
    while todo:
        n = todo.pop()
        if n in seen or n not in F:
            continue
        seen.add(n)
        f = F[n]
        for name, _, _ in f.calls:
            if name in F:
                todo.append(name)
        for m in re.finditer(r'\bfunction[ \t]+(\w+)', f.masked):
            todo.append(m.group(1))
        for a in f.get('ExecuteFunc'):
            if a and len(a[0]) >= 2:
                todo.append(a[0][1:-1])
    return seen


def player0(s):
    return norm(s) in ('Player(0)', 'ConvertedPlayer(1)')


def arg(a, i):
    return a[i].strip() if len(a) > i else ''


def nonempty_text(s):
    s = s.strip()
    if not s or s == 'null':
        return False
    if re.fullmatch(r'"(?:\\.|[^"\\])*"', s):
        inner = re.sub(r'\|[cC][0-9a-fA-F]{8}|\|[rR]', '', s[1:-1])
        return bool(inner.strip())
    return True


def label_sites(f, F):
    """Return (unit expression, tagged) pairs for complete, permanent unit-following labels."""
    out = []
    tags = {}
    for var, vals in f.assigns.items():
        if any(norm(v) == 'CreateTextTag()' for v in vals):
            tags[var] = True
    for t in tags:
        texts = [a for a in f.get('SetTextTagText') if norm(arg(a, 0)) == t]
        positions = [a for a in f.get('SetTextTagPosUnit') if norm(arg(a, 0)) == t]
        permanent = [a for a in f.get('SetTextTagPermanent') if norm(arg(a, 0)) == t]
        if not texts or not positions or not permanent:
            continue
        good_text = all(len(a) == 3 and nonempty_text(a[1]) and
                        (C.num(a[2]) is not None and C.num(a[2]) > 0) for a in texts)
        if good_text and all(len(a) == 2 and norm(a[1]) == 'true' for a in permanent):
            for a in positions:
                if len(a) >= 2:
                    out.append(norm(a[1]))
    return out


def labelled_units(f, F, depth=0):
    """Unit expressions labelled by this function, directly or through a helper."""
    out = list(label_sites(f, F))
    if depth > 4:
        return out
    for name, args, _ in f.calls:
        if name not in F or name == f.name:
            continue
        helper = F[name]
        if not any(n == 'SetTextTagPosUnit' or n in F for n, _, _ in helper.calls):
            continue
        sites = labelled_units(helper, F, depth + 1)
        for i, p in enumerate(helper.params):
            if p in sites and i < len(args):
                out.append(norm(args[i]))
    return out


def resolves_to(f, expr, predicate, depth=0):
    expr = norm(expr)
    if predicate(expr):
        return True
    if depth >= 4 or expr not in f.assigns:
        return False
    vals = [norm(v) for v in f.assigns[expr] if norm(v) != 'null']
    return bool(vals) and any(resolves_to(f, v, predicate, depth + 1) for v in vals) and all(
        v == expr or resolves_to(f, v, predicate, depth + 1) for v in vals)


def full_rect(f, expr, b):
    def ok(v):
        if v in ('GetWorldBounds()', 'bj_mapInitialPlayableArea'):
            return True
        m = re.fullmatch(r'Rect\((.*)\)', v)
        if not m:
            return False
        vals = [C.num(x) for x in m.group(1).split(',')]
        return len(vals) == 4 and None not in vals and vals[0] <= b[0] and vals[1] <= b[1] and vals[2] >= b[2] and vals[3] >= b[3]
    return resolves_to(f, expr, ok)


def model_ids_of(f, expr):
    """Unit types represented by an individual-label expression."""
    out = set()

    def scan(v, depth=0):
        v = norm(v)
        m = re.fullmatch(r"gg_unit_(.{4})_\d+", v)
        if m:
            out.add(m.group(1))
        for name, (oi, ui) in CREATE_OWNER.items():
            if v.startswith(name + '('):
                inner = v[len(name) + 1:-1]
                a = C.split_args(inner)
                u = arg(a, ui)
                if re.fullmatch(r"'[ -~]{4}'", u):
                    out.add(u[1:-1])
        if depth < 4 and v in f.assigns:
            for x in f.assigns[v]:
                if norm(x) != v:
                    scan(x, depth + 1)
    scan(expr)
    return out


def label_errors(F, seen, units, b):
    E = []
    universal = False
    labelled = set()
    for n in sorted(seen):
        f = F[n]
        sites = labelled_units(f, F)
        for s in sites:
            labelled.update(model_ids_of(f, s))
        enums = []
        for a in f.get('GroupEnumUnitsInRect'):
            if len(a) == 3 and norm(a[2]) == 'null' and full_rect(f, a[1], b):
                enums.append(norm(a[0]))
        for a in f.get('GroupEnumUnitsOfPlayer'):
            if len(a) == 3 and player0(a[1]) and norm(a[2]) == 'null':
                enums.append(norm(a[0]))
        if not enums:
            continue
        for g in enums:
            first = lambda v, g=g: v == 'FirstOfGroup(%s)' % g
            for s in sites:
                if resolves_to(f, s, first) and len(f.get('GroupRemoveUnit')) > 0 and f.get('GroupRemoveUnit')[0] and \
                        any(norm(arg(a, 0)) == g for a in f.get('GroupRemoveUnit')):
                    universal = True
            for a in f.get('ForGroup'):
                if len(a) == 2 and norm(a[0]) == g:
                    m = re.fullmatch(r'function\s+(\w+)', a[1].strip())
                    if m and m.group(1) in F:
                        cb = F[m.group(1)]
                        for s in labelled_units(cb, F):
                            if resolves_to(cb, s, lambda v: v == 'GetEnumUnit()'):
                                universal = True
    if not universal:
        missing = sorted({u['id'] for u in units} - labelled)
        if missing or not units:
            E.append('showcase_labels: no permanent, unit-following name label for every model' +
                     (' (missing: %s)' % ', '.join(missing) if missing else ''))

    for n, f in F.items():
        for name, a, _ in f.calls:
            bad = False
            if name == 'DestroyTextTag':
                bad = True
            elif name in ('SetTextTagVisibility', 'SetTextTagPermanent'):
                bad = norm(arg(a, 1)) != 'true'
            elif name == 'SetTextTagColor':
                alpha = C.num(arg(a, 4))
                bad = alpha is None or alpha <= 0
            elif name == 'SetTextTagText':
                bad = not nonempty_text(arg(a, 1)) or C.num(arg(a, 2)) is None or C.num(arg(a, 2)) <= 0
            if bad:
                E.append('showcase_labels: %s in %s hides, removes or expires a model label' % (name, n))
    return E


def action_error(name, a, hidden):
    """Return an error code when a call prevents calm, free inspection."""
    def not_false(i):
        return norm(arg(a, i)) != 'false'

    def not_true(i):
        return norm(arg(a, i)) != 'true'

    def num_le(i, limit):
        v = C.num(arg(a, i))
        return v is None or v <= limit

    if name in ('PauseUnit', 'BlzPauseUnitEx') and not_false(1):
        return 'showcase_paused'
    if name in ('PauseUnitBJ', 'PauseAllUnitsBJ', 'PauseGame') and not_false(0):
        return 'showcase_paused'
    if name == 'SetUnitTimeScale' and num_le(1, 0):
        return 'showcase_paused'
    if name == 'SetUnitTimeScalePercent' and num_le(1, 0):
        return 'showcase_paused'
    if name in ('EnableUserControl', 'EnableUserUI', 'ShowInterface') and not_true(0):
        return 'showcase_no_control'
    if name in ('CinematicModeBJ', 'CinematicModeExBJ') and not_false(0):
        return 'showcase_no_control'
    if name in ('SetCameraTargetController', 'SetCameraTargetControllerNoZForPlayer',
                'SetCameraTargetControllerBJ', 'SetCameraTargetControllerNoZForPlayerBJ'):
        return 'showcase_no_control'
    if name == 'SetUnitMoveSpeed':
        v = C.num(arg(a, 1))
        if v is not None and v <= 0:
            return 'showcase_no_control'
    if name == 'SetUnitOwner' and not player0(arg(a, 1)):
        return 'showcase_owner'
    if name in CREATE_OWNER:
        owner, ui = CREATE_OWNER[name]
        if not player0(arg(a, owner)):
            return 'showcase_owner'
    if name == 'ShowUnit' and not_true(1):
        return 'showcase_hidden'
    if name == 'ShowUnitHide':
        return 'showcase_hidden'
    if name == 'SetUnitVertexColor':
        v = C.num(arg(a, 4))
        if v is None or v < 255:
            return 'showcase_hidden'
    if name == 'SetUnitVertexColorBJ':
        v = C.num(arg(a, 4))
        if v is None or v > 0:
            return 'showcase_hidden'
    if name == 'SetUnitScale' and any(num_le(i, 0) for i in (1, 2, 3)):
        return 'showcase_hidden'
    if name in ('RemoveUnit', 'KillUnit', 'ReplaceUnitBJ', 'ReplaceUnitAtLocBJ'):
        return 'showcase_hidden'
    if name == 'UnitAddAbility' and arg(a, 1).strip("'") in hidden:
        return 'showcase_hidden'
    if name == 'UnitAddAbilityBJ' and arg(a, 0).strip("'") in hidden:
        return 'showcase_hidden'
    if name in ('FogEnable', 'FogMaskEnable') and not_false(0):
        return 'showcase_hidden'
    if name in ('FogModifierStop', 'DestroyFogModifier'):
        return 'showcase_hidden'
    if name in ('PreloadGenStart', 'PreloadGenEnd', 'DialogCreate', 'DialogDisplay',
                'DialogDisplayBJ', 'CustomVictoryBJ', 'CustomDefeatBJ', 'EndGame',
                'SetCinematicScene'):
        return 'showcase_test_or_scene'
    return None


REASONS = {
    'showcase_paused': 'pauses a model or freezes its animation',
    'showcase_no_control': 'takes control of units, interface or camera away from the player',
    'showcase_owner': 'gives a model to someone other than player 0',
    'showcase_hidden': 'hides or removes a model, or restores fog',
    'showcase_test_or_scene': 'runs a test, dialog, cinematic or game-ending action',
}


def references(F, target):
    out = []
    pat = re.compile(r'\b' + re.escape(target) + r'\b')
    for n, f in F.items():
        if pat.search(f.masked):
            out.append(n)
    return out


def owner_ok(F, n, expr, stack=()):
    """True for player 0, aliases of player 0, and parameters every caller sets to player 0."""
    expr = norm(expr)
    if player0(expr):
        return True
    key = (n, expr)
    if key in stack or len(stack) > 6 or n not in F:
        return False
    stack = stack + (key,)
    f = F[n]
    if expr in f.params:
        i = f.params.index(expr)
        if expr in f.assigns:
            return False
        callers = []
        for other, g in F.items():
            for a in g.get(n):
                callers.append((other, arg(a, i)))
            for m in re.finditer(r'\bfunction[ \t]+' + re.escape(n) + r'\b', g.masked):
                return False
        # An unreferenced helper cannot change ownership during play.
        return all(owner_ok(F, other, value, stack) for other, value in callers)
    if expr in f.assigns:
        vals = [v for v in f.assigns[expr] if norm(v) != 'null']
        return bool(vals) and all(owner_ok(F, n, v, stack) for v in vals)
    return False


def errors(files):
    E = []
    j = script_of(files)
    if not j:
        return ['showcase_control_script: showcase needs a JASS script to verify visibility, labels and control']
    if files.get('war3map.lua'):
        E.append('showcase_control_script: showcase also contains war3map.lua, which this check cannot verify')
    if not has_contract(j):
        E.append('showcase_contract: declare the showcase with the comment // ' + CONTRACT)

    F = parse_script(j)
    seen = startup(F)
    b = C.bounds(files)
    hidden = hidden_abilities(files)
    items = item_ids(files)
    parsed = C.parse_units(files.get('war3mapUnits.doo'), files.get('war3map.w3i'))
    models = [u for u in parsed['units'] if u['id'] != 'sloc' and u['id'] not in items]

    for u in models:
        if u['owner'] != 0:
            E.append('showcase_owner: preplaced model %s belongs to player %d; give it to player 0' % (u['id'], u['owner']))
        if not C.inside(u, b) or not all(x > 0 and x < float('inf') for x in u['scale']):
            E.append('showcase_hidden: preplaced model %s is outside the playable area or has an invalid scale' % u['id'])
    if not models:
        E.append('showcase_hidden: no showcase model is preplaced')

    if A.TEST_META in files:
        E.append('showcase_test_or_scene: the map carries test-map metadata')
    for n, f in F.items():
        if re.match(r'(?:TT|TTD|RT|AIT)_', n) or re.search(r'(?:^|_)(?:RunTests?|RunTest|TestResults|MainRun)(?:_|$)|^(?:RunTests?|RunAllTests)$', n):
            E.append('showcase_test_or_scene: test harness function %s is present; keep tests in a separate test map' % n)
        for name, a, _ in f.calls:
            a = list(a)
            owner_index = CREATE_OWNER[name][0] if name in CREATE_OWNER else (1 if name == 'SetUnitOwner' else None)
            if owner_index is not None and owner_index < len(a) and not player0(a[owner_index]):
                if owner_ok(F, n, a[owner_index]):
                    a[owner_index] = 'Player(0)'
            code = action_error(name, a, hidden)
            if code:
                E.append('%s: %s(%s) in %s %s' % (code, name, ', '.join(a), n, REASONS[code]))

    try:
        h = A.headers(files)
        for k in ('name', 'description', 'players'):
            if re.search(r'\b(?:automatic\s+(?:\w+\s+)?test|trigger\s+test|chapter\s+test|test\s+results|unit\s+test)\b', h[k], re.I):
                E.append('showcase_test_or_scene: map %s describes a test: %r' % (k, h[k]))
    except (ValueError, KeyError, struct.error) as e:
        E.append('showcase_control_script: cannot read map headers: %s' % e)

    for name in ('FogEnable', 'FogMaskEnable'):
        if not any(F[n].get(name) for n in seen):
            E.append('showcase_hidden: %s(false) is missing at startup' % name)
    fog = C.fog_modifier_ok(dict((n, F[n].body) for n in seen), sorted(seen), b)
    if not fog:
        E.append('showcase_hidden: no started FOG_OF_WAR_VISIBLE fog modifier covers the playable rectangle for player 0')

    custom = objects(files, 'war3map.w3u')
    stock_ab = stock('unitabilities', 'unitAbilID', 'abilList')
    removed = set()
    for n in seen:
        f = F[n]
        for a in f.get('UnitRemoveAbility'):
            removed.add(arg(a, 1).strip("'"))
        for a in f.get('UnitRemoveAbilityBJ'):
            removed.add(arg(a, 0).strip("'"))

    for uid in sorted({u['id'] for u in models}):
        abilities = ability_list(effective(uid, custom, 'uabi', stock_ab, ''))
        for u in models:
            if u['id'] == uid:
                abilities |= placed_abilities(parsed, u)
        bad = sorted((abilities & hidden) - removed)
        if bad:
            E.append('showcase_hidden: model %s has %s, which makes it invisible or unselectable' % (uid, ', '.join(bad)))
        name = effective(uid, custom, 'unam')
        if name is not None:
            val = str(name)
            if files.get('war3map.wts') and val.startswith('TRIGSTR_'):
                import mapstrings
                val = mapstrings.resolve(val, mapstrings.parse_wts(files['war3map.wts'])) or ''
            if not val.strip():
                E.append('showcase_labels: model %s has an empty unit name' % uid)
        model = effective(uid, custom, 'umdl')
        if model is not None and not str(model).strip():
            E.append('showcase_hidden: model %s has an empty model path' % uid)
        scale = effective(uid, custom, 'usca')
        if scale is not None and (C.num(str(scale)) is None or float(scale) <= 0):
            E.append('showcase_hidden: model %s has a non-positive model scale' % uid)

    # Removal must cover every displayed model, not only one arbitrary unit.
    required_removal = set()
    for u in models:
        ab = ability_list(effective(u['id'], custom, 'uabi', stock_ab, '')) | placed_abilities(parsed, u)
        required_removal |= ab & hidden
    for ability in sorted(required_removal & removed):
        if not universal_removal(F, seen, ability, b):
            E.append('showcase_hidden: removal of %s does not apply to every showcased model' % ability)

    E += label_errors(F, seen, models, b)
    return list(dict.fromkeys(E))


def universal_removal(F, seen, ability, b):
    for n in seen:
        f = F[n]
        groups = []
        for a in f.get('GroupEnumUnitsInRect'):
            if len(a) == 3 and norm(a[2]) == 'null' and full_rect(f, a[1], b):
                groups.append(norm(a[0]))
        for a in f.get('GroupEnumUnitsOfPlayer'):
            if len(a) == 3 and player0(a[1]) and norm(a[2]) == 'null':
                groups.append(norm(a[0]))
        for g in groups:
            targets = []
            for a in f.get('UnitRemoveAbility'):
                if arg(a, 1).strip("'") == ability:
                    targets.append((f, norm(arg(a, 0))))
            for a in f.get('UnitRemoveAbilityBJ'):
                if arg(a, 0).strip("'") == ability:
                    targets.append((f, norm(arg(a, 1))))
            for fn, target in targets:
                if resolves_to(fn, target, lambda v, g=g: v == 'FirstOfGroup(%s)' % g):
                    return True
            for a in f.get('ForGroup'):
                if len(a) == 2 and norm(a[0]) == g:
                    m = re.fullmatch(r'function\s+(\w+)', a[1].strip())
                    if m and m.group(1) in F:
                        cb = F[m.group(1)]
                        for x in cb.get('UnitRemoveAbility'):
                            if arg(x, 1).strip("'") == ability and resolves_to(cb, norm(arg(x, 0)), lambda v: v == 'GetEnumUnit()'):
                                return True
    return False


def check(path, showcase=False):
    try:
        files = P.read_wc3_files(open(path, 'rb').read())
        if not is_showcase(path, files, showcase):
            return []
        return errors(files)
    except Exception as e:
        return ['unreadable: %s: %s' % (type(e).__name__, e)]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('maps', nargs='+')
    ap.add_argument('--showcase', action='store_true', help='treat every given map as a model showcase')
    a = ap.parse_args(argv)
    bad = 0
    for p in a.maps:
        E = check(p, showcase=a.showcase)
        for e in E:
            print('FAIL %s: %s' % (p, e))
        if not E:
            print('PASS %s' % p)
        bad += bool(E)
    print('RESULT %s (%d FAIL)' % ('FAIL' if bad else 'OK', bad))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
