#!/usr/bin/env python3
"""Regression selftest (#123): hold zones whose proximity test is wrapped in boolean helper functions, with one or
several eligible carriers, and completion guards are detected, driven and asserted; far-away and unrelated helpers are not.

Run from the repository root:
  python3 tools/wc3/selftest_hold_helpers.py
"""
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(HERE, "mission_testmap"))
import gen_trigger_test as G  # noqa: E402

HEAD = """globals
    unit gHero = null
    unit gCarrierA = null
    unit gCarrierB = null
    unit array gCarriers
    real array gX
    real array gY
    boolean gDone = false
    boolean gStarted = true
    boolean gPaused = false
    integer gProgress = 0
    constant real gRadius = 300.0
endglobals
function HD takes real x, real y returns real
    local real dx = GetUnitX(gHero) - x
    local real dy = GetUnitY(gHero) - y
    return SquareRoot(dx * dx + dy * dy)
endfunction
function Alive takes unit u returns boolean
    return u != null and GetWidgetLife(u) > 0.405
endfunction
function CarrierNear takes unit u, real x, real y, real r returns boolean
    if not Alive(u) then
        return false
    endif
    return IsUnitInRangeXY(u, x, y, r)
endfunction
function AnyCarrierNear takes real x, real y returns boolean
    return (Alive(gCarrierA) and IsUnitInRangeXY(gCarrierA, x, y, gRadius)) or (Alive(gCarrierB) and IsUnitInRangeXY(gCarrierB, x, y, gRadius))
endfunction
function HeroNear takes real x, real y returns boolean
    return HD(x, y) <= gRadius
endfunction
function NestedNear takes real x, real y returns boolean
    if CarrierNear(gCarrierA, x, y, 200.0) then
        return true
    elseif CarrierNear(gCarrierB, x, y, 200.0) then
        return true
    endif
    return false
endfunction
function LoopNear takes real x, real y returns boolean
    local integer i = 0
    loop
        exitwhen i >= 2
        if CarrierNear(gCarriers[i], x, y, 250.0) then
            return true
        endif
        set i = i + 1
    endloop
    return false
endfunction
function HeroAway takes real x, real y returns boolean
    return HD(x, y) > gRadius
endfunction
function Unrelated takes nothing returns boolean
    return Alive(gCarrierA) and gStarted
endfunction
function NeverNear takes real x, real y returns boolean
    local boolean unused = HD(x, y) < 300.0
    return false
endfunction
function RecursiveNear takes real x, real y returns boolean
    return RecursiveNear(x, y)
endfunction
function TwoPlaces takes nothing returns boolean
    return HeroNear(100.0, 200.0) or HeroNear(800.0, 900.0)
endfunction
function PointsNear takes nothing returns boolean
    return DistanceBetweenPoints(GetUnitLoc(gCarrierB), Location(40.0, 60.0)) < 150.0
endfunction
"""

TESTS = 0
BAD = []


def script(cond, body=None, before="", complete=True):
    if body is None:
        body = "        set gProgress = gProgress + 1\n"
    end = ""
    if complete:
        end = "    if gProgress >= 10 then\n        set gDone = true\n    endif\n"
    return (HEAD + "function Tick takes nothing returns nothing\n" + before +
            "    if %s then\n" % cond + body + "    endif\n" + end +
            "endfunction\nfunction main takes nothing returns nothing\n"
            "    call TimerStart(CreateTimer(), 1.0, true, function Tick)\nendfunction\n"
            "function config takes nothing returns nothing\nendfunction\n")


def check(name, fn):
    global TESTS
    TESTS += 1
    try:
        fn()
    except Exception as e:
        BAD.append(name)
        print("FAIL %s: %s" % (name, e))


def targets(J):
    A = G.analyse(J)
    return A, A["targets"]


def holds(J):
    return [t for t in G.analyse(J)["targets"] if t["hold"]]


def eq(actual, expected):
    assert actual == expected, "expected %r, got %r" % (expected, actual)


def build(J):
    A = G.analyse(J)
    S = G.build_script(J, A, "main", "t", "logs", 1.0)[0]
    return "\n".join(S) if isinstance(S, list) else S


def issue_example():
    # The x and y of the issue example are resolved from the tick's local coordinates.
    J = script("not gDone and AnyCarrierNear(x, y)", before="    local real x = 120.0\n    local real y = -80.0\n")
    T = holds(J)
    eq(len(T), 1)
    t = T[0]
    eq((t["kind"], t["x"], t["y"], t["r"]), ("prox", "120.0", "-80.0", 300.0))
    eq(t["carriers"], ["gCarrierA", "gCarrierB"])
    eq(t["guards"], ["gDone"])
    eq(t["acc"], ["gProgress"])
    S = build(J)
    assert "set gTTHold[0] = true" in S, "generated target is not a hold"
    assert "call SetUnitX(gCarrierA, gTTX[i])" in S and "call SetUnitX(gCarrierB, gTTX[i])" in S, "carriers are not moved"
    assert "call TT_HoldPlace(i)" in S, "carrier movement is not called"
    assert 'without expected progress or completion' in S, "completion assertion missing"
    assert "return gDone" in S, "completion flag is not read"


