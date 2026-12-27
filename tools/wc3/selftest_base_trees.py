#!/usr/bin/env python3
"""Regression selftest: check_base_trees.py fails bases and expansions with too few harvestable trees within
harvesting range and passes bases with enough trees.

Run from the repository root:
  python3 tools/wc3/selftest_base_trees.py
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

CHECK = os.path.join(HERE, "check_base_trees.py")
ERRORS = []


def need(cond, msg):
    if not cond:
        ERRORS.append(msg)


SLOC = bytes.fromhex('736c6f6300000000000000000000000000000000e4cb96400000803f0000803f0000803f02000000000000ffffffffffffffffffffffff00000000d4300000000080bf0100000000000000000000000000000000000000000000000000000001000000ffffffffffffffff01000000')


def units_doo(units):
    out = b"W3do" + struct.pack("<iii", 8, 11, len(units))
    for k, (uid, x, y, owner) in enumerate(units):
        r = bytearray(SLOC)
        r[0:4] = uid.encode()
        struct.pack_into("<ff", r, 8, x, y)
        struct.pack_into("<i", r, 37, owner)
        struct.pack_into("<i", r, 107, k)
        out += bytes(r)
    return out


def doo(trees):
    out = b"W3do" + struct.pack("<iii", 8, 11, len(trees))
    for k, (x, y) in enumerate(trees):
        out += b"LTlt" + struct.pack("<i", 0) + struct.pack("<fff", x, y, 0.0) + struct.pack("<f", 0.0)
        out += struct.pack("<fff", 1.0, 1.0, 1.0)
        out += struct.pack("<BB", 2, 255) + struct.pack("<i", -1) + struct.pack("<i", 0)
        out += struct.pack("<i", k)
    return out


def run(td, name, units, trees, script="function main takes nothing returns nothing\nendfunction\n"):
    mp = os.path.join(td, name + ".w3x")
    write_mpq(mp, {"war3map.j": script.encode(), "war3mapUnits.doo": units_doo(units), "war3map.doo": doo(trees), "_rolled": True})
    r = subprocess.run([sys.executable, CHECK, mp], capture_output=True, text=True, cwd=ROOT)
    return r.returncode, r.stdout + r.stderr


def line(cx, cy, n, dx=128.0):
    # double tree line in a compact block behind the base, all within 1500
    return [(cx + (i % 6) * dx, cy + (i // 6) * 128.0) for i in range(n)]


def main():
    with tempfile.TemporaryDirectory() as td:
        rc, out = run(td, "parse", [("htow", 0.0, 0.0, 0)], line(300, 600, 25))
        need("1 base(s)/expansion(s)" in out and "25 harvestable" in out, "fixture units/trees not parsed:\n" + out)
        rc, out = run(td, "few", [("htow", 0.0, 0.0, 0), ("ogre", 5000.0, 0.0, 1)], line(300, 600, 6) + line(5300, 600, 30))
        need(rc != 0 and "base_few_trees" in out and "htow" in out, "base with only 6 trees not reported: rc=%s\n%s" % (rc, out))
        rc, out = run(td, "expansion", [("htow", 0.0, 0.0, 0), ("ngol", 4000.0, 4000.0, 15)], line(300, 600, 30) + line(4200, 4600, 4))
        need(rc != 0 and "expansion ngol" in out, "expansion with only 4 trees not reported: rc=%s\n%s" % (rc, out))
        rc, out = run(td, "good", [("htow", 0.0, 0.0, 0), ("ngol", 4000.0, 4000.0, 15)], line(300, 600, 30) + line(4200, 4600, 24))
        need(rc == 0, "base and expansion with enough trees should pass: rc=%s\n%s" % (rc, out))
        rc, out = run(td, "exempt", [("htow", 0.0, 0.0, 0)], line(300, 600, 3),
                      "// BASE_TREES_OK map :: desert mission without lumber by design\nfunction main takes nothing returns nothing\nendfunction\n")
        need(rc == 0, "BASE_TREES_OK exemption not honoured: rc=%s\n%s" % (rc, out))
    for e in ERRORS:
        print("FAIL", e)
    print("RESULT selftest_base_trees: %s (%d FAIL)" % ("FAIL" if ERRORS else "PASS", len(ERRORS)))
    return 1 if ERRORS else 0


if __name__ == "__main__":
    sys.exit(main())
