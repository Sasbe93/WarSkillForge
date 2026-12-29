#!/usr/bin/env python3
"""Regression selftest (#133): fast-forward expires phase timers and preserves long defeat timers before victory.

Run from the repository root:
  python3 tools/wc3/selftest_fastforward_timers.py
"""
import os
import re
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path[:0] = [HERE, os.path.join(HERE, "mission_testmap")]
import gen_trigger_test as G  # noqa: E402
import check_fastforward_timers as F  # noqa: E402

HEAD = """globals
    timer gPhaseTimer = null
    timer gDefeatTimer = null
    trigger gDefeatTrigger = null
    trigger gLocalHolder = null
    integer gPhase = 0
    constant real DEFEAT_DELAY = 2.0
endglobals
function Lose takes nothing returns nothing
    call CustomDefeatBJ(Player(0), "Time is up")
endfunction
"""
START = """
function main takes nothing returns nothing
    set gPhaseTimer = CreateTimer()
    set gDefeatTimer = CreateTimer()
    set gDefeatTrigger = CreateTrigger()
    call TriggerAddAction(gDefeatTrigger, function Lose)
    call TimerStart(gPhaseTimer, 30.0, false, function Advance)
    call TimerStart(gDefeatTimer, 1260.0, false, function Deadline)
endfunction
function config takes nothing returns nothing
endfunction
"""
DRIVE = """function TestStageRead takes nothing returns nothing
    set gTTDriveStage = gPhase
endfunction
function TestStageDrive takes nothing returns nothing
endfunction
"""

TESTS = 0
BAD = []


def script(deadline="    call Lose()\n", advance=None, before=""):
    if advance is None:
        advance = ("    set gPhase = 2\n"
                   "    call TimerStart(gDefeatTimer, 1260.0, false, function Deadline)\n")
    return (HEAD + before + "function Deadline takes nothing returns nothing\n" + deadline + "endfunction\n"
            + "function Advance takes nothing returns nothing\n" + advance + "endfunction\n" + START)


def build(j, drive=DRIVE, variant="main"):
    a = G.analyse(j)
    if drive:
        a["drive"] = drive
    return G.build_script(j, a, variant, "t", "logs", 1.0)


def eq(a, b):
    assert a == b, "expected %r, got %r" % (b, a)


def check(name, fn):
    global TESTS
    TESTS += 1
    try:
        fn()
    except Exception as e:
        BAD.append(name)
        print("FAIL %s: %s" % (name, e))


def replace_function(j, name, body):
    out, n = re.subn(r'^function %s takes.*?^endfunction' % name, lambda m: body, j, count=1, flags=re.M | re.S)
    assert n == 1, name
    return out


def issue_case():
    s, timers = build(script())
    eq(timers, ["Deadline", "Advance"])
    # Advance is a phase timer even though it starts the next phase's long defeat timer.
    eq(F.analyse(script())[0], {"Deadline": 1, "Advance": 0})
    entries = [(timers.index("Advance"), 30.0, False, False), (timers.index("Deadline"), 1260.0, False, False)]
    expired, sim = F.scenario(s, entries)
    eq(expired, {1})
    # A second fast-forward between later stages must still preserve the deadline.
    sim.call("TT_FastForward", [])
    eq(set(sim.expired), {1})
    # The deadline remains registered and is expired after victory, as before.
    sim.g["gTTVictory"] = 1
    sim.call("TT_FastForward", [])
    eq(set(sim.expired), {1, 2})
    eq(F.check(s), [])

    d, _ = build(script(), variant="defeat")
    eq(F.scenario(d, entries, variant=1)[0], {1, 2})
    eq(F.check(d), [])


def classification():
    helper = """function FailPhase takes nothing returns nothing
    call Lose()
endfunction
function DelayedLose takes nothing returns nothing
    call RemovePlayer(Player(0), PLAYER_GAME_RESULT_DEFEAT)
endfunction
"""
    protected = [
        "    call Lose()\n",
        "    call FailPhase()\n",
        '    call ExecuteFunc("Lose")\n',
        "    call TriggerExecute(gDefeatTrigger)\n",
        "    call ConditionalTriggerExecute(gDefeatTrigger)\n",
        "    call DelayedLose()\n",
        "    call TimerStart(CreateTimer(), DEFEAT_DELAY, false, function Lose)\n",
    ]
    for body in protected:
        j = script(deadline=body, before=helper)
        s, timers = build(j)
        modes, errors = F.analyse(j)
        eq(errors, [])
        eq(modes.get("Deadline"), 1)
        eq(modes.get("Advance"), 0)
        eq(F.check(s), [])

    phases = [
        "    set gPhase = 3\n",
        "    // call Lose()\n    set gPhase = 3\n",
        '    call DisplayTextToPlayer(Player(0), 0, 0, "call Lose()")\n',
        "    call TriggerAddAction(gLocalHolder, function Lose)\n",
        "    if gPhase == 0 then\n        call Lose()\n    else\n        call CustomVictoryBJ(Player(0), true, true)\n    endif\n",
        "    call RemovePlayer(Player(1), PLAYER_GAME_RESULT_VICTORY)\n",
        "    call TimerStart(gPhaseTimer, 600.0, false, function Lose)\n",
    ]
    for body in phases:
        j = script(deadline=body)
        s, _ = build(j)
        eq(F.analyse(j)[0].get("Deadline"), 0)
        eq(F.check(s), [])


