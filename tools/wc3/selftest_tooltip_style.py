#!/usr/bin/env python3
"""Selftest for check_unit_tooltips.py (#105, #106, #107):
- #105 multi-level weapon/armor upgrade exact per-level numbers FAIL, stock phrasing PASS
- #106 ability tooltip narrating UI/debuff presentation FAIL, in-world phrasing PASS
- #107 unit/ability tooltip leaking provenance words ("Imported ...") FAIL, clean tooltip PASS
"""
import io, struct, sys, tempfile
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "wc3"))
sys.path.insert(0, str(ROOT / "tools" / "lib" / "wc3"))

from mpq import write_mpq
import check_unit_tooltips as CUT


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
            if t == 0:
                out += struct.pack("<i", int(v))
            else:
                out += str(v).encode("utf8") + b"\0"
            out += b"\0\0\0\0"
    return bytes(out)


def _run(files):
    with tempfile.TemporaryDirectory() as td:
        mp = Path(td) / "t.w3x"
        write_mpq(str(mp), files)
        buf = io.StringIO()
        with redirect_stdout(buf):
            ok = CUT.check(str(mp))
        return ok, buf.getvalue()


def main():
    # #105 known-bad: upgrade states exact per-level damage number
    ok, out = _run({
        "war3map.w3q": _pack_obj([
            ("Rhra", "R001", [
                ("gnam", 1, 3, "Custom Bolts"),
                ("gub1", 1, 3, "Increases ranged and air attack damage by 2 per level."),
            ])
        ], levels=True)
    })
    assert not ok and "exact per-level damage/armor number" in out, out
    print("  ok   #105 known-bad: exact per-level damage number fails")

    # #105 known-good: stock WC3 phrasing naming units, Increases / Further increases
    ok, out = _run({
        "war3map.w3q": _pack_obj([
            ("Rhra", "R001", [
                ("gnam", 1, 3, "Custom Bolts"),
                ("gub1", 1, 3, "Increases the ranged attack damage of Riflemen and Mortar Teams."),
                ("gub1", 2, 3, "Further increases the ranged attack damage of Riflemen and Mortar Teams."),
            ])
        ], levels=True)
    })
    assert ok and "  WARN " not in out, out
    print("  ok   #105 known-good: stock phrasing passes cleanly")

    # #106 known-bad: ability tooltip narrates UI debuff display
    ok, out = _run({
        "war3map.w3a": _pack_obj([
            ("AHtc", "A001", [
                ("anam", 1, 3, "Frost Slam"),
                ("arut", 0, 3, "Slams the ground, dealing damage and slowing enemies. Slowed enemies show a negative Slow debuff."),
            ])
        ], levels=True)
    })
    assert not ok and "narrates UI/buff presentation" in out, out
    print("  ok   #106 known-bad: UI debuff narration fails")

    # #106 known-good: in-world effect only
    ok, out = _run({
        "war3map.w3a": _pack_obj([
            ("AHtc", "A001", [
                ("anam", 1, 3, "Frost Slam"),
                ("arut", 0, 3, "Slams the ground, dealing damage to nearby enemy land units and slowing their movement and attack rate."),
            ])
        ], levels=True)
    })
    assert ok, out
    print("  ok   #106 known-good: in-world ability tooltip passes")

    # #107 known-bad: provenance word "Imported" in building tooltip
    ok, out = _run({
        "war3map.w3u": _pack_obj([
            ("hpea", "h000", [("ubui", 0, 3, "h001")]),
            ("hwtw", "h001", [
                ("unam", 0, 3, "Watch Spire"),
                ("uhot", 0, 3, "W"),
                ("utip", 0, 3, "Build |cffffcc00W|ratch Spire"),
                ("utub", 0, 3, "Imported defensive tower that guards the base."),
            ]),
        ], levels=False)
    })
    assert not ok and "provenance/meta word" in out, out
    print("  ok   #107 known-bad: provenance word 'Imported' in tooltip fails")

    # #107 known-good: clean building tooltip
    ok, out = _run({
        "war3map.w3u": _pack_obj([
            ("hpea", "h000", [("ubui", 0, 3, "h001")]),
            ("hwtw", "h001", [
                ("unam", 0, 3, "Watch Spire"),
                ("uhot", 0, 3, "W"),
                ("utip", 0, 3, "Build |cffffcc00W|ratch Spire"),
                ("utub", 0, 3, "Defensive tower that guards the base."),
            ]),
        ], levels=False)
    })
    assert ok, out
    print("  ok   #107 known-good: clean building tooltip passes")

    print("SELFTEST PASS")


if __name__ == "__main__":
    main()
