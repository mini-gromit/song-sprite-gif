# Sprite Contract Reference

This document describes schema version `1.1` of the shared sprite asset contract, its animation parameters, validation rules, and output guarantees. Schema `1.0` assets remain readable and renderable. `docs/ARCHITECTURE.md` is the high-level architecture and `docs/VISUAL_GUIDE.md` covers the visual standard.

## Asset location and lifecycle

- Staged work and previews: `output/staging/...` and `output/previews/...` (temporary, never approved automatically).
- Approved assets: `assets/sprites/<asset-id>/sprite.json`, one directory per song. Only `sprite.json` is stored there; GIFs and previews never are. The approved library is local-only and gitignored in this repository, so a fresh clone starts empty.
- `<asset-id>` is the ASCII slug of the title plus `--` plus the artist slug (for example `here-comes-the-sun--the-beatles` or `hedwig-s-theme--john-williams`). Non-ASCII-only identities fall back to `sprite-<sha1 prefix>`. If two distinct normalized song identities produce the same slug (for example `Café` and `Cafe`), the second is stored under `<slug>--<sha1(key)[:8]>` so one song's approved artwork can never overwrite or block another's.
- Song identity for lookup is normalized (Unicode NFKC, case-folded, punctuation collapsed). A song with no artist is a different identity from the same title with an artist.
- Approval validates first, then writes atomically. An existing approved sprite raises `AssetExistsError` unless `replace=True` / `--replace` is given explicitly. There is no automatic regeneration of approved artwork.

## JSON schema (version 1.1)

| Field | Type | Notes |
| --- | --- | --- |
| `schema_version` | string | `"1.1"` for new assets; `"1.0"` remains supported. Unknown versions fail validation. |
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

Parsing rejects missing required fields, unknown fields, and wrong primitive types with a `ContractError` naming the offending location.

### Version 1.0 compatibility

- `1.0` assets have no `frame_durations_ms`; every frame uses the uniform `frame_duration_ms`. They validate and render unchanged.
- All existing approved `1.0` examples (including 32x32 legacy assets) remain valid and reusable.
- New assets, including deterministic ones, are authored with schema `1.1`.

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

In this example (Here Comes the Sun), the resting glow holds for 620 ms, a quick shimmer and wink follow, and the loop lasts 1120 ms in total. The GIF stores each frame with its own verified delay.

## Deterministic authoring

- `DeterministicAuthoring` implements the same `AuthoringStrategy` interface as `AIAssistedAuthoring` and returns a complete `SpriteAsset`.
- `plan_deterministic` selects a curated native-16x16 template from whole words in the title:
  - `tiger` -> `tiger` (16x16, authored glare/blink, durations 820/70/130/70 ms)
  - `star`, `twinkle`, `lullaby` (and plural `stars`) -> `star` (16x16, procedural sparkle, 8 frames, 140 ms)
  - `sun`, `sunrise`, `sunshine` (and plural `suns`) -> `sun` (16x16, authored glow/shimmer/wink, durations 620/110/280/110 ms)
  - `sea`, `ocean`, `fish`, `underwater`, `mermaid`, `coral` (and plurals) -> `fish` (16x16, authored tail-center/up/center/down, durations 240/110/100/110 ms)
  - otherwise `note` (16x16 sparkling eighth note, 8 procedural sparkle frames, durations 360/110/110/110 ms per half), with confidence `medium`
- Templates are built with strict pixel helpers that raise `DrawingError` instead of clipping; the star is a hand-tuned curated grid. Deterministic authoring is a pure function of the resolved context. No randomness is used.
- Legacy approved deterministic assets authored before the 16x16 standard remain untouched and reusable; regenerating the same song with the current template produces the new native-16x16 design.

## AI-assisted authoring workflow

`AIAssistedAuthoring.author()` deliberately raises `AuthoringUnavailableError` with step-by-step guidance, because Python does not invoke AI models at runtime. The workflow is:

1. `song-sprite context "Title" --artist "Artist" [--metadata cached.json] [--json]`
2. Coding agent authors one complete native-16x16 sprite JSON at `output/staging/<asset-id>/sprite.json`, following `skills/pixel-art-authoring/SKILL.md` and `skills/pixel-motion-renderer/SKILL.md`. Decide the action first; use authored poses with `frame_durations_ms` when the subject changes shape.
3. `song-sprite validate <path>`
4. `song-sprite preview <path>` and inspect the native 16x16 GIF/preview plus `preview.png` and `frames.png`.
5. `song-sprite approve <path>` (add `--replace` only with explicit permission).
6. `song-sprite generate "Title" --artist "Artist"` reuses the approved asset and renders outputs.

