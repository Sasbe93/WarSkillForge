#!/usr/bin/env python3
"""Blocking check WC3-PREPLACED-UNITS: pre-placed units are created by the startup script, named ones are bound,
and script variables are not copied from globals that never receive a value.

Usage: python3 tools/wc3/check_preplaced_units.py MAP.w3x|SCRIPT.j [--note Design_Note.md]
The packed war3map.j and war3mapUnits.doo are authoritative.
"""
import argparse, ast, contextlib, functools, json, math, os, re, signal, struct, subprocess, sys, threading, time
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, '..', 'lib'), os.path.join(HERE, '..', 'lib', 'wc3')]

LEX = re.compile(r'"(?:\\[^\n]|[^"\\\n])*"|\'(?:\\[^\n]|[^\'\\\n])\'|//[^\n]*')
IDENT = re.compile(r'[A-Za-z_]\w*')
REF = re.compile(r'([A-Za-z_]\w*)(?:\s*\[(.*)\])?$', re.S)

# name -> (owner index, id index, x index, y index, location index)
CREATORS = {
    'CreateUnit': (0, 1, 2, 3, None),
    'BlzCreateUnitWithSkin': (0, 1, 2, 3, None),
    'CreateUnitAtLoc': (0, 1, None, None, 2),
    'BlzCreateUnitAtLocWithSkin': (0, 1, None, None, 2),
    'CreateUnitAtLocSaveLast': (0, 1, None, None, 2),
    'CreateNUnitsAtLoc': (2, 1, None, None, 3),
    'CreateNUnitsAtLocFacingLocBJ': (2, 1, None, None, 3),
    'CreateBlightedGoldmine': (0, None, 1, 2, None),
    'CreateItem': (None, 0, 1, 2, None),
    'BlzCreateItemWithSkin': (None, 0, 1, 2, None),
    'CreateItemLoc': (None, 0, None, None, 1),
}


def strip_comments(j):
    out = []
    for line in (j or '').replace('\r\n', '\n').replace('\r', '\n').split('\n'):
        out.append(LEX.sub(lambda m: '' if m.group(0).startswith('//') else m.group(0), line))
    return '\n'.join(out)


def mask(s):
    return LEX.sub(lambda m: m.group(0) if m.group(0).startswith("'") else
                   (m.group(0)[0] + ' ' * (len(m.group(0)) - 2) + m.group(0)[0]), s)


def comments(j):
    out = []
    for line in (j or '').splitlines():
        for m in LEX.finditer(line):
            if m.group(0).startswith('//'):
                out.append(m.group(0)[2:])
    return '\n'.join(out)


def split_args(s):
    if not s.strip():
        return []
    if ',' not in s:
        return [s.strip()]
    temp = LEX.sub(lambda m: ' ' * len(m.group(0)), s) if ('"' in s or "'" in s or '//' in s) else s
    out, depth, start = [], 0, 0
    for i, c in enumerate(temp):
        if c in '([':
            depth += 1
        elif c in ')]':
            depth -= 1
        elif c == ',' and depth == 0:
            out.append(s[start:i].strip())
            start = i + 1
    out.append(s[start:].strip())
    return out


def unwrap(s):
    s = (s or '').strip()
    while s.startswith('(') and s.endswith(')'):
        temp = LEX.sub(lambda m: ' ' * len(m.group(0)), s)
        depth, whole = 0, True
        for i, c in enumerate(temp):
            if c == '(':
                depth += 1
            elif c == ')':
                depth -= 1
                if depth == 0 and i < len(temp) - 1:
                    whole = False
                    break
        if not whole:
            break
        s = s[1:-1].strip()
    return s


def number(s):
    s = unwrap(s)
    if not s or len(s) > 120 or not re.fullmatch(r'[\d\s.+\-*/()]+', s):
        return None
    try:
        def ev(n):
            if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)):
                return float(n.value)
            if isinstance(n, ast.UnaryOp) and isinstance(n.op, (ast.UAdd, ast.USub)):
                return ev(n.operand) * (-1 if isinstance(n.op, ast.USub) else 1)
            if isinstance(n, ast.BinOp):
                a, b = ev(n.left), ev(n.right)
                if isinstance(n.op, ast.Add): return a + b
                if isinstance(n.op, ast.Sub): return a - b
                if isinstance(n.op, ast.Mult): return a * b
                if isinstance(n.op, ast.Div): return a / b
            raise ValueError()
        v = ev(ast.parse(s, mode='eval').body)
        return v if math.isfinite(v) else None
    except (SyntaxError, ValueError, ZeroDivisionError, OverflowError):
        return None


CALL = re.compile(r'\b([A-Za-z_]\w*)[ \t]*\(')


@functools.lru_cache(maxsize=65536)
def calls(line):
    if '(' not in line:
        return ()
    temp = LEX.sub(lambda m: ' ' * len(m.group(0)), line) if ('"' in line or "'" in line or '//' in line) else line
    out = []
    ends = {}
    stack = []
    for i, c in enumerate(temp):
        if c == '(':
            stack.append(i)
        elif c == ')' and stack:
            ends[stack.pop()] = i
    for m in CALL.finditer(temp):
        end = ends.get(m.end() - 1)
        if end is not None:
            out.append((m.group(1), split_args(line[m.end():end])))
    return tuple(out)


