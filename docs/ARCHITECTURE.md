# Architecture

## Overview

Song Sprite GIF separates creative artwork authoring from deterministic animation and rendering.

The application has two interchangeable authoring strategies:

- AI-assisted: primary strategy.
- Deterministic: alternative strategy.

Both produce the same versioned sprite asset contract.

## Processing pipeline (native-grid-first, M14)

Song Input
    |
Song Context Resolver
    |
Creative Brief (one strong subject, silhouette, palette, four poses, timing)
    |
    +-- Native-grid AI-assisted authoring (primary)
    |     pixel_toolkit.py: explicit palette roles, NativeCanvas, anchored base
    |     + four individually authored poses -> schema 1.2 SpriteAsset
    |
    +-- Deterministic authoring (curated native 16x16 motifs)
    |
    +-- External raster conversion (experimental/reference only)
          native_grid.py lossless passthrough for clean 16x16 / integer upscales;
          pixelart.py / ingest.py lossy conversion for arbitrary raster art
    |
Shared Sprite Asset
    |
Validation + advisory quality
    |
Animation Engine (authored frames returned unchanged)
    |
GIF Renderer (deterministic; saved GIF reopened and verified)
    |
GIF + Native 16x16 / Enlarged Preview + Contact Sheet + Manifest

## Responsibility boundaries

### Context resolver

Obtains useful song metadata and verified associations.

### Planner

Selects a visual direction and animation approach. The deterministic planner (`planner.py`) combines title phrases/keywords, curated offline song direction/interpretations, and recent `AnimationProfile`s for diversity-aware tie-breaking and fallback selection. Concepts (`concepts.py`) carry structured animation guidance in `sprite_concept.v2`; `diversity.py` profiles assets (declared `design` metadata on schema 1.2 or inferred for legacy) and evaluates collection variety.

Creative decisions may be AI-assisted. Stable selection and configuration logic remains testable.

### Authoring interface

Defines the interchangeable authoring strategies.

Both strategies return the same asset structure.

### AI-assisted authoring

**Primary production path (M14): coding-agent native-grid authoring.** The agent resolves song context, writes a structured `CreativeBrief` (`creative_brief.py`), and draws the native 16x16 pixel grid directly in Python with `pixel_toolkit.py` (`Palette`, `NativeCanvas`, `NativeSprite`, expression helpers). It authors four individually authored poses on a stable anchored base with per-frame durations, then builds the canonical schema 1.2 asset. Validation, preview, explicit approval, storage, and deterministic rendering are unchanged. No image generation or downsampling is involved, and iterative refinement is individual pixel edits.

**Optional runtime providers (experimental/reference only).** `song_interpretation.v2` -> `sprite_concept.v2` -> image prompt/pose sheet -> deterministic ingestion/animation; M12's `single_subject` mode (prompt v3, composition gate, palette-mode downsampling, song-aware 4-pose motion synthesis) remains available for experiments. Neither is mandatory; offline operation works fully without providers. Generated images are candidates only and pass through validation, preview, and explicit approval.

**Programmatic runtime path (M18).** `native_authoring.py` composes the offline context resolver, deterministic planner, curated native motifs, runtime `CreativeBrief` construction, schema 1.2 asset builder, validation/quality and deterministic renderer behind `author_native_sprite()` / `render_native_authoring()`. It is callable locally and by the `yoto-studio/workers/runpod-native` CPU worker (`native_authoring.v1`); it does not replace the coding-agent M14/M15 workflow or add runtime AI.

**Explicit input kinds.** `native_grid.py` detects clean 16x16 (or exact integer nearest-neighbour upscale) pixel grids with a 1px transparent border and preserves exact pixels/colours/transparency. Native-grid artwork never runs through `prepare_pixel_art` (which raises `ArtworkCompositionError` on native-grid input) or automatic whole-sprite animation synthesis; `ingest_single_subject_image` / `ingest_image` return a lossless static native-grid passthrough asset. External raster artwork continues through the separate lossy conversion utilities and records `source_kind: "external_raster"`.
lutter) inside the safe margin. Source artwork quality and final 16x16 sprite quality are assessed separately; the deterministic pipeline is responsible for the final icon.

Approved designs are saved and reused.

### Deterministic authoring

Uses the curated native 16×16 motif library (`motifs/`: 31 motifs with authored poses and design metadata), the diversity-aware planner, and strict pixel drawing helpers. The legacy five-template API remains supported. Deterministic authoring is a pure function of context + recent history.

### Validator and quality metrics

Validation checks schema versions 1.0-1.2, asset dimensions, palette references, transparency, grid integrity, animation compatibility, boundaries, and `design` vocabulary (schema 1.2 only). Advisory `quality.py` metrics cover colour count, occupancy, margins, isolated pixels, frame-to-frame change, static adjacent frames, and loop-seam change; M12 adds silhouette cohesion (opaque components/largest component fraction), pixel-cluster noise metrics, luminance contrast, cross-frame palette overlap, adjacent-frame silhouette overlap, and `silhouette_readable`; M14 adds `native_canvas`, `distinct_frame_count`, `cycle_duration_ms`, `frame_margin_min`, `frame_isolated_pixels_max`, and `frame_palette_consistent`. Source-artwork `pixelart.analyze_artwork` separately flags multi-panel/collage/busy-border layouts before conversion, and `prepare_pixel_art` rejects native-grid input. Visual inspection of the native 16x16 result and explicit human approval remain mandatory; automated metrics never auto-approve artwork.

### Animation engine

Consumes authored animation frames (the default: four individually authored poses on a stable anchored base) or generates procedural motion for natural secondary movement. Whole-sprite translate/scale synthesis is legacy/external-raster only, never the default for native-authored artwork.

Animation must be deterministic.

### Renderer

Uses Pillow to generate transparent looping GIFs and enlarged previews.

Rendering must not depend on how artwork was authored.

## Sprite asset contract

The initial contract should include:

- schema_version
- song metadata
- authoring strategy
- visual subject
- source rationale
- confidence
- canvas dimensions
- palette
- pixel grid
- animation configuration
- optional structured `design` metadata (schema 1.2)

Schema 1.0/1.1 assets remain valid and renderable; new assets use schema 1.2. Each motif/concept also records composition/palette notes used to build concepts and documentation.

The initial canonical representation is a character grid with explicit RGBA palette values.

Static artwork and authored animation frames must use compatible representations.

## Asset lifecycle

1. Author artwork.
2. Validate artwork.
3. Generate preview.
4. Review visual quality.
5. Approve asset.
6. Store permanently.
7. Reuse during future rendering.

Existing approved assets must not be regenerated automatically.

Asset replacement requires explicit permission.

## AI efficiency

- One focused authoring pass.
- One design per song.
- Maximum one targeted refinement by default.
- Reuse approved assets.
- Avoid unnecessary research.
- No multi-agent orchestration.
- No mandatory external model API.

## Determinism

Given the same approved sprite asset, configuration, and renderer version, output should be reproducible.

No random behavior without an explicitly configured deterministic seed.

## Future extensibility

The architecture should allow:

- Additional authoring strategies.
- Different pixel canvas dimensions.
- Additional procedural motions.
- Authored multi-frame animation.
- Alternative asset representations.
- Different output formats.

Do not implement speculative features until needed.
