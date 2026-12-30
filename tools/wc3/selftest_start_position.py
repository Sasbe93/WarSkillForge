#!/usr/bin/env python3
"""Self-test for check_start_position with synthetic campaign fixtures. Run from the repository root."""
import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
sys.path[:0] = [os.path.join(ROOT, 'tools', 'wc3'), os.path.join(ROOT, 'tools', 'lib', 'wc3')]
from mpq import write_mpq

CHECK = os.path.join(ROOT, 'tools', 'wc3', 'check_start_position.py')
COUNT = 0
REASON = 'the fleet lands here and the enemy holds the far shore'


def terrain():
    # 65x65 vertices from (-4096,-4096); margins of 4 give playable bounds -3584..3584.
    data = b'W3E!' + struct.pack('<i', 11) + b'L' + struct.pack('<ii', 1, 1) + b'Lgrs'
    data += struct.pack('<i', 0) + struct.pack('<iiff', 65, 65, -4096.0, -4096.0)
    return data + struct.pack('<hhBBB', 8192, 8192, 0, 0, 2) * (65 * 65)


def info():
    data = struct.pack('<iii', 25, 0, 0)
    for text in (b'Fixture', b'Author', b'Description', b''):
        data += text + b'\0'
    data += struct.pack('<8f', -3584, -3584, 3584, -3584, -3584, 3584, 3584, 3584)
    data += struct.pack('<4i', 4, 4, 4, 4) + struct.pack('<ii', 56, 56)
    return data


def write_map(path, x=None, y=None, script=None):
    if script is None:
        script = '// fixture\n'
        if x is not None:
            script += 'function config takes nothing returns nothing\n'
            script += '    call DefineStartLocation(0, %.1f, %.1f)\n' % (x, y)
            script += '    call DefineStartLocation(1, %.1f, %.1f)\n' % (-x, -y)
            script += 'endfunction\n'
    files = {'war3map.w3e': terrain(), 'war3map.w3i': info(), 'war3map.j': script.encode()}
    write_mpq(path, files, prefix=b'', raw=True)
    return path


def save(path, text):
    with open(path, 'w', encoding='utf8') as f:
        f.write(text)


def note(label='top-left', reason=REASON, extra='', game_form='singleplayer :: one human player against the computer'):
    lines = ['# Design Note', 'GAME_FORM: ' + game_form]
    if label is not None:
        lines.append('START_POSITION: %s :: %s' % (label, reason))
    if extra:
        lines.append(extra)
    return '\n'.join(lines) + '\n'


def chapter(folder, name, x, y, text=None):
    os.makedirs(folder, exist_ok=True)
    p = write_map(os.path.join(folder, name + '.w3x'), x, y)
    if text is not False:
        save(os.path.join(folder, 'Design_Note_' + name + '.md'), note() if text is None else text)
    return p


def run(label, args, want, expect=''):
    global COUNT
    p = subprocess.run([sys.executable, CHECK] + args, cwd=ROOT, capture_output=True, text=True)
    out = p.stdout + p.stderr
    assert p.returncode == want and expect in out and 'Traceback' not in out, \
        '%s: exit %d, wanted %d, expected %r\n%s' % (label, p.returncode, want, expect, out)
    COUNT += 1
    print('ok', label)
    return out


