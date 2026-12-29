#!/usr/bin/env python3
"""Self-test for editor-required files and full visibility in derived, test and showcase maps (#134)."""
import contextlib, io, json, os, shutil, struct, subprocess, sys, tempfile, time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
sys.path[:0] = [os.path.join(ROOT, 'tools', 'wc3'), os.path.join(ROOT, 'tools', 'lib'), os.path.join(ROOT, 'tools', 'lib', 'wc3')]
import check_editor_files as E
import check_map_author as A
import derive_showcase as D
import selftest_map_author as M
from selftest_doodads_present import record
from mpq import write_mpq

COUNT = 0


def ok(name, cond, detail=''):
    global COUNT
    COUNT += 1
    if not cond:
        raise AssertionError('%s: %s' % (name, detail))


def jass(lines, extra=''):
    return ('function main takes nothing returns nothing\n' +
            ''.join('    ' + l + '\n' for l in lines) +
            'endfunction\n' + extra + M.script()[M.script().index('function InitCustomPlayerSlots'):])


def wpm():
    return b'MP3W' + struct.pack('<iii', 0, 128, 128) + bytes(128 * 128)


def function_text(path, name):
    text = open(os.path.join(ROOT, path), encoding='utf8').read()
    a = text.index('function %s takes' % name)
    b = text.index('endfunction', a) + len('endfunction')
    return text[a:b] + '\n'


