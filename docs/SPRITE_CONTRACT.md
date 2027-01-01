# Sprite Contract Reference

This document describes schema version `1.2` of the shared sprite asset contract, its animation parameters, design metadata, validation rules, and output guarantees. Schema `1.0` and `1.1` assets remain readable, valid, and renderable; schema `1.2` adds optional `design` metadata. `docs/ARCHITECTURE.md` is the high-level architecture and `docs/VISUAL_GUIDE.md` covers the visual standard.

## Asset location and lifecycle

- Staged work and previews: `output/staging/...` and `output/previews/...` (temporary, never approved automatically).
- Approved assets: `assets/sprites/<asset-id>/sprite.json`, one directory per song. Only `sprite.json` is stored there; GIFs and previews never are. The approved library is local-only and gitignored in this repository, so a fresh clone starts empty.
- `<asset-id>` is the ASCII slug of the title plus `--` plus the artist slug (for example `here-comes-the-sun--the-beatles` or `hedwig-s-theme--john-williams`). Non-ASCII-only identities fall back to `sprite-<sha1 prefix>`. If two distinct normalized song identities produce the same slug (for example `Café` and `Cafe`), the second is stored under `<slug>--<sha1(key)[:8]>` so one song's approved artwork can never overwrite or block another's.
- Song identity for lookup is normalized (Unicode NFKC, case-folded, punctuation collapsed). A song with no artist is a different identity from the same title with an artist.
- Approval validates first, then writes atomically. An existing approved sprite raises `AssetExistsError` unless `replace=True` / `--replace` is given explicitly. There is no automatic regeneration of approved artwork.

## JSON schema (version 1.2)

| Field | Type | Notes |
| --- | --- | --- |
| `schema_version` | string | `"1.2"` for new assets; `"1.0"`/`"1.1"` remain supported. Unknown versions fail validation. |
| `song` | object | `title` (required, non-empty) and optional `artist` (non-empty if present). Unknown fields are rejected. |
| `authoring_strategy` | string | `"ai_assisted"` or `"deterministic"`. |
| `visual_subject` | string | Non-empty description of the single chosen subject. |
| `source_rationale` | string | Non-empty explanation of why the subject and action fit the song. |
| `confidence` | string | `"high"`, `"medium"`, or `"low"`. |
| `canvas` | object | `{"width": int, "height": int}`, each between 8 and 128. **16x16 is the authoring default and primary standard**; 32x32 and other sizes remain supported for legacy or special assets. |
| `palette` | object | Maps single visible, non-`.` characters to `[r, g, b, a]` integers 0-255. At most 255 entries. Alpha must be 255; transparency is expressed only by `.` in grids. Target 5-12 used opaque colors. |
| `grid` | array of strings | Height rows, each exactly `width` characters. `.` = transparent; any other character must be a palette key. |
| `animation` | object | `type`, `frame_count`, `frame_duration_ms`, `params`, and optional `frame_durations_ms` (see below). |
| `frames` | array | Optional; only for `type: "authored"`. Each entry is `{"name": string, "grid": array of strings}`. Each frame is a full-canvas pose. |
| `provenance` | array | Optional. Entries are `{"type": "verified" | "interpretation", "note": string, "source"?: string}`. |
| `notes` | string | Optional authoring notes (timing, design intent, restrictions). |
| `design` | object | Optional on schema **1.2 only**. Structured design/animation profile used for diversity evaluation: `subject_category` (enum), `animation_family` (enum), `primary_motion` (snake_case token), optional `secondary_motion`, optional `environment_motion`, `movement_direction` (enum), `loop_behavior` (enum), optional `frame_sequence` (string ≤240). Unknown fields rejected. |

Parsing rejects missing required fields, unknown fields, and wrong primitive types with a `ContractError` naming the offending location. `design` is rejected on schema `1.0`/`1.1` with validation code `design_schema_version`.

### Schema version compatibility

- `1.0` assets have no `frame_durations_ms` or `design`; every frame uses the uniform `frame_duration_ms`. They validate and render unchanged.
- `1.1` assets have no `design`. They validate and render unchanged; diversity profiling infers a coarse profile from animation type/subject.
- `1.2` is the current authoring version. `design` is optional (plain image imports may omit it), but deterministic motifs and concept-driven AI candidates include it.
- Existing approved assets (including legacy 32x32 and library sprites) remain valid and reusable; no automatic migration occurs.

