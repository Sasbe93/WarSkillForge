#!/usr/bin/env python3
"""Blocking campaign check: every chapter declares its visual identity and consecutive chapters differ measurably.

Usage:
  check_chapter_identity.py CAMPAIGN_FOLDER
  check_chapter_identity.py CAMPAIGN.w3n
  check_chapter_identity.py MAP1.w3x MAP2.w3x [MAP3.w3x ...]   (maps in play order)
  check_chapter_identity.py --auto MAP.w3x                    (delivery runner; skips stand-alone and test maps)

Each chapter's Design_Note_<map>.md declares VISUAL_TILESET, VISUAL_GROUND, VISUAL_DOODADS, VISUAL_LIGHT,
VISUAL_WEATHER and VISUAL_CHANGES. A shared design note uses one "## Visual identity: <map stem>" section per chapter.
Order: CAMPAIGN_CHAPTER: <number> in the design notes, campaign button order, script links (SetNextLevelBJ /
ChangeLevel), or numbered file names (M1, Chapter01_..., 01_...). PREVIOUS_CHAPTER: <path to previous map> links
chapters stored in different folders.

Ground and doodad distances are total variation distances between the normalized frequency distributions of all
terrain ground textures and all placed doodads. A pair fails when ground < 0.19, doodads < 0.18 or their average < 0.19.
The returning (later) chapter may declare an intentional return:
  SAME_PLACE_OK: <later chapter stem or file name> :: <concrete reason of at least four words>
This exempts only that transition's similarity, never a missing identity declaration.
Exit 0 = pass, 1 = FAIL, 2 = usage error. Static check; compare rendered previews as well.
"""
import argparse
import os
import re
import struct
import sys
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, '..', 'lib', 'wc3')]
import w3parse
from mpqread import MPQ

MIN_GROUND_DISTANCE = 0.19
MIN_DOODAD_DISTANCE = 0.18
MIN_AVERAGE_DISTANCE = 0.19
FIELDS = ('VISUAL_TILESET', 'VISUAL_GROUND', 'VISUAL_DOODADS', 'VISUAL_LIGHT', 'VISUAL_WEATHER', 'VISUAL_CHANGES')
MAP_EXT = ('.w3x', '.w3m')
TEST_MAP = re.compile(r'ChapterTest|TriggerTest|(?:^|[_\- ])Test(?:$|[_\- ])', re.I)
PLACEHOLDER = re.compile(r'<[^>]*>|^\s*(?:todo|tbd|tba|fixme|placeholder|n/?a|\?+|\.{3,}|…|-)\s*$', re.I)
TICK = chr(96)


def base_name(name):
    return name.replace('\\', '/').split('/')[-1]


def stem(name):
    return os.path.splitext(base_name(name))[0]


def natural(name):
    return [(0, int(p)) if p.isdigit() else (1, p.lower()) for p in re.split(r'(\d+)', base_name(name))]


def is_map(name):
    return name.lower().endswith(MAP_EXT)


def clean(text):
    """Ignore HTML comments and fenced examples: only real declarations count."""
    text = re.sub(r'<!--.*?-->', '', text or '', flags=re.S)
    out, fence = [], None
    for line in text.splitlines():
        s = line.lstrip()
        if fence:
            if s.startswith(fence):
                fence = None
            continue
        if s.startswith(TICK * 3) or s.startswith('~~~'):
            fence = s[:3]
            continue
        out.append(line)
    return '\n'.join(out)


def concrete(value):
    value = (value or '').strip().strip(TICK).strip()
    return bool(value) and not PLACEHOLDER.search(value)


def read_text(path):
    with open(path, encoding='utf8', errors='replace') as f:
        return f.read()


def read_bytes(path):
    with open(path, 'rb') as f:
        return f.read()


class Chapter:
    def __init__(self, name, path=None, data=None):
        self.name = base_name(name)
        self.stem = stem(name)
        self.path = os.path.abspath(path) if path else None
        self.key = self.path or name
        self._data = data
        self.note = ''
        self.errors = []
        self.same_place = None

    def data(self):
        if self._data is None:
            self._data = read_bytes(self.path)
        return self._data

    def archive(self):
        return MPQ(self.data())


