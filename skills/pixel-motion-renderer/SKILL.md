---
name: pixel-motion-renderer
description: Implement deterministic pixel-art animation, transparent GIF rendering, and visual output validation.
---

# Pixel Motion Renderer

## Purpose

Convert approved sprite assets into seamless, transparent animated GIFs.

The renderer must remain completely independent of the artwork authoring strategy.

## Animation categories

### Procedural animation

Support:
- Vertical bob.
- Horizontal sway.
- Pulse.
- Sparkle.

Use deterministic mathematical transformations and integer pixel coordinates.

### Authored animation

Support explicit frame sequences for subjects that require actual pose changes.

Examples:
- Dancing characters.
- Walking characters.
- Moving limbs.
- Character expressions.
- Animated props.

Authored frames must follow the same artwork validation requirements as static artwork.

## Requirements

- Deterministic frame generation.
- Seamless looping.
- No accidental clipping.
- Transparent background preservation.
- Nearest-neighbor scaling.
- Correct frame timing.
- Configurable frame count.
- Safe animation boundaries.

Do not use interpolated resizing or antialiasing.

## GIF rendering

Use Pillow.

Verify:
- Native dimensions.
- Frame count.
- Frame durations.
- Infinite looping.
- Transparent palette index.
- Disposal behavior.
- Actual saved frame transparency.

Reopen generated GIFs for validation.

## Previews

Generate enlarged previews using nearest-neighbor scaling.

Inspect native and enlarged versions when reviewing quality.

## Efficiency

Do not involve AI in mathematical animation, encoding, validation, or routine preview generation.

Reuse existing approved assets.

Keep rendering reproducible across repeated runs.
