#!/usr/bin/env python3
"""fastforward_timers (issue #133): trigger-test fast-forward expires phase timers but preserves long defeat timers in the main run until victory.

Usage: check_fastforward_timers.py SCRIPT.j | MAP.w3x
       exit 1 on FAIL
"""
import ast
import os
import re
import sys

SHORT = 10.0
DRIVE_MARK = '// ---- trigger test: mission stage drive ('
NO_DRIVE_MARK = '// ---- trigger test: no-op stage drive stubs'
FUNC_RE = re.compile(r'^[ \t]*(?:constant\s+)?function\s+(\w+)\s+takes\s+(.*?)\s+returns\s+\w+[^\n]*\n(.*?)^[ \t]*endfunction\b', re.M | re.S)
LEX = re.compile(r'"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'|//[^\n]*')
DEFEAT = {'CustomDefeatBJ', 'TT_Defeat'}
VICTORY = {'CustomVictoryBJ', 'CustomVictorySkipBJ', 'TT_Victory'}
REMOVE = {'RemovePlayer', 'RemovePlayerPreserveUnitsBJ', 'TT_RemovePlayer'}
TIMERS = {'TimerStart', 'TT_TimerStart', 'TT_TimerStartI'}
DIRECTIVE = re.compile(r'^\s*//\s*(TT_PROTECT_TIMER|TT_PHASE_TIMER)\b(.*)$', re.M)


def uncomment(text):
    return LEX.sub(lambda m: '' if m.group(0).startswith('//') else m.group(0), text)


def mask(text):
    def rep(m):
        s = m.group(0)
        if s.startswith('//'):
            return ' ' * len(s)
        return s[0] + ' ' * (len(s) - 2) + s[-1]
    return LEX.sub(rep, text)


def split_args(s):
    out, depth, start = [], 0, 0
    for i, c in enumerate(mask(s)):
        if c in '([':
            depth += 1
        elif c in ')]':
            depth -= 1
        elif c == ',' and depth == 0:
            out.append(s[start:i].strip())
            start = i + 1
    if s.strip():
        out.append(s[start:].strip())
    return out


def calls(text):
    """(name, raw arguments) of every call outside comments and strings."""
    t = uncomment(text)
    msk = mask(t)
    out = []
    for m in re.finditer(r'\b([A-Za-z_]\w*)\s*\(', msk):
        depth = 0
        for j in range(m.end() - 1, len(msk)):
            if msk[j] == '(':
                depth += 1
            elif msk[j] == ')':
                depth -= 1
                if depth == 0:
                    out.append((m.group(1), split_args(t[m.end():j])))
                    break
    return out


def norm(s):
    return re.sub(r'\s+', '', s)


def split_drive(j):
    """Split a generated script into the mission/harness part and the appended drive file."""
    pos = [j.find(m) for m in (DRIVE_MARK, NO_DRIVE_MARK) if j.find(m) >= 0]
    if not pos:
        return j, ''
    p = min(pos)
    return j[:p], j[p:]


def declarations(drive):
    out, errors = {}, []
    for m in DIRECTIVE.finditer(drive or ''):
        kind, rest = m.group(1), m.group(2).strip()
        d = re.fullmatch(r'(\w+)\s*::\s*(\S.*)', rest)
        if not d:
            errors.append('invalid %s declaration: use // %s <callback> :: <reason>' % (kind, kind))
            continue
        cb = d.group(1)
        if cb in out and out[cb] != kind:
            errors.append('conflicting fast-forward declarations for timer callback %s' % cb)
        out[cb] = kind
    return out, errors


def timer_call(name, a):
    if name == 'TT_TimerStartI' and len(a) == 5:
        a = a[1:]
    elif name not in ('TimerStart', 'TT_TimerStart') or len(a) != 4:
        return None
    m = re.fullmatch(r'function\s+(\w+)', a[3])
    cb = m.group(1) if m else None
    if cb and cb.startswith('TTcb_'):
        cb = cb[5:]
    return {'timer': a[0], 'duration': a[1], 'periodic': a[2], 'callback': cb}


def analyse(j, drive='', timers=None):
    """Return (modes, errors). modes: callback -> 0 phase/other, 1 long defeat timer, 2 declared protected timer."""
    funcs = {}
    for m in FUNC_RE.finditer(j):
        funcs[m.group(1)] = m.group(3)
    body_calls = {n: calls(b) for n, b in funcs.items()}

    constants = {}
    gm = re.search(r'^globals\s*$(.*?)^endglobals', j, re.M | re.S)
    if gm:
        for m in re.finditer(r'^\s*constant\s+(?:real|integer)\s+(\w+)\s*=\s*(.+)$', uncomment(gm.group(1)), re.M):
            constants[m.group(1)] = m.group(2).strip()

    def duration(expr, seen=()):
        try:
            tree = ast.parse(expr.strip(), mode='eval').body
        except SyntaxError:
            return None

        def ev(n):
            if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)) and not isinstance(n.value, bool):
                return float(n.value)
            if isinstance(n, ast.Name) and n.id in constants and n.id not in seen:
                return duration(constants[n.id], seen + (n.id,))
            if isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.USub):
                v = ev(n.operand)
                return None if v is None else -v
            if isinstance(n, ast.BinOp) and isinstance(n.op, (ast.Add, ast.Sub, ast.Mult, ast.Div)):
                a, b = ev(n.left), ev(n.right)
                if a is None or b is None:
                    return None
                if isinstance(n.op, ast.Add):
                    return a + b
                if isinstance(n.op, ast.Sub):
                    return a - b
                if isinstance(n.op, ast.Mult):
                    return a * b
                return a / b if b else None
            return None
        try:
            return ev(tree)
        except (OverflowError, ValueError):
            return None

    bindings = []  # function, trigger, action/condition, callback
    for n, cs in body_calls.items():
        for name, a in cs:
            if len(a) < 2:
                continue
            if name == 'TriggerAddAction':
                kind = 'action'
            elif name in ('TriggerAddCondition', 'TriggerAddConditionBJ'):
                kind = 'condition'
            else:
                continue
            for cb in re.findall(r'\bfunction\s+(\w+)', mask(a[1])):
                bindings.append((n, norm(a[0]), kind, cb))

    local_triggers = {n: set(re.findall(r'\blocal\s+trigger\s+(?:array\s+)?(\w+)', mask(b))) for n, b in funcs.items()}

    def trigger_targets(n, trig, kinds):
        trig = norm(trig)
        base = trig.split('[')[0]
        out = []
        for owner, bound, kind, cb in bindings:
            if bound != trig or kind not in kinds:
                continue
            is_local = base in local_triggers.get(n, ())
            if is_local:
                if owner == n:
                    out.append(cb)
            elif base not in local_triggers.get(owner, ()):
                out.append(cb)
        return out

    def callback_refs(text):
        return re.findall(r'\bfunction\s+(\w+)', mask(text))

    def scan(start, delayed):
        """Reachable outcomes through code the callback executes. Registering an unused trigger does not execute it."""
        seen, stack = set(), [start]
        defeat = victory = False
        deferred = []
        while stack:
            n = stack.pop()
            if n in seen or n not in funcs:
                continue
            seen.add(n)
            for name, a in body_calls[n]:
                if name in DEFEAT:
                    defeat = True
                elif name in VICTORY:
                    victory = True
                elif name in REMOVE and len(a) >= 2:
                    if norm(a[1]) == 'PLAYER_GAME_RESULT_DEFEAT':
                        defeat = True
                    elif norm(a[1]) == 'PLAYER_GAME_RESULT_VICTORY':
                        victory = True
                elif name == 'ExecuteFunc' and a:
                    m = re.fullmatch(r'"(\w+)"', a[0])
                    if m:
                        stack.append(m.group(1))
                elif name in ('TriggerExecute', 'TriggerEvaluate', 'ConditionalTriggerExecute', 'TriggerExecuteWait',
                              'TriggerExecuteWaitBJ', 'TriggerExecuteBJ') and a:
                    kinds = set()
                    if name != 'TriggerEvaluate':
                        kinds.add('action')
                    if name != 'TriggerExecute':
                        kinds.add('condition')
                    stack.extend(trigger_targets(n, a[0], kinds))
                elif name in TIMERS:
                    tc = timer_call(name, a)
                    if delayed and tc and tc['callback'] and norm(tc['periodic']) != 'true':
                        d = duration(tc['duration'])
                        if d is not None and d <= SHORT:
                            deferred.append(tc['callback'])
                else:
                    if name in funcs and not name.startswith('TT_'):
                        stack.append(name)
                    if name == 'ForGroup' or name == 'ForForce' or name == 'ForceEnumPlayers' or name.startswith('Enum') \
                            or name.startswith('GroupEnum') or name.startswith('GroupPick') or name == 'ForcePickRandomPlayer':
                        for arg in a:
                            stack.extend(callback_refs(arg))
        return defeat, victory, deferred

    def outcomes(cb, seen=None):
        seen = set() if seen is None else seen
        if cb in seen:
            return False, False
        seen.add(cb)
        defeat, victory, deferred = scan(cb, True)
        for d in deferred:
            dd, dv = outcomes(d, seen)
            # A short delay before a defeat is part of the same defeat. A follow-up that can win is its own phase.
            if dd and not dv:
                defeat = True
        return defeat, victory

    if timers is None:
        timers = []
        for n, cs in body_calls.items():
            if n.startswith('TT_') or n.startswith('TTcb_'):
                continue
            for name, a in cs:
                tc = timer_call(name, a)
                if tc and tc['callback'] and tc['callback'] in funcs and tc['callback'] != n:
                    if tc['callback'] not in timers and not tc['callback'].startswith('TT_'):
                        timers.append(tc['callback'])

    decl, errors = declarations(drive)
    modes = {}
    for cb in timers:
        d, v = outcomes(cb)
        modes[cb] = 1 if d and not v else 0
    for cb, kind in decl.items():
        if cb not in modes:
            errors.append('%s names %s, which is not a wrapped mission timer callback' % (kind, cb))
        else:
            modes[cb] = 2 if kind == 'TT_PROTECT_TIMER' else 0
    return modes, errors


