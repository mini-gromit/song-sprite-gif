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

Selects a visual direction and animation approach.

Creative decisions may be AI-assisted. Stable selection and configuration logic should remain testable.

### Authoring interface

Defines the interchangeable authoring strategies.

Both strategies return the same asset structure.

### AI-assisted authoring

Produces structured pixel artwork using the coding agent's creative capabilities.

It must not introduce a mandatory runtime AI service.

Approved designs are saved and reused.

### Deterministic authoring

Uses curated designs, reusable templates, and procedural drawing helpers.

### Validator

Checks asset dimensions, palette references, transparency, grid integrity, animation compatibility, and boundaries.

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

Support versioning and future migration.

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
