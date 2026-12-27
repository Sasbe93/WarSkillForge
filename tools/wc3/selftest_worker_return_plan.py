#!/usr/bin/env python3
"""Regression selftest: the race test harness plans worker return trips only for buildings whose own object data
accepts the resource (custom uabi), never because the stock base building accepts it.

Run from the repository root:
  python3 tools/wc3/selftest_worker_return_plan.py
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "race_testmap")]
import plan  # noqa: E402

ERRORS = []


def planned(hall_base, hall_mods):
    U = {"w001": ("hpea", {"ubui": {0: "b001"}, "uabi": {0: "Ahar"}, "unam": {0: "Worker"}}),
         "b001": (hall_base, dict(hall_mods, unam={0: "Hall"}))}
    plan.WARN.clear()
    return [(t["aux"], t["p1"]) for t in plan.worker_return_tests(U, {})]


def need(cond, msg):
    if not cond:
        ERRORS.append(msg)


def main():
    # custom forge on the lumber mill base: uabi without any return ability -> no return trip may be planned
    got = planned("hlum", {"uabi": {0: "Aall"}})
    need(not got, "forge without return ability (base hlum accepts lumber) still planned: %r" % got)
    # custom hall that keeps the return ability -> planned
    got = planned("hlum", {"uabi": {0: "Arlm"}})
    need(("b001", 2) in got, "hall with its own lumber return ability not planned: %r" % got)
    # custom hall without uabi override inherits the base return ability -> planned
    got = planned("htow", {})
    need(("b001", 1) in got, "hall inheriting the town hall gold return not planned: %r" % got)
    # custom hall on the town hall base whose own abilities drop the gold return -> no gold trip
    got = planned("htow", {"uabi": {0: "Amic"}})
    need(not got, "hall without gold return (base htow accepts gold) still planned: %r" % got)
    for e in ERRORS:
        print("FAIL", e)
    print("RESULT %s (%d FAIL)" % ("FAIL" if ERRORS else "PASS", len(ERRORS)))
    return 1 if ERRORS else 0


if __name__ == "__main__":
    sys.exit(main())
