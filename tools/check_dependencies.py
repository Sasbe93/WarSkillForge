#!/usr/bin/env python3
"""Check that every external dependency is documented with purpose, sizes and necessity, and record setup timing.

  python3 tools/check_dependencies.py                 # check docs, code and setup instructions
  python3 tools/check_dependencies.py --list          # print the inventory to show the user before installing
  python3 tools/check_dependencies.py --plan ID ...   # show what to tell the user before installing these items
  python3 tools/check_dependencies.py --record all|on-demand

Pure Python standard library; works before any other dependency is installed.
Static check only: it cannot measure a download or prove that an agent asked the user.
"""
import argparse
import ast
import json
import os
import re
import subprocess
import sys
import tempfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
SKIP = {'.git', '__pycache__', 'external', 'output', 'node_modules', '.venv', '.cache', 'build'}
HEADER = ['ID', 'Dependency', 'Necessity', 'Purpose and used by', 'Download size', 'Installed size']

# Every inventory entry, and how code refers to it. Add new dependencies here and to DEPENDENCIES.md.
PYTHON = {
    'numpy': 'python-core', 'scipy': 'python-core', 'PIL': 'python-core', 'pillow': 'python-core',
    'mpyq': 'python-core',
    'kokoro_onnx': 'kokoro-packages', 'soundfile': 'kokoro-packages',
    'chatterbox': 'chatterbox-packages', 'chatterbox_tts': 'chatterbox-packages', 'torch': 'chatterbox-packages',
    'setuptools': 'chatterbox-packages',
    'bpy': 'blender', 'mathutils': 'blender', 'bmesh': 'blender', 'addon_utils': 'blender', 'gpu': 'blender',
}
COMMANDS = {
    'python': 'python', 'python3': 'python', 'py': 'python', 'pip': 'python', 'pip3': 'python',
    'git': 'git', 'bash': 'bash', 'timeout': 'bash',
    'pjass': 'pjass', 'pjass.exe': 'pjass',
    'cc': 'build-tools', 'gcc': 'build-tools', 'clang': 'build-tools', 'g++': 'build-tools',
    'make': 'build-tools', 'bison': 'build-tools', 'flex': 'build-tools', 'cmake': 'build-tools',
    'ffmpeg': 'ffmpeg', 'ffprobe': 'ffmpeg',
    'blender': 'blender', 'xvfb-run': 'xvfb', 'Xvfb': 'xvfb', 'xauth': 'xvfb',
    'node': 'nodejs', 'npm': 'nodejs', 'npx': 'nodejs', 'gh': 'github-cli',
}
EXTERNAL = {
    'jass': 'jass', 'wc3data': 'stock-data', 'pjass': 'pjass', 'refmaps': 'reference-maps',
}
ENV = {
    'WC3_STOCK_DATA': 'stock-data', 'PJASS': 'pjass', 'JASS_HEADERS': 'jass', 'WC3_JASS_DIR': 'jass',
    'VWF_KOKORO_DIR': 'kokoro-model', 'VWF_CHATTERBOX_PY': 'chatterbox-packages',
    'TTM_CHROME': 'chromium',
}
NODE = {'playwright-core': 'playwright', 'mdx-m3-viewer': 'mdx-parsers', 'war3-model': 'mdx-parsers'}
NODE_BUILTINS = {
    'assert', 'buffer', 'child_process', 'crypto', 'events', 'fs', 'fs/promises', 'http', 'https', 'module',
    'os', 'path', 'process', 'stream', 'url', 'util', 'vm', 'zlib',
}
OTHER = {
    'chatterbox-model', 'mdx-addon', 'chromium', 'stormlib', 'fonts', 'github-cli',
    'game-lists', 'stock-models',
}

KNOWN = set(PYTHON.values()) | set(COMMANDS.values()) | set(EXTERNAL.values()) | set(ENV.values()) | set(NODE.values()) | OTHER
VARIABLE_SIZE = {'mdx-addon', 'game-lists', 'stock-models', 'reference-maps'}

