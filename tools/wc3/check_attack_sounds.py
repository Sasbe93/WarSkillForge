#!/usr/bin/env python3
"""Block custom or modified Warcraft III units whose enabled attacks are silent (WC3-ATTACK-SOUNDS).

Checks every unit in war3map.w3u (and war3mapSkin.w3u); inherited stock values are merged with the map's changes.
  FAIL  enabled normal or mbounce attack with an empty or unknown Weapon Sound (ucs1/ucs2), except tree-only attacks
  FAIL  enabled projectile attack with no missile art (ua1m/ua2m)
  FAIL  custom or modified unit whose enabled attack lacks a launch/swing sound or a separate impact sound
  FAIL  model swap where the base model has attack sound events and the new model has none
  WARN  anything that cannot be decided statically; blocks unless the design note contains
        ATTACK_SOUND_OK: <unit id> :: <reason>
A design-note line waives only WARN findings, never FAIL findings.
Imported MDX/MDL models inside the map are read directly. Stock models come from data/wc3/attack_sounds.json,
a derived lookup table (event codes only, no game assets).
Usage: check_attack_sounds.py MAP.w3x|pack_dir [...] [--design-note FILE]
       check_attack_sounds.py --stock      run over every stock unit
Exit code: 0 = pass, 1 = blocked. This is a static check; listen to the attacks in game.
"""
import argparse
import copy
import glob
import json
import os
import re
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
sys.path[:0] = [HERE, os.path.join(ROOT, 'tools', 'lib', 'wc3')]
LOOKUP = os.path.join(ROOT, 'data', 'wc3', 'attack_sounds.json')
PROJECTILES = {'missile', 'msplash', 'mbounce', 'mline', 'artillery', 'aline', 'artilleryline'}
EMPTY = {'', '_', '-', 'none'}
FIELDS = ('uaen', 'umdl', 'ua1w', 'ua2w', 'ua1g', 'ua2g', 'ua1m', 'ua2m', 'ucs1', 'ucs2', 'utaa')


def clean(v):
    if v is None:
        return ''
    s = str(v).strip()
    if len(s) >= 2 and s[0] == s[-1] == '"':
        s = s[1:-1].strip()
    return '' if s.lower() in EMPTY else s


def model_key(v):
    s = clean(v).replace('/', '\\').lower().lstrip('\\')
    return re.sub(r'\.(mdl|mdx)$', '', s)


def rb(p):
    with open(p, 'rb') as f:
        return f.read()


def read_slk(data):
    rows, x, y = {}, 1, 1
    for line in data.decode('utf8', 'replace').splitlines():
        if not line.startswith('C;'):
            continue
        tokens, cur, quoted = [], '', False
        i = 2
        while i < len(line):
            ch = line[i]
            if ch == '"':
                if quoted and i + 1 < len(line) and line[i + 1] == '"':
                    cur += '""'
                    i += 2
                    continue
                quoted = not quoted
            if ch == ';' and not quoted:
                tokens.append(cur)
                cur = ''
            else:
                cur += ch
            i += 1
        tokens.append(cur)
        val = None
        for t in tokens:
            if t.startswith('X') and t[1:].isdigit():
                x = int(t[1:])
            elif t.startswith('Y') and t[1:].isdigit():
                y = int(t[1:])
            elif t.startswith('K'):
                val = t[1:]
                if len(val) >= 2 and val[0] == val[-1] == '"':
                    val = val[1:-1].replace('""', '"')
        if val is not None:
            rows.setdefault(y, {})[x] = val
    hdr = rows.get(1, {})
    out = {}
    for yy in sorted(rows):
        if yy != 1 and 1 in rows[yy]:
            out[rows[yy][1]] = {hdr.get(c, str(c)): v for c, v in rows[yy].items()}
    return out


def read_ini(data):
    out, cur = {}, None
    for line in data.decode('utf8', 'replace').lstrip('\ufeff').splitlines():
        line = line.strip()
        m = re.match(r'^\[([^\]]+)\]$', line)
        if m:
            cur = out.setdefault(m.group(1), {})
        elif cur is not None and '=' in line and not line.startswith('//'):
            k, v = line.split('=', 1)
            cur[k.strip().lower()] = v.strip()
    return out


