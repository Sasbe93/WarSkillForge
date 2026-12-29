#!/usr/bin/env python3
"""Blocking check: the complete start state must be pre-placed in war3mapUnits.doo.

Fails on unit creation at map start: main, init triggers, functions they call, map-init timers <= 0 s
and dialogs opened at map start (for example difficulty selection). World Editor copies are ignored only
when they match war3mapUnits.doo by id, owner and position within 1 game unit (serialized rounding).
Declared exceptions, in the map's Design_Note*.md only:
  START_SCRIPT_UNIT <carryover|arrival|spawn> <function> <unit id|*> :: <reason of four or more words>
Usage: check_preplaced_start.py MAP.w3x [...] [--note DESIGN_NOTE.md]    Exit 1 on FAIL.
Each map has a time limit; exceeding it is a FAIL.
"""
import ast
import bisect
import contextlib
import glob
import json
import math
import operator
import os
import re
import signal
import subprocess
import sys
import threading
import time
from collections import Counter, defaultdict, deque

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
sys.path[:0] = [HERE, os.path.join(ROOT, 'tools', 'lib', 'wc3')]

# name -> (owner index, unit id index, x index, y index); None = not a fixed coordinate
CREATE = {
    'CreateUnit': (0, 1, 2, 3),
    'BlzCreateUnitWithSkin': (0, 1, 2, 3),
    'BlzCreateUnitWithColor': (0, 1, 2, 3),
    'BlzCreateUnitWithSkinAndColor': (0, 1, 2, 3),
    'CreateCorpse': (0, 1, 2, 3),
    'CreateBlightedGoldmine': (0, None, 1, 2),
    'CreateUnitByName': (0, None, None, None),
    'CreateUnitAtLoc': (0, 1, None, None),
    'CreateUnitAtLocByName': (0, None, None, None),
    'CreateUnitAtLocSaveLast': (0, 1, None, None),
    'CreateNUnitsAtLoc': (2, 1, None, None),
    'CreateNUnitsAtLocFacingLocBJ': (2, 1, None, None),
    'CreateCorpseLocBJ': (1, 0, None, None),
    'CreatePermanentCorpseLocBJ': (2, 1, None, None),
    'PlaceRandomUnit': (1, None, None, None),
    'RestoreUnit': (3, None, None, None),
    'RestoreUnitLocFacingAngleBJ': (3, None, None, None),
    'RestoreUnitLocFacingPointBJ': (3, None, None, None),
    'ReplaceUnitBJ': (None, 1, None, None),
    'BlightGoldMineForPlayer': (1, None, None, None),
    'BlightGoldMineForPlayerBJ': (1, None, None, None),
    'MeleeRandomHeroLoc': (0, None, None, None),
}
EDITOR = re.compile(r'^(?:CreateAll(?:Units)?|CreatePlayer\w+|CreateNeutral\w+|Create(?:Units|Buildings)ForPlayer\d+)$')
ROOTS = ('main', 'config', 'InitGlobals', 'InitCustomTriggers', 'RunInitializationTriggers', 'CreateAll', 'CreateAllUnits')
TOKEN = re.compile(r'"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'|//[^\n]*')
IDENT = re.compile(r'[A-Za-z_]\w*')
NUM = r'[+-]?(?:\d+(?:\.\d*)?|\.\d+)'
TRIGGER_EXEC = {'TriggerExecute', 'TriggerExecuteAsync', 'ConditionalTriggerExecute', 'TriggerEvaluate',
                'TriggerExecuteBJ', 'PostTriggerExecuteBJ'}
TRIGGER_ADD = {'TriggerAddAction', 'TriggerAddCondition', 'TriggerAddConditionBJ'}


def blank(m):
    return ' ' * len(m.group(0))


def strip_comments(src):
    return TOKEN.sub(lambda m: blank(m) if m.group(0).startswith('//') else m.group(0), src)


def mask_strings(src):
    return TOKEN.sub(blank, src)


def norm(s):
    return re.sub(r'\s+', '', s or '')


def callbacks(s):
    return re.findall(r'\bfunction\s+([A-Za-z_]\w*)', mask_strings(s))

def parse_calls(src):
    """All calls with balanced arguments; strings and comments cannot create calls."""
    masked = mask_strings(src)
    calls, stack = [], []
    for m in re.finditer(r'[A-Za-z_]\w*\s*\(|[()]|,', masked):
        t = m.group(0)
        if t == ',':
            if stack and stack[-1] is not None:
                stack[-1][3].append(m.start())
        elif t == ')':
            if stack:
                top = stack.pop()
                if top is not None:
                    name, start, opening, commas = top
                    args = []
                    if src[opening + 1:m.start()].strip():
                        prev = opening + 1
                        for c in commas + [m.start()]:
                            args.append(src[prev:c].strip())
                            prev = c + 1
                    calls.append(dict(name=name, start=start, end=m.start(), args=args, parent=None))
        elif t == '(':
            stack.append(None)
        else:
            name = IDENT.match(t).group(0)
            if name in ('if', 'elseif', 'exitwhen', 'return', 'and', 'or', 'not', 'loop', 'then', 'set'):
                stack.append(None)
            else:
                stack.append([name, m.start(), m.end() - 1, []])
    calls.sort(key=lambda c: c['start'])
    stack = []
    for c in calls:
        while stack and stack[-1]['end'] < c['start']:
            stack.pop()
        c['parent'] = stack[-1] if stack else None
        stack.append(c)
    return calls


def safe_number(expr, constants, depth=0):
    expr = (expr or '').strip()
    if not expr or depth > 8:
        return None
    try:
        tree = ast.parse(expr, mode='eval')
    except SyntaxError:
        return None
    ops = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv}

    def ev(n):
        if isinstance(n, ast.Expression):
            return ev(n.body)
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)) and not isinstance(n.value, bool):
            return float(n.value)
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, (ast.UAdd, ast.USub)):
            v = ev(n.operand)
            return v if isinstance(n.op, ast.UAdd) else -v
        if isinstance(n, ast.BinOp) and type(n.op) in ops:
            return ops[type(n.op)](ev(n.left), ev(n.right))
        if isinstance(n, ast.Name) and n.id in constants:
            v = safe_number(constants[n.id], constants, depth + 1)
            if v is not None:
                return v
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in ('I2R', 'R2I') and len(n.args) == 1:
            v = ev(n.args[0])
            return float(int(v)) if n.func.id == 'R2I' else v
        raise ValueError('not constant')

    try:
        v = ev(tree)
        return v if math.isfinite(v) else None
    except (ValueError, ZeroDivisionError, OverflowError):
        return None


