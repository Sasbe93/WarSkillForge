#!/usr/bin/env python3
"""Self-test for import registration and attachment checks (#137)."""
import contextlib, io, os, shutil, struct, subprocess, sys, tempfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
sys.path[:0] = [os.path.join(ROOT, 'tools', 'wc3'), os.path.join(ROOT, 'tools', 'lib'), os.path.join(ROOT, 'tools', 'lib', 'wc3')]
import import_registry as R
import check_imports_registered as C
import model_import
from mpq import write_mpq

COUNT = 0
I = lambda *v: struct.pack('<%di' % len(v), *v)
BASE = 'war3mapImported\\Base.mdx'
BUILD = 'war3mapImported\\Building.mdx'
ORB = 'war3mapImported\\Orb.mdx'
TEX = 'war3mapImported\\Orb.blp'
ICON = 'war3mapImported\\BTNOrb.blp'
ROOTS = 'war3mapImported\\ReedRoots.mdx'
CURSE = 'Abilities\\Spells\\Undead\\Curse\\CurseTarget.mdx'


def ok(name, cond, detail=''):
    global COUNT
    COUNT += 1
    if not cond:
        raise AssertionError('%s: %s' % (name, detail))
    print('ok', name)


def chunk(tag, data):
    return tag + struct.pack('<I', len(data)) + data


def mdx(points=(), textures=()):
    at = b''
    for p in points:
        node = struct.pack('<I', 96) + p.encode().ljust(80, b'\0') + I(0, -1, 0x800)
        body = node + bytes(260) + I(-1)
        at += struct.pack('<I', len(body) + 4) + body
    tx = b''.join(struct.pack('<I', 0) + t.encode().ljust(260, b'\0') + struct.pack('<I', 0) for t in textures)
    return b'MDLX' + chunk(b'VERS', struct.pack('<I', 800)) + (chunk(b'ATCH', at) if at else b'') + (chunk(b'TEXS', tx) if tx else b'')


def objects(entries, levels=False, version=2):
    b = I(version, 0, len(entries))
    for base, new, fields in entries:
        b += base.encode() + new.encode()
        if version >= 3:
            b += I(1, 0)
        b += I(len(fields))
        for fid, v in fields.items():
            if isinstance(v, int):
                typ, data = 0, I(v)
            elif isinstance(v, float):
                typ, data = 1, struct.pack('<f', v)
            else:
                typ, data = 3, v.encode() + b'\0'
            b += fid.encode() + I(typ)
            if levels:
                b += I(1, 0)
            b += data + b'\0' * 4
    return b


def fixture(point='chest', attachment=ORB, model=BASE, unit=None, script='', version=2):
    uf = {'umdl': model, 'uico': ICON, 'uabi': 'A001', 'umvt': 'foot'}
    uf.update(unit or {})
    af = {'atat': attachment, 'ata0': point, 'atac': 1, 'abuf': '', 'atar': 'none'}
    f = {
        'war3map.j': ('function main takes nothing returns nothing\n' + script + 'endfunction\n').encode(),
        'war3map.w3u': objects([('hfoo', 'h000', uf)], version=version),
        'war3map.w3a': objects([('Aasl', 'A001', af)], levels=True, version=version),
        BASE: mdx(['Origin Ref', 'Chest Ref', 'Head - Ref']),
        BUILD: mdx(['Origin Ref', 'OverHead Ref', 'Sprite First Ref']),
        ORB: mdx(textures=[TEX]),
        ROOTS: mdx(),
        TEX: b'BLP1 texture',
        ICON: b'BLP1 icon',
    }
    R.register(f)
    return f


def entries(f):
    return [(fl, R.decode_path(p)) for fl, p in R.parse(f['war3map.imp'])]


