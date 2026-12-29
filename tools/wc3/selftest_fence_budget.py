#!/usr/bin/env python3
"""Self-test for check_fence_budget with synthetic JSON fixtures. Run from the repository root."""
import json, math, os, struct, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
sys.path[:0] = [HERE, os.path.join(ROOT, 'tools', 'lib', 'wc3')]
import check_fence_budget as C
from mpq import write_mpq

FIXTURES = os.path.join(ROOT, 'tests', 'fixtures', 'fence_budget')


def enclosure(cx, cy):
    """A rectangular yard: twelve short fences and a south entrance at (cx, cy - 384)."""
    p = []
    ew = math.radians(270)     # VOfs native axis 90 -> east-west
    ns = 0.0
    for i in range(4):
        x = cx - 384 + i * 256
        p.append(dict(id='VOfs', x=x, y=cy + 384, a=ew))
    # South side leaves the middle open.
    for x in (cx - 384, cx + 384):
        p.append(dict(id='VOfs', x=x, y=cy - 384, a=ew))
    for sx in (-1, 1):
        x = cx + sx * 384
        for y in (cy + 128, cy - 128, cy - 256):
            p.append(dict(id='VOfs', x=x, y=y, a=ns))
    return p


def declaration(cx, cy, **changes):
    f = dict(area='%d,%d,%d,%d' % (cx - 420, cy - 420, cx + 420, cy + 420),
             owner='the village farmer', purpose='sheep pasture',
             opening='%d,%d wooden gate on the south side' % (cx, cy - 384))
    f.update(changes)
    return 'FENCE_ENCLOSURE: ' + ' :: '.join('%s=%s' % (k, v) for k, v in f.items() if v is not None)


def build(spec):
    pieces, notes = [], []
    if spec.get('form', 'campaign'):
        notes.append('GAME_FORM: %s :: test setup' % spec.get('form', 'campaign'))
    for part in spec.get('parts', []):
        if part['kind'] == 'line':
            for i in range(part['n']):
                pieces.append(dict(id=part.get('id', 'VOfl'),
                                   x=part['x'] + i * part.get('step', 256),
                                   y=part['y'] + i * part.get('dy', 0),
                                   a=math.radians(270), scale=part.get('scale', 1.0)))
        elif part['kind'] == 'enclosure':
            pieces.extend(enclosure(part['x'], part['y']))
            if part.get('declare', True):
                notes.append(declaration(part['x'], part['y'], **part.get('changes', {})))
        elif part['kind'] == 'scattered':
            for i in range(part['n']):
                col, row = i % part.get('cols', 8), i // part.get('cols', 8)
                pieces.append(dict(id=part.get('id', 'VOfs'),
                                   x=part['x'] + col * part.get('spacing', 1024),
                                   y=part['y'] + row * part.get('spacing', 1024), a=0.0))
        else:
            raise ValueError(part['kind'])
    notes.extend(spec.get('note', []))
    if spec.get('comment'):
        notes.append('<!--\n' + spec['comment'] + '\n-->')
    return pieces, '\n'.join(notes) + '\n'


def write_map(path, spec, pieces):
    w, h = spec.get('size', [128, 96])
    terrain = b'W3E!' + struct.pack('<i', 11) + b'V' + struct.pack('<ii', 1, 1) + b'Vgri'
    terrain += struct.pack('<i', 0) + struct.pack('<iiff', w + 1, h + 1, -w * 64.0, -h * 64.0)
    terrain += struct.pack('<hhBBB', 8192, 8192, 0, 0, 2) * ((w + 1) * (h + 1))
    info = struct.pack('<iii', 25, 1, 1) + b'Test\0Tester\0Description\0Players\0'
    info += struct.pack('<8f4i2i', *([0.0] * 8 + [0, 0, 0, 0, w, h]))
    layout = spec.get('layout', 'classic')
    v, sub, skin = {'classic': (8, 11, False), 'roc': (7, 9, False),
                    'skin': (8, 11, True), 'v13': (13, 11, True)}[layout]
    if skin:
        info = struct.pack('<i', 31) + info[4:12] + struct.pack('<4i', 1, 32, 0, 0) + info[12:]
    items = list(pieces) or [dict(id='LTlt', x=0, y=0, a=0)]
    d = b'W3do' + struct.pack('<iii', v, sub, len(items))
    for k, p in enumerate(items):
        s = p.get('scale', 1.0)
        d += p['id'].encode() + struct.pack('<i7f', 0, p['x'], p['y'], 0, p['a'], s, s, s)
        if skin:
            d += p.get('skin', p['id']).encode()
        if v >= 13:
            d += struct.pack('<i', 0)
        d += bytes([2, 100])
        if v >= 8:
            d += struct.pack('<ii', -1, 0)
        if v >= 13:
            d += struct.pack('<i', -1)
        d += struct.pack('<i', k)
        if v >= 13:
            d += struct.pack('<ffi', 0, 0, 1) + bytes(36)
    d += struct.pack('<ii', 0, 0)
    if spec.get('truncate'):
        d = d[:30]
    files = {'war3map.doo': d, 'war3map.w3e': terrain, 'war3map.w3i': info, '_rolled': True}
    if spec.get('custom'):
        c = spec['custom']
        b = struct.pack('<iii', 1, 0, 1) + c['base'].encode() + c['id'].encode()
        if c.get('model'):
            b += struct.pack('<i', 1) + b'dfil' + struct.pack('<iii', 3, 0, 0) + c['model'].encode() + b'\0' + c['id'].encode()
        else:
            b += struct.pack('<i', 0)
        files['war3map.w3d'] = b
    if spec.get('missing') == 'terrain':
        del files['war3map.w3e']
    write_mpq(path, files, prefix=b'', raw=True)