class Script:
    def __init__(self, src):
        self.owner_cache = {}
        self.src = strip_comments(src.replace('\r\n', '\n'))
        self.functions = {}
        masked = mask_strings(self.src)
        parts = []
        last = 0
        for m in re.finditer(r'^[ \t]*(?:constant[ \t]+)?function[ \t]+(\w+)[ \t]+takes\b[^\n]*\n(.*?)^[ \t]*endfunction\b',
                             self.src, re.M | re.S):
            if not masked[m.start():m.start(2)].strip():
                continue
            name = m.group(1)
            header_end = self.src.index('\n', m.start())
            self.functions[name] = dict(name=name, start=m.start(2), text=m.group(2),
                                        header=self.src[m.start():header_end])
            parts.append(self.src[last:m.start()])
            parts.append(re.sub(r'[^\n]', ' ', m.group(0)))
            last = m.end()
        parts.append(self.src[last:])
        gl = ''.join(parts)
        self.functions['<globals>'] = dict(name='<globals>', start=0, text=gl, header='')
        self.starts = [0] + [m.end() for m in re.finditer('\n', self.src)]
        self.constants = {m.group(1): m.group(2).strip() for m in re.finditer(
            r'^[^\S\n]*constant\s+(?:real|integer)\s+(\w+)\s*=\s*(.+)$', gl, re.M)}
        self.calls = {}
        for f in self.functions.values():
            self._parse_function(f)

    def line(self, pos):
        return bisect.bisect_right(self.starts, pos)

    def assigned(self, fn, c):
        p = self.functions[fn]['start'] + c['start']
        prefix = self.src[self.src.rfind('\n', 0, p) + 1:p]
        m = re.search(r'(?:set\s+|local\s+\w+\s+|^\s*\w+\s+)([\w\[\].+\s]+?)\s*=\s*$', prefix)
        return m.group(1).strip() if m else None

    def _parse_function(self, f):
        text = f['text']
        locals_ = set(re.findall(r'^[^\S\n]*local\s+\w+\s+(?:array\s+)?(\w+)', mask_strings(text), re.M))
        hm = re.search(r'\btakes\s+(.*?)\s+returns\b', f['header'])
        if hm:
            for p in hm.group(1).split(','):
                parts = p.split()
                if len(parts) == 2:
                    locals_.add(parts[1])
        f['locals'] = locals_
        segpos = {}
        gen = Counter()
        pos = 0
        for ln in text.splitlines(keepends=True):
            m = re.match(r'\s*(?:set\s+(\w+)|local\s+\w+\s+(\w+))\s*=\s*(.*)', ln)
            if m:
                v = m.group(1) or m.group(2)
                if v in locals_ and re.match(r'\s*(?:CreateTrigger|CreateTimer|CreateTimerBJ|DialogCreate)\s*\(', m.group(3)):
                    gen[v] += 1
                    segpos.setdefault(v, []).append((pos, gen[v]))
            pos += len(ln)
        f['segments'] = segpos
        cs = parse_calls(text)
        for c in cs:
            c['fn'] = f['name']
            c['line'] = self.line(f['start'] + c['start'])
        self.calls[f['name']] = cs

    def key(self, fn, expr, pos=None):
        e = norm(expr)
        base = e.split('[')[0]
        f = self.functions[fn]
        if base in f['locals']:
            g = 0
            segs = f['segments'].get(base, [])
            if pos is not None and segs:
                i = bisect.bisect_right([s[0] for s in segs], pos) - 1
                if i >= 0:
                    g = segs[i][1]
            return (fn, e, g)
        return (None, e, 0)


