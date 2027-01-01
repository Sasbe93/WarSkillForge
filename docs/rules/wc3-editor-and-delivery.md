# Warcraft III: editor, imports, campaign files, test maps and delivery

Rules learned from the owner's play-tests and reviews of earlier maps. Follow them unless the design note names an exception with a reason.

Each rule has a stable ID, the rule, **why** it exists (the concrete failure in an earlier map that caused it), how to
**verify** it, and its **enforcement**: `automated` (a check fails the map), `partial` (a check covers part, the rest is
your judgement) or `manual` (no tool can judge it; answer it in the design note and self-review). The rule-to-check
table is `docs/rules/traceability.md`; `python3 tools/check_rule_traceability.py` keeps both in sync.

### WC3-OPENS-IN-WORLD-EDITOR: Every map opens and stays editable in the World Editor

- **Rule:** Never protect a map. Every delivered map loads in the game AND opens in the World Editor with valid war3map.wtg/war3map.wct, a full (listfile) and every object, doodad and region visible, because the owner opens campaign maps in the editor himself.
- **Why:** Maps that only ran in game could not be opened or edited; logic that lived only in a raw script was lost when the map was saved in the editor.
- **Verify:** Checks: `check_w3x`, `check_map_loadable`. Structural and loadability checks; the owner confirms in the editor.
- **Enforcement:** partial

### WC3-DOODADS-PRESENT: Every map places at least one doodad

- **Rule:** Every Warcraft III map, including missions, ranked maps and test maps, has at least one doodad or destructible placed in `war3map.doo`; visible stock trees or rocks fitting the tileset are preferred. The race test map generator writes a ring of 12 alternating trees and rocks into the margin outside the playable area. Trigger test maps inherit the doodads of their source mission. There is no exemption.
- **Why:** In Reforged 3.0.1, every tested map with an empty `war3map.doo` showed only a flat fog-coloured screen: no terrain and no models, while the script, UI and minimap still worked. A copy of such a map with 213 doodads rendered, and removing those doodads (together with the start locations) from it brought the fog screen back. The empty encoding itself is correct: `W3do`, version 8, subversion 11, count 0, then special-doodad section version 0 and count 0, which is what the World Editor also writes.
- **Verify:** Checks: `check_doodads_present`. Parses every regular and special doodad record (classic, Reforged skin ids, item drops) and fails on a missing or malformed file or when both sections are empty. Maps containing only special terrain doodads have not been tested in game. Run it on the final map before delivery; a static pass does not replace an in-game test.
- **Enforcement:** automated

#### Diagnosing a fog-coloured screen

Maps with zero placed doodads can render as a flat fog-coloured screen in Warcraft III Reforged (terrain and units not drawn); every generated map must contain doodads.

1. Compare the screen colour with the terrain fog colour stored in `war3map.w3i`. Read those colour bytes as BGR (blue, green, red); a matching colour indicates that the scene is filled with the map's fog.
2. Check the doodad count first with `python3 tools/wc3/check_doodads_present.py MAP.w3x`. An encoded empty list still fails.
3. If the cause is still unknown, start from a known-good map and build variants that each change only one thing (terrain, `war3map.w3i`, doodads, pathing, archive header, or archive writer). Have the user test them in game, and narrow down the cause from those results instead of blaming the model, camera or script. Only turn the cause into a blocking check after the in-game results confirm it.

### WC3-MAP-AUTHOR-PROVENANCE: Map authors come from the actual agent and model

- **Rule:** Before building, log the user prompt for the target map with python3 tools/provenance.py add-prompt, naming the actual agent or operator and the actual model. Every builder writes the war3map.w3i author as agent (model) from that record. VIBEFORGE_AGENT and VIBEFORGE_MODEL must agree with it when set. Never hardcode an agent, a tool name or an example name as the author. A scratch build without provenance writes unknown, prints a warning and cannot pass delivery. A derived map rewrites all four header fields (name, author, description, recommended players) instead of inheriting the source map header. Its author is the agent and model logged for the derived map itself; it may be the same text as the source author only when the same agent and model logged the new prompt.
- **Why:** A derived attachment showcase inherited its source map's name, description and a hardcoded agent name, although a different agent had built it.
- **Verify:** Checks: `check_map_author`. Compares the delivered map and every bundled test map with the embedded provenance and the current provenance environment. Self-test: python3 tools/wc3/selftest_map_author.py.
- **Enforcement:** automated

### WC3-INSPECTION-SHOWCASE: Showcase maps are visible in the editor and fully lit

- **Rule:** A showcase or derived inspection map preplaces every displayed model inside the playable area in war3mapUnits.doo and places real doodads or destructables in war3map.doo, so the World Editor shows the scene without running the script. Set daylight with SetDayNightModels and SetTimeOfDay(12), freeze time only from a timer after the start, call FogEnable(false) and FogMaskEnable(false), start a FOG_OF_WAR_VISIBLE fog modifier over the whole playable rectangle, and clear the war3map.w3i terrain-fog flag 0x2000 (also in the HM3W header). Build one with python3 tools/wc3/derive_showcase.py. This rule does not change campaign missions, which may use terrain fog by design.
- **Why:** A derived attachment showcase contained only a start location and no doodads, created all models from script, kept the terrain-fog flag and had no daylight setup; it looked empty and dark in the editor and the game.
- **Verify:** Checks: `check_map_author`. Runs automatically for maps created by derive_showcase.py and maps with "showcase" in the file name; use --showcase for any other inspection map. Static checks do not replace viewing the map in the editor and in the game.
- **Enforcement:** automated

