#!/usr/bin/env python3
"""Custom content consistency: upgrade recipients, hotkey colour codes, unused imports, decorative attachments
for later units, Channel effects, tooltip numbers per level, spell effects used as decorations, main-hall tiers,
stock-model looks, hero tier requirements, hero role overlap, ultimate overlap and repeated effects.
Usage: check_race_content.py MAP.w3x|pack_dir [...]   Exit 1 on FAIL."""
import glob
import json
import os
import re
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
sys.path[:0] = [HERE, os.path.join(ROOT, 'tools', 'lib'), os.path.join(ROOT, 'tools', 'lib', 'wc3')]
import import_registry as R
import mapstrings
from check_attachment_dressing import parse

BS = chr(92)
B_PIPE = "|"
COLOR = re.compile(r'\|[cC][0-9a-fA-F]{8}|\|[rR]')
HALLS = {'htow', 'hkee', 'hcas', 'ogre', 'ostr', 'ofrt', 'unpl', 'unp1', 'unp2', 'etol', 'etoa', 'etoe'}
DECOR_BASES = {'Asph', 'Asp1', 'Asp2', 'Asp3', 'Asp4', 'Asp5', 'Asp6'}
LATER_EVENT = re.compile(
    r'EVENT_PLAYER_UNIT_(?:TRAIN_\w+|CONSTRUCT_\w+|SUMMON|LOADED|CHANGE_OWNER|UPGRADE_\w+)'
    r'|EVENT_PLAYER_HERO_(?:REVIVE_\w+|LEVEL)'
    r'|TriggerRegisterEnter\w*|TriggerRegisterPlayerUnitEventSimple'
    r'|EVENT_PLAYER_UNIT_ISSUED_TARGET_ORDER')
SPAWN_EVENT = re.compile(
    r'EVENT_PLAYER_UNIT_(?:TRAIN_\w+|CONSTRUCT_\w+|SUMMON|LOADED|CHANGE_OWNER|UPGRADE_\w+)'
    r'|EVENT_PLAYER_HERO_REVIVE_\w+|TriggerRegisterEnter\w*')
NON_EFFECT = re.compile(r'^\s*(?:call\s+)?(?:UnitAddAbility|UnitRemoveAbility|SelectHeroSkill|UnitMakeAbilityPermanent'
                        r'|SetPlayerAbilityAvailable|BlzUnitHideAbility|BlzUnitDisableAbility\w*)\s*\(')
NOOP = re.compile(r'^\s*(?:|local\s+.*|return(?:\s+(?:true|false|null))?|if\s+.*|elseif\s+.*|else|endif|loop|endloop)\s*$')


def norm(p):
    return str(p or '').replace('/', BS).lower().strip()


def model(p):
    return re.sub(r'\.(mdl|mdx)$', '', norm(p))


def plain(s):
    return COLOR.sub('', str(s if s is not None else '')).replace('|n', '\n').replace('|N', '\n').strip()


def ids(v):
    return [x.strip() for x in str(v or '').split(',') if x.strip() and x.strip() not in ('_', '-', 'none')]


def number(v):
    try:
        return float(str(v).strip())
    except (TypeError, ValueError):
        return None


def fmt(v):
    return ('%.4f' % v).rstrip('0').rstrip('.')


def read_files(path):
    files = {}
    if os.path.isdir(path):
        for base, _, names in os.walk(path):
            for n in names:
                full = os.path.join(base, n)
                with open(full, 'rb') as f:
                    files[norm(os.path.relpath(full, path))] = f.read()
        return files
    from mpqread import MPQ
    with open(path, 'rb') as f:
        m = MPQ(f.read())
    listing = m.read('(listfile)')
    if not listing:
        raise ValueError('map has no (listfile); imported assets cannot be audited')
    names = set(listing.decode('utf8', 'replace').splitlines())
    for ext in R.OBJECT_EXT:
        names.update(('war3map.' + ext, 'war3mapSkin.' + ext))
    names.update(('war3map.j', 'scripts' + BS + 'war3map.j', 'war3map.lua', 'scripts' + BS + 'war3map.lua',
                  'war3map.wts', 'war3map.imp'))
    for n in sorted(x for x in names if x):
        b = m.read(n)
        if b is not None:
            files[norm(n)] = b
    return files


class Stock:
    def __init__(self, root='auto'):
        if root == 'auto':
            root = os.environ.get('WC3_STOCK_DATA') or os.path.join(ROOT, 'external', 'wc3data', 'warpack-stock-data-0.0.1', 'data')
            if not os.path.isabs(root) and not os.path.isdir(root):
                root = os.path.join(ROOT, root)
        self.root = root if root and os.path.isdir(root) else None
        self.cache = {}
        with open(os.path.join(HERE, 'stock_unit_lists.json'), encoding='utf8') as f:
            self.lists = json.load(f)
        with open(os.path.join(ROOT, 'data', 'wc3', 'attachment_points.json'), encoding='utf8') as f:
            self.attach = json.load(f)

    def get(self, rel):
        if rel in self.cache:
            return self.cache[rel]
        out = {}
        if self.root:
            import check_attack_sounds as S
            p = S.find_ci(self.root, rel)
            if p:
                data = S.rb(p)
                raw = S.read_slk(data) if rel.endswith('.slk') else S.read_ini(data)
                out = {k: {str(a).lower(): b for a, b in v.items()} for k, v in raw.items()}
        self.cache[rel] = out
        return out

    def profile(self, kind, oid):
        key = 'profile:' + kind
        if key not in self.cache:
            merged = {}
            if self.root:
                paths = sorted(glob.glob(os.path.join(self.root, 'units', '*' + kind + 'func.txt')))
                paths += sorted(glob.glob(os.path.join(self.root, 'units', '*' + kind + 'strings.txt')))
                names = ['units/' + os.path.basename(p) for p in paths] + ['units/' + kind + 'skin.txt']
                for n in names:
                    for k, v in self.get(n).items():
                        merged.setdefault(k, {}).update(v)
            self.cache[key] = merged
        return self.cache[key].get(oid, {})