Calling `generate` with the default AI strategy and no approved asset exits with status 1 and prints the same workflow (including the staging path). It does not fall back silently to deterministic artwork.

## Song context

- The offline catalog lives in `src/song_sprite_gif/data/song_catalog.json` and covers 58 example songs: all 49 tracks of the full playlist (`fixtures/playlist_all_49.json`) plus the earlier examples not on that playlist. Each entry separates verified associations (with source strings) from creative interpretations, and provides candidate concepts, a recommended direction including an action, rationale, confidence, and sources.
- A catalog entry only matches when the normalized title matches and either the artist is unspecified or matches. An artist mismatch produces an honest low-confidence fallback with no borrowed associations.
- Unknown songs fall back to title-literal concepts plus a genre-neutral musical emblem, confidence `low`, and no verified facts.
- `--metadata FILE` merges cached research: allowed keys are `title`, `artist`, `verified_associations` (`[{"note", "source"?}]`), `interpretations`, `candidate_concepts`, `recommended_direction`, `rationale`, `confidence`, and `sources`. Title/artist mismatches and malformed fields raise `ContextError`. Missing or invalid files fail gracefully with clear errors. No network access is performed anywhere.

## Quality metrics (advisory, separate from validation)

`assess_quality(asset)` reports metrics without deciding artistic merit:

- `opaque_colors`: distinct opaque RGBA values used across the base grid and all authored frames.
- `occupancy`: opaque pixel ratio of the base grid.
- `bounding_box` and `margins` of the base artwork.
- Findings: fewer than 5 or more than 12 used colors, occupancy below 20% or above 80%, artwork touching the canvas edge, and duplicated palette RGBA values.

The CLI prints these metrics on `validate`, `preview`, and `approve`, and records them in every manifest. Passing validation does not replace inspecting native-size output, the enlarged preview, and the frame sheet.

## GIF rendering and verification

- Input: a validated asset. Frames come from the animation engine, independent of authoring strategy.
- Each frame is an indexed P-mode image with one shared palette: index 0 is reserved for transparency (palette slot 0 = `(0,0,0)`), followed by opaque colors in palette order.
- Pillow's GIF writer merges consecutive frames whose pixels are identical and sums their durations. To preserve the configured frame count and per-frame timing, the renderer alternates a color between two palette slots with the same RGB on consecutive visually identical frames. This changes only palette indices, not visible pixels. GIF output therefore supports up to 254 distinct opaque colors when duplicates must be preserved; otherwise up to 255.
- Save options: format `GIF`, `save_all=True`, `loop=0`, `transparency=0`, `disposal=2`, `optimize=False`, `background=0`, `duration=[per-frame durations]`.
- After writing, the renderer reopens the saved file and verifies: GIF format, dimensions, frame count, infinite loop (`loop == 0`), first-frame transparency index 0, palette slot 0, each frame's duration against `frame_durations_ms`, disposal method 2 on every frame, and exact RGBA pixel equality for every frame against the expected frames. Any mismatch raises `RenderingError`.
- Previews: `preview.png` is the first frame enlarged by `scale` (default 8, 1-32 allowed) with nearest-neighbor scaling over a checkerboard. The contact sheet (`*_frames.png` / `frames.png`) tiles every frame at the same scale with up to 4 columns.
- The manifest (`manifest.json`) is deterministic JSON with renderer version, asset metadata, `asset_reused`, GIF details (`sha256`, size, dimensions, frame count, `frame_duration_ms`, `frame_durations_ms`, `cycle_duration_ms`, loop, transparency, disposal, verification flags), preview/contact-sheet details, animation configuration, and quality metrics. It contains no timestamps. Repeated renders of the same asset produce byte-identical GIF, preview, contact sheet, and manifest files.

## CLI exit behavior

- Exit 0 on success.
- Exit 1 for validation, contract, context, authoring, storage, rendering, or batch failures (batch commands fail at the end if any song failed, while still writing the batch manifest).
- Exit 2 for argparse usage errors. Errors are printed to stderr with specific messages.
