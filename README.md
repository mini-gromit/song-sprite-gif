# Song Sprite GIF

Turn songs into tiny, expressive, animated pixel-art sprites.

Song Sprite GIF is a Python CLI that turns song titles and optional artists into distinctive pixel-art artwork and seamless transparent GIF animations. AI makes the creative artwork decisions; Python handles validation, animation, rendering, and reproducibility.

## Features

- AI-assisted, song-specific pixel-art authoring through the coding-agent workflow.
- Fully deterministic authoring from curated templates and procedural drawing helpers.
- One shared, versioned sprite asset contract for both strategies.
- Reusable library of approved artwork that is never overwritten silently.
- Procedural animation (`bob`, `sway`, `pulse`, `sparkle`) and explicit authored multi-frame animation.
- Transparent, infinitely looping GIF output verified by reopening the saved file.
- Crisp nearest-neighbor previews and all-frame contact sheets.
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

The repository ships with seven approved example sprites in `assets/sprites/`, so they can be rendered immediately:

```bash
song-sprite list
song-sprite generate "Eye of the Tiger" --artist "Survivor"
song-sprite generate "Never Gonna Give You Up" --artist "Rick Astley"
```

Each `generate` writes to `output/<asset-id>/`:

- `<asset-id>.gif` - native, transparent, infinitely looping GIF.
- `<asset-id>_preview.png` - first frame enlarged 8x with nearest-neighbor scaling.
- `<asset-id>_frames.png` - every frame enlarged 4x on a contact sheet.
- `manifest.json` - asset metadata, animation settings, quality metrics, and verification results.

Generate the whole example collection (all approved sprites are reused):

```bash
song-sprite batch fixtures/example_songs.json --out output/examples
```

## How It Works

1. Resolve useful song context from the offline catalog or cached metadata.
2. Select one strong visual subject and an animation approach.
3. Author or load pixel artwork in the shared sprite contract.
4. Validate geometry, palette, transparency, color limits, and animation safety.
5. Generate deterministic animation frames.
6. Render a transparent GIF, previews, and a manifest, then reopen the GIF to verify it.

### Included examples

| Song | Strategy | Visual subject | Animation |
| --- | --- | --- | --- |
| Never Gonna Give You Up - Rick Astley | AI-assisted | Auburn-haired crooner with microphone | `bob` |
| Thriller - Michael Jackson | AI-assisted | Red-jacketed zombie dancer | `authored` (4 poses) |
| Ghostbusters - Ray Parker Jr. | AI-assisted | Grinning green ghost | `bob` |
| Eye of the Tiger - Survivor | Deterministic | Tiger head | `sway` |
| Twinkle Twinkle Little Star - Traditional | Deterministic | 16x16 smiling star | `sparkle` |
| Here Comes the Sun - The Beatles | Deterministic | Smiling sun with rays | `pulse` |
| Under the Sea - Samuel E. Wright | Deterministic | Tropical fish with bubbles | `sway` |

## AI-Assisted Authoring Workflow

AI-assisted authoring is the primary strategy. The Python application does not call an AI model at runtime: the coding agent authors one structured sprite, and Python validates, previews, stores, and renders it.

For a new song:

1. **Get context** (offline catalog, plus optional cached research JSON):

   ```bash
   song-sprite context "Song Title" --artist "Artist"
   song-sprite context "Song Title" --artist "Artist" --json
   ```

2. **Author one design.** Follow `skills/song-context-resolver/SKILL.md` and `skills/pixel-art-authoring/SKILL.md`. Write a complete sprite JSON (character grid, RGBA palette, metadata, animation) to:

   ```text
   output/staging/<asset-id>/sprite.json
   ```

   For example, `output/staging/never-gonna-give-you-up--rick-astley/sprite.json`. The asset id is the lowercase, hyphenated title and artist joined by `--`.

3. **Validate and preview:**

   ```bash
   song-sprite validate output/staging/<asset-id>/sprite.json
   song-sprite preview output/staging/<asset-id>/sprite.json
   ```

   Inspect both generated PNGs (`output/previews/<asset-id>/preview.png` and `frames.png`). Technical validity is not visual quality. Refine at most once if the preview shows a real problem.

4. **Approve and store permanently:**

   ```bash
   song-sprite approve output/staging/<asset-id>/sprite.json
   ```

   Approval stores the sprite at `assets/sprites/<asset-id>/sprite.json`. It never overwrites an existing approved sprite unless you explicitly pass `--replace`.

5. **Generate the GIF:**

   ```bash
   song-sprite generate "Song Title" --artist "Artist"
   ```

   Every later `generate` or `batch` reuses the approved asset without any AI involvement. If `generate` is called with the default AI strategy and no approved sprite exists, it exits with an error explaining this workflow instead of fabricating artwork.