def local_trigger_scope():
    extra = """function Other takes nothing returns nothing
    local trigger tr = CreateTrigger()
    call TriggerAddAction(tr, function Lose)
    set tr = null
endfunction
function Helper takes nothing returns nothing
    local trigger tr = CreateTrigger()
    call TriggerExecute(tr)
    set tr = null
endfunction
"""
    j = script(deadline="    call Helper()\n", before=extra)
    eq(F.analyse(j)[0].get("Deadline"), 0)


def declarations():
    dynamic = "    call ExecuteFunc(GetObjectName('hfoo'))\n"
    protect = "// TT_PROTECT_TIMER Deadline :: dynamic failure handler must stay running\n" + DRIVE
    s, timers = build(script(deadline=dynamic), drive=protect)
    eq(timers, ["Deadline", "Advance"])
    eq(F.scenario(s, [(0, 30.0, False, False)])[0], set())
    eq(F.check(s), [])

    phase = "// TT_PHASE_TIMER Deadline :: conditional defeat; this timer normally opens the next phase\n" + DRIVE
    s, _ = build(script(), drive=phase)
    eq(F.scenario(s, [(0, 1260.0, False, False)])[0], {1})
    eq(F.check(s), [])

    for bad in [
        "// TT_PROTECT_TIMER Deadline\n",
        "// TT_PROTECT_TIMER MissingCallback :: typo\n",
        "// TT_PROTECT_TIMER Deadline :: keep\n// TT_PHASE_TIMER Deadline :: expire\n",
    ]:
        try:
            build(script(), drive=bad + DRIVE)
        except ValueError as e:
            assert "fastforward_timers" in str(e), str(e)
        else:
            raise AssertionError("invalid declaration was accepted: " + bad)


def bad_harnesses():
    s, timers = build(script())
    eq(F.check(s), [])
    # Known bad: the harness expires every timer, as before the fix.
    old = replace_function(s, "TT_DefeatTimerMode",
                           "function TT_DefeatTimerMode takes integer i returns integer\n    return 0\nendfunction")
    assert any("Deadline" in x and "before victory" in x for x in F.check(old)), F.check(old)
    # Known bad: old harness without any classifier.
    old2 = re.sub(r'^function TT_DefeatTimerMode takes.*?^endfunction\n', '', s, count=1, flags=re.M | re.S)
    guard = re.search(r'^                if gTTVariant == 0 and gTTVictory == 0.*?^                endif\n', old2, re.M | re.S)
    assert guard, "protection guard not found"
    old2 = old2[:guard.start()] + old2[guard.end():]
    failures = F.check(old2)
    assert any("Deadline" in x and "before victory" in x for x in failures), failures

    # Known bad: everything is protected, so phase timers never advance.
    all_keep = replace_function(s, "TT_DefeatTimerMode",
                                "function TT_DefeatTimerMode takes integer i returns integer\n    return 2\nendfunction")
    assert any("phase timer" in x for x in F.check(all_keep)), F.check(all_keep)

    # Known bad: defeat timers are also suppressed in the defeat run.
    no_defeat = s.replace("if gTTVariant == 0 and gTTVictory == 0", "if gTTVictory == 0", 1)
    assert any("defeat run" in x for x in F.check(no_defeat)), F.check(no_defeat)

    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "test.j")
        for text, want in ((s, 0), (old, 1)):
            with open(p, "w", encoding="utf8") as f:
                f.write(text)
            eq(F.main(["check", p]), want)
    eq(F.check(script()), [])   # ordinary mission script is not a trigger test


def no_timers():
    j = HEAD + """function main takes nothing returns nothing
endfunction
function config takes nothing returns nothing
endfunction
"""
    s, timers = build(j, drive="")
    eq(timers, [])
    eq(F.check(s), [])


def compile_script():
    pj = os.path.join(ROOT, "external", "pjass", "pjass")
    jd = os.path.join(ROOT, "external", "jass")
    if not ((os.path.exists(pj) or shutil.which("pjass")) and os.path.exists(os.path.join(jd, "common.j"))):
        print("SKIP pjass: compiler or JASS headers not installed")
        return
    for variant in ("main", "defeat"):
        s, _ = build(script(), variant=variant)
        ok, out = G.pjass(s)
        assert ok, "\n".join(out.splitlines()[:20])


def main():
    check("deadline preserved between stages; phase timer expires", issue_case)
    check("direct and indirect defeat timers versus phase timers", classification)
    check("local triggers stay in their own function", local_trigger_scope)
    check("drive declarations and invalid declarations", declarations)
    check("blocking check rejects bad harnesses", bad_harnesses)
    check("script without timers", no_timers)
    check("generated JASS compiles", compile_script)
    print("RESULT selftest_fastforward_timers: %s (%d tests, %d FAIL)" % ("FAIL" if BAD else "OK", TESTS, len(BAD)))
    return 1 if BAD else 0


if __name__ == "__main__":
    sys.exit(main())