def line_values(text, field):
    rx = re.compile(r'^[ \t]*(?:[-*][ \t]+)?(?:\*\*)?' + re.escape(field) + r'(?:\*\*)?[ \t]*:[ \t]*(?:\*\*)?[ \t]*(.*?)[ \t]*$', re.M)
    return [m.group(1).strip() for m in rx.finditer(text)]


def normalize_id(value):
    value = value.strip().strip(TICK).strip()
    return (stem(value) if is_map(value) else value).lower()


def sections(text):
    """Chapter-specific visual identity sections: {chapter name: [body, ...]}."""
    out = {}
    lines = text.splitlines()
    for i, line in enumerate(lines):
        m = re.match(r'^(#{1,6})\s+Visual identity\s*:\s*(.+?)\s*#*\s*$', line, re.I)
        if not m:
            continue
        level = len(m.group(1))
        j = i + 1
        while j < len(lines):
            h = re.match(r'^(#{1,6})\s+', lines[j])
            if h and len(h.group(1)) <= level:
                break
            j += 1
        out.setdefault(normalize_id(m.group(2)), []).append('\n'.join(lines[i + 1:j]))
    return out


class Notes:
    def __init__(self, override=None, override_map=None):
        self.override = override
        self.override_map = os.path.abspath(override_map) if override_map else None

    def use(self, ch, text):
        ch.note = clean(text)
        ss = sections(ch.note)
        key = ch.stem.lower()
        if key in ss:
            if len(ss[key]) > 1:
                ch.errors.append('duplicate visual identity sections for ' + ch.name)
            ch.note = '\n'.join(ss[key])
        elif ss:
            # Another chapter's section never supplies this chapter's declaration.
            ch.note = ''

    def attach(self, ch, folder, embedded=None):
        names = ('design_note_' + ch.stem.lower() + '.md', ch.stem.lower() + '_design_note.md')
        if self.override and self.override_map and (
                ch.path == self.override_map or
                (ch.path is None and ch.name.lower() == os.path.basename(self.override_map).lower()
                 and os.path.abspath(folder) == os.path.dirname(self.override_map))):
            t = read_text(self.override)
            self.use(ch, t)
            dedicated = os.path.basename(self.override).lower() in names
            ch.explicit_generic = not dedicated and ch.stem.lower() not in sections(clean(t))
            return
        files = sorted(os.listdir(folder)) if os.path.isdir(folder) else []
        files = [f for f in files if 'SECRET' not in f.upper() and os.path.isfile(os.path.join(folder, f))]
        for f in files:
            if f.lower() in names:
                self.use(ch, read_text(os.path.join(folder, f)))
                return
        if embedded:
            raw = embedded.read('Design_Note_' + ch.stem + '.md')
            if raw is not None:
                self.use(ch, raw.decode('utf8', 'replace'))
                return
        shared = []
        for f in files:
            if f.startswith('Design_Note') and f.endswith('.md'):
                t = read_text(os.path.join(folder, f))
                if ch.stem.lower() in sections(clean(t)):
                    shared.append(t)
        if len(shared) == 1:
            self.use(ch, shared[0])
        elif len(shared) > 1:
            ch.errors.append('ambiguous design notes: several notes declare the visual identity of ' + ch.name)


def file_number(ch):
    s = ch.stem
    patterns = (
        r'^(\d+)(?=$|[_\- ])',
        r'^(?:m|ch|chapter|mission)[_\- ]?(\d+)(?=$|[_\- ])',
        r'(?:^|[_\- ])(?:m|ch|chapter|mission)[_\- ]?(\d+)$',
    )
    for p in patterns:
        m = re.search(p, s, re.I)
        if m:
            return int(m.group(1))
    return None


def declared_number(ch):
    vals = line_values(ch.note, 'CAMPAIGN_CHAPTER')
    if not vals:
        return None
    if len(vals) != 1 or not re.fullmatch(r'\d+', vals[0]):
        msg = 'CAMPAIGN_CHAPTER must be one non-negative integer'
        if msg not in ch.errors:
            ch.errors.append(msg)
        return None
    return int(vals[0])


def number(ch):
    n = declared_number(ch)
    return n if n is not None else file_number(ch)


NEXT = re.compile(r'\b(?:SetNextLevelBJ|ChangeLevel)\s*\(\s*"([^"]+)"')


