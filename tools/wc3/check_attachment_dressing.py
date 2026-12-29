#!/usr/bin/env python3
"""Block custom Warcraft III attachments at points the unit, hero or building model does not have (WC3-ATTACHMENT-DRESSING).

Checks persistent attachments on the owner: Sphere abilities (Asph, Asp1-Asp6 and clones) and Aasl dummy auras,
on custom and modified units, heroes and buildings. Unchanged stock pairings pass. Imported models in the map are
read directly; stock models come from data/wc3/attachment_points.json.
  FAIL  attachment point missing from the model, missing or invalid attachment model, empty attachment count,
        a dressing ability with gameplay effects or a visible button, duplicate attachment on one object,
        a dressing ability placed only in hero abilities (uhab), or a building without dressing in a dressed race
  WARN  the model's attachment points are unknown; verify that object in the showcase
Building audit: every building of an adjacent race_*.json is audited when the race uses attachment dressing or the
design note declares it. A design note can also declare objects:
  ATTACHMENT_DRESSING <id,id,...> :: <theme matching the icons>
Usage: check_attachment_dressing.py MAP.w3x|pack_dir [...] [--race RACE.json] [--design-note FILE]
       check_attachment_dressing.py --points UNIT_ID|model [--map MAP.w3x]
       check_attachment_dressing.py --stock
       check_attachment_dressing.py SOURCE.w3x --showcase OUT.json [--race RACE.json ...]
Exit code: 0 = pass (possibly with WARN), 1 = blocked. Static check; inspect the result in game.
"""
import argparse
import copy
import glob
import json
import math
import os
import re
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
sys.path[:0] = [HERE, os.path.join(ROOT, 'tools', 'lib', 'wc3')]
import check_attack_sounds as S

LOOKUP = os.path.join(ROOT, 'data', 'wc3', 'attachment_points.json')
SUFFIX = '(attachment)'
ATTACH = ['ata%d' % i for i in range(6)]
rb = S.rb
key = S.model_key


def clean(v):
    return S.clean(v)


def ids(v):
    return [x.strip() for x in clean(v).split(',') if x.strip() and x.strip() not in ('_', '-')]


def num(v, default=0.0):
    try:
        f = float(v)
        return f if math.isfinite(f) else default
    except (TypeError, ValueError):
        return default


def words(v):
    s = re.sub(r'ref\d*\s*$', '', str(v or '').strip().lower()).strip()
    s = re.sub(r'ref\s+\d+\s*$', '', s).strip()
    return [w for w in re.split(r'[\s,\-]+', s) if w and w != 'ref']


def canonical(name):
    """Model attachment name -> comma-separated point used by the object editor."""
    return ','.join(words(name))


def matches(point, available):
    want = words(point)
    if not want:
        return False
    for a in available:
        have = words(a)
        if all(w in have for w in want):
            return True
    return False


def model_points(data):
    """Strictly read attachment names from MDX or MDL. Raises ValueError for unreadable models."""
    if data[:4] == b'MDLX':
        out = []
        o = 4
        while o + 8 <= len(data):
            tag = data[o:o + 4]
            n = struct.unpack_from('<I', data, o + 4)[0]
            start, end = o + 8, o + 8 + n
            if end > len(data):
                raise ValueError('truncated MDX chunk')
            if tag == b'ATCH':
                k = start
                while k < end:
                    if k + 88 > end:
                        raise ValueError('truncated MDX attachment')
                    size = struct.unpack_from('<I', data, k)[0]
                    if size < 88 or k + size > end:
                        raise ValueError('invalid MDX attachment')
                    out.append(data[k + 8:k + 88].split(b'\0')[0].decode('latin1').strip())
                    k += size
            o = end
        if o != len(data):
            raise ValueError('trailing bytes in MDX model')
        return out
    text = data.decode('latin1', 'replace')
    if not re.search(r'^\s*(Version|Model)\b', text, re.M):
        raise ValueError('not an MDX or MDL model')
    text = re.sub(r'//[^\n]*', '', text)
    return [m.group(1).strip() for m in re.finditer(r'\bAttachment\s+"([^"]+)"', text, re.I)]


