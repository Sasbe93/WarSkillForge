#!/usr/bin/env python3
"""Self-test for hybrid, attached and tinted model reviews and repeated dressing, on generated Warcraft III maps."""
import contextlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
sys.path[:0] = [os.path.join(ROOT, 'tools', 'wc3'), os.path.join(ROOT, 'tools', 'lib'), os.path.join(ROOT, 'tools', 'lib', 'wc3')]
import objdata as O
from mpq import write_mpq
from PIL import Image
import check_model_visual_review as C
from selftest_attachment_dressing import mdx

COUNT = 0
FAILS = []
TMP = tempfile.mkdtemp(prefix='model_visual_review_')
DATA = C.AD.Data(use_stock=False)
BODY = r'war3mapImported\Body.mdx'
PARTS = [r'war3mapImported\Part%d.mdx' % i for i in range(4)]
VERDICT = 'Silhouette and attachments match the marsh concept.'


def expect(name, got, status=None, needle='', count=None):
    global COUNT
    COUNT += 1
    fails = got[0]
    if count is None:
        count = 0 if status is None else 1
    good = len(fails) == count and (not needle or any(needle in f for f in fails))
    if not good:
        FAILS.append(name)
    print(('ok   ' if good else 'FAIL ') + name + ('' if good else ' :: ' + repr(got)))


SERIAL = 0


def make(units, abilities=(), extra=None):
    global SERIAL
    SERIAL += 1
    d = os.path.join(TMP, str(SERIAL))
    os.makedirs(d)
    p = os.path.join(d, 'TestMap.w3x')
    files = {'war3map.w3u': O.write('unit', units), 'war3map.w3a': O.write('ability', list(abilities), levels=True),
             BODY: mdx(['Origin Ref', 'Overhead Ref', 'Chest Ref'])}
    for part in PARTS:
        files[part] = mdx([])
    files.update(extra or {})
    with contextlib.redirect_stdout(io.StringIO()):
        write_mpq(p, files)
    Image.new('RGB', (8, 8), (40, 90, 60)).save(os.path.join(d, 'sheet.png'))
    return p, files


def run(p):
    return C.check(p, DATA)


def reviews(p, skip=()):
    _f, objects = run(p)
    return ''.join('MODEL_REVIEW: %s :: sheet.png :: %s :: %s\n' % (uid, o['fingerprint'], VERDICT)
                   for uid, o in objects.items() if uid not in skip)


def note(p, text, name='Design_Note_TestMap.md'):
    with open(os.path.join(os.path.dirname(p), name), 'w', encoding='utf8') as f:
        f.write(text)


def rewrite(p, files):
    if os.path.exists(p):
        os.remove(p)
    with contextlib.redirect_stdout(io.StringIO()):
        write_mpq(p, files)


def att(i, aid=None, point='origin'):
    return O.attachment_ability(PARTS[i], point, aid or 'A0A%d' % i)


def buildings(parts):
    abilities = [att(i, 'A0B%d' % n) for n, i in enumerate(parts)]
    units = [('htow', 'h0B%d' % n, {'uabi': 'Abdl,A0B%d' % n, 'uclr': 100 + n}) for n in range(len(parts))]
    return make(units, abilities)


