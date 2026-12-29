# Dependencies

Before installing anything, show the user the [installation sizes and requirements](#installation-sizes-and-requirements) and follow the recorded choice in [`docs/install-options.md`](docs/install-options.md).

Classes: **(a)** shipped in this repo or freely installable · **(b)** not shippable, installed locally from public sources via `python3 tools/wc3/fetch_external.py` (see `external/README.md`) · **(c)** replaced by bundled derived data (precomputed metrics/JSON) so the tool runs without the original.

| Tool / area | Dependency | Class | Notes |
|---|---|---|---|
| All Python tools | Python 3.10+, numpy, scipy, pillow, mpyq | (a) | `pip install -r requirements.txt` |
| WC3 map IO (`tools/lib/wc3/*`, `w3parse`, `w3common`) | mpyq | (a) | Pure Python MPQ writer/reader included |
| `check_w3x.py`, race test harness | pjass | (b) | Build from source into `external/pjass/pjass` |
| `check_w3x.py`, race test harness, `data/wc3/tech/build_json.py` | `common.j`, `Blizzard.j`, `common.ai` | (b) | Public JASS header repo (`cipherxof/war3-types`) into `external/jass/` via `python3 tools/wc3/fetch_external.py` |
| WC3 ranked checks (`check_ranked_wc3.py`, `ranked_rules_*.py`) | unit balance / doodad SLKs | (b) | `warpack-stock-data` into `external/wc3data/` |
| WC3 ranked checks (thresholds) | Reference ranked maps | (c) | `data/reference_metrics/wc3/*.json` and embedded ranges; maps only for `--cal`/recalibration (`external/refmaps/wc3`) |
| `check_unique_visuals.py`, race harness model check | `listfile.txt`, `unitskin.json` | (b) | Game listfile / skin data into `external/wc3data/`; checks skip or WARN without them |
| WC3 tech checks (`check_tech_wc3.py`, ability review) | WC3 tech tree, ability reference | (c) | `data/wc3/tech/*.json` bundled (partly from Liquipedia, CC BY-SA) |
| `data/wc3/tech/build_stock_buttons.py`, `build_stock_icons.py` | warpack-stock-data | (b)/(c) | Output `stock_*.json` bundled |
| `data/wc3/tech/build_json.py` (overlay), `tools/wc3/check_summon_food.py` | Liquipedia page scrapes | (c) | Bundled in `data/wc3/tech/sources/` and `lq_verified.json` (CC BY-SA) |
| `render_wc3.py`, `render_preview.py`, `render_wc3_portrait.py` | Blender (`bpy`) + WC3 models | (b) | Optional preview rendering only; Blender is about 352–406 MB to download and about 1.4 GB installed (see below) |
| `tools/lib/wc3_bridges/analyse.py`, `tools/wc3/camp_metrics.py` | Reference maps | (b)/(c) | Results bundled (`bridges_ref.json`, `camp_metrics.json`) |
| Doodad IDs (`data/wc3/doodad_ids.txt`) | - | (a) | Derived ID lists, no game assets |


## Voiced dialogue (tools/wc3/voice_tts.py)
- `kokoro-onnx` (MIT) and `soundfile`: `pip install kokoro-onnx soundfile`.
- Model files: Kokoro-82M by hexgrad, Apache-2.0. Put `kokoro-v1.0.onnx` and `voices-v1.0.bin` from https://github.com/thewh1teagle/kokoro-onnx/releases/tag/model-files-v1.0 into `$VWF_KOKORO_DIR` (default `~/tts/kokoro`). They are not in the repo (about 350 MB).
- `ffmpeg`/`ffprobe` for pitch, echo, loudness normalisation and mp3 encoding.
- License of the output: Apache-2.0 places no restriction on generated audio. Credit: "Voices: Kokoro-82M text-to-speech by hexgrad (Apache-2.0), run with kokoro-onnx (MIT)."
- Voice delivery notes (`tools/lib/voice_delivery.py`): `numpy`, `soundfile`, and ffmpeg built with the `rubberband` filter (pitch/tempo for stress; falls back to asetrate/atempo).
- Optional expressive engine (`tools/lib/voice_chatterbox.py`, `VWF_VO_ENGINE=chatterbox`): Chatterbox TTS by Resemble AI (MIT; output carries the inaudible Perth watermark). Separate venv: `python3 -m venv ~/tts/venv-chatterbox && ~/tts/venv-chatterbox/bin/pip install chatterbox-tts "setuptools<81"` (Perth needs `pkg_resources`). About 3.2 GB of model downloads, plus the separate Python environment (see below); CPU ~2-5x real time.

## Installation sizes and requirements

Show this inventory to the user at first setup, before asking when to install. `python3 tools/check_dependencies.py --list` prints it without needing any third-party Python package.

**Required** means needed to build, check and deliver a normal map. **Optional** means needed only for the named workflow; it still has to be installed to run that workflow. Already installed software does not need to be downloaded again.

Sizes are approximate decimal values (1 MB = 1,000,000 bytes), measured or collected in December 2026 mainly for Linux x86-64. System-package sizes include their dependencies on a minimal system. Actual sizes vary by version and operating system; shared dependencies are counted in each row, so adding all rows overestimates the total. Package caches and archives kept during installation need additional temporary space. Before downloading, if the current source reports a substantially different size, or the size varies, tell the user the current size first. If it cannot be determined, say so and ask before downloading instead of guessing.

<!-- dependency-inventory:start -->
| ID | Dependency | Necessity | Purpose and used by | Download size | Installed size |
|---|---|---|---|---|---|
| `python` | Python 3.10+ | Required | Runs all Python tools, including the installer and checks. | ~11 MB | ~30 MB |
| `git` | Git | Required | Clones and updates this repository, records provenance (`tools/provenance.py`), and downloads the pjass source. | ~23 MB | ~115 MB |
| `bash` | Bash and GNU coreutils | Required | Runs the delivery checks in `tools/wc3/run_all_checks.sh` (`timeout` limits each check). Usually preinstalled on Linux; use Git Bash on Windows. | ~5 MB | ~27 MB |
| `python-core` | Core Python packages | Required | `numpy`, `scipy`, `pillow` and `mpyq`: terrain and map building, image checks, icons and MPQ support. | ~58 MB | ~213 MB |
| `jass` | JASS headers | Required | `common.j`, `Blizzard.j` and `common.ai` for checking map scripts (`tools/wc3/check_w3x.py`, test harnesses, delivery gate). | <1 MB | <1 MB |
| `stock-data` | Stock SLK data | Required | `warpack-stock-data` 0.0.1 unit, doodad and ability tables for map building, ranked checks and the delivery gate. | <1 MB | ~8 MB |
| `pjass` | pjass | Required | JASS syntax checker used by `tools/wc3/check_w3x.py`, the test harnesses and the delivery gate. | <1 MB | <1 MB |
| `build-tools` | C/C++ build tools | Required | Compiler, `make`, `bison` and `flex`: needed to build the required pjass from source; not needed if pjass is already installed or the Windows prebuilt binary is used. CMake and a C++ compiler also build the optional StormLib. | ~84 MB | ~341 MB |
| `ffmpeg` | FFmpeg (`ffmpeg`, `ffprobe`) | Optional | Voice processing and MP3 encoding (`tools/wc3/voice_tts.py`, `tools/lib/voice_delivery.py`) and preview videos (`docs/blender-workflow.md`). Required for those workflows. Prefer a build with the `rubberband` filter. | ~132 MB | ~458 MB |
| `kokoro-packages` | Kokoro Python packages | Optional | `kokoro-onnx` and `soundfile`, with their dependencies, for voiced dialogue. | ~37 MB | ~101 MB |
| `kokoro-model` | Kokoro voice model | Optional | Kokoro-82M model and voices used by `tools/wc3/voice_tts.py`, and Chatterbox reference voices. | ~354 MB | ~354 MB |
| `chatterbox-packages` | Chatterbox Python environment | Optional | Separate Python environment with `chatterbox-tts`, PyTorch and other packages for expressive voices (`tools/lib/voice_chatterbox.py`, `VWF_VO_ENGINE=chatterbox`). Linux default includes CUDA libraries. | ~3.4 GB | ~6.2 GB |
| `chatterbox-model` | Chatterbox voice model | Optional | Model files downloaded on the first use of Chatterbox. Separate from the Python environment above. | ~3.2 GB | ~3.2 GB |
| `blender` | Blender | Optional | Model viewing, textures, measurements, previews and conversion (`tools/wc3/render_wc3.py`, `tools/wc3/render_preview.py`, `tools/wc3/render_wc3_portrait.py`, `docs/blender-workflow.md`). One version is enough. | ~352–406 MB | ~1.4 GB |
| `mdx-addon` | Blender MDX add-on | Optional | Community add-on for opening Warcraft III MDX files directly in Blender. The documented JSON route works without one. | Varies (depends on the add-on) | Varies (depends on the add-on) |
| `xvfb` | Xvfb | Optional | Virtual display for Blender add-ons that need a display on headless Linux (`docs/blender-workflow.md`). | ~58 MB | ~233 MB |
| `nodejs` | Node.js with npm | Optional | Node.js 20+ for the Tech-Tree-Maker CLI and the independent MDX parsers. | ~32 MB | ~202 MB |
| `playwright` | playwright-core | Optional | Drives the browser for Tech-Tree-Maker CLI PDF export (`tools/techtree-maker/cli/ttm.js`). | ~4 MB | ~15 MB |
| `chromium` | Chromium, Chrome or Edge | Optional | Renders Tech-Tree-Maker PDFs and opens Tech-Tree-Maker in a browser. Reuse an installed browser when available (`TTM_CHROME`). | ~354 MB | ~747 MB |
| `mdx-parsers` | MDX parser packages | Optional | `mdx-m3-viewer` and `war3-model`: two independent parsers for validating exported Warcraft III models (`docs/wc3-custom-models.md`). | ~4 MB | ~18 MB |
| `stormlib` | StormLib | Optional | Independent opening of the finished map archive (`docs/wc3-world-editor-technical.md`). The repository also has its own Python MPQ reader. | <1 MB | ~4 MB |
| `fonts` | DejaVu fonts | Optional | Labels in image diagrams and map previews: `data/wc3/tech/draw.py` needs DejaVu Sans at the Linux font path; `tools/lib/wc3/style.py` uses it when available. | ~2 MB | ~4 MB |
| `github-cli` | GitHub CLI (`gh`) | Optional | Alternative way to submit sanitized feedback reports (`tools/feedback/submit.py`), only with the user's feedback consent. | ~16 MB | ~42 MB |
| `game-lists` | Game file list and skin data | Optional | `listfile.txt` and `unitskin.json` for `check_unique_visuals.py` and the race harness model check; these checks skip or WARN without them. | Varies (depends on the game version) | Varies (depends on the game version) |
| `stock-models` | Stock Warcraft III models | Optional | Preview rendering and rebuilding model measurements with `tools/wc3/build_stock_model_extents.py`, which downloads classic models from the Hive Workshop mirror into `external/wc3data/tft_models/`. Measurements are already bundled. | Varies (depends on the number of models) | Varies (depends on the number of models) |
| `reference-maps` | Reference ranked maps | Optional | Only for recalibrating ranked thresholds (`tools/lib/wc3_bridges/analyse.py`, `tools/wc3/camp_metrics.py`, ranked checks). Measurements are already bundled. | Varies (depends on the map pool) | Varies (depends on the map pool) |
<!-- dependency-inventory:end -->

### Sources and installation

| ID | Source and installation |
|---|---|
| `python` | https://www.python.org/downloads/ or the system package manager (`python3`, `python3-venv`). |
| `git` | https://git-scm.com/downloads |
| `bash` | https://www.gnu.org/software/bash/ ; https://www.gnu.org/software/coreutils/ |
| `python-core` | https://pypi.org/ : `python3 -m pip install numpy scipy pillow mpyq`. `python3 -m pip install -r requirements.txt` also installs the optional Kokoro packages. |
| `jass` | https://github.com/cipherxof/war3-types into `external/jass/` (`JASS_HEADERS`; `WC3_JASS_DIR` in `tools/wc3/check_campaign_ai.py`): `python3 tools/wc3/fetch_external.py --only jass`. |
| `stock-data` | https://github.com/rhazarian/warpack into `external/wc3data/` (`WC3_STOCK_DATA`): `python3 tools/wc3/fetch_external.py --only stock`. About a third of the checks crash without it. |
| `pjass` | https://github.com/lep/pjass into `external/pjass/` (`PJASS`): `python3 tools/wc3/fetch_external.py --only pjass`. Needs the separate build tools unless an existing binary is used; Windows without `make` uses the prebuilt release. |
| `build-tools` | System package manager: `build-essential bison flex` on Debian/Ubuntu; https://cmake.org/download/ for CMake (about 12 MB download and 42 MB installed for CMake itself). |
| `ffmpeg` | https://ffmpeg.org/download.html or the system package manager (`ffmpeg`). |
| `kokoro-packages` | https://pypi.org/ : `python3 -m pip install kokoro-onnx soundfile`. |
| `kokoro-model` | https://github.com/thewh1teagle/kokoro-onnx/releases/tag/model-files-v1.0 into `~/tts/kokoro/` (`VWF_KOKORO_DIR`): `python3 tools/wc3/fetch_external.py --only kokoro`. |
| `chatterbox-packages` | https://pypi.org/project/chatterbox-tts/ : `python3 -m venv ~/tts/venv-chatterbox && ~/tts/venv-chatterbox/bin/pip install chatterbox-tts "setuptools<81"` (`VWF_CHATTERBOX_PY`). Sizes differ on Windows and macOS. |
| `chatterbox-model` | https://huggingface.co/ResembleAI/chatterbox (downloaded automatically to the Hugging Face cache when Chatterbox first runs). |
| `blender` | https://www.blender.org/download/ ; checked with 4.2.3 and 5.3.1 on Linux. A minimal Linux system may also need graphics libraries. |
| `mdx-addon` | The add-on publisher; check compatibility and the add-on's download and installed sizes before installing (`docs/blender-workflow.md`). |
| `xvfb` | System package manager: `xvfb` and `xauth` (https://www.x.org/). The size includes graphics libraries that a desktop system often already has. |
| `nodejs` | https://nodejs.org/en/download |
| `playwright` | https://www.npmjs.com/package/playwright-core : `cd tools/techtree-maker && npm install`. |
| `chromium` | https://playwright.dev/docs/browsers : `npx playwright-core install chromium` in `tools/techtree-maker/`; size shown is Chromium plus its headless shell. Existing Chrome, Chromium or Edge: no additional download. |
| `mdx-parsers` | https://www.npmjs.com/package/mdx-m3-viewer and https://www.npmjs.com/package/war3-model ; install locally outside the tracked files. |
| `stormlib` | https://github.com/ladislav-zezula/StormLib ; build with CMake and a C++ compiler, or use an existing build. |
| `fonts` | https://dejavu-fonts.github.io/ ; system package `fonts-dejavu-core` on Debian/Ubuntu. |
| `github-cli` | https://cli.github.com/ |
| `game-lists` | Export from the user's own game with an extraction tool such as CascView, or use a community listfile; put into `external/wc3data/`. |
| `stock-models` | The user's own game files, or https://www.hiveworkshop.com/data/static_assets/mpq/tft/ through the measurement tool. Check the size of the selected models first. |
| `reference-maps` | Current W3Champions map pool, saved into `external/refmaps/wc3/`. |

The repository itself is about 13 MB of tracked files; a Git clone also stores its history. Its derived data replaces some original game files, as listed in the first table.

Playing a map or using the World Editor needs the user's own copy of Warcraft III; the agent does not install the game or touch the user's computer without explicit permission. Listening to a generated voice needs no extra tool; automatic speech recognition (for example faster-whisper) and untested alternative voice engines mentioned in `docs/voice-delivery-markup.md` are not part of setup. If one is proposed, first look up and show its purpose and both sizes, and follow the same installation rules.

When adding a dependency, add its row here with purpose, both sizes and necessity, add its source, and register how the code uses it in `tools/check_dependencies.py`. That check runs in CI and fails when the inventory is incomplete or the code uses an undocumented dependency.
