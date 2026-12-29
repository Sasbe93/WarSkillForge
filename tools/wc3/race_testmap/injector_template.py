#!/usr/bin/env python3
"""Race-pack injector template for gen_testmap.py.

Contract: python3 inject_<race>.py BASE.w3x OUT.w3x --player N
Optional assets under imports/ next to this script are copied into the archive with the same
relative paths and registered in war3map.imp (imports/war3mapImported/Icon.blp -> war3mapImported\\Icon.blp).
- Reads BASE, merges the pack's war3map.w3a / war3map.w3u (next to this script) into it,
  appends the pack's JASS (pack.j, functions only) to war3map.j and calls the pack's
  register function for player N from main, then writes OUT. Pack files stay unchanged.
- Exit code 0 on success, non-zero with a clear message otherwise.
Copy this file into the pack as inject_<race>.py and fill in REGISTER and the merge."""
import argparse, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'lib', 'wc3'))
HERE = os.path.dirname(os.path.abspath(__file__))
REGISTER = 'RegisterRace'   # pack function: takes integer player returns nothing

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('base'); ap.add_argument('out'); ap.add_argument('--player', type=int, required=True)
    a = ap.parse_args()
    import mpq, mpqread   # tools/lib/wc3: archive writer / reader
    raw = open(a.base, 'rb').read(); m = mpqread.MPQ(raw)
    files = {n: m.read(n) for n in m.read('(listfile)').decode('utf8').splitlines() if n and m.find(n) is not None}
    assets = os.path.join(HERE, 'imports')
    if os.path.isdir(assets):
        for folder, dirs, names in os.walk(assets):
            dirs.sort()
            for name in sorted(names):
                p = os.path.join(folder, name)
                rel = os.path.relpath(p, assets).replace(os.sep, '\\')
                for old in [n for n in files if n.replace('/', '\\').lower() == rel.lower()]:
                    del files[old]
                with open(p, 'rb') as f:
                    files[rel] = f.read()
        import import_registry
        import_registry.register(files)
    for f in ('war3map.w3a', 'war3map.w3u'):
        p = os.path.join(HERE, f)
        if os.path.exists(p):
            files[f] = open(p, 'rb').read()   # replace with a real object-data merge if the base has its own
    j = files['war3map.j'].decode('utf-8', 'replace')
    pack = open(os.path.join(HERE, 'pack.j')).read()
    i = j.index('function main takes nothing returns nothing')
    j = j[:i] + pack + '\n' + j[i:]
    j = j.replace('    call InitBlizzard()', '    call InitBlizzard()\n    call %s(%d)' % (REGISTER, a.player - 1), 1)
    files['war3map.j'] = j.encode()
    # Drop stale editor trigger data so write_mpq regenerates war3map.wtg/wct from the injected script
    files.pop('war3map.wtg', None)
    files.pop('war3map.wct', None)
    mpq.write_mpq(a.out, files, prefix=raw[:raw.index(b'MPQ\x1a')])   # keep the HM3W header
    print('injected', REGISTER, 'for player', a.player, '->', a.out)

if __name__ == '__main__':
    main()