NUM = r'\d+(?:\.\d+)?'
SIZE_RE = re.compile(r'^(?:~\s*)?<?\s*' + NUM + r'(?:\s*[–-]\s*' + NUM + r')?\s*(?:KB|MB|GB)$')

SETUP_REQUIREMENTS = {
    'START_PROMPT.md': [
        'External dependencies (ask for both complete and specific installations)',
        '(a) install everything now or (b) install each dependency only when first needed',
        '"external_dependencies": "all" or "on-demand"',
        'download size and installed size',
        'python3 tools/check_dependencies.py --list',
        'do not install external dependencies during setup',
        'Never report deferred checks as passed',
        'before downloading tell me its purpose',
    ],
    'docs/install-options.md': [
        'External dependencies (ask for both complete and specific installations)',
        '(a) install everything now or (b) install each dependency only when first needed',
        '| @external_dependencies@ |',
        '**Install everything now (@all@):**',
        '**On demand (@on-demand@):**',
        'download size, installed size',
        'before the next installation or download',
        '**Declined installation:**',
    ],
    'AGENTS.md': ['docs/install-options.md', 'recorded installation timing'],
    'README.md': ['DEPENDENCIES.md', 'docs/install-options.md'],
    'external/README.md': ['DEPENDENCIES.md', 'docs/install-options.md'],
    'docs/decision-logic.md': ['recorded installation timing'],
}
SETUP_REQUIREMENTS = {f: [m.replace('@', chr(96)) for m in ms] for f, ms in SETUP_REQUIREMENTS.items()}


def list_files(root):
    try:
        p = subprocess.run(['git', '-C', root, 'ls-files', '-z', '--cached', '--others', '--exclude-standard'],
                           capture_output=True, check=True)
        names = p.stdout.decode('utf8').split('\0')
        return sorted({n for n in names if n and os.path.isfile(os.path.join(root, n))
                       and (n in SETUP_REQUIREMENTS or not any(part in SKIP for part in n.split('/')[:-1]))})
    except (OSError, subprocess.CalledProcessError):
        out = []
        for base, dirs, files in os.walk(root):
            dirs[:] = [d for d in dirs if d not in SKIP]
            for f in files:
                out.append(os.path.relpath(os.path.join(base, f), root).replace(os.sep, '/'))
        return sorted(out)


def read(root, rel):
    try:
        with open(os.path.join(root, rel), encoding='utf8') as f:
            return f.read()
    except OSError:
        return ''


def cells(line):
    return [c.strip() for c in line.strip().strip('|').split('|')]


def parse_inventory(text):
    errors = []
    m = re.search(r'<!-- dependency-inventory:start -->(.*?)<!-- dependency-inventory:end -->', text, re.S)
    if not m:
        return {}, ['DEPENDENCIES.md has no dependency inventory markers']
    lines = [l for l in m.group(1).splitlines() if l.strip()]
    if len(lines) < 2 or cells(lines[0]) != HEADER:
        return {}, ['DEPENDENCIES.md inventory must have the columns: ' + ' | '.join(HEADER)]
    rows = {}
    for line in lines[2:]:
        c = cells(line)
        if not line.startswith('|') or len(c) != len(HEADER):
            errors.append('DEPENDENCIES.md inventory has a malformed row: ' + line)
            continue
        ident = c[0].strip(chr(96))
        if not re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*', ident):
            errors.append('DEPENDENCIES.md inventory has an invalid ID: ' + c[0])
        if ident in rows:
            errors.append('DEPENDENCIES.md inventory has a duplicate ID: ' + ident)
        rows[ident] = dict(zip(HEADER, c))
    return rows, errors


def dotted(n):
    if isinstance(n, ast.Attribute):
        p = dotted(n.value)
        return p + '.' + n.attr if p else n.attr
    if isinstance(n, ast.Name):
        return n.id
    return ''


def is_code(f):
    b = os.path.basename(f)
    return f.endswith(('.py', '.sh', '.js', '.mjs', '.cjs')) or b == 'package.json' or bool(re.fullmatch(r'requirements.*\.txt', b))