Cached research can be supplied with `--metadata file.json` to `context`, `author`, or `generate`. Metadata can add verified associations, concepts, direction, rationale, and confidence to the offline context. Facts and creative interpretations stay clearly separated. See `docs/SPRITE_CONTRACT.md` for the field reference.

## Deterministic Authoring

The deterministic strategy implements the same authoring interface using curated templates and procedural drawing helpers:

```bash
song-sprite author "Here Comes the Sun" --artist "The Beatles"
song-sprite generate "Here Comes the Sun" --artist "The Beatles" --strategy deterministic
```

- `author --strategy deterministic` writes a staged JSON file for inspection and approval.
- `generate --strategy deterministic` authors, validates, approves, and renders in one step when no approved sprite exists for the song.
- If an approved sprite already exists for the song, it is reused no matter which strategy authored it. Use `author` followed by `approve --replace` only when you have explicit permission to replace approved artwork.

Templates are chosen from literal title keywords: tiger, star, sun, and sea/ocean/fish match the `tiger`, `star` (16x16), `sun`, and `fish` templates; any other title falls back to sparkling beamed notes.

## Commands

| Command | Purpose |
| --- | --- |
| `song-sprite context TITLE [--artist A] [--metadata F] [--json]` | Resolve offline song context. |
| `song-sprite author TITLE [--artist A] [--strategy deterministic] [--out F]` | Stage a deterministic sprite JSON file. |
| `song-sprite validate ASSET [--max-colors N] [--json]` | Technical validation plus advisory quality metrics. |
| `song-sprite preview ASSET [--out DIR] [--scale N]` | Validate and render enlarged previews. |
| `song-sprite approve ASSET [--replace]` | Validate and permanently store approved artwork. |
| `song-sprite generate TITLE [--artist A] [--strategy ai_assisted\|deterministic] [--out DIR] [--scale N] [--json]` | Reuse or author an asset, then render GIF, previews, and manifest. |
| `song-sprite batch SONGS.json [--strategy ...] [--out DIR] [--scale N]` | Render a JSON list of songs and write `batch_manifest.json`. |
| `song-sprite list [--json]` | List approved sprites. |

Global option `--assets-dir DIR` (before the command) points at a different approved asset library; the default is `assets/sprites`.

## Sprite Asset Format

The canonical asset is JSON built around a character grid and explicit RGBA palette:

```json
{
  "schema_version": "1.0",
  "song": {"title": "Song Title", "artist": "Artist"},
  "authoring_strategy": "ai_assisted",
  "visual_subject": "One strong recognizable subject",
  "source_rationale": "Why this subject fits the song",
  "confidence": "high",
  "canvas": {"width": 32, "height": 32},
  "palette": {"K": [28, 24, 40, 255], "A": [240, 140, 60, 255]},
  "grid": ["................................", "..."],
  "animation": {"type": "bob", "frame_count": 8, "frame_duration_ms": 100, "params": {"amplitude": 2}}
}
```

- `.` is always transparent; every other grid character must be a palette key.
- Palette colors are opaque RGBA values (alpha 255).
- Artwork must keep a 1px transparent border on every side, including every authored frame and generated frame.
- Target 5-12 opaque colors; the default hard limit is 12 (`--max-colors` changes it, up to 255).
- Authored animation adds `frames`: `[{"name": "pose-name", "grid": [...]}, ...]`.
- `provenance` and `notes` preserve sources and rationale.

See `docs/SPRITE_CONTRACT.md` for validation rules, animation parameters, quality metrics, storage layout, and GIF verification details.

## Project Structure

- `src/song_sprite_gif/` - Application code: contract, context resolver, planner, authoring strategies, templates, validation, animation, renderer, storage, service, CLI.
- `assets/sprites/` - Approved, reusable sprite assets (JSON only).
- `skills/` - Specialized agent instructions, loaded in OpenCode via `opencode.json`.
- `docs/` - Architecture and sprite contract reference.
- `tests/` - Automated tests.
- `fixtures/` - Offline example song list and development fixtures.
- `output/` - Generated GIFs, previews, staging files, and manifests (not committed).

## Project Status

**Working foundation.** The sprite contract, both authoring strategies, validation, procedural and authored animation, verified GIF rendering, reuse, batch processing, CLI, tests, and seven inspected example sprites are in place.

Known limitations:

- The offline catalog covers the seven example songs; other songs fall back to title-only concepts unless cached metadata or coding-agent research is supplied.
- AI-assisted authoring requires a coding agent working in the repository; Python intentionally cannot generate AI artwork on its own.
- The deterministic planner matches whole title words only and has five curated templates.
- GIF frame delays must be multiples of 10 ms (GIF timing resolution), and artwork is limited to 255 opaque colors (254 when consecutive identical frames need a duplicate palette slot).
- Visual quality beyond the advisory metrics still requires inspecting the generated previews.
