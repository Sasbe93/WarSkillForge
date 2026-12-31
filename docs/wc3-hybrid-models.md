# Hybrid models and visual review before delivery

Rule: WC3-HYBRID-MODELS. Use the approach that fits each unit, hero or building; one race may use all three.

| Approach | How it works |
|---|---|
| Hybrid | Start from an imported model or a stock model and adapt it with other models or their parts, merged into the exported model or added as attachments, and with colour or tint. Tint is stored in the unit's uclr, uclg and uclb fields. |
| Attachment dressing | Keep a stock model and add permanent physical attachments ([attachment dressing](wc3-attachment-dressing.md)). |
| Custom modelling | Build or convert a complete model ([custom models](wc3-custom-models.md)). |

Imports still need the rating, licence and credits required by WC3-MODELS-RATED-AND-CREDITED and the recorded model source of GEN-MODEL-SOURCE (record a hybrid by the source of its base model and describe the added parts in the reason).

## Design each object

Choose a common race motif, then vary the parts and their placement for each building and unit according to its role.
Putting the same roots on every building reads as monotonous. Do not graft spell or buff effects onto a model as
permanent decoration: they look like temporary gameplay effects.

## Inspect every model

1. List the objects of the final map that need inspection:
   `python3 tools/wc3/check_model_visual_review.py output/MyMap.w3x --list`.
   This covers changed or imported models, changed tint or scale, decorative attachments, every object of an adjacent
   `race_*.json` that the map defines, and objects named in a `HYBRID_MODEL:` line.
2. Render each listed object with all of its attachments, using any 3D viewer that reads the models, for example
   Blender in headless mode ([Blender workflow](blender-workflow.md)). Use the normal game camera angle and
   one additional angle. Include every upgrade tier and alternate form, and inspect separately every attachment that a
   script creates, because the checker recognises only simple literal script grants.
3. Compare the renders on a labelled sheet with the concept: silhouette, proportions, floating or buried parts,
   attachment placement, colour and the differences between objects.
4. Save the images in the map's folder or a subfolder and add one line per object to `Design_Note_<map>.md`:

   ```
   MODEL_REVIEW: h0B1 :: renders/models.png :: 0123456789ab :: Reed roof and side crystals match the marsh town hall concept.
   ```

   Copy the twelve-character fingerprint printed by `--list`. It changes when the model, scale, tint or attachments
   change, and the old review then fails.
5. Run `python3 tools/wc3/check_model_visual_review.py output/MyMap.w3x`.

The checker fails when three or more buildings, or three or more units and heroes, carry exactly the same set of
decorative attachment models. Adding a different attachment or choosing different attachments distinguishes them;
changing only the tint or moving the same attachment does not. If related forms must keep identical dressing, name each
object and the concrete reason in that map's own design note:

   ```
   MODEL_DRESSING_REPEAT_OK: h0B1,h0B2,h0B3 :: These are the three transformation stages of one shrine.
   ```

A hybrid can be declared in the same note with `HYBRID_MODEL: <id,id> :: <base model and combined parts>`.
Only `Design_Note_<map>.md` counts for these records.

If stock textures or animations are unavailable, record that limitation in the review. Judge only silhouette,
proportions and attachment placement from a bind-pose or untextured render. A recorded review is not proof of
in-game appearance.