def scan(files):
    """files: relative path -> text. Return detected (kind, name, dependency or None, file)."""
    local = set()
    for f in files:
        if f.endswith('.py'):
            local.add(os.path.basename(f)[:-3])
            local.update(f.split('/')[:-1])
    found = []

    def add(kind, name, mapping, f):
        found.append((kind, name, mapping.get(name), f))

    for f, text in sorted(files.items()):
        base = os.path.basename(f)
        if re.fullmatch(r'requirements.*\.txt', base):
            for line in text.splitlines():
                line = line.split('#', 1)[0].strip()
                if not line:
                    continue
                m = re.match(r'([A-Za-z0-9][A-Za-z0-9_.-]*)', line)
                name = m.group(1) if m else line
                key = name.lower().replace('-', '_')
                found.append(('Python requirement', name, PYTHON.get(key, PYTHON.get(name)), f))
        if base == 'package.json':
            try:
                data = json.loads(text)
            except ValueError:
                found.append(('invalid package.json', base, None, f))
                continue
            for field in ('dependencies', 'devDependencies', 'optionalDependencies', 'peerDependencies'):
                for name in (data.get(field) or {}):
                    add('npm package', name, NODE, f)
        if f.endswith('.py'):
            try:
                tree = ast.parse(text)
            except SyntaxError as e:
                found.append(('unreadable Python', str(e.lineno), None, f))
                continue
            for n in ast.walk(tree):
                names = []
                if isinstance(n, ast.Import):
                    names = [a.name for a in n.names]
                elif isinstance(n, ast.ImportFrom) and not n.level and n.module:
                    names = [n.module]
                elif isinstance(n, ast.Call):
                    fn = dotted(n.func)
                    first = n.args[0] if n.args else None
                    lit = first.value if isinstance(first, ast.Constant) and isinstance(first.value, str) else None
                    short = fn.split('.')[-1]
                    if short in ('import_module', '__import__', 'find_spec') and lit:
                        names = [lit]
                    if short == 'which' and lit:
                        add('command', lit, COMMANDS, f)
                    if fn in ('subprocess.run', 'subprocess.Popen', 'subprocess.check_output',
                              'subprocess.check_call', 'subprocess.call'):
                        cmd = None
                        if isinstance(first, (ast.List, ast.Tuple)) and first.elts:
                            e = first.elts[0]
                            if isinstance(e, ast.Constant) and isinstance(e.value, str):
                                cmd = e.value
                        elif lit:
                            cmd = lit.split()[0] if lit.split() else None
                        if cmd:
                            name = os.path.basename(cmd.replace('\\', '/'))
                            add('command', name, COMMANDS, f)
                    if fn in ('os.getenv', 'os.environ.get') and lit in ENV:
                        add('environment variable', lit, ENV, f)
                    if fn in ('os.path.join', 'Path', 'pathlib.Path'):
                        vals = [a.value if isinstance(a, ast.Constant) else None for a in n.args]
                        for i, v in enumerate(vals[:-1]):
                            if v == 'external' and isinstance(vals[i + 1], str):
                                add('external data', vals[i + 1], EXTERNAL, f)
                for name in names:
                    top = name.split('.')[0]
                    if top in PYTHON:
                        add('Python import', top, PYTHON, f)
                    elif top not in sys.stdlib_module_names and top not in local:
                        add('Python import', top, PYTHON, f)
        if f.endswith(('.js', '.mjs', '.cjs')):
            pattern = r'''(?:\brequire\(\s*|\bimport\s*\(\s*|^\s*import\s+(?:[^'";]+?\s+from\s+)?)['"]([\w@./-]+)['"]'''
            for name in re.findall(pattern, text, re.M):
                if name.startswith(('.', '/')) or name.startswith('node:'):
                    continue
                if name in NODE_BUILTINS:
                    add('command', 'node', COMMANDS, f)
                    continue
                pkg = '/'.join(name.split('/')[:2]) if name.startswith('@') else name.split('/')[0]
                add('npm package', pkg, NODE, f)
            for name in re.findall(r'process\.env\.([A-Z][A-Z0-9_]*)', text):
                if name in ENV:
                    add('environment variable', name, ENV, f)
        if f.endswith(('.py', '.sh')):
            # Literal paths into the git-ignored external data folder.
            for m in re.finditer(r'''(?<![\w/.-])(?:\.\./)*external/([A-Za-z0-9_-]+)(?=[/\s'"\x60,);:]|$)''', text, re.M):
                add('external data', m.group(1), EXTERNAL, f)
        if f.endswith('.sh'):
            for line in text.splitlines():
                if line.lstrip().startswith('#'):
                    continue
                for name in re.findall(r'\b(timeout|ffmpeg|ffprobe|blender|xvfb-run|pjass|npm|npx|node|git)\b', line):
                    add('command', name, COMMANDS, f)
            for name in re.findall(r'\$\{?([A-Z][A-Z0-9_]*)', text):
                if name in ENV:
                    add('environment variable', name, ENV, f)
    return found


