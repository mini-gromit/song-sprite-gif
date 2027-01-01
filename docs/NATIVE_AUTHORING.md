# Native-Grid Pixel Art Authoring (M14)

M14 restores **native 16×16 pixel-grid authoring** as the primary production architecture for `song-sprite-gif`.

The original 49 icons were produced by a coding agent drawing native 16×16 character grids with explicit RGBA palettes and four individually authored poses. M13 confirmed that diffusion image generation followed by downsampling damages pixel placement, character readability, and motion. The production path is therefore native-grid-first again; image generation providers remain available as optional research/reference tools only.

## Production pipeline

```text
1. Song interpretation          context resolver + cached research
2. Creative brief               CreativeBrief + PoseSpec (docs + code)
3. Pixel-art design             explicit palette roles, silhouette, expression, action
4. Native 16x16 construction    pixel_toolkit (Palette, NativeCanvas, NativeSprite)
5. Four authored poses          stable anchored base + per-pose edits/draw callbacks
6. Deterministic rendering      existing renderer (unchanged)
7. Validation + quality checks  contract validation + advisory quality metrics
8. Human visual approval        native 1x, enlarged 8x preview, all-frame sheet
9. GIF export                   verified transparent looping GIF + manifest
```

The canonical sprite asset is still **schema 1.2** (`docs/SPRITE_CONTRACT.md`). No new file format is required: the toolkit builds the same `SpriteAsset` used by validation, approval, animation, and the renderer. A creative brief is authoring provenance stored alongside each asset (for example `creative_brief.json` in the isolated pilot folder).

## Two input kinds — never mix them

| Input kind | What it is | Pipeline |
| --- | --- | --- |
| **Native-grid artwork** (`native_grid`) | A 16×16 character grid with an explicit flat RGBA palette and 1px transparent border: assets authored with `pixel_toolkit`, existing approved assets, schema 1.0–1.2 JSON, or a clean 16×16 / exact integer nearest-neighbour upscale image | Straight to validation and deterministic rendering. **No** resizing, palette quantization, subject isolation, cleanup, or pixel replacement. |
| **External raster artwork** (`external_raster`) | Arbitrary larger, diffusion-generated, or user-supplied raster images that require conversion | Separate lossy utilities in `pixelart.py` / `ingest.py`. Experimental/reference only; results are candidates and never silently replace native-grid artwork. |

The distinction is implemented in code:

- `song_sprite_gif.native_grid` provides `detect_native_grid`, `require_native_grid`, `classify_artwork_source`, and `NativeGrid`. It accepts only square 16×16 (or exact `16×k` uniform-block upscale) images with fully transparent/opaque pixels, a 1px transparent border, and at most 12-ish opaque colours (configurable). Colours are preserved bit-exactly.
- `pixel_toolkit` never calls image generation or raster conversion. It produces the asset directly.
- `prepare_pixel_art` refuses clean native-grid input with a clear `ArtworkCompositionError` instead of running its destructive conversion.
- `ingest_single_subject_image` / `ingest_image` detect native-grid input and preserve it losslessly (`pipeline: "native_grid_passthrough.v1"`, static asset); they never synthesize generic whole-sprite motion for it. If the native grid exceeds `max_colors`, ingestion raises an error instead of quantizing it.
- External raster conversion still records `source_kind: "external_raster"` in processing metadata.

## Creative brief

`CreativeBrief` and `PoseSpec` live in `song_sprite_gif.creative_brief`. A brief records:

- song title and artist
- recognizable visual subject (one strong concept)
- why the subject represents the song
- main silhouette
- distinctive identifying features
- expression or personality
- action or movement
- primary palette roles
- secondary and accent colours
- the authored poses (name, what changes, duration in ms)
- important details that must remain recognizable at 16×16
- optional cultural context, alternatives considered, and notes

A brief validates itself (non-empty required fields, at least two poses, unique pose names, durations as multiples of 10 ms between 20 and 60000 ms) and round-trips to/from JSON. When a `NativeSprite` is given a brief, its pose names, order, and timing must match the brief exactly.

### Design guidance

