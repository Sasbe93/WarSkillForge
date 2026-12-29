#!/usr/bin/env python3
"""Self-test for check_race_content.py: good and bad fixtures for each custom-content check."""
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
sys.path[:0] = [os.path.join(ROOT, 'tools', 'wc3'), os.path.join(ROOT, 'tools', 'lib'), os.path.join(ROOT, 'tools', 'lib', 'wc3')]
import check_race_content as C
from selftest_attachment_dressing import binary

BS = chr(92)
STOCK = C.Stock(root=None)
COUNT = 0


def run(units=(), abilities=(), upgrades=(), script='', extra=None):
    files = {
        'war3map.w3u': binary(list(units), False),
        'war3map.w3a': binary(list(abilities), True),
        'war3map.w3q': binary(list(upgrades), True),
        'war3map.j': script.encode(),
    }
    files.update(extra or {})
    return C.check_files(files, STOCK)


def expect(name, out, code=None, level=None):
    global COUNT
    hits = [(lv, msg) for lv, msg in out if code and msg.startswith(code + ':')]
    if code is None:
        raise AssertionError('code required')
    if level is None:
        ok = not hits
    else:
        ok = any(lv == level for lv, _ in hits)
    if not ok:
        raise AssertionError('%s: expected %s %s, got %r' % (name, level or 'no', code, out))
    COUNT += 1
    print('ok', name)


def upgrade(text):
    return ('Rume', 'R001', {'gnam': {1: 'Sharp Blades'}, 'gub1': {1: text}})