def split_missiles(v):
    parts = str(v or '').strip().strip('"').split(',')
    first = clean(parts[0])
    # Stock units with two projectile attacks usually list one missile, shared by both.
    second = clean(parts[1]) if len(parts) > 1 else first
    return first, second


def find_ci(root, rel):
    p = os.path.join(root, *rel.replace('\\', '/').split('/'))
    if os.path.isfile(p):
        return p
    cur = root
    for part in rel.replace('\\', '/').split('/'):
        try:
            hit = next((n for n in os.listdir(cur) if n.lower() == part.lower()), None)
        except OSError:
            return None
        if hit is None:
            return None
        cur = os.path.join(cur, hit)
    return cur if os.path.isfile(cur) else None


def sound_events(lookups, sounds):
    """Event code -> sound label, only for events that resolve to a sound."""
    L = read_slk(lookups)
    A = {k.lower(): v for k, v in read_slk(sounds).items()}
    out = {}
    for code, row in L.items():
        label = row.get('SoundLabel', '')
        snd = A.get(label.lower())
        if snd is not None and clean(snd.get('Volume', '127')) != '0':
            out[code.upper()] = label
    return out


def apply_profile(d, vals):
    for k, f in (('file', 'umdl'), ('weaptype1', 'ucs1'), ('weaptype2', 'ucs2'), ('targetart', 'utaa')):
        if k in vals:
            d[f] = clean(vals[k])
    if 'missileart' in vals:
        d['ua1m'], d['ua2m'] = split_missiles(vals['missileart'])


def read_stock(root):
    """Read the stock unit defaults from WC3_STOCK_DATA."""
    def req(rel):
        p = find_ci(root, rel)
        if not p:
            raise FileNotFoundError(os.path.join(root, rel))
        return rb(p)
    W = read_slk(req('units/unitweapons.slk'))
    profiles = {}
    sources = [rb(p) for p in sorted(glob.glob(os.path.join(root, 'units', '*')))
               if os.path.basename(p).lower().endswith('unitfunc.txt')]
    sources += [req('units/unitskin.txt'), req('units/unitweaponsskin.txt')]
    for src in sources:
        for u, vals in read_ini(src).items():
            profiles.setdefault(u, {}).update(vals)
    editor = next((v for k, v in read_ini(req('ui/uniteditordata.txt')).items() if k.lower() == 'combatsound'), {})
    combat = [v.split(',')[0].strip() for k, v in editor.items() if k.isdigit()]
    if not combat:
        raise ValueError('no combatSound entries in ui/uniteditordata.txt')
    units = {}
    for u, w in W.items():
        d = {f: '' for f in FIELDS}
        d.update({
            'uaen': clean(w.get('weapsOn', '')) or '0',
            'ua1w': clean(w.get('weapTp1', '')),
            'ua2w': clean(w.get('weapTp2', '')),
            'ua1g': clean(w.get('targs1', '')),
            'ua2g': clean(w.get('targs2', '')),
        })
        apply_profile(d, profiles.get(u, {}))
        units[u] = d
    return units, combat


