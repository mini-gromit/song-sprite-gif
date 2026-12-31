# Sprite Contract Reference

This document describes the implementation of schema version `1.0` of the shared sprite asset contract, the validation rules, the animation parameters, and the output guarantees. `docs/ARCHITECTURE.md` remains the high-level architecture.

## Asset location and lifecycle

- Staged work and previews: `output/staging/...` and `output/previews/...` (temporary, never approved automatically).
- Approved assets: `assets/sprites/<asset-id>/sprite.json`, one directory per song. Only `sprite.json` is stored there; GIFs and previews never are.
- `<asset-id>` is the ASCII slug of the title plus `--` plus the artist slug (for example `eye-of-the-tiger--survivor`). Non-ASCII-only identities fall back to `sprite-<sha1 prefix>`.
- Song identity for lookup is normalized (Unicode NFKC, case-folded, punctuation collapsed). A song with no artist is a different identity from the same title with an artist.
- Approval validates first, then writes atomically. An existing approved sprite raises `AssetExistsError` unless `replace=True` / `--replace` is given explicitly. There is no automatic regeneration of approved artwork.

## JSON schema (version 1.0)

| Field | Type | Notes |
| --- | --- | --- |
| `schema_version` | string | Must be `"1.0"`. Unknown versions fail validation. |
| `song` | object | `title` (required, non-empty) and optional `artist` (non-empty if present). Unknown fields are rejected. |
| `authoring_strategy` | string | `"ai_assisted"` or `"deterministic"`. |
| `visual_subject` | string | Non-empty description of the single chosen subject. |
| `source_rationale` | string | Non-empty explanation of why the subject fits the song. |
| `confidence` | string | `"high"`, `"medium"`, or `"low"`. |
| `canvas` | object | `{"width": int, "height": int}`, each between 8 and 128. |
| `palette` | object | Maps single visible, non-`.` characters to `[r, g, b, a]` integers 0-255. At most 255 entries. Alpha must be 255; transparency is expressed only by `.` in grids. |
| `grid` | array of strings | Height rows, each exactly `width` characters. `.` = transparent; any other character must be a palette key. |
| `animation` | object | `type`, `frame_count`, `frame_duration_ms`, and `params` (see below). |
| `frames` | array | Optional; only for `type: "authored"`. Each entry is `{"name": string, "grid": array of strings}`. |
| `provenance` | array | Optional. Entries are `{"type": "verified" | "interpretation", "note": string, "source"?: string}`. |
| `notes` | string | Optional authoring notes. |

Parsing rejects missing required fields, unknown fields, and wrong primitive types with a `ContractError` naming the offending location.

## Artwork rules

Every artwork grid, including the base `grid` and every authored frame grid, is checked for:

- Exact dimensions matching `canvas` (`grid_shape`).
- Only `.` or palette keys (`unknown_pixel_key`).
- At least one transparent pixel (`no_transparent_background`) and at least one opaque pixel (`empty_artwork`).
- No opaque pixels on the outer canvas edge (`edge_touch`): a 1px transparent border is required on every side.
- The union of opaque colors referenced across the base grid and all authored frames must not exceed `--max-colors` (default 12) distinct RGBA values (`color_limit`). Unused palette entries do not count; duplicate palette entries with the same RGBA value count once.
- Palette keys must be single visible non-whitespace characters other than `.` (`invalid_palette_key`); channels are 0-255 (`palette_channel`); alpha must be 255 (`palette_alpha`); the palette must be non-empty (`palette_empty`) and at most 255 entries (`palette_size`).

## Animation configuration

`frame_count` is an integer from 1 to 64. `frame_duration_ms` must be a multiple of 10 ms between 20 and 60,000 ms so saved GIF timing is exact. Unknown or missing parameters are errors. Validation builds all frames and fails with the `animation` issue code if anything is invalid or would clip.

| `type` | `params` | Rules |
| --- | --- | --- |
| `none` | `{}` | `frame_count` must be 1. One static frame. |
| `bob` | `{"amplitude": int}` | `amplitude` 1-16; `frame_count` >= 4. Every frame is the whole grid shifted vertically by `floor(amplitude * sin(2*pi*i/n) + 0.5)` pixels. Frame 0 is the rest pose. |
| `sway` | `{"amplitude": int}` | Same as `bob`, but horizontally. |
| `pulse` | `{"amount_percent": int}` | `amount_percent` 1-25; `frame_count` >= 4. Scale about the canvas centre is `1 + amount/100 * (0.5 - 0.5*cos(2*pi*i/n))`, sampled with nearest-neighbor pixel centres. Frame 0 is the base pose. |
| `sparkle` | `{"points": [{"x", "y", "phase"?}], "color": key, "duty": number}` | `frame_count` >= 4; 1-16 points; `color` must be a non-`.` palette key; `0 < duty <= 1`. Each active point draws a 5-pixel plus (`center` + 4 neighbors) in `color` over the base grid. A point is active on frame `i` when `(i + phase) % n < max(1, round(n * duty))`. Anchors must satisfy `2 <= x <= width-3` and `2 <= y <= height-3`, keeping the plus inside the transparent border. |
| `authored` | `{}` | `frames` required; 2 <= `frame_count` = `len(frames)`; non-empty unique names; every frame is a full-canvas grid validated like the base grid; all frames share the asset palette. `grid` remains the canonical resting pose. |

For `bob`, `sway`, `pulse`, and `sparkle`, every generated frame must keep the 1px transparent border. If the configured motion would push opaque pixels onto the edge, validation raises an animation error naming the parameter, the frame, and the first offending pixel. Motion never clips silently.

## Deterministic authoring

