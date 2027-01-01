# Exporting stock models without a game installation

Reimported-composed/optimized custom models (GEN-MODEL-SOURCE) start from
exported stock geometry. A local Warcraft III installation is **not**
required: the game data lives in a CASC storage that Blizzard's CDN serves
to any TACT client, and open-source CASC readers can open that storage
online and extract single files.

## Route (verified)

1. Build or install a CASC reader with online-storage support, e.g.
   [CascLib](https://github.com/ladislav-zezula/CascLib) (MIT, C/C++, Linux
   CMake build) or a binding/CLI on top of it. CascView/CASCExplorer are the
   GUI equivalents on Windows.
2. Open the **online storage** for TACT product code `w3` (Warcraft III;
   product codes: wowdev.wiki/TACT). With CascLib:
   `CascOpenOnlineStorage("<cache-dir>*w3*<region>", locale, &storage)` —
   note the parameter separator is `*`, and an optional custom CDN URL can
   be inserted: `"<cache-dir>*<cdn-url>*w3*<region>"`. The library downloads
   `versions`/`cdns`, build/CDN configs, encoding, root and archive indexes
   into the cache dir, then fetches archive data on demand. First open
   downloads tens of MB of indexes; extracting a model pulls its archive.
3. Enumerate and extract by path mask. Models live under `war3.w3mod`, e.g.
   `war3.w3mod:units\undead\ghoul\ghoul.mdx` (classic), with `_hd.w3mod`
   (Reforged HD) and locale variants beside it; textures are `.blp`/`.dds`.
   Pick the art set the map targets (classic vs HD) and say which.
4. Import the `.mdx` into Blender with an MDX addon (or Retera's Model
   Studio), combine fragments of several exported models / improve the
   exported model, judge faction/race-likeness against the stock originals
   in a viewer preview, audit animations by role (unit idle/movement/attack;
   building idle, attack if attacking, work if researching/producing), and
   export the result as an own `.mdx` model file. Register every import in
   `war3map.imp`; unregistered imports show green icons in game.
5. Every texture the model references ships in the map at exactly the
   referenced path, or is a stock path the game resolves itself.

Environment notes: CascLib speaks plain HTTP to the patch/CDN hosts and does
not read proxy environment variables; behind an HTTP proxy, point its custom
CDN URL at a local forwarder that proxies requests (and rewrites the `cdns`
hosts to itself), or use a reader with proxy support. Its HTTP parser
expects an `HTTP/1.1 200 OK` response. Keep the cache outside the repository
and outside small tmpfs mounts — archive downloads are hundreds of MB.

## Licence limits

Extracted stock models/textures are Blizzard assets. Use them locally as
fragment/optimization material for a custom model in a map for the game;
never commit extracted stock files, never redistribute them as a model pack,
and do not ship an unmodified stock model as "custom content". The
repository only ever contains own text, numbers and renders. Third-party
models published on the web are a separate model source and need rating and
credits (`WC3-MODELS-RATED-AND-CREDITED`).

## StarCraft II equivalent

Same route with TACT product code `s2`: online CASC storage, models under
`mods\<mod>.sc2mod\base.sc2assets\assets\...` (`.m3`, textures `.dds`),
import into Blender with m3studio, combine/optimize fragments, export own
`.m3`. See StarSkillForge `docs/knowledge/stock-model-export.md`.
