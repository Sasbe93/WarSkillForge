#!/usr/bin/env python3
"""Selftest for data/wc3/tech/check_tech_wc3.py (issue #103):
- custom upgrade greq per level overrides stock level_requires
- custom unit derived from a stock base is registered in EQ[orig]
- known-bad custom greq pointing to an unavailable unit still fails.
"""
import json, os, struct, subprocess, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT.joinpath("tools", "lib", "wc3")))
from mpq import write_mpq


def _pack_obj(entries, levels=False):
    """Build a minimal v2 w3u/w3q object file.
    entries: list of (orig, new, [(fid, lv, type_id, val), ...]) in table 1 (custom).
    """
    out = bytearray(struct.pack("<ii", 2, 0))  # ver=2, table0 count=0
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
            elif t in (1, 2):
                out += struct.pack("<f", float(v))
            else:
                out += str(v).encode("utf8") + b"\0"
            out += b"\0\0\0\0"
    return bytes(out)


def _pack_units_doo(units):
    """units: list of (rawcode, owner, x, y)"""
    rows = []
    for idx, (uid, owner, x, y) in enumerate(units, 1):
        bb = (
            struct.pack("<4sif", uid.encode("latin1"), 0, float(x))
            + struct.pack("<ffffffBi", float(y), 0.0, 0.0, 1.0, 1.0, 1.0, 2, int(owner))
            + bytes(2)
            + struct.pack("<iiiiif", -1, -1, -1, 0, 12500, -1.0)
            + struct.pack("<iiiiii", 1, 0, 0, 0, 0, 0)
            + struct.pack("<i", 0)
            + b"\x01\x00\x00\x00"
            + struct.pack("<iii", -1, -1, idx)
        )
        rows.append(bb)
    return b"W3do" + struct.pack("<iii", 8, 11, len(rows)) + b"".join(rows)


def _run_checker(w3u_entries, w3q_entries, placed_units, jass="function main takes nothing returns nothing\nendfunction\n", race=None):
    with tempfile.TemporaryDirectory() as td:
        mp = Path(td) / "test_tech.w3x"
        files = {
            "war3mapUnits.doo": _pack_units_doo(placed_units),
            "war3map.j": jass.encode("utf8"),
        }
        if w3u_entries:
            files["war3map.w3u"] = _pack_obj(w3u_entries, levels=False)
        if w3q_entries:
            files["war3map.w3q"] = _pack_obj(w3q_entries, levels=True)
        write_mpq(str(mp), files)
        extra = []
        if race is not None:
            rp = Path(td) / "race_probe.json"
            rp.write_text(json.dumps(race))
            extra = ["--race", str(rp)]
        r = subprocess.run(
            [sys.executable, str(ROOT / "data" / "wc3" / "tech" / "check_tech_wc3.py"), str(mp)] + extra,
            capture_output=True,
            text=True,
        )
        return r.returncode, r.stdout + r.stderr


