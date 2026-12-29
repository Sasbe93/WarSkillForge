#!/usr/bin/env python3
"""Selftest (#125): death reactions need an observable fallback when their speakers are dead or unavailable.
Good and bad fixtures, mixed units in one handler, dedicated triggers, and the generated trigger-test harness.
Run from the repository root: python3 tools/wc3/selftest_death_reaction_fallback.py
"""
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
sys.path[:0] = [HERE, os.path.join(HERE, 'mission_testmap')]
import check_death_reaction_fallback as C  # noqa: E402
import gen_trigger_test as G  # noqa: E402

HEAD = """globals
    unit gHall = null
    unit gTower = null
    unit gGate = null
    unit gHero = null
    unit gCompanion = null
    unit gVault = null
    quest gQuest = null
    trigger gDeath = null
    trigger gDedicated = null
    trigger gDelayed = null
    boolean gDone = false
endglobals
function Say takes unit u, string name, string text, sound snd, real dur returns nothing
    if u != null and IsUnitAliveBJ(u) then
        call TransmissionFromUnitWithNameBJ(GetPlayersAll(), u, name, snd, text, bj_TIMETYPE_SET, dur, false)
    endif
endfunction
function Delayed takes nothing returns nothing
    call Say(gCompanion, "Companion", "The hall has fallen.", null, 3.0)
endfunction
function CreateAll takes nothing returns nothing
    set gHall = CreateUnit(Player(0), 'htow', 0.0, 0.0, 0.0)
    set gTower = CreateUnit(Player(0), 'hwtw', 100.0, 0.0, 0.0)
    set gGate = CreateUnit(Player(1), 'LTg1', 200.0, 0.0, 0.0)
    set gHero = CreateUnit(Player(0), 'Hpal', 300.0, 0.0, 0.0)
    set gCompanion = CreateUnit(Player(0), 'hfoo', 400.0, 0.0, 0.0)
    set gVault = CreateUnit(Player(1), 'hcas', 500.0, 0.0, 0.0)
endfunction
"""

TEXT = 'call DisplayTimedTextToPlayer(Player(0), 0.0, 0.0, 5.0, "The town hall has fallen.")'


def script(body, tail='', dedicated=None):
    s = HEAD + "function OnDeath takes nothing returns nothing\n    local unit u = GetDyingUnit()\n"
    s += ''.join('    ' + l + '\n' for l in body.strip('\n').splitlines())
    s += "    set u = null\nendfunction\n"
    if dedicated is not None:
        s += dedicated
    s += """function main takes nothing returns nothing
    local trigger t
    call CreateAll()
    set t = CreateTrigger()
    call TriggerRegisterAnyUnitEventBJ(t, EVENT_PLAYER_UNIT_DEATH)
    call TriggerAddAction(t, function OnDeath)
"""
    if dedicated is not None:
        s += """    set t = CreateTrigger()
    call TriggerRegisterUnitEvent(t, gVault, EVENT_UNIT_DEATH)
    call TriggerAddAction(t, function OnVaultDeath)
"""
    s += """    set t = null
endfunction
function config takes nothing returns nothing
endfunction
"""
    return s + tail


def hall(inner):
    return "if u == gHall and not gDone then\nset gDone = true\n" + inner + "\nendif"


LINE = 'call Say(gCompanion, "Companion", "The hall has fallen.", null, 3.0)'
GUARDED = "if IsUnitAliveBJ(gCompanion) then\n" + LINE + "\nendif"

GOOD = {
    'text fallback': script(hall(GUARDED[:-5] + "else\n" + TEXT + "\nendif")),
    'quest change before dialogue': script(hall('call QuestSetCompleted(gQuest, true)\n' + GUARDED)),
    'ping fallback': script(hall(GUARDED + "\nif not IsUnitAliveBJ(gCompanion) then\ncall PingMinimap(0.0, 0.0, 5.0)\nendif")),
    'narrator fallback': script(hall(
        GUARDED[:-5] + "else\ncall TransmissionFromUnitTypeWithNameBJ(GetPlayersAll(), Player(0), 'hfoo', "
        "\"Narrator\", Location(0.0, 0.0), null, \"The town hall has fallen.\", bj_TIMETYPE_SET, 3.0, false)\nendif")),
    'second speaker then text': script(hall(
        "if IsUnitAliveBJ(gCompanion) then\n" + LINE +
        "\nelseif IsUnitAliveBJ(gHero) then\ncall Say(gHero, \"Hero\", \"We lost the hall.\", null, 3.0)\nelse\n"
        + TEXT + "\nendif")),
    'minor deaths without dialogue': script("if u == gHall then\ncall CreateItem('gold', 0.0, 0.0)\nendif"),
    'dialogue outside death handler': script(
        "call CreateItem('gold', 0.0, 0.0)",
        tail="function Intro takes nothing returns nothing\n" + GUARDED + "\nendfunction\n"),
    'mixed units: shared speaker, separate reactions': script(
        "if u == gCompanion then\ncall CreateItem('gold', 0.0, 0.0)\nendif\n"
        "if u == gHall then\ncall QuestSetFailed(gQuest, true)\n" + GUARDED + "\nendif\n"
        "if GetUnitTypeId(u) == 'LTg1' then\n" + TEXT + "\n"
        "call Say(gHero, \"Hero\", \"The gate is open.\", null, 3.0)\nendif\n"
        "if u == gHero then\ncall QuestSetFailed(gQuest, true)\nendif\n"
        "if IsUnitType(u, UNIT_TYPE_HERO) and GetOwningPlayer(u) == Player(1) then\n"
        "call DisplayTextToPlayer(Player(0), 0.0, 0.0, \"Enemy hero defeated.\")\nendif"),
    'dedicated triggers: different event units': script(
        "if u == gTower then\ncall DisplayTextToPlayer(Player(0), 0.0, 0.0, \"Tower lost.\")\nendif",
        dedicated="function OnVaultDeath takes nothing returns nothing\n"
                  "call QuestSetCompleted(gQuest, true)\n" + LINE + "\nendfunction\n"),
}

