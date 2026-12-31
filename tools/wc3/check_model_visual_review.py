#!/usr/bin/env python3
"""Require recorded viewer inspections of custom models and block monotonous attachment dressing (WC3-HYBRID-MODELS).

Usage:
  python3 tools/wc3/check_model_visual_review.py MAP.w3x [...]
  python3 tools/wc3/check_model_visual_review.py MAP.w3x --list
--list prints a template review line with the current fingerprint for every object that needs inspection.
Records are read only from Design_Note_<map>.md beside the map.
Exit code: 0 = pass, 1 = FAIL.
"""
import argparse
import glob
import hashlib
import json
import os
import re
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
sys.path[:0] = [HERE, os.path.join(ROOT, 'tools', 'lib'), os.path.join(ROOT, 'tools', 'lib', 'wc3')]
import check_attachment_dressing as AD

VISUAL = ('umdl', 'uclr', 'uclg', 'uclb', 'usca')
PLACEHOLDER = re.compile(r'^(todo|tbd|none|n/a|-+|\.\.\.)$', re.I)


def own_note(path):
    absolute = os.path.abspath(path)
    folder, name = os.path.split(absolute)
    if os.path.isdir(absolute) and name.lower().endswith(('.w3x', '.w3m')):
        outer = os.path.join(os.path.dirname(absolute), 'Design_Note_%s.md' % os.path.splitext(name)[0])
        if os.path.isfile(outer):
            return outer
    stem = name if os.path.isdir(absolute) and not name.lower().endswith(('.w3x', '.w3m')) else os.path.splitext(name)[0]
    return os.path.join(folder, 'Design_Note_%s.md' % stem)


def note_base(path):
    return os.path.dirname(os.path.abspath(path))


def images_ok(data):
    return (data.startswith(b'\x89PNG\r\n\x1a\n') or data.startswith(b'\xff\xd8\xff')
            or data[:6] in (b'GIF87a', b'GIF89a') or data[:2] == b'BM'
            or (data[:4] == b'RIFF' and data[8:12] == b'WEBP'))


def concrete(text):
    t = text.strip()
    if not t or PLACEHOLDER.match(t) or re.search(r'<[^>]*>', t) or re.search(r'\b(TODO|TBD)\b', t, re.I):
        return False
    return len(re.findall(r'[A-Za-z][A-Za-z\'-]*', t)) >= 4


def clean_notes(text):
    text = text.lstrip('\ufeff')
    return re.sub(r'<!--.*?-->', '', text, flags=re.S)


def parse_notes(text, fails):
    reviews, exempt, extra = {}, set(), set()
    for raw in clean_notes(text).splitlines():
        line = raw.strip()
        m = re.match(r'^(?:[-*]\s+)?(?:\[[ xX]\]\s+)?\x60?(MODEL_REVIEW|MODEL_DRESSING_REPEAT_OK|HYBRID_MODEL)\b\s*:?\s*(.*)$', line)
        if not m:
            continue
        kind, rest = m.group(1), m.group(2).strip().rstrip('\x60').strip()
        parts = [p.strip() for p in rest.split('::')]
        ids = [x.strip() for x in parts[0].split(',') if x.strip()]
        if not ids or any(not re.fullmatch(r'[A-Za-z0-9_]{4}', x) for x in ids):
            fails.append('invalid %s line: %s; name the four-character object ids' % (kind, line))
            continue
        if kind == 'HYBRID_MODEL':
            if len(parts) == 2 and parts[1]:
                extra.update(ids)
            else:
                fails.append('invalid HYBRID_MODEL line: %s; expected HYBRID_MODEL: <id,id> :: <base model and combined parts>' % line)
        elif kind == 'MODEL_DRESSING_REPEAT_OK':
            if len(parts) == 2 and concrete(parts[1]):
                exempt.update(ids)
            else:
                fails.append('invalid MODEL_DRESSING_REPEAT_OK line for %s; give a concrete reason in this map\'s own design note' % ','.join(ids))
        else:
            if len(ids) != 1 or len(parts) != 4 or not re.fullmatch(r'[0-9a-f]{12}', parts[2]) or not concrete(parts[3]):
                fails.append('invalid MODEL_REVIEW line for %s; expected MODEL_REVIEW: <one id> :: <render image> :: <fingerprint> :: <comparison with the concept>'
                             % ','.join(ids))
                continue
            reviews.setdefault(ids[0], []).append((parts[1], parts[2], parts[3]))
    return reviews, exempt, extra