### WC3-SHOWCASE-CONTROL: Model showcases are calm, labelled and freely controllable

- **Rule:** A model showcase contains no tests: all models are fully visible, labelled, freely selectable, movable and controllable, and never paused. Declare this in the script with the comment // MODEL_SHOWCASE: no tests; every model is visible, labelled and freely controllable. Put test harnesses, test-result output, dialogs and cinematics in separate maps. Every displayed model belongs to Player(0) and has a permanent name label that follows it. Keep fog and the black mask off, and remove Locust or permanent invisibility from displayed models. Never pause models, freeze their animation, hide them, transfer them to another player or disable player control. This applies to custom race, unit, building and attachment showcases; campaign missions and separate test maps keep their own rules.
- **Why:** A showcase paused every model and read like a test map, so the player could neither inspect the models in motion nor control them.
- **Verify:** Checks: `check_showcase_control`. Runs automatically through `check_map_author` at delivery for derived showcases, maps with "showcase" in the file name or displayed map name, and scripts declaring the contract; use --showcase for other inspection maps. `tools/wc3/derive_showcase.py` generates a compliant map. Self-test: `python3 tools/wc3/selftest_showcase_control.py`. Static checks do not replace viewing the map in the game.
- **Enforcement:** automated

### WC3-EDITOR-FILES: Every map keeps the files the World Editor needs

- **Rule:** Every delivered map, including derived, showcase and test maps, keeps valid war3map.w3i, war3map.w3e, war3map.wpm, war3map.doo, war3mapUnits.doo, war3map.wtg, war3map.wct, war3map.w3r and war3map.w3c files, a map script, and a (listfile) naming these files. war3mapUnits.doo stays in the archive even when all units are created by script. Derived, showcase and test maps store every player start location there as an sloc record.
- **Why:** A showcase map derived from a test map removed war3mapUnits.doo because its units were created by script. Its script passed pjass, but the World Editor reported missing or invalid unit data and showed a black screen.
- **Verify:** Checks: `check_editor_files`. Runs in run_all_checks.sh, for ranked and bundled test maps in tools/deliver.py, and in the mission, showcase, race-test and trigger-test builders. Calibrated on official campaign maps and reference multiplayer maps. Static checks do not replace opening the map in the World Editor. Self-test: python3 tools/wc3/selftest_editor_files.py.
- **Enforcement:** automated

### WC3-FULL-VISIBILITY: Inspection maps use the complete visibility recipe

- **Rule:** Showcase maps and unit/race test maps always call FogEnable(false) and FogMaskEnable(false) and start a FOG_OF_WAR_VISIBLE fog modifier over the whole playable map for the viewing player: FogModifierStart(CreateFogModifierRect(Player(0), FOG_OF_WAR_VISIBLE, GetPlayableMapRect(), true, false)). Other test and derived maps use the same complete recipe whenever their script turns fog or the black mask off, including a manual reveal. When a protected test returns to spoiler protection, it stops and destroys that modifier. Protected tests that never disable fog keep the mission's visibility.
- **Why:** A derived showcase map still showed fog in game although its script called FogEnable(false) and FogMaskEnable(false).
- **Verify:** Checks: `check_editor_files`. Reads the shipped script and ignores comments, strings and functions that cannot run. Hand-written maps are recognized by file name or by MAP_KIND: showcase, test or derived in Design_Note_<map>.md; --showcase, --test and --derived force the same checks. A claim that fog is off in the map's design note, <map>.md or <map>_README.md, or in a document passed with --readme, must match the shipped script. Ordinary campaign, ranked and custom maps are otherwise unchanged. Self-test: python3 tools/wc3/selftest_editor_files.py.
- **Enforcement:** automated


### WC3-PREPLACED-START: Pre-place the complete start state

- **Rule:** In campaign missions and custom maps with a fixed start state, every building and unit that exists at mission start is stored in `war3mapUnits.doo`: player and enemy bases, starting armies and heroes, creeps, neutral objects and quest units. Do not create this start state in `main`, initialization triggers, helpers, immediate timers or difficulty-selection dialogs. Standard melee creation by the game's own melee initialization is unchanged.
- **Exceptions:** A unit created at start by script is allowed only when the map's design note declares it as `carryover` (hero, level, inventory or state restored from a previous chapter), `arrival` (a unit that visibly enters the world) or `spawn` (a genuine spawn with a visible source). Write one line in `Design_Note_<map>.md`: `START_SCRIPT_UNIT <carryover|arrival|spawn> <function> <unit id|*> :: <reason of four or more words>`. The function is the creating function or a specific caller; `main` and other map entry points cannot be declared. Prefer a specific unit id to `*`. Units created later during gameplay, such as trained units, summons and reinforcements, do not need this declaration.
- **Why:** A mission builder created the starting base and army during setup. The start state was invisible in the World Editor's unit layer, and checks that read placed units saw a different map from the one the script created. Script-created start states also risk duplicate units and drift from the design note.
- **Verify:** Checks: `check_preplaced_start`. Fails on undeclared start-time unit creation and on invalid declarations. Serialized copies in editor-style creation functions are accepted only when the unit id and owner match a record in `war3mapUnits.doo` and the distance is at most 1 game unit, which covers coordinate rounding. Each record accounts for one copy, so a duplicate copy fails. The mission builder's `GS_Bind` helper is accepted when every binding refers to a pre-placed unit. Lua scripts fail because this check reads JASS. Cyclic or unknown owners do not count as pre-placed. If analysis of a map exceeds 60 seconds, the check fails that map instead of hanging or passing it. Whether a declared exception is genuine remains a design review. Run on the final map before delivery; a static pass does not replace an in-game test.
- **Enforcement:** automated

