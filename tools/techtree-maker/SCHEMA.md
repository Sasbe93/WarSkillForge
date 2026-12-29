# Tech-Tree Maker JSON format (version 1)

Every tech tree is one JSON file. The same file is used by the editor (Open / Save), the web component, the iframe bridge and the CLI. The machine-readable definition is [schema.json](schema.json).

Validate a file:

```bash
node cli/ttm.js validate my_tree.json --layout
```

`--layout` also checks the drawing: overlapping boxes, connections crossing a node, text that does not fit.

## Coordinates

Positions are **grid cells**. `col` grows to the right, `row` grows downwards. A cell is `grid.colWidth` x `grid.rowHeight` px, with gutters `grid.gapX` / `grid.gapY` between cells. Connections are routed through the gutters. Fractional values are allowed (free placement). `w` and `h` are sizes in cells (default 1).

The canvas grows automatically to fit everything, so the exported PDF / PNG / SVG can be arbitrarily wide and tall.

## Top level

| Field | Type | Description |
|---|---|---|
| `format` | string | Must be `"tech-tree-maker"`. |
| `version` | number | Must be `1`. |
| `title` | object | Title banner: `text`, `subtitle`, `emblem` (image URL / path / data URI), `frame`, `height`, `align` (`left` or `center`). |
| `titleIcon` | string | Optional icon at the left of the title banner (before the title text). Either a built-in title icon id or a custom image (data URI, URL or file path). Empty or missing = none. |
| `theme` | object | `preset` (`medieval`, `temple`, `space`, `demonic`, `alien`, `night`, `blood`, `bones`, `barbarian`, `water`, `fire`, `ice`, `wind`, `earth`), optional `colors` and `fonts` overrides, `frame` (frame for all boxes, empty = preset default), `frameWidth`. |
| `grid` | object | `colWidth`, `rowHeight` (>= 60), `gapX`, `gapY` (>= 16), `snap`. |
| `techLevels` | object | Left tech-level column: `show`, `width`, `heading`, `levels`. |
| `frames` | object | Imported PNG frames by name (see below). |
| `edgeStyles` | object | Extra connection kinds by name: `label`, `dash`, `width`, `head` (`filled`, `open`, `none`), `color`. |
| `nodes` | array | Buildings, units, abilities / researches. |
| `edges` | array | Connections between nodes and group frames. |
| `groups` | array | Group frames: rectangles drawn around a set of techs (see below). |
| `boxes` | array | Extra boxes (text, keywords, legend). |

### Colour overrides (`theme.colors`)

Any preset colour can be overridden, for example `"colors": { "title": "#d3a8ff", "unit": "#c58bff", "building": "#ffb347", "ability": "#5fd8ff", "levelText": "#d3a8ff" }`. Connection colours live under `colors.edges`, e.g. `"edges": { "morphs": "#ffaa00" }`.

## Tech levels

```json
"techLevels": {
  "show": true, "width": 170, "heading": "Tech level",
  "levels": [
    { "id": "T1", "name": "Tier 1 - Hatchery", "rowSpan": 4 },
    { "id": "T2", "name": "Tier 2 - Lair", "rowSpan": 4 }
  ]
}
```

Levels are stacked from the top in order. Each level covers `rowSpan` grid rows (any number >= 1) and can have any name. `show: false` hides the column.

## Nodes