def single_and_nested():
    for cond, carriers, rad in [
        ("HeroNear(10.0, 20.0)", ["gHero"], 300.0),
        ("not gDone and NestedNear(10.0, 20.0)", ["gCarrierA", "gCarrierB"], 200.0),
        ("(not gDone) and (gStarted and LoopNear(10.0, 20.0))", ["gCarriers[0]", "gCarriers[1]"], 250.0),
        ("gDone == false and HeroNear(10.0, 20.0) == true", ["gHero"], 300.0),
        ("not HeroAway(10.0, 20.0)", ["gHero"], 300.0),
    ]:
        T = holds(script(cond))
        eq(len(T), 1)
        eq((T[0]["x"], T[0]["y"], T[0]["carriers"], T[0]["r"]), ("10.0", "20.0", carriers, rad))
    T = holds(script("PointsNear()"))
    eq(len(T), 1)
    eq((T[0]["x"], T[0]["y"], T[0]["carriers"]), ("40.0", "60.0", ["gCarrierB"]))
    T = holds(script("TwoPlaces()"))
    eq([(t["x"], t["y"]) for t in T], [("100.0", "200.0"), ("800.0", "900.0")])


def loop_instances():
    before = "    local integer i = 0\n    loop\n        exitwhen i >= 2\n"
    J = script("not gDone and HeroNear(gX[i], gY[i])", before=before)
    J = J.replace("    if gProgress >= 10 then", "        set i = i + 1\n    endloop\n    if gProgress >= 10 then")
    T = holds(J)
    eq([(t["x"], t["y"]) for t in T], [("gX[0]", "gY[0]"), ("gX[1]", "gY[1]")])


def direct_completion():
    T = holds(script("not gDone and HD(10.0, 20.0) < 300.0"))
    eq(len(T), 1)
    eq(T[0]["guards"], ["gDone"])
    S = build(script("not gDone and HD(10.0, 20.0) < 300.0"))
    assert "TT_HoldResult(i) == 3" in S, "direct guarded hold lost its completion assertion"
    T = holds(script("HD(10.0, 20.0) < 300.0"))
    eq(len(T), 1)
    S = build(script("HD(10.0, 20.0) < 300.0"))
    assert "TT_HoldStart" not in S, "existing unguarded hold changed unnecessarily"
    _, T = targets(script("not gPaused and HD(10.0, 20.0) < 300.0"))
    eq([(t["hold"], t["guards"]) for t in T], [(False, ["gPaused"])])


def negatives():
    for cond in [
        "not gDone and Unrelated()",
        "not gDone and HeroAway(10.0, 20.0)",
        "not gDone and not AnyCarrierNear(10.0, 20.0)",
        "AnyCarrierNear(10.0, 20.0) == false",
        "NeverNear(10.0, 20.0)",
        "RecursiveNear(10.0, 20.0)",
        "HeroNear(10.0, 20.0) or gStarted",
    ]:
        eq(holds(script(cond)), [])
    # A proximity visit that does not accumulate progress is not a hold.
    eq(holds(script("not gDone and AnyCarrierNear(10.0, 20.0)", body="        call QuestSetCompleted(null, true)\n")), [])
    _, T = targets(script("not gDone and HD(10.0, 20.0) < 300.0", body="        set gStarted = true\n"))
    eq([(t["hold"], t["guards"]) for t in T], [(False, ["gDone"])])


def compile_script():
    pj = os.path.join(ROOT, "external", "pjass", "pjass")
    jd = os.path.join(ROOT, "external", "jass")
    if not ((os.path.exists(pj) or shutil.which("pjass")) and os.path.exists(os.path.join(jd, "common.j"))):
        print("SKIP pjass: compiler or JASS headers not installed")
        return
    for cond in ["not gDone and AnyCarrierNear(100.0, 200.0)", "LoopNear(100.0, 200.0)",
                 "not gDone and HD(100.0, 200.0) < 300.0"]:
        ok, out = G.pjass(build(script(cond)))
        assert ok, '\n'.join(out.splitlines()[:20])


def main():
    check("issue example: completion guard and several carriers", issue_example)
    check("single, nested and looped carrier helpers", single_and_nested)
    check("caller loop instances", loop_instances)
    check("direct distance with completion guard", direct_completion)
    check("negative cases", negatives)
    check("generated JASS compiles", compile_script)
    print("RESULT selftest_hold_helpers: %s (%d tests, %d FAIL)" % ("FAIL" if BAD else "OK", TESTS, len(BAD)))
    return 1 if BAD else 0


if __name__ == "__main__":
    sys.exit(main())