class Content:
    def __init__(self, files, stock=None):
        self.files = {norm(k): v for k, v in files.items()}
        self.s = stock or Stock()
        self.wts = mapstrings.parse_wts(self.files.get('war3map.wts', b'')) if self.files.get('war3map.wts') else {}
        self.obj = {}
        for ext in R.OBJECT_EXT:
            d = {}
            for prefix in ('war3map.', 'war3mapskin.'):
                b = self.files.get(prefix + ext)
                if not b:
                    continue
                for oid, base, mods in parse(b, ext in ('w3a', 'w3d', 'w3q')):
                    if oid in d:
                        for f, vals in mods.items():
                            d[oid][1].setdefault(f, {}).update(vals)
                    else:
                        d[oid] = (base, {f: dict(v) for f, v in mods.items()})
            self.obj[ext] = d
        script = b''
        for n in ('war3map.j', 'scripts' + BS + 'war3map.j', 'war3map.lua', 'scripts' + BS + 'war3map.lua'):
            if self.files.get(n):
                script += self.files[n] + b'\n'
        self.script = strip_comments(script.decode('utf8', 'replace'))
        self.funcs = functions(self.script)
        self.out = []

    def add(self, level, code, msg):
        item = (level, code + ': ' + msg)
        if item not in self.out:
            self.out.append(item)

    def text(self, v):
        if v is None:
            return ''
        v = str(v)
        if re.fullmatch(r'TRIGSTR_0*\d+', v.strip()):
            r = mapstrings.resolve(v.strip(), self.wts)
            return '' if r is None else str(r)
        return v

    def u(self, uid, f, default=''):
        base, m = self.obj['w3u'].get(uid, (uid, {}))
        if f in m and m[f]:
            return self.text(m[f][min(m[f])])
        if f in ('upgr', 'uabi', 'urac', 'uhab'):
            return self.s.lists.get(base, {}).get(f, default)
        keys = {'umdl': 'file', 'unam': 'name', 'uupt': 'upgradeto'}
        if f in keys:
            v = self.s.profile('unit', base).get(keys[f])
            if v not in (None, ''):
                return v
        if f == 'umdl':
            idx = self.s.attach.get('units', {}).get(base)
            if idx:
                return idx[0]
        if f == 'uupt':
            return self.s.get('units/unitui.slk').get(base, {}).get('upgradeto', default)
        return default

    def acode(self, aid):
        base = self.obj['w3a'].get(aid, (aid, {}))[0]
        row = self.s.get('units/abilitydata.slk').get(base, {})
        if row.get('code') not in (None, '', '_', '-'):
            return row['code']
        a = self.s.attach.get('abilities', {}).get(base)
        return a.get('code', base) if a else base

    def avalue(self, aid, f, level, stock_key=None):
        base, m = self.obj['w3a'].get(aid, (aid, {}))
        vals = m.get(f, {})
        if level in vals:
            return self.text(vals[level]) if isinstance(vals[level], str) else vals[level]
        if 0 in vals:
            return self.text(vals[0]) if isinstance(vals[0], str) else vals[0]
        if stock_key:
            v = self.s.get('units/abilitydata.slk').get(base, {}).get((stock_key + str(level)).lower())
            if number(v) is not None:
                return number(v)
        return None

    def atext(self, aid, f, level, profile_key):
        base, m = self.obj['w3a'].get(aid, (aid, {}))
        vals = m.get(f, {})
        if level in vals:
            return self.text(vals[level])
        if 0 in vals:
            return self.text(vals[0])
        p = self.s.profile('ability', base).get(profile_key.lower(), '')
        if not p:
            return ''
        parts = split_profile(p)
        if level <= len(parts):
            return parts[level - 1]
        return parts[-1] if parts else ''

    def name(self, ext, oid, level=1):
        if ext == 'w3u':
            return self.u(oid, 'unam')
        base, m = self.obj[ext].get(oid, (oid, {}))
        f, kind = {'w3a': ('anam', 'ability'), 'w3q': ('gnam', 'upgrade'), 'w3t': ('unam', 'item')}[ext]
        vals = m.get(f, {})
        if vals:
            k = level if level in vals else min(vals)
            v = self.text(vals[k])
        else:
            v = self.s.profile(kind, base).get('name', '')
        return plain(v).strip('"')

    def decoration(self, aid):
        code = self.acode(aid)
        base, m = self.obj['w3a'].get(aid, (aid, {}))
        art = m.get('atat', {})
        art = list(art.values())
        if not art:
            st = self.s.attach.get('abilities', {}).get(base, {})
            art = [st.get('atat')] if st.get('atat') else []
        if code in DECOR_BASES:
            return True
        if code == 'Aasl':
            vals = [number(v) for f in ('Slo1', 'Slo2') for v in m.get(f, {}).values()]
            if code != base or aid in self.obj['w3a']:
                st = self.s.attach.get('abilities', {}).get(base, {})
                if not vals:
                    vals = [number(st.get('Slo1')), number(st.get('Slo2'))]
            return bool(art) and all(v in (None, 0.0) for v in vals)
        return False


def split_profile(p):
    p = str(p).strip()
    quoted = re.findall(r'"((?:[^"\\]|\\.)*)"', p)
    if quoted:
        return quoted
    return p.split(',')


def strip_comments(s):
    return re.sub(r'"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'|//[^\n]*|--[^\n]*',
                  lambda m: '' if m.group(0).startswith(('//', '--')) else m.group(0), s)


def functions(s):
    out = {}
    for m in re.finditer(r'^[ \t]*function[ \t]+(\w+)[ \t]+takes\b[^\n]*\n(.*?)^[ \t]*endfunction\b', s, re.M | re.S):
        out[m.group(1)] = m.group(2)
    if not out and s.strip():
        out['__lua__'] = s
    return out


def plural(name):
    n = re.escape(name)
    forms = [n + 's', n + 'es', n]
    if name.lower().endswith('y'):
        forms.append(re.escape(name[:-1]) + 'ies')
    return r'(?<!\w)(?:' + '|'.join(sorted(set(forms), key=len, reverse=True)) + r')(?!\w)'


def checker_upgrades(c):
    units = c.obj['w3u']
    names = {}
    for uid in units:
        n = c.name('w3u', uid)
        if n and len(n) >= 3:
            names[uid] = n
    recipients = {uid: set(ids(c.u(uid, 'upgr'))) for uid in units}
    for gid, (base, m) in c.obj['w3q'].items():
        for f in ('gub1', 'gtp1'):
            for level, raw in sorted(m.get(f, {}).items()):
                text = plain(c.text(raw))
                label = '%s.%s level %s' % (gid, f, level or 1)
                mentioned = set()
                listed_enumerations = []
                for sentence in re.split(r'(?<=[.!?;])\s+|\n', text):
                    if not sentence.strip():
                        continue
                    low = sentence.lower()
                    parts = re.split(r'\b(?:except(?: for)?|excluding|other than|but not|does not affect|do not affect)\b', sentence, maxsplit=1, flags=re.I)
                    positive = parts[0]
                    negative = parts[1] if len(parts) > 1 else ''
                    found = []
                    pos_work = positive
                    # Longest names first, so "Eel Knight Commander" is not also read as another unit.
                    groups = {}
                    for uid, n in names.items():
                        groups.setdefault(n.lower(), []).append(uid)
                    for key in sorted(groups, key=len, reverse=True):
                        pat = re.compile(plural(key), re.I)
                        if pat.search(pos_work):
                            found.extend(groups[key])
                            pos_work = pat.sub(lambda mm: ' ' * len(mm.group(0)), pos_work)
                    benefit = re.search(r'\b(increas\w*|improv\w*|affect\w*|appl(?:y|ies)|gives?|grants?|benefits?|for|gain\w*|receive\w*|unlock\w*|boost\w*|reduc\w*|regenerat\w*)\b', positive, re.I)
                    if benefit:
                        for key in set(names[u].lower() for u in found):
                            group = [u for u in found if names[u].lower() == key]
                            mentioned.update(group)
                            if not any(gid in recipients[u] for u in group):
                                dynamic = ("'%s'" % gid) in c.script
                                c.add('WARN' if dynamic else 'FAIL', 'upgrade_recipients',
                                      '%s names %s [%s], but that unit does not have the upgrade in upgr%s'
                                      % (label, names[group[0]], ','.join(group), '; verify the script effect' if dynamic else ''))
                        hm = re.search(r'\bheroes\b', positive, re.I)
                        if hm and not re.search(r'\b(?:no|not|non|without|against|enemy|enemies|hostile)\b[^,.;]{0,25}\bheroes\b', positive, re.I):
                            actual = [u for u in units if gid in recipients[u]]
                            races = {str(c.u(u, 'urac')).lower() for u in actual}
                            heroes = [u for u in units if u[0].isupper() and uid_custom(c, u)]
                            scoped = [h for h in heroes if not races or str(c.u(h, 'urac')).lower() in races]
                            excluding_some = bool(re.search(r'\b(?:some|certain|specific)\s+heroes\b', positive, re.I))
                            missing = [h for h in scoped if gid not in recipients[h]]
                            if missing and not excluding_some:
                                # A named hero already matched above is handled there.
                                c.add('FAIL', 'upgrade_recipients',
                                      '%s says heroes benefit, but %s do not have the upgrade in upgr'
                                      % (label, ', '.join('%s [%s]' % (names.get(h, h), h) for h in missing)))
                        if found:
                            listed_enumerations.extend(found)
                    if negative:
                        for uid, n in names.items():
                            if re.search(plural(n), negative, re.I) and gid in recipients[uid]:
                                c.add('FAIL', 'upgrade_recipients', '%s excludes %s [%s], but that unit has the upgrade'
                                      % (label, n, uid))
                if listed_enumerations:
                    # Only an explicit enumeration promises to list every recipient.
                    generic = re.search(r'\b(all|every|other|others|such as|including|etc|among|similar)\b|…|\.\.\.', text, re.I)
                    if not generic:
                        omitted = [u for u in units if gid in recipients[u] and u not in mentioned]
                        if omitted:
                            c.add('WARN', 'upgrade_recipients', '%s lists specific units but omits %s, which also have the upgrade'
                                  % (label, ', '.join('%s [%s]' % (names.get(u, u), u) for u in omitted)))


