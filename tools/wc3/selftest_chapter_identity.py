#!/usr/bin/env python3
"""Self-test for check_chapter_identity with synthetic campaign fixtures. Run from the repository root."""
import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
sys.path[:0] = [os.path.join(ROOT, 'tools', 'wc3'), os.path.join(ROOT, 'tools', 'lib', 'wc3')]
import check_chapter_identity as C
from mpq import write_mpq

CHECK = os.path.join(ROOT, 'tools', 'wc3', 'check_chapter_identity.py')
COUNT = 0


def note(remove=None, placeholder=None, extra='', number=None):
    values = {
        'VISUAL_TILESET': 'Lordaeron Summer',
        'VISUAL_GROUND': 'green grass crossed by brown dirt roads',
        'VISUAL_DOODADS': 'oak trees, fences and a village well',
        'VISUAL_LIGHT': 'morning daylight',
        'VISUAL_WEATHER': 'none',
        'VISUAL_CHANGES': 'the open valley replaces the narrow snowy pass',
    }
    lines = ['## Visual identity']
    for k, v in values.items():
        if k != remove:
            lines.append('%s: %s' % (k, '<describe this>' if k == placeholder else v))
    if number is not None:
        lines.append('CAMPAIGN_CHAPTER: %d' % number)
    if extra:
        lines.append(extra)
    return '\n'.join(lines) + '\n'


def write_map(path, ground=0, doodads=0, next_map=None, no_doodads=False, version=8, skin=False):
    terrain = b'W3E!' + struct.pack('<i', 11) + b'L' + struct.pack('<ii', 1, 3) + b'LgrsLdroNsnw'
    terrain += struct.pack('<i', 0) + struct.pack('<iiff', 10, 10, 0.0, 0.0)
    for i in range(100):
        terrain += struct.pack('<hhBBB', 8192, 8192, 1 if i < ground else 0, 0, 2)
    doo = b'W3do' + struct.pack('<iii', version, 11 if version >= 8 else 9, 100)
    for i in range(100):
        ident = b'Nted' if i < doodads else b'LTlt'
        doo += ident + struct.pack('<i7f', 0, 64, 64, 0, 0, 1, 1, 1)
        if skin:
            doo += ident
        if version >= 13:
            doo += struct.pack('<i', 0)
        doo += bytes([2, 100])
        if version >= 8:
            doo += struct.pack('<ii', -1, 0)
        if version >= 13:
            doo += struct.pack('<i', -1)
        doo += struct.pack('<i', i)
        if version >= 13:
            doo += struct.pack('<ffi', 0, 0, 0)
    doo += struct.pack('<ii', 0, 0)
    script = ('call SetNextLevelBJ("%s.w3x")\n' % next_map) if next_map else '// fixture\n'
    files = {'war3map.w3e': terrain, 'war3map.j': script.encode()}
    if not no_doodads:
        files['war3map.doo'] = doo
    write_mpq(path, files, prefix=b'', raw=True)
    return path


def save(path, text):
    with open(path, 'w', encoding='utf8') as f:
        f.write(text)


def run(label, args, want, expect='', env=None):
    global COUNT
    e = dict(os.environ)
    e.pop('WC3_IDENTITY_NOTE', None)
    e.pop('WC3_IDENTITY_MAP', None)
    if env:
        e.update(env)
    p = subprocess.run([sys.executable, CHECK] + args, cwd=ROOT, capture_output=True, text=True, env=e)
    out = p.stdout + p.stderr
    assert p.returncode == want and expect in out and 'Traceback' not in out, \
        '%s: exit %d, wanted %d, expected %r\n%s' % (label, p.returncode, want, expect, out)
    COUNT += 1
    print('ok', label)
    return out


def chapter(folder, name, ground=0, doodads=0, text=None, **kw):
    os.makedirs(folder, exist_ok=True)
    p = write_map(os.path.join(folder, name + '.w3x'), ground, doodads, **kw)
    save(os.path.join(folder, 'Design_Note_' + name + '.md'), note() if text is None else text)
    return p


