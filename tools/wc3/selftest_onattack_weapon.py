#!/usr/bin/env python3
"""Regression selftest: check_onattack_weapon.py fails custom units that carry an on-attack passive such as Slow Poison
on an artillery weapon without a scripted debuff, and passes missile carriers and scripted artillery debuffs.

Run from the repository root:
  python3 tools/wc3/selftest_onattack_weapon.py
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

CHECK = os.path.join(HERE, "check_onattack_weapon.py")
ERRORS = []
PLAIN = b"function main takes nothing returns nothing\nendfunction\n"
SCRIPTED = b"function OnDamage takes nothing returns nothing\n    call UnitAddAbility(udg_Dummy, 'A001')\n    call IssueTargetOrder(udg_Dummy, \"slow\", GetTriggerUnit())\nendfunction\nfunction Setup takes nothing returns nothing\n    call UnitAddAbility(udg_Siege, 'Aspo')\nendfunction\n"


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


def run(td, name, custom, script=PLAIN):
    mp = os.path.join(td, name + ".w3x")
    write_mpq(mp, {"war3map.j": script, "war3map.w3u": w3u(custom), "_rolled": True})
    r = subprocess.run([sys.executable, CHECK, mp], capture_output=True, text=True, cwd=ROOT)
    return r.returncode, r.stdout + r.stderr


def main():
    with tempfile.TemporaryDirectory() as td:
        rc, out = run(td, "siege_slow", [("ocat", "o001", {"uabi": "Abof,Aspo"})])
        need(rc != 0 and "onattack_passive_artillery" in out, "Slow Poison on artillery catapult not reported: rc=%s\n%s" % (rc, out))
        rc, out = run(td, "missile_slow", [("earc", "e001", {"uabi": "Aspo"})])
        need(rc == 0 and "FAIL " not in out, "Slow Poison on a missile archer wrongly reported: rc=%s\n%s" % (rc, out))
        rc, out = run(td, "scripted", [("ocat", "o001", {"uabi": "Abof,Aspo"})], SCRIPTED)
        need(rc == 0, "artillery carrier with scripted debuff wrongly reported: rc=%s\n%s" % (rc, out))
        rc, out = run(td, "plain_siege", [("ocat", "o002", {"uabi": "Abof"})])
        need(rc == 0, "artillery unit without on-attack passive wrongly reported: rc=%s\n%s" % (rc, out))
    for e in ERRORS:
        print("FAIL", e)
    print("RESULT selftest_onattack_weapon: %s (%d FAIL)" % ("FAIL" if ERRORS else "PASS", len(ERRORS)))
    return 1 if ERRORS else 0


if __name__ == "__main__":
    sys.exit(main())
