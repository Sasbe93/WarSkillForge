# Attachment dressing for units, heroes and buildings

Use attachment dressing to give a custom unit, hero or building that reuses a Warcraft III model a fitting race look
without importing a new body: for example reeds, bones, crystals or water effects that match its custom icon
(rule WC3-ATTACHMENT-DRESSING).

## Before you start

- **Works:** a hidden dummy-aura ability shows one model permanently at a named attachment point of the owner's model.
  It works for units, heroes and buildings in the classic editor data.
- **Works only on some models:** the Blood Mage Sphere abilities `Asph` and `Asp1`–`Asp6` use `sprite,first`,
  `sprite,second` and further sprite points. The Blood Mage has three of them; most normal units have none.
  Do not use Sphere as a general attachment method.
- **Not usable for this:** item-bonus abilities such as `AId1` do not display Art - Target in game (see the hero-glow notes).
- If the decoration must change the body's shape, or must appear in every view, use an imported model with the decoration
  built into it (`docs/wc3-custom-models.md`).

## Recipe

1. Choose the visual theme of the race and the attachment models. Use stock models or properly imported, licensed models
   (`tools/wc3/model_import.py`).
2. List the attachment points of the actual model:

   ```bash
   python3 tools/wc3/check_attachment_dressing.py --points hfoo
   python3 tools/wc3/check_attachment_dressing.py --points h0B1 --map output/MyMap.w3x
   ```

3. Create **one ability per attachment**, each with its own unused ability id, and append the ids to the owner's
   **normal abilities** `uabi`. This also applies to heroes: never put a dressing ability into `uhab`, where it would
   take a hero skill. Two owners may share an ability only when the model and the point are the same and the point exists
   on both models.

   ```python
   import sys
   sys.path.insert(0, 'tools/lib/wc3')
   import objdata

   unit_attachment = objdata.attachment_ability(
       r'SharedModels\bones1.mdl', 'chest', new_id='A0A1', host_model='hfoo')
   hand_attachment = objdata.attachment_ability(
       r'war3mapImported\Reeds.mdx', 'hand,left', new_id='A0A2', host_model='hfoo')
   hall_attachment = objdata.attachment_ability(
       r'war3mapImported\Reeds.mdx', 'origin', new_id='A0B1', host_model='htow')

   units = [
       ('hfoo', 'h0U1', objdata.attach_abilities({}, [unit_attachment, hand_attachment], base_id='hfoo')),
       ('htow', 'h0B1', objdata.attach_abilities({}, [hall_attachment], base_id='htow')),
   ]
   w3a = objdata.write('ability', [unit_attachment, hand_attachment, hall_attachment], levels=True)
   w3u = objdata.write('unit', units)
   ```

   Writing `uabi` replaces the whole inherited list. `attach_abilities()` starts from the existing `uabi` or from the
   base unit's stock list, so abilities such as resource return, repair and building functions are kept. For an imported
   host model pass its bytes as `host_data=`.

   In the World Editor the same recipe is: create an ability based on Slow Aura - Tornado (`Aasl`), set Art - Target
   (`atat`) to the model, Target Attachment Count (`atac`) to 1 and Target Attachment Point 1 (`ata0`) to the point;
   set movement and attack factors to 0, Area of Effect to 1, Buffs to empty and Targets Allowed to none; set Button
   Position (Y) to -11. The checker identifies general dressing abilities by the editor suffix `ansf` = `(attachment)`.

4. Compare the candidates in the showcase below before adopting them into a race.
5. Run `python3 tools/wc3/check_attachment_dressing.py output/MyMap.w3x`.

## Attachment points per model class

Write points in lower case and separate modifiers with commas, as the stock ability data does: `chest`, `hand,left`,
`hand,right`, `sprite,first`. The model itself names the same point `Hand Left Ref`; do not write `Ref` into the object data.

The following counts come from 531 classic stock models. A model can belong to more than one class when several unit
types share it. These are frequencies, not guarantees: always look up the actual model.

| Model class | Models | Typical points | Check before using |
|---|---:|---|---|
| Normal units (136) and creeps (192) | 328 | `origin`, `overhead`, `chest`, `hand,left`, `hand,right`, `head`; usually `weapon` | Most have no sprite points. Ships, siege engines and a few vehicles do. Some creatures lack hands or a chest point. |
| Heroes | 46 | `origin`, `overhead`, `chest`, `hand,left`, `hand,right`, `head`, `weapon` | Only the Blood Mage and Kael'Thas models among the inspected heroes have `sprite,first` to `sprite,third`. Mounted heroes also have `chest,mount` and similar points. |
| Buildings | 159 | `origin` and `overhead` (127), `sprite,first` and `sprite,second` (140) | Only 10 have `chest`; do not use `chest` on a building unless that building lists it. Later sprite points become less common. Some decorative buildings have only sprite points. |
| Imported models | — | Read directly from the MDX or MDL in the map | Add the points when building the model (`docs/wc3-custom-models.md`). |

Bare `hand` can match the left or right hand; name the side you want. `origin` is at the base of the model, `overhead`
is above it, and points such as `chest` and `head` follow the animation.

## Buildings

