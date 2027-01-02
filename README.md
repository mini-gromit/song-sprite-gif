# Song Sprite GIF

Turn songs into tiny, expressive, animated pixel-art sprites.

Song Sprite GIF is a Python CLI and reusable sprite library that turns song titles (and optional artists) into distinctive **16x16 pixel-art icons** and **seamless, transparent, infinitely looping GIFs**. AI makes the creative artwork decisions; Python handles validation, animation, rendering, and reproducibility.

This is a **source-only repository**: it tracks the CLI, authoring workflow, tests, docs, and song lists (`fixtures/`). Approved artwork (`assets/sprites/`) and rendered results (`output/`) are kept **local and gitignored**, so a fresh clone stays small and clean. The 49-song playlist is described in `fixtures/playlist_all_49.json` (tracks 1-49 in order); see [Assets, outputs, and a clean clone](#assets-outputs-and-a-clean-clone) for how to populate a clone with approved sprites.

> **Ecosystem note:** This repository is the independent artwork and animation engine behind **Yoto Studio**, the unified desktop application in the sibling `yoto-studio` repository. Yoto Studio drives this engine through its CLI and a stable Python interface (planned) for card artwork workflows, while the engine remains fully usable on its own. The sprite contract, authoring, validation, animation, rendering, approval storage, and (planned) AI provider adapters live here; track identity, projects, playlists, job orchestration, AI configuration, and export orchestration live in `yoto-studio`. See `../yoto-studio/docs/contracts/ARTWORK_CONTRACT.md` and `../yoto-studio/docs/architecture/REPOSITORY_BOUNDARIES.md`.

## Contents

- [Highlights](#highlights)
- [Requirements and installation](#requirements-and-installation)
- [Assets, outputs, and a clean clone](#assets-outputs-and-a-clean-clone)
- [Quick start](#quick-start)
- [Render the 49-song playlist and collect the GIFs](#render-the-49-song-playlist-and-collect-the-gifs)
- [Output layout](#output-layout)
- [Full playlist (49 songs)](#full-playlist-49-songs)
- [Visual benchmark](#visual-benchmark)
- [Authoring a new song](#authoring-a-new-song)
- [Deterministic authoring](#deterministic-authoring)
- [Command reference](#command-reference)
- [Sprite asset format](#sprite-asset-format)
- [Song context and metadata](#song-context-and-metadata)
- [Verification and tests](#verification-and-tests)
- [Project structure](#project-structure)
- [Known limitations](#known-limitations)
- [Documentation](#documentation)

## Highlights

- **M14 native-grid-first authoring (primary production path):** a coding agent writes a structured creative brief and draws the 16x16 grid directly in readable Python with `pixel_toolkit.py` (explicit palette roles, strict pixel primitives, anchored base + four individually authored poses). Native-grid artwork goes straight to validation and deterministic rendering: no raster generation, no downsampling, no destructive conversion.
- **M18 programmatic native path + RunPod CPU worker:** `song_sprite_gif.native_authoring.author_native_sprite()` exposes the existing deterministic native path (offline context → planner/curated motif → runtime `CreativeBrief` → schema 1.2 asset with four authored poses → validation/quality → deterministic renderer) without AI/GPU/model weights. Validated locally and through the `yoto-studio/workers/runpod-native/` CPU worker on Beat It, Baby Beluga, and Mr. Blue Sky (gallery under gitignored `output/m18_native_runpod/`); M14/M15 bespoke quality remains the reference baseline.
- **Explicit native-grid vs external-raster distinction:** `native_grid.py` detects clean 16x16 (or exact integer nearest-neighbour upscale) pixel grids and preserves them losslessly; `prepare_pixel_art` refuses native-grid input; diffusion/imported rasters remain a separate experimental/reference conversion path.
- Native **16x16** pixel-art icons designed for the small canvas, never downscaled from larger drawings.
- Subject-specific motion: blinking owl, flickering candle flame, flapping butterfly wings, a sun that shimmers and winks, a gold coin flipping out of a denim pocket, a skull whose jaw chatters over crossed bones.
- Two interchangeable authoring strategies behind one interface: **AI-assisted** (primary) and **deterministic**.
- One shared, versioned sprite asset contract (schema 1.2 with structured `design` metadata; legacy 1.0/1.1 assets stay valid and renderable).
- A curated library of 31 native 16x16 motifs with authored poses and a diversity-aware planner (title phrases, curated offline song context, and recent-artwork profiles), so unrelated songs no longer collapse to a sparkling-note fallback.
- Animation diversity metadata and evaluation (`song-sprite diversity`): subject category, animation family, primary/secondary/environment motion, loop behavior, decorative-motion share, and entropy warnings.
- Authored multi-frame poses with natural per-frame timing (`frame_durations_ms`) for resting holds and quick action beats.
- Approved artwork is stored permanently and never overwritten silently (`--replace` is required, and only with explicit permission).
- Transparent GIFs are reopened and verified frame by frame after saving.
- Crisp nearest-neighbor previews and all-frame contact sheets for visual review.
- Fully offline: no runtime AI APIs, paid services, or network access.
- M12 experimental single-subject AI artwork pipeline: compact versioned sprite_single_subject_prompt.v3 (v1/v2 preserved as history; live M13 showed v2/v3 prompt iteration limits), deterministic source-composition gate (rejects multi-panel/contact-sheet/collage source art), subject isolation (never a blind centre crop), palette-mode 16x16 conversion without smoothing/averaging, song-aware authored motion, and stronger silhouette/noise/contrast/frame-consistency quality gates. Source artwork quality and final 16x16 sprite quality are assessed separately; explicit human approval remains mandatory.
- Deterministic batch rendering for whole playlists.
- Clean source-only repository: approved artwork and generated outputs are local-only and gitignored.

## Requirements and installation

- Python **3.10+**
- [Pillow](https://python-pillow.org/) (installed automatically)
- `pytest` for the test suite (installed through the `dev` extra)

From the repository root:

```bash
python -m pip install -e ".[dev]"
```

Check the install and run the tests:

```bash
song-sprite --version
python -m pytest -q
```

> If `pytest` is not on your `PATH` or cannot import the package, use `python -m pytest -q`.

## Assets, outputs, and a clean clone

To keep the repository clean and easy to clone, **no artwork or generated files are committed**:

| Path | Committed? | What it holds |
| --- | --- | --- |
| `assets/sprites/<asset-id>/sprite.json` | No (gitignored) | Your local library of approved sprites (58 assets in the full playlist setup). |
| `output/` | No (gitignored, except `.gitkeep`) | Rendered GIFs, previews, contact sheets, staging files, manifests, and `output/final_gifs/`. |
| `src/`, `tests/`, `docs/`, `fixtures/`, `scripts/`, `skills/`, `README.md` | Yes | Application code, tests, documentation, song lists, and helper scripts. |

What this means on a **fresh clone**:

- `python -m pytest -q` passes. Tests that need the approved library (in `tests/test_examples.py`) **skip automatically** when `assets/sprites/` is missing or empty; everything else runs normally.
- `song-sprite list` reports an empty library, and `song-sprite generate` for AI-assisted songs exits with instructions instead of inventing artwork.
- To render the 49-song playlist, supply the approved sprites: copy your `assets/sprites/` folder (from a machine that has it, or from your own backup) into the clone root, or author and approve sprites with the workflow in [Authoring a new song](#authoring-a-new-song). Then follow [Render the 49-song playlist and collect the GIFs](#render-the-49-song-playlist-and-collect-the-gifs).
- Deterministic templates work without any pre-existing library: `song-sprite generate "Here Comes the Sun" --artist "The Beatles" --strategy deterministic` authors, approves, and renders in one step.

`assets/sprites/` is ignored, so copying a library into a clone never dirties `git status`.

## Quick start

These commands assume your local approved sprite library is in `assets/sprites/` (58 sprites for the full playlist; see [Assets, outputs, and a clean clone](#assets-outputs-and-a-clean-clone)). With the library present, every command renders immediately without any AI call:

```bash
# 1. See what is in the library (58 approved sprites)
song-sprite list

# 2. Render one song
song-sprite generate "Here Comes the Sun" --artist "The Beatles"

# 3. Render the whole 49-song playlist
song-sprite batch fixtures/playlist_all_49.json --out output/playlist_all

# 4. Copy the 49 playlist GIFs into one flat, ordered folder
python scripts/export_final_gifs.py
```

After step 4 the folder `output/final_gifs/` contains 49 GIFs named like `01 - The Bluey Music Team - Chattermax.gif`.

## Render the 49-song playlist and collect the GIFs

Prerequisite: the approved sprite library for the playlist is present in `assets/sprites/` (see [Assets, outputs, and a clean clone](#assets-outputs-and-a-clean-clone)).

```bash
song-sprite batch fixtures/playlist_all_49.json --out output/playlist_all
python scripts/export_final_gifs.py
```

Expected summary (the path depends on where the repository lives):

```text
Batch complete: 49 succeeded, 0 failed. Manifest: output\playlist_all\batch_manifest.json
Copied 49 GIFs to <repo>\output\final_gifs
```

How it works:

- `song-sprite batch` reads `fixtures/playlist_all_49.json` in order, reuses the approved sprite for each song, and renders each GIF twice-verified (see [Verification and tests](#verification-and-tests)). It writes one folder per song plus `batch_manifest.json`.
- `scripts/export_final_gifs.py` cross-checks the fixture against the batch manifest (same order, same titles/artists, every track rendered) and copies each GIF to `output/final_gifs/` as `NN - Artist - Title.gif`. Existing `*.gif` files in that folder are replaced on each run.
- Options for the export script: `--fixture`, `--batch-dir`, `--out` (defaults: `fixtures/playlist_all_49.json`, `output/playlist_all`, `output/final_gifs`).

Generated GIFs, previews, contact sheets, manifests, and staging files all live under `output/` and are **gitignored**. Approved `assets/sprites/` are gitignored too; only source, tests, fixtures, docs, and scripts are committed.

## Output layout

```text
output/
  playlist_all/
    batch_manifest.json                  # ordered results for all 49 tracks
    <asset-id>/
      <asset-id>.gif                     # native 16x16, transparent, infinite loop
      <asset-id>_preview.png             # first frame enlarged 8x (nearest neighbor)
      <asset-id>_frames.png              # every frame enlarged 8x on one contact sheet
      manifest.json                      # asset, timing, quality, GIF hash, verification
  final_gifs/
    01 - The Bluey Music Team - Chattermax.gif
    02 - Katrina and the Waves - Walking on Sunshine.gif
    ...
    49 - Andrew Gold - Spooky Scary Skeletons (Radio Edit) BREAK.gif
```

Each song folder contains:

| File | Purpose |
| --- | --- |
| `<asset-id>.gif` | Native 16x16 (or legacy canvas) transparent GIF with infinite looping and per-frame delays. |
| `<asset-id>_preview.png` | First frame enlarged 8x with nearest-neighbor scaling on a checkerboard. |
| `<asset-id>_frames.png` | Every frame enlarged 8x on a contact sheet, in loop order. |
| `manifest.json` | Asset metadata, per-frame timing, quality metrics, GIF SHA-256, and verification results. |

Asset IDs are deterministic slugs: `title-slug--artist-slug` (for example `here-comes-the-sun--the-beatles` or `don-t-stop-me-now--queen`). If two distinct normalized song identities produce the same slug (for example `Café` and `Cafe`), the second is stored as `<slug>--<sha1(key)[:8]>` so one song's approved sprite can never overwrite or block another's.

## Full playlist (49 songs)

All 49 tracks from the source playlist draft (`draft_full_49.txt`, kept outside this repository) are available as approved native-16x16 animated sprites, in playlist order, mirrored in `fixtures/playlist_all_49.json`. Tracks 1-5 reuse the approved slice assets (`fixtures/playlist_slice_01.json`), track 34 (`Here Comes the Sun`) reuses the existing deterministic benchmark asset, and the other 43 were authored in one focused AI-assisted pass, validated, previewed, approved without replacing any existing sprite, and batch-rendered.

Every track below is a 16x16 schema-1.1 asset with four authored poses and non-uniform per-frame durations; every adjacent pair of poses, including the last-to-first loop seam, is visibly different.

| # | Song | Strategy | Subject and action | Frames | Per-frame durations (ms) |
| --- | --- | --- | --- | --- | --- |
| 1 | Chattermax - The Bluey Music Team | AI-assisted | Chatty lavender-and-green robotic toy bird with dark purple flapping wings, yellow beak, big eyes, and a coral-tipped crest | 4 | 300, 90, 100, 90 |
| 2 | Walking on Sunshine - Katrina and the Waves | AI-assisted | Cool golden sun in dark sunglasses and red sneakers stepping jauntily through the air | 4 | 180, 110, 180, 110 |
| 3 | Don't Stop Me Now - Queen | AI-assisted | White rocket with a coral nose cone, coral fins, and a big teal porthole blasting upward on a flickering golden flame | 4 | 240, 90, 140, 90 |
| 4 | September - Earth, Wind & Fire | AI-assisted | Tear-off desk calendar with a red header and bold 21 date, while a golden autumn leaf flutters beside it | 4 | 190, 130, 190, 130 |
| 5 | Beat It - Michael Jackson | AI-assisted | Upright red electric guitar with a maple neck, white pickguard, dark pickups, and crackling golden lightning bolts | 4 | 230, 90, 150, 90 |
| 6 | Blame It on the Boogie - The Jacksons | AI-assisted | Faceted purple disco ball with lavender, cyan, and gold mirror tiles and twinkling corner stars | 4 | 280, 90, 110, 90 |
| 7 | ABC - Michael Jackson and the Jackson 5 | AI-assisted | Three chunky alphabet blocks A, B, and C in coral, gold, and teal that hop up one at a time | 4 | 280, 90, 100, 90 |
| 8 | I Want You Back - The Jackson Five | AI-assisted | Coral-red heart with pink highlights, encircled by a golden U-turn arrow whose glints travel around it | 4 | 220, 100, 130, 100 |
| 9 | Sir Duke - Stevie Wonder | AI-assisted | Golden brass trumpet with coral valve caps, blowing out tiny musical notes and white sound flashes | 4 | 240, 100, 130, 90 |
| 10 | Dancing In The Street - Martha Reeves & The Vandellas | AI-assisted | Purple-and-indigo retro boombox with coral speakers, a teal cassette deck, golden handle, and floating notes | 4 | 220, 100, 220, 100 |
| 11 | Best of My Love - The Emotions | AI-assisted | Cream love letter with a coral heart seal while tiny red and pink hearts rise and sparkle above it | 4 | 260, 110, 130, 110 |
| 12 | We Are Family - Sister Sledge | AI-assisted | Three smiling faces with different skin tones, hair colours, and teal, gold, and coral shirts, huddled together and winking in turn | 4 | 280, 100, 100, 180 |
| 13 | Canned Heat (Radio Edit) - Jamiroquai | AI-assisted | Red tin can with a silver lid, a golden flame label, and little heat sparks popping above it while the lid rattles open | 4 | 220, 100, 130, 90 |
| 14 | Let's Go Back - Jungle | AI-assisted | Purple retro cassette tape with a cream label, coral and teal stripes, and two white reels whose spokes spin | 4 | 170, 90, 170, 90 |
| 15 | Tongue Tied - GROUPLOVE | AI-assisted | Big grinning coral mouth with white teeth and a long pink tongue that wiggles left, right, and flicks at the tip | 4 | 220, 100, 120, 90 |
| 16 | Electric Love - BORNS | AI-assisted | Bright magenta heart with pink highlights, struck through by a golden lightning bolt outlined in dark indigo and ringed by cyan and gold sparks | 4 | 230, 100, 120, 100 |
| 17 | All Star - Smash Mouth | AI-assisted | Round gold medal embossed with a sparkle star, hanging from red and teal ribbons, with white glints flashing across it | 4 | 240, 100, 120, 90 |
| 18 | Treasure - Bruno Mars | AI-assisted | Wooden treasure chest with gold straps that creaks open to reveal a pile of gold coins and a teal gem, with white sparkles | 4 | 220, 100, 300, 100 |
| 19 | Baby feat. Ludacris - Justin Bieber | AI-assisted | Pastel pink baby rattle with a teal handle, a white sparkle emblem, and tiny golden ring-marks shaking side to side | 4 | 220, 100, 110, 100 |
| 20 | I Knew It, I Knew You - Taylor Swift | AI-assisted | Six-point golden sheriff-star badge with a coral heart in its centre and small gold sparkles around it | 4 | 240, 100, 120, 100 |
| 21 | Man I Need - Olivia Dean | AI-assisted | Crisp white shirt collar topped with a wide coral bow tie, while a pink heart floats and shifts above it with gold sparkles | 4 | 230, 100, 120, 100 |
| 22 | Choosin' Texas - Ella Langley | AI-assisted | Brown leather cowboy boot with a golden star on its shaft, tapping its toe and heel with little gold sparkles | 4 | 230, 100, 100, 120 |
| 23 | Ripple - Good Neighbours | AI-assisted | Big blue water drop falling into an oval blue pond, splashing up a white crown and sending concentric aqua ripples outward | 4 | 170, 130, 170, 200 |
| 24 | Sophie's House - half alive | AI-assisted | Tiny crooked cream house with a coral roof, teal door, glowing yellow windows, a brick chimney, and curling periwinkle smoke | 4 | 240, 110, 130, 110 |
| 25 | Young Folks - Peter Bjorn and John | AI-assisted | Round blue songbird with a pale belly, dark wing, open orange beak, and tiny golden musical notes popping out as it whistles | 4 | 220, 100, 130, 100 |
| 26 | Ophelia - The Lumineers | AI-assisted | Pink water lily with a golden heart resting on a round lily pad, surrounded by little aqua ripples on a teal pond | 4 | 240, 120, 140, 120 |
| 27 | Send Me On My Way - Rusted Root | AI-assisted | White paper airplane with a cool grey underside gliding up-right, leaving a dotted teal trail and small gold sparkles | 4 | 200, 100, 120, 100 |
| 28 | Riptide - Vance Joy | AI-assisted | Big curling ocean wave in deep blue, ocean blue, and teal with a white foam crest, spray droplets, and little sparkles | 4 | 220, 120, 150, 120 |
| 29 | Saturday Sun - Vance Joy | AI-assisted | Lazy golden sun peeking from behind a soft white-and-periwinkle cloud, with coral rays and a sleepy, winking face | 4 | 250, 110, 180, 110 |
| 30 | Rock With You - Michael Jackson | AI-assisted | Retro silver microphone with dark grille bands and a dark collar, accompanied by a little pink heart and golden glints | 4 | 230, 100, 130, 100 |
| 31 | The Way You Make Me Feel - Michael Jackson | AI-assisted | Red rose with a pink-highlighted spiral bloom, green leaves and stem, while a tiny pink heart and gold sparkles float around it | 4 | 230, 120, 140, 110 |
| 32 | Better Together - Jack Johnson | AI-assisted | Coral-red left heart half and teal right heart half that float apart and click together into one glowing heart | 4 | 230, 100, 300, 100 |
| 33 | Lovely Day - Bill Withers | AI-assisted | Cheerful yellow daisy with a round golden face, rosy cheeks, a green stem and leaves, and petals that open outward while gold sparkles pop | 4 | 230, 120, 150, 130 |
| 34 | Here Comes the Sun - The Beatles | Deterministic | Radiant golden sun with chunky coral rays, rosy cheeks, and a playful wink | 4 | 620, 110, 280, 110 |
| 35 | Mr. Blue Sky - Electric Light Orchestra | AI-assisted | Fluffy sky-blue cloud with a white-lit top, indigo outline, white eyes, orange cheeks, and a smiling face, with a small golden sun peeking behind it | 4 | 240, 110, 150, 110 |
| 36 | Everybody Wants To Rule The World - Tears For Fears | AI-assisted | Blue-and-green globe with indigo rim and a three-pointed golden crown set with red rubies and white jewels, continents shifting as the crown wobbles | 4 | 230, 110, 140, 110 |
| 37 | Mr. Jones - Counting Crows | AI-assisted | Dapper charcoal crow with a big white eye, orange beak, red bow tie, and orange feet, while a gold coin flips and peeks in the upper-left corner | 4 | 230, 100, 140, 100 |
| 38 | Lavender Girl - Caamp | AI-assisted | Smiling lavender-purple blossom with round buds, a green stem, two leaves, and a pink ribbon bow, with gold sparkles | 4 | 240, 120, 140, 120 |
| 39 | Bloom - The Paper Kites | AI-assisted | Pink flower on a green stem with two leaves that opens from a tight bud to a wide full bloom with a golden heart and closes halfway again | 4 | 240, 130, 300, 130 |
| 40 | Little Bitty Pretty One - Thurston Harris, The Sharps | AI-assisted | Tiny round red ladybug with black spots, a dark head, big white eyes, pink cheeks, wiggling antennae, and gold sparkles | 4 | 230, 110, 130, 110 |
| 41 | Back Pocket - Vulfpeck | AI-assisted | Blue denim back pocket with dark rim, orange contrast stitching, and a gold coin peeking out of the top and flipping up, up, and down | 4 | 200, 100, 160, 110 |
| 42 | God Made Me - Andrew Peterson & Randall Goodgame | AI-assisted | Cheerful child with a brown bowl of hair, rosy cheeks, big white eyes, a green shirt, and a tiny golden star shining nearby | 4 | 240, 110, 140, 110 |
| 43 | Tractor Tractor - Andrew Peterson & Randall Goodgame | AI-assisted | Chunky green farm tractor with a white-windowed cab, an exhaust stack puffing, and big and small yellow wheels whose spokes rotate | 4 | 170, 90, 170, 90 |
| 44 | Settle In, My Child, And Sleep - Andrew Peterson | AI-assisted | Sleeping golden crescent moon with a closed eye, rosy cheek, and gentle smile resting over a soft white-and-periwinkle cloud, while white Zzz letters and little stars drift nearby | 4 | 320, 140, 170, 140 |
| 45 | The Lord Bless and Keep You - Andrew Peterson | AI-assisted | White dove in flight with a raised wing, orange beak, and a small olive sprig, with two golden stars shining above it | 4 | 240, 110, 150, 110 |
| 46 | Baby Beluga - Raffi | AI-assisted | Round white baby beluga whale with a bulbous head, rosy cheek, tiny smile, and a spout of white-aqua droplets in blue waves | 4 | 230, 110, 150, 110 |
| 47 | Follow The Light - Brandon Engman; Phil Wickham; Angel | AI-assisted | Red-and-cream striped lighthouse on dark rocks, its yellow lantern sweeping a golden beam up, level, and down across the night sky while stars twinkle | 4 | 220, 110, 150, 110 |
| 48 | GIRL DAD - Zoe Levert | AI-assisted | Crisp white shirt collar with a navy necktie bearing a pink heart emblem; the tie blade sways while the heart pulses and gold stars twinkle | 4 | 230, 110, 130, 110 |
| 49 | Spooky Scary Skeletons (Radio Edit) BREAK - Andrew Gold | AI-assisted | Cute white skull with dark eye sockets glowing gold or orange, a chattering jaw, and pale crossed bones behind it, with purple spooky sparks | 4 | 210, 100, 130, 100 |

Playlist metadata notes:

- **Track 41 (`Back Pocket` - Vulfpeck):** the source header was `Unknown Artist - (missing title)`; the audio path `Thrill of the Arts/02 Back Pocket.flac` identifies the track. The recovered title and artist are recorded in the sprite provenance and catalog entry.
- **Track 24 (`Sophie's House` - half alive):** the source header's artist contained a control character and was sanitized to `half alive`.
- **Track 20 (`I Knew It, I Knew You` - Taylor Swift):** title cleaned to omit the raw header's `- From "Toy Story 5"` suffix.
- **Track 49 (`Spooky Scary Skeletons (Radio Edit) BREAK` - Andrew Gold):** title kept as listed in the playlist.
- **Track 34 (`Here Comes the Sun` - The Beatles):** reuses the approved deterministic benchmark sprite; no duplicate asset was created.

## Visual benchmark

The benchmark demonstrates the project's visual standard at native 16x16. Each icon was designed in one focused pass, refined at most once, validated, inspected at native and enlarged sizes, and approved.

| Song | Strategy | Subject and action | Frames | Per-frame durations (ms) |
| --- | --- | --- | --- | --- |
| Here Comes the Sun - The Beatles | Deterministic | Golden sun flares its coral rays and winks with a laughing mouth | 4 | 620, 110, 280, 110 |
| Hedwig's Theme - John Williams | AI-assisted | Snowy owl glances sideways, then blinks and reopens | 5 | 700, 420, 70, 150, 70 |
| Candle in the Wind - Elton John | AI-assisted | Ivory candle on a brass dish; only its flame sways, flares, dips, and leaps | 5 | 380, 110, 130, 110, 120 |
| Butterfly - Crazy Town | AI-assisted | Violet butterfly with gold and coral spots opens, half-folds, and closes its wings | 4 | 220, 90, 140, 90 |

The approved artwork is stored locally in `assets/sprites/` (gitignored); the song list is `fixtures/benchmark_songs.json`. See [docs/VISUAL_GUIDE.md](docs/VISUAL_GUIDE.md) for the reference study and repeatable quality criteria.

**M8 16-song diversity benchmark:** `fixtures/m8_benchmark_songs.json` + `python scripts/m8_benchmark.py` generates actual animated GIFs, a contact sheet, a local preview gallery, and a structured diversity report under gitignored `output/m8_benchmark/after/`. Before M8, 14 of these 16 songs produced the identical sparkling eighth note; after M8 they produce 16 distinct primary motions across 8 animation families and 9 subject categories with 6% decorative motion. Full results are in `../yoto-studio/docs/M8_BENCHMARK_RESULTS.md`.

## Authoring a new song

**Native-grid-first AI-assisted authoring is the primary production path.** A coding agent interprets the song, writes a structured creative brief, draws a native 16x16 grid directly in Python with `pixel_toolkit.py`, authors four individually authored poses, then Python validates, previews, stores, and renders. Optional runtime provider adapters (used by hosts such as Yoto Studio) and raster ingestion remain available as experimental/reference tools, not as the production artwork path. Read `skills/song-context-resolver/SKILL.md`, `skills/pixel-art-authoring/SKILL.md`, `skills/pixel-motion-renderer/SKILL.md`, and [docs/NATIVE_AUTHORING.md](docs/NATIVE_AUTHORING.md) before starting.

1. **Resolve context** (offline catalog plus optional cached research JSON):

   ```bash
   song-sprite context "Song Title" --artist "Artist"
   song-sprite context "Song Title" --artist "Artist" --json
   ```

2. **Check the library first.** Approved artwork is always reused. If `song-sprite generate "Song Title" --artist "Artist"` finds no approved sprite, it exits with instructions instead of fabricating artwork.

3. **Write a creative brief** (`CreativeBrief` in `song_sprite_gif.creative_brief`): one recognizable subject, why it represents the song, silhouette, distinctive features, expression, action, primary/secondary palette, four authored poses with timing, and details that must survive at 16x16.

4. **Author the native 16x16 grid in Python** using `song_sprite_gif.pixel_toolkit`:

   ```python
   from song_sprite_gif.creative_brief import CreativeBrief, PoseSpec
   from song_sprite_gif.pixel_toolkit import Color, Palette, NativeSprite, eyes, mouth

   palette = Palette({
       "K": Color((34, 34, 74), "outline and eyes"),
       "B": Color((96, 176, 234), "base blue"),
       "W": Color((255, 252, 244), "white glint"),
   })
   sprite = NativeSprite(title="Song Title", artist="Artist", palette=palette, brief=brief)
   sprite.base(lambda c: (c.ellipse(7, 7, 5, 5, "K"), c.ellipse(7, 7, 4, 4, "B"),
                          eyes(c, (5, 6), (9, 6), key="K", glint="W"),
                          mouth(c, 6, 9, style="smile", key="K")))
   sprite.pose("rest", 260)
   sprite.pose("wink", 110, edits=[(5, 6, "."), (6, 6, ".")])
   # ... two more individually authored poses ...
   asset = sprite.build_asset(provenance=(...))
   ```

   `Palette` gives each colour a role and rejects duplicates; `NativeCanvas` keeps every draw inside the safe 1px transparent border and validates palette keys (primitives: `px`, `hline`, `vline`, `rect`, `outline_rect`, `line`, `ellipse`/`disc`, `ring`, `poly`, `stamp`, `stamp_map`, `pixels`, `cluster`, `mirror`, `outline_opaque`, `replace_pixels`, `clear`; expression helpers: `eye`, `eyes`, `mouth`, `cheek`, `sparkle`). `NativeSprite` shares one anchored base across named poses, checks pose names/timing against the brief, and builds a validated schema 1.2 asset. `write_sprite(path)` writes `sprite.json` (for example to `output/staging/<asset-id>/sprite.json`). Keep the creative brief alongside it as provenance.

   Design rules that matter most at 16x16:

   - Transparent background; 5-12 opaque colors, each with a clear role; flat/shaded blocks, no anti-aliasing or noise.
   - Keep a **1px transparent border** on every side of every pose (pixels only at coordinates 1-14 on a 16x16 canvas).
   - Use **four individually authored poses** (anchored body + expression/part changes) for the action; procedural motion (`bob`, `sway`, `pulse`, `sparkle`) only for natural secondary movement. Do not use generic whole-sprite translation/scaling as the default.
   - Keep the subject anchored while the moving part acts; give every frame a job; make adjacent frames, including the loop seam, visibly different.
   - Use `frame_durations_ms` for natural timing: resting holds of a few hundred milliseconds plus quick action beats of roughly 70-150 ms.
   - Details must survive at actual 16x16 size; delete anything that turns to noise at 1x.

   One focused authoring pass and at most one targeted refinement is the intended workflow; refine individual pixels directly instead of regenerating artwork.

5. **Validate and preview:**

   ```bash
   song-sprite validate output/staging/<asset-id>/sprite.json
   song-sprite preview output/staging/<asset-id>/sprite.json
   ```

   Inspect the actual 16x16 result first, then `preview.png` and `frames.png` in `output/previews/<asset-id>/`. Passing validation and quality metrics is necessary but not sufficient: visual quality must be confirmed by inspecting the previews.

6. **Approve and store permanently:**

   ```bash
   song-sprite approve output/staging/<asset-id>/sprite.json
   ```

   Approval validates first and writes `assets/sprites/<asset-id>/sprite.json`. It never overwrites an existing approved sprite unless you explicitly pass `--replace`, and replacement requires explicit permission.

7. **Render the GIF** (reuses the approved asset; no AI involved):

   ```bash
   song-sprite generate "Song Title" --artist "Artist"
   ```

   Or add the song to a JSON list (a fixture) and run `song-sprite batch` for the whole list.

Cached research can be supplied with `--metadata file.json` to `context`, `author`, or `generate`. Facts and creative interpretations stay clearly separated. See [docs/NATIVE_AUTHORING.md](docs/NATIVE_AUTHORING.md) for the toolkit/creative brief guide and [docs/SPRITE_CONTRACT.md](docs/SPRITE_CONTRACT.md) for every field and rule.

**Native-grid protection:** never run `prepare_pixel_art`/`ingest` downsampling on native-grid artwork. A clean 16x16 grid (or exact integer nearest-neighbour upscale) is detected by `native_grid.py` and preserved losslessly; `prepare_pixel_art` explicitly refuses native-grid input. External raster images remain a separate experimental conversion path.

## Deterministic authoring

The deterministic strategy implements the same authoring interface using a curated library of **31 native 16x16 motifs** (five legacy templates plus 26 new subjects) with authored poses and `design` metadata:

```bash
song-sprite author "Here Comes the Sun" --artist "The Beatles"
song-sprite generate "Here Comes the Sun" --artist "The Beatles" --strategy deterministic
song-sprite author "Thriller" --artist "Michael Jackson" --history assets/sprites
song-sprite diversity assets/sprites
```

- `author --strategy deterministic` writes a staged JSON file for inspection and approval.
- `generate --strategy deterministic` authors, validates, approves, and renders in one step when no approved sprite exists for the song.
- If an approved sprite already exists for the song, it is reused no matter which strategy authored it. Use `author` followed by `approve --replace` only with explicit permission to replace approved artwork.
- `--history PATH` (repeatable) and `batch` feed profiles of recent artwork into diversity-aware selection. Deep penalties are applied only when breaking close matches; a strong title match is never displaced. When nothing matches, a neutral emblem is picked from `boombox`/`disco_ball`/`shooting_star`/`rainbow` instead of a fixed sparkle note.

| Group | Motifs (primary motion) |
| --- | --- |
| Sky / celestial / weather | sunrise (sun_rise), cloud_sun (cloud_drift), moon (moon_sway), shooting_star (streak_dash), rainbow (cloud_drift), sun (ray_shimmer), star (twinkle) |
| Animals | whale (tail_paddle), bird (wing_flap), owl (glance_blink), butterfly (wing_flap), duck (paddle_ripple), tiger (glare_blink), fish (tail_swim) |
| Plants / water | flower (bloom_open), water_lily (petal_open), wave (wave_roll) |
| Characters / creatures | dancer (shuffle_step), skeleton (bone_rattle), ghost (float_bob), robot (arm_wave) |
| Objects / vehicles / places | guitar (string_strum), rocket (blast_off), tractor (wheel_turn), gem (facet_spin), candle (flame_flicker), lighthouse (beam_sweep), disco_ball (ball_spin), boombox (speaker_pump), heart (heartbeat), note (twinkle) |

Legacy `templates.build_template("tiger"|"star"|"sun"|"fish"|"note")` remains supported for compatibility.

## Optional AI providers and image ingestion

The engine ships optional, provider-independent adapters for hosts such as Yoto Studio. They use plain HTTP through the standard library (no vendor SDK) and are never imported by validation, animation, rendering, or storage:

- `song_sprite_gif.providers` - `OpenAICompatibleTextProvider`, `OllamaTextProvider` (local), `OpenAICompatibleImageProvider`, `LocalComfyUIImageProvider` (local ComfyUI `/prompt`, `/history`, `/view`, `/system_stats`; shares the exact `comfyui_sdxl` workflow graph with configurable checkpoint/LoRA/sampler/scheduler/steps/CFG/size/seed; no API key, zero cost), `RunPodServerlessImageProvider` (RunPod queue endpoints `/run`, `/status`, `/cancel`; worker kinds `comfyui_flux`, `comfyui_sdxl`, `sdxl`, `artwork_v1`; bounded polling/cancel/timeout and health check), factories, structured `ProviderError` codes, and rough cost estimates. `interpret_song` and `generate_candidate_sprite` live in `song_sprite_gif.ai`. `RunPodServerlessImageProvider` takes optional progress/cancel callbacks so hosts such as Yoto Studio can track and cancel jobs; `generate_candidate_sprite` reports a conversion progress event.
- `song_sprite_gif.prompts` / `song_sprite_gif.concepts` - versioned prompts and schemas: `song_interpretation.v2` → `sprite_concept.v2` (subject, action, category, composition, palette, animation family, primary/secondary/environment motions, direction, frame sequence, loop behavior, constraints, rationale, confidence, provenance), `sprite_image_prompt.v2`, and `sprite_pose_sheet_prompt.v1`. Legacy `sprite_concept.v1` replies are accepted and upgraded deterministically.
- `song_sprite_gif.ai.generate_candidate_sprite(..., animation_mode=...)` supports one-image generation in three modes: `concept` (default; deterministic concept-driven 4-pose animation), `pose_sheet` (one 2x2 or strip sheet → shared-palette authored frames), and `static` (explicit legacy behaviour). One provider call per candidate.
- `song_sprite_gif.ingest` - external-raster conversion of an image into a native 16x16 sprite candidate: border-connected background removal when no real alpha exists (preserves matching interior details), subject cropping/centring in a 12x12 safe box, 4x supersampled majority-vote flat palette cells (at most 12 colors), speck cleanup, and a 1px transparent border. **Native-grid input is detected first and preserved losslessly as a static asset** (`pipeline: "native_grid_passthrough.v1"`); colors are never quantized and the M12 conversion/animation synthesis is never run on it. `ingest_pose_sheet_bytes` converts multi-pose sheets. Images are bounded at 8192 px per side and 20,000,000 pixels before decoding pixels; undersized/truncated/large inputs raise `IngestError`. Provider HTTP responses are capped (10 MB JSON, 20 MB images) and image URLs must be http(s).

- **M14 authoring modules:** `pixel_toolkit.py` (native-grid authoring toolkit and asset builder), `creative_brief.py` (structured creative brief + pose specs), `native_grid.py` (lossless native 16x16 detection/passthrough), `drawing.py` (strict `PixelCanvas` with optional safe margin). Production work stays native-grid-first; `providers.py`/`pixelart.py`/`ingest.py` raster generation remains optional research/reference only.

AI remains optional: all CLI commands work offline without any provider configured, and approved artwork is never regenerated automatically. Offline tests cover the adapters with a stubbed transport (`tests/test_ai_providers.py`, `tests/test_m8.py`).

## Command reference

| Command | Purpose |
| --- | --- |
| `song-sprite context TITLE [--artist A] [--metadata F] [--json]` | Resolve offline song context. |
| `song-sprite author TITLE [--artist A] [--strategy deterministic] [--out F] [--history PATH]` | Stage a deterministic sprite JSON file (diversity-aware). |
| `song-sprite validate ASSET [--max-colors N] [--json]` | Technical validation plus advisory quality metrics. |
| `song-sprite preview ASSET [--out DIR] [--scale N]` | Validate and render an enlarged preview, all-frame contact sheet, and verified candidate preview GIF. |
| `song-sprite approve ASSET [--replace]` | Validate and permanently store approved artwork. |
| `song-sprite generate TITLE [--artist A] [--strategy ai_assisted\|deterministic] [--out DIR] [--scale N] [--history PATH] [--json]` | Reuse an approved asset (or deterministically author one), then render GIF, previews, and manifest. |
| `song-sprite batch SONGS.json [--strategy ...] [--out DIR] [--scale N]` | Render a JSON list of songs and write `batch_manifest.json`. |
| `song-sprite list [--json]` | List approved sprites in the library. |
| `song-sprite diversity [PATH ...] [--json]` | Evaluate animation/subject diversity for sprite files or libraries (default: approved library). |
| `python scripts/export_final_gifs.py [--fixture F] [--batch-dir D] [--out DIR]` | Copy rendered playlist GIFs into one ordered, readable folder. |

Global option `--assets-dir DIR` (placed **before** the command) points at a different approved asset library; the default is `assets/sprites`.

## Sprite asset format

The canonical asset is JSON built around a character grid and an explicit RGBA palette. Here is an abbreviated authored-timing example:

```json
{
  "schema_version": "1.2",
  "song": {"title": "Here Comes the Sun", "artist": "The Beatles"},
  "authoring_strategy": "deterministic",
  "visual_subject": "Golden sun rising over a banded ocean horizon with coral rays",
  "source_rationale": "Literal sunrise imagery from the title.",
  "confidence": "high",
  "canvas": {"width": 16, "height": 16},
  "palette": {"Y": [255, 206, 74, 255], "B": [64, 148, 208, 255]},
  "grid": ["................", ".......RR.......", "..."],
  "animation": {
    "type": "authored",
    "frame_count": 5,
    "frame_duration_ms": 100,
    "frame_durations_ms": [140, 180, 460, 170, 170],
    "params": {}
  },
  "frames": [
    {"name": "first-light", "grid": ["..."]},
    {"name": "half-risen", "grid": ["..."]},
    {"name": "full-rise", "grid": ["..."]},
    {"name": "ray-shimmer", "grid": ["..."]},
    {"name": "half-setting", "grid": ["..."]}
  ],
  "design": {
    "subject_category": "environment",
    "animation_family": "environment",
    "primary_motion": "sun_rise",
    "secondary_motion": "ray_shimmer",
    "environment_motion": "ocean_waves",
    "movement_direction": "up",
    "loop_behavior": "ping_pong",
    "frame_sequence": "first light -> half risen -> full rise -> ray shimmer -> half setting -> loop"
  }
}
```

- `.` is always transparent; every other grid character must be a palette key.
- Palette keys are single visible non-`.` characters; colors are opaque RGBA values (alpha 255).
- Artwork must keep a 1px transparent border on every side, including every authored frame and generated frame.
- Native 16x16 is the default; target 5-12 opaque colors. The default hard limit is 12 (`--max-colors` changes it, up to 255).
- `animation.frame_durations_ms` is optional; when omitted, every frame uses `frame_duration_ms`. Each duration is a multiple of 10 ms.
- Schema 1.2 adds optional structured `design` metadata (`taxonomy.py` defines the controlled vocabulary); schema 1.0/1.1 assets remain valid without it.
- Authored assets live alone at `assets/sprites/<asset-id>/sprite.json`; GIFs and previews never live there.

See [docs/SPRITE_CONTRACT.md](docs/SPRITE_CONTRACT.md) for full validation rules, animation parameters, quality metrics, storage layout, and GIF verification details.

## Song context and metadata

- The offline catalog lives in `src/song_sprite_gif/data/song_catalog.json` and covers all **58** approved songs. Each entry separates verified associations (with source strings) from creative interpretations, and provides candidate concepts, a recommended direction with an action, rationale, confidence, and sources.
- A catalog entry only matches when the normalized title matches and either no artist is given or the artist matches. An artist mismatch produces an honest low-confidence fallback with no borrowed associations.
- Unknown songs fall back to title-literal concepts plus a genre-neutral musical emblem, confidence `low`, and no verified facts. Associations are never invented.
- `--metadata FILE` merges cached research into the context. Allowed keys: `title`, `artist`, `verified_associations` (`[{"note", "source"?}]`), `interpretations`, `candidate_concepts`, `recommended_direction`, `rationale`, `confidence`, and `sources`. Malformed fields raise clear errors; no network access is performed anywhere.

```bash
song-sprite context "Riptide" --artist "Vance Joy"
song-sprite context "Back Pocket" --artist "Vulfpeck" --json
song-sprite context "Some New Song" --artist "Some Artist" --metadata research.json
```

## Verification and tests

Every render reopens the saved GIF and checks, raising an error on any mismatch:

- GIF format and pixel dimensions.
- Frame count and each frame's exact duration against the configured per-frame timings.
- Infinite looping (`loop == 0`), reserved transparent palette index `0`, and disposal method `2` (restore to background) on every frame.
- Exact RGBA pixel equality of every saved frame against the expected rendered frames, including transparency.

The automated suite (`python -m pytest -q`) covers the contract and validation rules, all animation types, deterministic and AI-assisted authoring paths, song context and metadata merging, quality metrics, storage rules, service and CLI behavior, offline operation, renderer/GIF verification, the benchmark, the playlist slice, and the full 49-song playlist. The all-49 checks assert the approved asset set, playlist order, per-frame timing, transparent borders, distinct adjacent poses, catalog coverage, batch reuse/render results, and the export script.

**With the local approved library present** (`assets/sprites/` populated), the last M14 verified run was: **433 passed** (`python -m pytest -q`). **On a fresh clone without `assets/sprites/`**, the asset-library tests in `tests/test_examples.py` are skipped automatically and the remaining tests pass; the library checks re-enable as soon as you copy an approved library into `assets/sprites/`.

## Project structure

```text
assets/sprites/       LOCAL ONLY (gitignored): approved, reusable sprite assets, one folder per song
docs/                 ARCHITECTURE.md, SPRITE_CONTRACT.md, VISUAL_GUIDE.md, NATIVE_AUTHORING.md
fixtures/             Offline song lists: playlist_all_49.json, playlist_slice_01.json,
                      benchmark_songs.json, m8_benchmark_songs.json, example_songs.json
scripts/              export_final_gifs.py - copy rendered playlist GIFs into one folder
                      m8_benchmark.py - generate M8 GIFs, contact sheet, gallery, diversity report
skills/               Specialized agent instructions (context resolver, pixel art, motion renderer)
src/song_sprite_gif/  Application code: contract + taxonomy + design metadata, context resolver,
                      concepts v2, planner + diversity, motifs/ library (31 motifs), native authoring
                      toolkit + creative brief + native-grid preservation, authoring strategies,
                      external-raster ingestion (concept animation + pose sheets), AI prompts/providers,
                      validation, quality, animation, renderer, storage, service, CLI
tests/                Automated tests (pytest)
output/               LOCAL ONLY (gitignored): generated GIFs, previews, staging, manifests, final_gifs
```

In a populated local library, the 58 approved assets break down as: four benchmark icons (one of which, *Here Comes the Sun*, is also playlist track 34), the other 48 playlist icons, and six earlier approved assets (`fixtures/example_songs.json`). The six earlier assets remain valid schema 1.0 legacy examples (some 32x32); they still render and are reused, while all new artwork follows the native-16x16 standard. None of them are committed to this repository.

## Known limitations

- Approved artwork is not distributed with the repository; a fresh clone has an empty library until you copy in `assets/sprites/` or author and approve sprites yourself.
- Runtime AI is optional and off by default; hosted image generation (OpenAI-compatible and RunPod Serverless adapters) is verified with fake providers and a loopback RunPod-compatible HTTP server. The RunPod Serverless adapter was live-validated in Yoto Studio on three songs with FLUX.1-dev fp8 (see `../yoto-studio/docs/M9_RUNPOD_INTEGRATION.md`); two live results had advisory sparse-composition findings. M13/M14 confirmed diffusion-then-downsample artwork is not competitive with native-grid authoring at 16x16; image providers remain optional research/reference tools and native-grid coding-agent authoring is the production path.
- Deterministic art is a curated set of 31 motifs; songs outside the set that lack useful title/context cues choose a diversified neutral emblem. Legacy 1.0/1.1 assets have no declared design metadata and are profiled by coarser inference.
- A graphical pixel-grid editor is not included in this engine; native artwork is authored and refined as readable Python with `pixel_toolkit.py` (or by editing sprite JSON) before approval. External-raster conversion (`pixelart.py`/`ingest.py`) is experimental and lossy; it never replaces native-grid authoring. M12 whole-sprite translation/scale motion synthesis remains only on that external-raster path and is not used for native-authored artwork.
- The offline catalog covers 58 songs; other songs fall back to title-only concepts unless cached metadata or coding-agent research is supplied.
- GIF frame delays must be multiples of 10 ms (GIF timing resolution), and artwork is limited to 255 opaque colors (254 when consecutive identical frames need a duplicate palette slot).
- Quality metrics (occupancy, color count, margins) are advisory; visual quality still requires inspecting native-size and enlarged previews.
- Legacy 1.0 examples remain at their original designs; the 16x16 standard applies to new and refined artwork.

## Documentation

- [docs/NATIVE_AUTHORING.md](docs/NATIVE_AUTHORING.md) - M14 native-grid-first workflow, creative brief, authoring toolkit, and native-grid protection.
- [docs/VISUAL_GUIDE.md](docs/VISUAL_GUIDE.md) - practical visual standard and repeatable quality criteria.
- [docs/SPRITE_CONTRACT.md](docs/SPRITE_CONTRACT.md) - full asset, animation, storage, and verification contract.
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) - high-level architecture.
- [AGENTS.md](AGENTS.md) - project principles and agent workflow.
- `skills/` - specialized instructions for song context resolution, pixel-art authoring, and pixel motion rendering.
