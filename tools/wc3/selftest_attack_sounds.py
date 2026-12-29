#!/usr/bin/env python3
"""Self-test for check_attack_sounds: good and bad units, model files, maps and design-note exceptions."""
import contextlib
import io
import json
import os
import struct
import subprocess
import sys
import tempfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
sys.path[:0] = [os.path.join(ROOT, 'tools', 'wc3'), os.path.join(ROOT, 'tools', 'lib', 'wc3')]
import check_attack_sounds as C
from mpq import write_mpq

COUNT = 0


def check(cond, label):
    global COUNT
    COUNT += 1
    if not cond:
        raise AssertionError(label)


def chunk(tag, payload):
    return tag + struct.pack('<I', len(payload)) + payload


def mdx(events):
    """Synthetic model with Stand, Attack, Birth and Death sequences. events: [(sequence, code)]."""
    names = ['Stand', 'Attack', 'Birth', 'Death']
    seq = b''
    for i, n in enumerate(names):
        s = bytearray(132)
        s[:len(n)] = n.encode()
        struct.pack_into('<II', s, 80, i * 1000, i * 1000 + 900)
        seq += s
    ev = b''
    for n, code in events:
        node = bytearray(96)
        struct.pack_into('<I', node, 0, 96)
        name = ('SNDX' + code).encode()
        node[4:4 + len(name)] = name
        ev += bytes(node) + b'KEVT' + struct.pack('<III', 1, 0xFFFFFFFF, names.index(n) * 1000 + 100)
    return b'MDLX' + chunk(b'VERS', struct.pack('<I', 800)) + chunk(b'SEQS', seq) + chunk(b'EVTS', ev)


def mdl(events):
    names = ['Stand', 'Attack', 'Birth', 'Death']
    out = 'Version {\n FormatVersion 800,\n}\nSequences 4 {\n'
    for i, n in enumerate(names):
        out += ' Anim "%s" {\n  Interval { %d, %d },\n  MinimumExtent { 0, 0, 0 },\n }\n' % (n, i * 1000, i * 1000 + 900)
    out += '}\n'
    for n, code in events:
        out += ('EventObject "SNDx%s" {\n ObjectId 0,\n EventTrack 1 {\n  Interval { 0, 3900 },\n  %d,\n }\n}\n'
                % (code, names.index(n) * 1000 + 100))
    return out.encode()


def unit(**kw):
    d = {f: '' for f in C.FIELDS}
    d.update({'uaen': '1', 'umdl': 'units\\quiet', 'ua1w': 'normal', 'ua1g': 'ground,air', 'ucs1': 'MetalMediumChop'})
    d.update(kw)
    return d


def ranged(**kw):
    d = dict(ua1w='missile', ua1m='abilities\\arrow.mdl', ucs1='')
    d.update(kw)
    return unit(**d)


UNITS = {
    'h001': unit(),
    'h002': unit(umdl='units\\loud'),
    'h003': ranged(),
    'h004': ranged(umdl='units\\loud'),
    'h005': unit(uaen='0', ua1w='', ucs1=''),
    'h006': ranged(ua1w='mbounce'),
    'h007': unit(uaen='3', ua2w='normal', ua2g='tree'),
    'h008': ranged(ua1w='instant', ua1m='abilities\\silent.mdl', umdl='units\\loud'),
    'h009': ranged(ua1w='instant', ua1m='abilities\\silent.mdl'),
    'h010': unit(umdl='units\\unknown'),
}
MODELS = {
    'units\\quiet': {},
    'units\\silent': {},
    'units\\loud': {'attack': 'AAAA'},
    'abilities\\arrow': {'launch': 'AAAA', 'impact': 'BBBB'},
    'abilities\\impactonly': {'impact': 'BBBB'},
    'abilities\\silent': {},
    'abilities\\launchonly': {'launch': 'AAAA'},
    'abilities\\same': {'launch': 'AAAA', 'impact': 'AAAA'},
}
VALUES = [str(v) for v in sorted({str(v) for d in UNITS.values() for v in d.values()})]
LOOKUP = {
    'combat_sounds': ['MetalMediumChop', 'WoodHeavyBash'],
    'events': ['AAAA', 'BBBB'],
    'models': MODELS,
    'unit_fields': list(C.FIELDS),
    'unit_values': VALUES,
    'units': {u: [VALUES.index(str(d[f])) for f in C.FIELDS] for u, d in UNITS.items()},
}