### Design vocabulary (`taxonomy.py`)

- `subject_category`: `character`, `animal`, `creature`, `plant`, `object`, `vehicle`, `food`, `nature`, `celestial`, `weather`, `place`, `environment`, `symbol`.
- `animation_family`: `locomotion`, `dance`, `gesture`, `expression`, `growth_bloom`, `transform`, `environment`, `rotation`, `rhythm`, `ambient`, `static` (`static` is used by inference for no-animation assets).
- `movement_direction`: `none`, `left`, `right`, `up`, `down`, `up_left`, `up_right`, `down_left`, `down_right`, `inward`, `outward`, `clockwise`, `counterclockwise`, `vertical`, `horizontal`.
- `loop_behavior`: `seamless`, `hold_and_beat`, `ping_pong`, `cycle`.
- Motion tokens: lower-case snake_case, 2–40 characters (`^[a-z][a-z0-9_]{1,39}$`). Decorative motions (sparkle/twinkle/glitter/particle/glint/fleck) are classified for diversity reporting.

## Artwork rules

Every artwork grid, including the base `grid` and every authored frame grid, is checked for:

- Exact dimensions matching `canvas` (`grid_shape`).
- Only `.` or palette keys (`unknown_pixel_key`).
- At least one transparent pixel (`no_transparent_background`) and at least one opaque pixel (`empty_artwork`).
- No opaque pixels on the outer canvas edge (`edge_touch`): a 1px transparent border is required on every side of every pose.
- The union of opaque colors referenced across the base grid and all authored frames must not exceed `--max-colors` (default 12) distinct RGBA values (`color_limit`). Unused palette entries do not count; duplicate palette entries with the same RGBA value count once.
- Palette keys must be single visible non-whitespace characters other than `.` (`invalid_palette_key`); channels are 0-255 (`palette_channel`); alpha must be 255 (`palette_alpha`); the palette must be non-empty (`palette_empty`) and at most 255 entries (`palette_size`).

## Animation configuration

`frame_count` is an integer from 1 to 64. `frame_duration_ms` is the uniform fallback duration and must be a multiple of 10 ms between 20 and 60,000 ms. `frame_durations_ms`, when present, is a list of exactly `frame_count` integers, each a multiple of 10 ms between 20 and 60,000 ms; it overrides the uniform duration per frame. Unknown or missing parameters are errors. Validation builds all frames and fails with the `animation` issue code if anything is invalid or would clip.

| `type` | `params` | Rules |
| --- | --- | --- |
| `none` | `{}` | `frame_count` must be 1. One static frame. |
| `bob` | `{"amplitude": int}` | `amplitude` 1-16; `frame_count` >= 4. Every frame is the whole grid shifted vertically by `floor(amplitude * sin(2*pi*i/n) + 0.5)` pixels. Frame 0 is the rest pose. |
| `sway` | `{"amplitude": int}` | Same as `bob`, but horizontally. |
| `pulse` | `{"amount_percent": int}` | `amount_percent` 1-25; `frame_count` >= 4. Scale about the canvas centre is `1 + amount/100 * (0.5 - 0.5*cos(2*pi*i/n))`, sampled with nearest-neighbor pixel centres. Frame 0 is the base pose. |
| `sparkle` | `{"points": [{"x", "y", "phase"?}], "color": key, "duty": number}` | `frame_count` >= 4; 1-16 points; `color` must be a non-`.` palette key; `0 < duty <= 1`. Each active point draws a 5-pixel plus (`center` + 4 neighbors) in `color` over the base grid. A point is active on frame `i` when `(i + phase) % n < max(1, round(n * duty))`. Anchors must satisfy `2 <= x <= width-3` and `2 <= y <= height-3`, keeping the plus inside the transparent border. |
| `authored` | `{}` | `frames` required; 2 <= `frame_count` = `len(frames)`; non-empty unique names; every frame is a full-canvas grid validated like the base grid; all frames share the asset palette. `grid` is the canonical resting pose. Frame timing comes from `frame_duration_ms` or `frame_durations_ms`. |

