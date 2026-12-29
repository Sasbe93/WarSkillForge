#!/usr/bin/env python3
"""Self-test for dynamic map authors and derived showcase maps (#136). Run from the repository root."""
import contextlib, glob, io, json, os, re, shutil, struct, subprocess, sys, tempfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
sys.path[:0] = [os.path.join(ROOT, 'tools', 'wc3'), os.path.join(ROOT, 'tools', 'lib'), os.path.join(ROOT, 'tools', 'lib', 'wc3')]
import forge_provenance as P
import map_author as A
import check_map_author as C
import derive_showcase as D
from mpq import write_mpq
from selftest_doodads_present import terrain

COUNT = 0


def ok(name, cond, detail=''):
    global COUNT
    COUNT += 1
    if not cond:
        raise AssertionError('%s: %s' % (name, detail))
    print('ok', name)


def script():
    return """function CreateAllUnits takes nothing returns nothing
endfunction
function main takes nothing returns nothing
    call CreateUnit(Player(0), 'hfoo', 0.0, 0.0, 270.0)
    call CreateUnit(Player(0), 'hrif', 128.0, 0.0, 270.0)
endfunction
function InitCustomPlayerSlots takes nothing returns nothing
    call SetPlayerStartLocation(Player(0), 0)
    call SetPlayerController(Player(0), MAP_CONTROL_USER)
endfunction
function config takes nothing returns nothing
    call SetMapName("Unit Test")
    call SetMapDescription("Automatic unit test")
    call SetPlayers(1)
    call SetTeams(1)
    call SetGamePlacement(MAP_PLACEMENT_USE_MAP_SETTINGS)
    call DefineStartLocation(0, 0.0, 0.0)
    call InitCustomPlayerSlots()
    call SetPlayerSlotAvailable(Player(0), MAP_CONTROL_USER)
endfunction
"""


def source_files(author):
    s = lambda t: t.encode('utf8') + b'\0'
    w = struct.pack('<iii', 25, 1, 6059) + s('Unit Test') + s(author) + s('Automatic unit test') + s('2')
    m = 6
    w += struct.pack('<8f', -1280, -1280, 1280, 1280, -1280, 1280, 1280, -1280)
    w += struct.pack('<4i', m, m, m, m) + struct.pack('<ii', 20, 20)
    w += struct.pack('<i', 0x2000 | 0x0040) + b'A'
    t = open(os.path.join(ROOT, 'tools', 'wc3', 'race_testmap', 'gen_testmap.py'), encoding='utf8').read()
    sloc = bytes.fromhex(re.search(r"SLOC=bytes.fromhex\('([0-9a-f]+)'", t).group(1))
    return {
        'war3map.w3i': w,
        'war3map.w3e': terrain(),
        'war3map.doo': b'W3do' + struct.pack('<iii', 8, 11, 0) + struct.pack('<ii', 0, 0),
        'war3mapUnits.doo': b'W3do' + struct.pack('<iii', 8, 11, 1) + sloc,
        'war3map.j': script().encode(),
        'war3map.wpm': b'MP3W' + struct.pack('<iii', 0, 128, 128) + bytes(128 * 128),
        '_rolled': True,
    }


def prompt(path, agent, model, text='Build an inspection map'):
    P.add_prompt([path], text, agent=agent, agent_version='1', model=model)


def load(path):
    raw = open(path, 'rb').read()
    o = raw.find(b'MPQ\x1a')
    return P.read_wc3_files(raw), raw[:o]


def hardcoded_line(line):
    marker = "6059)"
    if marker not in line:
        return False
    parts = line.split("+")
    for i, part in enumerate(parts):
        if marker in part and i + 2 < len(parts):
            field = parts[i + 2].strip()
            if len(field) > 3 and field[0] in "sS" and field[1] == "(" and field[2] in ("'", '"'):
                return True
    return False


