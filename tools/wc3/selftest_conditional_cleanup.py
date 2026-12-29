#!/usr/bin/env python3
"""Regression selftest (#126): conditional cleanup timers report never started, pending, overdue, paused and expired
separately; ordinary timers keep their never-fired WATCH. Executes the generated JASS in a small simulator.

Run from the repository root:
  python3 tools/wc3/selftest_conditional_cleanup.py
"""
import os
import re
import shutil
import sys
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
FIXTURES = os.path.join(ROOT, "tests", "fixtures", "conditional_cleanup")
sys.path[:0] = [os.path.join(HERE, "mission_testmap"), os.path.join(HERE, "mission")]
import gen_trigger_test as G  # noqa: E402
import death_fallback as DF  # noqa: E402


TOKEN = re.compile(r'\s+|"(?:\\.|[^"\\])*"|\'[^\']*\'|\d+\.?\d*|\.\d+|[A-Za-z_]\w*|==|!=|<=|>=|[^\s]')


class Handle:
    def __init__(self, kind, ident):
        self.kind = kind
        self.id = ident
        self.callback = None
        self.due = 0.0
        self.active = False
        self.paused = False
        self.remaining = 0.0
        self.periodic = False
        self.destroyed = False
        self.data = {}
        self.typ = 0


class BreakLoop(Exception):
    pass


class Return(Exception):
    def __init__(self, value=None):
        self.value = value