def stock_root():
    env = os.environ.get('WC3_STOCK_DATA')
    roots = [env] if env else [os.path.join(ROOT, 'external', 'wc3data', 'warpack-stock-data-0.0.1', 'data')]
    for r in roots:
        if r and not os.path.isabs(r) and not os.path.isdir(r):
            r = os.path.join(ROOT, r)
        if r and os.path.isdir(r) and S.find_ci(r, 'units/unitskin.txt'):
            return r
        if env:
            raise FileNotFoundError('WC3_STOCK_DATA does not contain units/unitskin.txt: %s' % env)
    return None


def footprint(pathtex):
    m = re.search(r'(\d+)x(\d+)', str(pathtex or ''), re.I)
    return [int(m.group(1)) * 32, int(m.group(2)) * 32] if m else [0, 0]


def read_stock(root):
    def req(rel):
        p = S.find_ci(root, rel)
        if not p:
            raise FileNotFoundError(os.path.join(root, rel))
        return S.rb(p)

    def lower(t):
        return {k: {str(a).lower(): b for a, b in v.items()} for k, v in t.items()}

    bal = lower(S.read_slk(req('units/unitbalance.slk')))
    ud = lower(S.read_slk(req('units/unitdata.slk')))
    ua = lower(S.read_slk(req('units/unitabilities.slk')))
    profiles = {}
    for p in sorted(glob.glob(os.path.join(root, 'units', '*unitfunc.txt'))) + [S.find_ci(root, 'units/unitskin.txt')]:
        for u, vals in S.read_ini(S.rb(p)).items():
            profiles.setdefault(u, {}).update(vals)
    units = {}
    for u in sorted(set(bal) | set(profiles)):
        if len(u) != 4:
            continue
        p, b, d = profiles.get(u, {}), bal.get(u, {}), ud.get(u, {})
        ab = ua.get(u, {})
        # Keep only fields that matter; every unit is a small list.
        scale = num(p.get('legacymodelscale', p.get('modelscale', 1)), 1.0)
        units[u] = [clean(p.get('file')), clean(ab.get('abillist')), clean(ab.get('heroabillist')),
                    1 if b.get('isbldg') == '1' else 0, clean(d.get('pathtex')),
                    num(b.get('collision')), scale]
    ad = S.read_slk(req('units/abilitydata.slk'))
    ap = {}
    for p in sorted(glob.glob(os.path.join(root, 'units', '*abilityfunc.txt'))) + [S.find_ci(root, 'units/abilityskin.txt')]:
        for u, vals in S.read_ini(S.rb(p)).items():
            ap.setdefault(u, {}).update(vals)
    abilities = {}
    for a, r in sorted(ad.items()):
        code = r.get('code') or a
        if code not in ('Asph', 'Aasl'):
            continue
        p = ap.get(a, {})
        d = {'code': code, 'atat': clean(p.get('targetart')), 'atac': int(num(p.get('targetattachcount'), 1))}
        for i, f in enumerate(ATTACH):
            d[f] = clean(p.get('targetattach' + (str(i) if i else '')))
        d.update({'Slo1': num(r.get('DataA1')), 'Slo2': num(r.get('DataB1')),
                  'aare': num(r.get('Area1')), 'abuf': clean(r.get('BuffID1')),
                  'atar': clean(r.get('targs1')), 'alev': int(num(r.get('levels'), 1)),
                  'abpy': int(num(p.get('buttonpos', '').split(',')[1], 0)) if ',' in p.get('buttonpos', '') else 0,
                  'aher': int(num(r.get('hero')))})
        abilities[a] = d
    return {'units': units, 'abilities': abilities}


