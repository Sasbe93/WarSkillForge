#!/usr/bin/env python3
"""Selftest for issue #102: dropped props in wrap_doo_fit and Mission.report_dropped_props()."""
import io, sys
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "lib" / "wc3"))
sys.path.insert(0, str(ROOT / "tools" / "wc3"))
sys.path.insert(0, str(ROOT / "tools" / "wc3" / "mission"))

import mapdesign as MD
from wc3mission import Mission


class _DummyDoo:
    def __init__(self):
        self.items = []
    def add(self, did, *a, **k):
        self.items.append(did)
        return did


def main():
    # 1) Known-bad: NRfs on tileset Z has no stand-in -> dropped + reason recorded + WARN/FAIL reported
    dropped, reasons = [], []
    doo = MD.wrap_doo_fit(_DummyDoo(), b"Z", dropped=dropped, reasons=reasons)
    r = doo.add(b"NRfs", 0.0, 0.0)
    assert r is None, f"expected NRfs on Z to be dropped, got {r!r}"
    assert dropped == [b"NRfs"], f"expected [b'NRfs'] in dropped, got {dropped!r}"
    assert reasons == [("NRfs", "tileset")], f"expected [('NRfs', 'tileset')], got {reasons!r}"

    m = Mission(32, "Test", "Test")
    m.dropped = list(dropped)
    m.dropped_reasons = list(reasons)
    buf = io.StringIO()
    with redirect_stdout(buf):
        msg = m.report_dropped_props(strict=False)
    assert "WARN dropped_props: 1 prop(s) dropped" in msg and "NRfs x1 (tileset)" in msg, msg
    assert "WARN dropped_props:" in buf.getvalue()

    failed = False
    try:
        with redirect_stdout(io.StringIO()):
            m.report_dropped_props(strict=True)
    except ValueError as e:
        failed = "FAIL WARN dropped_props:" in str(e) and "NRfs" in str(e)
    assert failed, "expected strict=True to raise ValueError on dropped props"
    print("  ok   known-bad: tileset-foreign NRfs on Z is recorded and reported as WARN/FAIL")

    # 2) Known-good: tileset-native CRfs on tileset Z is kept, 0 dropped, no warning
    dropped2, reasons2 = [], []
    doo2 = MD.wrap_doo_fit(_DummyDoo(), b"Z", dropped=dropped2, reasons=reasons2)
    r2 = doo2.add(b"CRfs", 0.0, 0.0)
    assert r2 is not None and not dropped2 and not reasons2, (r2, dropped2, reasons2)
    m2 = Mission(32, "Test", "Test")
    buf2 = io.StringIO()
    with redirect_stdout(buf2):
        msg2 = m2.report_dropped_props(strict=True)
    assert msg2 == "" and buf2.getvalue() == ""
    print("  ok   known-good: tileset-native CRfs on Z produces 0 dropped and no warning")

    print("SELFTEST PASS")


if __name__ == "__main__":
    main()