- One subject and one clear action; prefer a recognizable character/object that can *do* something at 16×16.
- Fill the canvas intentionally (typically 35–60% occupancy) with a strong connected silhouette.
- Use 5–12 flat colours with explicit roles (base, highlight, shade, outline/feature, accent).
- Prefer deliberate clusters of 2–5 pixels; avoid random isolated noise.
- Give characters readable eyes/mouths/cheeks and a personality beat.
- Break symmetry where it adds life; avoid generic emoji-like forms and mandatory sparkles.
- Keep a 1px transparent border in every pose; never rely on clipping.

## Authoring toolkit (`song_sprite_gif.pixel_toolkit`)

The toolkit is intentionally small and readable. It reuses the strict `PixelCanvas` from `drawing.py` with a 1px safe margin and adds palette validation, chainable primitives, expression helpers, named pose construction, and asset building.

### Palette

```python
from song_sprite_gif.pixel_toolkit import Color, Palette

PALETTE = Palette({
    "K": Color((34, 34, 74), "deep indigo outline, eyes"),
    "B": Color((96, 176, 234), "sky blue base"),
    "L": Color((176, 224, 250), "sky highlight"),
    "W": Color((255, 252, 244), "white glint"),
    "Y": Color((255, 206, 84), "gold accent"),
})
```

Keys are single visible non-`.` characters. Colours are opaque RGBA; duplicate RGBA values and partial alpha are rejected. Each colour can carry a human-readable role.

### Canvas primitives (`NativeCanvas`)

All drawing is constrained to the safe 1..14 interior on a 16×16 canvas (a 1px transparent border is enforced before rendering). Off-canvas or off-palette drawing raises `DrawingError` immediately; nothing is silently clipped.

| Primitive | Purpose |
| --- | --- |
| `px(x, y, key)` / `set` / `erase` | individual pixel placement and erasure |
| `hline(y, x0, x1, key)` / `vline(x, y0, y1, key)` | straight lines |
| `rect(x0, y0, x1, y1, key)` / `fill_rect` | filled rectangles |
| `outline_rect(...)` | rectangle perimeter |
| `line(x0, y0, x1, y1, key)` / `draw_line` | Bresenham line |
| `ellipse(cx, cy, rx, ry, key)` / `disc(cx, cy, r, key)` | filled ellipses/circles |
| `ring(cx, cy, outer_rx, outer_ry, inner_rx, inner_ry, key)` | elliptical ring |
| `poly(points, key)` | filled polygon with stroked edges |
| `stamp(x, y, pattern, key=None)` | stamp a character pattern (own keys or one remapped key) |
| `stamp_map(x, y, pattern, mapping)` | stamp a pattern with char-to-key remapping |
| `pixels(points, key)` | collection of pixels |
| `cluster(points, key)` | draw only if points form one 8-connected cluster |
| `mirror(x, y, key, axis="vertical"|"horizontal")` | mirrored pixel pair |
| `outline_opaque(key)` | add a 1px outline in transparent cells adjacent to opaque pixels |
| `replace_pixels(edits)` | apply `(x, y, key)` edits (`"."` erases) |
| `clear()` / `clone()` | clear to transparent / deep copy |
| `used_keys()`, `opaque_pixels()`, `bbox()` | inspection helpers |

Expression and motif helpers: `eye`, `eyes` (open / blink / wink_left / wink_right), `mouth` (smile, smile_small, open, grin, flat, frown, smirk, o), `cheek`, `sparkle`.

### Named poses and anchored base (`NativeSprite`)

```python
from song_sprite_gif.models import DesignMetadata, ProvenanceEntry
from song_sprite_gif.pixel_toolkit import NativeSprite, eyes, mouth

sprite = NativeSprite(
    title="Mr. Blue Sky",
    artist="Electric Light Orchestra",
    palette=PALETTE,
    brief=BRIEF,                 # optional but recommended; enforces pose names/timing match
    design=DesignMetadata(
        subject_category="weather",
        animation_family="expression",
        primary_motion="hat_tip",
        secondary_motion="wink",
        movement_direction="up",
        loop_behavior="hold_and_beat",
        frame_sequence="hat-on -> wink -> hat-tip -> beam -> loop",
    ),
)

def draw_body(c):
    c.ellipse(7, 9, 4, 3, "K")
    c.ellipse(7, 9, 3, 2, "B")
    # ... anchored details ...
    eyes(c, (5, 9), (9, 9), key="K", glint="W")
    mouth(c, 6, 11, style="smile", key="K")

sprite.base(draw_body)           # anchored base shared by poses
sprite.pose("hat-on", 260)       # clone of base, unchanged
sprite.pose("wink", 110, edits=[(5, 10, "K"), (6, 10, "K"), (5, 9, "."), (6, 9, ".")])
sprite.pose("hat-tip", 160, draw=lambda c: c.replace_pixels([...]))  # redraw/edits for the action
sprite.pose("beam", 110, draw=some_callable_or_canvas)

asset = sprite.build_asset(
    provenance=(
        ProvenanceEntry("verified", "1977 song by Electric Light Orchestra ...", "Wikipedia - Mr. Blue Sky"),
        ProvenanceEntry("interpretation", "A dapper sky-blue cloud gentleman ..."),
    )
)
# asset is a validated schema 1.2 SpriteAsset with authored frames + per-frame durations
```