def declarations(notes):
    decls, fails = [], []
    notes = re.sub(r'<!--.*?-->', '', notes or '', flags=re.S)
    for ln in notes.splitlines():
        s = re.sub(r'^[-*]\s+', '', ln.strip()).replace(chr(96), '').strip()
        if not re.match(r'START_SCRIPT_UNIT\b', s):
            continue
        m = re.fullmatch(r"START_SCRIPT_UNIT:?\s+(carryover|arrival|spawn)\s+([A-Za-z_]\w*)\s+('?[A-Za-z0-9_]{4}'?|\*)\s*::\s*(.+)", s)
        if m:
            reason = m.group(4).strip()
            if len(re.findall(r"[A-Za-z][\w'-]+", reason)) >= 4 and '<' not in reason and '>' not in reason \
                    and not re.search(r'\b(?:TODO|TBD|placeholder|FIXME)\b', reason, re.I):
                decls.append(dict(kind=m.group(1), fn=m.group(2), unit=m.group(3).strip("'"), reason=reason))
                continue
        fails.append('FAIL preplaced_start_declaration: invalid design note declaration: ' + s +
                     '. Use START_SCRIPT_UNIT <carryover|arrival|spawn> <function> <unit id|*> :: <reason of four or more words>.')
    return decls, fails


def arg(c, i):
    return c['args'][i] if i < len(c['args']) else ''


def root_functions(S):
    F = S.functions
    roots = [n for n in ROOTS if n in F]
    roots += [n for n in F if n.startswith('InitTrig_') or EDITOR.match(n)]
    roots.append('<globals>')
    return roots