For any animation type, every generated/saved frame must keep the 1px transparent border. If a procedural motion would push opaque pixels onto the edge, validation raises an animation error naming the parameter, the frame, and the first offending pixel. Authored frames are validated individually, so no pose can be silently clipped.

### Natural timing

`frame_durations_ms` makes holds and quick action beats possible without inflating the frame count:

```json
"animation": {
  "type": "authored",
  "frame_count": 4,
  "frame_duration_ms": 110,
  "frame_durations_ms": [620, 110, 280, 110],
  "params": {}
}
```

The GIF stores each frame with its own verified delay.

## Deterministic authoring (M8)

- **Motif library (`motifs/`):** 31 curated native-16×16 motifs: 5 legacy templates (`tiger`, `star`, `sun`, `fish`, `note`, still available through `templates.build_template`) plus 26 new subjects with authored poses, palettes, composition/palette notes and `design` metadata:
  - sky/weather: `sunrise`, `cloud_sun`, `moon`, `shooting_star`, `rainbow`
  - animals: `whale`, `bird`, `owl`, `butterfly`, `duck`
  - plants/water: `flower`, `water_lily`, `wave`
  - characters/creatures: `dancer`, `skeleton`, `ghost`, `robot`
  - objects/vehicles/places: `guitar`, `rocket`, `tractor`, `gem`, `candle`, `lighthouse`, `disco_ball`, `boombox`, `heart`
- **Planner (`planner.py`):** `plan_deterministic(context, recent=())` scores motifs using title phrases (strongest), title keywords (whole token, plural-aware, earlier words weighted), curated offline catalog direction/candidate concepts (generic musical words ignored in prose), then applies diversity penalties from recent `AnimationProfile`s: −20 same primary motion, −10 same family, −8 same category, −4 same secondary motion, −18 same motif/title. Penalties only break close matches among already-matching candidates; a strong title match is never displaced. When nothing matches, a neutral fallback is picked from `boombox`, `disco_ball`, `shooting_star`, `rainbow` preferring least-used profiles (`confidence: low`); the old fixed sparkling `note` fallback is gone (the `note` motif remains available for explicit note titles).
- **Plan output:** `DeterministicPlan` carries `template_id` (= `motif_id`), `animation`, `rationale`, `confidence`, `matched_keyword`, `matched_phrase`, `concept` (valid `sprite_concept.v2` dict), `diversity_penalty`, `alternatives`, `score`.
- **`DeterministicAuthoring`:** returns a schema 1.2 `SpriteAsset` with motif palette/grid/frames/animation, `design`, context provenance plus a deterministic-selection interpretation note. It accepts `AuthoringRequest(context, recent)`.
- Deterministic authoring is a pure function of context + recent history; no randomness.

## Concepts, prompts, and optional AI (`sprite_concept.v2`)

- **Concept schema (`concepts.py`):** `sprite_concept.v2` fields: `visual_subject`, `action`, `subject_category`, `composition`, `palette`, `animation_family`, `primary_motion`, `secondary_motion`, `environment`, `movement_direction`, `frame_sequence`, `loop_behavior`, `visual_constraints`, `rationale`, `confidence`, `provenance`. `prompts.validate_concept` accepts both v2 and legacy v1 objects (which are upgraded with deterministic keyword heuristics); explicit v2 enum/token violations raise `ValueError`. Motion tokens are normalised to snake_case.
- **Prompts:** `song_interpretation.v2` (schema `sprite_concept.v2`), `sprite_image_prompt.v2` (tiny animated sprite prompt), `sprite_pose_sheet_prompt.v1` (2×2 grid for 4 frames, strip otherwise). Versions participate in studio AI cache keys.
- **AI candidate modes (`ai.generate_candidate_sprite`):**
  - `concept` (default): one image → deterministic 16×16 ingestion → 4 authored poses synthesised from the concept’s family/motion (dance step, flip/spin, bounce/stride, floating arc, grow/settle, pulse) with distinct adjacent frames and loop seam.
  - `pose_sheet`: one image of 4 equal panels (2×2 grid; strip for other counts) → cells split, shared palette, normalised scale/centring → authored frames.
  - `static`: one image → static `animation.type="none"` sprite.