def uid_custom(c, uid):
    return uid in c.obj['w3u'] and c.obj['w3u'][uid][0] != uid


def norm_words(s):
    return re.sub(r'\s+', ' ', re.sub(r'[“”"!]', '', plain(s))).strip().lower()


def has_name(text, name):
    t, n = norm_words(text), norm_words(name)
    return bool(n) and re.search(r'(?<!\w)' + re.escape(n) + r'(?!\w)', t) is not None


def check_hotkeys(c):
    fields = {
        'w3u': ('utip', 'utub'),
        'w3a': ('atp1', 'aub1', 'aret', 'arut'),
        'w3q': ('gtp1', 'gub1'),
        'w3t': ('utip', 'utub'),
    }
    for ext, fs in fields.items():
        for oid, (base, m) in c.obj[ext].items():
            for f in fs:
                for level, raw in m.get(f, {}).items():
                    text = c.text(raw)
                    if '|' not in text:
                        continue
                    label = '%s.%s level %s' % (oid, f, level or 1)
                    # Remaining single-pipe sequences must be valid colour codes or text formatting.
                    rest = COLOR.sub("", text)
                    rest = rest.replace(B_PIPE + B_PIPE, "").replace(B_PIPE + "n", " ").replace(B_PIPE + "N", " ")
                    bad = re.findall(r'\|(?:[cC][^|\s]{0,7}|[^nNrR\s])?', rest)
                    bad = [b for b in bad if not re.match(r'\|[nN]', b)]
                    if bad:
                        c.add('FAIL', 'hotkey_colour', '%s contains a malformed colour code %r: %s' % (label, bad[0], text))
                        continue
                    name = c.name(ext, oid, level or 1)
                    if not name or not COLOR.search(text) or has_name(text, name):
                        continue
                    candidates = []
                    spans = list(re.finditer(r'\|[cC][0-9a-fA-F]{8}(.*?)(\|[rR]|$)', text))
                    # Each edit removes or replaces characters adjacent to, or inside, a highlighted span.
                    edits = []
                    for sp in spans:
                        content_start, content_end = sp.start(1), sp.end(1)
                        edits.append((content_start, content_end))
                        after = sp.end()
                        if after < len(text) and text[after].isalnum():
                            edits.append((after, after + 1))
                        before = sp.start()
                        if before > 0 and text[before - 1].isalnum():
                            edits.append((before - 1, before))
                    for a, b in edits:
                        candidates.append(text[:a] + text[b:])
                    # A wrong highlighted letter replaced the original letter.
                    for sp in spans:
                        if len(sp.group(1)) == 1:
                            for ch in set(name.lower()):
                                candidates.append(text[:sp.start(1)] + ch + text[sp.end(1):])
                    # Several mistyped reset codes in one title.
                    multi = text
                    changed = False
                    for sp in reversed(spans):
                        after = sp.end()
                        if sp.group(2) and after < len(text) and text[after:after + 1].lower() == 'r':
                            multi = multi[:after] + multi[after + 1:]
                            changed = True
                    if changed:
                        candidates.append(multi)
                    if any(has_name(x, name) for x in candidates):
                        c.add('FAIL', 'hotkey_colour', '%s changes the name %r; visible text is %r (source %s)'
                              % (label, name, plain(text), text))


def icon_like(p):
    b = norm(p).split(BS)[-1]
    return bool(re.match(r'(?:btn|disbtn|pasbtn|dispasbtn|atc|disatc)', b)) or any(
        x in norm(p) for x in ('commandbuttons', 'passivebuttons'))


