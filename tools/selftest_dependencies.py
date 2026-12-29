#!/usr/bin/env python3
"""Selftest for dependency documentation, recorded installation timing and selective fetching. No network or installs."""
import contextlib
import io
import json
import os
import sys
import tempfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
sys.path[:0] = [os.path.join(ROOT, 'tools'), os.path.join(ROOT, 'tools', 'wc3')]
import check_dependencies as C
import fetch_external as F

Q = chr(96)
count = 0


def need(cond, msg):
    global count
    count += 1
    if not cond:
        raise AssertionError(msg)


def changed(base, path, fn):
    out = dict(base)
    out[path] = fn(out.get(path, ''))
    return out


def bad(base, files, fragment, label):
    errors = C.check_files(files)
    need(any(fragment in e for e in errors), f'{label}: expected error containing {fragment!r}, got {errors}')


def edit_row(text, ident, col, value):
    lines = text.splitlines(keepends=True)
    in_table = False
    for i, line in enumerate(lines):
        if '<!-- dependency-inventory:start -->' in line:
            in_table = True
        elif '<!-- dependency-inventory:end -->' in line:
            in_table = False
        if in_table and line.startswith('| ' + Q + ident + Q + ' |'):
            if col is None:
                lines[i] = ''
            else:
                c = C.cells(line)
                c[col] = value
                lines[i] = '| ' + ' | '.join(c) + ' |\n'
            return ''.join(lines)
    raise AssertionError('row not found: ' + ident)


def quiet(fn, *a, **kw):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
        try:
            result = fn(*a, **kw)
        except SystemExit as e:
            result = e.code
    return result, buf.getvalue()


