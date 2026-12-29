#!/usr/bin/env python3
"""Blocking check for imported files and model attachments (issue #137).

- Every non-standard file in the archive is listed in war3map.imp with the correct path flag.
- Imported models, icons, textures and sounds referenced by object data, models and scripts exist.
- Attachment points exist on the base model.
- Persistent decorative attachments do not use spell/buff effects or put ground roots on flying units or workers.

Usage:
  python3 tools/wc3/check_imports_registered.py MAP.w3x [--offline]
  python3 tools/wc3/check_imports_registered.py MAP.w3x --fix-copy FIXED.w3x
--fix-copy writes a new copy with all present imports registered; the source map is never overwritten.
"""
import argparse, json, os, re, struct, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
sys.path[:0] = [os.path.join(ROOT, 'tools', 'lib'), os.path.join(ROOT, 'tools', 'lib', 'wc3'), HERE]
import import_registry as R
import mdxext
from mpqread import MPQ

STOCK = os.environ.get('WC3_STOCK_DATA') or os.path.join(ROOT, 'external', 'wc3data', 'warpack-stock-data-0.0.1', 'data')
if not os.path.isabs(STOCK) and not os.path.isdir(STOCK):
    alt = os.path.join(ROOT, STOCK)
    if os.path.isdir(alt):
        STOCK = alt
POINTS = os.path.join(ROOT, 'data', 'wc3', 'tech', 'stock_model_attachments.json')
norm = R.norm

MODEL_FIELDS = {
    'w3u': {'umdl', 'ifil', 'ua1m', 'ua2m', 'uspa', 'utaa'},
    'w3a': {'atat', 'acat', 'aeat', 'asat', 'aaea', 'amat'},
    'w3h': {'ftat', 'fsat', 'feat', 'fmat'},
    'w3b': {'bfil', 'bgpm'},
    'w3d': {'dfil'},
}
MODEL_FIELDS['w3t'] = MODEL_FIELDS['w3u']

# Attachment fields: asset field -> (attachment point fields, count field)
ATTACH = {
    'w3a': {
        'atat': (['ata0', 'ata1', 'ata2', 'ata3', 'ata4', 'ata5'], 'atac', 'targetattach'),
        'acat': (['acap', 'aca1'], 'acac', 'casterattach'),
        'asat': (['aspt'], None, 'specialattach'),
    },
    'w3h': {
        'ftat': (['fta0', 'fta1', 'fta2', 'fta3', 'fta4', 'fta5'], 'ftac', 'targetattach'),
        'fsat': (['fspt'], None, 'specialattach'),
        'feat': (['feft'], None, 'effectattach'),
    },
}
ART_DEFAULT = {
    'atat': 'targetart', 'acat': 'casterart', 'asat': 'specialart', 'aeat': 'effectart',
    'ftat': 'targetart', 'fsat': 'specialart', 'feat': 'effectart',
}
AURA_CODES = {'Aasl', 'AOae', 'Aapl', 'AHab', 'AUau', 'AUav', 'AHad', 'AEar', 'AEah', 'AOac',
              'Aoar', 'Aakb', 'Aabr', 'ANb2', 'AEah', 'AIrr'}
WORKER_ABILITIES = {'Ahar', 'Ahrl', 'Ahr2', 'Ahr3'}

# Stock spell and status visuals read as active buffs/debuffs when used as permanent decorations.
SPELL_EFFECT = re.compile(
    r'abilities\\spells\\|abilities\\weapons\\.*\\.*buff|'
    r'(^|\\)(auras?|[^\\]*aura[^\\]*|curse[^\\]*|frost[^\\]*|plague[^\\]*|spirit[^\\]*|'
    r'[^\\]*(buff|debuff|glowingrunes)[^\\]*)(\\|$)', re.I)
ROOT_EFFECT = re.compile(r'(^|[^a-z])(roots?|rootlets?|entangl\w*|reedroots?)([^a-z]|$)|'
                         r'(^|[^a-z])reed[_ -]?roots?', re.I)

ASSET_EXT = re.compile(r'\.(mdx|mdl|blp|tga|dds|jpg|jpeg|png|tif|wav|mp3|ogg|flac|m3|toc|fdf|txt|ai|lua)$', re.I)
IMPORT_PREFIX = ('war3mapimported\\', 'war3campimported\\', 'war3campaignimported\\')


def model_key(p):
    return re.sub(r'\.(mdl|mdx)$', '', norm(p).strip())


def camel(p):
    base = norm(p).split('\\')[-1]
    base = re.sub(r'\.(mdl|mdx)$', '', base)
    return base


def is_root(path):
    raw = str(path).replace('/', '\\')
    spaced = re.sub(r'([a-z])([A-Z])', r'\1 \2', raw)
    spaced = re.sub(r'[\\_.-]', ' ', spaced)
    if ROOT_EFFECT.search(spaced):
        return True
    name = camel(raw)
    return bool(re.search(r'(roots?|rootlets?)$', name)) or name.startswith(('root', 'entangl'))


def is_spell_effect(path):
    p = model_key(path)
    if p in ('war3mapimported\\heroglow',):
        return False
    raw = re.sub(r'([a-z])([A-Z])', r'\1 \2', str(path))
    if SPELL_EFFECT.search(p):
        return True
    return bool(re.search(r'(^|[^a-z])(aura|curse|frost|plague|spirit|buff|debuff)([^a-z]|$)', raw.lower()))


def csv(v):
    if v is None:
        return []
    out = []
    for x in str(v).split(','):
        x = x.strip().strip('"').strip()
        if x and x not in ('_', '-', 'none'):
            out.append(x)
    return out


def tokens(point):
    p = str(point or '').strip().lower().replace(',', ' ').replace('_', ' ')
    words = [w for w in p.split() if w != '-']
    # Some exporters leave Blender duplicate suffixes such as "Origin Ref03".
    if words:
        m = re.fullmatch(r'ref\d+', words[-1])
        if m:
            words[-1] = 'ref'
    if len(words) >= 2 and words[-1].isdigit() and words[-2] == 'ref':
        words.pop()
    if words and words[-1] == 'ref':
        words.pop()
    return tuple(words)


def chunks(b):
    if b[:4] != b'MDLX':
        return []
    out, o = [], 4
    while o < len(b):
        if o + 8 > len(b):
            raise ValueError('truncated MDX chunk header')
        tag = b[o:o + 4]
        n = struct.unpack_from('<I', b, o + 4)[0]
        if o + 8 + n > len(b):
            raise ValueError('truncated MDX chunk %s' % tag.decode('latin1'))
        out.append((tag, b[o + 8:o + 8 + n]))
        o += 8 + n
    return out


def model_info(b):
    """Return (attachment points, texture paths, embedded attachment models)."""
    if b[:4] == b'MDLX':
        points, textures, embedded = [], [], []
        for tag, data in chunks(b):
            if tag == b'ATCH':
                k = 0
                while k < len(data):
                    if k + 8 > len(data):
                        raise ValueError('truncated ATCH entry')
                    size = struct.unpack_from('<I', data, k)[0]
                    if size < 88 or k + size > len(data):
                        raise ValueError('invalid ATCH entry')
                    points.append(data[k + 8:k + 88].split(b'\0')[0].decode('latin1').strip())
                    node = struct.unpack_from('<I', data, k + 4)[0]
                    q = k + 4 + node
                    if node >= 84 and q + 260 <= k + size:
                        path = data[q:q + 260].split(b'\0')[0].decode('latin1')
                        if path:
                            embedded.append(path)
                    k += size
            elif tag == b'TEXS':
                if len(data) % 268:
                    raise ValueError('invalid TEXS chunk size')
                for q in range(0, len(data), 268):
                    # Standard MDX: replaceable id (4), path (260), flags (4).
                    rid = struct.unpack_from('<I', data, q)[0]
                    name = data[q + 4:q + 264].split(b'\0')[0]
                    alt_rid = struct.unpack_from('<I', data, q + 256)[0]
                    alt = data[q:q + 256].split(b'\0')[0]
                    # Support the alternative layout with a leading 256-byte path.
                    if (rid > 31 or (name and not re.search(rb'\.[A-Za-z0-9]{2,4}$', name))) and alt:
                        try_alt = len(alt) > 3 and re.search(rb'\.[A-Za-z0-9]{2,4}$', alt)
                        if try_alt:
                            rid, name = alt_rid, alt
                    if name and not rid:
                        textures.append(name.decode('latin1'))
        return points, textures, embedded
    text = b.decode('utf8', 'replace')
    if not re.search(r'^\s*(Version|Model)\b', text, re.M):
        raise ValueError('not a readable MDX or MDL model')
    text = re.sub(r'//[^\n]*', '', text)
    points = re.findall(r'\bAttachment\s+"([^"]+)"', text)
    textures = [m.replace('\\\\', '\\') for m in re.findall(r'\bImage\s+"([^"]*)"', text) if m]
    return points, textures, embedded