def next_levels(ch):
    try:
        m = ch.archive()
        raw = m.read('war3map.j') or m.read('scripts\\war3map.j') or b''
    except Exception:
        return []
    out = []
    token = re.compile(r'"(?:\\.|[^"\\])*"|//.*')
    for line in raw.decode('utf8', 'replace').splitlines():
        code = token.sub(lambda m: '' if m.group(0).startswith('//') else m.group(0), line)
        for m in NEXT.finditer(code):
            out.append(base_name(m.group(1)).lower())
    return out


def load_chapter(data):
    """Frequency distributions of all ground textures and all regular doodads."""
    m = MPQ(data)
    terrain = m.read('war3map.w3e')
    doodads = m.read('war3map.doo')
    if not terrain or terrain[:4] != b'W3E!':
        raise ValueError('war3map.w3e is missing or invalid')
    if not doodads or doodads[:4] != b'W3do':
        raise ValueError('war3map.doo is missing or invalid')
    e = w3parse.w3e(terrain)
    if not e['P']:
        raise ValueError('war3map.w3e has no terrain points')
    ground = Counter()
    for p in e['P']:
        if p['tex'] >= len(e['tiles']):
            raise ValueError('war3map.w3e refers to a missing ground texture')
        ground[e['tiles'][p['tex']]] += 1
    if struct.unpack_from('<i', doodads, 4)[0] == 13:
        # Newer Reforged doodad records add groups, rotation and light data.
        from check_doodads_present import parse_doo, Reader
        info = parse_doo(doodads, m.read('war3map.w3i'))
        r = Reader(doodads)
        r.take(16)
        dc = Counter()
        for _ in range(info['regular']):
            dc[r.ident().decode('latin1')] += 1
            r.take(32)
            if info['skin']:
                r.take(4)
            r.take(4 + 2 + 4)   # group, flags, life, item table
            for _ in range(r.i()):
                r.take(8 * r.i())
            r.take(4 + 4 + 8)   # unknown field, editor id, roll and pitch
            r.take(36 * r.i())
    else:
        dc = Counter(x['id'] for x in w3parse.doo(doodads))
        expected = struct.unpack_from('<i', doodads, 12)[0]
        if sum(dc.values()) != expected:
            raise ValueError('war3map.doo doodad count does not match its header')
    return dict(tileset=e['tileset'], g=ground, d=dc)


def tv(a, b):
    sa, sb = sum(a.values()), sum(b.values())
    if not sa and not sb:
        return 0.0
    if not sa or not sb:
        return 1.0
    return 0.5 * sum(abs(a.get(k, 0) / sa - b.get(k, 0) / sb) for k in set(a) | set(b))


def distances(a, b):
    g, d = tv(a['g'], b['g']), tv(a['d'], b['d'])
    return g, d, (g + d) / 2.0


def same_place(ch):
    """(allowed reason or None, errors) for the returning chapter."""
    allowed, errors = None, []
    for line in ch.note.splitlines():
        if not re.match(r'^[ \t]*(?:[-*][ \t]+)?SAME_PLACE_OK\b', line):
            continue
        m = re.match(r'^[ \t]*(?:[-*][ \t]+)?SAME_PLACE_OK(?:[ \t]*:[ \t]*|[ \t]+)(.+?)[ \t]*::[ \t]*(.*)$', line)
        if not m:
            errors.append('malformed SAME_PLACE_OK; use SAME_PLACE_OK: %s :: reason' % ch.stem)
            continue
        target, reason = normalize_id(m.group(1)), m.group(2).strip()
        if target != ch.stem.lower():
            errors.append('SAME_PLACE_OK names %s; the returning chapter is %s' % (m.group(1).strip(), ch.stem))
            continue
        if not concrete(reason) or len(re.findall(r"[\w'-]+", reason)) < 4:
            errors.append('SAME_PLACE_OK needs a concrete reason of at least four words')
            continue
        allowed = reason
    return allowed, errors


