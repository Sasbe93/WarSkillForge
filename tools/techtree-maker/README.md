# Tech-Tree Maker (Optional Component)

Tech-Tree Maker builds zoomable, searchable, printable vector **PDF** tech-tree charts from a JSON spec (`schema.json`, documented in `SCHEMA.md`).

It is an **optional** component of WarSkillForge: offer and install its CLI export dependency only when a user asks for their own custom race (and only after explicit consent).

## Examples

`examples/` contains only the five stock Warcraft III races (Human, Orc, Undead, Night Elf, and Naga — text and built-in vector shapes, no Blizzard art):

- `examples/wc3_human.json`
- `examples/wc3_orc.json`
- `examples/wc3_undead.json`
- `examples/wc3_nightelf.json`
- `examples/wc3_naga.json`

## Interactive Browser Mode (no install needed)

Open `tools/techtree-maker/index.html` directly in a modern browser, load a JSON from `examples/` (or your custom race JSON), edit or inspect it, and export to PDF.

## CLI Validation and PDF Export (for agents and scripts)

Schema validation needs only Node.js (no install):

```bash
node tools/techtree-maker/cli/ttm.js validate tools/techtree-maker/examples/wc3_human.json
```

Headless layout validation (`--strict`) and PDF export (`export-pdf`) use `playwright-core` with an installed Chrome/Chromium/Edge browser (or Playwright's Chromium). Install only after the user says yes:

```bash
cd tools/techtree-maker
npm install
# If no system Chrome/Chromium is installed:
# npx playwright-core install chromium
```

Verify installation and export a PDF:

```bash
node tools/techtree-maker/cli/ttm.js validate --strict tools/techtree-maker/examples/wc3_human.json
node tools/techtree-maker/cli/ttm.js export-pdf races/<name>/techtree_<name>.json races/<name>/techtree_<name>.pdf --strict
```

Set `TTM_CHROME=/path/to/chromium` (or pass `--chrome <path>`) if your browser is in a non-standard location.

## Licences

- Tech-Tree Maker code and built-in frames: MIT License (`LICENSE`, Copyright (c) 2026 Sasbe93).
- Bundled fonts: SIL Open Font License 1.1 (`FONTS_LICENSE.md`).