class Sim:
    """Executes the generated JASS functions needed for the cleanup scenarios."""

    def __init__(self, source):
        self.time = 0.0
        self.g = {}
        self.fn = {}
        self.logs = []
        self.expired = None
        self.handles = []
        self.removed = []
        self.trigger_unit = None
        self.g['UNIT_TYPE_STRUCTURE'] = 1
        for f in G.funcs(source):
            self.fn[f[0]] = f
        block = re.search(r'^globals\s*$(.*?)^endglobals', source, re.M | re.S).group(1)
        for line in block.splitlines():
            line = G._pz_code(line)
            m = re.match(r'(?:constant\s+)?(\w+)\s+(array\s+)?(\w+)(?:\s*=\s*(.*))?$', line)
            if m:
                typ, arr, name, init = m.groups()
                if arr:
                    self.g[name] = Array(default(typ))
                elif init is not None:
                    try:
                        self.g[name] = self.eval(init, {})
                    except AssertionError:
                        # Unrelated harness globals use natives that these timer scenarios do not call.
                        self.g[name] = default(typ)
                else:
                    self.g[name] = default(typ)

    def new(self, kind):
        h = Handle(kind, len(self.handles) + 100)
        self.handles.append(h)
        return h

    def eval(self, text, loc):
        toks = [t for t in TOKEN.findall(text) if not t.isspace()]
        pos = [0]

        def peek():
            return toks[pos[0]] if pos[0] < len(toks) else None

        def take(expected=None):
            t = peek()
            if expected is not None and t != expected:
                raise AssertionError('expected %r, got %r in %s' % (expected, t, text))
            pos[0] += 1
            return t

        prec = {'or': 1, 'and': 2, '==': 3, '!=': 3, '<': 4, '>': 4, '<=': 4, '>=': 4,
                '+': 5, '-': 5, '*': 6, '/': 6}

        def primary():
            t = take()
            if t is None:
                raise AssertionError('unexpected end of expression: ' + text)
            if t == '(':
                v = expr(0)
                take(')')
                return v
            if t in ('-', 'not'):
                v = primary()
                return -v if t == '-' else not v
            if t == 'function':
                return ('code', take())
            if t.startswith('"'):
                return t[1:-1]
            if t.startswith("'"):
                return int.from_bytes(t[1:-1].encode(), 'big')
            if re.fullmatch(r'\d+', t):
                return int(t)
            if re.fullmatch(r'\d+\.?\d*|\.\d+', t):
                return float(t)
            if t in ('true', 'false', 'null'):
                return {'true': True, 'false': False, 'null': None}[t]
            if peek() == '(':
                take()
                values = []
                if peek() != ')':
                    while True:
                        values.append(expr(0))
                        if peek() != ',':
                            break
                        take(',')
                take(')')
                return self.call(t, *values)
            if peek() == '[':
                take()
                idx = expr(0)
                take(']')
                return self.lookup(t, loc)[idx]
            return self.lookup(t, loc)

        def expr(level):
            left = primary()
            while peek() in prec and prec[peek()] > level:
                op = take()
                right = expr(prec[op])
                if op == 'and':
                    left = bool(left and right)
                elif op == 'or':
                    left = bool(left or right)
                elif op == '==':
                    left = left == right
                elif op == '!=':
                    left = left != right
                elif op == '<':
                    left = left < right
                elif op == '>':
                    left = left > right
                elif op == '<=':
                    left = left <= right
                elif op == '>=':
                    left = left >= right
                elif op == '+':
                    left = left + right
                elif op == '-':
                    left = left - right
                elif op == '*':
                    left = left * right
                elif op == '/':
                    left = left / right
            return left

        value = expr(0)
        assert pos[0] == len(toks), 'unparsed expression: ' + text
        return value

    def lookup(self, name, loc):
        if name in loc:
            return loc[name]
        if name in self.g:
            return self.g[name]
        raise AssertionError('unknown variable: ' + name)

    def assign(self, target, value, loc):
        m = re.fullmatch(r'(\w+)(?:\[(.*)\])?', target.strip())
        name, idx = m.groups()
        if idx is not None:
            self.lookup(name, loc)[self.eval(idx, loc)] = value
        elif name in loc:
            loc[name] = value
        else:
            self.g[name] = value

    def call(self, name, *a):
        if name in ('TT_Log', 'TT_Res'):
            return self.native(name)(*a)
        if name in self.fn:
            f = self.fn[name]
            params = [] if f[1].strip() == 'nothing' else [p.split()[-1] for p in f[1].split(',')]
            loc = dict(zip(params, a))
            try:
                self.block([G._pz_code(l) for l in f[2].splitlines() if G._pz_code(l)], loc)
            except Return as r:
                return r.value
            return None
        n = self.native(name)
        if n is None:
            raise AssertionError('unknown function: ' + name)
        return n(*a)

    def native(self, name):
        def start(t, d, p, cb):
            if t is not None:
                t.callback = cb[1] if cb else None
                t.due = self.time + d
                t.active = True
                t.paused = False
                t.periodic = p

        def elapsed(t):
            return self.time if t is self.g.get('gTTClock') else 0.0

        def remaining(t):
            if not t.active:
                return 0.0
            return t.remaining if t.paused else max(0.0, t.due - self.time)

        def pause(t):
            if not t.paused:
                t.remaining = remaining(t)
                t.paused = True

        def resume(t):
            if t.paused:
                t.due = self.time + t.remaining
                t.paused = False

        def destroy(t):
            t.active = False
            t.destroyed = True

        def save(h, k, c, v):
            h.data[(k, c)] = v
            return True

        def load(default_value):
            return lambda h, k, c: h.data.get((k, c), default_value)

        def flush(h, k):
            for key in list(h.data):
                if key[0] == k:
                    del h.data[key]

        def remove(u):
            self.removed.append(u)

        table = {
            'CreateTimer': lambda: self.new('timer'),
            'InitHashtable': lambda: self.new('hashtable'),
            'GetHandleId': lambda h: 0 if h is None else h.id,
            'TimerStart': start,
            'DestroyTimer': destroy,
            'DestroyTimerBJ': destroy,
            'TimerGetElapsed': elapsed,
            'TimerGetRemaining': remaining,
            'PauseTimer': pause,
            'ResumeTimer': resume,
            'GetExpiredTimer': lambda: self.expired,
            'SaveInteger': save, 'SaveReal': save, 'SaveBoolean': save,
            'SaveUnitHandle': save, 'SaveEffectHandle': save,
            'LoadInteger': load(0), 'LoadReal': load(0.0), 'LoadBoolean': load(False),
            'LoadUnitHandle': load(None), 'LoadEffectHandle': load(None),
            'FlushChildHashtable': flush,
            'I2S': str, 'R2I': int, 'R2SW': lambda v, w, p: format(v, '.' + str(p) + 'f'), 'RMaxBJ': max, 'RMinBJ': min,
            'ExecuteFunc': lambda n: self.call(n),
            'TT_Log': lambda s: self.logs.append(s),
            'TT_Res': lambda r, s: self.logs.append({1: 'OK', 2: 'WATCH', 3: 'FAIL'}[r] + ' ' + s),
            'RemoveUnit': remove,
            'DestroyEffect': lambda e: None,
            'GetTriggerUnit': lambda: self.trigger_unit,
            'GetUnitTypeId': lambda u: u.typ,
            'GetUnitX': lambda u: 0.0,
            'GetUnitY': lambda u: 0.0,
            'GetUnitFacing': lambda u: 0.0,
            'GetOwningPlayer': lambda u: None,
            'AddSpecialEffect': lambda *a: self.new('effect'),
            'ShowUnit': lambda *a: None,
            'IsUnitType': lambda *a: False,
            'CreateCorpse': lambda *a: None,
        }
        return table.get(name)

    def block(self, lines, loc):
        pc = 0
        steps = 0
        while pc < len(lines):
            steps += 1
            assert steps < 20000, 'simulation did not terminate'
            s = lines[pc]
            if s.startswith('local '):
                decl = s[6:]
                if '=' in decl:
                    left, right = decl.split('=', 1)
                    typ, name = left.split()[-2:]
                    loc[name] = self.eval(right.strip(), loc)
                else:
                    typ, name = decl.split()[-2:]
                    loc[name] = default(typ)
                pc += 1
            elif s.startswith('set '):
                left, right = s[4:].split('=', 1)
                self.assign(left, self.eval(right.strip(), loc), loc)
                pc += 1
            elif s.startswith('call '):
                self.eval(s[5:], loc)
                pc += 1
            elif s == 'return' or s.startswith('return '):
                raise Return(None if s == 'return' else self.eval(s[7:], loc))
            elif s.startswith('exitwhen '):
                if self.eval(s[9:], loc):
                    raise BreakLoop()
                pc += 1
            elif s == 'loop' or s.startswith('if '):
                end, cuts = closing(lines, pc)
                if s == 'loop':
                    count = 0
                    try:
                        while True:
                            count += 1
                            assert count < 10000, 'loop did not terminate'
                            self.block(lines[pc + 1:end], loc)
                    except BreakLoop:
                        pass
                else:
                    boundaries = [pc] + cuts + [end]
                    for j in range(len(boundaries) - 1):
                        a, b = boundaries[j], boundaries[j + 1]
                        head = lines[a]
                        if head == 'else' or self.eval(re.sub(r'^(?:if|elseif)\s+', '', head)[:-5], loc):
                            self.block(lines[a + 1:b], loc)
                            break
                pc = end + 1
            else:
                raise AssertionError('unsupported statement: ' + s)

    def fire(self, t):
        assert t.active and not t.destroyed, 'timer is not active'
        previous = self.expired
        self.expired = t
        if not t.periodic:
            t.active = False
        try:
            self.call(t.callback)
        finally:
            self.expired = previous

    def advance(self, seconds, run=True):
        self.time += seconds
        if run:
            for t in list(self.handles):
                if t.kind == 'timer' and t.active and not t.paused and t.due <= self.time and t.callback:
                    self.fire(t)

    def timers(self):
        return [h for h in self.handles if h.kind == 'timer' and h is not self.g.get('gTTClock')]

    def report(self):
        report = self.fn['TT_Report'][2]
        start = report.index('    set i = 0\n    loop\n        exitwhen i >= TT_NTIMERS')
        end = report.index('    // waves', start)
        self.logs = []
        lines = [G._pz_code(l) for l in report[start:end].splitlines() if G._pz_code(l)]
        self.block(lines, {'i': 0})
        return list(self.logs)

    def die(self, unit_id):
        u = self.new('unit')
        u.typ = int.from_bytes(unit_id.encode(), 'big')
        self.trigger_unit = u
        self.call('DF_OnDeath')
        return u


