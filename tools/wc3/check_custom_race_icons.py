#!/usr/bin/env python3
"""Custom race icon audit (WC3-CUSTOM-RACE-ICONS): every custom unit, hero and building needs its own imported icon.
Lists the effective uico of every entry in the race_*.json files next to the map. Uses the actual map data, not the
icon planned in the race JSON.
Usage: check_custom_race_icons.py MAP.w3x|pack_dir [--race race.json ...] [--montage OUT.png]
"""
import argparse
import collections
import glob
import hashlib
import io
import json
import os
import re
import statistics
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path[:0] = [HERE, os.path.join(ROOT, "tools", "lib", "wc3")]
from mpqread import MPQ  # noqa: E402
import check_icons as CI  # noqa: E402

BS = chr(92)
DISABLED = "replaceabletextures" + BS + "commandbuttonsdisabled" + BS


def norm(p):
    """Case-insensitive game path with normalized separators."""
    p = str(p).replace("/", BS).strip().lower()
    return BS.join(x for x in p.split(BS) if x not in ("", "."))


def stem(p):
    return re.sub(r"\.(blp|tga|dds)$", "", norm(p))


def parse_units(b):
    if not b:
        return {}
    ver = struct.unpack_from("<i", b, 0)[0]
    if ver not in (1, 2):
        raise ValueError("unsupported unit object data version %d" % ver)
    out = {}
    p = 4
    for table in range(2):
        n = struct.unpack_from("<i", b, p)[0]
        p += 4
        for _ in range(n):
            base = b[p:p + 4].decode("latin1")
            new = b[p + 4:p + 8].decode("latin1")
            p += 8
            k = struct.unpack_from("<i", b, p)[0]
            p += 4
            mods = {}
            for _m in range(k):
                fid = b[p:p + 4].decode("latin1")
                t = struct.unpack_from("<i", b, p + 4)[0]
                p += 8
                if t == 3:
                    e = b.index(b"\0", p)
                    v = b[p:e].decode("utf8", "replace")
                    p = e + 1
                elif t in (0, 1, 2):
                    v = struct.unpack_from("<i" if t == 0 else "<f", b, p)[0]
                    p += 4
                else:
                    raise ValueError("unknown object field type %d" % t)
                p += 4
                if p > len(b):
                    raise ValueError("truncated unit object data")
                mods[fid] = v
            oid = new if table == 1 and new != "\0\0\0\0" else base
            if oid in out:
                raise ValueError("duplicate unit object %s" % oid)
            out[oid] = (base, mods, table == 1)
    return out


class Pack:
    def __init__(self, path):
        self.path = path
        self.dir = os.path.isdir(path)
        if self.dir:
            self.files = {}
            for root, _dirs, fs in os.walk(path):
                for f in fs:
                    full = os.path.join(root, f)
                    self.files[norm(os.path.relpath(full, path))] = full
            self.mpq = None
        else:
            with open(path, "rb") as fh:
                self.mpq = MPQ(fh.read())

    def read(self, name):
        if self.dir:
            full = self.files.get(norm(name))
            if not full:
                return None
            with open(full, "rb") as fh:
                return fh.read()
        return self.mpq.read(name)


def stock_data():
    stock = set()
    for fn in ("stock_icons.json", "stock_listfile_buttons.json"):
        with open(os.path.join(ROOT, "data", "wc3", "tech", fn), encoding="utf8") as fh:
            stock.update(stem(x) for x in json.load(fh))
    d = os.environ.get("WC3_STOCK_DATA", os.path.join(ROOT, "external", "wc3data", "warpack-stock-data-0.0.1", "data"))
    ud = os.path.join(d, "units")
    art = {}
    files = sorted(glob.glob(os.path.join(ud, "*unitfunc.txt")))
    skin = os.path.join(ud, "unitskin.txt")
    if os.path.isfile(skin):
        files.append(skin)
    for fn in files:
        cur = None
        with open(fn, encoding="utf8", errors="replace") as fh:
            for line in fh:
                line = line.strip()
                m = re.fullmatch(r"\[(.{4})\]", line)
                if m:
                    cur = m.group(1)
                elif cur and "=" in line:
                    k, v = line.split("=", 1)
                    if k.strip().lower() == "art":
                        art[cur] = v.strip()
                        stock.add(stem(v))
    with open(os.path.join(HERE, "stock_unit_lists.json"), encoding="utf8") as fh:
        lists = json.load(fh)
    return stock, art, lists