When a custom race dresses stock-model objects, dress **every** building of that race that uses a stock model: town
halls of every tier, the altar, production buildings, supply buildings, towers, shops, research buildings and alternate
forms such as uprooted trees. Use the same materials or motifs as the building's custom icon. A hero glow does not count
as building dressing. Give each upgrade tier and alternate form its own attachment abilities and check each form's model.
A common motif may recur, but vary the attachments per building and unit; `tools/wc3/check_model_visual_review.py`
fails when three or more buildings, or three or more units and heroes, use the same set (WC3-HYBRID-MODELS).

Put `race_<name>.json` next to the map. If any object of that race uses a dressing ability, the checker audits every
building in the race. Set `"attachment_dressing": true` in the race JSON to require the audit even when no dressing has
been added yet. A building with its own imported model passes this audit because its design is part of that model.

Without a race JSON, or to require dressing for specific units and heroes as well, declare the objects in
`Design_Note_<map>.md`:

```text
ATTACHMENT_DRESSING h0U1,h0B1,h0B2 :: reeds and bones matching the marsh icons
```

An explicit declaration requires an attachment on every listed object.

## Scale and team colour

- The object editor has no separate scale, rotation or offset for the Target Art of an ability. Choose a smaller or larger
  model, or import a resized and repositioned copy. Changing the unit scale (`usca`) also changes the unit, so do not use it
  to fit one decoration.
- `BlzSetSpecialEffectScale`, `BlzSetSpecialEffectOrientation` and `BlzSetSpecialEffectColor` change script effects only
  in game versions that provide them. They are not available to a classic map that uses only editor abilities.
- Team colour comes only from the attachment model's own replaceable textures: ReplaceableId 1 (team colour) and
  ReplaceableId 2 (team glow). An attachment with fixed textures keeps those colours for every owner. Check the result
  in game before relying on a tint to recolour an attachment.
- View every candidate owned by two different players. Keep the owner's team colour readable, and keep a hero's separate
  hero glow.

## Portraits

- Many units show a separate `<Name>_Portrait` model in the portrait window, which has its own camera and can have
  different attachment points. Icons are separate images and never change because of an attachment.
- Do not assume that an attachment is visible in the portrait. Select the object in the showcase and look at its portrait.
  If the decoration is essential to the character, build it into both the unit model and its portrait model. Make the
  custom icon show the same motifs by editing the icon itself.

## Death, revival and transformations

- An editor ability belongs to the unit type, so every newly trained, built, summoned or created instance receives it.
  The aura-based method is also used for hero glow, which survives hero death and revival.
- Check in the showcase: kill a dressed unit and watch its death; revive a dressed hero; build a dressed building from
  its construction start; upgrade a building; and transform alternate forms. Record what you saw. The visual result
  during death, construction and revival has not been verified in game for this general recipe.
- When a transformation or upgrade changes the unit type, give the resulting type its own attachment abilities.
  A newly created replacement unit does not copy abilities that a script added to the old one.
- Script effects from `AddSpecialEffectTarget` must be created for pre-placed units and for every unit created later,
  and must not be duplicated when the script runs again. Prefer the editor ability.

## Showcase before adopting attachments

Build a candidate map with the proposed units, heroes and **all** buildings, then derive a comparison map:

```bash
python3 tools/provenance.py add-prompt --map output/AttachmentShowcase.w3x --agent "<agent>" --model "<model>" --text "Compare attachment candidates"
python3 tools/wc3/derive_showcase.py output/Candidates.w3x --out output/AttachmentShowcase.w3x \
    --name "Attachment Comparison" --description "Compare original and dressed units, heroes and buildings." \
    --players "1 player (inspection)" --attachments
```

Without `--model`, the map contains every object of the adjacent race JSON, or otherwise every dressed object and every
custom building. Repeat `--model <id>` to select particular candidates. To show several candidates for the same unit,
create one candidate unit id per variant. The generator refuses a candidate map that fails the attachment check.
`python3 tools/wc3/check_attachment_dressing.py output/Candidates.w3x --showcase output/attachments.json` writes only the
relative layout as JSON.

Layout:

- Each row shows the original stock object on the left and the dressed candidate on the right, both facing the default
  camera (270 degrees). Units and heroes are in the southern rows, buildings in the northern rows.
- Every object reserves at least its pathing footprint (the numbers in `PathTextures`, one cell = 32 world units) and its
  scaled collision size, with a minimum of 128 world units for units and 256 for buildings. The two objects of a pair and
  consecutive rows leave at least 256 world units between these reserved areas.
- The whole area must be dry and flat and free of existing objects. If it does not fit, use a larger source map or split
  the comparison into several maps.
- Objects belong to player 1 so that their portraits and command cards can be inspected. The map otherwise follows
  WC3-INSPECTION-SHOWCASE: pre-placed objects, doodads, daylight and no fog.

Look at the showcase at the normal camera distance and zoomed in. Check for floating or buried attachments, hidden
command buttons, portraits, team colours, and the death and construction sequence. Note the adopted candidates in the
design note, correct anything that looks wrong, and remove unused candidate objects from the delivered map.

## Recording distinguishing attachments

`tools/wc3/check_unique_visuals.py` accepts a recorded attachment as the difference between variants that share a model.
In `visual_variants.json`, list each `[point, model]` pair under the variant's `attach`. The recorded pair must exist
either in a normal ability (`uabi`) of that variant or in the race script section for that variant. Registering an
attachment that is not present in the data fails. The other requirements of that check still apply.