def traverse(S):
    """Return reachable functions and inbound edges {function: set(callers)}."""
    F = S.functions
    actions, expires, dialogs = defaultdict(list), defaultdict(list), defaultdict(list)
    buttons = {}
    for fn, cs in S.calls.items():
        for c in cs:
            n = c['name']
            if len(c['args']) < 2:
                continue
            if n in TRIGGER_ADD:
                actions[S.key(fn, arg(c, 0), c['start'])] += callbacks(arg(c, 1))
            elif n in ('TriggerRegisterTimerExpireEvent', 'TriggerRegisterTimerExpireEventBJ'):
                expires[S.key(fn, arg(c, 1), c['start'])].append(S.key(fn, arg(c, 0), c['start']))
            elif n in ('TriggerRegisterDialogEvent', 'TriggerRegisterDialogEventBJ'):
                dialogs[norm(arg(c, 1))].append(S.key(fn, arg(c, 0), c['start']))
            elif n == 'TriggerRegisterDialogButtonEvent':
                dialogs['button:' + norm(arg(c, 1))].append(S.key(fn, arg(c, 0), c['start']))
            elif n in ('DialogAddButton', 'DialogAddQuitButton'):
                v = S.assigned(fn, c)
                if v:
                    buttons[v] = norm(arg(c, 0))

    seen, edges = set(), defaultdict(set)
    q = deque(root_functions(S))

    def number(fn, expr):
        consts = {k: v for k, v in S.constants.items() if k not in F[fn]['locals']}
        return safe_number(expr, consts)

    while q:
        fn = q.popleft()
        if fn in seen or fn not in F:
            continue
        seen.add(fn)

        def add(target, fn=fn):
            if target in F:
                edges[target].add(fn)
                if target not in seen:
                    q.append(target)

        def trigger(k):
            for a in actions.get(k, []):
                add(a)

        for c in S.calls[fn]:
            n = c['name']
            if n in F:
                add(n)
                for a in c['args']:
                    for cb in callbacks(a):
                        add(cb)
                continue
            k = S.key(fn, arg(c, 0), c['start'])
            if n == 'ExecuteFunc':
                m = re.fullmatch(r'"(\w+)"', arg(c, 0))
                if m:
                    add(m.group(1))
            elif n in TRIGGER_EXEC:
                trigger(k)
            elif n in ('TimerStart', 'StartTimerBJ', 'CreateTimerBJ'):
                delay = arg(c, 1) if n in ('TimerStart', 'CreateTimerBJ') else arg(c, 2)
                v = number(fn, delay)
                if v is not None and v <= 0:
                    timers = set() if n == 'CreateTimerBJ' else {k}
                    if n == 'TimerStart':
                        for cb in callbacks(arg(c, 3)):
                            add(cb)
                    else:
                        timers.update({(None, 'bj_lastStartedTimer', 0), (None, 'GetLastCreatedTimerBJ()', 0)})
                    if n == 'CreateTimerBJ':
                        assigned = S.assigned(fn, c)
                        if assigned:
                            timers.add(S.key(fn, assigned, c['start']))
                    for t in timers:
                        for tr in expires.get(t, []):
                            trigger(tr)
            elif n in ('TriggerRegisterTimerEvent', 'TriggerRegisterTimerEventSingle', 'TriggerRegisterTimerEventPeriodic'):
                v = number(fn, arg(c, 1))
                if v is not None and v <= 0:
                    trigger(k)
            elif n in ('DialogDisplay', 'DialogDisplayBJ'):
                flag = arg(c, 2) if n == 'DialogDisplay' else arg(c, 0)
                if norm(flag).lower() == 'true':
                    d = norm(arg(c, 1))
                    for tr in dialogs.get(d, []):
                        trigger(tr)
                    for b, bd in buttons.items():
                        if bd == d:
                            for tr in dialogs.get('button:' + b, []):
                                trigger(tr)
            elif n in TRIGGER_ADD or n.startswith('TriggerRegister'):
                pass
            elif n in ('Filter', 'Condition', 'And', 'Or', 'Not'):
                p = c['parent']
                while p is not None and p['name'] in ('Filter', 'Condition', 'And', 'Or', 'Not') and p['name'] not in F:
                    p = p['parent']
                if p is None or p['name'] in TRIGGER_ADD or p['name'].startswith('TriggerRegister') or p['name'] in F:
                    continue
                for a in c['args']:
                    for cb in callbacks(a):
                        add(cb)
            else:
                for a in c['args']:
                    for cb in callbacks(a):
                        add(cb)
    return seen, edges


