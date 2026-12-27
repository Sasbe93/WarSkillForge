#!/usr/bin/env python3
"""Regression selftest: check_hero_identity.py fails heroes whose unam equals upro and stock-class heroes that rename
unam away from the stock class name; a stock class name with a separate proper name passes.

Run from the repository root:
  python3 tools/wc3/selftest_hero_identity.py
"""
import os
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools", "lib", "wc3"))
from mpq import write_mpq  # noqa: E402

CHECK = os.path.join(HERE, "check_hero_identity.py")
ERRORS = []


def need(cond, msg):
    if not cond:
        ERRORS.append(msg)


def w3u(custom):
    out = struct.pack("<i", 2) + struct.pack("<i", 0) + struct.pack("<i", len(custom))
    for base, new, mods in custom:
        b = base.encode() + new.encode() + struct.pack("<i", len(mods))
        for fid, v in mods.items():
            b += fid.encode() + struct.pack("<i", 3) + v.encode() + b"\0" + b"\0\0\0\0"
        out += b
    return out


def run(td, name, custom):
    mp = os.path.join(td, name + ".w3x")
    write_mpq(mp, {"war3map.j": b"function main takes nothing returns nothing\nendfunction\n", "war3map.w3u": w3u(custom), "_rolled": True})
    r = subprocess.run([sys.executable, CHECK, mp], capture_output=True, text=True, cwd=ROOT)
    return r.returncode, r.stdout + r.stderr


def main():
    with tempfile.TemporaryDirectory() as td:
        rc, out = run(td, "dup", [("Hpal", "H001", {"unam": "Sir Aldric", "upro": "Sir Aldric"})])
        need(rc != 0 and "hero_name_equals_proper" in out, "hero with unam == upro not reported: rc=%s\n%s" % (rc, out))
        rc, out = run(td, "renamed", [("Hpal", "H001", {"unam": "Aldric the Bold", "upro": "Sir Aldric"})])
        need(rc != 0 and "stock_class_renamed" in out, "stock Paladin hero with renamed unam not reported: rc=%s\n%s" % (rc, out))
        rc, out = run(td, "good", [("Hpal", "H001", {"upro": "Sir Aldric"})])
        need(rc == 0, "stock Paladin with only upro set should pass: rc=%s\n%s" % (rc, out))
        rc, out = run(td, "good2", [("Hpal", "H001", {"unam": "Paladin", "upro": "Sir Aldric"})])
        need(rc == 0, "explicit stock class name in unam should pass: rc=%s\n%s" % (rc, out))
        rc, out = run(td, "custom_class", [("Hpal", "H002", {"unam": "Tide Warden", "upro": "Nerissa", "uhab": "A001,A002,A003,A004"})])
        need(rc == 0, "custom hero class with distinct class name should pass: rc=%s\n%s" % (rc, out))
    for e in ERRORS:
        print("FAIL", e)
    print("RESULT selftest_hero_identity: %s (%d FAIL)" % ("FAIL" if ERRORS else "PASS", len(ERRORS)))
    return 1 if ERRORS else 0


if __name__ == "__main__":
    sys.exit(main())
