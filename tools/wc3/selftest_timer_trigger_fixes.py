#!/usr/bin/env python3
"""Regression selftest (#85, #82, #99, #91): local trigger lookup in reaches(), blocking transmissions in timer callbacks,
ExecuteFunc trigger threads, urev altars, passive poison/aura classification.

Run from the repository root:
  python3 tools/wc3/selftest_timer_trigger_fixes.py
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "mission_testmap")]

import gen_trigger_test as GTT
import check_timer_sleep as CTS
import check_icons as CI

ERRORS = []


def need(cond, msg):
    if not cond:
        ERRORS.append(msg)


def test_local_trigger_scope():
    # two delayed wrappers reuse the local trigger name t; only the defeat wrapper binds a defeat action
    win = ("\n    local trigger t = CreateTrigger()\n    call TriggerAddAction(t, function WinScene)\n"
           "    call TriggerExecute(t)\n")
    lose = ("\n    local trigger t = CreateTrigger()\n    call TriggerAddAction(t, function LoseScene)\n"
            "    call TriggerExecute(t)\n")
    J = ("function WinLater takes nothing returns nothing" + win + "endfunction\n"
         "function LoseLater takes nothing returns nothing" + lose + "endfunction\n"
         "function WinScene takes nothing returns nothing\n    call CustomVictoryBJ(Player(0), true, true)\nendfunction\n"
         "function LoseScene takes nothing returns nothing\n    call CustomDefeatBJ(Player(0), \"x\")\nendfunction\n")
    fb = {n: b for n, b in ((f[0], f[2]) for f in GTT.funcs(J))}
    fb["__J__"] = J
    need(GTT.reaches(fb["WinLater"], "CustomVictoryBJ", fb), "local trigger: victory wrapper lost its own action")
    need(not GTT.reaches(fb["WinLater"], "CustomDefeatBJ", fb),
         "local trigger t: victory wrapper picked up TriggerAddAction(t, LoseScene) from another function")
    # a block inside the function (without the local declaration) is scoped the same way
    blk = "    call TriggerExecute(t)\n"
    # global trigger: whole-script lookup still works
    J2 = ("globals\n    trigger gg = null\nendglobals\n"
          "function Init takes nothing returns nothing\n    call TriggerAddAction(gg, function LoseScene)\nendfunction\n"
          "function Go takes nothing returns nothing\n    call TriggerExecute(gg)\nendfunction\n"
          "function LoseScene takes nothing returns nothing\n    call CustomDefeatBJ(Player(0), \"x\")\nendfunction\n")
    fb2 = {f[0]: f[2] for f in GTT.funcs(J2)}
    fb2["__J__"] = J2
    need(GTT.reaches(fb2["Go"], "CustomDefeatBJ", fb2), "global trigger: action lookup across the script broken")


def test_blocking_transmissions():
    bad = ("function Taunt takes nothing returns nothing\n"
           "    call TransmissionFromUnitWithNameBJ(GetPlayersAll(), gg_unit_a_0001, \"A, B\", null, \"Hi, there\", bj_TIMETYPE_ADD, 2.0, true)\n"
           "endfunction\n"
           "function Tick takes nothing returns nothing\n    call Taunt()\nendfunction\n"
           "function Init takes nothing returns nothing\n    call TimerStart(CreateTimer(), 5.0, false, function Tick)\nendfunction\n")
    bad2 = bad.replace("TransmissionFromUnitWithNameBJ", "TransmissionFromUnitTypeWithNameBJ")
    good = bad.replace("2.0, true)", "2.0, false)")
    need(CTS.check(bad), "waiting TransmissionFromUnitWithNameBJ in a timer callback not reported")
    need(CTS.check(bad2), "waiting TransmissionFromUnitTypeWithNameBJ in a timer callback not reported")
    need(not CTS.check(good), "non-waiting transmission (wait false) wrongly reported")
    sleep = bad.replace("call Taunt()", "call TriggerSleepAction(1.0)")
    need(CTS.check(sleep), "plain TriggerSleepAction in a timer callback no longer reported")


def test_execfunc_threads():
    J = ("function Scene takes nothing returns nothing\n    call TriggerSleepAction(2.0)\nendfunction\n"
         "function Cb takes nothing returns nothing\n    call ExecuteFunc(\"Scene\")\n    call ExecuteFunc(\"Missing\")\nendfunction\n")
    out = GTT.execfunc_threads(J)
    cb = out.split("function Cb takes nothing returns nothing", 1)[1].split("endfunction", 1)[0] if "function Cb takes nothing returns nothing" in out else ""
    # the trigger action itself still calls ExecuteFunc("Scene") by design, so only the mission call site is checked
    need('call TriggerExecute(gTT_EFT_Scene)' in cb and 'ExecuteFunc("Scene")' not in cb, 'mission ExecuteFunc("Scene") not rewritten')
    need('call TriggerAddAction(gTT_EFT_Scene, function TT_EF_Scene_Act)' in out and 'function TT_EF_Scene_Act takes nothing returns nothing\n    call ExecuteFunc("Scene")' in out,
         "ExecuteFunc wrapper does not run the function through a trigger action")
    need('call ExecuteFunc("Missing")' in out, "ExecuteFunc of an unknown function must stay unchanged")
    need(GTT.execfunc_threads("function A takes nothing returns nothing\n    call ExecuteFunc(\"TT_Expire_0\")\nendfunction\n").count("TT_EF_") == 0,
         "harness TT_ functions must not be rewritten")
    # a script with main: triggers are created at the start of main
    JM = J + "function main takes nothing returns nothing\n    call Cb()\nendfunction\n"
    outm = GTT.execfunc_threads(JM)
    need("function main takes nothing returns nothing\n    set gTT_EFT_Scene = CreateTrigger()\n" in outm,
         "ExecuteFunc triggers are not created at the start of main")
    cbm = outm.split("function Cb takes nothing returns nothing", 1)[1].split("endfunction", 1)[0]
    need("call TriggerExecute(gTT_EFT_Scene)" in cbm, "script with main: mission ExecuteFunc not rewritten to TriggerExecute")
    # a script without main: no abort, lazy creation at the call site, still TriggerExecute(gTT_EFT_...)
    need("call TriggerExecute(gTT_EFT_Scene)" in cb and "if gTT_EFT_Scene == null then" in cb,
         "script without main: ExecuteFunc rewrite missing or triggers never created")
    need("TT_EF_Scene()" not in out and "TT_EF_Scene()" not in outm, "placeholder TT_EF_Scene() call left in the rewritten script")


def test_urev_altars():
    types = GTT.revive_altar_types({"h001": ("halt", {}), "h002": ("hbar", {"urev": 1}), "h003": ("halt", {"urev": 0})})
    need("h001" in types, "custom altar based on a stock altar (inherited urev) not recognized")
    need("h002" in types, "custom building with urev = 1 not recognized")
    need("h003" not in types, "custom altar with urev = 0 wrongly recognized")
    lib = "\n".join(GTT.altar_lib({"altar_types": types}))
    need("GetUnitAbilityLevel(u, 'Arev')" in lib and "id == 'h002'" in lib, "altar helper misses Arev or urev types")
    src = open(os.path.join(HERE, "mission_testmap", "gen_trigger_test.py"), encoding="utf-8").read()
    need("TT_IsReviveAltar(u) then" in src, "hero revive step does not use TT_IsReviveAltar")
    need("call TT_FastForward()\n    call TriggerSleepAction(0.10)\n    // timers" in src or
         "expire one-shot mission timers still running" in src, "report does not expire remaining one-shot timers first")
    need('TT_Res(2, "timer callback never fired: "' in src, "never fired timer callbacks must stay WATCH")


def test_passive_poison():
    for b in ("Aspo", "Atru", "Apo2"):
        need(b in CI.PASSIVE_BASES, "%s missing from PASSIVE_BASES" % b)
    ac = open(os.path.join(HERE, "check_autocast.py"), encoding="utf-8").read()
    need("'Aspo'" not in ac, "Aspo still listed as an autocast ability")
    need("'Aslo':'slowon'" in ac, "autocast list lost Aslo")


def main():
    tests = [test_local_trigger_scope, test_blocking_transmissions, test_execfunc_threads, test_urev_altars, test_passive_poison]
    for t in tests:
        try:
            t()
        except Exception as e:  # a missing helper (code without the fix) is a FAIL, not a crash
            ERRORS.append("%s raised %s: %s" % (t.__name__, type(e).__name__, e))
    for e in ERRORS:
        if e:
            print("FAIL", e)
    bad = [e for e in ERRORS if e]
    print("RESULT selftest_timer_trigger_fixes: %s (%d tests, %d FAIL)" % ("FAIL" if bad else "OK", len(tests), len(bad)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