### WC3-PREPLACED-UNITS: Create and bind every pre-placed unit
- **Rule:** In campaign missions, ranked maps and other custom maps, every unit and item stored in `war3mapUnits.doo` is created once by the startup script, in `CreateAllUnits` or an equivalent function reached from `main`. When regenerating that function from placement data, include every tagged unit. Store each unit that the script refers to in its own variable, such as `gg_unit_<tag>`, and assign mission variables from that created unit. Script variables must not be assigned from a global that never receives a value. Start locations (`sloc`) are editor markers and are not created.
- **Scope and variety:** Tags used only to group units, such as camp members, require the units to exist but do not require a separate variable for each one. Heroes that carry over from a previous chapter and units that spawn later during the mission (waves, arrivals, summons) remain allowed. If a record stored in `war3mapUnits.doo` deliberately appears only later, declare that specific record in `Design_Note_<map>.md` as `PREPLACED_LATER <unit id> @x,y :: <reason of four or more words>`. This turns that one missing-placement finding into a warning.
- **Why:** A builder regenerated `CreateAllUnits` and skipped a tagged hero, then assigned the mission variable from a placeholder global that was never assigned. The hero was absent in the game, its dialogue never appeared and reactions to its death did not happen, while the script still compiled.
- **Verify:** Checks: `check_preplaced_units`. Matches placement records to reachable startup creations by type, position and owner, including creation wrappers. Fails when a used named pre-placed unit is not bound at startup or when a reachable function copies a never-assigned global. Unreachable library functions are ignored, as are reads inside library loops that cannot run because their queue remains empty. For a map without forge provenance, copying a never-assigned global is reported as a warning; delivery and generated maps fail. Each map has a 60-second limit; exceeding it fails. `Mission.finish()` runs the check with the builder's tags before writing the map. Give death reactions that depend on a speaking character a fallback speaker, so the reaction still occurs if that character is already dead.
- **Enforcement:** automated

### WC3-IMPORTS-REGISTERED: Every imported file is registered and every imported reference exists

- **Rule:** Every non-standard file in a map archive is listed in war3map.imp (campaigns: war3campaign.imp) with the correct path flag: 13 or 10 for a full custom path, 8 or 5 for a path relative to the default import directory. Imported models, icons, textures and sounds referenced by art fields, attachment abilities, models or scripts must exist and be registered. Use the repository builders, which register imports automatically. Guide: docs/wc3-imports-and-attachments.md.
- **Why:** A race-pack injector copied imported files into the archive while war3map.imp listed only the provenance record; custom hero and training icons rendered as green placeholders.
- **Verify:** Checks: `check_imports_registered`. Runs in run_all_checks.sh and tools/deliver.py for missions, ranked maps and bundled test maps. Self-test: python3 tools/wc3/selftest_imports_registered.py.
- **Enforcement:** automated

### WC3-ATTACHMENT-PLACEMENT: Decorative attachments fit the base model and look physical

- **Rule:** Every attachment point used by a persistent attachment, modified caster art or a resolvable script attachment exists on the base model. Permanent decorative attachments use physical models, not spell or buff effects such as curse, aura, frost, plague or spirit effects. Do not place ground roots at the origin or feet of flying units or workers. Inspect models, icons and attachments in a viewer or on an inspection sheet before delivery.
- **Why:** A chest attachment on a building was misplaced because buildings have origin, overhead and sprite points but no chest point; spell effects used as grafts read as buffs; ground roots floated under flying units and made workers look rooted.
- **Verify:** Checks: `check_imports_registered`. Compares attachment points with imported models, cached stock models or the stock attachment index. If no data exists for a stock model, it warns; inspect that attachment manually. Temporary effects that are destroyed or timed are exempt from the decorative restrictions.
- **Enforcement:** partial

### WC3-ONE-STRUCTURAL-CHECK: Repack maps only with the repository MPQ writer

- **Rule:** Write maps with the repository MPQ writer (raw repack keeps the 512-byte header) and re-run the structural check after every repack.
- **Why:** Hand-rolled archives lost the header or the listfile and stopped opening.
- **Verify:** Checks: `check_w3x`. check_w3x.
- **Enforcement:** automated

### WC3-HERO-PROPER-NAMES: Name heroes with the hero-name API

- **Rule:** Give a hero its proper name with BlzSetHeroProperName, or with the unit data proper-name fields (upro plus upru=1). Never use BlzSetUnitName on a hero: it replaces the class line and the hero shows the wrong text.
- **Why:** A hero showed its own name twice and lost its class line.
- **Verify:** Checks: `check_name_fit`. Name-fit check; read the hero panel in game.
- **Enforcement:** partial

