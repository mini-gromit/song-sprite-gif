---
name: pixel-art-authoring
description: Create distinctive, recognizable, animation-friendly pixel-art sprite assets using a structured pixel grid.
---

# Pixel Art Authoring

## Purpose

Create attractive, song-specific pixel artwork that can be rendered and animated deterministically.

AI-assisted authoring is the primary strategy.

A separate deterministic authoring implementation must remain supported.

## Creative priorities

1. Choose one recognizable visual subject.
2. Prefer strong silhouettes.
3. Make effective use of the available canvas.
4. Use intentional negative space.
5. Establish clear foreground and background separation.
6. Use a restrained but expressive palette.
7. Consider animation before finalizing the composition.

Avoid generic symbols when a more distinctive song-specific subject is available.

## Canvas

Default: 32x32.

Support other configured dimensions, including 16x16.

Artwork must:
- Use integer pixel coordinates.
- Have transparent background pixels.
- Use crisp pixel-art edges.
- Avoid antialiasing.
- Avoid accidental clipping.
- Preserve animation-safe margins.
- Remain recognizable at native resolution.

Target approximately 5-12 opaque colors unless the composition genuinely benefits from more.

## Authoring process

1. Review the supplied song context.
2. Select one strong visual subject.
3. Choose a composition and palette.
4. Create one complete pixel-art design.
5. Review the enlarged preview.
6. Identify meaningful defects.
7. Perform one targeted refinement if needed.
8. Return the approved structured asset.

Do not generate numerous alternatives or perform unnecessary refinement.

## Animation awareness

Consider whether the subject is suitable for:
- Vertical bob.
- Horizontal sway.
- Pulse.
- Sparkle.
- Character blinking.
- Limb movement.
- Dancing.
- Other simple authored pose variations.

Do not force complex animation onto subjects that benefit from subtle motion.

Reserve room for moving parts and prevent edge clipping.

## Asset contract

Use the project's documented sprite contract.

The initial canonical representation is a structured character grid and explicit RGBA palette.

Keep animation metadata separate from artwork data.

## Quality gate

Inspect:
- Native-size recognizability.
- Enlarged composition.
- Silhouette.
- Canvas occupancy.
- Palette contrast.
- Transparency.
- Animation safety.

A technically valid but visually weak design is not complete.

Save approved assets with enough metadata to reproduce their output without additional AI involvement.