FHEAD = re.compile(r'(?:constant[ \t]+)?function[ \t]+(\w+)[ \t]+takes[ \t]+(.*?)[ \t]+returns[ \t]+(\w+)')
SET = re.compile(r'(?:debug[ \t]+)?set[ \t]+(\w+)(\[.*?\])?[ \t]*=[ \t]*(.*)', re.S)
LOCAL = re.compile(r'local[ \t]+(\w+)[ \t]+(array[ \t]+)?(\w+)(?:[ \t]*=[ \t]*(.*))?', re.S)
GLOBAL = re.compile(r'(?:constant[ \t]+)?(\w+)[ \t]+(array[ \t]+)?(\w+)(?:[ \t]*=[ \t]*(.*))?', re.S)


def match_set(line):
    t = line.strip()
    if not (t.startswith('set') or t.startswith('debug')):
        return None
    # Normalize whitespace between an array name and its bracket.
    t2 = re.sub(r'^((?:debug[ \t]+)?set[ \t]+\w+)[ \t]+\[', r'\1[', t)
    return SET.match(t2)


class Script:
    def __init__(self, j):
        self.raw = (j or '').replace('\r\n', '\n').replace('\r', '\n')
        self.j = strip_comments(self.raw)
        self.globals = {}
        self.funcs = {}
        cur = None
        in_globals = False
        for ln, line in enumerate(self.j.split('\n'), 1):
            t = line.strip()
            if not t:
                continue
            if cur is not None:
                if t == 'endfunction' or re.match(r'endfunction\b', t):
                    self.funcs[cur[0]] = cur[1]
                    cur = None
                    continue
                f = cur[1]
                f['lines'].append((ln, line))
                if t.startswith('local'):
                    lm = LOCAL.match(t)
                    if lm:
                        f['local'][lm.group(3)] = dict(type=lm.group(1), param=False)
                continue
            if in_globals:
                if t == 'endglobals':
                    in_globals = False
                    continue
                m = GLOBAL.match(t)
                if m:
                    self.globals[m.group(3)] = dict(type=m.group(1), array=bool(m.group(2)),
                                                   init=(m.group(4) or '').strip(), line=ln,
                                                   constant=t.startswith('constant '))
                continue
            if t == 'globals':
                in_globals = True
                continue
            if t.startswith('function') or t.startswith('constant'):
                m = FHEAD.match(t)
                if m:
                    name, ps, ret = m.groups()
                    params = []
                    if ps.strip() != 'nothing':
                        for p_ in ps.split(','):
                            bits = p_.split()
                            if len(bits) >= 2:
                                params.append((bits[0], bits[1]))
                    cur = (name, dict(params=[n for _, n in params], ptypes=[tp for tp, _ in params],
                                      ret=ret, lines=[],
                                      local={n: dict(type=tp, param=True) for tp, n in params}))

    def resolve(self, fn, name):
        if fn is not None and fn in self.funcs and name in self.funcs[fn]['local']:
            return ('L', fn, name)
        if name in self.globals:
            return ('G', None, name)
        return ('X', None, name)

    def reference(self, fn, expr):
        expr = unwrap(expr)
        m = REF.fullmatch(expr)
        if not m:
            return None
        n = m.group(1)
        if n in ('null', 'true', 'false'):
            return None
        return self.resolve(fn, n)


