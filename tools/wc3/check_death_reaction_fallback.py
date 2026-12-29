#!/usr/bin/env python3
"""Death reactions that vanish when their speakers are dead (WC3-DEATH-REACTION-FALLBACK, issue #125).

Reads death triggers (generic player-unit deaths and dedicated unit deaths). For each named unit, unit type or
dedicated trigger, it runs the handler with every killable dialogue speaker unavailable. If that reaction uses
speaker-dependent dialogue and some path then shows nothing, the check FAILs. A fallback is a non-dialogue signal
(text, quest change, minimap ping), a unit-type/narrator transmission, or victory/defeat.
Deaths without dialogue reactions (minor creeps, drops) are not affected.
Exemption: // DEATH_REACTION_OK <unit, type code or handler> :: reason (in war3map.j or Design_Note*.md) -> WARN.
Static check only; it does not prove in-game behaviour.
Usage: check_death_reaction_fallback.py MAP.w3x|war3map.j
"""
import glob
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

DYING = '@dying'
UNIT_DIALOGUE = {
    'TransmissionFromUnitWithNameBJ': 1,
    'PlayDialogueFromSpeakerEx': 1,
    'StorySay': 0,
    'StoryLine': 0,
}
TYPE_DIALOGUE = {
    'TransmissionFromUnitTypeWithNameBJ': 6,
    'PlayDialogueFromSpeakerTypeEx': 3,
    'StorySayType': 3,
    'DoTransmissionBasicsXYBJ': 6,
    'SetCinematicScene': 3,
}
# Independent signals: function -> argument index that must not be empty/false, or None.
SIGNALS = {
    'DisplayTimedTextToPlayer': 4,
    'DisplayTextToPlayer': 3,
    'DisplayTimedTextToForce': 2,
    'DisplayTextToForce': 1,
    'QuestMessageBJ': 2,
    'QuestSetTitle': 1,
    'QuestSetDescription': 1,
    'QuestSetDescriptionBJ': 1,
    'QuestItemSetDescription': 1,
    'QuestItemSetDescriptionBJ': 1,
    'QuestSetDiscovered': 1,
    'QuestSetCompleted': 1,
    'QuestSetFailed': 1,
    'QuestSetEnabled': 1,
    'QuestSetEnabledBJ': 0,
    'QuestItemSetCompleted': 1,
    'CreateQuestBJ': 1,
    'FlashQuestDialogButton': None,
    'FlashQuestDialogButtonBJ': None,
    'PingMinimap': None,
    'PingMinimapEx': None,
    'PingMinimapForForce': None,
    'PingMinimapLocForForce': None,
    'PingMinimapForPlayer': None,
    'PingMinimapLocForPlayer': None,
    'PingMinimapForForceEx': None,
    'PingMinimapLocForForceEx': None,
    'CustomVictoryBJ': None,
    'CustomDefeatBJ': None,
    'EndGame': None,
}
# Library quest helpers always publish a quest change and a quest message.
QUEST_HELPERS = {'SQ_New', 'SQ_Progress', 'SQ_ItemDone', 'SQ_Done', 'SQ_Fail'}
EVENTS = re.compile(r'\b(GetTriggerUnit|GetDyingUnit|GetTriggerWidget)\s*\(\s*\)')
TOKEN = re.compile(r'"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'|[A-Za-z_]\w*|\d+(?:\.\d+)?|\.\d+|==|!=|<=|>=|[^\s]')
REF = r'[A-Za-z_]\w*(?:\s*\[[^\[\]]+\])?'


def strip_comments(text):
    out = []
    for line in text.replace('\r\n', '\n').split('\n'):
        q = None
        cut = len(line)
        i = 0
        while i < len(line):
            c = line[i]
            if q:
                if c == '\\':
                    i += 2
                    continue
                if c == q:
                    q = None
            elif c in '"\'':
                q = c
            elif line.startswith('//', i):
                cut = i
                break
            i += 1
        out.append(line[:cut])
    return out


def split_args(s):
    if not s.strip():
        return []
    out, d, cur = [], 0, ''
    for t in TOKEN.findall(s):
        if t in ('(', '['):
            d += 1
        elif t in (')', ']'):
            d -= 1
        if t == ',' and d == 0:
            out.append(cur)
            cur = ''
        else:
            cur += (' ' if cur else '') + t
    out.append(cur)
    return [norm(x) for x in out]


def norm(s):
    """Canonical spacing outside strings."""
    out = ''
    for t in TOKEN.findall(s or ''):
        if out and ((re.match(r'\w', t[0]) and re.match(r'\w', out[-1]))):
            out += ' '
        out += t
    return out


def calls(s):
    """All calls in an expression, outer calls first: [(name, args)]."""
    toks = TOKEN.findall(s)
    out = []
    for i, t in enumerate(toks[:-1]):
        if re.match(r'[A-Za-z_]', t) and toks[i + 1] == '(':
            d = 0
            for j in range(i + 1, len(toks)):
                if toks[j] == '(':
                    d += 1
                elif toks[j] == ')':
                    d -= 1
                    if d == 0:
                        out.append((t, split_args(' '.join(toks[i + 2:j]))))
                        break
    return out


def subst(expr, env):
    expr = EVENTS.sub(DYING, expr)

    def rep(m):
        t = m.group(0)
        return env.get(t, t)
    return re.sub(r'"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'|@[A-Za-z_]\w*|[A-Za-z_]\w*', rep, expr)


def parse_block(lines, i=0, stops=()):
    nodes = []
    while i < len(lines):
        n, s = lines[i]
        w = s.split(None, 1)[0] if s else ''
        if w in stops:
            return nodes, i
        if w == 'if':
            branches = []
            other = []
            cond = re.sub(r'\s+then\s*$', '', s[2:].strip())
            body, i = parse_block(lines, i + 1, ('elseif', 'else', 'endif'))
            branches.append((cond, body))
            while i < len(lines):
                n2, s2 = lines[i]
                w2 = s2.split(None, 1)[0]
                if w2 == 'elseif':
                    c2 = re.sub(r'\s+then\s*$', '', s2[6:].strip())
                    b2, i = parse_block(lines, i + 1, ('elseif', 'else', 'endif'))
                    branches.append((c2, b2))
                elif w2 == 'else':
                    other, i = parse_block(lines, i + 1, ('endif',))
                elif w2 == 'endif':
                    i += 1
                    break
                else:
                    break
            nodes.append(('if', branches, other, n))
        elif w == 'loop':
            body, i = parse_block(lines, i + 1, ('endloop',))
            nodes.append(('loop', body, n))
            i += 1
        else:
            nodes.append(('stmt', s, n))
            i += 1
    return nodes, i


class Expr:
    def __init__(self, text, atom):
        self.t = TOKEN.findall(text)
        self.i = 0
        self.atom = atom

    def peek(self):
        return self.t[self.i] if self.i < len(self.t) else None

    def take(self):
        t = self.peek()
        self.i += 1
        return t

    def wrapped(self, ts):
        if len(ts) < 2 or ts[0] != '(' or ts[-1] != ')':
            return False
        d = 0
        for k, t in enumerate(ts):
            if t == '(':
                d += 1
            elif t == ')':
                d -= 1
                if d == 0 and k != len(ts) - 1:
                    return False
        return True

    def run(self):
        ts = self.t
        while self.wrapped(ts):
            ts = ts[1:-1]
        for op in ('or', 'and'):
            parts, cur, d = [], [], 0
            for t in ts:
                if t in ('(', '['):
                    d += 1
                elif t in (')', ']'):
                    d -= 1
                if t == op and d == 0:
                    parts.append(cur)
                    cur = []
                else:
                    cur.append(t)
            if parts:
                parts.append(cur)
                vals = [Expr(' '.join(p), self.atom).run() for p in parts]
                if op == 'and':
                    if any(v is False for v in vals):
                        return False
                    return True if all(v is True for v in vals) else None
                if any(v is True for v in vals):
                    return True
                return False if all(v is False for v in vals) else None
        if ts and ts[0] == 'not':
            v = Expr(' '.join(ts[1:]), self.atom).run()
            return None if v is None else not v
        s = norm(' '.join(ts))
        if s == 'true':
            return True
        if s == 'false':
            return False
        m = re.fullmatch(r'(.+?)(==|!=)(true|false)', s)
        if m:
            v = Expr(m.group(1), self.atom).run()
            if v is None:
                return None
            want = m.group(3) == 'true'
            return (v == want) if m.group(2) == '==' else (v != want)
        return self.atom(s)



_STRUCTURES = None

def stock_structures():
    global _STRUCTURES
    if _STRUCTURES is None:
        _STRUCTURES = {}
        roots = [os.environ.get('WC3_STOCK_DATA', ''),
                 os.path.join(HERE, '..', '..', 'external', 'wc3data', 'warpack-stock-data-0.0.1', 'data')]
        for root in roots:
            path = os.path.join(root, 'units', 'unitbalance.slk') if root else ''
            if path and os.path.isfile(path):
                sys.path.insert(0, os.path.join(HERE, '..', 'lib', 'wc3'))
                try:
                    import slk
                    for row in slk.read_slk(path):
                        code = row.get('unitBalanceID')
                        if code:
                            _STRUCTURES[code] = str(row.get('isbldg', '0')) == '1'
                except (OSError, ValueError, KeyError):
                    pass
                break
    return _STRUCTURES


class Analyzer:
    def __init__(self, j):
        self.raw = j.replace('\r\n', '\n')
        clean = strip_comments(self.raw)
        self.clean = '\n'.join(clean)
        self.units = set()
        for gm in re.finditer(r'^\s*globals\s*$(.*?)^\s*endglobals', self.clean, re.M | re.S):
            for m in re.finditer(r'^\s*unit\s+(?:array\s+)?(\w+)', gm.group(1), re.M):
                self.units.add(m.group(1))
        self.f = {}
        cur = None
        for n, line in enumerate(clean, 1):
            s = line.strip()
            m = re.match(r'(?:constant\s+)?function\s+(\w+)\s+takes\s+(.*?)\s+returns\s+(\w+)', s)
            if m:
                params = []
                if m.group(2) != 'nothing':
                    for p in m.group(2).split(','):
                        params.append(tuple(p.split()[-2:]))
                cur = dict(name=m.group(1), params=params, ret=m.group(3), lines=[], line=n, body=None)
                self.f[m.group(1)] = cur
            elif s == 'endfunction' and cur is not None:
                cur = None
            elif cur is not None and s:
                cur['lines'].append((n, s))
        self._expr = {}
        self.triggers = {}
        self.custom_bases = {}
        self.custom_heroes = {}
        self.custom_buildings = {}
        self.unit_types = {}
        self._unit_types()
        self._bindings()
        self._relevant()

    def _unit_types(self):
        """Record which unit type each global unit is created as, and its owner, when the script says so."""
        self.unit_owners = {}
        creators = {
            'CreateUnit': (0, 1), 'BlzCreateUnitWithSkin': (0, 1),
            'CreateUnitAtLoc': (0, 1), 'BlzCreateUnitAtLocWithSkin': (0, 1),
            'CreateUnitAtLocSaveLast': (0, 1), 'gg_unit_create': None,
        }
        unknown = set()
        for name, f in self.f.items():
            last_saved = None
            for _, line in f['lines']:
                for c, a in calls(line):
                    if c == 'CreateNUnitsAtLoc' and len(a) >= 3:
                        last_saved = (a[1], a[2])
                m = re.match(r'set\s+(' + REF + r')\s*=\s*(.+)$', line)
                if not m:
                    continue
                u = norm(m.group(1))
                if self.unit_base_static(u) not in self.units:
                    continue
                val = norm(m.group(2))
                if val == 'null':
                    continue
                owner = typ = None
                cs = calls(val)
                if cs:
                    c, a = cs[0]
                    spec = creators.get(c)
                    if spec and val.startswith(c + '(') and len(a) > max(spec):
                        owner, typ = a[spec[0]], a[spec[1]]
                elif val == 'bj_lastCreatedUnit' and last_saved:
                    owner, typ = last_saved
                elif val in self.unit_types:
                    known = self.unit_types[val]
                    if len(known) == 1:
                        typ = next(iter(known))
                    ow = self.unit_owners.get(val, set())
                    if len(ow) == 1:
                        owner = next(iter(ow))
                tm = re.fullmatch(r"'(.{4})'", typ or '')
                if tm:
                    self.unit_types.setdefault(u, set()).add(tm.group(1))
                    if owner is not None:
                        self.unit_owners.setdefault(u, set()).add(norm(owner))
                else:
                    unknown.add(u)
        # Morphing can change the type; then do not assume the creation type.
        for m in re.finditer(r'\b(?:ReplaceUnit|ReplaceUnitBJ|ReplaceUnitAtLoc|BlzReplaceUnitWithSkin)\s*\(\s*(' + REF + r')', self.clean):
            unknown.add(norm(m.group(1)))
        for u in unknown:
            self.unit_types.pop(u, None)
            self.unit_owners.pop(u, None)

    @staticmethod
    def unit_base_static(u):
        return re.split(r'\[', u)[0].strip()

    def body(self, name):
        f = self.f[name]
        if f['body'] is None:
            f['body'] = parse_block(f['lines'])[0]
        return f['body']

    def _bindings(self):
        """Resolve local trigger variables sequentially: World Editor and generated maps reuse the same local name."""
        self.handlers = []
        self.fn_triggers = {}
        for name, f in self.f.items():
            if name.startswith(('TT_', 'TTcb_')):
                continue
            local = set()
            scope = {}
            mapping = self.fn_triggers.setdefault(name, {})
            count = 0
            for n, s in f['lines']:
                lm = re.match(r'local\s+trigger\s+(?:array\s+)?(\w+)', s)
                if lm:
                    local.add(lm.group(1))

                def key(t):
                    if t in local:
                        return scope.get(t, '%s::%s' % (name, t))
                    return t

                sm = re.match(r'(?:local\s+trigger\s+(\w+)|set\s+(\w+))\s*=\s*(.+)$', s)
                if sm:
                    v = sm.group(1) or sm.group(2)
                    if 'CreateTrigger' in sm.group(3):
                        count += 1
                        if v in local:
                            scope[v] = '%s::%s#%d' % (name, v, count)
                        t = key(v)
                        self.triggers[t] = dict(actions=[], conditions=[], events=[], lines=[], fn=name)
                    elif v in local or v in self.triggers:
                        src = key(sm.group(3).strip())
                        if src in self.triggers:
                            if v in local:
                                scope[v] = src
                for c, a in calls(s):
                    if not a:
                        continue
                    if c.startswith('TriggerRegister'):
                        t = key(a[0])
                        mapping[(n, a[0])] = t
                        tr = self.triggers.setdefault(t, dict(actions=[], conditions=[], events=[], lines=[], fn=name))
                        tr['events'].append((c, a))
                    elif c in ('TriggerAddAction', 'TriggerAddCondition', 'TriggerAddFilter'):
                        t = key(a[0])
                        fn = re.findall(r'\bfunction\s+(\w+)', s)
                        if fn:
                            tr = self.triggers.setdefault(t, dict(actions=[], conditions=[], events=[], lines=[], fn=name))
                            tr['actions' if c == 'TriggerAddAction' else 'conditions'].append(fn[0])
                    elif c in ('TriggerExecute', 'ConditionalTriggerExecute', 'TriggerExecuteBJ', 'EnableTrigger'):
                        t = key(a[0])
                        mapping[(n, a[0])] = t
        for t, tr in self.triggers.items():
            deaths = []
            generic = False
            for c, a in tr['events']:
                joined = ','.join(a)
                if re.search(r'\bEVENT_PLAYER_UNIT_DEATH\b', joined):
                    generic = True
                elif re.search(r'\bEVENT_UNIT_DEATH\b', joined) and len(a) >= 2:
                    deaths.append(a[1])
            if generic or deaths:
                for act in tr['actions']:
                    if act in self.f and not act.startswith(('TT_', 'DF_')):
                        self.handlers.append((t, act, None if generic else deaths))

    def trigger_for(self, fn, line, t):
        t = t.strip()
        k = self.fn_triggers.get(fn, {}).get((line, t), t)
        return self.triggers.get(k)

    def linked(self, fn, line, c, a):
        """Functions started by an indirect call."""
        out = []
        if c == 'ExecuteFunc' and a:
            m = re.fullmatch(r'"(\w+)"', a[0])
            if m:
                out.append(m.group(1))
        elif c in ('TriggerExecute', 'ConditionalTriggerExecute', 'TriggerExecuteBJ', 'EnableTrigger') and a:
            tr = self.trigger_for(fn, line, a[0])
            if tr:
                if c != 'EnableTrigger' or any('Timer' in e[0] for e in tr['events']):
                    out += [x for x in tr['actions'] if x in self.f]
        elif c in ('TimerStart', 'ForGroup', 'ForForce'):
            for x in a:
                m = re.fullmatch(r'function\s+(\w+)', x)
                if m:
                    out.append(m.group(1))
        return out

    def primitive(self, c):
        if c in UNIT_DIALOGUE or c in TYPE_DIALOGUE:
            return True
        if c in SIGNALS and c not in self.f:
            return True
        return False

    def _relevant(self):
        deps = {}
        direct = set()
        for name, f in self.f.items():
            ds = set()
            for n, s in f['lines']:
                for c, a in calls(s):
                    if self.primitive(c) or c in QUEST_HELPERS:
                        direct.add(name)
                    if c in self.f:
                        ds.add(c)
                    ds.update(x for x in self.linked(name, n, c, a) if x in self.f)
            deps[name] = ds
        rev = {}
        for a, bs in deps.items():
            for b in bs:
                rev.setdefault(b, set()).add(a)
        todo = list(direct)
        rel = set(direct)
        while todo:
            b = todo.pop()
            for a in rev.get(b, ()):
                if a not in rel:
                    rel.add(a)
                    todo.append(a)
        self.relevant = rel

    # ---- boolean predicates ----
    def alive_helper(self, c, seen=()):
        """(parameter index, True if the helper means alive) for boolean helpers such as Alive(u)."""
        if c in seen or c not in self.f:
            return None
        f = self.f[c]
        if f['ret'] != 'boolean' or not f['params']:
            return None
        text = '\n'.join(s for _, s in f['lines'])
        if not re.search(r'IsUnitAliveBJ|IsUnitDeadBJ|UnitIsDeadBJ|UnitAlive|GetWidgetLife|UNIT_TYPE_DEAD|UNIT_STATE_LIFE|Alive\s*\(', text):
            return None
        idx = [i for i, p in enumerate(f['params']) if p[0] == 'unit']
        if len(idx) != 1:
            return None
        negative = bool(re.search(r'dead|gone|killed', c, re.I))
        return idx[0], not negative

    def availability(self, s):
        """(unit, polarity) for a life predicate; polarity is True when the predicate means the unit is alive."""
        for pat, pol in (
            (r'(?:IsUnitAliveBJ|UnitAlive)\((.+)\)', True),
            (r'(?:IsUnitDeadBJ|UnitIsDeadBJ|UnitDead)\((.+)\)', False),
            (r'GetWidgetLife\((.+)\)>?=?[\d.]+', None),
            (r'GetUnitState\((.+),UNIT_STATE_LIFE\)>?=?[\d.]+', None),
        ):
            m = re.fullmatch(pat, s)
            if m and pol is not None:
                return norm(m.group(1)), pol
        m = re.fullmatch(r'(?:GetWidgetLife\((.+)\)|GetUnitState\((.+),UNIT_STATE_LIFE\))(>=|>|<=|<|==|!=)([\d.]+)', s)
        if m:
            u = m.group(1) or m.group(2)
            op = m.group(3)
            if op in ('>', '>=', '!='):
                return u, True
            return u, False
        m = re.fullmatch(r'([\d.]+)(<|<=|>|>=)(?:GetWidgetLife\((.+)\)|GetUnitState\((.+),UNIT_STATE_LIFE\))', s)
        if m:
            return m.group(3) or m.group(4), m.group(2) in ('<', '<=')
        m = re.fullmatch(r'IsUnitType\((.+),UNIT_TYPE_DEAD\)', s)
        if m:
            return m.group(1), False
        cs = calls(s)
        if cs and len(cs) >= 1:
            c, a = cs[0]
            if s.startswith(c + '(') and s.endswith(')') and c in self.f:
                h = self.alive_helper(c)
                if h and len(a) > h[0]:
                    whole = ' '.join([c, '(', ', '.join(a), ')'])
                    if norm(whole) == norm(s):
                        return a[h[0]], h[1]
        return None

    def unit_base(self, u):
        return re.split(r'\[', u)[0].strip()

    def is_unit(self, u):
        return u == DYING or self.unit_base(u) in self.units

    def same_unit(self, a, b):
        if a == b:
            return True
        sc = self.scenario
        if sc[0] == 'unit':
            if (a == DYING and b == sc[1]) or (b == DYING and a == sc[1]):
                return True
        return False

    def protected(self, u):
        """Permanently invulnerable story unit. Conservative: any removal, scripted kill or reassignment disables it."""
        if not re.fullmatch(r'\w+', u or '') or u == DYING:
            return False
        e = re.escape(u)
        inv = re.search(r'\bSetUnitInvulnerable\s*\(\s*%s\s*,\s*true\s*\)|\bUnitAddAbility\s*\(\s*%s\s*,\s*\'Avul\'\s*\)|\bUnitAddAbilityBJ\s*\(\s*\'Avul\'\s*,\s*%s\s*\)' % (e, e, e), self.clean)
        if not inv:
            return False
        bad = (r'\bSetUnitInvulnerable\s*\(\s*%s\s*,\s*false\s*\)|\b(?:KillUnit|RemoveUnit|KillUnitBJ)\s*\(\s*%s\s*\)|'
               r'\bUnitRemoveAbility\s*\(\s*%s\s*,\s*\'Avul\'\s*\)|\bset\s+%s\s*=\s*null\b') % (e, e, e, e)
        return not re.search(bad, self.clean)

    def alive(self, u, st):
        if u == 'null':
            return False
        if re.match(r'(?:CreateUnit|BlzCreateUnitWithSkin|CreateUnitAtLoc|BlzCreateUnitAtLocWithSkin|CreateUnitAtLocSaveLast)\(', u):
            return True
        if u in st.revived:
            return True
        if u in st.gone:
            return False
        if self.same_unit(u, DYING):
            return False
        if self.mode == 'available':
            return True
        if self.protected(u):
            return True
        return False

    def atom(self, s, st):
        av = self.availability(s)
        if av:
            return self.alive(av[0], st) == av[1]
        sc = self.scenario
        m = re.fullmatch(r'(.+?)(==|!=)(.+)', s)
        if m:
            a, op, b = m.groups()
            # availability: unit == null
            for x, y in ((a, b), (b, a)):
                if y == 'null' and self.is_unit(x):
                    if self.same_unit(x, DYING):
                        return op == '!='
                    if x in st.revived:
                        return op == '!='
                    # A missing speaker is the other unavailable case. Only force null when this mode asks for it.
                    return None
            val = None
            if a == DYING or b == DYING:
                other = b if a == DYING else a
                if sc[0] == 'unit' and (self.is_unit(other) or other == DYING):
                    val = other == sc[1] or other == DYING
                elif sc[0] in ('type', 'other', 'category') and self.is_unit(other) and other != DYING:
                    # A type scenario represents an unnamed unit of that type. Named units are
                    # analysed in their own scenarios, which also include matching type reactions.
                    val = False
            ta = re.fullmatch(r'GetUnitTypeId\((.+)\)', a)
            tb = re.fullmatch(r'GetUnitTypeId\((.+)\)', b)
            code = re.fullmatch(r"'(.{4})'", b)
            if not ta and tb:
                ta = tb
                code = re.fullmatch(r"'(.{4})'", a)
            if ta and code and self.same_unit(ta.group(1), DYING):
                if sc[0] == 'type':
                    val = code.group(1) == sc[1]
                elif sc[0] == 'other':
                    val = False
                elif sc[0] == 'unit':
                    known = self.unit_types.get(sc[1])
                    if known:
                        if known == {code.group(1)}:
                            val = True
                        elif code.group(1) not in known:
                            val = False
            # Owner of the dying unit.
            for x, y in ((a, b), (b, a)):
                om = re.fullmatch(r'GetOwningPlayer\((.+)\)', x)
                if om and self.same_unit(om.group(1), DYING):
                    if sc[0] == 'category' and ('GetOwningPlayer(@dying)', y) in self.category_pairs(sc[1]):
                        val = True
                    elif sc[0] == 'unit':
                        owners = self.unit_owners.get(sc[1])
                        if owners and not self.owner_changes(sc[1]):
                            actual = {self.player(o) for o in owners}
                            want = self.player(y)
                            if len(actual) == 1:
                                have = next(iter(actual))
                                if have == want:
                                    val = True
                                elif (re.fullmatch(r'Player\(\w+\)', have) and re.fullmatch(r'Player\(\w+\)', want)):
                                    val = False
            if val is not None:
                return val if op == '==' else not val

        cm = re.fullmatch(r'IsUnitType\((.+),UNIT_TYPE_(HERO|STRUCTURE)\)', s)
        if cm and self.same_unit(cm.group(1), DYING):
            kind = cm.group(2)
            if sc[0] == 'category':
                if s == norm(subst(sc[1], {})) or kind in [
                    m.group(1) for m in re.finditer(r'IsUnitType\(@dying,UNIT_TYPE_(HERO|STRUCTURE)\)', sc[1])
                ]:
                    # Only a positive occurrence establishes this category.
                    if re.search(r'(?<!not)IsUnitType\(@dying,UNIT_TYPE_' + kind + r'\)', sc[1]):
                        return True
            codes = set()
            if sc[0] == 'unit':
                codes = self.unit_types.get(sc[1], set())
            elif sc[0] == 'type':
                codes = {sc[1]}
            vals = set()
            for code in codes:
                base = self.custom_bases.get(code, code)
                if kind == 'HERO':
                    mods = self.custom_heroes.get(code)
                    vals.add(mods if mods is not None else base[0].isupper())
                else:
                    mods = self.custom_buildings.get(code)
                    if mods is not None:
                        vals.add(mods)
                    else:
                        vals.add(stock_structures().get(base))
            if len(vals) == 1:
                return next(iter(vals))
        if sc[0] == 'category' and s in self.category_atoms(sc[1]):
            return True
        return None

    def category_atoms(self, cond):
        return {norm(x) for x in re.split(r'\s+and\s+', cond)}

    def category_pairs(self, cond):
        out = []
        for atom in self.category_atoms(cond):
            m = re.fullmatch(r'GetOwningPlayer\(@dying\)==(.+)', atom)
            if m:
                out.append(('GetOwningPlayer(@dying)', m.group(1)))
            m = re.fullmatch(r'(.+)==GetOwningPlayer\(@dying\)', atom)
            if m:
                out.append(('GetOwningPlayer(@dying)', m.group(1)))
        return out

    def owner_changes(self, u):
        if not hasattr(self, '_owner_changes'):
            self._owner_changes = set()
            for c, a in calls(self.clean):
                if c in ('SetUnitOwner', 'SetUnitOwnerBJ') and a:
                    self._owner_changes.add(norm(a[0]))
                    if len(a) > 1:
                        self._owner_changes.add(norm(a[1]))
        return u in self._owner_changes

    def player(self, p):
        p = norm(p)
        if not hasattr(self, '_players'):
            assigns = {}
            for m in re.finditer(r'^\s*set\s+(\w+)\s*=\s*(.+?)\s*$', self.clean, re.M):
                assigns.setdefault(m.group(1), set()).add(norm(m.group(2)))
            for m in re.finditer(r'^\s*player\s+(\w+)\s*=\s*(.+?)\s*$', self.clean, re.M):
                assigns.setdefault(m.group(1), set()).add(norm(m.group(2)))
            self._players = assigns
        for _ in range(4):
            vals = self._players.get(p)
            if vals:
                vals = set(vals) - {'null'}
            if vals and len(vals) == 1:
                v = next(iter(vals))
                if v == p:
                    break
                p = v
            else:
                break
        return p

    # ---- content discovery ----
    def frame(self, fn, args):
        env = {}
        if fn in self.f:
            for (typ, p), a in zip(self.f[fn]['params'], args):
                env[p] = a
        return env

    def dialogue_in(self, fn, nodes, env, seen=None, depth=0):
        """Speaker names of unit dialogue reachable from nodes (all branches)."""
        seen = set() if seen is None else seen
        out = []
        env = dict(env)
        for node in nodes:
            if node[0] == 'if':
                for _, b in node[1]:
                    out += self.dialogue_in(fn, b, env, seen, depth)
                out += self.dialogue_in(fn, node[2], env, seen, depth)
            elif node[0] == 'loop':
                out += self.dialogue_in(fn, node[1], env, seen, depth)
            else:
                s, n = node[1], node[2]
                self.assign(s, env)
                for c, a in calls(s):
                    a = [subst(x, env) for x in a]
                    if c in UNIT_DIALOGUE:
                        k = UNIT_DIALOGUE[c]
                        if len(a) > k:
                            out.append(a[k])
                        continue
                    targets = []
                    if c in self.f:
                        targets.append((c, a))
                    targets += [(x, []) for x in self.linked(fn, n, c, a)]
                    for t, ta in targets:
                        if t not in self.relevant or t in QUEST_HELPERS or t in TYPE_DIALOGUE or depth > 30:
                            continue
                        key = (t, tuple(re.sub(r'".*"', '""', x) for x in ta))
                        if key in seen:
                            continue
                        seen.add(key)
                        out += self.dialogue_in(t, self.body(t), self.frame(t, ta), seen, depth + 1)
        return out

    def assign(self, s, env):
        m = re.match(r'local\s+(\w+)\s+(array\s+)?(\w+)(?:\s*=\s*(.+))?$', s)
        if m:
            typ, arr, v, val = m.groups()
            if typ == 'unit' and not arr:
                r = norm(subst(val, env)) if val else 'null'
                env[v] = r if self.is_unit(r) or re.fullmatch(r'null', r) else norm(r)
            else:
                env.pop(v, None)
            return
        m = re.match(r'set\s+(\w+)\s*=\s*(.+)$', s)
        if m:
            v, val = m.groups()
            if v in env and v not in self.units:
                env[v] = norm(subst(val, env))

    # ---- execution ----
    def uniq(self, states):
        out = []
        seen = set()
        for s in states:
            k = s.key()
            if k not in seen:
                seen.add(k)
                out.append(s)
        return out

    def availability_condition(self, fn, cond):
        av = self.availability(norm(cond))
        if av:
            return [av[0]]
        out = []
        for c, a in calls(cond):
            if c in ('IsUnitAliveBJ', 'UnitAlive', 'IsUnitDeadBJ', 'UnitIsDeadBJ', 'UnitDead', 'GetWidgetLife') and a:
                out.append(a[0])
            elif c == 'GetUnitState' and len(a) > 1 and a[1] == 'UNIT_STATE_LIFE':
                out.append(a[0])
            elif c == 'IsUnitType' and len(a) > 1 and a[1] == 'UNIT_TYPE_DEAD':
                out.append(a[0])
            elif c in self.f:
                h = self.alive_helper(c)
                if h and len(a) > h[0]:
                    out.append(a[h[0]])
        for m in re.finditer(r'(' + REF + r'|@dying)\s*(?:==|!=)\s*null|null\s*(?:==|!=)\s*(' + REF + r'|@dying)', cond):
            u = m.group(1) or m.group(2)
            if self.is_unit(norm(u)):
                out.append(norm(u))
        return out

    def selector(self, cond):
        """True if the condition selects the current dying unit."""
        c = norm(cond)
        sc = self.scenario
        if sc[0] == 'dedicated' or sc[0] == 'other':
            return False
        if sc[0] == 'category':
            return c == norm(subst(sc[1], {}))
        for m in re.finditer(re.escape(DYING) + r'\s*==\s*(' + REF + r')|(' + REF + r')\s*==\s*' + re.escape(DYING), c):
            u = norm(m.group(1) or m.group(2))
            if sc[0] == 'unit' and u == sc[1]:
                return True
        if sc[0] == 'unit' and self.unit_types.get(sc[1]):
            known = self.unit_types[sc[1]]
            if len(known) == 1:
                code = next(iter(known))
                if re.search(r"GetUnitTypeId\(\s*@dying\s*\)\s*==\s*'" + re.escape(code) + r"'|'" + re.escape(code) + r"'\s*==\s*GetUnitTypeId\(\s*@dying", c):
                    return True
        if sc[0] == 'type':
            if re.search(r"GetUnitTypeId\(\s*@dying\s*\)\s*==\s*'" + re.escape(sc[1]) + "'|'" + re.escape(sc[1]) + r"'\s*==\s*GetUnitTypeId\(\s*@dying\s*\)", c):
                return True
        # GUI condition functions
        return False

    def foreign_selector(self, cond, selected):
        """A separate reaction selected by another property of the dying unit has its own scenario."""
        if selected:
            return False
        c = norm(cond)
        sc = self.scenario
        if sc[0] in ('generic', 'other'):
            return False
        if DYING not in c:
            return False
        category = re.search(r"(?:IsUnitType|IsUnitInGroup|IsUnitInRegion|IsUnitInRect|IsUnitAlly|IsUnitEnemy)\(@dying|GetOwningPlayer\(@dying", c)
        typed = re.search(r"GetUnitTypeId\(@dying\)==|==GetUnitTypeId\(@dying\)", c)
        if typed and sc[0] == 'category':
            return True
        if not category:
            return False
        if self.selector(cond):
            return False
        # If the current dying unit is known to satisfy the identity part, it is the same reaction.
        identity = []
        for atom in self.category_atoms(c):
            if DYING in atom and not atom.startswith('not'):
                identity.append(atom)
        if identity and all(Expr(atom, lambda x: self.atom(x, State())).run() is True for atom in identity):
            return False
        return True

    def mark_lost(self, states, speakers):
        if not speakers or getattr(self, 'foreign_depth', 0):
            return states
        out = []
        for s in states:
            ss = tuple(dict.fromkeys(speakers))
            out.append(s.change(lost=tuple(dict.fromkeys(s.lost + ss))))
        return out

    def execute(self, fn, nodes, env, states, stack):
        returned = []
        active = list(states)
        for idx, node in enumerate(nodes):
            if not active:
                break
            self.steps += len(active)
            if self.steps > 30000:
                raise OverflowError('analysis limit reached in %s' % fn)
            if node[0] == 'if':
                new = []
                remaining = active
                for cond0, b in node[1]:
                    if not remaining:
                        break
                    cond = subst(cond0, env)
                    selected = self.selector(cond)
                    no = []
                    yes = []
                    avs = self.availability_condition(fn, cond)
                    for st in remaining:
                        v = Expr(cond, lambda x, st=st: self.atom(x, st)).run()
                        if v is not False:
                            yes.append(st)
                        if v is not True:
                            no.append(st)
                    if selected:
                        yes = [s.change(entered=True) for s in yes]
                    # A branch skipped because a speaker is unavailable.
                    if avs and self.mode == 'unavailable' and no:
                        blocked = [u for u in avs if not any(self.alive(u, s) for s in no)]
                        if blocked:
                            dia = self.dialogue_in(fn, b, env)
                            # Null checks on unrelated units must not count unless that unit speaks.
                            if dia:
                                speakers = [d for d in dia if any(self.same_unit(d, u) for u in blocked)]
                                if speakers:
                                    no = self.mark_lost(no, speakers)
                                elif self.availability(norm(cond)):
                                    no = self.mark_lost(no, dia)
                    foreign = self.foreign_selector(cond, selected)
                    self.foreign_depth = getattr(self, 'foreign_depth', 0) + (1 if foreign else 0)
                    try:
                        a1, r1 = self.execute(fn, b, dict(env), yes, stack)
                    finally:
                        self.foreign_depth -= 1 if foreign else 0
                    if avs and self.mode == 'unavailable' and r1:
                        rest = nodes[idx + 1:]
                        fixed = []
                        for s in r1:
                            fixed.append(s)
                        # Early exit because the speaker is dead: remaining dialogue in this function is lost.
                        r2 = []
                        for s in r1:
                            blocked = [u for u in avs if not self.alive(u, s)]
                            if blocked and s.lost == ():
                                dia = self.dialogue_in(fn, rest, env)
                                if dia:
                                    s = s.change(lost=tuple(dict.fromkeys(dia)))
                            elif blocked:
                                dia = self.dialogue_in(fn, rest, env)
                                if dia:
                                    s = s.change(lost=tuple(dict.fromkeys(s.lost + tuple(dia))))
                            r2.append(s)
                        r1 = r2
                    new += a1
                    returned += r1
                    remaining = no
                if node[2]:
                    a2, r2 = self.execute(fn, node[2], dict(env), remaining, stack)
                    new += a2
                    returned += r2
                else:
                    new += remaining
                active = self.uniq(new)
                # Assignments inside branches: keep only those consistent across... use a conservative merge.
                self.update_branch_env(fn, env, node)
            elif node[0] == 'loop':
                a1, r1 = self.execute(fn, node[1], dict(env), active, stack)
                returned += r1
                # A loop may run zero times. Preserve that possibility only if it did not guarantee... both are possible.
                active = self.uniq(active + a1)
            else:
                s, n = node[1], node[2]
                if re.match(r'return\b', s):
                    returned += active
                    active = []
                    break
                if re.match(r'exitwhen\b', s):
                    continue
                self.assign(s, env)
                # Only top-level calls and calls used as initializers/assignments are statement effects.
                whole = re.sub(r'^(call|return)\s+', '', s)
                next_states = active
                for c, a0 in calls(whole):
                    a = [norm(subst(x, env)) for x in a0]
                    next_states = self.call(fn, n, c, a, next_states, stack)
                active = self.uniq(next_states)
        return active, returned

    def update_branch_env(self, fn, env, node):
        # If a dead speaker is replaced by a newly created actor, later lines use the replacement
        # in the all-speakers-unavailable scenario.
        if self.mode != 'unavailable':
            return
        for cond0, body in node[1]:
            cond = norm(subst(cond0, env))
            try:
                value = Expr(cond, lambda x: self.atom(x, State())).run()
            except Exception:
                value = None
            if value is not True:
                continue
            for child in body:
                if child[0] == 'stmt':
                    m = re.match(r'set\s+(\w+)\s*=\s*(.+)$', child[1])
                    if m and m.group(1) in env and m.group(1) not in self.units:
                        val = norm(subst(m.group(2), env))
                        if re.match(r'(?:CreateUnit|BlzCreateUnitWithSkin|CreateUnitAtLoc|BlzCreateUnitAtLocWithSkin|CreateUnitAtLocSaveLast)\(', val):
                            env[m.group(1)] = val

    def call(self, fn, n, c, a, states, stack):
        if not states:
            return states
        out = []
        if c in UNIT_DIALOGUE:
            k = UNIT_DIALOGUE[c]
            u = a[k] if len(a) > k else 'null'
            # Message argument: an empty transmission is not a visible reaction.
            text_index = {'TransmissionFromUnitWithNameBJ': 4, 'StorySay': 2, 'StoryLine': 2}.get(c)
            empty = text_index is not None and len(a) > text_index and a[text_index] in ('""', 'null')
            for st in states:
                if empty:
                    out.append(st)
                elif self.alive(u, st):
                    out.append(st.change(signal=True, spoke=True))
                else:
                    out.append(st.change(lost=tuple(dict.fromkeys(st.lost + (u,)))))
            return out
        if c in TYPE_DIALOGUE:
            k = TYPE_DIALOGUE[c]
            empty = len(a) > k and a[k] in ('""', 'null') and c != 'PlayDialogueFromSpeakerTypeEx'
            return [st if empty else st.change(signal=True) for st in states]
        if c in QUEST_HELPERS:
            return [st.change(signal=True) for st in states]
        if c in SIGNALS and c not in self.f:
            k = SIGNALS[c]
            empty = k is not None and len(a) > k and a[k] in ('""', 'null', 'false')
            return [st if empty else st.change(signal=True) for st in states]
        if c in ('ReviveHero', 'ReviveHeroLoc', 'ReviveHeroBJ', 'ReviveHeroTimed') and a:
            return [st.change(revived=st.revived | {a[0]}, gone=st.gone - {a[0]}) for st in states]
        if c in ('KillUnit', 'RemoveUnit') and a and self.is_unit(a[0]):
            return [st.change(gone=st.gone | {a[0]}, revived=st.revived - {a[0]}) for st in states]

        if c in self.f and c in self.relevant and c not in stack and len(stack) < 40:
            env = self.frame(c, a)
            # Trigger conditions are handled below.
            a1, r1 = self.execute(c, self.body(c), env, states, stack + (c,))
            return a1 + r1

        if c in ('TriggerExecute', 'ConditionalTriggerExecute', 'TriggerExecuteBJ') and a:
            tr = self.trigger_for(fn, n, a[0])
            if tr:
                return self.run_trigger(tr, states, stack)
            return states
        out = states
        for t in self.linked(fn, n, c, a):
            if t in self.f and t in self.relevant and t not in stack and len(stack) < 40:
                a1, r1 = self.execute(t, self.body(t), {}, out, stack + (t,))
                out = a1 + r1
        return out

    def run_trigger(self, tr, states, stack, root=False):
        # Conditions: a false condition means this trigger does not run.
        skipped = []
        cur = states
        for c in tr['conditions']:
            if c not in self.f:
                continue
            lines = self.f[c]['lines']
            rets = [s for _, s in lines if re.match(r'return\b', s)]
            if len(lines) == 1 and rets:
                cond = subst(re.sub(r'^return\s*', '', rets[0]), {})
                yes, no = [], []
                for st in cur:
                    v = Expr(cond, lambda x, st=st: self.atom(x, st)).run()
                    if v is not False:
                        yes.append(st)
                    if v is not True:
                        no.append(st)
                selected = self.selector(cond)
                if selected:
                    yes = [s.change(entered=True) for s in yes]
                cur = yes
                skipped += no
            else:
                # Multi-statement condition: conservatively allow both outcomes.
                skipped += list(cur)
        for act in tr['actions']:
            if act in self.f and act not in stack:
                a1, r1 = self.execute(act, self.body(act), {}, cur, stack + (act,))
                cur = a1 + r1
        return cur + skipped

    # ---- scenarios ----
    def collect_selectors(self, fn, nodes=None, env=None, seen=None, depth=0):
        seen = set() if seen is None else seen
        if fn not in self.f or depth > 8:
            return []
        env = {} if env is None else dict(env)
        nodes = self.body(fn) if nodes is None else nodes
        out = []

        def examine(cond):
            c = subst(cond, env)
            for m in re.finditer(re.escape(DYING) + r'\s*==\s*(' + REF + r')|(' + REF + r')\s*==\s*' + re.escape(DYING), c):
                u = norm(m.group(1) or m.group(2))
                if u != DYING and self.is_unit(u):
                    out.append(('unit', u))
            for m in re.finditer(r"GetUnitTypeId\(\s*@dying\s*\)\s*==\s*'(.{4})'|'(.{4})'\s*==\s*GetUnitTypeId\(\s*@dying\s*\)", c):
                out.append(('type', m.group(1) or m.group(2)))

        def category(cond):
            c = subst(cond, env)
            cn = norm(c)
            if DYING not in cn:
                return
            # Exclude comparisons that already identify a named unit or a specific type.
            if re.search(re.escape(DYING) + r'\s*==|==\s*' + re.escape(DYING), cn):
                return
            if re.search(r"GetUnitTypeId\(\s*@dying\s*\)\s*==", cn):
                return
            if re.search(r"(?:IsUnitType|IsUnitInGroup|IsUnitInRegion|IsUnitInRect|IsUnitAlly|IsUnitEnemy)\(\s*@dying|GetOwningPlayer\(\s*@dying", cn):
                out.append(('category', c))

        for node in nodes:
            if node[0] == 'if':
                for c, b in node[1]:
                    examine(c)
                    category(c)
                    out += self.collect_selectors(fn, b, env, seen, depth)
                out += self.collect_selectors(fn, node[2], env, seen, depth)
            elif node[0] == 'loop':
                out += self.collect_selectors(fn, node[1], env, seen, depth)
            else:
                s, n = node[1], node[2]
                self.assign(s, env)
                if s.startswith('return'):
                    examine(s[6:])
                for c, a0 in calls(s):
                    a = [norm(subst(x, env)) for x in a0]
                    linked = self.linked(fn, n, c, a)
                    targets = ([(c, a)] if c in self.f else []) + [(x, []) for x in linked]
                    if c in ('TriggerExecute', 'ConditionalTriggerExecute', 'TriggerExecuteBJ') and a:
                        tr = self.trigger_for(fn, n, a[0])
                        if tr:
                            targets += [(x, []) for x in tr['conditions']]
                    for t, ta in targets:
                        if t not in self.f or t not in self.relevant or t in UNIT_DIALOGUE or t in QUEST_HELPERS:
                            continue
                        # Only follow delegation when the dying unit is passed on or the callee reads the event itself.
                        key = (t, tuple(ta) if len(ta) < 4 else tuple(ta[:4]))
                        if key in seen:
                            continue
                        seen.add(key)
                        out += self.collect_selectors(t, self.body(t), self.frame(t, ta), seen, depth + 1)
        return list(dict.fromkeys(out))

    def analyse(self):
        results = []
        done = set()
        self.record = None
        ACTIVE['analyzer'] = self
        self.foreign_depth = 0
        for t, act, deaths in self.handlers:
            tr = self.triggers[t]
            if act not in self.relevant:
                continue
            relevant_actions = [x for x in tr['actions'] if x in self.relevant]
            if relevant_actions and act != relevant_actions[0]:
                continue
            scenarios = []
            if deaths is not None:
                for d in deaths:
                    scenarios.append(('unit', norm(d)))
            else:
                for c in tr['conditions']:
                    if c in self.f:
                        scenarios += self.collect_selectors(c)
                scenarios += self.collect_selectors(act)
                scenarios = list(dict.fromkeys(scenarios))
                if not scenarios:
                    scenarios = [('generic', act)]
            for sc in scenarios:
                key = (t, act, sc)
                if key in done:
                    continue
                done.add(key)
                executed_sc = sc
                if deaths is not None:
                    # Dedicated trigger: the whole action is the reaction.
                    executed_sc = ('unit', sc[1])
                self.steps = 0
                try:
                    self.mode = 'unavailable'
                    self.scenario = executed_sc
                    roots = []
                    initial = State(entered=deaths is not None or sc[0] == 'generic')
                    one = dict(tr)
                    rest = [a for a in tr['actions'] if a != act]
                    one['actions'] = [act] + rest
                    states = self.run_trigger(one, [initial], (), root=True)
                except (OverflowError, RecursionError) as e:
                    results.append(dict(handler=act, target=sc[1], kind=sc[0], speakers=[], status='error',
                                        detail=str(e), line=self.f[act]['line']))
                    continue
                entered = [s for s in states if s.entered]
                bad = [s for s in entered if s.lost and not s.signal]
                speakers = list(dict.fromkeys(u for s in entered for u in s.lost))
                if bad:
                    sp = list(dict.fromkeys(u for s in bad for u in s.lost))
                    results.append(dict(handler=act, target=sc[1], kind=sc[0], speakers=sp, status='fail',
                                        detail='', line=self.f[act]['line']))
                elif speakers:
                    results.append(dict(handler=act, target=sc[1], kind=sc[0], speakers=speakers, status='ok',
                                        detail='', line=self.f[act]['line']))
                else:
                    # All speakers may be protected or revived; still useful to know who speaks for test ordering.
                    pass
        return results


ACTIVE = {'analyzer': None}


class State:
    __slots__ = ('signal', 'lost', 'entered', 'spoke', 'revived', 'gone')

    def __init__(self, signal=False, lost=(), entered=False, spoke=False, revived=frozenset(), gone=frozenset()):
        self.signal = signal
        self.lost = lost
        self.entered = entered
        self.spoke = spoke
        self.revived = revived
        self.gone = gone

    def change(self, **kw):
        an = ACTIVE.get('analyzer')
        if an is not None and getattr(an, 'foreign_depth', 0) and 'lost' in kw:
            kw = dict(kw)
            kw['lost'] = self.lost
        d = {k: getattr(self, k) for k in self.__slots__}
        d.update(kw)
        return State(**d)

    def key(self):
        return tuple(getattr(self, k) for k in self.__slots__)


def analyse(j):
    return Analyzer(j).analyse()


def read_input(path):
    notes = ''
    d = path if os.path.isdir(path) else os.path.dirname(os.path.abspath(path))
    for p in sorted(glob.glob(os.path.join(d, 'Design_Note*.md'))):
        with open(p, encoding='utf8', errors='replace') as fh:
            notes += '\n' + fh.read()
    if path.endswith('.j'):
        with open(path, encoding='utf8', errors='replace') as fh:
            return fh.read(), notes
    sys.path.insert(0, os.path.join(HERE, '..', 'lib', 'wc3'))
    if os.path.isdir(path):
        with open(os.path.join(path, 'war3map.j'), encoding='utf8', errors='replace') as fh:
            return fh.read(), notes
    from check_dead_speaker import read_j
    return read_j(path), notes


def exemptions(text, notes=''):
    ex = {}
    pattern = r'DEATH_REACTION_OK\s+([^\s:]+)\s*::\s*(\S[^\r\n]*)'
    for line in text.splitlines():
        for m in re.finditer(r'//.*?' + pattern, line):
            ex[m.group(1).strip("'")] = m.group(2).strip()
    for m in re.finditer(pattern, notes):
        ex[m.group(1).strip("'")] = m.group(2).strip()
    return ex


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    failed = False
    for path in argv[1:]:
        j, notes = read_input(path)
        if re.search(r'^function\s+TT_KillMechanicUnits\b', j, re.M):
            print('%s INFO generated trigger-test variant; check the source map\n%s RESULT OK (0 FAIL, 0 WARN)' % (path, path))
            continue
        ex = exemptions(j, notes)
        fails = warns = 0
        for r in analyse(j):
            target = r['target']
            label = target.replace(DYING, 'dying unit') if r['kind'] == 'category' else target
            if r['status'] == 'ok':
                print('  OK   line %d (%s): death of %s has an observable fallback' % (r['line'], r['handler'], label))
                continue
            if r['status'] == 'error':
                msg = ('line %d (%s): death of %s could not be analysed (%s); simplify the handler'
                       % (r['line'], r['handler'], label, r['detail']))
            else:
                sp = ', '.join('the dying unit itself' if u == DYING else u for u in r['speakers'])
                msg = ('line %d (%s): death of %s has no observable reaction when speaker %s is dead or unavailable; '
                       'add a narrator/unit-type line, plain text, a quest change or a minimap ping'
                       % (r['line'], r['handler'], label, sp))
            reason = ex.get(target) or ex.get(r['handler'])
            if reason:
                warns += 1
                print('  WARN %s [DEATH_REACTION_OK: %s]' % (msg, reason))
            else:
                fails += 1
                print('  FAIL %s' % msg)
        print('%s RESULT %s (%d FAIL, %d WARN)' % (path, 'FAIL' if fails else 'OK', fails, warns))
        failed |= bool(fails)
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