class Data:
    def __init__(self, lookup=None, use_stock=True):
        self.index = copy.deepcopy(lookup) if lookup is not None else json.loads(rb(LOOKUP))
        self.models = self.index.get('models', {})
        self.units = self.index.get('units', {})
        self.abilities = self.index.get('abilities', {})
        root = stock_root() if use_stock else None
        if root:
            live = read_stock(root)
            self.units, self.abilities = live['units'], live['abilities']


def parse(data, levels=False):
    """Parse object data v1-v3 into {id: (base, {field: {level: value}})}."""
    if not data:
        return []
    p = 0

    def take(n):
        nonlocal p
        if n < 0 or p + n > len(data):
            raise ValueError('truncated object data')
        b = data[p:p + n]
        p += n
        return b

    def integer():
        return struct.unpack('<i', take(4))[0]

    ver = integer()
    if ver not in (1, 2, 3):
        raise ValueError('unsupported object data version %d' % ver)
    out = []
    for _ in range(2):
        count = integer()
        if count < 0:
            raise ValueError('invalid object count')
        for _ in range(count):
            orig = take(4).decode('latin1')
            new = take(4).decode('latin1')
            uid = new if new != '\0' * 4 else orig
            nsets = integer() if ver >= 3 else 1
            if nsets < 0:
                raise ValueError('invalid variation count')
            sets = []
            for _s in range(nsets):
                if ver >= 3:
                    take(4)
                mods = {}
                k = integer()
                if k < 0:
                    raise ValueError('invalid modification count')
                for _m in range(k):
                    fid = take(4).decode('latin1')
                    typ = integer()
                    lv = 0
                    if levels:
                        lv = integer()
                        take(4)
                    if typ == 3:
                        e = data.find(b'\0', p)
                        if e < 0:
                            raise ValueError('unterminated object string')
                        v = take(e - p + 1)[:-1].decode('utf8', 'replace')
                    elif typ in (0, 1, 2):
                        v = struct.unpack('<i' if typ == 0 else '<f', take(4))[0]
                    else:
                        raise ValueError('unknown object field type %d' % typ)
                    take(4)
                    mods.setdefault(fid, {})[lv] = v
                sets.append(mods)
            if not sets:
                out.append([uid, orig, {}])
            for mods in sets:
                merged = copy.deepcopy(sets[0])
                for f, vals in mods.items():
                    merged.setdefault(f, {}).update(vals)
                out.append([uid, orig, merged])
    if p != len(data):
        raise ValueError('trailing bytes in object data')
    return out


def first(mods, f, default=None):
    v = mods.get(f)
    if not v:
        return default
    return v[min(v)]


class Pack:
    """Map archive, directory, or an in-memory {archive path: bytes} dictionary."""
    def __init__(self, path):
        self.path = path
        self.files = None
        if isinstance(path, dict):
            self.files = {k.replace('/', '\\').lower(): v for k, v in path.items() if isinstance(v, (bytes, bytearray))}
            self.inner = None
        else:
            self.inner = S.Pack(path)

    def read(self, name):
        if self.files is not None:
            return self.files.get(name.replace('/', '\\').lower())
        return self.inner.read(name)

    def model(self, path):
        k = key(path)
        if not k:
            return None
        for ext in ('.mdx', '.mdl'):
            b = self.read(k + ext)
            if b is not None:
                return b
        return None


def wts(data):
    if not data:
        return {}
    text = data.decode('utf8', 'replace').lstrip('\ufeff')
    return {m.group(1): m.group(2).strip('\r\n') for m in
            re.finditer(r'STRING\s+(\d+)[^\n]*\n\s*\{\s*\n(.*?)\n\s*\}', text, re.S)}


