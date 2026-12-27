#!/usr/bin/env python3
"""Regression selftest: the pixel anatomy part of check_icons.py fails imported placeholder icons (flat core, coloured
bevel), autocast On/Off art without gold corner brackets, On/Off pairs whose cores differ, and disabled twins that keep
their colour or bevel. Known-good icons pass.

Run from the repository root:
  python3 tools/wc3/selftest_icon_anatomy.py
"""
import os
import random
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools", "lib", "wc3"))
from PIL import Image, ImageDraw  # noqa: E402
import blp  # noqa: E402

CHECK = os.path.join(HERE, "check_icons.py")
ERRORS = []


def need(cond, msg):
    if not cond:
        ERRORS.append(msg)


def icon(bevel=True, flat=False, coloured_bevel=False, gold=False, grey=False, seed=1):
    im = Image.new("RGB", (64, 64), (40, 60, 90))
    d = ImageDraw.Draw(im)
    if not flat:
        rnd = random.Random(seed)
        for _ in range(60):
            x, y = rnd.randrange(6, 50), rnd.randrange(6, 50)
            c = rnd.randrange(60, 240)
            d.ellipse((x, y, x + 10, y + 10), fill=(c, c // 2, 255 - c))
    if bevel:
        light, dark = ((200, 60, 60), (90, 20, 20)) if coloured_bevel else ((190, 190, 190), (50, 50, 50))
        d.rectangle((0, 0, 63, 3), fill=light); d.rectangle((0, 0, 3, 63), fill=light)
        d.rectangle((0, 60, 63, 63), fill=dark); d.rectangle((60, 0, 63, 63), fill=dark)
    if gold:
        for x0, y0 in ((0, 0), (54, 0), (0, 54), (54, 54)):
            d.rectangle((x0, y0, x0 + 9, y0 + 2), fill=(240, 200, 60))
            d.rectangle((x0, y0, x0 + 2, y0 + 9), fill=(240, 200, 60))
    if grey:
        im = im.convert("L").point(lambda v: v // 2).convert("RGB")
    return im


def pack(td, name, icons):
    d = os.path.join(td, name)
    os.makedirs(d)
    lines = []
    for rel, im in icons.items():
        p = os.path.join(d, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, "wb").write(blp.write_blp1(im))
        lines.append(rel.replace("/", "\\"))
    open(os.path.join(d, "(listfile)"), "w").write("\n".join(lines) + "\n")
    r = subprocess.run([sys.executable, CHECK, d], capture_output=True, text=True, cwd=ROOT)
    return r.returncode, r.stdout + r.stderr


CB = "ReplaceableTextures/CommandButtons/"
DIS = "ReplaceableTextures/CommandButtonsDisabled/"


def main():
    with tempfile.TemporaryDirectory() as td:
        rc, out = pack(td, "flat", {CB + "BTNFlat.blp": icon(flat=True), DIS + "DISBTNFlat.blp": icon(flat=True, bevel=False, grey=True)})
        need("core is flat" in out, "flat placeholder core not reported:\n" + out)
        rc, out = pack(td, "colour", {CB + "BTNCol.blp": icon(coloured_bevel=True), DIS + "DISBTNCol.blp": icon(bevel=False, grey=True)})
        need("bevel is coloured" in out, "coloured bevel not reported:\n" + out)
        rc, out = pack(td, "nogold", {CB + "BTNFireOn.blp": icon(), CB + "BTNFireOff.blp": icon(),
                                     DIS + "DISBTNFireOn.blp": icon(bevel=False, grey=True), DIS + "DISBTNFireOff.blp": icon(bevel=False, grey=True)})
        need("gold corner brackets in 0/4" in out, "autocast art without gold brackets not reported:\n" + out)
        rc, out = pack(td, "cores", {CB + "BTNIceOn.blp": icon(gold=True, seed=1), CB + "BTNIceOff.blp": icon(gold=True, seed=9).transpose(Image.FLIP_LEFT_RIGHT),
                                    DIS + "DISBTNIceOn.blp": icon(bevel=False, grey=True), DIS + "DISBTNIceOff.blp": icon(bevel=False, grey=True)})
        need("cores of" in out and "differ" in out, "different On/Off cores not reported:\n" + out)
        rc, out = pack(td, "disbevel", {CB + "BTNKeep.blp": icon(), DIS + "DISBTNKeep.blp": icon()})
        need("disabled" in out and "icon_anatomy" in out, "disabled twin with colour and bevel not reported:\n" + out)
        rc, out = pack(td, "good", {CB + "BTNGood.blp": icon(), DIS + "DISBTNGood.blp": icon(bevel=False, grey=True),
                                   CB + "BTNGoodFireOn.blp": icon(gold=True), CB + "BTNGoodFireOff.blp": icon(gold=True),
                                   DIS + "DISBTNGoodFireOn.blp": icon(bevel=False, grey=True), DIS + "DISBTNGoodFireOff.blp": icon(bevel=False, grey=True)})
        need("icon_anatomy" not in out, "known-good icons reported by anatomy:\n" + out)
    for e in ERRORS:
        print("FAIL", e)
    print("RESULT selftest_icon_anatomy: %s (%d FAIL)" % ("FAIL" if ERRORS else "PASS", len(ERRORS)))
    return 1 if ERRORS else 0


if __name__ == "__main__":
    sys.exit(main())
