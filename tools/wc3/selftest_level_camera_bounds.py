#!/usr/bin/env python3
"""Regression selftest: check_level_camera_bounds.py fails per-level camera bounds that are too small, add the native
margins twice, lack buffer terrain beyond the rectangle, or do not recentre the camera; usable bounds pass.

Run from the repository root:
  python3 tools/wc3/selftest_level_camera_bounds.py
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

CHECK = os.path.join(HERE, "check_level_camera_bounds.py")
ERRORS = []
N = 128  # 128x128 tiles -> map from -8192 to 8192


def need(cond, msg):
    if not cond:
        ERRORS.append(msg)


def w3e(n):
    out = b"W3E!" + struct.pack("<i", 11) + b"L" + struct.pack("<i", 0)
    out += struct.pack("<i", 1) + b"Ldrt" + struct.pack("<i", 1) + b"CLdi"
    out += struct.pack("<iiff", n + 1, n + 1, -n * 64.0, -n * 64.0)
    out += struct.pack("<hhBBB", 0x2000, 0x2000, 0, 0, 0) * ((n + 1) * (n + 1))
    return out


def rect(x0, y0, x1, y1):
    return "%.1f, %.1f, %.1f, %.1f, %.1f, %.1f, %.1f, %.1f" % (x0, y0, x0, y1, x1, y1, x1, y0)


MINIMAP = [""]


def script(body):
    return (MINIMAP[0] + "function EnterLevel2 takes nothing returns nothing\n" + body + "endfunction\n"
            "function main takes nothing returns nothing\n    call SetCameraBounds(-7680.0, -7424.0, -7680.0, 7424.0, 7680.0, 7424.0, 7680.0, -7424.0)\nendfunction\n")


def run(td, name, body):
    mp = os.path.join(td, name + ".w3x")
    write_mpq(mp, {"war3map.j": script(body).encode(), "war3map.w3e": w3e(N), "_rolled": True})
    r = subprocess.run([sys.executable, CHECK, mp], capture_output=True, text=True, cwd=ROOT)
    return r.returncode, r.stdout + r.stderr


def main():
    centre = "    call SetCameraPosition(-3000.0, 0.0)\n"
    with tempfile.TemporaryDirectory() as td:
        rc, out = run(td, "small", "    call SetCameraBounds(%s)\n" % rect(-3400, -300, -2600, 300) + centre)
        need(rc != 0 and "bounds_area_small" in out, "small level disc bounds not reported: rc=%s\n%s" % (rc, out))
        rc, out = run(td, "twice", "    call SetCameraBounds(-4000.0 + 512.0, -1500.0 + 256.0, -4000.0 + 512.0, 1500.0 - 256.0, -1000.0 - 512.0, 1500.0 - 256.0, -1000.0 - 512.0, -1500.0 + 256.0)\n" + centre)
        need(rc != 0 and "bounds_margin_twice" in out, "native margins applied twice not reported: rc=%s\n%s" % (rc, out))
        rc, out = run(td, "buffer", "    call SetCameraBounds(%s)\n" % rect(-8100, -1500, -5000, 1500) + centre)
        need(rc != 0 and "bounds_buffer" in out, "bounds without buffer terrain beyond the rectangle not reported: rc=%s\n%s" % (rc, out))
        rc, out = run(td, "nocentre", "    call SetCameraBounds(%s)\n" % rect(-4500, -1500, -1500, 1500))
        need(rc != 0 and "bounds_no_centre" in out, "per-area bounds without camera centring not reported: rc=%s\n%s" % (rc, out))
        good = "    call SetCameraBounds(%s)\n" % rect(-4500, -1500, -1500, 1500) + centre
        MINIMAP[0] = "// MINIMAP_DISABLED neighbouring areas must not show on the minimap\n"
        rc, out = run(td, "good", good)
        need(rc == 0, "usable level bounds with an honest minimap should pass: rc=%s\n%s" % (rc, out))
        MINIMAP[0] = ""
        rc, out = run(td, "minimap", good)
        need(rc != 0 and "bounds_minimap" in out, "per-area bounds without an honest minimap not reported: rc=%s\n%s" % (rc, out))
    for e in ERRORS:
        print("FAIL", e)
    print("RESULT selftest_level_camera_bounds: %s (%d FAIL)" % ("FAIL" if ERRORS else "PASS", len(ERRORS)))
    return 1 if ERRORS else 0


if __name__ == "__main__":
    sys.exit(main())
