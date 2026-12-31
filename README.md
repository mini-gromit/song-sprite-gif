# Song Sprite GIF

Turn songs into tiny, expressive, animated pixel-art sprites.

Song Sprite GIF is a Python CLI that turns song titles and optional artists into distinctive 16x16 pixel-art icons and seamless transparent GIF animations. AI makes the creative artwork decisions; Python handles validation, animation, rendering, and reproducibility.

## Features

- Native **16x16** pixel-art icons designed for the small canvas, not downscaled from larger drawings.
- Polished, subject-specific motion: blinking snowy owl, flickering candle flame, flapping butterfly wings, a sun that shimmers and winks.
- AI-assisted authoring through the coding-agent workflow, plus a fully deterministic authoring alternative.
- One shared, versioned sprite asset contract for both strategies (schema 1.1; legacy 1.0 assets stay valid).
- Per-frame animation timing (`frame_durations_ms`) for natural holds and quick action beats.
- Reusable library of approved artwork that is never overwritten silently.
- Transparent, infinitely looping GIF output verified by reopening the saved file.
- Crisp nearest-neighbor previews and all-frame contact sheets at the same scale.
- Offline operation: no runtime AI APIs, paid services, or network access.
- Batch processing for song collections.

## Installation

Requires Python 3.10+ and Pillow.

```bash
python -m pip install -e ".[dev]"
```

Run the tests:

```bash
pytest
```

## Quick Start

The repository ships approved examples in `assets/sprites/`, including the four-icon visual benchmark. Render them immediately:

```bash
song-sprite list
song-sprite batch fixtures/benchmark_songs.json --out output/benchmark
song-sprite batch fixtures/playlist_slice_01.json --out output/playlist_slice_01
song-sprite generate "Here Comes the Sun" --artist "The Beatles"
```

Each song writes to `<out>/<asset-id>/`:

- `<asset-id>.gif` - native 16x16 (or legacy canvas size), transparent, infinitely looping GIF.
- `<asset-id>_preview.png` - first frame enlarged 8x with nearest-neighbor scaling on a checkerboard.
- `<asset-id>_frames.png` - every frame enlarged 8x on a contact sheet, in loop order.
- `manifest.json` - asset metadata, per-frame timing, quality metrics, GIF hash, and verification results.

## Visual Benchmark

The benchmark demonstrates the project's visual standard at native 16x16. Each icon was designed in one focused pass, refined at most once, validated, inspected at native and enlarged sizes, and approved.

| Song | Strategy | Subject and action | Frames | Per-frame durations (ms) |
| --- | --- | --- | --- | --- |
| Here Comes the Sun - The Beatles | Deterministic | Golden sun flares its coral rays and winks with a laughing mouth | 4 | 620, 110, 280, 110 |
| Hedwig's Theme - John Williams | AI-assisted | Snowy owl glances sideways, then blinks and reopens | 5 | 700, 420, 70, 150, 70 |
| Candle in the Wind - Elton John | AI-assisted | Ivory candle on a brass dish; only its flame sways, flares, dips, and leaps | 5 | 380, 110, 130, 110, 120 |
| Butterfly - Crazy Town | AI-assisted | Violet butterfly with gold and coral spots opens, half-folds, and closes its wings | 4 | 220, 90, 140, 90 |

The approved artwork is stored in `assets/sprites/`; the song list is `fixtures/benchmark_songs.json`. See `docs/VISUAL_GUIDE.md` for the reference study and the repeatable quality criteria.

## Playlist Slice Test: First 5 Songs

The first five entries of `C:\yoto-songbuilder\output\playlists\draft_full_49.txt` were run through the full AI-assisted workflow (context, library check, authoring, validation, preview, approval, batch render). They are mirrored in `fixtures/playlist_slice_01.json`:

| # | Song | Strategy | Subject and action | Frames | Per-frame durations (ms) |
| --- | --- | --- | --- | --- | --- |
| 1 | Chattermax - The Bluey Music Team | AI-assisted | Lavender-and-green robotic toy bird flaps its purple wings and snaps its yellow beak in quick chatter beats | 4 | 300, 90, 100, 90 |
| 2 | Walking on Sunshine - Katrina and the Waves | AI-assisted | Cool golden sun in dark shades steps left and right in red high-top sneakers | 4 | 180, 110, 180, 110 |
| 3 | Don't Stop Me Now - Queen | AI-assisted | White rocket with coral nose, fins, and teal porthole blasts upward on a flickering flame while stars twinkle | 4 | 240, 90, 140, 90 |
| 4 | September - Earth, Wind & Fire | AI-assisted | Red-headed tear-off calendar shows 21 while a golden autumn leaf flips and drifts beside it | 4 | 190, 130, 190, 130 |
| 5 | Beat It - Michael Jackson | AI-assisted | Red electric guitar with white pickguard crackles with golden lightning that jumps left, both, right, left | 4 | 230, 90, 150, 90 |

