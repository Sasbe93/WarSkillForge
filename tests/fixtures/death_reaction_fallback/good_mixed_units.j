globals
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
function OnDeath takes nothing returns nothing
    local unit u = GetDyingUnit()
    if u == gCompanion then
    call CreateItem('gold', 0.0, 0.0)
    endif
    if u == gHall then
    call QuestSetFailed(gQuest, true)
    if IsUnitAliveBJ(gCompanion) then
    call Say(gCompanion, "Companion", "The hall has fallen.", null, 3.0)
    endif
    endif
    if GetUnitTypeId(u) == 'LTg1' then
    call DisplayTimedTextToPlayer(Player(0), 0.0, 0.0, 5.0, "The town hall has fallen.")
    call Say(gHero, "Hero", "The gate is open.", null, 3.0)
    endif
    if u == gHero then
    call QuestSetFailed(gQuest, true)
    endif
    if IsUnitType(u, UNIT_TYPE_HERO) and GetOwningPlayer(u) == Player(1) then
    call DisplayTextToPlayer(Player(0), 0.0, 0.0, "Enemy hero defeated.")
    endif
    set u = null
endfunction
function main takes nothing returns nothing
    local trigger t
    call CreateAll()
    set t = CreateTrigger()
    call TriggerRegisterAnyUnitEventBJ(t, EVENT_PLAYER_UNIT_DEATH)
    call TriggerAddAction(t, function OnDeath)
    set t = null
endfunction
function config takes nothing returns nothing
endfunction