class Analysis:
    def __init__(self, j):
        self.s = Script(j)
        s = self.s
        # Trigger registrations, used to follow triggers that startup explicitly executes.
        self.triggers = defaultdict(list)
        for fn, f in s.funcs.items():
            for _, line in f['lines']:
                for name, a in calls(line):
                    if name in ('TriggerAddAction', 'TriggerAddCondition', 'TriggerAddConditionBJ') and len(a) >= 2:
                        cbs = re.findall(r'\bfunction\s+(\w+)', a[1])
                        self.triggers[unwrap(a[0])].extend(cbs)

        self._assignments = None
        self._grounded = {}
        self.creators = dict(CREATORS)
        self.wrappers = set()
        # Only lines with calls can forward a creation; keep that subset for repeated passes.
        candidates = {}
        for fn, f in s.funcs.items():
            if f['params']:
                candidates[fn] = [c for _, line in f['lines'] for c in calls(line)]
        changed = True
        while changed:
            changed = False
            for fn, f in s.funcs.items():
                if fn in self.creators or not f['params']:
                    continue
                for name, a in candidates.get(fn, []):
                    if name not in self.creators or name == fn:
                        continue
                    spec = self.creators[name]
                    mapped, hits = [], 0
                    for idx in spec:
                        p = None
                        if idx is not None and idx < len(a):
                            arg = unwrap(a[idx])
                            if arg in f['params']:
                                p = f['params'].index(arg)
                                hits += 1
                        mapped.append(p)
                    # A creation wrapper forwards at least the unit type, or the owner and position.
                    is_item_or_unit = spec[1] is not None and mapped[1] is not None
                    is_bind = fn == 'GS_Bind'
                    if is_item_or_unit or is_bind:
                        if name == 'CreateBlightedGoldmine':
                            continue
                        self.creators[fn] = tuple(mapped)
                        self.wrappers.add(fn)
                        changed = True
                        break

        self.startup = self.reach(startup=True)
        self.runtime = self.reach(startup=False)

    def reach(self, startup):
        s = self.s
        seen = set()
        roots = ['main'] if startup else ['main', 'config'] + [n for n in s.funcs if n.startswith('InitTrig_')]
        stack = [r for r in roots if r in s.funcs]
        while stack:
            fn = stack.pop()
            if fn in seen or fn not in s.funcs:
                continue
            seen.add(fn)
            f = s.funcs[fn]

            def add(n):
                if n in s.funcs and n not in seen:
                    stack.append(n)

            if startup and fn == 'InitTrig_Map_Initialization':
                for _, line in f['lines']:
                    for _, a in calls(line):
                        for arg in a:
                            for cb in re.findall(r'\bfunction\s+(\w+)', arg):
                                add(cb)
            for _, line in f['lines']:
                if not startup:
                    for cb in re.findall(r'\bfunction\s+(\w+)', mask(line)):
                        add(cb)
                for name, a in calls(line):
                    if name in s.funcs:
                        add(name)
                    if name == 'ExecuteFunc' and a:
                        m = re.fullmatch(r'"([^"]+)"', a[0].strip())
                        if m:
                            add(m.group(1))
                    if startup:
                        if name.startswith(('For', 'Enum', 'GroupEnum', 'ForceEnum')) or name in (
                                'ForGroup', 'ForForce', 'ForLoopA', 'ForLoopB'):
                            for arg in a:
                                for cb in re.findall(r'\bfunction\s+(\w+)', arg):
                                    add(cb)
                        elif name == 'TimerStart' and len(a) == 4:
                            delay = number(a[1])
                            if delay is not None and delay <= 0.0:
                                for cb in re.findall(r'\bfunction\s+(\w+)', a[3]):
                                    add(cb)
                        elif name in ('Condition', 'Filter') and not fn.startswith('InitTrig_'):
                            # Conditions used by enumerations during startup.
                            pass
                        if name in ('TriggerExecute', 'TriggerExecuteBJ', 'ConditionalTriggerExecute', 'TriggerEvaluate') and a:
                            for cb in self.triggers.get(unwrap(a[0]), []):
                                add(cb)
        return seen

    def assignments(self):
        """All writes: (target, rhs, fn, line, kind)."""
        if self._assignments is None:
            self._assignments = self._collect_assignments()
        return self._assignments

    def _collect_assignments(self):
        s = self.s
        out = []
        for n, g in s.globals.items():
            if g['init']:
                out.append((('G', None, n), g['init'], None, g['line'], 'init'))
        for fn, f in s.funcs.items():
            for ln, line in f['lines']:
                m = match_set(line)
                if m:
                    out.append((s.resolve(fn, m.group(1)), m.group(3).strip(), fn, ln, 'set'))
                    continue
                t = line.lstrip()
                m = LOCAL.match(t) if t.startswith('local') else None
                if m and m.group(4) is not None:
                    out.append((s.resolve(fn, m.group(3)), m.group(4), fn, ln, 'local'))
        return out

    def grounded(self, scope):
        """Fixed point over reachable writes. Clearing, self-copy and empty alias cycles give no value."""
        key = 'startup' if scope is self.startup else ('runtime' if scope is self.runtime else None)
        if key is not None and key in self._grounded:
            return self._grounded[key]
        result = self._grounded_uncached(scope)
        if key is not None:
            self._grounded[key] = result
        return result

    def _grounded_uncached(self, scope):
        s = self.s
        ws = [w for w in self.assignments() if w[2] is None or w[2] in scope]
        good = set()
        for fn in scope:
            for n, info in s.funcs[fn]['local'].items():
                if info['param']:
                    good.add(('L', fn, n))

        def source(w):
            target, rhs, fn, _, _ = w
            e = unwrap(rhs)
            if e in ('null', ''):
                return 'empty', None
            ref = s.reference(fn, e)
            if ref is not None:
                return 'copy', ref
            m = CALL.match(e)
            if m and e.endswith(')') and m.group(1) in self.getters:
                return 'copy', ('R', None, m.group(1))
            return 'value', None

        # Getter functions that only return a global or null.
        self.getters = {}
        for fn, f in s.funcs.items():
            returns = [re.sub(r'^\s*return\b', '', l).strip() for _, l in f['lines'] if re.match(r'\s*return\b', l)]
            if not returns or f['ret'] in ('nothing',):
                continue
            refs = []
            simple = True
            for r in returns:
                if unwrap(r) == 'null':
                    continue
                ref = s.reference(fn, r)
                if ref is None or ref[0] != 'G':
                    simple = False
                    break
                refs.append(ref)
            if simple:
                self.getters[fn] = refs

        changed = True
        # Work through a dependency list; the number of alias chains is normally very small.
        pending = []
        for w in ws:
            kind, ref = source(w)
            if kind == 'value':
                good.add(w[0])
            elif kind == 'copy':
                pending.append((w[0], ref))
        deps = defaultdict(list)
        for target, ref in pending:
            if ref[0] == 'X':
                good.add(target)
            elif ref[0] == 'R':
                for r in self.getters[ref[2]]:
                    deps[r].append(('R', None, ref[2]))
                deps[ref].append(target)
            else:
                deps[ref].append(target)
        queue = list(good)
        while queue:
            cur = queue.pop()
            for nxt in deps.get(cur, []):
                if nxt not in good:
                    good.add(nxt)
                    queue.append(nxt)
        return good

    def empty_loop_lines(self):
        """Lines in loops that cannot run: the loop exits immediately on a counter that reachable code never changes.
        Shared libraries use such queues; their producers may be unused in a given map."""
        s = self.s
        result = set()
        writes = defaultdict(list)
        for w in self.assignments():
            if w[2] is None or w[2] in self.runtime:
                writes[w[0]].append(w)

        def initial(key):
            if key[0] == 'G':
                g = s.globals[key[2]]
                if g['type'] != 'integer' or g['array']:
                    return None
                return number(g['init']) if g['init'] else 0.0
            return None

        for fn in self.runtime:
            lines = s.funcs[fn]['lines']
            for idx, (ln, line) in enumerate(lines):
                if line.strip() != 'loop' or idx + 1 >= len(lines):
                    continue
                ex = re.fullmatch(r'exitwhen[ \t]+(.+)', lines[idx + 1][1].strip())
                if not ex:
                    continue
                depth = 1
                end = idx + 1
                while end < len(lines):
                    t = lines[end][1].strip()
                    if t == 'loop':
                        depth += 1
                    elif t == 'endloop':
                        depth -= 1
                        if depth == 0:
                            break
                    end += 1
                if end >= len(lines):
                    continue
                body = {l for l, _ in lines[idx + 1:end]}

                def invariant(key, value):
                    for target, rhs, wf, wl, kind in writes.get(key, []):
                        if wf == fn and wl in body:
                            continue  # cannot run if the loop is never entered
                        if key[0] == 'L':
                            continue
                        if number(rhs) != value:
                            return False
                    return True

                def state(expr):
                    e = unwrap(expr)
                    n = number(e)
                    if n is not None:
                        return ('const', None, e), n
                    key = s.reference(fn, e)
                    if not key or re.search(r'\[', e):
                        return None, None
                    if key[0] == 'G':
                        v = initial(key)
                        return key, v
                    if key[0] == 'L' and not s.funcs[fn]['local'][key[2]]['param']:
                        # A local loop index initialized earlier and not changed before entering this loop.
                        value = None
                        declared = None
                        nested = 0
                        for k2 in range(idx):
                            l2 = lines[k2][1].strip()
                            if l2 == 'loop':
                                nested += 1
                            elif l2 == 'endloop':
                                nested = max(0, nested - 1)
                            lm = LOCAL.match(l2) if l2.startswith('local') else None
                            sm = match_set(l2)
                            if lm and lm.group(3) == key[2]:
                                value = number(lm.group(4) or '')
                                declared = k2
                            elif sm and sm.group(1) == key[2]:
                                value = number(sm.group(3))
                                declared = k2
                        if declared is None:
                            return None, None
                        # If an enclosing loop can repeat this loop without reinitializing the index, do not assume.
                        depth2 = 0
                        stack = []
                        for k2 in range(idx):
                            t2 = lines[k2][1].strip()
                            if t2 == 'loop':
                                stack.append(k2)
                            elif t2 == 'endloop' and stack:
                                stack.pop()
                        if stack and declared < stack[-1]:
                            return None, None
                        return key, value
                    return None, None

                # Disjunction: one always-true exit condition is enough.
                cond = unwrap(ex.group(1))
                if re.search(r'[()"]', cond):
                    continue
                empty_loop = False
                for part in re.split(r'\bor\b', cond):
                    m = re.fullmatch(r'[ \t]*([A-Za-z_]\w*|-?\d+)[ \t]*(==|>=|>|<=|<)[ \t]*([A-Za-z_]\w*|-?\d+)[ \t]*', part)
                    if not m:
                        continue
                    ka, va = state(m.group(1))
                    kb, vb = state(m.group(3))
                    if ka is None or kb is None or va is None or vb is None:
                        continue
                    op = m.group(2)
                    truth = {'==': va == vb, '>=': va >= vb, '>': va > vb, '<=': va <= vb, '<': va < vb}[op]
                    if truth and invariant(ka, va) and invariant(kb, vb):
                        empty_loop = True
                        break
                if empty_loop:
                    result.update(l for l in body)

        return result

    def variable_errors(self):
        s = self.s
        E, W = [], []
        runtime = self.grounded(self.runtime)
        startup = self.grounded(self.startup)
        reported = set()

        def fail(msg):
            if msg not in reported:
                reported.add(msg)
                E.append(msg)

        guarded = self.empty_loop_lines()
        for target, rhs, fn, ln, kind in self.assignments():
            if fn is not None and fn not in self.runtime:
                continue
            ref = s.reference(fn, rhs)
            if ref is not None and ref[0] == 'G' and ref not in runtime:
                if s.globals[ref[2]]['array'] and '[' in rhs and ln in guarded:
                    continue

                fail("unassigned_global: j:%d %s is assigned from %s, which never receives a value"
                     % (ln, target[2], ref[2]))
                continue
            e = unwrap(rhs)
            m = CALL.match(e)
            if m and e.endswith(')') and m.group(1) in self.getters:
                gs = self.getters[m.group(1)]
                if gs and not any(g in runtime for g in gs):
                    fail("unassigned_global: j:%d %s is assigned from %s(), which only returns never-assigned %s"
                         % (ln, target[2], m.group(1), ', '.join(g[2] for g in gs)))
        for fn in sorted(self.runtime):
            for ln, line in s.funcs[fn]['lines']:
                if 'Save' not in line and 'Store' not in line:
                    continue
                for name, a in calls(line):
                    if re.fullmatch(r'Save\w*Handle|Store\w*', name) and a:
                        # Last argument holds the stored handle in SaveUnitHandle etc.
                        stored = a[-1] if name.startswith('Save') and name.endswith('Handle') else None
                        if name.startswith('Store'):
                            stored = a[3] if len(a) > 3 else None
                        if stored:
                            ref = s.reference(fn, stored)
                            if ref is not None and ref[0] == 'G' and ref not in runtime:
                                fail("unassigned_global: j:%d %s stores %s, which never receives a value"
                                     % (ln, name, ref[2]))

        # Named pre-placed units (World Editor gg_unit_*) must exist after startup when the script uses them.
        named = {n for n, g in s.globals.items() if g['type'] == 'unit' and
                 (n.startswith('gg_unit_') or n.startswith('udg_U_'))}
        used = {}
        for fn in sorted(self.runtime):
            local = s.funcs[fn]['local']
            for ln, line in s.funcs[fn]['lines']:
                if 'gg_unit_' not in line and 'udg_U_' not in line:
                    continue
                text = LEX.sub(lambda m: ' ' * len(m.group(0)), line)
                sm = match_set(text)
                if sm:
                    # Reading only: ignore the destination and clear writes.
                    lhs = sm.group(1)
                    rest = (sm.group(2) or '') + ' ' + (sm.group(3) or '')
                    ids = IDENT.findall(rest)
                else:
                    lm = LOCAL.match(line.lstrip())
                    if lm:
                        ids = IDENT.findall(LEX.sub(lambda m: ' ' * len(m.group(0)), lm.group(4) or ''))
                    else:
                        ids = IDENT.findall(text)
                for n in ids:
                    if n not in local and (n in named or n.startswith('gg_unit_')):
                        used.setdefault(n, ln)
        for n, ln in sorted(used.items(), key=lambda x: x[1]):
            key = ('G', None, n)
            if key not in startup:
                writes = [w for w in self.assignments() if w[0] == key and unwrap(w[1]) != 'null']
                if any(w[2] is None or w[2] in self.runtime for w in writes) and key in runtime:
                    detail = 'it is assigned only later, not during map startup'
                elif writes:
                    detail = 'its assignments never provide a created unit during startup'
                else:
                    detail = 'no reachable startup function creates or binds it'
                # A later-assigned named global that does receive a value is still wrong for a pre-placed unit.
                fail("named_unit_missing: j:%d named pre-placed unit %s is used, but %s" % (ln, n, detail))
        return E, W


