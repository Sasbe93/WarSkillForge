#!/usr/bin/env python3
"""Selftest for check_ability_visual_spec.py (#118, #119):
- #118 known-bad: passive poison ability references custom buff with empty fart/ftat -> FAIL
- #118 known-good: custom buff has visible fart + ftat -> PASS
- #119: VISUAL line without ref= emits visual_no_ref WARN; with ref= passes with 0 WARN.
"""
import struct, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "wc3"))
sys.path.insert(0, str(ROOT / "tools" / "lib" / "wc3"))

from mpq import write_mpq
import check_ability_visual_spec as CAV


def _pack_obj(entries, levels=False):
    out = bytearray(struct.pack("<ii", 2, 0))
    out += struct.pack("<i", len(entries))
    for orig, new, mods in entries:
        out += orig.encode("latin1") + new.encode("latin1")
        out += struct.pack("<i", len(mods))
        for fid, lv, t, v in mods:
            out += fid.encode("latin1") + struct.pack("<i", t)
            if levels:
                out += struct.pack("<ii", lv, 0)
            out += str(v).encode("utf8") + b"\0"
            out += b"\0\0\0\0"
    return bytes(out)


def _run(w3a, w3h, jass):
    with tempfile.TemporaryDirectory() as td:
        mp = Path(td) / "t.w3x"
        write_mpq(str(mp), {"war3map.w3a": w3a, "war3map.w3h": w3h, "war3map.j": jass.encode("utf8")})
        return CAV.check(str(mp))


def main():
    w3a = _pack_obj([
        ("Apo2", "A001", [
            ("anam", 0, 3, "Venom Fang"),
            ("abuf", 1, 3, "B001"),
        ])
    ], levels=True)

    # Known-bad #118 + #119: buff clears fart & ftat, VISUAL lacks ref=
    w3h_bad = _pack_obj([
        ("Bpoi", "B001", [
            ("ftip", 0, 3, "Venom Fang"),
            ("fart", 0, 3, ""),
            ("ftat", 0, 3, "none"),
        ])
    ], levels=False)
    j_noref = "// VISUAL A001 :: cast=attack; projectile=OrbVenomMissile; anchor=none (on-hit); impact=green burst; state=poison cloud + scripted ticks; end=fade\n"
    E, W, _ = _run(w3a, w3h_bad, j_noref)
    assert any("buff_no_icon" in e for e in E), E
    assert any("buff_no_target_art" in e for e in E), E
    assert any("visual_no_ref" in w for w in W), W
    print("  ok   known-bad: empty fart/ftat fail (#118) and missing ref= warns (#119)")

    # Known-good #118 + #119: visible fart & ftat + VISUAL with ref=
    w3h_good = _pack_obj([
        ("Bpoi", "B001", [
            ("ftip", 0, 3, "Venom Fang"),
            ("fart", 0, 3, "ReplaceableTextures\\CommandButtons\\BTNEnvenomedSpear.blp"),
            ("ftat", 0, 3, "Abilities\\Weapons\\PoisonSting\\PoisonStingTarget.mdl"),
        ])
    ], levels=False)
    j_ref = "// VISUAL A001 :: ref=Apo2 (Poison Sting); cast=attack; projectile=OrbVenomMissile; anchor=none (on-hit); impact=green burst; state=PoisonStingTarget + scripted ticks; end=fade\n"
    E2, W2, _ = _run(w3a, w3h_good, j_ref)
    assert not E2 and not W2, (E2, W2)
    print("  ok   known-good: visible fart/ftat and ref= pass cleanly")

    print("SELFTEST PASS")


if __name__ == "__main__":
    main()