def check_imports(c):
    files = c.files
    assets = []
    for n in files:
        if R.is_standard(n):
            continue
        if n.endswith(('.mdx', '.mdl')) or (n.endswith(('.blp', '.tga', '.dds', '.png')) and icon_like(n)):
            assets.append(n)
    if not assets:
        return
    refs = {}
    ignored = {'(listfile)', '(attributes)', '(signature)', 'war3map.imp', 'war3campaign.imp'}
    for n, b in files.items():
        if n in ignored or n.endswith('vibeforge_provenance.json'):
            continue
        if n.endswith(('.blp', '.tga', '.dds', '.png', '.jpg', '.wav', '.mp3', '.ogg', '.flac')):
            continue
        t = b.decode('latin1', 'replace').replace('/', BS).lower()
        t = t.replace(BS + BS, BS)
        if n.endswith('.j') or n.endswith('.lua'):
            # Preloading an asset does not use it.
            t = re.sub(r'(?m)^[^\n]*\b(?:preload|preloadend|preloadstart|preloadrefreshend)\s*\([^\n]*$', '', t)
            t = re.sub(r'(?m)^[^\n]*//[^\n]*$', lambda m: m.group(0).split('//', 1)[0], t)
        refs[n] = t

    icon_paths = set()
    separators = {chr(i): "\n" for i in range(32)}
    separators.update({c: "\n" for c in "\"',;=<>"})
    table = str.maketrans(separators)
    for t in refs.values():
        for chunk in t.translate(table).splitlines():
            chunk = chunk.strip()
            if chunk.endswith(('.blp', '.tga', '.dds', '.png')):
                icon_paths.add(chunk)

    def active_icons(db):
        return {p for p in icon_paths if p.rpartition(BS)[2] == db}

    def variants(n):
        v = {n}
        if n.endswith(('.mdx', '.mdl')):
            stem = model(n)
            v.update((stem + '.mdx', stem + '.mdl'))
            # Object data often omits the model extension.
            v.add(stem)
        if n.endswith(('.blp', '.tga', '.dds', '.png')):
            directory, _, b = n.rpartition(BS)
            prefix = directory + BS if directory else ''
            stem, ext = os.path.splitext(b)
            d = directory
            if 'commandbuttonsdisabled' in d or 'passivebuttonsdisabled' in d:
                d = d.replace('commandbuttonsdisabled', 'commandbuttons').replace('passivebuttonsdisabled', 'passivebuttons')
            db = b
            for dis, en in (('dispasbtn', 'pasbtn'), ('disbtn', 'btn'), ('disatc', 'atc')):
                if db.startswith(dis):
                    db = en + db[len(dis):]
                    break
            base = d + BS + db if d else db
            v.add(base)
            v.add(os.path.splitext(base)[0])
            # The game derives the disabled icon from the active icon wherever the active icon is stored.
            if db != b:
                for active in active_icons(db):
                    v.add(active)
        return v

    def contains(text, paths):
        for p in paths:
            start = 0
            while True:
                i = text.find(p, start)
                if i < 0:
                    break
                end = i + len(p)
                before = text[i - 1] if i else ''
                after = text[end] if end < len(text) else ''
                ok_before = not before or not (before.isalnum() or before in ('_', '-', BS))
                ok_after = not after or not (after.isalnum() or after in ('_', '-', '.', BS))
                if ok_before and ok_after:
                    return True
                start = i + 1
        return False

    # Start from files that are not themselves assets; follow references into models.
    asset_set = set(assets)
    roots = [t for n, t in refs.items() if n not in asset_set]
    used = set()
    queue = list(roots)
    combined = '\x00'.join(queue)
    for n in assets:
        if contains(combined, variants(n)):
            used.add(n)
    changed = True
    while changed:
        changed = False
        texts = [refs[n] for n in used if n in refs]
        for n in assets:
            if n in used:
                continue
            # A model's automatically loaded portrait.
            portrait = re.sub(r'_portrait\.(mdx|mdl)$', '', n)
            if portrait != n and any(model(u) == portrait for u in used):
                used.add(n)
                changed = True
                continue
            vs = variants(n)
            if any(contains(t, vs) for t in texts):
                used.add(n)
                changed = True

    stock_override = {}
    if c.s.root:
        # Files imported over an existing stock path replace that stock asset.
        stock_paths = set()
        for kind, key in (('unit', 'file'), ('ability', 'art')):
            c.s.profile(kind, '')
            for vals in c.s.cache.get('profile:' + kind, {}).values():
                if vals.get(key):
                    stock_paths.add(model(vals[key]))
        for n in assets:
            if model(n) in stock_paths:
                stock_override[n] = True

    for n in sorted(assets):
        if n not in used and n not in stock_override:
            kind = 'model' if n.endswith(('.mdx', '.mdl')) else 'icon'
            c.add('WARN', 'unused_import', 'imported %s %s is not used by object data, scripts or another used model; assign or remove it' % (kind, n))


def refs_to(funcs, body):
    out = []
    for m in re.finditer(r'\b([A-Za-z_]\w*)\s*\(|\bfunction\s+([A-Za-z_]\w*)', body):
        n = m.group(1) or m.group(2)
        if n in funcs and n not in out:
            out.append(n)
    return out


def triggers(body):
    """Return trigger registration groups: {trigger variable: [events and callbacks lines]}."""
    groups = {}
    for line in body.splitlines():
        m = re.search(r'\b(TriggerRegister\w*|TriggerAddAction|TriggerAddCondition|TriggerAddConditionBJ)\s*\(\s*([^,]+),', line)
        if m:
            groups.setdefault(m.group(2).strip(), []).append(line)
    return groups


def callbacks(line, funcs):
    return [n for n in re.findall(r'\b(\w+)\b', line) if n in funcs]


def walk(funcs, roots, later=False):
    seen, stack = set(), list(roots)
    while stack:
        fn = stack.pop()
        if fn in seen or fn not in funcs:
            continue
        seen.add(fn)
        body = funcs[fn]
        tr = triggers(body)
        blocked = set()
        for _, lines in tr.items():
            events = '\n'.join(l for l in lines if 'TriggerRegister' in l)
            if not events:
                continue
            initial = 'EVENT_GAME_TIMER' in events and 'EVENT_PLAYER' not in events
            spawn = bool(SPAWN_EVENT.search(events))
            if (later and not spawn) or (not later and not initial):
                for l in lines:
                    if 'TriggerAdd' in l:
                        blocked.update(callbacks(l, funcs))
        simple = []
        for line in body.splitlines():
            # Blizzard convenience registration: TriggerRegister...Simple(t, action)
            m = re.search(r'TriggerRegister\w*\s*\(', line)
            if m and SPAWN_EVENT.search(line) and not later:
                blocked.update(callbacks(line, funcs))
        for n in refs_to(funcs, body):
            if n not in blocked:
                simple.append(n)
        stack.extend(simple)
    return seen


def attached(c, fn):
    out = {}
    body = c.funcs.get(fn, '')
    for m in re.finditer(r'UnitAddAbility\s*\((.*?)\)', body):
        for aid in re.findall(r"'(.{4})'|FourCC\s*\(\s*[\"'](.{4})[\"']", m.group(1)):
            a = aid[0] or aid[1]
            if c.decoration(a):
                out['ability:' + a] = a
    for m in re.finditer(r'\b(?:AddSpecialEffectTarget|BlzAddSpecialEffectTarget)\s*\(\s*"([^"]+)"', body):
        p = m.group(1).replace(BS + BS, BS)
        out['effect:' + model(p)] = p
    return out


def check_attachments(c):
    fs = c.funcs
    if not fs:
        return
    if '__lua__' in fs:
        body = fs['__lua__']
        for key, value in attached(c, '__lua__').items():
            if value.startswith('') and not SPAWN_EVENT.search(body) and not all_object_data(c, key):
                c.add('WARN', 'attachment_later_units', 'Lua script adds decorative attachment %s, but no enter-map or creation event was found; verify later units receive it' % value)
        return
    start = walk(fs, [r for r in ('main', 'InitGlobals', 'InitCustomTriggers') if r in fs])
    later_roots = []
    for fn, body in fs.items():
        for _, lines in triggers(body).items():
            events = '\n'.join(l for l in lines if 'TriggerRegister' in l)
            if SPAWN_EVENT.search(events):
                for l in lines:
                    if 'TriggerAdd' in l:
                        later_roots.extend(callbacks(l, fs))
        # Repeating timers that scan for units can also dress newly created units.
        for m in re.finditer(r'TimerStart\s*\([^,\n]+,[^,\n]+,\s*true\s*,\s*function\s+(\w+)', body):
            later_roots.append(m.group(1))
    later = walk(fs, later_roots, later=True)
    covered = set()
    for fn in later:
        covered.update(attached(c, fn))
    for fn in sorted(start):
        if fn in later:
            continue
        for key, value in attached(c, fn).items():
            if key in covered or all_object_data(c, key):
                continue
            if key.startswith('effect:') and is_temporary_effect(fs, key):
                continue
            c.add('WARN', 'attachment_later_units',
                  '%s adds decorative attachment %s at map start, but no enter-map, training, construction or summon trigger adds it later; use such a trigger or object data'
                  % (fn, value))


