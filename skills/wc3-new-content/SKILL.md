---
name: wc3-new-content
description: Use when designing or building individual NEW Warcraft III custom units, buildings or heroes with WarSkillForge (for a mission or for an existing race, not a whole race) - role fit, ability review, model and voice, hero rules, checks and test map.
---
# New Warcraft III units, buildings and heroes

For Blender viewing, texture inspection, previews, measurements, import and export, follow the [Blender workflow](../../docs/blender-workflow.md).

Guide: `docs/wc3-new-units.md`. Rules: `docs/rules/wc3-heroes-abilities-and-units.md`. Review sheet: `tools/wc3/ability_review/CHECKLIST.md`.

> **Examples are for learning, never for copying.** Do not copy layout, terrain, story, names, numbers or triggers from any example mission, note or case (good or bad). Take only the principle. Accidentally reusing a few general ideas is fine.

## Order of work
1. Role fit: what gap does the new object fill in its race or mission? Tech tree placement.
2. Ability review with the checklist: purpose fit (damage, autocast, cooldown, targeting), mana check, no duplicate buttons, no hidden-helper leaks.
3. Model and voice: new models mean imported models; a voice soundset of the same race or creep family; visually distinct from siblings; heroes follow the hero rules (glow, voice, revive, training). Before adding imported models, tell the user the map size limits and budget (`WC3-MODEL-SIZE-BUDGET`, `docs/wc3-custom-model-size-budget.md`). To build or convert an animated custom unit model, follow `docs/wc3-custom-models.md` (WC3-CUSTOM-MODEL-BRIEFING, WC3-CUSTOM-MODEL-RIG, WC3-CUSTOM-MODEL-ANIMATION, WC3-CUSTOM-MODEL-VALIDATION). Keep symmetric custom models symmetric in every form or mode change and held alternate pose, unless the design explains and documents the asymmetry (WC3-CUSTOM-MODEL-MODE-SYMMETRY).
   - Attack sounds (WC3-ATTACK-SOUNDS): give every enabled attack a fitting launch or swing sound and a separate impact sound. Set `ucs1`/`ucs2` for melee and bouncing attacks, and `ua1m`/`ua2m` for projectiles. Run `python3 tools/wc3/check_attack_sounds.py <map>` and listen in game.
4. Tooltips and icons in stock style; no green icons.
5. Ask the user how new content gets tested before building (README "Ask the user how new content gets tested").
6. Test map via `tools/wc3/race_testmap/gen_testmap.py` (`docs/race-test-harness.md`), then the mission checks.

Abilities that a unit gains must be introduced; a unit never suddenly has abilities the player has not been told about (`check_ability_novelty.py`).

## Attachment dressing

- Attachment dressing (WC3-ATTACHMENT-DRESSING): use `objdata.attachment_ability()` with one ability per attachment, on units, heroes and every stock-model building of a dressed race. Look up the model's points and compare candidates with `tools/wc3/derive_showcase.py --attachments`; see `docs/wc3-attachment-dressing.md`. Run `python3 tools/wc3/check_attachment_dressing.py <map>`.

## Hybrid models and visual review

Choose per object between hybrid modelling (an imported or stock model combined with other models, attachments and
tint), attachment dressing only and a custom model. Differentiate the dressing of each building and unit. Before
delivery, inspect every model with all of its attachments in a 3D viewer, compare it with the concept and record the
review (WC3-HYBRID-MODELS, `docs/wc3-hybrid-models.md`, `tools/wc3/check_model_visual_review.py`).