- `DeterministicAuthoring` implements the same `AuthoringStrategy` interface as `AIAssistedAuthoring` and returns a complete `SpriteAsset`.
- `plan_deterministic` selects a curated template from whole words in the title:
  - `tiger` -> `tiger` (32x32, `sway`, amplitude 2)
  - `star`, `twinkle`, `lullaby` (and plural `stars`) -> `star` (16x16, `sparkle`, duty 0.5, two points)
  - `sun`, `sunrise`, `sunshine` (and plural `suns`) -> `sun` (32x32, `pulse`, 6%)
  - `sea`, `ocean`, `fish`, `underwater`, `mermaid`, `coral` (and plurals) -> `fish` (32x32, `sway`, amplitude 2)
  - otherwise `note` (32x32, `bob`, amplitude 2), with confidence `medium`
- Templates are built with `PixelCanvas` helpers (`docs/ARCHITECTURE.md`): pixel setters, rectangles, ellipses, Bresenham lines, scanline polygons, and stamps. Helpers validate bounds before drawing and raise `DrawingError` instead of clipping. The star is a hand-tuned curated grid for the 16x16 canvas.
- Deterministic authoring is a pure function of the resolved context. No randomness is used.

## AI-assisted authoring workflow

`AIAssistedAuthoring.author()` deliberately raises `AuthoringUnavailableError` with step-by-step guidance, because Python does not invoke AI models at runtime. The workflow is:

1. `song-sprite context "Title" --artist "Artist" [--metadata cached.json] [--json]`
2. Coding agent authors one complete sprite JSON at `output/staging/<asset-id>/sprite.json` (follow `skills/pixel-art-authoring/SKILL.md`).
3. `song-sprite validate <path>`
4. `song-sprite preview <path>` and inspect `preview.png` and `frames.png`.
5. `song-sprite approve <path>` (add `--replace` only with explicit permission).
6. `song-sprite generate "Title" --artist "Artist"` reuses the approved asset and renders outputs.

Calling `generate` with the default AI strategy and no approved asset exits with status 1 and prints the same workflow (including the staging path). It does not fall back silently to deterministic artwork.

## Song context

- The offline catalog lives in `src/song_sprite_gif/data/song_catalog.json`. Each entry separates verified associations (with source strings) from creative interpretations, and provides candidate concepts, a recommended direction, rationale, confidence, and sources.
- A catalog entry only matches when the normalized title matches and either the artist is unspecified or matches. An artist mismatch produces an honest low-confidence fallback with no borrowed associations.
- Unknown songs fall back to title-literal concepts plus a genre-neutral musical emblem, confidence `low`, and no verified facts.
- `--metadata FILE` merges cached research: allowed keys are `title`, `artist`, `verified_associations` (`[{"note", "source"?}]`), `interpretations`, `candidate_concepts`, `recommended_direction`, `rationale`, `confidence`, and `sources`. Title/artist mismatches and malformed fields raise `ContextError`. Missing or invalid files fail gracefully with clear errors. No network access is performed anywhere.

## Quality metrics (advisory, separate from validation)

`assess_quality(asset)` reports metrics without deciding artistic merit:

- `opaque_colors`: distinct opaque RGBA values used across the base grid and all authored frames.
- `occupancy`: opaque pixel ratio of the base grid.
- `bounding_box` and `margins` of the base artwork.
- Findings: fewer than 5 or more than 12 used colors, occupancy below 20% or above 80%, artwork touching the canvas edge, and duplicated palette RGBA values.

The CLI prints these metrics on `validate`, `preview`, and `approve`, and records them in every manifest. Passing validation does not replace inspecting the enlarged preview and frame sheet.

## GIF rendering and verification

- Input: a validated asset. Frames come from the animation engine, independent of authoring strategy.
- Each frame is an indexed P-mode image with one shared palette: index 0 is reserved for transparency (palette slot 0 = `(0,0,0)`), followed by opaque colors in palette order.
- Pillow's GIF writer merges consecutive frames whose pixels are identical and sums their durations. To preserve the configured frame count and per-frame timing, the renderer alternates a color between two palette slots with the same RGB on consecutive visually identical frames. This changes only palette indices, not visible pixels. GIF output therefore supports up to 254 distinct opaque colors when duplicates must be preserved; otherwise up to 255.
- Save options: format `GIF`, `save_all=True`, `loop=0`, `transparency=0`, `disposal=2`, `optimize=False`, `background=0`, `duration=frame_duration_ms`.
- After writing, the renderer reopens the saved file and verifies: GIF format, dimensions, frame count, infinite loop (`loop == 0`), first-frame transparency index 0, palette slot 0, each frame's duration, disposal method 2 on every frame, and exact RGBA pixel equality for every frame against the expected frames. Any mismatch raises `RenderingError`.
- Previews: `preview.png` is the first frame enlarged by `scale` (default 8, 1-32 allowed) with nearest-neighbor scaling over a checkerboard. The contact sheet (`*_frames.png` / `frames.png`) tiles every frame at `max(1, scale // 2)` with up to 4 columns.
- The manifest (`manifest.json`) is deterministic JSON with renderer version, asset metadata, `asset_reused`, GIF details and SHA-256, preview/contact-sheet details, animation configuration, and quality metrics. It contains no timestamps. Repeated renders of the same asset produce byte-identical GIF, preview, contact sheet, and manifest files.

## CLI exit behavior

- Exit 0 on success.
- Exit 1 for validation, contract, context, authoring, storage, rendering, or batch failures (batch commands fail at the end if any song failed, while still writing the batch manifest).
- Exit 2 for argparse usage errors. Errors are printed to stderr with specific messages.
