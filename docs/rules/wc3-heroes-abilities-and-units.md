# Warcraft III: heroes, abilities, units, races and icons

Rules learned from the owner's play-tests and reviews of earlier maps. Follow them unless the design note names an exception with a reason.

Each rule has a stable ID, the rule, **why** it exists (the concrete failure in an earlier map that caused it), how to
**verify** it, and its **enforcement**: `automated` (a check fails the map), `partial` (a check covers part, the rest is
your judgement) or `manual` (no tool can judge it; answer it in the design note and self-review). The rule-to-check
table is `docs/rules/traceability.md`; `python3 tools/check_rule_traceability.py` keeps both in sync.

### WC3-CLASSIC-HERO-KIT: Classic hero kit: three basics and an ultimate

- **Rule:** A classic hero has three basic abilities (learnable from level 1, three levels each) and one ultimate (one level, from level 6); at most one passive or aura among the basics. Never lock a basic ability that the level cap already allows.
- **Why:** A chapter hid a level-1 basic ability because a table listed it as new two chapters later.
- **Verify:** Checks: `check_hero_kit`. Hero kit check.
- **Enforcement:** automated

### WC3-HERO-LEVEL-CAP: Each mission caps hero levels

- **Rule:** Every mission sets a hero level cap fitting its campaign position (first mission about 3) and slower levelling; do not announce the cap.
- **Why:** A first mission reached level 4+.
- **Verify:** Checks: `check_hero_level`. Hero level check.
- **Enforcement:** automated

### WC3-NOVEL-ABILITIES: New abilities are really new

- **Rule:** When new abilities are asked for, never deliver a stock ability with a new name, icon or numbers. Each needs a novel mechanic and general combat value; mission-only abilities only as declared exceptions. Ultimates are powerful and novel. Detection alone is never a hero skill. In a custom race, a custom ability based on a stock spell needs a mechanical twist that fits the race theme; record that twist in the ability review.
- **Why:** A "new" ultimate was a renamed Blizzard; "Bellow" was Taunt.
- **Verify:** Checks: `check_ability_novelty`. Ability novelty check.
- **Enforcement:** automated

### WC3-ABILITY-BALANCE: Abilities are benchmarked and have synergy

- **Rule:** Benchmark each custom ability against comparable stock abilities (mana, damage, duration, range, cooldown, targets) and give it a clear strength. Hero kits need natural complementarity, not scripted bonus interactions. Compare every level with the stock equivalent available at a comparable tier, and correct or justify abilities that are clearly stronger or weaker, including the combined effect of costs, area and secondary effects.
- **Why:** A 70-mana strike for 60 damage and a 1 s stun was far too weak.
- **Verify:** Checks: `check_ability_balance`. Ability balance check.
- **Enforcement:** automated

### WC3-ABILITY-VISUALS: Ability visuals match the description