def owners(S, fn, expr, depth=0, active=frozenset(), memo=None):
    e = norm(expr)
    if depth > 4:
        return set()
    m = re.fullmatch(r'Player\((.+)\)', e)
    if m:
        p = m.group(1)
        if p.isdigit():
            return {int(p)}
        return {
            'PLAYER_NEUTRAL_AGGRESSIVE': {12, 24},
            'PLAYER_NEUTRAL_PASSIVE': {15, 27},
        }.get(p, set())
    if re.fullmatch(r'[A-Za-z_]\w*', e):
        if e in active:
            return set()   # a cyclic owner is unknown; never accept the unit as pre-placed
        if memo is None:
            memo = {}
        mkey = (e, depth)
        if mkey in memo:
            return set(memo[mkey])
        f = S.functions[fn]
        scope_name = fn if e in f['locals'] else '<globals>'
        key = (scope_name, e)
        if key not in S.owner_cache:
            scope = S.functions[scope_name]['text']
            found = re.findall(r'^[^\S\n]*(?:set\s+|(?:local\s+)?player\s+)' + re.escape(e) + r'\s*=\s*(.+)$', scope, re.M)
            S.owner_cache[key] = list(dict.fromkeys(v.strip() for v in found))
        vals = S.owner_cache[key]
        if not vals:
            return set()
        out = set()
        path = active | {e}
        for v in vals:
            if v == 'null':
                continue
            o = owners(S, fn, v, depth + 1, path, memo)
            if not o:
                return set()
            out |= o
        if out:
            # Only resolved values are independent of the path taken to reach them.
            memo[mkey] = set(out)
        return out
    return set()


def literal_id(expr):
    m = re.fullmatch(r"'(.{4})'", (expr or '').strip())
    return m.group(1) if m else None


def unit_id(c):
    if c['name'] in ('CreateBlightedGoldmine', 'BlightGoldMineForPlayer', 'BlightGoldMineForPlayerBJ'):
        return 'ugol'
    i = CREATE[c['name']][1]
    return literal_id(arg(c, i)) if i is not None else None


def placement(S, fn, c, spec=None):
    oi, ii, xi, yi = CREATE[c['name']] if spec is None else spec
    if xi is None:
        return []
    x, y = arg(c, xi), arg(c, yi)
    if not (re.fullmatch(NUM, x.strip()) and re.fullmatch(NUM, y.strip())):
        return []
    if c['name'] == 'CreateBlightedGoldmine':
        ids = ['ugol']
    elif ii is None:
        return []
    else:
        uid = literal_id(arg(c, ii))
        if uid:
            ids = [uid]
        elif c['name'] in ('CreateUnit', 'BlzCreateUnitWithSkin') and arg(c, ii).strip() == 'unitID':
            ids = ['uDNR', 'bDNR']   # World Editor random unit / building entries
        else:
            return []
    own = owners(S, fn, arg(c, oi)) if oi is not None else set()
    return [(i, o, float(x), float(y)) for i in ids for o in sorted(own)]


# Distance in game units. Covers one-decimal script copies (World Editor and the builders) and integer rounding,
# while a unit placed somewhere else is still reported. Matching is one-to-one, so repeated copies still fail.
POSITION_TOLERANCE = 1.0


class UnitMatcher:
    """One-to-one matching of script calls to pre-placed units, independent of the order of nearby calls."""

    def __init__(self, units):
        self.units = list(units)
        self.index = defaultdict(list)
        for i, u in enumerate(self.units):
            self.index[(u['id'], u['o'])].append(i)
        self.edges = {}
        self.owner_of = {}

    def add(self, call, keys):
        found = {}
        for uid, owner, x, y in keys:
            for i in self.index.get((uid, owner), ()):
                u = self.units[i]
                d = math.hypot(float(u['x']) - x, float(u['y']) - y)
                if math.isfinite(d) and d <= POSITION_TOLERANCE:
                    found[i] = min(d, found.get(i, d))
        self.edges[id(call)] = sorted(found, key=lambda i: (found[i], i))

    def _augment(self, root):
        # Iterative augmenting-path search.
        stack = [(root, iter(self.edges.get(root, ())))]
        seen = set()
        path = []
        while stack:
            call, it = stack[-1]
            advanced = False
            for i in it:
                if i in seen:
                    continue
                seen.add(i)
                if i not in self.owner_of:
                    self.owner_of[i] = call
                    for prev_call, prev_i in reversed(path):
                        self.owner_of[prev_i] = prev_call
                    return True
                path.append((call, i))
                nxt = self.owner_of[i]
                stack.append((nxt, iter(self.edges.get(nxt, ()))))
                advanced = True
                break
            if not advanced:
                stack.pop()
                if path:
                    path.pop()
        return False

    def matched(self):
        self.owner_of = {}
        # Assign free nearest units first, then find augmenting paths for the rest.
        rest = []
        for call, es in self.edges.items():
            free = next((i for i in es if i not in self.owner_of), None)
            if free is None:
                rest.append(call)
            else:
                self.owner_of[free] = call
        for call in rest:
            if self.edges[call]:
                self._augment(call)
        return set(self.owner_of.values())