class Checker:
    def __init__(self, data, pack):
        self.d = data
        self.pack = pack
        self.findings = []
        self.strings = wts(pack.read('war3map.wts'))
        self.abil = self.merge('war3map.w3a', 'war3mapSkin.w3a', True)
        self.unit_entries = self.merge('war3map.w3u', 'war3mapSkin.w3u', False)
        self.units = {}
        self.point_cache = {}

    def resolve(self, v):
        if isinstance(v, str):
            m = re.fullmatch(r'TRIGSTR_(\d+)', v.strip())
            if m:
                for k, s in self.strings.items():
                    if int(k) == int(m.group(1)):
                        return s
        return v

    def merge(self, main, skin, levels):
        a = parse(self.pack.read(main), levels)
        b = parse(self.pack.read(skin), levels)
        used = set()
        for e in a:
            merged = copy.deepcopy(e[2])
            for i, s in enumerate(b):
                if s[0] == e[0]:
                    used.add(i)
                    for f, vals in s[2].items():
                        merged.setdefault(f, {}).update(vals)
            e[2] = merged
        a += [s for i, s in enumerate(b) if i not in used]
        out = {}
        for uid, base, mods in a:
            mods = {f: {lv: self.resolve(v) for lv, v in vals.items()} for f, vals in mods.items()}
            out.setdefault(uid, []).append((base, mods))
        return out

    def fail(self, msg):
        if ('FAIL', msg) not in self.findings:
            self.findings.append(('FAIL', msg))

    def warn(self, msg):
        if ('WARN', msg) not in self.findings:
            self.findings.append(('WARN', msg))

    def ability(self, aid):
        """Effective persistent attachment ability, or None."""
        base, mods = aid, {}
        if aid in self.abil:
            base, mods = self.abil[aid][0]
        stock = self.d.abilities.get(base)
        if stock is None:
            return None
        d = copy.deepcopy(stock)
        for f, vals in mods.items():
            d[f] = vals[min(vals)]
        d['_mods'] = mods
        d['_changed'] = aid in self.abil
        d['_new'] = aid != base
        d['id'] = aid
        return d

    def unit(self, uid, base=None, mods=None):
        if mods is None:
            if uid in self.unit_entries:
                base, mods = self.unit_entries[uid][0]
            else:
                base, mods = uid, {}
        st = self.d.units.get(base)
        if st is None:
            st = self.d.units.get(uid, ['', '', '', 0, '', 0, 1])
        model = first(mods, 'umdl', st[0])
        pathtex = first(mods, 'upat', st[4])
        return dict(id=uid, base=base, model=clean(model),
                    abilities=list(dict.fromkeys(ids(first(mods, 'uabi', st[1])))),
                    hero=list(dict.fromkeys(ids(first(mods, 'uhab', st[2])))),
                    building=bool(int(num(first(mods, 'ubdg', st[3])))),
                    pathtex=clean(pathtex), collision=num(first(mods, 'ucol', st[5])),
                    scale=num(first(mods, 'usca', st[6]), 1.0), mods=mods)

    def points(self, model):
        k = key(model)
        if k in self.point_cache:
            return self.point_cache[k]
        b = self.pack.model(k)
        result = None
        if b is not None:
            try:
                result = model_points(b)
            except (ValueError, struct.error) as e:
                self.fail('model %s cannot be read: %s' % (model, e))
                result = []
        elif k in self.d.models:
            result = self.d.models[k]
        self.point_cache[k] = result
        return result

    def art_missing(self, art):
        k = key(art)
        if self.pack.model(k) is not None or k in self.d.models:
            return False
        if k.startswith('war3mapimported\\') or k.startswith('war3mapimported'):
            return True
        lf = os.path.join(ROOT, 'external', 'wc3data', 'listfile.txt')
        if os.path.isfile(lf):
            if not hasattr(self, '_listfile'):
                self._listfile = set()
                with open(lf, encoding='utf8', errors='replace') as f:
                    for line in f:
                        if ':' in line:
                            line = line.split(':', 1)[1]
                        line = line.strip().lower()
                        if line.endswith(('.mdx', '.mdl')):
                            self._listfile.add(key(line))
            return k not in self._listfile
        return None

    @staticmethod
    def dressing(a):
        return bool(a and a['code'] == 'Aasl' and str(a.get('ansf', '')).strip().lower() == SUFFIX)

    def attachments(self, a):
        arts = [x.strip() for x in str(a.get('atat') or '').split(',') if clean(x)]
        count = int(num(a.get('atac'), 1))
        if not arts:
            return []
        if count <= 0:
            return [(arts[0], '')]
        out = []
        for i in range(min(count, 6)):
            point = clean(a.get(ATTACH[i])) or 'origin'
            out.append((arts[i] if i < len(arts) else arts[0], point))
        return out

    def unchanged(self, u, aid):
        """True when this owner/ability pairing is exactly the stock one."""
        st = self.d.units.get(u['id'])
        if not st or u['base'] != u['id']:
            return False
        if key(u['model']) != key(st[0]):
            return False
        if aid not in ids(st[1]) + ids(st[2]):
            return False
        return not (aid in self.abil and any(
            set(mods) & set(['atat', 'atac', 'ansf', 'Slo1', 'Slo2', 'aare', 'abuf', 'atar', 'alev', 'abpy', 'aher'] + ATTACH)
            for _b, mods in self.abil[aid]))

    def check_decoration(self, a):
        aid = a['id']
        mods = a['_mods']

        def vals(f):
            v = mods.get(f)
            return list(v.values()) if v else [a.get(f)]

        problems = []
        for f in ('Slo1', 'Slo2'):
            if any(abs(num(v, 999)) > 1e-6 for v in vals(f)):
                problems.append('%s must be 0' % f)
        if any(num(v, 999) > 1 for v in vals('aare')):
            problems.append('aare must be at most 1')
        if any(clean(v) for v in vals('abuf')):
            problems.append('abuf must be empty')
        if any(clean(v).lower() not in ('', 'none') for v in vals('atar')):
            problems.append('atar must be none')
        if int(num(a.get('abpy'))) != -11:
            problems.append('button must be hidden (abpy=-11)')
        if int(num(a.get('alev'), 0)) != 1:
            problems.append('alev must be 1')
        if int(num(a.get('aher'), 0)) != 0:
            problems.append('aher must be 0')
        for f in ('acat', 'asat', 'aeat', 'aaea'):
            if clean(a.get(f)):
                problems.append('%s must be empty' % f)
        if problems:
            self.fail('attachment ability %s is not a hidden effect-free decoration: %s' % (aid, '; '.join(problems)))

    def check_unit(self, u, extra=()):
        uid = u['id']
        seen = {}
        valid = []
        for aid in u['hero']:
            a = self.ability(aid)
            if self.dressing(a):
                self.fail('%s: dressing ability %s is in hero abilities (uhab); put it in normal abilities (uabi)' % (uid, aid))
        for aid in list(dict.fromkeys(u['abilities'] + [x for x in u['hero']] + list(extra))):
            a = self.ability(aid)
            if not a or self.unchanged(u, aid):
                continue
            deco = self.dressing(a)
            if deco:
                self.check_decoration(a)
                arts = [x.strip() for x in str(a.get('atat') or '').split(',') if clean(x)]
                if len(arts) != 1 or int(num(a.get('atac'), 0)) != 1:
                    self.fail('%s: dressing ability %s must show exactly one model at one point; use one ability per attachment' % (uid, aid))
                    if not arts:
                        continue
            pts = self.attachments(a)
            if a['code'] == 'Asph' and not pts:
                continue
            if deco or a['_changed']:
                count = int(num(a.get('atac'), 1))
                if pts and not 1 <= count <= 6:
                    self.fail('%s: attachment ability %s has Target Attachment Count %d; expected 1 to 6' % (uid, aid, count))
                    continue
            ok = True
            for art, point in pts:
                available = self.points(u['model'])
                if available is None:
                    self.warn('%s: attachment points of model %s are unknown; verify ability %s at %s in the showcase'
                              % (uid, u['model'] or '(none)', aid, point))
                elif not matches(point, available):
                    ok = False
                    self.fail("%s: ability %s attaches %s at '%s', which model %s does not have (available: %s) - "
                              "use objdata.attachment_ability with an existing point"
                              % (uid, aid, art, point, u['model'], ', '.join(dict.fromkeys(canonical(x) for x in available)) or 'none'))
                if deco or a['_changed']:
                    missing = self.art_missing(art)
                    if missing:
                        ok = False
                        self.fail('%s: ability %s uses attachment model %s, which is neither in the map nor in the stock game data'
                                  % (uid, aid, art))
                if deco:
                    sig = (key(art), tuple(sorted(words(point))))
                    if sig in seen:
                        self.fail('%s: abilities %s and %s add the same attachment %s at %s' % (uid, seen[sig], aid, art, point))
                    seen[sig] = aid
                    if aid in u['abilities'] or aid in extra:
                        valid.append((aid, ok))
        return any(ok for _a, ok in valid)

    def script_grants(self):
        """Literal UnitAddAbility(CreateUnit(... 'type' ...), 'ability') and simple single-assignment variables."""
        raw = self.pack.read('war3map.j') or self.pack.read('scripts\\war3map.j')
        if not raw:
            return {}
        j = re.sub(r'"(?:\\.|[^"\\])*"|//[^\n]*', lambda m: '' if m.group(0).startswith('//') else m.group(0),
                   raw.decode('utf8', 'replace'))
        grants = {}
        create = r"""(?:Blz)?CreateUnit(?:AtLoc|s\w*)?\s*\(\s*[^,]+,\s*'(.{4})'"""
        for fn in re.finditer(r'(?ms)^[ \t]*function\s+\w+[^\n]*\n(.*?)^[ \t]*endfunction', j):
            body = fn.group(1)
            if 'UnitAddAbility' not in body:
                continue
            assigns = {}
            for m in re.finditer(r'(?m)(?:\bset\s+|\blocal\s+unit\s+)(\w+)\s*=\s*([^\n]+)', body):
                assigns.setdefault(m.group(1), []).append(m.group(2).strip())
            for m in re.finditer(r"\bUnitAddAbility\s*\((.*),\s*'(.{4})'\s*\)", body):
                owner, aid = m.group(1).strip(), m.group(2)
                if not self.ability(aid):
                    continue
                expr = owner
                if re.fullmatch(r'\w+', owner):
                    vals = assigns.get(owner, [])
                    if len(vals) != 1:
                        continue
                    expr = vals[0]
                c = re.match(create, expr)
                if c:
                    grants.setdefault(c.group(1), []).append(aid)
        return grants

    def run(self, races=(), notes='', calibrate=False):
        grants = {} if calibrate else self.script_grants()
        candidates = list(self.unit_entries)
        for uid in grants:
            if uid not in candidates:
                candidates.append(uid)
        if any(self.ability(a) for a in self.abil):
            for uid in self.d.units:
                if uid not in self.unit_entries and uid not in grants:
                    st = self.d.units[uid]
                    if any(a in self.abil for a in ids(st[1]) + ids(st[2])):
                        candidates.append(uid)
        if calibrate:
            candidates = list(self.d.units)
        dressed = set()
        for uid in candidates:
            entries = self.unit_entries.get(uid, [(uid, {})])
            for base, mods in entries:
                u = self.unit(uid, base, mods)
                self.units.setdefault(uid, u)
                if self.check_unit(u, grants.get(uid, [])):
                    dressed.add(uid)
        if calibrate:
            return self.findings

        used = {aid for uid in candidates for entries in [self.unit_entries.get(uid, [(uid, {})])]
                for base, mods in entries for u in [self.unit(uid, base, mods)]
                for aid in u['abilities'] + u['hero'] + grants.get(uid, [])}
        for aid in self.abil:
            a = self.ability(aid)
            if self.dressing(a) and aid not in used:
                self.check_decoration(a)
                self.fail('attachment ability %s is not assigned to any unit, hero or building' % aid)

        groups = []
        declared = False
        for line in notes.splitlines():
            m = re.match(r'^\s*(?:[-*]\s+)?ATTACHMENT_DRESSING\b(.*)$', line)
            if not m:
                continue
            declared = True
            rest = m.group(1).lstrip(':').strip()
            parts = rest.split('::', 1)
            group = [x.strip() for x in parts[0].split(',') if x.strip()]
            if len(parts) != 2 or len(parts[1].split()) < 2 or not group or any(len(x) != 4 for x in group):
                self.fail('invalid design-note line: %s; expected ATTACHMENT_DRESSING <id,id,...> :: <theme matching the icons>' % line.strip())
                continue
            groups.append(('design note', group, True))
        for name, race in races:
            group = [str(x.get('id')) for x in race.get('units', []) if isinstance(x, dict) and x.get('id')]
            uses = False
            for uid in group:
                u = self.unit(uid)
                if any(self.dressing(self.ability(a)) for a in u['abilities'] + u['hero'] + grants.get(uid, [])):
                    uses = True
                    break
            if uses or declared or race.get('attachment_dressing'):
                groups.append((name, group, False))

        for name, group, explicit in groups:
            for uid in group:
                if uid not in self.unit_entries and uid not in self.d.units:
                    self.fail('%s: attachment dressing lists unknown object %s' % (name, uid))
                    continue
                u = self.unit(uid)
                if not explicit and not u['building']:
                    continue
                if uid in dressed:
                    continue
                imported = self.pack.model(u['model']) is not None
                if not explicit and imported and key(u['model']) not in self.d.models:
                    # A building with its own imported model carries its design in that model.
                    continue
                if uid not in self.units:
                    self.units[uid] = u
                    if self.check_unit(u):
                        dressed.add(uid)
                        continue
                self.fail('%s: %s %s has no attachment dressing matching the race theme; add an objdata.attachment_ability to uabi'
                          % (name, 'building' if u['building'] else 'object', uid))
        return self.findings