def player(s, expr, fn=None, script=None, depth=0):
    expr = unwrap(expr)
    if depth > 4:
        return None
    m = re.fullmatch(r'(?:Player|ConvertedPlayer)\s*\((.*)\)', expr, re.S)
    if m:
        inner = unwrap(m.group(1))
        if inner == 'PLAYER_NEUTRAL_AGGRESSIVE':
            return 'neutral_hostile'
        if inner == 'PLAYER_NEUTRAL_PASSIVE':
            return 'neutral_passive'
        v = number(inner)
        if v is not None:
            n = int(v)
            if m.group(0).startswith('ConvertedPlayer'):
                n -= 1
            return n
        return None
    return None


def owner_matches(want, got):
    if got is None or want is None:
        return True
    if got == 'neutral_hostile':
        return want in (12, 24)
    if got == 'neutral_passive':
        return want in (15, 27)
    return want == got


def trace_units(b, skin):
    class R:
        def __init__(self, o=4):
            self.o = o
        def take(self, n):
            if n < 0 or self.o + n > len(b):
                raise ValueError('truncated war3mapUnits.doo')
            v = b[self.o:self.o + n]
            self.o += n
            return v
        def i(self):
            return struct.unpack('<i', self.take(4))[0]
        def f(self):
            return struct.unpack('<f', self.take(4))[0]
        def count(self):
            n = self.i()
            if n < 0 or n > len(b):
                raise ValueError('invalid count in war3mapUnits.doo')
            return n
    r = R()
    ver, sub, n = r.i(), r.i(), r.count()
    if ver not in (7, 8):
        raise ValueError('unsupported war3mapUnits.doo version %d' % ver)
    out = []
    for _ in range(n):
        uid = r.take(4).decode('latin1')
        if not all(33 <= ord(c) <= 126 for c in uid):
            raise ValueError('invalid unit id %r' % uid)
        r.i()
        x, y = r.f(), r.f()
        r.take(4 + 4 + 12)
        if skin and ver >= 8 and sub >= 11:
            r.take(4)
        r.take(1)
        own = r.i()
        r.take(2 + 8)
        if ver >= 8:
            r.i()
        for _ in range(r.count()):
            r.take(8 * r.count())
        r.take(8 + 4)
        if ver >= 8:
            r.take(12)
        r.take(8 * r.count())
        r.take(12 * r.count())
        rf = r.i()
        random_ids = []
        if rf == 0:
            r.take(4)
        elif rf == 1:
            r.take(8)
        elif rf == 2:
            for _ in range(r.count()):
                r.take(4)
                random_ids.append(r.take(4).decode('latin1'))
        elif rf != -1:
            raise ValueError('invalid random unit flag %d' % rf)
        r.take(8)
        cid = r.i()
        out.append(dict(id=uid, x=x, y=y, o=own, creation=cid, rf=rf, random=random_ids))
    if r.o != len(b):
        raise ValueError('trailing bytes in war3mapUnits.doo')
    return out