def unwrap_test_wrapper(S):
    """Trigger test maps forward CreateUnit through TT_CreateUnit; check the forwarded calls themselves."""
    name = 'TT_CreateUnit'
    f = S.functions.get(name)
    if not f:
        return
    header = norm(f['header'])
    expected = norm('function TT_CreateUnit takes player p, integer id, real x, real y, real f returns unit')
    lines = [norm(l) for l in f['text'].splitlines() if l.strip()]
    expected_body = [
        'set bj_lastCreatedUnit = CreateUnit(p, id, x, y, f)',
        'if gTTRun and gTTOwner != null and IsPlayerEnemy(p, gTTOwner) then',
        'call GroupAddUnit(gTTSpawn, bj_lastCreatedUnit)',
        'set gTTSpawns = gTTSpawns + 1',
        'if TimerGetElapsed(gTTClock) - gTTLastSpawn > 3.0 then',
        'set gTTBursts = gTTBursts + 1',
        'endif',
        'set gTTLastSpawn = TimerGetElapsed(gTTClock)',
        'endif',
        'return bj_lastCreatedUnit',
    ]
    body = [norm(l) for l in expected_body]
    prefixed = [norm(re.sub(r'\bgTT', 'udg_gTT', l)) for l in expected_body]
    if header != expected or lines not in (body, prefixed) or 'CreateUnit' in S.functions:
        return
    # Indirect references would bypass the forwarded-call checks; keep the original behaviour for those.
    masked = mask_strings(S.src)
    if re.search(r'\bfunction\s+TT_CreateUnit\b', masked.replace(mask_strings(f['header']), '', 1)) or '"TT_CreateUnit"' in S.src:
        return
    for fn, cs in S.calls.items():
        if fn == name:
            S.calls[fn] = [c for c in cs if c['name'] != 'CreateUnit']
        else:
            for c in cs:
                if c['name'] == name:
                    c['name'] = 'CreateUnit'


def iter_order(S, seen):
    return sorted(seen, key=lambda n: S.functions[n]['start'] if n != '<globals>' else -1)