def parse_objects(b, levels):
    """Strict object data parser (v1-v3). -> {id: (base, {field: [(level, value)]}, is_custom)}"""
    o = 0

    def take(n):
        nonlocal o
        if n < 0 or o + n > len(b):
            raise ValueError('truncated object data at byte %d' % o)
        x = b[o:o + n]
        o += n
        return x

    def integer():
        return struct.unpack('<i', take(4))[0]

    def count():
        n = integer()
        if n < 0 or n > len(b):
            raise ValueError('invalid object data count %d' % n)
        return n

    ver = integer()
    if ver not in (1, 2, 3):
        raise ValueError('unsupported object data version %d' % ver)
    out = {}
    for table in (0, 1):
        for _ in range(count()):
            orig = take(4).decode('latin1')
            new = take(4).decode('latin1')
            uid = new if table == 1 and new != '\0' * 4 else orig
            if uid in out:
                fields = out[uid][1]
            else:
                fields = {}
                out[uid] = (orig, fields, table == 1)
            sets = count() if ver >= 3 else 1
            for _s in range(sets):
                if ver >= 3:
                    take(4)
                for _m in range(count()):
                    fid = take(4).decode('latin1')
                    typ = integer()
                    lv = 0
                    if levels:
                        lv = integer()
                        take(4)
                    if typ == 0:
                        v = struct.unpack('<i', take(4))[0]
                    elif typ in (1, 2):
                        v = struct.unpack('<f', take(4))[0]
                    elif typ == 3:
                        e = b.find(b'\0', o)
                        if e < 0:
                            raise ValueError('unterminated object data string')
                        v = take(e - o + 1)[:-1].decode('utf8', 'replace')
                    else:
                        raise ValueError('unknown object data value type %d' % typ)
                    take(4)
                    fields.setdefault(fid, []).append((lv, v))
    if o != len(b):
        raise ValueError('%d trailing bytes in object data' % (len(b) - o))
    return out


class Stock:
    def __init__(self, directory=None, offline=False):
        self.dir = directory or STOCK
        self.offline = offline
        self.cache = {}
        self.profile = None
        self.listfile = None
        self.list_loaded = False
        self.models = {}
        self.fetched = {}
        try:
            with open(POINTS, encoding='utf8') as f:
                self.points = json.load(f).get('models', {})
        except FileNotFoundError:
            self.points = {}

    def table(self, name, key=None):
        ck = ('slk', name, key)
        if ck not in self.cache:
            p = os.path.join(self.dir, name)
            rows = []
            if os.path.isfile(p):
                import slk
                rows = slk.read_slk(p)
                if key is None and rows:
                    key = next(iter(rows[0]))
            self.cache[ck] = {r[key]: r for r in rows if key in r} if key else {}
        return self.cache[ck]

    def prof(self, uid):
        if self.profile is None:
            self.profile = {}
            for sub in ('units', 'doodads'):
                d = os.path.join(self.dir, sub)
                if not os.path.isdir(d):
                    continue
                # skins take precedence, matching the game's current art data
                names = sorted(os.listdir(d), key=lambda n: (not n.endswith('skin.txt'), n))
                for fn in names:
                    if not fn.endswith('.txt'):
                        continue
                    cur = None
                    with open(os.path.join(d, fn), encoding='latin1') as f:
                        for line in f:
                            line = line.strip()
                            m = re.match(r'^\[(.{4})\]$', line)
                            if m:
                                cur = self.profile.setdefault(m.group(1), {})
                            elif cur is not None and '=' in line and not line.startswith('//'):
                                k, v = line.split('=', 1)
                                cur.setdefault(k.strip().lower(), v.strip())
        return self.profile.get(uid, {})

    def available(self):
        return os.path.isfile(os.path.join(self.dir, 'units', 'unitskin.txt'))

    def files(self):
        if not self.list_loaded:
            self.list_loaded = True
            cands = [
                os.path.join(self.dir, '..', '..', 'listfile.txt'),
                os.path.join(ROOT, 'external', 'wc3data', 'listfile.txt'),
            ]
            for p in cands:
                if os.path.isfile(p):
                    s = set()
                    with open(p, encoding='utf8', errors='ignore') as f:
                        for line in f:
                            line = line.strip()
                            if ':' in line:
                                line = line.split(':', 1)[1].strip()
                            if line:
                                s.add(norm(line))
                    self.listfile = s
                    break
        return self.listfile

    def has(self, path, model=False):
        fl = self.files()
        if fl is None:
            return None
        if model:
            k = model_key(path)
            return k + '.mdx' in fl or k + '.mdl' in fl
        return norm(path) in fl

    def attachment_points(self, path):
        k = model_key(path)
        if k in self.models:
            return self.models[k]
        # Prefer the actual local model when present.
        local_candidates = []
        for base in (os.path.join(self.dir, '..', '..', 'tft_models'),
                     os.path.join(ROOT, 'external', 'wc3data', 'tft_models'), self.dir):
            local_candidates.append(os.path.join(base, k.replace('\\', '/') + '.mdx'))
        result = None
        for p in local_candidates:
            if '..' not in k.split('\\') and os.path.isfile(p):
                try:
                    with open(p, 'rb') as f:
                        result = model_info(f.read())[0]
                except (OSError, ValueError, struct.error):
                    result = None
                if result is not None:
                    break
        # No usable cached model: use the bundled index of stock attachment points.
        if result is None and k in self.points:
            result = self.points[k]
        if result is None and not self.offline and '..' not in k.split('\\'):
            if k not in self.fetched:
                self.fetched[k] = None
                try:
                    import urllib.request, urllib.parse
                    url = 'https://www.hiveworkshop.com/data/static_assets/mpq/tft/' + urllib.parse.quote(k.replace('\\', '/')) + '.mdx'
                    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 WarSkillForge'})
                    with urllib.request.urlopen(req, timeout=15) as r:
                        b = r.read()
                    if b[:4] == b'MDLX':
                        self.fetched[k] = model_info(b)[0]
                except Exception:
                    pass
            result = self.fetched[k]
        self.models[k] = result
        return result