class Array(dict):
    def __init__(self, value):
        super().__init__()
        self.value = value

    def __missing__(self, key):
        self[key] = self.value
        return self.value


def default(typ):
    return {'integer': 0, 'real': 0.0, 'boolean': False}.get(typ)


def closing(lines, pc):
    depth = 0
    cuts = []
    for i in range(pc, len(lines)):
        s = lines[i]
        if s == 'loop' or s.startswith('if '):
            depth += 1
        elif s in ('endif', 'endloop'):
            depth -= 1
            if depth == 0:
                return i, cuts
        elif depth == 1 and (s == 'else' or s.startswith('elseif ')):
            cuts.append(i)
    raise AssertionError('unclosed block')


def eq(actual, expected):
    assert actual == expected, "expected %r, got %r" % (expected, actual)


def fixture(name):
    with open(os.path.join(FIXTURES, name), encoding="utf-8") as f:
        return f.read()


def death_script():
    base = ("globals\n    unit gHero = null\nendglobals\n"
            "function OrdinaryTimer takes nothing returns nothing\n    call DestroyEffect(null)\nendfunction\n"
            "function main takes nothing returns nothing\n"
            "    set gHero = CreateUnit(Player(0), 'Hpal', 0.0, 0.0, 0.0)\n"
            "    call TimerStart(CreateTimer(), 5.0, false, function OrdinaryTimer)\nendfunction\n"
            "function config takes nothing returns nothing\nendfunction\n")
    return DF.inject(base, [dict(unit="h004", fx="effect.mdl", rubble="rubble.mdl", corpse="", decay=5.0)])


