#!/usr/bin/env python3
"""Regression selftest: check_custom_race_inheritance.py compares inherited list fields (upgr, uabi, ...) against the real
stock data, or against the committed fallback table tools/wc3/stock_unit_lists.json when the stock data is not installed,
and always prints which source it uses. It also fails custom buildings that inherit the blight placement requirement
(upar=blighted) from an undead base in a non-undead race.

Run from the repository root:
  python3 tools/wc3/selftest_custom_race_inheritance.py
"""
import json
import os
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools", "lib", "wc3"))
from mpq import write_mpq  # noqa: E402

CHECK = os.path.join(HERE, "check_custom_race_inheritance.py")
ERRORS = []


def need(cond, msg):
    if not cond:
        ERRORS.append(msg)


def w3u(custom):
    """custom: list of (base, new id, {field: value}) -> war3map.w3u bytes"""
    out = struct.pack("<i", 2) + struct.pack("<i", 0) + struct.pack("<i", len(custom))
    for base, new, mods in custom:
        b = base.encode() + new.encode() + struct.pack("<i", len(mods))
        for fid, v in mods.items():
            if isinstance(v, int):
                b += fid.encode() + struct.pack("<i", 0) + struct.pack("<i", v) + b"\0\0\0\0"
            else:
                b += fid.encode() + struct.pack("<i", 3) + v.encode() + b"\0" + b"\0\0\0\0"
        out += b
    return out


def run(td, name, custom, units, env=None):
    d = os.path.join(td, name)
    os.makedirs(d)
    mp = os.path.join(d, "Race.w3x")
    j = "function main takes nothing returns nothing\n" + "".join("    call CreateUnit(Player(0), '%s', 0, 0, 0)\n" % u["id"] for u in units) + "endfunction\n"
    write_mpq(mp, {"war3map.j": j.encode(), "war3map.w3u": w3u(custom)})
    json.dump({"name": "Test Race", "units": units, "upgrades": []}, open(os.path.join(d, "race_test.json"), "w"))
    e = dict(os.environ)
    if env:
        e.update(env)
    p = subprocess.run([sys.executable, CHECK, mp], capture_output=True, text=True, env=e, cwd=ROOT)
    return p.returncode, p.stdout + p.stderr


ALL_EMPTY = {f: "" for f in ("ubui", "utra", "ures", "upgr", "uabi", "uhab", "usei", "umki")}
NOSTOCK = {"WC3_STOCK_DATA": "/nonexistent/wc3-stock-data"}