Rendered GIFs, previews, frame sheets, and manifests are in `output/playlist_slice_01/` (gitignored); approved artwork is in `assets/sprites/`.

Four benchmark icons, five playlist-slice icons, and six earlier approved assets (`fixtures/example_songs.json`) are now in the library. The six earlier assets remain valid schema 1.0 legacy examples: they still render and are reused, but new artwork follows the native-16x16 standard.

## How It Works

1. Resolve useful song context from the offline catalog or cached metadata.
2. Select one strong subject and a clear action it can perform at 16x16.
3. Author or load pixel artwork in the shared sprite contract - authored poses when the subject changes shape, procedural motion only for natural secondary movement such as twinkling.
4. Validate geometry, palette, transparency, color limits, per-frame timing, and animation-safe boundaries.
5. Generate deterministic animation frames with their durations.
6. Render a transparent GIF, previews, and a manifest, then reopen the GIF to verify every frame and duration.

## AI-Assisted Authoring Workflow

AI-assisted authoring is the primary strategy. The Python application does not call an AI model at runtime: the coding agent authors one structured sprite, and Python validates, previews, stores, and renders it.

For a new song:

1. **Get context** (offline catalog plus optional cached research JSON):

   ```bash
   song-sprite context "Song Title" --artist "Artist"
   song-sprite context "Song Title" --artist "Artist" --json
   ```

2. **Author one design.** Follow `skills/song-context-resolver/SKILL.md`, `skills/pixel-art-authoring/SKILL.md`, and `skills/pixel-motion-renderer/SKILL.md`. Decide the action, then write one complete native-16x16 sprite JSON (palette, pixel grid, animation, and authored frames with per-frame durations when needed) to:

   ```text
   output/staging/<asset-id>/sprite.json
   ```

3. **Validate and preview:**

   ```bash
   song-sprite validate output/staging/<asset-id>/sprite.json
   song-sprite preview output/staging/<asset-id>/sprite.json
   ```

   Inspect the native 16x16 result first, then the enlarged `preview.png` and `frames.png` in `output/previews/<asset-id>/`. Technical validity is not visual quality. Make at most one targeted refinement if needed.

4. **Approve and store permanently:**

   ```bash
   song-sprite approve output/staging/<asset-id>/sprite.json
   ```

   Approval stores the sprite at `assets/sprites/<asset-id>/sprite.json`. It never overwrites an existing approved sprite unless you explicitly pass `--replace`.

5. **Generate the GIF:**

   ```bash
   song-sprite generate "Song Title" --artist "Artist"
   ```

   Every later `generate` or `batch` reuses the approved asset without AI involvement. If `generate` is called with the default AI strategy and no approved sprite exists, it exits with an error explaining this workflow instead of fabricating artwork.

Cached research can be supplied with `--metadata file.json` to `context`, `author`, or `generate`. Metadata can add verified associations, concepts, direction, rationale, and confidence. Facts and creative interpretations stay clearly separated. See `docs/SPRITE_CONTRACT.md` for the field reference.

## Deterministic Authoring

The deterministic strategy implements the same authoring interface using curated native-16x16 templates and authored frames:

```bash
song-sprite author "Here Comes the Sun" --artist "The Beatles"
song-sprite generate "Here Comes the Sun" --artist "The Beatles" --strategy deterministic
```

- `author --strategy deterministic` writes a staged JSON file for inspection and approval.
- `generate --strategy deterministic` authors, validates, approves, and renders in one step when no approved sprite exists for the song.
- If an approved sprite already exists for the song, it is reused no matter which strategy authored it. Use `author` followed by `approve --replace` only with explicit permission to replace approved artwork.

Templates are chosen from literal title keywords: tiger, star, sun, and sea/ocean/fish match the `tiger`, `star`, `sun`, and `fish` icons; any other title falls back to a sparkling eighth note.

| Template | Canvas | Animation | Timing (ms) |
| --- | --- | --- | --- |
| tiger | 16x16 | Authored glare, half-blink, closed, half-open | 820, 70, 130, 70 |
| star | 16x16 | Procedural sparkle, 8 frames | 140 each |
| sun | 16x16 | Authored glow, shimmer, wink, wink-glow | 620, 110, 280, 110 |
| fish | 16x16 | Authored tail-center, up, center, down | 240, 110, 100, 110 |
| note | 16x16 | Procedural sparkle around a violet eighth note, 8 frames | 360, 110, 110, 110 per half |