def all_object_data(c, key):
    if not key.startswith('ability:'):
        return False
    aid = key.split(':', 1)[1]
    return any(aid in ids(c.u(u, 'uabi')) for u in c.obj['w3u'])


def is_temporary_effect(fs, key):
    # Temporary spell visuals are removed through a destruction call in the same script.
    p = key.split(':', 1)[1]
    for body in fs.values():
        if p in norm(body).replace(BS + BS, BS) and re.search(r'\b(?:DestroyEffect|BlzDestroyEffect\w*|TriggerSleepAction)\b', body):
            return True
    return False


def global_aliases(s):
    aliases = {}
    for m in re.finditer(r"(?:constant\s+)?(?:integer\s+)?\b([A-Za-z_]\w*)\s*=\s*(?:'(.{4})'|FourCC\s*\(\s*[\"'](.{4})[\"']\s*\))", s):
        aliases.setdefault(m.group(2) or m.group(3), set()).add(m.group(1))
    return aliases


def closure(funcs, roots, limit=80):
    seen, stack = set(), list(roots)
    while stack and len(seen) < limit:
        f = stack.pop()
        if f in seen or f not in funcs:
            continue
        seen.add(f)
        stack.extend(refs_to(funcs, funcs[f]))
    return seen


def check_channels(c):
    aliases = global_aliases(c.script)
    fs = c.funcs
    for aid, (base, m) in c.obj['w3a'].items():
        if aid == base or c.acode(aid) != 'ANcl':
            continue
        tokens = [re.escape("'%s'" % aid),
                  r"FourCC\s*\(\s*[\"']%s[\"']\s*\)" % re.escape(aid)]
        tokens += [r'\b%s\b' % re.escape(a) for a in aliases.get(aid, ())]
        pat = re.compile('|'.join(tokens))
        handlers = []
        for fn, body in fs.items():
            for line in body.splitlines():
                if not pat.search(line):
                    continue
                if NON_EFFECT.search(line):
                    continue
                # Assignment into a local alias is still a reference; follow the handler.
                handlers.append(fn)
        effective = False
        for fn in handlers:
            reachable = closure(fs, [fn])
            # A condition function can register with a trigger whose action performs the effect.
            for other in fs.values():
                for _, lines in triggers(other).items():
                    joined = '\n'.join(lines)
                    if re.search(r'\b%s\b' % re.escape(fn), joined):
                        for l in lines:
                            if 'TriggerAdd' in l:
                                reachable |= closure(fs, callbacks(l, fs))
            for f in reachable:
                for line in fs[f].splitlines():
                    t = line.strip()
                    if not t or NON_EFFECT.search(t):
                        continue
                    if re.match(r'(?:if|elseif)\b', t):
                        continue
                    if re.search(r'\b(?:call|return)\b|=', t) or re.match(r'\w+\s*\(', t):
                        if re.search(r'\b(?:GetSpellAbilityId|GetSpellTargetUnit|GetTriggerUnit|GetSpellTargetX|GetSpellTargetY|GetUnitAbilityLevel|GetLearnedSkill)\s*\(', t) and not re.search(r'\b(?:UnitDamage\w*|SetUnit\w*|Create\w*|Issue\w*)\s*\(', t):
                            continue
                        if re.match(r'(?:local\s+)?(?:integer\s+)?\w+\s*=\s*.*$', t) and pat.search(t):
                            continue
                        if re.search(r'\breturn\s+', t) and pat.search(t):
                            continue
                        effective = True
                        break
                if effective:
                    break
            if effective:
                break
        if not effective:
            c.add('FAIL', 'channel_no_effect', '%s (%s) is based on Channel but has no scripted effect; implement its effect or remove it'
                  % (aid, c.name('w3a', aid)))


NUM = r'(\d+(?:\.\d+)?(?:\s*/\s*\d+(?:\.\d+)?)*)'
DUR_FIELDS = {
    'cooldown': [('acdn', 'Cool')],
    'mana': [('amcs', 'Cost')],
    'duration': [('adur', 'Dur'), ('ahdu', 'HeroDur')],
    'range': [('aran', 'Rng')],
    'area': [('aare', 'Area')],
}
PHRASES = [
    ('cooldown', re.compile(r'(?:cooldown(?:\s+of)?\s*[:=]?\s*)' + NUM, re.I)),
    ('cooldown', re.compile(NUM + r'\s*(?:-|–)?\s*(?:seconds?|secs?|s)\s+cooldown\b', re.I)),
    ('mana', re.compile(r'(?:costs?|consumes?|uses?|mana(?:\s+cost)?\s*[:=])\s*' + NUM + r'\s*mana\b', re.I)),
    ('mana', re.compile(r'\bmana(?:\s+cost)?\s*:\s*' + NUM, re.I)),
    ('duration', re.compile(r'\b(?:lasts?|lasting|duration(?:\s+of)?\s*[:=]?)\s*(?:for\s*)?' + NUM + r'\s*(?:seconds?|secs?)\b', re.I)),
    ('range', re.compile(r'\b(?:cast(?:ing)?\s+range|range)\s*(?:of|:)?\s*' + NUM, re.I)),
    ('heal', re.compile(r'\b(?:heals?|restores?|repairs?)\b(?:(?![.;\n]|\bper\b|\d).){0,65}?' + NUM + r'\s*(?:hit\s*points?|health|hp|life)\b(?!\s*(?:per|/)\s*(?:second|sec))', re.I)),
    ('regen', re.compile(r'\b(?:regenerat\w*|restores?|heals?|recovers?)\b(?:(?![.;\n]).){0,45}?' + NUM + r'\s*(?:hit\s*points?|health|hp|life)\s*(?:per|/)\s*(?:second|sec)\b', re.I)),
    ('damage', re.compile(r'\b(?:deals?|dealing|inflicts?|causes?)\s+' + NUM + r'\s+(?:points?\s+of\s+)?(?:\w+\s+)?damage\b', re.I)),
]


def ability_data_fields(c, aid):
    code = c.acode(aid)
    base, m = c.obj['w3a'].get(aid, (aid, {}))
    result = {}
    meta = c.s.get('units/abilitymetadata.slk')
    for f, row in meta.items():
        if str(row.get('field', '')).lower() == 'data':
            use = ids(row.get('usespecific', ''))
            if code in use or base in use:
                idx = int(number(row.get('data')) or 0)
                if 1 <= idx <= 9:
                    result[f] = 'Data' + chr(64 + idx)
    fallback = {'Hea1': ('Ahea', 'DataA'), 'Uau2': ('AUau', 'DataB'), 'Uau1': ('AUau', 'DataA'),
                'Htb1': ('AHtb', 'DataA')}
    for f, (co, key) in fallback.items():
        if code == co:
            result.setdefault(f, key)
    for f in m:
        if f in result:
            continue
    return result


