#!/usr/bin/env python3
"""Regression selftest: check_speaker_registry.py warns about speaking characters without a SPEAKER registry entry and
fails when a named non-hero speaker's custom unit does not carry the character name or title as unam.

Run from the repository root:
  python3 tools/wc3/selftest_speaker_registry.py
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

CHECK = os.path.join(HERE, "check_speaker_registry.py")
ERRORS = []
SCRIPT = b'''function main takes nothing returns nothing\n    call TransmissionFromUnitWithNameBJ(GetPlayersAll(), gg_unit_hfoo_0001, "Captain", "Mira the Warden", "Hold the ford!", bj_TIMETYPE_ADD, 3.0, true)\nendfunction\n'''
REG = "SPEAKER: Mira the Warden | unit h001 | fate stays at the ford | purpose guards the crossing\n"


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


def run(td, name, custom, note):
    d = os.path.join(td, name)
    os.makedirs(d)
    mp = os.path.join(d, "Mission.w3x")
    write_mpq(mp, {"war3map.j": SCRIPT, "war3map.w3u": w3u(custom), "_rolled": True})
    if note is not None:
        open(os.path.join(d, "Design_Note.md"), "w").write(note)
    r = subprocess.run([sys.executable, CHECK, mp], capture_output=True, text=True, cwd=ROOT)
    return r.returncode, r.stdout + r.stderr


def main():
    with tempfile.TemporaryDirectory() as td:
        rc, out = run(td, "noreg", [("hfoo", "h001", {"unam": "Mira the Warden"})], "# Design Note\nStory.\n")
        need("speaker_registry_missing" in out, "speaker without registry entry not warned:\n" + out)
        rc, out = run(td, "generic", [("hfoo", "h001", {"unam": "Footman"})], REG)
        need(rc != 0 and "speaker_name_not_on_unit" in out, "generic unit name for named speaker not reported: rc=%s\n%s" % (rc, out))
        rc, out = run(td, "good", [("hfoo", "h001", {"unam": "Mira the Warden"})], REG)
        need(rc == 0 and "WARN " not in out, "registered named speaker wrongly reported: rc=%s\n%s" % (rc, out))
    for e in ERRORS:
        print("FAIL", e)
    print("RESULT selftest_speaker_registry: %s (%d FAIL)" % ("FAIL" if ERRORS else "PASS", len(ERRORS)))
    return 1 if ERRORS else 0


if __name__ == "__main__":
    sys.exit(main())
