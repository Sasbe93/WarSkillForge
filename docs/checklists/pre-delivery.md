# Pre-delivery checklist

Tick every line before you hand a map over. The gate checks some lines itself; the rest is your judgement.

- [ ] The design note records SKETCH_CHOICE and any CLARIFIED_SCOPE; any chosen sketch was approved (GEN-SKETCH-OFFER, GEN-CLARIFY-REFERENT-SCOPE).
- [ ] `python3 tools/deliver.py output/<map>.w3x` ends with 0 problems. Deliver only the ZIP it writes, and never edit a check to pass.
- [ ] `python3 tools/check_rule_traceability.py` passes (the gate runs it too).
- [ ] I played the opening in my head from the opening review: nothing is done before the first fight, nobody stands
      idle, the start is not dark.
- [ ] I tested every instance of every scripted mechanic, every difficulty, and every choice branch, statically or in
      simulation, and I wrote down which.
- [ ] Every voice line plays real speech (the voice-audio check passed) and no line is cut off by a cinematic.
- [ ] `python3 tools/wc3/check_attack_sounds.py output/<map>.w3x` passes: every enabled attack of custom and modified units has a launch or swing sound and a separate impact sound, and every warning is resolved (WC3-ATTACK-SOUNDS).
- [ ] `python3 tools/wc3/check_attachment_dressing.py output/<map>.w3x` passes, and every attachment reported with a warning was verified in the showcase (WC3-ATTACHMENT-DRESSING).
- [ ] **BLOCKING:** Every custom, hybrid, tinted or dressed model and every attachment, including alternate forms, was rendered in a 3D viewer and compared with the concept; the dressing differs per building and unit, and `python3 tools/wc3/check_model_visual_review.py output/<map>.w3x` passes (WC3-HYBRID-MODELS).
- [ ] Quests finish before cinematics, never during one; quest text reveals no reward and no boss mechanic.
- [ ] I looked at the top-down preview: no square patches, no straight shorelines, no empty quarter, no repeated
      doodad clusters, edges look like landscape.
- [ ] The map opens in the World Editor with everything visible.
- [ ] Campaigns: `python3 tools/wc3/check_chapter_identity.py <campaign folder>` passes; every chapter declares its visual identity and the consecutive previews look distinct (WC3-OWN-VISUAL-IDENTITY).
- [ ] `python3 tools/wc3/check_start_position.py <campaign folder>` passes: every chapter declares its start sector or clock position with a design reason, consecutive chapters do not repeat a start sector, and no three chapters in a row start on the same edge band without a declared repeat (GEN-VARY-START-POSITION).
- [ ] `python3 tools/wc3/check_doodads_present.py output/<map>.w3x` passes for the map and every bundled test map: `war3map.doo` contains placed doodads. Without them Reforged can show only a flat fog-coloured screen (WC3-DOODADS-PRESENT).
- [ ] `python3 tools/wc3/check_imports_registered.py output/<map>.w3x` passes for the map and every bundled test map; models and decorative attachments were inspected in a viewer or on an inspection sheet (WC3-IMPORTS-REGISTERED, WC3-ATTACHMENT-PLACEMENT).
- [ ] `python3 tools/wc3/check_map_author.py output/<map>.w3x` passes for the map and every bundled test map: the author matches the logged agent and model, derived maps have their own headers, and showcase maps (add `--showcase` if not detected) are preplaced and fully lit.
- [ ] Model showcases contain no tests; every model is visible, labelled and freely controllable by player 0, and none is paused: `python3 tools/wc3/check_showcase_control.py output/<map>.w3x --showcase` (WC3-SHOWCASE-CONTROL).
- [ ] `python3 tools/wc3/check_editor_files.py output/<map>.w3x` passes for the map and every bundled test map: all World Editor files are present and valid, and any showcase or test map that disables fog uses the full visibility recipe.
- [ ] `python3 tools/wc3/check_fence_budget.py output/<map>.w3x` passes; every fence belongs to an enclosure with an owner, a purpose and an opening, not to a map boundary or a path (WC3-FENCE-BUDGET).
- [ ] `python3 tools/wc3/check_preplaced_start.py output/<map>.w3x` passes: the complete start state is pre-placed in `war3mapUnits.doo`, and every script exception is a declared carryover, arrival or spawn (WC3-PREPLACED-START).
- [ ] `python3 tools/wc3/check_preplaced_units.py output/<map>.w3x --strict` passes: the startup script creates every pre-placed unit, and no script variable is copied from a never-assigned global (WC3-PREPLACED-UNITS).
- [ ] For a custom race, `python3 tools/wc3/check_custom_race_icons.py output/<map>.w3x --montage output/race_icons.png` passes, and every unit, hero and building icon was reviewed at large, 64 px and 40 px sizes (WC3-CUSTOM-RACE-ICONS).
- [ ] `Self_Review_<map>.md` answers every question with concrete names, places and times of this map, and admits no shortcut.
- [ ] My report says honestly what was not tested in game.
- [ ] Design-coherence checks pass: hero name/archetype, ability target flags vs tooltips, script caps/lifetimes vs tooltips, effect cleanup, item drop usefulness/variety, enemy answers, co-located placements, altar vs hero defeat, named target identity, unexplained gates/dead pauses, and non-obvious interaction signals.
- [ ] Self-Review Q9-Q14 are answered from the player's perspective with concrete in-game places, dialogue lines, quest texts, and the first 60 s after each phase transition.
- [ ] Blind-speaker test done (Self-Review Q14): with speaker names covered, lines still identify their
      speaker by voice and motivation; speaker distribution reviewed (not the same pair in every scene);
      the chapter's personal stake changes in a visible beat (GEN-MEMORABLE-CHARACTERS, `check_characters`).