def parse_model(data):
    """Return (sequences, events) for an MDX or MDL model. Raises ValueError if unreadable."""
    seqs, events = [], []
    if data[:4] == b'MDLX':
        o = 4
        while o + 8 <= len(data):
            tag = data[o:o + 4]
            n = struct.unpack_from('<I', data, o + 4)[0]
            start, end = o + 8, o + 8 + n
            if end > len(data):
                raise ValueError('truncated MDX chunk')
            if tag == b'SEQS':
                if n % 132:
                    raise ValueError('unsupported MDX sequence layout')
                for k in range(start, end, 132):
                    a, b = struct.unpack_from('<II', data, k + 80)
                    name = data[k:k + 80].split(b'\0')[0].decode('latin1').strip()
                    seqs.append((name, a, b))
            elif tag == b'EVTS':
                k = start
                while k < end:
                    if k + 96 > end:
                        raise ValueError('truncated MDX event')
                    sz = struct.unpack_from('<I', data, k)[0]
                    if sz < 96 or k + sz > end:
                        raise ValueError('invalid MDX event')
                    name = data[k + 4:k + 84].split(b'\0')[0].decode('latin1').strip()
                    q = k + sz
                    frames = []
                    if data[q:q + 4] == b'KEVT':
                        if q + 12 > end:
                            raise ValueError('truncated MDX event track')
                        cnt, _glob = struct.unpack_from('<II', data, q + 4)
                        q += 12
                        if q + 4 * cnt > end:
                            raise ValueError('truncated MDX event frames')
                        frames = list(struct.unpack_from('<%dI' % cnt, data, q))
                        q += 4 * cnt
                    if name.upper().startswith('SND'):
                        events.append((name[4:].upper(), frames))
                    k = q
            o = end
        if o != len(data):
            raise ValueError('trailing bytes in MDX model')
        return seqs, events
    text = data.decode('latin1', 'replace')
    if not re.search(r'^\s*(Version|Model)\b', text, re.M):
        raise ValueError('not an MDX or MDL model')
    text = re.sub(r'//[^\n]*', '', text)
    for m in re.finditer(r'\bAnim\s+"([^"]*)"\s*\{', text):
        depth, j = 1, m.end()
        while j < len(text) and depth:
            if text[j] == '{':
                depth += 1
            elif text[j] == '}':
                depth -= 1
            j += 1
        if depth:
            raise ValueError('unterminated MDL animation')
        iv = re.search(r'\bInterval\s*\{\s*(-?\d+)\s*,\s*(-?\d+)\s*\}', text[m.end():j - 1])
        if iv:
            seqs.append((m.group(1).strip(), int(iv.group(1)), int(iv.group(2))))
    for m in re.finditer(r'\bEventObject\s+"(SND[^"]*)"\s*\{', text, re.I):
        depth, j = 1, m.end()
        while j < len(text) and depth:
            if text[j] == '{':
                depth += 1
            elif text[j] == '}':
                depth -= 1
            j += 1
        if depth:
            raise ValueError('unterminated MDL event')
        body = text[m.end():j - 1]
        tr = re.search(r'\bEventTrack\s+\d+\s*\{(.*)\}\s*,?', body, re.S)
        frames = []
        if tr:
            t = re.sub(r'\bInterval\s*\{[^{}]*\}\s*,?', '', tr.group(1))
            t = re.sub(r'\b[A-Za-z]\w*\b[^,]*,?', '', t)
            frames = [int(x) for x in re.findall(r'\b\d+\b', t)]
        events.append((m.group(1)[4:].upper(), frames))
    return seqs, events


def classify_model(data):
    """Event codes by role: unit attack animations, missile launch and missile impact."""
    seqs, events = parse_model(data)
    out = {'attack': [], 'launch': [], 'impact': []}
    for code, frames in events:
        for t in frames:
            for name, a, b in seqs:
                if not a <= t <= b:
                    continue
                words = re.findall(r'[a-z]+', name.lower())
                if not words:
                    continue
                role = {'attack': 'attack', 'birth': 'launch', 'stand': 'launch', 'death': 'impact'}.get(words[0])
                if role and code not in out[role]:
                    out[role].append(code)
    return {k: v for k, v in out.items() if v}


def parse_objects(data):
    """Parse w3u v1, v2 and v3. Returns [(id, base, {field: value})]; each alternate v3 set is a variant."""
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
            uid = new if new != '\0\0\0\0' else orig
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
                    mods[fid] = v
                sets.append(mods)
            if not sets:
                out.append((uid, orig, {}))
            for mods in sets:
                merged = dict(sets[0])
                merged.update(mods)
                out.append((uid, orig, merged))
    if p != len(data):
        raise ValueError('trailing bytes in object data')
    return out

class Pack:
    def __init__(self, path):
        self.path = path
        self.dir = os.path.isdir(path)
        self.mpq = None
        if self.dir:
            self.files = {}
            for base, _dirs, names in os.walk(path):
                for n in names:
                    full = os.path.join(base, n)
                    rel = os.path.relpath(full, path).replace('/', '\\').lower()
                    self.files[rel] = full
        else:
            from mpqread import MPQ
            self.mpq = MPQ(rb(path))

    def read(self, name):
        if self.dir:
            p = self.files.get(name.replace('/', '\\').lower())
            return rb(p) if p else None
        return self.mpq.read(name.replace('/', '\\'))

    def model(self, path):
        k = model_key(path)
        if not k:
            return None
        for ext in ('.mdx', '.mdl'):
            b = self.read(k + ext)
            if b is not None:
                return b
        return None


def sound_file(root, name):
    for prefix in ('', 'doodads/', 'abilities/', 'units/', 'ui/'):
        p = find_ci(root, prefix + name)
        if p:
            return p
    return None