def read_archive(data, campaign_hint=False):
    """Read all archived files and report entries that cannot be enumerated."""
    q = MPQ(data)
    lst = q.read('(listfile)')
    if lst is None:
        raise ValueError('archive has no (listfile); imported files cannot be enumerated')
    try:
        text = lst.decode('utf8')
    except UnicodeDecodeError:
        text = lst.decode('latin1')
    files, errors = {}, []
    names = [n for n in (x.strip() for x in text.splitlines()) if n]
    # The registry itself can name files omitted from an incomplete listfile.
    for iname in ('war3map.imp', 'war3campaign.imp'):
        if not any(norm(n) == iname for n in names) and q.find(iname):
            names.append(iname)
    for iname in ('war3map.imp', 'war3campaign.imp'):
        if any(norm(n) == iname for n in names):
            try:
                imp = q.read(iname)
                default = 'war3campImported\\' if iname.startswith('war3campaign') else 'war3mapImported\\'
                for fl, p in R.parse(imp):
                    full = R.resolve(fl, R.decode_path(p), default)
                    if full and not any(norm(n) == norm(full) for n in names) and q.find(full):
                        if names is not None and q.find(full)[3] & 0x80000000:
                            errors.append('archive file %s is missing from (listfile)' % full)
                            names.append(full)
            except ValueError:
                pass
    for n in names:
        try:
            d = q.read(n)
        except Exception as e:
            errors.append('cannot read archive file %s: %s' % (n, e))
            continue
        if d is None:
            errors.append('(listfile) names %s but the archive cannot read it' % n)
            continue
        if n in files:
            errors.append('(listfile) contains duplicate name %s' % n)
        files[n] = d
    known = set()
    for n in list(files) + ['(listfile)', '(attributes)', '(signature)']:
        e = q.find(n)
        if e:
            known.add(tuple(e))
    hidden = 0
    for i, e in enumerate(q.bt):
        fl = e[3]
        if fl & 0x80000000 and not fl & 0x02000000 and tuple(e) not in known:
            hidden += 1
    if hidden:
        errors.append('%d archive file(s) are not named in (listfile); cannot verify their import registration' % hidden)
    return files, errors


TOKEN = re.compile(r'"(?:\\.|[^"\\])*"' + r"|'(?:\\.|[^'\\])*'|//[^\n]*")


def strip_comments(s, lua=False):
    if lua:
        out = []
        for line in s.splitlines():
            # Remove Lua comments outside strings.
            parts = re.split(r'("(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\')', line)
            for i, part in enumerate(parts):
                if i % 2 == 0 and '--' in part:
                    parts[i] = part.split('--', 1)[0]
                    out.append(''.join(parts[:i + 1]))
                    break
            else:
                out.append(line)
        return '\n'.join(out)
    return TOKEN.sub(lambda m: '' if m.group(0).startswith('//') else m.group(0), s)