def slk(rows):
    out = 'ID;PWXL\n'
    for y, row in enumerate(rows, 1):
        for x, v in enumerate(row, 1):
            out += 'C;X%d;Y%d;K"%s"\n' % (x, y, v)
    return (out + 'E\n').encode()


def w3u(entries, version=2):
    tables = [[], []]
    for base, new, mods in entries:
        b = base.encode() + (new.encode() if new else b'\0\0\0\0')
        if version >= 3:
            b += struct.pack('<ii', 1, 0)
        b += struct.pack('<i', len(mods))
        end = (new or base).encode()
        for f, v in mods.items():
            if isinstance(v, int):
                b += f.encode() + struct.pack('<ii', 0, v) + end
            else:
                b += f.encode() + struct.pack('<i', 3) + v.encode() + b'\0' + end
        tables[1 if new else 0].append(b)
    out = struct.pack('<i', version)
    for t in tables:
        out += struct.pack('<i', len(t)) + b''.join(t)
    return out


def put(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'wb') as f:
        f.write(data if isinstance(data, bytes) else data.encode())


def make_stock(root):
    weapons = [['unitWeaponID', 'weapsOn', 'weapTp1', 'weapTp2', 'targs1', 'targs2']]
    skin, func, ws = '', '', ''
    for u, d in UNITS.items():
        weapons.append([u, d['uaen'], d['ua1w'], d['ua2w'], d['ua1g'], d['ua2g']])
        skin += '[%s]\nfile=%s\n' % (u, d['umdl'])
        if d['ua1m']:
            func += '[%s]\nMissileart=%s\n' % (u, d['ua1m'])
        if d['ucs1']:
            ws += '[%s]\nweapType1=%s\n' % (u, d['ucs1'])
    put(os.path.join(root, 'units/unitweapons.slk'), slk(weapons))
    put(os.path.join(root, 'units/unitskin.txt'), skin)
    put(os.path.join(root, 'units/unitweaponsskin.txt'), ws)
    put(os.path.join(root, 'units/humanunitfunc.txt'), func)
    put(os.path.join(root, 'ui/uniteditordata.txt'),
        '[combatSound]\n00=MetalMediumChop,X\n01=WoodHeavyBash,Y\nNumValues=2\n')


def run_cli(args, env):
    return subprocess.run([sys.executable, os.path.join(ROOT, 'tools/wc3/check_attack_sounds.py')] + args,
                          cwd=ROOT, env=env, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)


