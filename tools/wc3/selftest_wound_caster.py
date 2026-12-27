#!/usr/bin/env python3
"""Regression selftest: the race test harness flag wound_caster (bit 16384) sets the caster of this test to 40% life
after RT_Clean (which removes the previous test's units and resets gRTCaster) and after the caster was created,
before the baseline snapshot; a hint "wound_caster": true sets the flag.

Run from the repository root:
  python3 tools/wc3/selftest_wound_caster.py
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "race_testmap")]
import plan  # noqa: E402

ERRORS = []
BIT = 16384


def need(cond, msg):
    if not cond:
        ERRORS.append(msg)


def body(src, name):
    m = re.search(r"function %s takes [^\n]*\n(.*?)\nendfunction" % re.escape(name), src, re.S)
    return m.group(1) if m else ""


def main():
    rt = os.path.join(HERE, "race_testmap")
    drv = open(os.path.join(rt, "driver.j"), encoding="utf8").read()
    lib = open(os.path.join(rt, "testlib.j"), encoding="utf8").read()
    setup = body(drv, "RT_Setup")
    clean = body(lib, "RT_Clean")
    need(setup != "", "RT_Setup not found in driver.j")
    need("set gRTCaster = null" in clean, "RT_Clean no longer resets gRTCaster; re-check the wound_caster placement")

    wounds = [m.start() for m in re.finditer(r"SetWidgetLife\(gRTCaster, GetUnitState\(gRTCaster, UNIT_STATE_MAX_LIFE\) \* 0\.4", setup)]
    need(len(wounds) == 1, "RT_Setup must wound the caster exactly once for wound_caster, found %d" % len(wounds))
    flag_if = setup.find("RT_Has(gTFlags[i], %d)" % BIT)
    need(flag_if >= 0, "RT_Setup does not test the wound_caster flag bit %d" % BIT)
    clean_at = setup.find("call RT_Clean()")
    need(clean_at >= 0, "RT_Setup does not call RT_Clean")
    creates = [m.start() for m in re.finditer(r"set gRTCaster = ", setup)]
    need(len(creates) >= 1, "RT_Setup does not create gRTCaster")
    if wounds:
        w = wounds[0]
        need(w > clean_at, "wound_caster runs before RT_Clean, which removes the units near the station and resets gRTCaster")
        if creates:
            need(w > max(creates), "wound_caster runs before this test's caster is created (gRTCaster is still the previous/removed unit)")
        guard = setup.rfind("if ", 0, w)
        need("RT_Has(gTFlags[i], %d)" % BIT in setup[guard:w], "the caster is wounded without checking the wound_caster flag %d" % BIT)
        need("RT_Ok(gRTCaster)" in setup[guard:w], "wound_caster does not check that the caster exists")
    # the baseline snapshot is taken later, in RT_LaneTick stage 1, after RT_Setup returned
    tick = body(drv, "RT_LaneTick")
    need(tick.find("call RT_Setup(gCur)") >= 0 and tick.find("call RT_Snap(0)") > tick.find("call RT_Setup(gCur)"),
         "baseline snapshot RT_Snap(0) is not taken after RT_Setup")
    need("RT_Snap(" not in setup, "RT_Setup takes a snapshot itself; wound_caster must stay before the baseline snapshot")

    # hint "wound_caster": true sets the flag
    race = {"units": [{"id": "h001", "name": "Tester", "kind": "unit",
                       "abilities": [{"name": "Last Stand", "kind": "passive", "desc": "Gains 5 armor below half life."}]}],
            "upgrades": []}
    A = {"A001": ("AHad", {"anam": {0: "Last Stand"}})}
    U = {"h001": ("hfoo", {"uabi": {0: "A001"}})}
    try:
        T = plan.build(race, A, U, None, {"A001": {"wound_caster": True, "mode": "PASSIVE"}})
        hit = [t for t in T if t.get("abil") == "A001"]
        need(hit and all(int(t.get("flags") or 0) & BIT for t in hit),
             'hint "wound_caster": true does not set flag %d on the test: %r' % (BIT, [(t["label"], t.get("flags")) for t in hit]))
        T2 = plan.build(race, A, U, None, {"A001": {"mode": "PASSIVE", "flags": 4}})
        hit2 = [t for t in T2 if t.get("abil") == "A001"]
        need(hit2 and all(int(t.get("flags") or 0) == 4 for t in hit2), "tests without wound_caster must keep their flags unchanged")
        T3 = plan.build(race, A, U, None, {"extra": [{"label": "Extra wounded", "caster": "h001", "abil": "A001", "mode": "PASSIVE",
                                                     "metrics": ["STAT"], "wound_caster": True, "flags": 64}]})
        hit3 = [t for t in T3 if t.get("label") == "Extra wounded"]
        need(hit3 and all(int(t.get("flags") or 0) == (64 | BIT) for t in hit3),
             'extra entry with "wound_caster": true must set flag %d and keep other flag bits' % BIT)
    except Exception as ex:  # noqa: BLE001
        need(False, "plan.build failed: %r" % ex)
    gen = open(os.path.join(rt, "gen_testmap.py"), encoding="utf8").read()
    need("('flags','gTFlags')" in gen, "generator does not emit gTFlags")

    for e in ERRORS:
        print("FAIL", e)
    print("RESULT %s (%d FAIL)" % ("FAIL" if ERRORS else "PASS", len(ERRORS)))
    return 1 if ERRORS else 0


if __name__ == "__main__":
    sys.exit(main())
