#!/usr/bin/env python3
"""Regression selftest for custom race icons: good and bad units, heroes and buildings in real packed maps."""
import io
import json
import os
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path[:0] = [HERE, os.path.join(ROOT, "tools", "lib", "wc3")]
from PIL import Image  # noqa: E402
import blp  # noqa: E402
from mpq import write_mpq  # noqa: E402
from selftest_icon_anatomy import icon  # noqa: E402

BS = chr(92)
CB = "ReplaceableTextures" + BS + "CommandButtons" + BS
DIS = "ReplaceableTextures" + BS + "CommandButtonsDisabled" + BS
CHECK = os.path.join(HERE, "check_custom_race_icons.py")


def w3u(objects):
    tables = ([], [])
    for base, new, mods in objects:
        b = bytearray(base.encode() + (new.encode() if new else b"\0\0\0\0"))
        b += struct.pack("<i", len(mods))
        for k, v in mods.items():
            b += k.encode() + struct.pack("<i", 3) + v.encode("utf8") + b"\0" + b"\0\0\0\0"
        tables[1 if new else 0].append(bytes(b))
    out = struct.pack("<i", 2)
    for t in tables:
        out += struct.pack("<i", len(t)) + b"".join(t)
    return out


def encode(im, fmt):
    if fmt == "tga":
        buf = io.BytesIO()
        im.save(buf, format="TGA")
        return buf.getvalue()
    return blp.write_blp1(im)


def build(td, c):
    os.makedirs(td)
    fmt = c.get("format", "blp")
    defs = [("h001", "hfoo", "Ash Guard", "unit"), ("H902", "Hpal", "Ash Champion", "hero"),
            ("h002", "hbar", "Ash Hall", "building")]
    files = {}
    objects = []
    race = {"units": []}
    art = {}

    def add_icon(path, im):
        files[path.replace("/", BS)] = encode(im, path.rsplit(".", 1)[-1].lower())
        fn = path.replace("/", BS).split(BS)[-1]
        ids = {"BTNAshh001": 1, "BTNAshH902": 2, "BTNAshh002": 3,
               "BTNCustomFootman": 1}
        seed = ids.get(fn.rsplit(".", 1)[0], 3)
        if c.get("copy") and "h002" in fn:
            seed = 1
        dis = icon(bevel=False, grey=True, seed=seed)
        if c.get("art") == "colour_disabled":
            dis = im
        files[DIS + "DIS" + fn] = encode(dis, path.rsplit(".", 1)[-1].lower())

    for seed, (uid, base, name, kind) in enumerate(defs, 1):
        im = icon(bevel=c.get("art") != "flat_border" or uid != "h001", seed=seed)
        path = "war3mapImported" + BS + "BTNAsh" + uid + "." + fmt
        if c.get("same") and uid == "h002":
            path = "war3mapImported" + BS + "BTNAsh" + c["same"] + "." + fmt
        if c.get("copy") and uid == "h002":
            im = art[c["copy"]]
        art[uid] = im
        add_icon(path, im)
        if uid in c.get("set", {}):
            path = c["set"][uid].replace("{CB}", CB)
            if "BTNCustom" in path:
                add_icon(path, im)
        mods = {"uico": path, "utra": "", "ubui": "", "usei": ""}
        if uid in c.get("remove", []):
            del mods["uico"]
        objects.append((base, uid, mods))
        race["units"].append({"id": uid, "name": name, "kind": kind})

    # Stock overrides and unrelated custom mission units are outside the custom race.
    objects.append(("hkni", None, {"uico": CB + "BTNKnight.blp"}))
    objects.append(("hfoo", "h900", {}))

    for key, vals in c.get("extra", {}).items():
        race.setdefault(key, []).extend(vals)
    if c.get("exceptions"):
        race["icon_exceptions"] = c["exceptions"]
    if c.get("linked"):
        objects[2][2]["utra"] = "h003"
        objects.append(("hfoo", "h003", {}))
    if c.get("separate_hero"):
        objects.append(("Hpal", "H903", {}))
        race["heroes"] = [{"id": "H903", "name": "Second Champion"}]
    if c.get("unchanged"):
        race["units"].append({"id": "hfoo", "name": "Unchanged Soldier"})
        files["war3map.j"] = b"function main takes nothing returns nothing\n    call CreateUnit(Player(0), 'hfoo', 0, 0, 0)\nendfunction\n"
    if c.get("skin"):
        files["war3mapSkin.w3u"] = w3u([("hfoo", "h001", {"uico": CB + "BTNFootman.blp"})])
    active = "war3mapImported" + BS + "BTNAshh001." + fmt
    if c.get("drop") == "active":
        del files[active]
    elif c.get("drop") == "disabled":
        del files[DIS + "DISBTNAshh001." + fmt]
    elif c.get("drop") == "corrupt":
        files[active] = b"not an image"
    files["war3map.w3u"] = w3u(objects)
    files["war3map.wts"] = ("STRING 1\n{\n" + CB + "BTNFootman.blp\n}\n").encode()
    mp = os.path.join(td, "Race.w3x")
    write_mpq(mp, files, raw=True)
    if not c.get("no_race"):
        with open(os.path.join(td, "race_ash.json"), "w", encoding="utf8") as fh:
            json.dump(race, fh)
        pack = os.path.join(td, "pack")
        if c["name"] == "good_all_custom":
            os.makedirs(pack)
            for n, b in files.items():
                full = os.path.join(pack, n.replace(BS, os.sep))
                os.makedirs(os.path.dirname(full), exist_ok=True)
                with open(full, "wb") as fh:
                    fh.write(b)
            with open(os.path.join(pack, "race_ash.json"), "w", encoding="utf8") as fh:
                json.dump(race, fh)
    if c.get("note"):
        with open(os.path.join(td, "Design_Note_Race.md"), "w", encoding="utf8") as fh:
            fh.write(c["note"] + "\n")
    return mp