def check_files(files):
    deps = files.get('DEPENDENCIES.md', '')
    rows, errors = parse_inventory(deps)
    for ident in sorted(KNOWN - set(rows)):
        errors.append(f'DEPENDENCIES.md inventory is missing {ident}')
    for ident in sorted(set(rows) - KNOWN):
        errors.append(f'DEPENDENCIES.md inventory has {ident}, which is not registered in tools/check_dependencies.py')

    sources = {}
    tail = deps.split('### Sources and installation', 1)
    if len(tail) == 2:
        section = re.split(r'\n## ', tail[1], maxsplit=1)[0]
        for line in section.splitlines():
            c = cells(line)
            if line.startswith('|') and len(c) == 2 and re.fullmatch(chr(96) + r'[a-z0-9-]+' + chr(96), c[0]):
                sources[c[0].strip(chr(96))] = c[1]

    for ident, r in rows.items():
        for col in HEADER[1:]:
            if r[col].strip().lower() in ('', '-', '?', 'unknown', 'tbd', 'n/a', 'todo'):
                errors.append(f'DEPENDENCIES.md {ident}: missing {col}')
        if r['Necessity'] not in ('Required', 'Optional'):
            errors.append(f'DEPENDENCIES.md {ident}: Necessity must be Required or Optional')
        for col in ('Download size', 'Installed size'):
            v = r[col]
            variable = ident in VARIABLE_SIZE and re.fullmatch(r'Varies \([^()]+\)', v)
            if not SIZE_RE.fullmatch(v) and not variable:
                errors.append(f'DEPENDENCIES.md {ident}: invalid {col}: {v!r}')
        if not sources.get(ident):
            errors.append(f'DEPENDENCIES.md {ident}: missing source and installation')

    delivery_required = {'python', 'git', 'bash', 'python-core', 'jass', 'stock-data', 'pjass'}
    for ident in sorted(delivery_required & set(rows)):
        if rows[ident]['Necessity'] != 'Required':
            errors.append(f'DEPENDENCIES.md {ident}: delivery needs this dependency, mark it Required')

    seen = set()
    code = {f: t for f, t in files.items() if is_code(f)}
    for kind, name, dep, f in scan(code):
        if dep is None or dep not in rows:
            key = (kind, name, f)
            if key not in seen:
                seen.add(key)
                errors.append(f'{f}: undocumented {kind} {name!r}; add it to DEPENDENCIES.md and tools/check_dependencies.py')

    for f, musts in SETUP_REQUIREMENTS.items():
        text = files.get(f, '')
        for must in musts:
            if must not in text:
                errors.append(f'{f}: missing dependency setup instruction {must!r}')
    start = files.get('START_PROMPT.md', '')
    if re.search(r'^\s*\d+\.\s*Install ALL dependencies', start, re.M):
        errors.append('START_PROMPT.md: unconditional instruction to install all dependencies')
    workflow = files.get('.github/workflows/pr-gate.yml', '')
    active = '\n'.join(l for l in workflow.splitlines() if not l.lstrip().startswith('#'))
    for cmd in ('python3 tools/check_dependencies.py', 'python3 tools/selftest_dependencies.py'):
        if not re.search(r'^\s*' + re.escape(cmd) + r'\s*$', active, re.M):
            errors.append(f'.github/workflows/pr-gate.yml does not run {cmd}')
    return errors


