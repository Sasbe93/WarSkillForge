#!/usr/bin/env python3
"""Self-test for check_preplaced_units: good, bad and dead-library-code fixtures. Run from the repository root."""
import json
import os
import subprocess
import sys
import tempfile
import threading
import time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
sys.path[:0] = [os.path.join(ROOT, 'tools', 'wc3'), os.path.join(ROOT, 'tools', 'lib', 'wc3')]
import check_preplaced_units as C
from mpq import write_mpq
from selftest_preplaced_start import unit_layer

FIXTURES = os.path.join(ROOT, 'tests', 'fixtures', 'preplaced_units', 'cases.json')


def main():
    with open(FIXTURES, encoding='utf8') as fh:
        cases = json.load(fh)
    errors = []
    count = 0

    def report(name, ok, detail=''):
        nonlocal count
        count += 1
        if ok:
            print('ok', name)
        else:
            errors.append(name)
            print('FAIL', name, detail)

    for c in cases:
        E, W = C.check_j(c['jass'], c['units'], c['notes'])
        if not c['expect']:
            ok = not E
            if c['notes']:
                ok = ok and bool(W)
        else:
            want = [x for x in c['expect'] if x != 'queue']
            ok = all(any(e.startswith(x + ':') for e in E) for x in want)
        report(c['name'], ok, (E, W))

    good = cases[0]
    bad = next(c for c in cases if c['name'].startswith('bad: tagged hero'))
    E, _ = C.check_j(good['jass'].replace('\n', '\r'), good['units'])
    report('good: CR line endings', not E, E)

    with tempfile.TemporaryDirectory(prefix='preplaced_units_') as tmp:
        path = os.path.join(tmp, 'Fixture.w3x')

        def cli(c, generated=False, *args, script_name='war3map.j'):
            files = {script_name: c['jass'].encode(), 'war3mapUnits.doo': unit_layer(c['units'])}
            if generated:
                files[C.FORGE_PROVENANCE] = b'{}'
            write_mpq(path, files, prefix=b'', raw=True)
            env = dict(os.environ)
            env.pop('VWF_PREPLACED_UNITS_NOTE', None)
            env.pop('VWF_PREPLACED_UNITS_STRICT', None)
            p = subprocess.run([sys.executable, os.path.join(ROOT, 'tools', 'wc3', 'check_preplaced_units.py'), path, *args],
                               cwd=ROOT, capture_output=True, text=True, timeout=30, env=env)
            return p.returncode, p.stdout + p.stderr

        rc, out = cli(good, True)
        report('archive: good generated map', rc == 0 and 'Traceback' not in out, out)
        rc, out = cli(good, True, script_name='scripts\\war3map.j')
        report('archive: scripts directory', rc == 0, out)
        rc, out = cli(bad, True)
        report('archive: bad generated map fails', rc == 1 and 'FAIL placement_missing' in out and
               'FAIL unassigned_global' in out, out)

        copied = next(c for c in cases if c['name'] == 'bad: unit assigned only in dead code')
        rc, out = cli(copied, False)
        report('archive: third-party unassigned value is a warning', rc == 0 and 'WARN unassigned_global' in out, out)
        rc, out = cli(copied, False, '--strict')
        report('archive: strict mode fails without provenance', rc == 1 and 'FAIL unassigned_global' in out, out)
        rc, out = cli(copied, True)
        report('archive: generated map fails on unassigned value', rc == 1 and 'FAIL unassigned_global' in out, out)
        rc, out = cli(bad, False)
        report('archive: third-party missing placement still fails', rc == 1 and 'FAIL placement_missing' in out, out)

        files = {'war3map.j': good['jass'].encode(), 'war3mapUnits.doo': unit_layer(good['units'])}
        E, W = C.check_builder(files, good['units'])
        report('builder: good tagged unit', not E, E)
        files_bad = dict(files, **{'war3map.j': bad['jass'].encode()})
        E, W = C.check_builder(files_bad, bad['units'])
        report('builder: missing tagged unit names its tag', any('tag hero' in e for e in E), E)
        E, W = C.check_builder({'war3map.j': good['jass'].encode()}, good['units'])
        report('builder: tagged builder unit is checked without a unit layer', not E, E)

        write_mpq(path, {'war3map.j': good['jass'].encode(), 'war3mapUnits.doo': b'W3do'}, prefix=b'', raw=True)
        E, W = C.check(path)
        report('archive: malformed unit layer fails', bool(E), E)

        write_mpq(path, files, prefix=b'', raw=True)
        fallback = []
        t = threading.Thread(target=lambda: fallback.append(C.check(path)))
        t2 = threading.Thread(target=lambda: fallback.append(C.bounded_check_j(bad['jass'], bad['units'])))
        t.start(); t.join(30)
        t2.start(); t2.join(30)
        report('timeout: subprocess fallbacks', len(fallback) == 2 and not fallback[0][0] and bool(fallback[1][0]), fallback)

        original = C.check_j
        old_limit = C.MAP_TIMEOUT

        def slow(*args, **kwargs):
            time.sleep(5)
            return [], []

        try:
            C.check_j = slow
            C.MAP_TIMEOUT = 0.2
            E, W = C.check(path)
            report('timeout: slow map fails', any(e.startswith('preplaced_units_timeout:') for e in E), E)
            E, W = C.bounded_check_j(good['jass'], good['units'])
            report('timeout: slow builder check fails', any(e.startswith('preplaced_units_timeout:') for e in E), E)
        finally:
            C.check_j = original
            C.MAP_TIMEOUT = old_limit
        E, W = C.check(path)
        report('timeout: following map still passes', not E, E)

    def read(rel):
        with open(os.path.join(ROOT, rel), encoding='utf8') as fh:
            return fh.read()

    report('wiring: run_all_checks.sh', any(l.startswith('for c in ') and 'check_preplaced_units' in l.split()
                                             for l in read('tools/wc3/run_all_checks.sh').splitlines()))
    report('wiring: PR gate', 'python3 tools/wc3/selftest_preplaced_units.py' in read('.github/workflows/pr-gate.yml'))
    report('wiring: mission builder', '_PU.check_builder(' in read('tools/wc3/mission/wc3mission.py'))
    d = read('tools/deliver.py')
    report('wiring: delivery', 'tools/wc3/check_preplaced_units.py' in d and 'VWF_PREPLACED_UNITS_STRICT' in d)

    if errors:
        print('RESULT FAIL selftest_preplaced_units (%d of %d failed)' % (len(errors), count))
        return 1
    print('RESULT OK selftest_preplaced_units (%d checks)' % count)
    return 0


if __name__ == '__main__':
    sys.exit(main())