def build(j):
    return G.build_script(j, G.analyse(j), "main", "t", "logs", 1.0)[0]


CACHE = {}


def generated(kind="death"):
    if kind not in CACHE:
        CACHE[kind] = build(death_script() if kind == "death" else fixture(kind))
    return CACHE[kind]


def sim(kind="death"):
    s = Sim(generated(kind))
    s.call("TT_Static")
    return s


def registered(s=None):
    s = s or sim()
    s.g["gDFN"] = 1
    s.g["gDFType"][0] = int.from_bytes(b"h004", "big")
    s.g["gDFFx"][0] = "effect.mdl"
    s.g["gDFRubble"][0] = ""
    s.g["gDFCorpse"][0] = 0
    return s


def line(lines, name="DF_Expire"):
    found = [l for l in lines if name in l]
    assert len(found) == 1, "expected one report line for %s, got %r" % (name, lines)
    return found[0]


def expect(s, prefix, *parts, name="DF_Expire"):
    l = line(s.report(), name)
    assert l.startswith(prefix), "expected %r, got %r" % (prefix, l)
    for p in parts:
        assert p in l, "expected %r in %r" % (p, l)
    return l


def classification():
    eq(G.analyse(death_script())["cleanup_timers"], ["DF_Expire"])
    j = fixture("good_conditional.j")
    # Only the spell-driven cleanup is conditional. Startup timers, mixed startup/conditional timers,
    # periodic timers and non-cleanup callbacks keep the ordinary never-fired check.
    eq(G.analyse(j)["cleanup_timers"], ["EffectEnd"])
    # Also starting the death-fallback callback unconditionally from main makes it an ordinary timer.
    head = "function main takes nothing returns nothing" + chr(10)
    mixed = death_script().replace(head, head + "    call TimerStart(CreateTimer(), 1.0, false, function DF_Expire)" + chr(10))
    eq(G.conditional_cleanup_timers(mixed), [])
    # A constant-true condition does not make a start conditional.
    lines = j.splitlines()
    out = []
    for l in lines:
        if l == "    call TimerStart(CreateTimer(), 5.0, false, function MixedCleanup)":
            continue
        if l == "    if gNeeded then":
            out += ["    if true then", "        call TimerStart(CreateTimer(), 5.0, false, function MixedCleanup)", "    endif"]
        out.append(l)
    eq(G.conditional_cleanup_timers(chr(10).join(out) + chr(10)), ["EffectEnd"])


def never_started():
    s = registered()
    s.die("hfoo")  # unregistered unit: no cleanup needed
    out = s.report()
    l = line(out)
    assert l.startswith("info: "), l
    for p in ("0 started", "0 expired", "0 pending", "death fallbacks played: 0", "never started"):
        assert p in l, l
    assert "WATCH timer callback never fired: OrdinaryTimer" in out, out
    c = sim("good_conditional.j")
    out = c.report()
    assert line(out, "EffectEnd").startswith("info: "), out
    for name in ("UnconditionalCleanup", "MixedCleanup", "DelayedWave", "PeriodicCleanup"):
        assert "WATCH timer callback never fired: " + name in out, out


def pending_and_expired():
    s = registered()
    s.g["gDFRubble"][0] = "rubble.mdl"
    u = s.die("h004")
    expect(s, "WATCH ", "2 started", "0 expired", "2 pending", "started but not yet expired", "death fallbacks played: 1")
    s.advance(0.6)
    eq(s.removed, [u])
    expect(s, "WATCH ", "2 started", "1 expired", "1 pending")
    s.advance(1.0)
    expect(s, "OK ", "2 started", "2 expired", "0 pending", "all started cleanups expired")


