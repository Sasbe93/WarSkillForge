#!/usr/bin/env python3
"""Mission/campaign TRIGGER TEST MAP generator (rule mission_trigger_test).

Takes a BUILT mission .w3x (read-only) and writes a test variant that plays the mission's triggers by itself.
It works like the unit test harness (race_testmap): the same "[m:ss] -- " log format, Preload results under
CustomMapData\\<Project>\\trigger_main_results.txt / trigger_defeat_results.txt (one folder per project, shared with the
unit test's unit_results.txt), and a final "SUMMARY OK n FAIL n WATCH n" line.

What the variant does (static analysis of war3map.j + injected driver):
  * probe = the player's hero (the unit the mission's hero-distance function measures, else the first hero created for Player 0)
  * proximity targets: every `if ... F(x, y) < r` (F = hero-distance function); loops expanded per instance (each brazier,
    cage, seam...). Guard flags in the same condition (`not gBLit[k]`, `not gCaveIn`) must flip -> per-instance assertion.
  * ability gates: spell handlers `GetSpellAbilityId() == 'XXXX'` with a distance test -> a caster that has the
    ability is moved there and casts it (order from the base ability); the guard flag must flip.
  * region / unit-in-range events: the probe is moved into the rect / next to the unit.
  * hold zones (proximity block that accumulates a global, e.g. stoke progress): held in the victory phase while
    hostile spawns are killed.
  * death triggers: `if u == G` blocks in EVENT_PLAYER_UNIT_DEATH handlers; mechanic kills, then victory kills.
  * victory / defeat: CustomVictoryBJ/CustomDefeatBJ/EndGame/RemovePlayer are intercepted (logged, the game goes on).
    The defeat path runs in a separate variant (--variant defeat) because a defeat ends the mission state.
  * scenes: CinematicModeBJ begin/end counted; TriggerSleepAction scaled (TT_SCALE) so scenes run fast.
  * voiced lines: TransmissionFromUnit(Type)WithNameBJ hooked: null sound = unvoiced (FAIL), sound without length = FAIL.
  * timers: every TimerStart callback is wrapped (fired at least once?) and TriggerSleepAction inside a timer callback
    is a runtime FAIL (and is not executed, so the run goes on).
  * waves: units created for players hostile to the probe owner are counted (spawns, bursts).
  * guard response: objectives with an own EVENT_UNIT_DAMAGED/ATTACKED trigger are damaged from 1100 away by a
    temporary probe-owner unit; hostile units nearby must take an attack order (else FAIL) - main variant only.
  * friendly_fire: a player footman next to each guarded objective damages it every 0.5 s for 6 s; every attack/smart
    target order (EVENT_PLAYER_UNIT_ISSUED_TARGET_ORDER) and every damage event of a hostile unit whose target is its own,
    an allied (IsUnitAlly) or any non-player-side unit is a FAIL with names and owners - main variant only.
  * quests: titles registered, discovered/completed/failed logged; required quest not completed at victory = FAIL.
Spoiler protection: the screen stays black (cine filter re-applied), mission text/transmissions are not shown, the
multiboard is suppressed; only a neutral counter "step x / y" is shown. Default = protected; the exact chat command `-spoiler` toggles visibility (first use reveals, second use re-hides;
no argument form is accepted). While protected no voice-over, dialogue or story sound is played for the player
(StartSound/PlaySoundBJ/PlayDialogue* hooked, transmissions only logged); once revealed, following lines play normally.
The results path is always shown on screen with a read-back write check.
The map never ends (ending functions intercepted) -> check_game_end_at_start must pass.

Usage: gen_trigger_test.py MAP.w3x --out OUT.w3x [--variant main|defeat] [--project X | --logdir X] [--scale 0.1]
       gen_trigger_test.py MAP.w3x --check      (analyse + build to a temp file + pjass + game-end check; RESULT line)"""
import sys, os, re, json, argparse, subprocess, tempfile
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.abspath(os.path.join(H, '..', '..', '..'))
sys.path[:0] = [os.path.join(R, 'tools', 'lib', 'wc3'), os.path.join(H, '..', 'race_testmap'), os.path.join(H, '..')]
from mpqread import MPQ

# base ability -> (order, target 'imm'|'point'|'self')  (gate casts; unknown base = WATCH)
ORDERS = {'ACtc': ('creepthunderclap', 'imm'), 'ACt2': ('creepthunderclap', 'imm'), 'AHtc': ('thunderclap', 'imm'), 'AOws': ('stomp', 'imm'), 'ANcs': ('clusterrockets', 'point'),
          'AHfs': ('flamestrike', 'point'), 'AHbz': ('blizzard', 'point'), 'AOsh': ('shockwave', 'point'), 'Afla': ('flare', 'point'),
          'ANsi': ('silence', 'point'), 'AEsf': ('starfall', 'imm'), 'ANst': ('stampede', 'point'), 'AUdd': ('deathanddecay', 'point'),
          'Absk': ('berserk', 'imm'), 'ANwk': ('windwalk', 'imm'), 'AHds': ('divineshield', 'imm'), 'ANdb': ('drunkenhaze', 'self'),
          'AOcr': ('criticalstrike', 'imm'), 'ANfb': ('firebolt', 'self'), 'AHtb': ('thunderbolt', 'self')}
UNTESTABLE = {'EVENT_PLAYER_CHAT': 'chat command', 'TriggerRegisterPlayerChatEvent': 'chat command',
              'TriggerRegisterDialogEvent': 'dialog button', 'TriggerRegisterDialogButtonEvent': 'dialog button',
              'EVENT_PLAYER_UNIT_SELECTED': 'unit selection (real click)', 'EVENT_PLAYER_KEY': 'keyboard',
              'EVENT_PLAYER_ARROW': 'arrow keys', 'EVENT_PLAYER_UNIT_PICKUP_ITEM': 'item pickup', 'EVENT_PLAYER_UNIT_USE_ITEM': 'item use',
              'EVENT_PLAYER_UNIT_SELL_ITEM': 'shop', 'EVENT_PLAYER_UNIT_ATTACKED': 'attack event', 'EVENT_PLAYER_UNIT_TRAIN_FINISH': 'training',
              'EVENT_PLAYER_UNIT_CONSTRUCT_FINISH': 'construction', 'EVENT_PLAYER_UNIT_RESEARCH_FINISH': 'research',
              'EVENT_PLAYER_HERO_LEVEL': 'hero level-up', 'EVENT_PLAYER_UNIT_ISSUED_ORDER': 'player orders',
              'EVENT_PLAYER_END_CINEMATIC': 'ESC skip (needs a key press)', 'TriggerRegisterTrackableHitEvent': 'trackable click'}

def auto_dialogs(TJ):
    """Issue #18: an auto test never waits for a dialog choice. Every function that shows a dialog to the player
    (DialogDisplay(..., true)) and is not the already answered difficulty dialog gets an automatic answer appended:
    the dialog is hidden again at once and logged as WATCH, so the run continues instead of stalling on a choice."""
    out, done = TJ, []
    for name, _tk, body, *_ in funcs(TJ):
        if name in ('DS_Show',) or name.startswith('TT_'): continue
        if not re.search(r'call\s+DialogDisplay\s*\([^\n]*,\s*true\s*\)', body): continue
        fn = re.search(r'^function %s takes.*?^endfunction' % re.escape(name), out, re.S | re.M)
        if not fn: continue
        b = fn.group(0)
        lines = b.split('\n')
        add = []
        for ln in lines:
            mm = re.search(r'call\s+DialogDisplay\s*\(\s*([^,\n]+?)\s*,\s*([^,\n]+?)\s*,\s*true\s*\)', ln)
            if mm:
                ind = ln[:len(ln) - len(ln.lstrip())]
                add.append((ln, ind + 'call DialogDisplay(%s, %s, false)' % (mm.group(1), mm.group(2))))
        if not add: continue
        nb = b
        for ln, hide in add:
            nb = nb.replace(ln, ln + '\n' + hide + '\n' + ln[:len(ln) - len(ln.lstrip())] + 'call TT_Res(2, "dialog shown by %s closed by the auto test (no player choice in auto tests)")' % name, 1)
        out = out.replace(b, nb, 1); done.append(name)
    return out, done

HOOKS = {'TriggerSleepAction': 'TT_Sleep', 'PolledWait': 'TT_Sleep', 'TimerStart': 'TT_TimerStart', 'ResumeTimer': 'TT_ResumeTimer', 'PauseTimer': 'TT_PauseTimer', 'CustomVictoryBJ': 'TT_Victory', 'CustomDefeatBJ': 'TT_Defeat', 'EndGame': 'TT_EndGame',
         'RemovePlayer': 'TT_RemovePlayer', 'QuestSetTitle': 'TT_QuestSetTitle', 'CreateQuestBJ': 'TT_CreateQuestBJ',
         'QuestSetDescription': 'TT_QuestSetDescription', 'QuestSetDescriptionBJ': 'TT_QuestSetDescription',
         'QuestItemSetDescription': 'TT_QuestItemSetDescription',
         'PingMinimap': 'TT_PingMinimap', 'PingMinimapEx': 'TT_PingMinimapEx',
         'PingMinimapForForce': 'TT_PingMinimapForForce', 'PingMinimapLocForForce': 'TT_PingMinimapLocForForce',
         'PingMinimapForPlayer': 'TT_PingMinimapForPlayer', 'PingMinimapLocForPlayer': 'TT_PingMinimapLocForPlayer',
         'PingMinimapForForceEx': 'TT_PingMinimapForForceEx', 'PingMinimapLocForForceEx': 'TT_PingMinimapLocForForceEx',
         'QuestSetDiscovered': 'TT_QuestSetDiscovered', 'QuestSetCompleted': 'TT_QuestSetCompleted', 'QuestSetFailed': 'TT_QuestSetFailed',
         'QuestItemSetCompleted': 'TT_QuestItemSetCompleted', 'CinematicModeBJ': 'TT_CineMode', 'CreateUnit': 'TT_CreateUnit',
         'DisplayTimedTextToPlayer': 'TT_DisplayTimedTextToPlayer', 'DisplayTextToPlayer': 'TT_DisplayTextToPlayer',
         'DisplayTimedTextToForce': 'TT_DisplayTimedTextToForce', 'DisplayTextToForce': 'TT_DisplayTextToForce', 'QuestMessageBJ': 'TT_QuestMessageBJ',
         # no voice-overs / dialogue sounds for the player while spoiler protection is active (check_test_results.py: muted_sounds)
         'StartSound': 'TT_StartSound', 'PlaySoundBJ': 'TT_PlaySoundBJ', 'PlaySoundOnUnitBJ': 'TT_PlaySoundOnUnitBJ', 'PlaySoundAtPointBJ': 'TT_PlaySoundAtPointBJ',
         'PlayDialogueFromSpeakerEx': 'TT_PlayDialogueFromSpeakerEx', 'PlayDialogueFromSpeakerTypeEx': 'TT_PlayDialogueFromSpeakerTypeEx',
}
def jstr(s): return s.replace('\\', '\\\\').replace('"', "'")
def args(s):
    out, d, cur = [], 0, ''
    for ch in s:
        if ch == ',' and d == 0: out.append(cur.strip()); cur = ''; continue
        d += (ch == '(') - (ch == ')'); cur += ch
    out.append(cur.strip()); return out
def call_args(text, i):
    """text[i] == '(' -> (inner, end)"""
    d = 0
    for j in range(i, len(text)):
        d += (text[j] == '(') - (text[j] == ')')
        if d == 0: return text[i + 1:j], j
    return None, None
def reaches(text, target, FB, seen=None):
    """True if the JASS text calls target directly or through any function it calls (ExecuteFunc / TriggerExecute bodies not followed)"""
    seen = seen if seen is not None else set()
    if re.search(r'\b%s\s*\(' % re.escape(target), text): return True
    # the documented path comment ("// victory path: Outro -> ... -> CustomVictoryBJ") counts as well
    if re.search(r'//\s*(?:victory|defeat) path:[^\n]*\b%s\b' % re.escape(target), text): return True
    calls = re.findall(r'\bcall\s+(\w+)\s*\(', text) + re.findall(r'ExecuteFunc\(\s*"(\w+)"', text)
    J = FB.get('__J__', '')
    for tv in re.findall(r'TriggerExecute\(\s*(\w+)\s*\)', text):   # TriggerExecute(gTrigEnd) -> its action functions
        calls += trigger_actions(tv, text, FB, J)
    # Also follow delayed timers started from this block (TimerStart(..., function Cb))
    calls += re.findall(r'TimerStart\([^\n;]*?function\s+(\w+)\s*\)', text)
    for tv in re.findall(r'TriggerRegisterTimerEvent(?:Periodic)?\(\s*(\w+)\s*,', text):
        calls += trigger_actions(tv, text, FB, J)
    for c in set(calls):
        if c in seen or c not in FB: continue
        seen.add(c)
        if reaches(FB[c], target, FB, seen): return True
    return False

def trigger_actions(tv, text, FB, J):
    """Action functions bound to trigger variable tv with TriggerAddAction.
    A local trigger variable is only visible inside its own function, so a local name reused in other
    functions (e.g. local trigger t in several delayed wrappers) must not pull in their actions:
    for a local, only the function body that contains text is searched."""
    pat = r'TriggerAddAction\(\s*%s\s*,\s*function\s+(\w+)\s*\)' % re.escape(tv)
    loc = re.compile(r'\blocal\s+trigger\s+(?:array\s+)?%s\b' % re.escape(tv))
    if loc.search(text):
        return re.findall(pat, text)
    if text.strip():
        scopes = [b for n, b in FB.items() if n != '__J__' and isinstance(b, str) and text in b and loc.search(b)]
        if scopes:
            out = []
            for b in scopes:
                out += re.findall(pat, b)
            return out
    return re.findall(pat, J)

ORDER_RE = re.compile(r'\b(?:IssueTargetOrder(?:ById)?|IssuePointOrder(?:ById|Loc)?|IssueImmediateOrder(?:ById)?|GroupTargetOrder|GroupPointOrder|GR_Hit|SR_Pursue)\s*\(')
def orders_units(fn, FB, seen=None):
    """True if function fn (or anything it calls, ExecuteFunc/ForGroup included) issues a unit order"""
    seen = seen if seen is not None else set()
    if fn in seen or fn not in FB: return False
    seen.add(fn); b = FB[fn]
    if ORDER_RE.search(b): return True
    for c in set(re.findall(r'\bcall\s+(\w+)\s*\(', b) + re.findall(r'function\s+(\w+)', b) + re.findall(r'ExecuteFunc\(\s*"(\w+)"', b)):
        if orders_units(c, FB, seen): return True
    return False

def funcs(J):
    return [(m.group(1), m.group(2), m.group(3), m.start(), m.end()) for m in
            re.finditer(r'^function\s+(\w+)\s+takes\s+(.*?)\s+returns\s+\w+\s*$(.*?)^endfunction', J, re.M | re.S)]
def globals_of(J):
    g = re.search(r'^globals\s*$(.*?)^endglobals', J, re.M | re.S); G = {}
    for l in (g.group(1).splitlines() if g else []):
        m = re.match(r'\s*(?:constant\s+)?(\w+)\s+(array\s+)?(\w+)', l)
        if m and m.group(1) != 'constant': G[m.group(3)] = (m.group(1), bool(m.group(2)))
    return G

# ---- boolean proximity helpers in hold conditions (#123) ----
import ast as _ast
import math as _math

