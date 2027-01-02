# Pre-build checklist

Tick every line before you build a map. Each line points to the rule docs in `docs/rules/`.

- [ ] Ambiguous intent, referent or scope was clarified with one focused question before acting, and the answer is recorded as CLARIFIED_SCOPE (GEN-CLARIFY-REFERENT-SCOPE).
- [ ] For a new map, the user was offered a sketch, a direct build or "your choice"; SKETCH_CHOICE records the result, and any chosen sketch was approved (GEN-SKETCH-OFFER).
- [ ] I read `AGENTS.md`, `docs/quality-bar.md`, `docs/rules/general.md` and the Warcraft III rule files.
- [ ] I build only what was asked; any extra idea goes into the report as a proposal (GEN-BUILD-ONLY-WHAT-WAS-ASKED).
- [ ] The design note exists from `templates/Design_Note_template.md` with TARGET_DURATION, POWER_BUDGET, FIRST_CONTACT and
      VARIETY filled with concrete values of this map.
- [ ] The enemy is clearly stronger than the player and owns more than one base or outpost (GEN-ENEMY-HAS-OUTPOSTS).
- [ ] The first fight comes before the main objective can be done (GEN-FIRST-CONTACT-BEFORE-COMPLETION).
- [ ] Character bible per recurring speaking character (trait, want, fear/flaw, relationship, speech
      fingerprint incl. never-says, tone, moments, arc), a `PERSONAL_STAKE:` line for this chapter with a
      beat where the stake changes, varied speakers per scene (secondary characters speak where they have
      something at stake), and continuity from earlier chapters; a recurring antagonist where the campaign
      has one (GEN-MEMORABLE-CHARACTERS).
- [ ] Terrain plan: several height levels with ramps, varied organic edges, landmarks, no large empty areas, a tileset
      that differs from the previous mission.
- [ ] Player start position chosen from the mission design (top, middle or a clock position are as valid as bottom),
      declared as `START_POSITION: <sector or clock position> :: <design reason>`, different from the previous
      chapter's sector, with enemy bases, expansions and objectives placed relative to it (GEN-VARY-START-POSITION).