def main():
    users = [
        ('hfoo', 'h001', {'unam': 'Stone Guard', 'upgr': 'R001', 'urac': 'human'}),
        ('hfoo', 'h002', {'unam': 'Reed Archer', 'upgr': '', 'urac': 'human'}),
        ('Hamg', 'H001', {'unam': 'Royal Captain', 'upgr': '', 'urac': 'human'}),
    ]
    expect('upgrade names actual recipient', run(users, upgrades=[upgrade('Increases the attack damage of Stone Guards.')]), 'upgrade_recipients')
    expect('upgrade names wrong recipient', run(users, upgrades=[upgrade('Increases the attack damage of Reed Archers.')]), 'upgrade_recipients', 'FAIL')
    expect('upgrade wrongly includes heroes', run(users, upgrades=[upgrade('Increases the attack damage of units and heroes.')]), 'upgrade_recipients', 'FAIL')
    with_hero = users[:2] + [('Hamg', 'H001', {'unam': 'Royal Captain', 'upgr': 'R001', 'urac': 'human'})]
    expect('upgrade omits actual recipient', run(with_hero, upgrades=[upgrade('Increases the attack damage of Stone Guards.')]), 'upgrade_recipients', 'WARN')

    def hotkey(text):
        return run([('hfoo', 'h001', {'unam': 'Sunken Court', 'utip': text})])
    expect('valid internal hotkey highlight', hotkey('Build S|cffffcc00u|rnken Court'), 'hotkey_colour')
    expect('valid multiline tooltip', hotkey('Build S|cffffcc00u|rnken Court|n|cffffcc00Defend it.|r'), 'hotkey_colour')
    expect('wrong highlighted letter', hotkey('Build S|cffffcc00x|rnken Court'), 'hotkey_colour', 'FAIL')
    expect('extra highlighted letter inside name', hotkey('Build Su|cffffcc00x|rnken Court'), 'hotkey_colour', 'FAIL')
    expect('malformed colour code', hotkey('Build S|cffffccuxxxxu|rnken Court'), 'hotkey_colour', 'FAIL')

    imp = 'war3mapImported' + BS
    model = imp + 'Tower.mdx'
    icon = imp + 'BTNTower.blp'
    disabled = 'ReplaceableTextures' + BS + 'CommandButtonsDisabled' + BS + 'DISBTNTower.blp'
    assets = {model: b'MDLX', icon: b'BLP', disabled: b'BLP'}
    used = run([('hfoo', 'h001', {'umdl': model, 'uico': icon})], extra=assets)
    expect('used model and disabled icon variant', used, 'unused_import')
    unused = run([('hfoo', 'h001', {'umdl': model, 'uico': icon})], extra={
        model: b'MDLX', icon: b'BLP', imp + 'Unused.mdx': b'MDLX'})
    expect('unused model', unused, 'unused_import', 'WARN')
    unused_icon = run(extra={icon: b'BLP', 'war3map.imp': icon.encode()})
    expect('registry entry does not count as icon use', unused_icon, 'unused_import', 'WARN')
    scripted = run(script='function main takes nothing returns nothing\n    call AddSpecialEffect("' + model.replace(BS, BS * 2) + '", 0, 0)\nendfunction\n',
                   extra={model: b'MDLX'})
    expect('model used by script', scripted, 'unused_import')

    decor = ('Asph', 'A001', {'atat': {1: imp + 'Ornament.mdx'}})
    start = """function Decorate takes unit u returns nothing
    call UnitAddAbility(u, 'A001')
endfunction
function main takes nothing returns nothing
    call GroupLoop()
endfunction
function GroupLoop takes nothing returns nothing
    call Decorate(null)
endfunction
"""
    expect('startup-only decoration', run([('hfoo', 'h001', {'uabi': ''})], [decor], script=start), 'attachment_later_units', 'WARN')
    later = start.replace('function main takes nothing returns nothing\n', """function main takes nothing returns nothing
    local trigger t = CreateTrigger()
    call TriggerRegisterEnterRectSimple(t, 0)
    call TriggerAddAction(t, function OnEnter)
""") + """function OnEnter takes nothing returns nothing
    call Decorate(GetTriggerUnit())
endfunction
"""
    expect('decoration on entering the map', run([('hfoo', 'h001', {'uabi': ''})], [decor], script=later), 'attachment_later_units')
    expect('decoration in object data', run([('hfoo', 'h001', {'uabi': 'A001'})], [decor], script=start), 'attachment_later_units')

    channel = ('ANcl', 'A010', {'anam': 'Flame Burst'})
    expect('channel without script', run(abilities=[channel]), 'channel_no_effect', 'FAIL')
    expect('channel only added to unit', run(abilities=[channel], script="""function main takes nothing returns nothing
    call UnitAddAbility(null, 'A010')
endfunction
"""), 'channel_no_effect', 'FAIL')
    expect('channel mentioned only in comment', run(abilities=[channel], script="""function main takes nothing returns nothing
    // call UnitDamageTarget(null, null, 10.0, false, false, null, null, null) 'A010'
endfunction
"""), 'channel_no_effect', 'FAIL')
    expect('channel with scripted effect', run(abilities=[channel], script="""function Actions takes nothing returns nothing
    if GetSpellAbilityId() == 'A010' then
        call UnitDamageTarget(GetTriggerUnit(), GetSpellTargetUnit(), 10.0, false, false, null, null, null)
    endif
endfunction
function main takes nothing returns nothing
endfunction
"""), 'channel_no_effect', None)

    def heal(second):
        return ('Ahea', 'A020', {
            'anam': 'Mending', 'alev': 2,
            'Hea1': {1: 25.0, 2: 50.0},
            'acdn': {1: 5.0, 2: 5.0}, 'amcs': {1: 10, 2: 10},
            'aub1': {1: 'Heals a friendly unit for 25 hit points.', 2: second},
        })
    expect('tooltip numbers match every level', run(abilities=[heal('Heals a friendly unit for 50 hit points. Cooldown: 5 seconds.')]), 'tooltip_numbers')
    expect('tooltip number wrong on second level', run(abilities=[heal('Heals a friendly unit for 25 hit points.')]), 'tooltip_numbers', 'FAIL')
    expect('tooltip cooldown wrong', run(abilities=[heal('Heals a friendly unit for 50 hit points. Cooldown: 8 seconds.')]), 'tooltip_numbers', 'FAIL')

    spell = 'Abilities' + BS + 'Spells' + BS + 'Human' + BS + 'HolyBolt' + BS + 'HolyBoltSpecialArt.mdl'
    expect('spell effect as unit decoration', run([('hfoo', 'h001', {'umdl': spell})]), 'spell_effect_decoration', 'FAIL')
    expect('spell effect as persistent attachment', run(abilities=[('Asph', 'A001', {'atat': {1: spell}})]), 'spell_effect_decoration', 'FAIL')
    expect('spell effect remains valid as spell art', run(abilities=[('Ahea', 'A020', {'atat': {1: spell}})]), 'spell_effect_decoration')
    expect('physical decoration', run([('hfoo', 'h001', {'umdl': model})]), 'spell_effect_decoration')

    def halls(second):
        return [
            ('htow', 'h001', {'umdl': imp + 'Hall1.mdx', 'uupt': 'h002', 'uabi': ''}),
            ('hkee', 'h002', {'umdl': second, 'uupt': '', 'uabi': ''}),
        ]
    expect('same main-hall appearance', run(halls(imp + 'Hall1.mdx')), 'main_hall_tiers', 'WARN')
    expect('different main-hall appearance', run(halls(imp + 'Hall2.mdx')), 'main_hall_tiers')
    print('RESULT selftest_race_content: PASS (%d cases)' % COUNT)


if __name__ == '__main__':
    main()