def script_calls(s, names):
    """Yield (name, [argument strings], position) for calls, respecting quoted strings."""
    pat = re.compile(r'"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'|\b(' + '|'.join(names) + r')\s*\(')
    for m in pat.finditer(s):
        name = m.group(1)
        if not name:
            continue
        i = m.end()
        depth, quote, args, start = 0, None, [], i
        while i < len(s):
            c = s[i]
            if quote:
                if c == '\\':
                    i += 2
                    continue
                if c == quote:
                    quote = None
            elif c in ('"', "'"):
                quote = c
            elif c == '(':
                depth += 1
            elif c == ')':
                if depth == 0:
                    args.append(s[start:i].strip())
                    break
                depth -= 1
            elif c == ',' and depth == 0:
                args.append(s[start:i].strip())
                start = i + 1
            i += 1
        else:
            continue
        yield name, args, m.start()


def literal(arg, consts):
    a = (arg or '').strip()
    if re.fullmatch(r'"(?:\\.|[^"\\])*"', a):
        body = a[1:-1]
        return re.sub(r'\\(.)', lambda m: {'n': '\n', 't': '\t', 'r': '\r'}.get(m.group(1), m.group(1)), body)
    if a in consts:
        return consts[a]
    return None


def rawcode(arg, consts=None):
    a = (arg or '').strip()
    m = re.fullmatch(r"'(....)'|FourCC\(\s*['\"](....)['\"]\s*\)", a)
    if m:
        return m.group(1) or m.group(2)
    return None


class Checker:
    def __init__(self, files, stock=None, campaign_shared=None):
        self.raw = files
        self.F = {norm(k): v for k, v in files.items()}
        self.names = {norm(k): k for k in files}
        self.stock = stock or Stock()
        self.errors, self.registered = R.analyze(files)
        self.warns = []
        self.shared = campaign_shared or {}
        self.strings = {}
        wts = self.F.get('war3map.wts') or self.F.get('war3campaign.wts') or b''
        for m in re.finditer(r'STRING\s+(\d+)[^\n]*\n\s*\{\r?\n(.*?)\r?\n\}', wts.decode('utf8', 'replace'), re.S):
            self.strings[int(m.group(1))] = m.group(2)
        self.obj = {}
        self.model_cache = {}

    def fail(self, msg):
        if msg not in self.errors:
            self.errors.append(msg)

    def val(self, v):
        if isinstance(v, str):
            m = re.fullmatch(r'\s*TRIGSTR_(\d+)\s*', v)
            if m:
                return self.strings.get(int(m.group(1)), v)
        return v

    def load_objects(self):
        for prefix in ('war3map', 'war3campaign'):
            # Base object data first, then skin overrides.
            for skin in ('', 'skin'):
                for ext in R.OBJECT_EXT:
                    fn = prefix + skin + '.' + ext
                    if fn not in self.F:
                        continue
                    try:
                        parsed = parse_objects(self.F[fn], ext in ('w3a', 'w3q'))
                    except (ValueError, struct.error) as e:
                        self.fail('%s: %s' % (fn, e))
                        continue
                    dest = self.obj.setdefault(ext, {})
                    for uid, (base, fields, custom) in parsed.items():
                        fields = {f: [(lv, self.val(v)) for lv, v in vals] for f, vals in fields.items()}
                        if uid in dest:
                            dest[uid][1].update(fields)
                        else:
                            dest[uid] = (base, fields, custom)

    def local_model(self, path):
        """Find a model stored in the archive. The game loads .mdx for .mdl references."""
        k = model_key(path)
        n = norm(path).strip()
        candidates = [k + '.mdx', k + '.mdl'] if (n.endswith(('.mdl', '.mdx')) or not os.path.splitext(n.split('\\')[-1])[1]) else [n]
        for c in candidates:
            if c in self.F:
                return c
        return None

    def require_import(self, path, where, model=False):
        if not path:
            return
        p = norm(path.strip())
        if not p:
            return
        if model:
            local = self.local_model(p)
        else:
            local = p if p in self.F else None
            if local is None and not os.path.splitext(p.split('\\')[-1])[1]:
                for ext in ('.blp', '.tga', '.dds'):
                    if p + ext in self.F:
                        local = p + ext
                        break
        if local is not None:
            if R.is_standard(local, R.is_campaign(self.raw)):
                return
            if local not in self.registered:
                self.fail('%s references %s, which is not registered in %s' % (where, self.names[local], R.imp_name(self.raw)))
            return
        if p.startswith(IMPORT_PREFIX):
            if model:
                k = model_key(p)
                if any(model_key(s) == k for s in self.shared):
                    return
            elif p in self.shared:
                return
            self.fail('%s references imported file %s, which is missing from the archive' % (where, path))

    def require_attachment_model(self, path, where):
        self.require_import(path, where, model=True)
        p = norm(path)
        if self.local_model(p) is not None or p.startswith(IMPORT_PREFIX):
            return
        if any(model_key(s) == model_key(p) for s in self.shared):
            return
        k = model_key(p)
        if k in self.stock.points:
            return
        stock = self.stock.has(p, model=True)
        if stock is False:
            # A model used by the stock object profiles is also known to exist.
            if k in self.profile_models():
                return
            self.fail('%s references attachment model %s, which is neither in the map archive nor in the game file list' % (where, path))

    def profile_models(self):
        if not hasattr(self, '_profile_models'):
            self.stock.prof('')
            s = set()
            for d in self.stock.profile.values():
                for k, v in d.items():
                    if any(w in k for w in ('file', 'art', 'model')):
                        for x in csv(v):
                            s.add(model_key(x))
            for table in ('units/unitui.slk', 'units/destructabledata.slk', 'doodads/doodads.slk'):
                for row in self.stock.table(table).values():
                    if row.get('file'):
                        s.add(model_key(row['file']))
            self._profile_models = s
        return self._profile_models

    def check_models(self):
        for k, b in self.F.items():
            if not k.endswith(('.mdx', '.mdl')):
                continue
            try:
                info = model_info(b)
            except (ValueError, struct.error) as e:
                self.fail('%s: %s' % (self.names[k], e))
                continue
            self.model_cache[k] = info
            for t in info[1]:
                self.require_import(t, '%s texture' % self.names[k])
                p = norm(t)
                if p not in self.F and p not in self.shared and not p.startswith(IMPORT_PREFIX):
                    alt = os.path.splitext(p)[0]
                    if any(alt + ext in self.F for ext in ('.blp', '.dds', '.tga')):
                        continue
                    if self.stock.has(p) is False:
                        self.warns.append('%s texture %s is neither in the map nor in the game file list' % (self.names[k], t))
            for e in info[2]:
                self.require_import(e, '%s embedded attachment' % self.names[k], model=True)

    def check_object_refs(self):
        for ext, objects in self.obj.items():
            for uid, (base, fields, custom) in objects.items():
                for fid, vals in fields.items():
                    for lv, v in vals:
                        if not isinstance(v, str):
                            continue
                        where = 'war3map.%s %s.%s' % (ext, uid, fid)
                        if fid in MODEL_FIELDS.get(ext, ()):
                            for p in csv(v):
                                self.require_import(p, where, model=True)
                        else:
                            for p in [v] + str(v).split(','):
                                p = p.strip().strip('"')
                                n = norm(p)
                                if n.startswith(IMPORT_PREFIX) or (n in self.F and ASSET_EXT.search(n)):
                                    self.require_import(p, where, model=n.endswith(('.mdx', '.mdl')))
                                elif not ASSET_EXT.search(n):
                                    for suffix in ('.blp', '.tga'):
                                        if n + suffix in self.F and not R.is_standard(n + suffix):
                                            self.require_import(n + suffix, where)
        # Map info, sounds, skin configuration and trigger data contain binary or text paths.
        for fn in ('war3map.w3i', 'war3map.w3s', 'war3mapskin.txt', 'war3mapmisc.txt',
                   'war3mapextra.txt', 'war3map.wts', 'war3map.mmp', 'war3map.wtg',
                   'war3campaign.w3f', 'war3campaignskin.txt'):
            b = self.F.get(fn)
            if not b:
                continue
            text = b.decode('utf8', 'replace')
            pat = re.compile(r'(?:war3mapImported|war3campImported|war3campaignImported)[\\/][^\x00-\x1f"\'=,;<>|]+?\.(?:mdx|mdl|blp|tga|dds|jpg|jpeg|png|tif|wav|mp3|ogg|flac|toc|fdf|txt|ai)', re.I)
            for m in pat.finditer(text):
                p = m.group(0)
                self.require_import(p, fn, model=norm(p).endswith(('.mdx', '.mdl')))

    # ----- units and abilities
    def ability(self, aid):
        return self.obj.get('w3a', {}).get(aid, (aid, {}, False))

    def ability_code(self, aid):
        base = self.ability(aid)[0]
        row = self.stock.table('units/abilitydata.slk', 'alias').get(base, {})
        return row.get('code') or base

    @staticmethod
    def last(fields, fid, default=None):
        if fid in fields and fields[fid]:
            return fields[fid][-1][1]
        return default

    def unit(self, uid):
        base, f, custom = self.obj.get('w3u', {}).get(uid, (uid, {}, False))
        st = self.stock
        prof = st.prof(base)
        data = st.table('units/unitdata.slk').get(base, {})
        ui = st.table('units/unitui.slk').get(base, {})
        ab = st.table('units/unitabilities.slk').get(base, {})
        model = self.last(f, 'umdl', prof.get('file') or ui.get('file') or '')
        move = str(self.last(f, 'umvt', data.get('movetp', ''))).lower()
        try:
            height = float(self.last(f, 'umvh', data.get('moveheight', data.get('moveHeight', 0))) or 0)
        except (TypeError, ValueError):
            height = 0.0
        abilities = []
        for fid, key in (('uabi', 'abillist'), ('uhab', 'heroabillist')):
            if fid in f:
                abilities += csv(self.last(f, fid))
            else:
                found = False
                for kk, vv in ab.items():
                    if str(kk).lower() == key:
                        abilities += csv(vv)
                        found = True
                        break
                if not found:
                    abilities += csv(prof.get(key, ''))
        # Skin abilities are additional Reforged ability lists.
        skin = self.last(f, 'uabs', prof.get('abilskinlist', ''))
        abilities += [a for a in csv(skin) if a not in abilities]
        return dict(id=uid, base=base, fields=f, custom=custom, model=str(model or ''),
                    flying=move == 'fly' or (height > 0 and move in ('fly', 'hover')),
                    abilities=list(dict.fromkeys(abilities)))

    def is_worker(self, u):
        return any(self.ability(a)[0] in WORKER_ABILITIES or self.ability_code(a) in WORKER_ABILITIES
                   for a in u['abilities'])

    def persistent(self, aid):
        base, f, custom = self.ability(aid)
        code = self.ability_code(aid)
        if code not in AURA_CODES and base not in AURA_CODES:
            return False
        if not (custom or f):
            return False
        row = self.stock.table('units/abilitydata.slk', 'alias').get(base, {})
        if 'abuf' in f:
            buffs = [v for _, v in f['abuf']]
        else:
            buffs = [row.get('BuffID1', '')]
        no_buff = not any(csv(v) for v in buffs)
        if 'atar' in f:
            targets = [str(v).strip().lower() for _, v in f['atar']]
        else:
            targets = [str(row.get('targs1', '')).strip().lower()]
        no_targets = all(t in ('', '_', '-', 'none') for t in targets)
        return no_buff and (code == 'Aasl' or base == 'Aasl' or no_targets)

    def field_values(self, base, f, fid, default_key):
        if fid in f:
            return self.last(f, fid)
        return self.stock.prof(base).get(default_key, '')

    def points_for(self, ext, aid, art):
        objs = self.obj.get(ext, {})
        base, f, _ = objs.get(aid, (aid, {}, False))
        ids, count_id, default = ATTACH[ext][art]
        vals = []
        count = None
        if count_id:
            c = self.last(f, count_id, self.stock.prof(base).get(default + 'count', None))
            try:
                count = int(c) if c is not None and str(c).strip() not in ('', '_') else None
            except ValueError:
                count = None
        for i, fid in enumerate(ids):
            key = default if i == 0 else default + str(i)
            v = self.field_values(base, f, fid, key)
            if v is None or str(v).strip() in ('', '_'):
                continue
            if count is not None and count > 0 and i >= count:
                continue
            vals.append(str(v))
        return vals or ['origin']

    def validate_attachment(self, uid, model, point, where, persistent=False):
        u = self.unit(uid)
        base_model = u['model']
        label = '%s: unit %s' % (where, uid)
        if persistent and is_spell_effect(model):
            self.fail('%s uses spell/buff-like effect %s as a permanent decorative attachment; use a physical model' % (label, model))
        pt = tokens(point)
        ground = not pt or pt[0] in ('origin', 'foot')
        if persistent and is_root(model) and ground:
            if u['flying']:
                self.fail('%s attaches ground roots %s at %s to a flying unit' % (label, model, point))
            elif self.is_worker(u):
                self.fail('%s attaches ground roots %s at %s to a worker' % (label, model, point))
        if not base_model:
            return
        local = self.local_model(base_model)
        if local is not None:
            if local not in self.model_cache:
                return  # already reported as unreadable
            points = self.model_cache[local][0]
        else:
            if model_key(base_model).startswith(IMPORT_PREFIX):
                return  # missing imported base model already reported
            points = self.stock.attachment_points(base_model)
            if points is None:
                w = '%s: cannot read attachment points of base model %s to verify %r; inspect this attachment in a viewer' % (label, base_model, point)
                if w not in self.warns:
                    self.warns.append(w)
                return
        if not pt:
            pt = ('origin',)
        have = {tokens(p) for p in points}
        if pt not in have:
            # The engine also matches an attachment whose word set is the same in a different order
            # only through exact names in object data; do not accept a different point.
            self.fail('%s: attachment point %r is not present in base model %s (available: %s)' %
                      (label, point, base_model, ', '.join(dict.fromkeys(' '.join(tokens(p)) for p in points)) or 'none'))

    def script(self):
        parts = []
        for fn in ('war3map.j', 'scripts\\war3map.j', 'war3map.lua', 'scripts\\war3map.lua'):
            if fn in self.F:
                parts.append(strip_comments(self.F[fn].decode('utf8', 'replace'), lua=fn.endswith('.lua')))
        return '\n'.join(parts)

    def run(self):
        self.load_objects()
        self.check_models()
        self.check_object_refs()
        s = self.script()
        consts = {}
        for m in re.finditer(r'(?m)^\s*(?:(?:constant|local)\s+)?(?:string\s+)?(\w+)\s*(?:=\s*)("(?:\\.|[^"\\])*")\s*$', s):
            consts[m.group(1)] = literal(m.group(2), {})
        # Match declarations such as: local string x = "..."
        string_pat = r'"(?:\\.|[^"\\])*"'
        for m in re.finditer(string_pat + r"|\n", s):
            lit = m.group(0)
            if not lit.startswith('"'):
                continue
            p = literal(lit, consts)
            if not p:
                continue
            n = norm(p)
            # Ignore fragments used to build a path.
            tail = s[m.end():m.end() + 8].lstrip()
            head = s[max(0, m.start() - 8):m.start()].rstrip()
            if tail.startswith('+') or tail.startswith('..') or head.endswith('+') or head.endswith('..'):
                continue
            if n.startswith(IMPORT_PREFIX):
                if ASSET_EXT.search(n):
                    self.require_import(p, 'script', model=n.endswith(('.mdx', '.mdl')))
            elif n in self.F and ASSET_EXT.search(n) and not R.is_standard(n, R.is_campaign(self.raw)):
                self.require_import(p, 'script', model=n.endswith(('.mdx', '.mdl')))

        # Resolve statically created unit variables.
        create_names = ['CreateUnit', 'CreateUnitAtLoc', 'BlzCreateUnitWithSkin', 'CreateUnitAtLocByName']
        created = {}
        var_types = {}
        ambiguous = set()
        for name, args, pos in script_calls(s, create_names):
            if len(args) < 2:
                continue
            uid = rawcode(args[1])
            line_start = s.rfind('\n', 0, pos) + 1
            m = re.search(r'(?:\bset\s+|\blocal\s+unit\s+|\blocal\s+|^\s*)(\w+)\s*=\s*$', s[line_start:pos])
            if m:
                var = m.group(1)
                created[pos] = (var, uid)
                if uid:
                    var_types.setdefault(var, set()).add(uid)
                else:
                    ambiguous.add(var)
        # A variable assigned a non-creation value cannot be resolved safely.
        for var in list(var_types):
            assignments = re.findall(r'(?<![\w.])' + re.escape(var) + r'\s*=(?!=)\s*([^\n]*)', s)
            for a in assignments:
                if not any(a.lstrip().startswith(c + '(') for c in create_names):
                    ambiguous.add(var)

        def resolve_unit(expr, pos):
            expr = expr.strip()
            m = re.fullmatch(r'(\w+)\s*\(.*\)', expr, re.S)
            if m and m.group(1) in create_names:
                for _, args, _p in script_calls(expr, create_names):
                    if len(args) > 1:
                        uid = rawcode(args[1])
                        return [uid] if uid else []
            if expr in var_types and expr not in ambiguous:
                return sorted(var_types[expr])
            return []

        # Extra ability ownership through scripts and preplaced units.
        owners = {}
        unit_ids = set(self.obj.get('w3u', {}))
        for name, args, pos in script_calls(s, ['UnitAddAbility', 'BlzUnitAddAbility']):
            if len(args) >= 2:
                aid = rawcode(args[1])
                if aid:
                    for uid in resolve_unit(args[0], pos):
                        owners.setdefault(aid, set()).add(uid)

        uu = self.F.get('war3mapunits.doo')
        if uu:
            try:
                self.preplaced_abilities(uu, owners)
            except (ValueError, struct.error, IndexError) as e:
                # Placement parsing is supplementary; other checks validate this file.
                self.warns.append('could not read preplaced unit abilities: %s' % e)

        for uid in unit_ids:
            for aid in self.unit(uid)['abilities']:
                owners.setdefault(aid, set()).add(uid)

        abilities = self.obj.get('w3a', {})
        # Include stock abilities attached to custom units whose model changed: only persistent ones matter.
        if not self.stock.available() and (abilities or self.obj.get('w3h') or 'AddSpecialEffectTarget' in s):
            # Imported base models can still be verified without stock tables.
            needed = [v for v in unit_ids if 'umdl' not in self.obj['w3u'][v][1]]
            if owners and needed:
                self.warns.append('stock data unavailable; inherited stock unit and ability values may be incomplete')

        for aid, (base, f, custom) in abilities.items():
            persistent = self.persistent(aid)
            for art in ('atat', 'acat', 'asat'):
                if not persistent and art not in f:
                    point_ids = ATTACH['w3a'][art][0]
                    changed_point = any(p in f for p in point_ids)
                    changed_models = [uid for uid in owners.get(aid, ())
                                      if 'umdl' in self.unit(uid)['fields']]
                    if not changed_point and not (art == 'acat' and changed_models):
                        continue
                values = f.get(art)
                if values is None:
                    dv = self.stock.prof(base).get(ART_DEFAULT[art], '')
                    values = [(0, dv)]
                paths = []
                for _, v in values:
                    paths += csv(self.val(v))
                if not paths:
                    continue
                where = 'ability %s.%s' % (aid, art)
                for p in dict.fromkeys(paths):
                    self.require_import(p, where, model=True)
                    if persistent or art in ('atat', 'acat', 'asat'):
                        if persistent:
                            self.require_attachment_model(p, where)
                if persistent:
                    check = art == 'atat' or art == 'acat'
                else:
                    # Caster art is displayed on the ability owner. Target art of ordinary spells
                    # is displayed on other units, which cannot generally be determined statically.
                    check = art == 'acat'
                if not check:
                    continue
                targets = sorted(owners.get(aid, ()))
                if not persistent and art == 'acat':
                    explicit = art in f or any(p in f for p in ATTACH['w3a'][art][0])
                    if not explicit:
                        targets = [uid for uid in targets if 'umdl' in self.unit(uid)['fields']]
                for p in dict.fromkeys(paths):
                    for point in self.points_for('w3a', aid, art):
                        if targets:
                            for uid in targets:
                                self.validate_attachment(uid, p, point, where, persistent=persistent)
                        elif persistent and is_spell_effect(p):
                            self.fail('%s uses spell/buff-like effect %s as a permanent decorative attachment; use a physical model' % (where, p))

        # Buffs assigned to a persistent attachment are unusual; normal buffs describe real spells.
        # Still verify that any buff-provided attachment model under an import directory exists.
        for bid, (base, f, custom) in self.obj.get('w3h', {}).items():
            for art in ('ftat', 'fsat', 'feat'):
                for _, v in f.get(art, []):
                    for p in csv(v):
                        self.require_attachment_model(p, 'buff %s.%s' % (bid, art)) if norm(p).startswith(IMPORT_PREFIX) else None

        self.check_helper_functions(s, consts, resolve_unit)
        for name, args, pos in script_calls(s, ['AddSpecialEffectTarget', 'AddSpecialEffectTargetUnitBJ']):
            if len(args) < 3:
                continue
            if name == 'AddSpecialEffectTarget':
                ma, ua, pa = args[0], args[1], args[2]
            else:
                pa, ua, ma = args[0], args[1], args[2]
            model = literal(ma, consts)
            point = literal(pa, consts)
            if model is None:
                continue
            where = 'script %s line %d' % (name, s.count('\n', 0, pos) + 1)
            self.require_attachment_model(model, where)
            units = resolve_unit(ua, pos)
            persistent = self.script_persistent(s, pos, model)
            if point is not None:
                for uid in units:
                    self.validate_attachment(uid, model, point, where, persistent=persistent)
                if not units and persistent and is_spell_effect(model) and not self.helper_units(s, pos, ua):
                    self.fail('%s uses spell/buff-like effect %s as a permanent decorative attachment; use a physical model' % (where, model))
        return list(dict.fromkeys(self.errors))

    def index_script(self, s):
        if getattr(self, '_indexed', None) is s:
            return self._funcs
        funcs = {}
        for m in re.finditer(r'(?ms)^[ \t]*(?:constant[ \t]+)?function[ \t]+(\w+)[ \t]+takes[ \t]+(.*?)[ \t]*returns[ \t]+\w+[^\n]*\n(.*?)^[ \t]*endfunction\b', s):
            params = [x.strip().split()[-1] for x in m.group(2).split(',') if x.strip() and x.strip() != 'nothing']
            funcs[m.group(1)] = dict(name=m.group(1), params=params, start=m.start(3), end=m.end(3), lua=False)
        for m in re.finditer(r'(?m)^[ \t]*(?:local[ \t]+)?function[ \t]+([\w.:]+)[ \t]*\(([^)]*)\)', s):
            params = [x.strip() for x in m.group(2).split(',') if x.strip()]
            depth, end = 0, len(s)
            pat = r'"(?:\\.|[^"\\])*"' + r"|'(?:\\.|[^'\\])*'|\b(function|if|do|end|repeat|until)\b"
            for t in re.finditer(pat, s[m.start():]):
                w = t.group(1)
                if w in ('function', 'if', 'do', 'repeat'):
                    depth += 1
                elif w in ('end', 'until'):
                    depth -= 1
                    if depth == 0:
                        end = m.start() + t.start()
                        break
            funcs[m.group(1)] = dict(name=m.group(1), params=params, start=m.end(), end=end, lua=True)
        self._funcs = funcs
        self._indexed = s
        return funcs

    def enclosing_function(self, s, pos):
        best = None
        for f in self.index_script(s).values():
            if f['start'] <= pos <= f['end'] and (best is None or f['start'] >= best['start']):
                best = f
        return best or dict(name='', params=[], start=0, end=len(s), lua=False)

    def condition_units(self, s, cond, target, f, depth=0):
        """Unit types that a true condition establishes for the given unit expression."""
        if not cond or depth > 3:
            return set()
        cond, target = cond.strip(), target.strip()
        while cond.startswith('(') and cond.endswith(')'):
            d, whole = 0, True
            for i, ch in enumerate(cond):
                d += (ch == '(') - (ch == ')')
                if d == 0 and i < len(cond) - 1:
                    whole = False
                    break
            if not whole:
                break
            cond = cond[1:-1].strip()

        def logical(c, op):
            parts, d, start, i, quote = [], 0, 0, 0, None
            while i < len(c):
                ch = c[i]
                if quote:
                    if ch == '\\':
                        i += 1
                    elif ch == quote:
                        quote = None
                elif ch in ('"', "'"):
                    quote = ch
                elif ch == '(':
                    d += 1
                elif ch == ')':
                    d -= 1
                elif d == 0:
                    m = re.match(r'\s+' + op + r'\s+', c[i:])
                    if m:
                        parts.append(c[start:i])
                        i += len(m.group(0))
                        start = i
                        continue
                i += 1
            parts.append(c[start:])
            return parts

        ors = logical(cond, 'or')
        if len(ors) > 1:
            out = set()
            for part in ors:
                got = self.condition_units(s, part, target, f, depth)
                if not got:
                    return set()
                out |= got
            return out
        ands = logical(cond, 'and')
        if len(ands) > 1:
            found = [x for x in (self.condition_units(s, part, target, f, depth) for part in ands) if x]
            return set.intersection(*found) if found else set()

        te = re.escape(target)
        ident = r"(?:'(.{4})'|FourCC\(\s*['\"](.{4})['\"]\s*\))"
        aliases = [r'GetUnitTypeId\s*\(\s*' + te + r'\s*\)']
        body = s[f['start']:f['end']]
        for m in re.finditer(r'\b(\w+)\s*=\s*GetUnitTypeId\s*\(\s*' + te + r'\s*\)\s*(?:$|;)', body, re.M):
            alias = m.group(1)
            if len(re.findall(r'(?<![\w.])' + re.escape(alias) + r'\s*=(?!=)', body)) == 1:
                aliases.append(re.escape(alias))
        for al in aliases:
            m = re.fullmatch(al + r'\s*==\s*' + ident, cond) or re.fullmatch(ident + r'\s*==\s*' + al, cond)
            if m:
                return {m.group(1) or m.group(2)}

        m = re.fullmatch(r'(\w+)\s*\((.*)\)', cond, re.S)
        if m:
            pred = self.index_script(s).get(m.group(1))
            if pred and pred is not f:
                pb = s[pred['start']:pred['end']]
                rm = re.fullmatch(r'\s*return\s+(.*?)\s*;?\s*', pb, re.S)
                if rm:
                    for i, arg in enumerate(m.group(2).split(',')):
                        if arg.strip() == target and i < len(pred['params']):
                            return self.condition_units(s, re.sub(r'\s+', ' ', rm.group(1)), pred['params'][i], pred, depth + 1)
        return set()

    def helper_units(self, s, pos, target, depth=0):
        cache = getattr(self, '_helper_cache', None)
        if cache is None or cache[0] is not s:
            cache = (s, {})
            self._helper_cache = cache
        key = (pos, target, depth)
        if key not in cache[1]:
            cache[1][key] = self._helper_units(s, pos, target, depth)
        return cache[1][key]

    def _helper_units(self, s, pos, target, depth):
        f = self.enclosing_function(s, pos)
        target = target.strip()
        stack, guards = [], [[]]
        for line in s[f['start']:pos].splitlines():
            line = line.strip()
            if not line:
                continue
            inline = re.fullmatch(r'if\s+(.*?)\s+then\s+return(?:\s+[^;]*?)?\s+(?:endif|end);?', line)
            if inline:
                cond = inline.group(1).strip()
                g = set()
                if cond.startswith('not '):
                    g = self.condition_units(s, cond[4:].strip(), target, f)
                elif ('!=' in cond or '~=' in cond) and '==' not in cond:
                    g = self.condition_units(s, cond.replace('!=', '==').replace('~=', '=='), target, f)
                if g:
                    guards[-1].append(g)
                continue
            m = re.match(r'if\s+(.*?)\s+then\b', line)
            if m:
                rest = line[m.end():]
                closed = re.search(r'\bend(?:if)?\b\s*;?\s*$', rest) and (not f['lua'] or re.search(r'\bend\b\s*;?\s*$', rest))
                if not closed:
                    stack.append(['if', m.group(1)])
                    guards.append([])
                continue
            m = re.match(r'elseif\s+(.*?)\s+then\b', line)
            if m and stack and stack[-1][0] == 'if':
                stack[-1][1] = m.group(1)
                guards[-1] = []
                continue
            if re.fullmatch(r'else\s*;?', line):
                if stack and stack[-1][0] == 'if':
                    stack[-1][1] = None
                    guards[-1] = []
                continue
            if re.fullmatch(r'(?:end|endif|endloop)\s*;?', line):
                if stack:
                    stack.pop()
                    guards.pop()
                continue
            if re.fullmatch(r'loop\s*', line) or (f['lua'] and re.match(r'(?:for|while)\b.*\bdo\b', line)):
                stack.append(['loop', None])
                guards.append([])

        constraints = [self.condition_units(s, c, target, f) for kind, c in stack if kind == 'if' and c]
        for gs in guards:
            constraints.extend(gs)
        constraints = [c for c in constraints if c]
        if constraints:
            return sorted(set.intersection(*constraints))

        if depth < 2 and f['name'] and target in f['params']:
            idx = f['params'].index(target)
            units = set()
            creators = ['CreateUnit', 'CreateUnitAtLoc', 'BlzCreateUnitWithSkin', 'CreateUnitAtLocByName']
            for _, args, cp in script_calls(s, [re.escape(f['name'])]):
                if idx >= len(args):
                    continue
                arg = args[idx].strip()
                source = arg
                if re.fullmatch(r'\w+', arg):
                    cf = self.enclosing_function(s, cp)
                    assigns = list(re.finditer(r'(?<![\w.])' + re.escape(arg) + r'\s*=(?!=)\s*([^\n;]+)', s[cf['start']:cp]))
                    source = assigns[-1].group(1).strip() if assigns else ''
                    if not any(source.startswith(c + '(') for c in creators):
                        units.update(self.helper_units(s, cp, arg, depth + 1))
                        continue
                for _, ca, _ in script_calls(source, creators):
                    uid = rawcode(ca[1]) if len(ca) > 1 else None
                    if uid:
                        units.add(uid)
            return sorted(units)
        return []

    @staticmethod
    def destroys_expr(body, expr, d):
        want = re.sub(r'\s+', '', expr)
        for name, args, _ in script_calls(body, [re.escape(n) for n in d]):
            for i in d.get(name, ()):
                if i < len(args) and re.sub(r'\s+', '', args[i]) == want:
                    return True
        return False

    def destroyer_functions(self, s):
        if getattr(self, '_destroy_for', None) is s:
            return self._destroyers
        d = {n: {0} for n in ('DestroyEffect', 'DestroyEffectBJ', 'RemoveEffectBJ',
                              'DestroyEffectAfterTimeBJ', 'RemoveEffectAfterTimeBJ',
                              'BlzDestroyEffectTimed', 'DestroyEffectTimed', 'RemoveEffect')}
        funcs = self.index_script(s)
        for _ in range(3):
            changed = False
            pat = re.compile(r'\b(?:' + '|'.join(re.escape(n) for n in d) + r')\s*\(')
            for name, f in funcs.items():
                body = s[f['start']:f['end']]
                if not f['params'] or not pat.search(body):
                    continue
                for i, param in enumerate(f['params']):
                    if i not in d.get(name, set()) and self.destroys_expr(body, param, d):
                        d.setdefault(name, set()).add(i)
                        changed = True
            if not changed:
                break
        self._destroy_for = s
        self._destroyers = d
        return d

    def hashtable_destroyed(self, s, name, args):
        if name == 'SaveEffectHandle' and len(args) >= 4:
            table, child = args[0].strip(), args[2].strip()
        elif name == 'SaveEffectHandleBJ' and len(args) >= 4:
            table, child = args[3].strip(), args[1].strip()
        else:
            return False
        d = self.destroyer_functions(s)

        def matches(load):
            for ln, la, _ in script_calls(load, ['LoadEffectHandle', 'LoadEffectHandleBJ']):
                if ln == 'LoadEffectHandle' and len(la) >= 3:
                    if la[0].strip() == table and (la[2].strip() == child or not re.fullmatch(r'-?\d+', la[2].strip())):
                        return True
                if ln == 'LoadEffectHandleBJ' and any(x.strip() == table for x in la):
                    return True
            return False

        for fn, la, _ in script_calls(s, [re.escape(n) for n in d]):
            for i in d.get(fn, set()):
                if i < len(la) and 'LoadEffectHandle' in la[i] and matches(la[i]):
                    return True
        for m in re.finditer(r'(?<![\w.])(\w+(?:\[[^\]]+\])?)\s*=\s*(LoadEffectHandle\w*\s*\([^\n]*\))', s):
            if matches(m.group(2)):
                f = self.enclosing_function(s, m.start())
                if self.destroys_expr(s[m.end():f['end']], m.group(1), d):
                    return True
        return False

    def script_persistent(self, s, pos, model):
        """True only for a retained script effect; destroyed and timed effects are temporary."""
        cache = getattr(self, '_persistent_cache', None)
        if cache is None or cache[0] is not s:
            cache = (s, {})
            self._persistent_cache = cache
        if pos not in cache[1]:
            cache[1][pos] = self._script_persistent(s, pos, model)
        return cache[1][pos]

    def _script_persistent(self, s, pos, model):
        d = self.destroyer_functions(s)
        f = self.enclosing_function(s, pos)
        # A statement starts after the previous line or semicolon.
        start = max(s.rfind('\n', 0, pos), s.rfind(';', 0, pos)) + 1
        ends = [x for x in (s.find('\n', pos), s.find(';', pos)) if x >= 0]
        end = min(ends) if ends else len(s)
        before = s[start:pos]
        inline = re.search(r'(\w+)\s*\(\s*$', before)
        if inline and 0 in d.get(inline.group(1), set()):
            return False

        statement = s[start:end]
        wrapped = list(script_calls(statement, ['SaveEffectHandle', 'SaveEffectHandleBJ'] + [re.escape(n) for n in d]))
        call = s[pos:end].strip()
        for name, args, cp in wrapped:
            for i, arg in enumerate(args):
                a = arg.strip()
                if a.startswith(('AddSpecialEffectTarget(', 'AddSpecialEffectTargetUnitBJ(',
                                 'AddSpecialEffectTarget (', 'AddSpecialEffectTargetUnitBJ (')):
                    if name.startswith('SaveEffectHandle') and self.hashtable_destroyed(s, name, args):
                        return False
                    if i in d.get(name, set()):
                        return False

        m = re.search(r'(\w+(?:\s*\[[^\]]+\])?)\s*=\s*$', before)
        var = m.group(1) if m else None
        bj = s[pos:].startswith('AddSpecialEffectTargetUnitBJ')
        after = s[end:f['end']] if f['end'] >= end else s[end:]
        if bj and not var:
            var = 'bj_lastCreatedEffect'
        if var:
            base = var.split('[')[0].strip()
            # Limit local tracking to the lifetime before the next non-null assignment.
            segment = after
            for am in re.finditer(r'(?<![\w.])' + re.escape(var) + r'\s*=(?!=)\s*([^\n;]*)', after):
                if am.group(1).strip() not in ('null', 'nil'):
                    segment = after[:am.start()]
                    break
            exprs = [var] + (['GetLastCreatedEffectBJ()', 'bj_lastCreatedEffect'] if bj else [])
            for e in exprs:
                if self.destroys_expr(segment, e, d):
                    return False
            for name, args, _ in script_calls(segment, ['SaveEffectHandle', 'SaveEffectHandleBJ']):
                if any(a.strip() in exprs for a in args) and self.hashtable_destroyed(s, name, args):
                    return False
            body = s[f['start']:f['end']]
            local = base in f['params'] or re.search(r'\blocal\s+(?:\w+\s+)?' + re.escape(base) + r'\b', body)
            if not local:
                for e in exprs:
                    if self.destroys_expr(s, e, d):
                        return False
                # Cleanup functions may iterate an effect array with another index.
                if '[' in var:
                    for name, args, _ in script_calls(s, [re.escape(n) for n in d]):
                        for i in d.get(name, set()):
                            if i < len(args) and re.fullmatch(re.escape(base) + r'\s*\[[^\]]+\]', args[i].strip()):
                                return False
        if re.search(r'\breturn\s+$', before) and f['name']:
            callers = list(script_calls(s, [re.escape(f['name'])]))
            destroyed = 0
            for _, _, cp in callers:
                ls = s.rfind('\n', 0, cp) + 1
                cb = s[ls:cp]
                im = re.search(r'(\w+)\s*\(\s*$', cb)
                am = re.search(r'(\w+)\s*=\s*$', cb)
                if im and 0 in d.get(im.group(1), set()):
                    destroyed += 1
                elif am:
                    cf = self.enclosing_function(s, cp)
                    if self.destroys_expr(s[cp:cf['end']], am.group(1), d):
                        destroyed += 1
            if callers and destroyed == len(callers):
                return False
        # An effect attached to a unit with timed life disappears with that unit.
        endline = s.find('\n', pos)
        endline = len(s) if endline < 0 else endline
        target = None
        for name, args, cp in script_calls(s[pos:endline], ['AddSpecialEffectTarget', 'AddSpecialEffectTargetUnitBJ']):
            if len(args) >= 3:
                target = args[1 if name == 'AddSpecialEffectTarget' else 1].strip()
            break
        if target and self.timed_target(s, pos, target):
            return False
        return True

    def timed_target(self, s, pos, target):
        f = self.enclosing_function(s, pos)
        funcs = self.index_script(s)
        removal = ['UnitApplyTimedLife', 'RemoveUnit', 'UnitApplyTimedLifeBJ', 'KillUnit', 'SetUnitLifeBJ']

        def creates_timed(expr, depth=0):
            m = re.match(r'(\w+)\s*\(', expr.strip())
            if not m:
                return False
            h = funcs.get(m.group(1))
            if not h:
                return False
            body = s[h['start']:h['end']]
            return bool(re.search(r'\b(?:UnitApplyTimedLife|UnitApplyTimedLifeBJ)\s*\(', body)) and \
                   len(re.findall(r'\bCreateUnit\w*\s*\(|\bBlzCreateUnitWithSkin\s*\(', body)) >= 1

        if creates_timed(target):
            return True
        if not re.fullmatch(r'\w+(?:\[[^\]]+\])?', target):
            return False
        before = s[f['start']:pos]
        assigns = list(re.finditer(r'(?<![\w.])' + re.escape(target) + r'\s*=(?!=)\s*([^\n;]+)', before))
        start = f['start'] + assigns[-1].start() if assigns else f['start']
        if assigns and creates_timed(assigns[-1].group(1)):
            return True
        after = s[start:f['end']]
        # Stop at a later reassignment to another unit.
        later = re.search(r'(?<![\w.])' + re.escape(target) + r'\s*=(?!=)\s*([^\n;]+)', s[pos:f['end']])
        if later:
            after = s[start:pos + later.start()]
        tr = re.escape(target)
        if re.search(r'\b(?:UnitApplyTimedLife|UnitApplyTimedLifeBJ)\s*\(\s*' + tr + r'\s*,', after):
            return True
        # Removed shortly after creation in the same block.
        after_call = s[pos:f['end']]
        if later:
            after_call = s[pos:pos + later.start()]
        block = re.split(r'(?m)^\s*(?:elseif\b|else\b|endif\b)', after_call, maxsplit=1)[0]
        if re.search(r'\b(?:RemoveUnit|KillUnit)\s*\(\s*' + tr + r'\s*\)', block):
            return True
        return False

    def check_helper_functions(self, s, consts, resolve_unit):
        """Check attachments whose target is identified by conditions in the enclosing script."""
        for name, args, pos in script_calls(s, ['AddSpecialEffectTarget', 'AddSpecialEffectTargetUnitBJ']):
            if len(args) < 3:
                continue
            if name == 'AddSpecialEffectTarget':
                ma, ua, pa = args[:3]
            else:
                pa, ua, ma = args[0], args[1], args[2]
            model, point = literal(ma, consts), literal(pa, consts)
            if model is None or point is None or resolve_unit(ua, pos):
                continue
            units = self.helper_units(s, pos, ua)
            f = self.enclosing_function(s, pos)
            where = 'script %s in %s' % (name, f['name'] or 'main')
            persistent = self.script_persistent(s, pos, model)
            for uid in units:
                self.validate_attachment(uid, model, point, where, persistent=persistent)

    def preplaced_abilities(self, b, owners):
        if len(b) < 16:
            raise ValueError('truncated war3mapUnits.doo')
        sub, n = struct.unpack_from('<ii', b, 8)
        errors = []
        for skin in ((True, False) if sub >= 11 else (False,)):
            try:
                found = {}
                o = 16

                def take(k):
                    nonlocal o
                    if k < 0 or o + k > len(b):
                        raise ValueError('truncated')
                    x = b[o:o + k]
                    o += k
                    return x

                def i():
                    return struct.unpack('<i', take(4))[0]

                def cnt():
                    v = i()
                    if v < 0 or v > len(b):
                        raise ValueError('invalid count')
                    return v

                for _ in range(n):
                    uid = take(4).decode('latin1')
                    take(4 + 12 + 4 + 12)
                    if skin:
                        take(4)
                    take(1 + 4 + 2)
                    take(4 * 3)       # hit points, mana, item table
                    for _d in range(cnt()):
                        take(8 * cnt())   # dropped item set
                    take(4 + 4 + 4)   # gold, acquisition, hero level
                    take(12)          # hero stats
                    take(8 * cnt())   # inventory
                    for _a in range(cnt()):
                        aid = take(4).decode('latin1')
                        take(8)
                        found.setdefault(aid, set()).add(uid)
                    rf = i()
                    if rf == 0:
                        take(4)
                    elif rf == 1:
                        take(8)
                    elif rf == 2:
                        take(8 * cnt())
                    else:
                        raise ValueError('unknown random flag')
                    take(12)
                if o != len(b):
                    raise ValueError('unexpected trailing data')
                for aid, us in found.items():
                    owners.setdefault(aid, set()).update(us)
                return
            except (ValueError, struct.error, IndexError) as e:
                errors.append(e)
        raise ValueError(str(errors[-1]) if errors else 'unreadable')


def check_data(data, stock=None, shared=None, depth=0):
    stock = stock or Stock()
    try:
        files, errors = read_archive(data)
    except Exception as e:
        return ['cannot read map archive: %s' % e], []
    c = Checker(files, stock=stock, campaign_shared=shared)
    fails = list(errors) + c.run()
    warns = list(c.warns)
    if R.is_campaign(files):
        shared_files = {k: v for k, v in c.F.items() if k in c.registered}
        for name, b in files.items():
            if name.lower().endswith(('.w3x', '.w3m')):
                if depth >= 1:
                    fails.append('%s: nested campaign map is too deeply nested' % name)
                    continue
                sub, sw = check_data(b, stock=stock, shared=shared_files, depth=depth + 1)
                fails += ['%s: %s' % (name, e) for e in sub]
                warns += ['%s: %s' % (name, e) for e in sw]
    return list(dict.fromkeys(fails)), warns


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('map')
    ap.add_argument('--offline', action='store_true', help='do not download stock models that are not cached')
    ap.add_argument('--fix-copy', metavar='OUT', help='write a new copy with all present imported files registered')
    a = ap.parse_args(argv)
    if a.fix_copy:
        if os.path.exists(a.fix_copy):
            print('FAIL output already exists: %s; choose a new file' % a.fix_copy)
            return 1
        try:
            with open(a.map, 'rb') as f:
                data = f.read()
            files, errors = read_archive(data)
            if errors:
                raise ValueError('; '.join(errors))
            changed = R.register(files)
            o = data.find(b'MPQ\x1a')
            from mpq import write_mpq
            write_mpq(a.fix_copy, {k: v for k, v in files.items() if R.norm(k) not in ('(listfile)', '(attributes)', '(signature)')},
                      prefix=data[:o] if o > 0 else b'', raw=True)
            print('wrote %s; registered or repaired %d import(s)' % (a.fix_copy, len(changed)))
        except Exception as e:
            print('FAIL cannot write fixed copy: %s' % e)
            return 1
        target = a.fix_copy
    else:
        target = a.map
    try:
        with open(target, 'rb') as f:
            data = f.read()
        fails, warns = check_data(data, stock=Stock(offline=a.offline))
    except Exception as e:
        fails, warns = ['cannot check map: %s' % e], []
    for w in warns:
        print('WARN', w)
    for e in fails:
        print('FAIL', e)
    print('check_imports_registered: %s (%d FAIL)' % ('FAIL' if fails else 'OK', len(fails)))
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
