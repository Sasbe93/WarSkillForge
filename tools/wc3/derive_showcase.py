#!/usr/bin/env python3
"""Derive a fully lit, editor-visible showcase map from an existing Warcraft III map.

Log the prompt for the NEW map first:
  python3 tools/provenance.py add-prompt --map OUT.w3x --agent ... --model ... --text ...
Then:
  python3 tools/wc3/derive_showcase.py SOURCE.w3x --out OUT.w3x --name "Model Showcase" \
      --description "One-player inspection of the models." --players "1 player (inspection)" \
      --model hfoo --model hrif

Keeps the source terrain, doodads, preplaced units, object data and imported assets. Replaces the
gameplay script with a showcase script. Without --model, every literal unit type created by the
source script is placed in war3mapUnits.doo. The source map is never modified. Add --attachments for a side-by-side comparison of original and dressed objects
(docs/wc3-attachment-dressing.md).
"""
import argparse, hashlib, json, math, os, re, struct, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, '..', 'lib'), os.path.join(HERE, '..', 'lib', 'wc3'), HERE]
import forge_provenance as P
import map_author as A
import check_map_author as C
import check_doodads_present as CD
import check_showcase_control as SC
from mpq import write_mpq
from testmap_doodads import border_ring, TILESET_BORDER


def js(s):
    return str(s).replace('\\', '\\\\').replace('"', "'").replace('\r', ' ').replace('\n', ' ')


def source_models(j):
    out = []
    j = C.strip_comments(j)
    for m in C.CREATE.finditer(j):
        name = re.match(r'\w+', m.group(0)).group(0)
        found = C.calls(j[m.start():m.start() + 600], name)
        if found:
            for arg in found[0][1]:
                if re.fullmatch(r"'[ -~]{4}'", arg):
                    if arg[1:-1] not in out:
                        out.append(arg[1:-1])
                    break
    return out


def height(w3e, x, y):
    t = C.terrain(w3e)
    i = min(t['vw'] - 1, max(0, int(round((x - t['ox']) / 128.0))))
    j = min(t['vh'] - 1, max(0, int(round((y - t['oy']) / 128.0))))
    q = t['data'] + 7 * (j * t['vw'] + i)
    h = struct.unpack_from('<h', w3e, q)[0]
    return (h - 8192) / 4.0 + ((w3e[q + 6] & 15) - 2) * 128.0, bool(w3e[q + 4] & 0x40)


def unit_record(uid, x, y, z, cid, skin=False, owner=0):
    b = uid.encode('ascii') + struct.pack('<i7f', 0, x, y, z, math.radians(270), 1, 1, 1)
    if skin:
        b += uid.encode('ascii')
    b += struct.pack('<Bi', 2, owner) + bytes(2)
    b += struct.pack('<iiiiif', -1, -1, -1, 0, 12500, -1.0)
    b += struct.pack('<iiiiii', 1, 0, 0, 0, 0, 0)
    b += struct.pack('<i', 0) + struct.pack('<i', 0) + struct.pack('<iii', -1, -1, cid)
    return b


def configuration(j):
    """Keep the source player configuration and only the functions and globals it needs."""
    F = C.functions(j)
    if 'config' not in F:
        raise ValueError('source script has no JASS config function; cannot preserve its player setup')
    need = set()
    todo = [n for n in ('config', 'InitCustomPlayerSlots', 'InitCustomTeams', 'InitAllyPriorities') if n in F]
    while todo:
        n = todo.pop()
        if n in need:
            continue
        need.add(n)
        for ident in re.findall(r'\b[A-Za-z_]\w*\b', C.TOKEN.sub('', F[n])):
            if ident in F and ident not in need:
                todo.append(ident)
    if not any(n == 'InitCustomPlayerSlots' for n in need):
        raise ValueError('source script has no InitCustomPlayerSlots')
    used = set()
    for n in need:
        used.update(re.findall(r'\b[A-Za-z_]\w*\b', C.TOKEN.sub('', F[n])))
    gl = re.search(r'^globals\n(.*?)^endglobals', C.strip_comments(j), re.S | re.M)
    kept = []
    if gl:
        for line in gl.group(1).splitlines():
            ids = re.findall(r'\b[A-Za-z_]\w*\b', C.TOKEN.sub('', line.split('=')[0]))
            if ids and ids[-1] in used and ids[-1] != 'gg_trg_GS_Mission':
                kept.append('    ' + line.strip())
    # Globals renamed by the editor conversion must not gain another udg_ prefix.
    rename = {}
    newgl = []
    for line in kept:
        m = re.match(r'^(\s*(?:constant\s+)?\w+(?:\s+array)?\s+)(\w+)(.*)$', line)
        if m and m.group(2).startswith('udg_'):
            rename[m.group(2)] = m.group(2)[4:]
            line = m.group(1) + rename[m.group(2)] + m.group(3)
        newgl.append(line)
    import wegen
    out = [wegen.rename('function %s takes nothing returns nothing\n%sendfunction' % (n, F[n]), rename) for n in F if n in need]
    # Preserve signatures of helper functions used by config.
    fixed = []
    for code, n in zip(out, [n for n in F if n in need]):
        sig = re.search(r'^\s*(?:constant\s+)?(function\s+%s\b[^\n]*)' % re.escape(n), C.strip_comments(j), re.M).group(1)
        fixed.append(wegen.rename(sig, rename) + '\n' + code.split('\n', 1)[1])
    return newgl, fixed