def inventory(path, data=None):
    absolute = os.path.abspath(path)
    if not os.path.exists(absolute):
        raise OSError('%s does not exist' % path)
    if not os.path.isdir(absolute):
        with open(absolute, 'rb') as f:
            blob = f.read()
        if not any(blob[o:o + 4] == b'MPQ' + bytes([26]) for o in range(0, len(blob), 512)):
            raise ValueError('%s is not a Warcraft III map archive' % path)
    data = data or AD.Data()
    c = AD.Checker(data, AD.Pack(absolute))
    fails = []
    note = own_note(absolute)
    text = ''
    if os.path.isfile(note):
        with open(note, encoding='utf8', errors='replace') as f:
            text = f.read()
    reviews, exempt, extra = parse_notes(text, fails)

    folder = absolute if os.path.isdir(absolute) else os.path.dirname(absolute)
    race_ids = set()
    for p in sorted(glob.glob(os.path.join(folder, 'race_*.json'))):
        with open(p, encoding='utf8') as f:
            race = json.load(f)
        if not isinstance(race, dict):
            raise ValueError('%s is not a race object' % os.path.basename(p))
        for section in ('units', 'heroes', 'buildings'):
            for x in race.get(section, []) or []:
                if isinstance(x, dict) and x.get('id'):
                    race_ids.add(str(x['id']))
    # A neighbouring race file must not require reviews for objects absent from this map.
    race_ids &= set(c.unit_entries)
    for uid in sorted(extra):
        if uid not in c.unit_entries and uid not in data.units:
            fails.append('HYBRID_MODEL lists unknown object %s' % uid)

    grants = c.script_grants()
    known_extra = {uid for uid in extra if uid in c.unit_entries or uid in data.units}
    candidates = list(dict.fromkeys(list(c.unit_entries) + list(grants) + sorted(known_extra)))
    # Modified attachment abilities can also affect stock units that inherit them.
    for uid, st in data.units.items():
        if uid not in c.unit_entries and any(a in c.abil for a in AD.ids(st[1]) + AD.ids(st[2])):
            candidates.append(uid)

    objects = {}
    for uid in candidates:
        entries = c.unit_entries.get(uid, [(uid, {})])
        for base, mods in entries:
            u = c.unit(uid, base, mods)
            stock = data.units.get(uid)
            decorations = []
            for aid in dict.fromkeys(u['abilities'] + u['hero'] + grants.get(uid, [])):
                a = c.ability(aid)
                if not a or c.unchanged(u, aid):
                    continue
                if str(a.get('ansf', '')).strip().lower() == '(hero glow)':
                    continue
                dress = c.dressing(a)
                sphere = a['code'] == 'Asph'
                changed_art = 'atat' in a['_mods'] or 'atac' in a['_mods'] or any(p in a['_mods'] for p in AD.ATTACH)
                if not (dress or (sphere and (uid != base or a['_changed'])) or (changed_art and a['_changed'])):
                    continue
                for art, point in c.attachments(a):
                    decorations.append((AD.key(art), AD.canonical(point)))

            changed = set(mods) & set(VISUAL)
            if uid == base and stock:
                if 'umdl' in changed and AD.key(u['model']) == AD.key(stock[0]) and c.pack.model(u['model']) is None:
                    changed.discard('umdl')
            imported = c.pack.model(u['model']) is not None
            if not (changed or imported and ('umdl' in mods or uid != base) or decorations or uid in race_ids or uid in extra):
                continue

            h = hashlib.sha256()
            content = {
                'id': uid, 'base': base, 'model': AD.key(u['model']),
                'visual': {f: sorted((k, str(v)) for k, v in mods[f].items()) for f in sorted(changed)},
                'attachments': sorted(set(decorations)),
            }
            h.update(json.dumps(content, sort_keys=True).encode('utf8'))
            for model in [u['model']] + sorted({d[0] for d in decorations}):
                b = c.pack.model(model)
                if b is not None:
                    h.update(AD.key(model).encode('utf8') + hashlib.sha256(b).digest())
            entry = objects.setdefault(uid, {'id': uid, 'model': u['model'], 'attachments': [], 'fingerprints': [],
                                             'building': u['building']})
            entry['fingerprints'].append(h.hexdigest())
            entry['attachments'] = sorted(set(entry['attachments']) | set(decorations))
    for e in objects.values():
        fps = e.pop('fingerprints')
        e['fingerprint'] = (fps[0] if len(fps) == 1 else hashlib.sha256(''.join(fps).encode()).hexdigest())[:12]
    return objects, fails, reviews, exempt, note


