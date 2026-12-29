#!/usr/bin/env python3
"""Selftest for issue #108: custom attack targets (ua1g/ua2g) must preserve stock debris/structure targetability."""
import io, struct, sys, tempfile
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "wc3"))
sys.path.insert(0, str(ROOT / "tools" / "lib" / "wc3"))
from mpq import write_mpq
import check_attack_type as CAT


def _pack_w3u(entries):
    out = bytearray(struct.pack("<ii", 2, 0))
    out += struct.pack("<i", len(entries))
    for orig, new, mods in entries:
        out += orig.encode("latin1") + new.encode("latin1")
        out += struct.pack("<i", len(mods))
        for fid, t, v in mods:
            out += fid.encode("latin1") + struct.pack("<i", t)
            out += str(v).encode("utf8") + b"\0"
            out += b"\0\0\0\0"
    return bytes(out)


def _run(entries, jass="function main takes nothing returns nothing\nendfunction\n"):
    with tempfile.TemporaryDirectory() as td:
        mp = Path(td) / "t.w3x"
        write_mpq(str(mp), {"war3map.w3u": _pack_w3u(entries), "war3map.j": jass.encode("utf8")})
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = CAT.check(str(mp))
        return rc, buf.getvalue()


def main():
    # Known-bad: custom hero overrides ua1g to ground,air,enemy -> drops debris & structure
    rc, out = _run([
        ("Hamg", "H001", [
            ("unam", 3, "Archmage Custom"),
            ("ua1t", 3, "hero"),
            ("ua1g", 3, "ground,air,enemy"),
        ])
    ])
    assert rc != 0 and "drops stock target class(es) debris,structure" in out, (rc, out)
    print("  ok   #108 known-bad: ua1g='ground,air,enemy' fails for dropping debris,structure")

    # Known-good: preserves stock target classes
    rc2, out2 = _run([
        ("Hamg", "H001", [
            ("unam", 3, "Archmage Custom"),
            ("ua1t", 3, "hero"),
            ("ua1g", 3, "ground,structure,debris,air,item,ward"),
        ])
    ])
    assert rc2 == 0, (rc2, out2)
    print("  ok   #108 known-good: stock-complete ua1g passes")

    print("SELFTEST PASS")


if __name__ == "__main__":
    main()