### WC3-REISSUE-ORDERS-AFTER-MOVES: Moving a unit by script clears its orders

- **Rule:** SetUnitPosition clears a unit's orders. Re-issue orders after every scripted move and give scripted armies an idle watchdog that sends idle units back to their target.
- **Why:** A hero used an ability on a burrowed unit, killed it, and stood still for the rest of the mission; a wave stopped after a teleport.
- **Verify:** Checks: `check_raid_orders`, `check_stall_watchdog`. Raid-order and stall-watchdog checks; watch every scripted army until it reaches its target.
- **Enforcement:** partial

### WC3-PERIODIC-TIMER-RESUME: Do not pause and resume periodic timers

- **Rule:** PauseTimer followed by ResumeTimer turns a periodic timer into a one-shot. Rebuild periodic timers instead of resuming them after a cinematic.
- **Why:** Waves stopped for good after the first mid-mission cinematic.
- **Verify:** Checks: `check_resume_timer`. Resume-timer check.
- **Enforcement:** automated

### WC3-EVERY-SPEECH-PATH-HAS-SOUND: Every dialogue path plays its sound

- **Rule:** Every speech function (story lines, transmissions, typed variants, choice lines) plays its voice file. When a voice tool rewires one family of speech calls, check the others too.
- **Why:** One transmission variant was never rewired and the last line of a story choice was silent.
- **Verify:** Checks: `check_voiced_dialogue`. Voiced-dialogue check; play each choice branch.
- **Enforcement:** automated

### WC3-NO-INVULNERABLE-BY-ACCIDENT: Nothing is invulnerable by accident

- **Rule:** Important passive NPCs (quest givers, story characters) are invulnerable unless the story lets them die; everything else, including critters, is killable.
- **Why:** Builders left critters and decoration units invulnerable; a quest giver could be killed before he spoke.
- **Verify:** Checks: `check_invulnerable_units`. Invulnerable-units check.
- **Enforcement:** automated

### WC3-CAMPAIGN-UNLOCKS-NEXT: A campaign chapter unlocks the next one

- **Rule:** Every chapter that continues the campaign unlocks the next map button and actually loads it; interlude maps end and continue on their own.
- **Why:** An interlude stayed black and never continued; the mission selection stayed locked.
- **Verify:** Checks: `check_campaign_button_unlock`. Campaign button check; play each transition once.
- **Enforcement:** partial

### WC3-NO-IMPORTED-VIDEO-INTROS: In-engine cinematics, not imported video

- **Rule:** Build intros, prologues and interludes in the engine (cinematic mode, cameras, units). Do not rely on imported video files.
- **Why:** Imported video stayed black on the owner's game build.
- **Verify:** Manual: no video files among the imports.
- **Enforcement:** manual

### WC3-LOADING-SCREENS-PER-CHAPTER: A painted loading screen per chapter

- **Rule:** Each campaign chapter gets its own loading screen in genuine Warcraft III style: a painted motif from that chapter's story, title, and the loading-bar frame. No generic images.
- **Why:** Generic, reused loading images made chapters indistinguishable.
- **Verify:** Manual: look at each loading screen.
- **Enforcement:** manual

### WC3-MODELS-RATED-AND-CREDITED: Imported models are well rated and credited

- **Rule:** Import a custom model only when no stock model fits. Use models from a reputable model repository with a 4-5 star rating and several votes, record URL, author, rating, votes and licence in the credits, and prefer adapting a stock model (scale, proportions) so original textures and animations stay.
- **Why:** Unrated imports looked out of place and had no credits.
- **Verify:** Checks: `check_unique_models`. Model-import helper records credits; reviewer checks the credits file.
- **Enforcement:** partial

### WC3-MODEL-SIZE-BUDGET: Users are told the map size limits before custom models are added

- **Rule:** Before the first custom or imported model (or other large imported asset) is added, tell the user the map file size limit of the target version (4 MB before 1.24b, 8 MB from 1.24b, 128 MB from 1.27b, 256 MB later, about 500 MB in current Reforged), the estimated size per model including textures and portrait, how many such models fit, the download time for players in the lobby, and the budget tips. Record `SIZE_BUDGET: <MB> :: <target version> :: <reason>` in the design note, track the running map size with `python3 tools/wc3/check_size_budget.py <map.w3x> --target <version>`, and warn the user when it passes the warning threshold (default half of the version limit) or the planned models no longer fit. Details and sources: `docs/wc3-custom-model-size-budget.md`.
- **Why:** Custom models, especially Reforged HD models with several texture layers, can make a map too large to host or slow to download, and users should know the budget before models are built.
- **Verify:** Manual: the design note or delivery notes show that the user was informed and state the final map size; `tools/wc3/check_size_budget.py` reports the size and warns (standalone, not in the delivery gate).
- **Enforcement:** manual

### WC3-CUSTOM-MODEL-BRIEFING: Users hear the modelling limits before a custom model is built

- **Rule:** Before converting or building a custom unit model, tell the user the format differences (SD MDX 800 works in classic and HD graphics; HD MDX 1000 only in HD graphics), the triangle and texture budgets, the map size limit of the target version and what detail will be lost. Guide: `docs/wc3-custom-models.md`, sections 1-2.
- **Why:** A detailed modern model can be many times heavier than a stock unit, and SD conversion loses normal maps and PBR detail; the user must know this before the work starts.
- **Verify:** Manual: the design note or report shows that the user was informed; compare the exported triangle count and texture sizes with the agreed budget.
- **Enforcement:** manual