def check_data(jass, units, notes=''):
    """Return (failures, info counts). units: dicts with id, o, x, y."""
    S = Script(jass)
    if 'main' not in S.functions:
        return ['FAIL preplaced_start: no readable JASS function main; start state cannot be checked'], {}
    unwrap_test_wrapper(S)
    seen, edges = traverse(S)
    decls, fails = declarations(notes)
    units = list(units)
    info = Counter()

    def record(c):
        return S.src[S.functions[c['fn']]['start'] + c['start']:S.functions[c['fn']]['start'] + c['end'] + 1]

    # tools/lib/wc3/wegen.py binds named units to existing pre-placed units. Its fallback creates a unit only
    # when none is found: accept it only when the helper has that shape, and verify every binding call.
    binder_ok = False
    if 'GS_Bind' in S.functions and 'GS_Bind' in seen:
        body = S.functions['GS_Bind']['text']
        fallback = [c for c in S.calls['GS_Bind'] if c['name'] in CREATE]
        shape = (len(fallback) == 1 and fallback[0]['name'] == 'CreateUnit'
                 and re.search(r'if\s+best\s*==\s*null\s+then\s+set\s+best\s*=\s*CreateUnit\(\s*p\s*,\s*id\s*,\s*x\s*,\s*y\s*,\s*f\s*\)\s+endif', body)
                 and 'GroupEnumUnitsInRange' in body)
        indirect = any(
            any('GS_Bind' in callbacks(a) for a in c['args']) or (c['name'] == 'ExecuteFunc' and arg(c, 0) == '"GS_Bind"')
            for fn in seen for c in S.calls[fn])
        if shape and not indirect:
            binder_ok = True
            binders = UnitMatcher(units)
            binding_calls = []
            for fn in sorted(seen):
                for c in S.calls[fn]:
                    if c['name'] == 'GS_Bind':
                        binding_calls.append(c)
                        binders.add(c, placement(S, fn, c, (0, 1, 2, 3)))
            bound = binders.matched()
            for c in binding_calls:
                if id(c) in bound:
                    info['bound'] += 1
                else:
                    fails.append('FAIL preplaced_start: j:%d %s: %s binds a unit that is not pre-placed in war3mapUnits.doo'
                                 % (c['line'], c['fn'], record(c)))

    entry = set(root_functions(S))
    valid = []
    for d in decls:
        if d['fn'] in entry:
            fails.append('FAIL preplaced_start_declaration: %s is a map entry point; move the creation into a specific function and declare that function' % d['fn'])
        else:
            valid.append(d)

    def declared(fn, uid):
        matching = [d for d in valid if d['unit'] == '*' or (uid is not None and d['unit'] == uid)]
        for d in matching:
            if d['fn'] == fn:
                return d
        names = {d['fn']: d for d in matching}
        if not names:
            return None
        # Every start-time path to the creating function must pass through a declared caller.
        todo, visited, found = [fn], set(), []
        while todo:
            cur = todo.pop()
            if cur in visited:
                continue
            visited.add(cur)
            if cur in names:
                found.append(names[cur])
                continue
            if cur in entry or not edges.get(cur):
                return None
            todo.extend(edges[cur])
        return found[0] if found else None

    def in_loop(fn, c):
        before = mask_strings(S.functions[fn]['text'][:c['start']])
        depth = 0
        for t in re.findall(r'\b(loop|endloop)\b', before):
            depth += 1 if t == 'loop' else -1
        return depth > 0

    copies = UnitMatcher(units)
    for fn in iter_order(S, seen):
        if not EDITOR.match(fn):
            continue
        for c in S.calls[fn]:
            if c['name'] in CREATE and c['name'] not in S.functions and not in_loop(fn, c):
                copies.add(c, placement(S, fn, c))
    preplaced = copies.matched()

    for fn in iter_order(S, seen):
        if fn == 'GS_Bind' and binder_ok:
            continue
        for c in S.calls[fn]:
            n = c['name']
            if n not in CREATE or n in S.functions:
                continue
            if id(c) in preplaced:
                info['preplaced'] += 1
                continue
            d = declared(fn, unit_id(c))
            if d:
                info[d['kind']] += 1
                continue
            fails.append('FAIL preplaced_start: j:%d %s: %s creates a unit at map start; place it in war3mapUnits.doo '
                         'or declare a genuine carryover, arrival or spawn with START_SCRIPT_UNIT in the design note'
                         % (c['line'], fn, record(c)))
    return fails, dict(info)


def find_note(path):
    d = os.path.dirname(os.path.abspath(path))
    base = os.path.splitext(os.path.basename(path))[0]
    c = sorted(f for f in set(glob.glob(os.path.join(glob.escape(d), 'Design_Note*.md')) +
                               glob.glob(os.path.join(glob.escape(d), glob.escape(base) + '*Design_Note*.md')))
               if 'SECRET' not in os.path.basename(f).upper())
    best = [x for x in c if base.lower() in os.path.basename(x).lower()] or c
    return best[0] if best else None


MAP_TIMEOUT = 60.0
WORKER_ENV = 'WC3_PREPLACED_START_WORKER'
_deadline = threading.local()


class CheckTimeout(BaseException):
    """BaseException so parser error handling cannot turn a timeout into another result."""


def timeout_failure(seconds=None):
    return ['FAIL preplaced_start_timeout: analysis exceeded %g seconds; start state was not verified. '
            'Simplify the script or report the checker problem' % (MAP_TIMEOUT if seconds is None else seconds)], {}