def read_placement(data, w3i=None):
    if not data:
        return []
    if data[:4] != b'W3do':
        raise ValueError('war3mapUnits.doo does not start with W3do')
    wi = struct.unpack_from('<i', w3i, 0)[0] if w3i and len(w3i) >= 4 else 0
    first = None
    for skin in ((True, False) if wi >= 28 else (False, True)):
        try:
            return trace_units(data, skin)
        except (ValueError, struct.error, IndexError) as e:
            if first is None:
                first = e
    raise ValueError('cannot read war3mapUnits.doo: %s' % first)


def norm_id(expr):
    e = unwrap(expr)
    if len(e) == 6 and e[0] == "'" and e[-1] == "'":
        return e[1:-1]
    return None


def location(expr, fn, an, depth=0):
    e = unwrap(expr)
    m = re.fullmatch(r'Location\s*\((.*)\)', e, re.S)
    if m:
        a = split_args(m.group(1))
        if len(a) == 2:
            return number(a[0]), number(a[1])
    return None, None


def creations(an, scope):
    s = an.s
    out = []
    # Resolve simple variable values used for owner and coordinates.
    values = defaultdict(list)
    for target, rhs, fn, ln, kind in an.assignments():
        if fn is None or fn in scope:
            values[target].append((fn, rhs))

    def owner(fn, expr, depth=0):
        v = player(s, expr)
        if v is not None or depth > 3:
            return v
        ref = s.reference(fn, expr)
        if ref and values.get(ref):
            vs = [owner(f, rhs, depth + 1) for f, rhs in values[ref]]
            if vs and all(v == vs[0] for v in vs):
                if ref[0] == 'L' and s.funcs[ref[1]]['local'][ref[2]]['param']:
                    return None
                return vs[0]
        return None

    def loc(fn, expr, depth=0):
        x, y = location(expr, fn, an)
        if x is not None or y is not None or depth > 3:
            return x, y
        ref = s.reference(fn, expr)
        if ref and len(values.get(ref, [])) == 1:
            f, rhs = values[ref][0]
            return loc(f, rhs, depth + 1)
        return None, None

    def coord(fn, expr):
        v = number(expr)
        if v is not None:
            return v
        ref = s.reference(fn, expr)
        if ref and len(values.get(ref, [])) == 1:
            if ref[0] == 'L' and s.funcs[ref[1]]['local'][ref[2]]['param']:
                return None
            return number(values[ref][0][1])
        return None

    for fn in sorted(scope):
        f = s.funcs[fn]
        for ln, line in f['lines']:
            for name, a in calls(line):
                if name not in an.creators and name not in (
                        'RestoreUnit', 'RestoreUnitLocFacingPointBJ', 'RestoreUnitLocFacingAngleBJ',
                        'PlaceRandomUnit', 'CreateUnitAtLocByName'):
                    continue
                # The body of a forwarding wrapper describes its caller's placement, not another unit.
                if fn in an.wrappers:
                    forwarded = any(unwrap(arg) in f['params'] for arg in a)
                    if forwarded:
                        continue
                if name in ('RestoreUnit', 'RestoreUnitLocFacingPointBJ', 'RestoreUnitLocFacingAngleBJ'):
                    out.append(dict(id=None, x=None, y=None, o=None, fn=fn, line=ln, restored=True, count=1))
                    continue
                if name == 'PlaceRandomUnit':
                    if len(a) >= 4:
                        out.append(dict(id=None, x=coord(fn, a[2]), y=coord(fn, a[3]), o=owner(fn, a[1]),
                                        fn=fn, line=ln, count=1))
                    continue
                if name == 'CreateUnitAtLocByName':
                    if len(a) >= 3:
                        x, y = loc(fn, a[2])
                        out.append(dict(id=None, x=x, y=y, o=owner(fn, a[0]), fn=fn, line=ln, count=1))
                    continue
                oi, ii, xi, yi, li = an.creators[name]

                def arg(i):
                    return a[i] if i is not None and i < len(a) else ''

                uid = 'ugol' if name == 'CreateBlightedGoldmine' else norm_id(arg(ii))
                if li is not None:
                    x, y = loc(fn, arg(li))
                else:
                    x, y = coord(fn, arg(xi)), coord(fn, arg(yi))
                # Fixed coordinates inside a wrapper apply when that wrapper only forwards the type.
                count = 1
                if name in ('CreateNUnitsAtLoc', 'CreateNUnitsAtLocFacingLocBJ') and a:
                    c = number(a[0])
                    count = int(c) if c is not None and c >= 0 else 1
                if uid is None and arg(ii):
                    ref = s.reference(fn, arg(ii))
                    if ref and len(values.get(ref, [])) == 1:
                        uid = norm_id(values[ref][0][1])
                out.append(dict(id=uid, x=x, y=y, o=owner(fn, arg(oi)) if oi is not None else None,
                                fn=fn, line=ln, count=count))
    return out