def check_chapters(chapters, out, focus=None, require_previous=True):
    if not chapters:
        out.append('FAIL chapter_identity: no campaign maps found')
        return
    loaded = {}
    for i, ch in enumerate(chapters):
        if getattr(ch, 'explicit_generic', False) and len(chapters) > 1:
            ch.errors.append('explicit shared design note needs a "## Visual identity: %s" section' % ch.stem)
        for e in ch.errors:
            out.append('FAIL chapter_identity: %s: %s' % (ch.name, e))
        missing = []
        for f in FIELDS:
            vals = line_values(ch.note, f)
            if len(vals) != 1 or not concrete(vals[0]):
                missing.append(f)
        if missing:
            out.append('FAIL identity_missing: %s: design note lacks a single concrete declaration for %s '
                       '(use Design_Note_%s.md)' % (ch.name, ', '.join(missing), ch.stem))
        reason, errors = same_place(ch)
        ch.same_place = reason
        for e in errors:
            out.append('FAIL identity_exception: %s: %s' % (ch.name, e))
        try:
            loaded[i] = load_chapter(ch.data())
        except Exception as ex:
            out.append('FAIL identity_unreadable: %s: cannot read terrain or doodads: %s' % (ch.name, ex))
        if i == 0 and require_previous:
            n = declared_number(ch)
            inferred = file_number(ch)
            if (n is not None and n > 1) or (n is None and inferred is not None and inferred > 1):
                out.append('FAIL previous_chapter_missing: %s is a later chapter but its previous chapter is not available; '
                           'keep the chapters together or set PREVIOUS_CHAPTER' % ch.name)
    for i in range(1, len(chapters)):
        a, b = chapters[i - 1], chapters[i]
        if i - 1 not in loaded or i not in loaded:
            continue
        g, d, avg = distances(loaded[i - 1], loaded[i])
        values = 'ground %.3f, doodads %.3f, average %.3f' % (g, d, avg)
        low = []
        if g < MIN_GROUND_DISTANCE:
            low.append('ground < %.2f' % MIN_GROUND_DISTANCE)
        if d < MIN_DOODAD_DISTANCE:
            low.append('doodads < %.2f' % MIN_DOODAD_DISTANCE)
        if avg < MIN_AVERAGE_DISTANCE:
            low.append('average < %.2f' % MIN_AVERAGE_DISTANCE)
        pair = '%s -> %s' % (a.name, b.name)
        if not low:
            out.append('INFO %s: %s' % (pair, values))
        elif b.same_place:
            out.append('INFO %s: %s; intentional return declared (SAME_PLACE_OK): %s' % (pair, values, b.same_place))
        else:
            out.append('FAIL chapters_too_similar: %s: %s (%s); give the later chapter its own visual identity, '
                       'or declare an intentional return with SAME_PLACE_OK: %s :: reason'
                       % (pair, values, ', '.join(low), b.stem))


def resolve_previous(ch, value):
    p = os.path.expanduser(value.strip().strip(TICK).strip())
    if os.path.isabs(p):
        return os.path.abspath(p)
    base = os.path.dirname(ch.path) if ch.path else '.'
    return os.path.abspath(os.path.join(base, p))


def order(chapters, out):
    declared = [declared_number(c) for c in chapters]
    explicit_prev = {c.key: line_values(c.note, 'PREVIOUS_CHAPTER') for c in chapters}
    if any(n is not None for n in declared):
        nums = [number(c) for c in chapters]
        if any(n is None for n in nums):
            out.append('FAIL chapter_order: some chapters have no CAMPAIGN_CHAPTER and no numbered file name: '
                       + ', '.join(c.name for c, n in zip(chapters, nums) if n is None))
            return sorted(chapters, key=lambda c: natural(c.name))
        dup = [n for n, count in Counter(nums).items() if count > 1]
        if dup:
            out.append('FAIL chapter_order: duplicate chapter numbers: ' + ', '.join(str(n) for n in sorted(dup)))
        return [c for _, c in sorted(zip(nums, chapters), key=lambda x: (x[0], natural(x[1].name)))]
    if len(chapters) <= 1:
        return chapters

    by_path = {c.path: c for c in chapters if c.path}
    by_name = {}
    for c in chapters:
        by_name.setdefault(c.name.lower(), []).append(c)
    nxt = {c.key: set() for c in chapters}
    for c in chapters:
        for target in next_levels(c):
            found = by_name.get(target, [])
            if len(found) == 1 and found[0] is not c:
                nxt[c.key].add(found[0].key)
        for p in explicit_prev[c.key]:
            prev = by_path.get(resolve_previous(c, p))
            if prev is not None and prev is not c:
                nxt[prev.key].add(c.key)
    incoming = {c.key: 0 for c in chapters}
    for targets in nxt.values():
        for t in targets:
            incoming[t] += 1
    starts = [c for c in chapters if incoming[c.key] == 0]
    if len(starts) == 1 and all(len(v) <= 1 for v in nxt.values()) and all(v <= 1 for v in incoming.values()):
        keyed = {c.key: c for c in chapters}
        chain, seen = [], set()
        cur = starts[0]
        while cur is not None and cur.key not in seen:
            chain.append(cur)
            seen.add(cur.key)
            targets = nxt[cur.key]
            cur = keyed[next(iter(targets))] if targets else None
        if len(chain) == len(chapters):
            return chain

    nums = [file_number(c) for c in chapters]
    if all(n is not None for n in nums):
        dup = [n for n, count in Counter(nums).items() if count > 1]
        if dup:
            out.append('FAIL chapter_order: duplicate chapter numbers: ' + ', '.join(str(n) for n in sorted(dup))
                       + '; keep one current map per chapter or declare CAMPAIGN_CHAPTER')
        return [c for _, c in sorted(zip(nums, chapters), key=lambda x: (x[0], natural(x[1].name)))]
    out.append('FAIL chapter_order: cannot determine the play order of ' + ', '.join(c.name for c in chapters)
               + '; set CAMPAIGN_CHAPTER in every design note or pass the maps in play order')
    return sorted(chapters, key=lambda c: natural(c.name))