- **Raster ingestion (`ingest.py`):** real alpha or border-connected background removal (preserves inner matching colours), subject bounding-box crop and 12×12 safe-box fit, 4× supersampled majority-vote flat colour cells, ≤`max_colors` deterministic median-cut palette, isolated-pixel cleanup, 1 px transparent border. Input: PNG/JPEG/WebP/GIF/BMP up to 10 MB-equivalent bounds (8192 px side, 20M pixels). Deterministic for identical input/options.
- **Coding-agent workflow (native-grid-first):** `AIAssistedAuthoring.author()` raises `AuthoringUnavailableError` with step-by-step guidance (`context` → creative brief → author native 16×16 grid with `pixel_toolkit` → `output/staging/<asset-id>/sprite.json` → `validate` → `preview` → `approve` → `generate`). `generate` with AI strategy and no approved asset fails rather than silently falling back to deterministic. See `docs/NATIVE_AUTHORING.md`.
- `preview_file` / `song-sprite preview` now also writes a verified `preview.gif` (candidate animation preview) beside `preview.png` and `frames.png`; it is never stored in the approved library.

## Song context

- The offline catalog lives in `src/song_sprite_gif/data/song_catalog.json` and covers 58 example songs: all 49 tracks of the full playlist (`fixtures/playlist_all_49.json`) plus earlier examples. Each entry separates verified associations (with source strings) from creative interpretations, and provides candidate concepts, a recommended direction including an action, rationale, confidence, and sources.
- A catalog entry only matches when the normalized title matches and either the artist is unspecified or matches. An artist mismatch produces an honest low-confidence fallback with no borrowed associations.
- Unknown songs fall back to title-literal concepts plus genre-neutral musical emblems, confidence `low`, and no verified facts.
- `--metadata FILE` merges cached research: allowed keys are `title`, `artist`, `verified_associations` (`[{"note", "source"?}]`), `interpretations`, `candidate_concepts`, `recommended_direction`, `rationale`, `confidence`, and `sources`. Title/artist mismatches and malformed fields raise `ContextError`. Missing or invalid files fail gracefully. No network access is performed.

## Animation diversity (`diversity.py`, `song-sprite diversity`)

- `profile_for_asset(asset, key=None)` produces an `AnimationProfile`: key/title/artist, subject category, animation family, primary/secondary/environment motion, direction, loop behaviour, animation type, frame count, cycle duration, decorative flag, and source (`design` or `inferred`).
- `evaluate_diversity(profiles)` reports total, distributions, unique counts, decorative share, normalised family/primary-motion entropy, repeated motions/families, warnings (low family variety, low distinct motions, >30% decorative, dominant motion >40%, dominant category >60%), and records.
- CLI: `song-sprite diversity [PATH …] [--json]` accepts sprite files/directories (default: approved library). `song-sprite author`/`generate` accept repeatable `--history PATH` to seed diversity-aware planning. `batch` feeds newly authored deterministic profiles into later songs in the same batch.

## Native-grid-first authoring and protection (M14)

- **Native-grid artwork** is any canonical 16×16 character grid with an explicit flat RGBA palette (schema 1.0–1.2 assets, `pixel_toolkit` output) or a clean lossless image representation of one: an exact 16×16 PNG or exact integer nearest-neighbour upscale (32×32, 48×48, 64×64, ...) whose `k×k` blocks are uniform fully transparent or fully opaque pixels, with the 1px transparent border. `native_grid.detect_native_grid` / `require_native_grid` recover the exact grid and palette bit-for-bit.
- Native-grid artwork **must go straight to validation and deterministic rendering**. It is never passed through resizing, palette quantization, subject isolation, speck cleanup, or automatic pixel replacement. `pixelart.prepare_pixel_art` refuses native-grid input with `ArtworkCompositionError`. `ingest_single_subject_image` / `ingest_image` detect native-grid input first and preserve it losslessly as a static asset (`pipeline: "native_grid_passthrough.v1"`, metadata `source_kind: "native_grid"`); exceeding `max_colors` raises `IngestError` rather than quantizing.
- **External raster artwork** (diffusion images, arbitrary user imports) is a distinct input kind (`source_kind: "external_raster"`) handled by the separate experimental conversion utilities in `pixelart.py` / `ingest.py`. It must never silently enter the native-grid pipeline.
- The M14 authoring toolkit (`pixel_toolkit.py`) and creative brief (`creative_brief.py`) build the same schema 1.2 asset format directly: no contract version change is required. Four individually authored poses on a stable anchored base are the default animation; generic whole-sprite translate/scale synthesis remains only on the external-raster path.

