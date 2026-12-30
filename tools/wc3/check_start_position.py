#!/usr/bin/env python3
"""Blocking check: the player start position is declared, design-driven and varied across a campaign.

Usage:
  check_start_position.py CAMPAIGN_FOLDER
  check_start_position.py CAMPAIGN.w3n
  check_start_position.py MAP1.w3x MAP2.w3x [MAP3.w3x ...]   (maps in play order)
  check_start_position.py --auto MAP.w3x                    (delivery runner)

Every single-player or cooperative mission declares in its own Design_Note_<map>.md:
  START_POSITION: <sector or clock position> :: <design reason of at least four words>
Sectors are the nine map areas (bottom-left, bottom-centre, bottom-right, middle-left, centre,
middle-right, top-left, top-centre, top-right; compass synonyms such as north-east and clock
positions such as 11 o'clock are accepted). The declared position must match the measured
start location of the human player inside the playable bounds, so the note cannot claim a varied start
the map does not have. Bottom and bottom-left starts stay legal; what fails is an undeclared or
unjustified start, two consecutive chapters starting in the same sector, and three consecutive
chapters starting on the same edge band (bottom, top, left or right), unless the later chapter
declares an intentional repeat:
  START_POSITION_REPEAT_OK: <later chapter stem> :: <concrete reason of at least four words>
Competitive and melee maps (GAME_FORM exactly competitive or melee; fairness-driven starts), test maps and showcases are out of scope.
The human player is the lowest-numbered player with MAP_CONTROL_USER; SetPlayerStartLocation maps
that player to its DefineStartLocation index (default: the same index). Scripts without controller
declarations fall back to player 0.
Chapter order, PREVIOUS_CHAPTER links and packed campaigns follow check_chapter_identity.
Exit 0 = pass, 1 = FAIL, 2 = usage error. Static check; whether the reason is a real design
reason and whether enemies, expansions and objectives follow the start stays a manual review.
"""
import argparse
import math
import os
import re
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, '..', 'lib', 'wc3')]
import check_chapter_identity as CI
from mpqread import MPQ

ROWS = ('bottom', 'middle', 'top')
COLS = ('left', 'centre', 'right')
SECTORS = {(r, c): ('centre' if (r, c) == ('middle', 'centre') else '%s-%s' % (r, c))
           for r in ROWS for c in COLS}
SYNONYMS = {
    'south-west': 'bottom-left', 'southwest': 'bottom-left', 'south west': 'bottom-left',
    'south': 'bottom-centre', 'south-centre': 'bottom-centre', 'south-center': 'bottom-centre',
    'bottom-center': 'bottom-centre', 'bottom': 'bottom-centre',
    'south-east': 'bottom-right', 'southeast': 'bottom-right', 'south east': 'bottom-right',
    'west': 'middle-left', 'centre-left': 'middle-left', 'center-left': 'middle-left',
    'middle': 'centre', 'center': 'centre', 'central': 'centre',
    'east': 'middle-right', 'centre-right': 'middle-right', 'center-right': 'middle-right',
    'north-west': 'top-left', 'northwest': 'top-left', 'north west': 'top-left',
    'north': 'top-centre', 'north-centre': 'top-centre', 'north-center': 'top-centre',
    'top-center': 'top-centre', 'top': 'top-centre',
    'north-east': 'top-right', 'northeast': 'top-right', 'north east': 'top-right',
}
TOKEN = re.compile(r'"(?:[^"\\]|\\.)*"|//[^\n]*|/\*.*?\*/', re.S)
START = re.compile(r'\bDefineStartLocation\s*\(\s*(\d+)\s*,\s*(-?\s*[\d.]+)\s*,\s*(-?\s*[\d.]+)\s*\)')
CONTROLLER = re.compile(r'\bSetPlayerController\s*\(\s*Player\(\s*(\d+)\s*\)\s*,\s*(\w+(?:\(\s*\d+\s*\))?)\s*\)')
SLOT = re.compile(r'\bSetPlayerSlotAvailable\s*\(\s*Player\(\s*(\d+)\s*\)\s*,\s*(\w+)\s*\)')
PLAYER_START = re.compile(r'\bSetPlayerStartLocation\s*\(\s*Player\(\s*(\d+)\s*\)\s*,\s*([^)]*?)\s*\)')
CLOCK = re.compile(r"^(1[0-2]|[1-9])\s*(?:o'clock|oclock|o’clock)?$")


