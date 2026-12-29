#!/usr/bin/env python3
"""Self-test for calm, labelled and freely controllable model showcases (#135)."""
import json, os, shutil, struct, subprocess, sys, tempfile, time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
sys.path[:0] = [os.path.join(ROOT, 'tools', 'wc3'), os.path.join(ROOT, 'tools', 'lib'), os.path.join(ROOT, 'tools', 'lib', 'wc3')]
import selftest_map_author as T
import check_showcase_control as S

C, D, A, P = T.C, T.D, T.A, T.P
COUNT = 0


def ok(name, cond, detail=''):
    global COUNT
    COUNT += 1
    if not cond:
        raise AssertionError('%s: %s' % (name, detail))
    print('ok', name)


def insert(f, statement, function='InspectionModels'):
    j = f['war3map.j'].decode('utf8')
    marker = '// ' + S.CONTRACT if function == 'InspectionModels' else None
    if marker:
        assert marker in j
        j = j.replace(marker, marker + '\n    ' + statement, 1)
    f['war3map.j'] = j.encode('utf8')


def unit_objects(uid, base, mods):
    """Minimal version 2 object data with one custom unit."""
    out = struct.pack('<ii', 2, 0) + struct.pack('<i', 1)
    out += base.encode() + uid.encode() + struct.pack('<i', len(mods))
    for key, value in mods.items():
        out += key.encode()
        if isinstance(value, str):
            out += struct.pack('<i', 3) + value.encode() + b'\0'
        else:
            out += struct.pack('<if', 2, value)
        out += uid.encode()
    return out


def packed(parsed_header, units):
    return parsed_header[:12] + struct.pack('<i', len(units)) + b''.join(units)