- `base(drawing)` registers the anchored drawing (callable, canvas, or edits).
- `pose(name, duration_ms, draw=None, edits=None, from_base=True, canvas=None)` adds a named authored pose. `draw` may be a callable that edits the cloned base, a `NativeCanvas`, or a list of edits.
- `build_asset(...)` validates the result and returns the canonical `SpriteAsset`; `write_sprite(path, ...)` writes `sprite.json`.
- Iterative refinement is just editing individual pixels in the authoring script (or `edits=[...]`) and rebuilding: no need to regenerate a whole image or re-render from scratch.

## Authored animation

The default and primary animation is **four individually authored poses** (3–6 poses generally; 4 in the M14 standard) sharing a stable anchored base:

- Each pose changes the expressive/action part (eyes, mouth, hat, tail, glove, sun, bubbles, flame, wheels, wings) while the body stays anchored.
- Timing uses per-frame durations with a resting hold and quick action beats (for example `[260, 110, 160, 110]` ms).
- Adjacent poses, including the last-to-first loop seam, must differ visibly and preserve the subject's identity.
- Do not use generic whole-sprite translation, scaling, or quadrant shuffling as the default. Procedural motions remain for natural secondary movement only.

The deterministic animation engine and GIF renderer are unchanged: authored frames pass through verbatim, and the renderer reopens and verifies every saved frame.

## Validation and review

In addition to the existing contract validation and advisory quality checks, `quality.py` now reports extra frame diagnostics:

- `native_canvas` (true for 16×16)
- `distinct_frame_count`
- `cycle_duration_ms`
- `frame_margin_min` (minimum transparent margin across all frames)
- `frame_isolated_pixels_max` (maximum isolated single-pixel count in any frame)
- `frame_palette_consistent` (all frame pixels reference the shared asset palette)

Workflow:

1. `python -m pytest -q` in `song-sprite-gif`.
2. `song-sprite validate output/staging/<asset-id>/sprite.json` — technical validity + advisory metrics.
3. `song-sprite preview output/staging/<asset-id>/sprite.json` — enlarged preview, all-frame contact sheet, verified preview GIF.
4. Inspect **actual native 16×16** pixels first, then the enlarged preview and frame sheet.
5. Approve only with explicit permission; `song-sprite approve` stores `sprite.json` (never overwrites silently).
6. `song-sprite generate "Title" --artist "Artist"` renders the verified final GIF.

Automated metrics are advisory; visual inspection is the final quality authority.

## M14 pilot

The pilot assets are stored in the isolated, gitignored folder `output/m14_native_authoring/`:

- `author/` — readable Python authoring scripts (`mr_blue_sky.py`, `baby_beluga.py`, `beat_it.py`, `build_m14.py`, `draft_preview.py`)
- `briefs/` — creative brief JSON + Markdown per song
- `assets/<slug>/` — `sprite.json`, `creative_brief.json`, verified GIF, 8× preview, 8× frame sheet, native 16×16 PNGs and 1× strips, manifest, validation report
- `gallery/` — `index.html`, `m14_gallery.png`, `gallery.json`, original-baseline comparison sheets
- `report/` — `VALIDATION_REPORT.md`, `results.json`, `DESIGN_DECISIONS.md`

Run `python output/m14_native_authoring/author/build_m14.py` to regenerate all pilot outputs. Nothing is approved into `assets/sprites/` and no production asset or historical benchmark is modified.