| Field | Type | Description |
|---|---|---|
| `id` | string | Unique id, referenced by connections. |
| `type` | string | `building` (chamfered square icon), `unit` (circle icon), `ability` (hexagon icon; also for upgrades and researches). |
| `name` | string | Display name. |
| `col`, `row` | number | Grid position (>= 0). |
| `w`, `h` | number | Size in cells. |
| `image` | string | Icon image (URL, relative path or data URI), clipped to the icon shape. Without it the icon shows the initials. |
| `tag` | string | Small line above the name, e.g. `"WORKER"`, `"MELEE - AIR"`. Empty = the type name. |
| `badge` | string | Small badge at the top-right corner, e.g. `"+3"`. |
| `upgradeBadges` | string[] | Upgrade badges: ids of the upgrade nodes this node (usually a unit) benefits from. Drawn as small round badges along the bottom edge of the node, each showing the upgrade's `badgeSymbol`. |
| `badgeSymbol` | string | For upgrade nodes: symbol used for its upgrade badges: `sword`, `arrow`, `bow`, `bullet`, `wing`, `shield`, `bubble`, `boot`, `heart`, `star`, `gear`, `bolt`, `eye`, `hammer`, `chevron` (default). All symbols are neutral vector drawings of the program, no game icons. |
| `levels` | number | Multi-level upgrade; shown once as "N LEVELS". |
| `hero` | boolean | Marks a unit as hero (star). |
| `cost` | object or string | `{ "gold": 135, "lumber": 20 }` or free text. Known resource keys get their own colour and legend entry: gold, lumber, wood, food, upkeep, minerals, gas, vespene, supply, psi, mana, energy, time, larva, life, hp, armor. |
| `stats` | array of strings | Extra lines. |
| `description` | string | Short description line. |
| `frame` | string | Frame override for this node. |
| `accent` | string | Colour override for this node. |

```json
{ "id": "hall", "type": "building", "name": "Town Hall", "col": 0, "row": 0, "tag": "Town hall",
  "cost": { "gold": 385, "lumber": 185 }, "image": "icons/hall.png" }
```

## Connections (`edges`)

| Field | Type | Description |
|---|---|---|
| `from`, `to` | string | Ids of nodes or group frames. A connection may start or end at a group frame (both ways). |
| `kind` | string | `unlocks`, `trains`, `morphs`, `researches`, `casts`, `custom`, or a key from `edgeStyles`. Default `unlocks`. |
| `label` | string | Optional label on the line. |

Each kind has its own line style (solid, dashed, dotted) and is listed in a legend box:

| Kind | Meaning | Line |
|---|---|---|
| `unlocks` | `from` unlocks `to` | dash-dot |
| `trains` | `from` trains / builds `to` | solid |
| `morphs` | `from` morphs into `to` | dashed |
| `researches` | `from` researches `to` | dotted, short dashes |
| `casts` | `from` casts `to` (an ability of `from`, or the unit / building that uses the ability) | dotted |
| `custom` | other | solid, open arrow head |

Every connection points from its source to its target; the arrow head is drawn at `to`.

**Old files with `requires`:** earlier versions had a kind `requires`, and connections without a `kind` used it. It was merged into `unlocks`. When a file is loaded, every edge with `"kind": "requires"` and every edge without a kind is converted to `"unlocks"` with the same direction (`requires` A -> B becomes `unlocks` A -> B). Validation reports these edges as a warning. The next save writes the converted kinds. A custom kind named `requires` that is defined in `edgeStyles` is kept as it is.

## Group frames (`groups`)

A group frame is a rectangle drawn around a set of techs. It can be connected like a node, in both directions.

| Field | Type | Description |
|---|---|---|
| `id` | string | Unique id, shared namespace with node and box ids. Connections refer to it in `from` / `to`. |
| `label` | string | Optional caption at the top-left corner of the frame. |
| `members` | array of strings | Ids of the techs that belong to the frame. Used by "Fit to members" in the editor. A connection between a frame and one of its own members is skipped. |
| `col`, `row` | number | Position of the top-left corner in grid cells (fractions allowed). |
| `w`, `h` | number | Size in cells. |
| `color` | string | Optional border colour, e.g. `"#7fe0c0"`. Empty = theme colour. |
| `dash` | string | Border style: empty or `dashed` (default), `solid`, `dotted`, or an SVG dash pattern. |

If `col`, `row`, `w` and `h` are missing, the frame is sized automatically around its `members`.

```json
"groups": [ { "id": "casters", "label": "Casters", "members": ["mage", "priest"], "col": 1.9, "row": 2.9, "w": 2.2, "h": 1.2 } ],
"edges": [
  { "from": "hall", "to": "casters", "kind": "unlocks" },
  { "from": "casters", "to": "heal", "kind": "casts" }
]
```

