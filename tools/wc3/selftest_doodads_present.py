#!/usr/bin/env python3
"""Self-test for check_doodads_present and the test map border doodad ring. Run from the repository root."""
import os, struct, sys, tempfile, shutil

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
sys.path[:0] = [os.path.join(ROOT, 'tools', 'wc3'), os.path.join(ROOT, 'tools', 'lib', 'wc3')]
import check_doodads_present as C
from testmap_doodads import border_ring, TILESET_BORDER
from mpq import write_mpq


def terrain(ts='A', w=32, h=32):
    b = b'W3E!' + struct.pack('<i', 11) + ts.encode() + struct.pack('<ii', 1, 1) + b'Agrs'
    b += struct.pack('<i', 0) + struct.pack('<iiff', w + 1, h + 1, -w * 64.0, -h * 64.0)
    b += struct.pack('<hhBBB', 8192, 8192, 0, 0, 2) * ((w + 1) * (h + 1))
    return b


def header(v, sub, n):
    return b'W3do' + struct.pack('<iii', v, sub, n)


def record(v=8, skin=False, drops=False):
    b = b'LTlt' + struct.pack('<i7f', 0, 64, 64, 0, 0, 1, 1, 1)
    if skin:
        b += b'LTlt'
    if v >= 13:
        b += struct.pack('<i', 0)
    b += bytes([2, 100])
    if v >= 8:
        b += struct.pack('<i', -1)
        b += (struct.pack('<ii', 1, 1) + b'phea' + struct.pack('<i', 100)) if drops else struct.pack('<i', 0)
    if v >= 13:
        b += struct.pack('<i', -1)
    b += struct.pack('<i', 0)
    if v >= 13:
        b += struct.pack('<ffi', 0, 0, 1) + bytes(36)
    return b


def main():
    tail = struct.pack('<ii', 0, 0)
    empty = header(8, 11, 0) + tail
    special = header(8, 11, 0) + struct.pack('<ii', 0, 1) + b'LCr1' + struct.pack('<iii', 0, 2, 3)
    cases = [
        ('empty', empty, 1),
        ('missing file', None, 1),
        ('truncated empty', empty[:-4], 1),
        ('trailing bytes', header(8, 11, 1) + record() + tail + b'x', 1),
        ('wrong special version', header(8, 11, 1) + record() + struct.pack('<ii', 1, 0), 1),
        ('declared doodad missing', header(8, 11, 1) + tail, 1),
        ('special only', special, 0),
        ('classic v7', header(7, 9, 1) + record(7) + tail, 0),
        ('classic v8', header(8, 11, 1) + record() + tail, 0),
        ('v8 drops', header(8, 11, 2) + record(drops=True) + record() + tail, 0),
        ('reforged skins', header(8, 11, 1) + record(skin=True) + tail, 0),
        ('v13', header(13, 11, 1) + record(13, skin=True, drops=True) + tail, 0),
    ]
    for ts in TILESET_BORDER:
        w, h, margin = 64, 32, 6
        d = border_ring(terrain(ts, w, h), margin)
        info = C.parse_doo(d)
        assert info['regular'] == 12 and info['special'] == 0
        for k in range(12):
            q = 16 + 50 * k
            assert d[q:q+4] in TILESET_BORDER[ts]
            x, y, z = struct.unpack_from('<fff', d, q + 8)
            # The whole 128x128 footprint must stay outside the playable area and inside the map.
            px0, px1 = -w*64 + margin*128, w*64 - margin*128
            py0, py1 = -h*64 + margin*128, h*64 - margin*128
            assert x+64 <= px0 or x-64 >= px1 or y+64 <= py0 or y-64 >= py1, (ts, x, y)
            assert x-64 >= -w*64 and x+64 <= w*64 and y-64 >= -h*64 and y+64 <= h*64
            assert z == 0
        if ts == 'A':
            cases.append(('generated ring', d, 0))
    for bad in [('?', 6), ('A', 1)]:
        try:
            border_ring(terrain(bad[0]), bad[1])
        except ValueError:
            pass
        else:
            raise AssertionError('expected ValueError for %r' % (bad,))

    tmp = tempfile.mkdtemp(prefix='doodads_selftest_')
    try:
        for k, (name, d, want) in enumerate(cases):
            path = os.path.join(tmp, 'case%d.w3x' % k)
            files = {'war3map.j': b'// self-test\n', '_rolled': True}
            if d is not None:
                files['war3map.doo'] = d
            write_mpq(path, files, prefix=b'', raw=True)
            errors, info = C.check(path)
            got = 1 if errors else 0
            assert got == want, (name, errors, info)
            if name == 'empty':
                assert 'fog-coloured screen' in errors[0]
            print('ok', name)
    finally:
        shutil.rmtree(tmp)
    print('RESULT OK')


if __name__ == '__main__':
    main()