def main():
    with open(os.path.join(FIXTURES, 'cases.json'), encoding='utf8') as f:
        cases = json.load(f)
    errors = []
    env = dict(os.environ)
    env.pop('VWF_FENCE_NOTE', None)
    with tempfile.TemporaryDirectory(prefix='fence_budget_') as td:
        for i, spec in enumerate(cases):
            d = os.path.join(td, str(i))
            os.makedirs(d)
            mp = os.path.join(d, 'Mission.w3x')
            pieces, note = build(spec)
            write_map(mp, spec, pieces)
            args = [sys.executable, os.path.join(HERE, 'check_fence_budget.py'), mp] + spec.get('args', [])
            case_env = dict(env)
            if not spec.get('no_note'):
                npth = os.path.join(d, 'Elsewhere.md' if spec.get('explicit_note') else 'Design_Note_Mission.md')
                with open(npth, 'w', encoding='utf8') as f:
                    f.write(note)
                if spec.get('explicit_note') == 'arg':
                    args += ['--note', npth]
                elif spec.get('explicit_note') == 'env':
                    case_env['VWF_FENCE_NOTE'] = npth
            # A neighbouring chapter's note must not justify this map's fences.
            if spec.get('other_note'):
                with open(os.path.join(d, 'Design_Note_Other.md'), 'w', encoding='utf8') as f:
                    f.write(build(dict(spec, parts=[dict(p, declare=True) if p['kind'] == 'enclosure' else p
                                                     for p in spec['parts']]))[1])
            r = subprocess.run(args, capture_output=True, text=True, cwd=ROOT, env=case_env)
            out = r.stdout + r.stderr
            bad = r.returncode != spec['exit'] or 'Traceback' in out
            for s in spec.get('contains', []):
                if s not in out:
                    bad = True
            for s in spec.get('absent', []):
                if s in out:
                    bad = True
            if bad:
                errors.append('%s: exit %d, expected %d\n%s' % (spec['name'], r.returncode, spec['exit'], out))
            else:
                print('ok', spec['name'])

    big = C.budgets(128 * 96)
    small = C.budgets(64 * 64)
    huge = C.budgets(256 * 256)
    if not (big == huge and small['map_count'] < big['map_count'] and small['quarter_count'] < big['quarter_count']):
        errors.append('budget does not scale with map area: %r %r %r' % (small, big, huge))
    if set(C.FENCES) != {'VOfl', 'VOal', 'VOfs', 'VOas', 'NOfl', 'NOal'}:
        errors.append('stock fence id set changed')

    with open(os.path.join(HERE, 'run_all_checks.sh'), encoding='utf8') as f:
        runner = f.read()
    if ' check_fence_budget ' not in runner:
        errors.append('check_fence_budget is not wired into run_all_checks.sh')
    with open(os.path.join(ROOT, 'tools', 'deliver.py'), encoding='utf8') as f:
        delivery = f.read()
    if 'tools/wc3/check_fence_budget.py' not in delivery or 'VWF_FENCE_NOTE' not in delivery:
        errors.append('check_fence_budget is not wired into tools/deliver.py')

    for e in errors:
        print('FAIL', e)
    print('RESULT selftest_fence_budget: %s (%d cases, %d FAIL)' % ('FAIL' if errors else 'PASS', len(cases), len(errors)))
    return 1 if errors else 0


if __name__ == '__main__':
    sys.exit(main())
