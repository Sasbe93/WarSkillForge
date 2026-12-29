#!/usr/bin/env python3
"""Self-test for attachment dressing: units, heroes, buildings, helper, showcase and good and bad fixtures."""
import contextlib
import copy
import io
import json
import os
import struct
import subprocess
import sys
import tempfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
sys.path[:0] = [os.path.join(ROOT, 'tools', 'wc3'), os.path.join(ROOT, 'tools', 'lib'), os.path.join(ROOT, 'tools', 'lib', 'wc3')]
import check_attachment_dressing as C
import objdata as O

COUNT = 0


def ok(name, cond, detail=''):
    global COUNT
    COUNT += 1
    if not cond:
        raise AssertionError('%s: %s' % (name, detail))


def chunk(tag, body):
    return tag + struct.pack('<I', len(body)) + body


def mdx(points):
    body = b''
    for p in points:
        node = struct.pack('<I', 96) + p.encode('latin1').ljust(80, b'\0') + bytes(12)
        rest = bytes(256 + 4 + 4)
        body += struct.pack('<I', 4 + len(node) + len(rest)) + node + rest
    return b'MDLX' + chunk(b'VERS', struct.pack('<I', 800)) + chunk(b'ATCH', body)


def binary(objs, levels=False, ver=2):
    tabs = [b'', b'']
    counts = [0, 0]
    for orig, new, mods in objs:
        b = orig.encode('latin1') + (new.encode('latin1') if new else b'\0' * 4)
        if ver >= 3:
            b += struct.pack('<ii', 1, 0)
        entries = []
        for f, v in mods.items():
            for lv, val in (v.items() if isinstance(v, dict) else [(0, v)]):
                if isinstance(val, str):
                    e = struct.pack('<i', 3) 
                    payload = val.encode() + b'\0'
                elif isinstance(val, float):
                    e, payload = struct.pack('<i', 2), struct.pack('<f', val)
                else:
                    e, payload = struct.pack('<i', 0), struct.pack('<i', val)
                entries.append(f.encode() + e + (struct.pack('<ii', lv, 0) if levels else b'') + payload + b'\0' * 4)
        b += struct.pack('<i', len(entries)) + b''.join(entries)
        t = 1 if new else 0
        tabs[t] += b
        counts[t] += 1
    return struct.pack('<i', ver) + b''.join(struct.pack('<i', counts[t]) + tabs[t] for t in range(2))


UNIT = 'units\\test\\unit'
HERO = 'units\\test\\hero'
BUILD = 'buildings\\test\\hall'
ART = 'war3mapImported\\Reeds.mdx'
ART2 = 'war3mapImported\\Bones.mdx'


def sphere():
    d = dict(code='Asph', atat='units\\test\\orb.mdl', atac=3, Slo1=0, Slo2=0, aare=0, abuf='', atar='',
             alev=1, abpy=0, aher=0)
    for i in range(6):
        d['ata%d' % i] = ''
    d.update(ata0='sprite,first', ata1='sprite,second', ata2='sprite,third')
    return d


def dummy():
    d = sphere()
    d.update(code='Aasl', atat='', atac=1, ata0='', ata1='', ata2='', Slo1=-0.6, aare=600, abuf='Basl', atar='enemy')
    return d


INDEX = dict(
    units={
        'hfoo': [UNIT, 'Adef', '', 0, '', 32, 1],
        'Hblm': [HERO, 'Asph', 'AHfs', 0, '', 32, 1],
        'htow': [BUILD, 'Abdl,Argl', '', 1, 'PathTextures\\12x12Simple.tga', 176, 1],
        'hbar': [BUILD, '', '', 1, 'PathTextures\\8x8SimpleSolid.tga', 144, 1],
        'espv': [UNIT, 'Asph', '', 0, '', 32, 1],
    },
    abilities={'Asph': sphere(), 'Aasl': dummy()},
    models={
        UNIT: ['origin', 'overhead', 'chest', 'hand,left', 'hand,right', 'head'],
        HERO: ['origin', 'overhead', 'chest', 'sprite,first', 'sprite,second', 'sprite,third'],
        BUILD: ['origin', 'overhead', 'sprite,first'],
    })