In the editor: Shift+click selects several techs, **+ Group frame** draws a frame around them. Click the border of a frame to select it and open its popup; drag the border to move it, drag one of the 8 square handles to resize it. Connect a frame by dragging from its round handle, by dropping a connection on its border, or with Connect mode.

## Extra boxes (`boxes`)

| Field | Type | Description |
|---|---|---|
| `id` | string | Unique id. |
| `kind` | string | `text` (bullet list from `items` or `text`), `keywords` (chips from `items`), `legend` (automatic legend of the node types, connection kinds and resources used in the tree). |
| `title` | string | Box heading. |
| `items`, `text` | array / string | Content. |
| `col`, `row`, `w` | number | Position and width in cells. |
| `h` | number or `"auto"` | Height in cells, or `"auto"` to fit the content. |

## Frames

A frame is a PNG whose centre is transparent and whose border is designed. It is drawn with 9-slice scaling: the corners keep their shape, the edges are repeated.

```json
"frames": { "my-frame": { "src": "frames/my-frame.png", "slice": 80, "repeat": "round", "fillInset": 0.5 } },
"theme": { "preset": "medieval", "frame": "my-frame" }
```

Built-in frames: `medieval`, `temple`, `space`, `demonic`, `alien`, `night`, `blood`, `bones`, `barbarian`, `water`, `fire`, `ice`, `wind`, `earth` (see `assets/frames/`). The preset and frame `dead-bones` were renamed to `bones`; old files that still use `dead-bones` load as `bones`. The editor checks on import that the centre is transparent.

## Minimal example

```json
{
  "format": "tech-tree-maker",
  "version": 1,
  "title": { "text": "My Race" },
  "theme": { "preset": "space" },
  "techLevels": { "show": true, "levels": [ { "name": "Tier 1", "rowSpan": 2 } ] },
  "nodes": [
    { "id": "hall", "type": "building", "name": "Hall", "col": 0, "row": 0 },
    { "id": "worker", "type": "unit", "name": "Worker", "col": 1, "row": 0 }
  ],
  "edges": [ { "from": "hall", "to": "worker", "kind": "trains" } ],
  "boxes": [ { "id": "legend", "kind": "legend", "title": "Legend", "col": 3, "row": 0, "w": 2 } ]
}
```

## Title icon

`titleIcon` is a top-level string. It draws an icon at the left side of the title banner.

- **Built-in icon**: one of the 33 self-drawn vector icons, one fitting symbol for each stock tech tree. They follow the colours of the chosen design. Ids:

  | Group | Ids |
  |---|---|
  | Warcraft III | `wc3-human`, `wc3-orc`, `wc3-nightelf`, `wc3-undead`, `wc3-naga` |
  | Brood War | `bw-terran`, `bw-zerg`, `bw-protoss` |
  | StarCraft II melee | `sc2-terran`, `sc2-zerg`, `sc2-protoss` |
  | StarCraft II campaigns | `wol-terran`, `hots-zerg`, `lotv-protoss`, `nco-terran` |
  | StarCraft II co-op | `coop-abathur`, `coop-alarak`, `coop-artanis`, `coop-karax`, `coop-kerrigan`, `coop-raynor`, `coop-swann`, `coop-vorazun`, `coop-zagara`, `coop-nova`, `coop-stukov`, `coop-fenix`, `coop-dehaka`, `coop-han-horner`, `coop-tychus`, `coop-zeratul`, `coop-stetmann`, `coop-mengsk` |

  The list is also available in the API as `TTM.TITLE_ICONS` (array of `{ id, label, group }`).
- **Custom image**: a data URI (`data:image/...`), an `http(s)` URL or a file path. The command line resolves relative paths against the folder of the JSON file and embeds the image.
- **None**: `""` or the field left out.

An unknown id that is not an image reference is reported as a validation error.

Example: `{ "format": "tech-tree-maker", "version": 1, "title": { "text": "Stetmann" }, "titleIcon": "coop-stetmann", "nodes": [] }`

In the editor, click the title banner and choose the title icon under **Title icon (optional)**: *None*, *Built-in icon* or *Custom image*. The **Designs** button in the toolbar opens a gallery of all style presets; only these gallery previews show the decorative design emblem on the banner. Normal trees and exports do not show it.