# Stock units are the calibration set. These two unchanged stock units have no statically verifiable
# attack sound; the allowance covers only the named warning and never applies to custom units.
STOCK_CALIBRATION_ALLOWLIST = {
    ('nssp', 1, 'unknown_missile'):
        'Stock spider uses ChimaeraAcidMissileSmall, which is absent from the classic model mirror; '
        'stock behaviour is retained.',
    ('zcso', 1, 'unconfirmed_missile_sound'):
        'Stock special unit uses RifleImpact, which has no sound events, and its unit model has no attack '
        'sound event; stock behaviour is retained.',
}


class Data:
    def __init__(self, stock_root=None, lookup=None):
        self.lookup = copy.deepcopy(lookup) if lookup is not None else json.loads(rb(LOOKUP))
        env = os.environ.get('WC3_STOCK_DATA')
        if stock_root is None:
            stock_root = env or os.path.join(ROOT, 'external', 'wc3data', 'warpack-stock-data-0.0.1', 'data')
            if not os.path.isabs(stock_root) and not os.path.isdir(stock_root):
                alt = os.path.join(ROOT, stock_root)
                if os.path.isdir(alt):
                    stock_root = alt
        if stock_root and os.path.isdir(stock_root) and find_ci(stock_root, 'units/unitweapons.slk'):
            self.units, self.combat = read_stock(stock_root)
            self.source = 'installed stock data'
            la = sound_file(stock_root, 'AnimLookups.slk')
            so = sound_file(stock_root, 'AnimSounds.slk')
            if la and so:
                self.lookup['events'] = sorted(sound_events(rb(la), rb(so)))
        else:
            if env and stock_root == env:
                raise FileNotFoundError('WC3_STOCK_DATA does not contain units/unitweapons.slk: %s' % stock_root)
            cols = self.lookup['unit_fields']
            values = self.lookup['unit_values']
            self.units = {u: {c: values[i] for c, i in zip(cols, vals)}
                          for u, vals in self.lookup.get('units', {}).items()}
            self.combat = list(self.lookup.get('combat_sounds', []))
            self.source = 'bundled derived lookup table'
        if not self.units:
            raise ValueError('no stock unit data')
        self.events = set(x.upper() for x in self.lookup.get('events', []))


PROFILE_FILES = (
    'Units\\HumanUnitFunc.txt', 'Units\\OrcUnitFunc.txt', 'Units\\UndeadUnitFunc.txt',
    'Units\\NightElfUnitFunc.txt', 'Units\\NeutralUnitFunc.txt', 'Units\\CampaignUnitFunc.txt',
    'Units\\UnitSkin.txt', 'Units\\UnitWeaponsSkin.txt',
)