def main():
    worker = {"id": "h001", "name": "Worker", "kind": "unit"}
    hall = {"id": "h000", "name": "Hall", "kind": "building"}
    with tempfile.TemporaryDirectory() as td:
        # 1) peasant-based worker overrides every list except upgr: inherits Rhlh,Rguv -> must FAIL (both sources)
        mods = dict(ALL_EMPTY)
        mods.pop("upgr")
        mods["urac"] = "human"
        for label, env in (("stock data", None), ("fallback", NOSTOCK)):
            rc, out = run(td, "upgr_" + label.replace(" ", "_"), [("hpea", "h001", mods)], [worker], env)
            need(rc != 0 and "upgr inherited from hpea" in out,
                 "%s: peasant-based worker without upgr override (inherits Rhlh,Rguv) not reported: rc=%s\n%s" % (label, rc, out))
            need("INFO custom_race_inheritance: stock lists from" in out, "%s: no INFO line naming the stock list source" % label)
            if label == "fallback":
                need("fallback" in out, "fallback: INFO line does not say the committed fallback table is used:\n" + out)
        # 2) same worker with upgr overridden to empty -> PASS
        good = dict(ALL_EMPTY)
        good["urac"] = "human"
        rc, out = run(td, "upgr_ok", [("hpea", "h001", good)], [worker])
        need(rc == 0, "peasant-based worker overriding every list field should pass: rc=%s\n%s" % (rc, out))

        # 3) blight: human race, building on Crypt (uzig) without upar override -> FAIL
        crypt = dict(ALL_EMPTY)
        crypt["urac"] = "human"
        units = [worker, hall]
        for label, env in (("stock data", None), ("fallback", NOSTOCK)):
            rc, out = run(td, "blight_" + label.replace(" ", "_"), [("hpea", "h001", good), ("uzig", "h000", crypt)], units, env)
            need(rc != 0 and "h000" in out and "needs blight" in out,
                 "%s: human building on Crypt base inheriting upar=blighted not reported: rc=%s\n%s" % (label, rc, out))
        # 4) same building with upar set empty -> PASS
        fixed = dict(crypt)
        fixed["upar"] = ""
        rc, out = run(td, "blight_ok", [("hpea", "h001", good), ("uzig", "h000", fixed)], units)
        need(rc == 0, "human building on Crypt base with upar empty should pass: rc=%s\n%s" % (rc, out))
        # 5) undead race, building on Crypt keeping blight -> PASS (blight is correct for undead)
        uw = dict(ALL_EMPTY)
        uw["urac"] = "undead"
        ub = dict(ALL_EMPTY)
        rc, out = run(td, "blight_undead", [("uaco", "h001", uw), ("uzig", "h000", ub)], units)
        need("needs blight" not in out, "undead race building on Crypt base must keep blight without FAIL:\n" + out)
        # 6) #113 blight creation: race declares blight_rule=none, building on uzig inherits Abgs -> FAIL
        b_bad = dict(ALL_EMPTY); b_bad.pop("uabi"); b_bad["urac"] = "human"; b_bad["upar"] = ""
        d_b = os.path.join(td, "blight_create_bad"); os.makedirs(d_b)
        mp_b = os.path.join(d_b, "M.w3x")
        write_mpq(mp_b, {"war3map.w3u": w3u([("hpea", "h001", good), ("uzig", "h000", b_bad)]), "war3map.j": b"function main takes nothing returns nothing\nendfunction\n"})
        open(os.path.join(d_b, "race_test.json"), "w").write(json.dumps({"units": units, "upgrades": [], "allowed": ["Abgs", "Abgl", "Abgm"], "blight_rule": "none"}))
        r_b = subprocess.run([sys.executable, CHECK, mp_b], capture_output=True, text=True, cwd=ROOT)
        need(r_b.returncode != 0 and "violating race blight_rule=none" in (r_b.stdout + r_b.stderr),
             "#113 blight_rule=none with inherited Abgs must FAIL: rc=%s\n%s" % (r_b.returncode, r_b.stdout + r_b.stderr))
        # 7) #113 blight creation: same race with uabi cleared -> PASS
        b_ok = dict(ALL_EMPTY); b_ok["urac"] = "human"; b_ok["upar"] = ""
        d_ok = os.path.join(td, "blight_create_ok"); os.makedirs(d_ok)
        mp_ok = os.path.join(d_ok, "M.w3x")
        write_mpq(mp_ok, {"war3map.w3u": w3u([("hpea", "h001", good), ("uzig", "h000", b_ok)]), "war3map.j": b"function main takes nothing returns nothing\nendfunction\n"})
        open(os.path.join(d_ok, "race_test.json"), "w").write(json.dumps({"units": units, "upgrades": [], "allowed": ["Abgs", "Abgl", "Abgm"], "blight_rule": "none"}))
        r_ok = subprocess.run([sys.executable, CHECK, mp_ok], capture_output=True, text=True, cwd=ROOT)
        need(r_ok.returncode == 0, "#113 blight_rule=none with cleared uabi should PASS: rc=%s\n%s" % (r_ok.returncode, r_ok.stdout + r_ok.stderr))
        # 8) #109 building role: tower based on hhou (Farm) inheriting ufma>0 and uaen=0 -> FAIL
        tower = {"id": "h002", "name": "Watch Tower", "kind": "building", "role": "tower"}
        t_bad = dict(ALL_EMPTY); t_bad["urac"] = "human"
        rc, out = run(td, "role_tower_bad", [("hpea", "h001", good), ("hhou", "h002", t_bad)], [worker, tower])
        need(rc != 0 and "inherits supply ufma=" in out and "effective uaen=0" in out,
             "#109 tower on hhou inheriting supply & uaen=0 must FAIL: rc=%s\n%s" % (rc, out))
        # 9) #109 building role: same tower resets ufma=0 and sets uaen=1 -> PASS
        t_ok = dict(ALL_EMPTY); t_ok["urac"] = "human"; t_ok["ufma"] = 0; t_ok["uaen"] = 1
        rc, out = run(td, "role_tower_ok", [("hpea", "h001", good), ("hhou", "h002", t_ok)], [worker, tower])
        need(rc == 0, "#109 tower resetting ufma=0 and uaen=1 should PASS: rc=%s\n%s" % (rc, out))
        # Missing race JSON is never a silent PASS, for either custom-race check.
        dm = os.path.join(td, "missing_race")
        os.makedirs(dm)
        mp_m = os.path.join(dm, "M.w3x")
        write_mpq(mp_m, {"war3map.w3u": w3u([("hpea", "h001", good)]), "war3map.j": b"function main takes nothing returns nothing\nendfunction\n"})
        for checker in (CHECK, os.path.join(HERE, "check_custom_race_icons.py")):
            note = os.path.join(dm, "custom_race_test.md")
            if os.path.exists(note):
                os.remove(note)
            for declared in (False, True):
                if declared:
                    with open(note, "w") as fh:
                        fh.write("Custom race design.\n")
                r_m = subprocess.run([sys.executable, checker, mp_m], capture_output=True, text=True, cwd=ROOT)
                out_m = r_m.stdout + r_m.stderr
                want = "FAIL" if declared else "WARN"
                need(r_m.returncode == (1 if declared else 0) and want + " " in out_m
                     and "RESULT " + want in out_m and "RESULT PASS" not in out_m,
                     "%s missing race JSON (declared=%s) must %s: rc=%s\n%s"
                     % (os.path.basename(checker), declared, want, r_m.returncode, out_m))
    for e in ERRORS:
        print("FAIL", e)
    print("RESULT selftest_custom_race_inheritance: %s (%d FAIL)" % ("FAIL" if ERRORS else "PASS", len(ERRORS)))
    return 1 if ERRORS else 0


if __name__ == "__main__":
    sys.exit(main())