def is_random_placement(u):
    uid = u['id']
    return (u.get('rf') in (1, 2)) or uid in (
        'uDNR', 'uI10', 'uI11', 'uI12', 'uI13') or bool(re.fullmatch(r'(?:uDNR|Y[rRiI].{2})', uid))


MARKER = re.compile(r'(?:[-*][ \t]*)?PREPLACED_LATER[ \t]+(\S{4})[ \t]+@\s*(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)\s*::[ \t]*(.*)')


def later_markers(text):
    out = []
    for line in (text or '').splitlines():
        m = MARKER.fullmatch(line.strip())
        if not m:
            continue
        reason = m.group(4).strip()
        if len(reason.split()) >= 4 and not re.search(r'<[^>]*>|\b(?:TODO|TBD|FIXME)\b', reason, re.I):
            out.append((m.group(1), float(m.group(2)), float(m.group(3)), reason))
        else:
            out.append((m.group(1), float(m.group(2)), float(m.group(3)), None))
    return out


def placement_errors(an, units, notes=''):
    E, W = [], []
    made = creations(an, an.startup)
    by_id = defaultdict(list)
    for i, c in enumerate(made):
        by_id[c['id']].append(i)
    remaining = [c['count'] for c in made]
    marks = later_markers(notes + '\n' + comments(an.s.raw))
    for mid, mx, my, reason in marks:
        if reason is None:
            E.append('placement_exception: PREPLACED_LATER %s @%g,%g needs a concrete reason of at least four words'
                     % (mid, mx, my))

    pending = []
    # Exact matches first, then data-driven creations, so a dynamic call cannot consume an exact match.
    for u in units:
        if u['id'] == 'sloc':
            continue
        ids = [u['id']] + list(u.get('random') or [])
        hit = None
        for uid in ids:
            for i in by_id.get(uid, []):
                c = made[i]
                if remaining[i] <= 0:
                    continue
                if c['x'] is not None and c['y'] is not None and abs(c['x'] - u['x']) <= 2.0 and abs(c['y'] - u['y']) <= 2.0:
                    if owner_matches(u.get('o'), c['o']):
                        hit = i
                        break
            if hit is not None:
                break
        if hit is not None:
            remaining[hit] -= 1
            u['_created'] = made[hit]
        else:
            pending.append(u)

    second = []
    # Ownership changes: accept an exact type/position when the initial owner differs only after all exact matches.
    for u in pending:
        hit = None
        for i in by_id.get(u['id'], []):
            c = made[i]
            if remaining[i] > 0 and c['x'] is not None and c['y'] is not None and \
                    abs(c['x'] - u['x']) <= 2.0 and abs(c['y'] - u['y']) <= 2.0:
                hit = i
                break
        if hit is not None:
            c = made[hit]
            E.append("placement_owner: pre-placed %s at (%.1f, %.1f) belongs to player %s, but %s j:%d creates it for %s"
                     % (u['id'], u['x'], u['y'], u.get('o'), c['fn'], c['line'], c['o']))
            remaining[hit] -= 1
        else:
            second.append(u)

    for u in second:
        hit = None
        rnd = is_random_placement(u)
        # Random placements are resolved by the editor into a chosen unit type.
        for i, c in enumerate(made):
            if remaining[i] <= 0 or c.get('restored'):
                continue
            same_pos = c['x'] is not None and c['y'] is not None and \
                abs(c['x'] - u['x']) <= 2.0 and abs(c['y'] - u['y']) <= 2.0
            dynamic = c['x'] is None or c['y'] is None or c['id'] is None
            if rnd and (same_pos or (dynamic and owner_matches(u.get('o'), c['o']))):
                hit = i
                break
            if dynamic and (c['id'] == u['id'] or (c['id'] is None and same_pos)) and \
                    (c['x'] is None or c['y'] is None or same_pos) and owner_matches(u.get('o'), c['o']):
                hit = i
                break
        if hit is not None:
            c = made[hit]
            # A loop can create several units from one statement.
            loop = any(re.match(r'\s*loop\b', l) for _, l in an.s.funcs[c['fn']]['lines'])
            if not (loop and (c['x'] is None or c['y'] is None or c['id'] is None)):
                remaining[hit] -= 1
            u['_created'] = c
            continue

        label = "pre-placed %s at (%.1f, %.1f)" % (u['id'], u['x'], u['y'])
        if u.get('tag'):
            label += " (tag %s)" % u['tag']
        mark = next((m for m in marks if m[0] == u['id'] and abs(m[1] - u['x']) <= 2 and
                     abs(m[2] - u['y']) <= 2 and m[3]), None)
        if mark:
            W.append("WARN placement_later: %s is declared to appear later :: %s" % (label, mark[3]))
            continue
        E.append("placement_missing: %s is not created by the startup script; add it to CreateAllUnits or the startup "
                 "function that creates the map's pre-placed units" % label)
    return E, W


