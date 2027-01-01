#!/usr/bin/env python3
"""selftest: exact -spoiler toggle in generated trigger/AI test scripts; old argument forms FAIL.

Known-good: the trigger-test generator's TT_Chat/TT_ShowHint and an injected AI observation harness start
protected/black and toggle protected -> visible -> protected on the exact command.
Known-bad (each asserted separately): every old argument form in either generated script, an argument-form
handler, a reveal-only handler, mismatched defaults, a missing fog toggle, and a delivery README or current
documentation/code surface that still names an argument form.
"""
import os
import re
import subprocess
import sys
import tempfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
sys.path[:0] = [
    os.path.join(ROOT, 'tools'),
    os.path.join(ROOT, 'tools', 'wc3'),
    os.path.join(ROOT, 'tools', 'lib', 'wc3'),
]

import ai_observation_test as AIT
import check_stall_watchdog as SW
import check_test_results as CTR
import deliver
from mpq import write_mpq

OLD_FORMS = ('-spoiler on', '-spoiler off', '-spoiler on/off', '-spoiler off/on', '-SPOILER ON', '-spoiler  off')
FAILURES = []


def need(cond, msg):
    if not cond:
        FAILURES.append(msg)
        print('FAIL', msg)


def function_text(path, name):
    src = open(os.path.join(ROOT, path), encoding='utf-8').read()
    m = re.search(r'^function %s takes.*?^endfunction' % name, src, re.S | re.M)
    assert m, (path, name)
    return m.group(0)


def trigger_script(protected='true', fullvis='false'):
    return ('globals\n'
            '    boolean gTTSpoiler = %s\n'
            '    boolean gTTFullVis = %s\n'
            'endglobals\n' % (protected, fullvis)
            + function_text('tools/wc3/mission_testmap/gen_trigger_test.py', 'TT_ShowHint') + '\n'
            + function_text('tools/wc3/mission_testmap/gen_trigger_test.py', 'TT_Chat') + '\n')


def ai_script():
    cfg = {
        'ai': 'Player(1)', 'passive': ['Player(0)'], 'hall': (0, 0), 'target': (1000, 0),
        'target_name': 'base', 'cps': [('mid', 500, 0)], 'planned': [(60, 4, 'grunts')],
        'mission': 'Example', 'diff_name': 'Normal', 'script': 'ai.j',
        'start_ai': 'call StartMeleeAI(Player(1), "ai.j")',
        'globals_anchor': '    integer gExample = 0\n',
        'insert_before': 'function MissionStart takes nothing returns nothing',
    }
    base = ('globals\n    integer gExample = 0\nendglobals\n'
            'function MissionStart takes nothing returns nothing\nendfunction\n')
    return AIT.inject(base, cfg)


def old_errors(script):
    return [e for e in SW.spoiler_command_errors(script) if 'old argument form' in e]