## Quality metrics (advisory, separate from validation)

`assess_quality(asset)` reports metrics without deciding artistic merit:

- `opaque_colors`: distinct opaque RGBA values used across the base grid and all authored frames.
- `occupancy`: opaque pixel ratio of the base grid.
- `bounding_box` and `margins` of the base artwork.
- `isolated_pixels`: opaque pixels with zero opaque 4-neighbours (base grid).
- `frame_change_ratios`: changed-pixel ratio for each adjacent frame pair plus the loop seam (generated frames).
- `static_adjacent_frames`, `loop_seam_change`, `loop_seam_static`.
- M14 frame diagnostics: `native_canvas` (16×16), `distinct_frame_count`, `cycle_duration_ms`, `frame_margin_min` (minimum transparent margin across rendered frames), `frame_isolated_pixels_max` (max isolated pixels in any rendered frame), `frame_palette_consistent` (all frame pixels use the shared asset palette).
- Findings: fewer than 5 or more than 12 used colors, occupancy below 20% or above 80%, artwork touching the canvas edge, duplicated palette RGBA values, >6 isolated pixels, and (for authored animations) identical adjacent frames or a static loop seam.

The CLI prints these metrics on `validate`, `preview`, and `approve`, and records them in every manifest. Passing validation does not replace inspecting native-size output, the enlarged preview, and the frame sheet.

## GIF rendering and verification

- Input: a validated asset. Frames come from the animation engine, independent of authoring strategy.
- Each frame is an indexed P-mode image with one shared palette: index 0 is reserved for transparency (palette slot 0 = `(0,0,0)`), followed by opaque colors in palette order.
- Pillow's GIF writer merges consecutive frames whose pixels are identical and sums their durations. To preserve the configured frame count and per-frame timing, the renderer alternates a color between two palette slots with the same RGB on consecutive visually identical frames. This changes only palette indices, not visible pixels. GIF output therefore supports up to 254 distinct opaque colors when duplicates must be preserved; otherwise up to 255.
- Save options: format `GIF`, `save_all=True`, `loop=0`, `transparency=0`, `disposal=2`, `optimize=False`, `background=0`, `duration=[per-frame durations]`.
- After writing, the renderer reopens the saved file and verifies: GIF format, dimensions, frame count, infinite loop (`loop == 0`), first-frame transparency index 0, palette slot 0, each frame's duration against `frame_durations_ms`, disposal method 2 on every frame, and exact RGBA pixel equality for every frame against the expected frames. Any mismatch raises `RenderingError`.
- Previews: `preview.png` is the first frame enlarged by `scale` (default 8, 1-32 allowed) with nearest-neighbor scaling over a checkerboard. The contact sheet (`*_frames.png` / `frames.png`) tiles every frame at the same scale with up to 4 columns.
- The manifest (`manifest.json`) is deterministic JSON with renderer version (0.2.0), asset metadata, `asset_reused`, GIF details (`sha256`, size, dimensions, frame count, `frame_duration_ms`, `frame_durations_ms`, `cycle_duration_ms`, loop, transparency, disposal, verification flags), preview/contact-sheet details, animation configuration, `design` metadata (or null), and extended quality metrics. It contains no timestamps. Repeated renders of the same asset produce byte-identical GIF, preview, contact sheet, and manifest files.

## CLI exit behavior

- Exit 0 on success.
- Exit 1 for validation, contract, context, authoring, storage, rendering, diversity path, or batch failures (batch commands fail at the end if any song failed, while still writing the batch manifest).
- Exit 2 for argparse usage errors. Errors are printed to stderr with specific messages.

## M8 benchmark and pipeline docs (studio repository)

- `../yoto-studio/docs/M8_ARTWORK_QUALITY_ASSESSMENT.md`
- `../yoto-studio/docs/M8_ARTWORK_PIPELINE.md`
- `../yoto-studio/docs/M8_BENCHMARK_RESULTS.md`
- Benchmark fixture: `fixtures/m8_benchmark_songs.json`; generator: `scripts/m8_benchmark.py` (writes gitignored `output/m8_benchmark/after/`).
