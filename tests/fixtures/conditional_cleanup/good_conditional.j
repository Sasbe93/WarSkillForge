globals
    unit gHero = null
    unit gDying = null
    effect gFx = null
    timer gShared = null
    boolean gNeeded = false
endglobals
function EffectEnd takes nothing returns nothing
    call DestroyEffect(gFx)
    call DestroyTimer(GetExpiredTimer())
    set gFx = null
endfunction
function StartEffectEnd takes nothing returns nothing
    if gShared == null then
        set gShared = CreateTimer()
    endif
    call TimerStart(gShared, 4.0, false, function EffectEnd)
endfunction
function OnAbility takes nothing returns nothing
    if GetSpellAbilityId() == 'AHtb' then
        call StartEffectEnd()
    endif
endfunction
function CancelEffectEnd takes nothing returns nothing
    call DestroyTimer(gShared)
endfunction
function PeriodicCleanup takes nothing returns nothing
    call RemoveUnit(gDying)
endfunction
function UnconditionalCleanup takes nothing returns nothing
    call DestroyEffect(gFx)
endfunction
function DelayedWave takes nothing returns nothing
    call CreateUnit(Player(1), 'hfoo', 0.0, 0.0, 0.0)
endfunction
function MixedCleanup takes nothing returns nothing
    call RemoveUnit(gDying)
endfunction
function main takes nothing returns nothing
    local trigger tr = CreateTrigger()
    set gHero = CreateUnit(Player(0), 'Hpal', 0.0, 0.0, 0.0)
    call TriggerRegisterPlayerUnitEvent(tr, Player(0), EVENT_PLAYER_UNIT_SPELL_EFFECT, null)
    call TriggerAddAction(tr, function OnAbility)
    call TimerStart(CreateTimer(), 5.0, false, function UnconditionalCleanup)
    call TimerStart(CreateTimer(), 5.0, false, function MixedCleanup)
    if gNeeded then
        call TimerStart(CreateTimer(), 5.0, false, function MixedCleanup)
        call TimerStart(CreateTimer(), 5.0, false, function DelayedWave)
        call TimerStart(CreateTimer(), 1.0, true, function PeriodicCleanup)
    endif
    set tr = null
endfunction
function config takes nothing returns nothing
endfunction