def playable_bounds(archive):
    e = archive.read('war3map.w3e')
    w = archive.read('war3map.w3i')
    if not e or not w:
        raise ValueError('war3map.w3e or war3map.w3i is missing')
    nt = struct.unpack_from('<i', e, 13)[0]
    p = 17 + 4 * nt
    nc = struct.unpack_from('<i', e, p)[0]
    p += 4 + 4 * nc
    vw, vh, ox, oy = struct.unpack_from('<iiff', e, p)
    ver = struct.unpack_from('<i', w, 0)[0]
    o = 12 + (16 if ver >= 28 else 0)
    for _ in range(4):
        o = w.index(b'\0', o) + 1
    left, right, bottom, top = struct.unpack_from('<4i', w, o + 32)
    x0, x1 = ox + left * 128.0, ox + (vw - 1 - right) * 128.0
    y0, y1 = oy + bottom * 128.0, oy + (vh - 1 - top) * 128.0
    if not all(math.isfinite(v) for v in (x0, x1, y0, y1)) or x1 <= x0 or y1 <= y0:
        raise ValueError('invalid playable map bounds')
    return x0, y0, x1, y1


def start_point(archive):
    raw = None
    for name in ('war3map.j', 'scripts\\war3map.j', 'war3map.lua', 'scripts\\war3map.lua'):
        raw = archive.read(name)
        if raw is not None:
            break
    if raw is None:
        raise ValueError('no map script (war3map.j) in the archive')
    code = TOKEN.sub(lambda m: '' if m.group(0).startswith('/') else '""',
                     raw.decode('utf8', 'replace'))
    controllers = {int(pl): ctrl for pl, ctrl in CONTROLLER.findall(code)}
    if not controllers:
        controllers = {int(pl): ctrl for pl, ctrl in SLOT.findall(code)}
    humans = sorted(pl for pl, ctrl in controllers.items() if ctrl == 'MAP_CONTROL_USER')
    if controllers and not humans:
        raise ValueError('no human player (MAP_CONTROL_USER) found in the map script')
    # The lowest-numbered human player is the primary player; legacy scripts without controllers use player 0.
    player = humans[0] if humans else 0
    mappings = {value.strip() for pl, value in PLAYER_START.findall(code) if int(pl) == player}
    if len(mappings) > 1:
        raise ValueError('conflicting SetPlayerStartLocation assignments for human Player(%d)' % player)
    location = mappings.pop() if mappings else str(player)
    if not re.fullmatch(r'\d+', location):
        raise ValueError('cannot resolve start location for human Player(%d): %r' % (player, location))
    index = int(location)
    points = {(float(x.replace(' ', '')), float(y.replace(' ', '')))
              for idx, x, y in START.findall(code) if int(idx) == index}
    if not points:
        raise ValueError('no DefineStartLocation(%d, x, y) for human Player(%d)' % (index, player))
    if len(points) > 1:
        raise ValueError('conflicting DefineStartLocation(%d, ...) positions for human Player(%d): ' % (index, player)
                         + ', '.join('(%g,%g)' % pt for pt in sorted(points)))
    return points.pop()


def sector_of(x, y, bounds):
    x0, y0, x1, y1 = bounds
    fx, fy = (x - x0) / (x1 - x0), (y - y0) / (y1 - y0)
    col = 'left' if fx < 1 / 3 else 'centre' if fx < 2 / 3 else 'right'
    row = 'bottom' if fy < 1 / 3 else 'middle' if fy < 2 / 3 else 'top'
    return row, col, SECTORS[(row, col)]