class Checker:
    def __init__(self, data, pack=None):
        self.data = data
        self.pack = pack
        self.combat = {c.lower() for c in data.combat}
        self.cache = {}
        self.events = set(data.events)
        self.units = data.units
        self.profile_units = set()
        if pack:
            self._profiles()

    def _profiles(self):
        units = None

        def target(u):
            nonlocal units
            if units is None:
                units = copy.deepcopy(self.data.units)
            if u not in units:
                units[u] = {f: '' for f in FIELDS}
                units[u]['uaen'] = '0'
            self.profile_units.add(u)
            return units[u]

        w = self.pack.read('Units\\UnitWeapons.slk')
        if w is not None:
            overrides = read_slk(w)
            units = copy.deepcopy(self.data.units)
            # A replaced SLK table defines the complete weapon table.
            for u in set(units) | set(overrides):
                d = target(u)
                if u not in overrides:
                    d['uaen'] = '0'
                    continue
                lower = {str(k).lower(): v for k, v in overrides[u].items()}
                for col, f in (('weapson', 'uaen'), ('weaptp1', 'ua1w'), ('weaptp2', 'ua2w'),
                               ('targs1', 'ua1g'), ('targs2', 'ua2g')):
                    if col in lower:
                        d[f] = clean(lower[col])
        for name in PROFILE_FILES:
            b = self.pack.read(name)
            if b is None:
                continue
            for u, vals in read_ini(b).items():
                if {'missileart', 'file', 'weaptype1', 'weaptype2', 'targetart'} & set(vals):
                    apply_profile(target(u), vals)
        if units is not None:
            self.units = units

    @property
    def calibration_notes(self):
        if not hasattr(self, '_calibration_notes'):
            self._calibration_notes = []
        return self._calibration_notes

    def model(self, path, imported=True):
        """Return (resolved roles, unresolved roles) or None if the model is unknown."""
        k = model_key(path)
        if not k:
            return None
        ck = (k, imported)
        if ck in self.cache:
            return self.cache[ck]
        raw = self.pack.model(k) if imported and self.pack else None
        if raw is not None:
            try:
                rec = classify_model(raw)
            except (ValueError, struct.error):
                rec = None
        else:
            rec = self.data.lookup.get('models', {}).get(k)
        res = None
        if rec is not None:
            good, bad = {}, {}
            for role, codes in rec.items():
                for c in codes.split(',') if isinstance(codes, str) else codes:
                    (good if c.upper() in self.events else bad).setdefault(role, []).append(c)
            res = (good, bad)
        self.cache[ck] = res
        return res

    def unit(self, uid, base, mods, strict=False):
        out = []

        def add(level, code, msg, attack=None):
            where = '%s attack %d' % (uid, attack) if attack else uid
            out.append((level, uid, attack, '%s: %s %s' % (where, code, msg)))

        src = self.units.get(base)
        if src is None:
            add('WARN', 'unknown_base', 'stock base unit %r is unknown; inherited attack sounds cannot be determined' % base)
            src = {f: '' for f in FIELDS}
            src['uaen'] = '0'
        u = dict(src)
        for f in FIELDS:
            if f in mods:
                u[f] = clean(mods[f]) if f != 'uaen' else mods[f]

        try:
            en = int(str(u.get('uaen', '')).strip())
            if en not in (0, 1, 2, 3):
                raise ValueError
        except (TypeError, ValueError):
            add('WARN', 'unknown_attacks', 'attacks enabled (uaen) %r cannot be interpreted' % u.get('uaen'))
            return out
        if en == 0:
            return out

        unit_model = self.model(u.get('umdl'))
        old_key = model_key(src.get('umdl'))
        new_key = model_key(u.get('umdl'))
        replaced = bool(new_key and self.pack and new_key == old_key and self.pack.model(new_key) is not None)

        for i in (1, 2):
            if not en & (1 << (i - 1)):
                continue
            typ = clean(u.get('ua%dw' % i)).lower()
            targets = {x.strip().lower() for x in clean(u.get('ua%dg' % i)).split(',') if x.strip()}
            sound = clean(u.get('ucs%d' % i))
            weapon_ok = sound.lower() in self.combat

            def a(level, code, msg):
                add(level, code, msg, i)

            tree_only = bool(targets) and targets <= {'tree', 'trees'}
            if typ in ('normal', 'mbounce') and not sound:
                if not tree_only:
                    a('FAIL', 'missing_weapon_sound', 'enabled %s attack has no Weapon Sound (ucs%d)' % (typ, i))
            elif sound and not weapon_ok:
                a('FAIL', 'unknown_weapon_sound', 'Weapon Sound (ucs%d) %r is not a known combat sound' % (i, sound))

            unit_has = bool(unit_model and unit_model[0].get('attack'))
            fallback = weapon_ok or unit_has

            if typ in PROJECTILES:
                missile = clean(u.get('ua%dm' % i))
                if not missile:
                    a('FAIL', 'missing_missile', 'enabled %s attack has no missile art (ua%dm)' % (typ, i))
                    continue
                m = self.model(missile)
                if m is None:
                    a('WARN', 'unknown_missile',
                      'missile model %s is unknown or unreadable; its sounds cannot be verified' % missile)
                elif not (m[0].get('launch') or m[0].get('impact')) and not fallback:
                    if m[1]:
                        bad = sorted({c for cs in m[1].values() for c in cs})
                        a('WARN', 'unresolved_missile_sound',
                          'missile model %s uses sound events that do not resolve: %s' % (missile, ', '.join(bad)))
                    else:
                        a('WARN', 'unconfirmed_missile_sound',
                          'no launch or impact sound found for missile model %s, the unit model or the Weapon Sound' % missile)
            elif typ == 'instant':
                target_has = False
                for t in clean(u.get('utaa')).split(','):
                    tm = self.model(t)
                    if tm and any(tm[0].values()):
                        target_has = True
                # Some stock instant attacks name their impact model in Missileart.
                im = self.model(u.get('ua%dm' % i))
                if im and any(im[0].values()):
                    target_has = True
                if not fallback and not target_has:
                    a('WARN', 'unconfirmed_instant_sound',
                      'instant attack: no attack sound found in unit model %s or its target art' % (u.get('umdl') or '(none)'))
            elif typ != 'normal':
                a('WARN', 'unknown_weapon_type', 'weapon type (ua%dw) %r cannot be interpreted' % (i, typ))

        if strict:
            out.extend(self.paired_sounds(uid, u, en, out))

        # A model swap includes replacing the base model file inside the map under the same path.
        if new_key != old_key or replaced:
            old = self.model(old_key, imported=False)
            new = unit_model
            old_has = bool(old and (old[0].get('attack') or old[1].get('attack')))
            new_has = bool(new and new[0].get('attack'))
            if old is not None and not old_has:
                pass  # the base model had no attack sound events to lose
            elif new is not None and new_has:
                pass
            elif old is not None and new is not None and not new[1].get('attack'):
                codes = sorted(set((old[0].get('attack') or []) + (old[1].get('attack') or [])))
                add('FAIL', 'lost_model_sound',
                    'model %s loses the attack sound events of %s (%s); add attack sound events to the new model' %
                    (u.get('umdl') or '(none)', src.get('umdl'), ', '.join(codes)))
            else:
                add('WARN', 'unknown_model_swap',
                    'cannot compare attack sound events of model swap %s -> %s' %
                    (src.get('umdl') or '(none)', u.get('umdl') or '(none)'))
        return out


    def stock_unit(self, uid):
        findings = self.unit(uid, uid, {})
        kept = []
        for f in findings:
            allowed = any(f[0] == 'WARN' and uid == u and f[2] == attack and (': ' + code + ' ') in f[3]
                          for (u, attack, code) in STOCK_CALIBRATION_ALLOWLIST)
            if allowed:
                for (u, attack, code), reason in STOCK_CALIBRATION_ALLOWLIST.items():
                    if (u, attack) == (uid, f[2]) and (': ' + code + ' ') in f[3]:
                        self.calibration_notes.append('INFO stock calibration %s attack %d: %s' % (uid, attack, reason))
            else:
                kept.append(f)
        return kept

    def paired_sounds(self, uid, u, en, existing):
        """Require a launch/swing sound and a separate impact sound for each enabled custom attack."""
        out = []
        unit_model = self.model(u.get('umdl'))
        unit_sounds = set((unit_model or ({}, {}))[0].get('attack', []))

        def effects(model, roles=None):
            if not model:
                return set()
            return {c for role, codes in model[0].items() if roles is None or role in roles for c in codes}

        target = set()
        for t in clean(u.get('utaa')).split(','):
            target |= effects(self.model(t))

        for i in (1, 2):
            if not en & (1 << (i - 1)):
                continue
            typ = clean(u.get('ua%dw' % i)).lower()
            targets = {x.strip().lower() for x in clean(u.get('ua%dg' % i)).split(',') if x.strip()}
            if typ == 'normal' and targets and targets <= {'tree', 'trees'}:
                continue
            if typ not in PROJECTILES and typ not in ('normal', 'instant'):
                continue
            prior = [f for f in existing if f[2] == i]
            prior_text = ' '.join(f[3] for f in prior)
            if 'missing_missile' in prior_text or 'unknown_missile' in prior_text:
                continue

            sound = clean(u.get('ucs%d' % i))
            weapon = {'weapon:' + sound} if sound.lower() in self.combat else set()
            launch = set(unit_sounds)
            impact = set(weapon) | set(target)
            unknown_unit = unit_model is None

            if typ in PROJECTILES:
                missile = self.model(u.get('ua%dm' % i))
                launch |= effects(missile, ('launch',))
                impact |= effects(missile, ('impact',))
                unknown = unknown_unit
            elif typ == 'instant':
                # An instant attack's effect model appears at the target; its resolved events are impact sounds.
                impact |= effects(self.model(u.get('ua%dm' % i)))
                unknown = unknown_unit
            else:
                unknown = unknown_unit

            def add(level, code, msg):
                out.append((level, uid, i, '%s attack %d: %s %s' % (uid, i, code, msg)))

            if not launch:
                if unknown:
                    add('WARN', 'unknown_launch_sound',
                        'no launch or swing sound could be verified because unit model %s is unknown or unreadable'
                        % (u.get('umdl') or '(none)'))
                else:
                    add('FAIL', 'missing_launch_sound',
                        'no launch or swing sound; use a unit model with a sound event in its Attack animation'
                        + (' or a missile with a Birth or Stand sound event' if typ in PROJECTILES else ''))
            if not impact:
                melee_missing = typ in ('normal', 'mbounce') and (
                    'missing_weapon_sound' in prior_text or 'unknown_weapon_sound' in prior_text)
                if not melee_missing:
                    add('FAIL', 'missing_impact_sound',
                        'no separate impact sound; use a Weapon Sound (ucs%d) or an effect model with an impact sound event' % i)
            elif launch and not any(a != b for a in launch for b in impact):
                add('FAIL', 'nonseparate_impact_sound',
                    'launch and impact use the same sound event(s): %s; choose a separate impact sound'
                    % ', '.join(sorted(launch)))
        return out


