"""Border decoration for generated Warcraft III test maps.

A small ring of stock trees and rocks in the margin outside the playable area.
Reforged can render maps without any doodads as a flat fog-coloured screen.
IDs and tilesets were verified against the stock DestructableData and Doodads tables.
Writes the classic w3i v25 layout: war3map.doo v8/sub 11, no skin ids, special section v0.
"""
import math
import struct

# tileset -> (tree destructible, rock doodad)
TILESET_BORDER = {
    'A': (b'ATtr', b'ARrk'),
    'B': (b'BTtw', b'BRrk'),
    'C': (b'CTtr', b'CRrk'),
    'D': (b'DTsh', b'DRrk'),
    'F': (b'FTtw', b'LRrk'),
    'G': (b'GTsh', b'GRrk'),
    'I': (b'ITtw', b'IRrk'),
    'J': (b'JTtw', b'LRrk'),
    'K': (b'KTtw', b'ORrk'),
    'L': (b'LTlt', b'LRrk'),
    'N': (b'NTtw', b'NRrk'),
    'O': (b'OTtw', b'ORrk'),
    'Q': (b'FTtw', b'LRrk'),
    'V': (b'VTlt', b'LRrk'),
    'W': (b'WTtw', b'LRrk'),
    'X': (b'YTct', b'LRrk'),
    'Y': (b'YTct', b'LRrk'),
    'Z': (b'ZTtw', b'ZRrk'),
}


def border_ring(w3e, margin):
    """Return war3map.doo bytes for a ring of 12 alternating trees and rocks.

    w3e: terrain bytes (version 11). margin: outer margin width in tiles on every side.
    The 128x128 footprint of every object lies completely inside that margin.
    """
    if w3e[:4] != b'W3E!':
        raise ValueError('not a war3map.w3e file')
    tileset = chr(w3e[8])
    if tileset not in TILESET_BORDER:
        raise ValueError('no stock border doodads known for tileset %r' % tileset)
    if margin < 2:
        raise ValueError('test map margin must be at least 2 tiles for border doodads')
    p = 13
    nt = struct.unpack_from('<i', w3e, p)[0]
    p += 4 + 4 * nt
    nc = struct.unpack_from('<i', w3e, p)[0]
    p += 4 + 4 * nc
    vw, vh, ox, oy = struct.unpack_from('<iiff', w3e, p)
    p += 16
    w, h = vw - 1, vh - 1
    if w <= 2 * margin or h <= 2 * margin:
        raise ValueError('test map is too small for its margin')

    # Middle of the margin, but keep the 128x128 footprint off the absolute map edge.
    a = min(margin - 1, max(1, margin // 2))
    xa, xb = a, w - 1 - a
    ya, yb = a, h - 1 - a
    xs = [round(xa + (xb - xa) * k / 3.0) for k in range(4)]
    ys = [round(ya + (yb - ya) * k / 3.0) for k in range(4)]
    cells = [(x, ya) for x in xs]
    cells += [(xb, y) for y in ys[1:]]
    cells += [(x, yb) for x in reversed(xs[:-1])]
    cells += [(xa, y) for y in reversed(ys[1:-1])]
    if len(set(cells)) != len(cells):
        raise ValueError('test map border is too small for a doodad ring')

    tree, rock = TILESET_BORDER[tileset]
    out = [b'W3do' + struct.pack('<iii', 8, 11, len(cells))]
    for k, (i, j) in enumerate(cells):
        corners = []
        for di, dj in ((0, 0), (1, 0), (0, 1), (1, 1)):
            q = p + 7 * ((j + dj) * vw + i + di)
            height = struct.unpack_from('<h', w3e, q)[0]
            layer = w3e[q + 6] & 15
            corners.append((height - 8192) / 4.0 + (layer - 2) * 128.0)
        z = sum(corners) / 4.0
        kind = tree if k % 2 == 0 else rock
        x = ox + i * 128.0 + 64.0
        y = oy + j * 128.0 + 64.0
        out.append(kind + struct.pack('<i7fBBiiI', 0, x, y, z, math.radians(270),
                                      1.0, 1.0, 1.0, 2, 100, -1, 0, k))
    out.append(struct.pack('<ii', 0, 0))
    return b''.join(out)
