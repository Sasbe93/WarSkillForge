# Building custom unit models from GLB (Warcraft III)

For Blender viewing, texture inspection, previews, measurements, import and export, follow the [Blender workflow](blender-workflow.md).

Use this guide to convert an own-made or clearly licensed 3D model into an animated Warcraft III unit.
Rules: `WC3-CUSTOM-MODEL-BRIEFING`, `WC3-CUSTOM-MODEL-RIG`, `WC3-CUSTOM-MODEL-ANIMATION`, `WC3-CUSTOM-MODEL-MODE-SYMMETRY` and
`WC3-CUSTOM-MODEL-VALIDATION` in [docs/rules/wc3-editor-and-delivery.md](rules/wc3-editor-and-delivery.md).
Credits and licensing: `WC3-MODELS-RATED-AND-CREDITED`. The workflows below were checked with parsers and offline
renders; test every exported model in the game before relying on it.

For adapting an imported or stock model by combining it with other models, attachments and tint, see
[hybrid models](wc3-hybrid-models.md) (WC3-HYBRID-MODELS).

## 1. Tell the user the limits before building

First tell the user which format you will use, how much the mesh must be reduced, what detail will be lost, the
estimated size of the model, its textures and its portrait, and how to save space. Include the map size limit of the
target version (`WC3-MODEL-SIZE-BUDGET`). Then let the user choose the trade-offs.

| Format | Graphics |
|---|---|
| SD model, MDX version 800 | Works in classic graphics and in Reforged HD graphics. Use it by default. One diffuse texture carries the colour and painted lighting. |
| HD model, MDX version 1000 | Works only in Reforged HD graphics. Supports extra layers such as normal, ORM and emissive maps, which take more space. |

Warcraft III needs MDX (or the text form MDL) and BLP textures; a GLB cannot be imported directly.

### Triangle budget

Stock SD units, measured as a reference:

| Unit | Triangles |
|---|---|
| Footman | 372 |
| Peasant | 452 |
| Grunt | 688 |
| Ghoul | 1,035 |
| Knight | 1,104 |

Community guidelines are about 300-400 triangles for fodder units, 600-700 for bigger units and 500-1,600 for heroes.
These are budgets, not hard engine limits. A detailed converted character may need more, for example 3,000-4,500
triangles, to keep its silhouette; tell the user when a model exceeds the stock range, because many copies of it
can appear on screen at once.

### Texture and file sizes

- Combine the model's materials into one power-of-two texture atlas where possible. For an SD unit, 256x256 is enough
  for small units and 512x512 is a good default. Halving both dimensions quarters the pixel count.
- Share one texture between the unit model and its portrait.
- Reduce file size by removing redundant keyframes, unused bones and unused textures, and by keeping a single
  texture instead of several.

| Game version | Map file limit |
|---|---|
| 1.24b to before 1.27b | 8 MB |
| From 1.27b | 128 MB (later classic patches and early Reforged: 256 MB) |
| Current Reforged | about 500 MB |

Players who join a hosted game download the map in the lobby. Sources and details:
[docs/wc3-custom-model-size-budget.md](wc3-custom-model-size-budget.md).

## 2. Import into Blender and reduce the mesh

Blender's glTF importer (tested with Blender 4.2 and 5.3) can fail when the scene has no active object, for example
after starting an empty scene or deleting every object first. Keep the default scene and import with an explicit
context, then remove the default objects recorded before the import:

```python
import bpy

bpy.ops.wm.read_factory_settings(use_empty=False)
defaults = list(bpy.data.objects)
win = bpy.context.window_manager.windows[0]
with bpy.context.temp_override(window=win, screen=win.screen, area=win.screen.areas[0]):
    bpy.ops.import_scene.gltf(filepath="source.glb")
for obj in defaults:
    bpy.data.objects.remove(obj, do_unlink=True)
```

Delete recorded default objects rather than deleting by name, because an imported bone helper may have the same
name as a default object.

Decimation:
- **Remove doubles first.** glTF splits vertices along UV seams. Merge by position with a small distance (for example
  `bmesh.ops.remove_doubles` at 0.0001 for a model about two units tall) so the mesh is connected before decimation.
  Blender stores UVs per face corner, so the UV islands survive. Check the result afterwards and split vertices per
  unique vertex and UV pair only when exporting.
- **Protect the face and hands.** These parts are seen closely and carry small features. Preserve thin parts that
  define the silhouette, such as hair tips and cloth edges, as well.
- **Vertex-group starvation.** With a very aggressive Collapse ratio, strong protection (weight 1.0 on the protected
  regions with an inverted vertex group) makes the modifier take almost every collapse from the unprotected body,
  destroying limbs and torso. Start with global Collapse, which naturally keeps more geometry where curvature is
  high. If the face or hands still lose detail, protect them only gently or decimate separate parts with separate
  ratios.
- Apply decimation before the Armature modifier. Remove loose vertices and degenerate faces, check for unweighted
  vertices, and compare the silhouette, face and hands with the source.
- Scale the model to a stock unit (a stock Footman is about 104 Warcraft III units tall). Place a ground unit's feet
  on z = 0 and turn it to face +X. Use the `TwoSided` material flag for open cloth or hair surfaces.