def clock_of(x, y, bounds):
    """Clock hour of the start seen from the playable centre (12 = top, 3 = right)."""
    x0, y0, x1, y1 = bounds
    dx, dy = x - (x0 + x1) / 2, y - (y0 + y1) / 2
    if dx == 0 and dy == 0:
        return None
    angle = math.degrees(math.atan2(dx, dy)) % 360  # clockwise from north
    return int(angle // 30 + 0.5) % 12 or 12


def declared_sector(label, measured_clock):
    """(sector or None, error or None) for a declared START_POSITION label."""
    text = re.sub(r'\s+', ' ', label.strip().strip('`').lower())
    m = CLOCK.match(text)
    if m and ("o'clock" in text or 'oclock' in text or 'o’clock' in text):
        hour = int(m.group(1))
        if measured_clock is None:
            return None, 'a clock position cannot describe a centre start'
        if hour != measured_clock:
            return None, 'declared %d o\'clock but the start measures %d o\'clock' % (hour, measured_clock)
        return 'clock', None
    sector = SYNONYMS.get(text, text)
    if sector in SECTORS.values():
        return sector, None
    return None, 'unknown start position %r (use a sector such as top-left, centre, or a clock position)' % label


def own_note(ch, folder):
    """The chapter's own design note text; another map's note never supplies the declaration."""
    names = ('design_note_' + ch.stem.lower() + '.md', ch.stem.lower() + '_design_note.md')
    if folder and os.path.isdir(folder):
        for f in sorted(os.listdir(folder)):
            if f.lower() in names and 'SECRET' not in f.upper():
                return CI.clean(CI.read_text(os.path.join(folder, f)))
    if ch.note:
        return ch.note
    try:
        raw = ch.archive().read('Design_Note_' + ch.stem + '.md')
        if raw is not None:
            return CI.clean(raw.decode('utf8', 'replace'))
    except Exception:
        pass
    return ''


def out_of_scope(ch, note):
    if CI.TEST_MAP.search(ch.stem):
        return 'test map'
    kinds = CI.line_values(note, 'MAP_KIND')
    if kinds and kinds[0].strip().lower() in ('showcase', 'test'):
        return kinds[0].strip().lower() + ' map'
    forms = CI.line_values(note, 'GAME_FORM')
    declared_forms = {f.split('::', 1)[0].strip().lower() for f in forms}
    if declared_forms and declared_forms <= {'competitive', 'melee'}:
        return 'competitive/melee map (fairness-driven starts)'
    return None


def repeat_ok(ch, note):
    allowed, errors = None, []
    for line in note.splitlines():
        if not re.match(r'^[ \t]*(?:[-*][ \t]+)?START_POSITION_REPEAT_OK\b', line):
            continue
        m = re.match(r'^[ \t]*(?:[-*][ \t]+)?START_POSITION_REPEAT_OK(?:[ \t]*:[ \t]*|[ \t]+)(.+?)[ \t]*::[ \t]*(.*)$', line)
        if not m:
            errors.append('malformed START_POSITION_REPEAT_OK; use START_POSITION_REPEAT_OK: %s :: reason' % ch.stem)
            continue
        if CI.normalize_id(m.group(1)) != ch.stem.lower():
            errors.append('START_POSITION_REPEAT_OK names %s; the later chapter is %s'
                          % (m.group(1).strip(), ch.stem))
            continue
        reason = m.group(2).strip()
        if not CI.concrete(reason) or len(re.findall(r"[\w'-]+", reason)) < 4:
            errors.append('START_POSITION_REPEAT_OK needs a concrete reason of at least four words')
            continue
        allowed = reason
    return allowed, errors


def measure(ch, note, out):
    """Measured (row, col, sector) or None; appends FAIL/INFO lines."""
    scope = out_of_scope(ch, note)
    if scope:
        out.append('INFO start_position: %s is out of scope (%s)' % (ch.name, scope))
        return None
    try:
        archive = ch.archive()
        x, y = start_point(archive)
        bounds = playable_bounds(archive)
    except Exception as ex:
        out.append('FAIL start_position_unreadable: %s: cannot measure the player start: %s; '
                   'define exactly one DefineStartLocation for the human player in the map script' % (ch.name, ex))
        return None
    x0, y0, x1, y1 = bounds
    if not (x0 <= x <= x1 and y0 <= y <= y1):
        out.append('FAIL start_position_outside: %s: player start (%g,%g) is outside the playable '
                   'bounds (%g..%g, %g..%g); move the start inside the playable area'
                   % (ch.name, x, y, x0, x1, y0, y1))
        return None
    row, col, sector = sector_of(x, y, bounds)
    values = CI.line_values(note, 'START_POSITION')
    if len(values) != 1 or not CI.concrete(values[0]):
        out.append('FAIL start_position_missing: %s: design note lacks a single concrete '
                   'START_POSITION: <sector or clock position> :: <design reason> line '
                   '(measured start is %s at (%g,%g)); declare where the player starts and why '
                   'the mission design puts the start there' % (ch.name, sector, x, y))
        return row, col, sector
    parts = values[0].split('::', 1)
    label = parts[0].strip()
    reason = parts[1].strip() if len(parts) > 1 else ''
    declared, error = declared_sector(label, clock_of(x, y, bounds))
    if error:
        out.append('FAIL start_position_label: %s: %s (measured start is %s at (%g,%g))'
                   % (ch.name, error, sector, x, y))
    elif declared != 'clock' and declared != sector:
        out.append('FAIL start_position_mismatch: %s: design note declares %s but the player start '
                   'measures %s at (%g,%g); move the start or correct the declaration'
                   % (ch.name, declared, sector, x, y))
    if not CI.concrete(reason) or len(re.findall(r"[\w'-]+", reason)) < 4:
        out.append('FAIL start_position_reason: %s: START_POSITION needs a concrete design reason '
                   'of at least four words after :: (approach direction, enemy placement, expansion '
                   'layout or story entry point)' % ch.name)
    out.append('INFO start_position: %s %s at (%g,%g)' % (ch.name, sector, x, y))
    return row, col, sector


def check_chapters(chapters, out, folder_of=None):
    if not chapters:
        out.append('FAIL start_position: no campaign maps found')
        return
    measured = []
    for ch in chapters:
        folder = folder_of(ch) if folder_of else (os.path.dirname(ch.path) if ch.path else None)
        note = own_note(ch, folder)
        allowed, errors = repeat_ok(ch, note)
        for e in errors:
            out.append('FAIL start_position_exception: %s: %s' % (ch.name, e))
        measured.append((ch, measure(ch, note, out), allowed))
    for i in range(1, len(measured)):
        (a, ma, _), (b, mb, allowed) = measured[i - 1], measured[i]
        if not ma or not mb:
            continue
        if ma[2] == mb[2]:
            if allowed:
                out.append('INFO start_position: %s -> %s both start %s; intentional repeat declared '
                           '(START_POSITION_REPEAT_OK): %s' % (a.name, b.name, mb[2], allowed))
            else:
                out.append('FAIL start_position_repeated: %s -> %s: consecutive chapters both start '
                           '%s; vary the start position (top, middle or a clock position) and place '
                           'enemies, expansions and objectives relative to it, or declare '
                           'START_POSITION_REPEAT_OK: %s :: reason' % (a.name, b.name, mb[2], b.stem))
    for i in range(2, len(measured)):
        trio = measured[i - 2:i + 1]
        if any(not m for _, m, _ in trio):
            continue
        for axis, band in ((0, 'row'), (1, 'column')):
            values = [m[axis] for _, m, _ in trio]
            if len(set(values)) == 1 and values[0] in ('bottom', 'top', 'left', 'right'):
                ch, _, allowed = trio[2]
                if allowed:
                    out.append('INFO start_position: three %s-edge starts in a row ending at %s; '
                               'intentional repeat declared (START_POSITION_REPEAT_OK): %s'
                               % (values[0], ch.name, allowed))
                else:
                    out.append('FAIL start_position_edge_run: %s -> %s -> %s: three consecutive '
                               'chapters start on the %s edge; vary the start position between '
                               'missions, or declare START_POSITION_REPEAT_OK: %s :: reason'
                               % (trio[0][0].name, trio[1][0].name, ch.name, values[0], ch.stem))


def run_loose(chapters, out, notes):
    CI.add_previous(chapters, notes, out)
    # add_previous attaches notes for ordering; refresh them for the declaration check.
    for ch in chapters:
        if not ch.note and ch.path:
            notes.attach(ch, os.path.dirname(ch.path))
    ordered = CI.order(chapters, out)
    check_chapters(ordered, out)


def auto(path, notes, out):
    path = os.path.abspath(path)
    folder = os.path.dirname(path)
    chapters = []
    paths = CI.folder_maps(folder)
    if path not in paths:
        paths.append(path)
    for p in paths:
        ch = CI.Chapter(p, path=p)
        notes.attach(ch, folder)
        chapters.append(ch)
    current = next(c for c in chapters if c.path == path)
    links = {c.key: CI.next_levels(c) for c in chapters}

    packed_names = set()
    for f in sorted(os.listdir(folder)):
        if f.lower().endswith('.w3n'):
            entries = CI.packed(os.path.join(folder, f), notes, out)
            if entries is None:
                continue
            if any(c.name.lower() == current.name.lower() for c in entries):
                packed_names.update(c.name.lower() for c in entries)
                out.append('INFO start_position: campaign archive ' + f)
                check_chapters(entries, out, folder_of=lambda c: folder)

    selected = {c.key for c in chapters
                if CI.file_number(c) is not None or CI.line_values(c.note, 'CAMPAIGN_CHAPTER')
                or CI.line_values(c.note, 'PREVIOUS_CHAPTER') or c.name.lower() in packed_names}
    by_name = {c.name.lower(): c for c in chapters}
    for c in chapters:
        for target in links[c.key]:
            other = by_name.get(target)
            if other is not None and other is not c:
                selected.update((c.key, other.key))

    if current.key not in selected:
        check_chapters([current], out)
        return
    run_loose([c for c in chapters if c.key in selected], out, notes)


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
    notes = CI.Notes(note, note_map)
    targets = args.targets
    if args.auto:
        if len(targets) != 1 or not os.path.isfile(targets[0]):
            ap.error('--auto needs one map')
        auto(targets[0], notes, out)
    elif len(targets) == 1 and os.path.isdir(targets[0]):
        folder = os.path.abspath(targets[0])
        chapters = []
        for p in CI.folder_maps(folder):
            ch = CI.Chapter(p, path=p)
            notes.attach(ch, folder)
            chapters.append(ch)
        archives = [os.path.join(folder, f) for f in sorted(os.listdir(folder)) if f.lower().endswith('.w3n')]
        if chapters or not archives:
            run_loose(chapters, out, notes)
        for p in archives:
            entries = CI.packed(p, CI.Notes(), out)
            if entries is not None:
                out.append('INFO start_position: campaign archive ' + os.path.basename(p))
                check_chapters(entries, out, folder_of=lambda c: folder)
    elif len(targets) == 1 and targets[0].lower().endswith('.w3n'):
        if not os.path.isfile(targets[0]):
            ap.error('campaign not found: ' + targets[0])
        entries = CI.packed(targets[0], notes, out)
        if entries is not None:
            folder = os.path.dirname(os.path.abspath(targets[0]))
            check_chapters(entries, out, folder_of=lambda c: folder)
    elif all(CI.is_map(p) and os.path.isfile(p) for p in targets):
        chapters = []
        for p in targets:
            ch = CI.Chapter(p, path=p)
            notes.attach(ch, os.path.dirname(ch.path))
            chapters.append(ch)
        check_chapters(chapters, out)
    else:
        ap.error('expected a campaign folder, a .w3n campaign or existing map files')
    fails = sum(1 for line in out if line.startswith('FAIL'))
    for line in dict.fromkeys(out):
        print(line)
    print('RESULT %s: check_start_position (%d FAIL)' % ('FAIL' if fails else 'PASS', fails))
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