def classifier_jass(timers, modes):
    out = ['function TT_DefeatTimerMode takes integer i returns integer']
    for i, cb in enumerate(timers):
        mode = modes.get(cb, 0)
        if mode:
            out += ['    if i == %d then' % i, '        return %d' % mode, '    endif']
    out += ['    return 0', 'endfunction']
    return '\n'.join(out)


# ---- execute the generated fast-forward functions against synthetic timers ----
TOKEN = re.compile(r'\s*(?:"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'|(?:\d+\.\d*|\.\d+|\d+)|[A-Za-z_]\w*|==|!=|<=|>=|[^\s])')
JASS_LITERAL = {'true': 'True', 'false': 'False', 'null': 'None'}


class _Return(Exception):
    def __init__(self, value=None):
        self.value = value


class _Exit(Exception):
    pass


class Sim:
    def __init__(self, j):
        self.j = re.sub(r'\budg_((?:gTT|TT_)\w+)', r'\1', j)
        self.funcs = {m.group(1): (m.group(2), m.group(3)) for m in FUNC_RE.finditer(self.j)}
        self.parsed = {}
        self.g = {}
        self.h = {}
        self.timers = {}
        self.expired = []
        self.steps = 0
        gm = re.search(r'^globals\s*$(.*?)^endglobals', self.j, re.M | re.S)
        if gm:
            for line in uncomment(gm.group(1)).splitlines():
                m = re.match(r'\s*(?:constant\s+)?(\w+)\s+(array\s+)?(\w+)\s*(?:=\s*(.*?))?\s*$', line)
                if m:
                    typ, arr, name, val = m.groups()
                    if arr:
                        self.g[name] = {}
                    elif val in ('true', 'false', 'null'):
                        self.g[name] = {'true': True, 'false': False, 'null': None}[val]
                    elif val is not None and re.fullmatch(r'-?(?:\d+\.?\d*|\.\d+)', val):
                        self.g[name] = float(val) if '.' in val else int(val)
                    else:
                        self.g[name] = False if typ == 'boolean' else 0 if typ in ('integer', 'real') else None

    def parse(self, name):
        if name in self.parsed:
            return self.parsed[name]
        lines = [l.strip() for l in uncomment(self.funcs[name][1]).splitlines() if l.strip()]
        pos = [0]

        def block(stop):
            out = []
            while pos[0] < len(lines):
                l = lines[pos[0]]
                word = l.split()[0]
                if word in stop:
                    return out
                pos[0] += 1
                if word == 'if':
                    branches = []
                    if not l.endswith(' then'):
                        raise ValueError('unsupported JASS: ' + l)
                    cond = l[3:-5]
                    body = block({'elseif', 'else', 'endif'})
                    branches.append((cond, body))
                    other = []
                    while True:
                        if pos[0] >= len(lines):
                            raise ValueError('unterminated if')
                        x = lines[pos[0]]
                        pos[0] += 1
                        if x.startswith('elseif '):
                            branches.append((x[7:-5], block({'elseif', 'else', 'endif'})))
                        elif x == 'else':
                            other = block({'endif'})
                        elif x == 'endif':
                            break
                        else:
                            raise ValueError('unsupported JASS: ' + x)
                    out.append(('if', branches, other))
                elif word == 'loop':
                    out.append(('loop', block({'endloop'})))
                    if pos[0] >= len(lines):
                        raise ValueError('unterminated loop')
                    pos[0] += 1
                elif word == 'local':
                    m = re.fullmatch(r'local\s+\w+\s+(array\s+)?(\w+)(?:\s*=\s*(.*))?', l)
                    if not m:
                        raise ValueError('unsupported JASS: ' + l)
                    out.append(('local', m.group(2), m.group(3), bool(m.group(1))))
                elif word == 'set':
                    m = re.fullmatch(r'set\s+(\w+)(?:\[(.*)\])?\s*=\s*(.*)', l)
                    if not m:
                        raise ValueError('unsupported JASS: ' + l)
                    out.append(('set', m.group(1), m.group(2), m.group(3)))
                elif word == 'call':
                    out.append(('call', l[5:]))
                elif word == 'return':
                    out.append(('return', l[6:].strip()))
                elif word == 'exitwhen':
                    out.append(('exitwhen', l[8:].strip()))
                else:
                    raise ValueError('unsupported JASS: ' + l)
            return out

        tree = block(set())
        self.parsed[name] = tree
        return tree

    def lookup(self, name, env):
        if name in env:
            return env[name]
        if name in self.g:
            return self.g[name]
        raise ValueError('unknown JASS variable ' + name)

    def ev(self, expr, env):
        toks = [t.strip() for t in TOKEN.findall(expr) if t.strip()]
        py = ' '.join(JASS_LITERAL.get(t, t) for t in toks)
        node = ast.parse(py, mode='eval').body

        def e(n):
            if isinstance(n, ast.Constant):
                return n.value
            if isinstance(n, ast.Name):
                if n.id.startswith('function '):
                    return n.id
                return self.lookup(n.id, env)
            if isinstance(n, ast.Subscript):
                arr = self.lookup(n.value.id, env) if isinstance(n.value, ast.Name) else e(n.value)
                return arr.get(e(n.slice)) if isinstance(arr, dict) else None
            if isinstance(n, ast.BoolOp):
                if isinstance(n.op, ast.And):
                    return all(e(v) for v in n.values)
                return any(e(v) for v in n.values)
            if isinstance(n, ast.UnaryOp):
                if isinstance(n.op, ast.Not):
                    return not e(n.operand)
                if isinstance(n.op, ast.USub):
                    return -e(n.operand)
            if isinstance(n, ast.BinOp):
                a, b = e(n.left), e(n.right)
                if isinstance(n.op, ast.Add):
                    return a + b
                if isinstance(n.op, ast.Sub):
                    return a - b
                if isinstance(n.op, ast.Mult):
                    return a * b
                if isinstance(n.op, ast.Div):
                    return a / b
            if isinstance(n, ast.Compare) and len(n.ops) == 1:
                a, b, op = e(n.left), e(n.comparators[0]), n.ops[0]
                if isinstance(op, ast.Eq):
                    return a == b
                if isinstance(op, ast.NotEq):
                    return a != b
                if isinstance(op, ast.Gt):
                    return a > b
                if isinstance(op, ast.GtE):
                    return a >= b
                if isinstance(op, ast.Lt):
                    return a < b
                if isinstance(op, ast.LtE):
                    return a <= b
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Name):
                return self.call(n.func.id, [e(a) for a in n.args])
            if isinstance(n, (ast.List, ast.Tuple)):
                raise ValueError('unsupported expression: ' + expr)
            raise ValueError('unsupported expression: ' + expr)
        return e(node)

    def call(self, name, a):
        if name == 'GetHandleId':
            return a[0]
        m = re.fullmatch(r'Save(Integer|Boolean|Real)', name)
        if m:
            self.h[(a[1], a[2], m.group(1))] = a[3]
            return None
        m = re.fullmatch(r'Load(Integer|Boolean|Real)', name)
        if m:
            return self.h.get((a[1], a[2], m.group(1)), False if m.group(1) == 'Boolean' else 0)
        if name in ('PauseTimer', 'ResumeTimer'):
            return None
        if name == 'TimerGetRemaining':
            return self.timers[a[0]]['remaining']
        if name == 'TimerStart':
            self.timers[a[0]]['remaining'] = a[1]
            self.timers[a[0]]['periodic'] = a[2]
            return None
        if name == 'RMaxBJ':
            return max(a)
        if name == 'I2S':
            return str(a[0])
        if name == 'TT_Log':
            return None
        if name == 'ExecuteFunc':
            target = a[0]
            m = re.fullmatch(r'TT_Expire_(\d+)', target or '')
            if m:
                t = self.g.get('gTTRT')
                self.expired.append(t)
                if t in self.timers:
                    self.timers[t]['remaining'] = 0.01
                return None
            if target in self.funcs and target.startswith('TT_') and target != 'TT_FastForward':
                return self.call(target, [])
            raise ValueError('unsupported ExecuteFunc ' + str(target))
        if name not in self.funcs:
            raise ValueError('unsupported JASS call ' + name)
        params, _ = self.funcs[name]
        env = {}
        if params.strip() != 'nothing':
            for p, v in zip(params.split(','), a):
                env[p.split()[-1]] = v
        try:
            self.run(self.parse(name), env)
        except _Return as r:
            return r.value
        return None

    def run(self, tree, env):
        for st in tree:
            self.steps += 1
            if self.steps > 20000:
                raise ValueError('fast-forward simulation did not end')
            k = st[0]
            if k == 'if':
                for cond, body in st[1]:
                    if self.ev(cond, env):
                        self.run(body, env)
                        break
                else:
                    self.run(st[2], env)
            elif k == 'loop':
                try:
                    while True:
                        self.run(st[1], env)
                except _Exit:
                    pass
            elif k == 'exitwhen':
                if self.ev(st[1], env):
                    raise _Exit()
            elif k == 'local':
                env[st[1]] = {} if st[3] else self.ev(st[2], env) if st[2] is not None else None
            elif k == 'set':
                v = self.ev(st[3], env)
                if st[2] is not None:
                    self.lookup(st[1], env)[self.ev(st[2], env)] = v
                elif st[1] in env:
                    env[st[1]] = v
                elif st[1] in self.g:
                    self.g[st[1]] = v
                else:
                    raise ValueError('unknown JASS variable ' + st[1])
            elif k == 'call':
                self.ev(st[1], env)
            elif k == 'return':
                raise _Return(self.ev(st[1], env) if st[1] else None)

    def start(self, handle, index, dur, periodic=False, paused=False):
        self.timers[handle] = {'remaining': dur, 'periodic': periodic}
        if index is None:
            raise ValueError('timer index missing')
        self.g.setdefault('gTTH', None)
        self.call('TT_TimerStartI', [index, handle, dur, periodic, None])


