#!/usr/bin/env python3
"""Regression selftest: check_dummy_casters.py fails script-created dummy casters whose mana pool cannot pay the spell
they are ordered to cast (stock summoned caster with 0 mana ordered to cast Slow) and abilities that do not exist, and
passes a custom Aloc helper with a mana pool and a 0-mana helper ability.

Run from the repository root:
  python3 tools/wc3/selftest_dummy_casters.py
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

CHECK = os.path.join(HERE, "check_dummy_casters.py")
ERRORS = []


def need(cond, msg):
    if not cond:
        ERRORS.append(msg)


def script(uid, abil):
    return ("function CastSlow takes nothing returns nothing\n    local unit d = CreateUnit(Player(PLAYER_NEUTRAL_PASSIVE), '%s', 0.0, 0.0, 0.0)\n"
            "    call UnitAddAbility(d, '%s')\n    call IssueTargetOrder(d, \"slow\", GetTriggerUnit())\nendfunction\n" % (uid, abil)).encode()


def obj(custom, levels=False):
    out = struct.pack("<i", 2) + struct.pack("<i", 0) + struct.pack("<i", len(custom))
    for base, new, mods in custom:
        b = base.encode() + new.encode() + struct.pack("<i", len(mods))
        for fid, t, v in mods:
            b += fid.encode() + struct.pack("<i", t)
            if levels:
                b += struct.pack("<ii", 1, 0)
            if t == 3:
                b += v.encode() + b"\0"
            else:
                b += struct.pack("<i", v)
            b += b"\0\0\0\0"
        out += b
    return out


def run(td, name, uid, abil, w3u=None, w3a=None):
    files = {"war3map.j": script(uid, abil), "_rolled": True}
    if w3u:
        files["war3map.w3u"] = obj(w3u)
    if w3a:
        files["war3map.w3a"] = obj(w3a, levels=True)
    if name == "none":
        files["war3map.j"] = b"function Spawn takes nothing returns nothing\n    call CreateUnit(Player(0), 'hfoo', 0.0, 0.0, 0.0)\nendfunction\n"
    mp = os.path.join(td, name + ".w3x")
    write_mpq(mp, files)
    r = subprocess.run([sys.executable, CHECK, mp], capture_output=True, text=True, cwd=ROOT)
    return r.returncode, r.stdout + r.stderr


def main():
    with tempfile.TemporaryDirectory() as td:
        rc, out = run(td, "uskm", "uskm", "Aslo")
        need(rc != 0 and "dummy_no_mana" in out, "0-mana stock dummy ordered to cast Slow not reported: rc=%s\n%s" % (rc, out))
        rc, out = run(td, "missing", "uskm", "Axyz")
        need(rc != 0 and "dummy_ability_missing" in out, "nonexistent helper ability not reported: rc=%s\n%s" % (rc, out))
        helper = [("uloc", "h001", [("uabi", 3, "Aloc,A001"), ("umpm", 0, 200), ("umdl", 3, ".mdx"), ("ucol", 0, 0)])]
        slow0 = [("Aslo", "A001", [("amcs", 0, 0)])]
        rc, out = run(td, "good", "h001", "A001", helper, slow0)
        need(rc == 0 and "FAIL " not in out, "custom Aloc helper with 0-mana Slow wrongly reported: rc=%s\n%s" % (rc, out))
        rc, out = run(td, "none", "hfoo", "Aloc")
        need(rc == 0, "created unit without spell abilities wrongly reported: rc=%s\n%s" % (rc, out))
    for e in ERRORS:
        print("FAIL", e)
    print("RESULT selftest_dummy_casters: %s (%d FAIL)" % ("FAIL" if ERRORS else "PASS", len(ERRORS)))
    return 1 if ERRORS else 0


if __name__ == "__main__":
    sys.exit(main())