def entries(R, key):
    v = R.get(key, [])
    if isinstance(v, dict):
        v = [dict(x, id=x.get("id", k)) if isinstance(x, dict) else x for k, x in v.items()]
    if not isinstance(v, list):
        raise ValueError("race field %s must be a list" % key)
    out = []
    for x in v:
        if isinstance(x, str):
            x = {"id": x}
        if not isinstance(x, dict) or not isinstance(x.get("id"), str) or len(x["id"]) != 4:
            raise ValueError("race field %s contains an entry without a four-character id" % key)
        out.append(x)
    return out


def valid_reason(s):
    if not isinstance(s, str):
        return False
    s = s.strip()
    words = re.findall(r"[A-Za-z][A-Za-z'-]*", s)
    return len(words) >= 4 and not re.search(r"<[^>]*>|\b(TODO|TBD|FIXME)\b", s, re.I)


def decode(data):
    from PIL import Image
    if not data:
        return None
    try:
        if data[:4] == b"BLP1":
            return CI.blp_image(data)
        with Image.open(io.BytesIO(data)) as im:
            return im.convert("RGB")
    except Exception:
        return None


def anatomy(active, disabled, path, twin):
    """Pixel anatomy of one referenced BTN and its DISBTN twin (docs/wc3-icon-anatomy.md)."""
    e = []
    for im, p in ((active, path), (disabled, twin)):
        if im.size[0] != im.size[1]:
            e.append("%s is not square (%dx%d)" % (p, im.size[0], im.size[1]))
    a = active.convert("RGB").resize((64, 64))
    d = disabled.convert("RGB").resize((64, 64))
    import style
    if style.border_kind(a) != "btn":
        e.append("%s lacks the BTN bevel border" % path)
    fr = CI._frame_pixels(a)
    spread = sum(max(p) - min(p) for p in fr) / len(fr)
    if spread > 30:
        e.append("%s bevel is coloured (mean channel spread %.0f)" % (path, spread))
    px = a.load()
    sd = statistics.pstdev([CI._lum(px[x, y]) for y in range(8, 56) for x in range(8, 56)])
    if sd < 12:
        e.append("%s core is flat (luminance deviation %.1f)" % (path, sd))
    if CI._gold_corners(a) >= 3:
        e.append("%s has gold autocast corner brackets" % path)
    dp = d.load()
    sat = max(max(dp[x, y]) - min(dp[x, y]) for y in range(64) for x in range(64))
    if sat > 24:
        e.append("disabled %s is not greyscale (channel spread %d)" % (twin, sat))
    if CI._has_bevel(d):
        e.append("disabled %s still has the bevel frame" % twin)
    ma = statistics.fmean(a.convert("L").tobytes())
    md = statistics.fmean(d.convert("L").tobytes())
    if md >= ma:
        e.append("disabled %s is not darker than %s" % (twin, path))
    return e


def split(v):
    return [x.strip() for x in str(v or "").split(",") if x.strip()]