- **Rule:** Custom abilities have fitting cast animations, missiles and effects (an owl strike shows an owl missile; arrow volleys use arrow missiles); strip channel visuals from channel-based abilities.
- **Why:** An owl strike played a generic channel animation.
- **Visual reference & buff presentation (#118, #119):** Before using any effect or animation, research its actual in-game appearance from a concrete stock reference (never guess from file/model names) and record `ref=<stock ability / visual source>` plus observed cast/travel/impact/state/end phases in the `VISUAL` spec line. Every custom ability that applies a buff/debuff (`abuf`) must give its custom buff (`war3map.w3h`) a visible icon (`fart`), readable persistent target art (`ftat`), and correct polarity; unit tests and static checks must verify presentation, never claiming full success from internal damage numbers alone.
- **Verify:** Checks: `check_ability_visuals`, `check_ability_visual_spec`. Ability visual checks.
- **Enforcement:** automated

### WC3-ABILITY-TARGETS-EXIST: Ability targets exist in the mission

- **Rule:** Abilities have targets that exist in the mission (no hero-only spells without enemy heroes). Scripted abilities that move or interrupt a unit re-issue its order, marching units get an idle watchdog, and abilities never target invisible or burrowed units.
- **Why:** A hero killed a burrowed unit with a lance, lost his order and stood still forever.
- **Verify:** Checks: `check_ability_purpose_fit`. Ability purpose fit and trapped unit checks; manual for watchdogs.
- **Enforcement:** partial

### WC3-BUFFS-VISIBLE: Effects show as dispellable buffs

- **Rule:** Every buff or debuff shows on the status bar (positive/negative correctly) and is removable by dispels as appropriate.
- **Why:** Hidden scripted effects could not be seen or dispelled.
- **Verify:** Manual / race test harness.
- **Enforcement:** manual

### WC3-BUFF-DISPLAY: Hide internal buffs and complete every visible buff

- **Rule:** Internal helper or marker buffs, such as timers and state flags, are hidden from the unit's status bar: use a buff without an icon or tooltip, or otherwise hide it, and verify in game that it does not appear. This applies only to internal markers; gameplay buffs and debuffs that matter to the player remain visible under WC3-BUFFS-VISIBLE. Every visible buff or debuff needs a name, a tooltip (Bufftip ftip and Buffubertip fube) and an icon (Buffart fart); clear overridden fields when hiding a buff. A visible buff in the status bar without a name or tooltip (Bufftip ftip and Buffubertip fube) shows as an unnamed icon; this is a blocking fault: fix it before delivery.
- **Why:** A visible internal buff without a name or tooltip appears in the unit's status bar as an unnamed icon.
- **Verify:** Manual review of the buff objects in the final map and of the unit's status bar in game.
- **Enforcement:** manual

### WC3-FOOD-DISPLAY-CAP: Custom food displays cap food at the food maximum

- **Rule:** A custom food or resource display shows the same values as the stock UI for every player it lists, including allies and computer players. The shown food maximum is the smaller of the food provided and the food maximum: IMinBJ(GetPlayerState(p, PLAYER_STATE_RESOURCE_FOOD_CAP), GetPlayerState(p, PLAYER_STATE_FOOD_CAP_CEILING)). Never sum the food provided by units and buildings and show that uncapped sum as the maximum.
- **Why:** Units and buildings can provide more food than the food maximum, so an uncapped custom display shows a different maximum from the stock UI.
- **Verify:** Manual review of every custom display, including multiboards, leaderboards, frames and text; in-game tests compare the displayed value with the stock UI below and above the food maximum.
- **Enforcement:** manual

### WC3-MORPH-TARGET-MODEL: Morph and upgrade targets have a valid visible model

- **Rule:** Every target of a custom morph ability (alternate form Emeu), building or unit upgrade (Upgrade uupt), or scripted replacement such as ReplaceUnitBJ must be an existing unit type with a valid, visible model. Verify the effective model file (umdl), including inherited values: a stock model must exist, and an imported model must be packed and registered in war3map.imp with its textures. The resulting unit must not remain hidden, and its scale and opacity must make it visible, unless it is intentionally invisible and documented. The in-game unit test performs every morph and upgrade through the actual ability or upgrade, waits until it finishes, and asserts that the resulting unit exists, has the expected unit type, is visible, and that the target's effective model is a valid model; it logs PASS or FAIL. Also look at the result in game, because a script cannot prove that the model renders. Creating the target directly does not test the morph or upgrade path.
- **Why:** A replacement or morph can complete while the resulting unit or building is invisible or has a missing model.
- **Verify:** Manual review of every morph, upgrade and scripted replacement in the final map, plus the in-game unit test.
- **Enforcement:** manual

### WC3-MORPH-KEEPS-UNLOCKS: Building morphs and upgrades keep previous unlocks

- **Rule:** **Blocking, manual:** When a building changes into a different building through an upgrade (Upgrades To uupt), a morph ability such as an alternate form, or a scripted replacement such as ReplaceUnitBJ, the new form keeps satisfying every requirement the old form satisfied: unit and hero training, research, construction, abilities and items, through every stage of the chain. Use the unit field Techtree - Dependency Equivalents (udep, data field DependencyOr) and the shared equivalents in Gameplay Constants (TWN1 to TWN9, TALT), as described in [modifying units](../wc3-modifying-units.md#unlocks-after-building-morphs-and-upgrades-wc3-morph-keeps-unlocks). The new form also keeps offering the old building's production (Trains utra) and research (Researches ures), unless a documented design moves them to another available building. Scripts that check the old building type must also recognise the new form. Any deliberate exception is documented with a reason. The in-game unit test performs every actual morph, upgrade or replacement on the player's only building of the old type, waits for completion, and asserts in a later phase that every previous production, research and tech unlock still works; it logs PASS or FAIL. Repeat for every stage of the chain.
- **Why:** A building that changed into another form stopped unlocking the units, research or buildings that required its previous form.
- **Verify:** Manual review of the final map's effective requirement and equivalent data for every building morph, upgrade and scripted replacement, plus the in-game unit test. A failure blocks delivery.
- **Enforcement:** manual

### WC3-ICONS-CORRECT: Icons exist and use the right variant

- **Rule:** Every icon path exists in all states (BTN, DISBTN, PASBTN, ATC, DISATC); passives use PASBTN; the gold-cornered autocast frame only for autocast abilities; learn icons match the ability icon. Icons fit their ability.
- **Why:** Green missing-texture squares in the command card.
- **Verify:** Checks: `check_icons`, `check_learn_icons`. Icon checks.
- **Enforcement:** automated

### WC3-CUSTOM-RACE-ICONS: Every custom race unit, hero and building has its own icon

- **Rule:** Every custom unit, hero and building of a custom race gets an individually generated icon whose subject and silhouette stay similar to its stock base model, adapted to the race's materials, colours and motifs. It needs a BTN icon and a matching disabled DISBTN twin with the anatomy in docs/wc3-icon-anatomy.md. Review the whole race on large, 64 px and 40 px montages. A stock icon is allowed only for an individual entry with a documented exception and a specific reason.
- **Why:** A custom race gave custom icons only to one hero, its abilities and its upgrades, while normal units, other heroes and buildings kept the icons of their stock base models; the race looked unfinished and inconsistent (issue #131).
- **Verify:** Checks: `check_custom_race_icons`. The audit lists the effective uico of every race entry in the map. Visual similarity and race fit are judged on the montages. Every custom race needs its race_*.json beside the map or passed with --race. Without it, the check reports WARN because it could not check the race, and FAIL when custom_race*.md documentation beside the map declares a custom race; it never reports PASS.
- **Enforcement:** automated

### WC3-BUTTONS-AND-HOTKEYS: Own command-card slot and hotkey

- **Rule:** Every ability and building has its own slot and unique hotkey (English client); autocast toggles keep their slot; the hotkey is not repeated in the tooltip; research goes in the second row of production buildings.
- **Why:** An autocast ability jumped slots when toggled.
- **Verify:** Checks: `check_button_layout`, `check_toggle_buttonpos`. Button layout and toggle checks.
- **Enforcement:** automated

### WC3-TOOLTIPS-BLIZZARD-STYLE: Concise Blizzard-style tooltips

- **Rule:** Tooltips are concise, never state the obvious, and describe only in-world gameplay effects in stock WC3 style:
  - No meta notes ("unlocked in a later chapter"), no UI-presentation narration ("shows a negative Slow debuff", buff/debuff icon display, selection circles), and no provenance/production words ("imported", "custom model", "stock model", "own-made", "placeholder", "AI-generated" — provenance belongs in credits/provenance files).
  - Multi-level weapon/armor upgrade tooltips follow stock WC3 style: name the affected unit types, say "Increases ..." at level 1 and "Further increases ..." at later levels, and omit exact per-level damage/armor increments unless a special nonstandard value requires it.
  - Custom research has its own name, text and requirements.
- **Why:** Leftover base-upgrade text appeared on custom research.
- **Verify:** Checks: `check_unit_tooltips`, `check_tooltip_mission_terms`, `check_ability_tooltip_truth`. Tooltip checks.
- **Enforcement:** automated

### WC3-AUTOCAST-ON: Autocast is on where the role allows

- **Rule:** Units with autocast spells start with autocast enabled when their main role allows.
- **Why:** Healers started with autocast off.
- **Verify:** Checks: `check_autocast`. Autocast check.
- **Enforcement:** automated

### WC3-UNIQUE-MODELS: Unrelated units never share a model

- **Rule:** Two unrelated units never share a model unless attachments make them look very different; custom units and buildings have their own icon and model; a bird unit shows the bird on the map.
- **Why:** Two different units used the same model; a "crow" looked like a flying druid.
- **Verify:** Checks: `check_unique_models`. Unique model check; for a race package also run tools/wc3/check_unique_visuals.py on the pack (the mission gate does not).
- **Enforcement:** automated

### WC3-MODEL-QUALITY-AND-SCALE: Imported models: rated, credited, scaled

- **Rule:** Imported models come from Hive Workshop with a 4-5 star rating and several votes, credited with URL; compare size with role and other units; check projectile origin and selection circle. Proactively use imports where they improve quality. Every imported/custom model must pass an in-game-scale visual readability gate before delivery: inspect a screenshot or faithful in-game-scale render, compare silhouette/accessories/scale against the intended role and setting, and record a plain-language verdict that a player will read it as the intended unit or building.
- **Why:** An imported model was far too big, with projectiles launching from its feet.
- **Verify:** Checks: `check_model_scale`. Model scale check; provenance credits.
- **Enforcement:** partial

### WC3-RESTORE-ALL-SIZE-FIELDS: Restore every size field together

- **Rule:** When a unit or building is restored to stock or "normal" size, restore every size-related field together and verify each effective value in the final map against the stock values of its base unit: the model scale (usca), the pathing map (upat), the collision size (ucol) and the selection scale (ussc). Also remove leftover script changes such as SetUnitScale and check the scale of placed instances. Restoring only the model scale can leave a custom larger pathing map in place. In-game unit tests asserting a size change must check the pathing map and the resulting placement size as well, not only the model scale. Use a manual in-game placement test for values that the test script cannot read.
- **Why:** A building whose model scale was restored kept its custom larger footprint.
- **Verify:** Manual review: compare every size field of each restored unit or building in the final map with the stock data, and inspect the in-game tests.
- **Enforcement:** manual

### WC3-VOICE-SETS-AND-GLOW: Sound sets, hero glow, death animations

- **Rule:** Every playable unit has a fitting sound set (gender and personality), custom heroes without glow get a glow attachment, and custom units have a death animation (or a fallback effect plus corpse).
- **Why:** Silent units; a female hero with a male voice; units that vanished on death.
- **Verify:** Checks: `check_unit_voice`, `check_hero_glow`, `check_death_anims`. Voice, glow and death checks.
- **Enforcement:** automated

### WC3-ATTACK-TYPE-AND-SPEED: Attack type and speed fit the model

- **Rule:** Set attack type explicitly (a magic bolt is Magic, not Pierce); foot units walk at foot speed (about 270-300). Custom `ua1g`/`ua2g` overrides must preserve stock `debris` and `structure` targetability unless a documented `ATTACK_TARGETS_OK` exception applies.
- **Why:** A lich on foot ran as fast as a mounted hero.
- **Verify:** Checks: `check_attack_type`. Attack type check.
- **Enforcement:** automated

### WC3-WORKER-FUNCTION: Custom workers really work

- **Rule:** Custom workers deliver gold and lumber to the custom hall and show gather and repair animations; prove it in a unit test.
- **Why:** A custom worker gathered but never returned resources.
- **Verify:** Checks: `check_worker_return`, `check_worker_anims`. Worker return and animation checks.
- **Enforcement:** automated

### WC3-ALTAR-ONLY-REVIVES: Altar does not train extra heroes

- **Rule:** When the player has the campaign heroes, disable hero training (the altar only revives) unless a new hero is designed; a dead hero appears once in the revive list.
- **Why:** An altar offered stock heroes beside the campaign heroes.
- **Verify:** Checks: `check_hero_training`, `check_hero_revive`. Hero training and revive checks.
- **Enforcement:** automated

### WC3-NEW-UNIT-ROLES: New units have distinct roles

- **Rule:** New units have a distinct role and abilities the race lacks; never near-copies of stock units; a new unit replaces a stock role only if the stock unit is gone; new units for a race extend its own tech tree. Casters have three spells.
- **Why:** Footman and Rifleman look-alikes were added as "new units".
- **Verify:** Run tools/wc3/check_custom_race_design.py on the race design JSON (the mission gate cannot see it); the rest is judgement.
- **Enforcement:** manual

### WC3-CUSTOM-RACE-PACKAGE: Custom races: full tech tree first

- **Rule:** A custom race (only when the user wants an own people) delivers the full tech tree first (built with Tech-Tree-Maker as a PDF): about 12 non-hero units, three distinct casters, no flying transports, a deliberate regeneration model, one declared blight/ground rule (`blight_rule`), reusable as a package, tested on the race test harness. Before delivery, complete a **Full Race Audit Table** comparing every custom unit, building, and hero against its stock base and equivalent stock-race role: effective inherited fields (supply `ufma`, attack `uaen`, targets `ua1g`/`ua2g`, abilities, upgrades, requirements, food, costs), role uniqueness (one supply building, attacking towers actually attack, shops sell, altars revive), tooltip claims verified against effective data, and in-game-scale model readability. The regeneration model states how every unit and hero recovers life and where and when: natural regeneration, healing sources, units and terrain. The tooltips and the effective data follow that one model, and any race-specific terrain it depends on is visible.
- **Why:** Missions started before the race was complete.
- **Verify:** Checks: `check_custom_race_inheritance`. Custom race inheritance check; run tools/wc3/check_custom_race_design.py on the race JSON and the race test harness. Every custom race needs its race_*.json beside the map or passed with --race. Without it, the check reports WARN because it could not check the race, and FAIL when custom_race*.md documentation beside the map declares a custom race; it never reports PASS. Self-test for the missing JSON: python3 tools/wc3/selftest_custom_race_inheritance.py.
- **Enforcement:** partial

### WC3-SHOWCASE-NEW-CONTENT: New units get a showcase

- **Rule:** Units and abilities new in a chapter get situations where they can fulfil their role (documented in the design note).
- **Why:** A new caster had nothing to cast on.
- **Verify:** Checks: `check_showcase`, `ability_mission_use`. Showcase and ability use checks.
- **Enforcement:** automated

### WC3-DUMMY-CASTERS-INVISIBLE: Dummy casters are invisible, non-colliding and effect-clean

- **Rule:** Use dummy casters only when needed; they are invisible, unselectable (Locust), have low sight, no attack. A dummy caster used only to apply a buff, debuff, aura or periodic effect also has no collision, no visible model and no shadow: the Locust ability makes a unit unselectable but does not hide it, and a stock Locust unit still shows its model, so the dummy needs a blank model (and no shadow). It does not cast repeatedly, and it shows no visible cast, projectile or impact effect that reads as a real spell; a missile-based ability shows its missile even when the caster is hidden, so a buff-only dummy uses an ability without a visible missile or impact art, or applies the buff without one. The dummy is removed after the buff is applied. Intentionally visible totems, wards and summons are not dummy casters.
- **Why:** A visible dummy unit stood in a scene. In a later playtest, a dummy meant only to apply a buff could be seen and repeatedly showed an Incinerate-like effect, so it looked like an unexplained extra spell and unit (issue #32).
- **Verify:** Manual.
- **Enforcement:** manual

### WC3-BOSS-MECHANICS-ANIMATE: Boss mechanics play matching animations

- **Rule:** A boss mechanic such as submerging, diving or morphing plays the matching animations (submerge, morph, birth); the unit never just vanishes or teleports.
- **Why:** A wyrm boss disappeared and reappeared with no animation, which looked like a bug.
- **Verify:** Manual: watch the boss in the test map.
- **Enforcement:** manual

### WC3-WORKER-ANIMATIONS-PER-ABILITY: Custom workers show an animation for each worker ability

- **Rule:** A custom worker shows gather-gold, gather-lumber and repair animations for every worker ability it has; if the model lacks one, fake it (a carried prop while carrying, an attack or spell animation looped while repairing).
- **Why:** Custom workers harvested with no visible work.
- **Verify:** Manual: watch the race test map.
- **Enforcement:** manual

### WC3-HERO-ARCHETYPE-COHERENCE: Distinct hero name and coherent combat role

- **Rule:** Custom heroes must display a distinct in-game unit name/title rather than a stock unit name. An INT or caster-themed hero with a melee attack is unusual (not forbidden): report it as a warning and justify it in the Design Note (`HERO_ARCHETYPE_OK <heroId> :: <reason>`) when deliberate.
- **Why:** Reusing a base unit name confuses the hero with standard troops; inherited melee weapon settings can leave a caster hero fighting in melee by accident.
- **Verify:** Checks: `check_hero_archetype`. Hero display name and archetype check.
- **Enforcement:** automated

### WC3-ABILITY-TARGET-FLAGS: Explicit target flags matching tooltip wording

- **Rule:** Set ability target flags (`atar`) explicitly rather than inheriting them silently from the base ability. Tooltip wording (for example "enemy unit") must agree with effective target flags (no hidden `structure` or `friend`/`self` flags).
- **Why:** Inherited target flags let unit-targeted spells hit buildings or allies and contradict the tooltip.
- **Verify:** Checks: `check_ability_targets`. Ability target flag vs tooltip check.
- **Enforcement:** automated

### WC3-ABILITY-SCRIPT-TOOLTIP: Script caps and durations appear in tooltips

- **Rule:** Script-enforced ability caps, permanent summon rules, and timed durations must be written in the ability tooltip so players learn limits in game rather than by trial and error.
- **Why:** Hidden summon caps and permanent lifetimes leave players unable to judge spell value.
- **Verify:** Checks: `check_ability_script_tooltip`. Known static limit: traces direct ability ID literals, one-hop callees, and named max/cap/limit constants; indirect variable chains require manual review.
- **Enforcement:** partial

### WC3-EFFECT-CLEANUP: Destroy script-attached effects on every death path

- **Rule:** Effects attached to units via script must be destroyed on every death or end path, never gated behind a killer-ownership filter (for example only when the player lands the killing blow). Clear handle-ID hashtable entries to avoid recycling collisions.
- **Why:** Filtering cleanup by killer leaves orphaned visual effects attached to corpses after tower, neutral, or poison deaths.
- **Verify:** Checks: `check_effect_cleanup`. Known static limit: checks assigned/saved effect handles and killer-gated death handlers; arbitrary indirect trigger chains cannot be proven statically.
- **Enforcement:** partial

### WC3-NAMED-TARGET-IDENTITY: Renamed units and quest targets need distinct identity

- **Rule:** A renamed custom unit or building should differ from its stock base in stats, abilities, model, tint, or scale; quest and finale targets must never be unchanged stock clones behind a story name.
- **Why:** Story-named bosses or structures that play identically to ordinary stock units undermine payoff and visual clarity.
- **Verify:** Checks: `check_named_identity`. Renamed stock clone check (WARN for ordinary units, FAIL for quest/finale targets).
- **Enforcement:** automated

### WC3-ENEMY-ANSWERS: Reachable player answers for every enemy class

- **Rule:** Air, invisible/burrowing, heavily armored, and caster enemies require a reachable counter in the player's starting force, tech tree, hero kit, or shops (FAIL for missing anti-air or detection, WARN for heavy armor or casters).
- **Why:** Placing air or invisible enemies with no reachable counter forces frustrating attrition or soft-blocks camps.
- **Verify:** Checks: `check_enemy_answers`. Known static limit: verifies mission-wide type reachability rather than the exact minute a player first enters a camp.
- **Enforcement:** partial

### WC3-EFFECTS-SIGNALED-IN-WORLD: Gameplay effects are visible where they apply

- **Rule:** Every gameplay effect is visually signaled in the world where it applies. Area, lane, zone or aura bonuses (for example regeneration on a lane) get a visible ground marking, doodad, glow, particle or unit effect at that location while they are active or available, not only UI text, pings or tooltips. The marker covers the whole area the effect applies to (the whole lane or zone, not only one point or segment inside it, such as a river crossing in the middle of a lane), so players can see where the bonus is active; the area that is marked and the area that grants the bonus are the same. Repeated signals stay quiet and infrequent: effect volume, brightness and repetition rate are part of the signalling, and stacked effects pulsing several times per second become noise instead of information; prefer calm, low-frequency pulses. The marker is removed or changed when the effect ends. Ongoing stat modifiers (movement speed, attack speed, armor, damage) must also show a buff or debuff whose sign matches the actual effect: never apply a slow or penalty with no negative buff icon, and never leave a green bonus readout on a stat that is actually reduced. Deliberate invisible mechanics may remain when justified in the Design Note; purely informational states may stay in the UI.
- **Why:** A lane that granted life and mana regeneration showed no visual indication on the lane, a lane bonus animation appeared only at the river centre and pulsed three stacked effects every half second, so it was unclear where the bonus applied and the signal became noise (issue #39); and custom abilities/penalties slowed heroes with no negative buff icon while movement speed still displayed green as if bonused, misleading players about the game state.
- **Verify:** Self-review lists each area/zone/aura effect with its world marker and each ongoing stat modifier with its matching buff/debuff; verify buff polarity and HUD stat color in game (cannot be proven statically).
- **Enforcement:** manual

### WC3-CHANNEL-ORDERS: Channel abilities use valid engine order strings matching target type

- **Rule:** Every custom ability based on Channel (`ANcl`) must use a real Warcraft III engine order string in `Ncl6` (never a slot name such as `q`/`w`/`e`/`r`, a typo such as `rejuvenation` for `rejuvination`, or an invented name such as `stormbolt`/`warstomp`/`pocketfactory`). Choose an order whose target mode matches `Ncl2` (instant, unit, point, or unit/point), and keep orders distinct per ability on the same unit.
- **Why:** Unknown order strings evaluate to `OrderId == 0`, so `IssueOrder` returns `false` and scripts, AI and unit tests cannot cast the ability; orders chosen by ability slot instead of target type mismatch `Ncl2`.
- **Verify:** Checks: `check_channel_orders`. Validates `ANcl` `Ncl6` against stock `*abilityfunc.txt` order strings and warns on verified target-mode conflicts with `Ncl2`.
- **Enforcement:** automated

### WC3-AREA-ABILITY-READABLE: Area abilities show their real radius and affected units

- **Rule:** Every area ability shows its real radius on the ground (a ground circle, ring, splat or equivalent area effect sized to the actual radius) and marks every affected unit with an impact effect, a floating combat number, or both. The targeting area field (aare or the matching area data) must match the radius the script actually uses. A few decorative impact effects that do not trace the radius, or one flat targeting area reused for abilities with different radii, do not count. Deliberate hidden areas stay allowed when the Design Note justifies them.
- **Why:** A playtest named damage effects, but players could not see the area or which enemies were hit: impact effects sat in a cross, the damage area marked no targets, and the targeting area was a flat value for every radius. Without the radius and the affected units, players cannot dodge, aim or learn an area ability.
- **Verify:** Self-review lists each area ability with its ground radius marker, how affected units are marked, and the targeting area beside the scripted radius; confirm in game that the drawn area matches the hit area (cannot be proven statically).
- **Enforcement:** manual

### WC3-HERO-SKILL-POINT-PROGRESSION: Every hero skill point can be spent at the level that grants it

- **Rule:** Check hero skill progression level by level, from level 1 up to the hero level cap. At every hero level where the hero holds a skill point, at least one of its abilities must be learnable or upgradeable at that level. There must be no level where the hero holds a point but can learn nothing, for example because level requirements, level skips or abilities pre-learned by script block every choice, or because the starting points already cover everything available at the next level. Adjust the required hero levels, the pre-learned abilities or the granted points so each point has a real choice when it arrives.
- **Why:** A hero progression gave three learnable abilities at level 1, then a skill point at level 2 that could not upgrade any ability because level requirements blocked all choices; the point was dead.
- **Verify:** Checks: `check_hero_skill_points`. Searches every order in which the player could spend points and warns (`hero_skill_point_dead`) for a level that is dead in every order. Heuristic: assumes one point per hero level starting at level 1; script-driven skill point changes and heroes starting above level 1 are not modelled. Exemption: `SKILL_POINT_OK <heroId> :: <reason>`.
- **Enforcement:** partial

### WC3-SUMMON-MATCHES-TOOLTIP: A summon spawns exactly the unit its tooltip names

- **Rule:** Every summon ability spawns exactly the unit type named and described in its tooltip, whether the summon comes from ability data or from a trigger. If the design intentionally summons something else (for example a random or transforming summon), the tooltip itself must say so.
- **Why:** In a playtest, casting a hero summon whose tooltip described a wolf produced a lane-creep unit instead; players plan around the promised unit's role, stats and duration, and a check that only verifies the ability exists cannot catch the mismatch.
- **Verify:** Checks: `check_summon_tooltip_unit`. Compares creature words in the tooltip with the names of the unit types the ability data or the spell trigger creates, and warns (`summon_tooltip_mismatch`) on a mismatch. Heuristic: tooltips that describe a summon without naming it, random summons and indirect script chains are not judged; confirm summons in game. Exemption: `SUMMON_TOOLTIP_OK <abilId> :: <reason>`.
- **Enforcement:** partial

### WC3-CHARACTER-MODEL-FIT: Choose character models by age, humanity, silhouette, clothing and held items

- **Rule:** Select stock or custom models for named characters by matching their real traits: age (child vs adult), humanity (humanlike vs beast/ogre/monster), silhouette/build, clothing and held items/weapons, adjusting `modelScale` to fit height. Prefer child or apprentice models for a child protagonist (never a burly adult villager or generic monster) and a bulky, humanlike model without mismatched weapons/hoods for a large gentle guardian (for example a claw druid rather than an axe-wielding half-hood beastmaster). When no stock model fits without breaking the character's identity, import a fitting custom model within the file-size budget instead of settling for a poor substitute.
- **Why:** Mismatched character models (an adult father model for a child protagonist, an ogre or axe-and-half-hood beastmaster for a large bearded guardian) break character identity immediately before a single line of dialogue plays.
- **Verify:** Manual review of each named character's model assignment in the Design Note (age, humanity, build, clothing, held item, scale) and in-game/portrait preview inspection.
- **Enforcement:** manual

### WC3-ATTACK-SOUNDS: Custom unit attacks have launch and impact sounds

- **Rule:** Every enabled attack of a custom or modified unit, building or hero has a fitting launch or swing sound and a separate impact sound. `uaen` selects the enabled attacks (0 none, 1 attack 1, 2 attack 2, 3 both). Melee (`normal`) and bouncing (`mbounce`) attacks need a known Weapon Sound (`ucs1` / `ucs2`); the only attack exempt from this requirement is a tree-only attack. Projectile attacks need missile art (`ua1m` / `ua2m`). A launch or swing comes from a resolved sound event in the unit model's Attack animation or in the missile's Birth or Stand animation. An impact comes from the Weapon Sound, the missile's Death animation or a target effect.
- **Problem:** A map could deliver custom attacks with an empty or misspelled Weapon Sound, no missile art, a silent missile, or a replacement model that dropped the original model's attack sound events. The game does not report these as errors; the attack is simply silent.
- **Why:** Players need to hear when a unit attacks and when the attack hits, otherwise custom units feel unfinished.
- **Fix:** `tools/wc3/check_attack_sounds.py` blocks such maps before delivery. Choose a unit model and missile model with verified sound events, or add resolved `SND` events to an imported copy of the model. When replacing a model that has attack sound events, preserve sounds in the new model.
- **Stock calibration:** Unchanged stock units retain their stock behaviour and pass. Changing only fields that do not affect attacks or their sounds, such as a stock unit's name, keeps that stock behaviour. The stock calibration contains two documented exceptions in `STOCK_CALIBRATION_ALLOWLIST`: `nssp`, whose `ChimaeraAcidMissileSmall` model is absent from the classic model mirror, and `zcso`, which uses the silent `RifleImpact` model and has no attack sound event in its unit model. These exceptions do not apply to custom copies.
- **Engine note:** Many stock melee models have no swing sound and play only the Weapon Sound on impact. For a custom melee unit based on such a model, choose a fitting model that has a swing sound, add a sound event to an imported copy, or implement the sound in a trigger and document the verified result.
- **Unverified cases:** Anything that cannot be decided statically is a `WARN` and also blocks delivery. After verifying the sound in game, record `ATTACK_SOUND_OK: <unit id> :: <reason>` (or `<unit id>:1` / `<unit id>:2` for one attack) in `Design_Note_<map>.md`. This waives warnings only; `FAIL` findings must be fixed.
- **Verify:** Checks: `check_attack_sounds`. Self-test: `python3 tools/wc3/selftest_attack_sounds.py`. Stock calibration: `python3 tools/wc3/check_attack_sounds.py --stock`. The check is static; listen to every enabled attack in game and confirm that the sounds fit the weapon.
- **Enforcement:** automated

### WC3-ATTACHMENT-DRESSING: Attachments use points that the model has

- **Rule:** Decorate custom units, heroes and buildings with one hidden, effect-free dummy-aura ability per attachment (Aasl clone, objdata.attachment_ability), added to the owner's normal abilities (uabi). Every attachment point must exist on the actual model. Use Sphere abilities (Asph, Asp1-Asp6) only on models that have all of their sprite points. When a custom race uses attachment dressing, every building of that race with a stock model carries attachments matching its custom icon. Compare the candidates side by side in a showcase before adopting them. Guide: docs/wc3-attachment-dressing.md.
- **Problem:** A Sphere ability attached to a model without sprite points did not show its decoration, and nothing documented a general way to decorate units or buildings.
- **Why:** A missing or misplaced attachment silently removes the visual difference between custom objects and makes a race look inconsistent.
- **Stock calibration:** Unchanged stock pairings of unit, model and ability pass.
- **Verify:** Checks: `check_attachment_dressing`. Self-test: `python3 tools/wc3/selftest_attachment_dressing.py`. Unknown model points produce a WARN; verify those in the showcase. Whether the decorations match the icons and look right in portraits and after death or revival remains a manual review.
- **Enforcement:** automated

### WC3-FORCE-ATTACK-FRIENDLY: Custom units can force-attack friendly units and structures

- **Rule:** Custom attacking units must be able to force-attack their own and allied units and structures like their stock base units. The allowed attack targets (Targets Allowed 1 and 2, ua1g and ua2g) must include friend and own targets wherever the stock base unit allows them. Many stock units list only ground, air, structure and similar categories, which does not restrict attacks to enemies: do not add restrictive filters such as enemy only or notself in that case. This concerns an explicit attack order by the player; automatic targeting and scripted orders still must not attack own or allied units or structures (WC3-OBJECTIVE-GUARD-RESPONSE). The in-game unit tests include a force-attack-on-own-unit check.
- **Why:** Restrictive attack target filters prevent the player from attacking own or allied units when stock units would allow it.
- **Verify:** Manual review: compare the allowed attack targets of every custom attacking unit with its stock base unit and run the force-attack test.
- **Enforcement:** manual

### WC3-COMBAT-UPGRADE-LINES: Custom units show and receive their attack and armor upgrades

- **Rule:** In a map that offers attack or armor upgrades, every custom combat unit lists the intended attack and armor upgrades of its faction in Techtree - Upgrades Used (upgr). Check the effective list, including inherited values, and repeat this for custom upgraded forms, morphs and replacements that should benefit in that form. Each attack upgrade has an actual damage effect (ratd Attack Dice or ratx Attack Damage) and an attack class (gcls melee, ranged or artillery); each armor upgrade has the armor effect rarm and the armor class, and its recipients have a positive Armor Upgrade Bonus (udup). The class only controls where the unit info panel displays the upgrade level; it does not apply the bonus. Give every level up to Stats - Levels (glvl) a fitting Art - Icon (gar1) that distinguishes the upgrade line and its level. Heroes follow stock by normally receiving no such upgrades; record other intentional omissions in the design note.
- **Why:** A custom unit can inherit the wrong upgrades from its base unit or lose them when its upgrade list is replaced. An upgrade can also display a level in the unit info panel without changing the corresponding stat.
- **Verify:** Manual review of the effective unit and upgrade data in the final map. On the unit test map, check every custom combat unit and its alternate forms before and after each upgrade level: attack damage, armor, the level shown in the unit info panel, and the icon of each research level.
- **Enforcement:** manual

### WC3-UPGRADE-TOOLTIP-RECIPIENTS: Upgrade tooltips name the units that actually have the upgrade

- **Rule:** Every level of an upgrade tooltip names only units, heroes or groups that actually receive that upgrade (upgr) or receive it through a verified script. A tooltip that lists specific recipients covers every recipient or uses an accurate group description. Do not say that all units or all heroes benefit when some of them do not.
- **Why:** An upgrade tooltip promised a bonus to heroes that did not have the upgrade, while another omitted a hero that did.
- **Verify:** Checks: `check_race_content`. Compares named units and general hero claims with the effective upgrade lists. Review scripted upgrade effects and generic group wording manually. Self-test: python3 tools/wc3/selftest_race_content.py.
- **Enforcement:** partial

### WC3-HOTKEY-COLOUR-TEXT: Hotkey colour codes preserve the name

- **Rule:** A hotkey colour code only highlights existing characters and leaves the visible name unchanged. Use a complete colour code and reset, such as |cffffcc00X|r, and use that code to highlight the existing letter. Do not insert, remove or replace letters, and do not leave an incomplete colour code. A correctly formatted highlight inside a word is allowed.
- **Why:** A broken colour code or a wrongly replaced highlighted character makes the player read a misspelled name.
- **Verify:** Checks: `check_race_content`. Compares coloured tooltips with the object name and rejects malformed colour codes. Review hotkey wording and tooltips whose title intentionally differs from the name manually. Self-test: python3 tools/wc3/selftest_race_content.py.
- **Enforcement:** partial

### WC3-IMPORTS-USED: Every imported model and icon is used

- **Rule:** Every imported model and icon is used by object data, a script, a used model or its derived disabled or portrait variant. Assign unused assets or remove them from the archive to save space.
- **Why:** A map carried an imported model and icon that no object used.
- **Verify:** Checks: `check_race_content`. Warns about unused imported models and icons. Registration in war3map.imp alone does not count as use. Self-test: python3 tools/wc3/selftest_race_content.py.
- **Enforcement:** partial

### WC3-ATTACHMENTS-LATER-UNITS: Decorative attachments also reach later units

- **Rule:** Permanent decorative attachments are set in object data (uabi) or applied by an enter-map trigger and by triggers for training, construction, summoning and similar creation events, so that every unit of that type receives them. Attaching decorations only to units present at map start is not sufficient.
- **Why:** Decorative attachments were added only to units present at map start, so units trained later did not have them.
- **Verify:** Checks: `check_race_content`. Warns about decorative attachments applied at map start without coverage for later units. Verify in game with a newly trained or built unit. Self-test: python3 tools/wc3/selftest_race_content.py.
- **Enforcement:** partial

### WC3-CHANNEL-SCRIPTED-EFFECT: Channel abilities have a scripted effect

- **Rule:** Every custom ability based on Channel (ANcl) has a script that implements its effect when the ability is used, or it is removed. Adding the ability to a unit or naming it only in a comment is not an effect. Test the effect in game.
- **Why:** Custom Channel abilities described effects in their tooltips but did nothing because no script handled them.
- **Verify:** Checks: `check_race_content`. Fails a custom Channel ability without a scripted effect. Verify in game that the script implements the described effect. Self-test: python3 tools/wc3/selftest_race_content.py.
- **Enforcement:** automated

### WC3-TOOLTIP-NUMBERS: Tooltip numbers match the data at every level

- **Rule:** Numbers in tooltips match the effective data for every level: damage, healing, regeneration, cooldowns, mana costs, durations, ranges and upgrade values. Check inherited values as well as values set in the map.
- **Why:** Ability tooltips stated amounts that differed from the ability data.
- **Verify:** Checks: `check_race_content`. Compares common numeric tooltip phrases with the data for each level. Manually review other numeric statements and scripted values. Self-test: python3 tools/wc3/selftest_race_content.py.
- **Enforcement:** partial

### WC3-NO-SPELL-EFFECT-DECORATION: Spell effects are not permanent decoration

- **Rule:** A spell effect model, such as a target effect, is not used as permanent decoration, as a permanent unit model or as permanent scenery attachment. Use a physical model. Spell effects remain allowed as temporary visuals of the spell itself.
- **Why:** Permanent decorations used spell effects, which made them look like active spells or status effects.
- **Verify:** Checks: `check_race_content`. Fails spell effect models used as unit models or persistent attachment abilities, and warns about spell effects created at map start without a visible removal. Review other permanent scenery manually. Self-test: python3 tools/wc3/selftest_race_content.py.
- **Enforcement:** partial

### WC3-MAIN-HALL-TIERS-DISTINCT: Each main-hall tier looks different

- **Rule:** Each tier of a race's main hall looks recognisably different from the others, through a different model or clearly visible physical additions. Comparing the tiers side by side in game must show which tier each building is.
- **Why:** Three main-hall tiers used the same model and could not be distinguished by appearance.
- **Verify:** Checks: `check_race_content`. Warns when custom main-hall tiers share the same model, decorations and texture settings. Compare the tiers visually in game. Self-test: python3 tools/wc3/selftest_race_content.py.
- **Enforcement:** partial

### WC3-RACE-DISTINCT-SILHOUETTES: A custom race has distinct silhouettes

- **Rule:** A custom race has a recognisable visual identity across its units, heroes and buildings. Use imported models or stock models with clearly visible permanent physical attachments. A tint or a change of scale alone does not make the race look distinct. Individual stock models remain allowed when they fit (GEN-MODEL-SOURCE); record a deliberate choice to keep most of the race on stock models in the Design Note.
- **Why:** An entire custom race consisted of stock models that only shared a tint, so it looked like the stock race in a different colour.
- **Verify:** Checks: `check_race_content`. Warns (`stock_tint_look`) for a set of at least eight custom objects with the same playable race when at least half of them and at least four use stock models without a permanent attachment in object data. The check recognises imports by paths under war3mapImported, skips objects named dummy or helper, and does not recognise scripted attachments; review such warnings and compare the silhouettes at in-game scale. Self-test: python3 tools/wc3/selftest_race_content.py.
- **Enforcement:** partial

### WC3-HYBRID-MODELS: Hybrid models are distinct and every model and attachment is inspected

- **Rule:** Custom-race units, heroes and buildings, and individual custom objects of other maps, may use hybrid modelling: take an imported model or a stock model and adapt it by combining it with other models or attachments and with colour or tint. This is an additional option beside pure attachment dressing and modelling a new object from scratch; choose per object. Existing licences, credits, attachment-point and team-colour rules still apply. Permanent additions are physical models that fit the object, never spell or buff effects used as grafts (WC3-ATTACHMENT-PLACEMENT). A shared race motif is allowed, but give each building and unit its own combination so that the roster does not look monotonous; a different tint alone is not a different design. Before delivery, render and inspect every custom, imported, hybrid, tinted or dressed model together with every one of its attachments, for every alternate form, in a 3D viewer (for example a Blender render or another viewer that reads Warcraft III models), and compare it with the concept. Record the review as described in [docs/wc3-hybrid-models.md](../wc3-hybrid-models.md).
- **Why:** A race put the same roots on all twelve of its buildings and used buff-like effects as grafts. Reviewing a labelled render sheet of each individual combination revealed these problems; inspecting only a few objects or the object data did not.
- **Limits:** Stock textures or animations may be unavailable to the viewer. A bind-pose or untextured render supports judgements about silhouette, proportions and attachment placement only; check colours, textures and movement separately when those data are available.
- **Verify:** Checks: `check_model_visual_review`, `check_imports_registered`. The delivery check fails when a covered object lacks a current MODEL_REVIEW record with an existing render image in its own map's design note, or when three or more buildings, or three or more units and heroes, have the same set of decorative attachments. Whether each image actually matches the concept remains a visual judgement. Self-test: `python3 tools/wc3/selftest_model_visual_review.py`.
- **Enforcement:** partial

### WC3-RACE-THEME-MECHANICS: The race theme shows in its mechanics

- **Rule:** The theme of a custom race is expressed in the mechanics of its abilities, heroes, units, buildings and upgrades, not only in names and visuals. Record which themes become which recurring mechanics, for example a condition tied to a visible terrain type. If a description ties an effect to a terrain or condition, the actual effect has that condition.
- **Why:** A race theme appeared only in names, while the abilities played like generic spells; descriptions named a terrain condition that the effects ignored.
- **Verify:** Manual: before building, list the central theme elements and the mechanics that express them. The existing novelty rule WC3-NOVEL-ABILITIES also covers the thematic twist of each custom ability.
- **Enforcement:** manual

### WC3-HEROES-FROM-TIER-1: Heroes are selectable from tier 1

- **Rule:** Every hero of a classic custom race can be chosen from tier 1. The hall tier only limits how many heroes the player may have at once. A hero may require a building or a later tier only as a deliberate design choice recorded with its reason in the Design Note.
- **Why:** Several heroes of a custom race were locked behind later hall tiers, which removed the player's choice of a first hero.
- **Verify:** Checks: `check_race_content`. Warns (`hero_tier_requirement`) when a custom hero sets a requirement (`ureq`). Manually confirm that the altar that trains the hero is available at tier 1 and that scripts or the tech tree do not lock the hero. Self-test: python3 tools/wc3/selftest_race_content.py.
- **Enforcement:** partial

### WC3-HERO-ROLES-DISTINCT: Heroes have distinct roles

- **Rule:** Each hero of a race fills a distinct combat role, such as front line, ranged damage, support or summoner. Heroes that share a primary attribute and attack type need clearly different ability kits. Different base abilities do not make two heroes distinct when their abilities serve the same purpose.
- **Why:** A race had two heroes with the same primary attribute and similar ability kits, so choosing between them made little difference.
- **Verify:** Checks: `check_race_content`. Warns (`hero_role_overlap`) when two custom heroes share their primary attribute and at least two non-Channel ability bases. It also warns when they additionally share melee or ranged attacks and at least two one-to-one matching abilities: matching bases, or two Channel abilities (`ANcl`) with similar tooltip effects. Heroes with related names or an upgrade between them are treated as variants. Channel intent is inferred from English keywords in the name and first-level tooltip; plain damage alone, unmatched wording, and comparisons between a Channel ability and a different stock base are not detected. Compare all hero kits manually. Self-test: python3 tools/wc3/selftest_race_content.py.
- **Enforcement:** partial

### WC3-HERO-ULTIMATES-DISTINCT: Hero ultimates have distinct effects

- **Rule:** The ultimates of a race's heroes differ in what they do. Do not give several heroes the same kind of ultimate, such as area damage combined with a slow. Vary them with effects such as summoning, protecting, moving or disabling.
- **Why:** All ultimates of a race were area damage, and most of them also slowed their targets.
- **Verify:** Checks: `check_race_content`. Warns (`ultimate_overlap`) when area ultimates of two different heroes (required level 6) both describe damage and at least one other shared effect. Detection uses English keywords in the name and first-level tooltip and requires an area value; compare other ultimates manually. Self-test: python3 tools/wc3/selftest_race_content.py.
- **Enforcement:** partial

### WC3-RACE-VARIED-EFFECTS: Avoid redundant effects within a race

- **Rule:** Avoid many abilities or upgrades with the same effect type within one race, such as numerous slows or several overlapping heals. A race may favour one effect as its signature, but its abilities must use that effect in clearly different situations. Give upgrades a purpose beyond repeating another flat stat bonus where possible. Record a deliberate repetition with its reason.
- **Why:** Many abilities of one race slowed their targets, several were identical, and a support unit had three overlapping healing spells.
- **Verify:** Checks: `check_race_content`. Warns (`effect_redundancy`) for a custom race when at least five custom abilities on its objects slow targets, or when two or more share one of the stock bases for slow, curse, poison, ensnare, heal or detection. It considers sets of at least eight custom objects with the same playable race. Channel abilities count as slows only through their tooltips. Internal or helper abilities and abilities flagged as hidden are skipped. Review other repeated effects manually. Self-test: python3 tools/wc3/selftest_race_content.py.
- **Enforcement:** partial

### WC3-TOOLTIP-PROMISES: Every promised tooltip effect exists

- **Rule:** Every effect, condition, target restriction and recipient promised by an ability, unit or upgrade tooltip exists in the effective object data or in the script, at every level. Implement a missing effect or remove the promise. In a model showcase the owner may postpone scripted effects; this does not make the promises implemented for a playable release.
- **Why:** Tooltips promised stacking effects, bonus effects and conditions on terrain that neither the object data nor the script contained.
- **Verify:** Manual: compare every clause of each tooltip with the effective data and script, and verify the effects on the unit test map. Numeric values are covered by WC3-TOOLTIP-NUMBERS and upgrade recipients by WC3-UPGRADE-TOOLTIP-RECIPIENTS.
- **Enforcement:** manual
