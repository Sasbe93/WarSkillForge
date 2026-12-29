#!/usr/bin/env python3
"""Self-test for check_preplaced_start: good and bad start-state fixtures. Run from the repository root."""
import json
import re
import os
import struct
import subprocess
import sys
import threading
import tempfile
import time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
sys.path[:0] = [os.path.join(ROOT, 'tools', 'wc3'), os.path.join(ROOT, 'tools', 'lib', 'wc3')]
import check_preplaced_start as C
from mpq import write_mpq
import w3parse

FIXTURES = os.path.join(ROOT, 'tests', 'fixtures', 'preplaced_start', 'cases.json')


def unit_layer(units):
    rows = []
    for i, u in enumerate(units, 1):
        b = struct.pack('<4si', u['id'].encode(), 0)
        b += struct.pack('<fffffffBi', u['x'], u['y'], 0, 0, 1, 1, 1, 2, u['o']) + bytes(2)
        b += struct.pack('<iiiiif', -1, -1, -1, 0, 12500, -1.0)
        b += struct.pack('<iiiiii', 1, 0, 0, 0, 0, 0)
        b += struct.pack('<i', 0) + struct.pack('<i', 1) + struct.pack('<iii', -1, -1, i)
        rows.append(b)
    return b'W3do' + struct.pack('<iii', 8, 11, len(rows)) + b''.join(rows)