def missing_race(path, what):
    """Never report PASS when the custom-race check could not run."""
    import glob as _glob, os as _os
    d = _os.path.abspath(path)
    if not _os.path.isdir(d):
        d = _os.path.dirname(d)
    declared = _glob.glob(_os.path.join(_glob.escape(d), 'custom_race*.md'))
    level = 'FAIL' if declared else 'WARN'
    reason = 'custom race documentation exists beside the map' if declared else 'the check was skipped'
    print('%s %s: no race_*.json; %s not checked (%s). Add race_*.json or pass --race if the map contains a custom race.' % (level, path, what, reason))
    print('RESULT %s: %s (no race_*.json)' % (level, path))
    return 1 if declared else 0


def audit(path, races=None):
    fails, warnings, rows, images = [], [], [], []
    folder = os.path.abspath(path) if os.path.isdir(path) else os.path.dirname(os.path.abspath(path))
    if not races:
        races = sorted(glob.glob(os.path.join(folder, "race_*.json")))
    if not races:
        return missing_race(path, "custom-race icons"), images

    pack = Pack(path)
    units = parse_units(pack.read("war3map.w3u"))
    # Reforged stores skin overrides, including Art, in war3mapSkin.w3u.
    skins = parse_units(pack.read("war3mapSkin.w3u"))
    for oid, (base, mods, custom) in skins.items():
        if oid in units:
            units[oid] = (units[oid][0], dict(units[oid][1], **mods), units[oid][2])
        else:
            units[oid] = (base, mods, custom)
    stock, art, lists = stock_data()
    from mapstrings import parse_wts, resolve
    wts = parse_wts(pack.read("war3map.wts") or b"")

    declared = {}
    exceptions = collections.defaultdict(list)
    docs = set(glob.glob(os.path.join(folder, "Design_Note*.md")) + glob.glob(os.path.join(folder, "custom_race*.md")))

    def add(uid, entry, kind=None):
        if uid not in declared:
            declared[uid] = dict(entry)
            if kind:
                declared[uid]["_kind"] = kind

    for rp in races:
        with open(rp, encoding="utf-8-sig") as fh:
            R = json.load(fh)
        if not isinstance(R, dict):
            raise ValueError("%s is not a race object" % rp)
        if not any(k in R for k in ("units", "heroes", "buildings")):
            raise ValueError("%s has no units, heroes or buildings" % rp)
        rd = os.path.dirname(os.path.abspath(rp))
        if rd != folder:
            docs.update(glob.glob(os.path.join(rd, "custom_race*.md")))
        race_ids = []
        for key, kind in (("units", None), ("heroes", "hero"), ("buildings", "building")):
            for entry in entries(R, key):
                add(entry["id"], entry, kind)
                race_ids.append(entry["id"])
        ex = R.get("icon_exceptions", {})
        if not isinstance(ex, dict):
            raise ValueError("icon_exceptions in %s must map object ids to reasons" % rp)
        for uid, reason in ex.items():
            exceptions[uid].append(reason)
        # Custom objects trained, built or sold by this race belong to it even if omitted from the roster.
        queue = list(race_ids)
        seen = set(queue)
        while queue:
            uid = queue.pop(0)
            linked = []
            ent = declared.get(uid, {})
            for k in ("trains", "builds", "upgrades_to", "sells"):
                v = ent.get(k, [])
                if isinstance(v, str):
                    linked += split(v)
                elif isinstance(v, list):
                    linked += [x for x in v if isinstance(x, str)]
            if uid in units:
                base, mods, _c = units[uid]
                for k in ("utra", "ubui", "usei"):
                    v = mods[k] if k in mods else lists.get(base, {}).get(k, "")
                    linked += split(v)
            for other in linked:
                if other in units and units[other][2] and other not in seen:
                    seen.add(other)
                    add(other, {"id": other, "name": str(units[other][1].get("unam", other))})
                    queue.append(other)

    for doc in sorted(docs):
        with open(doc, encoding="utf8", errors="replace") as fh:
            for line in fh:
                m = re.match(r"\s*(?:[-*]\s+)?[\x60]?RACE_ICON_OK\b(.*)", line)
                if m:
                    rest = m.group(1).strip().rstrip("\x60").strip()
                    mm = re.fullmatch(r"(\S{4})\s*::\s*(.*)", rest)
                    if not mm:
                        fails.append("%s: malformed exception; use RACE_ICON_OK <id> :: <reason>" % os.path.basename(doc))
                    else:
                        exceptions[mm.group(1)].append(mm.group(2).strip())

    for uid, reasons in exceptions.items():
        if uid not in declared:
            fails.append("icon exception names %s, which is not an entry of this custom race" % uid)
        elif not all(valid_reason(r) for r in reasons):
            fails.append("%s: icon exception needs a specific reason of at least four words" % uid)

    scripts = b"\n".join(pack.read(n) or b"" for n in ("war3map.j", "scripts" + BS + "war3map.j", "war3map.lua"))
    doo = pack.read("war3mapUnits.doo") or b""
    used_paths = collections.defaultdict(list)
    used_pixels = collections.defaultdict(list)

    if not declared:
        fails.append("custom race roster is empty")

    for uid, ent in declared.items():
        name = str(ent.get("name", uid))
        name = str(resolve(name, wts) or name)
        if uid not in units:
            rb = uid.encode("latin1", "replace")
            quoted = b"'" + rb + b"'" in scripts or b'"' + rb + b'"' in scripts
            if quoted or rb in doo:
                base, mods = uid, {}
                fails.append("%s (%s): used as an unchanged or undefined type; give this race entry custom object data and its own icon" % (uid, name))
            else:
                print("INFO %s (%s): not used in this map, skipped" % (uid, name))
                continue
        else:
            base, mods, _custom = units[uid]

        kind = str(ent.get("kind") or ent.get("_kind") or "").lower()
        info = lists.get(base, {})
        if kind == "hero" or ent.get("_kind") == "hero":
            kind = "hero"
        elif kind in ("building", "townhall", "tower") or info.get("isbldg") or ent.get("_kind") == "building":
            kind = "building"
        elif base[:1].isupper() or "upro" in mods:
            kind = "hero"
        else:
            kind = "unit"

        value = mods.get("uico")
        inherited = value is None or str(value).strip() in ("", "-", "_")
        if inherited:
            icon = art.get(base, "")
            source = "inherited from " + base
        else:
            icon = str(value).strip()
            source = "uico"
            if re.fullmatch(r"TRIGSTR_\d+", icon):
                icon = str(resolve(icon, wts) or "").strip()
                source = "uico (%s)" % value
        p = stem(icon)
        is_stock = bool(icon) and p in stock
        status = "custom"
        before = len(fails)

        def fail(msg):
            fails.append("%s (%s, %s): %s" % (uid, name, kind, msg))

        allowed = uid in exceptions and all(valid_reason(r) for r in exceptions[uid])
        if "," in icon:
            fail("uico must name one icon, found %s" % icon)
        elif is_stock or (inherited and not icon):
            stock_what = icon or ("inherited icon of base %s" % base)
            if allowed and is_stock:
                status = "exception"
                warnings.append("%s (%s): documented stock icon exception %s :: %s" % (uid, name, icon, exceptions[uid][0]))
            else:
                status = "stock"
                fail("uses stock icon %s (%s); import an individual race-fitting BTN icon" % (stock_what, source))
        else:
            np = norm(icon)
            fn = np.split(BS)[-1]
            original_fn = icon.replace("/", BS).split(BS)[-1]
            if ".." in np.split(BS) or ":" in np:
                fail("invalid icon path %s" % icon)
            elif not fn.startswith("btn") or not re.search(r"\.(blp|tga|dds)$", fn):
                fail("uico %s must point to a BTN<name>.blp/.tga/.dds icon" % icon)
            else:
                twin = DISABLED + "dis" + fn
                data = pack.read(icon.replace("/", BS))
                ddata = pack.read(twin)
                if not data:
                    fail("custom icon %s is not imported into the map" % icon)
                if not ddata:
                    fail("disabled twin missing: %sDIS%s" % (DISABLED, original_fn))
                active = decode(data)
                disabled = decode(ddata)
                if data and active is None:
                    fail("custom icon %s cannot be decoded" % icon)
                if ddata and disabled is None:
                    fail("disabled twin %s cannot be decoded" % twin)
                if active is not None:
                    images.append((uid, name, active, disabled))
                    rgba = active.convert("RGB").resize((64, 64))
                    h = hashlib.sha256(rgba.tobytes()).hexdigest()
                    used_pixels[h].append(uid)
                if active is not None and disabled is not None:
                    for msg in anatomy(active, disabled, icon, twin):
                        fail("icon_anatomy: " + msg)
        if icon:
            used_paths[p].append(uid)
        if len(fails) > before and status != "stock":
            status = "invalid"
        rows.append((uid, kind, name, icon or "(none)", source, status))

    already = set()
    for group in list(used_paths.values()) + list(used_pixels.values()):
        if len(group) > 1:
            key = tuple(group)
            if key not in already:
                already.add(key)
                fails.append("shared icon: %s must each have an individual icon" % ", ".join(group))

    print("uico audit: id | type | name | effective icon | source | status")
    for row in rows:
        print("ICON " + " | ".join(str(x).replace("\n", " ") for x in row))
    for w in warnings:
        print("WARN " + w)
    for f in fails:
        print("FAIL " + f)
    print("RESULT %s: %s (%d entries, %d FAIL)" % ("FAIL" if fails else "PASS", path, len(rows), len(fails)))
    return (1 if fails else 0), images