_PZ_TOKEN = re.compile(r'"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'|(?:\d+\.?\d*|\.\d+)|[A-Za-z_]\w*|==|!=|<=|>=|[^\s]')

def _pz_code(line):
    """Remove a JASS comment without cutting strings."""
    out, i = [], 0
    while i < len(line):
        c = line[i]
        if c in ('"', "'"):
            q = c; out.append(c); i += 1
            while i < len(line):
                out.append(line[i])
                if line[i] == '\\' and i + 1 < len(line):
                    i += 1; out.append(line[i])
                elif line[i] == q:
                    i += 1; break
                i += 1
            continue
        if line.startswith('//', i): break
        out.append(c); i += 1
    return ''.join(out).strip()

def _pz_unwrap(s):
    s = (s or '').strip()
    while s.startswith('(') and s.endswith(')'):
        d = 0; whole = True
        for m in _PZ_TOKEN.finditer(s):
            t = m.group(0)
            if t == '(': d += 1
            elif t == ')':
                d -= 1
                if d == 0 and m.end() < len(s):
                    whole = False; break
        if not whole: break
        s = s[1:-1].strip()
    return s

def _pz_split(s, ops):
    """Split at top-level operators -> [(operator before the part, part), ...]."""
    out, d, start, prev = [], 0, 0, None
    for m in _PZ_TOKEN.finditer(s):
        t = m.group(0)
        if t in ('(', '['): d += 1
        elif t in (')', ']'): d -= 1
        elif d == 0 and t in ops:
            out.append((prev, s[start:m.start()].strip()))
            prev = t; start = m.end()
    out.append((prev, s[start:].strip()))
    return out

def _pz_sub(s, env):
    if not env: return s
    toks = list(_PZ_TOKEN.finditer(s)); out = []; last = 0
    for i, m in enumerate(toks):
        t = m.group(0)
        if t in env:
            nxt = toks[i + 1].group(0) if i + 1 < len(toks) else ''
            if nxt == '(': continue
            v = env[t]
            if not re.fullmatch(r'-?(?:\d+\.?\d*|\.\d+)|[A-Za-z_]\w*(?:\[[^\[\]]*\])?', v):
                v = '(' + v + ')'
            out.extend([s[last:m.start()], v]); last = m.end()
    out.append(s[last:])
    return ''.join(out)

def _pz_call(s):
    s = _pz_unwrap(s)
    m = re.match(r'([A-Za-z_]\w*)\s*\(', s)
    if not m: return None
    inner, end = call_args(s, m.end() - 1)
    if end != len(s) - 1: return None
    return m.group(1), (args(inner) if inner.strip() else [])

class _PzUnsupported(Exception):
    pass

def _pz_parse(body):
    lines = [_pz_code(l) for l in body.splitlines()]
    lines = [l for l in lines if l]
    pos = [0]

    def block(stops):
        out = []
        while pos[0] < len(lines):
            l = lines[pos[0]]
            w = re.match(r'\w+', l)
            kw = w.group(0) if w else ''
            if kw in stops: return out
            pos[0] += 1
            if kw == 'if':
                m = re.fullmatch(r'if\s+(.*?)\s+then', l)
                if not m: raise _PzUnsupported(l)
                branches = [(m.group(1), block({'elseif', 'else', 'endif'}))]
                other = []
                while pos[0] < len(lines):
                    z = lines[pos[0]]; pos[0] += 1
                    if z == 'endif': break
                    if z == 'else':
                        other = block({'endif'})
                    elif z.startswith('elseif '):
                        e = re.fullmatch(r'elseif\s+(.*?)\s+then', z)
                        if not e: raise _PzUnsupported(z)
                        branches.append((e.group(1), block({'elseif', 'else', 'endif'})))
                    else:
                        raise _PzUnsupported(z)
                else:
                    raise _PzUnsupported(l)
                out.append(('if', branches, other))
            elif kw == 'loop':
                inner = block({'endloop'})
                if pos[0] >= len(lines): raise _PzUnsupported(l)
                pos[0] += 1
                out.append(('loop', inner))
            elif kw in ('local',):
                m = re.fullmatch(r'local\s+(\w+)\s+(array\s+)?(\w+)(?:\s*=\s*(.*))?', l)
                if not m: raise _PzUnsupported(l)
                out.append(('assign', m.group(3), m.group(4), True))
            elif kw == 'set':
                m = re.fullmatch(r'set\s+(\w+)\s*=\s*(.*)', l)
                if m: out.append(('assign', m.group(1), m.group(2), False))
            elif kw == 'return':
                out.append(('return', l[len('return'):].strip()))
            elif kw == 'exitwhen':
                out.append(('exit', l[len('exitwhen'):].strip()))
            elif kw in ('endif', 'else', 'elseif', 'endloop'):
                raise _PzUnsupported(l)
        return out

    res = block(set())
    return res

class ProximityHelpers:
    """Symbolically expands boolean functions that test whether units are near a point."""

    def __init__(self, J, F, G, probe=None):
        self.J, self.G, self.probe = J, G, probe
        self.fn = {}
        for name, tk, body, start, end in F:
            h = re.match(r'function\s+\w+\s+takes\s+.*?\s+returns\s+(\w+)', J[start:end])
            ps = [] if tk.strip() == 'nothing' else [p.strip().split()[-1] for p in tk.split(',')]
            types = [] if tk.strip() == 'nothing' else [p.strip().split()[0] for p in tk.split(',')]
            self.fn[name] = dict(params=ps, types=types, body=body, ret=h.group(1) if h else '', parsed=None)
        self.budget = 0

    def parsed(self, name):
        f = self.fn[name]
        if f['parsed'] is None: f['parsed'] = _pz_parse(f['body'])
        return f['parsed']

    def bind(self, name, actual):
        f = self.fn[name]
        if len(f['params']) != len(actual): raise _PzUnsupported(name)
        return dict(zip(f['params'], [_pz_unwrap(a) for a in actual]))

    def tick(self):
        self.budget += 1
        if self.budget > 1500: raise _PzUnsupported('expansion limit')

    def number(self, s, depth=0):
        s = _pz_unwrap(s)
        if depth > 8 or not s: return None
        try:
            return float(s)
        except ValueError:
            pass
        c = _pz_call(s)
        if c and c[0] == 'I2R' and len(c[1]) == 1:
            return self.number(c[1][0], depth + 1)
        if re.fullmatch(r'\w+', s):
            g = re.search(r'^globals\s*$(.*?)^endglobals', self.J, re.M | re.S)
            if g:
                m = re.search(r'^\s*(?:constant\s+)?(?:real|integer)\s+' + re.escape(s) + r'\s*=\s*([^\n]+)', g.group(1), re.M)
                if m: return self.number(_pz_code(m.group(1)), depth + 1)
            return None
        try:
            tree = _ast.parse(s, mode='eval')
        except (SyntaxError, ValueError):
            return None
        def ev(n):
            if isinstance(n, _ast.Expression): return ev(n.body)
            if isinstance(n, _ast.Constant) and isinstance(n.value, (int, float)): return float(n.value)
            if isinstance(n, _ast.Name):
                v = self.number(n.id, depth + 1)
                if v is None: raise ValueError(n.id)
                return v
            if isinstance(n, _ast.UnaryOp) and isinstance(n.op, (_ast.USub, _ast.UAdd)):
                v = ev(n.operand); return -v if isinstance(n.op, _ast.USub) else v
            if isinstance(n, _ast.BinOp) and isinstance(n.op, (_ast.Add, _ast.Sub, _ast.Mult, _ast.Div)):
                a, b = ev(n.left), ev(n.right)
                if isinstance(n.op, _ast.Add): return a + b
                if isinstance(n.op, _ast.Sub): return a - b
                if isinstance(n.op, _ast.Mult): return a * b
                return a / b
            raise ValueError('not numeric')
        try:
            return ev(tree)
        except (ValueError, ZeroDivisionError, OverflowError):
            return None

    @staticmethod
    def mk(op, a, b=None):
        T, F = ('const', True), ('const', False)
        if op == 'not':
            if a[0] == 'const': return ('const', not a[1])
            if a[0] == 'not': return a[1]
            return ('not', a)
        if op == 'and':
            if a == F or b == F: return F
            if a == T: return b
            if b == T: return a
            return ('and', a, b)
        if op == 'or':
            if a == T or b == T: return T
            if a == F: return b
            if b == F: return a
            return ('or', a, b)
        raise ValueError(op)

    # --- distances ---
    def real_expr(self, s, stack=()):
        """Inline user-defined real functions used as distance measurements."""
        s = _pz_unwrap(s)
        # Scan calls left to right.
        result, last, idx = [], 0, 0
        tokens = list(_PZ_TOKEN.finditer(s))
        while idx < len(tokens):
            m = tokens[idx]
            if idx + 1 < len(tokens) and tokens[idx + 1].group(0) == '(' and m.group(0) in self.fn and self.fn[m.group(0)]['ret'] in ('real', 'integer'):
                name = m.group(0)
                self.tick()
                if name in stack or len(stack) > 10: raise _PzUnsupported('recursive distance')
                op = tokens[idx + 1].start()
                inner, end = call_args(s, op)
                if inner is None: raise _PzUnsupported(s)
                actual = args(inner) if inner.strip() else []
                env = self.bind(name, actual)
                val = self.real_function(name, env)
                val = self.real_expr(val, stack + (name,)) if val is not None else s[m.start():end + 1]
                result.extend([s[last:m.start()], '(' + val + ')'])
                last = end + 1
                while idx < len(tokens) and tokens[idx].start() < last: idx += 1
                continue
            idx += 1
        result.append(s[last:])
        return ''.join(result)

    def real_function(self, name, env):
        st = self.parsed(name)
        env = dict(env)
        returns = []

        def walk(block):
            for n in block:
                if n[0] == 'assign' and n[2] is not None:
                    if n[3] or n[1] in env:
                        env[n[1]] = _pz_unwrap(_pz_sub(n[2], env))
                elif n[0] == 'return':
                    returns.append(_pz_sub(n[1], env))
                elif n[0] == 'if':
                    for _, b in n[1]: walk(b)
                    walk(n[2])
                elif n[0] == 'loop':
                    raise _PzUnsupported('loop in distance function')
        walk(st)
        if len(returns) == 1: return returns[0]
        if not returns: return None
        # Several return paths are not a single distance expression.
        return None

    def unit_axis(self, s):
        c = _pz_call(s)
        if not c: return None
        n, a = c
        if n in ('GetUnitX', 'GetUnitY') and len(a) == 1:
            return ('x' if n == 'GetUnitX' else 'y', _pz_unwrap(a[0]))
        # GetLocationX(GetUnitLoc(u))
        if n in ('GetLocationX', 'GetLocationY') and len(a) == 1:
            l = _pz_call(a[0])
            if l and l[0] == 'GetUnitLoc' and len(l[1]) == 1:
                return ('x' if n == 'GetLocationX' else 'y', _pz_unwrap(l[1][0]))
        return None

    def unit_point(self, u):
        return ('GetUnitX(%s)' % u, 'GetUnitY(%s)' % u)

    def choose(self, a, b):
        """Two points, each possibly describing a unit -> candidate (carrier, x, y)."""
        ua, ub = self.unit_axis(a[0]), self.unit_axis(b[0])
        ua = ua[1] if ua and _pz_unwrap(a[1]).replace(' ', '') == self.unit_point(ua[1])[1].replace(' ', '') else None
        ub = ub[1] if ub and _pz_unwrap(b[1]).replace(' ', '') == self.unit_point(ub[1])[1].replace(' ', '') else None
        if ua and ub:
            if ub == self.probe and ua != self.probe: return (ub, a[0], a[1])
            return (ua, b[0], b[1])
        if ua: return (ua, b[0], b[1])
        if ub: return (ub, a[0], a[1])
        return None

    def location(self, s):
        c = _pz_call(s)
        if not c:
            if re.fullmatch(r'\w+(?:\[\w+\])?', _pz_unwrap(s)):
                l = _pz_unwrap(s)
                if l.split('[')[0] in self.G and self.G[l.split('[')[0]][0] == 'location':
                    return ('GetLocationX(%s)' % l, 'GetLocationY(%s)' % l)
            return None
        n, a = c
        if n == 'Location' and len(a) == 2: return (_pz_unwrap(a[0]), _pz_unwrap(a[1]))
        if n == 'GetUnitLoc' and len(a) == 1: return self.unit_point(_pz_unwrap(a[0]))
        if n == 'GetRectCenter' and len(a) == 1:
            return ('GetRectCenterX(%s)' % a[0], 'GetRectCenterY(%s)' % a[0])
        return None

    def distances(self, s, radius, normalize=True):
        """Positive 'distance < radius' expression -> list of (carrier, x, y, radius)."""
        c = _pz_call(s)
        if c and c[0] == 'DistanceBetweenPoints' and len(c[1]) == 2 and c[0] not in self.fn:
            a, b = self.location(c[1][0]), self.location(c[1][1])
            p = self.choose(a, b) if a and b else None
            return [p + (radius,)] if p else []
        expanded = self.real_expr(s)
        # parse arithmetic and collect coordinate differences
        tree = self.arith(expanded)
        diffs = []
        subresult = []
        def walk(n):
            if not isinstance(n, tuple): return
            if n[0] == '-':
                lt, rt = self.text_of(expanded, n[1]), self.text_of(expanded, n[2])
                if self.unit_axis(lt) or self.unit_axis(rt):
                    diffs.append((lt, rt))
                    return
            if n[0] == 'leaf':
                c = _pz_call(expanded[n[2]:n[3]])
                if c and c[0] in ('SquareRoot', 'Pow', 'RAbsBJ', 'RAbs', 'I2R', 'Abs'):
                    for arg in c[1]:
                        subresult.extend(self.distances(arg, radius, False))
                return
            if n[0] == 'unary':
                walk(n[1])
            elif n[0] in ('+', '-', '*', '/'):
                walk(n[1]); walk(n[2])
        walk(tree)
        xs, ys = [], []
        for l, r in diffs:
            ul, ur = self.unit_axis(l), self.unit_axis(r)
            u = ul or ur
            (xs if u[0] == 'x' else ys).append((l, r))
        out = []
        for xl, xr in xs:
            ux = [self.unit_axis(v) for v in (xl, xr)]
            for yl, yr in ys:
                candidates = []
                # Match corresponding axes of the same unit.
                for xi, xside in enumerate((xl, xr)):
                    xax = self.unit_axis(xside)
                    if not xax: continue
                    unit = xax[1]
                    for yi, yside in enumerate((yl, yr)):
                        yax = self.unit_axis(yside)
                        if yax and yax[1] == unit:
                            candidates.append((unit, xr if xi == 0 else xl, yr if yi == 0 else yl))
                if not candidates: continue
                pick = next((p for p in candidates if p[0] == self.probe), candidates[0])
                rad = radius
                # A squared distance has no square root: convert its threshold.
                if normalize and 'SquareRoot' not in expanded and re.search(r'\*', expanded) and rad is not None and rad >= 0:
                    rad = _math.sqrt(rad)
                p = (pick[0], _pz_unwrap(pick[1]), _pz_unwrap(pick[2]), rad)
                if p not in out: out.append(p)
        for p in subresult:
            if p not in out: out.append(p)
        return out

    def arith(self, s):
        toks = list(_PZ_TOKEN.finditer(s))
        pos = [0]
        def peek():
            return toks[pos[0]].group(0) if pos[0] < len(toks) else None
        def take():
            if pos[0] >= len(toks): raise _PzUnsupported(s)
            t = toks[pos[0]]; pos[0] += 1; return t
        def grouped(open_, close):
            d = 1
            while d:
                t = take().group(0)
                if t == open_: d += 1
                elif t == close: d -= 1
            return toks[pos[0] - 1].end()
        def primary():
            t = take(); v = t.group(0)
            if v in ('-', '+'):
                p = primary()
                return ('unary', p, t.start(), p[-1])
            if v == '(':
                p = add()
                e = take()
                if e.group(0) != ')': raise _PzUnsupported(s)
                return p
            end = t.end()
            while peek() in ('(', '['):
                o = take().group(0)
                end = grouped(o, ')' if o == '(' else ']')
            return ('leaf', (), t.start(), end)
        def mul():
            p = primary()
            while peek() in ('*', '/'):
                op = take().group(0); r = primary()
                p = (op, p, r, r[-1])
            return p
        def add():
            p = mul()
            while peek() in ('+', '-'):
                op = take().group(0); r = mul()
                p = (op, p, r, r[-1])
            return p
        try:
            tree = add()
            if pos[0] != len(toks): return None
            return tree
        except _PzUnsupported:
            return None

    @staticmethod
    def text_of(s, n):
        def start(n):
            if n[0] in ('leaf', 'unary'): return n[2]
            return start(n[1])
        return _pz_unwrap(s[start(n):n[-1]])

    # --- boolean expressions ---
    def boolean(self, s, env=None, stack=()):
        self.tick()
        s = _pz_unwrap(_pz_sub(s, env or {}))
        if not s: return ('atom', s)
        for op in ('or', 'and'):
            parts = _pz_split(s, {op})
            if len(parts) > 1:
                n = self.boolean(parts[0][1], None, stack)
                for _, p in parts[1:]:
                    n = self.mk(op, n, self.boolean(p, None, stack))
                return n
        if re.match(r'not\b', s):
            return self.mk('not', self.boolean(s[3:], None, stack))
        if s in ('true', 'false'): return ('const', s == 'true')

        eq = _pz_split(s, {'==', '!='})
        if len(eq) == 2:
            op = eq[1][0]; l, r = _pz_unwrap(eq[0][1]), _pz_unwrap(eq[1][1])
            if r in ('true', 'false') or l in ('true', 'false'):
                val, other = (r, l) if r in ('true', 'false') else (l, r)
                n = self.boolean(other, None, stack)
                positive = (val == 'true') == (op == '==')
                return n if positive else self.mk('not', n)
            return ('atom', s)

        comp = _pz_split(s, {'<', '<=', '>', '>='})
        if len(comp) == 2:
            op, r = comp[1][0], _pz_unwrap(comp[1][1])
            l = _pz_unwrap(comp[0][1])
            # Identify the distance side: the other side is a radius.
            options = []
            rv, lv = self.number(r), self.number(l)
            if lv is None and rv is not None:
                options.append((l, rv, op in ('<', '<=')))
            elif rv is None and lv is not None:
                options.append((r, lv, op in ('>', '>=')))
            else:
                options.append((l, rv, op in ('<', '<=')))
            for dist, rad, near in options:
                ds = self.distances(dist, rad if rad is not None else 0.0)
                if ds:
                    n = ('prox', ds[0])
                    for d in ds[1:]: n = self.mk('and', n, ('prox', d))
                    return n if near else self.mk('not', n)
            return ('atom', s)

        c = _pz_call(s)
        if c:
            name, a = c
            if name in self.fn:
                if self.fn[name]['ret'] != 'boolean': return ('atom', s)
                try:
                    return self.function(name, [_pz_unwrap(x) for x in a], stack)
                except _PzUnsupported:
                    return ('atom', s)
            p = None; radius = None
            if name == 'IsUnitInRangeXY' and len(a) == 4:
                p = (_pz_unwrap(a[0]), _pz_unwrap(a[1]), _pz_unwrap(a[2])); radius = a[3]
            elif name == 'IsUnitInRange' and len(a) == 3:
                u, v = _pz_unwrap(a[0]), _pz_unwrap(a[1])
                if v == self.probe and u != self.probe: u, v = v, u
                p = (u,) + self.unit_point(v); radius = a[2]
            elif name == 'IsUnitInRangeLoc' and len(a) == 3:
                loc = self.location(a[1])
                if loc:
                    p = self.choose(self.unit_point(_pz_unwrap(a[0])), loc); radius = a[2]
            if p:
                rad = self.number(radius)
                return ('prox', p + (rad if rad is not None else 0.0,))
        return ('atom', s)

    def function(self, name, actual, stack=()):
        if name in stack or len(stack) >= 12: raise _PzUnsupported('recursive helper')
        self.tick()
        st = self.parsed(name)
        env = self.bind(name, actual)
        stack2 = stack + (name,)
        return self.run(st, env, stack2)

    def run(self, stmts, env, stack):
        return self.forward(stmts, 0, dict(env), stack, ('const', False))

    def forward(self, stmts, i, env, stack, cont):
        self.tick()
        while i < len(stmts):
            n = stmts[i]; i += 1
            k = n[0]
            if k == 'assign':
                _, var, val, local = n
                if val is None: continue
                if local or var in env:
                    env = dict(env)
                    env[var] = _pz_unwrap(_pz_sub(val, env))
                continue
            if k == 'return':
                return self.boolean(n[1], env, stack)
            if k == 'if':
                rest = self.forward(stmts, i, env, stack, cont)
                result = self.forward(n[2], 0, env, stack, rest)
                for cond, b in reversed(n[1]):
                    c = self.boolean(cond, env, stack)
                    yes = self.forward(b, 0, env, stack, rest)
                    result = self.choice(c, yes, result)
                return result
            if k == 'loop':
                rest = self.forward(stmts, i, env, stack, cont)
                return self.loop(n[1], env, stack, rest)
            if k == 'exit':
                raise _PzUnsupported('exitwhen outside a supported loop')
        return cont

    def choice(self, c, yes, no):
        if yes == no: return yes
        T, F = ('const', True), ('const', False)
        if c == T: return yes
        if c == F: return no
        if no == F: return self.mk('and', c, yes)
        if yes == F: return self.mk('and', self.mk('not', c), no)
        if yes == T: return self.mk('or', c, no)
        if no == T: return self.mk('or', self.mk('not', c), yes)
        return self.mk('or', self.mk('and', c, yes), self.mk('and', self.mk('not', c), no))

    def loop(self, body, env, stack, rest):
        """Unroll a bounded carrier loop whose body may return."""
        if not body or body[0][0] != 'exit': raise _PzUnsupported('unsupported loop')
        ex = _pz_unwrap(body[0][1])
        m = re.fullmatch(r'(\w+)\s*(>=|>|==)\s*(.+)', ex)
        if not m: raise _PzUnsupported('unsupported loop bound')
        var, op, lim = m.group(1), m.group(2), m.group(3)
        env = dict(env)
        limit = self.number(_pz_sub(lim, env))
        if limit is None or var not in env: raise _PzUnsupported('dynamic loop bound')

        def iterate(env, count):
            if count > 64: raise _PzUnsupported('loop too long')
            cur = self.number(env[var])
            if cur is None: raise _PzUnsupported('dynamic loop index')
            done = cur >= limit if op == '>=' else cur > limit if op == '>' else cur == limit
            if done: return rest
            tail = body[-1]
            if not (tail[0] == 'assign' and tail[1] == var and re.fullmatch(re.escape(var) + r'\s*\+\s*1', _pz_unwrap(tail[2]))):
                raise _PzUnsupported('unsupported loop increment')
            nxt = dict(env); nxt[var] = str(int(cur) + 1)
            following = iterate(nxt, count + 1)
            return self.forward(body[1:-1], 0, env, stack, following)
        return iterate(env, 0)

    def collect(self, n, positive=True):
        k = n[0]
        if k == 'prox': return [n[1]] if positive else []
        if k == 'not': return self.collect(n[1], not positive)
        if k in ('and', 'or'): return self.collect(n[1], positive) + self.collect(n[2], positive)
        return []

    def conjuncts_text(self, s):
        """Flatten top-level conjunctions, including parenthesized ones."""
        s = _pz_unwrap(s)
        parts = _pz_split(s, {'or'})
        if len(parts) > 1: return [s]
        parts = _pz_split(s, {'and'})
        if len(parts) == 1: return [s]
        out = []
        for _, p in parts: out.extend(self.conjuncts_text(p))
        return out

    def required_completion(self, n):
        """Completion flags required by every successful path (top-level conjunction only)."""
        if n[0] == 'and':
            return self.required_completion(n[1]) + self.required_completion(n[2])
        flag = self.completion_flag(n)
        return [flag] if flag else []

    def completion_flag(self, n):
        flag = None
        if n[0] == 'not' and n[1][0] == 'atom':
            flag = _pz_unwrap(n[1][1])
        if flag and re.fullmatch(r'\w+(?:\[[^\[\]]*\])?', flag):
            base = flag.split('[')[0]
            if base in self.G and self.G[base][0] == 'boolean': return flag
        return None

    def is_completion(self, flag, fn, acc):
        """A boolean flag that ends a hold: named as completion or set by this tick or by its progress."""
        flag = _pz_unwrap(flag)
        if not re.fullmatch(r'\w+(?:\[[^\[\]]*\])?', flag): return False
        base = flag.split('[')[0]
        if base not in self.G or self.G[base][0] != 'boolean': return False
        words = re.sub(r'([a-z0-9])([A-Z])', r'\1_\2', base).lower()
        pattern = r'done|complete|completed|completion|finish|finished|captured|secured|activated|charged|lit|solved|reached|cleared|fulfilled|succeeded|success|accomplished|won|ended|held'
        if re.search(r'(?:^|_)(?:' + pattern + r')(?:_|$|\d)', words):
            return True
        if re.search(r'(?:done|completed|complete|finished)$', words):
            return True
        setter = re.compile(r'\bset\s+' + re.escape(base) + r'(?:\[[^\]]*\])?\s*=\s*true\b')
        seen, todo = set(), [fn]
        while todo:
            f = todo.pop()
            if f in seen or f not in self.fn: continue
            seen.add(f)
            body = self.fn[f]['body']
            if setter.search(body): return True
            todo.extend(re.findall(r'\bcall\s+(\w+)', body))
        for data in self.fn.values():
            body = data['body']
            if setter.search(body) and any(re.search(r'\b' + re.escape(a) + r'\b', body) for a in acc):
                return True
        return False

    def valid_global(self, expr, loopvars=()):
        """True if the generated harness, inserted before mission functions, can evaluate this expression."""
        toks = [m.group(0) for m in _PZ_TOKEN.finditer(expr)]
        if not toks: return False
        for i, t in enumerate(toks):
            if not re.fullmatch(r'[A-Za-z_]\w*', t): continue
            if i + 1 < len(toks) and toks[i + 1] == '(':
                if t in self.fn or t in _PZ_EVENT_VALUES: return False
                continue
            if t in ('true', 'false', 'null', 'and', 'or', 'not'): continue
            if t in self.G or t in loopvars or re.fullmatch(r'[A-Z][A-Z0-9_]+', t): continue
            return False
        return True


_PZ_EVENT_VALUES = {
    'GetTriggerUnit', 'GetTriggeringTrigger', 'GetEnumUnit', 'GetFilterUnit', 'GetKillingUnit',
    'GetEventTargetUnit', 'GetSpellTargetUnit', 'GetSpellTargetX', 'GetSpellTargetY',
    'GetOrderedUnit', 'GetOrderTargetUnit', 'GetOrderPointX', 'GetOrderPointY',
    'GetDyingUnit', 'GetEnteringUnit', 'GetLeavingUnit', 'GetManipulatingUnit', 'GetChangingUnit',
}

def analyse(J, w3a=None):
    F = funcs(J); FB = {f[0]: f[2] for f in F}; FB['__J__'] = J; G = globals_of(J); A = dict(probe=None, distfn=None, targets=[], deaths=[], untestable=[], notes=[])
    # hero-distance function: takes (real x, real y) returns real and measures from a global unit
    for name, tk, body, *_ in F:
        if re.fullmatch(r'real \w+, real \w+', tk.strip()):
            m = re.search(r'GetUnitX\((\w+)\)', body)
            if m and m.group(1) in G and G[m.group(1)][0] == 'unit': A['probe'], A['distfn'] = m.group(1), name; break
    if not A['probe']:
        for m in re.finditer(r'set\s+(\w+)\s*=\s*CreateUnit\(\s*(Player\(0\)|\w+)\s*,\s*\'([HOUEN]\w{3})\'', J):   # any race's hero (Human H, Orc O, Undead U, Night Elf E, neutral N)
            if m.group(1) in G: A['probe'] = m.group(1); break
    dist_re = (r'\b%s\(' % A['distfn']) if A['distfn'] else None
    abil_base = {}
    if w3a:
        import objread
        try:
            for k, (base, mods) in objread.read(w3a, True).items(): abil_base[k] = (base, mods)
        except Exception as e: A['notes'].append('w3a unreadable: %s' % e)
    def loops(body, pos):
        """loop variables with bounds visible before pos: {var:(lo,hi)}"""
        lb = {}
        for m in re.finditer(r'exitwhen\s+(\w+)\s*(>=|>)\s*(\d+)', body[:pos]):
            lb[m.group(1)] = int(m.group(3)) - (1 if m.group(2) == '>=' else 0)
        return lb
    prox_helpers = ProximityHelpers(J, F, G, A['probe'])

    def block_body(body, pos):
        """text of the if-block starting at the line at pos (to the matching else/elseif/endif)"""
        lines = body[pos:].split('\n'); d = 0; out = []
        for l in lines[1:]:
            s = l.strip()
            if re.match(r'if\b', s): d += 1
            if d == 0 and re.match(r'(else|elseif|endif)\b', s): break
            if s == 'endif': d -= 1
            out.append(s)
        return '\n'.join(out)
    for name, tk, body, *_ in F:
        if name.startswith(('TT_', 'Story', 'Cine', 'Shot')): continue
        spell = re.search(r"GetSpellAbilityId\(\)\s*==\s*'(\w{4})'", body)
        for m in re.finditer(r'^\s*(?:if|elseif)\s+(.*?)\s+then\s*$', body, re.M):
            cond = m.group(1); kind = None
            dm = re.search(dist_re + r'(.*?)\)\s*<\s*([\d.]+)', cond) if dist_re else None
            if dm:
                xa = args(call_args(cond, cond.index('(', dm.start()))[0]); kind = 'prox'; xy = xa[:2]; rad = float(dm.group(2))
            elif spell:
                d2 = re.search(r'\b(\w+)\(\s*GetUnitX\(\w+\)\s*,\s*GetUnitY\(\w+\)\s*,', cond)
                if d2:
                    inner, e = call_args(cond, cond.index('(', d2.start())); a4 = args(inner)
                    rm = re.match(r'\s*<\s*([\d.]+)', cond[e + 1:])
                    if len(a4) == 4 and rm: kind = 'gate'; xy = a4[2:]; rad = float(rm.group(1))
            helper_groups = []
            helper_terms = set()
            helper_completion = []
            if not kind:
                preblk = block_body(body, m.start())
                preacc = [v for v in re.findall(r'set\s+(\w+)\s*=\s*.*\b\1\b', preblk) if v in G]
                if preacc:
                    prox_helpers.budget = 0
                    try:
                        # Resolve caller locals so generated movement uses global coordinates.
                        caller_env = {}
                        local_names = set()
                        if tk.strip() != 'nothing':
                            local_names.update(p_.strip().split()[-1] for p_ in tk.split(','))
                        loop_names = set(loops(body, m.start()))
                        for line in body[:m.start()].splitlines():
                            line = _pz_code(line)
                            lm = re.fullmatch(r'local\s+\w+\s+(array\s+)?(\w+)(?:\s*=\s*(.*))?', line)
                            sm = re.fullmatch(r'set\s+(\w+)\s*=\s*(.*)', line)
                            if lm:
                                local_names.add(lm.group(2))
                                if lm.group(3) is not None and lm.group(2) not in loop_names:
                                    caller_env[lm.group(2)] = _pz_unwrap(_pz_sub(lm.group(3), caller_env))
                            elif sm and sm.group(1) in local_names and sm.group(1) not in loop_names:
                                caller_env[sm.group(1)] = _pz_unwrap(_pz_sub(sm.group(2), caller_env))

                        resolved = _pz_sub(cond, caller_env)
                        has_helper = any(
                            c in prox_helpers.fn and prox_helpers.fn[c]['ret'] == 'boolean'
                            for c in re.findall(r'\b(\w+)\s*\(', resolved))
                        if has_helper:
                            tree = prox_helpers.boolean(resolved)
                            found = prox_helpers.collect(tree)
                            if tree[0] == 'or':
                                alternatives = [p_ for _, p_ in _pz_split(_pz_unwrap(resolved), {'or'})]
                                if any(not prox_helpers.collect(prox_helpers.boolean(p_)) for p_ in alternatives):
                                    found = []
                            for carrier, hx, hy, hr in found:
                                used_loop = [v for v in loop_names if re.search(r'\[%s\]' % re.escape(v), hx + ',' + hy + ',' + carrier)]
                                carrier_base = carrier.split('[')[0].strip()
                                if (not re.fullmatch(r'\w+(?:\[[^\[\]]+\])?', carrier) or G.get(carrier_base, (None,))[0] != 'unit'
                                        or not all(prox_helpers.valid_global(v, used_loop) for v in (carrier, hx, hy))):
                                    note = 'proximity helper in %s uses coordinates or units that the harness cannot resolve: %s' % (name, cond)
                                    if note not in A['notes']: A['notes'].append(note)
                                    continue
                                if len(used_loop) > 1: continue
                                grp = next((g_ for g_ in helper_groups if (g_['x'], g_['y']) == (hx, hy)), None)
                                if grp is None:
                                    grp = dict(x=hx, y=hy, r=hr, carriers=[])
                                    helper_groups.append(grp)
                                if carrier not in grp['carriers']: grp['carriers'].append(carrier)
                            if helper_groups:
                                kind = 'prox'
                                xy = [helper_groups[0]['x'], helper_groups[0]['y']]
                                rad = helper_groups[0]['r']
                                helper_completion = prox_helpers.required_completion(tree)
                                for term in prox_helpers.conjuncts_text(cond):
                                    tt = prox_helpers.boolean(_pz_sub(term, caller_env))
                                    if prox_helpers.collect(tt) or prox_helpers.collect(tt, False):
                                        helper_terms.add(term)
                    except (_PzUnsupported, RecursionError):
                        helper_groups = []
                        helper_terms = set()
                        helper_completion = []
                        kind = None
            if not kind: continue
            # Parenthesis-aware split on top-level 'and' so function calls/grouped expressions are not mangled or dropped
            terms = []
            _d = 0; _cur = ''; _i = 0; _in_q = False
            while _i < len(cond):
                _ch = cond[_i]
                if _in_q:
                    _cur += _ch
                    if _ch == '"' and (_i == 0 or cond[_i - 1] != '\\'): _in_q = False
                    _i += 1; continue
                if _ch == '"': _in_q = True; _cur += _ch; _i += 1; continue
                if _ch in '([': _d += 1
                elif _ch in ')]': _d = max(0, _d - 1)
                if (_d == 0 and cond[_i:_i + 5] == ' and ') or (_d == 0 and _i > 0 and cond[_i - 1] in ' )' and cond[_i:_i + 4] == 'and '):
                    if _cur.strip(): terms.append(_cur.strip())
                    _cur = ''; _i += 5 if cond[_i:_i + 5] == ' and ' else 4; continue
                _cur += _ch; _i += 1
            if _cur.strip(): terms.append(_cur.strip())
            guards = []
            pre = []
            guards_unparsed = []
            pre_unparsed = []
            if helper_groups:
                terms = prox_helpers.conjuncts_text(cond)
            for t in terms:
                if helper_groups and t in helper_terms:
                    continue
                if helper_groups and t.startswith('not '):
                    t = 'not ' + _pz_unwrap(t[4:])
                if t.startswith('not '):
                    inner_t = t[4:].strip()
                    if '(' not in inner_t:
                        guards.append(inner_t)
                    else:
                        guards_unparsed.append(inner_t)
                elif '(' not in t and t:
                    pre.append(t)
                elif t and not re.search(r'\b%s\b' % re.escape(dm.group(1) if dm else '__NONE__'), t):
                    pre_unparsed.append(t)
            blk = block_body(body, m.start())
            acc = re.findall(r'set\s+(\w+)\s*=\s*.*\b\1\b', blk); acc = [v for v in acc if v in G]
            lb = loops(body, m.start())
            loop_probe = ','.join(xy + [c for g_ in helper_groups for c in g_['carriers'] + [g_['x'], g_['y']]])
            var = next((v for v in lb if re.search(r'\[%s\]' % v, loop_probe)), None)

            # Completion guards stop further progress; they do not stop an accumulating block from being a hold.
            completion_hold = False
            if kind == 'prox' and acc:
                for term in (prox_helpers.conjuncts_text(cond) if helper_groups else terms):
                    e = _pz_split(_pz_unwrap(term), {'==', '!='})
                    if len(e) == 2:
                        op = e[1][0]; l, r = _pz_unwrap(e[0][1]), _pz_unwrap(e[1][1])
                        flag = None
                        if (op == '==' and r == 'false') or (op == '!=' and r == 'true'): flag = l
                        elif (op == '==' and l == 'false') or (op == '!=' and l == 'true'): flag = r
                        if flag and prox_helpers.is_completion(flag, name, acc):
                            if flag not in guards: guards.append(flag)
                            if term in pre: pre.remove(term)
                for flag in helper_completion:
                    if flag not in guards and prox_helpers.valid_global(flag, [var] if var else []):
                        guards.append(flag)
                completion_hold = bool(guards and not guards_unparsed and all(
                    prox_helpers.is_completion(g_, name, acc) for g_ in guards))
            for k in (range(0, lb[var] + 1) if var else [None]):
                sub = (lambda s: re.sub(r'\[%s\]' % var, '[%d]' % k, s)) if var else (lambda s: s)
                t = dict(kind=kind, fn=name, x=sub(xy[0]), y=sub(xy[1]), r=rad, guards=[sub(g) for g in guards], pre=[sub(p) for p in pre],
                         guards_unparsed=[sub(g) for g in guards_unparsed], pre_unparsed=[sub(p) for p in pre_unparsed],
                         hold=bool(acc and (not guards or completion_hold) and not guards_unparsed and kind == 'prox'), acc=acc, inst=k)
                if completion_hold:
                    t['completion_hold'] = True
                if helper_groups:
                    t['carriers'] = [sub(c) for c in helper_groups[0]['carriers']]
                if kind == 'gate':
                    base, mods = abil_base.get(spell.group(1), (spell.group(1), {}))
                    o = ORDERS.get(base)
                    if base == 'ANcl' and 'Ncl6' in mods:
                        _tt = int(float(list(mods.get('Ncl2', {0: 0}).values())[0] or 0))
                        o = (list(mods['Ncl6'].values())[0], {1: 'target', 2: 'point', 3: 'point'}.get(_tt, 'imm'))
                    t.update(abil=spell.group(1), base=base, order=o[0] if o else None, otype=o[1] if o else None)
                if (t.get('guards_unparsed') or t.get('pre_unparsed')) and kind == 'prox':
                    A['notes'].append('complex guard/precondition in %s not statically evaluable: guards=%s pre=%s' % (name, t.get('guards_unparsed'), t.get('pre_unparsed')))
                if not t['guards'] and not t['hold'] and kind == 'prox':
                    # observable effect - the zone sets a local flag that the callback copies into a global
                    # (e.g. 'set safe = true' ... 'set gSafe = safe'): that global must be true while the probe stands there
                    eff = None
                    for lv in re.findall(r'set\s+(\w+)\s*=\s*true\b', blk):
                        if lv in G: continue
                        gm = re.search(r'set\s+(\w+)\s*=\s*%s\s*$' % re.escape(lv), body, re.M)
                        if gm and gm.group(1) in G: eff = gm.group(1); break
                    if eff: t.update(guards=[eff], effect=eff)
                    else: t['zone'] = True   # no assertion possible
                t['name'] = '%s %s%s (%s)' % (kind, re.sub(r'^not ', '', (t['guards'] or t['acc'] or [name])[0]), ' effect' if t.get('effect') else '', name)
                A['targets'].append(t)
                for grp in helper_groups[1:]:
                    t2 = dict(t)
                    t2.update(x=sub(grp['x']), y=sub(grp['y']), r=grp['r'], carriers=[sub(c) for c in grp['carriers']])
                    A['targets'].append(t2)
    # mission bugs the test can see statically (reported, never fixed in the mission)
    # instance kill: a spell handler that kills members of an objective group (IsUnitInGroup(v, gX) ... KillUnit(v))
    # -> every member must die when the intended ability is cast on it (Hollowdeep: Floe Split on each Frozen Egg Clutch)
    A['instkill'] = []
    for name, tk, body, *_ in F:
        if name.startswith('TT_'): continue
        sm = re.search(r"GetSpellAbilityId\(\)\s*(?:==|!=)\s*'(\w{4})'", body)
        gm = re.search(r'IsUnitInGroup\(\s*\w+\s*,\s*(\w+)\s*\)', body)
        if not (sm and gm and re.search(r'\bKillUnit\(', body) and gm.group(1) in G): continue
        base, mods = abil_base.get(sm.group(1), (sm.group(1), {}))
        o = ORDERS.get(base)
        if base == 'ANcl' and 'Ncl6' in mods:
            tt = int(float(list(mods.get('Ncl2', {0: 0}).values())[0] or 0))
            o = (list(mods['Ncl6'].values())[0], {1: 'target', 2: 'point', 3: 'point'}.get(tt, 'imm'))
        rm = re.search(r'GroupEnumUnitsInRange\([^,]+,[^,]+,[^,]+,\s*([\d.]+)', body)
        A['instkill'].append(dict(abil=sm.group(1), base=base, group=gm.group(1), fn=name, order=o[0] if o else None, otype=o[1] if o else None,
                                  r=float(rm.group(1)) if rm else None))
    # counter obstacles: a hook that counts hits on an element of a unit array near the cast point (D2(x, y, GetUnitX(gWall[i]) ...)
    # and kills it at a threshold (gWallB[i] >= 3 -> WallBreak -> KillUnit) -> cast the real ability N times at EACH element
    for name, tk, body, *_ in F:
        sm = re.search(r"GetSpellAbilityId\(\)\s*(?:==|!=)\s*'(\w{4})'", body)
        if not sm or name.startswith('TT_'): continue
        am = re.search(r'GetUnitX\(\s*(g\w+)\[\s*\w+\s*\]\s*\)', body)
        if not am: continue
        full = body + ''.join(FB.get(c, '') for c in set(re.findall(r'\b(\w+)\s*\(', body)) if c in FB)
        cm = re.search(r'set\s+(\w+)\[(\w+)\]\s*=\s*\1\[\2\]\s*\+\s*1\b', body)
        th = re.search(r'\b%s\[\w+\]\s*>=\s*(\d+)' % re.escape(cm.group(1)), body) if cm else None
        if not ('KillUnit(' in full): continue
        arr = am.group(1); idx = sorted(set(int(k) for k in re.findall(r'set\s+%s\[(\d+)\]\s*=' % re.escape(arr), J)))
        if not idx: continue
        base, mods = abil_base.get(sm.group(1), (sm.group(1), {}))
        o = ORDERS.get(base)
        if base == 'ANcl' and 'Ncl6' in mods:
            tt = int(float(list(mods.get('Ncl2', {0: 0}).values())[0] or 0))
            o = (list(mods['Ncl6'].values())[0], {1: 'target', 2: 'point', 3: 'point'}.get(tt, 'imm'))
        A['instkill'].append(dict(abil=sm.group(1), base=base, array=arr, idx=idx, group=arr, fn=name, order=o[0] if o else None, otype=o[1] if o else None,
                                  r=None, n=int(th.group(1)) if th else 1))
    A['mission_bugs'] = []
    for tv in sorted(set(re.findall(r'TimerStart\(\s*(\w+)\s*,[^,\n]+,\s*true\s*,', J))):
        if re.search(r'\bResumeTimer\(\s*%s\s*\)' % re.escape(tv), J):
            A['mission_bugs'].append('ResumeTimer on periodic timer %s: WC3 makes it one-shot, the tick stops after the first pause/resume (use TimerStart again)' % tv)
    # probe-bound proximity targets inside a periodic TimerStart callback can be multiplexed (hero placed per target per tick)
    for t in A['targets']:
        if t['kind'] == 'prox' and t['guards'] and not t['hold'] and not t.get('effect') and re.search(r'TimerStart\([^\n]*,\s*true\s*,\s*function\s+%s\)' % re.escape(t['fn']), J):
            t['mux'] = True
    # region / unit-in-range events
    for m in re.finditer(r'TriggerRegisterEnterRectSimple\(\s*\w+\s*,\s*(\w+)\s*\)', J):
        A['targets'].append(dict(kind='region', x='GetRectCenterX(%s)' % m.group(1), y='GetRectCenterY(%s)' % m.group(1), r=0, guards=[], pre=[], hold=False, acc=[], zone=True, name='region %s' % m.group(1)))
    for m in re.finditer(r'TriggerRegisterUnitInRange\(\s*\w+\s*,\s*(\w+)\s*,', J):
        if m.group(1) in G:
            A['targets'].append(dict(kind='inrange', x='GetUnitX(%s)' % m.group(1), y='GetUnitY(%s)' % m.group(1), r=0, guards=[], pre=[], hold=False, acc=[], zone=True, name='in range of %s' % m.group(1)))
    # death handlers
    for m in re.finditer(r'(\w+)\s*,\s*EVENT_PLAYER_UNIT_DEATH\s*\)\s*\n\s*call TriggerAddAction\(\s*\1\s*,\s*function\s+(\w+)\)', J):
        body = FB.get(m.group(2), '')
        for c in re.finditer(r'^\s*(?:if|elseif)\s+(\w+)\s*==\s*(\w+)\b(.*?)\s+then\s*$', body, re.M):
            g = c.group(2)
            if g not in G or G[g][0] != 'unit' or G[g][1]: continue
            blk = block_body(body, c.start())
            # a death is a defeat only if its block really reaches CustomDefeatBJ (directly or through a wrapper);
            # the probe hero is no longer assumed to be a defeat (revivable heroes: killing it never ended the run)
            r_vic = reaches(blk, 'CustomVictoryBJ', FB)
            r_def = reaches(blk, 'CustomDefeatBJ', FB)
            _else_def = False
            if r_vic and not r_def:
                _em = re.search(r'^\s*else\s*$', body[c.end():], re.M)
                if _em:
                    _eb = block_body(body, c.end() + _em.start())
                    if reaches(_eb, 'CustomDefeatBJ', FB):
                        _else_def = True
            if r_vic and r_def:
                A['notes'].append('death of %s can reach BOTH victory and defeat (conditional target): NOT blindly killed in main run' % g)
                A['untestable'].append('conditional victory/defeat target %s in %s' % (g, m.group(2)))
                continue
            elif r_vic and _else_def:
                A['notes'].append('death handler %s for %s has an else-branch reaching CustomDefeatBJ (verify preconditions)' % (m.group(2), g))
                k = 'victory'
            elif r_vic:
                k = 'victory'
            elif r_def:
                k = 'defeat'
            else:
                k = 'mechanic'
            if k == 'mechanic' and g == A['probe']:
                A['notes'].append('death of the probe %s is no defeat (no CustomDefeatBJ in its block): not killed by the test' % g); continue
            A['deaths'].append(dict(unit=g, kind=k, fn=m.group(2), name='death of %s (%s)' % (g, k)))
        # type-count defeats, e.g. "GetOwningPlayer(u) == gP and GetUnitTypeId(u) == 'o000' and ... CountPlayerType(...) == 0"
        for c in re.finditer(r"^\s*(?:if|elseif)\s+(.*GetUnitTypeId\(\s*\w+\s*\)\s*==\s*'(\w{4})'.*?)\s+then\s*$", body, re.M):
            blk = block_body(body, c.start())
            if not reaches(blk, 'CustomDefeatBJ', FB): continue
            ow = re.search(r'GetOwningPlayer\(\s*\w+\s*\)\s*==\s*(\w+(?:\(\d+\))?)', c.group(1))
            A['deaths'].append(dict(unit=None, utype=c.group(2), owner=ow.group(1) if ow else 'Player(0)', kind='defeat', fn=m.group(2),
                                    name="death of every '%s' of %s (defeat)" % (c.group(2), ow.group(1) if ow else 'Player(0)')))
        # the Blizzard base-mission defeat - every building of the player destroyed (block tests
        # IsUnitType(u, UNIT_TYPE_STRUCTURE) and reaches CustomDefeatBJ, e.g. through a short timer + GetPlayerStructureCount)
        for c in re.finditer(r"^\s*(?:if|elseif)\s+(.*IsUnitType\(\s*\w+\s*,\s*UNIT_TYPE_STRUCTURE\s*\).*?)\s+then\s*$", body, re.M):
            blk = block_body(body, c.start())
            if not reaches(blk, 'CustomDefeatBJ', FB): continue
            ow = re.search(r'GetOwningPlayer\(\s*\w+\s*\)\s*==\s*(\w+(?:\(\d+\))?)', c.group(1))
            A['deaths'].append(dict(unit=None, utype='STRUCT', owner=ow.group(1) if ow else 'Player(0)', kind='defeat', fn=m.group(2),
                                    name='death of every building of %s (defeat)' % (ow.group(1) if ow else 'Player(0)')))
    seen = set(); A['deaths'] = [d for d in A['deaths'] if not ((d['unit'] or d.get('utype')) in seen or seen.add(d['unit'] or d.get('utype')))]
    # guard response (objective structures): units with an own DAMAGED/ATTACKED trigger that orders guards to attack
    A['guardobj'] = []
    # only a handler that really ORDERS units (directly or through its callees) is a guard response; a damage
    # modifier (BlzSetEventDamage, e.g. a boss shell) is not, and testing it as a guard response gives a false FAIL
    A['guardobj_skipped'] = []
    for m in re.finditer(r'TriggerRegisterUnitEvent\(\s*(\w+)\s*,\s*(\w+)\s*,\s*EVENT_UNIT_(?:DAMAGED|ATTACKED)\s*\)', J):
        tv, ob = m.group(1), m.group(2)
        if not (ob in G and G[ob][0] == 'unit' and not G[ob][1]) or ob in A['guardobj']: continue
        hm = re.search(r'TriggerAdd(?:Action|Condition)\(\s*%s\s*,\s*(?:Condition\()?\s*function\s+(\w+)' % re.escape(tv), J[m.end():m.end() + 600])
        if hm and not orders_units(hm.group(1), FB):
            A['guardobj_skipped'].append('%s (handler %s orders no unit: not a guard response)' % (ob, hm.group(1)))
            A['notes'].append('guard response not tested for ' + A['guardobj_skipped'][-1]); continue
        A['guardobj'].append(ob)
    for key, what in UNTESTABLE.items():
        for m in re.finditer(r'\b%s\b' % key, J):
            fn = next((f[0] for f in F if f[3] <= m.start() < f[4]), '?')
            if fn == '?' or fn.startswith(('Story', 'TT_', 'Cine')): continue
            A['untestable'].append('%s in %s' % (what, fn))
    A['untestable'] = sorted(set(A['untestable']))
    A['timers'] = sorted(set(re.findall(r'TimerStart\([^;\n]*function\s+(\w+)\)', J)))
    # Identify timers started only inside unreachable (dead library) functions to avoid noisy WATCHes
    _roots = {f[0] for f in F if f[0] in ('main', 'config', 'InitGlobals', 'InitCustomTriggers', 'RunInitializationTriggers') or f[0].startswith('InitTrig_')}
    _roots |= set(re.findall(r'TriggerAdd(?:Action|Condition)\([^,]+,\s*(?:Condition\()?\s*function\s+(\w+)', J))
    _reach = set(); _stk = list(_roots)
    while _stk:
        _fn = _stk.pop()
        if _fn in _reach or _fn not in FB: continue
        _reach.add(_fn)
        for _c in re.findall(r'\bcall\s+(\w+)\s*\(', FB[_fn]) + re.findall(r'ExecuteFunc\(\s*"(\w+)"', FB[_fn]):
            if _c in FB and _c not in _reach: _stk.append(_c)
        for _cb in re.findall(r'TimerStart\([^\n;]*?function\s+(\w+)\s*\)', FB[_fn]):
            if _cb in FB and _cb not in _reach: _stk.append(_cb)
    _live_timers = set()
    for _fn in _reach:
        _live_timers |= set(re.findall(r'TimerStart\([^\n;]*?function\s+(\w+)\s*\)', FB[_fn]))
    A['dead_timers'] = sorted(t for t in A['timers'] if t not in _live_timers)
    A['cleanup_timers'] = conditional_cleanup_timers(J)
    A['campaign_ai'] = bool(re.search(r'\bStartCampaignAI\s*\(', J))
    A['spawn_code'] = bool(re.search(r'CreateUnit\(\s*Player\(PLAYER_NEUTRAL_AGGRESSIVE\)', ''.join(b for n, _, b, *_ in F if n not in ('CreateAll', 'CreateAllUnits'))))
    return A

# ---- conditional cleanup timers (#126): distinguish never started, pending, overdue and expired ----
_CL_REMOVE = re.compile(
    r'\b(?:RemoveUnit|RemoveUnitBJ|DestroyEffect|DestroyEffectBJ|DestroyFogModifier|FogModifierStop|'
    r'RemoveItem|RemoveItemBJ|DestroyLightning|DestroyTextTag|RemoveDestructable|DestroyImage|DestroyUbersplat|'
    r'DestroyTimerDialog|DestroyMultiboard|DestroyLeaderboard|RemoveSaved\w+|FlushChildHashtable)\s*\(')
_CL_CREATE = re.compile(
    r'\b(?:CreateUnit\w*|CreateNUnits\w*|ReplaceUnit\w*|CreateItem\w*|AddSpecialEffect\w*|'
    r'CustomVictoryBJ|CustomDefeatBJ|EndGame|RemovePlayer)\s*\(')
_CL_ROOTS = {'main', 'config', 'InitGlobals', 'InitCustomTriggers', 'RunInitializationTriggers', 'CreateAllUnits', 'CreateAllDestructables', 'CreateAllItems'}


def _cl_guards(lines):
    """For every line: True when an enclosing branch or an earlier conditional return can skip it."""
    out, stack = [], []
    escaped = False
    for s in lines:
        if re.match(r'^if\b', s):
            out.append(escaped or any(f == 'if' for f in stack))
            cond = re.sub(r'^if\s+|\s+then$', '', s).strip()
            stack.append('none' if cond == 'true' else 'if')
        elif re.match(r'^elseif\b', s) or s == 'else':
            if stack and stack[-1] != 'loop':
                stack[-1] = 'if'
            out.append(True)
        elif s == 'endif':
            if stack and stack[-1] != 'loop':
                stack.pop()
            out.append(escaped or 'if' in stack)
        elif s == 'loop':
            out.append(escaped or 'if' in stack)
            stack.append('loop')
        elif s == 'endloop':
            if stack and stack[-1] == 'loop':
                stack.pop()
            out.append(escaped or 'if' in stack)
        else:
            branch = 'if' in stack
            out.append(escaped or branch)
            if re.match(r'^return\b', s) and branch:
                escaped = True
    return out


def conditional_cleanup_timers(J):
    """One-shot cleanup callbacks that are started only under a gameplay event or a runtime condition.

    Every start site and every incoming path must be conditional. A callback with any unconditional or unknown
    start keeps the ordinary never-fired WATCH."""
    from collections import defaultdict
    F = funcs(J.replace('\r\n', '\n'))
    L = {f[0]: [_pz_code(l) for l in f[2].split('\n')] for f in F}
    B = {n: '\n'.join(ls) for n, ls in L.items()}
    guard_cache = {}

    def guarded(n, idx):
        if n not in guard_cache:
            guard_cache[n] = _cl_guards(L[n])
        return guard_cache[n][idx]

    calls = defaultdict(list)
    starts = defaultdict(list)
    refs = defaultdict(list)
    events = defaultdict(list)
    bound = defaultdict(list)
    manual = defaultdict(list)

    trigger_calls = re.compile(r'\b(\w*TriggerRegister\w*|Register\w*|TriggerAddAction|TriggerAddCondition|TriggerExecute|TriggerExecuteWait|ConditionalTriggerExecute|TriggerEvaluate)\s*\(')
    for n, ls in L.items():
        for idx, s in enumerate(ls):
            if not s:
                continue
            no_str = re.sub(r'"(?:\\.|[^"\\])*"', '""', s)
            for c in re.findall(r'\b([A-Za-z_]\w*)\s*\(', no_str):
                if c in L:
                    calls[c].append((n, idx))
            for c in re.findall(r'\bExecuteFunc\s*\(\s*"(\w+)"', s):
                if c in L:
                    calls[c].append((n, idx))
            for m in re.finditer(r'\bTimerStart\s*\(', no_str):
                inner, _e = call_args(s, m.end() - 1)
                a = args(inner) if inner is not None else []
                if len(a) == 4:
                    cb = re.fullmatch(r'function\s+(\w+)', a[3])
                    if cb:
                        supported = bool(re.search(r'TimerStart\([^\n]*?function\s+%s\)' % re.escape(cb.group(1)), s))
                        starts[cb.group(1)].append((n, idx, a[2], supported))
            for ref in re.findall(r'\bfunction\s+(\w+)', no_str):
                refs[ref].append((n, idx))
            for m in trigger_calls.finditer(no_str):
                name = m.group(1)
                inner, _e = call_args(s, m.end() - 1)
                a = args(inner) if inner is not None else []
                if not a:
                    continue
                tv = a[0]
                if name in ('TriggerAddAction', 'TriggerAddCondition'):
                    h = re.search(r'\bfunction\s+(\w+)', inner)
                    if h:
                        bound[h.group(1)].append((tv, n, idx))
                elif name in ('TriggerExecute', 'TriggerExecuteWait', 'ConditionalTriggerExecute', 'TriggerEvaluate'):
                    manual[tv].append((n, idx))
                else:
                    events[tv].append(s)

    def is_cleanup(n):
        b = B[n]
        if _CL_REMOVE.search(b):
            return True
        for c in set(re.findall(r'\bcall\s+(\w+)\s*\(', b)):
            if c in B and _CL_REMOVE.search(B[c]) and not _CL_CREATE.search(B[c]):
                return True
        return False

    memo = {}

    def entry_conditional(n, active):
        """True only when every way of invoking n is conditional."""
        if n in _CL_ROOTS or n.startswith('InitTrig_') or n in active:
            return False
        if n in memo:
            return memo[n]
        act = active | {n}
        results = [site_conditional(c, i, act) for c, i in calls.get(n, [])]
        for tv, _reg, _idx in bound.get(n, []):
            ev = events.get(tv, [])
            man = manual.get(tv, [])
            if not ev and not man:
                results.append(False)
            for e in ev:
                # Map initialization, plain startup timers and cinematic-end events are not optional gameplay events.
                results.append(not re.search(r'EVENT_GAME_|MAP_INITIAL|EVENT_PLAYER_END_CINEMATIC|TriggerRegisterTimer', e))
            results += [site_conditional(c, i, act) for c, i in man]
        results += [site_conditional(c, i, act) for c, i, _p, _s in starts.get(n, [])]
        known_refs = {(c, i) for c, i, _p, _s in starts.get(n, [])} | {(c, i) for _tv, c, i in bound.get(n, [])}
        if any(ref not in known_refs for ref in refs.get(n, [])):
            results.append(False)
        res = bool(results) and all(results)
        memo[n] = res
        return res

    def site_conditional(n, idx, active):
        return guarded(n, idx) or entry_conditional(n, active)

    result = []
    for cb, sites in starts.items():
        if cb not in L or cb.startswith('TT_') or not is_cleanup(cb) or _CL_CREATE.search(B[cb]):
            continue
        if any(p != 'false' or not supported or n == cb for n, _i, p, supported in sites):
            continue
        if any(_CL_CREATE.search(B[c]) for c in re.findall(r'\bcall\s+(\w+)\s*\(', B[cb]) if c in B):
            continue
        site_refs = {(n, i) for n, i, _p, _s in sites}
        # The callback must only be used as this timer's callback, otherwise its starts cannot all be counted.
        if any(r not in site_refs for r in refs.get(cb, [])):
            continue
        if all(site_conditional(n, i, frozenset()) for n, i, _p, _s in sites):
            result.append(cb)
    return sorted(result)


CLEANUP_JASS = r'''// ---- conditional_cleanup_timers (WC3-CONDITIONAL-CLEANUP-TIMERS) ----
function TT_CleanFinish takes timer t returns nothing
    local integer h
    local integer i
    local integer slot
    if gTTCleanH == null or t == null then
        return
    endif
    set h = GetHandleId(t)
    set i = LoadInteger(gTTCleanH, h, 0)
    if i > 0 then
        set slot = LoadInteger(gTTCleanH, h, 1)
        set gTTCleanPending[i - 1] = gTTCleanPending[i - 1] - 1
        call FlushChildHashtable(gTTCleanH, h)
        set gTTCleanT[slot] = null
        set gTTCleanFree[gTTCleanFreeN] = slot
        set gTTCleanFreeN = gTTCleanFreeN + 1
    endif
endfunction
function TT_CleanCancel takes timer t returns nothing
    local integer i = 0
    if gTTCleanH != null and t != null then
        set i = LoadInteger(gTTCleanH, GetHandleId(t), 0)
        if i > 0 then
            set gTTCleanCancelled[i - 1] = gTTCleanCancelled[i - 1] + 1
            call TT_CleanFinish(t)
        endif
    endif
endfunction
function TT_DestroyTimer takes timer t returns nothing
    call TT_CleanCancel(t)
    call DestroyTimer(t)
endfunction
function TT_DestroyTimerBJ takes timer t returns nothing
    call TT_CleanCancel(t)
    call DestroyTimer(t)
endfunction
function TT_CleanStart takes integer i, timer t, real d, boolean p returns nothing
    local integer slot
    if not gTTCleanup[i] or p then
        return
    endif
    if gTTCleanH == null then
        set gTTCleanH = InitHashtable()
    endif
    set gTTCleanStarted[i] = gTTCleanStarted[i] + 1
    set gTTCleanPending[i] = gTTCleanPending[i] + 1
    if t == null then
        set gTTCleanLost = gTTCleanLost + 1
        return
    endif
    if gTTCleanFreeN > 0 then
        set gTTCleanFreeN = gTTCleanFreeN - 1
        set slot = gTTCleanFree[gTTCleanFreeN]
    elseif gTTCleanN < 8190 then
        set slot = gTTCleanN
        set gTTCleanN = gTTCleanN + 1
    else
        set gTTCleanLost = gTTCleanLost + 1
        return
    endif
    set gTTCleanT[slot] = t
    call SaveInteger(gTTCleanH, GetHandleId(t), 0, i + 1)
    call SaveInteger(gTTCleanH, GetHandleId(t), 1, slot)
    call SaveReal(gTTCleanH, GetHandleId(t), 2, TimerGetElapsed(gTTClock) + RMaxBJ(0.0, d * TT_TSCALE))
    call SaveReal(gTTCleanH, GetHandleId(t), 3, -1.0)
endfunction
function TT_CleanPause takes timer t, boolean pause returns nothing
    local integer h
    local real now
    local real since
    if gTTCleanH == null or t == null then
        return
    endif
    set h = GetHandleId(t)
    if LoadInteger(gTTCleanH, h, 0) == 0 then
        return
    endif
    set now = TimerGetElapsed(gTTClock)
    set since = LoadReal(gTTCleanH, h, 3)
    if pause then
        if since < 0.0 then
            call SaveReal(gTTCleanH, h, 3, now)
        endif
    elseif since >= 0.0 then
        call SaveReal(gTTCleanH, h, 2, LoadReal(gTTCleanH, h, 2) + now - since)
        call SaveReal(gTTCleanH, h, 3, -1.0)
    endif
endfunction
function TT_CleanFired takes integer i returns nothing
    local timer t
    if gTTCleanup[i] and gTTCleanH != null then
        set t = GetExpiredTimer()
        if t != null then
            if LoadInteger(gTTCleanH, GetHandleId(t), 0) == i + 1 then
                set gTTCleanExpired[i] = gTTCleanExpired[i] + 1
                call TT_CleanFinish(t)
            endif
        endif
        set t = null
    endif
endfunction
'''

WR_LIB = r"""
// worker_return: a worker of the player harvests the nearest gold mine and must bring gold home (real return trip,
// <= 9 s); the player's gold must rise. Fails loudly with the hall's return abilities (Argd/Argl/Arlm) otherwise.
function TT_IsWorker takes unit u returns boolean
    // Derived from stock abilitydata.slk (gold-harvest codes Ahar/Aaha/Awha); excludes lumber-only Ahrl (army Ghouls).
    return TT_UnitAlive(u) and (GetUnitAbilityLevel(u, 'ANha') > 0 or GetUnitAbilityLevel(u, 'Aaha') > 0 or GetUnitAbilityLevel(u, 'Ahar') > 0 or GetUnitAbilityLevel(u, 'Awh2') > 0 or GetUnitAbilityLevel(u, 'Awha') > 0)
endfunction
function TT_IsPlayerMineWorker takes unit u returns boolean
    return TT_UnitAlive(u) and (GetUnitAbilityLevel(u, 'Aaha') > 0 or GetUnitAbilityLevel(u, 'Awha') > 0 or GetUnitAbilityLevel(u, 'Awh2') > 0)
endfunction
function TT_IsGoldMine takes unit u returns boolean
    return TT_UnitAlive(u) and (GetResourceAmount(u) > 0 or GetUnitAbilityLevel(u, 'Abgm') > 0 or GetUnitAbilityLevel(u, 'Aegm') > 0 or GetUnitAbilityLevel(u, 'Agld') > 0)
endfunction
function TT_HallInfo takes unit w returns string
    local group g = CreateGroup()
    local unit u
    local string s = ""
    call GroupEnumUnitsOfPlayer(g, GetOwningPlayer(w), null)
    loop
        set u = FirstOfGroup(g)
        exitwhen u == null
        call GroupRemoveUnit(g, u)
        if IsUnitType(u, UNIT_TYPE_STRUCTURE) and TT_UnitAlive(u) and StringLength(s) < 160 then
            if GetUnitAbilityLevel(u, 'Argd') + GetUnitAbilityLevel(u, 'Argl') + GetUnitAbilityLevel(u, 'Arlm') > 0 then
                set s = s + GetUnitName(u) + " accepts; "
            endif
        endif
    endloop
    call DestroyGroup(g)
    set g = null
    if s == "" then
        set s = "NO building of the player has a return ability (Argd/Argl/Arlm)"
    endif
    return s
endfunction
function TT_WorkerReturn takes nothing returns nothing
    local group g = CreateGroup()
    local unit u
    local unit w = null
    local unit mine = null
    local real best = 99999.0
    local real d
    local integer g0
    local real t = 0.0
    call GroupEnumUnitsOfPlayer(g, gTTOwner, null)
    loop
        set u = FirstOfGroup(g)
        exitwhen u == null
        call GroupRemoveUnit(g, u)
        if w == null and TT_IsWorker(u) then
            set w = u
        endif
    endloop
    if w == null then
        call DestroyGroup(g)
        set g = null
        call TT_Log("worker return: the player owns no worker at test time (step skipped)")
        return
    endif
    // Search player-owned Haunted/Entangled mines (ugol/egol) first for Acolyte/Wisp workers, plus Neutral Passive mines (ngol).
    call GroupEnumUnitsOfPlayer(g, gTTOwner, null)
    loop
        set u = FirstOfGroup(g)
        exitwhen u == null
        call GroupRemoveUnit(g, u)
        if TT_IsGoldMine(u) then
            set d = SquareRoot((GetUnitX(u) - GetUnitX(w)) * (GetUnitX(u) - GetUnitX(w)) + (GetUnitY(u) - GetUnitY(w)) * (GetUnitY(u) - GetUnitY(w)))
            if d < best then
                set best = d
                set mine = u
            endif
        endif
    endloop
    if mine == null or not TT_IsPlayerMineWorker(w) then
        call GroupEnumUnitsOfPlayer(g, Player(PLAYER_NEUTRAL_PASSIVE), null)
        loop
            set u = FirstOfGroup(g)
            exitwhen u == null
            call GroupRemoveUnit(g, u)
            if TT_IsGoldMine(u) then
                set d = SquareRoot((GetUnitX(u) - GetUnitX(w)) * (GetUnitX(u) - GetUnitX(w)) + (GetUnitY(u) - GetUnitY(w)) * (GetUnitY(u) - GetUnitY(w)))
                if d < best then
                    set best = d
                    set mine = u
                endif
            endif
        endloop
    endif
    call DestroyGroup(g)
    set g = null
    call TT_Stage("worker return", 10.0)
    if mine == null then
        call TT_Res(2, "worker return :: no gold mine with gold on the map")
        return
    endif
    call SetUnitInvulnerable(w, true)
    set g0 = GetPlayerState(gTTOwner, PLAYER_STATE_GOLD_GATHERED)
    call IssueTargetOrder(w, "harvest", mine)
    loop
        exitwhen GetPlayerState(gTTOwner, PLAYER_STATE_GOLD_GATHERED) > g0 or t >= 9.0
        call TriggerSleepAction(0.25)
        set t = t + 0.25
    endloop
    call SetUnitInvulnerable(w, false)
    if GetPlayerState(gTTOwner, PLAYER_STATE_GOLD_GATHERED) > g0 then
        call TT_Res(1, "worker return :: " + GetUnitName(w) + " brought " + I2S(GetPlayerState(gTTOwner, PLAYER_STATE_GOLD_GATHERED) - g0) + " gold home after " + R2SW(t, 1, 2) + " s")
        //WA_ASSERT
    else
        call TT_Res(3, "worker return :: " + GetUnitName(w) + " delivered NO gold in 9 s (mine " + I2S(R2I(best)) + " away, order now " + OrderId2String(GetUnitCurrentOrder(w)) + "); " + TT_HallInfo(w))
    endif
    set w = null
    set mine = null
endfunction
"""

HERO_IDS = ['Hamg', 'Hblm', 'Hmkg', 'Hpal', 'Obla', 'Ofar', 'Oshd', 'Otch', 'Edem', 'Ekee', 'Emoo', 'Ewar', 'Udea', 'Udre', 'Ulic', 'Ucrl',
            'Nalc', 'Nbrn', 'Nbst', 'Nfir', 'Nngs', 'Npbm', 'Nplh', 'Ntin']   # stock melee + tavern heroes
HR_LIB = r"""
// hero_revive: kill every hero of the player; exactly ONE dead instance per hero type must exist (a second copy =
// a second Revive button at the altar); then the altar must revive it (real altar order, gold/lumber provided).
// Shortened with SetPlayerHandicapReviveTime (unverified in game), with the full computed wait as fallback;
// the previous revive rate is restored after every hero.
// Skipped (generated as a no-op) when a hero death ends the mission.
function TT_HeroRevive takes nothing returns nothing
    local group g = CreateGroup()
    local group h = CreateGroup()
    local unit u
    local unit v
    local unit alt = null
    local integer n
    local real t
    local integer lvl
    local integer k
    local integer beforeOrder
    local trigger tr
    local real t0
    local real expected
    local real fast
    local real oldRate
    local real limit
    local real dist
    local real started
    local real active
    local boolean shortened
    local boolean fallback
    local boolean queued
    local boolean accepted
    local boolean alive
    local boolean atAltar
    local boolean onTime
    local string evidence
    call GroupEnumUnitsOfPlayer(g, gTTOwner, null)
    loop
        set u = FirstOfGroup(g)
        exitwhen u == null
        call GroupRemoveUnit(g, u)
        if IsUnitType(u, UNIT_TYPE_HERO) and TT_UnitAlive(u) then
            call GroupAddUnit(h, u)
        endif
        if IsUnitType(u, UNIT_TYPE_STRUCTURE) and TT_UnitAlive(u) and TT_IsReviveAltar(u) then
            set alt = u
        endif
    endloop
    if FirstOfGroup(h) == null then
        call TT_Res(2, "hero revive :: the player owns no living hero at check time")
    endif
    loop
        set u = FirstOfGroup(h)
        exitwhen u == null
        call GroupRemoveUnit(h, u)
        set lvl = GetHeroLevel(u)
        if alt == null or not TT_UnitAlive(alt) or GetOwningPlayer(alt) != gTTOwner then
            set alt = null
            call GroupEnumUnitsOfPlayer(g, gTTOwner, null)
            loop
                set v = FirstOfGroup(g)
                exitwhen v == null
                call GroupRemoveUnit(g, v)
                if IsUnitType(v, UNIT_TYPE_STRUCTURE) and TT_UnitAlive(v) and TT_IsReviveAltar(v) then
                    set alt = v
                endif
            endloop
            set v = null
        endif
        call KillUnit(u)
        call TriggerSleepAction(0.5)
        set n = 0
        call GroupEnumUnitsOfPlayer(g, gTTOwner, null)
        loop
            set v = FirstOfGroup(g)
            exitwhen v == null
            call GroupRemoveUnit(g, v)
            if GetUnitTypeId(v) == GetUnitTypeId(u) and not TT_UnitAlive(v) then
                set n = n + 1
            endif
        endloop
        if n == 1 then
            call TT_Res(1, "hero revive :: " + GetUnitName(u) + " dead exactly once")
        else
            call TT_Res(3, "hero revive :: " + I2S(n) + " dead instances of " + GetUnitName(u) + " (each one is a Revive button: hero created twice?)")
        endif
        if alt != null then
            call TT_HeroTrainLock(alt)
        endif
        if alt == null then
            call TT_Res(2, "hero revive :: no altar: the player owns no living altar (no building with Arev or urev); hero " + GetUnitName(u) + " level " + I2S(lvl) + ", alive=" + TT_B2S(TT_UnitAlive(u)) + " - revived by script")
        elseif TT_UnitAlive(u) then
            call TT_Res(2, "hero revive :: script revive: " + GetUnitName(u) + " (level " + I2S(lvl) + ") was alive again before the altar " + GetUnitName(alt) + " received a revive order; alive=true, distance to altar " + R2SW(TT_ReviveDistance(u, alt), 1, 0))
        else
            call SetPlayerState(gTTOwner, PLAYER_STATE_RESOURCE_GOLD, GetPlayerState(gTTOwner, PLAYER_STATE_RESOURCE_GOLD) + 5000)
            call SetPlayerState(gTTOwner, PLAYER_STATE_RESOURCE_LUMBER, GetPlayerState(gTTOwner, PLAYER_STATE_RESOURCE_LUMBER) + 5000)
            call TT_Stage("hero revive", TT_STEPMAX)
            set expected = TT_ReviveExpected(GetUnitTypeId(u), lvl)
            set oldRate = GetPlayerHandicapReviveTime(gTTOwner)
            if oldRate > 0.0 then
                set expected = expected * oldRate
            endif
            set fast = expected
            set shortened = false
            set fallback = false
            set beforeOrder = GetUnitCurrentOrder(alt)
            set queued = beforeOrder != 0
            set tr = CreateTrigger()
            set k = GetHandleId(tr)
            call SaveUnitHandle(gTTH, k, 1240, u)
            call SaveReal(gTTH, k, 1242, -1.0)
            call SaveReal(gTTH, k, 1243, -1.0)
            call TriggerAddAction(tr, function TT_ReviveEvent)
            call TriggerRegisterUnitEvent(tr, alt, EVENT_UNIT_HERO_REVIVE_START)
            call TriggerRegisterUnitEvent(tr, alt, EVENT_UNIT_HERO_REVIVE_CANCEL)
            call TriggerRegisterUnitEvent(tr, alt, EVENT_UNIT_HERO_REVIVE_FINISH)
            // SetPlayerHandicapReviveTime is unverified in game: the full computed wait below stays as the fallback
            if expected > 4.0 and oldRate > 0.0 then
                call SetPlayerHandicapReviveTime(gTTOwner, oldRate * 3.0 / expected)
                set fast = 3.0
                set shortened = true
                set limit = fast + 2.0
            else
                set limit = expected + 3.0
            endif
            set t0 = TimerGetElapsed(gTTClock)
            call SaveReal(gTTH, k, 1241, t0)
            set accepted = IssueImmediateOrderById(alt, GetUnitTypeId(u))
            set t = 0.0
            loop
                set gTTLastT = TimerGetElapsed(gTTClock)
                exitwhen TT_UnitAlive(u) or t >= limit or gTTStalled
                call TriggerSleepAction(0.25)
                set t = TimerGetElapsed(gTTClock) - t0
            endloop
            if LoadReal(gTTH, k, 1242) > 1.0 then
                set queued = true
            endif
            if not TT_UnitAlive(u) and not gTTStalled and (shortened or queued) then
                if shortened then
                    set fallback = true
                    call TT_Log("hero revive :: " + GetUnitName(u) + " not alive after the shortened wait of " + R2SW(t, 1, 2) + " s; waiting for the full computed revive time " + R2SW(expected, 1, 2) + " s plus margin")
                endif
                set limit = expected + 3.0
                if queued then
                    set limit = expected + 3.0 + RMaxBJ(expected, LoadReal(gTTH, k, 1242))
                endif
                loop
                    set gTTLastT = TimerGetElapsed(gTTClock)
                    exitwhen TT_UnitAlive(u) or t >= limit or gTTStalled
                    call TriggerSleepAction(0.25)
                    set t = TimerGetElapsed(gTTClock) - t0
                    if not queued and LoadReal(gTTH, k, 1242) > 1.0 then
                        set queued = true
                        set limit = expected + 3.0 + RMaxBJ(expected, LoadReal(gTTH, k, 1242))
                    endif
                endloop
            endif
            if shortened then
                call SetPlayerHandicapReviveTime(gTTOwner, oldRate)
            endif
            set alive = TT_UnitAlive(u)
            set dist = TT_ReviveDistance(u, alt)
            if alive and LoadReal(gTTH, k, 1243) >= 0.0 then
                set dist = LoadReal(gTTH, k, 1243)
            endif
            set atAltar = alive and dist <= TT_ReviveRadius(GetUnitTypeId(alt))
            set started = LoadReal(gTTH, k, 1242)
            if started > 1.0 then
                set queued = true
            endif
            set active = 0.0
            if queued and started > 0.0 then
                set active = started
            endif
            set onTime = false
            if alive then
                if t - active >= fast - RMaxBJ(2.0, fast * 0.25) and t - active <= fast + 3.0 then
                    set onTime = true
                endif
                if fallback and t - active >= expected - RMaxBJ(2.0, expected * 0.25) and t - active <= expected + 3.0 then
                    set onTime = true
                endif
            endif
            set evidence = " [hero alive=" + TT_B2S(alive) + ", at altar=" + TT_B2S(atAltar) + ", at expected time=" + TT_B2S(onTime)
            set evidence = evidence + "; level " + I2S(lvl) + ", build time " + R2SW(TT_ReviveBuildTime(GetUnitTypeId(u)), 1, 1) + " s"
            set evidence = evidence + "; elapsed " + R2SW(t, 1, 2) + " s, expected " + R2SW(expected, 1, 2) + " s normal"
            if shortened then
                set evidence = evidence + " / " + R2SW(fast, 1, 2) + " s shortened"
            endif
            set evidence = evidence + "; distance to altar " + R2SW(dist, 1, 0) + "; altar type " + TT_ReviveId(GetUnitTypeId(alt))
            set evidence = evidence + ", order accepted=" + TT_B2S(accepted) + ", altar order before=" + TT_ReviveOrder(beforeOrder)
            set evidence = evidence + ", altar order now=" + TT_ReviveOrder(GetUnitCurrentOrder(alt))
            set evidence = evidence + ", revive started=" + TT_B2S(started >= 0.0) + ", start delay " + R2SW(started, 1, 2) + " s"
            set evidence = evidence + ", queued=" + TT_B2S(queued) + ", cancelled=" + TT_B2S(LoadBoolean(gTTH, k, 1244))
            set evidence = evidence + ", finish event=" + TT_B2S(LoadReal(gTTH, k, 1243) >= 0.0) + ", data=" + TT_ReviveDataSource(GetUnitTypeId(u)) + "]"
            if alive and atAltar and onTime then
                call TT_Res(1, "hero revive :: " + GetUnitName(alt) + " revived " + GetUnitName(u) + " after " + R2SW(t, 1, 2) + " s" + evidence)
            elseif alive and not atAltar then
                call TT_Res(2, "hero revive :: not at the altar: " + GetUnitName(u) + " is alive but not at " + GetUnitName(alt) + " (script revive or mission trigger moved it?)" + evidence)
            elseif alive then
                call TT_Res(2, "hero revive :: unexpected revive time: " + GetUnitName(u) + " is alive at " + GetUnitName(alt) + " but not at the expected time (script revive or custom timing?)" + evidence)
            elseif not TT_UnitAlive(alt) then
                call TT_Res(3, "hero revive :: altar destroyed: " + GetUnitName(alt) + " died before reviving " + GetUnitName(u) + evidence)
            elseif LoadBoolean(gTTH, k, 1244) then
                call TT_Res(3, "hero revive :: revive cancelled: " + GetUnitName(alt) + " cancelled the revive of " + GetUnitName(u) + evidence)
            elseif not accepted then
                call TT_Res(3, "hero revive :: order rejected: " + GetUnitName(alt) + " rejected the revive order for " + GetUnitName(u) + evidence)
            elseif queued and started < 0.0 then
                call TT_Res(3, "hero revive :: altar busy: " + GetUnitName(alt) + " did not start reviving " + GetUnitName(u) + " within " + R2SW(t, 1, 2) + " s (queued behind another order)" + evidence)
            elseif IsUnitPaused(alt) then
                call TT_Res(3, "hero revive :: altar paused: " + GetUnitName(alt) + " did not revive " + GetUnitName(u) + evidence)
            else
                call TT_Res(3, "hero revive :: timeout: " + GetUnitName(alt) + " did not revive " + GetUnitName(u) + " within " + R2SW(t, 1, 2) + " s" + evidence)
            endif
            call DestroyTrigger(tr)
            call FlushChildHashtable(gTTH, k)
            set tr = null
            call TT_Stage("hero revive", TT_STEPMAX)
        endif
        if not TT_UnitAlive(u) then
            call ReviveHero(u, GetUnitX(u), GetUnitY(u), false)
        endif
    endloop
    call DestroyGroup(g)
    call DestroyGroup(h)
    set g = null
    set h = null
    set alt = null
endfunction
"""

LIB = r'''
// ===== MISSION TRIGGER TEST LIBRARY (tools/wc3/mission_testmap) =====
function TT_UnitAlive takes unit u returns boolean
    return u != null and GetWidgetLife(u) > 0.405 and not IsUnitType(u, UNIT_TYPE_DEAD)
endfunction
function TT_B2S takes boolean b returns string
    if b then
        return "true"
    endif
    return "false"
endfunction
// spoiler protection covers the minimap with the WC3 'unknown map' question mark (black backdrop below as fallback)
function TT_MiniCover takes boolean on returns nothing
    local framehandle mm = BlzGetOriginFrame(ORIGIN_FRAME_MINIMAP, 0)
    local boolean cover = on and not gTTCine
    if gTTMiniBlack == null then
        set gTTMiniBlack = BlzCreateFrameByType("BACKDROP", "TTMiniBlack", BlzGetOriginFrame(ORIGIN_FRAME_GAME_UI, 0), "", 0)
        call BlzFrameSetAllPoints(gTTMiniBlack, mm)
        call BlzFrameSetTexture(gTTMiniBlack, "Textures\\Black32.blp", 0, true)
        call BlzFrameSetLevel(gTTMiniBlack, 9)
        set gTTMiniQ = BlzCreateFrameByType("BACKDROP", "TTMiniQ", BlzGetOriginFrame(ORIGIN_FRAME_GAME_UI, 0), "", 0)
        call BlzFrameSetAllPoints(gTTMiniQ, mm)
        call BlzFrameSetTexture(gTTMiniQ, "UI\\Widgets\\Glues\\Minimap-Unknown.blp", 0, true)
        call BlzFrameSetLevel(gTTMiniQ, 10)
    endif
    // spoiler_cover_cinematic (#130): the cover is visible only when requested and no cinematic is open.
    // While a scene is open and protection is active, the minimap itself stays hidden too.
    set cover = on and not gTTCine
    call BlzFrameSetVisible(mm, not cover and not (on and gTTCine))
    call BlzFrameSetVisible(gTTMiniBlack, cover)
    call BlzFrameSetVisible(gTTMiniQ, cover)
    set mm = null
endfunction
// bring the screen back from any scene: cinematic mode off, transmission gone, fade reset, camera + control back.
// Used after ESC (if the scene thread does not end it itself), when a scene budget runs out, and after an intercepted
// victory/defeat (the real map would end there, so its outro never leaves cinematic mode / stays faded to black).
function TT_SceneRecover takes string why returns nothing
    call Preload("TT -- scene recover: " + why)
    call EndCinematicScene()
    call CinematicModeBJ(false, GetPlayersAll())
    call CinematicFadeBJ(bj_CINEFADETYPE_FADEIN, 0.0, "ReplaceableTextures\\CameraMasks\\Black_mask.blp", 0, 0, 0, 0)
    call AbortCinematicFadeBJ()
    if not gTTSpoiler then
        call DisplayCineFilter(false)
    endif
    call ResetToGameCameraForPlayer(Player(0), 0.0)
    call EnableUserControl(true)
    call ShowInterface(true, 0.0)
    if gTTCine then
        set gTTSceneEnd = gTTSceneEnd + 1
    endif
    set gTTCine = false
    if gTTSpoiler then
        call TT_MiniCover(true)
    endif
endfunction
function TT_SceneRecoverLater takes nothing returns nothing
    call DestroyTimer(GetExpiredTimer())
    if gTTCine or gTTVictory > 0 or gTTDefeat > 0 then
        call TT_SceneRecover("timer")
    endif
endfunction
// ESC always works in test runs (selection lock / EnableUserControl(false) do not block EVENT_PLAYER_END_CINEMATIC).
// The mission's own skip handler (StorySkipped) runs too; if the scene has not ended 2 s later, it is ended here.
function TT_EscSkip takes nothing returns nothing
    set gTTEscN = gTTEscN + 1
    call Preload("TT -- ESC pressed (scene open: " + I2S(IntegerTertiaryOp(gTTCine, 1, 0)) + ")")
    call EndCinematicScene()
    call TimerStart(CreateTimer(), 2.0, false, function TT_SceneRecoverLater)
endfunction
function TT_WaitScenes takes real maxw returns nothing
    local real t = 0.0
    // a scene gets only what is left of the current step's 10 s budget (TT_STEPMAX); after that it is ended visually
    // (the scene thread itself goes on with its scaled sleeps, so its consequences still happen)
    set maxw = RMinBJ(maxw, RMaxBJ(0.0, TT_STEPMAX - (TimerGetElapsed(gTTClock) - gTTTestT0)))
    loop
        exitwhen (not gTTCine and TimerGetElapsed(gTTClock) >= gTTTransEnd) or t >= maxw
        call TriggerSleepAction(0.25)
        set t = t + 0.25
    endloop
    if gTTCine then
        // budget spent -> end the scene so the next test does not wait again (and the screen comes back)
        call TT_SceneRecover("scene budget " + R2SW(maxw, 1, 1) + " s spent")
    endif
endfunction
function TT_Time takes nothing returns string
    local integer s = R2I(TimerGetElapsed(gTTClock))
    local string r = I2S(ModuloInteger(s, 60))
    if StringLength(r) < 2 then
        set r = "0" + r
    endif
    return "[" + I2S(s / 60) + ":" + r + "]"
endfunction
function TT_LogFlushRepeat takes nothing returns nothing
    if gTTPrevLogN > 1 then
        call Preload(TT_Time() + " -- (previous line repeated " + I2S(gTTPrevLogN) + " times total)")
    endif
    set gTTPrevLogN = 0
endfunction
function TT_Log takes string s returns nothing
    // collapse consecutive identical lines so FAILs stay visible (issue #58)
    if s == gTTPrevLog and gTTPrevLogN > 0 then
        set gTTPrevLogN = gTTPrevLogN + 1
        return
    endif
    call TT_LogFlushRepeat()
    set gTTPrevLog = s
    set gTTPrevLogN = 1
    call Preload(TT_Time() + " -- " + s)
    if not gTTSpoiler then
        call DisplayTimedTextToPlayer(Player(0), 0.0, 0.0, 6.0, "|cffffcc00[TT]|r " + s)
    endif
endfunction
function TT_Flush takes nothing returns nothing
    call TT_LogFlushRepeat()
    call PreloadGenEnd(TT_FILE)
endfunction

// prove the results file is really written: a marker line in the log runs SetPlayerName when the file is loaded back
function TT_WriteCheck takes string stage returns boolean
    local player np = Player(PLAYER_NEUTRAL_PASSIVE)
    local string old = GetPlayerName(np)
    local boolean ok
    call Preload("\")\ncall SetPlayerName(Player(" + I2S(PLAYER_NEUTRAL_PASSIVE) + "), \"WRITE_CHECK_OK\")\n//")
    call PreloadGenEnd(TT_FILE)
    call SetPlayerName(np, "WRITE_CHECK_PENDING")
    call Preloader(TT_FILE)
    set ok = GetPlayerName(np) == "WRITE_CHECK_OK"
    call SetPlayerName(np, old)
    if ok then
        set gTTResMsg = "|cff00ff00Results written to:|r|n  CustomMapData\\" + TT_FILE + "|n  (" + stage + ", verified)"
    else
        // Preload always writes the file; only reading it back (Preloader) needs 'Allow Local Files'. So a failed read-back
        // does NOT mean the file is missing. Not-written cannot be told apart from read-back-blocked inside the game.
        // neutral, no warning colour - in-game there is no evidence of a failed write, only a missing read-back
        set gTTResMsg = "Results written to:|n  CustomMapData\\" + TT_FILE + "|n  (" + stage + "; could not verify: enable Allow Local Files)"
    endif
    set np = null
    return ok
endfunction
function TT_StatusLine takes nothing returns string
    local string l = "step " + I2S(gTTStep) + " / " + I2S(TT_STEPS)
    if gTTStep > 0 then
        set l = l + ": " + gTTLastRes
        if not gTTSpoiler then
            set l = l + " - " + gTTLastName
        endif
    endif
    return l + "     OK " + I2S(gTTOk) + "  FAIL " + I2S(gTTFail) + "  WATCH " + I2S(gTTWatch)
endfunction
// no periodic re-print (it spammed the message log). The status line is printed once per result (TT_Res).
// Protected: the screen is black anyway, so one persistent line is kept (cleared and replaced on change).
// Visible: one short line per step, nothing cleared. Results path only at start and end, spoiler hint only at start / on toggle.
function TT_ShowStatus takes nothing returns nothing
    if gTTSpoiler then
        call ClearTextMessages()
        call DisplayTimedTextToPlayer(Player(0), 0.0, 0.0, 3600.0, TT_StatusLine())
    else
        call DisplayTimedTextToPlayer(Player(0), 0.0, 0.0, 8.0, TT_StatusLine())
    endif
endfunction
function TT_ShowHint takes nothing returns nothing
    if gTTFullVis then
        call DisplayTimedTextToPlayer(Player(0), 0.0, 0.0, 10.0, "Everything visible (no spoiler protection in this test).  Esc skips a scene")
    elseif gTTSpoiler then
        call DisplayTimedTextToPlayer(Player(0), 0.0, 0.0, 10.0, "Spoiler protection active.  -spoiler  shows the map and test names")
    else
        call DisplayTimedTextToPlayer(Player(0), 0.0, 0.0, 10.0, "Spoilers visible.  -spoiler  hides them again.  Esc skips a scene")
    endif
endfunction
function TT_ShowFinal takes nothing returns nothing
    call ClearTextMessages()
    call DisplayTimedTextToPlayer(Player(0), 0.0, 0.0, 3600.0, "Trigger test finished: OK " + I2S(gTTOk) + "  FAIL " + I2S(gTTFail) + "  WATCH " + I2S(gTTWatch) + "|n" + gTTResMsg)
endfunction
// ---- stall watchdog. Every test phase announces itself with its own max wait (TT_Stage); every result resets the clock.
// If nothing advances for that wait + TT_STALLGRACE, the run ends: stuck test = FAIL STALLED, the rest = NOT RUN.
function TT_Stage takes string name, real maxw returns nothing
    set gTTTestT0 = TimerGetElapsed(gTTClock)
    set gTTWaitSaid = false
    set gTTCurName = name
    // no single test step waits longer than TT_STEPMAX (10 s): longer phases are fast-forwarded, not waited for
    set gTTLimit = RMinBJ(maxw, TT_STEPMAX) + TT_STALLGRACE
    set gTTLastT = TimerGetElapsed(gTTClock)
endfunction
function TT_EndRun takes nothing returns nothing
    call EndGame(true)
endfunction
function TT_Watchdog takes nothing returns nothing
    local integer i = 0
    local integer n = 0
    local string msg
    if not gTTRun or gTTDone or gTTStalled or gTTLastT < 0.0 then
        return
    endif
    if TimerGetElapsed(gTTClock) - gTTLastT <= gTTLimit then
        return
    endif
    set gTTStalled = true
    set gTTFail = gTTFail + 1
    set gTTStep = gTTStep + 1
    call TT_Log("FAIL STALLED at step " + I2S(gTTStep) + ": " + gTTCurName + " (no test advanced for " + I2S(R2I(TimerGetElapsed(gTTClock) - gTTLastT)) + " s, limit " + I2S(R2I(gTTLimit)) + " s)")
    loop
        exitwhen i >= gTTN
        if gTTState[i] == 0 then
            set n = n + 1
            call TT_Log("NOT RUN " + gTTName[i])
        endif
        set i = i + 1
    endloop
    set gTTNotRun = n + IMaxBJ(0, TT_STEPS - gTTStep - n)
    call TT_Log("SUMMARY OK " + I2S(gTTOk) + " FAIL " + I2S(gTTFail) + " WATCH " + I2S(gTTWatch) + " NOT RUN " + I2S(gTTNotRun) + " -- RUN ABORTED: STALLED at step " + I2S(gTTStep) + ": " + gTTCurName)
    call TT_LogFlushRepeat()
    call TT_WriteCheck("stalled")
    set gTTDone = true
    set msg = "|cffff3030TEST RUN STALLED at step " + I2S(gTTStep) + " / " + I2S(TT_STEPS) + "|r"
    if not gTTSpoiler then
        set msg = msg + ": " + gTTCurName
    endif
    set gTTLastRes = "|cffff3030STALLED|r"
    set gTTLastName = gTTCurName
    call DisplayTimedTextToPlayer(Player(0), 0.0, 0.0, 30.0, msg + "|nOK " + I2S(gTTOk) + "  FAIL " + I2S(gTTFail) + "  WATCH " + I2S(gTTWatch) + "  NOT RUN " + I2S(gTTNotRun) + "|nThe map ends in 20 s. " + gTTResMsg)
    call TimerStart(CreateTimer(), 20.0, false, function TT_EndRun)
endfunction
function TT_Res takes integer res, string s returns nothing
    if gTTStalled then
        return
    endif
    set gTTLastT = TimerGetElapsed(gTTClock)
    // every result carries the time its test took (game seconds since its TT_Stage)
    set gTTDur = " [" + R2SW(gTTLastT - gTTTestT0, 1, 1) + " s]"
    if gTTLastT - gTTTestT0 > TT_TESTCAP then
        set gTTDur = gTTDur + " SLOW (cap " + I2S(R2I(TT_TESTCAP)) + " s)"
    endif
    set gTTTestT0 = gTTLastT
    if res == 1 then
        set gTTOk = gTTOk + 1
        call TT_Log("OK " + s + gTTDur)
    elseif res == 2 then
        set gTTWatch = gTTWatch + 1
        call TT_Log("WATCH " + s + gTTDur)
    else
        set gTTFail = gTTFail + 1
        call TT_Log("FAIL " + s + gTTDur)
    endif
    set gTTStep = gTTStep + 1
    // the per-test result is always shown; the test name only while spoilers are visible
    if res == 1 then
        set gTTLastRes = "|cff00ff00OK|r"
    elseif res == 2 then
        set gTTLastRes = "|cffffcc00WATCH|r"
    else
        set gTTLastRes = "|cffff3030FAIL|r"
    endif
    set gTTLastName = s
    call TT_ShowStatus()
    call TT_Flush()
endfunction
// ---- hooks (mission call sites are rewritten to these) ----
function TT_Sleep takes real d returns nothing
    if gTTInTimer and GetTriggeringTrigger() == null then
        set gTTSleepInTimer = gTTSleepInTimer + 1
        call TT_Log("FAIL TriggerSleepAction inside a timer callback (" + gTTTimerName + ")")
        return
    endif
    if gTTSpoiler then
        call TriggerSleepAction(RMaxBJ(0.0, d * TT_SCALE))
    else
        // spoilers visible: scenes run slow enough to be watched
        call TriggerSleepAction(RMaxBJ(0.0, d * TT_SCALEVIS))
    endif
endfunction
''' + CLEANUP_JASS + r'''
// mission timers run on the test clock (TT_TSCALE); periodic timers keep >= 0.05 s
function TT_TimerStart takes timer t, real d, boolean p, code f returns nothing
    if not gTTCleanInternal then
        call TT_CleanCancel(t)
    endif
    if p then
        // periodic timers are gameplay ticks (oil drain, damage, spawns, progress) - never scaled
        call TimerStart(t, d, p, f)
    else
        call TimerStart(t, RMaxBJ(0.0, d * TT_TSCALE), p, f)
    endif
endfunction
function TT_Victory takes player p, boolean dlg, boolean scores returns nothing
    set gTTVictory = gTTVictory + 1
    if gTTOwner != null and p != gTTOwner and IsPlayerEnemy(p, gTTOwner) then
        set gTTVicLoss = gTTVicLoss + 1
    endif
    // reset watchdog once on first victory so outro/report does not stall-fail at the prior step (issue #58)
    if gTTVictory == 1 and not gTTStalled then
        set gTTLastT = TimerGetElapsed(gTTClock)
        set gTTCurName = "outro / report (after victory)"
        set gTTLimit = RMaxBJ(gTTLimit, TT_SCENEMAX + TT_STALLGRACE)
    endif
    set gTTEvents = gTTEvents + 1
    call TT_Log("event: VICTORY reached (CustomVictoryBJ intercepted, game goes on)")
    call TimerStart(CreateTimer(), 1.0, false, function TT_SceneRecoverLater)
endfunction
function TT_Defeat takes player p, string msg returns nothing
    set gTTDefeat = gTTDefeat + 1
    if gTTOwner != null and p != gTTOwner and IsPlayerEnemy(p, gTTOwner) then
        set gTTDefWin = gTTDefWin + 1
    endif
    if gTTDefeat == 1 and not gTTStalled then
        set gTTLastT = TimerGetElapsed(gTTClock)
        set gTTCurName = "outro / report (after defeat)"
        set gTTLimit = RMaxBJ(gTTLimit, TT_SCENEMAX + TT_STALLGRACE)
    endif
    set gTTEvents = gTTEvents + 1
    call TT_Log("event: DEFEAT reached (CustomDefeatBJ intercepted): " + msg)
    call TimerStart(CreateTimer(), 1.0, false, function TT_SceneRecoverLater)
endfunction
function TT_EndGame takes boolean b returns nothing
    set gTTEnd = gTTEnd + 1
    call TT_Log("event: EndGame intercepted")
endfunction
function TT_RemovePlayer takes player p, playergameresult r returns nothing
    set gTTEnd = gTTEnd + 1
    call TT_Log("event: RemovePlayer intercepted (player " + I2S(GetPlayerId(p)) + ")")
endfunction
function TT_RegQuest takes quest q, string t returns nothing
    if gTTH == null then
        set gTTH = InitHashtable()
    endif
    if not HaveSavedString(gTTH, GetHandleId(q), 0) then
        set gTTQ[gTTQN] = q
        set gTTQN = gTTQN + 1
    endif
    call SaveStr(gTTH, GetHandleId(q), 0, t)
endfunction
function TT_QName takes quest q returns string
    if gTTH != null and HaveSavedString(gTTH, GetHandleId(q), 0) then
        return LoadStr(gTTH, GetHandleId(q), 0)
    endif
    return "(untitled quest)"
endfunction
function TT_QuestSetTitle takes quest q, string t returns nothing
    call QuestSetTitle(q, t)
    call TT_RegQuest(q, t)
    set gTTEvents = gTTEvents + 1
    call TT_Log("event: quest created: " + t)
endfunction
function TT_CreateQuestBJ takes integer qt, string t, string d, string ic returns quest
    local quest q = CreateQuestBJ(qt, t, d, ic)
    call TT_RegQuest(q, t)
    set gTTEvents = gTTEvents + 1
    call TT_Log("event: quest created: " + t)
    return q
endfunction
function TT_QuestSetDiscovered takes quest q, boolean b returns nothing
    call QuestSetDiscovered(q, b)
    set gTTEvents = gTTEvents + 1
    call TT_Log("event: quest discovered=" + TT_B2S(b) + ": " + TT_QName(q))
endfunction
// quest contradiction: a quest that was failed and later completed (or completed, then failed)
function TT_QuestContra takes quest q, string what returns nothing
    set gTTQContra = gTTQContra + 1
    if gTTQContra == 1 then
        set gTTQContraMsg = TT_QName(q) + " (" + what + ")"
    endif
    call TT_Log("QUEST CONTRADICTION: " + TT_QName(q) + " " + what)
endfunction
function TT_QuestSetCompleted takes quest q, boolean b returns nothing
    call QuestSetCompleted(q, b)
    if b and IsQuestFailed(q) then
        call TT_QuestContra(q, "completed after it had failed")
    endif
    set gTTEvents = gTTEvents + 1
    call TT_Log("event: quest completed=" + TT_B2S(b) + ": " + TT_QName(q))
endfunction
function TT_QuestSetFailed takes quest q, boolean b returns nothing
    if b and IsQuestCompleted(q) then
        call TT_QuestContra(q, "failed after it was completed")
    endif
    call QuestSetFailed(q, b)
    set gTTEvents = gTTEvents + 1
    call TT_Log("event: quest failed=" + TT_B2S(b) + ": " + TT_QName(q))
endfunction
function TT_QuestItemSetCompleted takes questitem qi, boolean b returns nothing
    call QuestItemSetCompleted(qi, b)
    set gTTEvents = gTTEvents + 1
    set gTTQItems = gTTQItems + 1
    call TT_Log("event: quest objective completed=" + TT_B2S(b))
endfunction
function TT_CineMode takes boolean b, force f returns nothing
    call CinematicModeBJ(b, f)
    set gTTEvents = gTTEvents + 1
    if b then
        set gTTSceneBegin = gTTSceneBegin + 1
        set gTTCine = true
        call TT_Log("event: scene start #" + I2S(gTTSceneBegin))
    else
        set gTTSceneEnd = gTTSceneEnd + 1
        set gTTCine = false
        call TT_Log("event: scene end #" + I2S(gTTSceneEnd))
    endif
    // spoiler_cover_cinematic (#130): hide the question-mark cover while the scene is open, restore it afterwards
    if gTTSpoiler then
        call TT_MiniCover(true)
    endif
endfunction
function TT_CreateUnit takes player p, integer id, real x, real y, real f returns unit
    set bj_lastCreatedUnit = CreateUnit(p, id, x, y, f)
    if gTTRun and gTTOwner != null and IsPlayerEnemy(p, gTTOwner) then
        call GroupAddUnit(gTTSpawn, bj_lastCreatedUnit)
        set gTTSpawns = gTTSpawns + 1
        if TimerGetElapsed(gTTClock) - gTTLastSpawn > 3.0 then
            set gTTBursts = gTTBursts + 1
        endif
        set gTTLastSpawn = TimerGetElapsed(gTTClock)
    endif
    return bj_lastCreatedUnit
endfunction
function TT_QuestSetDescription takes quest q, string d returns nothing
    call QuestSetDescription(q, d)
    set gTTEvents = gTTEvents + 1
endfunction
function TT_QuestItemSetDescription takes questitem q, string d returns nothing
    call QuestItemSetDescription(q, d)
    set gTTEvents = gTTEvents + 1
endfunction
function TT_PingMinimap takes real x, real y, real d returns nothing
    set gTTEvents = gTTEvents + 1
    call PingMinimap(x, y, d)
endfunction
function TT_PingMinimapEx takes real x, real y, real d, integer r, integer g, integer b, boolean e returns nothing
    set gTTEvents = gTTEvents + 1
    call PingMinimapEx(x, y, d, r, g, b, e)
endfunction
function TT_PingMinimapForForce takes force f, real x, real y, real d returns nothing
    set gTTEvents = gTTEvents + 1
    call PingMinimapForForce(f, x, y, d)
endfunction
function TT_PingMinimapLocForForce takes force f, location l, real d returns nothing
    set gTTEvents = gTTEvents + 1
    call PingMinimapLocForForce(f, l, d)
endfunction
function TT_PingMinimapForPlayer takes player p, real x, real y, real d returns nothing
    set gTTEvents = gTTEvents + 1
    call PingMinimapForPlayer(p, x, y, d)
endfunction
function TT_PingMinimapLocForPlayer takes player p, location l, real d returns nothing
    set gTTEvents = gTTEvents + 1
    call PingMinimapLocForPlayer(p, l, d)
endfunction
function TT_PingMinimapForForceEx takes force f, real x, real y, real d, integer style, real r, real g, real b returns nothing
    set gTTEvents = gTTEvents + 1
    call PingMinimapForForceEx(f, x, y, d, style, r, g, b)
endfunction
function TT_PingMinimapLocForForceEx takes force f, location l, real d, integer style, real r, real g, real b returns nothing
    set gTTEvents = gTTEvents + 1
    call PingMinimapLocForForceEx(f, l, d, style, r, g, b)
endfunction
function TT_NoteDeadSpeaker takes string n returns nothing
    set gTTDeadSpeakers = gTTDeadSpeakers + " " + n
    call TT_Log("death test: speaker unavailable: " + n + "; expecting an observable fallback")
endfunction
function TT_DisplayTimedTextToPlayer takes player p, real x, real y, real d, string s returns nothing
    set gTTEvents = gTTEvents + 1
    if not gTTSpoiler then
        call DisplayTimedTextToPlayer(p, x, y, d, s)
    endif
endfunction
function TT_DisplayTextToPlayer takes player p, real x, real y, string s returns nothing
    set gTTEvents = gTTEvents + 1
    if not gTTSpoiler then
        call DisplayTextToPlayer(p, x, y, s)
    endif
endfunction
function TT_DisplayTimedTextToForce takes force f, real d, string s returns nothing
    set gTTEvents = gTTEvents + 1
    if not gTTSpoiler then
        call DisplayTimedTextToForce(f, d, s)
    endif
endfunction
function TT_DisplayTextToForce takes force f, string s returns nothing
    set gTTEvents = gTTEvents + 1
    if not gTTSpoiler then
        call DisplayTextToForce(f, s)
    endif
endfunction
function TT_QuestMessageBJ takes force f, integer t, string s returns nothing
    set gTTEvents = gTTEvents + 1
    if not gTTSpoiler then
        call QuestMessageBJ(f, t, s)
    endif
endfunction
function TT_Line takes sound s, string who returns nothing
    set gTTEvents = gTTEvents + 1
    set gTTLines = gTTLines + 1
    // dialogue spam: the same voice line again within TT_SPAMWIN seconds (a missing once-flag, a line in a boosted tick)
    if s != null then
        if LoadBoolean(gTTH, GetHandleId(s), 905) and TimerGetElapsed(gTTClock) - LoadReal(gTTH, GetHandleId(s), 906) < 3.0 then
            set gTTSpam = gTTSpam + 1
            if gTTSpam == 1 then
                set gTTSpamMsg = who + " (line " + I2S(gTTLines) + ", " + I2S(GetSoundDuration(s)) + " ms)"
            endif
            call TT_Log("DIALOGUE SPAM: line " + I2S(gTTLines) + " by " + who + " repeats a line from " + R2SW(TimerGetElapsed(gTTClock) - LoadReal(gTTH, GetHandleId(s), 906), 1, 2) + " s ago")
        endif
        call SaveBoolean(gTTH, GetHandleId(s), 905, true)
        call SaveReal(gTTH, GetHandleId(s), 906, TimerGetElapsed(gTTClock))
    endif
    if s == null then
        set gTTUnvoiced = gTTUnvoiced + 1
        call TT_Log("line " + I2S(gTTLines) + " by " + who + ": UNVOICED (null sound)")
    elseif GetSoundDuration(s) <= 0 then
        set gTTSilent = gTTSilent + 1
        call TT_Log("line " + I2S(gTTLines) + " by " + who + ": voice sound has no length (file missing?)")
    else
        set gTTVoiced = gTTVoiced + 1
        call TT_Log("line " + I2S(gTTLines) + " by " + who + ": voiced, " + I2S(GetSoundDuration(s)) + " ms")
    endif
endfunction
function TT_Trans takes force f, unit u, string n, sound s, string m, integer tt, real d, boolean w returns nothing
    local real te = TimerGetElapsed(gTTClock) + RMinBJ(d, TT_STEPMAX)
    if te > gTTTransEnd then
        set gTTTransEnd = te
    endif
    call TT_Line(s, n)
    // spoiler protection: no voice-over for the player (the line is only checked and logged); revealing plays later lines
    if not gTTSpoiler then
        call TransmissionFromUnitWithNameBJ(f, u, n, s, m, tt, d, false)
    endif
endfunction
// ---- sounds: muted while spoiler protection is active (voice-overs, dialogue and story sounds of the mission)
function TT_StartSound takes sound s returns nothing
    if s != null and gTTSpoiler then
        set gTTMuted = gTTMuted + 1
    elseif s != null then
        call StartSound(s)
    endif
endfunction
function TT_PlaySoundBJ takes sound s returns nothing
    set bj_lastPlayedSound = s
    call TT_StartSound(s)
endfunction
function TT_PlaySoundOnUnitBJ takes sound s, real vol, unit u returns nothing
    if gTTSpoiler then
        set gTTMuted = gTTMuted + 1
    else
        call PlaySoundOnUnitBJ(s, vol, u)
    endif
endfunction
function TT_PlaySoundAtPointBJ takes sound s, real vol, location l, real z returns nothing
    if gTTSpoiler then
        set gTTMuted = gTTMuted + 1
    else
        call PlaySoundAtPointBJ(s, vol, l, z)
    endif
endfunction
function TT_PlayDialogueFromSpeakerEx takes force f, unit u, integer uid, sound s, integer tt, real d, boolean w returns boolean
    if gTTSpoiler then
        set gTTMuted = gTTMuted + 1
        return true
    endif
    return PlayDialogueFromSpeakerEx(f, u, uid, s, tt, d, w)
endfunction
function TT_PlayDialogueFromSpeakerTypeEx takes force f, player p, integer uid, location l, sound s, integer tt, real d, boolean w returns boolean
    if gTTSpoiler then
        set gTTMuted = gTTMuted + 1
        return true
    endif
    return PlayDialogueFromSpeakerTypeEx(f, p, uid, l, s, tt, d, w)
endfunction
function TT_TransW takes force f, unit u, string n, sound s, string m, integer tt, real d, boolean w returns nothing
    call TT_Trans(f, u, n, s, m, tt, d, w)
    if w then
        call TT_Sleep(d)
    endif
endfunction
function TT_TransType takes force f, player p, integer uid, string n, location l, sound s, string m, integer tt, real d, boolean w returns nothing
    local real te = TimerGetElapsed(gTTClock) + RMinBJ(d, TT_STEPMAX)
    if te > gTTTransEnd then
        set gTTTransEnd = te
    endif
    call TT_Line(s, n)
    if not gTTSpoiler then
        call TransmissionFromUnitTypeWithNameBJ(f, p, uid, n, l, s, m, tt, d, false)
    endif
endfunction
function TT_TransTypeW takes force f, player p, integer uid, string n, location l, sound s, string m, integer tt, real d, boolean w returns nothing
    call TT_TransType(f, p, uid, n, l, s, m, tt, d, w)
    if w then
        call TT_Sleep(d)
    endif
endfunction
// periodic timers remember their callback id, so a ResumeTimer on them can be detected and repaired
function TT_TimerStartI takes integer i, timer t, real d, boolean p, code f returns nothing
    if gTTCleanH != null and t != null then
        if gTTCleanup[i] and not p and LoadInteger(gTTCleanH, GetHandleId(t), 0) == i + 1 then
            // restarting the same cleanup timer reschedules its pending cleanup
            set gTTCleanRestarted[i] = gTTCleanRestarted[i] + 1
            call TT_CleanFinish(t)
        endif
    endif
    call SaveInteger(gTTH, GetHandleId(t), 901, i + 1)
    call SaveBoolean(gTTH, GetHandleId(t), 902, p)
    call SaveReal(gTTH, GetHandleId(t), 903, d)
    call SaveBoolean(gTTH, GetHandleId(t), 905, false)
    call TT_TimerStart(t, d, p, f)
    call TT_CleanStart(i, t, d, p)
    if not p and not LoadBoolean(gTTH, GetHandleId(t), 904) and gTTFTN < 8000 then
        call SaveBoolean(gTTH, GetHandleId(t), 904, true)
        set gTTFT[gTTFTN] = t
        set gTTFTN = gTTFTN + 1
    endif
endfunction
// fast_forward (no test step waits longer than TT_STEPMAX): every running one-shot mission timer with more than 0.2 s left
// is expired now (restarted with 0.01 s and its own wrapped callback, so GetExpiredTimer() still works in the callback)
function TT_PauseTimer takes timer t returns nothing
    call TT_CleanPause(t, true)
    call SaveBoolean(gTTH, GetHandleId(t), 905, true)
    call PauseTimer(t)
endfunction
// TT_GENERATED_DEFEAT_TIMER_MODE
function TT_FastForward takes nothing returns nothing
    local integer k = 0
    local integer lim = gTTFTN
    local timer t
    local integer i
    local integer mode
    local boolean keep
    if gTTCine then
        // never during a scene: scene helpers (cinematic locks, fades) run on timers of their own
        return
    endif
    // Snapshot lim before iterating so timers registered by callbacks in this pass do NOT cascade immediately.
    loop
        exitwhen k >= lim
        set t = gTTFT[k]
        if t != null then
            set i = LoadInteger(gTTH, GetHandleId(t), 901)
            if i > 0 and not LoadBoolean(gTTH, GetHandleId(t), 902) and not LoadBoolean(gTTH, GetHandleId(t), 905) and TimerGetRemaining(t) > 0.2 then
                set keep = false
                // main run before victory: a long defeat deadline is one the player must beat, so leave it running
                if gTTVariant == 0 and gTTVictory == 0 and not (TT_PROBE_WAIT and gTTDefWin > 0) then
                    set mode = TT_DefeatTimerMode(i - 1)
                    if mode == 2 or (mode == 1 and LoadReal(gTTH, GetHandleId(t), 903) > TT_STEPMAX) then
                        set keep = true
                    endif
                endif
                if not keep then
                    set gTTRT = t
                    set gTTFF = gTTFF + 1
                    // forget the slot: a later TimerStart of the same timer registers it again (no stale handle is expired)
                    call SaveBoolean(gTTH, GetHandleId(t), 904, false)
                    set gTTFT[k] = null
                    // the test harness only advances the same timer: keep tracking its pending cleanup
                    set gTTCleanInternal = true
                    call ExecuteFunc("TT_Expire_" + I2S(i - 1))
                    set gTTCleanInternal = false
                endif
            endif
        endif
        set k = k + 1
    endloop
    set t = null
endfunction
// WC3 bug: PauseTimer + ResumeTimer on a periodic timer makes it one-shot (fires once more, then stops for good).
// This is a MISSION bug (the gameplay tick dies). The test reports it once per timer and restarts the timer periodically
// (what the fixed mission would do: TimerStart again), so the remaining tests stay meaningful.
function TT_ResumeTimer takes timer t returns nothing
    local integer h = GetHandleId(t)
    local integer i = LoadInteger(gTTH, h, 901)
    call TT_CleanPause(t, false)
    call SaveBoolean(gTTH, h, 905, false)
    if i > 0 and LoadBoolean(gTTH, h, 902) then
        if not LoadBoolean(gTTH, h, 904) then
            call SaveBoolean(gTTH, h, 904, true)
            call TT_Res(3, "MISSION BUG: ResumeTimer on periodic timer " + gTTTName[i - 1] + " - WC3 turns it one-shot, the tick stops after one more run (fix in mission: TimerStart again instead of ResumeTimer). Test restarts it to continue")
        endif
        set gTTRT = t
        set gTTRP = LoadReal(gTTH, h, 903)
        call ExecuteFunc("TT_Restart_" + I2S(i - 1))
        set gTTRT = null
    else
        call ResumeTimer(t)
    endif
endfunction
function TT_TimerFired takes integer i, string n returns nothing
    call TT_CleanFired(i)
    if not gTTFired[i] then
        set gTTFired[i] = true
        call TT_Log("event: timer callback " + n + " fired")
    endif
endfunction
function TT_CleanReport takes integer i, string extra, boolean missing returns nothing
    local integer k = 0
    local integer waiting = 0
    local integer overdue = 0
    local integer paused = 0
    local timer t
    local integer h
    local real now = TimerGetElapsed(gTTClock)
    local string msg
    if gTTCleanH != null then
        loop
            exitwhen k >= gTTCleanN
            set t = gTTCleanT[k]
            if t != null then
                set h = GetHandleId(t)
                if LoadInteger(gTTCleanH, h, 0) == i + 1 then
                    if LoadReal(gTTCleanH, h, 3) >= 0.0 then
                        set paused = paused + 1
                    elseif now > LoadReal(gTTCleanH, h, 2) + 0.5 then
                        set overdue = overdue + 1
                    else
                        set waiting = waiting + 1
                    endif
                endif
            endif
            set k = k + 1
        endloop
    endif
    set t = null
    set msg = "conditional cleanup " + gTTTName[i] + ": " + I2S(gTTCleanStarted[i]) + " started, " + I2S(gTTCleanExpired[i]) + " expired, " + I2S(gTTCleanPending[i]) + " pending, " + I2S(gTTCleanRestarted[i]) + " restarted, " + I2S(gTTCleanCancelled[i]) + " cancelled before expiry" + extra
    if missing then
        call TT_Res(3, msg + " - registered deaths occurred without a matching cleanup start")
    elseif gTTCleanLost > 0 then
        call TT_Res(3, msg + " - cleanup timer tracking lost " + I2S(gTTCleanLost) + " timer(s)")
    elseif overdue + paused > 0 then
        call TT_Res(3, msg + " - started cleanup never expired: " + I2S(overdue) + " overdue, " + I2S(paused) + " paused")
    elseif gTTCleanPending[i] > waiting then
        call TT_Res(3, msg + " - started cleanup cannot be accounted for")
    elseif waiting > 0 then
        call TT_Res(2, msg + " - started but not yet expired")
    elseif gTTCleanCancelled[i] > 0 then
        call TT_Res(2, msg + " - a started cleanup was stopped before it expired")
    elseif gTTCleanStarted[i] == 0 then
        call TT_Log("info: " + msg + " - never started, no cleanup was needed in this run")
    else
        call TT_Res(1, msg + " - all started cleanups expired")
    endif
endfunction
'''

DRIVER = r'''
// ---- spoiler screen ----
function TT_KeepProbe takes nothing returns nothing
    if gTTVariant == 0 and gTTProbe != null and TT_UnitAlive(gTTProbe) then
        call SetUnitState(gTTProbe, UNIT_STATE_LIFE, GetUnitState(gTTProbe, UNIT_STATE_MAX_LIFE))
        call SetUnitState(gTTProbe, UNIT_STATE_MANA, GetUnitState(gTTProbe, UNIT_STATE_MAX_LIFE))
    endif
endfunction
function TT_NoControl takes nothing returns nothing
    // observer_inspect (issue #53): while spoiler protection hides the screen, keep selection off so stray clicks do nothing;
    // when the map is visible (fullvis or revealed with -spoiler), allow clicking/selecting units to inspect stats/abilities/buffs and
    // do NOT clear the observer's selection every 0.03 s. No EnableUserControl(false): it can block chat input (-spoiler).
    // No blanket order blocker: JASS cannot tell player orders from script orders (scenes, gate casts).
    if gTTSpoiler then
        call EnableSelect(false, false)
        call EnableDragSelect(false, false)
        call EnablePreSelect(false, false)
        call ClearSelectionForPlayer(Player(0))
        set gTTSelOn = false
    elseif not gTTSelOn and not gTTCine then
        call EnableSelect(true, true)
        call EnableDragSelect(true, true)
        call EnablePreSelect(true, true)
        set gTTSelOn = true
    endif
endfunction
function TT_Black takes nothing returns nothing
    call TT_KeepProbe()
    call TT_NoControl()
    if gTTSpoiler then
        call SetCineFilterTexture("ReplaceableTextures\\CameraMasks\\White_mask.blp")
        call SetCineFilterBlendMode(BLEND_MODE_BLEND)
        call SetCineFilterTexMapFlags(TEXMAP_FLAG_NONE)
        call SetCineFilterStartUV(0, 0, 1, 1)
        call SetCineFilterEndUV(0, 0, 1, 1)
        call SetCineFilterStartColor(0, 0, 0, 255)
        call SetCineFilterEndColor(0, 0, 0, 255)
        call SetCineFilterDuration(0.0)
        call DisplayCineFilter(true)
    endif
endfunction
function TT_Counter takes nothing returns nothing
    // keeps the multiboard and the minimap hidden while protected (scenes may re-show them); prints nothing
    if gTTSpoiler then
        call MultiboardSuppressDisplay(true)
        // spoiler_cover_cinematic (#130): never re-apply the cover while a cinematic is open
        if not gTTCine then
            call TT_MiniCover(true)
        endif
    endif
endfunction
function TT_Chat takes nothing returns nothing
    local string s = StringCase(GetEventPlayerChatString(), false)
    // Exact `-spoiler` only, as a toggle: protected (default) -> visible -> protected. Argument forms do not match.
    if s == "-spoiler" then
      if gTTSpoiler then
        set gTTSpoiler = false
        call DisplayCineFilter(false)
        call FogEnable(false)
        call FogMaskEnable(false)
        if gTTReveal == null then
            set gTTReveal = CreateFogModifierRect(Player(0), FOG_OF_WAR_VISIBLE, GetPlayableMapRect(), true, false)
        endif
        call FogModifierStart(gTTReveal)
        call MultiboardSuppressDisplay(false)
        call TT_MiniCover(false)
        call EnableSelect(true, true)
        call EnableDragSelect(true, true)
        call EnablePreSelect(true, true)
        set gTTSelOn = true
        call ClearTextMessages()
        call TT_ShowHint()
        call TT_Log("spoilers visible (-spoiler; clicking units to inspect is enabled - do not issue orders; -spoiler again re-hides)")
      else
        call TT_Log("spoiler protection active again (-spoiler)")
        set gTTSpoiler = true
        call FogEnable(true)
        call FogMaskEnable(true)
        if gTTReveal != null then
            call FogModifierStop(gTTReveal)
            call DestroyFogModifier(gTTReveal)
            set gTTReveal = null
        endif
        set gTTSelOn = false
        call TT_NoControl()
        call TT_MiniCover(true)
        call ClearTextMessages()
        call TT_ShowHint()
        call TT_ShowStatus()
      endif
    endif
endfunction
// ---- helpers ----
function TT_KillSpawnEnum takes nothing returns nothing
    if TT_UnitAlive(GetEnumUnit()) then
        call KillUnit(GetEnumUnit())
    else
        call GroupRemoveUnit(gTTSpawn, GetEnumUnit())
    endif
endfunction
function TT_KillSpawns takes nothing returns nothing
    call ForGroup(gTTSpawn, function TT_KillSpawnEnum)
endfunction
function TT_Move takes unit u, real x, real y returns nothing
    call SetUnitX(u, x)
    call SetUnitY(u, y)
    call IssueImmediateOrder(u, "stop")
endfunction
// victory_gate_wait: before the victory kills, wait (mission timers sped up by TT_TSCALE, spawns killed, scenes waited) until the mission
// itself makes every victory unit vulnerable/unpaused (e.g. a boss released only after a ritual timer). Killing a gated unit at once skips
// that phase (a ritual timer callback never fired). Not released within TT_GATEMAX = WATCH and the kills go on.
function TT_GateWait takes nothing returns nothing
    local real t = 0.0
    if TT_VictoryGated() == "" then
        call TT_Log("victory units: none gated (invulnerable/paused)")
        return
    endif
    call TT_Stage("gated victory unit(s) " + TT_VictoryGated() + " (waiting for the mission to release them)", TT_GATEMAX + TT_SCENEMAX)
    call TT_Log("victory unit(s) gated (invulnerable/paused): " + TT_VictoryGated() + " - waiting for the mission's own release (max " + R2SW(TT_GATEMAX, 1, 0) + " s)")
    if not gTTSpoiler then
        call DisplayTimedTextToPlayer(Player(0), 0.0, 0.0, 6.0, "|cff99ccffTesting:|r the victory unit is still protected - waiting for the mission to release it")
    endif
    set gTTBoost = TT_HOLDBOOST
    loop
        exitwhen t >= TT_GATEMAX or gTTVictory > 0 or gTTDefeat > 0
        call TriggerSleepAction(0.5)
        set t = t + 0.5
        call TT_FastForward()
        call TT_KeepProbe()
        call TT_KillSpawns()
        if gTTCine then
            call TT_WaitScenes(TT_SCENEMAX)
        endif
        exitwhen not gTTCine and TT_VictoryGated() == ""
    endloop
    set gTTBoost = 0
    call TT_WaitScenes(TT_SCENEMAX)
    call TT_KillSpawns()
    if gTTDefeat > 0 then
        call TT_Res(3, "gated victory phase :: defeat while waiting for the mission to release the victory unit")
    elseif TT_VictoryGated() != "" then
        if TT_HASDRIVE then
            call TT_Res(3, "gated victory phase :: " + TT_VictoryGated() + " still invulnerable/paused after the stage drive and " + I2S(R2I(t)) + " s fast-forward - the mission never releases it")
        else
            call TT_Res(2, "gated victory phase :: " + TT_VictoryGated() + " still invulnerable/paused after " + I2S(R2I(t)) + " s fast-forward - phase not covered (no stage drive file), killing anyway")
        endif
    else
        call TT_Res(1, "gated victory phase :: victory unit released by the mission after " + I2S(R2I(t)) + " s")
    endif
endfunction
function TT_FindCaster takes integer ab returns unit
    local group g = CreateGroup()
    local unit u
    local unit r = null
    call GroupEnumUnitsOfPlayer(g, gTTOwner, null)
    loop
        set u = FirstOfGroup(g)
        exitwhen u == null
        call GroupRemoveUnit(g, u)
        if r == null and TT_UnitAlive(u) and GetUnitAbilityLevel(u, ab) > 0 then
            set r = u
        endif
    endloop
    call DestroyGroup(g)
    set g = null
    if r == null and gTTProbe != null then
        call UnitAddAbility(gTTProbe, ab)
        set r = gTTProbe
        call TT_Log("note: no unit owns the gate ability yet; the probe gets it for the test")
    endif
    return r
endfunction
// visit target i; returns true when its guard flipped (or it reacted)
// spoilers visible: say once what is tested, how long at most, and look at it
function TT_Announce takes integer i, real maxw returns nothing
    if gTTSpoiler then
        return
    endif
    call DisplayTimedTextToPlayer(Player(0), 0.0, 0.0, RMaxBJ(4.0, maxw + 2.0), "|cff99ccffTesting:|r " + gTTDesc[i] + "  (max " + R2SW(maxw, 1, 1) + " s)")
    if not gTTCine then
        call PanCameraToTimedForPlayer(Player(0), gTTX[i], gTTY[i], 0.0)
    endif
endfunction
function TT_SayWait takes string what returns nothing
    if gTTSpoiler or gTTWaitSaid then
        return
    endif
    set gTTWaitSaid = true
    call DisplayTimedTextToPlayer(Player(0), 0.0, 0.0, 5.0, "|cffffcc00waiting for|r " + what)
endfunction
function TT_Visit takes integer i, real maxw returns boolean
    local real t = 0.0
    local real sw = 0.0
    local real t0
    local integer ev = gTTEvents
    local unit c
    call TT_Stage(gTTName[i], maxw + TT_SCENEMAX)
    call TT_Announce(i, maxw)
    if gTTKind[i] == 2 then
        set c = TT_FindCaster(gTTAb[i])
        call TT_Move(c, gTTX[i], gTTY[i])
        call SetUnitState(c, UNIT_STATE_MANA, GetUnitState(c, UNIT_STATE_MAX_MANA))
        call BlzEndUnitAbilityCooldown(c, gTTAb[i])
        if gTTOType[i] == 1 then
            call IssueImmediateOrder(c, gTTOrder[i])
        elseif gTTOType[i] == 2 then
            call IssuePointOrder(c, gTTOrder[i], gTTX[i], gTTY[i])
        else
            call IssueTargetOrder(c, gTTOrder[i], c)
        endif
        set c = null
    else
        call TT_Move(gTTProbe, gTTX[i], gTTY[i])
        call TT_EffReset(i)
    endif
    loop
        call TriggerSleepAction(0.1)
        set t = t + 0.1
        call TT_KeepProbe()
        if gTTCine and sw < TT_SCENEMAX then
            call TT_SayWait("the scene to end (Esc skips)")
            // one scene budget per visit (was: up to 90 s per 0.1 s tick -> endless when a scene never ends)
            set t0 = TimerGetElapsed(gTTClock)
            call TT_WaitScenes(TT_SCENEMAX - sw)
            set sw = sw + TimerGetElapsed(gTTClock) - t0
            if gTTCine and sw >= TT_SCENEMAX then
                call TT_Log("WATCH scene still open after " + I2S(R2I(TT_SCENEMAX)) + " s at " + gTTName[i] + " (scene start/end " + I2S(gTTSceneBegin) + "/" + I2S(gTTSceneEnd) + ")")
            endif
        endif
        if gTTHasGuard[i] and TT_Guard(i) then
            return true
        endif
        exitwhen t >= maxw
    endloop
    if not gTTHasGuard[i] then
        return gTTEvents > ev
    endif
    return false
endfunction
// independent ability gates (own guard flag, no precondition) run in parallel, one cloned caster per gate;
// each result is attributed by its own guard flag, so counters stay exact. Gates that do not flip go to the sequential passes.
function TT_GateBatch takes nothing returns nothing
    local integer i = 0
    local integer n = 0
    local real t = 0.0
    local unit c
    local unit array cl
    loop
        exitwhen i >= gTTN
        if gTTKind[i] == 2 and gTTState[i] == 0 and gTTHasGuard[i] and gTTPre[i] == "" and gTTOType[i] > 0 then
            set c = TT_FindCaster(gTTAb[i])
            set cl[i] = CreateUnit(gTTOwner, GetUnitTypeId(c), gTTX[i], gTTY[i], 270.0)
            if GetUnitAbilityLevel(cl[i], gTTAb[i]) == 0 then
                call UnitAddAbility(cl[i], gTTAb[i])
            endif
            call SetUnitAbilityLevel(cl[i], gTTAb[i], IMaxBJ(1, GetUnitAbilityLevel(c, gTTAb[i])))
            call SetUnitState(cl[i], UNIT_STATE_MANA, GetUnitState(cl[i], UNIT_STATE_MAX_MANA))
            call SetUnitInvulnerable(cl[i], true)
            if gTTOType[i] == 1 then
                call IssueImmediateOrder(cl[i], gTTOrder[i])
            elseif gTTOType[i] == 2 then
                call IssuePointOrder(cl[i], gTTOrder[i], gTTX[i], gTTY[i])
            else
                call IssueTargetOrder(cl[i], gTTOrder[i], cl[i])
            endif
            set n = n + 1
        endif
        set i = i + 1
    endloop
    if n == 0 then
        return
    endif
    call TT_Log("parallel group: " + I2S(n) + " ability gates at once")
    loop
        call TriggerSleepAction(0.1)
        set t = t + 0.1
        call TT_WaitScenes(TT_SCENEMAX)
        exitwhen t >= TT_W1 + TT_W2
    endloop
    set i = 0
    loop
        exitwhen i >= gTTN
        if cl[i] != null then
            if TT_Guard(i) then
                set gTTState[i] = 1
                call TT_Res(1, gTTName[i] + " (parallel)")
            endif
            call RemoveUnit(cl[i])
            set cl[i] = null
        endif
        set i = i + 1
    endloop
    set c = null
endfunction
// multiplexed probe. Targets measured by the mission's own distance function on the probe hero (e.g. HD on gHero) can not use
// clones, the trigger checks that one unit. Instead the wrapped timer callback is run once per queued target in the same tick with the
// real hero placed on each target (TTcb_*), so all independent targets are checked concurrently. Attribution by each target's own guard.
// Preconditions are re-read every 0.1 s, so dependency chains join as soon as their precondition holds. Leftovers go to the sequential passes.
function TT_MuxBatch takes nothing returns nothing
    local integer i
    local integer n
    local real t = 0.0
    local integer done = 0
    if gTTProbe == null then
        return
    endif
    set gTTMuxOn = true
    loop
        set i = 0
        set n = 0
        loop
            exitwhen i >= gTTN
            if gTTMuxable[i] and gTTState[i] == 0 then
                if TT_Guard(i) then
                    set gTTState[i] = 1
                    set done = done + 1
                    call TT_Res(1, gTTName[i] + " (parallel probe)")
                elseif TT_PreOk(i) then
                    set gTTMux[n] = i
                    set n = n + 1
                endif
            endif
            set i = i + 1
        endloop
        set gTTMuxN = n
        if t == 0.0 and n > 0 then
            call TT_Log("parallel group: " + I2S(n) + " probe targets at once (multiplexed hero)")
        endif
        exitwhen n == 0 or t >= TT_MUXMAX or gTTStalled
        call TriggerSleepAction(0.1)
        set t = t + 0.1
        call TT_WaitScenes(TT_SCENEMAX)
    endloop
    set gTTMuxOn = false
    set gTTMuxN = 0
endfunction
function TT_Report takes nothing returns nothing
    local integer i = 0
    local boolean anyReq = false
    if gTTStalled then
        return
    endif
    call TT_Stage("final report", TT_SCENEMAX + 5.0)
    call TT_WaitScenes(TT_SCENEMAX)
    // quests
    loop
        exitwhen i >= gTTQN
        if IsQuestCompleted(gTTQ[i]) then
            call TT_Res(1, "quest completed: " + TT_QName(gTTQ[i]))
        elseif IsQuestFailed(gTTQ[i]) then
            call TT_Res(2, "quest failed (check it is meant to fail): " + TT_QName(gTTQ[i]))
        elseif IsQuestRequired(gTTQ[i]) and gTTVariant == 0 then
            call TT_Res(3, "required quest not completed by the end of the run: " + TT_QName(gTTQ[i]))
        else
            call TT_Res(2, "quest open at the end (optional or defeat run): " + TT_QName(gTTQ[i]))
        endif
        if not IsQuestDiscovered(gTTQ[i]) then
            call TT_Res(2, "quest never discovered: " + TT_QName(gTTQ[i]))
        endif
        set i = i + 1
    endloop
    if gTTQN == 0 then
        call TT_Res(3, "no quest was created during the run")
    endif
    // scenes
    if gTTSceneBegin == gTTSceneEnd and not gTTCine then
        call TT_Res(1, "scenes: " + I2S(gTTSceneBegin) + " started, all ended")
    else
        call TT_Res(3, "scenes: " + I2S(gTTSceneBegin) + " started, " + I2S(gTTSceneEnd) + " ended (a scene stays open)")
    endif
    // dialogue spam and quest contradictions (runtime, whole run)
    if gTTSpam == 0 then
        call TT_Res(1, "dialogue spam: no voice line repeated within 3 s")
    else
        call TT_Res(3, "dialogue spam: " + I2S(gTTSpam) + " repeat(s) of a line within 3 s, first: " + gTTSpamMsg)
    endif
    if gTTQContra == 0 then
        call TT_Res(1, "quest states: no quest both failed and completed")
    else
        call TT_Res(3, "quest states: " + I2S(gTTQContra) + " contradiction(s), first: " + gTTQContraMsg)
    endif
    // voiced lines
    if gTTLines == 0 then
        call TT_Res(2, "no dialogue line was played")
    elseif gTTUnvoiced + gTTSilent == 0 then
        call TT_Res(1, "voiced lines: " + I2S(gTTVoiced) + " of " + I2S(gTTLines) + " voiced, all with sound length")
    elseif gTTVoiced == 0 and gTTSilent == 0 then
        // no line has any sound: mission without voice-over (made before the TTS rule) - known, not a regression
        call TT_Res(2, "voiced lines: mission has no voice-over at all (" + I2S(gTTLines) + " lines, pre-TTS mission, known)")
    else
        call TT_Res(3, "voiced lines: " + I2S(gTTUnvoiced) + " unvoiced, " + I2S(gTTSilent) + " without sound length, of " + I2S(gTTLines))
    endif
    // timers: expire one-shot mission timers still running, give their callbacks a moment, then report
    call TT_FastForward()
    call TriggerSleepAction(0.10)
    // timers
    call TT_Log("fast-forward: " + I2S(gTTFF) + " mission timer(s) expired early instead of waited for (no test step waits more than " + I2S(R2I(TT_STEPMAX)) + " s)")
    if gTTSleepInTimer == 0 then
        call TT_Res(1, "no TriggerSleepAction inside timer callbacks at runtime")
    else
        call TT_Res(3, I2S(gTTSleepInTimer) + " TriggerSleepAction call(s) inside timer callbacks")
    endif
    set i = 0
    loop
        exitwhen i >= TT_NTIMERS
        if gTTCleanup[i] then
            call TT_CleanupDispatch(i)
        elseif not gTTFired[i] and gTTUnitCov[i] then
            call TT_Log("info: timer callback " + gTTTName[i] + " not fired in this run - ability effect, covered by the unit test")
        elseif not gTTFired[i] and gTTDeadTimer[i] then
            call TT_Log("info: timer callback " + gTTTName[i] + " not fired - starter appears unreachable (dead library callback)")
        elseif not gTTFired[i] then
            call TT_Res(2, "timer callback never fired: " + gTTTName[i])
        endif
        set i = i + 1
    endloop
    // waves
    if gTTSpawns > 0 then
        call TT_Res(1, "waves/spawns: " + I2S(gTTSpawns) + " hostile units in " + I2S(gTTBursts) + " bursts")
    elseif TT_CAMPAIGNAI then
        call TT_Log("info: no hostile unit spawned during the run; waves come from the campaign AI (StartCampaignAI), which the trigger test does not drive")
    elseif TT_SPAWNCODE then
        call TT_Res(2, "spawn code exists but no hostile unit was spawned during the run")
    endif
    // end functions
    if gTTVariant == 0 then
        if gTTVictory > 0 then
            call TT_Res(1, "victory path reached (" + I2S(gTTVictory) + "x), ending intercepted")
        elseif TT_PROBE_WAIT and gTTDefWin > 0 then
            // team game: the defeat of the enemy team is the victory of the probe player's team
            call TT_Res(1, "victory path reached: enemy team defeated (" + I2S(gTTDefWin) + "x CustomDefeatBJ for an enemy player), ending intercepted")
        else
            call TT_Res(3, "victory path NOT reached")
        endif
        if gTTDefeat > 0 then
            call TT_Res(3, "defeat triggered during the main run (probe was protected)")
        endif
    else
        if gTTDefeat > 0 then
            call TT_Res(1, "defeat path reached (" + I2S(gTTDefeat) + "x), ending intercepted")
        else
            call TT_Res(3, "defeat path NOT reached")
        endif
        if gTTVictory > 0 then
            call TT_Res(3, "victory triggered during the defeat run")
        endif
    endif
    call TT_Log("SUMMARY OK " + I2S(gTTOk) + " FAIL " + I2S(gTTFail) + " WATCH " + I2S(gTTWatch))
    set gTTDone = true
    call TT_WriteCheck("finish")
    call TT_ShowFinal()
endfunction
function TT_TargetPass takes integer pass returns nothing
    local integer i
    // fail fast. One pass in dependency order: a target waits at most TT_FAILFAST once its precondition holds.
    // Precondition false -> deferred; still false after the other targets ran -> WATCH 'not run' at once, no wait.
        set i = 0
        loop
            exitwhen i >= gTTN
            if gTTState[i] == 0 and not gTTHold[i] then
                if not TT_PreOk(i) then
                    if pass == 2 then
                        set gTTState[i] = 2
                        call TT_Stage(gTTName[i], 0.0)
                        call TT_Res(2, gTTName[i] + " :: NOT RUN, precondition " + gTTPre[i] + " is false (skipped, no wait)")
                    endif
                elseif not gTTHasGuard[i] then
                    // zone without guard flag: one visit, a reaction is OK, none is WATCH
                    set gTTState[i] = 2
                    if TT_Visit(i, TT_W1) then
                        call TT_Res(1, gTTName[i] + " :: reaction observed")
                    else
                        call TT_Res(2, gTTName[i] + " :: zone without guard flag, no observable reaction")
                    endif
                elseif TT_Visit(i, TT_FAILFAST) then
                    set gTTState[i] = 1
                    call TT_Res(1, gTTName[i])
                else
                    set gTTState[i] = 2
                    if gTTPre[i] != "" then
                        call TT_Res(3, gTTName[i] + " :: guard not set within " + R2SW(TT_FAILFAST, 1, 1) + " s although precondition " + gTTPre[i] + " is true")
                    else
                        call TT_Res(3, gTTName[i] + " :: guard not set within " + R2SW(TT_FAILFAST, 1, 1) + " s")
                    endif
                endif
            endif
            set i = i + 1
        endloop
endfunction
// stage drive (missions with a staged chain: escorts, timed defenses, scenes that release the boss): a mission-specific JASS
// file (--drive / <map>.ttdrive.j) provides TestStageDrive (fast-forwards ONE stage: kills the groups the stage waits for, moves
// escorted units to their waypoint, ...) and TestStageRead (sets gTTDriveStage, gTTDriveDone). Each step waits at most
// TT_STEPMAX for the stage to advance (mission ticks boosted, one-shot timers expired, spawns killed); stuck = FAIL.
function TT_StageDrive takes nothing returns nothing
    local integer step = 0
    local integer s0
    local real t
    if not TT_HASDRIVE then
        return
    endif
    set gTTDriveOn = true
    loop
        call ExecuteFunc("TestStageRead")
        exitwhen step >= TT_DRIVESTEPS or gTTDriveDone or gTTVictory > 0 or gTTDefeat > 0
        set s0 = gTTDriveStage
        call TT_Stage("stage drive: stage " + I2S(s0), TT_STEPMAX)
        call ExecuteFunc("TestStageDrive")
        set gTTBoost = TT_HOLDBOOST
        set t = 0.0
        loop
            call TriggerSleepAction(0.25)
            set t = t + 0.25
            call TT_FastForward()
            if not gTTCine then
                call TT_KillSpawns()
            endif
            call ExecuteFunc("TestStageRead")
            exitwhen gTTDriveStage != s0 or gTTDriveDone or t >= TT_STEPMAX or gTTVictory > 0 or gTTDefeat > 0
        endloop
        set gTTBoost = 0
        // if victory already fired, TT_Report waits for the outro scene once (issue #58)
        if gTTVictory == 0 then
            call TT_WaitScenes(RMaxBJ(0.0, TT_STEPMAX - t))
        endif
        if gTTDriveStage != s0 or gTTDriveDone or gTTVictory > 0 then
            call TT_Res(1, "stage drive :: stage " + I2S(s0) + " -> " + I2S(gTTDriveStage) + " after " + R2SW(t, 1, 2) + " s")
        else
            call TT_Res(3, "stage drive :: stage " + I2S(s0) + " did not advance within " + R2SW(TT_STEPMAX, 1, 0) + " s (stage chain stuck)")
            exitwhen true
        endif
        if gTTVictory == 0 and gTTDefeat == 0 then
            call TT_TargetPass(1)
        endif
        set step = step + 1
    endloop
    if step >= TT_DRIVESTEPS and not gTTDriveDone and gTTVictory == 0 and gTTDefeat == 0 then
        call TT_Res(3, "stage drive :: BUDGET EXHAUSTED after " + I2S(step) + " steps (TT_DRIVESTEPS=" + I2S(TT_DRIVESTEPS) + ", last stage " + I2S(gTTDriveStage) + "; chain incomplete - increase --drive-steps or advance a full phase per step)")
    endif
    set gTTDriveOn = false
endfunction
function TT_Run takes nothing returns nothing
    local integer i
    local real t
    local real t0
    local integer ev
    call TriggerSleepAction(1.0)
    set gTTProbe = TT_PROBE()
    if gTTProbe == null and TT_PROBE_WAIT then
        // multiplayer custom map: the probe hero may be created later (hero draft / pick); a stage drive may close the draft
        call TT_Log("probe: no player hero yet - waiting for a draft/pick (stage drive first)")
        call TT_StageDrive()
        set t = 0.0
        loop
            exitwhen TT_PROBE() != null or t >= TT_STEPMAX
            call TriggerSleepAction(0.25)
            set t = t + 0.25
        endloop
        set gTTProbe = TT_PROBE()
        if gTTProbe != null then
            call TT_Res(1, "probe: player hero found after " + R2SW(t, 1, 2) + " s (created after the start, e.g. by a draft)")
        endif
    endif
    if gTTProbe == null then
        call TT_Res(3, "no probe hero found (the player's hero)")
        call TT_Report()
        return
    endif
    set gTTOwner = GetOwningPlayer(gTTProbe)
    if gTTVariant == 0 then
        call SetUnitInvulnerable(gTTProbe, true)
    endif
    call TT_Stage("start / opening scene", TT_STEPMAX)
    call TT_Log("intro: waiting for the opening scene")
    set t = 0.0
    loop
        call TriggerSleepAction(0.5)
        set t = t + 0.5
        exitwhen (not gTTCine and t >= 3.0) or t >= TT_STEPMAX
    endloop
    if gTTCine then
        call TT_SceneRecover("opening scene budget " + R2SW(TT_STEPMAX, 1, 0) + " s spent")
    endif
    call TT_Res(1, "start: map did not end at start, opening done after " + I2S(R2I(t)) + " s")
    call TT_InitTargets()
    if gTTVariant == 0 then
        call TT_GuardResponse()
        call TT_WorkerReturn()
        call TT_InstKillAll()
        call TT_HeroReviveStep()
    endif
    if gTTVariant == 1 then
        set t = 0.0
        call TT_Stage("defeat path", TT_STEPMAX)
        loop
            exitwhen gTTDefeat > 0 or t >= TT_STEPMAX
            call TT_KillDefeatUnits()
            call TriggerSleepAction(1.0)
            set t = t + 1.0
        endloop
        call TT_Report()
        return
    endif
    call TT_Stage("parallel ability gates", TT_W1 + TT_W2 + TT_SCENEMAX)
    if not gTTSpoiler then
        call DisplayTimedTextToPlayer(Player(0), 0.0, 0.0, 4.0, "|cff99ccffTesting:|r all ability gates at once (cloned casters)  (max " + R2SW(TT_W1 + TT_W2, 1, 1) + " s)")
    endif
    call TT_GateBatch()
    call TT_Stage("parallel probe targets", TT_MUXMAX + TT_SCENEMAX * 3.0)
    if not gTTSpoiler then
        call DisplayTimedTextToPlayer(Player(0), 0.0, 0.0, 5.0, "|cff99ccffTesting:|r all hero-walk spots at once (hero is moved to each spot every tick)  (max " + R2SW(TT_MUXMAX, 1, 1) + " s)")
    endif
    call TT_MuxBatch()
    call TT_TargetPass(1)
    call TT_KillSpawns()
    call TT_StageDrive()
    call TT_TargetPass(2)
    call TT_KillSpawns()
    call TT_KillMechanicUnits()
    // victory phase: hold zones, then victory kills
    set i = 0
    loop
        exitwhen i >= gTTN or gTTVictory > 0
        if gTTHold[i] and gTTDriveDone then
            // the stage drive already walked the chain through this hold (and released the victory units): no extra wait
            call TT_Stage(gTTName[i] + " (hold)", 0.0)
            call TT_Res(1, gTTName[i] + " :: passed by the stage drive (chain reached its last stage)")
        elseif gTTHold[i] then
            set t0 = TimerGetElapsed(gTTClock)
            set t = 0.0
            call TT_Stage(gTTName[i] + " (hold)", TT_HOLDMAX + TT_SCENEMAX)
            call TT_Move(gTTProbe, gTTX[i], gTTY[i])
            call TT_Announce(i, TT_HOLDMAX)
            set ev = gTTEvents
            // the hold is shortened by running the mission's own tick TT_HOLDBOOST extra times per tick at the hold spot
            set gTTBoost = TT_HOLDBOOST
            loop
                exitwhen gTTVictory > 0 or t >= TT_HOLDMAX
                call TriggerSleepAction(0.5)
                set t = TimerGetElapsed(gTTClock) - t0
                call TT_FastForward()
                call TT_KeepProbe()
                call TT_KillSpawns()
                if gTTCine then
                    call TT_SayWait("the scene to end (Esc skips)")
                    call TT_WaitScenes(TT_SCENEMAX)
                    set t = TimerGetElapsed(gTTClock) - t0
                endif
                call SetUnitX(gTTProbe, gTTX[i])
                call SetUnitY(gTTProbe, gTTY[i])
            endloop
            set gTTBoost = 0
            if gTTVictory > 0 or gTTEvents > ev then
                call TT_Res(1, gTTName[i] + " :: held " + I2S(R2I(t)) + " s")
            else
                call TT_Res(2, gTTName[i] + " :: held " + I2S(R2I(t)) + " s without a reaction")
            endif
        endif
        set i = i + 1
    endloop
    call TT_GateWait()
    call TT_KillVictoryUnits()
    call TT_WaitScenes(TT_SCENEMAX)
    call TT_Report()
endfunction
function TT_Start takes nothing returns nothing
    local trigger t = CreateTrigger()
    local trigger te = CreateTrigger()
    if gTTH == null then
        set gTTH = InitHashtable()
    endif
    call TriggerRegisterPlayerEvent(te, Player(0), EVENT_PLAYER_END_CINEMATIC)
    call TriggerAddAction(te, function TT_EscSkip)
    call PreloadGenClear()
    call PreloadGenStart()
    call TT_Log("TRIGGER TEST " + TT_TITLE + " variant " + I2S(gTTVariant) + " (0 = main, 1 = defeat)")
    call TT_Static()
    // sidequest_challenge: defenders counted once the difficulty has been applied
    call TimerStart(CreateTimer(), 3.0, false, function TT_SideQuests)
    // fastest game speed (more game seconds per real second); test clock factors TT_SCALE / TT_TSCALE
    call SetGameSpeed(MAP_SPEED_FASTEST)
    call SetMapFlag(MAP_LOCK_SPEED, true)
    call TimerStart(CreateTimer(), 1.0, true, function TT_Watchdog)
    call TimerStart(CreateTimer(), 0.1, true, function TT_KeepProbe)
    call TT_Log("watchdog: a test phase that does not advance for its max wait + " + I2S(R2I(TT_STALLGRACE)) + " s ends the run (STALLED)")
    call TT_Log("speed: game speed fastest, sleep factor " + R2S(TT_SCALE) + ", timer factor " + R2S(TT_TSCALE) + ", estimated run " + TT_EST)
    call TT_WriteCheck("start")
    if gTTSpoiler then
        call TT_MiniCover(true)
    endif
    if gTTFullVis then
        // multiplayer custom map test: fully visible from the start, no spoiler protection
        call FogEnable(false)
        call FogMaskEnable(false)
        if gTTReveal == null then
            set gTTReveal = CreateFogModifierRect(Player(0), FOG_OF_WAR_VISIBLE, GetPlayableMapRect(), true, false)
        endif
        call FogModifierStart(gTTReveal)
        call TT_MiniCover(false)
    endif
    call DisplayTimedTextToPlayer(Player(0), 0.0, 0.0, 15.0, gTTResMsg)
    call TT_ShowHint()
    call TimerStart(gTTClock, 99999.0, false, null)
    set gTTRun = true
    call TimerStart(CreateTimer(), 0.03, true, function TT_Black)
    call TimerStart(CreateTimer(), 1.0, true, function TT_Counter)
    call TT_NoControl()
    if not gTTFullVis then
        call TriggerRegisterPlayerChatEvent(t, Player(0), "-spoiler", false)
        call TriggerAddAction(t, function TT_Chat)
    endif
    set t = CreateTrigger()
    call TriggerRegisterTimerEvent(t, 0.2, false)
    call TriggerAddAction(t, function TT_Run)
    set t = null
endfunction
'''

# ---- test map display names / file names
def chapter_of(path, meta_name):
    for t in (os.path.basename(path), meta_name or ''):
        m = re.search(r'(?:chapter|chap|ch|kapitel)[ _\-.]*0*(\d{1,2})', t, re.I) or re.match(r'0*(\d{1,2})[ _\-.]', t)
        if m: return int(m.group(1))
    return None

def test_name(mission, variant, chapter=None):
    run = 'Defeat Run' if variant == 'defeat' else 'Main Run'
    return '%s - Chapter Test (%s%s)' % (mission, 'Chapter %d, ' % chapter if chapter else '', run)

def test_file(mission, variant, chapter=None):
    stem = re.sub(r'[^A-Za-z0-9]+', '_', mission).strip('_')
    return '%s%s_ChapterTest_%s.w3x' % ('Ch%02d_' % chapter if chapter else '', stem, 'DefeatRun' if variant == 'defeat' else 'MainRun')

def _cstr(b, o):
    e = b.index(b'\0', o); return b[o:e].decode('utf8', 'replace'), e + 1

def w3i_name_off(w):
    import struct
    ver = struct.unpack_from('<i', w, 0)[0]
    return 12 + (16 if ver >= 28 else 0)

def read_map_name(m):
    w = m.read('war3map.w3i'); n, _ = _cstr(w, w3i_name_off(w))
    if n.startswith('TRIGSTR_'):
        wts = (m.read('war3map.wts') or b'').decode('utf-8-sig', 'replace')
        mm = re.search(r'STRING %d\s*\{\s*\r?\n(.*?)\r?\n\}' % int(n[8:]), wts, re.S)
        n = mm.group(1).strip() if mm else n
    return n

def set_map_name(files, name):
    w = files['war3map.w3i']; o = w3i_name_off(w); _, e = _cstr(w, o)
    files['war3map.w3i'] = w[:o] + name.encode('utf8') + b'\0' + w[e:]   # literal name, the wts entry stays untouched

def set_header_name(pre, name):
    if pre[:4] != b'HM3W': return pre
    e = pre.index(b'\0', 8); body = pre[:8] + name.encode('utf8')[:200] + b'\0' + pre[e + 1:e + 9]   # name, flags, max players
    return (body + b'\0' * 512)[:512]

def check_test_name(path):
    """static check: a test map must be named as a chapter test (w3i name, header name, file name)"""
    from mpqread import MPQ as _M
    d = open(path, 'rb').read(); m = _M(d); bad = []
    n = read_map_name(m)
    if 'Chapter Test' not in n: bad.append('w3i map name %r lacks "Chapter Test"' % n)
    if d[:4] == b'HM3W':
        h, _ = _cstr(d, 8)
        if 'Chapter Test' not in h: bad.append('header name %r lacks "Chapter Test"' % h)
    if 'ChapterTest' not in os.path.basename(path): bad.append('file name lacks "ChapterTest"')
    return n, bad

def describe(t):
    """readable one-line description for the 'Testing:' line (spoilers visible)."""
    g = ', '.join(t['guards']) or 'any reaction'
    pre = (' (needs ' + ' and '.join(t['pre']) + ')') if t['pre'] else ''
    if t['kind'] == 'gate':
        return 'cast %s at the gate, expect %s%s' % (t.get('abil', '?'), g, pre)
    if t['hold']:
        return 'hold the zone (mission tick sped up), expect progress / victory%s' % pre
    return 'hero walks to this spot, expect %s%s' % (g, pre)

def estimate(J, A, scale, tscale, w1, w2, holdmax, variant='main'):
    """(best, worst) seconds of game time for one run"""
    sl = sum(float(x) for x in re.findall(r'(?:TriggerSleepAction|PolledWait|StoryWait|StoryEmote\([^,]+,[^,]+)\(?\s*([\d.]+)\)', J))
    tr = sum(float(m) for m in re.findall(r'Transmission\w*WithNameBJ\(.*?,\s*([\d.]+)\s*,\s*true\)', J))
    scenes = (sl + tr) * scale + 2.0 * len(re.findall(r'CinematicModeBJ\(\s*true', J))   # fades are real time
    T = A['targets']; gates = [t for t in T if t['kind'] == 'gate' and t['guards'] and not t['pre'] and t.get('order')]
    mux = [t for t in T if t.get('mux')]   # multiplexed probe targets, all at once
    seq = [t for t in T if t not in gates and t not in mux and not t['hold']]
    tick = 0.5   # periodic timers are not scaled
    if variant == "defeat": return 3 + scenes, 3 + scenes + 10
    muxbest = ((2 if any(t['pre'] for t in mux) else 1) * (tick + 0.2)) if mux else 0
    best = 3 + scenes + (w1 + w2 if gates else 0) + muxbest + len(seq) * (tick + 0.1) + sum(1 for t in T if t["hold"]) * 10 + len(A['deaths']) * 3
    worst = 3 + scenes + (w1 + w2 if gates else 0) + (3.0 if mux else 0) + (len(seq) + len(mux)) * 2.5 + sum(1 for t in T if t['hold']) * min(holdmax, 10.0) + len(A['deaths']) * 2.5   # fail fast
    # victory_gate_wait: a victory unit made invulnerable/paused by the mission is waited for (mission timers x tscale), max TT_GATEMAX
    vg = [d for d in A['deaths'] if d['kind'] == 'victory' and re.search(r'(SetUnitInvulnerable|PauseUnit)\(\s*%s\s*,\s*true' % re.escape(d['unit']), J)]
    if vg: best += 2; worst += 10
    nd = len(re.findall(r'^\s*(?:else)?if\s+\w*[sS]tage\w*\s*==', A.get('drive', ''), re.M)) if A.get('drive') else 0
    best += nd * 2; worst += nd * 10   # stage drive: each stage step <= 10 s
    return best, worst

def ds_autochoose(J, diff=1):
    """A standalone mission's difficulty dialog (Mission.difficulty_select: DS_Show/DS_Click) pauses the game until a
    button is clicked, so a test run would wait forever. The test variant answers it: DS_Show sets the difficulty variable
    to `diff` (default 1 = Normal) and calls the mission's on_chosen callback directly (logged as 'difficulty dialog')."""
    mc = re.search(r'^function DS_Click takes nothing returns nothing\n(.*?)^endfunction', J, re.M | re.S)
    ms = re.search(r'^function DS_Show takes nothing returns nothing\n(.*?)^endfunction', J, re.M | re.S)
    if not (mc and ms): return J, None
    var = re.search(r'set\s+(\w+)\s*=\s*i\b', mc.group(1)); cb = re.findall(r'call\s+(\w+)\(\)', mc.group(1))
    if not var or not cb: return J, None
    names = ['Easy', 'Normal', 'Hard', 'Brutal']
    body = ('function DS_Show takes nothing returns nothing\n    set %s = %d\n'
            '    call TT_Log("difficulty dialog (DS_Show) answered by the test: %s (%s = %d)")\n    call %s()\nendfunction'
            % (var.group(1), diff, names[diff], var.group(1), diff, cb[-1]))
    return J[:ms.start()] + body + J[ms.end():], (var.group(1), names[diff], cb[-1])
def results_file(variant):
    """all test results of one project go into ONE folder CustomMapData\\<Project>\\ with distinct files
    (unit_results.txt from the race harness, trigger_main_results.txt / trigger_defeat_results.txt from here)"""
    return 'trigger_%s_results.txt' % ('defeat' if variant == 'defeat' else 'main')
STEPCAP = 10.0
def wait_caps(TJ):
    """No single test step may wait longer than STEPCAP s: every TT_* max constant, every TT_Stage budget and every literal
    'exitwhen ... t >= N' inside the generated TT_ code must be <= STEPCAP (fast-forward instead of waiting)."""
    bad = []
    tt = '\n'.join(l for l in TJ.split('\n'))
    for m in re.finditer(r'constant real (TT_(?:GATEMAX|TESTCAP|SCENEMAX|HOLDMAX|STEPMAX|STALLGRACE|FAILFAST|MUXMAX)) = ([\d.]+)', tt):
        if float(m.group(2)) > STEPCAP: bad.append('%s = %s s > %g s' % (m.group(1), m.group(2), STEPCAP))
    # literal waits inside generated test functions only (functions named TT_*)
    for fm in re.finditer(r'^function (TT_\w+) takes.*?^endfunction', tt, re.M | re.S):
        for w in re.finditer(r'(?:>=|>)\s*(\d+(?:\.\d+)?)\b', fm.group(0)):
            line = fm.group(0)[max(0, fm.group(0).rfind('\n', 0, w.start())):fm.group(0).find('\n', w.end())]
            if re.search(r'exitwhen.*\b(t|gTTDT|gTTT|wt)\s*>=', line) and float(w.group(1)) > STEPCAP:
                bad.append('%s waits up to %s s: %s' % (fm.group(1), w.group(1), line.strip()))
        for w in re.finditer(r'call TT_Stage\("[^"]*", ([\d.]+)\)', fm.group(0)):
            if float(w.group(1)) > STEPCAP: bad.append('%s stage budget %s s > %g s' % (fm.group(1), w.group(1), STEPCAP))
    return bad
def instkill_jass(L):
    """cast the intended ability on EACH member of an objective group, assert that member dies (<= 4 s per member)"""
    out = ['// instance kill: every objective instance must die to the ability the mission names for it; one cast per instance',
           'function TT_IKCaster takes integer ab, integer ct, real x, real y returns unit', '    local group g = CreateGroup()', '    local unit u', '    local unit r = null',
           '    call GroupEnumUnitsOfPlayer(g, gTTOwner, null)', '    loop', '        set u = FirstOfGroup(g)', '        exitwhen u == null', '        call GroupRemoveUnit(g, u)',
           '        if r == null and TT_UnitAlive(u) and GetUnitAbilityLevel(u, ab) > 0 then', '            set r = u', '        endif', '    endloop',
           '    call DestroyGroup(g)', '    set g = null', '    if r == null and ct != 0 then', '        set r = CreateUnit(gTTOwner, ct, x, y, 0.0)',
           '        call TT_Log("note: the player owns no unit with the ability; a real " + GetUnitName(r) + " was trained for the test (never the probe with an added ability)")', '    endif', '    return r', 'endfunction']
    calls = []
    for k, d in enumerate(L):
        nm = 'real cast %s (%s, %dx from %.0f) on each unit of %s, must die' % (d['abil'], d['order'] or 'no order', d.get('n', 1), d.get('rng', 300.0), d['group'])
        calls.append('    call TT_InstKill%d()' % k)
        out += ['function TT_InstKill%d takes nothing returns nothing' % k, '    local group g = CreateGroup()', '    local unit array us', '    local integer n = 0', '    local integer i = 0',
                '    local unit u', '    local unit c', '    local real t', '    local real x', '    local real y', '    local integer k = 0']
        if not d['order']:
            out += ['    call TT_Res(2, "%s :: base %s has no known order - cast it by hand on every instance")' % (jstr(nm), d['base']), '    call DestroyGroup(g)', '    set g = null', 'endfunction']; continue
        if d.get('array'):
            out += ['    set us[%d] = %s[%d]' % (j, d['array'], k) for j, k in enumerate(d['idx'])] + ['    set n = %d' % len(d['idx']), '    call DestroyGroup(g)', '    set g = null']
        else:
            out += ['    call GroupAddGroup(%s, g)' % d['group'], '    loop', '        set u = FirstOfGroup(g)', '        exitwhen u == null', '        call GroupRemoveUnit(g, u)',
                '        set us[n] = u', '        set n = n + 1', '    endloop', '    call DestroyGroup(g)', '    set g = null']
        out += [
                '    call TT_Stage("%s", (3.5 * %d + 1.0) * n + 1.0)' % (jstr(nm), d.get('n', 1)), "    set c = TT_IKCaster('%s', %s, GetUnitX(us[0]) - %.0f, GetUnitY(us[0]))" % (d['abil'], ("'%s'" % d['ctype']) if d.get('ctype') else '0', d.get('rng', 300.0)),
                '    if c == null or n == 0 then', '        call TT_Res(3, "%s :: no caster or no instance (" + I2S(n) + ")")' % jstr(nm), '        return', '    endif',
                '    call SetUnitInvulnerable(c, true)', '    loop', '        exitwhen i >= n', '        set u = us[i]', '        set x = GetUnitX(u)', '        set y = GetUnitY(u)',
                '        if not TT_UnitAlive(u) then', '            call TT_Res(1, "%s :: #" + I2S(i + 1) + " already died to an earlier cast")' % jstr(nm), '        else',
                '            set k = 0', '            loop', '            exitwhen k >= %d or not TT_UnitAlive(u)' % d.get('n', 1),
                '            call SetUnitPosition(c, x - %.0f, y)' % d.get('rng', 300.0), '            call SetUnitState(c, UNIT_STATE_MANA, GetUnitState(c, UNIT_STATE_MAX_MANA))',
                "            call BlzEndUnitAbilityCooldown(c, '%s')" % d['abil'],
                ('            call IssuePointOrder(c, "%s", x, y)' % d['order']) if d['otype'] == 'point' else ('            call IssueTargetOrder(c, "%s", u)' % d['order']) if d['otype'] == 'target' else ('            call IssueImmediateOrder(c, "%s")' % d['order']),
                '            set t = 0.0', '            loop', '                call TriggerSleepAction(0.25)', '                set t = t + 0.25', '                exitwhen not TT_UnitAlive(u) or t >= 3.5', '            endloop',
                '            set k = k + 1', '            endloop',
                '            if not TT_UnitAlive(u) then', '                call TT_Res(1, "%s :: #" + I2S(i + 1) + " at (" + I2S(R2I(x)) + "," + I2S(R2I(y)) + ") died after " + R2SW(t, 1, 2) + " s")' % jstr(nm),
                '            else', '                call TT_Res(3, "%s :: #" + I2S(i + 1) + " at (" + I2S(R2I(x)) + "," + I2S(R2I(y)) + ") still alive after %d real cast(s) of %s on it (handler %s, radius %s) - this instance cannot be destroyed the intended way")' % (jstr(nm), d.get('n', 1), d['abil'], d['fn'], d['r'] or '-'),
                '            endif', '        endif', '        set i = i + 1', '    endloop', '    call SetUnitInvulnerable(c, false)', '    set c = null', 'endfunction']
    out += ['function TT_InstKillAll takes nothing returns nothing'] + (calls or ['    // no objective group killed by a spell handler']) + ['endfunction']
    return out
def estimate_drive_steps(drive_src):
    if not drive_src:
        return 12
    nums = [int(m) for m in re.findall(r'gTTDriveStage\s*==\s*(\d+)', drive_src)]
    branches = len(re.findall(r'\b(?:if|elseif)\b', drive_src))
    return min(128, max(32, (max(nums) + 16 if nums else 0), branches * 2 + 8))

def revive_altar_types(UU):
    """Unit type ids that revive heroes through the 'Revives Heroes' flag (w3u urev / stock profile Revive=1).
    urev is object data, not an ability, so JASS cannot query it: the harness checks these type ids instead."""
    try:
        import check_hero_revive as CH
        SR = set(CH.stock_revive())
    except Exception:
        SR = {'halt', 'oalt', 'ualt', 'eate'}
    ids = set(SR)
    for uid, (base, mods) in (UU or {}).items():
        urev = (mods or {}).get('urev')
        if isinstance(urev, dict) and urev: urev = list(urev.values())[-1]
        if urev is None:
            if base in SR: ids.add(uid)
        elif str(urev).strip() in ('1', '1.0', 'True', 'true'):
            ids.add(uid)
        else:
            ids.discard(uid)
    return sorted(i for i in ids if re.fullmatch(r'\w{4}', i))

def altar_lib(A):
    lines = ["// altar = building with the revive ability Arev, or a type that revives heroes via the urev flag (resolved from object data)",
             "function TT_IsReviveAltar takes unit u returns boolean", "    local integer id = GetUnitTypeId(u)",
             "    if GetUnitAbilityLevel(u, 'Arev') > 0 then", "        return true", "    endif"]
    for t in A.get('altar_types', ['halt', 'oalt', 'ualt', 'eate']):
        lines += ["    if id == '%s' then" % t, "        return true", "    endif"]
    return lines + ["    return false", "endfunction"]

def revive_timing_data(UU=None, misc_files=()):
    """Revive constants and hero build times. Stock: Units\\MiscGame.txt and Units\\UnitBalance.slk (bldtm);
    map overrides: war3mapMisc.txt / war3mapSkin.txt and the unit field ubld."""
    import math
    import stockunits as SU
    root = os.environ.get('WC3_STOCK_DATA')
    units = os.path.join(root, 'units') if root else SU.U
    C = {'ReviveTimeFactor': 0.65, 'ReviveMaxTimeFactor': 2.0, 'HeroMaxReviveTime': 150.0}
    notes = []

    def number(v, what):
        try:
            x = float(str(v).strip())
            if math.isfinite(x) and x >= 0:
                return x
        except (TypeError, ValueError):
            pass
        notes.append('hero revive: invalid %s value %r ignored' % (what, v))
        return None

    def apply_misc(text, what):
        section = ''
        changed = False
        for line in text.splitlines():
            line = line.split('//', 1)[0].strip().lstrip('\ufeff')
            if line.startswith('[') and line.endswith(']'):
                section = line[1:-1].strip().lower()
                continue
            if section == 'misc' and '=' in line:
                k, v = (x.strip() for x in line.split('=', 1))
                if k in C:
                    x = number(v, what + ' ' + k)
                    if x is not None:
                        C[k] = x
                        changed = True
        return changed

    def read_slk(path):
        cols, rows, cur, x, rid = {}, {}, None, 1, None
        for line in open(path, encoding='latin1'):
            if not line.startswith('C;'):
                continue
            head, sep, value = line.rstrip('\r\n').partition(';K')
            xm = re.search(r';X(\d+)', head)
            ym = re.search(r';Y(\d+)', head)
            if xm:
                x = int(xm.group(1))
            if ym:
                cur = int(ym.group(1))
            if not sep:
                continue
            v = value[1:].split('"', 1)[0] if value.startswith('"') else value.split(';', 1)[0]
            if cur == 1:
                cols[x] = v
            elif x == 1:
                rid = v
                rows[rid] = {}
            elif rid:
                rows[rid][cols.get(x, x)] = v
        return rows

    have_misc = os.path.isfile(os.path.join(units, 'miscgame.txt'))
    have_bal = os.path.isfile(os.path.join(units, 'unitbalance.slk'))
    source = 'stock'
    if have_misc:
        with open(os.path.join(units, 'miscgame.txt'), encoding='latin1') as f:
            apply_misc(f.read(), 'MiscGame.txt')
    B = read_slk(os.path.join(units, 'unitbalance.slk')) if have_bal else {}
    if not (have_misc and have_bal):
        source = 'stock defaults (stock data unavailable)'
        notes.append('hero revive: stock data unavailable; using %s' % source)
    overridden = False
    for name, raw in misc_files:
        if raw:
            text = raw.decode('utf8', 'replace') if isinstance(raw, bytes) else raw
            overridden = apply_misc(text, name) or overridden
    if overridden:
        source += ' + map constants'

    UU = UU or {}

    def resolve(uid, field, column):
        seen = set()
        cur = uid
        while cur not in seen:
            seen.add(cur)
            if cur in UU:
                base, mods = UU[cur]
                val = (mods or {}).get(field)
                if isinstance(val, dict):
                    val = list(val.values())[-1] if val else None
                if val is not None:
                    return number(val, '%s %s' % (cur, field))
            if cur in B:
                val = B[cur].get(column)
                if val in (None, '', '-', '_'):
                    return None
                return number(val, '%s %s' % (cur, column))
            if cur not in UU or UU[cur][0] == cur:
                return None
            cur = UU[cur][0]
        return None

    builds, radii = {}, {}
    for uid in sorted(set(B) | set(UU)):
        if not re.fullmatch(r'[A-Za-z0-9]{4}', uid):
            continue
        base = UU.get(uid, (uid, {}))[0]
        if uid[:1].isupper() or base[:1].isupper():
            b = resolve(uid, 'ubld', 'bldtm')
            if b is not None:
                builds[uid] = b
        if uid in UU:
            col = resolve(uid, 'ucol', 'collision')
        else:
            try:
                col = float(B.get(uid, {}).get('collision'))
            except (TypeError, ValueError):
                col = None
        if col is not None and math.isfinite(col) and col + 256.0 > 512.0:
            radii[uid] = col + 256.0
    return dict(C=C, builds=builds, radii=radii, source=source, notes=notes)

def expected_revive_time(build, level, C):
    """Stock formula: originalTime * level * ReviveTimeFactor, capped by originalTime * ReviveMaxTimeFactor
    and by HeroMaxReviveTime."""
    factor = min(max(1, level) * C['ReviveTimeFactor'], C['ReviveMaxTimeFactor'])
    return min(build * factor, C['HeroMaxReviveTime'])

def revive_lib(A):
    """JASS helpers for TT_HeroRevive with the timing data of this map."""
    D = A.get('revive_timing')
    if D is None:
        D = A['revive_timing'] = revive_timing_data()
    def real(x):
        return '%.6f' % float(x)
    C = D['C']

    def table(name, values, default):
        out = ['function %s takes integer id returns real' % name]
        first = True
        for uid, val in sorted(values.items()):
            out += ["    %s id == '%s' then" % ('if' if first else 'elseif', uid), '        return %s' % real(val)]
            first = False
        if not first:
            out += ['    endif']
        out += ['    return %s' % real(default), 'endfunction']
        return out

    L = table('TT_ReviveBuildTime', D['builds'], -1.0)
    L += table('TT_ReviveRadius', D['radii'], 512.0)
    body = r"""function TT_ReviveExpected takes integer id, integer lvl returns real
    local real b = TT_ReviveBuildTime(id)
    if lvl < 1 then
        set lvl = 1
    endif
    if b < 0.0 then
        return @MAX@
    endif
    return RMinBJ(b * RMinBJ(I2R(lvl) * @FACTOR@, @MAXFACTOR@), @MAX@)
endfunction
function TT_ReviveDataSource takes integer id returns string
    if TT_ReviveBuildTime(id) < 0.0 then
        return "unknown build time: maximum revive time used"
    endif
    return "@SOURCE@"
endfunction
function TT_ReviveDistance takes unit u, unit alt returns real
    local real dx = GetUnitX(u) - GetUnitX(alt)
    local real dy = GetUnitY(u) - GetUnitY(alt)
    return SquareRoot(dx * dx + dy * dy)
endfunction
function TT_ReviveOrder takes integer o returns string
    local string s
    if o == 0 then
        return "none"
    endif
    set s = OrderId2String(o)
    if s == null then
        return I2S(o)
    endif
    if s == "" then
        return I2S(o)
    endif
    return s
endfunction
function TT_ReviveChar takes integer c returns string
    local string a = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
    if c >= 48 and c <= 57 then
        return SubString(a, c - 48, c - 47)
    elseif c >= 65 and c <= 90 then
        return SubString(a, c - 55, c - 54)
    elseif c >= 97 and c <= 122 then
        return SubString(a, c - 61, c - 60)
    endif
    return "?"
endfunction
function TT_ReviveId takes integer id returns string
    local integer i = 0
    local string s = ""
    loop
        exitwhen i == 4
        set s = TT_ReviveChar(ModuloInteger(id, 256)) + s
        set id = id / 256
        set i = i + 1
    endloop
    return s
endfunction
function TT_ReviveEvent takes nothing returns nothing
    local integer k = GetHandleId(GetTriggeringTrigger())
    local unit u = LoadUnitHandle(gTTH, k, 1240)
    local eventid e = GetTriggerEventId()
    if u != null and GetRevivingUnit() == u then
        if e == EVENT_UNIT_HERO_REVIVE_START then
            call SaveReal(gTTH, k, 1242, TimerGetElapsed(gTTClock) - LoadReal(gTTH, k, 1241))
        elseif e == EVENT_UNIT_HERO_REVIVE_CANCEL then
            call SaveBoolean(gTTH, k, 1244, true)
        elseif e == EVENT_UNIT_HERO_REVIVE_FINISH then
            call SaveReal(gTTH, k, 1243, TT_ReviveDistance(u, GetTriggerUnit()))
        endif
    endif
    set u = null
    set e = null
endfunction"""
    body = body.replace('@MAX@', real(C['HeroMaxReviveTime'])).replace('@FACTOR@', real(C['ReviveTimeFactor']))
    body = body.replace('@MAXFACTOR@', real(C['ReviveMaxTimeFactor'])).replace('@SOURCE@', D['source'])
    return L + body.split('\n')

def execfunc_threads(J):
    """Rewrite mission call ExecuteFunc("X") into TT_EF_X(), which runs X as the action of a trigger via
    TriggerExecute. The called code then runs in its own thread (GetTriggeringTrigger() != null there), so a wait inside
    it is not a wait on the caller's thread and is not reported as a sleep inside a timer callback. A global flag could
    not do this: it would leak into other threads while the called thread sleeps.
    JASS/pjass need every function declared before use, and ExecuteFunc exists exactly to call functions defined later,
    so the call site uses a native (TriggerExecute on a global trigger gTT_EFT_X). The action functions sit before the
    first mission function and reach X by name through ExecuteFunc, which keeps the new trigger thread. The triggers are
    created at the very start of main, before the initialization triggers run. Each target gets its own trigger, so
    nested calls do not share state. Only calls naming an existing 'takes nothing returns nothing' function are rewritten."""
    fns = {m.group(1) for m in re.finditer(r'^function\s+(\w+)\s+takes\s+nothing\s+returns\s+nothing\s*$', J, re.M)}
    used = []
    def sub(m):
        n = m.group(1)
        if n not in fns or n.startswith('TT_'): return m.group(0)
        if n not in used: used.append(n)
        return 'call TT_EF_' + n + '()'
    J2 = re.sub(r'\bcall\s+ExecuteFunc\s*\(\s*"(\w+)"\s*\)', sub, J)
    if not used: return J
    acts = ''.join('function TT_EF_%s_Act takes nothing returns nothing\n    call ExecuteFunc("%s")\nendfunction\n' % (n, n) for n in used)
    first = re.search(r'^function\s', J2, re.M)
    # no function at all: nothing to place the actions before, leave the script alone
    if not first:
        print('NOTE ExecuteFunc rewrite skipped: script has no function')
        return J
    J2 = J2[:first.start()] + acts + J2[first.start():]
    gm = re.search(r'^endglobals\s*$', J2, re.M)
    gl = ''.join('    trigger gTT_EFT_%s = null\n' % n for n in used)
    if gm:
        J2 = J2[:gm.start()] + gl + J2[gm.start():]
    else:
        J2 = 'globals\n' + gl + 'endglobals\n' + J2
    setup = ''.join('    set gTT_EFT_%s = CreateTrigger()\n    call TriggerAddAction(gTT_EFT_%s, function TT_EF_%s_Act)\n' % (n, n, n) for n in used)
    mm = re.search(r'^function main takes nothing returns nothing\n', J2, re.M)
    if mm:
        pos = mm.end()
        while True:   # locals must stay first in main
            lm = re.match(r'[ \t]*local\s[^\n]*\n', J2[pos:])
            if not lm: break
            pos += lm.end()
        J2 = J2[:pos] + setup + J2[pos:]
        for n in used:
            J2 = J2.replace('call TT_EF_%s()' % n, 'call TriggerExecute(gTT_EFT_%s)' % n)
        return J2
    # No main (e.g. a Lua-root or library-style script): create each trigger lazily at its first call instead.
    print('NOTE ExecuteFunc rewrite: no function main found, triggers are created lazily at the call sites')
    for n in used:
        lazy = ('if gTT_EFT_%s == null then\n'
                '        set gTT_EFT_%s = CreateTrigger()\n'
                '        call TriggerAddAction(gTT_EFT_%s, function TT_EF_%s_Act)\n'
                '    endif\n'
                '    call TriggerExecute(gTT_EFT_%s)') % (n, n, n, n, n)
        J2 = J2.replace('call TT_EF_%s()' % n, lazy)
    return J2

def death_reaction_speakers(J):
    """Named target -> speakers of its death reaction (#125)."""
    import check_death_reaction_fallback as DR
    an = DR.Analyzer(J.replace('\r\n', '\n'))
    out = {}
    for r in an.analyse():
        if r['kind'] == 'unit':
            targets = [r['target']]
        elif r['kind'] == 'type':
            # A named unit of this type also triggers the type-based reaction.
            targets = [u for u, types in an.unit_types.items()
                       if types == {r['target']} and u in an.units]
        else:
            continue
        for target in targets:
            for sp in r['speakers']:
                if sp == DR.DYING:
                    sp = target
                if sp not in an.units:
                    continue
                out.setdefault(target, [])
                if sp not in out[target]:
                    out[target].append(sp)
    return out


def order_death_tests(items, speakers):
    """Stable order: test the reactions that need a speaker before killing that speaker (#125)."""
    pending = list(items)
    out = []
    while pending:
        chosen = None
        for d in pending:
            u = d.get('unit')
            blocks = any(o is not d and u and u != o.get('unit') and u in speakers.get(o.get('unit'), [])
                         for o in pending)
            if not blocks:
                chosen = d
                break
        if chosen is None:   # cycle: the runtime check asserts the fallback
            chosen = pending[0]
        out.append(chosen)
        pending = [d for d in pending if d is not chosen]
    return out


def build_script(J, A, variant, title, logdir, scale, holdmax=30, tscale=0.25, w1=0.5, w2=1.5, diff=1, fullvis=False, drivesteps=0):
    _original_for_deaths = J
    J = J.replace('\r\n', '\n')
    J_original = J
    assert 'TT_Start' not in J, 'map is already a trigger test variant'
    import check_fastforward_timers as FF
    _ff_source = J
    # Give mission ExecuteFunc calls their own trigger thread (TriggerExecute). Community tests confirm that
    # ExecuteFunc itself starts a new thread in which TriggerSleepAction works; the trigger action keeps calling
    # the target through ExecuteFunc, so the called code still runs in a thread of its own.
    J = execfunc_threads(J)
    # 0) difficulty dialog: answered automatically
    J, A['ds'] = ds_autochoose(J, diff)
    if A['ds']: A['untestable'] = [u for u in A['untestable'] if u != 'dialog button in DS_Show']
    # 1) wrap timer callbacks
    F = funcs(J); names = {f[0] for f in F}; timers = []
    muxfns = {t['fn'] for t in A['targets'] if t.get('mux')}
    def tsub(m):
        cb = m.group(2)
        if cb not in names or cb.startswith('TT_'): return m.group(0)
        if cb not in timers: timers.append(cb)
        return m.group(1).replace('TimerStart(', 'TT_TimerStartI(%d, ' % timers.index(cb), 1) + 'TTcb_' + cb + ')'
    # only when TimerStart is outside the callback itself (wrapper defined after the callback)
    out = []; last = 0
    for f in F:
        body = J[f[3]:f[4]]
        body2 = re.sub(r'(TimerStart\([^\n]*?function\s+)(\w+)\)', lambda m: m.group(0) if m.group(2) == f[0] else tsub(m), body)
        out.append(J[last:f[3]]); out.append(body2); last = f[4]
    out.append(J[last:]); J = ''.join(out)
    # wrappers after each callback's endfunction
    for i, cb in enumerate(timers):
        m = re.search(r'^function\s+%s\s+takes.*?^endfunction\n' % cb, J, re.M | re.S)
        w = ('function TTcb_{0} takes nothing returns nothing\n    local boolean o = gTTInTimer\n    local integer k = 0\n    set gTTInTimer = true\n'
             '    set gTTTimerName = "{0}"\n    call TT_TimerFired({1}, "{0}")\n    call {0}()\n    if LoadBoolean(gTTH, GetHandleId(GetExpiredTimer()), 902) then\n        loop\n            exitwhen k >= gTTBoost\n            call {0}()\n            set k = k + 1\n        endloop\n    endif\n    set gTTInTimer = o\nendfunction\n').format(cb, i)
        if cb in muxfns:   # multiplexed probe, the callback is evaluated once per queued target position in the same tick
            w = ('function TTcb_{0} takes nothing returns nothing\n    local boolean o = gTTInTimer\n    local integer k = 0\n    local real hx\n    local real hy\n'
                 '    set gTTInTimer = true\n    set gTTTimerName = "{0}"\n    call TT_TimerFired({1}, "{0}")\n'
                 '    if gTTMuxOn and gTTMuxN > 0 and gTTProbe != null then\n        set hx = GetUnitX(gTTProbe)\n        set hy = GetUnitY(gTTProbe)\n'
                 '        loop\n            exitwhen k >= gTTMuxN\n            call SetUnitX(gTTProbe, gTTX[gTTMux[k]])\n            call SetUnitY(gTTProbe, gTTY[gTTMux[k]])\n'
                 '            call {0}()\n            set k = k + 1\n        endloop\n        call SetUnitX(gTTProbe, hx)\n        call SetUnitY(gTTProbe, hy)\n'
                 '    else\n        call {0}()\n    endif\n    if LoadBoolean(gTTH, GetHandleId(GetExpiredTimer()), 902) then\n        set k = 0\n        loop\n            exitwhen k >= gTTBoost\n            call {0}()\n            set k = k + 1\n        endloop\n    endif\n    set gTTInTimer = o\nendfunction\n').format(cb, i)
        w += ('function TT_Restart_{1} takes nothing returns nothing\n    call TimerStart(gTTRT, gTTRP, true, function TTcb_{0})\nendfunction\n').format(cb, i)
        w += ('function TT_Expire_{1} takes nothing returns nothing\n    call TimerStart(gTTRT, 0.01, false, function TTcb_{0})\nendfunction\n').format(cb, i)
        J = J[:m.end()] + w + J[m.end():]
    # 2) hooks at call sites (not in definitions); transmissions: waiting calls -> TT_TransW* (static timer_sleep sees no wait otherwise)
    for k, v in (('TransmissionFromUnitTypeWithNameBJ', 'TT_TransType'), ('TransmissionFromUnitWithNameBJ', 'TT_Trans')):
        while True:
            mm = re.search(r'(?<![\w.])%s\s*\(' % k, J)
            if not mm: break
            inner, e = call_args(J, mm.end() - 1); last = args(inner)[-1]
            J = J[:mm.start()] + (v + 'W' if last != 'false' else v) + '(' + inner + ')' + J[e + 1:]
    hooks = dict(HOOKS)
    cleanup = set(conditional_cleanup_timers(J_original))
    if cleanup:
        defined = {f[0] for f in funcs(J)}
        if 'DestroyTimer' not in defined:
            hooks['DestroyTimer'] = 'TT_DestroyTimer'
        if 'DestroyTimerBJ' not in defined:
            hooks['DestroyTimerBJ'] = 'TT_DestroyTimerBJ'
    for k, v in hooks.items():
        J = re.sub(r'(?<![\w.])%s\s*\(' % k, v + '(', J)
    # 3) globals + lib after endglobals
    _ds = drivesteps if drivesteps > 0 else estimate_drive_steps(A.get('drive', ''))
    T = A['targets']; D = A['deaths']
    speakers = death_reaction_speakers(_original_for_deaths) if D else {}
    # true upper bound including stage drive budget and final report checks (issues #55, #58)
    steps = len([t for t in T]) + len([d for d in D if (d['kind'] == 'defeat') == (variant == 'defeat')]) + 12 + len(timers) + (_ds if A.get('drive') else 0) + (2 * len(A.get('guardobj', [])) + 1 if variant == 'main' else 0)
    cleanup_globals = [
        '    hashtable gTTCleanH = null',
        '    boolean array gTTCleanup',
        '    integer array gTTCleanStarted', '    integer array gTTCleanExpired',
        '    integer array gTTCleanPending', '    integer array gTTCleanRestarted',
        '    integer array gTTCleanCancelled',
        '    timer array gTTCleanT', '    integer array gTTCleanFree',
        '    boolean gTTCleanInternal = false', '    integer gTTCleanN = 0', '    integer gTTCleanFreeN = 0', '    integer gTTCleanLost = 0',
    ]
    G = ['    // ---- trigger test', '    string gTTDeadSpeakers = ""', '    constant string TT_FILE = "%s\\\\%s"' % (logdir, results_file(variant)), '    constant string TT_TITLE = "%s"' % jstr(title),
         '    constant real TT_SCALE = %s' % scale, '    constant real TT_TSCALE = %s' % tscale, '    constant real TT_W1 = %s' % w1, '    constant real TT_W2 = %s' % w2, '    constant real TT_MUXMAX = 3.0', '    constant real TT_FAILFAST = 2.5', '    constant real TT_GATEMAX = 10.0', '    constant real TT_TESTCAP = 10.0', '    constant real TT_STEPMAX = 10.0', '    constant integer TT_DRIVESTEPS = %d' % _ds, '    constant real TT_SCALEVIS = 0.35', '    constant integer TT_HOLDBOOST = 12', '    integer gTTBoost = 0', '    integer gTTEscN = 0', '    real gTTDT = 0.0', '    string gTTDur = ""', '    real gTTTestT0 = 0.0', '    real gTTTransEnd = 0.0', '    boolean gTTWaitSaid = false', '    string array gTTDesc',
         '    constant string TT_EST = "%s"' % ('best %.0f s, worst %.0f s (game time)' % estimate(J, A, float(scale), tscale, w1, w2, holdmax, variant)), '    constant integer TT_STEPS = %d' % steps, '    constant real TT_HOLDMAX = %.1f' % min(holdmax, 10.0),
         '    constant integer TT_NTIMERS = %d' % len(timers), '    constant boolean TT_SPAWNCODE = %s' % ('true' if A['spawn_code'] else 'false'), '    constant boolean TT_CAMPAIGNAI = %s' % ('true' if A.get('campaign_ai') else 'false'),
         '    integer gTTVariant = %d' % (1 if variant == 'defeat' else 0), '    timer gTTClock = CreateTimer()', '    hashtable gTTH = InitHashtable()', '    timer gTTRT = null', '    real gTTRP = 0.0', '    timer array gTTFT', '    integer gTTFTN = 0', '    integer gTTFF = 0', '    integer gTTDriveStage = -1', '    real gTTGX = 0.0', '    boolean gTTMechDone = false', '    real gTTGY = 0.0', '    boolean gTTDriveDone = false', '    boolean gTTDriveOn = false', '    constant boolean TT_HASDRIVE = %s' % ('true' if A.get('drive') else 'false'), '    boolean array gTTUnitCov', '    boolean array gTTDeadTimer',
         '    group gTTSpawn = CreateGroup()', '    boolean gTTSpoiler = %s' % ('false' if fullvis else 'true'), '    fogmodifier gTTReveal = null', '    boolean gTTFullVis = %s' % ('true' if fullvis else 'false'), '    constant boolean TT_PROBE_WAIT = %s' % ('true' if fullvis else 'false'), '    integer gTTDefWin = 0', '    integer gTTVicLoss = 0', '    integer gTTMuted = 0', '    boolean gTTRun = false', '    boolean gTTDone = false', '    boolean gTTCine = false',
         '    boolean gTTInTimer = false', '    constant real TT_SCENEMAX = 10.0', '    constant real TT_STALLGRACE = 10.0', '    string gTTCurName = "start"', '    real gTTLimit = 150.0', '    real gTTLastT = -1.0', '    boolean gTTStalled = false', '    integer gTTNotRun = 0', '    string gTTTimerName = ""', '    string gTTResMsg = "Results: write check pending"', '    string gTTLastRes = ""', '    framehandle gTTMiniBlack = null', '    framehandle gTTMiniQ = null', '    string gTTLastName = ""', '    boolean gTTSelOn = false', '    string gTTPrevLog = ""', '    integer gTTPrevLogN = 0', '    boolean gTTOrdering = false', '    integer gTTBlocked = 0', '    unit gTTProbe = null', '    player gTTOwner = null', '    quest array gTTQ', '    integer gTTQN = 0',
         '    boolean array gTTFired', '    string array gTTTName', '    real array gTTX', '    real array gTTY', '    integer array gTTKind', '    boolean gTTMuxOn = false', '    integer gTTMuxN = 0', '    integer array gTTMux', '    boolean array gTTMuxable', '    integer array gTTAb',
         '    string array gTTOrder', '    integer array gTTOType', '    string array gTTName', '    string array gTTPre', '    integer array gTTState', '    boolean array gTTHasGuard',
         '    boolean array gTTHold', '    integer gTTN = 0', '    real gTTLastSpawn = -10.0'] + ['    integer %s = 0' % v for v in
         'gTTOk gTTFail gTTWatch gTTStep gTTEvents gTTVictory gTTDefeat gTTEnd gTTQItems gTTSceneBegin gTTSceneEnd gTTLines gTTUnvoiced gTTSilent gTTVoiced gTTSleepInTimer gTTSpawns gTTBursts gTTSpam gTTQContra'.split()] + ['    string gTTSpamMsg = ""', '    string gTTQContraMsg = ""', '    boolean gTTFrOn = false', '    integer gTTFrN = 0', '    string gTTFrMsg = ""', '    trigger gTTFrT = null', '    unit gTTFrObj = null']
    G += cleanup_globals
    J = re.sub(r'^endglobals', lambda _m: '\n'.join(G) + '\nendglobals', J, count=1, flags=re.M)   # lambda, a string replacement would eat the \\ in TT_FILE
    assert ('TT_FILE = "%s\\\\%s"' % (logdir, results_file(variant))) in J, 'TT_FILE escaping broken'
    # generated parts (need mission globals only)
    gen = ['function TT_PROBE takes nothing returns unit', '    return %s' % (A['probe'] or 'null'), 'endfunction',
           'function TT_Guard takes integer i returns boolean']
    for i, t in enumerate(T):
        if t['guards']: gen += ['    if i == %d then' % i, '        return %s' % ' and '.join(t['guards']), '    endif']
    gen += ['    return false', 'endfunction', 'function TT_EffReset takes integer i returns nothing']   # stale effect flag from the last spot
    for i, t in enumerate(T):
        if t.get('effect'): gen += ['    if i == %d then' % i, '        set %s = false' % t['effect'], '    endif']
    gen += ['endfunction', 'function TT_PreOk takes integer i returns boolean']
    for i, t in enumerate(T):
        if t['pre']: gen += ['    if i == %d then' % i, '        return %s' % ' and '.join(t['pre']), '    endif']
    gen += ['    return true', 'endfunction', 'function TT_InitTargets takes nothing returns nothing']
    for i, t in enumerate(T):
        k = {'prox': 1, 'gate': 2, 'region': 3, 'inrange': 3}[t['kind']]
        nm = t['name'] + ('' if t.get('inst') is None else ' #%d' % t['inst'])
        if t['kind'] == 'gate': nm = 'ability gate %s (%s, %s) -> %s' % (t['abil'], t['base'], t['order'] or 'no order', ' and '.join(t['guards']) or 'reaction')
        gen += ['    set gTTX[%d] = %s' % (i, t['x']), '    set gTTY[%d] = %s' % (i, t['y']), '    set gTTKind[%d] = %d' % (i, k),
                '    set gTTName[%d] = "%s"' % (i, jstr(nm)), '    set gTTDesc[%d] = "%s"' % (i, jstr(describe(t))), '    set gTTPre[%d] = "%s"' % (i, jstr(' and '.join(t['pre']))),
                '    set gTTHasGuard[%d] = %s' % (i, 'true' if t['guards'] else 'false'), '    set gTTHold[%d] = %s' % (i, 'true' if t['hold'] else 'false'), '    set gTTMuxable[%d] = %s' % (i, 'true' if t.get('mux') else 'false')]
        if t['kind'] == 'gate':
            gen += ["    set gTTAb[%d] = '%s'" % (i, t['abil'])]
            if t['order']: gen += ['    set gTTOrder[%d] = "%s"' % (i, t['order']), '    set gTTOType[%d] = %d' % (i, {'imm': 1, 'point': 2, 'self': 3}[t['otype']])]
            else: gen += ['    set gTTState[%d] = 2' % i, '    call TT_Res(2, "%s :: base %s has no known order, cast not automated")' % (jstr(nm), t['base'])]
    gen += ['    set gTTN = %d' % len(T), 'endfunction']
    gen += ['// type-count defeat (e.g. the last town hall): kill every unit of that type of the owner',
            'function TT_KillType takes player p, integer id returns nothing', '    local group g = CreateGroup()', '    local unit u', '    local integer n = 0',
            '    call GroupEnumUnitsOfPlayer(g, p, null)', '    loop', '        set u = FirstOfGroup(g)', '        exitwhen u == null', '        call GroupRemoveUnit(g, u)',
            '        if GetUnitTypeId(u) == id and TT_UnitAlive(u) then', '            call SetUnitInvulnerable(u, false)', '            call KillUnit(u)', '            set n = n + 1', '        endif',
            '    endloop', '    if n > 0 then', '        call TT_Log("drive: defeat - killed " + I2S(n) + " unit(s) of the defeat type")', '    endif',
            '    call DestroyGroup(g)', '    set g = null', '    set u = null', 'endfunction']
    gen += ['// all-buildings defeat - kill every structure of the owner',
            'function TT_KillStructures takes player p returns nothing', '    local group g = CreateGroup()', '    local unit u', '    local integer n = 0',
            '    call GroupEnumUnitsOfPlayer(g, p, null)', '    loop', '        set u = FirstOfGroup(g)', '        exitwhen u == null', '        call GroupRemoveUnit(g, u)',
            '        if IsUnitType(u, UNIT_TYPE_STRUCTURE) and TT_UnitAlive(u) then', '            call SetUnitInvulnerable(u, false)', '            call KillUnit(u)', '            set n = n + 1', '        endif',
            '    endloop', '    call TT_Log("drive: defeat - killed " + I2S(n) + " building(s) of the player")',
            '    call DestroyGroup(g)', '    set g = null', '    set u = null', 'endfunction']
    for kind, fn in (('mechanic', 'TT_KillMechanicUnits'), ('victory', 'TT_KillVictoryUnits'), ('defeat', 'TT_KillDefeatUnits')):
        gen += ['function %s takes nothing returns nothing' % fn, '    local integer ev']
        if kind == 'mechanic':   # a stage drive may call it early (e.g. burrows that gate the boss); the second call does nothing
            gen += ['    if gTTMechDone then', '        return', '    endif', '    set gTTMechDone = true']
        ordered = [d for d in D if d['kind'] == kind]
        if kind != 'defeat' and speakers:
            ordered = order_death_tests(ordered, speakers)
        for d in ordered:
            if kind == 'defeat' and d.get('utype') == 'STRUCT':
                gen += ["    call TT_KillStructures(%s)" % d['owner']]
            elif kind == 'defeat' and d.get('utype'):
                gen += ["    call TT_KillType(%s, '%s')" % (d['owner'], d['utype'])]
            elif kind == 'defeat':
                gen += ['    if %s != null and TT_UnitAlive(%s) then' % (d['unit'], d['unit']), '        call SetUnitInvulnerable(%s, false)' % d['unit'], '        call KillUnit(%s)' % d['unit'], '    endif']
            else:
                gen += ['    if %s != null and TT_UnitAlive(%s) then' % (d['unit'], d['unit']), '        set ev = gTTEvents', '        call TT_Stage("%s", TT_FAILFAST + TT_SCENEMAX)' % jstr(d['name']), '        if not gTTSpoiler then', '            call DisplayTimedTextToPlayer(Player(0), 0.0, 0.0, 5.0, "|cff99ccffTesting:|r kill %s, expect the mission to react (max " + R2SW(TT_FAILFAST, 1, 1) + " s)")' % d['unit'], '            call PanCameraToTimedForPlayer(Player(0), GetUnitX(%s), GetUnitY(%s), 0.0)' % (d['unit'], d['unit']), '        endif',
                        *(['        set gTTDeadSpeakers = ""'] if speakers.get(d['unit']) else []),
                    ]
                if speakers.get(d['unit']):
                    for sp in speakers[d['unit']]:
                        if sp == d['unit']:
                            gen += ['            call TT_NoteDeadSpeaker("%s")' % sp]
                        else:
                            gen += ['            if not TT_UnitAlive(%s) then' % sp,
                                    '                call TT_NoteDeadSpeaker("%s")' % sp,
                                    '            endif']
                gen += ['        call SetUnitInvulnerable(%s, false)' % d['unit'],
                        '        call KillUnit(%s)' % d['unit'], '        set gTTDT = 0.0', '        loop', '            call TriggerSleepAction(0.1)', '            set gTTDT = gTTDT + 0.1', '            exitwhen gTTEvents > ev or gTTDT >= TT_FAILFAST', '        endloop', '        call TT_WaitScenes(TT_SCENEMAX)',
                        '        if gTTEvents > ev then']
                if speakers.get(d['unit']):
                    gen += ['            if StringLength(gTTDeadSpeakers) > 0 then',
                            '                call TT_Res(1, "%s :: reaction observed with unavailable speaker(s):" + gTTDeadSpeakers)' % jstr(d['name']),
                            '            else',
                            '                call TT_Res(1, "%s")' % jstr(d['name']),
                            '            endif',
                            '        else',
                            '            if StringLength(gTTDeadSpeakers) > 0 then',
                            '                call TT_Res(3, "%s :: no observable reaction; speaker unavailable:" + gTTDeadSpeakers + "; missing fallback")' % jstr(d['name']),
                            '            else',
                            '                call TT_Res(2, "%s :: no observable reaction")' % jstr(d['name']),
                            '            endif',
                            '        endif']
                else:
                    gen += ['            call TT_Res(1, "%s")' % jstr(d['name']), '        else',
                            '            call TT_Res(2, "%s :: no observable reaction")' % jstr(d['name']), '        endif']
                gen += ['    else',
                        '        call TT_Res(2, "%s :: unit missing or already dead")' % jstr(d['name']), '    endif']
        gen += ['endfunction']
    wr = WR_LIB
    if 'function WA_Register' in J:   # the worker-anim fallback must have shown the carried gold during the return trip
        wr = wr.replace('        //WA_ASSERT', '\n'.join([
            '        if gWAFx > 0 then', '            call TT_Res(1, "worker anim fallback :: carried-gold effect attached " + I2S(gWAFx) + "x, removed on delivery " + I2S(gWAFxGone) + "x")',
            '        else', '            call TT_Res(3, "worker anim fallback :: the worker returned gold but no carried-gold effect was attached (WA_Register type/flags, attach point)")', '        endif']))
    gen += wr.rstrip('\n').split('\n')
    gen += instkill_jass(A.get('instkill', []))
    # hero revive: only when no hero death ends the mission (a killed probe that reaches CustomDefeatBJ)
    hdef = any(d.get('kind') == 'defeat' and d.get('unit') == A['probe'] for d in A['deaths'])
    # hero_training: with a hero dead, the altar must only offer the revive - every other hero type is locked
    _hok = set(re.findall(r'HERO_TRAIN_OK\s*::\s*(\w{4})', J))
    _hids = [h for h in HERO_IDS + sorted(set(re.findall(r"'([A-Z][A-Za-z0-9]{3})'", J)) - set(HERO_IDS)) if h not in _hok and re.match(r'[HOUEN][0-9a-z]{3}$', h)]
    gen += ['function TT_HeroTrainLock takes unit alt returns nothing', '    local integer bad = 0', '    local string names = ""']
    for _h in _hids:
        gen += ["    if GetPlayerTechMaxAllowed(gTTOwner, '%s') != 0 then" % _h, '        set bad = bad + 1', '        set names = names + " %s"' % _h,
                "        if IssueImmediateOrderById(alt, '%s') then" % _h, '            call IssueImmediateOrderById(alt, 851976)', '            set names = names + "(trainable!)"', '        endif', '    endif']
    gen += ['    if bad == 0 then', '        call TT_Res(1, "hero training :: the altar offers only the revive (%d hero types locked)")' % len(_hids),
            '    else', '        call TT_Res(3, "hero training :: the altar can still train new heroes:" + names + " - SetPlayerTechMaxAllowed(p, id, 0) or HERO_TRAIN_OK :: id :: reason")', '    endif', 'endfunction']
    gen += altar_lib(A)
    gen += revive_lib(A)
    gen += HR_LIB.rstrip('\n').split('\n')
    gen += ['function TT_HeroReviveStep takes nothing returns nothing',
            '    call TT_Res(2, "hero revive :: skipped, a hero death ends this mission")' if hdef else '    call TT_HeroRevive()', 'endfunction']
    # guard response: damage each guarded objective from 1100 away, expect hostile units nearby to take an attack order
    gen += ['function TT_CountAttacking takes real x, real y returns integer', '    local group g = CreateGroup()', '    local unit u', '    local integer n = 0',
            '    call GroupEnumUnitsInRange(g, x, y, 1100.0, null)', '    loop', '        set u = FirstOfGroup(g)', '        exitwhen u == null', '        call GroupRemoveUnit(g, u)',
            '        if TT_UnitAlive(u) and IsUnitEnemy(u, gTTOwner) and not IsUnitType(u, UNIT_TYPE_STRUCTURE) and GetUnitCurrentOrder(u) == 851983 then', '            set n = n + 1', '        endif',
            '    endloop', '    call DestroyGroup(g)', '    set g = null', '    return n', 'endfunction',
            '// the far attacker stands 1100 away in the first of 8 directions that is inside the playable map and walkable',
            '// (a spot in the sea or outside the bounds is moved by the game and is no longer 1100 away)',
            'function TT_FarSpot takes real x, real y returns nothing', '    local integer k = 0', '    local real a', '    local real px', '    local real py',
            '    set gTTGX = x + 1100.0', '    set gTTGY = y', '    loop', '        exitwhen k >= 8', '        set a = k * 0.785398',
            '        set px = x + 1100.0 * Cos(a)', '        set py = y + 1100.0 * Sin(a)',
            '        if px > GetRectMinX(bj_mapInitialPlayableArea) + 64.0 and px < GetRectMaxX(bj_mapInitialPlayableArea) - 64.0 and py > GetRectMinY(bj_mapInitialPlayableArea) + 64.0 and py < GetRectMaxY(bj_mapInitialPlayableArea) - 64.0 and not IsTerrainPathable(px, py, PATHING_TYPE_WALKABILITY) then',
            '            set gTTGX = px', '            set gTTGY = py', '            return', '        endif', '        set k = k + 1', '    endloop', 'endfunction',
            '// guard_try: damage the objective from the far spot and watch every hostile non-structure unit within 1100 for 0.6 s',
            '// (sampled every 0.1 s: a creep guard AI may cancel the order again). Logs the evidence: guards in range, guards that',
            '// were already attacking, whether the damage arrived (life drop = damage event fired), attacker distance to the nearest guard.',
            'function TT_YesNo takes boolean b returns string', '    if b then', '        return "yes"', '    endif', '    return "no"', 'endfunction',
            'function TT_GuardTry takes unit o, string nm returns nothing', '    local group g = CreateGroup()', '    local group hit = CreateGroup()', '    local unit u', '    local unit d',
            '    local integer n = 0', '    local integer busy = 0', '    local integer k = 0', '    local real l0 = GetWidgetLife(o)', '    local real dmin = 99999.0', '    local boolean dmg',
            '    if BlzIsUnitInvulnerable(o) or IsUnitPaused(o) then',
            '        call TT_Res(2, nm + " :: objective invulnerable or paused at test time (damage cannot arrive)")',
            '        call DestroyGroup(g)', '        call DestroyGroup(hit)', '        set g = null', '        set hit = null', '        return', '    endif',
            '    call TT_FarSpot(GetUnitX(o), GetUnitY(o))',
            "    set d = CreateUnit(gTTOwner, 'hfoo', gTTGX, gTTGY, 0.0)",
            '    call UnitDamageTarget(d, o, 1.0, true, false, ATTACK_TYPE_NORMAL, DAMAGE_TYPE_NORMAL, WEAPON_TYPE_WHOKNOWS)',
            '    set dmg = GetWidgetLife(o) < l0',
            '    loop', '        exitwhen k >= 6', '        call TriggerSleepAction(0.1)', '        set k = k + 1',
            '        call GroupEnumUnitsInRange(g, GetUnitX(o), GetUnitY(o), 1100.0, null)',
            '        loop', '            set u = FirstOfGroup(g)', '            exitwhen u == null', '            call GroupRemoveUnit(g, u)',
            '            if TT_UnitAlive(u) and IsUnitEnemy(u, gTTOwner) and not IsUnitType(u, UNIT_TYPE_STRUCTURE) and u != d then',
            '                if k == 1 then', '                    set n = n + 1',
            '                    set dmin = RMinBJ(dmin, SquareRoot((GetUnitX(u) - gTTGX) * (GetUnitX(u) - gTTGX) + (GetUnitY(u) - gTTGY) * (GetUnitY(u) - gTTGY)))', '                endif',
            '                if GetUnitCurrentOrder(u) == 851983 or GetUnitCurrentOrder(u) == 851971 then', '                    call GroupAddUnit(hit, u)', '                endif',
            '            endif', '        endloop', '    endloop',
            '    call RemoveUnit(d)', '    call SetWidgetLife(o, l0)',
            '    set k = CountUnitsInGroup(hit)',
            '    if k > 0 then',
            '        call TT_Res(1, nm + " :: " + I2S(k) + " of " + I2S(n) + " guard(s) took an attack order against the far attacker")',
            '    else',
            '        call TT_Res(3, nm + " :: no guard took an attack order (" + I2S(n) + " hostile units within 1100, damage event " + TT_YesNo(dmg) + ", attacker " + I2S(R2I(dmin)) + " from the nearest guard)")',
            '    endif',
            '    call DestroyGroup(g)', '    call DestroyGroup(hit)', '    set g = null', '    set hit = null', '    set u = null', '    set d = null', 'endfunction',
            # friendly_fire (runtime step): a player unit damages the guarded structure; no hostile unit may then target or
            # damage a unit of its own or an allied side, or any unit that is not on the player's side (e.g. a Neutral Hostile
            # guard hitting an enemy-player objective that has no alliance with Neutral Hostile)
            'function TT_FrName takes unit u returns string', '    return GetUnitName(u) + " (P" + I2S(GetPlayerId(GetOwningPlayer(u))) + ")"', 'endfunction',
            'function TT_FrBad takes unit a, unit b returns boolean',
            '    if a == null or b == null or a == b or IsUnitAlly(a, gTTOwner) then', '        return false', '    endif',
            '    return IsUnitAlly(b, GetOwningPlayer(a)) or not IsUnitAlly(b, gTTOwner)', 'endfunction',
            'function TT_FrEvent takes nothing returns boolean', '    local unit a', '    local unit b', '    local string w = ""',
            '    if not gTTFrOn then', '        return false', '    endif',
            '    if GetTriggerEventId() == EVENT_PLAYER_UNIT_ISSUED_TARGET_ORDER then',
            '        set a = GetTriggerUnit()', '        set b = GetOrderTargetUnit()',
            '        if GetIssuedOrderId() != 851983 and GetIssuedOrderId() != 851971 then', '            set b = null', '        endif', '        set w = "attack order"',
            '    else', '        set a = GetEventDamageSource()', '        set b = BlzGetEventDamageTarget()', '        set w = "damage"', '    endif',
            '    if TT_FrBad(a, b) then', '        set gTTFrN = gTTFrN + 1',
            '        if gTTFrN <= 3 then', '            set gTTFrMsg = gTTFrMsg + w + " " + TT_FrName(a) + " -> " + TT_FrName(b) + "; "', '        endif', '    endif',
            '    set a = null', '    set b = null', '    return false', 'endfunction',
            'function TT_FrInit takes nothing returns nothing', '    local integer i = 0',
            '    if gTTFrT != null then', '        return', '    endif', '    set gTTFrT = CreateTrigger()',
            '    loop', '        exitwhen i >= bj_MAX_PLAYER_SLOTS',
            '        call TriggerRegisterPlayerUnitEvent(gTTFrT, Player(i), EVENT_PLAYER_UNIT_ISSUED_TARGET_ORDER, null)',
            '        call TriggerRegisterPlayerUnitEvent(gTTFrT, Player(i), EVENT_PLAYER_UNIT_DAMAGED, null)', '        set i = i + 1', '    endloop',
            '    call TriggerAddCondition(gTTFrT, Condition(function TT_FrEvent))', 'endfunction',
            '// a player footman next to the structure hits it every 0.5 s for up to 6 s (max 10 s per step), every order and damage is watched',
            'function TT_FriendlyFire takes unit o, string nm returns nothing', '    local unit d', '    local real l0 = GetWidgetLife(o)', '    local integer k = 0',
            '    call TT_FrInit()', '    set gTTFrN = 0', '    set gTTFrMsg = ""', '    set gTTFrObj = o',
            "    set d = CreateUnit(gTTOwner, 'hfoo', GetUnitX(o) + 300.0, GetUnitY(o), 180.0)",
            '    call BlzSetUnitMaxHP(d, 100000)', '    call SetWidgetLife(d, 100000.0)', '    set gTTFrOn = true',
            '    loop', '        exitwhen k >= 12', '        call UnitDamageTarget(d, o, 1.0, true, false, ATTACK_TYPE_NORMAL, DAMAGE_TYPE_NORMAL, WEAPON_TYPE_WHOKNOWS)',
            '        call SetWidgetLife(o, l0)', '        call TriggerSleepAction(0.5)', '        set k = k + 1', '    endloop',
            '    set gTTFrOn = false', '    call RemoveUnit(d)', '    call SetWidgetLife(o, l0)',
            '    if gTTFrN == 0 then', '        call TT_Res(1, nm + " :: no hostile unit targeted or damaged an own/allied/non-player unit in 6 s")',
            '    else', '        call TT_Res(3, nm + " :: " + I2S(gTTFrN) + " friendly-fire event(s): " + gTTFrMsg)', '    endif',
            '    set d = null', 'endfunction',
            'function TT_GuardResponse takes nothing returns nothing']
    for g in A.get('guardobj', []):
        nm = 'guard response %s' % g
        gen += ['    if %s != null and TT_UnitAlive(%s) then' % (g, g), '        call TT_Stage("%s", 10.0)' % nm,
                '        call TT_GuardTry(%s, "%s")' % (g, nm),
                '    else', '        call TT_Res(2, "%s :: objective missing or dead at test time")' % nm, '    endif']
        fn = 'friendly_fire %s' % g
        gen += ['    if %s != null and TT_UnitAlive(%s) then' % (g, g), '        call TT_Stage("%s", 10.0)' % fn,
                '        call TT_FriendlyFire(%s, "%s")' % (g, fn),
                '    else', '        call TT_Res(2, "%s :: objective missing or dead at test time")' % fn, '    endif']
    gen += ['endfunction']
    gen += ['function TT_VictoryGated takes nothing returns string', '    local string s = ""']
    for d in D:
        if d['kind'] == 'victory':
            gen += ['    if %s != null and TT_UnitAlive(%s) and (BlzIsUnitInvulnerable(%s) or IsUnitPaused(%s)) then' % ((d['unit'],) * 4), '        set s = s + "%s "' % d['unit'], '    endif']
    gen += ['    return s', 'endfunction']
    # sidequest_challenge (runtime step): count the living defenders of every side quest at the chosen difficulty
    import check_sidequest_challenge as SQ
    sq = [q for q in SQ.analyse(J) if not q['ok'] and (q['groups'] or q['site'])] if re.search(r'\bgDiff\b', J) else []
    gen += ['function TT_SQ_Hostile takes nothing returns boolean',
            '    local unit v = GetFilterUnit()',
            '    local boolean b = TT_UnitAlive(v) and not IsUnitType(v, UNIT_TYPE_STRUCTURE) and (IsUnitEnemy(v, Player(0)) or GetOwningPlayer(v) == Player(PLAYER_NEUTRAL_AGGRESSIVE))',
            '    set v = null', '    return b', 'endfunction',
            'function TT_SideQuests takes nothing returns nothing',
            '    local group g = CreateGroup()', '    local group a', '    local unit v', '    local integer n', '    local real hp',
            '    local integer mn', '    local real mh']
    for q in sq:
        gen += ['    call GroupClear(g)']
        for gv in q['groups']:
            gen += ['    set a = CreateGroup()', '    call GroupAddGroup(%s, a)' % gv, '    call GroupAddGroup(a, g)', '    call DestroyGroup(a)']
        if q['site']:
            gen += ['    set a = CreateGroup()', '    call GroupEnumUnitsInRange(a, %.1f, %.1f, 900.0, Filter(function TT_SQ_Hostile))' % q['site'], '    call GroupAddGroup(a, g)', '    call DestroyGroup(a)']
        gen += ['    set n = 0', '    set hp = 0.0', '    loop', '        set v = FirstOfGroup(g)', '        exitwhen v == null', '        call GroupRemoveUnit(g, v)',
                '        if TT_UnitAlive(v) and not IsUnitType(v, UNIT_TYPE_STRUCTURE) then', '            set n = n + 1', '            set hp = hp + GetUnitState(v, UNIT_STATE_MAX_LIFE)', '        endif', '    endloop',
                '    set mn = 2', '    set mh = 0.0',
                '    if gDiff == 1 then', '        set mn = 3', '        set mh = 1200.0', '    elseif gDiff >= 2 then', '        set mn = 5', '        set mh = 2000.0', '    endif',
                '    if n >= mn and hp >= mh then', '        set gTTOk = gTTOk + 1', '        call TT_Log("OK sidequest_challenge %s: " + I2S(n) + " defenders, " + I2S(R2I(hp)) + " HP at difficulty " + I2S(gDiff))' % jstr(q['title']),
                '    else', '        set gTTFail = gTTFail + 1', '        call TT_Log("FAIL sidequest_challenge %s: only " + I2S(n) + " defenders, " + I2S(R2I(hp)) + " HP at difficulty " + I2S(gDiff) + " (needs " + I2S(mn) + " units, " + I2S(R2I(mh)) + " HP)")' % jstr(q['title']),
                '    endif']
    gen += ['    call DestroyGroup(g)', '    set g = null', '    set a = null', 'endfunction']
    gen += ['function TT_Static takes nothing returns nothing'] + ['    call TT_Log("static: not auto-testable: %s")' % jstr(u) for u in A['untestable']] + ['    call TT_Log("static: MISSION BUG: %s")' % jstr(u) for u in A.get('mission_bugs', [])]
    gen += ['    set gTTTName[%d] = "%s"' % (i, cb) for i, cb in enumerate(timers)]
    _dead_set = set(A.get('dead_timers', []))
    gen += ['    set gTTUnitCov[%d] = true' % i for i, cb in enumerate(timers) if any(cb.startswith(px) for px in A.get('unit_cov', []))]
    gen += ['    set gTTCleanup[%d] = true' % i for i, cb in enumerate(timers) if cb in cleanup]
    _ff_modes, _ff_errors = FF.analyse(_ff_source, A.get('drive', ''), timers)
    if _ff_errors:
        raise ValueError('fastforward_timers: ' + '; '.join(_ff_errors))
    gen += ['    call TT_Log("static: fast-forward preserves defeat timer %s until victory")' % cb
            for cb in timers if _ff_modes.get(cb)]
    gen += ['    set gTTDeadTimer[%d] = true' % i for i, cb in enumerate(timers) if cb in _dead_set] + ['endfunction']
    gen += ['function TT_CleanupDispatch takes integer i returns nothing']
    _cg = globals_of(J)
    if 'DF_Expire' in timers and 'DF_Expire' in cleanup and _cg.get('gDFCount') == ('integer', False):
        _di = timers.index('DF_Expire')
        gen += [
            '    if i == %d then' % _di,
            '        call TT_CleanReport(i, "; death fallbacks played: " + I2S(gDFCount), gDFCount > gTTCleanStarted[i])',
            '        return',
            '    endif',
        ]
    gen += ['    call TT_CleanReport(i, "", false)', 'endfunction']

    # natives used: UnitAlive must be declared
    decl = ''   # avoid top-level native declarations: WE emits InitGlobals before the header custom script
    m = re.search(r'^endglobals\n', J, re.M)
    driver = DRIVER
    extended = [i for i, t in enumerate(T) if t['hold'] and (t.get('carriers') or t.get('completion_hold'))]
    if extended:
        HG = globals_of(J)
        J = re.sub(r'^endglobals', lambda _m: '    hashtable gTTHoldData = null\n    boolean gTTHoldProgress = false\nendglobals', J, count=1, flags=re.M)
        m = re.search(r'^endglobals\n', J, re.M)
        place = ['function TT_HoldPlace takes integer i returns nothing']
        start = ['function TT_HoldStart takes integer i returns nothing',
                 '    if gTTHoldData == null then', '        set gTTHoldData = InitHashtable()', '    endif',
                 '    set gTTHoldProgress = false']
        track = ['function TT_HoldTrack takes integer i returns nothing']
        done = ['function TT_HoldCompleted takes integer i returns boolean']
        result = ['function TT_HoldResult takes integer i returns integer']
        # result: 1 = verified success, 3 = missing completion/progress, 0 = keep the default result
        for i in extended:
            t = T[i]
            carriers = [c for c in t.get('carriers', []) if c != A['probe']]
            if carriers:
                place.append('    if i == %d then' % i)
                for c in carriers:
                    place += ['        if TT_UnitAlive(%s) then' % c,
                              '            call SetUnitX(%s, gTTX[i])' % c,
                              '            call SetUnitY(%s, gTTY[i])' % c,
                              '        endif']
                place.append('    endif')
            numeric = []
            if t.get('carriers'):
                for a_ in dict.fromkeys(t.get('acc', [])):
                    if a_ in HG and not HG[a_][1] and HG[a_][0] in ('integer', 'real'):
                        numeric.append(a_)
            if numeric:
                start.append('    if i == %d then' % i)
                track.append('    if i == %d then' % i)
                for j, a_ in enumerate(numeric):
                    conv = 'I2R(%s)' % a_ if HG[a_][0] == 'integer' else a_
                    start.append('        call SaveReal(gTTHoldData, %d, %d, %s)' % (i, j, conv))
                    track += ['        if %s != LoadReal(gTTHoldData, %d, %d) then' % (conv, i, j),
                              '            set gTTHoldProgress = true',
                              '        endif']
                start.append('    endif')
                track.append('    endif')
            if t.get('completion_hold'):
                done += ['    if i == %d then' % i, '        return TT_Guard(i)', '    endif']
                result += ['    if i == %d then' % i,
                           '        if TT_Guard(i) then', '            return 1', '        endif',
                           '        return 3', '    endif']
            elif numeric:
                result += ['    if i == %d then' % i,
                           '        if gTTHoldProgress then', '            return 1', '        endif',
                           '        if gTTVictory > 0 then', '            return 0', '        endif',
                           '        return 3', '    endif']
        place.append('endfunction')
        start.append('endfunction')
        track.append('endfunction')
        done += ['    return false', 'endfunction']
        result += ['    return 0', 'endfunction']
        gen += place + start + track + done + result

        changes = [
            ('            call TT_Move(gTTProbe, gTTX[i], gTTY[i])\n            call TT_Announce(i, TT_HOLDMAX)',
             '            call TT_HoldStart(i)\n            call TT_Move(gTTProbe, gTTX[i], gTTY[i])\n            call TT_HoldPlace(i)\n            call TT_Announce(i, TT_HOLDMAX)'),
            ('                exitwhen gTTVictory > 0 or t >= TT_HOLDMAX\n',
             '                call TT_HoldTrack(i)\n'
             '                exitwhen gTTVictory > 0 or t >= TT_HOLDMAX or TT_HoldCompleted(i)\n'),
            ('                call SetUnitX(gTTProbe, gTTX[i])\n                call SetUnitY(gTTProbe, gTTY[i])\n            endloop\n',
             '                call SetUnitX(gTTProbe, gTTX[i])\n                call SetUnitY(gTTProbe, gTTY[i])\n                call TT_HoldPlace(i)\n            endloop\n'),
            ('            if gTTVictory > 0 or gTTEvents > ev then\n                call TT_Res(1, gTTName[i] + " :: held " + I2S(R2I(t)) + " s")',
             '            if TT_HoldResult(i) == 3 then\n'
             '                call TT_Res(3, gTTName[i] + " :: held " + I2S(R2I(t)) + " s without expected progress or completion")\n'
             '            elseif TT_HoldResult(i) == 1 or gTTVictory > 0 or gTTEvents > ev then\n'
             '                call TT_Res(1, gTTName[i] + " :: held " + I2S(R2I(t)) + " s")'),
            ('            call TT_Res(1, gTTName[i] + " :: passed by the stage drive (chain reached its last stage)")',
             '            if gTTHold[i] and gTTHasGuard[i] and not TT_Guard(i) then\n'
             '                call TT_Res(3, gTTName[i] + " :: hold completion flag is not set after the stage drive")\n'
             '            else\n'
             '                call TT_Res(1, gTTName[i] + " :: passed by the stage drive (chain reached its last stage)")\n'
             '            endif'),
        ]
        for old, new in changes:
            if driver.count(old) != 1:
                raise AssertionError('hold driver patch point missing: ' + old)
            driver = driver.replace(old, new, 1)
    lib = LIB.replace('gTTH, GetHandleId', 'gTTH, GetHandleId')
    lib = lib.replace('// TT_GENERATED_DEFEAT_TIMER_MODE', FF.classifier_jass(timers, _ff_modes), 1)
    J = J[:m.end()] + decl + lib + '\n'.join(gen) + '\n' + driver + J[m.end():]
    # native decl must come before functions: move 'native' line right after endglobals (already)
    # 4) start driver at the end of main
    mm = re.search(r'^function main takes nothing returns nothing\n.*?^endfunction', J, re.M | re.S)
    body = mm.group(0); body = body[:body.rfind('endfunction')] + '    call TT_Start()\nendfunction'
    J = J[:mm.start()] + body + J[mm.end():]
    if A.get('drive'):
        J = J.rstrip('\n') + '\n// ---- trigger test: mission stage drive (' + A.get('drive_name', 'drive') + ')\n' + A['drive'].replace('\r\n', '\n').strip('\n') + '\n'
    else:
        J = J.rstrip('\n') + '\n// ---- trigger test: no-op stage drive stubs (TT_HASDRIVE = false)\nfunction TestStageRead takes nothing returns nothing\nendfunction\nfunction TestStageDrive takes nothing returns nothing\nendfunction\n'
    return J, timers

def pjass(J):
    tmp = tempfile.mkdtemp(); p = os.path.join(tmp, 'war3map.j'); open(p, 'w').write(J)
    ext = os.path.join(R, 'external')
    pj = os.path.join(ext, 'pjass', 'pjass') if os.path.exists(os.path.join(ext, 'pjass', 'pjass')) else 'pjass'
    jd = os.path.join(ext, 'jass') if os.path.exists(os.path.join(ext, 'jass', 'common.j')) else os.path.join(ext, 'jass')
    r = subprocess.run([pj, os.path.join(jd, 'common.j'), os.path.join(jd, 'Blizzard.j'), p], capture_output=True, text=True)
    return r.returncode == 0, (r.stdout + r.stderr).strip()

def multiplayer_form(map_path):
    """True when the Design Note next to the map declares a multiplayer GAME_FORM (issue #12)."""
    import glob
    d = os.path.dirname(os.path.abspath(map_path))
    for n in sorted(glob.glob(os.path.join(d, 'Design_Note*.md'))):
        try: txt = open(n, encoding='utf8', errors='replace').read()
        except Exception: continue
        m = re.search(r'^\s*GAME_FORM:\s*([^\n:]*)', txt, re.M)
        if m:
            v = m.group(1).lower()
            return any(k in v for k in ('coop', 'competitive', 'survival', 'hybrid', 'multiplayer', 'moba', 'pvp')) and 'singleplayer' not in v
    return False

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('map'); ap.add_argument('--out'); ap.add_argument('--variant', default='main', choices=['main', 'defeat'])
    ap.add_argument('--logdir', help='results folder under CustomMapData (default: the project = map name); file trigger_<variant>_results.txt'); ap.add_argument('--project', help='project name = results folder shared with the unit test (gen_testmap.py --project)'); ap.add_argument('--scale', default='0.05'); ap.add_argument('--tscale', type=float, default=0.25); ap.add_argument('--holdmax', type=float, default=10.0, help='max wait of a hold zone (capped at 10 s: no test step waits longer)'); ap.add_argument('--title'); ap.add_argument('--mission', help='mission display name (default: w3i map name)'); ap.add_argument('--chapter', type=int, help='chapter number (default: from file/map name if present)'); ap.add_argument('--check', action='store_true')
    ap.add_argument('--plan', help='write the analysis (targets, deaths, untestable) as JSON')
    ap.add_argument('--difficulty', type=int, default=1, choices=[0, 1, 2, 3], help='answer of the in-game difficulty dialog (DS_Show): 0 Easy .. 3 Brutal')
    ap.add_argument('--drive', help='JASS file with TestStageDrive/TestStageRead that fast-forwards the mission stage chain (default: <map>.ttdrive.j next to the map)')
    ap.add_argument('--drive-steps', type=int, default=0, help='max stage-drive steps (0 = auto-size from the .ttdrive.j file, minimum 32)')
    ap.add_argument('--unit-covered', action='append', default=[], help='timer callback name prefix whose effect the unit test covers (e.g. FF_): not fired = info, not WATCH')
    ap.add_argument('--visibility', default='auto', choices=['auto', 'protected', 'full'], help='spoiler protection: protected (campaign default, exact -spoiler toggles visibility), full (multiplayer custom map: visible from the start, no spoiler command), auto (full when the Design Note GAME_FORM is multiplayer)')
    a = ap.parse_args()
    fullvis = a.visibility == 'full' or (a.visibility == 'auto' and multiplayer_form(a.map))
    if fullvis: print('  visibility: full from the start (multiplayer custom map test, no spoiler protection)')
    data = open(a.map, 'rb').read(); m = MPQ(data)
    J = m.read('war3map.j').decode('utf8', 'replace'); A = analyse(J.replace('\r\n', '\n'), m.read('war3map.w3a'))
    base = os.path.splitext(os.path.basename(a.map))[0]
    drv = a.drive or os.path.join(os.path.dirname(os.path.abspath(a.map)), base + '.ttdrive.j')
    if os.path.isfile(drv):
        A['drive'] = open(drv, encoding='utf8').read(); A['drive_name'] = os.path.basename(drv)
        for fn in ('TestStageDrive', 'TestStageRead'):
            if not re.search(r'^function\s+%s\s+takes\s+nothing' % fn, A['drive'], re.M): sys.exit('drive file %s lacks function %s takes nothing' % (drv, fn))
        print('  stage drive:', drv)
    elif a.drive: sys.exit('drive file not found: ' + a.drive)
    A['unit_cov'] = a.unit_covered
    # the real caster type (a unit type that has the ability) and a realistic cast range (0.8 x aran)
    try:
        import objread
        UU = objread.read(m.read('war3map.w3u'), False) if m.read('war3map.w3u') else {}
        AA = objread.read(m.read('war3map.w3a'), True) if m.read('war3map.w3a') else {}
        for d in A.get('instkill', []):
            for uid, (ub, um) in UU.items():
                ab = ','.join(str(v) for f in ('uabi', 'uhab') for v in (um.get(f, {}) or {}).values()) if isinstance(um.get('uabi', um.get('uhab')), dict) else ','.join(str(um.get(f, '')) for f in ('uabi', 'uhab'))
                if d['abil'] in ab.split(','): d['ctype'] = uid; break
            ar = (AA.get(d['abil'], (None, {}))[1] or {}).get('aran')
            if isinstance(ar, dict) and ar: ar = list(ar.values())[0]
            try: d['rng'] = max(150.0, 0.8 * float(ar))
            except Exception: d['rng'] = 300.0
    except Exception as e: A['notes'].append('caster type lookup failed: %s' % e)
    # a stage drive that kills an objective by script proves nothing about the ability that should do it
    A['drive_kills'] = []
    if A.get('drive'):
        FBm = {mm.group(1): mm.group(0) for mm in re.finditer(r'^function (\w+) takes.*?^endfunction', J, re.S | re.M)}
        for d in A.get('instkill', []):
            killers = [f for f, b in FBm.items() if 'KillUnit(' in b and re.search(r'\b%s\b' % re.escape(d['group']), b)]
            for f in killers:
                if re.search(r'\bcall\s+%s\s*\(' % f, A['drive']):
                    A['drive_kills'].append('%s calls %s, which kills %s by script - drive the stage with the real %s cast' % (A.get('drive_name'), f, d['group'], d['abil']))
    mission = a.mission or read_map_name(m) or base
    chapter = a.chapter if a.chapter is not None else chapter_of(a.map, mission)
    mission = re.sub(r'^(?:chapter|ch)[ _\-.]*\d+\s*[:\-]\s*', '', mission, flags=re.I)
    if a.out and os.path.isdir(a.out): a.out = os.path.join(a.out, test_file(mission, a.variant, chapter))
    title = a.title or test_name(mission, a.variant, chapter)
    if a.out and 'ChapterTest' not in os.path.basename(a.out): print('WARN output file name should contain ChapterTest, e.g.', test_file(mission, a.variant, chapter))
    logdir = a.logdir or a.project or re.sub(r'[^A-Za-z0-9_]', '', base.split('_ChapterTest')[0]) or 'TriggerTest'   # project folder (one level: CustomMapData\\<Project>\\)
    if ds_autochoose(J.replace('\r\n', '\n'), a.difficulty)[1]:
        A['untestable'] = [u for u in A['untestable'] if u != 'dialog button in DS_Show']
        print('  note: difficulty dialog (DS_Show) is answered by the test map (--difficulty %d)' % a.difficulty)
    print('probe %s (distance fn %s); %d targets, %d death triggers, %d not auto-testable' % (A['probe'], A['distfn'], len(A['targets']), len(A['deaths']), len(A['untestable'])))
    for t in A['targets']: print('  target %-7s %-40s guard=%s pre=%s hold=%s' % (t['kind'], t['name'] + ('' if t.get('inst') is None else ' #%d' % t['inst']), t['guards'], t['pre'], t['hold']))
    for d in A['deaths']: print('  death   ', d['name'])
    for n in A['notes']: print('  note    ', n)
    for u in A['untestable']: print('  WATCH not auto-testable:', u)
    for d in A.get('instkill', []): print('  instkill %s (%s %s, order %s, handler %s, radius %s, %dx, caster %s from %.0f): real cast on EACH unit of %s, each must die' % (d['abil'], d['base'], d['otype'], d['order'], d['fn'], d['r'], d.get('n', 1), d.get('ctype', '-'), d.get('rng', 0), d['group']))
    for u in A.get('mission_bugs', []): print('  MISSION BUG (static, report to author, harness works around it):', u)
    if a.plan: json.dump(A, open(a.plan, 'w'), indent=1)
    Jn = J.replace('\r\n', '\n'); nb, nw = estimate(Jn, A, float(a.scale), a.tscale, 0.5, 1.5, a.holdmax)
    ob, ow = estimate(Jn, dict(A, targets=[dict(t, kind='prox') if t['kind'] == 'gate' else t for t in A['targets']]), 0.1, 1.0, 2.0, 6.0, 240.0)
    db, dw = estimate(Jn, A, float(a.scale), a.tscale, 0.5, 1.5, a.holdmax, 'defeat')
    print('ESTIMATE main run: best %.0f s / worst %.0f s game time (baseline settings: best %.0f s / worst %.0f s) -> speedup x%.1f best, x%.1f worst; '
          'defeat run best %.0f s / worst %.0f s; game speed fastest adds about x1.3-1.7 real time' % (nb, nw, ob, ow, ob / max(nb, 1), ow / max(nw, 1), db, dw))
    if a.check and 'TT_Start' in J:
        print('INFO map is already a trigger test variant - skipping trigger_test_gen')
        print('RESULT OK (0 targets, 0 deaths, 0 not auto-testable)')
        sys.exit(0)
    try:
        import objread
        A['altar_types'] = revive_altar_types(objread.read(m.read('war3map.w3u'), False) if m.read('war3map.w3u') else {})
    except Exception as e:
        A['notes'].append('revive altar type lookup failed: %s' % e)
    try:
        import objread
        _ru = objread.read(m.read('war3map.w3u'), False) if m.read('war3map.w3u') else {}
    except Exception as e:
        raise SystemExit('FAIL hero revive: cannot read unit object data: %s' % e)
    A['revive_timing'] = revive_timing_data(_ru, [(n, m.read(n)) for n in ('war3mapMisc.txt', 'war3mapSkin.txt')])
    for _note in A['revive_timing']['notes']:
        print('  WARN', _note)
    res = []
    for variant in (['main', 'defeat'] if a.check else [a.variant]):
        TJ, timers = build_script(J, A, variant, title, logdir, a.scale, a.holdmax, a.tscale, diff=a.difficulty, fullvis=fullvis, drivesteps=a.drive_steps)
        TJ, _dlg = auto_dialogs(TJ)
        if _dlg: print('  auto test: dialogs closed automatically (no player choice):', ', '.join(_dlg))
        ok, msg = pjass(TJ)
        if not ok: res.append('FAIL pjass (%s): %s' % (variant, msg[-600:]))
        import check_stall_watchdog as SW
        _k, _b = SW.check(TJ); res += ['FAIL stall watchdog (%s): %s' % (variant, b) for b in _b]
        res += ['FAIL step wait cap (%s): %s' % (variant, b) for b in wait_caps(TJ)]
        import check_fastforward_timers as FFC
        res += ['FAIL fastforward_timers (%s): %s' % (variant, b) for b in FFC.check(TJ, source=J.replace('\r\n', '\n'), drive=A.get('drive', ''))]
        if a.out and not a.check:
            files = {}
            for n in m.read('(listfile)').decode('utf8', 'replace').split():
                d = m.read(n)
                if d is not None: files[n] = d
            import hashlib
            files['war3map.j'] = TJ.encode('utf8'); files['_rolled'] = True
            # Drop stale editor trigger data so write_mpq regenerates war3map.wtg/wct from TJ
            files.pop('war3map.wtg', None)
            files.pop('war3map.wct', None)
            files['war3mapImported\\vwf_test_meta.json'] = json.dumps({
                'kind': 'trigger_test',
                'variant': variant,
                'source_map': os.path.basename(a.map),
                'source_sha256': hashlib.sha256(data).hexdigest(),
            }, indent=1).encode('utf-8')
            from mpq import write_mpq
            import map_author as MA
            pre = data[:512] if data[:4] == b'HM3W' else b''
            source_files = dict(files)
            source_headers = MA.headers(source_files)
            source_record = MA.P.record_from_wc3_files(files)
            desc = 'Automatic %s trigger test. Starts the mission sequence and records the results.' % variant
            if desc == source_headers['description'].strip():
                desc += ' Regenerated test.'
            recommended = '1 tester (automatic %s trigger test)' % variant
            if recommended == source_headers['players'].strip():
                recommended += ', rebuilt'
            MA.set_headers(files, dict(name=title, author=MA.author_for(a.out), description=desc, players=recommended))
            files[MA.DERIVED] = json.dumps({
                'kind': 'trigger_test',
                'source_sha256': hashlib.sha256(data).hexdigest(),
                'source_headers': source_headers,
                'source_prompt_ids': [q.get('id') for q in (source_record or {}).get('prompts', [])],
            }, indent=1).encode('utf8')
            pre = set_header_name(pre, title)
            write_mpq(a.out, files, prefix=pre); print('wrote', a.out, '(%s, %d timer callbacks wrapped)' % (variant, len(timers)))
            import check_jass_calls as CJC
            _jf, _jw = CJC.check_path(a.out)
            res += ['FAIL jass_calls: ' + x for x in _jf]
            import check_game_end_at_start as GE
            ge = GE.check(a.out)
            if ge: res.append('FAIL game end at start: %s' % ge)
            import check_doodads_present as CDP
            _dpe, _dpi = CDP.check(a.out)
            res += ['FAIL ' + e for e in _dpe]
            import check_editor_files as CEF
            res += ['FAIL ' + e for e in CEF.check(a.out, forced='test')]
            nm, bad = check_test_name(a.out); print('map name:', nm)
            res += ['FAIL test name: ' + b for b in bad if 'file name' not in b] + ['WATCH test name: ' + b for b in bad if 'file name' in b]
    if not A['probe']: res.append('FAIL no probe hero found')
    res += ['FAIL drive script-kill: ' + x for x in A.get('drive_kills', [])]
    if not A['deaths'] and not any(t['hold'] for t in A['targets']): res.append('WATCH no victory trigger found statically')
    if re.search(r'\bCustomDefeatBJ\s*\(', J) and not any(d['kind'] == 'defeat' for d in A['deaths']):
        res.append('FAIL defeat run cannot drive a defeat: CustomDefeatBJ exists but no death trigger reaches it')
    if nw > 1800: res.append('WATCH estimated worst-case main run %.0f s > 30 min' % nw)
    print('RESULT %s (%d targets, %d deaths, %d not auto-testable)%s' % ('FAIL' if any(r.startswith('FAIL') for r in res) else 'OK', len(A['targets']), len(A['deaths']), len(A['untestable']),
          ''.join('\n  ' + r for r in res)))
    sys.exit(1 if any(r.startswith('FAIL') for r in res) else 0)
if __name__ == '__main__': main()