def main():
    try:
        p, _ = make([])
        expect('empty map passes', run(p))
        p, _ = make([('hfoo', None, {'unam': 'Renamed guard'}), ('hfoo', 'h0S1', {'unam': 'Stock-looking guard'})])
        r = run(p)
        expect('stock objects without visual changes need no review', (r[0] + list(r[1]), r[1]))

        hybrid = [('hfoo', 'h0U1', {'umdl': BODY, 'uabi': 'A0A0,A0A1', 'uclr': 120, 'uclg': 180, 'uclb': 110})]
        p, files = make(hybrid, [att(0, point='chest'), att(1, point='overhead')])
        r = run(p)
        expect('hybrid model without review fails', r, 'FAIL', 'h0U1')
        good = reviews(p)
        note(p, good)
        r = run(p)
        expect('reviewed hybrid model passes', (r[0] + ([] if len(r[1]['h0U1']['attachments']) == 2 else ['missing attachments']), r[1]))

        for label, unit in (
            ('imported model', ('hfoo', 'h0U1', {'umdl': BODY})),
            ('stock model swap', ('hfoo', 'h0U1', {'umdl': r'units\human\Knight\Knight.mdx'})),
            ('tinted stock model', ('htow', None, {'uclr': 90})),
            ('rescaled model', ('htow', None, {'usca': 1.2})),
        ):
            q, _ = make([unit])
            expect(label + ' without review fails', run(q), 'FAIL', 'no model review')
            note(q, reviews(q))
            expect(label + ' with review passes', run(q))

        # Race objects and explicitly declared hybrids are included even without changed fields.
        q, _ = make([('hfoo', 'h0R1', {'unam': 'Race member'})])
        with open(os.path.join(os.path.dirname(q), 'race_test.json'), 'w') as f:
            json.dump({'units': [{'id': 'h0R1'}, {'id': 'h0ZZ'}]}, f)
        expect('race member without review fails', run(q), 'FAIL', 'h0R1')
        q, _ = make([])
        note(q, 'HYBRID_MODEL: hfoo :: Footman with a separately inspected merged shield.\n')
        expect('declared hybrid stock object without review fails', run(q), 'FAIL', 'no model review')
        note(q, 'HYBRID_MODEL: hZZZ :: Unknown object declared by mistake.\n')
        expect('unknown declared hybrid fails', run(q), 'FAIL', 'unknown object')

        # Skin overrides are part of the effective appearance.
        q, _ = make([('hfoo', 'h0U1', {'umdl': BODY})], extra={
            'war3mapSkin.w3u': O.write('unit', [('hfoo', 'h0U1', {'umdl': PARTS[0]})])})
        r = run(q)
        expect('skin model override is inventoried', (r[0], r[1]), 'FAIL', PARTS[0])

        # Every object needs its own current record.
        q, qf = buildings([0, 1, 2])
        full = reviews(q)
        note(q, full)
        expect('differentiated buildings pass', run(q))
        note(q, reviews(q, skip=('h0B1',)))
        expect('one unreviewed building fails', run(q), 'FAIL', 'h0B1')
        original = qf[PARTS[1]]
        qf[PARTS[1]] = original + b'changed'
        rewrite(q, qf)
        note(q, full)
        expect('changed attachment file makes review stale', run(q), 'FAIL', 'h0B1: stale')
        note(q, reviews(q))
        expect('renewed review passes', run(q))

        for label, change in (
            ('model', {'umdl': PARTS[2]}),
            ('tint', {'uclr': 12}),
        ):
            q, qf = make([('hfoo', 'h0U1', {'umdl': BODY, 'uclr': 100})])
            note(q, reviews(q))
            mods = {'umdl': BODY, 'uclr': 100}
            mods.update(change)
            qf['war3map.w3u'] = O.write('unit', [('hfoo', 'h0U1', mods)])
            rewrite(q, qf)
            expect('changed %s makes review stale' % label, run(q), 'FAIL', 'stale model review')

        q, _ = make([('hfoo', 'h0U1', {'umdl': BODY})])
        fp = run(q)[1]['h0U1']['fingerprint']
        line = 'MODEL_REVIEW: h0U1 :: sheet.png :: %s :: %s\n' % (fp, VERDICT)
        for label, text, needle in (
            ('placeholder verdict', 'MODEL_REVIEW: h0U1 :: sheet.png :: %s :: TODO\n' % fp, 'invalid MODEL_REVIEW'),
            ('grouped review', line.replace('h0U1', 'h0U1,h0U2'), 'invalid MODEL_REVIEW'),
            ('missing image', line.replace('sheet.png', 'missing.png'), 'does not exist'),
            ('outside image', line.replace('sheet.png', '../outside.png'), 'relative path'),
            ('absolute image', line.replace('sheet.png', os.path.join(os.path.dirname(q), 'sheet.png')), 'relative path'),
            ('commented review', '<!--\n' + line + '-->\n', 'no model review'),
        ):
            note(q, text)
            expect(label + ' fails', run(q), 'FAIL', needle, count=2 if needle == 'invalid MODEL_REVIEW' else 1)
        with open(os.path.join(os.path.dirname(q), 'fake.png'), 'w') as f:
            f.write('not an image')
        note(q, line.replace('sheet.png', 'fake.png'))
        expect('non-image file fails', run(q), 'FAIL', 'is not a PNG')
        note(q, '- ' + line)
        expect('list-style review passes', run(q))
        note(q, '')
        note(q, line, 'Design_Note_OtherMap.md')
        note(q, line, 'Design_Note.md')
        expect('another or generic design note cannot supply review', run(q), 'FAIL', 'no model review')

        # Colour-coded names are unrelated to the recorded object ids.
        q, _ = make([('hfoo', 'h0U1', {'umdl': 'TRIGSTR_001', 'unam': '|cffff0000Red|r guard'})],
                    extra={'war3map.wts': b'STRING 1\n{\nwar3mapImported\\Body.mdx\n}\n'})
        note(q, reviews(q))
        r = run(q)
        expect('model from string table is recorded', (r[0] + ([] if r[1]['h0U1']['model'].lower().endswith('body.mdx') else ['wrong model']), r[1]))

        # Repeated dressing.
        q, _ = buildings([0, 0, 0])
        note(q, reviews(q))
        expect('three buildings with identical dressing fail despite tints', run(q), 'FAIL', 'identical attachment dressing on 3 buildings')
        base = reviews(q)
        ex = 'MODEL_DRESSING_REPEAT_OK: h0B0,h0B1,h0B2 :: These are three forms of the same shrine.\n'
        note(q, base + ex)
        expect('specific repeated-dressing exemption passes', run(q))
        note(q, base + 'MODEL_DRESSING_REPEAT_OK: h0B0,h0B1,h0B2 :: TODO\n')
        expect('exemption without reason fails', run(q), 'FAIL', 'identical attachment dressing', count=2)
        note(q, base + 'MODEL_DRESSING_REPEAT_OK: h0X0,h0X1,h0X2 :: These are three forms of another shrine.\n')
        expect('exemption for other objects fails', run(q), 'FAIL', 'identical attachment dressing')
        note(q, base)
        note(q, ex, 'Design_Note_OtherMap.md')
        expect('exemption in another map note fails', run(q), 'FAIL', 'identical attachment dressing')

        q, _ = buildings([0, 0])
        note(q, reviews(q))
        expect('two buildings sharing dressing pass', run(q))

        abil = [att(0, 'A0S0')] + [att(i, 'A0S%d' % i, 'overhead') for i in (1, 2, 3)]
        units = [('htow', 'h0B%d' % i, {'uabi': 'A0S0,A0S%d' % i}) for i in (1, 2, 3)]
        q, _ = make(units, abil)
        note(q, reviews(q))
        expect('shared motif with distinct additions passes', run(q))

        # Moving the same attachment to another point does not make a different design.
        abil = [att(0, 'A0P%d' % i, pt) for i, pt in enumerate(('origin', 'overhead', 'sprite,first'))]
        q, _ = make([('hfoo', 'h0U%d' % i, {'uabi': 'A0P%d' % i}) for i in range(3)], abil)
        note(q, reviews(q))
        expect('same attachment on three units fails', run(q), 'FAIL', 'identical attachment dressing on 3 units')

        glows = O.hero_glow_ability()
        q, _ = make([('Hblm', 'H0G%d' % i, {'uabi': 'A0HG'}) for i in range(3)], [glows])
        r = run(q)
        expect('hero glow is not decorative dressing', (r[0] + list(r[1]), r[1]))

        script = b"function Give takes nothing returns nothing\nlocal unit u=CreateUnit(Player(0),'h0U1',0,0,0)\ncall UnitAddAbility(u,'A0A0')\nendfunction\n"
        q, _ = make([('hfoo', 'h0U1', {})], [att(0)], {'war3map.j': script})
        expect('script-granted attachment needs review', run(q), 'FAIL', 'h0U1')
        note(q, reviews(q))
        expect('script-granted attachment with review passes', run(q))

        # Command line: listing, exit codes and unreadable map.
        def cli(*args):
            env = dict(os.environ)
            env.pop('WC3_STOCK_DATA', None)
            return subprocess.run([sys.executable, os.path.join(ROOT, 'tools/wc3/check_model_visual_review.py'), *args],
                                  cwd=ROOT, env=env, capture_output=True, text=True, timeout=60)

        q, _ = make(hybrid, [att(0, point='chest'), att(1, point='overhead')])
        listed = cli(q, '--list')
        first = cli(q)
        m = re.search(r'MODEL_REVIEW: h0U1 :: <render image> :: ([0-9a-f]{12}) :: <comparison with the concept>', listed.stdout)
        if m:
            note(q, 'MODEL_REVIEW: h0U1 :: sheet.png :: %s :: %s\n' % (m.group(1), VERDICT))
        second = cli(q)
        expect('CLI listing and exit codes', (
            [] if m and listed.returncode == 0 and first.returncode == 1 and second.returncode == 0
            else [listed.stdout + listed.stderr + first.stdout + first.stderr + second.stdout + second.stderr], {}))
        broken = os.path.join(TMP, 'Broken.w3x')
        with open(broken, 'wb') as f:
            f.write(b'not a map')
        b = cli(broken)
        expect('unreadable map fails without traceback', (
            [] if b.returncode == 1 and 'FAIL model visual review' in b.stdout and 'Traceback' not in b.stdout + b.stderr
            else [b.stdout + b.stderr], {}))

        runner = open(os.path.join(ROOT, 'tools/wc3/run_all_checks.sh'), encoding='utf8').read()
        workflow = open(os.path.join(ROOT, '.github/workflows/pr-gate.yml'), encoding='utf8').read()
        expect('delivery runner and CI include the check', (
            [] if ' check_model_visual_review ' in runner and 'tools/wc3/selftest_model_visual_review.py' in workflow
            else ['not wired'], {}))
    finally:
        shutil.rmtree(TMP, ignore_errors=True)
    print('RESULT selftest_model_visual_review: %d/%d passed' % (COUNT - len(FAILS), COUNT))
    return 1 if FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