def main():
    with open(os.path.join(ROOT, 'tests', 'fixtures', 'chapter_identity', 'cases.json'), encoding='utf8') as f:
        cases = json.load(f)['cases']
    tmp = tempfile.mkdtemp(prefix='chapter_identity_')
    try:
        for k, case in enumerate(cases):
            d = os.path.join(tmp, 'case%d' % k)
            os.makedirs(d)
            paths = []
            for c in case['chapters']:
                p = chapter(d, c['name'], c['ground'], c['doodads'],
                            text=note(c.get('remove'), c.get('placeholder'), c.get('extra', '')),
                            no_doodads=c.get('no_doodads', False))
                if c.get('note') is False:
                    os.remove(os.path.join(d, 'Design_Note_' + c['name'] + '.md'))
                paths.append(p)
            run(case['name'], [d], case['exit'], case['expect'])
            run(case['name'] + ' (delivery)', ['--auto', paths[-1]], case['exit'], case['expect'])

        a, b = os.path.join(tmp, 'case0', 'M01.w3x'), os.path.join(tmp, 'case0', 'M02.w3x')
        run('explicit play order', [a, b], 0, 'ground 0.600, doodads 0.500')

        # Numeric order: M2 and M10; test maps next to them are not chapters.
        d = os.path.join(tmp, 'numeric')
        first = chapter(d, 'M1', 0, 0)
        chapter(d, 'M2', 50, 50)
        # M3 returns to the base palette; alphabetical sorting would put M10 before M2.
        chapter(d, 'M10', 100, 100)
        write_map(os.path.join(d, 'M1_ChapterTest_MainRun.w3x'))
        out = run('numeric order and excluded test map', [d], 0, 'M1.w3x -> M2.w3x')
        assert 'M2.w3x -> M10.w3x' in out, out
        run('test map delivery', ['--auto', os.path.join(d, 'M1_ChapterTest_MainRun.w3x')], 0, 'test map')

        d = os.path.join(tmp, 'single')
        solo = write_map(os.path.join(tmp, 'single.w3x'))
        run('stand-alone map', ['--auto', solo], 0, 'stand-alone')

        # Unnumbered maps linked by their scripts, opposite to alphabetical order.
        os.makedirs(d)
        chapter(d, 'Start', 0, 0, next_map='Marsh')
        marsh = chapter(d, 'Marsh', 50, 50)
        run('script order', ['--auto', marsh], 0, 'Start.w3x -> Marsh.w3x')
        write_map(marsh)
        save(os.path.join(d, 'Start.txt'), '')
        write_map(os.path.join(d, 'Start.w3x'))
        write_map(marsh, 0, 0)
        save(os.path.join(d, 'Design_Note_Marsh.md'), note(number=2))
        save(os.path.join(d, 'Design_Note_Start.md'), note(number=1))
        run('declared order detects repeated chapter', ['--auto', marsh], 1, 'chapters_too_similar')

        # Chapters in separate folders.
        chapter(os.path.join(tmp, 'separate', 'one'), 'Alpha', 0, 0, text=note(number=1))
        two = chapter(os.path.join(tmp, 'separate', 'two'), 'Beta', 0, 0,
                      text=note(number=2, extra='PREVIOUS_CHAPTER: ../one/Alpha.w3x'))
        run('previous chapter in another folder', ['--auto', two], 1, 'chapters_too_similar')
        write_map(two, 70, 70)
        run('distinct previous chapter in another folder', ['--auto', two], 0, 'Alpha.w3x -> Beta.w3x')

        # Shared design note with one section per chapter.
        d = os.path.join(tmp, 'shared')
        os.makedirs(d)
        x = write_map(os.path.join(d, 'M1.w3x'))
        y = write_map(os.path.join(d, 'M2.w3x'), 50, 50, version=8, skin=True)
        shared = os.path.join(d, 'Design_Note.md')
        s1 = note().replace('## Visual identity', '## Visual identity: M1')
        s2 = note().replace('## Visual identity', '## Visual identity: M2')
        save(shared, s1 + '\n' + s2)
        run('shared note and skinned doodads', [d], 0)
        save(shared, s1)
        run('shared note missing one chapter', [d], 1, 'identity_missing: M2.w3x')
        save(shared, '<!--\n' + s1 + '\n' + s2 + '\n-->\n')
        run('commented declaration does not count', [d], 1, 'identity_missing')

        # Reforged v13 doodads and classic v7 doodads give the same distribution.
        for version, skin in ((13, True), (7, False)):
            p = write_map(os.path.join(tmp, 'format%d.w3x' % version), 30, 40, version=version, skin=skin)
            data = C.load_chapter(C.read_bytes(p))
            assert data['g']['Ldro'] == 30 and data['d']['Nted'] == 40, (version, data)
        print('ok newer and classic doodad formats')

        # Delivery with an external design note.
        external = os.path.join(tmp, 'external.md')
        save(external, s2)
        save(shared, s1 + '\n' + s2)
        save(os.path.join(d, 'Design_Note_M2.md'), '')
        run('empty dedicated note', ['--auto', y], 1, 'identity_missing: M2.w3x')
        run('explicit external note', ['--auto', y], 0,
            env={'WC3_IDENTITY_NOTE': external, 'WC3_IDENTITY_MAP': y})
        os.remove(os.path.join(d, 'Design_Note_M2.md'))

        # Packed campaign: button order is authoritative.
        def campaign(path, entries):
            w3f = struct.pack('<iii', 1, 0, 0) + b'synthetic campaign\0'
            w3f += struct.pack('<i', len(entries))
            files = {}
            for name, p in entries:
                mp = 'Maps\\' + name + '.w3x'
                w3f += struct.pack('<i', 1) + b'Chapter\0Title\0' + mp.encode() + b'\0'
                files[mp] = C.read_bytes(p)
            files['war3campaign.w3f'] = w3f
            write_mpq(path, files, prefix=b'', raw=True)

        cp = os.path.join(d, 'Campaign.w3n')
        campaign(cp, [('M1', x), ('M2', y)])
        run('packed campaign', [cp], 0, 'M1.w3x -> M2.w3x')
        packed_bad = write_map(os.path.join(tmp, 'packed_bad.w3x'))
        campaign(cp, [('M1', x), ('M2', packed_bad)])
        run('packed campaign repeats a chapter', ['--auto', y], 1, 'chapters_too_similar')

        empty = os.path.join(tmp, 'empty')
        os.makedirs(empty)
        run('empty campaign folder', [empty], 1, 'no campaign maps found')

        with open(os.path.join(ROOT, 'tools', 'wc3', 'run_all_checks.sh'), encoding='utf8') as f:
            runner = f.read()
        assert 'run_step check_chapter_identity python3 "$T/check_chapter_identity.py" --auto "$M"' in runner
        print('ok delivery runner wiring')
    finally:
        shutil.rmtree(tmp)
    print('RESULT OK: %d command checks passed' % COUNT)


if __name__ == '__main__':
    main()
