#!/usr/bin/env python3
"""Blocking check: every Warcraft III map needs at least one placed doodad in war3map.doo.

Usage: python3 tools/wc3/check_doodads_present.py MAP.w3x [MAP2.w3x ...]
Exit code 0 = all maps pass, 1 = at least one map fails, 2 = usage error.

In Reforged 3.0.1, maps whose war3map.doo contained no doodads showed only a flat,
fog-coloured screen: no terrain and no models, while the UI and minimap still worked.
Maps with placed doodads rendered. The empty file itself is correctly encoded
(the same 24 bytes the World Editor writes); the problem is the absence of doodads.

Counting rule: regular doodads/destructibles and special (terrain/cliff) doodads both
live in war3map.doo. The map passes when at least one of the two sections contains
an entry and the whole file parses exactly to its end. Special-only maps have not
been tested in game; prefer regular visible trees or rocks.
"""
import os, struct, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'lib', 'wc3'))
from mpqread import MPQ

SYMPTOM = ('Reforged can show only a flat fog-coloured screen (no terrain and no unit models, '
           'while the UI and minimap still work) when a map has no placed doodads.')
FIX = ('Add stock trees or rocks that fit the tileset to war3map.doo, for example a small ring '
       'in the margin outside the playable area, and rebuild the map.')


class DooError(ValueError):
    pass


class Reader:
    def __init__(self, data):
        self.d = data
        self.p = 0

    def take(self, n):
        if n < 0 or self.p + n > len(self.d):
            raise DooError('unexpected end of war3map.doo at byte %d' % self.p)
        b = self.d[self.p:self.p + n]
        self.p += n
        return b

    def i(self):
        return struct.unpack('<i', self.take(4))[0]

    def count(self, what, minimum=1):
        n = self.i()
        if n < 0 or n * minimum > len(self.d) - self.p:
            raise DooError('invalid %s count %d at byte %d' % (what, n, self.p - 4))
        return n

    def ident(self):
        k = self.take(4)
        if any(c < 33 or c > 126 for c in k):
            raise DooError('invalid doodad id %r at byte %d' % (k, self.p - 4))
        return k


def _parse(data, skin):
    r = Reader(data)
    if r.take(4) != b'W3do':
        raise DooError('war3map.doo does not start with W3do')
    version, sub = r.i(), r.i()
    if version not in (7, 8, 13):
        raise DooError('unsupported war3map.doo version %d' % version)
    n = r.count('doodad', 42)
    for _ in range(n):
        r.ident()
        r.take(4 + 12 + 4 + 12)       # variation, position, rotation, scale
        if skin:
            r.take(4)
        if version >= 13:
            r.take(4)                 # group id
        r.take(2)                     # flags, life
        if version >= 8:
            r.take(4)                 # item table pointer
            for _ in range(r.count('item set', 4)):
                r.take(8 * r.count('item', 8))
        if version >= 13:
            r.take(4)
        r.take(4)                     # World Editor id
        if version >= 13:
            r.take(8)                 # roll, pitch
            r.take(36 * r.count('light', 36))
    special_version = r.i()
    if special_version != 0:
        raise DooError('unexpected special-doodad section version %d (World Editor writes 0)' % special_version)
    special = r.count('special doodad', 16)
    for _ in range(special):
        r.ident()
        r.take(12)
    if r.p != len(data):
        raise DooError('%d unexpected trailing bytes in war3map.doo' % (len(data) - r.p))
    return dict(version=version, subversion=sub, regular=n, special=special,
                special_version=special_version, skin=skin)


def parse_doo(data, w3i=None):
    if not data:
        raise DooError('war3map.doo is missing or empty')
    version = struct.unpack_from('<i', data, 4)[0] if len(data) >= 8 else 0
    wi = struct.unpack_from('<i', w3i, 0)[0] if w3i and len(w3i) >= 4 else 0
    if version == 7:
        layouts = [False]
    else:
        # Reforged (1.32+) records carry a skin id; older TFT records do not.
        layouts = [True, False] if wi >= 28 else [False, True]
    first = None
    for skin in layouts:
        try:
            return _parse(data, skin)
        except DooError as e:
            if first is None:
                first = e
    raise first


def check(path):
    """Return (errors, parsed info or None)."""
    try:
        m = MPQ(open(path, 'rb').read())
        data = m.read('war3map.doo')
        info = parse_doo(data, m.read('war3map.w3i'))
    except DooError as e:
        return ['doodads_invalid: %s. %s %s' % (e, SYMPTOM, FIX)], None
    except Exception as e:
        return ['doodads_unreadable: cannot read %s: %s' % (path, e)], None
    if info['regular'] + info['special'] == 0:
        return ['doodads_missing: war3map.doo has zero doodads (0 regular, 0 special). %s %s'
                % (SYMPTOM, FIX)], info
    return [], info


def main(argv):
    if len(argv) < 2 or argv[1] in ('-h', '--help'):
        print(__doc__.strip())
        return 0 if len(argv) >= 2 else 2
    failed = 0
    for path in argv[1:]:
        errors, info = check(path)
        if errors:
            failed += 1
            for e in errors:
                print('FAIL %s: %s' % (path, e))
        else:
            print('PASS %s: %d regular doodads, %d special doodads'
                  % (path, info['regular'], info['special']))
    print('RESULT %s (%d FAIL)' % ('FAIL' if failed else 'OK', failed))
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