## 3. Audit the rig before animating

Auto-rigs often misplace joints. Check every existing joint before authoring keyframes: hips, knees, ankles, feet,
toes, spine, shoulders, elbows, wrists, fingers and head. Feet and toes are a common fault, for example pointing
outside the boots or into the gap between them. Other faults are a chest bone pulled towards one shoulder, mirrored
arms with inconsistent axes, and a head bone that ends below the top of the skull.

1. For each joint, take a thin cross-section of the surrounding mesh, limited to that body part (use the vertices
   weighted to the bone and its parent, and exclude loose clothing). Compare the pivot with the centre of the
   cross-section and record the offset and whether the pivot is inside it. If the bone is far outside, confirm with
   a cross-section of the actual body part, because a bad rig can also have bad weights.
2. Render front and side X-ray views with a transparent mesh and the bones drawn on top.
3. Check left/right symmetry of paired joints for a symmetric character.
4. Align the rolls of each limb chain to consistent anatomical hinge axes. For example, in Blender use `align_roll`
   towards the forward direction for legs, arms and spine, and upwards for feet. Verify the bending direction on both
   sides.
5. Run bend tests: knees 60 degrees, elbows 90 degrees and ankles 30 degrees, on both sides. Look for bending in the
   wrong direction, collapsing joints and candy-wrapper twisting.
6. Move misplaced joints, repaint the weights of the affected areas, and repeat the measurements and renders. Save
   before and after images under different file names.

### Secondary motion

Give braids and long hair their own chain of about 3-4 bones parented to the head, and give a skirt or dress about
four radial bones (front, back, left, right) parented to the pelvis. Cloth weighted directly to the thighs and shins
stretches and tears during strides. Animate these bones with a delay behind their parent, increasing towards the end
of the chain, so they swing through and settle. Check that they do not pass through the body.

## 4. Classic skinning

In classic MDX, each vertex refers to a matrix group (GNDX, MTGC, MATS). All bones in a group have equal influence;
there are no individual per-vertex weights. Drop weights below about 0.2, keep the strongest bones (at most about
3 per group), and group vertices by the same set of bones. Every vertex must keep at least one bone. Reuse identical
groups. After exporting, re-import the MDX and repeat the bend tests on that file, because the smooth weights in
Blender hide the loss.

## 5. Textures and team colour

- SD models do not use normal maps or PBR materials. Bake the normal-map detail and soft top-down hemisphere lighting
  into the diffuse texture.
- Brighten dark PBR base colours before export; used unchanged, they can look nearly black in game. Compare the
  rendered result with a stock unit.
- Pad colours beyond the UV island edges to reduce seams in smaller mipmaps.
- Save as paletted **BLP1** with 8-bit alpha and a full mipmap chain (`tools/lib/wc3/blp.py`). Decode the written file
  and compare colour and alpha. The `war3-model` decoder reads BLP1 but not BLP2.
- **Team colour:** put a layer with `ReplaceableId 1` and filter mode `None` first, and above it the diffuse layer
  with filter mode `Blend`. The diffuse alpha is the mask: 255 shows only the diffuse texture, and lower values let
  the player colour show through.
- Keep the team-coloured area small, limited to accents such as trim or lacing. To make an accurate mask, map 3D
  rest positions into UV space and select those areas. Render the exported model in 3D with several player colours
  (for example red, blue and green) to find bleeding onto nearby skin or clothing.
- `ReplaceableId 2` is team glow, used for heroes; see the hero glow rules.

## 6. Animations

| Sequence | Looping |
|---|---|
| `Stand` | loops, rarity 0 |
| `Stand - 2` and other idle variants | loops, with a `Rarity` value (for example 3-5; a higher value makes the variant less frequent) |
| `Walk` | loops |
| `Attack`, `Attack - 2` | `NonLooping` |
| `Spell` (and variants such as `Spell Slam`) | `NonLooping` |
| `Death`, `Decay Flesh`, `Decay Bone` | `NonLooping` |
| `Portrait`, `Portrait Talk` | loops |

The game finds animations by these names, followed by optional tags. Set `NonLooping` on every one-shot so an attack
or spell does not repeat and a corpse stays down. Decay sequences start from the final death pose. Looping sequences
must end in the same pose in which they start.

- **Walk speed:** animate in place. Compute `MoveSpeed` as the distance the planted feet travel backwards during one
  cycle, divided by the cycle duration in seconds. Use the real leg length and stride. The game scales playback by
  the unit's movement speed (`umvs`) relative to `MoveSpeed`, so check the result against the unit's actual speed.
  Too large a difference between the two looks unnatural; adjust the cycle or the unit speed.
- **Ground pinning:** adjust the pelvis height per frame so the supporting foot stays on z = 0 during walking, without
  floating or sinking.
- **Quaternions:** q and -q describe the same rotation. Within each sequence, negate a rotation key when the dot
  product with the previous key is negative, to avoid a long-way or 360-degree flip. Normalize all quaternions.
