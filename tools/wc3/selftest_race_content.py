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
    # Race concepts and silhouettes
    stock_model = 'units' + BS + 'human' + BS + 'Footman' + BS + 'Footman.mdl'
    decor_obj = ('Asph', 'A090', {'anam': 'Ornament', 'atat': {1: 'units' + BS + 'Ornament.mdx'}})

    def race(count=8, look=None):
        units = []
        for i in range(count):
            m = {'unam': 'Unit %d' % i, 'urac': 'human', 'umdl': stock_model, 'uabi': '', 'uclr': 40}
            if look:
                m.update(look(i))
            units.append(('hfoo', 'h1%02d' % i, m))
        return run(units, [decor_obj], extra={model: b'MDLX'})

    expect('tinted stock models across a race', race(), 'stock_tint_look', 'WARN')
    expect('race with imported models', race(look=lambda i: {'umdl': imp + 'Unit%d.mdx' % i}), 'stock_tint_look')
    expect('race with permanent attachments', race(look=lambda i: {'uabi': 'A090'}), 'stock_tint_look')
    expect('race with a minority of plain stock models',
           race(look=lambda i: {'umdl': imp + 'Unit%d.mdx' % i} if i >= 3 else {}), 'stock_tint_look')
    expect('small custom unit set is not a race', race(count=4), 'stock_tint_look')

    spell = lambda base, aid, text, **kw: (base, aid, dict({'anam': 'Spell ' + aid, 'aub1': {1: text}}, **kw))
    kit = [
        spell('AHfs', 'A100', 'Burns an enemy.'),
        spell('AHbz', 'A101', 'Freezes targets.'),
        spell('AHhb', 'A102', 'Heals an ally.'),
        spell('AOwk', 'A103', 'Turns invisible.'),
        spell('ANcl', 'A110', 'Deals damage and slows an enemy.'),
        spell('ANcl', 'A111', 'Stuns an enemy.'),
        spell('ANcl', 'A120', 'Deals damage and slows nearby enemies.'),
        spell('ANcl', 'A121', 'Stuns nearby targets for a moment.'),
        spell('ANcl', 'A130', 'Summons a guardian.'),
        spell('ANcl', 'A131', 'Heals friendly units.'),
        spell('AHfs', 'A140', 'Burns a target.'),
        spell('AHfs', 'A141', 'Burns another target.'),
    ]

    def hero(hid, name, abilities, attr='INT', weapon='missile', **kw):
        m = {'unam': name, 'uhab': ','.join(abilities), 'upra': attr, 'ua1w': weapon, 'uaen': 1, 'ureq': ''}
        m.update(kw)
        return ('Hamg', hid, m)

    first = hero('H100', 'Ash Mage', ['A100', 'A101'])
    expect('hero available from tier 1', run([first], kit), 'hero_tier_requirement')
    expect('hero requires a building',
           run([hero('H100', 'Ash Mage', ['A100', 'A101'], ureq='hkee')], kit), 'hero_tier_requirement', 'WARN')
    expect('ordinary unit may require a building',
           run([('hfoo', 'h100', {'unam': 'Guard', 'ureq': 'hkee'})]), 'hero_tier_requirement')

    expect('heroes share attribute and abilities',
           run([first, hero('H101', 'Frost Seer', ['A100', 'A101'])], kit), 'hero_role_overlap', 'WARN')
    expect('shared ability bases also count across attack types',
           run([first, hero('H101', 'Frost Seer', ['A100', 'A101'], weapon='normal')], kit), 'hero_role_overlap', 'WARN')
    two_same = kit + [
        spell('AHfs', 'A150', 'Burns a line.'),
        spell('AHfs', 'A151', 'Burns a wave.'),
    ]
    expect('two copies of one base are still similar on heroes with matching attacks',
           run([hero('H100', 'Ash Mage', ['A100', 'A140']), hero('H101', 'Frost Seer', ['A150', 'A151'])], two_same),
           'hero_role_overlap', 'WARN')
    expect('heroes share attribute, attack and several channel intents',
           run([hero('H100', 'Ash Mage', ['A110', 'A111']), hero('H101', 'Frost Seer', ['A120', 'A121'])], kit),
           'hero_role_overlap', 'WARN')
    expect('heroes share attribute, attack, one base and one channel intent',
           run([hero('H100', 'Ash Mage', ['A100', 'A111']), hero('H101', 'Frost Seer', ['A140', 'A121'])], kit),
           'hero_role_overlap', 'WARN')
    expect('heroes with distinct abilities',
           run([first, hero('H101', 'Frost Seer', ['A102', 'A103'])], kit), 'hero_role_overlap')
    expect('heroes with different primary attributes',
           run([first, hero('H101', 'Frost Seer', ['A100', 'A101'], attr='STR')], kit), 'hero_role_overlap')
    expect('channel abilities with distinct intents',
           run([hero('H100', 'Ash Mage', ['A110', 'A111']), hero('H101', 'Frost Seer', ['A130', 'A131'])], kit),
           'hero_role_overlap')
    expect('channel intents with different attack types',
           run([hero('H100', 'Ash Mage', ['A110', 'A111']),
                hero('H101', 'Frost Seer', ['A120', 'A121'], weapon='normal')], kit), 'hero_role_overlap')
    expect('one channel ability does not match two abilities',
           run([hero('H100', 'Ash Mage', ['A110', 'A120']), hero('H101', 'Frost Seer', ['A120', 'A131'])], kit),
           'hero_role_overlap')
    expect('alternate forms of one hero',
           run([hero('H100', 'Ash Mage', ['A100', 'A101'], uupt='H101'),
                hero('H101', 'Ember Form', ['A100', 'A101'])], kit), 'hero_role_overlap')

    def ultimates(text1, text2, area2=300.0):
        abilities = [
            spell('ANcl', 'A200', text1, arlv={1: 6}, aare={1: 300.0}),
            spell('ANcl', 'A201', text2, arlv={1: 6}, aare={1: area2}),
        ]
        return run([hero('H100', 'Ash Mage', ['A200']), hero('H101', 'Frost Seer', ['A201'], attr='STR')], abilities)

    expect('overlapping area ultimates',
           ultimates('Deals damage in an area and slows enemies.', 'Damages enemies and slows them.'),
           'ultimate_overlap', 'WARN')
    expect('distinct ultimates',
           ultimates('Deals damage in an area and slows enemies.', 'Summons guardians and heals allies.'),
           'ultimate_overlap')
    expect('single-target ultimate differs from area ultimate',
           ultimates('Deals damage in an area and slows enemies.', 'Damages an enemy and slows it.', area2=0.0),
           'ultimate_overlap')
    basic = [
        spell('ANcl', 'A200', 'Deals damage in an area and slows enemies.', arlv={1: 1}, aare={1: 300.0}),
        spell('ANcl', 'A201', 'Damages enemies and slows them.', arlv={1: 1}, aare={1: 300.0}),
    ]
    expect('basic abilities are not compared as ultimates',
           run([hero('H100', 'Ash Mage', ['A200']), hero('H101', 'Frost Seer', ['A201'], attr='STR')], basic),
           'ultimate_overlap')

    def effects(abilities):
        units = []
        for i in range(8):
            units.append(('hfoo', 'h1%02d' % i, {
                'unam': 'Unit %d' % i, 'urac': 'human', 'umdl': imp + 'Unit%d.mdx' % i,
                'uabi': ','.join(a[1] for a in abilities) if i == 0 else ''}))
        return run(units, abilities)

    slows = [spell('ANcl', 'A3%02d' % i, 'Slows an enemy.') for i in range(5)]
    expect('five slowing abilities in a race', effects(slows), 'effect_redundancy', 'WARN')
    expect('four slowing abilities in a race', effects(slows[:4]), 'effect_redundancy')
    expect('internal slow does not count',
           effects(slows[:4] + [spell('ANcl', 'A304', 'Internal: slows an enemy.')]), 'effect_redundancy')
    expect('repeated stock base in a race',
           effects([spell('Ahea', 'A300', 'Restores an ally.'), spell('Ahea', 'A301', 'Restores another ally.')]),
           'effect_redundancy', 'WARN')
    expect('one shared ability on many units', effects([spell('Ahea', 'A300', 'Restores an ally.')]),
           'effect_redundancy')
    expect('distinct channel effects',
           effects([spell('ANcl', 'A300', 'Summons a guardian.'), spell('ANcl', 'A301', 'Stuns an enemy.')]),
           'effect_redundancy')

    # Inherited stock values, when the stock data is installed.
    actual = C.Stock()
    if actual.root:
        global STOCK
        saved = STOCK
        STOCK = actual
        try:
            inherited = [
                ('Hamg', 'H100', {'unam': 'Ash Mage', 'uhab': 'AHbz,AHab', 'ureq': ''}),
                ('Hamg', 'H101', {'unam': 'Frost Seer', 'uhab': 'AHbz,AHab', 'ureq': ''}),
            ]
            expect('inherited stock attributes show hero overlap', run(inherited), 'hero_role_overlap', 'WARN')
            inherited_distinct = [
                ('Hamg', 'H100', {'unam': 'Ash Mage', 'uhab': 'A110,A111', 'ureq': ''}),
                ('Ulic', 'H101', {'unam': 'Frost Seer', 'uhab': 'A120,A121', 'ureq': ''}),
            ]
            expect('inherited attack types show channel overlap', run(inherited_distinct, kit), 'hero_role_overlap', 'WARN')
            inherited_distinct[1] = ('Hmkg', 'H101', {'unam': 'Frost Seer', 'uhab': 'A120,A121', 'upra': 'INT', 'ureq': ''})
            expect('inherited different attack types', run(inherited_distinct, kit), 'hero_role_overlap')
            storm = [
                ('Hamg', 'H100', {'unam': 'Ash Mage', 'uhab': 'A200', 'ureq': ''}),
                ('Ulic', 'H101', {'unam': 'Frost Seer', 'uhab': 'A201', 'ureq': ''}),
            ]
            stock_ults = [aid for aid, row in sorted(actual.get('units/abilitydata.slk').items())
                          if str(row.get('reqlevel', '')) == '6' and row.get('code') != 'ANcl'][:2]
            assert len(stock_ults) == 2
            ult = [spell(base, aid, 'Deals damage and slows enemies.', aare={1: 300.0})
                   for base, aid in zip(stock_ults, ('A200', 'A201'))]
            expect('inherited ultimate levels', run(storm, ult), 'ultimate_overlap', 'WARN')
            units = [('hfoo', 'h1%02d' % i, {'unam': 'Unit %d' % i, 'urac': 'human', 'uabi': ''}) for i in range(8)]
            expect('inherited stock models across a race', run(units), 'stock_tint_look', 'WARN')
        finally:
            STOCK = saved

    print('RESULT selftest_race_content: PASS (%d cases)' % COUNT)


if __name__ == '__main__':
    main()