def design_notes(path, explicit=None):
    if explicit:
        return [explicit]
    absolute = os.path.abspath(path)
    pack = os.path.isdir(path)
    d = absolute if pack else os.path.dirname(absolute)
    stem = os.path.splitext(os.path.basename(absolute))[0]
    dirs = [d]
    if pack and absolute.lower().endswith(('.w3x', '.w3m')):
        dirs.append(os.path.dirname(d))
    found = []
    for folder in dirs:
        for name in ('Design_Note_%s.md' % stem, 'Design_Note.md'):
            p = os.path.join(folder, name)
            if os.path.isfile(p) and p not in found:
                found.append(p)
    return found


def exemptions(text):
    ok = {}
    for line in text.splitlines():
        m = re.match(r'^\s*(?:[-*]\s+)?[\x60]?ATTACK_SOUND_OK:\s*([A-Za-z0-9_]{4}(?::[12])?)\s*::\s*(.*?)[\x60]?\s*$', line)
        if not m:
            continue
        reason = m.group(2).strip().strip(chr(96)).strip()
        if not reason or reason.lower() in ('todo', 'tbd', 'reason', '<reason>', '...', '-'):
            continue
        if reason.startswith('<') and reason.endswith('>'):
            continue
        ok[m.group(1)] = reason
    return ok


