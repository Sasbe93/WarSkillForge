# Installation choices (WarSkillForge)

At the first setup the agent asks how to install WarSkillForge (see `START_PROMPT.md`, "Full setup instructions"). The
answers are recorded in `feedback/forge-install.json` and respected in every later session. The file is local:
`/feedback/` is in `.gitignore`.

## Question list

Before asking, show the user the complete inventory in `DEPENDENCIES.md` ("Installation sizes and requirements"):
purpose, download size, installed size, and required or optional. `python3 tools/check_dependencies.py --list` prints it.
Say which dependencies are already installed.

Ask the questions as a list, in this order, and keep the wording short.

```text
1. Installation: (a) complete or (b) specific?
   Complete = everything with the defaults below; no further questions except question 9 and download consent.
   Specific = answer 2 to 8:
2. Parts: (a) AI-assisted, (b) Creative, (c) both
3. Tech-Tree-Maker (optional custom-race tech-tree PDF tool in tools/techtree-maker/): install CLI PDF export now? (no by default; offered automatically when you ask for a custom race)
4. TTS voice generation: download the Kokoro voice model? (yes / no)
5. Auto-test maps: use the mission trigger test maps and race/ability test maps? (yes / no)
6. Feedback opt-in (sanitized error reports and playtest feedback as issues): (a) always, (b) ask each time, (c) no
7. Focus: (a) campaign / missions, (b) ladder / ranked / melee, (c) units / heroes / races, (d) all
8. Automatic updates (git pull at each start)? (yes / no)
9. External dependencies (ask for both complete and specific installations): (a) install everything now or (b) install each dependency only when first needed?
Defaults for complete: both parts; Tech-Tree-Maker optional (offered and installed only when you ask for a custom race); TTS yes; auto-test maps yes; feedback ask each time; focus all; automatic updates yes.
Question 9 has no default: if unanswered, install nothing and ask again before any installation.
Downloads (all external tools, data, Python packages, Kokoro model download, Tech-Tree-Maker npm/Playwright install when opted in) start only after my consent, in both modes.
```

If the user does not answer a question from 1 to 8, use the default of the complete installation for it. Question 9 is always asked and never defaulted.

## Recorded answers: feedback/forge-install.json

| Key | Values |
|---|---|
| `mode` | `complete` or `specific` |
| `parts` | list: `ai-assisted`, `creative` |
| `tech_tree_maker` | true / false |
| `tts` | true / false |
| `auto_test_maps` | true / false |
| `feedback` | `always`, `ask` or `no` (same values as `feedback/consent.json`) |
| `focus` | campaign, ladder, units, all |
| `auto_updates` | true / false |
| `external_dependencies` | `all` (install everything now) or `on-demand` (install each dependency only when first needed) |

Record or change the timing choice with `python3 tools/check_dependencies.py --record all` or
`python3 tools/check_dependencies.py --record on-demand`; the command keeps the other recorded answers.

Example (specific installation, AI-assisted only):

```json
{
  "mode": "specific",
  "parts": [
    "ai-assisted"
  ],
  "tech_tree_maker": false,
  "tts": true,
  "auto_test_maps": true,
  "feedback": "ask",
  "focus": "all",
  "auto_updates": true,
  "external_dependencies": "on-demand"
}
```

An existing installation without this file counts as a complete installation with its defaults until the user chooses
otherwise. This does not supply an answer for external dependency timing: if the file or `external_dependencies` is missing,
show the inventory and ask the timing question once before the next installation or download, then record the answer. The user can ask to change the installation at any time.

## Respecting the answers

- **Parts:** use and offer only the installed parts. If only AI-assisted is installed, the user makes the creative decisions; if only Creative is installed, the agent designs the content. Offer the other part only if the user asks for it, and then offer to install it.
- **Tech-Tree-Maker:** bundled as an optional component in `tools/techtree-maker/` (browser mode `index.html` needs no install; CLI PDF export needs `cd tools/techtree-maker && npm install` and a Chrome/Chromium/Edge browser or `npx playwright-core install chromium`). Do not install its CLI dependencies unless the user asks for a custom race and explicitly consents. When opted in, verify with `node tools/techtree-maker/cli/ttm.js validate --strict tools/techtree-maker/examples/wc3_human.json` and export custom-race charts as PDF (`node tools/techtree-maker/cli/ttm.js export-pdf <in.json> <out.pdf> --strict`). If the user declines install, state plainly that CLI PDF export is not installed instead of falling back silently (the user can still open `tools/techtree-maker/index.html` in a browser or use `data/wc3/tech/draw.py`).
- **TTS:** if false, deliver dialogue as text and do not download the voice model (Kokoro).
- **Auto-test maps:** if false, do not generate auto-test maps; ask how new or changed content will be tested instead.
- **Feedback:** mirror it into `feedback/consent.json` with `python3 tools/feedback/report.py consent --scope all --set <always|ask|no>`.
- **Focus:** start from the chosen focus for defaults and suggestions; other areas stay available when the user asks for them.
- **Automatic updates:** if false, skip the `git pull` at session start and before new tasks; update only when the user asks.
- If the user changes an answer later, update the file.

## External dependency timing

- **Install everything now (`all`):** after the user consents to the total download and installed sizes, install all publicly downloadable dependencies that are not already installed, including optional rendering and voice tools. Respect the other answers: if `tts` is false, skip voice dependencies; keep Tech-Tree-Maker CLI dependencies deferred unless the user opted in. User-supplied game data and variable-size reference collections are only added when needed, after showing their size.
- **On demand (`on-demand`):** install no external dependency during setup, including the required ones that are not yet present. When a workflow first needs a missing dependency, tell the user before downloading what it is for, whether it is required or optional, and how large the download and the installed files are. Install only that dependency and its prerequisites after consent. `python3 tools/wc3/fetch_external.py --only jass` (or `stock`, `pjass`, `kokoro`; comma-separated values are allowed) fetches individual items. For core Python packages use `python3 -m pip install numpy scipy pillow mpyq`.
- **Later sessions and updates:** read the recorded choice and follow it without asking again. Reuse existing installations. If an update adds a dependency whose sizes the user has not seen, show them and ask before installing it.
- **Declined installation:** do not install it and do not skip or weaken a required check. Stop the affected workflow and say what is missing, or offer an existing alternative that the rules already allow.
- **Changing the choice:** update `external_dependencies` when the user asks. Changing to `all` requires showing the remaining downloads and getting consent. Changing to `on-demand` keeps what is already installed; never uninstall anything without the user asking.
- Git and Python are needed to clone the repository and show this inventory. If either is missing before the repository can run, give the user its purpose and both sizes and get consent before installing that prerequisite.