def stuck():
    s = registered()
    s.die("h004")
    s.advance(0.6)
    s.die("h004")
    s.advance(3.0, run=False)
    # An earlier successful expiry must not hide a later stuck cleanup.
    expect(s, "FAIL ", "2 started", "1 expired", "1 pending", "1 overdue")

    p = registered()
    p.die("h004")
    t = p.timers()[0]
    p.call("TT_PauseTimer", t)
    expect(p, "FAIL ", "1 pending", "1 paused")
    p.advance(3.0, run=False)
    p.call("TT_ResumeTimer", t)
    expect(p, "WATCH ", "1 pending", "started but not yet expired")
    p.advance(0.6)
    expect(p, "OK ", "1 expired", "0 pending")


def fast_forward():
    s = registered()
    s.die("h004")
    t = s.timers()[0]
    s.call("TT_FastForward")
    eq(s.g["gTTFF"], 1)
    eq(s.g["gTTCleanInternal"], False)
    expect(s, "WATCH ", "1 started", "0 expired", "1 pending", "0 restarted", "0 cancelled before expiry")
    s.advance(0.1)
    eq(t.destroyed, True)
    expect(s, "OK ", "1 started", "1 expired", "0 pending", "0 cancelled before expiry")

    # A fast-forwarded cleanup whose callback still does not run remains a failure after its deadline.
    b = registered()
    b.die("h004")
    b.call("TT_FastForward")
    b.advance(2.0, run=False)
    expect(b, "FAIL ", "1 started", "1 pending", "0 cancelled before expiry", "1 overdue")


def cancel_restart_missing():
    s = registered()
    s.die("h004")
    t = s.timers()[0]
    s.call("TT_DestroyTimer", t)
    expect(s, "WATCH ", "1 started", "0 expired", "0 pending", "1 cancelled before expiry")

    c = sim("good_conditional.j")
    c.call("StartEffectEnd")
    c.call("StartEffectEnd")
    expect(c, "WATCH ", "2 started", "1 pending", "1 restarted", "0 cancelled before expiry", name="EffectEnd")
    c.advance(1.1)
    expect(c, "OK ", "2 started", "1 expired", "0 pending", name="EffectEnd")

    m = registered()
    m.g["gDFCount"] = 1
    expect(m, "FAIL ", "0 started", "death fallbacks played: 1", "registered deaths occurred without a matching cleanup start")

    n = registered()
    i = next(k for k in range(n.g["TT_NTIMERS"]) if n.g["gTTTName"][k] == "DF_Expire")
    n.call("TT_TimerStartI", i, None, 2.0, False, ("code", "TTcb_DF_Expire"))
    expect(n, "FAIL ", "tracking lost")


def missing_cleanup_fixture():
    # Bad fixture: the registered death plays its fallback but never starts the cleanup timer.
    s = registered(Sim(build(fixture("bad_missing_cleanup.j"))))
    s.call("TT_Static")
    s.die("h004")
    expect(s, "FAIL ", "0 started", "death fallbacks played: 1",
           "registered deaths occurred without a matching cleanup start")


def compile_scripts():
    pj = os.path.join(ROOT, "external", "pjass", "pjass")
    jd = os.path.join(ROOT, "external", "jass")
    if not ((os.path.exists(pj) or shutil.which("pjass")) and os.path.exists(os.path.join(jd, "common.j"))):
        print("SKIP pjass: compiler or JASS headers not installed")
        return
    for kind in ("death", "good_conditional.j"):
        ok, out = G.pjass(generated(kind))
        assert ok, "\n".join(out.splitlines()[:20])


def main():
    tests = [classification, never_started, pending_and_expired, stuck, fast_forward,
             cancel_restart_missing, missing_cleanup_fixture, compile_scripts]
    bad = 0
    for t in tests:
        try:
            t()
        except Exception as e:
            bad += 1
            print("FAIL %s: %s" % (t.__name__, e))
            traceback.print_exc()
    print("RESULT selftest_conditional_cleanup: %s (%d tests, %d FAIL)" % ("FAIL" if bad else "OK", len(tests), bad))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
