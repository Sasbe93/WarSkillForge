# Imported files and model attachments

## Import registry

Every imported file in a Warcraft III map must be listed in `war3map.imp`. Otherwise icons can appear as green placeholders, models and textures can be missing, and the World Editor drops unlisted files when it saves the map. Campaigns use `war3campaign.imp`.

Only known map and editor files are exempt, such as `war3map.w3i`, `war3map.j`, `war3mapUnits.doo`, `war3mapSkin.w3u` and `war3mapMap.blp`. The list is exact: an arbitrary file whose name starts with `war3map` is still an import. MPQ archive-system files (`(attributes)`, `(listfile)` and `(signature)`) are ignored.

The registry contains a version (1), an entry count, and for each entry a flag byte followed by a NUL-terminated path:

| Flag | Meaning | Example entry | File in the archive |
|---|---|---|---|
| 13 (legacy 10) | Full custom path | `war3mapImported\BTNExample.blp` | `war3mapImported\BTNExample.blp` |
| 8 (legacy 5) | Relative to `war3mapImported\` | `BTNExample.blp` | `war3mapImported\BTNExample.blp` |

Use backslashes. The central writer `tools/lib/wc3/mpq.py` registers all imported files automatically during a normal build. `model_import.merge_imp()` and `style.add_imports()` register imports and keep existing entries. The race-pack injector template copies optional assets from an `imports/` folder and registers them. A raw repack (`raw=True`) writes the supplied files exactly as given, so it does not change the registry.

## Check and repair

```bash
python3 tools/wc3/check_imports_registered.py output/<map>.w3x
python3 tools/wc3/check_imports_registered.py output/<map>.w3x --fix-copy output/<map>_registered.w3x
python3 tools/wc3/selftest_imports_registered.py
```

The check blocks delivery of missions, ranked maps and bundled test maps. It also verifies that imported models, icons, textures and sounds referenced by object data, models and scripts exist. `--fix-copy` writes a new file and never overwrites the source or an existing file. It cannot recreate an asset that is missing from the archive.

## Attachments

- Check every attachment point against the base model's MDX attachment list. Buildings commonly have origin, overhead and sprite points but no chest point.
- Use physical models for permanent decorative attachments. Curse, aura, frost, plague and spirit effects read as spells or buffs. Ordinary spells and temporary scripted effects that are destroyed or timed may still use those effects.
- Do not put ground roots at origin or on the feet of flying units or workers.
- Write command icons as paletted BLP files with the same alpha convention as stock icons.

For stock models, the checker reads a cached model, then `data/wc3/tech/stock_model_attachments.json`. If neither provides the attachment points, it reports a warning and the attachment must be inspected manually.

Before delivery, inspect the models and their attachments in a viewer or on an inspection sheet, including icons and attachment positions (see `docs/blender-workflow.md`). Static checks and viewer renders are not proof of how the map looks in game.
