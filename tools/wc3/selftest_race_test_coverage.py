"""Selftest for the race test coverage gate: every custom unit, building and ability has a planned test."""
import contextlib, io, json, os, struct, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, 'race_testmap'))
import check_race_test_coverage as C


def objects(custom, levels, original=(), ver=2):
    b = struct.pack('<i', ver)
    for tab, ids in enumerate((original, custom)):
        b += struct.pack('<i', len(ids))
        for i in ids:
            b += (i.encode() if tab == 0 else b'hfoo') + (b'\0\0\0\0' if tab == 0 else i.encode())
            if ver >= 3:
                b += struct.pack('<i', 0)
            b += struct.pack('<i', 2)
            for field, typ, val in ((b'unam', 3, b'Fixture\0'), (b'uhpm', 0, struct.pack('<i', 100))):
                b += field + struct.pack('<i', typ)
                if levels:
                    b += struct.pack('<iI', 1, 0)
                b += val + b'\0\0\0\0'
    return b


def main():
    count = 0
    def ok(c, msg):
        nonlocal count
        count += 1
        if not c:
            raise AssertionError(msg)
        print('PASS', msg)

    race = {'name': 'Example', 'units': [
        {'id': 'x100', 'name': 'Great Hall', 'kind': 'building', 'role': 'town hall', 'abilities': []},
        {'id': 'x000', 'name': 'Warder', 'kind': 'unit', 'abilities': []},
    ], 'upgrades': []}
    with tempfile.TemporaryDirectory() as d:
        for ver in (2, 3):
            data = objects(['x000', 'x100'], False, original=['hfoo'], ver=ver)
            ok(C.custom_ids(data, False) == ['x000', 'x100'], 'custom table parsed, modified stock objects excluded (v%d)' % ver)
        with open(os.path.join(d, 'war3map.w3u'), 'wb') as f:
            f.write(objects(['x000', 'x100'], False))
        with open(os.path.join(d, 'war3map.w3a'), 'wb') as f:
            f.write(objects(['A000'], True))
        inv = C.inventory(race, d)
        tests = [
            dict(label='select hall', caster='x100', abil='0', mode='SELECT'),
            dict(label='select unit', caster='x000', abil='0', mode='SELECT'),
            dict(label='cast', caster='x000', abil='A000', mode='UENEMY'),
        ]
        ok(C.coverage(inv, tests)[0], 'complete plan passes')
        for n, i in enumerate(('x100', 'x000', 'A000')):
            rest = tests[:n] + tests[n+1:]
            if i == 'x000':
                rest = tests[:1]
            good, lines = C.coverage(inv, rest)
            ok(not good and any(l.startswith('FAIL untested') and l.endswith(i) for l in lines), 'missing %s is listed and fails' % i)
        learn = tests[:2] + [dict(label='learn', caster='x000', abil='A000', mode='LEARN')]
        ok(not C.coverage(inv, learn)[0], 'learning an ability alone is not an ability test')
        skipped = tests[:2] + [dict(tests[2], skip=True)]
        ok(not C.coverage(inv, skipped)[0], 'skipped test does not count')
        ok(not C.coverage(inv, tests, {'skip_cast': True})[0], 'test removed by a skip hint does not count')
        ok(C.coverage(inv, tests[:2], {'coverage_allowlist': {'A000': 'Internal sub-ability measured by another spell test'}})[0], 'allowlist with a reason passes')
        ok(not C.coverage(inv, tests[:2], {'coverage_allowlist': {'A000': ''}})[0], 'allowlist without a reason fails')
        ok(not C.coverage(inv, tests, {'coverage_allowlist': {'Z999': 'Unknown object listed by mistake'}})[0], 'unknown allowlist id fails')
        extra = tests[:2] + [dict(label='custom', caster='x000', abil='0', mode='SPEC', covers=['A000'])]
        ok(C.coverage(inv, extra)[0], 'custom test can declare the objects it measures')
        with open(os.path.join(d, 'war3map.w3u'), 'wb') as f:
            f.write(objects(['x000', 'x100', 'x999'], False))
        ok('x999' in C.inventory(race, d)['unit/building'], 'object missing from the race JSON is still inventoried from the pack')
        with open(os.path.join(d, 'war3map.w3u'), 'wb') as f:
            f.write(objects(['x000', 'x100'], False))
        rp = os.path.join(d, 'race.json')
        with open(rp, 'w') as f:
            json.dump(race, f)
        cmd = [sys.executable, os.path.join(HERE, 'race_testmap', 'check_race_test_coverage.py'), '--race', rp, '--pack', d]
        p = subprocess.run(cmd, capture_output=True, text=True)
        ok(p.returncode != 0 and 'untested ability: A000' in p.stdout, 'command line fails and lists the untested ability')
        hp = os.path.join(d, 'hints.json')
        with open(hp, 'w') as f:
            json.dump({'extra': [dict(label='custom ability test', caster='x000', abil='A000', mode='PASSIVE', metrics=[])]}, f)
        p = subprocess.run(cmd + ['--hints', hp], capture_output=True, text=True)
        ok(p.returncode == 0, 'command line passes when the ability is tested: ' + p.stdout.strip().replace('\n', ' | '))
        with contextlib.redirect_stdout(io.StringIO()):
            try:
                C.gate(race, d, tests[:2], {})
                stopped = False
            except SystemExit:
                stopped = True
        ok(stopped, 'generator gate stops the build')
    with open(os.path.join(HERE, 'race_testmap', 'gen_testmap.py')) as f:
        ok('check_race_test_coverage.gate(race,a.pack,T,hints)' in f.read(), 'race test generator runs the coverage gate')
    print('RESULT selftest_race_test_coverage: PASS (%d cases)' % count)


if __name__ == '__main__':
    main()
