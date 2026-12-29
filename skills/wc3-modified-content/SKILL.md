---
name: wc3-modified-content
description: Use when changing EXISTING Warcraft III objects (stock or custom units, buildings, heroes, abilities, upgrades) with WarSkillForge - identity preservation, before/after diff, re-review, balance comparison, affected missions and regression test.
---
# Modifying existing Warcraft III content

For Blender viewing, texture inspection, previews, measurements, import and export, follow the [Blender workflow](../../docs/blender-workflow.md).

Guide: `docs/wc3-modifying-units.md`.

> **Examples are for learning, never for copying.** Do not copy layout, terrain, story, names, numbers or triggers from any example mission, note or case (good or bad). Take only the principle. Accidentally reusing a few general ideas is fine.

## Steps
1. Scope and permission: change only what was asked; list the objects touched.
2. Preserve identity: role, look, voice and tier stay recognisable; say what changes and why.
3. Write a before/after diff of every changed field.
4. Re-run the ability review for every changed ability.
5. Keep consistency across the tech tree, tooltips, upgrades and icons.
6. Compare balance against the stock or previous version.
7. List the missions and maps that use the object; they are affected.
8. Regression test with the race test map or the mission trigger test.

## Attack sounds

When changing a unit's model, weapon type, targets or enabled attacks, keep or add a fitting launch or swing sound and a separate impact sound for every enabled attack (WC3-ATTACK-SOUNDS). A replacement model must provide attack sound events if the previous model had them. Unchanged stock behaviour passes; modified attacks are checked. Run `python3 tools/wc3/check_attack_sounds.py <map>` before delivery and resolve every warning.

## Attachment dressing

- Attachment dressing (WC3-ATTACHMENT-DRESSING): use `objdata.attachment_ability()` with one ability per attachment, on units, heroes and every stock-model building of a dressed race. Look up the model's points and compare candidates with `tools/wc3/derive_showcase.py --attachments`; see `docs/wc3-attachment-dressing.md`. Run `python3 tools/wc3/check_attachment_dressing.py <map>`.