- [ ] Every objective, timer, hazard and special building is introduced in the story before the player meets it.
- [ ] Voice lines are planned for every spoken line, with delivery notes; dialogue never overlaps.
- [ ] Difficulty levels are planned with concrete wave sizes per level; the hardest level is winnable.
- [ ] Things that exist in the world are pre-placed; only arrivals are spawned, from a visible source.
- [ ] The prompt is logged in the provenance record before the first build.
- [ ] Design coherence lines are planned in the Design Note: `SYSTEM_VALUE:`, `RESCUE_BUDGET:`, `CHOICE_INTEGRITY:`, and `MAIN_BASE_RESERVE:`.
- [ ] Every custom hero has a distinct displayed name and an intentional weapon range/type (INT/caster melee heroes warn unless justified with `HERO_ARCHETYPE_OK`).
- [ ] Enemy classes (air, invisible, heavy armor, casters) have reachable player counters planned before first contact.
- [ ] Every claimed sacrifice or branching choice is checked for bypasses so dialogue, quest text, and difficulty agree.
- [ ] Map structure evaluated explicitly (separated levels vs connected world vs campaign chapter vs multiplayer variant); asked the user if ambiguous (GEN-EVALUATE-MAP-TYPE-FIRST).
- [ ] For real-world/template-based places (zoo, suburb, coast, village), reference traits are researched and listed in the Design Note; urban/suburban areas plan street grid, frontage, sidewalks, lamps, hedges/fences and interiors (WC3-TEMPLATE-PLACE-REFERENCE-FIRST, WC3-URBAN-TERRAIN-GUIDE, WC3-SUBURBAN-STREET-AND-INTERIOR).
- [ ] Named character models match age, humanity, silhouette, clothing and held items; imports planned if stock models fail (WC3-CHARACTER-MODEL-FIT).
- [ ] Every custom or modified attacking unit has a planned launch or swing sound and a separate fitting impact sound for each enabled attack; replacement models preserve attack sound events (WC3-ATTACK-SOUNDS).
- [ ] Decorative attachments use points that each unit, hero and building model has, include every stock-model building of a dressed race, and were compared side by side before adoption (WC3-ATTACHMENT-DRESSING).
- [ ] For own campaign/mission content, the user was asked which model sources are acceptable (multi-select: stock / reimported composed / reimported optimized / externally imported / newly self-made / all / your choice) and the answer is recorded as `MODEL_SOURCE:` in the Design Note (GEN-MODEL-SOURCE).
- [ ] Each custom unit, hero and building has a planned appearance: hybrid (imported or stock model combined with other models, attachments and tint), attachment dressing only, or a custom model; the dressing differs per object (WC3-HYBRID-MODELS).
- [ ] Story maps with distinct areas/phases plan original, seamless, size-mindful music loops ducked under voices (WC3-STORY-MUSIC-LOOPS).
- [ ] Mixed habitat ground tiles (if any) are declared with `MIXED_TILE_OK <TILE_ID> :: <reason>` within the 16-tile cap; cliffs remain main-tileset stock (WC3-MIXED-HABITAT-TILESET).
- [ ] For strictly separated level-based maps, each level defines distinct ground, water, buildings and a recognizable landmark silhouette matching its story place (no uniform brown discs) (WC3-DISTINCT-LEVEL-BIOMES).
- [ ] Every idea or approach the user proposed got a feasibility briefing before building: hard limits, what works, partial options with trade-offs, realistic alternatives; the user chose when it was not fully supported (GEN-IDEA-FEASIBILITY-BRIEFING, "Known limits" pointers in `docs/rules/general.md`).
- [ ] Every area the agent has not done before (for example portrait cameras and frame aspect, sound/voice data wiring, a new file format, a funmap genre) was researched before building: stock files and data, editor and format docs and community references inspected and concrete values noted; an own comparison against the reference designed; findings written as rules and checks before or while building; only then built, with unverified engine behaviour stated as untested (GEN-RESEARCH-BEFORE-BUILDING).
- [ ] For a custom-built unit model, the user was told the SD/HD, triangle, texture and map size limits; the rig was audited against the mesh with bend tests before animating (`docs/wc3-custom-models.md`; WC3-CUSTOM-MODEL-BRIEFING, WC3-CUSTOM-MODEL-RIG).
- [ ] Planned form and mode changes of a custom model preserve a symmetric body's left/right symmetry in both transitions and in held alternate poses; every designed asymmetry and its reason is recorded in the Design Note (WC3-CUSTOM-MODEL-MODE-SYMMETRY).
- [ ] If I use Blender to view, build or measure a model, texture or map, I read the [Blender workflow](../blender-workflow.md), chose a Blender version and add-ons that work together, and planned the render time, disk use and target camera aspect.
- [ ] Restoring a unit or building to stock size is planned for every size-related field together (WC3-RESTORE-ALL-SIZE-FIELDS); custom attacking units keep the stock ability to force-attack own and allied targets (WC3-FORCE-ATTACK-FRIENDLY).
- [ ] Internal helper buffs are planned as hidden; every visible buff has a planned name, tooltip and icon (WC3-BUFF-DISPLAY).
- [ ] Custom food and resource displays are planned to match the stock UI; the shown food maximum is capped at the food maximum (WC3-FOOD-DISPLAY-CAP).
- [ ] Every morph, upgrade and scripted replacement target has a planned valid model and an in-game unit test (WC3-MORPH-TARGET-MODEL).
- [ ] Every building morph, upgrade and scripted replacement is planned to keep the previous building's production, research and tech unlocks, with Dependency Equivalents (udep) and shared equivalents such as TWN1 (WC3-MORPH-KEEPS-UNLOCKS).
- [ ] Every custom race has its race_*.json planned beside the map for the inheritance and icon checks (WC3-CUSTOM-RACE-PACKAGE, WC3-CUSTOM-RACE-ICONS).
- [ ] Planned: upgrade tooltips name the units that actually have the upgrade (WC3-UPGRADE-TOOLTIP-RECIPIENTS).
- [ ] Planned: custom combat units and their alternate forms receive the intended attack and armor upgrades (upgr), and those upgrades have matching effects, classes and per-level icons (WC3-COMBAT-UPGRADE-LINES).
- [ ] Planned: hotkey colour codes preserve the name (WC3-HOTKEY-COLOUR-TEXT).
- [ ] Planned: every imported model and icon is used (WC3-IMPORTS-USED).
- [ ] Planned: decorative attachments also reach later units (WC3-ATTACHMENTS-LATER-UNITS).
- [ ] Planned: channel abilities have a scripted effect (WC3-CHANNEL-SCRIPTED-EFFECT).
- [ ] Planned: tooltip numbers match the data at every level (WC3-TOOLTIP-NUMBERS).
- [ ] Planned: spell effects are not permanent decoration (WC3-NO-SPELL-EFFECT-DECORATION).
- [ ] Planned: each main-hall tier looks different (WC3-MAIN-HALL-TIERS-DISTINCT).
- [ ] Planned: the custom race has distinct silhouettes through imported models or permanent physical attachments (WC3-RACE-DISTINCT-SILHOUETTES).
- [ ] Planned: the race theme is expressed in its mechanics, and each custom ability has a thematic twist (WC3-RACE-THEME-MECHANICS).
- [ ] Planned: every hero is selectable from tier 1, or each later unlock is documented as deliberate (WC3-HEROES-FROM-TIER-1).
- [ ] Planned: each hero has a distinct combat role (WC3-HERO-ROLES-DISTINCT).
- [ ] Planned: each hero ultimate has a distinct effect (WC3-HERO-ULTIMATES-DISTINCT).
- [ ] Planned: the race varies its effect types and avoids redundant abilities and upgrades; deliberate repetitions are documented (WC3-RACE-VARIED-EFFECTS).
- [ ] Planned: every effect and condition promised by a tooltip exists in the data or script (WC3-TOOLTIP-PROMISES).
- [ ] Planned: the race regeneration model is defined and consistent (WC3-CUSTOM-RACE-PACKAGE); ability power is compared with stock equivalents at every level (WC3-ABILITY-BALANCE).

- [ ] The isolated race or unit test map is planned to measure every custom unit, hero, building and ability; test maps will show their results visibly on screen and may additionally write Preload logs; AI behaviour will be checked with the visible AI observation test `tools/wc3/ai_observation_test.py`, to be delivered under `Tests/` per `docs/wc3-campaign-design.md` (WC3-RACE-TEST-COVERAGE, WC3-NO-OPAQUE-AUTOTEST).