def main():
    with open(FIXTURES, encoding='utf8') as fh:
        cases = json.load(fh)
    assert any(c['name'].startswith('good:') for c in cases)
    assert any(c['name'].startswith('bad:') for c in cases)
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
        fails, info = C.check_data(c['jass'], c['units'], c['notes'])
        ok = len(fails) == c['expected_failures'] and all(f.startswith('FAIL preplaced_start') for f in fails)
        ok = ok and all(info.get(k) == v for k, v in c['expected_info'].items())
        report(c['name'], ok, (fails, info))

    with tempfile.TemporaryDirectory(prefix='preplaced_start_') as tmp:
        good = next(c for c in cases if c['name'].startswith('good: rounded'))
        bad = next(c for c in cases if c['name'].startswith('bad: initial'))
        declared = next(c for c in cases if c['name'] == 'good: declared carryover')
        path = os.path.join(tmp, 'Fixture.w3x')

        def cli(files, *args):
            write_mpq(path, files, prefix=b'', raw=True)
            p = subprocess.run([sys.executable, os.path.join(ROOT, 'tools', 'wc3', 'check_preplaced_start.py'), path, *args],
                               cwd=ROOT, capture_output=True, text=True, timeout=120)
            return p.returncode, p.stdout + p.stderr

        layer = unit_layer(good['units'])
        parsed = w3parse.units(layer)
        report('archive: unit layer fixture parses',
               [(u['id'], u['o']) for u in parsed] == [(u['id'], u['o']) for u in good['units']], parsed)

        scenarios = [
            ('good map', {'war3map.j': good['jass'].encode(), 'war3mapUnits.doo': layer}, 0),
            ('good map with scripts directory', {'scripts' + chr(92) + 'war3map.j': good['jass'].encode(),
                                                 'war3mapUnits.doo': layer}, 0),
            ('bad script-created start', {'war3map.j': bad['jass'].encode(), 'war3mapUnits.doo': layer}, 1),
            ('missing unit layer', {'war3map.j': good['jass'].encode()}, 1),
            ('missing script', {'war3mapUnits.doo': layer}, 1),
            ('malformed unit layer', {'war3map.j': good['jass'].encode(), 'war3mapUnits.doo': b'W3do'}, 1),
            ('lua script', {'war3map.lua': b'function main() end'}, 1),
            ('undeclared exception map', {'war3map.j': declared['jass'].encode(), 'war3mapUnits.doo': layer}, 1),
        ]
        for name, files, want in scenarios:
            rc, out = cli(files)
            report('archive: ' + name, rc == want and 'Traceback' not in out, out)

        declared_files = {'war3map.j': declared['jass'].encode(), 'war3mapUnits.doo': layer}
        note = os.path.join(tmp, 'Design_Note_Fixture.md')
        with open(note, 'w', encoding='utf8') as fh:
            fh.write(declared['notes'])
        rc, out = cli(declared_files)
        report('archive: adjacent design note', rc == 0, out)
        rc, out = cli(declared_files, '--note', note)
        report('archive: explicit design note', rc == 0, out)
        rc, out = cli(declared_files, '--note', os.path.join(tmp, 'absent.md'))
        report('archive: missing explicit design note', rc == 1, out)

        with open(os.path.join(os.path.dirname(FIXTURES), 'large_wrapped_global_owner.json'), encoding='utf8') as fh:
            regression = json.load(fh)
        for rc_case in regression['cases']:
            w = regression['wrapper']
            if rc_case['prefixed']:
                w = re.sub(r'\bgTT', 'udg_gTT', w)
            jass = 'globals\n' + rc_case['declarations'] + '    constant integer START_DELAY = 0\nendglobals\n' + w
            jass += ''.join('function Filler%d takes nothing returns nothing\n    local integer value = %d\n'
                            '    set value = value + 1\nendfunction\n' % (i, i)
                            for i in range(regression['filler_functions']))
            jass += ("function CreateAll takes nothing returns nothing\n"
                     "    set u = TT_CreateUnit(enemy, 'hfoo', 10.0, 20.0, 0)\n"
                     "    set u = TT_CreateUnit(enemyAlias, 'hfoo', 100.0, 200.0, 0)\n")
            if rc_case['extra']:
                jass += "    set u = TT_CreateUnit(enemy, 'hfoo', 500.0, 600.0, 0)\n"
            jass += "endfunction\nfunction main takes nothing returns nothing\n    call CreateAll()\nendfunction\n"
            write_mpq(path, {'war3map.j': jass.encode(), 'war3mapUnits.doo': unit_layer(regression['units'])},
                      prefix=b'', raw=True)
            started = time.monotonic()
            try:
                p = subprocess.run([sys.executable, os.path.join(ROOT, 'tools', 'wc3', 'check_preplaced_start.py'), path],
                                   cwd=ROOT, capture_output=True, text=True, timeout=15)
                out = p.stdout + p.stderr
                n = rc_case['expected_failures']
                summary = 'RESULT preplaced_start (Fixture.w3x): %s (%d FAIL;' % ('FAIL' if n else 'PASS', n)
                ok = (p.returncode == (1 if n else 0) and summary in out and 'timeout' not in out.lower()
                      and 'Traceback' not in out)
                for k, v in rc_case['expected_info'].items():
                    ok = ok and ('%s %d' % (k, v)) in out
            except subprocess.TimeoutExpired:
                ok, out = False, 'checker did not finish within 15 seconds'
            report('regression: ' + rc_case['name'], ok, out + ' (%.2f s)' % (time.monotonic() - started))

        slow = os.path.join(tmp, 'Slow.w3x')
        write_mpq(slow, {'war3map.j': b'function SlowMarker takes nothing returns nothing\nendfunction\n'
                                      b'function main takes nothing returns nothing\nendfunction\n'},
                  prefix=b'', raw=True)
        write_mpq(path, {'war3map.j': good['jass'].encode(), 'war3mapUnits.doo': layer}, prefix=b'', raw=True)
        timeout_code = """
import sys
sys.path.insert(0, sys.argv[1])
import check_preplaced_start as C
original = C.check_data
def check(jass, units, notes=''):
    if 'SlowMarker' in jass:
        while True:
            pass
    return original(jass, units, notes)
C.check_data = check
C.MAP_TIMEOUT = 0.3
sys.exit(C.main(sys.argv[2:]))
"""
        try:
            p = subprocess.run([sys.executable, '-c', timeout_code, os.path.join(ROOT, 'tools', 'wc3'), slow, path],
                               cwd=ROOT, capture_output=True, text=True, timeout=15)
            out = p.stdout + p.stderr
            ok = (p.returncode == 1 and 'FAIL preplaced_start_timeout' in out
                  and 'RESULT preplaced_start (Slow.w3x): FAIL' in out
                  and 'RESULT preplaced_start (Fixture.w3x): PASS' in out)
        except subprocess.TimeoutExpired:
            ok, out = False, 'timeout guard did not stop the checker'
        report('timeout: slow map fails and following map is still checked', ok, out)

        # Worker threads use the subprocess fallback, as on platforms without SIGALRM.
        fallback = []
        worker = threading.Thread(target=lambda: fallback.append(C.check_map(path)))
        worker.start()
        worker.join(timeout=20)
        report('timeout: subprocess fallback checks a good map',
               not worker.is_alive() and len(fallback) == 1 and not fallback[0][0]
               and fallback[0] == C.check_map(path), fallback)

    # The delivery runner and the PR gate must keep running this check and its self-test.
    with open(os.path.join(ROOT, 'tools', 'wc3', 'run_all_checks.sh'), encoding='utf8') as fh:
        runner = fh.read()
    report('wiring: run_all_checks.sh', any(l.startswith('for c in ') and 'check_preplaced_start' in l.split()
                                             for l in runner.splitlines()))
    with open(os.path.join(ROOT, '.github', 'workflows', 'pr-gate.yml'), encoding='utf8') as fh:
        gate = fh.read()
    report('wiring: PR gate', 'python3 tools/wc3/selftest_preplaced_start.py' in gate)

    if errors:
        print('RESULT FAIL selftest_preplaced_start (%d of %d failed)' % (len(errors), count))
        return 1
    print('RESULT OK selftest_preplaced_start (%d checks)' % count)
    return 0


if __name__ == '__main__':
    sys.exit(main())