def add_border(files, b):
    w3e = files['war3map.w3e']
    info = A.parse_w3i(files['war3map.w3i'])
    margins = struct.unpack_from('<4i', files['war3map.w3i'], info['end'] + 32)
    m = min(margins)
    if m >= 2 and len(set(margins)) == 1:
        try:
            files['war3map.doo'] = border_ring(w3e, m)
            return
        except ValueError:
            pass
    ts = chr(w3e[8])
    if ts not in TILESET_BORDER:
        raise ValueError('no stock doodads known for tileset %r; add doodads to the source map' % ts)
    tree, rock = TILESET_BORDER[ts]
    pts = [(b[0] + 128, b[1] + 128), (b[2] - 128, b[1] + 128),
           (b[2] - 128, b[3] - 128), (b[0] + 128, b[3] - 128)]
    out = [b'W3do' + struct.pack('<iii', 8, 11, len(pts))]
    for k, (x, y) in enumerate(pts):
        z, _ = height(w3e, x, y)
        out.append((tree if k % 2 == 0 else rock) + struct.pack('<i7fBBiiI', 0, x, y, z, math.radians(270),
                                                                 1.0, 1.0, 1.0, 2, 100, -1, 0, k))
    out.append(struct.pack('<ii', 0, 0))
    files['war3map.doo'] = b''.join(out)


def attachment_plan(files, models=None, source=None):
    import check_attachment_dressing as AD
    c = AD.Checker(AD.Data(), AD.Pack(files))
    races, notes = AD.load_context(source) if source else ([], [])
    findings = c.run(races, notes)
    fails = [m for level, m in findings if level == 'FAIL']
    if fails:
        raise ValueError('\n'.join(fails))
    for level, m in findings:
        print('%s %s' % (level, m))
    return AD.showcase(c, races, models)