def report(findings, ok=None):
    ok = ok or {}
    fails = warns = 0
    seen = set()
    for level, uid, attack, msg in findings:
        if (level, msg) in seen:
            continue
        seen.add((level, msg))
        if level == 'WARN':
            reason = (ok.get('%s:%s' % (uid, attack)) if attack else None) or ok.get(uid)
            if reason:
                print('INFO accepted: %s (ATTACK_SOUND_OK: %s)' % (msg, reason))
                continue
            warns += 1
            print('WARN %s' % msg)
        else:
            fails += 1
            print('FAIL %s' % msg)
    blocked = fails + warns
    if warns:
        print('FAIL %d unresolved attack-sound warning(s) block delivery; verify in game and add '
              'ATTACK_SOUND_OK: <id> :: <reason> to the design note, or fix the unit' % warns)
        fails += 1
    print('RESULT %s (%d FAIL)' % ('FAIL' if blocked else 'OK', fails))
    return 1 if blocked else 0


def check_map(path, data):
    pack = Pack(path)
    main = pack.read('war3map.w3u')
    skin = pack.read('war3mapSkin.w3u')
    entries = parse_objects(main) if main else []
    c = Checker(data, pack)

    skins = {}
    for uid, base, mods in (parse_objects(skin) if skin else []):
        skins.setdefault(uid, []).append((base, mods))
    merged, used = [], set()
    for uid, base, mods in entries:
        if uid in skins:
            used.add(uid)
            for _sb, sm in skins[uid]:
                m = dict(mods)
                m.update(sm)
                merged.append((uid, base, m))
        else:
            merged.append((uid, base, mods))
    for uid, vals in skins.items():
        if uid not in used:
            for base, mods in vals:
                merged.append((uid, base if base in c.units or uid not in c.units else uid, mods))

    # A chained custom base inherits the final values of another custom unit.
    by_id = {}
    for uid, base, mods in merged:
        by_id.setdefault(uid, (base, mods))

    def resolve(uid, base, mods):
        stack = [dict(mods)]
        seen = {uid}
        while base not in c.units and base in by_id and base not in seen:
            seen.add(base)
            base, parent = by_id[base]
            stack.append(dict(parent))
        eff = {}
        for layer in reversed(stack):
            eff.update(layer)
        return base, eff

    def mapped_check(uid, base, mods=None):
        mods = mods or {}
        original = data.units.get(uid)
        if original is not None and base == uid:
            effective = dict(c.units.get(base, {}))
            for f in FIELDS:
                if f in mods:
                    effective[f] = clean(mods[f]) if f != 'uaen' else mods[f]

            def normalized(d):
                return tuple(model_key(d.get(f)) if f in ('umdl', 'ua1m', 'ua2m') else clean(d.get(f))
                             for f in FIELDS)

            models = [model_key(original.get(f)) for f in ('umdl', 'ua1m', 'ua2m', 'utaa')]
            imported = any(pack.model(k) is not None for k in models if k)
            if normalized(effective) == normalized(original) and not imported:
                return c.stock_unit(uid)
        return c.unit(uid, base, mods, strict=True)

    findings = []
    checked = set()
    for uid, base, mods in merged:
        b, eff = resolve(uid, base, mods)
        findings.extend(mapped_check(uid, b, eff))
        checked.add(uid)
    for uid in sorted(c.profile_units - checked):
        if c.units.get(uid) != data.units.get(uid):
            findings.extend(mapped_check(uid, uid))
            checked.add(uid)

    overridden = imported_stock_models(pack, data)
    if overridden:
        for uid, src in c.units.items():
            if uid in checked:
                continue
            try:
                en = int(src.get('uaen') or 0)
            except ValueError:
                en = 0
            if not en:
                continue
            relevant = {model_key(src.get('umdl'))}
            for i in (1, 2):
                if en & (1 << (i - 1)) and clean(src.get('ua%dw' % i)).lower() in PROJECTILES:
                    relevant.add(model_key(src.get('ua%dm' % i)))
            if relevant & overridden:
                findings.extend(c.unit(uid, uid, {}, strict=True))
                checked.add(uid)
    custom_sound_tables = any(pack.read(n) is not None for n in (
        'AnimLookups.slk', 'Doodads\\AnimLookups.slk', 'AnimSounds.slk', 'Doodads\\AnimSounds.slk'))
    if custom_sound_tables:
        findings.append(('WARN', 'map', None,
                         'map: replaced_sound_tables the map replaces animation sound tables; verify attack sounds in game'))
    return findings, len(checked)