def check_j(j, units=None, notes=''):
    """Return (errors, warnings). units: placement records with id, x, y, o and optional tag."""
    an = Analysis(j)
    E, W = an.variable_errors()
    if units is not None:
        pe, pw = placement_errors(an, [dict(u) for u in units], notes)
        E.extend(pe)
        W.extend(pw)

    # When a builder tag names a dedicated variable, that variable must be bound at startup.
    if units:
        startup = an.grounded(an.startup)
        for u in units:
            tag = str(u.get('tag') or '')
            if not tag or u['id'] == 'sloc':
                continue
            for name in ('gg_unit_' + tag, 'udg_U_' + tag):
                g = an.s.globals.get(name)
                if g and g['type'] == 'unit' and ('G', None, name) not in startup:
                    msg = "tagged_unit_unbound: tag %s refers to %s, but startup does not bind that variable to a created unit" % (tag, name)
                    if not any(name in e for e in E):
                        E.append(msg)
    return E, W


def find_notes(path):
    env = os.environ.get('VWF_PREPLACED_UNITS_NOTE')
    if env:
        return [env]
    import glob
    d = os.path.dirname(os.path.abspath(path))
    base = os.path.splitext(os.path.basename(path))[0]
    c = sorted(f for f in set(glob.glob(os.path.join(glob.escape(d), 'Design_Note*.md')) +
                               glob.glob(os.path.join(glob.escape(d), glob.escape(base) + '*Design_Note*.md')))
               if 'SECRET' not in os.path.basename(f).upper())
    best = [x for x in c if base.lower() in os.path.basename(x).lower()] or c
    return best[:1]


FORGE_PROVENANCE = 'war3mapImported\\vibeforge_provenance.json'


def run(path, note=None, strict=False):
    notes = ''
    for p in ([note] if note else find_notes(path)):
        with open(p, encoding='utf8', errors='replace') as fh:
            notes += fh.read() + '\n'
    if path.lower().endswith('.j'):
        with open(path, encoding='utf8', errors='replace') as fh:
            return check_j(fh.read(), None, notes)
    from mpqread import MPQ
    with open(path, 'rb') as fh:
        m = MPQ(fh.read())
    data = m.read('war3map.j') or m.read('scripts\\war3map.j')
    if not data:
        if m.read('war3map.lua') or m.read('scripts\\war3map.lua'):
            return ['preplaced_units: Lua map script is not supported by this check; use war3map.j'], []
        return ['preplaced_units: map has no war3map.j'], []
    j = data.decode('latin1')
    placement = m.read('war3mapUnits.doo')
    units = read_placement(placement, m.read('war3map.w3i')) if placement else None
    E, W = check_j(j, units, notes)
    generated = bool(m.read(FORGE_PROVENANCE)) or bool(
        re.search(r'^function[ \t]+InitTrig_GS_Mission[ \t]+takes\b', j.replace('\r\n', '\n').replace('\r', '\n'), re.M))
    strict = strict or os.environ.get('VWF_PREPLACED_UNITS_STRICT') == '1'
    if not strict and not generated:
        kept = []
        for e in E:
            if e.startswith('unassigned_global:'):
                W.append('WARN ' + e + ' (map has no forge provenance)')
            else:
                kept.append(e)
        E = kept
    return E, W