def scenario(j, entries, variant=0, victory=0, cine=False):
    """entries: (callback index, duration, periodic, paused). Returns (expired handles, simulation)."""
    s = Sim(j)
    s.g.update({'gTTVariant': variant, 'gTTVictory': victory, 'gTTCine': cine})
    for h, (idx, dur, periodic, paused) in enumerate(entries, 1):
        s.start(h, idx, dur, periodic, paused)
        if paused:
            s.call('TT_PauseTimer', [h])
    s.call('TT_FastForward', [])
    return set(s.expired), s


def wrapped_timers(j):
    """Callback names by index from the generated expiration functions."""
    out = {}
    for m in FUNC_RE.finditer(j):
        x = re.fullmatch(r'TT_Expire_(\d+)', m.group(1))
        if x:
            c = re.search(r'\bfunction\s+TTcb_(\w+)', uncomment(m.group(3)))
            if c:
                out[int(x.group(1))] = c.group(1)
    return out


def check(j, source=None, drive=None):
    j = j.replace('\r\n', '\n')
    if not re.search(r'^function\s+TT_FastForward\s+takes\b', j, re.M):
        if re.search(r'^function\s+TT_Run\s+takes\b', j, re.M):
            return ['TT_FastForward missing: cannot verify fast-forward of mission timers']
        return []   # not a mission trigger test
    part, appended = split_drive(j)
    wrapped = wrapped_timers(part)
    # Index gaps cannot be produced by the generator; reject them rather than mis-map callbacks.
    names = [wrapped.get(i) for i in range(max(wrapped) + 1)] if wrapped else []
    if any(n is None for n in names):
        return ['generated timer expiration functions are incomplete']
    src = part if source is None else source
    drv = appended if drive is None else drive
    modes, errors = analyse(src, drv, names)
    fails = list(errors)
    vm = re.search(r'^\s*integer\s+(?:udg_)?gTTVariant\s*=\s*(\d+)', j, re.M)
    variant = int(vm.group(1)) if vm else 0
    phase_indices = [i for i, n in enumerate(names) if modes.get(n, 0) == 0]
    # A callback index outside the classifier always represents an ordinary phase timer.
    phase = phase_indices[0] if phase_indices else len(names)

    def run(entries, **kw):
        return scenario(j, entries, **kw)

    try:
        expired, _ = run([(phase, 60.0, False, False)])
        if expired != {1}:
            fails.append('TT_FastForward does not expire an ordinary phase timer')
        expired, _ = run([(phase, 60.0, True, False), (phase, 60.0, False, True)])
        if expired:
            fails.append('TT_FastForward expires a periodic or paused timer')
        expired, _ = run([(phase, 60.0, False, False)], cine=True)
        if expired:
            fails.append('TT_FastForward expires timers during a cinematic')

        for i, cb in enumerate(names):
            mode = modes.get(cb, 0)
            entry = [(i, 1260.0, False, False)]
            expired, s = run(entry)
            if mode:
                if expired:
                    fails.append('%s: main-run fast-forward expires this defeat timer before victory; regenerate the test map'
                                 % cb)
                elif i not in [s.h.get((t, 901, 'Integer'), 0) - 1
                               for t in s.g.get('gTTFT', {}).values() if t is not None]:
                    fails.append('%s: preserved defeat timer is no longer registered for later expiration' % cb)
                for kw, label in (({'victory': 1}, 'after victory'), ({'variant': 1}, 'in the defeat run')):
                    ex, _ = run(entry, **kw)
                    if ex != {1}:
                        fails.append('%s: TT_FastForward no longer expires this timer %s' % (cb, label))
                ex, _ = run([(i, 3.0, False, False)])
                if mode == 1 and ex != {1}:
                    fails.append('%s: short delayed defeat timer is no longer fast-forwarded' % cb)
                if mode == 2 and ex:
                    fails.append('%s: timer declared with TT_PROTECT_TIMER is expired' % cb)
            else:
                if expired != {1}:
                    fails.append('%s: TT_FastForward does not expire this phase timer' % cb)
        if variant == 1:
            for i, cb in enumerate(names):
                ex, _ = run([(i, 1260.0, False, False)], variant=1)
                if ex != {1}:
                    msg = '%s: defeat run must still fast-forward this timer' % cb
                    if msg not in fails:
                        fails.append(msg)
    except (ValueError, KeyError, TypeError, IndexError, SyntaxError, AttributeError, RecursionError, ZeroDivisionError) as e:
        fails.append('cannot simulate TT_FastForward: %s' % e)
    return fails


def read(path):
    if path.lower().endswith(('.w3x', '.w3m')):
        d = os.path.dirname(os.path.abspath(__file__))
        sys.path.insert(0, os.path.join(d, '..', 'lib', 'wc3'))
        from mpqread import MPQ
        return (MPQ(open(path, 'rb').read()).read('war3map.j') or b'').decode('utf8', 'replace')
    with open(path, encoding='utf8', errors='replace') as f:
        return f.read()


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    bad = False
    for p in argv[1:]:
        fails = check(read(p))
        for f in fails:
            print('FAIL fastforward_timers: %s: %s' % (p, f))
        if not fails:
            print('OK fastforward_timers: ' + p)
        bad |= bool(fails)
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