def main():
    with open(os.path.join(ROOT, 'tests', 'fixtures', 'editor_files', 'visibility.json'), encoding='utf8') as f:
        cases = json.load(f)
    tmp = tempfile.mkdtemp(prefix='editor_files_selftest_')
    saved = {k: os.environ.pop(k, None) for k in ('VIBEFORGE_AGENT', 'VIBEFORGE_MODEL', 'VIBEFORGE_PROVENANCE')}
    try:
        files = M.source_files('Tester')
        files.pop('_rolled', None)
        files['war3map.wpm'] = wpm()
        files['war3map.doo'] = b'W3do' + struct.pack('<iii', 8, 11, 1) + record() + struct.pack('<ii', 0, 0)
        files['war3map.wtg'] = b'WTG!' + struct.pack('<iiiii', 7, 0, 2, 0, 0)
        files['war3map.wct'] = struct.pack('<i', 1) + b'\0' + struct.pack('<ii', 0, 0)
        files['war3map.w3r'] = struct.pack('<ii', 5, 0)
        files['war3map.w3c'] = struct.pack('<ii', 0, 0)

        def packed(fs, name='Derived.w3x', kind='derived'):
            fs = dict(fs)
            if kind:
                fs[E.DERIVED] = json.dumps({'kind': kind}).encode()
            path = os.path.join(tmp, name)
            write_mpq(path, fs, raw=True)
            return path

        good = dict(files, **{'war3map.j': jass(cases['good']['disabled']).encode()})
        for name, lines in cases['good'].items():
            p = packed(dict(files, **{'war3map.j': jass(lines).encode()}), kind='showcase')
            ok('good visibility: ' + name, E.check(p) == [], E.check(p))
        for name, lines in cases['bad'].items():
            for kind in ('showcase', 'test', 'derived'):
                p = packed(dict(files, **{'war3map.j': jass(lines).encode()}), kind=kind)
                errors = E.check(p)
                ok('bad visibility: %s/%s' % (kind, name), any(e.startswith('inspection_visibility') for e in errors), errors)

        # A renamed derived map is still recognized by its embedded metadata.
        missing = dict(good)
        missing.pop('war3mapUnits.doo')
        p = packed(missing, 'Renamed.w3x')
        errors = E.check(p)
        ok('missing units fail even when units spawn by script', any('war3mapUnits.doo is missing' in e for e in errors), errors)
        for name in E.REQUIRED:
            fs = dict(good)
            fs.pop(name, None)
            errors = E.check(packed(fs))
            ok('missing required file: ' + name, any(e.startswith('editor_file_missing: ' + name) for e in errors), errors)

        for name, value in (
                ('war3mapUnits.doo', files['war3mapUnits.doo'][:-3]),
                ('war3mapUnits.doo', files['war3mapUnits.doo'] + b'x'),
                ('war3map.w3e', files['war3map.w3e'][:-1]),
                ('war3map.wpm', files['war3map.wpm'][:-1]),
                ('war3map.doo', files['war3map.doo'][:-2]),
                ('war3map.wtg', b'broken data')):
            errors = E.check(packed(dict(good, **{name: value})))
            ok('corrupt file: ' + name, any(e.startswith('editor_file_invalid') for e in errors), errors)

        errors = E.check(packed(dict(good, **{'war3mapUnits.doo': b'W3do' + struct.pack('<iii', 8, 11, 0)})))
        ok('empty unit list without start location fails', any(e.startswith('editor_start_locations') for e in errors), errors)

        # Reign of Chaos records and records without a random-unit payload.
        v7 = b'sloc' + struct.pack('<i7f', 0, 0, 0, 0, 0, 1, 1, 1) + struct.pack('<Bi', 2, 0) + bytes(2)
        v7 += struct.pack('<iii', -1, -1, 0) + struct.pack('<ifi', 0, -1.0, 1) + struct.pack('<ii', 0, 0)
        v7 += struct.pack('<iiii', -1, -1, -1, 0)
        ok('classic version 7 units parse', E.parse_units(b'W3do' + struct.pack('<iii', 7, 9, 1) + v7)[0]['id'] == 'sloc')
        skinned = D.unit_record('sloc', 0, 0, 0, 0, skin=True, owner=0)
        ok('skinned units parse', E.parse_units(b'W3do' + struct.pack('<iii', 8, 11, 1) + skinned,
                                               struct.pack('<i', 31))[0]['id'] == 'sloc')

        protected = dict(files, **{'war3map.j': jass(['call FogEnable(true)', 'call FogMaskEnable(true)']).encode()})
        ok('protected campaign test keeps its fog', E.check(packed(protected, kind='trigger_test')) == [],
           E.check(packed(protected, kind='trigger_test')))
        errors = E.check(packed(protected, kind='showcase'))
        ok('showcase must be fully visible', any(e.startswith('inspection_visibility') for e in errors), errors)

        toggles = dict(files, **{'war3map.j': jass(cases['bad']['toggles_only']).encode()})
        ok('ordinary map visibility is unchanged', E.check(packed(toggles, 'Ladder.w3x', kind=None)) == [])
        ok('showcase file name is recognized', bool(E.check(packed(toggles, 'Models_Showcase.w3x', kind=None))))

        full = cases['good']['disabled']
        dead = ['call FogEnable(false)', 'call FogMaskEnable(false)']
        unused = 'function Unused takes nothing returns nothing\n    ' + full[2] + '\nendfunction\n'
        p = packed(dict(files, **{'war3map.j': jass(dead, unused).encode()}))
        ok('unreachable modifier does not count', any(e.startswith('inspection_visibility') for e in E.check(p)))

        lua = 'function main()\n' + '\n'.join(l[5:] if l.startswith('call ') else l for l in full) + '\nend\n'
        fs = dict(files)
        fs.pop('war3map.j')
        fs['war3map.lua'] = lua.encode()
        ok('good Lua visibility', E.check(packed(fs, kind='showcase')) == [], E.check(packed(fs, kind='showcase')))
        fs['war3map.lua'] = b'function main()\nFogEnable(false)\nFogMaskEnable(false)\n-- FogModifierStart(nil)\nend\n'
        ok('bad Lua visibility', any(e.startswith('inspection_visibility') for e in E.check(packed(fs, kind='test'))))

        readme = os.path.join(tmp, 'README.md')
        with open(readme, 'w', encoding='utf8') as f:
            f.write('This map has fog off.\n')
        p = packed(toggles, 'Inspection.w3x', kind=None)
        errors = E.check(p, readmes=[readme])
        ok('documentation claim is checked against the script', any('README.md' in e for e in errors), errors)
        p = packed(good, 'Inspection.w3x', kind=None)
        ok('documentation claim matches full recipe', E.check(p, readmes=[readme]) == [])

        # The generators themselves must emit the complete recipe.
        common = 'function main takes nothing returns nothing\n    call %s()\nendfunction\n'
        tt = function_text('tools/wc3/mission_testmap/gen_trigger_test.py', 'TT_Chat')
        ai = function_text('tools/wc3/ai_observation_test.py', 'AIT_Chat')
        start = function_text('tools/wc3/mission_testmap/gen_trigger_test.py', 'TT_Start')
        for name, fn, entry in (('trigger chat', tt, 'TT_Chat'), ('trigger start', start, 'TT_Start'),
                                ('AI observation chat', ai, 'AIT_Chat')):
            errors = E.visibility_errors(fn + common % entry, files, mandatory=True)
            ok('generated ' + name + ' starts visibility modifier', errors == [], errors)
            old = '\n'.join(l for l in fn.splitlines() if 'FogModifierStart' not in l) + '\n'
            errors = E.visibility_errors(old + common % entry, files)
            ok('previous ' + name + ' is rejected', any('FOG_OF_WAR_VISIBLE' in e for e in errors), errors)
        ok('trigger test removes modifier when protection returns', 'call DestroyFogModifier(gTTReveal)' in tt)
        ok('AI test removes modifier when protection returns', 'call DestroyFogModifier(gAITReveal)' in ai)

        # Deriving from a source without unit data restores the editor file and its start location.
        src = os.path.join(tmp, 'Source.w3x')
        out = os.path.join(tmp, 'Gallery.w3x')
        M.prompt(src, 'Cursor', 'model-alpha')
        source = dict(files)
        source.pop('war3mapUnits.doo')
        source['war3map.j'] = M.script().encode()
        source['_rolled'] = True
        write_mpq(src, source)
        M.prompt(out, 'Cursor', 'model-alpha')
        with contextlib.redirect_stdout(io.StringIO()):
            D.derive(src, out, 'Model Gallery', 'Inspect the displayed models.', '1 player')
        derived, _ = E.load(out)
        units = E.parse_units(derived.get('war3mapUnits.doo'), derived.get('war3map.w3i'))
        ok('derivation restores start location', any(u['id'] == 'sloc' for u in units), units)
        ok('derived showcase passes editor check', E.check(out) == [], E.check(out))

        p = packed(missing)
        cp = subprocess.run([sys.executable, os.path.join(ROOT, 'tools', 'wc3', 'check_editor_files.py'), p],
                            capture_output=True, text=True, timeout=30)
        ok('CLI fails bad map', cp.returncode == 1 and 'FAIL' in cp.stdout, cp.stdout + cp.stderr)
        p = packed(good)
        cp = subprocess.run([sys.executable, os.path.join(ROOT, 'tools', 'wc3', 'check_editor_files.py'), p],
                            capture_output=True, text=True, timeout=30)
        ok('CLI passes good map', cp.returncode == 0, cp.stdout + cp.stderr)

        large = '\n' * 20000 + jass(full)
        t0 = time.time()
        ok('large script with blank lines', E.visibility_errors(large, files, mandatory=True) == [])
        ok('large script analysis is fast', time.time() - t0 < 10)
    finally:
        shutil.rmtree(tmp)
        for k, v in saved.items():
            os.environ.pop(k, None)
            if v is not None:
                os.environ[k] = v
    print('RESULT OK selftest_editor_files (%d checks)' % COUNT)


if __name__ == '__main__':
    main()