- **Boundaries:** put sequences in separate, non-overlapping time intervals. Write explicit keys at the exact start
  and end millisecond of every sequence for each animated track, so the game does not interpolate across the gaps
  between sequences.

### Form and mode changes

A symmetric body must stay symmetric throughout burrowing, morphing, transformations, uprooting, rooting, takeoff,
landing and the reverse transitions, including the poses held in the other form (`WC3-CUSTOM-MODEL-MODE-SYMMETRY`).
Warcraft III models face +X, so mirror left and right across the XZ plane. Do not assume that copying the same local
rotation values mirrors a bone: check the resulting positions and orientations of the deformed mesh. Wings of a
burrowing model fold against the back on both sides, with neither wing bending away or sticking out.

Review front, top-down and side renders of the re-imported MDX at the beginning, middle and end of each transition
and during the held poses. Check geoset visibility too: paired parts appear and disappear together. Only a designed
asymmetry, such as a mutation, damage or a deliberately one-sided limb, permits a one-sided change; document that
specific exception and its reason in the map's Design Note.

## 7. Required model parts

- **Attachments**, named with the usual ` Ref` suffix: `Origin Ref`, `OverHead Ref`, `Head Ref`, `Chest Ref`,
  `Hand Left Ref`, `Hand Right Ref`, `Foot Left Ref`, `Foot Right Ref`. Parent them to the matching bones so spell
  effects attach at the expected places.
- **Events:** `SND` for sounds (for example the death sound), `FPT` for footprints at each foot contact, and `SPL`
  for blood splats. Take the event codes from a comparable stock unit and check that they exist.
- **Collision shape:** add a box or sphere around the body.
- **Extents:** compute minimum, maximum and `BoundsRadius` from the deformed mesh for the whole model and for every
  sequence, including Death. Wrong extents can make the model disappear when it is still partly visible.
- **Portrait:** export a separate `<Name>_Portrait.mdx` into the same folder as `<Name>.mdx`, derived from the unit
  model and sharing its texture (`WC3-3D-PORTRAITS`). It can contain only the head and upper body to save space.
  Add looping `Portrait` and `Portrait Talk` sequences and a portrait `Camera`.
- Frame the portrait in a slight half-profile on the face and upper body. Do not judge the camera from bone pivots:
  render the re-imported portrait through the exported camera's position, target and field of view, using the aspect
  ratio of the in-game portrait.

## 8. Validation without the game

1. Parse the final unit and portrait MDX with two independent parsers, **mdx-m3-viewer** and **war3-model**, and
   compare counts of geosets, vertices, triangles, bones, sequences, attachments, events, collision shapes and
   cameras.
2. Check for NaN or infinite values in vertices, normals, UV arrays and animation tracks. In `war3-model`, UVs are
   nested: iterate `TVertices[0]`, not only the outer array.
3. Check sequence names, flags and intervals, loop closure, non-zero extents, matrix groups and that every texture
   path resolves to a supplied file.
4. Re-import the exported MDX and render that, not the original Blender scene. Use a multi-view preview (front, side,
   three-quarter and game camera) and show each animation.
5. Compare it side by side with a real stock unit at the same scale for size, silhouette, brightness and team colour.
   Keep stock reference files local; do not commit them to a public repository.
6. Inspect the delivered files themselves before stating any fact about them, and resolve every checker warning.

**Static checks and offline renders are not in-game proof.** Always say when a model has not been tested in game.

## 9. Map data

- Store the unit model, portrait and textures in the map under `war3mapImported\` and list every imported file in
  `war3map.imp`. The MDX texture paths must match the archive paths exactly, with backslashes.
- Set the unit's Art - Model File field (`umdl` in `war3map.w3u`) to the unit model's import path, for example
  `war3mapImported\MyUnit.mdx`. The portrait is found by the `_Portrait` suffix.
- `tools/wc3/model_import.py` checks texture references (`import_model`), writes files and `war3map.imp` while keeping
  existing entries (`merge_imp`), and creates credits (`credits_text`).
- A unit whose model is missing cannot be selected by clicking. Run `check_map_loadable.py` without `--no-imports`
  and check the map size.
- In a test map, trigger each animation through real in-game actions: move, attack, cast, death and decay, and select
  the unit to see its portrait. Use owners with different player colours.

## 10. Animation test maps

- Play animations from chat commands with `SetUnitAnimationByIndex`, using the sequence indices read from the SEQS chunk of the final MDX. Do not rely on name strings such as "stand - 2" or "portrait talk": how the engine matches those names is not guaranteed.
- Test Decay on a real corpse: kill the unit, wait until Death has finished, then switch the corpse to Decay Flesh and Decay Bone with timers. A revive command must cancel any pending decay timers. The engine may still override corpse animations, so say that this is untested until it is checked in game.
- A hand-written `war3map.j` whose `config` calls `InitAllyPriorities` (or `InitCustomTeams`) must also define those functions, even if they are empty. Otherwise pjass fails.
- When the object-data writer runs outside the repository, set `WC3_STOCK_DATA` to the stock data directory.
- Keep the in-game minimap (`war3mapMap.blp`) terrain-only. Put unit markers and the legend only in the loading preview and the top-down render, with the legend in its own strip so no text is cut off.