def main():
    with open(os.path.join(ROOT, 'tests', 'fixtures', 'start_position', 'cases.json'), encoding='utf8') as f:
        cases = json.load(f)['cases']
    tmp = tempfile.mkdtemp(prefix='start_position_')
    try:
        for k, case in enumerate(cases):
            d = os.path.join(tmp, 'case%d' % k)
            paths = []
            for c in case['chapters']:
                if c.get('note') is False:
                    text = False
                else:
                    text = note(c.get('label', 'top-left'), c.get('reason', REASON), c.get('extra', ''), c.get('game_form', 'singleplayer :: one human player against the computer'))
                paths.append(chapter(d, c['name'], c['x'], c['y'], text))
            run(case['name'], [d], case['exit'], case['expect'])
            run(case['name'] + ' (delivery)', ['--auto', paths[-1]], case['exit'], case['expect'])

        # A declaration in another map's note, a comment or a fence never counts.
        d = os.path.join(tmp, 'foreign')
        p = chapter(d, 'M01', -3000, 3000, note(label=None))
        save(os.path.join(d, 'Design_Note_Other.md'), note('top-left'))
        run('declaration in another note', ['--auto', p], 1, 'start_position_missing')
        save(os.path.join(d, 'Design_Note_M01.md'), '<!--\n' + note('top-left') + '-->\n')
        run('commented declaration', ['--auto', p], 1, 'start_position_missing')
        save(os.path.join(d, 'Design_Note_M01.md'), '```\n' + note('top-left') + '```\n')
        run('fenced declaration', ['--auto', p], 1, 'start_position_missing')

        # Commented-out and string-literal start locations in the script do not count.
        d = os.path.join(tmp, 'script')
        os.makedirs(d)
        script = ('// call DefineStartLocation(0, -3000.0, -3000.0)\n'
                  'function config takes nothing returns nothing\n'
                  '    call DefineStartLocation(0, -3000.0, 3000.0)\nendfunction\n')
        p = write_map(os.path.join(d, 'M01.w3x'), script=script)
        save(os.path.join(d, 'Design_Note_M01.md'), note('top-left'))
        run('commented start location ignored', ['--auto', p], 0, 'top-left')
        script += 'function again takes nothing returns nothing\n'
        script += '    call DefineStartLocation(0, 3000.0, -3000.0)\nendfunction\n'
        write_map(p, script=script)
        run('conflicting start locations', ['--auto', p], 1, 'start_position_unreadable')

        # The measured start belongs to the human player, not necessarily to index 0.
        def script_of(calls):
            return 'function config takes nothing returns nothing' + chr(10) + ''.join(
                '    call ' + c + chr(10) for c in calls) + 'endfunction' + chr(10)

        def human_case(k, label, calls, want, expect, declared='top-left', text=None):
            d = os.path.join(tmp, 'human%d' % k)
            os.makedirs(d)
            p = write_map(os.path.join(d, 'M01.w3x'), script=script_of(calls))
            note_text = note(declared) if text is None else text
            save(os.path.join(d, 'Design_Note_M01.md'), note_text)
            run(label, [d], want, expect)
            run(label + ' (delivery)', ['--auto', p], want, expect)

        nonzero = ['SetPlayerController(Player(0), MAP_CONTROL_COMPUTER)',
                   'SetPlayerStartLocation(Player(0), 0)',
                   'DefineStartLocation(0, 3000.0, -3000.0)',
                   'SetPlayerController(Player(2), MAP_CONTROL_USER)',
                   'SetPlayerStartLocation(Player(2), 2)',
                   'DefineStartLocation(2, -3000.0, 3000.0)']
        human_case(0, 'human player 2 start matches declaration', nonzero, 0, 'top-left')
        human_case(1, 'human player 2 start overrides computer player 0', nonzero, 1,
                   'start_position_mismatch', declared='bottom-right')
        remapped = ['SetPlayerController(Player(0), MAP_CONTROL_USER)',
                    'SetPlayerStartLocation(Player(0), 3)',
                    'DefineStartLocation(0, 3000.0, -3000.0)',
                    'DefineStartLocation(3, -3000.0, 3000.0)']
        human_case(2, 'human player remapped to another start location', remapped, 0, 'top-left')
        human_case(3, 'human player without start definition does not fall back to player 0',
                   nonzero[:-1], 1, 'start_position_unreadable')
        human_case(4, 'human player index is default start location',
                   [c for c in nonzero if not c.startswith('SetPlayerStartLocation(Player(2)')], 0, 'top-left')
        human_case(5, 'conflicting human start mapping', remapped + ['SetPlayerStartLocation(Player(0), 0)'],
                   1, 'start_position_unreadable')
        human_case(6, 'cooperative start uses first human player',
                   nonzero + ['SetPlayerController(Player(3), MAP_CONTROL_USER)',
                              'SetPlayerStartLocation(Player(3), 3)',
                              'DefineStartLocation(3, 3000.0, 3000.0)'], 0, 'top-left')
        human_case(7, 'human player declared through available slot',
                   ['SetPlayerSlotAvailable(Player(1), MAP_CONTROL_USER)',
                    'DefineStartLocation(1, -3000.0, 3000.0)'], 0, 'top-left')

        for j, form in enumerate(['melee', 'competitive', 'melee :: two players on mirrored starts',
                                  'Competitive :: two human players']):
            human_case(20 + j, 'exact game form exempt: ' + form, nonzero, 0, 'out of scope',
                       text=note(label=None, game_form=form))
        for j, form in enumerate(['singleplayer :: not a melee map',
                                  'coop :: players cooperate against competitive enemies',
                                  'singleplayer non-competitive',
                                  'melee-like :: story mission',
                                  'hybrid :: melee and coop phases',
                                  'not competitive']):
            human_case(30 + j, 'non-exact game form remains checked: ' + form, nonzero, 1,
                       'start_position_missing', text=note(label=None, game_form=form))
        human_case(40, 'conflicting duplicate game forms remain checked', nonzero, 1,
                   'start_position_missing',
                   text=note(label=None, game_form='melee', extra='GAME_FORM: singleplayer :: story mission'))

        # Test maps are out of scope; a stand-alone mission still declares its start.
        d = os.path.join(tmp, 'scope')
        os.makedirs(d)
        p = write_map(os.path.join(d, 'M01_ChapterTest_MainRun.w3x'), -3000, -3000)
        run('test map out of scope', ['--auto', p], 0, 'out of scope')
        p = chapter(os.path.join(tmp, 'solo'), 'Solo', 3000, 0, note('middle-right'))
        run('stand-alone mission', ['--auto', p], 0, 'middle-right')

        with open(os.path.join(ROOT, 'tools', 'wc3', 'run_all_checks.sh'), encoding='utf8') as f:
            runner = f.read()
        assert 'run_step check_start_position python3 "$T/check_start_position.py" --auto "$M"' in runner
        print('ok delivery runner wiring')
    finally:
        shutil.rmtree(tmp)
    print('RESULT OK: %d command checks passed' % COUNT)


if __name__ == '__main__':
    main()