BAD = {
    'only speaker dead': (script(hall(GUARDED)), {'gHall'}),
    'wrapper skips dead speaker': (script(hall(LINE)), {'gHall'}),
    'dying unit speaks': (script(hall('if IsUnitAliveBJ(gHall) then\ncall Say(gHall, "Hall", "Lost.", null, 3.0)\nendif')), {'gHall'}),
    'early return when speaker is dead': (script(hall(
        "if not IsUnitAliveBJ(gCompanion) then\nreturn\nendif\n" + LINE)), {'gHall'}),
    'two speakers, no final fallback': (script(hall(
        "if IsUnitAliveBJ(gCompanion) then\n" + LINE +
        "\nelseif IsUnitAliveBJ(gHero) then\ncall Say(gHero, \"Hero\", \"We lost the hall.\", null, 3.0)\nendif")), {'gHall'}),
    'fallback only in another speaker branch': (script(hall(
        "if IsUnitAliveBJ(gCompanion) then\n" + LINE + "\n" + TEXT + "\nendif")), {'gHall'}),
    'delayed timer reaction': (script(hall("call TimerStart(CreateTimer(), 1.0, false, function Delayed)")), {'gHall'}),
    'empty text is no fallback': (script(hall(
        GUARDED + "\ncall DisplayTextToPlayer(Player(0), 0.0, 0.0, \"\")")), {'gHall'}),
    'type-based death': (script(
        "if GetUnitTypeId(u) == 'htow' then\n" + GUARDED + "\nendif"), {'htow'}),
    'mixed units: flag only the affected unit': (script(
        "if u == gCompanion then\ncall CreateItem('gold', 0.0, 0.0)\nendif\n"
        "if u == gTower then\ncall QuestSetFailed(gQuest, true)\n" + GUARDED + "\nendif\n"
        "if u == gHall then\n" + GUARDED + "\nendif\n"
        "if GetUnitTypeId(u) == 'LTg1' then\ncall DisplayTextToPlayer(Player(0), 0.0, 0.0, \"Gate destroyed.\")\nendif"),
        {'gHall'}),
    'dedicated trigger': (script(
        "if u == gHall then\ncall CreateItem('gold', 0.0, 0.0)\nendif",
        dedicated="function OnVaultDeath takes nothing returns nothing\n" + GUARDED + "\nendfunction\n"),
        {'gVault'}),
    'category reaction': (script(
        "if u == gTower then\ncall CreateItem('gold', 0.0, 0.0)\nendif\n"
        "if IsUnitType(u, UNIT_TYPE_HERO) then\n" + GUARDED + "\nendif"),
        {'gHero'}),
}

TESTS = 0
FAILS = []


def run(name, fn):
    global TESTS
    TESTS += 1
    try:
        fn()
    except Exception as e:
        FAILS.append(name)
        print('FAIL %s: %s' % (name, e))


def failed(j):
    return {r['target'] for r in C.analyse(j) if r['status'] in ('fail', 'error')}


def good(name, j):
    got = failed(j)
    assert not got, '%s: unexpected failures %r; %r' % (name, got, C.analyse(j))


def bad(name, j, want):
    got = failed(j)
    if name == 'category reaction':
        assert 'gHero' in got or any('UNIT_TYPE_HERO' in x for x in got), got
        assert got <= {'gHero'} | {x for x in got if 'UNIT_TYPE_HERO' in x}, got
        return
    assert got == want, '%s: expected %r, got %r; %r' % (name, want, got, C.analyse(j))


