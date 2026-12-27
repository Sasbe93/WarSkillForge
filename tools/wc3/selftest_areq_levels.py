#!/usr/bin/env python3
"""Regression selftest: the race test harness researches an ability's tech requirement (areq) to the level
the ability requires (arqa), not always to level 1.

Run from the repository root:
  python3 tools/wc3/selftest_areq_levels.py
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "race_testmap")]
import gen_testmap as G  # noqa: E402

ERRORS = []


def need(cond, msg):
    if not cond:
        ERRORS.append(msg)


def main():
    need(G.areq_levels({"areq": {0: "R000"}, "arqa": {0: "2"}}) == [("R000", 2)],
         "master spell areq R000 arqa 2 not read as level 2: %r" % G.areq_levels({"areq": {0: "R000"}, "arqa": {0: "2"}}))
    need(G.areq_levels({"areq": {0: "R000"}, "arqa": {0: "1"}}) == [("R000", 1)], "adept spell arqa 1 changed")
    need(G.areq_levels({"areq": {0: "R000"}}) == [("R000", 1)], "areq without arqa must default to level 1")
    need(G.areq_levels({"areq": {0: "R000,R001"}, "arqa": {0: "1,3"}}) == [("R000", 1), ("R001", 3)],
         "parallel areq/arqa lists not paired")
    gen = open(os.path.join(HERE, "race_testmap", "gen_testmap.py"), encoding="utf8").read()
    need("set gTAReqLv[%d] = %d" in gen and "'gTAReqLv'" in gen, "generator does not emit the required level gTAReqLv")
    drv = open(os.path.join(HERE, "race_testmap", "driver.j"), encoding="utf8").read()
    setup = drv.split("function RT_Setup takes integer i returns nothing", 1)[1].split("endfunction", 1)[0]
    need("SetPlayerTechResearched(gRTP, gTAReq[i * 4 + k], 1)" not in setup, "RT_Setup still researches areq only to level 1")
    need(re.search(r"SetPlayerTechResearched\(gRTP, gTAReq\[i \* 4 \+ k\], lv\)", setup) is not None
         and "gTAReqLv[i * 4 + k]" in setup, "RT_Setup does not research areq to the emitted arqa level")
    need(re.search(r"GetPlayerTechCount\(gRTP, gTAReq\[i \* 4 \+ k\], true\) < lv", setup) is not None,
         "RT_Setup does not compare the current tech level with the required level")
    for e in ERRORS:
        print("FAIL", e)
    print("RESULT %s (%d FAIL)" % ("FAIL" if ERRORS else "PASS", len(ERRORS)))
    return 1 if ERRORS else 0


if __name__ == "__main__":
    sys.exit(main())