def can_alarm():
    return hasattr(signal, 'setitimer') and threading.current_thread() is threading.main_thread()


@contextlib.contextmanager
def deadline():
    if getattr(_deadline, 'active', False) or not can_alarm():
        yield
        return

    def expired(signum, frame):
        raise CheckTimeout()

    started = time.monotonic()
    previous = signal.getsignal(signal.SIGALRM)
    old_remaining, old_interval = signal.getitimer(signal.ITIMER_REAL)
    limit = MAP_TIMEOUT if not old_remaining else min(MAP_TIMEOUT, old_remaining)
    signal.signal(signal.SIGALRM, expired)
    _deadline.active = True
    try:
        signal.setitimer(signal.ITIMER_REAL, limit)
        yield
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        _deadline.active = False
        signal.signal(signal.SIGALRM, previous if previous is not None else signal.SIG_DFL)
        if old_remaining:
            elapsed = time.monotonic() - started
            signal.setitimer(signal.ITIMER_REAL, max(0.000001, old_remaining - elapsed), old_interval)


def bounded(fn, *args):
    try:
        with deadline():
            result = fn(*args)
        return result
    except CheckTimeout:
        return timeout_failure()


def check_map(path, note=None):
    if not can_alarm() and not os.environ.get(WORKER_ENV):
        # Windows and worker threads: isolate the map in a process that can be killed.
        cmd = [sys.executable, os.path.abspath(__file__), '--worker', os.path.abspath(path)]
        if note:
            cmd += [os.path.abspath(note)]
        env = dict(os.environ, **{WORKER_ENV: '1'})
        try:
            p = subprocess.run(cmd, capture_output=True, text=True, timeout=MAP_TIMEOUT, env=env)
        except subprocess.TimeoutExpired:
            return timeout_failure()
        try:
            if p.returncode != 0:
                raise ValueError('worker exit %d' % p.returncode)
            fails, info = json.loads(p.stdout)
            return fails, info
        except (ValueError, TypeError):
            return ['FAIL preplaced_start: checker worker failed; start state was not verified'], {}
    return bounded(_check_map, path, note)


def _check_map(path, note=None):
    from mpqread import MPQ
    import w3parse
    try:
        with open(path, 'rb') as fh:
            m = MPQ(fh.read())
        j = m.read('war3map.j')
        if j is None:
            j = m.read('scripts\\war3map.j')
        if j is None:
            if m.read('war3map.lua') is not None:
                return ['FAIL preplaced_start: Lua map script is not supported by this check; use war3map.j so the start state can be verified'], {}
            return ['FAIL preplaced_start: war3map.j is missing; start state cannot be checked'], {}
        raw = m.read('war3mapUnits.doo')
        units = w3parse.units(raw) if raw is not None else []
        np = note or find_note(path)
        notes = ''
        if np:
            with open(np, encoding='utf8', errors='replace') as fh:
                notes = fh.read()
        return check_data(j.decode('utf8', 'replace'), units, notes)
    except Exception as e:
        return ['FAIL preplaced_start: cannot read map or design note (%s: %s)' % (type(e).__name__, e)], {}


def main(argv):
    argv = list(argv)
    if os.environ.get(WORKER_ENV) and len(argv) in (2, 3) and argv[0] == '--worker':
        result = _check_map(argv[1], argv[2] if len(argv) == 3 else None)
        print(json.dumps(result))
        return 0
    note = None
    if '--note' in argv:
        i = argv.index('--note')
        if i + 1 >= len(argv):
            print(__doc__)
            return 2
        note = argv[i + 1]
        del argv[i:i + 2]
    if not argv:
        print(__doc__)
        return 2
    rc = 0
    for p in argv:
        fails, info = check_map(p, note)
        for f in fails:
            print(f)
        summary = ', '.join('%s %d' % kv for kv in sorted(info.items())) or 'no unit creation at start'
        print('RESULT preplaced_start (%s): %s (%d FAIL; %s)' %
              (os.path.basename(p), 'FAIL' if fails else 'PASS', len(fails), summary))
        if fails:
            rc = 1
    return rc


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