def check_numbers(c):
    for aid, (base, m) in c.obj['w3a'].items():
        written = [f for f in ('aub1', 'arut', 'atp1') if f in m]
        if not written:
            continue
        count = number(c.avalue(aid, 'alev', 0)) 
        if count is None:
            count = number(c.s.get('units/abilitydata.slk').get(base, {}).get('levels')) or max(
                [1] + [lv for f in ('aub1', 'atp1') for lv in m.get(f, {})])
        count = max(1, min(20, int(count)))
        data = ability_data_fields(c, aid)
        code = c.acode(aid)
        for f in written:
            levels = range(1, count + 1) if f != 'arut' else [1]
            for lv in levels:
                key = {'aub1': 'ubertip', 'arut': 'researchubertip', 'atp1': 'tip'}[f]
                text = plain(c.atext(aid, f, lv, key))
                if not text:
                    continue
                text = re.sub(r'<[^>]*>', '', text)
                for kind, pat in PHRASES:
                    for match in pat.finditer(text):
                        vals = [float(x) for x in re.split(r'\s*/\s*', match.group(1))]
                        targets = [(lv, vals[0])]
                        if len(vals) > 1:
                            if len(vals) == count:
                                targets = list(enumerate(vals, 1))
                            else:
                                continue
                        for target, shown in targets:
                            expected = []
                            if kind in DUR_FIELDS:
                                for df, sk in DUR_FIELDS[kind]:
                                    v = number(c.avalue(aid, df, target, sk))
                                    if v is not None:
                                        expected.append(v)
                            else:
                                specific = {
                                    ('heal', 'Ahea'): ['Hea1'],
                                    ('regen', 'AUau'): ['Uau2'],
                                    ('damage', 'AHtb'): ['Htb1'],
                                }.get((kind, code))
                                chosen = {df: sk for df, sk in data.items() if not specific or df in specific}
                                for df, sk in chosen.items():
                                    v = number(c.avalue(aid, df, target, sk))
                                    if v is not None:
                                        expected.extend((v, v * 100))
                                if code == 'ANcl':
                                    # Channel values are commonly implemented in the script.
                                    expected = script_numbers(c, aid)
                            expected = [v for v in expected if v is not None]
                            if not expected:
                                continue
                            if any(abs(abs(v) - shown) < 0.011 for v in expected):
                                continue
                            # Scripted abilities can override stock values at runtime.
                            scripted = ("'%s'" % aid) in c.script or aid in global_aliases(c.script)
                            if scripted and any(abs(v - shown) < 0.011 for v in script_numbers(c, aid)) and kind not in ('cooldown', 'mana'):
                                continue
                            level = 'WARN' if (scripted or (kind in ('heal', 'regen', 'damage') and code not in ('Ahea', 'AUau', 'AHtb'))) else 'FAIL'
                            unique = []
                            if kind in DUR_FIELDS:
                                unique = expected
                            elif code in ('Ahea', 'AUau', 'AHtb') and kind in ('heal', 'regen', 'damage'):
                                unique = expected[::2] if kind in ('heal', 'regen', 'damage') else expected
                            else:
                                unique = expected[::2]
                            c.add(level, 'tooltip_numbers', '%s.%s level %d says %s %s, but data has %s'
                                  % (aid, f, target, fmt(shown), kind, ', '.join(fmt(v) for v in dict.fromkeys(unique[:8]))))
    check_upgrade_numbers(c)


def script_numbers(c, aid):
    aliases = global_aliases(c.script).get(aid, set())
    pats = [r"'%s'" % re.escape(aid)] + [r'\b%s\b' % re.escape(a) for a in aliases]
    roots = [fn for fn, body in c.funcs.items() if any(re.search(p, body) for p in pats)]
    out = []
    for fn in closure(c.funcs, roots):
        for x in re.findall(r'(?<![\w.])\d+(?:\.\d+)?', re.sub(r"'[^'\n]{4}'", '', c.funcs[fn])):
            out.append(float(x))
    return out


def check_upgrade_numbers(c):
    stock = c.s.get('units/upgradedata.slk')
    for gid, (base, m) in c.obj['w3q'].items():
        for f in ('gub1', 'gtp1'):
            for level, raw in m.get(f, {}).items():
                lv = level or 1
                text = plain(c.text(raw))
                patterns = [
                    ('ratd', re.compile(r'(?:attack(?:\s+damage)?|damage)\s*(?:by|of|\+)?\s*\+?\s*' + NUM + r'(?!\s*%)(?!\s*(?:hit|second))', re.I)),
                    ('ratd', re.compile(r'\+' + NUM + r'\s+(?:attack\s+)?damage\b', re.I)),
                    ('rarm', re.compile(r'\barmor\s*(?:by|\+)\s*\+?\s*' + NUM + r'(?!\s*%)', re.I)),
                    ('rarm', re.compile(r'\+' + NUM + r'\s+armor\b', re.I)),
                ]
                for effect, pat in patterns:
                    for match in pat.finditer(text):
                        expected = []
                        for i in range(1, 5):
                            st = stock.get(base, {})
                            def get(field, sk):
                                vals = m.get(field + str(i), {})
                                if vals:
                                    return vals[min(vals)]
                                return st.get(sk + str(i))
                            if str(get('gef', 'effect')) == effect:
                                b = number(get('gba', 'base'))
                                inc = number(get('gmo', 'mod'))
                                if b is not None:
                                    inc = inc or 0.0
                                    expected.extend((b + inc * (lv - 1), b, inc if lv > 1 else b))
                        if expected:
                            shown = [float(x) for x in re.split(r'\s*/\s*', match.group(1))]
                            check = shown[lv - 1] if len(shown) >= lv and len(shown) > 1 else shown[0]
                            if not any(abs(abs(v) - check) < 0.011 for v in expected):
                                c.add('FAIL', 'tooltip_numbers', '%s.%s level %d says %s, but upgrade data has %s'
                                      % (gid, f, lv, fmt(check), ', '.join(fmt(v) for v in dict.fromkeys(expected))))


def spell_model(p):
    p = model(p)
    return bool(re.search(r'(^|\\)abilities\\(?:spells|items|weapons)\\', p))


def check_spell_decor(c):
    for ext, field, kind in (('w3u', 'umdl', 'unit'), ('w3t', 'ifil', 'item'), ('w3d', 'bfil', 'destructable'),
                             ('w3b', 'bfil', 'destructable')):
        for oid, (base, m) in c.obj[ext].items():
            for v in m.get(field, {}).values():
                v = c.text(v)
                if v and spell_model(v):
                    n = ''
                    for nf in ('unam', 'bnam', 'anam'):
                        if nf in m and m[nf]:
                            n = plain(c.text(m[nf][min(m[nf])]))
                    # Invisible dummy casters are not persistent decorations.
                    if re.search(r'\b(dummy|helper)\b', n, re.I):
                        continue
                    c.add('FAIL', 'spell_effect_decoration', '%s %s uses spell effect %s as its model; use a physical decoration'
                          % (kind, oid, v))
    for aid, (base, m) in c.obj['w3a'].items():
        if not c.decoration(aid):
            continue
        for v in m.get('atat', {}).values():
            for p in ids(c.text(v)):
                if spell_model(p):
                    c.add('FAIL', 'spell_effect_decoration', 'persistent attachment ability %s uses spell effect %s; use a physical decoration' % (aid, p))
    fs = c.funcs
    start = walk(fs, [r for r in ('main', 'InitGlobals', 'InitCustomTriggers') if r in fs])
    for fn in sorted(start):
        body = fs[fn]
        for m in re.finditer(r'(?m)^[^\n]*\b(?:AddSpecialEffect(?:Target|Loc|TargetUnitBJ|LocBJ)?|BlzAddSpecialEffect\w*)\s*\(\s*"([^"]+)"[^\n]*$', body):
            p = m.group(1).replace(BS + BS, BS)
            if not spell_model(p):
                continue
            line = m.group(0)
            if re.search(r'\bDestroyEffect\s*\(\s*(?:AddSpecialEffect|BlzAddSpecialEffect)', line):
                continue
            assigned = re.match(r'\s*(?:local\s+effect\s+|set\s+)([\w\[\]]+)\s*=', line)
            if assigned:
                var = assigned.group(1)
                if any(re.search(r'\bDestroyEffect\s*\(\s*' + re.escape(var) + r'\s*\)', b) for b in fs.values()):
                    continue
            elif 'AddSpecialEffect' in line and re.search(r'DestroyEffect\s*\(\s*GetLastCreatedEffectBJ', body):
                continue
            c.add('WARN', 'spell_effect_decoration', '%s creates spell effect %s at map start without visibly removing it; use a physical decoration for permanent scenery'
                  % (fn, p))


