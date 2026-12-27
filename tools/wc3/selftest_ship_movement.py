#!/usr/bin/env python3
"""Regression selftest: check_ship_movement.py fails custom ship units whose movement type is amphibious (inherited from an
amphibious base such as the Giant Sea Turtle) and passes ships with float movement.

Run from the repository root:
  python3 tools/wc3/selftest_ship_movement.py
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

CHECK = os.path.join(HERE, "check_ship_movement.py")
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


def run(td, name, custom, script="function main takes nothing returns nothing\nendfunction\n"):
    mp = os.path.join(td, name + ".w3x")
    write_mpq(mp, {"war3map.j": script.encode(), "war3map.w3u": w3u(custom)})
    p = subprocess.run([sys.executable, CHECK, mp], capture_output=True, text=True, cwd=ROOT)
    return p.returncode, p.stdout + p.stderr


def main():
    with tempfile.TemporaryDirectory() as td:
        rc, out = run(td, "turtle_ship", [("ntrt", "h001", {"unam": "Merchant Ship"})])
        need(rc != 0 and "h001" in out and "amph" in out, "ship based on the amphibious Giant Sea Turtle not reported: rc=%s\n%s" % (rc, out))
        rc, out = run(td, "turtle_ship_float", [("ntrt", "h001", {"unam": "Merchant Ship", "umvt": "float"})])
        need(rc == 0, "ship based on the turtle with umvt=float should pass: rc=%s\n%s" % (rc, out))
        rc, out = run(td, "transport", [("hbot", "h002", {"unam": "Ferry"})])
        need(rc == 0, "ship based on the float transport ship should pass: rc=%s\n%s" % (rc, out))
        rc, out = run(td, "foot_boat", [("hbot", "h003", {"unam": "Rowboat", "umvt": "foot"})])
        need(rc != 0 and "h003" in out, "boat with umvt=foot not reported: rc=%s\n%s" % (rc, out))
        rc, out = run(td, "not_ship", [("hfoo", "h004", {"unam": "Footman"})])
        need(rc == 0, "non-ship unit must not be checked: rc=%s\n%s" % (rc, out))
        rc, out = run(td, "exempt", [("ntrt", "h001", {"unam": "Merchant Ship"})],
                      "// SHIP_MOVEMENT_OK h001 :: amphibious landing craft by design\nfunction main takes nothing returns nothing\nendfunction\n")
        need(rc == 0, "SHIP_MOVEMENT_OK exemption not honoured: rc=%s\n%s" % (rc, out))
        need("INFO check_ship_movement" in out, "no INFO line naming the stock data source")
    for e in ERRORS:
        print("FAIL", e)
    print("RESULT selftest_ship_movement: %s (%d FAIL)" % ("FAIL" if ERRORS else "PASS", len(ERRORS)))
    return 1 if ERRORS else 0


if __name__ == "__main__":
    sys.exit(main())
