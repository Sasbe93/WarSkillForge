#!/usr/bin/env python3
"""Regression selftest: check_base_readability.py fails bases with too few harvestable trees and warns when the design
note does not record the base readability audit (built ground, roads, crossing, tree lines).

Run from the repository root:
  python3 tools/wc3/selftest_base_readability.py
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

CHECK = os.path.join(HERE, "check_base_readability.py")
ERRORS = []


def need(cond, msg):
    if not cond:
        ERRORS.append(msg)


def run(td, name, units, trees, note=None):
    d = os.path.join(td, name)
    os.makedirs(d)
    mp = os.path.join(d, "Mission.w3x")
    write_mpq(mp, {"war3map.j": b"function main takes nothing returns nothing\nendfunction\n", "war3mapUnits.doo": F.units_doo(units),
                   "war3map.doo": F.doo(trees), "_rolled": True})
    if note is not None:
        open(os.path.join(d, "Design_Note.md"), "w").write(note)
    r = subprocess.run([sys.executable, CHECK, mp], capture_output=True, text=True, cwd=ROOT)
    return r.returncode, r.stdout + r.stderr


def main():
    with tempfile.TemporaryDirectory() as td:
        rc, out = run(td, "few", [("htow", 0.0, 0.0, 0)], F.line(300, 600, 5))
        need(rc != 0 and "base_few_trees" in out, "base with too few trees not reported: rc=%s\n%s" % (rc, out))
        rc, out = run(td, "noaudit", [("htow", 0.0, 0.0, 0)], F.line(300, 600, 25), "# Design Note\nBase mission.\n")
        need("base_ground_audit" in out, "missing BASE_READABILITY audit not warned:\n" + out)
        rc, out = run(td, "good", [("htow", 0.0, 0.0, 0)], F.line(300, 600, 25),
                      "# Design Note\nBASE_READABILITY: player base: cobbled built ground, road to the ford, ford across the river, double tree line behind.\n")
        need(rc == 0 and "base_ground_audit" not in out, "base with trees and audit should pass without warning: rc=%s\n%s" % (rc, out))
        # #104 known-bad: otrb (Orc Burrow silhouette) placed near main hall without MINE_LOOKALIKE_OK -> FAIL
        rc, out = run(td, "mine_look_bad", [("htow", 0.0, 0.0, 0), ("otrb", 400.0, 0.0, 0)], F.line(300, 600, 25),
                      "# Design Note\nBASE_READABILITY: player base: cobbled ground, road, ford, tree line.\n")
        need(rc != 0 and "base_mine_lookalike" in out, "#104 otrb near hall must fail base_mine_lookalike: rc=%s\n%s" % (rc, out))
        # #104 known-good: normal farm (hhou) near main hall -> PASS
        rc, out = run(td, "mine_look_ok", [("htow", 0.0, 0.0, 0), ("hhou", 400.0, 0.0, 0)], F.line(300, 600, 25),
                      "# Design Note\nBASE_READABILITY: player base: cobbled ground, road, ford, tree line.\n")
        need(rc == 0 and "base_mine_lookalike" not in out, "#104 normal farm near hall should pass: rc=%s\n%s" % (rc, out))
    for e in ERRORS:
        print("FAIL", e)
    print("RESULT selftest_base_readability: %s (%d FAIL)" % ("FAIL" if ERRORS else "PASS", len(ERRORS)))
    return 1 if ERRORS else 0


if __name__ == "__main__":
    sys.exit(main())