def derive(source, out, name, description, players, models=None, attachments=False):
    if os.path.realpath(source) == os.path.realpath(out):
        raise ValueError('output must be a different file; the source map stays unchanged')
    if os.path.splitext(out)[1].lower() not in ('.w3x', '.w3m'):
        raise ValueError('output must be a .w3x or .w3m map')
    data = open(source, 'rb').read()
    files = P.read_wc3_files(data)
    src_rec = P.record_from_wc3_files(files)
    author = A.author_for(out, require_prompt=True, source_record=src_rec)
    info = A.parse_w3i(files.get('war3map.w3i'))
    if info['version'] != 25:
        raise ValueError('derive_showcase supports war3map.w3i version 25, the format written by the repository builders')
    old = A.headers(files)
    values = dict(name=name, author=author, description=description, players=players)
    for k in A.FIELDS:
        if not str(values[k]).strip():
            raise ValueError('--%s must not be empty' % k)
        if k != 'author' and values[k].strip() == old[k].strip():
            raise ValueError('%s must differ from the source map (%r)' % (k, old[k]))
    A.set_headers(files, values)
    flags = (info['flags'] & ~0x2000 & ~0x0004) | 0x0040
    A.set_flags(files, flags)
    w3e = files['war3map.w3e']
    b = C.bounds(files)

    try:
        d = CD.parse_doo(files.get('war3map.doo'), files['war3map.w3i'])
    except CD.DooError as e:
        raise ValueError('source doodads are invalid: %s' % e)
    if d['regular'] == 0:
        if d['special']:
            # Preserve special terrain doodads and insert a regular ring before that section.
            original = files['war3map.doo']
            add_border(files, b)
            files['war3map.doo'] = files['war3map.doo'][:-8] + original[-4 - 16 * d['special'] - 4:]
        else:
            add_border(files, b)

    ud = files.get('war3mapUnits.doo') or b'W3do' + struct.pack('<iii', 8, 11, 0)
    parsed = C.parse_units(ud, files['war3map.w3i'])
    if parsed['skin']:
        raise ValueError('unit records with skin ids are inconsistent with war3map.w3i version 25')
    units = parsed['units']
    j = (files.get('war3map.j') or b'').decode('utf8', 'replace')
    wanted = list(dict.fromkeys(models if models else source_models(j)))
    plan = attachment_plan(files, list(dict.fromkeys(models)) if models else None, source) if attachments else None
    if plan:
        wanted = list(dict.fromkeys(p['id'] for r in plan['rows'] for p in r['placements']))
    custom = {}
    if files.get('war3map.w3u'):
        sys.path.insert(0, os.path.join(HERE, 'race_testmap'))
        import objread
        custom = objread.read(files['war3map.w3u'], False)
    stock = None
    sd = os.environ.get('WC3_STOCK_DATA') or os.path.join(HERE, '..', '..', 'external', 'wc3data', 'warpack-stock-data-0.0.1', 'data')
    balance = os.path.join(sd, 'units', 'unitbalance.slk')
    if os.path.isfile(balance):
        import slk
        stock = {r.get('unitBalanceID') or next(iter(r.values()), '') for r in slk.read_slk(balance)}
    existing = {u['id'] for u in C.visible_units(parsed, b)}
    occupied = [(u['x'], u['y']) for u in units]
    # Existing objects: use the sequential doodad parser for placement distances.
    import w3parse
    for dd in w3parse.doo(files['war3map.doo'], d['skin'] if d['version'] < 13 else None) if d['version'] < 13 else []:
        occupied.append((dd['x'], dd['y']))

    cx, cy = (b[0] + b[2]) / 2.0, (b[1] + b[3]) / 2.0
    candidates = []
    x = b[0] + 192.0
    while x <= b[2] - 192.0:
        y = b[1] + 192.0
        while y <= b[3] - 192.0:
            candidates.append((x, y))
            y += 256.0
        x += 256.0
    candidates.sort(key=lambda p: ((p[0] - cx) ** 2 + (p[1] - cy) ** 2, p[1], p[0]))
    wpm = files.get('war3map.wpm')

    def walkable(x, y):
        _, water = height(w3e, x, y)
        if water:
            return False
        if wpm and len(wpm) >= 16:
            t = C.terrain(w3e)
            pw, ph = struct.unpack_from('<ii', wpm, 8)
            i, k = int((x - t['ox']) // 32), int((y - t['oy']) // 32)
            if 0 <= i < pw and 0 <= k < ph and wpm[16 + k * pw + i] & (0x02 | 0x08):
                return False
        return True

    cid = max([u['creation'] for u in units] + [0])
    added = []
    ci = 0
    first = next(iter(C.visible_units(parsed, b)), None)
    if plan:
        places = [p for r in plan['rows'] for p in r['placements']]
        minx = min(p['x'] - p['width'] / 2.0 for p in places)
        maxx = max(p['x'] + p['width'] / 2.0 for p in places)
        miny = min(p['y'] - p['height'] / 2.0 for p in places)
        maxy = max(p['y'] + p['height'] / 2.0 for p in places)

        def fits(dx, dy):
            if minx + dx < b[0] + 64 or maxx + dx > b[2] - 64 or miny + dy < b[1] + 64 or maxy + dy > b[3] - 64:
                return False
            for p in places:
                x, y = p['x'] + dx, p['y'] + dy
                hw, hh = p['width'] / 2.0, p['height'] / 2.0
                z0, _ = height(w3e, x, y)
                nx = max(1, int(math.ceil(p['width'] / 64.0)))
                ny = max(1, int(math.ceil(p['height'] / 64.0)))
                for i in range(nx + 1):
                    for k in range(ny + 1):
                        sx, sy = x - hw + 2 * hw * i / nx, y - hh + 2 * hh * k / ny
                        if not walkable(sx, sy) or abs(height(w3e, sx, sy)[0] - z0) > 32:
                            return False
                for qx, qy in unit_occupied:
                    if abs(qx - x) < hw + other_size.get((qx, qy), (512, 512))[0] + 128 and abs(qy - y) < hh + other_size.get((qx, qy), (512, 512))[1] + 128:
                        return False
                for qx, qy in occupied:
                    if abs(qx - x) < hw + 64 and abs(qy - y) < hh + 64:
                        return False
            return True

        unit_occupied = [(u['x'], u['y']) for u in units if u['id'] != 'sloc']
        import check_attachment_dressing as AD
        existing_check = AD.Checker(AD.Data(), AD.Pack(files))
        other_size = {}
        for u in units:
            ex = existing_check.unit(u['id'])
            w, h = AD.size(ex)
            other_size[(u['x'], u['y'])] = (w / 2.0, h / 2.0)
        offset = None
        for q in candidates:
            dx = round((q[0] - (minx + maxx) / 2.0) / 128.0) * 128.0
            dy = round((q[1] - (miny + maxy) / 2.0) / 128.0) * 128.0
            if fits(dx, dy):
                offset = (dx, dy)
                break
        if offset is None:
            raise ValueError('not enough free, flat, dry space in the playable area for the attachment showcase; '
                             'use a larger source map or select fewer objects')
        first = None
        for p in places:
            cid += 1
            x, y = p['x'] + offset[0], p['y'] + offset[1]
            z, _ = height(w3e, x, y)
            added.append(unit_record(p['id'], x, y, z, cid, owner=0))
            if first is None:
                first = dict(x=(minx + maxx) / 2.0 + offset[0], y=y)
    for uid in ([] if plan else wanted):
        if not re.fullmatch(r'[A-Za-z0-9]{4}', uid) or uid in ('sloc',):
            raise ValueError('invalid model unit id %r' % uid)
        if uid not in custom and stock is not None and uid not in stock:
            raise ValueError('unknown unit id %r: neither stock nor custom unit data' % uid)
        if uid in existing:
            continue
        pos = None
        while ci < len(candidates):
            p = candidates[ci]
            ci += 1
            if walkable(*p) and all(math.hypot(p[0] - q[0], p[1] - q[1]) >= 192.0 for q in occupied):
                pos = p
                break
        if pos is None:
            raise ValueError('not enough free dry space in the playable area to place model %s' % uid)
        cid += 1
        z, _ = height(w3e, *pos)
        added.append(unit_record(uid, pos[0], pos[1], z, cid))
        occupied.append(pos)
        if first is None:
            first = dict(x=pos[0], y=pos[1])
    starts = [u for u in units if u['id'] == 'sloc']
    config_body = C.functions(j).get('config', '')
    defined = {}
    for _, args in C.calls(config_body, 'DefineStartLocation'):
        if len(args) == 3 and all(C.num(x) is not None for x in args):
            defined[args[0]] = (C.num(args[1]), C.num(args[2]))
    needed = [(int(k), xy) for k, xy in defined.items()] or [(0, (cx, cy))]
    present = {u['owner'] for u in starts}
    for owner, (sx, sy) in needed:
        if owner in present or len(present) >= len(needed):
            continue
        cid += 1
        sz, _ = height(w3e, sx, sy)
        added.append(unit_record('sloc', sx, sy, sz, cid, owner=owner))
        present.add(owner)
    # Every displayed model belongs to the inspecting player. Keep start locations and ground items.
    items = SC.item_ids(files)
    kept_items = sorted({u['id'] for u in units if u['id'] in items})
    records = []
    for u in units:
        rec = u['record']
        if u['id'] != 'sloc' and u['id'] not in items:
            off = 37 + (4 if parsed['skin'] else 0)
            rec = rec[:off] + struct.pack('<i', 0) + rec[off + 4:]
        records.append(rec)
    files['war3mapUnits.doo'] = ud[:12] + struct.pack('<i', len(units) + len(added)) + b''.join(records) + b''.join(added)

    gl, funcs = configuration(j)
    rewritten = []
    for f in funcs:
        if re.match(r'function\s+config\b', f):
            f = re.sub(r'(?m)^\s*call\s+SetMap(?:Name|Description)\s*\([^\n]*\)\s*\n?', '', f)
            f = f.replace('\n', '\n    call SetMapName("%s")\n    call SetMapDescription("%s")\n' % (js(name), js(description)), 1)
            # Locals must precede statements in JASS.
            lines = f.split('\n')
            body = lines[1:-1]
            locs = [l for l in body if l.strip().startswith('local ')]
            rest = [l for l in body if not l.strip().startswith('local ')]
            f = '\n'.join([lines[0]] + locs + rest + [lines[-1]])
        rewritten.append(f)

    x0, y0, x1, y1 = b
    cam = (first['x'], first['y']) if first else (cx, cy)
    rect = 'Rect(%.1f, %.1f, %.1f, %.1f)' % (x0, y0, x1, y1)
    hidden = sorted(SC.hidden_abilities(files))
    own = ['function InspectionLabel takes unit u returns nothing',
           '    local texttag t = CreateTextTag()',
           '    call SetTextTagText(t, GetUnitName(u), 0.022)',
           '    call SetTextTagPosUnit(t, u, 140.0)',
           '    call SetTextTagColor(t, 255, 255, 255, 255)',
           '    call SetTextTagPermanent(t, true)',
           '    call SetTextTagVisibility(t, true)',
           '    set t = null',
           'endfunction',
           'function InspectionModels takes nothing returns nothing',
           '    local group g = CreateGroup()',
           '    local unit u = null',
           '    local rect area = GetWorldBounds()',
           '    // ' + SC.CONTRACT,
           '    call EnableUserControl(true)',
           '    call EnableUserUI(true)',
           '    call GroupEnumUnitsInRect(g, area, null)',
           '    loop',
           '        set u = FirstOfGroup(g)',
           '        exitwhen u == null',
           '        call GroupRemoveUnit(g, u)',
           "        if GetOwningPlayer(u) != Player(0) then",
           '            call SetUnitOwner(u, Player(0), true)',
           '        endif',
           '        call ShowUnit(u, true)',
           '        call PauseUnit(u, false)',
           ] + ["        call UnitRemoveAbility(u, '%s')" % a for a in hidden] + [
           '        call InspectionLabel(u)',
           '    endloop',
           '    call DestroyGroup(g)',
           '    call RemoveRect(area)',
           '    set g = null',
           '    set area = null',
           'endfunction',
           'function InspectionDaylight takes nothing returns nothing',
           '    call SetTimeOfDay(12.0)',
           '    call SuspendTimeOfDay(true)',
           '    call FogEnable(false)',
           '    call FogMaskEnable(false)',
           '    call FogModifierStart(CreateFogModifierRect(Player(0), FOG_OF_WAR_VISIBLE, %s, true, false))' % rect,
           '    call SetCameraPosition(%.1f, %.1f)' % cam,
           'endfunction',
           'function main takes nothing returns nothing',
           '    call SetCameraBounds(%.1f, %.1f, %.1f, %.1f, %.1f, %.1f, %.1f, %.1f)' % (x0, y0, x1, y1, x0, y1, x1, y0),
           '    call SetDayNightModels("Environment\\\\DNC\\\\DNCLordaeron\\\\DNCLordaeronTerrain\\\\DNCLordaeronTerrain.mdl", "Environment\\\\DNC\\\\DNCLordaeron\\\\DNCLordaeronUnit\\\\DNCLordaeronUnit.mdl")',
           '    call InitBlizzard()',
           '    call SetTimeOfDay(12.0)',
           '    call FogEnable(false)',
           '    call FogMaskEnable(false)',
           '    call FogModifierStart(CreateFogModifierRect(Player(0), FOG_OF_WAR_VISIBLE, %s, true, false))' % rect,
           '    call TimerStart(CreateTimer(), 1.0, false, function InspectionDaylight)',
           '    call InspectionModels()',
           'endfunction']
    if any(re.match(r'function\s+(InspectionDaylight|InspectionLabel|InspectionModels)\b', f) for f in rewritten):
        raise ValueError('source configuration conflicts with an Inspection function')
    # Functions must be declared before the functions that call them.
    before = [f for f in rewritten if not re.match(r'function\s+(config|InitCustomPlayerSlots|InitCustomTeams|InitAllyPriorities|CreateAllUnits)\b', f)]
    script = ('globals\n' + '\n'.join(gl) + '\nendglobals\n' if gl else '')
    script += 'function CreateAllUnits takes nothing returns nothing\nendfunction\n'
    tail_names = ('InitCustomPlayerSlots', 'InitCustomTeams', 'InitAllyPriorities', 'config')
    tail = [f for f in rewritten if re.match(r'function\s+(%s)\b' % '|'.join(tail_names), f)]
    script += '\n'.join(before + own + tail) + '\n'
    files['war3map.j'] = script.encode('utf8')
    files.pop('war3map.lua', None)
    for n in ('war3map.wtg', 'war3map.wct', P.WC3_MAP_PATH, A.TEST_META, A.DERIVED,
              '(listfile)', '(attributes)', '(signature)'):
        files.pop(n, None)
    if 'war3map.imp' in files:
        entries = P._wc3_imp_parse(files['war3map.imp'])
        removed = {P.WC3_MAP_PATH.lower(), A.TEST_META.lower(), A.DERIVED.lower()}
        entries = [e for e in entries if e[1].lower() not in removed]
        entries.append((13, A.DERIVED))
        files['war3map.imp'] = P._wc3_imp_bytes(entries)
    else:
        files['war3map.imp'] = P._wc3_imp_bytes([(13, A.DERIVED)])

    all_units = C.visible_units(C.parse_units(files['war3mapUnits.doo'], files['war3map.w3i']), b)
    files[A.DERIVED] = json.dumps({
        'kind': 'showcase',
        'source_sha256': hashlib.sha256(data).hexdigest(),
        'source_headers': old,
        'source_prompt_ids': [p.get('id') for p in (src_rec or {}).get('prompts', [])],
        'models': sorted(set(wanted) | {u['id'] for u in all_units}),
        'items': kept_items,
        'contract': SC.CONTRACT,
    }, indent=1).encode('utf8')
    o = data.find(b'MPQ\x1a')
    prefix = data[:o] if o > 0 else b''
    if prefix[:4] == b'HM3W':
        prefix = A.hm3w(prefix, name=name, flags=flags)
    else:
        body = b'HM3W' + struct.pack('<i', 0) + name.encode('utf8') + b'\0' + struct.pack('<ii', flags, 1)
        prefix = body + bytes(512 - len(body))

    early = C.showcase_errors(files) + SC.errors(files)
    if early:
        raise ValueError('\n'.join(early))
    if os.path.exists(out):
        st, _ = P.check(out)
        if st == 'human_edit':
            raise ValueError('output map has unrecorded human edits; run tools/provenance.py check --record first')
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    files['_rolled'] = True
    write_mpq(out, files, prefix=prefix)
    import check_editor_files as CEF
    editor = CEF.check(out, forced='showcase')
    if editor:
        os.remove(out)
        raise ValueError('\n'.join(editor))
    side = os.path.splitext(out)[0] + '.j'
    if os.path.exists(side):
        with open(side, 'wb') as f:
            f.write(P.read_wc3_files(open(out, 'rb').read())['war3map.j'])
    return C.check(out, source=source)



def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('source')
    ap.add_argument('--out', required=True)
    ap.add_argument('--name', required=True)
    ap.add_argument('--description', required=True)
    ap.add_argument('--players', required=True, help='recommended players text for the new map')
    ap.add_argument('--model', action='append', default=[], help='unit id to preplace; repeat for several models')
    ap.add_argument('--attachments', action='store_true',
                    help='place each original beside its dressed object, with spacing based on footprints; '
                         '--model selects the dressed objects (default: the race or all dressed objects)')
    a = ap.parse_args(argv)
    try:
        errors = derive(a.source, a.out, a.name, a.description, a.players, a.model or None, attachments=a.attachments)
    except (ValueError, OSError, KeyError) as e:
        print('FAIL %s' % e)
        return 1
    for e in errors:
        print('FAIL ' + e)
    if not errors:
        print('PASS wrote %s' % a.out)
    return 1 if errors else 0


if __name__ == '__main__':
    sys.exit(main())