def folder_maps(folder):
    return [os.path.abspath(os.path.join(folder, f)) for f in sorted(os.listdir(folder))
            if is_map(f) and not TEST_MAP.search(stem(f)) and os.path.isfile(os.path.join(folder, f))]


def add_previous(chapters, notes, out):
    """Follow PREVIOUS_CHAPTER links, including chapters stored in other folders."""
    known = {c.path for c in chapters if c.path}
    queue = list(chapters)
    while queue:
        c = queue.pop(0)
        vals = line_values(c.note, 'PREVIOUS_CHAPTER')
        if not vals:
            continue
        if len(vals) != 1:
            c.errors.append('PREVIOUS_CHAPTER must occur only once')
            continue
        p = resolve_previous(c, vals[0])
        if not is_map(p) or not os.path.isfile(p):
            out.append('FAIL previous_chapter_missing: %s: PREVIOUS_CHAPTER %s does not exist' % (c.name, vals[0]))
            continue
        if p not in known:
            prev = Chapter(p, path=p)
            notes.attach(prev, os.path.dirname(p))
            chapters.append(prev)
            known.add(p)
            queue.append(prev)


def packed(path, notes, out):
    folder = os.path.dirname(os.path.abspath(path))
    try:
        m = MPQ(read_bytes(path))
        w3f = m.read('war3campaign.w3f')
        if not w3f:
            raise ValueError('war3campaign.w3f missing')
        from check_campaign_button_unlock import buttons
        entries, how = buttons(w3f)
        if not entries:
            raise ValueError('no campaign buttons readable (%s)' % how)
        chapters = []
        for _, _, _, mp in entries:
            data = m.read(mp)
            if data is None:
                out.append('FAIL identity_unreadable: %s: campaign map %s is missing' % (os.path.basename(path), mp))
                continue
            ch = Chapter(mp, data=data)
            notes.attach(ch, folder, embedded=m)
            chapters.append(ch)
        return chapters
    except Exception as ex:
        out.append('FAIL identity_unreadable: %s: cannot read campaign: %s' % (os.path.basename(path), ex))
        return None


def run_loose(chapters, out, notes, focus=None):
    add_previous(chapters, notes, out)
    ordered = order(chapters, out)
    paths = {c.path: i for i, c in enumerate(ordered)}
    for i, c in enumerate(ordered):
        for p in line_values(c.note, 'PREVIOUS_CHAPTER')[:1]:
            j = paths.get(resolve_previous(c, p))
            if j is not None and j != i - 1:
                out.append('FAIL chapter_order: %s: PREVIOUS_CHAPTER disagrees with the campaign order' % c.name)
    check_chapters(ordered, out, focus=focus)