def montage(images, out):
    """Write one review sheet per size: large (256 px), 64 px and 40 px, normal and disabled icons."""
    from PIL import Image, ImageDraw
    base, ext = os.path.splitext(out)
    written = []
    for label, size, cols in (("large", 256, 2), ("64", 64, 6), ("40", 40, 8)):
        cell_w = max(2 * size + 24, 150)
        cell_h = size + 30
        n = max(1, len(images))
        c = min(cols, n)
        r = (n + c - 1) // c
        sheet = Image.new("RGB", (c * cell_w, r * cell_h), (30, 30, 34))
        d = ImageDraw.Draw(sheet)
        for i, (uid, name, a, dis) in enumerate(images):
            x, y = (i % c) * cell_w + 8, (i // c) * cell_h + 4
            d.text((x, y), ("%s %s" % (uid, name))[: max(12, cell_w // 6)], fill=(235, 235, 235))
            resampling = Image.Resampling.NEAREST if label == "large" else Image.Resampling.LANCZOS
            sheet.paste(a.convert("RGB").resize((size, size), resampling), (x, y + 18))
            if dis is not None:
                sheet.paste(dis.convert("RGB").resize((size, size), resampling), (x + size + 8, y + 18))
        target = "%s_%s%s" % (base, label, ext or ".png")
        sheet.save(target)
        written.append(target)
    return written


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("maps", nargs="+")
    ap.add_argument("--race", action="append", default=[], help="race JSON (default: race_*.json next to the map)")
    ap.add_argument("--montage", help="write review sheets at 256, 64 and 40 px (one map only)")
    a = ap.parse_args(argv)
    if a.montage and len(a.maps) != 1:
        ap.error("--montage takes exactly one map")
    rc = 0
    for m in a.maps:
        try:
            r, images = audit(m, a.race)
            if a.montage:
                for f in montage(images, a.montage):
                    print("INFO montage: " + f)
            rc |= r
        except (OSError, ValueError, KeyError, IndexError, struct.error) as ex:
            print("FAIL %s: cannot audit custom race icons: %s" % (m, ex))
            print("RESULT FAIL")
            rc = 1
    return 1 if rc else 0


if __name__ == "__main__":
    sys.exit(main())