def data():
    return C.Data(copy.deepcopy(INDEX), use_stock=False)


def files(units, abilities=(), extra=None, ver=2):
    f = {'war3map.w3u': binary(units, False, ver), 'war3map.w3a': binary(list(abilities), True, ver),
         ART: mdx([]), ART2: mdx([])}
    f.update(extra or {})
    return f


def run(units, abilities=(), extra=None, races=(), notes='', ver=2):
    return C.Checker(data(), C.Pack(files(units, abilities, extra, ver))).run(races, notes)


def fails(fs, text=''):
    return any(l == 'FAIL' and text in m for l, m in fs)


def main():
    a = O.attachment_ability(ART, 'chest', 'A0A1')
    b = O.attachment_ability(ART2, 'hand,left', 'A0A2')
    hall = O.attachment_ability(ART, 'origin', 'A0B1')
    hall2 = O.attachment_ability(ART2, 'overhead', 'A0B2')
    ok('helper uses dummy aura', a[0] == 'Aasl' and a[2]['ansf'] == '(attachment)' and a[2]['abpy'] == -11)
    ok('helper verifies known host', O.attachment_ability(ART, 'origin', 'A0A3', host_data=mdx(['Origin Ref']))[2]['ata0'] == 'origin')
    for label, fn in (
        ('missing host point', lambda: O.attachment_ability(ART, 'sprite,first', 'A0A3', host_data=mdx(['Origin Ref']))),
        ('invalid id', lambda: O.attachment_ability(ART, 'chest', 'A1')),
        ('multiple models', lambda: O.attachment_ability(ART + ',' + ART2, 'chest', 'A0A3')),
        ('model name instead of point', lambda: O.attachment_ability(ART, 'Chest Ref', 'A0A3')),
        ('empty point', lambda: O.attachment_ability(ART, '', 'A0A3')),
    ):
        try:
            fn()
        except ValueError:
            ok('helper rejects ' + label, True)
        else:
            ok('helper rejects ' + label, False)
    kept = O.attach_abilities({'uabi': 'Abdl,Argl'}, [hall, hall2, hall])
    ok('existing abilities preserved', kept['uabi'] == 'Abdl,Argl,A0B1,A0B2', kept)

    good_u = [('hfoo', 'h0U1', {'uabi': 'Adef,A0A1,A0A2'}),
              ('htow', 'h0B1', {'uabi': 'Abdl,Argl,A0B1'}),
              ('hbar', 'h0B2', {'uabi': 'A0B2'})]
    good_a = [a, b, hall, hall2]
    race = [('race_test.json', {'units': [{'id': 'h0U1'}, {'id': 'h0B1'}, {'id': 'h0B2'}]})]
    for ver in (2, 3):
        r = run(good_u, good_a, races=race, ver=ver)
        ok('good unit and buildings, version %d' % ver, r == [], r)
    r = run([], [])
    ok('empty map', r == [], r)
    r = run([('espv', None, {'unam': 'Renamed'}), ('Hblm', None, {})], [])
    ok('unchanged stock attachment pairings pass', r == [], r)
    r = run([('htow', 'h0B1', {'uabi': 'Abdl'})], [], races=race[0:0])
    ok('map without dressing needs no building audit', r == [], r)

    r = run([('hfoo', 'h0U1', {'uabi': 'Asph'})])
    ok('sphere on unit without sprite points fails', fails(r, 'sprite,first'), r)
    r = run([('Hblm', 'H0U1', {'uabi': 'Asph'})])
    ok('sphere on hero with sprite points passes', r == [], r)
    r = run([('Hblm', None, {'umdl': UNIT + '.mdx'})])
    ok('model swap of stock sphere user fails', fails(r, 'sprite,first'), r)
    bad = O.attachment_ability(ART, 'chest', 'A0B1')
    r = run([('htow', 'h0B1', {'uabi': 'A0B1'})], [bad])
    ok('chest on building without chest fails', fails(r, "'chest'"), r)
    r = run([('hfoo', 'h0U1', {'uabi': 'A0A1', 'umdl': 'war3mapImported\\Body.mdx'})], [a],
            {'war3mapImported\\Body.mdx': mdx(['Origin Ref', 'Chest Ref'])})
    ok('imported model with point passes', r == [], r)
    r = run([('hfoo', 'h0U1', {'uabi': 'A0A1', 'umdl': 'war3mapImported\\Body.mdx'})], [a],
            {'war3mapImported\\Body.mdx': b'Version { FormatVersion 800, }\nAttachment "Origin Ref" {\n}\n'})
    ok('imported text model without point fails', fails(r, "'chest'"), r)
    r = run([('hfoo', 'h0U1', {'uabi': 'A0A1', 'umdl': 'war3mapImported\\Body.mdx'})], [a],
            {'war3mapImported\\Body.mdx': b'MDLXbad'})
    ok('unreadable imported model fails', fails(r, 'cannot be read'), r)
    r2 = run([('hfoo', 'h0U1', {'uabi': 'A0A1', 'umdl': 'units\\unknown\\model.mdx'})], [a])
    ok('unknown model warns', any(l == 'WARN' and 'unknown' in m for l, m in r2) and not fails(r2), (r, r2))
    f = files(good_u, good_a)
    del f[ART]
    r = C.Checker(data(), C.Pack(f)).run()
    ok('missing imported attachment fails', fails(r, 'neither in the map'), r)

    for field, value in (('Slo1', {1: -0.6}), ('abuf', {1: 'Basl'}), ('atar', {1: 'enemy'}),
                         ('aare', {1: 600.0}), ('abpy', 0), ('alev', 2)):
        m = copy.deepcopy(a)
        m[2][field] = value
        r = run([('hfoo', 'h0U1', {'uabi': 'A0A1'})], [m])
        ok('dressing with bad %s fails' % field, fails(r, 'not a hidden effect-free'), r)
    m = copy.deepcopy(a)
    m[2].update(atac=2, ata1='origin')
    r = run([('hfoo', 'h0U1', {'uabi': 'A0A1'})], [m])
    ok('two points in one dressing ability fail', fails(r, 'exactly one model'), r)
    dup = copy.deepcopy(a)
    dup = (dup[0], 'A0A9', dup[2])
    r = run([('hfoo', 'h0U1', {'uabi': 'A0A1,A0A9'})], [a, dup])
    ok('duplicate attachment fails', fails(r, 'same attachment'), r)
    r = run([('Hblm', 'H0U1', {'uhab': 'A0A1', 'uabi': ''})], [a])
    ok('dressing in hero abilities fails', fails(r, 'hero abilities'), r)
    r = run([], [a])
    ok('unassigned dressing fails', fails(r, 'not assigned'), r)

    glow = O.hero_glow_ability()
    r = run([('Hblm', 'H0U1', {'uhab': 'AHfs', 'uabi': 'A0HG'})], [glow], {O.HERO_GLOW_MODEL: mdx([])})
    ok('existing hero glow still passes', r == [], r)

    script = b"function Give takes nothing returns nothing\nlocal unit u=CreateUnit(Player(0),'hfoo',0,0,0)\ncall UnitAddAbility(u,'Asph')\nendfunction\n"
    r = run([], [], {'war3map.j': script})
    ok('script grant on wrong model fails', fails(r, 'sprite,first'), r)
    r = run([], [], {'war3map.j': b'// ' + script.replace(b'\n', b'\n// ')})
    ok('commented script ignored', r == [], r)

    skin = {'war3mapSkin.w3u': binary([('hfoo', 'h0U1', {'umdl': BUILD + '.mdx'})])}
    r = run([('hfoo', 'h0U1', {'uabi': 'A0A1'})], [a], skin)
    ok('skin model override is checked', fails(r, "'chest'"), r)

    bare = copy.deepcopy(good_u)
    bare[2][2]['uabi'] = ''
    r = run(bare, [a, b, hall], races=race)
    ok('race with undressed building fails', fails(r, 'building h0B2'), r)
    r = run(bare, [a, b, hall], notes='ATTACHMENT_DRESSING h0U1,h0B2 :: reeds and bones matching the icons\n')
    ok('declared undressed building fails', fails(r, 'building h0B2'), r)
    r = run(bare, [a, b, hall], notes='ATTACHMENT_DRESSING h0B2\n')
    ok('malformed declaration fails', fails(r, 'invalid design-note line'), r)
    impostor = good_u[:2] + [('hbar', 'h0B2', {'uabi': 'A0HG'})]
    r = run(impostor, [a, b, hall, glow], {O.HERO_GLOW_MODEL: mdx([])}, races=race)
    ok('hero glow does not count as building dressing', fails(r, 'building h0B2'), r)

    c = C.Checker(data(), C.Pack(files(good_u, good_a)))
    plan = C.showcase(c, race)
    ok('showcase covers every race object', [r['id'] for r in plan['rows']] == ['h0U1', 'h0B1', 'h0B2'], plan)
    placements = [p for row in plan['rows'] for p in row['placements']]
    for row in plan['rows']:
        l, rr = row['placements']
        ok('original left of dressed object', l['role'] == 'original' and rr['role'] == 'dressed' and l['x'] < rr['x'])
    for i, p in enumerate(placements):
        for q in placements[i + 1:]:
            sep = max(abs(p['x'] - q['x']) - (p['width'] + q['width']) / 2,
                      abs(p['y'] - q['y']) - (p['height'] + q['height']) / 2)
            ok('showcase footprints separated', sep >= plan['gap'] - 1e-6, (p, q, sep))

    # CLI on an unpacked map, so exit codes are tested through the command line.
    with tempfile.TemporaryDirectory(prefix='attachment_dressing_') as tmp:
        env = dict(os.environ)
        env.pop('WC3_STOCK_DATA', None)
        for name, point, want in (('good', 'origin', 0), ('bad', 'chest', 1)):
            d = os.path.join(tmp, name)
            os.makedirs(os.path.join(d, 'war3mapImported'))
            real = O.attachment_ability(ART, point, 'A0B1')
            content = files([('htow', 'h0B1', {'uabi': 'A0B1'})], [real])
            for k, v in content.items():
                with open(os.path.join(d, *k.split('\\')), 'wb') as out:
                    out.write(v)
            p = subprocess.run([sys.executable, os.path.join(ROOT, 'tools/wc3/check_attachment_dressing.py'), d],
                               cwd=ROOT, env=env, capture_output=True, text=True, timeout=60)
            ok('CLI %s map exits %d' % (name, want), p.returncode == want, p.stdout + p.stderr)
            if want == 0:
                outp = os.path.join(tmp, 'plan.json')
                p = subprocess.run([sys.executable, os.path.join(ROOT, 'tools/wc3/check_attachment_dressing.py'), d,
                                    '--showcase', outp], cwd=ROOT, env=env, capture_output=True, text=True, timeout=60)
                ok('CLI writes showcase spec', p.returncode == 0 and len(json.load(open(outp))['rows']) == 1, p.stdout + p.stderr)

    index = json.load(open(C.LOOKUP, encoding='utf8'))
    ok('bundled index contains units and models', len(index['units']) > 100 and len(index['models']) > 100)
    stock = C.Checker(C.Data(index, use_stock=False), C.Pack({}))
    r = stock.run(calibrate=True)
    ok('all unchanged stock units pass', r == [], r[:10])

    with open(os.path.join(ROOT, 'tools/wc3/run_all_checks.sh'), encoding='utf8') as f:
        ok('delivery runner includes check', ' check_attachment_dressing ' in f.read())
    with open(os.path.join(ROOT, '.github/workflows/pr-gate.yml'), encoding='utf8') as f:
        ok('PR gate includes self-test', 'tools/wc3/selftest_attachment_dressing.py' in f.read())
    print('RESULT OK selftest_attachment_dressing (%d assertions)' % COUNT)


if __name__ == '__main__':
    main()