def check_halls(c):
    units = c.obj['w3u']
    halls = {u for u, (b, m) in units.items() if b in HALLS}
    graph = {u: set() for u in halls}
    for u in halls:
        for v in ids(c.u(u, 'uupt')):
            if v in halls:
                graph[u].add(v)
                graph[v].add(u)

    def look(u):
        attachments = []
        for a in ids(c.u(u, 'uabi')):
            if c.decoration(a):
                _, m = c.obj['w3a'].get(a, (a, {}))
                art = list(m.get('atat', {}).values())
                if not art:
                    b = c.obj['w3a'].get(a, (a, {}))[0]
                    art = [c.s.attach.get('abilities', {}).get(b, {}).get('atat', '')]
                attachments.extend(model(c.text(x)) for x in art if x)
        _, m = units[u]
        textures = []
        for f in ('utex', 'uimz'):
            textures.extend(norm(c.text(v)) for v in m.get(f, {}).values())
        return (model(c.u(u, 'umdl')), tuple(sorted(attachments)), tuple(textures))

    seen = set()
    for root in sorted(halls):
        if root in seen:
            continue
        comp, stack = [], [root]
        while stack:
            u = stack.pop()
            if u in seen:
                continue
            seen.add(u)
            comp.append(u)
            stack.extend(graph[u] - seen)
        comp.sort()
        for i, a in enumerate(comp):
            for b in comp[i + 1:]:
                if not (uid_custom(c, a) or uid_custom(c, b) or 'umdl' in units[a][1] or 'umdl' in units[b][1]):
                    continue
                la, lb = look(a), look(b)
                if la[0] and la == lb:
                    c.add('WARN', 'main_hall_tiers', 'main-hall tiers %s and %s have the same appearance (%s); give each tier a visibly different model or physical attachments'
                          % (a, b, la[0]))


def race_units(c):
    """Custom units that belong to a custom race: custom ids whose race is a playable race."""
    out = {}
    for uid, (base, m) in c.obj['w3u'].items():
        if not uid_custom(c, uid):
            continue
        race = str(c.u(uid, 'urac')).lower()
        out.setdefault(race, []).append(uid)
    return out


def custom_race_groups(c):
    groups = race_units(c)
    return {r: u for r, u in groups.items() if len(u) >= 8 and r in ('human', 'orc', 'undead', 'nightelf')}


def check_stock_look(c):
    for race, units in custom_race_groups(c).items():
        plain_stock = []
        for uid in sorted(units):
            _, m = c.obj['w3u'][uid]
            mdl = model(c.u(uid, 'umdl'))
            if not mdl or mdl.startswith('war3mapimported'):
                continue
            if 'umdl' in m and any(model(c.text(v)).startswith('war3mapimported') for v in m['umdl'].values()):
                continue
            dressed = False
            for a in ids(c.u(uid, 'uabi')):
                if c.decoration(a):
                    dressed = True
            name = c.name('w3u', uid)
            if re.search(r'\b(dummy|helper)\b', name, re.I):
                continue
            if not dressed:
                plain_stock.append(uid)
        if len(plain_stock) >= 4 and len(plain_stock) * 2 >= len(units):
            c.add('WARN', 'stock_tint_look', 'custom race (%s): %d of %d objects use a stock model without an imported model or a permanent attachment in object data (%s); a tint or scale alone does not make a distinct silhouette'
                  % (race, len(plain_stock), len(units), ', '.join(plain_stock[:12])))


def hero_ids(c):
    return sorted(u for u, (b, m) in c.obj['w3u'].items() if uid_custom(c, u) and u[0].isupper() and ids(c.u(u, 'uhab')))


def check_hero_requirements(c):
    for h in hero_ids(c):
        req = ids(c.u(h, 'ureq'))
        if req:
            c.add('WARN', 'hero_tier_requirement', 'hero %s [%s] requires %s; in a classic race every hero is trainable from tier 1 and the hall tier only limits the number of heroes'
                  % (c.name('w3u', h), h, ', '.join(req)))


def primary(c, h):
    base, m = c.obj['w3u'].get(h, (h, {}))
    if 'upra' in m and m['upra']:
        return str(m['upra'][min(m['upra'])]).upper()
    return str(c.s.get('units/unitbalance.slk').get(base, {}).get('primary', '')).upper()


def hero_abilities(c, h):
    return [a for a in ids(c.u(h, 'uhab')) if a in c.obj['w3a'] or True]


def is_ultimate(c, a):
    base, m = c.obj['w3a'].get(a, (a, {}))
    lv = m.get('arlv', {})
    if lv:
        return number(lv[min(lv)]) == 6
    row = c.s.get('units/abilitydata.slk').get(base, {})
    return str(row.get('reqlevel', '')) == '6'


def variant_pair(c, a, b):
    na, nb = c.name('w3u', a).lower(), c.name('w3u', b).lower()
    if na and nb and (na in nb or nb in na):
        return True
    ups = set(ids(c.u(a, 'uupt'))) | set(ids(c.u(b, 'uupt')))
    return a in ups or b in ups


def hero_attack_type(c, h):
    """Melee or ranged, from the enabled weapon; empty when unknown."""
    base, m = c.obj['w3u'].get(h, (h, {}))
    row = c.s.get('units/unitweapons.slk').get(base, {})
    enabled = str(c.u(h, 'uaen') or row.get('weapson', '1')).strip()
    field, col = ('ua2w', 'weaptp2') if enabled == '2' else ('ua1w', 'weaptp1')
    w = str(c.u(h, field) or row.get(col, '')).strip().lower()
    if w == 'normal':
        return 'melee'
    if w in ('missile', 'msplash', 'mbounce', 'mline', 'artillery', 'aline', 'artilleryline', 'instant'):
        return 'ranged'
    return ''


def hero_intent(c, a):
    text = plain(ability_text(c, a))
    out = effect_classes(text)
    t = text.lower()
    if re.search(r'\b(regenerat\w*|restor\w*)\b', t) and re.search(r'\b(mana|life|hit points|health)\b', t):
        out.add('restore')
    if re.search(r'\b(aura)\b', t):
        out.add('aura')
    if re.search(r'\b(invisible|invisibility|unseen|undetected)\b', t):
        out.add('stealth')
    if re.search(r'\b(root|roots|rooted|entangle\w*|immobiliz\w*|binds?|bound)\b', t):
        out.add('root')
    return out