## Commands

| Command | Purpose |
| --- | --- |
| `song-sprite context TITLE [--artist A] [--metadata F] [--json]` | Resolve offline song context. |
| `song-sprite author TITLE [--artist A] [--strategy deterministic] [--out F]` | Stage a deterministic sprite JSON file. |
| `song-sprite validate ASSET [--max-colors N] [--json]` | Technical validation plus advisory quality metrics. |
| `song-sprite preview ASSET [--out DIR] [--scale N]` | Validate and render enlarged preview and frame sheet. |
| `song-sprite approve ASSET [--replace]` | Validate and permanently store approved artwork. |
| `song-sprite generate TITLE [--artist A] [--strategy ai_assisted\|deterministic] [--out DIR] [--scale N] [--json]` | Reuse or author an asset, then render GIF, previews, and manifest. |
| `song-sprite batch SONGS.json [--strategy ...] [--out DIR] [--scale N]` | Render a JSON list of songs and write `batch_manifest.json`. |
| `song-sprite list [--json]` | List approved sprites. |

Global option `--assets-dir DIR` (before the command) points at a different approved asset library; the default is `assets/sprites`.

## Sprite Asset Format

The canonical asset is JSON built around a character grid and explicit RGBA palette. Here is an authored-timing example:

```json
{
  "schema_version": "1.1",
  "song": {"title": "Here Comes the Sun", "artist": "The Beatles"},
  "authoring_strategy": "deterministic",
  "visual_subject": "Radiant golden sun with chunky coral rays, rosy cheeks, and a playful wink",
  "source_rationale": "The song's title is taken literally as a beaming sun; authored rays and a wink give it warmth and personality.",
  "confidence": "high",
  "canvas": {"width": 16, "height": 16},
  "palette": {"K": [76, 40, 44, 255], "Y": [255, 211, 78, 255], "R": [242, 104, 64, 255]},
  "grid": ["................", ".......RR.......", "..."],
  "animation": {
    "type": "authored",
    "frame_count": 4,
    "frame_duration_ms": 110,
    "frame_durations_ms": [620, 110, 280, 110],
    "params": {}
  },
  "frames": [
    {"name": "glow", "grid": ["..."]},
    {"name": "shimmer", "grid": ["..."]},
    {"name": "wink", "grid": ["..."]},
    {"name": "wink-glow", "grid": ["..."]}
  ]
}
```

- `.` is always transparent; every other grid character must be a palette key.
- Palette colors are opaque RGBA values (alpha 255).
- Artwork must keep a 1px transparent border on every side, including every authored frame and generated frame.
- Native 16x16 is the default; target 5-12 opaque colors. The default hard limit is 12 (`--max-colors` changes it, up to 255).
- `animation.frame_durations_ms` is optional; when omitted, every frame uses `frame_duration_ms`. Each duration is a multiple of 10 ms.

See `docs/SPRITE_CONTRACT.md` for full validation rules, animation parameters, quality metrics, storage layout, and GIF verification details.

## Project Structure

- `src/song_sprite_gif/` - Application code: contract, context resolver, planner, authoring strategies, 16x16 templates, validation, animation, renderer, storage, service, CLI.
- `assets/sprites/` - Approved, reusable sprite assets (JSON only): fifteen icons (four benchmark, five playlist-slice, six legacy 1.0 examples).
- `skills/` - Specialized agent instructions, loaded in OpenCode via `opencode.json`.
- `docs/` - Architecture, sprite contract reference, and visual guide.
- `tests/` - Automated tests.
- `fixtures/` - Offline song lists (`playlist_slice_01.json`, `benchmark_songs.json`, `example_songs.json`).
- `output/` - Generated GIFs, previews, staging files, and manifests (not committed).

## Project Status

**Visual quality upgrade complete.** The pipeline defaults to native 16x16 artwork, supports authored multi-frame animation with per-frame timing, renders and verifies every saved GIF frame, and includes four inspected benchmark icons alongside the valid legacy examples.

Known limitations:

- The offline catalog covers fifteen songs; other songs fall back to title-only concepts unless cached metadata or coding-agent research is supplied.
- AI-assisted authoring requires a coding agent working in the repository; Python intentionally cannot generate AI artwork on its own.
- The deterministic planner matches whole title words only and has five curated templates.
- GIF frame delays must be multiples of 10 ms (GIF timing resolution), and artwork is limited to 255 opaque colors (254 when consecutive identical frames need a duplicate palette slot).
- Visual quality beyond the advisory metrics still requires inspecting native-size and enlarged previews.
- Legacy 1.0 examples remain at their original 32x32 (or earlier 16x16) designs; the new 16x16 standard applies to new and refined artwork.