def main():
    # 1) Known-good: custom tier-2 hall h001 (base hkee) + custom upgrade R001 (base Rhme)
    # capped at glvl=2 with greq L1='', L2='h001', researched at hbla.
    # Also place hars (Arcane Sanctum, stock requires hkee) to prove h001 counts as EQ['hkee'].
    w3u = [
        ("hkee", "h001", [
            ("unam", 0, 3, "Citadel Keep"),
            ("uico", 0, 3, "ReplaceableTextures\\CommandButtons\\BTNCastle.blp"),
        ]),
        ("hbla", "h002", [
            ("unam", 0, 3, "Custom Forge"),
            ("uico", 0, 3, "ReplaceableTextures\\CommandButtons\\BTNBlacksmith.blp"),
            ("ures", 0, 3, "R001"),
        ]),
    ]
    w3q_good = [
        ("Rhme", "R001", [
            ("gnam", 1, 3, "Custom Steel"),
            ("gar1", 1, 3, "ReplaceableTextures\\CommandButtons\\BTNSteelMelee.blp"),
            ("glvl", 0, 0, 2),
            ("greq", 1, 3, ""),
            ("greq", 2, 3, "h001"),
        ]),
    ]
    placed = [
        ("h001", 0, 0.0, 0.0),
        ("h002", 0, 256.0, 0.0),
        ("hars", 0, 512.0, 0.0),
        ("hfoo", 0, 0.0, 256.0),
    ]
    rc, out = _run_checker(w3u, w3q_good, placed)
    r001_bad = [l for l in out.splitlines() if "[research]" in l and "R001" in l]
    assert not r001_bad, f"known-good custom greq failed for R001:\n{out}"
    hkee_bad = [l for l in out.splitlines() if "[research]" in l and "hkee" in l]
    assert not hkee_bad, f"known-good EQ[hkee] failed (h001 not treated as hkee):\n{out}"
    print("  ok   known-good: custom greq (glvl=2, L2=h001) and EQ[hkee] pass")

    # 2) Known-bad: custom upgrade R001 requires unavailable hcas at level 2 -> must report [tech]
    w3q_bad = [
        ("Rhme", "R001", [
            ("gnam", 1, 3, "Custom Steel"),
            ("gar1", 1, 3, "ReplaceableTextures\\CommandButtons\\BTNSteelMelee.blp"),
            ("glvl", 0, 0, 2),
            ("greq", 1, 3, ""),
            ("greq", 2, 3, "hcas"),
        ]),
    ]
    rc2, out2 = _run_checker(w3u, w3q_bad, placed)
    r001_bad2 = [l for l in out2.splitlines() if "[research]" in l and "R001" in l and "hcas" in l]
    assert r001_bad2, f"known-bad custom greq did not fail as expected:\n{out2}"
    print("  ok   known-bad: custom greq requiring unavailable hcas fails with [research]")

    # 3) Custom clones replace the production of their base; the base is not present through them.
    def unit(base, new, **fields):
        mods = [("unam", 0, 3, "Custom " + new), ("uico", 0, 3, "CustomIcon" + new + ".blp")]
        mods += [(k, 0, 3, v) for k, v in fields.items()]
        return (base, new, mods)

    def run(label, units, placed, present=(), absent=(), jass=None):
        spots = [(x, 0, float(i * 300), 0.0) for i, x in enumerate(placed)]
        if jass is None:
            rc, out = _run_checker(units, [], spots)
        else:
            rc, out = _run_checker(units, [], spots, jass)
        assert "Traceback" not in out, out
        for text in present:
            assert text in out, str(label) + ": expected " + repr(text) + chr(10) + out
        for text in absent:
            assert text not in out, str(label) + ": unexpected " + repr(text) + chr(10) + out
        print("  ok   " + label)

    replaced = [unit("obea", "o001", utra="", ures="", upgr="")]
    run("custom building replacing its base production hides nothing of its own",
        replaced, ["o001"], absent=["[okod]", "[Rovs]", "[obea]"])
    run("actual stock building beside a custom one still fails",
        replaced, ["o001", "obea"], present=["[okod]", "[Rovs]", "[obea]"])
    run("custom building inheriting production still fails",
        [unit("obea", "o001")], ["o001"], present=["[okod] producible at o001", "[Rovs]"])
    run("custom building explicitly offering stock units still fails",
        [unit("obea", "o001", utra="okod", ures="Rovs", upgr="")], ["o001"],
        present=["[okod] producible at o001", "[Rovs]"])

    # 4) Inherited special forms.
    worker = dict(ubui="", upgr="")
    for label, extra, kept, jass in [
        ("inherited", {}, True, None),
        ("retained", {"uabi": "Amil"}, True, None),
        ("removed", {"uabi": "Ahar"}, False, None),
        ("granted by script", {"uabi": "Ahar"}, True,
         "function main takes nothing returns nothing\ncall UnitAddAbility(null,'Amil')\nendfunction\n"),
    ]:
        run("militia form " + label, [unit("hpea", "h010", **worker, **extra)], ["h010"],
            present=["[hmil] producible at h010"] if kept else (),
            absent=() if kept else ["[hmil]"], jass=jass)

    # Probe whether a form without requirements is obtainable: another unit requires that form.
    def probe(label, base, form, fields, kept):
        race = {"units": [{
            "id": "h090", "name": "Form Probe", "kind": "unit", "race": "?",
            "produced_by": ["o011"], "how": "train", "requires": [form],
        }]}
        units = [
            unit(base, "o010", **fields),
            unit("hbla", "o011", utra="h090", ubui="", uupt="", ures="", upgr=""),
        ]
        spots = [("o010", 0, 0.0, 0.0), ("o011", 0, 300.0, 0.0)]
        rc, out = _run_checker(units, [], spots, race=race)
        assert "Traceback" not in out and "h090:" in out, label + chr(10) + out
        available = "h090:ok" in out
        assert available == kept, label + ": expected form " + form + " kept=" + str(kept) + chr(10) + out
        print("  ok   " + label)

    for label, base, form, fields, kept in [
        ("skeleton inherited", "unec", "uske", {}, True),
        ("skeleton retained", "unec", "uske", {"uabi": "Arai"}, True),
        ("skeleton removed", "unec", "uske", {"uabi": ""}, False),
        ("berserker inherited", "ohun", "otbk", {}, True),
        ("berserker retained", "ohun", "otbk", {"upgr": "Robk"}, True),
        ("berserker removed", "ohun", "otbk", {"upgr": ""}, False),
    ]:
        f = dict(ubui="", utra="", ures="", uupt="")
        f.update(fields)
        probe(label, base, form, f, kept)

    run("sacrifice retained", [unit("usap", "o010", uabi="Asac", upgr="")], ["o010"],
        present=["[ushd] producible at o010"])
    run("sacrifice removed", [unit("usap", "o010", uabi="", upgr="")], ["o010"],
        absent=["[ushd]"])
    run("explicitly offered form remains checked",
        [unit("hpea", "h010", ubui="hmil", uabi="", upgr="")], ["h010"],
        present=["[hmil] producible at h010"])

    # 5) Upgrade lists: only upgrades the custom unit still uses are relevant.
    run("inherited upgrades still report missing research", [unit("ohun", "o010")], ["o010"],
        present=["[Rome]", "[Rora]", "[Roar]"])
    run("replaced upgrade list does not report unrelated stock research",
        [unit("ohun", "o010", upgr="")], ["o010"], absent=["[research]"])
    run("retained stock upgrade still reports missing research",
        [unit("ohun", "o010", upgr="Rome")], ["o010"],
        present=["[Rome]"], absent=["[Rora]", "[Roar]"])
    run("stock unit beside custom unit still reports missing research",
        [unit("ohun", "o010", upgr="")], ["o010", "ohun"],
        present=["[Rome]", "[Rora]", "[Roar]"])

    # GEN-TECH-GROWS: a tech reason belongs to its own declaration line
    sys.path.insert(0, str(ROOT.joinpath('tools', 'wc3')))
    import check_tech_restriction as TR
    for _ending in ('\n', '\r\n'):
        _empty = TR.parse_level('TECH_LEVEL: full :: finale ::' + _ending + 'NEXT: unrelated following declaration')
        assert _empty is not None and _empty['why'] == '' and _empty['chapter'] == 'finale', _empty
        _good = TR.parse_level('TECH_LEVEL: full :: finale :: everything for the last stand' + _ending + 'NEXT: unrelated following declaration')
        assert _good is not None and _good['why'] == 'everything for the last stand' and _good['chapter'] == 'finale', _good
        _bare = TR.parse_level('TECH_LEVEL: early' + _ending + 'NEXT: unrelated following declaration')
        assert _bare is not None and _bare['level'] == 'early' and _bare['why'] == '', _bare
    print('PASS tech: reasons end with their TECH_LEVEL line')

    print("SELFTEST PASS")


if __name__ == "__main__":
    main()