def main():
    tmp = tempfile.mkdtemp(prefix='map_author_selftest_')
    saved = {k: os.environ.pop(k, None) for k in ('VIBEFORGE_AGENT', 'VIBEFORGE_MODEL', 'VIBEFORGE_PROVENANCE')}
    try:
        src = os.path.join(tmp, 'Source.w3x')
        out = os.path.join(tmp, 'Gallery.w3x')
        prompt(src, 'Cursor', 'model-alpha')
        author = A.author_for(src)
        ok('author comes from the logged prompt', author == 'Cursor (model-alpha)', author)
        f = source_files(author)
        prefix = b'HM3W' + struct.pack('<i', 0) + b'Unit Test\0' + struct.pack('<ii', 0x2040, 1)
        prefix += bytes(512 - len(prefix))
        write_mpq(src, f, prefix=prefix)
        src_bytes = open(src, 'rb').read()
        ok('known-good source author', C.check(src) == [], C.check(src))

        dest = os.path.join(tmp, 'NoPrompt.w3x')
        try:
            D.derive(src, dest, 'Model Gallery', 'Inspect the displayed models.', '1 player')
            refused = False
        except ValueError:
            refused = True
        ok('derivation refuses to build before its own prompt is logged', refused and not os.path.exists(dest))

        prompt(out, 'Claude Code', 'model-beta')
        errors = D.derive(src, out, 'Model Gallery', 'Inspect the displayed models.', '1 player')
        ok('known-good derived showcase', errors == [], errors)
        ok('source map unchanged', open(src, 'rb').read() == src_bytes)
        good, good_prefix = load(out)
        h = A.headers(good)
        ok('all four derived headers rewritten', h == dict(name='Model Gallery', author='Claude Code (model-beta)',
           description='Inspect the displayed models.', players='1 player'), h)
        placed = C.parse_units(good['war3mapUnits.doo'])['units']
        ok('source script models are preplaced', {'hfoo', 'hrif'} <= {u['id'] for u in placed}, placed)
        ok('source without doodads receives doodads', C.CD.parse_doo(good['war3map.doo'])['regular'] > 0)

        pjass = os.environ.get('PJASS') or os.path.join(ROOT, 'external', 'pjass', 'pjass')
        hdr = os.environ.get('JASS_HEADERS') or os.path.join(ROOT, 'external', 'jass')
        if os.path.isfile(pjass) and os.path.isfile(os.path.join(hdr, 'common.j')):
            jp = os.path.join(tmp, 'gallery.j')
            open(jp, 'wb').write(good['war3map.j'])
            p = subprocess.run([pjass, os.path.join(hdr, 'common.j'), os.path.join(hdr, 'Blizzard.j'), jp],
                               capture_output=True, text=True)
            ok('generated showcase script compiles', p.returncode == 0, p.stdout + p.stderr)
        else:
            print('INFO pjass not available: compilation of the generated showcase script was not run')

        def bad(name, code, mutate=None, header_fog=False):
            files = dict(good)
            pre = good_prefix
            if mutate:
                mutate(files)
            if header_fog:
                e = pre.index(b'\0', 8)
                fl = struct.unpack_from('<i', pre, e + 1)[0]
                pre = A.hm3w(pre, flags=fl | 0x2000)
            # Use a separate checked copy with the same provenance; copy the ledger too.
            path = os.path.join(tmp, 'mutated.w3x')
            write_mpq(path, files, prefix=pre, raw=True)
            shutil.copyfile(P.ledger_path(out), P.ledger_path(path))
            errs = C.check(path, source=src)
            ok('known-bad: ' + name, any(code in e for e in errs), errs)

        def header(k, v):
            return lambda f: A.set_headers(f, {k: v})

        bad('derived map with source author', 'author_mismatch', header('author', author))
        bad('derived map with source name', 'derived_header_inherited: name', header('name', 'Unit Test'))
        bad('derived map with source description', 'derived_header_inherited: description', header('description', 'Automatic unit test'))
        bad('derived map with source players', 'derived_header_inherited: players', header('players', '2'))
        bad('no provenance', 'author_no_provenance', lambda f: f.pop(P.WC3_MAP_PATH))

        def inherited_record(f):
            srcf, _ = load(src)
            f[P.WC3_MAP_PATH] = srcf[P.WC3_MAP_PATH]
            A.set_headers(f, {'author': author})
        # Check inherited provenance without the target ledger, as when a map is copied.
        files = dict(good)
        inherited_record(files)
        copied = os.path.join(tmp, 'copied.w3x')
        write_mpq(copied, files, prefix=good_prefix, raw=True)
        errs = C.check(copied)
        ok('known-bad: copied source provenance and author', any('derived_author_inherited' in e for e in errs), errs)

        bad('zero doodads', 'showcase_no_doodads',
            lambda f: f.__setitem__('war3map.doo', b'W3do' + struct.pack('<iii', 8, 11, 0) + struct.pack('<ii', 0, 0)))
        srcf, _ = load(src)
        bad('script-only models', 'showcase_no_units', lambda f: f.__setitem__('war3mapUnits.doo', srcf['war3mapUnits.doo']))

        def remove_one(f):
            recs = [u for u in C.parse_units(f['war3mapUnits.doo'])['units'] if u['id'] != 'hrif']
            f['war3mapUnits.doo'] = f['war3mapUnits.doo'][:12] + struct.pack('<i', len(recs)) + b''.join(u['record'] for u in recs)
        bad('one model only in the showcase specification', 'showcase_script_only: model hrif', remove_one)

        def drop(pattern):
            def mut(f):
                j = f['war3map.j'].decode()
                k = re.sub(r'(?m)^.*' + pattern + r'.*\n', '', j)
                assert k != j, pattern
                f['war3map.j'] = k.encode()
            return mut

        bad('missing day/night models', 'showcase_daynight', drop(r'call SetDayNightModels'))
        bad('missing noon', 'showcase_time', drop(r'call SetTimeOfDay'))
        bad('missing fog disable', 'showcase_fog: ', drop(r'call FogEnable\('))
        bad('missing fog mask disable', 'showcase_mask:', drop(r'call FogMaskEnable\('))
        bad('missing fog modifier', 'showcase_fog_modifier', drop(r'call FogModifierStart\('))
        bad('fog modifier too small', 'showcase_fog_modifier',
            lambda f: f.__setitem__('war3map.j', f['war3map.j'].replace(
                b'Rect(-1280.0, -1280.0, 1280.0, 1280.0)', b'Rect(-100.0, -100.0, 100.0, 100.0)')))
        bad('terrain fog flag', 'showcase_terrain_fog',
            lambda f: A.set_flags(f, A.parse_w3i(f['war3map.w3i'])['flags'] | 0x2000))
        bad('terrain fog flag in archive header', 'showcase_terrain_fog', header_fog=True)

        def early(f):
            j = f['war3map.j'].decode()
            assert '    call InitBlizzard()\n' in j
            f['war3map.j'] = j.replace('    call InitBlizzard()\n',
                                       '    call InitBlizzard()\n    call SuspendTimeOfDay(true)\n').encode()
        bad('time frozen before start', 'showcase_freeze_before_start', early)

        def commented(f):
            j = f['war3map.j'].decode()
            f['war3map.j'] = j.replace('call FogEnable(false)', '// call FogEnable(false)').encode()
        bad('commented-out visibility setting', 'showcase_fog: ', commented)

        os.environ['VIBEFORGE_AGENT'] = 'Codex'
        os.environ['VIBEFORGE_MODEL'] = 'model-gamma'
        ok('current environment differs from recorded author', any('author_env_mismatch' in e for e in C.check(out)))
        try:
            A.author_for(out)
            conflict = False
        except ValueError:
            conflict = True
        ok('generation refuses conflicting environment and prompt', conflict)
        env_only = os.path.join(tmp, 'EnvOnly.w3x')
        ok('environment supplies author', A.author_for(env_only) == 'Codex (model-gamma)')
        os.environ.pop('VIBEFORGE_AGENT')
        os.environ.pop('VIBEFORGE_MODEL')

        with contextlib.redirect_stdout(io.StringIO()) as buf:
            unknown = A.author_for(env_only)
        ok('missing provenance is unknown and warns', unknown == 'unknown' and 'WARN' in buf.getvalue())

        prompt(out, 'Cursor', 'model-delta', 'Change the gallery')
        ok('new prompt after build requires rebuild', any('author_' in e for e in C.check(out)), C.check(out))

        campaign = dict(good)
        A.set_flags(campaign, A.parse_w3i(good['war3map.w3i'])['flags'] | 0x2000)
        campaign.pop(A.DERIVED)
        import check_showcase_control as SC
        campaign['war3map.j'] = campaign['war3map.j'].replace(('// ' + SC.CONTRACT).encode(), b'')
        cp = os.path.join(tmp, 'Campaign.w3x')
        # Restore matching provenance by checking the author separately from campaign lighting.
        prompt(cp, 'Claude Code', 'model-beta')
        write_mpq(cp, dict(campaign, _rolled=True), prefix=good_prefix, raw=False)
        ok('campaign terrain fog is not rejected by the author check', C.check(cp) == [], C.check(cp))

        hardcoded = []
        for pth in glob.glob(os.path.join(ROOT, 'tools', '**', '*.py'), recursive=True):
            text = open(pth, encoding='utf8', errors='replace').read()
            for n, line in enumerate(text.splitlines(), 1):
                if hardcoded_line(line):
                    hardcoded.append('%s:%d' % (os.path.relpath(pth, ROOT), n))
        header = "w=struct.pack('<iii',25,1," + "6059)+s('TRIGSTR_001')+"
        old = header + "s('Grok Bot')+s('TRIGSTR_002')+s('2')"
        dynamic = header + "s(_MA.author_for(out))+s('TRIGSTR_002')+s('2')"
        ok('hardcoded-author scan detects the former fixed author', hardcoded_line(old))
        ok('hardcoded-author scan accepts a dynamic author', not hardcoded_line(dynamic))
        ok('no builder writes a hardcoded author', not hardcoded, hardcoded)
    finally:
        shutil.rmtree(tmp)
        for k, v in saved.items():
            os.environ.pop(k, None)
            if v is not None:
                os.environ[k] = v
    print('RESULT OK selftest_map_author (%d checks)' % COUNT)


if __name__ == '__main__':
    main()