def load_context(path, race_args=(), note_arg=None):
    absolute = os.path.abspath(path)
    folder = absolute if os.path.isdir(absolute) else os.path.dirname(absolute)
    race_files = list(race_args) if race_args else sorted(glob.glob(os.path.join(folder, 'race_*.json')))
    races = []
    for p in race_files:
        with open(p, encoding='utf8') as f:
            r = json.load(f)
        if not isinstance(r, dict):
            raise ValueError('%s is not a race object' % p)
        races.append((os.path.basename(p), r))
    notes = ''
    for p in S.design_notes(path, note_arg):
        with open(p, encoding='utf8', errors='replace') as f:
            notes += f.read() + '\n'
    return races, notes


def size(u):
    """Half extents in world units, including a margin for protruding attachments."""
    x, y = footprint(u['pathtex'])
    c = max(0.0, u['collision']) * 2.0
    scale = max(1.0, abs(u['scale']))
    minimum = 256.0 if u['building'] else 128.0
    return max(x, c * scale, minimum * scale), max(y, c * scale, minimum * scale)


def showcase(c, races=(), selected=None):
    """Plan side-by-side rows: original on the left, dressed object on the right, separate rows per object."""
    group = list(selected or [])
    if not group:
        for _name, r in races:
            group += [str(x.get('id')) for x in r.get('units', []) if isinstance(x, dict) and x.get('id')]
    if not group:
        for uid in c.unit_entries:
            u = c.unit(uid)
            if any(c.dressing(c.ability(a)) for a in u['abilities']) or u['building'] and uid != u['base']:
                group.append(uid)
    group = list(dict.fromkeys(group))
    if not group:
        raise ValueError('no objects selected for the attachment showcase')
    rows = []
    y = 0.0
    gap = 256.0
    previous = 0.0
    items = []
    for uid in group:
        if uid not in c.unit_entries and uid not in c.d.units:
            raise ValueError('unknown unit id %s' % uid)
        u = c.unit(uid)
        original = c.unit(u['base'], u['base'], {})
        items.append((u, original))
    items.sort(key=lambda t: (t[0]['building'],))
    # Same column positions for every row make the pairs easy to compare.
    left_half = max(size(o)[0] for _u, o in items) / 2.0
    right_half = max(size(u)[0] for u, _o in items) / 2.0
    lx = math.floor((-gap / 2.0 - left_half) / 128.0) * 128.0
    rx = math.ceil((gap / 2.0 + right_half) / 128.0) * 128.0
    attachments = []
    for i, (u, o) in enumerate(items):
        sw = max(size(u)[1], size(o)[1])
        if i:
            y += math.ceil((previous / 2.0 + sw / 2.0 + gap) / 128.0) * 128.0
        previous = sw
        row = []
        for label, obj, x in (('original', o, lx), ('dressed', u, rx)):
            w, h = size(obj)
            row.append(dict(role=label, id=obj['id'], x=x, y=y, facing=270, width=w, height=h,
                            building=obj['building']))
        att = []
        for aid in u['abilities']:
            a = c.ability(aid)
            if a and (c.dressing(a) or a['code'] == 'Asph'):
                att += [dict(ability=aid, model=art, point=p) for art, p in c.attachments(a)]
        rows.append(dict(id=u['id'], building=u['building'], placements=row, attachments=att))
    return dict(kind='attachment-showcase', gap=gap, rows=rows,
                note='Relative coordinates in world units; y increases north. Move the whole layout onto flat, clear terrain '
                     'and save every placement to war3mapUnits.doo. Buildings form the northern rows.')


