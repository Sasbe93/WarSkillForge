---
name: wc3-classic-map-design
description: Use when designing the layout and flow of a Warcraft III map or mission with WarSkillForge - terrain and height levels, bases, gold mines and expansions, creep camps, doodads and scenes, paths and chokepoints, pacing, difficulty, quests and cinematics (general, campaign, multiplayer and fun maps).
---
# Warcraft III classic map design

**Before any action, clarify an ambiguous request (GEN-CLARIFY-REFERENT-SCOPE):** if it is unclear which variant, map, mission, sketch, build, file or scope the user means, ask one focused question naming the plausible options, plus "your choice" where delegation is appropriate, and wait; record the answer as CLARIFIED_SCOPE. Decide ordinary design details yourself. **Before building a new map or mission, offer a sketch (GEN-SKETCH-OFFER):** sketch first for approval, build directly, or "your choice". Record SKETCH_CHOICE; proceed without a sketch when the user declines or chooses direct build, and decide from layout risk without asking again when the user delegates.

Guide: `docs/wc3-map-design.md` (general, campaign, multiplayer, fun maps). Rules: `docs/rules/wc3-terrain-and-doodads.md`, `wc3-bases-and-resources.md`, `wc3-enemies-ai-and-difficulty.md`.

> **Examples are for learning, never for copying.** Do not copy layout, terrain, story, names, numbers or triggers from any example mission, note or case (good or bad). Take only the principle. Accidentally reusing a few general ideas is fine.

## Principles
- Organic terrain: several cliff levels with visible ramps, varied edges, landmarks, no tile squares, no straight shorelines, no large empty areas.
- Every reachable region has a reason to go there (camp, scene, objective, secret). Items come from creep drops, crates or rewards, not from open ground.
- Doodads have a purpose and a mix: vary types, sizes, density and grouping; never repeat a cluster or copy a previous mission's decoration. Trees are harvestable and reachable near the base.
- Use fences only to dress a specific enclosure with an owner, a purpose and a visible opening, never to mark map boundaries, line paths or separate generic zones. Vary other boundaries with hedges, walls, trees, rocks, ditches or buildings. `check_fence_budget` blocks campaign and mission maps over the map or quarter budget unless the Design Note declares the enclosures; ranked and custom town maps can declare a town theme. See `docs/rules/wc3-fences.md`.
- Bases and mines: the main has a free build area, mines have their back to a blocker, minimum mine distances hold, enemy bases are not always raised with one choke.
- Creeps: camps have real behaviour in the script, face outward and stand at sensible distances.
- Pacing: first contact early, pressure from two sources, difficulty matched to the chapter position.

## Check yourself
Preview top-down (no square patches, no repeated clusters), then `bash tools/wc3/run_all_checks.sh MAP` (terrain, doodad, edge, creep and path checks). Rule IDs and the checks that enforce them: `docs/rules/traceability.md`. Worked failure cases: `examples/good-vs-bad/`.