def run(*args):
    r = subprocess.run([sys.executable, CHECK, *args], capture_output=True, text=True, cwd=ROOT, timeout=60)
    return r.returncode, r.stdout + r.stderr


def main():
    with open(os.path.join(ROOT, "tests", "fixtures", "custom_race_icons", "cases.json"), encoding="utf8") as fh:
        cases = json.load(fh)
    errors = []
    with tempfile.TemporaryDirectory() as td:
        for c in cases:
            mp = build(os.path.join(td, c["name"]), c)
            extra = []
            if c["name"] == "good_all_custom":
                extra = ["--montage", os.path.join(td, "review.png")]
            rc, out = run(mp, *extra)
            if c["expect"] == "PASS":
                ok = rc == 0 and "RESULT PASS" in out
            elif c["expect"] == "WARN":
                ok = rc == 0 and "RESULT WARN" in out and "RESULT PASS" not in out and any(l.startswith("WARN") for l in out.splitlines())
            else:
                ok = rc == 1 and any(l.startswith("FAIL") and c["expect"] in l for l in out.splitlines())
            if not ok or "Traceback" in out:
                errors.append("%s: expected %s, got rc=%s\n%s" % (c["name"], c["expect"], rc, out))
        good = os.path.join(td, "good_all_custom")
        rc, out = run(os.path.join(good, "pack"))
        if rc != 0:
            errors.append("extracted pack failed:\n" + out)
        for uid, kind in (("h001", "unit"), ("H902", "hero"), ("h002", "building")):
            if "ICON %s | %s |" % (uid, kind) not in out:
                errors.append("audit listing lacks %s %s" % (kind, uid))
        for label in ("large", "64", "40"):
            p = os.path.join(td, "review_%s.png" % label)
            try:
                with Image.open(p) as im:
                    im.verify()
            except (OSError, ValueError):
                errors.append("missing or invalid montage: " + label)

        bad = os.path.join(td, "bad_unit_inherits_stock", "Race.w3x")
        rc, out = run(bad)
        if "BTNFootman.blp | inherited from hfoo" not in out and os.path.isfile(
                os.path.join(os.environ.get("WC3_STOCK_DATA", ""), "units", "unitskin.txt")):
            errors.append("inherited stock icon was not listed:\n" + out)
        env = dict(os.environ, WC3_STOCK_DATA=os.path.join(td, "no-stock-data"))
        r = subprocess.run([sys.executable, CHECK, bad], capture_output=True, text=True, cwd=ROOT, env=env, timeout=60)
        if r.returncode != 1 or "FAIL h001" not in r.stdout:
            errors.append("inherited icon passed without stock data:\n" + r.stdout + r.stderr)

    with open(os.path.join(HERE, "run_all_checks.sh"), encoding="utf8") as fh:
        if "check_custom_race_icons" not in fh.read():
            errors.append("check_custom_race_icons is not in the delivery gate")
    with open(os.path.join(ROOT, ".github", "workflows", "pr-gate.yml"), encoding="utf8") as fh:
        if "tools/wc3/selftest_custom_race_icons.py" not in fh.read():
            errors.append("selftest_custom_race_icons is not in the PR gate")
    for e in errors:
        print("FAIL", e)
    print("RESULT selftest_custom_race_icons: %s (%d cases, %d FAIL)" % ("FAIL" if errors else "PASS", len(cases), len(errors)))
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