### WC3-CUSTOM-MODEL-RIG: Audit a custom model's rig before animating it

- **Rule:** Before animating, check every joint against the mesh cross-section in front and side X-ray renders, check left/right symmetry, align hinge rolls and run bend tests (knees 60 degrees, elbows 90 degrees, ankles 30 degrees). Add secondary bones for long hair, braids and skirts. After conversion to classic equal-weight matrix groups, repeat the bend tests on the re-imported MDX. Guide: `docs/wc3-custom-models.md`, sections 3-4.
- **Why:** Auto-rigs can place feet and toes outside the boots or give limbs inconsistent hinge axes, which bends limbs the wrong way or twists the mesh; classic skinning changes the deformation again.
- **Verify:** Manual: joint audit table and X-ray and bend-test renders of the final exported model.
- **Enforcement:** manual

### WC3-CUSTOM-MODEL-ANIMATION: Custom unit models contain every part and animation the game uses

- **Rule:** Custom unit models use the standard sequence names (Stand, Walk, Attack, Spell, Death, Decay Flesh, Decay Bone, Portrait), make one-shots `NonLooping`, tie Walk `MoveSpeed` to the unit speed and pin the feet to the ground, keep quaternions continuous and write keys at every sequence boundary. Include attachments, sound, footprint and blood events, a collision shape, extents, a small team-colour mask and a `_Portrait.mdx` with a portrait camera. Import all files under `war3mapImported\`, list them in `war3map.imp` and set `umdl`. Guide: `docs/wc3-custom-models.md`, sections 5-7 and 9.
- **Why:** Missing or misnamed sequences and model parts leave the unit without actions, effects, selection or a portrait; mismatched walk timing makes the feet slide.
- **Verify:** Manual: inspect the exported MDX files and the final map archive against the guide.
- **Enforcement:** manual

### WC3-CUSTOM-MODEL-MODE-SYMMETRY: Symmetric custom models change form symmetrically

- **Rule:** **Blocking, manual:** A custom Warcraft III model with a left/right symmetric body changes only symmetrically when it switches form or mode. This covers burrowing and unburrowing, morphing into an alternate form and back, transformations, uprooting and rooting, takeoff and landing, and similar switches. Both transitions and every held pose of the alternate form, such as `Stand Alternate`, `Stand Alternate Uprooted` or a burrowed pose, keep paired limbs, wings, armour and other parts mirrored across the body's centre plane. Parts that are shown or hidden during the switch follow the same rule. For a winged body that burrows, both wings fold symmetrically against the back; neither wing bends away from the body or sticks out on its own. A one-sided change is allowed only where the design explains it, for example a mutation, damage or a deliberately one-sided limb; record the affected model, parts, sequences and the specific reason in that map's Design Note. Alternating locomotion, attacks, spell casts and death reactions are outside this rule. Guide: `docs/wc3-custom-models.md`, section 6.
- **Why:** A symmetric rig does not guarantee symmetric animations. Copied keyframes with the wrong local axes, or an unmirrored track, can leave one side folded and the other spread out in a pose the player sees for a long time.
- **Verify:** Manual: renders of the re-imported, exported MDX from the front and from above (top-down), plus a side view, at the start, middle and end of each transition and throughout each held alternate pose; fix any unexplained asymmetry before delivery.
- **Enforcement:** manual

### WC3-CUSTOM-MODEL-VALIDATION: Validate the exported custom model itself

- **Rule:** Parse the final unit and portrait MDX with two independent parsers (mdx-m3-viewer and war3-model), render the re-imported MDX instead of the authoring scene, check several player colours and the exported portrait camera, and compare against a real stock unit. Report static checks as such; they are not in-game proof. Guide: `docs/wc3-custom-models.md`, section 8.
- **Why:** The authoring scene can hide errors introduced by skinning conversion, texture encoding or export, and one parser may silently accept a damaged file.
- **Verify:** Manual: both parser results and renders of the exact delivered files.
- **Enforcement:** manual

### WC3-3D-PORTRAITS: Portraits are real 3D portrait models

- **Rule:** Unit portraits use 3D portrait models derived from the unit's own model (same geometry and textures, portrait and talk animations). A 2D image only on explicit request, in addition.
- **Why:** A flat 2D portrait looked broken in the HUD.
- **Verify:** Manual: select each custom unit in game.
- **Enforcement:** manual

### WC3-PLAN-NEW-CONTENT-PRESENTED: Present planned units and heroes before building them

- **Rule:** When a race gets new units or heroes, list them with role, abilities, models used and model links before building them, and ask how they will be tested.
- **Why:** Units were built with models the owner had never seen and could not judge.
- **Verify:** Manual: the plan is in the design note.
- **Enforcement:** manual

### WC3-TEST-MAPS-HAVE-DIFFICULTY-DIALOG: Test maps choose difficulty in a dialog

- **Rule:** A stand-alone test map (not a campaign chapter) lets the player choose the difficulty in a dialog at the start, and its default enemy strength is not lower than a real campaign mission.
- **Why:** Test missions were far too easy and could not be played on Hard without a campaign.
- **Verify:** Checks: `check_difficulty`. Difficulty check.
- **Enforcement:** partial

### WC3-TRIGGER-TESTS-ARE-SILENT: Trigger tests do not spoil the story

- **Rule:** Automatic trigger-test maps and AI observation tests start spoiler-protected/black where spoiler protection applies and mute dialogue and voice while protected. The only black-screen command is the exact chat command `-spoiler`, a toggle: the first use reveals the map and test names, the second use re-hides them; no argument form is accepted or documented. Fully visible multiplayer and unit/race tests need no such command. The player's test units must not be made invulnerable in an AI observation test.
- **Why:** A test map played the whole story to the owner before he had played the mission, and two argument forms for one visibility state made the command harder to remember and document than a single toggle.
- **Verify:** Checks: `check_stall_watchdog`, `check_test_results`, `check_test_player_invulnerable`, `check_test_map_name`. The first two FAIL old argument forms anywhere in a generated test script and require the protected default plus the reveal/re-hide toggle; self-test `tools/wc3/selftest_spoiler_toggle.py`.
- **Enforcement:** automated

### WC3-HOTKEY-SCHEME-IS-A-CAMPAIGN-RULE: Hotkey scheme is a campaign rule

- **Rule:** Classic standard: Blizzard default hotkeys. A QWER layout is an optional campaign rule, stated in the campaign design note and used consistently in every chapter.
- **Why:** Hotkeys changed between chapters of one campaign.
- **Verify:** Checks: `check_button_layout`. Button-layout check covers positions; the scheme is manual.
- **Enforcement:** partial

### WC3-ITEMS-DO-NOT-BOOST-ABILITIES: Items do not modify hero abilities by default

- **Rule:** Items must not change or strengthen a hero's abilities unless that is a deliberate campaign-wide rule stated in the campaign design note.
- **Why:** An item that doubled one ability made a hero trivialise a chapter.
- **Verify:** Checks: `check_item_usefulness`. Item-usefulness check lists item effects; the rule itself is manual.
- **Enforcement:** partial

### WC3-SCORESCREEN-ART: Score screen icons and art are valid

- **Rule:** Custom races and heroes have valid score-screen icons and art; no green missing textures anywhere in the HUD.
- **Why:** The score screen showed green squares for a custom race.
- **Verify:** Checks: `check_scorescreen_icons`. Score-screen icon check.
- **Enforcement:** automated

### WC3-TRIGGERS-EDITABLE-IN-THE-EDITOR: Map code stays editable in the trigger editor

- **Rule:** Trigger and ability code is plain JASS that the user can open and edit in the World Editor trigger editor, not only the compiled output of an external language.
- **Why:** Code generated only by an external toolchain could not be maintained in the editor.
- **Verify:** Manual: open the map in the World Editor.
- **Enforcement:** manual

### WC3-EDITOR-OPENS-CLEANLY: A delivered map opens in the target editor without errors

- **Rule:** A map that runs in game but shows errors when opened in the World Editor is not cleanly delivered. The forge builds the TFT 1.31 map format (`w3i` version 25, 1.31 object data and doodad strings). Keep delivered maps within that format unless the Design Note declares `TARGET_VERSION: <version> :: <reason>` for a deliberately newer target, and name the target version in the delivery report. If the user reports editor errors (missing `WESTRING_DOOD_*` strings, unknown database fields, environment map failures), treat the map as not cleanly delivered and check the file versions and object data against the declared target.
- **Why:** A delivered multiplayer map ran in game, but opening it in the editor produced many missing doodad strings, unknown database fields and a tileset environment map failure, because it carried newer-generation data than the editor understood.
- **Verify:** `w3i` version and object-data files match the declared target; user report of editor errors is handled as a delivery defect.
- **Enforcement:** manual

### WC3-END-DIALOGS-HUMAN-PLAYERS: End dialogs only for human players who are playing

- **Rule:** At the end of a multiplayer match, call the victory or defeat dialog (`CustomVictoryBJ`, `CustomDefeatBJ`) only for human players who are actually playing. A loop over slots, or a `ForForce` enumeration, must skip computer slots and slots that are not playing: require `GetPlayerController(...) == MAP_CONTROL_USER` and `GetPlayerSlotState(...) == PLAYER_SLOT_STATE_PLAYING` before the dialog call.
- **Why:** A multiplayer end sequence looped over every team slot and called the victory or defeat dialog regardless of controller or slot state. The stats screen then threw the local player out.
- **Verify:** Checks: `check_end_dialogs`. Flags `CustomVictoryBJ`/`CustomDefeatBJ` in a slot loop or `ForForce` callback that lacks both guards. Selftest: `python3 tools/wc3/check_end_dialogs.py --selftest`.
- **Enforcement:** automated

### WC3-TESTMAP-HINTS-AND-STAGE-DRIVE: Always pass hints to the race test generator and cover every phase

- **Rule:** Whenever generating a unit/ability test map with `tools/wc3/race_testmap/gen_testmap.py`, always pass `--hints <hints.json>` for custom abilities and inspect the printed `PLANNED TESTS` mode/order/metrics table before delivery so no active ability on a non-stock base silently falls back to `PASSIVE`. For staged or phase-chain missions, ship a complete `.ttdrive.j` stage drive walking every phase through the real mission tick functions before running delivery trigger tests.
- **Why:** Running `gen_testmap.py` without an existing hints file planned active abilities on non-stock bases as `PASSIVE` (mode 6) so they were never cast; an incomplete stage drive left late phases, quests and victory unreached.
- **Verify:** Checks: `check_quest_stage_drive`, plus `gen_testmap.py` warns when `--hints` is omitted (and names any sibling `*hints*.json`) and prints the full planned mode/order/metrics table; `plan.py` errors on silent active-as-PASSIVE bases (issue #50).
- **Enforcement:** partial

### WC3-TESTMAP-INSPECTABLE-UNITS: Auto and unit test maps allow selecting units for inspection

- **Rule:** Generated auto trigger tests and unit/ability test maps must let the observer click and select units to inspect name, stats, abilities and buffs when the map is visible. Do not disable selection or wipe the observer's selection every tick in visible mode; in race test maps remove only the single checked unit (`SelectUnitRemoveForPlayer`) when ending a selection check rather than calling `ClearSelectionForPlayer`. Keep spoiler-protected black screens non-selectable while hidden. Note honestly that JASS cannot tell player orders from script orders on Player 0's own units without risking breaking mission triggers, so the visible-mode hint asks the observer to inspect without issuing orders.
- **Why:** Repeated `EnableSelect(false)` and `ClearSelectionForPlayer` every 0.03 s prevented observers from inspecting any unit in trigger tests, and race tests wiped manual clicks after each check.
- **Verify:** Manual check in game after revealing with `-spoiler` (and re-hiding with a second `-spoiler`) / visible unit test maps, plus static assertions in `tools/wc3/selftest_audit_fixes.py` and `tools/wc3/selftest_spoiler_toggle.py`.
- **Enforcement:** manual

### WC3-FASTFORWARD-DEFEAT-TIMERS: Fast-forward distinguishes phase timers from defeat deadlines

- **Rule:** In the main run of a mission trigger test, before victory, fast-forward expires phase timers but does not expire long defeat timers (original duration over 10 mission seconds) that the player is meant to beat. Those timers continue on the test clock. Short delayed defeats and fast-forward in the defeat run and after victory remain unchanged. A drive file may override the classification with `TT_PROTECT_TIMER <callback> :: <reason>` or `TT_PHASE_TIMER <callback> :: <reason>` comments when a dynamic callback is not recognized or a phase timer defeats the player only in a side branch. See `docs/mission-trigger-test.md`.
- **Why:** Fast-forwarding a mission-length defeat timer between stage drives ended the main test in defeat and made victory unreachable, although the mission itself was winnable.
- **Verify:** Checks: `check_fastforward_timers`. Fails when the generated fast-forward expires a protected defeat timer before victory, fails to expire a phase timer, or contains an invalid drive declaration. Selftest: `python3 tools/wc3/selftest_fastforward_timers.py`.
- **Enforcement:** automated

### WC3-STAGE-DRIVE-BUDGET: Stage drive budget must cover the whole phase chain

- **Rule:** In mission trigger tests with a `.ttdrive.j` stage drive, `TT_DRIVESTEPS` must be large enough to walk the entire phase chain (or each drive step must advance a complete phase). `gen_trigger_test.py` auto-sizes `TT_DRIVESTEPS` from the drive file (minimum 32, override with `--drive-steps N`). If the drive hits `TT_DRIVESTEPS` before reaching `gTTDriveDone`, victory or defeat, the harness must report a distinct `BUDGET EXHAUSTED` failure instead of silently stopping and letting late quests fail as broken mission logic.
- **Why:** A hardcoded 12-step budget ran out partway through a long multi-phase mission, producing misleading failures on late quests, timers and victory that had never been reached.
- **Verify:** Static assertions on `gen_trigger_test.py` (`estimate_drive_steps`, `--drive-steps`, `BUDGET EXHAUSTED`) in `tools/wc3/selftest_audit_fixes.py`.
- **Enforcement:** manual

### WC3-OBJ-BASE-ID-EXISTS: Every custom object orig/base id must exist in stock WC3 data

- **Rule:** Every entry in `war3map.w3a`, `war3map.w3u`, `war3map.w3t`, `war3map.w3b`, `war3map.w3d`, `war3map.w3h` and `war3map.w3q` must reference an `orig`/base id that exists in the corresponding stock WC3 data table (`abilitydata.slk`, `unitdata.slk`, `itemdata.slk`, `destructabledata.slk`, `doodads.slk`, `abilitybuffdata.slk`, `upgradedata.slk`, plus `*abilityfunc.txt`/`*unitfunc.txt`). A nonexistent base id silently leaves custom abilities at level 0 in game so casts never fire.
- **Why:** A custom ability built on a plausible-looking but nonexistent stock ability id passed delivery checks and failed in game with ability level 0 and rejected casts.
- **Verify:** Checks: `check_obj_base_ids`. Fails on any unknown `orig` id (supports v1/v2/v3 object data; emits `WATCH` when stock data is unavailable). Exemption: `OBJ_BASE_OK <id> :: <reason>`. Selftest: `python3 tools/wc3/check_obj_base_ids.py --selftest`.
- **Enforcement:** automated

### WC3-TESTMAP-POST-VICTORY-NO-STALL: No post-victory stall FAIL, true step upper bound, repeat collapse

- **Rule:** In generated mission trigger tests, reaching victory or defeat for the first time resets the watchdog clock, raises the limit for the outro/report phase and renames the active phase so the outro cannot falsely stall-fail as the previous hold step. Hold loops measure real elapsed game time via `gTTClock`, stage-drive waits exit immediately when victory fires, `TT_STEPS` is a true upper bound including stage-drive steps and final report checks, and consecutive identical `TT_Log` lines collapse with a repeat count so failures stay readable.
- **Why:** A mission run reached victory and then stall-failed in the outro at step 49 against a stated maximum of 47 steps because victory did not reset the watchdog, hold loops counted fixed ticks instead of elapsed time and `TT_STEPS` excluded drive/report steps.
- **Verify:** Static assertions on `gen_trigger_test.py` in `tools/wc3/selftest_audit_fixes.py`.
- **Enforcement:** manual

### WC3-LEVEL-CHAIN-STAGE-DRIVE: Level task-chain maps must ship a stage drive to victory

- **Rule:** Every level-based or staged mission whose required quest spans multiple levels, stages or a task chain must ship a sibling `<map>.ttdrive.j` stage drive (`TestStageDrive` + `TestStageRead`) that walks the hero through every level and real task tick function all the way to victory. Without it, MainRun cannot prove the victory path. (Complements `WC3-TESTMAP-HINTS-AND-STAGE-DRIVE` and `WC3-STAGE-DRIVE-BUDGET` from commit `d6bf47a`.)
- **Why:** A level-based task-chain map shipped without a `.ttdrive.j` drive file; MainRun ended with `OK 8 FAIL 2` with the required quest incomplete and victory unreached.
- **Verify:** Checks: `check_quest_stage_drive`. Fails (`quest_missing_stage_drive`) when a required wave-, phase-, stage- or level-chain quest lacks a valid sibling `.ttdrive.j` (bare "level" such as "Reach hero level 5" does not trigger FAIL). Exemption: `STAGE_DRIVE_OK <quest title or var> :: <reason>`.
- **Enforcement:** automated

### WC3-CONDITIONAL-CLEANUP-TIMERS: Conditional cleanup timers must expire every started cleanup

- **Rule:** A one-shot cleanup timer that starts only after a gameplay event or under a runtime condition (for example the death-fallback callback DF_Expire) must run for every cleanup it starts. Trigger tests track each such timer and report started, expired and pending counts, including the death-fallback counter gDFCount. Never started means no cleanup was needed and is reported as info. Started but not yet expired, or cancelled before expiry, is WATCH. Overdue or paused cleanup, or a registered death fallback without a cleanup start, is FAIL and blocks the trigger test. Fast-forwarding in the test keeps tracking the same cleanup. Unconditional timers and periodic timers keep the ordinary never-fired WATCH.
- **Why:** A generic never-fired WATCH for cleanup that was never needed hid genuinely stuck cleanups, and checking only whether a callback fired at least once hid a later stuck timer after an earlier cleanup had finished.
- **Verify:** Checks: `gen_trigger_test`. `tools/wc3/selftest_conditional_cleanup.py` executes generated JASS from good and bad fixtures and compiles the generated scripts with pjass; it runs in the PR gate.
- **Enforcement:** automated

### WC3-RACE-TEST-COVERAGE: Race test maps measure every custom unit, building and ability

- **Rule:** **Blocking:** Every custom race or custom-content test map is an isolated test arena, without a normal melee game, AI opponents or victory and defeat, and it does not end by itself; computer players only own dummy targets. It tests every custom unit, hero, building and ability, and every shared mechanic, with measured results: spawning and data, weapon damage, ability effects, and conditional mechanics in both states. Never hardcode PASS: compare each measured value with the current design and log PASS or FAIL with expected and measured values on screen and in the result file. Known bugs show as FAIL; WATCH, skipped and unexecuted tests are not passes. Provide a live progress display, a final summary and chat commands. The build fails and lists every untested object id unless the object has an allowlist entry with a specific reason. See [race test harness](../race-test-harness.md#every-custom-object-has-a-measured-test-wc3-race-test-coverage).
- **Why:** A test map built on a normal game, or one that tested only the latest changes, left custom objects untested, and a hardcoded pass hid real faults.
- **Verify:** Checks: `check_race_test_coverage`. The generator runs it before writing the map. The measured assertions and the in-game results are reviewed manually.
- **Enforcement:** partial

### WC3-NO-OPAQUE-AUTOTEST: No opaque observer autotest maps

- **Rule:** Do not ship opaque observer autotest maps in which the user cannot see what is being tested. Test maps must show their results visibly on screen; they may additionally write Preload logs to `CustomMapData`. A normal Warcraft III map writes no logs by itself. Check AI behaviour with the visible AI observation test `tools/wc3/ai_observation_test.py`, packed in the same delivery ZIP under `Tests/` as described in [campaign design](../wc3-campaign-design.md). Deliver the main map and the visible unit or race test map, together with the visible AI observation test when AI behaviour needs checking.
- **Why:** An opaque observer autotest map gave the user nothing visible to inspect.
- **Verify:** Manual review of the delivered test maps in game; AI decisions are checked in the AI observation test's on-screen results.
- **Enforcement:** manual
