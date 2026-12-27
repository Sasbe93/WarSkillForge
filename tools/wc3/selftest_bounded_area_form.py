#!/usr/bin/env python3
"""Regression selftest: check_bounded_area_form.py fails maps with separated bounded areas that declare no bounded-area
form or rely on camera bounds alone; submaps, architecture and arenas pass.

Run from the repository root:
  python3 tools/wc3/selftest_bounded_area_form.py
"""
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
CHECK = os.path.join(HERE, "check_bounded_area_form.py")
ERRORS = []

LEVELS = ("function EnterLevel2 takes nothing returns nothing\n    call SetCameraBounds(-4500.0, -1500.0, -4500.0, 1500.0, -1500.0, 1500.0, -1500.0, -1500.0)\nendfunction\n"
          "function main takes nothing returns nothing\n    call SetCameraBounds(-7680.0, -7424.0, -7680.0, 7424.0, 7680.0, 7424.0, 7680.0, -7424.0)\nendfunction\n")


def need(cond, msg):
    if not cond:
        ERRORS.append(msg)


def run(td, name, script, note):
    d = os.path.join(td, name)
    os.makedirs(d)
    p = os.path.join(d, "war3map.j")
    open(p, "w").write(script)
    if note is not None:
        open(os.path.join(d, "Design_Note.md"), "w").write(note)
    r = subprocess.run([sys.executable, CHECK, p], capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


def main():
    with tempfile.TemporaryDirectory() as td:
        rc, out = run(td, "no_form", LEVELS, "# Design Note\nLevel-based map with separated discs.\n")
        need(rc != 0 and "bounded_form_missing" in out, "bounded areas without a declared form not reported: rc=%s\n%s" % (rc, out))
        rc, out = run(td, "camera", LEVELS, "# Design Note\nBOUNDED_AREA_FORM: camera bounds around each disc\n")
        need(rc != 0 and "bounded_form_camera" in out, "camera bounds alone as bounded-area form not reported: rc=%s\n%s" % (rc, out))
        for form in ("submaps with fade transitions", "architecture: walls, doors and corridors", "arenas, one per minigame"):
            rc, out = run(td, "ok_" + form.split()[0].strip(":"), LEVELS, "# Design Note\nBOUNDED_AREA_FORM: %s\n" % form)
            need(rc == 0, "declared form %r should pass: rc=%s\n%s" % (form, rc, out))
        rc, out = run(td, "plain", "function main takes nothing returns nothing\nendfunction\n", "# Design Note\nVillage defence.\n")
        need(rc == 0, "map without separated bounded areas must be skipped: rc=%s\n%s" % (rc, out))
    for e in ERRORS:
        print("FAIL", e)
    print("RESULT selftest_bounded_area_form: %s (%d FAIL)" % ("FAIL" if ERRORS else "PASS", len(ERRORS)))
    return 1 if ERRORS else 0


if __name__ == "__main__":
    sys.exit(main())