def load(root=ROOT):
    out = {}
    for f in sorted(set(list_files(root)) | set(SETUP_REQUIREMENTS)):
        if is_code(f) or f.endswith('.md') or f in SETUP_REQUIREMENTS or f == '.github/workflows/pr-gate.yml':
            try:
                with open(os.path.join(root, f), encoding='utf8') as h:
                    out[f] = h.read()
            except (OSError, UnicodeDecodeError) as e:
                raise RuntimeError(f'cannot read {f}: {e}')
    return out


def settings_path(root):
    return os.path.join(root, 'feedback', 'forge-install.json')


def record(root, choice):
    if choice not in ('all', 'on-demand'):
        raise RuntimeError('choice must be all or on-demand')
    path = settings_path(root)
    data = {}
    if os.path.exists(path):
        with open(path, encoding='utf8') as f:
            data = json.load(f)
        if not isinstance(data, dict):
            raise RuntimeError('feedback/forge-install.json must be a JSON object; left unchanged')
    data['external_dependencies'] = choice
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix='.forge-install-', suffix='.tmp', dir=os.path.dirname(path))
    try:
        with os.fdopen(fd, 'w', encoding='utf8') as f:
            json.dump(data, f, indent=2)
            f.write('\n')
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)
    return data


def print_row(ident, r):
    print(f"- {r['Dependency']} [{ident}] — {r['Necessity']}")
    print(f"  Purpose: {r['Purpose and used by']}")
    print(f"  Download: {r['Download size']}; installed: {r['Installed size']}")


def main(argv=None, root=ROOT):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    g = ap.add_mutually_exclusive_group()
    g.add_argument('--list', action='store_true', help='print the dependency inventory')
    g.add_argument('--plan', nargs='+', metavar='ID', help='show selected dependencies and the recorded timing')
    g.add_argument('--record', choices=('all', 'on-demand'), help='record the user\'s installation timing choice')
    args = ap.parse_args(argv)
    try:
        if args.record:
            record(root, args.record)
            print(f'Recorded external_dependencies={args.record} in feedback/forge-install.json')
            return 0
        if args.list or args.plan:
            rows, errs = parse_inventory(read(root, 'DEPENDENCIES.md'))
            if errs:
                raise RuntimeError('; '.join(errs))
            ids = args.plan or list(rows)
            unknown = [i for i in ids if i not in rows]
            if unknown:
                raise RuntimeError('unknown dependency ID: ' + ', '.join(unknown))
            choice = None
            if args.plan and os.path.exists(settings_path(root)):
                with open(settings_path(root), encoding='utf8') as f:
                    data = json.load(f)
                if not isinstance(data, dict):
                    raise RuntimeError('feedback/forge-install.json must be a JSON object')
                choice = data.get('external_dependencies')
            for i in ids:
                print_row(i, rows[i])
            if args.plan:
                if choice == 'all':
                    print('Recorded timing: all. Install only the remaining items covered by the user\'s consent; new dependencies need a new consent.')
                elif choice == 'on-demand':
                    print('Recorded timing: on-demand. Install only the items this workflow needs now, after showing these sizes and getting consent.')
                else:
                    print('No valid timing recorded. Ask the user whether to install everything now or each dependency when first needed, and record the answer before installing.')
            return 0
        files = load(root)
        errors = check_files(files)
    except (RuntimeError, OSError, ValueError) as e:
        print('FAIL', e)
        return 1
    for e in errors:
        print('FAIL', e)
    if errors:
        print(f'RESULT check_dependencies: FAIL ({len(errors)})')
        return 1
    rows, _ = parse_inventory(files['DEPENDENCIES.md'])
    print(f'RESULT check_dependencies: OK ({len(rows)} dependencies documented)')
    return 0


if __name__ == '__main__':
    sys.exit(0 if main() == 0 else 1)