def auto(path, notes, out):
    path = os.path.abspath(path)
    folder = os.path.dirname(path)
    if TEST_MAP.search(stem(path)):
        out.append('INFO chapter_identity: test map, not a campaign chapter: ' + os.path.basename(path))
        return
    chapters = []
    paths = folder_maps(folder)
    if path not in paths:
        paths.append(path)
    for p in paths:
        c = Chapter(p, path=p)
        notes.attach(c, folder)
        chapters.append(c)
    current = next(c for c in chapters if c.path == path)
    links = {c.key: next_levels(c) for c in chapters}

    # Packed campaigns define their own authoritative order and contain the maps actually delivered.
    packed_names = set()
    for f in sorted(os.listdir(folder)):
        if f.lower().endswith('.w3n'):
            entries = packed(os.path.join(folder, f), notes, out)
            if entries is None:
                continue
            if any(c.name.lower() == current.name.lower() for c in entries):
                packed_names.update(c.name.lower() for c in entries)
                out.append('INFO chapter_identity: campaign archive ' + f)
                check_chapters(entries, out)

    # Select numbered chapters, declared chapters and maps connected by level transitions.
    selected = {c.key for c in chapters
                if file_number(c) is not None or line_values(c.note, 'CAMPAIGN_CHAPTER')
                or line_values(c.note, 'PREVIOUS_CHAPTER') or c.name.lower() in packed_names}
    by_name = {c.name.lower(): c for c in chapters}
    for c in chapters:
        for target in links[c.key]:
            other = by_name.get(target)
            if other is not None and other is not c:
                selected.update((c.key, other.key))

    if current.key not in selected:
        # A written identity declaration also marks the first chapter of an unnumbered campaign.
        if any(line_values(current.note, f) for f in FIELDS):
            check_chapters([current], out, focus=path)
        else:
            out.append('INFO chapter_identity: %s is a stand-alone map (no campaign detected)' % current.name)
        return
    run_loose([c for c in chapters if c.key in selected], out, notes, focus=path)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('targets', nargs='+')
    ap.add_argument('--auto', action='store_true', help='detect the campaign around one map (delivery runner)')
    ap.add_argument('--note', help='design note of the map under test')
    ap.add_argument('--note-map', help='map belonging to --note')
    args = ap.parse_args(argv)
    out = []
    note = args.note or os.environ.get('WC3_IDENTITY_NOTE')
    note_map = args.note_map or os.environ.get('WC3_IDENTITY_MAP')
    if args.note and not note_map and len(args.targets) == 1:
        note_map = args.targets[0]
    if note and not os.path.isfile(note):
        ap.error('design note not found: ' + note)
    notes = Notes(note, note_map)
    targets = args.targets
    if args.auto:
        if len(targets) != 1 or not os.path.isfile(targets[0]):
            ap.error('--auto needs one map')
        auto(targets[0], notes, out)
    elif len(targets) == 1 and os.path.isdir(targets[0]):
        folder = os.path.abspath(targets[0])
        chapters = []
        for p in folder_maps(folder):
            c = Chapter(p, path=p)
            notes.attach(c, folder)
            chapters.append(c)
        archives = [os.path.join(folder, f) for f in sorted(os.listdir(folder)) if f.lower().endswith('.w3n')]
        if chapters or not archives:
            run_loose(chapters, out, notes)
        for p in archives:
            entries = packed(p, Notes(), out)
            if entries is not None:
                out.append('INFO chapter_identity: campaign archive ' + os.path.basename(p))
                check_chapters(entries, out)
    elif len(targets) == 1 and targets[0].lower().endswith('.w3n'):
        if not os.path.isfile(targets[0]):
            ap.error('campaign not found: ' + targets[0])
        entries = packed(targets[0], notes, out)
        if entries is not None:
            check_chapters(entries, out)
    elif all(is_map(p) and os.path.isfile(p) for p in targets):
        chapters = []
        for p in targets:
            c = Chapter(p, path=p)
            notes.attach(c, os.path.dirname(c.path))
            chapters.append(c)
        check_chapters(chapters, out, require_previous=len(chapters) == 1)
    else:
        ap.error('expected a campaign folder, a .w3n campaign or existing map files')
    fails = sum(1 for line in out if line.startswith('FAIL'))
    for line in dict.fromkeys(out):
        print(line)
    print('RESULT %s: check_chapter_identity (%d FAIL)' % ('FAIL' if fails else 'PASS', fails))
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