def cli():
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, 'war3map.j')
        cmd = [sys.executable, os.path.join(HERE, 'check_death_reaction_fallback.py'), p]
        with open(p, 'w') as f:
            f.write(BAD['only speaker dead'][0])
        r = subprocess.run(cmd, capture_output=True, text=True)
        assert r.returncode == 1 and 'FAIL' in r.stdout, r.stdout + r.stderr
        with open(p, 'w') as f:
            f.write(BAD['only speaker dead'][0] + '// DEATH_REACTION_OK gHall\n')
        r = subprocess.run(cmd, capture_output=True, text=True)
        assert r.returncode == 1, 'marker without a reason must not exempt: ' + r.stdout
        with open(p, 'w') as f:
            f.write(BAD['only speaker dead'][0] + '// DEATH_REACTION_OK gHall :: the loss is shown by a separate cinematic trigger\n')
        r = subprocess.run(cmd, capture_output=True, text=True)
        assert r.returncode == 0 and 'WARN' in r.stdout, r.stdout + r.stderr
        with open(p, 'w') as f:
            f.write(GOOD['text fallback'])
        r = subprocess.run(cmd, capture_output=True, text=True)
        assert r.returncode == 0, r.stdout + r.stderr


def regression_files():
    # Exercise the checked-in regression fixtures through the blocking command (#125).
    cmd = [sys.executable, os.path.join(HERE, 'check_death_reaction_fallback.py')]
    cases = (
        ('bad_no_fallback.j', 1),
        ('good_text_fallback.j', 0),
        ('good_mixed_units.j', 0),
    )
    for name, expected in cases:
        p = os.path.join(ROOT, 'tests', 'fixtures', 'death_reaction_fallback', name)
        r = subprocess.run(cmd + [p], capture_output=True, text=True)
        assert r.returncode == expected, (name, expected, r.returncode, r.stdout, r.stderr)
        if expected:
            assert 'death of gHall has no observable reaction' in r.stdout, r.stdout
        else:
            assert '(0 FAIL,' in r.stdout, r.stdout


def build(j):
    a = G.analyse(j)
    out = G.build_script(j, a, 'main', 't', 'logs', 1.0)[0]
    return '\n'.join(out) if isinstance(out, list) else out


def mechanic(s):
    import re
    m = re.search(r'^function TT_KillMechanicUnits takes.*?^endfunction', s, re.M | re.S)
    assert m, 'mechanic death test missing'
    return m.group(0)


def harness():
    body = (
        "if u == gCompanion then\ncall CreateItem('gold', 0.0, 0.0)\ncall DisplayTextToPlayer(Player(0), 0.0, 0.0, \"Companion lost.\")\nendif\n"
        "if u == gHall then\n" + GUARDED + "\nendif\n"
        "if u == gTower then\ncall PingMinimap(0.0, 0.0, 3.0)\nendif")
    gen = build(script(body))
    m = mechanic(gen)
    assert m.index('call KillUnit(gHall)') < m.index('call KillUnit(gCompanion)'), m
    assert 'if not TT_UnitAlive(gCompanion) then' in m, m
    assert 'speaker unavailable:' in m and 'missing fallback' in m, m
    assert 'call TT_Res(3,' in m, m
    assert 'call TT_PingMinimap(' in gen, 'ping fallback is not observed by the harness'

    # Cycle: both units speak for each other; neither is restored, and both runs assert the fallback.
    cm = mechanic(build(script(
        "if u == gTower then\ncall Say(gCompanion, \"Companion\", \"Tower lost.\", null, 3.0)\nendif\n"
        "if u == gCompanion then\n" + TEXT + "\ncall Say(gTower, \"Tower\", \"Companion lost.\", null, 3.0)\nendif")))
    assert 'call KillUnit(gTower)' in cm and 'call KillUnit(gCompanion)' in cm, cm
    assert cm.count('missing fallback') == 2, cm

    pj = os.path.join(ROOT, 'external', 'pjass', 'pjass')
    jd = os.path.join(ROOT, 'external', 'jass')
    if not ((os.path.exists(pj) or shutil.which('pjass')) and os.path.exists(os.path.join(jd, 'common.j'))):
        print('SKIP pjass: compiler or JASS headers not installed')
        return
    extra = script(body + "\ncall PingMinimapForForce(GetPlayersAll(), 0.0, 0.0, 3.0)\n"
                   "call QuestSetDescription(gQuest, \"Lost\")")
    for j in (gen, build(extra)):
        ok, out = G.pjass(j)
        assert ok, '\n'.join(out.splitlines()[:20])


def main():
    for name, j in GOOD.items():
        run('good: ' + name, lambda name=name, j=j: good(name, j))
    for name, (j, want) in BAD.items():
        run('bad: ' + name, lambda name=name, j=j, want=want: bad(name, j, want))
    run('command line and exemptions', cli)
    run('checked-in regression fixtures', regression_files)
    run('trigger test orders speakers and asserts fallback', harness)
    print('RESULT selftest_death_reaction_fallback: %s (%d tests, %d FAIL)' % (
        'FAIL' if FAILS else 'OK', TESTS, len(FAILS)))
    return 1 if FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
