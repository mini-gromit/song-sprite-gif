# Architecture

## Overview

Song Sprite GIF separates creative artwork authoring from deterministic animation and rendering.

The application has two interchangeable authoring strategies:

- AI-assisted: primary strategy.
- Deterministic: alternative strategy.

Both produce the same versioned sprite asset contract.

## Processing pipeline

Song Input
    |
Song Context Resolver
    |
Visual Subject Selection
    |
Artwork Authoring Interface
    |
    +-- AI-Assisted Authoring
    |
    +-- Deterministic Authoring
    |
Shared Sprite Asset
    |
Validation
    |
Animation Engine
    |
GIF Renderer
    |
GIF + Preview + Manifest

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

Two paths: optional runtime providers (`song_interpretation.v2` → `sprite_concept.v2` → image prompt/pose sheet → deterministic ingestion/animation) and the coding-agent workflow. Neither is mandatory; offline operation works fully without providers. Generated images are candidates only and pass through the same deterministic ingestion, validation, preview, and approval pipeline.

M12 adds the single_subject mode for diffusion models that cannot reliably produce pose sheets (experimental SDXL-Lightning path): sprite_single_subject_prompt.v3 (with v1/v2 preserved; M13 live validation showed no single prompt reliably produced plain-background single-subject artwork for all songs) asks for one large clearly composed subject on a simple background; pixelart.py analyses source composition (rejects multi-panel/contact-sheet/collage artwork), isolates the main subject (never a blind centre crop), converts it deterministically to a 16x16 palette-mode pixel grid without smoothing/averaging, and ingest_single_subject_image/bytes builds a song-aware 4-pose authored animation (swim, strum, drift, loom, lutter) inside the safe margin. Source artwork quality and final 16x16 sprite quality are assessed separately; the deterministic pipeline is responsible for the final icon.

Approved designs are saved and reused.

### Deterministic authoring

Uses the curated native 16×16 motif library (`motifs/`: 31 motifs with authored poses and design metadata), the diversity-aware planner, and strict pixel drawing helpers. The legacy five-template API remains supported. Deterministic authoring is a pure function of context + recent history.

### Validator and quality metrics

Validation checks schema versions 1.0-1.2, asset dimensions, palette references, transparency, grid integrity, animation compatibility, boundaries, and `design` vocabulary (schema 1.2 only). Advisory `quality.py` metrics cover colour count, occupancy, margins, isolated pixels, frame-to-frame change, static adjacent frames, and loop-seam change; M12 adds silhouette cohesion (opaque components/largest component fraction), pixel-cluster noise metrics, luminance contrast, cross-frame palette overlap, adjacent-frame silhouette overlap, and `silhouette_readable`. Source-artwork `pixelart.analyze_artwork` separately flags multi-panel/collage/busy-border layouts before conversion. Visual inspection and explicit human approval remain mandatory; automated metrics never auto-approve artwork.

### Animation engine

Generates procedural motion or consumes authored animation frames.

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