def check(path, data=None):
    objects, fails, reviews, exempt, note = inventory(path, data)
    base = note_base(path)
    for uid, o in objects.items():
        recs = reviews.get(uid, [])
        if not recs:
            fails.append('%s (%s): no model review; inspect the model and all %d attachment(s) in a 3D viewer, compare with the concept and add MODEL_REVIEW to %s'
                         % (uid, o['model'] or 'no model', len(o['attachments']), os.path.basename(note)))
            continue
        current = [r for r in recs if r[1] == o['fingerprint']]
        if not current:
            fails.append('%s: stale model review; the model, scale, tint or attachments changed after inspection; inspect again and update %s'
                         % (uid, os.path.basename(note)))
            continue
        for image, _fp, _verdict in current[-1:]:
            rel = image.replace('\\', '/')
            full = os.path.realpath(os.path.join(base, rel))
            root = os.path.realpath(base)
            if os.path.isabs(rel) or re.match(r'^[A-Za-z]:', rel) or os.path.commonpath([root, full]) != root:
                fails.append('%s: review image %s must be a relative path inside the map folder' % (uid, image))
            elif not os.path.isfile(full):
                fails.append('%s: review image %s does not exist beside the map; save the viewer render there' % (uid, image))
            else:
                with open(full, 'rb') as f:
                    head = f.read(16)
                if not images_ok(head):
                    fails.append('%s: review image %s is not a PNG, JPEG, GIF, BMP or WebP image' % (uid, image))

    groups = {}
    for uid, o in objects.items():
        if o['attachments'] and uid not in exempt:
            # Group by category: a common motif on units and buildings is still viewed as separate sets.
            k = (bool(o['building']), tuple(sorted({a for a, _p in o['attachments']})))
            groups.setdefault(k, []).append(uid)
    for (building, arts), members in groups.items():
        if len(members) >= 3:
            fails.append('identical attachment dressing on %d %s (%s): %s; give each one a different physical attachment or combination (a tint alone does not distinguish them), or record a specific MODEL_DRESSING_REPEAT_OK for related forms in %s'
                         % (len(members), 'buildings' if building else 'units or heroes', ', '.join(members),
                            ', '.join(arts), os.path.basename(note)))
    return fails, objects


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('maps', nargs='+')
    ap.add_argument('--list', action='store_true', help='print template review lines; does not replace the delivery check')
    args = ap.parse_args(argv)
    rc = 0
    for path in args.maps:
        try:
            fails, objects = check(path)
        except Exception as e:
            print('FAIL model visual review: %s: %s' % (path, e))
            rc = 1
            continue
        if args.list:
            for uid, o in objects.items():
                print('MODEL_REVIEW: %s :: <render image> :: %s :: <comparison with the concept>' % (uid, o['fingerprint']))
                for art, point in o['attachments']:
                    print('    attachment: %s at %s' % (art, point))
            for f in fails:
                if f.startswith(('invalid ', 'HYBRID_MODEL ', 'identical ')):
                    print('FAIL ' + f)
                    rc = 1
            continue
        for f in fails:
            print('FAIL model visual review: %s' % f)
        print('RESULT %s model visual review: %d object(s), %d FAIL' % ('FAIL' if fails else 'PASS', len(objects), len(fails)))
        if fails:
            rc = 1
    return rc


if __name__ == '__main__':
    sys.exit(main())