def main():
    tmp = tempfile.mkdtemp(prefix='imports_selftest_')
    saved = os.environ.get('VIBEFORGE_PROVENANCE')
    os.environ['VIBEFORGE_PROVENANCE'] = '0'
    try:
        empty = os.path.join(tmp, 'stock')
        os.makedirs(empty)
        stock = C.Stock(directory=empty, offline=True)
        stock.list_loaded = True
        stock.listfile = {CURSE.lower()}
        stock.points = {'buildings\\test\\hall': ['Origin Ref', 'OverHead Ref']}
        stock.profile = {'htow': {'file': 'Buildings\\Test\\Hall'}}
        stock.cache[('slk', 'units/abilitydata.slk', 'alias')] = {'Aasl': {'code': 'Aasl'}, 'AUcs': {'code': 'AUcs'}}

        def check(f):
            c = C.Checker(dict(f), stock=stock)
            return c.run(), c.warns

        def good(name, f):
            e, _ = check(f)
            ok(name, not e, e)

        def bad(name, f, needle):
            e, _ = check(f)
            ok(name, any(needle in x for x in e), e)

        path = os.path.join(tmp, 'Map.w3x')

        def cli(f, *args, target=None):
            p = target or path
            if f is not None:
                write_mpq(p, f, raw=True)
            r = subprocess.run([sys.executable, os.path.join(ROOT, 'tools', 'wc3', 'check_imports_registered.py'),
                                p, '--offline', *args], cwd=ROOT, capture_output=True, text=True, timeout=60)
            return r.returncode, r.stdout + r.stderr

        g = fixture()
        good('registered imports and valid chest attachment', g)
        rc, out = cli(g)
        ok('CLI passes a good archive', rc == 0 and 'OK' in out, out)
        good('object data version 3', fixture(version=3))

        f = fixture(point='sprite,first', model=BUILD)
        good('building sprite attachment', f)

        f = fixture()
        es = [(8, 'BTNOrb.blp') if p == ICON else (fl, p) for fl, p in entries(f)]
        f['war3map.imp'] = R.encode(es)
        good('standard flag with a path relative to war3mapImported', f)
        f['war3map.imp'] = R.encode([(5 if p == 'BTNOrb.blp' else 10, p) for _, p in es])
        good('legacy flags 5 and 10', f)

        f = fixture()
        f['war3map.imp'] = R.encode(entries(f) + [(10, '(attributes)'), (10, '(listfile)'), (10, '(signature)')])
        good('archive-system files are ignored in the registry', f)

        for asset in (ICON, ORB, TEX):
            f = fixture()
            f['war3map.imp'] = R.encode([(fl, p) for fl, p in entries(f) if p != asset])
            bad('unregistered import fails: ' + asset, f, asset + ' is not listed')
        rc, out = cli(f)
        ok('CLI fails an archive with an unregistered import', rc == 1 and 'FAIL' in out, out)

        f = fixture()
        del f['war3map.imp']
        bad('missing import registry', f, 'is not listed in war3map.imp')

        f = fixture()
        f['Textures\\Custom.blp'] = b'custom'
        bad('unregistered custom-path texture', f, 'Textures\\Custom.blp is not listed')

        f = fixture()
        f['war3mapCustom.blp'] = b'custom'
        bad('an unknown war3map-prefixed file is still an import', f, 'war3mapCustom.blp is not listed')

        f = fixture()
        f['war3map.imp'] = R.encode([(8, p) if p == ICON else (fl, p) for fl, p in entries(f)])
        bad('standard flag with a full path', f, 'flag 8 prepends')

        f = fixture()
        f['war3map.imp'] = R.encode([(13, 'BTNOrb.blp') if p == ICON else (fl, p) for fl, p in entries(f)])
        bad('custom flag with a relative path', f, 'use flag 8 or list the full path')

        f = fixture()
        f['war3map.imp'] = R.encode([(99, p) if p == ICON else (fl, p) for fl, p in entries(f)])
        bad('unknown path flag', f, 'unknown path flag 99')

        f = fixture()
        f['war3map.imp'] = R.encode([(13, p.replace('\\', '/')) if p == ICON else (fl, p) for fl, p in entries(f)])
        bad('forward slashes in registry path', f, 'forward slashes')

        f = fixture()
        del f[ICON]
        bad('registered icon missing from archive', f, 'missing from the archive')

        f = fixture()
        f['war3map.imp'] = R.encode(entries(f) + [(13, ICON)])
        bad('duplicate registry entry', f, 'more than once')

        f = fixture()
        f['war3map.imp'] = b'\x01\x00'
        bad('truncated registry', f, 'shorter than its 8-byte header')

        bad('missing attachment model', fixture(attachment='war3mapImported\\Missing.mdx'), 'Missing.mdx, which is missing')
        bad('unknown attachment model', fixture(attachment='Custom\\Unknown.mdx'), 'neither in the map archive')

        f = fixture()
        f[ORB] = mdx(textures=['war3mapImported\\Absent.blp'])
        bad('missing model texture', f, 'Absent.blp, which is missing')

        f = fixture()
        f[ORB] = f[ORB][:-5]
        bad('truncated imported model', f, 'truncated MDX')

        bad('chest attachment on an imported building', fixture(model=BUILD, point='chest'), 'is not present in base model')
        bad('ground roots on a flying unit', fixture(point='origin', attachment=ROOTS, unit={'umvt': 'fly'}), 'flying unit')
        bad('ground roots on a worker', fixture(point='origin', attachment=ROOTS, unit={'uabi': 'A001,Ahar'}), 'to a worker')
        good('ground roots on a ground combat unit', fixture(point='origin', attachment=ROOTS))
        bad('persistent spell effect used as decoration', fixture(attachment=CURSE), 'spell/buff-like effect')

        f = fixture(point='origin')
        f['war3map.w3u'] = objects([('htow', 'h000', {'uabi': 'A001'})])
        good('uncached stock model uses the attachment index', f)
        f['war3map.w3a'] = objects([('Aasl', 'A001', {'atat': ORB, 'ata0': 'chest', 'atac': 1, 'abuf': '', 'atar': 'none'})], True)
        bad('attachment index rejects a missing stock attachment point', f, 'is not present in base model')

        f['war3map.w3u'] = objects([('hzzz', 'h000', {'uabi': 'A001'})])
        stock.profile['hzzz'] = {'file': 'Units\\Test\\Unknown'}
        e, w = check(f)
        ok('unknown stock model warns instead of failing', not e and any('cannot read attachment points' in x for x in w), (e, w))

        j = lambda model, point='chest': ('    local unit u = CreateUnit(Player(0), \'h000\', 0, 0, 0)\n'
                                          '    call AddSpecialEffectTarget("%s", u, "%s")\n') % (model.replace('\\', '\\\\'), point)
        good('valid script attachment', fixture(script=j(ORB)))
        bad('script attachment on a missing point', fixture(script=j(ORB, 'weapon')), 'is not present in base model')
        bad('persistent scripted spell effect', fixture(script=j(CURSE)), 'spell/buff-like effect')
        q = CURSE.replace('\\', '\\\\')
        create = "    local unit u = CreateUnit(Player(0), 'h000', 0, 0, 0)\n"
        good('scripted spell effect destroyed immediately',
             fixture(script=create + '    call DestroyEffect(AddSpecialEffectTarget("%s", u, "chest"))\n' % q))
        good('scripted spell effect destroyed by a timer',
             fixture(script=create + '    local effect e = AddSpecialEffectTarget("%s", u, "chest")\n'
                     '    call DestroyEffectAfterTimeBJ(e, 2.0)\n' % q))
        good('scripted spell effect on a timed unit',
             fixture(script=create + '    call AddSpecialEffectTarget("%s", u, "chest")\n'
                     "    call UnitApplyTimedLife(u, 'BTLF', 2.0)\n" % q))

        helper = """function IsMarked takes unit u returns boolean
    return GetUnitTypeId(u) == 'h000'
endfunction
function Decorate takes unit u returns nothing
    if IsMarked(u) then
        call AddSpecialEffectTarget("war3mapImported\\\\Orb.mdx", u, "weapon")
    endif
endfunction
"""
        f = fixture()
        f['war3map.j'] = helper.encode() + f['war3map.j']
        bad('helper script attachment resolves the guarded unit type', f, 'is not present in base model')

        f = fixture()
        f['war3map.w3a'] = objects([('AUcs', 'A001', {'atat': CURSE, 'ata0': 'chest', 'atac': 1})], True)
        good('ordinary spell retains its spell effect', f)

        f = fixture(script='    call Preload("war3mapImported\\\\NoSound.wav")\n')
        bad('script references a missing imported sound', f, 'NoSound.wav, which is missing')

        # Automatic registration by the central writer and the import helpers.
        f = fixture()
        del f['war3map.imp']
        auto = os.path.join(tmp, 'Auto.w3x')
        write_mpq(auto, f)
        read, errors = C.read_archive(open(auto, 'rb').read())
        ok('map writer registers every import', not errors and not check(read)[0], (errors, check(read)[0]))
        ok('map writer does not register standard files', all(not R.is_standard(p) for _, p in entries(read)), entries(read))

        f = {'war3map.imp': R.encode([(8, 'BTNOrb.blp')]), ICON: b'icon'}
        model_import.merge_imp(f, {TEX: b'texture'})
        ok('model import preserves standard entries and adds new ones',
           entries(f) == [(8, 'BTNOrb.blp'), (13, TEX)], entries(f))

        try:
            import style
        except ImportError as e:
            raise AssertionError('cannot import style: %s' % e)
        style.add_imports(f, {ORB: mdx()})
        ok('style import helper keeps earlier imports',
           set(p for _, p in entries(f)) == {'BTNOrb.blp', TEX, ORB}, entries(f))

        f = fixture()
        f['war3map.imp'] = R.encode([(8, p) if p == ICON else (fl, p) for fl, p in entries(f)])
        R.register(f)
        good('automatic registration repairs a mismatched flag', f)

        f = fixture()
        del f['war3map.imp']
        source = os.path.join(tmp, 'Broken.w3x')
        fixed = os.path.join(tmp, 'Fixed.w3x')
        rc, out = cli(f, '--fix-copy', fixed, target=source)
        ok('fix-copy writes a corrected copy', rc == 0 and os.path.isfile(fixed), out)
        rc, out = cli(None, target=source)
        ok('fix-copy leaves the source unchanged', rc == 1, out)
        rc, out = cli(None, '--fix-copy', fixed, target=source)
        ok('fix-copy refuses to overwrite an existing file', rc == 1 and 'already exists' in out, out)

        inner = fixture()
        del inner['war3map.imp']
        nested = os.path.join(tmp, 'Nested.w3x')
        write_mpq(nested, inner, raw=True)
        camp = {'war3campaign.w3f': b'campaign', 'Maps\\Chapter.w3x': open(nested, 'rb').read(),
                'war3campImported\\Banner.blp': b'banner'}
        R.register(camp)
        cp = os.path.join(tmp, 'Campaign.w3n')
        write_mpq(cp, camp, raw=True)
        e, _ = C.check_data(open(cp, 'rb').read(), stock=stock)
        ok('campaign check includes nested chapter maps',
           any('Maps\\Chapter.w3x' in x and 'is not listed' in x for x in e), e)
        ok('campaign imports are registered in war3campaign.imp', 'war3campaign.imp' in camp)

        # Optional assets copied by the race-pack injector template.
        pack = os.path.join(tmp, 'repo', 'tools', 'wc3', 'race_testmap')
        os.makedirs(os.path.join(pack, 'imports', 'war3mapImported'))
        os.symlink(os.path.join(ROOT, 'tools', 'lib'), os.path.join(tmp, 'repo', 'tools', 'lib'))
        shutil.copy(os.path.join(ROOT, 'tools', 'wc3', 'race_testmap', 'injector_template.py'), os.path.join(pack, 'inject.py'))
        with open(os.path.join(pack, 'imports', 'war3mapImported', 'Pack Icon.blp'), 'wb') as fh:
            fh.write(b'icon')
        with open(os.path.join(pack, 'pack.j'), 'w') as fh:
            fh.write('function RegisterRace takes integer p returns nothing\nendfunction\n')
        base = os.path.join(tmp, 'Base.w3x')
        write_mpq(base, {'war3map.j': b'function main takes nothing returns nothing\n    call InitBlizzard()\nendfunction\n'}, raw=True)
        outp = os.path.join(tmp, 'Injected.w3x')
        r = subprocess.run([sys.executable, os.path.join(pack, 'inject.py'), base, outp, '--player', '1'],
                           cwd=ROOT, capture_output=True, text=True, timeout=60)
        ok('race-pack injector runs', r.returncode == 0, r.stdout + r.stderr)
        injected, _ = C.read_archive(open(outp, 'rb').read())
        ok('race-pack injector copies and registers its assets',
           (13, 'war3mapImported\\Pack Icon.blp') in entries(injected), injected.keys())
    finally:
        if saved is None:
            os.environ.pop('VIBEFORGE_PROVENANCE', None)
        else:
            os.environ['VIBEFORGE_PROVENANCE'] = saved
        shutil.rmtree(tmp, ignore_errors=True)
    print('selftest_imports_registered: %d/%d OK' % (COUNT, COUNT))


if __name__ == '__main__':
    main()