MAP_TIMEOUT = 60.0


class CheckTimeout(BaseException):
    """Not caught by parser error handling."""


@contextlib.contextmanager
def deadline():
    if getattr(_active, 'on', False):
        yield
        return
    if not hasattr(signal, 'setitimer') or threading.current_thread() is not threading.main_thread():
        yield
        return

    def expired(signum, frame):
        raise CheckTimeout()

    started = time.monotonic()
    previous = signal.getsignal(signal.SIGALRM)
    old_remaining, old_interval = signal.getitimer(signal.ITIMER_REAL)
    limit = MAP_TIMEOUT if not old_remaining else min(MAP_TIMEOUT, old_remaining)
    signal.signal(signal.SIGALRM, expired)
    _active.on = True
    try:
        signal.setitimer(signal.ITIMER_REAL, limit)
        yield
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        _active.on = False
        signal.signal(signal.SIGALRM, previous if previous is not None else signal.SIG_DFL)
        if old_remaining:
            elapsed = time.monotonic() - started
            signal.setitimer(signal.ITIMER_REAL, max(0.000001, old_remaining - elapsed), old_interval)


def timeout_error():
    return ['preplaced_units_timeout: analysis exceeded %g seconds; pre-placed units were not verified' % MAP_TIMEOUT], []


def worker_fallback(args, fn):
    """Run in a child process when a signal timer is unavailable (Windows, worker threads)."""
    cmd = [sys.executable, os.path.abspath(__file__)] + args
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=MAP_TIMEOUT)
    except subprocess.TimeoutExpired:
        return timeout_error()
    E = [l[5:] for l in p.stdout.splitlines() if l.startswith('FAIL ')]
    W = [l for l in p.stdout.splitlines() if l.startswith('WARN ')]
    if p.returncode != 0 and not E:
        E.append('preplaced_units: checker process failed: ' + (p.stderr.strip() or p.stdout.strip()))
    return E, W


def can_alarm():
    return hasattr(signal, 'setitimer') and threading.current_thread() is threading.main_thread()


def bounded_check_j(j, units=None, notes=''):
    if not can_alarm():
        # Use a temporary JSON payload so builder calls on other platforms are also bounded.
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            payload = os.path.join(d, 'input.json')
            with open(payload, 'w', encoding='utf8') as fh:
                json.dump(dict(j=j, units=units, notes=notes), fh, default=str)
            try:
                p = subprocess.run([sys.executable, os.path.abspath(__file__), '--payload', payload],
                                   capture_output=True, text=True, timeout=MAP_TIMEOUT)
            except subprocess.TimeoutExpired:
                return timeout_error()
            if p.returncode != 0:
                return ['preplaced_units: checker process failed: ' + p.stderr.strip()], []
            return json.loads(p.stdout)
    try:
        with deadline():
            return check_j(j, units, notes)
    except CheckTimeout:
        return timeout_error()


def check_builder(files, units, notes=''):
    """Check the final mission files before packing, including the builder's unit tags."""
    j = (files.get('war3map.j') or b'').decode('utf8', 'replace')
    data = files.get('war3mapUnits.doo')
    try:
        placed = read_placement(data, files.get('war3map.w3i')) if data else []
    except ValueError as ex:
        return ['preplaced_units: %s' % ex], []
    for u in units or []:
        if not u.get('tag'):
            continue
        matched = False
        for q in placed:
            if not q.get('tag') and q['id'] == u['id'] and abs(q['x'] - u['x']) <= 0.1 and abs(q['y'] - u['y']) <= 0.1:
                q['tag'] = str(u['tag'])
                matched = True
                break
        if not matched:
            placed.append(dict(id=u['id'], x=u['x'], y=u['y'], o=u.get('o'), tag=str(u['tag'])))
    return bounded_check_j(j, placed, notes)


def check(path, note=None, strict=False):
    if not can_alarm():
        args = [os.path.abspath(path)]
        if note:
            args += ['--note', os.path.abspath(note)]
        if strict:
            args += ['--strict']
        return worker_fallback(args, None)
    try:
        with deadline():
            return run(path, note, strict)
    except CheckTimeout:
        return timeout_error()
    except Exception as ex:
        return ['preplaced_units: cannot check %s: %s' % (path, ex)], []


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if len(argv) == 2 and argv[0] == '--payload':
        with open(argv[1], encoding='utf8') as fh:
            d = json.load(fh)
        print(json.dumps(check_j(d['j'], d['units'], d['notes'])))
        return 0
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('map')
    ap.add_argument('--note')
    ap.add_argument('--strict', action='store_true', help='fail on every finding, also for maps without forge provenance')
    a = ap.parse_args(argv)
    E, W = check(a.map, a.note, a.strict)
    for e in E:
        print('FAIL', e)
    for w in W:
        print(w if w.startswith('WARN') else 'WARN ' + w)
    print('preplaced_units RESULT %s' % ('FAIL (%d)' % len(E) if E else 'OK'))
    return 1 if E else 0


_active = threading.local()

if __name__ == '__main__':
    sys.exit(main())
