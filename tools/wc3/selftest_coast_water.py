#!/usr/bin/env python3
"""Regression selftest: check_coast_water.py fails a coast/harbor map whose water is only token pools and passes a coast
with broad water; maps that are not coast places are skipped.

Run from the repository root:
  python3 tools/wc3/selftest_coast_water.py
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

CHECK = os.path.join(HERE, "check_coast_water.py")
ERRORS = []


def need(cond, msg):
    if not cond:
        ERRORS.append(msg)


def w3e(w, h, water_fn):
    out = b"W3E!" + struct.pack("<i", 11) + b"L" + struct.pack("<i", 0)
    out += struct.pack("<i", 1) + b"Ldrt" + struct.pack("<i", 1) + b"CLdi"
    out += struct.pack("<iiff", w, h, 0.0, 0.0)
    for y in range(h):
        for x in range(w):
            flags = 0x40 if water_fn(x, y) else 0
            out += struct.pack("<hhBBB", 0x2000, 0x2000, flags, 0, 0)
    return out


def run(td, name, terrain, script):
    mp = os.path.join(td, name + ".w3x")
    write_mpq(mp, {"war3map.j": script.encode(), "war3map.w3e": terrain, "_rolled": True})
    r = subprocess.run([sys.executable, CHECK, mp], capture_output=True, text=True, cwd=ROOT)
    return r.returncode, r.stdout + r.stderr


def pools(x, y):
    # a few 3x3 token pools
    return any(abs(x - cx) <= 1 and abs(y - cy) <= 1 for cx, cy in ((8, 8), (20, 30), (40, 12), (50, 50)))


def main():
    coast = "// Design: coastal harbor with a quay and a lighthouse\nfunction main takes nothing returns nothing\nendfunction\n"
    plain = "function main takes nothing returns nothing\nendfunction\n"
    with tempfile.TemporaryDirectory() as td:
        rc, out = run(td, "HarborPools", w3e(64, 64, pools), coast)
        need(rc != 0 and "coast_water" in out, "coast harbor with only token pools not reported: rc=%s\n%s" % (rc, out))
        rc, out = run(td, "HarborSea", w3e(64, 64, lambda x, y: x >= 40), coast)
        need(rc == 0, "coast harbor with broad sea water should pass: rc=%s\n%s" % (rc, out))
        rc, out = run(td, "ForestPools", w3e(64, 64, pools), plain)
        need(rc == 0, "map that is not a coast place must be skipped: rc=%s\n%s" % (rc, out))
        rc, out = run(td, "HarborExempt", w3e(64, 64, pools), coast + "// COAST_WATER_OK dry harbor by story\n")
        need(rc == 0, "COAST_WATER_OK exemption not honoured: rc=%s\n%s" % (rc, out))
    for e in ERRORS:
        print("FAIL", e)
    print("RESULT selftest_coast_water: %s (%d FAIL)" % ("FAIL" if ERRORS else "PASS", len(ERRORS)))
    return 1 if ERRORS else 0


if __name__ == "__main__":
    sys.exit(main())
