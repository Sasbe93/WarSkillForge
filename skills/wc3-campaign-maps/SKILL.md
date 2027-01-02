---
name: wc3-campaign-maps
description: Use when planning, building, fixing or delivering Warcraft III (The Frozen Throne) campaign missions (.w3x) or campaigns (.w3n) with WarSkillForge - campaign outline, chapter choice, design note, rule levels, heroes and tech per chapter, objectives and paths, cinematics, delivery gate.
---
# Warcraft III campaign maps

**Before any action, clarify an ambiguous request (GEN-CLARIFY-REFERENT-SCOPE):** if it is unclear which variant, map, mission, sketch, build, file or scope the user means, ask one focused question naming the plausible options, plus "your choice" where delegation is appropriate, and wait; record the answer as CLARIFIED_SCOPE. Decide ordinary design details yourself. **Before building a new map or mission, offer a sketch (GEN-SKETCH-OFFER):** sketch first for approval, build directly, or "your choice". Record SKETCH_CHOICE; proceed without a sketch when the user declines or chooses direct build, and decide from layout risk without asking again when the user delegates.

Entry point and mandatory order: `AGENTS.md` ("Mandatory" and "Campaign mission"). This skill only orients you.

> **Examples are for learning, never for copying.** Do not copy layout, terrain, story, names, numbers or triggers from any example mission, note or case (good or bad). Take only the principle. Accidentally reusing a few general ideas is fine.

## Do this, in order
1. Read `docs/lessons.md`, `docs/wc3-mission-rules.md`, `docs/quality-bar.md`, `docs/rules/` (index: `docs/rules/traceability.md`), `docs/checklists/pre-build.md`.
2. Campaign outline first (`docs/campaign-design-catalog.md`: gameplay patterns and story patterns, two separate lists), pick the chapter, then the design note from `templates/Design_Note_template.md`. Decisions: `docs/decision-logic.md`.
3. Guides: `docs/wc3-campaign-design.md` (rule levels, heroes, tech, objectives, paths, duration), `docs/wc3-map-design.md`, `docs/wc3-storytelling-cinematics.md`, `docs/wc3-world-editor-technical.md`.
4. Trace every objective path against the planned duration (`TARGET_DURATION:`, `OBJECTIVE_PATHS:`), block or justify shortcuts, give pressure two independent sources, restrict tech per chapter (`TECH_LEVEL:`).
5. Build with `tools/wc3/mission/wc3mission.py`; voice every story line (`docs/voice-delivery-markup.md`); campaign AI from `tools/lib/wc3/campaign_ai.py`.
6. Trigger test and AI observation test (`docs/mission-trigger-test.md`), `bash tools/wc3/run_all_checks.sh MAP`, opening review, self-review.
7. `python3 tools/deliver.py output/<map>.w3x`; deliver only its ZIP. Campaigns: gate every chapter, then `check_campaign_button_unlock.py` on the `.w3n`.

## Rules that decide most reviews
- Every campaign chapter declares its visual identity and the changes from the previous chapter in its design note before building (`VISUAL_TILESET`, `VISUAL_GROUND`, `VISUAL_DOODADS`, `VISUAL_LIGHT`, `VISUAL_WEATHER`, `VISUAL_CHANGES`). Run `python3 tools/wc3/check_chapter_identity.py <campaign folder>` and compare previews side by side. Only an intentional return to the same place uses `SAME_PLACE_OK: <returning chapter> :: reason` (`docs/wc3-campaign-design.md`).
- Vary the player start position between chapters (GEN-VARY-START-POSITION): choose it from the mission design (top, middle or a clock position are as valid as bottom), declare `START_POSITION: <sector or clock position> :: reason` in the design note, place enemies, expansions and objectives relative to it, and run `python3 tools/wc3/check_start_position.py <campaign folder>`. Only an intentional repeat uses `START_POSITION_REPEAT_OK: <later chapter> :: reason`.
- Pre-place the complete start state in `war3mapUnits.doo`. Only carryover, arrival and spawn units declared in the design note may be created by script at start (WC3-PREPLACED-START).
- When regenerating startup unit creation, include every tagged pre-placed unit and bind mission variables to the created units, never to placeholder globals (WC3-PREPLACED-UNITS, `tools/wc3/check_preplaced_units.py`).
- Four rule levels: fixed rules > mission design > campaign rules > classic standards (`GEN-RULE-LEVELS`).
- Things that exist in the world are pre-placed; only arrivals spawn, from a visible origin (`docs/rules/`).
- Enemy is clearly stronger and owns more than one base or outpost; the first fight comes before the main objective can finish.
- Rewards come from a visible in-world source (`REWARD_WHY:`); required objectives must feel required (`REQUIRED_WHY`).
- A new rule applies to future maps; never rebuild a delivered map unless asked (`docs/decision-logic.md`, section 6).

## Tools and checks
`tools/wc3/run_all_checks.sh`, `tools/wc3/check_objective_paths.py`, `check_objective_shortcuts.py`, `check_opening_review.py`, `quality_metrics.py`, `tools/deliver.py`. Full list: `docs/tools-overview.md`.

## Proof level
Static checks and simulations are predictions. Say what was not tested in the game.

## Death reactions when speakers are dead

Every scripted death reaction for a major unit or building needs an observable fallback if its speaker is dead or unavailable (narrator or unit-type line, plain text, quest change or minimap ping). Check: `tools/wc3/check_death_reaction_fallback.py` (rule `WC3-DEATH-REACTION-FALLBACK` in `docs/rules/wc3-story-cinematics-and-voice.md`).
