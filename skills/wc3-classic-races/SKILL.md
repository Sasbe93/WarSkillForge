---
name: wc3-classic-races
description: Use when designing a complete new classic-style (Warcraft III-like) custom race with WarSkillForge - mission-independent full tech tree, concept, roster, casters, model and voice per unit, heroes, test harness.
---
# Classic custom races for Warcraft III

Guides: `docs/wc3-custom-races.md`, `docs/custom-race-techtree.md`, `docs/race-test-harness.md`. Data: `data/wc3/tech/` (stock tech trees as reference).

> **Examples are for learning, never for copying.** Do not copy layout, terrain, story, names, numbers or triggers from any example mission, note or case (good or bad). Take only the principle. Accidentally reusing a few general ideas is fine.

## Order of work
1. Concept first: identity, playstyle, what it is not.
2. Tech tree skeleton, tier gating, roster, upgrades; a race is mission-independent (a chapter restricts it with `TECH_LEVEL:`).
3. Every custom unit: model, voice, ability review (`tools/wc3/ability_review/`).
   Every custom unit, hero and building needs its own generated BTN/DISBTN icon, similar to its stock base model and fitting the race; review large/64/40 px montages and run `tools/wc3/check_custom_race_icons.py` (WC3-CUSTOM-RACE-ICONS).
4. Race principles: visually distinct units, no transports unless designed, hero glow and speakers.
   Review the race concept and visuals with `docs/wc3-custom-races.md` (Race concept review) and run `python3 tools/wc3/check_race_content.py <map>`.
5. Data format and checks (`check_custom_race_design.py`, `check_custom_race_inheritance.py`, `race_fairness.py`).
6. Automated test map (`tools/wc3/race_testmap/`): the player only watches, every ability gets a challenge first.

## Tech-tree PDF with Tech-Tree-Maker (optional install)
- When a user asks for their own custom race, offer to install the optional **Tech-Tree-Maker** CLI PDF export (`tools/techtree-maker/`, `npm install`; never install without explicit yes).
- Build the custom race's tech tree with Tech-Tree-Maker during the race-design step (before ability review and unit test) and deliver it as a **PDF** (`races/<name>/techtree_<name>.pdf`, kept in sync with the effective object data). Always deliver PDF (not PNG/image).
- If the user declines installation, state clearly that CLI PDF export is not installed rather than falling back silently to a markdown table only.

## Attachment dressing

- Attachment dressing (WC3-ATTACHMENT-DRESSING): use `objdata.attachment_ability()` with one ability per attachment, on units, heroes and every stock-model building of a dressed race. Look up the model's points and compare candidates with `tools/wc3/derive_showcase.py --attachments`; see `docs/wc3-attachment-dressing.md`. Run `python3 tools/wc3/check_attachment_dressing.py <map>`.

## Hybrid models and visual review

Choose per object between hybrid modelling (an imported or stock model combined with other models, attachments and
tint), attachment dressing only and a custom model. Differentiate the dressing of each building and unit. Before
delivery, inspect every model with all of its attachments in a 3D viewer, compare it with the concept and record the
review (WC3-HYBRID-MODELS, `docs/wc3-hybrid-models.md`, `tools/wc3/check_model_visual_review.py`).