def main():
    tt = trigger_script()
    ai = ai_script()

    # Known-good generated handlers: protected default, exact toggle both ways, no argument form.
    need(SW.spoiler_command_errors(tt) == [], 'trigger toggle known-good flagged: %r' % SW.spoiler_command_errors(tt))
    need(SW.spoiler_command_errors(trigger_script('false', 'true')) == [],
         'fully visible trigger test defaults flagged')
    need(SW.spoiler_command_errors(ai) == [], 'AI toggle known-good flagged: %r' % SW.spoiler_command_errors(ai))
    kind, bad = SW.check(ai)
    need(kind == 'ai-observation' and bad == [], 'AI harness check: kind=%r bad=%r' % (kind, bad))
    need('boolean gAITProtected = true' in ai, 'AI harness does not start protected')

    # Every old argument form FAILs in either generated script, even only in a comment/hint/log line.
    for label, script in (('trigger', tt), ('AI', ai)):
        for form in OLD_FORMS:
            errs = old_errors(script + '// hint: %s\n' % form)
            need(len(errs) == 1 and 'spoiler_command' in errs[0],
                 '%s script with %r: expected one spoiler_command FAIL, got %r' % (label, form, errs))

    # An argument-form handler is not accepted as the command.
    errs = SW.spoiler_command_errors(tt.replace('s == "-spoiler"', 's == "-spoiler on"', 1))
    need(any('old argument form' in e for e in errs), 'argument-form TT handler not flagged: %r' % errs)
    need(any('does not accept the exact -spoiler toggle' in e for e in errs),
         'argument-form TT handler accepted as exact toggle: %r' % errs)

    # Reveal-only handlers (second use does not re-hide) FAIL for both harnesses.
    errs = SW.spoiler_command_errors(tt.replace('set gTTSpoiler = true', 'set gTTSpoiler = false', 1))
    need(len(errs) == 1 and 'not a protected -> visible -> protected toggle' in errs[0],
         'reveal-only TT handler: %r' % errs)
    errs = SW.spoiler_command_errors(ai.replace('set gAITProtected = true', 'set gAITProtected = false', 1))
    need(any('not a protected -> visible -> protected toggle' in e for e in errs),
         'reveal-only AI handler: %r' % errs)

    # Defaults must agree with the visibility mode.
    for protected, fullvis in (('false', 'false'), ('true', 'true')):
        errs = SW.spoiler_command_errors(trigger_script(protected, fullvis))
        need(len(errs) == 1 and 'default must be protected/black' in errs[0],
             'TT defaults protected=%s fullvis=%s: %r' % (protected, fullvis, errs))
    errs = SW.spoiler_command_errors(ai.replace('boolean gAITProtected = true', 'boolean gAITProtected = false', 1))
    need(any('must start spoiler-protected/black' in e for e in errs), 'AI visible default: %r' % errs)

    # Fog/black-mask must switch both ways.
    errs = SW.spoiler_command_errors(tt.replace('call FogMaskEnable(true)', '', 1))
    need(any('FogMaskEnable(true)' in e for e in errs), 'missing fog re-enable not flagged: %r' % errs)

    # check_test_results applies the same rule to a shipped trigger-test map file.
    with tempfile.TemporaryDirectory() as tmp:
        for label, extra, want_old in (('good', '', False), ('old', '// -spoiler off\n', True)):
            script = ('globals\n    constant string TT_FILE = "Example\\\\trigger_main_results.txt"\n'
                      '    boolean gTTSpoiler = true\n    boolean gTTFullVis = false\nendglobals\n'
                      + function_text('tools/wc3/mission_testmap/gen_trigger_test.py', 'TT_ShowHint') + '\n'
                      + function_text('tools/wc3/mission_testmap/gen_trigger_test.py', 'TT_Chat') + '\n'
                      + 'function TT_Path takes nothing returns string\n'
                      + '    return "CustomMapData\\\\" + TT_FILE\nendfunction\n' + extra)
            path = os.path.join(tmp, label + '_ChapterTest_MainRun.w3x')
            write_mpq(path, {'war3map.j': script.encode('utf-8')}, raw=True)
            fails, _info, _parts = CTR.check(path)
            spoiler_fails = [f for f in fails if f.startswith('spoiler_command:')]
            need(bool(spoiler_fails) == want_old,
                 'check_test_results %s map spoiler fails: %r' % (label, spoiler_fails))

    # Delivery README names the one toggle command, first/second use, and no argument form.
    readme = deliver.build_tests_readme(['/tmp/Example_ChapterTest_MainRun.w3x'])
    need(readme.count('-spoiler') == 1 and 'Toggle visibility' in readme
         and 'first use shows everything' in readme and 'second use restores spoiler protection' in readme,
         'delivery README toggle wording: %r' % readme)
    need(not SW.OLD_SPOILER_ARGUMENT.search(readme), 'delivery README names an old argument form')

    # Current documentation/code surfaces name no argument form. Historical CHANGELOG/feedback/output and
    # this known-bad fixture file are excluded; tracked files only, so local untracked work is not judged.
    tracked = subprocess.run(['git', 'ls-files'], cwd=ROOT, capture_output=True, text=True)
    names = tracked.stdout.splitlines() if tracked.returncode == 0 else []
    surfaces = [n for n in names
                if n.startswith(('docs/', 'skills/', 'templates/', 'examples/', 'tools/'))
                or n in ('README.md', 'START_PROMPT.md', 'AGENTS.md')]
    offenders = []
    for name in surfaces:
        if name == 'tools/wc3/selftest_spoiler_toggle.py':
            continue
        text = open(os.path.join(ROOT, name), encoding='utf-8', errors='replace').read()
        if SW.OLD_SPOILER_ARGUMENT.search(text):
            offenders.append(name)
    need(not offenders, 'current surfaces still name an old argument form: %r' % offenders)

    print('RESULT selftest_spoiler_toggle: %s (%d FAIL)' % ('FAIL' if FAILURES else 'PASS', len(FAILURES)))
    return 1 if FAILURES else 0


if __name__ == '__main__':
    sys.exit(main())
