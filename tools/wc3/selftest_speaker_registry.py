#!/usr/bin/env python3
"""Regression selftest: check_speaker_registry.py warns about speaking characters without a SPEAKER registry entry and
fails when a named non-hero speaker's custom unit does not carry the character name or title as unam.
Speakers are found through every dialogue call form with its real signature (StorySay, StorySayType,
TransmissionFromUnitWithNameBJ, TransmissionFromUnitTypeWithNameBJ), colour codes stripped.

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
SCRIPT = b'''function main takes nothing returns nothing\n    call TransmissionFromUnitWithNameBJ(GetPlayersAll(), gg_unit_hfoo_0001, "Mira the Warden", null, "Hold the ford!", bj_TIMETYPE_SET, 3.0, true)\nendfunction\n'''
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


def run(td, name, custom, note, script=SCRIPT, extra_note=None):
    d = os.path.join(td, name)
    os.makedirs(d)
    mp = os.path.join(d, "Mission.w3x")
    write_mpq(mp, {"war3map.j": script, "war3map.w3u": w3u(custom), "_rolled": True})
    if note is not None:
        open(os.path.join(d, "Design_Note_Mission.md"), "w").write(note)
    if extra_note is not None:
        open(os.path.join(d, "Design_Note_Other.md"), "w").write(extra_note)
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
        variants = {
            "story_say": b'function main takes nothing returns nothing\n    call StorySay(gUnit, "Mira the Warden", "Hold the ford!", null, 3.0)\nendfunction\n',
            "story_say_type": b"function main takes nothing returns nothing\n    call StorySayType('hfoo', Player(0), \"Mira the Warden\", \"Hold the ford!\", null, 3.0)\nendfunction\n",
            "transmission_type": b"function main takes nothing returns nothing\n    call TransmissionFromUnitTypeWithNameBJ(GetPlayersAll(), Player(0), 'hfoo', \"Mira the Warden\", null, null, \"Hold the ford!\", bj_TIMETYPE_SET, 3.0, true)\nendfunction\n",
            "colour_code": b'function main takes nothing returns nothing\n    call StorySay(gUnit, "|cffffcc00Mira the Warden|r", "Hold the ford!", null, 3.0)\nendfunction\n',
        }
        for vname, vscript in variants.items():
            rc, out = run(td, vname, [("hfoo", "h001", {"unam": "Mira the Warden"})], "# Design Note\nStory.\n", script=vscript)
            need("speaker_registry_missing" in out and "Mira the Warden" in out,
                 "%s speaker without registry entry not warned:\n%s" % (vname, out))
            rc, out = run(td, vname + "_good", [("hfoo", "h001", {"unam": "Mira the Warden"})], REG, script=vscript)
            need(rc == 0 and "WARN " not in out,
                 "%s registered speaker wrongly reported: rc=%s\n%s" % (vname, rc, out))
        rc, out = run(td, "incomplete", [("hfoo", "h001", {"unam": "Mira the Warden"})],
                      "SPEAKER: Mira the Warden | unit h001\n")
        need("speaker_registry_incomplete" in out, "incomplete registry line not warned:\n" + out)
        rc, out = run(td, "other_map_note", [("hfoo", "h001", {"unam": "Mira the Warden"})],
                      "# Design Note\nStory.\n", extra_note=REG)
        need("speaker_registry_missing" in out,
             "registry line in another map's design note must not count:\n" + out)
        system = (b'function main takes nothing returns nothing\n'
                  b'    call StorySay(gUnit, "Hint", "The ford is north.", null, 3.0)\n'
                  b'    call StorySay(gUnit, "Narrator", "Winter came early.", null, 3.0)\nendfunction\n')
        rc, out = run(td, "system", [], "# Design Note\nStory.\n", script=system)
        need(rc == 0 and "WARN " not in out, "system/narrator labels must not need registry entries: rc=%s\n%s" % (rc, out))
    for e in ERRORS:
        print("FAIL", e)
    print("RESULT selftest_speaker_registry: %s (%d FAIL)" % ("FAIL" if ERRORS else "PASS", len(ERRORS)))
    return 1 if ERRORS else 0


if __name__ == "__main__":
    sys.exit(main())