def imported_stock_models(pack, data):
    if pack.dir:
        names = list(pack.files)
    else:
        raw = pack.read('(listfile)')
        names = raw.decode('utf8', 'replace').splitlines() if raw else []
    known = data.lookup.get('models', {})
    out = set()
    for n in names:
        n = n.strip()
        if n.lower().endswith(('.mdx', '.mdl')):
            k = model_key(n)
            if k in known and pack.model(k) is not None:
                out.add(k)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('maps', nargs='*')
    ap.add_argument('--design-note')
    ap.add_argument('--stock', action='store_true', help='check every stock unit')
    args = ap.parse_args(argv)
    if not args.maps and not args.stock:
        ap.error('give a map, a pack directory or --stock')
    try:
        data = Data()
    except Exception as ex:
        print('FAIL attack_sounds: cannot load reference data: %s' % ex)
        return 1
    rc = 0
    if args.stock:
        c = Checker(data)
        findings = []
        for uid in sorted(data.units):
            findings.extend(c.stock_unit(uid))
        print('INFO stock units checked: %d (%s)' % (len(data.units), data.source))
        for note in c.calibration_notes:
            print(note)
        rc |= report(findings)
    for path in args.maps:
        try:
            text = '\n'.join(rb(p).decode('utf8', 'replace') for p in design_notes(path, args.design_note))
            findings, n = check_map(path, data)
            print('INFO %s: %d custom, modified or overridden units checked' % (path, n))
            r = report(findings, exemptions(text))
        except Exception as ex:
            print('FAIL attack_sounds: %s cannot be checked: %s' % (path, ex))
            r = 1
        rc |= r
    return rc


if __name__ == '__main__':
    sys.exit(main())