def same_intent(e1, e2):
    common = e1 & e2
    # Plain damage alone is too common to indicate the same hero role.
    if not common or common == {'damage'}:
        return False
    return len(common) * 2 >= len(e1 | e2)


def similar_hero_abilities(c, a, b):
    """Maximum one-to-one matching of abilities with the same base or similar Channel intent."""
    aa = list(dict.fromkeys(hero_abilities(c, a)))
    bb = list(dict.fromkeys(hero_abilities(c, b)))

    def similar(x, y):
        cx, cy = c.acode(x), c.acode(y)
        bx = c.obj['w3a'].get(x, (x, {}))[0]
        by = c.obj['w3a'].get(y, (y, {}))[0]
        if cx == 'ANcl' or cy == 'ANcl':
            return cx == cy and same_intent(hero_intent(c, x), hero_intent(c, y))
        return bx == by or cx == cy

    edges = {i: [j for j, y in enumerate(bb) if similar(x, y)] for i, x in enumerate(aa)}
    match = {}

    def assign(i, seen):
        for j in edges[i]:
            if j in seen:
                continue
            seen.add(j)
            if j not in match or assign(match[j], seen):
                match[j] = i
                return True
        return False

    for i in range(len(aa)):
        assign(i, set())
    return [(aa[i], bb[j]) for i, j in sorted((i, j) for j, i in match.items())]


def check_hero_roles(c):
    heroes = hero_ids(c)
    for i, a in enumerate(heroes):
        for b in heroes[i + 1:]:
            pa, pb = primary(c, a), primary(c, b)
            if not pa or pa != pb or variant_pair(c, a, b):
                continue
            ca = {c.acode(x) for x in hero_abilities(c, a)}
            cb = {c.acode(x) for x in hero_abilities(c, b)}
            shared = (ca & cb) - {'ANcl'}
            if len(shared) >= 2:
                c.add('WARN', 'hero_role_overlap', 'heroes %s [%s] and %s [%s] share primary attribute %s and %d ability bases (%s); give each hero a distinct role'
                      % (c.name('w3u', a), a, c.name('w3u', b), b, pa, len(shared), ', '.join(sorted(shared))))
                continue
            ta, tb = hero_attack_type(c, a), hero_attack_type(c, b)
            if ta and ta == tb:
                pairs = similar_hero_abilities(c, a, b)
                if len(pairs) >= 2:
                    c.add('WARN', 'hero_role_overlap', 'heroes %s [%s] and %s [%s] share primary attribute %s, %s attacks and %d similar abilities (%s); give each hero a distinct role'
                          % (c.name('w3u', a), a, c.name('w3u', b), b, pa, ta, len(pairs),
                             ', '.join(x + '/' + y for x, y in pairs)))


def ability_text(c, a):
    return ' '.join([c.name('w3a', a)] + [c.atext(a, 'aub1', l, 'ubertip') for l in (1,)])


def effect_classes(text):
    t = text.lower()
    out = set()
    if re.search(r'\bdamag', t):
        out.add('damage')
    if SLOW_WORDS.search(t):
        out.add('slow')
    if re.search(r'\b(summon|summons|raise|raises|animate|revive|revives)\b', t):
        out.add('summon')
    if re.search(r'\b(stun|stuns|stunned)\b', t):
        out.add('stun')
    if re.search(r'\b(heal|heals|mend|mends)\b', t):
        out.add('heal')
    if re.search(r'\b(silence|silences)\b', t):
        out.add('silence')
    return out


def check_ultimates(c):
    ults = []
    for h in hero_ids(c):
        for a in hero_abilities(c, h):
            if is_ultimate(c, a):
                ults.append((h, a))
    for i, (h1, a1) in enumerate(ults):
        for h2, a2 in ults[i + 1:]:
            if h1 == h2 or variant_pair(c, h1, h2):
                continue
            area1 = number(c.avalue(a1, 'aare', 1, 'area')) or 0
            area2 = number(c.avalue(a2, 'aare', 1, 'area')) or 0
            e1, e2 = effect_classes(ability_text(c, a1)), effect_classes(ability_text(c, a2))
            if area1 > 0 and area2 > 0 and len(e1 & e2) >= 2 and 'damage' in (e1 & e2):
                c.add('WARN', 'ultimate_overlap', 'ultimates %s [%s] of %s and %s [%s] of %s share the same effects (%s); give each ultimate a distinct effect'
                      % (c.name('w3a', a1), a1, h1, c.name('w3a', a2), a2, h2, ', '.join(sorted(e1 & e2))))


SLOW_WORDS = re.compile(r'\b(slow|slows|slowed|slowing)\b', re.I)


def check_effect_redundancy(c):
    groups = custom_race_groups(c)
    if not groups:
        return
    race_abils = set()
    for units in groups.values():
        for u in units:
            race_abils.update(ids(c.u(u, 'uabi')))
            race_abils.update(ids(c.u(u, 'uhab')))
    slow_bases = {'Aspo', 'Aslo', 'Acrs', 'ACsw'}
    slows = []
    by_base = {}
    for a in sorted(race_abils):
        if a not in c.obj['w3a']:
            continue
        code = c.acode(a)
        text = c.atext(a, 'aub1', 1, 'ubertip')
        if re.search(r'\b(internal|helper|dummy)\b', (c.name('w3a', a) + ' ' + (text or '')), re.I):
            continue
        _, am = c.obj['w3a'][a]
        if any((number(v) or 0) < 0 for v in am.get('abpy', {}).values()):
            continue
        if code in slow_bases or SLOW_WORDS.search(text or ''):
            slows.append(a)
        if code != 'ANcl':
            by_base.setdefault(code, []).append(a)
    if len(slows) >= 5:
        c.add('WARN', 'effect_redundancy', '%d race abilities slow targets (%s); vary the control effects so that a slow stays a distinct feature'
              % (len(slows), ', '.join(slows)))
    for code, lst in sorted(by_base.items()):
        if len(lst) >= 2 and code in slow_bases | {'Apo2', 'Aens', 'Ahea', 'Atru'}:
            c.add('WARN', 'effect_redundancy', 'abilities %s share the stock base %s; give each a distinct mechanic'
                  % (', '.join(lst), code))


def check_files(files, stock=None):
    c = Content(files, stock)
    if not c.s.root:
        c.add('WARN', 'stock_data', 'stock data is not installed; inherited values may not have been checked')
    for fn in (checker_upgrades, check_hotkeys, check_imports, check_attachments, check_channels,
               check_numbers, check_spell_decor, check_halls,
               check_stock_look, check_hero_requirements, check_hero_roles, check_ultimates,
               check_effect_redundancy):
        fn(c)
    return c.out


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    if not args:
        print('usage: check_race_content.py MAP.w3x|pack_dir [...]')
        return 2
    rc = 0
    stock = Stock()
    for path in args:
        try:
            out = check_files(read_files(path), stock)
        except (OSError, ValueError, KeyError, IndexError, struct.error) as ex:
            out = [('FAIL', 'race_content: cannot read %s: %s' % (path, ex))]
        for level, msg in out:
            print('%s %s' % (level, msg))
        fail = sum(1 for level, _ in out if level == 'FAIL')
        print('RESULT %s: %s (%d FAIL)' % ('FAIL' if fail else 'PASS', path, fail))
        rc |= bool(fail)
    return rc


if __name__ == '__main__':
    sys.exit(main())
