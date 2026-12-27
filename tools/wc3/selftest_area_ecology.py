#!/usr/bin/env python3
"""Regression selftest: check_area_ecology.py warns when a Design Note does not declare each area's region, ecology,
faction history and visual palette, and when preplaced neutral hostile creeps have no CAMP_REASON.

Run from the repository root:
  python3 tools/wc3/selftest_area_ecology.py
"""
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools", "lib", "wc3"))
sys.path.insert(0, HERE)
from mpq import write_mpq  # noqa: E402
import selftest_base_trees as F  # noqa: E402

CHECK = os.path.join(HERE, "check_area_ecology.py")
ERRORS = []
FULL = "AREA_ECOLOGY: river valley: region Lordaeron, ecology temperate forest, faction human kingdom, palette grass and oak.\n"


def need(cond, msg):
    if not cond:
        ERRORS.append(msg)


def run(td, name, units, note):
    d = os.path.join(td, name)
    os.makedirs(d)
    mp = os.path.join(d, "Mission.w3x")
    write_mpq(mp, {"war3map.j": b"function main takes nothing returns nothing\nendfunction\n",
                   "war3mapUnits.doo": F.units_doo(units), "_rolled": True})
    if note is not None:
        open(os.path.join(d, "Design_Note.md"), "w").write(note)
    r = subprocess.run([sys.executable, CHECK, mp], capture_output=True, text=True, cwd=ROOT)
    return r.returncode, r.stdout + r.stderr


def main():
    base = [("htow", 0.0, 0.0, 0)]
    with tempfile.TemporaryDirectory() as td:
        rc, out = run(td, "missing", base, "# Design Note\nA valley map.\n")
        need("area_ecology_missing" in out, "missing AREA_ECOLOGY not warned:\n" + out)
        rc, out = run(td, "incomplete", base, "AREA_ECOLOGY: river valley: region Lordaeron, ecology forest.\n")
        need("area_ecology_incomplete" in out, "incomplete AREA_ECOLOGY not warned:\n" + out)
        rc, out = run(td, "camp", base + [("ngrk", 2000.0, 2000.0, 12)], FULL)
        need("camp_reason_missing" in out, "creep camp without CAMP_REASON not warned:\n" + out)
        rc, out = run(td, "good", base + [("ngrk", 2000.0, 2000.0, 12)], FULL + "CAMP_REASON: gnoll camp: gnolls hunt along the river ford.\n")
        need("WARN " not in out, "declared ecology and camp reason wrongly warned:\n" + out)
        rc, out = run(td, "nonote", base, None)
        need("WARN " not in out, "map without Design Note must be skipped:\n" + out)
    for e in ERRORS:
        print("FAIL", e)
    print("RESULT selftest_area_ecology: %s (%d FAIL)" % ("FAIL" if ERRORS else "PASS", len(ERRORS)))
    return 1 if ERRORS else 0


if __name__ == "__main__":
    sys.exit(main())
