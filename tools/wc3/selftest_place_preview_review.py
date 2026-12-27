#!/usr/bin/env python3
"""Regression selftest: check_place_preview_review.py warns when a base mission has no recorded preview/minimap review
of town, ford and bases, or when that review says a place is not readable.

Run from the repository root:
  python3 tools/wc3/selftest_place_preview_review.py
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

CHECK = os.path.join(HERE, "check_place_preview_review.py")
ERRORS = []


def need(cond, msg):
    if not cond:
        ERRORS.append(msg)


def run(td, name, note, units=None):
    d = os.path.join(td, name)
    os.makedirs(d)
    mp = os.path.join(d, "Mission.w3x")
    write_mpq(mp, {"war3map.j": b"function main takes nothing returns nothing\nendfunction\n",
                   "war3mapUnits.doo": F.units_doo(units if units is not None else [("htow", 0.0, 0.0, 0)]), "_rolled": True})
    if note is not None:
        open(os.path.join(d, "Design_Note.md"), "w").write(note)
    r = subprocess.run([sys.executable, CHECK, mp], capture_output=True, text=True, cwd=ROOT)
    return r.returncode, r.stdout + r.stderr


def main():
    with tempfile.TemporaryDirectory() as td:
        rc, out = run(td, "missing", "# Design Note\nBase mission with a town and a ford.\n")
        need("place_preview_review_missing" in out, "missing preview review not warned:\n" + out)
        rc, out = run(td, "bad", "PLACE_PREVIEW_REVIEW: the preview shows the river and rocks, but the town and the enemy bases are not readable as places.\n")
        need("place_preview_review_unreadable" in out, "review reporting unreadable places not warned:\n" + out)
        rc, out = run(td, "good", "PLACE_PREVIEW_REVIEW: preview and minimap show the town with roads and fences, the ford across the river, and both enemy bases as distinct pads.\n")
        need("WARN " not in out, "recorded readable review wrongly warned:\n" + out)
        rc, out = run(td, "nobase", "# Design Note\nAdventure map.\n", units=[])
        need("WARN " not in out, "map without bases must be skipped:\n" + out)
    for e in ERRORS:
        print("FAIL", e)
    print("RESULT selftest_place_preview_review: %s (%d FAIL)" % ("FAIL" if ERRORS else "PASS", len(ERRORS)))
    return 1 if ERRORS else 0


if __name__ == "__main__":
    sys.exit(main())