def report(findings):
    fails = sum(1 for level, _ in findings if level == 'FAIL')
    warns = sum(1 for level, _ in findings if level == 'WARN')
    for level, msg in findings:
        print('%s %s' % (level, msg))
    print('RESULT %s (%d FAIL, %d WARN)' % ('FAIL' if fails else 'OK', fails, warns))
    return 1 if fails else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('maps', nargs='*')
    ap.add_argument('--race', action='append', default=[])
    ap.add_argument('--design-note')
    ap.add_argument('--stock', action='store_true')
    ap.add_argument('--points')
    ap.add_argument('--map', dest='point_map')
    ap.add_argument('--showcase')
    ap.add_argument('--object', action='append', default=[], help='object id for --showcase; repeat for several')
    a = ap.parse_args(argv)
    rc = 0
    try:
        data = Data()
        if a.stock:
            c = Checker(data, Pack({}))
            c.run(calibrate=True)
            print('INFO %d unchanged stock units checked' % len(data.units))
            return report(c.findings)
        if a.points:
            c = Checker(data, Pack(a.point_map or {}))
            q = a.points
            model = c.unit(q)['model'] if q in c.unit_entries or q in data.units else q
            pts = c.points(model)
            print('model %s' % model)
            if pts is None:
                print('WARN attachment points unknown')
                return 1 if any(l == 'FAIL' for l, _ in c.findings) else 0
            print(', '.join(dict.fromkeys(canonical(p) for p in pts)) or '(no attachment points)')
            return 1 if any(l == 'FAIL' for l, _ in c.findings) else 0
        if not a.maps:
            ap.error('give a map, --stock or --points')
        if a.showcase and len(a.maps) != 1:
            ap.error('--showcase takes exactly one map')
        for path in a.maps:
            races, notes = load_context(path, a.race, a.design_note)
            c = Checker(data, Pack(path))
            if a.showcase:
                if os.path.realpath(a.showcase) == os.path.realpath(path):
                    raise ValueError('showcase output must differ from the source map')
                plan = showcase(c, races, a.object)
                with open(a.showcase, 'w', encoding='utf8') as f:
                    json.dump(plan, f, indent=2)
                    f.write('\n')
                print('INFO wrote %s (%d rows)' % (a.showcase, len(plan['rows'])))
                continue
            print('INFO %s' % path)
            rc |= report(c.run(races, notes))
    except (OSError, ValueError, KeyError, IndexError, struct.error) as e:
        print('FAIL attachment dressing: %s' % e)
        return 1
    return rc


if __name__ == '__main__':
    sys.exit(main())