- [ ] If the map has new or changed units, heroes or abilities (campaign or multiplayer custom map), the delivery includes the unit/ability test map built with `tools/wc3/race_testmap/gen_testmap.py`, not only the mission trigger test (issue #13).
- [ ] `check_obj_base_ids` passed (every custom/modified object `orig` id exists in stock WC3 data; no level-0 broken abilities).
- [ ] When building unit/ability test maps, `--hints` was passed to `gen_testmap.py` and the printed `PLANNED TESTS` mode/order/metrics table was reviewed (WC3-TESTMAP-HINTS-AND-STAGE-DRIVE).
- [ ] Level-based maps verified: no later-level units visible at t=0, no unexplained lowered start area, iconic intros are real cinematics (not stubs), and every prior playtest criticism has a regression-checklist line verified fixed (WC3-LEVEL-SEPARATION-AND-REGRESSION-CHECK, WC3-LEVEL-INTRO-REAL-CINEMATIC, WC3-PHASE-VISIBLE-BOUNDARIES).
- [ ] On level-based maps, I visually checked the whole-map top-down render and each level's view for distinct ground/water/buildings/landmarks (static gates alone do not prove place readability) (WC3-DISTINCT-LEVEL-BIOMES), and `check_quest_stage_drive` passed with a `.ttdrive.j` covering every level to victory (WC3-LEVEL-CHAIN-STAGE-DRIVE).
- [ ] Custom-built unit models: the exported MDX and portrait parse with two parsers; renders of the re-imported files show correct animations, small team colour in several colours and a good portrait camera; all files are imported and listed in `war3map.imp`, and `umdl` points to the unit model (`docs/wc3-custom-models.md`; WC3-CUSTOM-MODEL-ANIMATION, WC3-CUSTOM-MODEL-VALIDATION).
- [ ] **BLOCKING:** Every form or mode change of a symmetric custom model was reviewed on the exported MDX in front, top-down and side renders, through both transitions and all held poses; any one-sided change is a documented, designed asymmetry (WC3-CUSTOM-MODEL-MODE-SYMMETRY).
- [ ] If Blender was used, the [Blender workflow](../blender-workflow.md) and its checklist were followed; `python3 tools/lint_blender_addons.py --selftest` passes, and final previews come from the re-imported exported file and were viewed.
- [ ] **BLOCKING:** Every unit or building restored to stock size has all size-related fields verified against stock values; size tests also cover the footprint and placement size (WC3-RESTORE-ALL-SIZE-FIELDS).
- [ ] **BLOCKING:** Custom or modified attacking units can force-attack own and allied units and structures like stock units; the tests include a force-attack-on-own-unit check (WC3-FORCE-ATTACK-FRIENDLY).
- [ ] **BLOCKING:** Internal helper buffs are hidden, every visible buff has a name, tooltip and icon, and every visible buff in the status bar uses Buffart, Bufftip and Buffubertip so that none shows as an unnamed icon (WC3-BUFF-DISPLAY).
- [ ] **BLOCKING:** Every custom food or resource display matches the stock UI, and the shown food maximum is min(food provided, food maximum) for all displayed players (WC3-FOOD-DISPLAY-CAP).
- [ ] **BLOCKING:** Every morph, upgrade and scripted replacement target has a valid visible model; in-game unit tests assert the result of each actual morph or upgrade (WC3-MORPH-TARGET-MODEL).
- [ ] **BLOCKING:** Every building morph, upgrade and scripted replacement keeps all production, research and tech unlocks of the previous building; in-game unit tests assert these unlocks after each actual transition and at every stage of a chain (WC3-MORPH-KEEPS-UNLOCKS).
- [ ] **BLOCKING:** For every custom race, the custom-race inheritance and icon checks ran with the race JSON and passed; a WARN about missing race JSON was resolved before delivery (WC3-CUSTOM-RACE-PACKAGE, WC3-CUSTOM-RACE-ICONS).
- [ ] **BLOCKING:** Upgrade tooltips name the units that actually have the upgrade (WC3-UPGRADE-TOOLTIP-RECIPIENTS). Review every upgrade level for generic or scripted recipients.
- [ ] **BLOCKING:** Every custom combat unit and intended alternate form shows and receives its attack and armor upgrades at every level; each upgrade level has a fitting icon (WC3-COMBAT-UPGRADE-LINES).
- [ ] **BLOCKING:** Hotkey colour codes preserve the name (WC3-HOTKEY-COLOUR-TEXT). Read the visible tooltip titles.
- [ ] Every imported model and icon is used (WC3-IMPORTS-USED).
- [ ] Decorative attachments also reach later units (WC3-ATTACHMENTS-LATER-UNITS).
- [ ] **BLOCKING:** Channel abilities have a scripted effect (WC3-CHANNEL-SCRIPTED-EFFECT). Cast each one in game and confirm its effect.
- [ ] **BLOCKING:** Tooltip numbers match the data at every level (WC3-TOOLTIP-NUMBERS). Manually review numbers that the automatic check does not recognise.
- [ ] **BLOCKING:** Spell effects are not permanent decoration (WC3-NO-SPELL-EFFECT-DECORATION).
- [ ] Each main-hall tier looks different (WC3-MAIN-HALL-TIERS-DISTINCT). Compare all tiers in game.
- [ ] The custom race has distinct silhouettes through imported models or permanent physical attachments (WC3-RACE-DISTINCT-SILHOUETTES).
- [ ] The race theme is expressed in its mechanics, and each custom ability has a thematic twist (WC3-RACE-THEME-MECHANICS).
- [ ] Every hero is selectable from tier 1, or each later unlock is documented as deliberate (WC3-HEROES-FROM-TIER-1).
- [ ] Each hero has a distinct combat role (WC3-HERO-ROLES-DISTINCT).
- [ ] Each hero ultimate has a distinct effect (WC3-HERO-ULTIMATES-DISTINCT).
- [ ] The race varies its effect types and avoids redundant abilities and upgrades; deliberate repetitions are documented (WC3-RACE-VARIED-EFFECTS).
- [ ] **BLOCKING:** Every effect and condition promised by a tooltip exists in the data or script (WC3-TOOLTIP-PROMISES).
- [ ] The race regeneration model is consistent across data and tooltips (WC3-CUSTOM-RACE-PACKAGE); ability power was compared with stock equivalents at every level (WC3-ABILITY-BALANCE).

- [ ] **BLOCKING:** The race or unit test map is an isolated arena and measures every custom unit, hero, building and ability; `check_race_test_coverage` passes, no result is a hardcoded PASS, and known bugs show as FAIL (WC3-RACE-TEST-COVERAGE).
- [ ] **BLOCKING:** No opaque observer autotest map is shipped; test maps show their results visibly on screen (Preload logs may be written in addition); AI behaviour is checked with the visible AI observation test `tools/wc3/ai_observation_test.py`, delivered under `Tests/` per `docs/wc3-campaign-design.md` (WC3-NO-OPAQUE-AUTOTEST).
- [ ] **BLOCKING:** Every spoiler-protected trigger or AI observation test starts black and documents only the exact `-spoiler` toggle (first use reveals, second use re-hides); no argument form appears in the generated script, on-screen hint, delivery README or report (WC3-TRIGGER-TESTS-ARE-SILENT, `spoiler_command`).