def main():
    with tempfile.TemporaryDirectory() as tmp:
        stock = os.path.join(tmp, 'stock')
        make_stock(stock)
        old_env = os.environ.pop('WC3_STOCK_DATA', None)
        try:
            data = C.Data(stock_root=stock, lookup=LOOKUP)
        finally:
            if old_env is not None:
                os.environ['WC3_STOCK_DATA'] = old_env
        c = C.Checker(data)

        good = [
            ('inherited melee', 'h001', {}),
            ('changed known weapon sound', 'h001', {'ucs1': 'WoodHeavyBash'}),
            ('inherited ranged', 'h003', {}),
            ('impact-only stock missile', 'h003', {'ua1m': 'Abilities/ImpactOnly.mdl'}),
            ('no attacks', 'h005', {}),
            ('disabled silent attack', 'h001', {'ucs1': '', 'uaen': 0}),
            ('disabled second attack', 'h001', {'ua2w': 'normal', 'ua2g': 'ground', 'ucs2': ''}),
            ('tree-only attack', 'h007', {}),
            ('bouncing attack with sound', 'h006', {'ucs1': 'WoodHeavyBash'}),
            ('instant attack with model sound', 'h008', {}),
            ('swap from sounding model to sounding model', 'h002', {'umdl': 'units\\loud.mdx'}),
            ('swap away from silent model', 'h001', {'umdl': 'units\\silent'}),
            ('equivalent path spelling', 'h002', {'umdl': 'Units/Loud.mdl'}),
            ('melee with model attack sound', 'h002', {}),
        ]
        for name, base, mods in good:
            got = c.unit('n000', base, mods)
            check(not got, 'good %s: %r' % (name, got))

        bad = [
            ('empty melee sound', 'h001', {'ucs1': ''}, 'FAIL', 'missing_weapon_sound'),
            ('placeholder melee sound', 'h001', {'ucs1': '_'}, 'FAIL', 'missing_weapon_sound'),
            ('unknown melee sound', 'h001', {'ucs1': 'MadeUpSound'}, 'FAIL', 'unknown_weapon_sound'),
            ('bouncing attack without sound', 'h006', {}, 'FAIL', 'missing_weapon_sound'),
            ('tree attack widened', 'h007', {'ua2g': 'tree,ground'}, 'FAIL', 'missing_weapon_sound'),
            ('enabled second attack', 'h001', {'uaen': 3, 'ua2w': 'normal', 'ua2g': 'air'}, 'FAIL', 'missing_weapon_sound'),
            ('missing missile', 'h003', {'ua1m': ''}, 'FAIL', 'missing_missile'),
            ('missing second missile', 'h003', {'uaen': 3, 'ua2w': 'artillery', 'ua2g': 'air', 'ua2m': ''},
             'FAIL', 'missing_missile'),
            ('lost model sound', 'h002', {'umdl': 'units\\silent'}, 'FAIL', 'lost_model_sound'),
            ('unknown missile', 'h003', {'ua1m': 'war3mapImported\\none.mdx'}, 'WARN', 'unknown_missile'),
            ('silent missile', 'h003', {'ua1m': 'abilities\\silent'}, 'WARN', 'unconfirmed_missile_sound'),
            ('unconfirmed instant', 'h009', {}, 'WARN', 'unconfirmed_instant_sound'),
            ('unknown swap', 'h002', {'umdl': 'war3mapImported\\none.mdx'}, 'WARN', 'unknown_model_swap'),
            ('swap from unknown model', 'h010', {'umdl': 'units\\silent'}, 'WARN', 'unknown_model_swap'),
            ('unknown base', 'zzzz', {}, 'WARN', 'unknown_base'),
            ('unknown weapon type', 'h001', {'ua1w': 'mystery'}, 'WARN', 'unknown_weapon_type'),
            ('invalid enabled bits', 'h001', {'uaen': 7}, 'WARN', 'unknown_attacks'),
        ]
        for name, base, mods, level, code in bad:
            got = c.unit('n000', base, mods)
            check(any(f[0] == level and code in f[3] for f in got), 'bad %s level: %r' % (name, got))

        check(C.classify_model(mdx([('Attack', 'AAAA')])) == {'attack': ['AAAA']}, 'MDX attack event')
        check(C.classify_model(mdl([('Birth', 'AAAA'), ('Death', 'BBBB')])) ==
              {'launch': ['AAAA'], 'impact': ['BBBB']}, 'MDL missile events')
        check(C.classify_model(mdx([])) == {}, 'silent MDX')
        check(C.split_missiles('a.mdl,b.mdl') == ('a.mdl', 'b.mdl'), 'comma-separated missiles')
        check(C.split_missiles('a.mdl') == ('a.mdl', 'a.mdl'), 'shared missile')
        check(C.split_missiles('a.mdl,') == ('a.mdl', ''), 'explicitly empty second missile')
        for v in (1, 2, 3):
            parsed = C.parse_objects(w3u([('h001', None, {'ucs1': ''}), ('h002', 'n000', {'uaen': 1})], v))
            check(parsed == [('h001', 'h001', {'ucs1': ''}), ('n000', 'h002', {'uaen': 1})], 'w3u version %d' % v)

        env = dict(os.environ, WC3_STOCK_DATA=stock)
        pack = os.path.join(tmp, 'maps')
        os.makedirs(pack)
        mp = os.path.join(pack, 'Fixture.w3x')

        def mapped(entries, extra=None, version=2):
            files = {'war3map.w3u': w3u(entries, version)}
            files.update(extra or {})
            write_mpq(mp, files, raw=True)
            return C.check_map(mp, data)[0]

        custom = 'war3mapImported\\custom'
        check(not mapped([('h002', 'n000', {'umdl': custom + '.mdx'})],
                         {custom + '.mdx': mdx([('Attack', 'AAAA')])}), 'imported sounding MDX')
        check(not mapped([('h002', 'n000', {'umdl': custom + '.mdl'})],
                         {custom + '.mdl': mdl([('Attack', 'AAAA')])}), 'imported sounding MDL')
        f = mapped([('h002', 'n000', {'umdl': custom + '.mdx'})],
                   {custom + '.mdx': mdx([('Death', 'AAAA')])})
        check(any('lost_model_sound' in x[3] for x in f), 'death sound is not an attack sound: %r' % f)
        f = mapped([('h002', 'n000', {'umdl': custom + '.mdx'})],
                   {custom + '.mdx': mdx([('Attack', 'ZZZZ')])})
        check(any(x[0] == 'WARN' and 'unknown_model_swap' in x[3] for x in f), 'unresolved custom event: %r' % f)
        f = mapped([('h002', 'n000', {'umdl': custom + '.mdx'})], {custom + '.mdx': b'MDLXbad'})
        check(any(x[0] == 'WARN' for x in f), 'corrupt imported model: %r' % f)
        f = mapped([], {'units\\loud.mdx': mdx([])})
        check(any(x[0] == 'FAIL' and 'lost_model_sound' in x[3] for x in f), 'stock model replaced in map: %r' % f)
        f = mapped([], {'Units\\UnitWeaponsSkin.txt': b'[h001]\nweapType1=\n'})
        check(any(x[0] == 'FAIL' and x[1] == 'h001' for x in f), 'profile override: %r' % f)
        f = mapped([('h001', 'n000', {'umdl': 'units\\quiet'})],
                   {'war3mapSkin.w3u': w3u([('h001', 'n000', {'ucs1': ''})])}, version=3)
        check(any(x[0] == 'FAIL' and x[1] == 'n000' for x in f), 'skin override: %r' % f)
        f = mapped([('h001', 'n000', {'ucs1': ''}), ('n000', 'n001', {})])
        check({x[1] for x in f if x[0] == 'FAIL'} == {'n000', 'n001'}, 'chained base: %r' % f)

        strict_good = [
            ('custom melee with swing and impact', 'h002', {}),
            ('custom projectile with launch and impact', 'h003', {}),
            ('unit launch and projectile impact', 'h004', {'ua1m': 'abilities\\impactonly'}),
            ('projectile launch and weapon impact', 'h003',
             {'ua1m': 'abilities\\launchonly', 'ucs1': 'WoodHeavyBash'}),
            ('disabled attacks', 'h005', {}),
            ('tree-only secondary attack', 'h002', {'uaen': 3, 'ua2w': 'normal', 'ua2g': 'tree'}),
        ]
        for name, base, mods in strict_good:
            f = mapped([(base, 'n000', mods)])
            check(not f, 'strict good %s: %r' % (name, f))
        strict_bad = [
            ('melee without swing', 'h001', {}, 'missing_launch_sound'),
            ('projectile without launch', 'h003', {'ua1m': 'abilities\\impactonly'}, 'missing_launch_sound'),
            ('projectile without impact', 'h003', {'ua1m': 'abilities\\launchonly'}, 'missing_impact_sound'),
            ('silent projectile', 'h003', {'ua1m': 'abilities\\silent'}, 'missing_launch_sound'),
            ('same launch and impact event', 'h003', {'ua1m': 'abilities\\same'}, 'nonseparate_impact_sound'),
            ('instant without impact', 'h008', {}, 'missing_impact_sound'),
            ('missing second attack', 'h003',
             {'uaen': 3, 'ua2w': 'missile', 'ua2g': 'air', 'ua2m': 'abilities\\launchonly'}, 'missing_impact_sound'),
        ]
        for name, base, mods, code in strict_bad:
            f = mapped([(base, 'n000', mods)])
            check(any(x[0] == 'FAIL' and (' ' + code + ' ') in x[3] for x in f),
                  'strict bad %s: %r' % (name, f))
        check(not mapped([('h001', None, {'unam': 'Renamed stock unit'})]),
              'stock unit with unchanged attack sound fields inherits stock behaviour')
        check(not mapped([('h001', None, {'ucs1': 'MetalMediumChop'})]), 'redundant stock value passes')
        f = mapped([('h001', None, {'ucs1': 'WoodHeavyBash'})])
        check(any('missing_launch_sound' in x[3] for x in f), 'modified stock attack is checked: %r' % f)

        folder = os.path.join(tmp, 'folder')
        put(os.path.join(folder, 'war3map.w3u'), w3u([('h003', 'n000', {})]))
        check(not C.check_map(folder, data)[0], 'unpacked folder')

        warn = c.unit('n000', 'h003', {'ua1m': 'abilities\\silent'})
        fail = c.unit('n000', 'h001', {'ucs1': ''})

        def reported(findings, text=''):
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = C.report(findings, C.exemptions(text))
            return rc, buf.getvalue()

        rc, text = reported(warn)
        check(rc == 1, 'unresolved warning blocks')
        sys.path.insert(0, os.path.join(ROOT, 'tools', 'lib'))
        from check_summary import classify
        check(classify(text, rc)[0] == 'FAIL', 'delivery summary blocks unresolved warning: ' + text)
        check(reported(warn, 'ATTACK_SOUND_OK: n000 :: verified audible in game')[0] == 0, 'design note accepts warning')
        check(reported(warn, 'ATTACK_SOUND_OK: n000:1 :: verified audible in game')[0] == 0, 'per-attack exception')
        for text in ('ATTACK_SOUND_OK: n001 :: verified audible in game',
                     'ATTACK_SOUND_OK: n000 ::',
                     'ATTACK_SOUND_OK: n000 :: TODO',
                     'ATTACK_SOUND_OK n000 verified audible in game'):
            check(reported(warn, text)[0] == 1, 'invalid exception: ' + text)
        check(reported(fail, 'ATTACK_SOUND_OK: n000 :: verified audible in game')[0] == 1, 'failure cannot be waived')

        # End-to-end CLI, using the real bundled lookup table.
        bundle_env = dict(os.environ)
        bundle_env.pop('WC3_STOCK_DATA', None)
        saved = os.environ.pop('WC3_STOCK_DATA', None)
        try:
            real = C.Data(stock_root='', lookup=json.loads(C.rb(C.LOOKUP)))
        finally:
            if saved is not None:
                os.environ['WC3_STOCK_DATA'] = saved
        stock_findings = []
        rc_checker = C.Checker(real)
        for uid in sorted(real.units):
            stock_findings.extend(rc_checker.unit(uid, uid, {}))
        check(not [x for x in stock_findings if x[0] == 'FAIL'],
              'stock units have no hard failures: %r' % [x for x in stock_findings if x[0] == 'FAIL'][:5])
        unknown = sorted({x[1] for x in stock_findings})
        check(unknown == ['nssp', 'zcso'], 'stock findings changed: %r' % stock_findings)
        calibrated = []
        for uid in sorted(real.units):
            calibrated.extend(rc_checker.stock_unit(uid))
        check(not calibrated, 'calibrated stock units pass: %r' % calibrated)
        for uid in ('nssp', 'zcso'):
            write_mpq(mp, {'war3map.w3u': w3u([(uid, None, {'unam': 'Renamed stock unit'})])}, raw=True)
            check(not C.check_map(mp, real)[0], 'unchanged stock unit %s passes in a map' % uid)
            write_mpq(mp, {'war3map.w3u': w3u([(uid, 'n000', {})])}, raw=True)
            check(bool(C.check_map(mp, real)[0]), 'allowlist does not exempt a custom copy of %s' % uid)

        melee = next(u for u in sorted(real.units)
                     if real.units[u]['uaen'] == '1' and real.units[u]['ua1w'] == 'normal'
                     and real.units[u]['ucs1'] and not rc_checker.unit('n000', u, {}, strict=True))
        write_mpq(mp, {'war3map.w3u': w3u([(melee, 'n000', {})])}, raw=True)
        r = run_cli([mp], bundle_env)
        check(r.returncode == 0, 'CLI good map: ' + r.stdout)
        write_mpq(mp, {'war3map.w3u': w3u([(melee, 'n000', {'ucs1': ''})])}, raw=True)
        r = run_cli([mp], bundle_env)
        check(r.returncode == 1 and 'missing_weapon_sound' in r.stdout, 'CLI bad map: ' + r.stdout)

        missile_base = next(u for u in sorted(real.units)
                            if real.units[u]['uaen'] == '1' and real.units[u]['ua1w'] == 'missile'
                            and not rc_checker.unit('n000', u, {}, strict=True))
        write_mpq(mp, {'war3map.w3u': w3u([(missile_base, 'n000', {'ua1m': custom + '_unknown.mdx'})])}, raw=True)
        r = run_cli([mp], bundle_env)
        check(r.returncode == 1 and 'WARN' in r.stdout, 'CLI unknown missile: ' + r.stdout)
        note = os.path.join(pack, 'Design_Note_Fixture.md')
        put(note, 'ATTACK_SOUND_OK: n000 :: verified audible in game\n')
        r = run_cli([mp], bundle_env)
        check(r.returncode == 0 and 'INFO accepted' in r.stdout, 'CLI design note: ' + r.stdout)
        os.remove(note)

        # Synthetic stock can be read by the CLI.
        write_mpq(mp, {'war3map.w3u': w3u([('h003', 'n000', {'ua1m': ''})])}, raw=True)
        r = run_cli([mp], env)
        check(r.returncode == 1 and 'missing_missile' in r.stdout, 'CLI reads synthetic WC3_STOCK_DATA: ' + r.stdout)
        write_mpq(mp, {'war3map.w3u': w3u([('h001', None, {'unam': 'Stock'})])}, raw=True)
        r = run_cli([mp], env)
        check(r.returncode == 0, 'CLI reads WC3_STOCK_DATA: ' + r.stdout)

        write_mpq(mp, {'war3map.w3u': b'\x02\x00\x00\x00\x01'}, raw=True)
        r = run_cli([mp], bundle_env)
        check(r.returncode == 1 and 'FAIL' in r.stdout, 'corrupt object data blocks: ' + r.stdout)

        runner = open(os.path.join(ROOT, 'tools/wc3/run_all_checks.sh'), encoding='utf8').read()
        check('check_attack_sounds ' in runner, 'delivery runner includes check_attack_sounds')
        gate = open(os.path.join(ROOT, '.github/workflows/pr-gate.yml'), encoding='utf8').read()
        check('tools/wc3/selftest_attack_sounds.py' in gate, 'PR gate includes selftest')
    print('selftest_attack_sounds OK (%d checks)' % COUNT)


if __name__ == '__main__':
    main()