def main():
    tmp = tempfile.mkdtemp(prefix='showcase_control_selftest_')
    saved = {k: os.environ.pop(k, None) for k in ('VIBEFORGE_AGENT', 'VIBEFORGE_MODEL', 'VIBEFORGE_PROVENANCE')}
    try:
        src = os.path.join(tmp, 'Source.w3x')
        out = os.path.join(tmp, 'Gallery.w3x')
        T.prompt(src, 'Cursor', 'model-alpha')
        f = T.source_files(A.author_for(src))
        units = [u['record'] for u in C.parse_units(f['war3mapUnits.doo'])['units']]
        units.append(D.unit_record('Hmkg', -600, -600, 0, 500, owner=1))
        # A source test harness must not survive in the derived showcase.
        f['war3map.j'] = f['war3map.j'].replace(
            b'function main takes',
            b'function TT_Run takes nothing returns nothing\n    call PauseAllUnitsBJ(true)\n    call EnableUserControl(false)\nendfunction\nfunction main takes')
        f['war3mapUnits.doo'] = packed(f['war3mapUnits.doo'], units)
        T.write_mpq(src, f, raw=False)
        T.prompt(out, 'Cursor', 'model-beta')
        err = D.derive(src, out, 'Model Gallery', 'Inspect the displayed models.', '1 player')
        ok('generated showcase passes delivery checks', err == [], err)
        good, prefix = T.load(out)
        parsed = C.parse_units(good['war3mapUnits.doo'])
        ok('existing and new models belong to player 0',
           {u['id'] for u in parsed['units']} == {'sloc', 'Hmkg', 'hfoo', 'hrif'} and
           all(u['owner'] == 0 for u in parsed['units']), [{k: u[k] for k in ('id', 'owner')} for u in parsed['units']])
        j = good['war3map.j'].decode()
        ok('source test harness is removed and contract is declared', 'TT_Run' not in j and S.has_contract(j))
        ok('contract survives in editor trigger data', S.CONTRACT.encode() in good['war3map.wct'])
        ok('standalone check passes', S.check(out) == [], S.check(out))

        pjass = os.environ.get('PJASS') or os.path.join(ROOT, 'external', 'pjass', 'pjass')
        hdr = os.environ.get('JASS_HEADERS') or os.path.join(ROOT, 'external', 'jass')
        if os.path.isfile(pjass) and os.path.isfile(os.path.join(hdr, 'common.j')):
            jp = os.path.join(tmp, 'gallery.j')
            with open(jp, 'wb') as fh:
                fh.write(good['war3map.j'])
            p = subprocess.run([pjass, os.path.join(hdr, 'common.j'), os.path.join(hdr, 'Blizzard.j'), jp],
                               capture_output=True, text=True)
            ok('generated showcase compiles', p.returncode == 0, p.stdout + p.stderr)
        else:
            print('INFO pjass not available: compilation was not run')

        def variant(mut):
            g = dict(good)
            mut(g)
            return g

        def bad(name, code, mut):
            g = variant(mut)
            e = S.errors(g)
            ok('known-bad: ' + name, any(x.startswith(code) for x in e), e)

        def good_case(name, mut):
            e = S.errors(variant(mut))
            ok('known-good: ' + name, e == [], e)

        def script_replace(a, b):
            def mut(g):
                text = g['war3map.j'].decode()
                assert a in text, a
                g['war3map.j'] = text.replace(a, b).encode()
            return mut

        good_case('explicit unpausing and restored control',
                  lambda g: insert(g, 'call EnableUserControl(true)'))
        good_case('commented-out pause is ignored',
                  lambda g: insert(g, '// call PauseAllUnitsBJ(true)'))
        good_case('text mentioning a pause is ignored',
                  lambda g: insert(g, 'call DisplayTextToPlayer(Player(0), 0, 0, "PauseAllUnitsBJ(true)")'))

        bad('missing contract', 'showcase_contract',
            script_replace('// ' + S.CONTRACT, ''))
        bad('paused units', 'showcase_paused', lambda g: insert(g, 'call PauseAllUnitsBJ(true)'))
        bad('paused individual model', 'showcase_paused',
            script_replace('call PauseUnit(u, false)', 'call PauseUnit(u, true)'))
        bad('frozen animation', 'showcase_paused', lambda g: insert(g, 'call SetUnitTimeScale(GetEnumUnit(), 0.0)'))
        bad('disabled control', 'showcase_no_control', lambda g: insert(g, 'call EnableUserControl(false)'))
        bad('cinematic mode', 'showcase_no_control', lambda g: insert(g, 'call CinematicModeBJ(true, GetForceOfPlayer(Player(0)))'))
        bad('hidden model', 'showcase_hidden', script_replace('call ShowUnit(u, true)', 'call ShowUnit(u, false)'))
        bad('transparent model', 'showcase_hidden',
            lambda g: insert(g, 'call SetUnitVertexColor(GetEnumUnit(), 255, 255, 255, 80)'))
        bad('restored fog', 'showcase_hidden', lambda g: insert(g, 'call FogMaskEnable(true)'))
        bad('removed visibility modifier', 'showcase_hidden', lambda g: insert(g, 'call FogModifierStop(null)'))
        bad('transferred model', 'showcase_owner',
            lambda g: insert(g, 'call SetUnitOwner(GetEnumUnit(), Player(1), true)'))
        bad('model created for another player', 'showcase_owner',
            lambda g: insert(g, "call CreateUnit(Player(15), 'hfoo', 0.0, 0.0, 270.0)"))
        good_case('script owner alias for player 0',
                  lambda g: g.__setitem__('war3map.j', g['war3map.j'] +
                     b"function ExtraModel takes nothing returns nothing\n local player p = Player(0)\n call CreateUnit(p, 'hfoo', 0.0, 0.0, 270.0)\nendfunction\n"))

        def neutral(g):
            pu = C.parse_units(g['war3mapUnits.doo'])
            recs = []
            for u in pu['units']:
                r = bytearray(u['record'])
                if u['id'] == 'hfoo':
                    struct.pack_into('<i', r, 37, 15)
                recs.append(bytes(r))
            g['war3mapUnits.doo'] = packed(g['war3mapUnits.doo'], recs)
        bad('neutral preplaced model', 'showcase_owner', neutral)

        def add_harness(g):
            g['war3map.j'] += b'function TT_Run takes nothing returns nothing\nendfunction\n'
        bad('test harness functions', 'showcase_test_or_scene', add_harness)
        bad('test metadata', 'showcase_test_or_scene', lambda g: g.__setitem__(A.TEST_META, b'{}'))
        bad('test result output', 'showcase_test_or_scene', lambda g: insert(g, 'call PreloadGenStart()'))
        bad('test description', 'showcase_test_or_scene',
            lambda g: A.set_headers(g, {'description': 'Automatic trigger test.'}))

        bad('missing labels', 'showcase_labels', script_replace('call InspectionLabel(u)', ''))
        bad('labels never created at startup', 'showcase_labels', script_replace('call InspectionModels()', ''))
        bad('fixed labels do not follow models', 'showcase_labels',
            script_replace('call SetTextTagPosUnit(t, u, 140.0)', 'call SetTextTagPos(t, 0.0, 0.0, 140.0)'))
        bad('temporary labels', 'showcase_labels', script_replace('call SetTextTagPermanent(t, true)', ''))
        bad('empty labels', 'showcase_labels', script_replace('GetUnitName(u), 0.022', '"", 0.022'))
        bad('hidden labels', 'showcase_labels', script_replace('call SetTextTagVisibility(t, true)', 'call SetTextTagVisibility(t, false)'))
        bad('labels cover only part of the map', 'showcase_labels',
            script_replace('GroupEnumUnitsInRect(g, area, null)', 'GroupEnumUnitsInRect(g, Rect(0.0, 0.0, 10.0, 10.0), null)'))

        def add_custom(mods, remove=False):
            def mut(g):
                g['war3map.w3u'] = unit_objects('h000', 'hfoo', mods)
                pu = C.parse_units(g['war3mapUnits.doo'])
                recs = [u['record'] for u in pu['units']]
                recs.append(D.unit_record('h000', 700, 700, 0, 900))
                g['war3mapUnits.doo'] = packed(g['war3mapUnits.doo'], recs)
                if remove:
                    text = g['war3map.j'].decode()
                    g['war3map.j'] = text.replace("call UnitRemoveAbility(u, 'Aloc')", '').encode()
            return mut

        good_case('custom model with normal abilities', add_custom({'unam': 'Custom guard', 'uabi': ''}))
        good_case('locust removed from every model', add_custom({'unam': 'Custom guard', 'uabi': 'Aloc'}))
        bad('unselectable locust model', 'showcase_hidden', add_custom({'unam': 'Custom guard', 'uabi': 'Aloc'}, True))
        bad('unnamed custom model', 'showcase_labels', add_custom({'unam': ''}))

        def instance_locust(g):
            pu = C.parse_units(g['war3mapUnits.doo'])
            recs = []
            for u in pu['units']:
                r = u['record']
                if u['id'] == 'hfoo':
                    # Generated v8 record: two empty inventory/ability counts precede the random-unit data.
                    # Locate the ability count by walking the record with the same layout.
                    off = 36 + 1 + 4 + 10
                    off += 4 + 4          # target acquisition / drop and empty sets count
                    off += 12 + 12        # gold, acquisition, hero level, strength, agility, intelligence
                    off += 4              # empty inventory
                    assert r[off:off + 4] == b'\0' * 4, (off, r[off:off + 4])
                    r = r[:off] + struct.pack('<i', 1) + b'Aloc' + struct.pack('<ii', 0, 1) + r[off + 4:]
                recs.append(r)
            g['war3mapUnits.doo'] = packed(g['war3mapUnits.doo'], recs)
            g['war3map.j'] = g['war3map.j'].replace(b"call UnitRemoveAbility(u, 'Aloc')", b'')
        bad('locust added to one placed instance', 'showcase_hidden', instance_locust)

        # Items are not controllable units; preserve them in source order.
        meta_items = json.loads(good[A.DERIVED].decode())
        g = dict(good)
        pu = C.parse_units(g['war3mapUnits.doo'])
        recs = [u['record'] for u in pu['units']] + [D.unit_record('ratc', 800, -800, 0, 950, owner=15)]
        g['war3mapUnits.doo'] = packed(g['war3mapUnits.doo'], recs)
        meta_items['items'] = ['ratc']
        g[A.DERIVED] = json.dumps(meta_items).encode()
        ok('ground item is not treated as a controllable model', S.errors(g) == [], S.errors(g))

        def forgroup(g):
            text = g['war3map.j'].decode()
            text = text.replace('    loop\n        set u = FirstOfGroup(g)',
                                '    call ForGroup(g, function LabelEach)\n    loop\n        set u = FirstOfGroup(g)', 1)
            text = text.replace('call InspectionLabel(u)', '')
            cb = ('function LabelEach takes nothing returns nothing\n'
                  '    call InspectionLabel(GetEnumUnit())\n'
                  'endfunction\n')
            text = text.replace('function InspectionModels takes', cb + 'function InspectionModels takes', 1)
            g['war3map.j'] = text.encode()
        good_case('labels created through ForGroup', forgroup)

        # Packed bad map must fail the delivery-integrated check.
        changed = variant(lambda g: insert(g, 'call PauseAllUnitsBJ(true)'))
        bp = os.path.join(tmp, 'Changed.w3x')
        T.write_mpq(bp, changed, prefix=prefix, raw=True)
        shutil.copyfile(P.ledger_path(out), P.ledger_path(bp))
        e = C.check(bp)
        ok('delivery check blocks a paused showcase', any(x.startswith('showcase_paused') for x in e), e)

        custom = dict(good)
        custom.pop(A.DERIVED)
        cp = os.path.join(tmp, 'Inspection.w3x')
        T.write_mpq(cp, custom, prefix=prefix, raw=True)
        A_files, _ = T.load(cp)
        ok('custom builder contract enables automatic detection', S.is_showcase(cp, A_files))

        campaign = dict(good)
        campaign.pop(A.DERIVED)
        campaign['war3map.j'] = campaign['war3map.j'].replace(('// ' + S.CONTRACT).encode(), b'')
        campaign['war3map.j'] += b'function TT_Run takes nothing returns nothing\n call PauseAllUnitsBJ(true)\nendfunction\n'
        tp = os.path.join(tmp, 'ChapterTest.w3x')
        campaign[A.TEST_META] = b'{}'
        T.write_mpq(tp, campaign, prefix=prefix, raw=True)
        ok('separate test maps remain allowed', S.check(tp) == [], S.check(tp))
        ok('forced check also inspects unmarked maps', any(x.startswith('showcase_paused') for x in S.check(tp, showcase=True)))

        start = time.time()
        large = good['war3map.j'].decode() + '\n' * 20000
        S.parse_script(large)
        ok('blank lines are parsed in linear time', time.time() - start < 5.0)
    finally:
        shutil.rmtree(tmp)
        for k, v in saved.items():
            if v is not None:
                os.environ[k] = v
    print('RESULT OK selftest_showcase_control (%d checks)' % COUNT)


if __name__ == '__main__':
    main()