def main():
    base = C.load()
    errors = C.check_files(base)
    need(not errors, 'repository check failed: ' + '; '.join(errors))

    # The previous documentation had no complete inventory: it must fail.
    bad(base, changed(base, 'DEPENDENCIES.md', lambda t: t.split('## Installation sizes and requirements')[0]),
        'no dependency inventory', 'old documentation')
    bad(base, changed(base, 'DEPENDENCIES.md', lambda t: edit_row(t, 'blender', None, None)),
        'missing blender', 'removed dependency')
    bad(base, changed(base, 'DEPENDENCIES.md', lambda t: edit_row(t, 'blender', 3, '')),
        'missing Purpose', 'missing purpose')
    bad(base, changed(base, 'DEPENDENCIES.md', lambda t: edit_row(t, 'blender', 4, '')),
        'invalid Download size', 'missing download size')
    bad(base, changed(base, 'DEPENDENCIES.md', lambda t: edit_row(t, 'blender', 5, 'large')),
        'invalid Installed size', 'vague installed size')
    bad(base, changed(base, 'DEPENDENCIES.md', lambda t: edit_row(t, 'blender', 5, 'Varies (unknown)')),
        'invalid Installed size', 'fixed-size tool marked variable')
    bad(base, changed(base, 'DEPENDENCIES.md', lambda t: edit_row(t, 'blender', 2, 'maybe')),
        'Necessity must be', 'invalid necessity')
    bad(base, changed(base, 'DEPENDENCIES.md', lambda t: edit_row(t, 'pjass', 2, 'Optional')),
        'delivery needs this dependency', 'required tool marked optional')
    bad(base, changed(base, 'DEPENDENCIES.md',
                      lambda t: t.replace('<!-- dependency-inventory:end -->',
                                          '| ' + Q + 'blender' + Q + ' | Blender | Optional | View | ~1 MB | ~1 MB |\n<!-- dependency-inventory:end -->')),
        'duplicate ID', 'duplicate')
    bad(base, changed(base, 'DEPENDENCIES.md', lambda t: t.replace('### Sources and installation', '### Elsewhere')),
        'missing source', 'missing sources')

    additions = [
        ('tools/new_tool.py', 'import entirely_new_package\n', 'entirely_new_package'),
        ('tools/new_tool.py', 'from entirely_new_package import thing\n', 'entirely_new_package'),
        ('tools/new_tool.py', "import importlib\nimportlib.import_module('entirely_new_package')\n", 'entirely_new_package'),
        ('tools/new_tool.py', "import shutil\nshutil.which('new-command')\n", 'new-command'),
        ('tools/new_tool.py', "import subprocess\nsubprocess.run(['new-command', '-x'])\n", 'new-command'),
        ('tools/new_tool.py', "import os\nos.path.join('root', 'EXT', 'NEWDATA')\n".replace('EXT', 'ext' + 'ernal').replace('NEWDATA', 'new-' + 'data'), 'new-data'),
        ('tools/new_tool.py', "p = 'EXT/NEWDATA/file'\n".replace('EXT', 'ext' + 'ernal').replace('NEWDATA', 'new-' + 'data'), 'new-data'),
        ('requirements.txt', None, 'new-requirement'),
        ('tools/new/package.json', '{"dependencies": {"new-node-package": "1.0.0"}}', 'new-node-package'),
        ('tools/new/tool.js', "const x = require('new-node-package');\n", 'new-node-package'),
    ]
    for path, text, fragment in additions:
        if text is None:
            files = changed(base, path, lambda t: t + '\nnew-requirement>=1\n')
        else:
            files = changed(base, path, lambda t: text)
        bad(base, files, fragment, 'new dependency ' + fragment)

    good = changed(base, 'tools/new_tool.py', lambda t: 'import json\nimport numpy\nimport subprocess\nsubprocess.run(["git", "--version"])\n')
    need(not C.check_files(good), 'documented dependencies and standard library should pass')

    for path in ('START_PROMPT.md', 'docs/install-options.md'):
        bad(base, changed(base, path, lambda t: t.replace('(b) install each dependency only when first needed', '')),
            'missing dependency setup instruction', 'setup question removed from ' + path)
    bad(base, changed(base, 'START_PROMPT.md', lambda t: t + '\n4. Install ALL dependencies now.\n'),
        'unconditional instruction', 'unconditional install')
    bad(base, changed(base, '.github/workflows/pr-gate.yml',
                      lambda t: t.replace('python3 tools/selftest_dependencies.py', '# removed')),
        'does not run', 'CI wiring removed')

    with tempfile.TemporaryDirectory() as td:
        root = os.path.abspath(td)
        # The plan reads the dependency inventory, so the isolated checkout needs one.
        with open(os.path.join(root, 'DEPENDENCIES.md'), 'w', encoding='utf8') as f:
            f.write(base['DEPENDENCIES.md'])
        path = C.settings_path(root)
        old_root, old_argv = F.ROOT, sys.argv
        calls = []
        originals = {n: getattr(F, n) for n in ('fetch_stock_data', 'fetch_jass_headers', 'fetch_pjass', 'fetch_kokoro')}

        def run_fetch(*args):
            F.ROOT = root
            sys.argv = ['fetch_external.py', '--external-dir', os.path.join(root, 'external'), '--kokoro-dir', os.path.join(root, 'kokoro')] + list(args)
            calls.clear()
            return quiet(F.main)

        try:
            for name, ident in (('fetch_stock_data', 'stock'), ('fetch_jass_headers', 'jass'),
                                ('fetch_pjass', 'pjass'), ('fetch_kokoro', 'kokoro')):
                setattr(F, name, lambda *a, _i=ident: calls.append(_i))

            rc, _ = quiet(C.main, ['--plan', 'blender'], root)
            need(rc == 0 and not os.path.exists(path), '--plan must be read-only')
            rc, text = quiet(C.main, ['--plan', 'blender'], root)
            need('No valid timing recorded' in text and 'Download:' in text, '--plan must report missing timing and sizes')

            # Manual use in a checkout without setup settings keeps the previous behaviour.
            rc, _ = run_fetch()
            need(rc == 0 and calls == ['stock', 'jass', 'pjass', 'kokoro'], 'manual fetch without settings')

            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, 'w', encoding='utf8') as f:
                json.dump({'mode': 'specific', 'tts': True, 'focus': 'all'}, f)
            rc, _ = run_fetch('--only', 'jass')
            need(rc == 1 and not calls, 'existing settings without timing must stop before fetching')

            C.record(root, 'on-demand')
            with open(path, encoding='utf8') as f:
                saved = json.load(f)
            need(saved == {'mode': 'specific', 'tts': True, 'focus': 'all', 'external_dependencies': 'on-demand'},
                 'recording must preserve other settings')
            rc, _ = run_fetch()
            need(rc == 1 and not calls, 'on-demand must refuse a bulk fetch')
            rc, _ = run_fetch('--only', 'jass')
            need(rc == 0 and calls == ['jass'], 'on-demand must fetch only the selected item')
            rc, _ = run_fetch('--only', 'stock,pjass')
            need(rc == 0 and calls == ['stock', 'pjass'], 'multiple selected items')
            rc, _ = run_fetch('--only', 'unknown')
            need(rc == 1 and not calls, 'unknown item must not fetch anything')
            rc, text = quiet(C.main, ['--plan', 'jass'], root)
            need(rc == 0 and 'Recorded timing: on-demand' in text, '--plan must show recorded timing')

            C.record(root, 'all')
            rc, _ = run_fetch()
            need(rc == 0 and calls == ['stock', 'jass', 'pjass', 'kokoro'], 'all timing permits full fetch')
            rc, _ = run_fetch('--no-voice', '--skip-pjass')
            need(rc == 0 and calls == ['stock', 'jass'], 'existing exclusion flags')

            with open(path, encoding='utf8') as f:
                saved = json.load(f)
            saved['tts'] = False
            with open(path, 'w', encoding='utf8') as f:
                json.dump(saved, f)
            rc, _ = run_fetch()
            need(rc == 0 and calls == ['stock', 'jass', 'pjass'], 'disabled TTS must skip Kokoro')
            rc, _ = run_fetch('--only', 'kokoro')
            need(rc == 1 and not calls, 'explicit Kokoro fetch must respect disabled TTS')

            saved['external_dependencies'] = 'invalid'
            with open(path, 'w', encoding='utf8') as f:
                json.dump(saved, f)
            rc, _ = run_fetch('--only', 'jass')
            need(rc == 1 and not calls, 'invalid timing must stop fetching')

            with open(path, 'w', encoding='utf8') as f:
                f.write('{broken')
            rc, _ = quiet(C.main, ['--record', 'all'], root)
            with open(path, encoding='utf8') as f:
                content = f.read()
            need(rc == 1 and content == '{broken', 'recording must not overwrite broken settings')
            rc, _ = run_fetch('--only', 'jass')
            need(rc == 1 and not calls, 'broken settings must stop fetching')
        finally:
            F.ROOT, sys.argv = old_root, old_argv
            for n, fn in originals.items():
                setattr(F, n, fn)

    print(f'SELFTEST PASS ({count} checks)')
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except AssertionError as e:
        print('FAIL', e)
        sys.exit(1)
