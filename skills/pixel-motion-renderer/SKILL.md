---
name: pixel-motion-renderer
description: Implement deterministic pixel-art animation, per-frame timing, transparent GIF rendering, and saved-file verification for native 16x16 icons.
---

# Pixel Motion Renderer

> M14 update: native-authored artwork uses **four individually authored poses on a stable anchored base** by default (hold + quick beats, clean loop seam), drawn directly at 16×16 with `pixel_toolkit`. Do not default to generic whole-sprite translation, scaling, or quadrant shuffling; M12 whole-sprite synthesis is legacy/external-raster experimental only. Native-grid artwork goes straight through the deterministic animation engine and verified GIF renderer without any resampling, palette changes, or pixel replacement.
>
> M8 update: animation intent is recorded in schema 1.2 `design` metadata and evaluated by `song-sprite diversity`. Prefer authored poses with meaningful shape/pose changes; keep decorative sparkle/twinkle as a secondary accent, not the primary motion. New deterministic motifs use 4–5 authored poses with per-frame timing and distinct adjacent frames/loop seams; `quality.py` reports static adjacent frames and loop-seam change.

## Purpose

Turn approved 16x16 sprite assets into seamless, transparent animated GIFs whose motion communicates a clear action.

The renderer and animation engine stay completely independent of the artwork authoring strategy. AI-assisted and deterministic assets use the exact same contract and pipeline.

## Native canvas

- 16x16 is the default and primary canvas; the pipeline still supports other configured sizes for legacy or special assets.
- All frames are full-canvas character grids with a 1px transparent border.
- Integer coordinates only. No antialiasing, blur, or interpolated resizing.

## Animation design

Choose the animation form that fits the subject's action, not the other way around.

### Authored multi-frame poses

Use explicit frames when the subject changes shape or pose:

- Butterfly wings: open, half, closed, half again.
- Candle flame: tall, leaning right, wide flare, leaning left, short - while the candle body stays fixed.
- Owl: awake hold, sideways glance, half-blink, closed, half-open - while the body stays anchored.
- Sun: rays flare and settle while the face winks.
- Opening/settling props, dancing figures, walking legs, blinking faces, moving limbs.

Authored frames share the asset palette and each pose is validated like the base artwork (shape, palette keys, opaque pixels, transparent background, edge margins, colour limit).

### Procedural animation

Use only when the motion is naturally mathematical secondary motion:

- `bob` (vertical float), `sway` (horizontal float), `pulse` (nearest-neighbour scale), `sparkle` (staggered plus twinkles), `none` (static).

Do not apply the same generic bob or pulse to every subject as a substitute for a meaningful action. For example, do not animate a candle by pulsing the whole candle; change the flame shape while the candle stays still. Sparkles are appropriate as an accent around a star or musical note.

### Timing

- Frame count serves the action; 3-6 authored poses usually beat 8 padded frames.
- Use `animation.frame_durations_ms` (one duration per frame, multiples of 10 ms, 20-60,000 ms) for natural timing. `frame_duration_ms` is the uniform fallback and remains required.
- Typical rhythm: long resting hold (300-900 ms), quick action beats (70-150 ms), occasional accent, then loop. Avoid a mechanical metronome when the action calls for anticipation or a hold.
- Every frame should contribute. Adjacent frames, including the last-to-first loop seam, must differ visibly. Duplicate poses are acceptable only as non-adjacent closing/opening beats.
- Keep anchors stable: the candle body, owl torso, butterfly body, or sun disc should remain recognizable while the moving part acts.

## Seamless looping and boundaries

- The first and last frames must connect naturally with no jump in size, position, or expression.
- Never clip artwork. If a procedural motion would push opaque pixels onto the canvas edge, validation fails with an error instead of silently cropping.
- Prefer anchored authored poses when the moving part cannot safely stay inside a procedural transform.

## GIF rendering (Pillow)

- Every frame is an indexed P-mode image sharing one palette: index 0 is reserved for transparency (slot 0 = black), followed by opaque colours.
- Pillow merges consecutive identical frames and sums their durations. To preserve every configured frame and its per-frame duration, the renderer alternates a colour between two identical-RGB palette slots on consecutive identical frames; visible pixels are unchanged.
- Saved GIF options: `save_all=True`, `loop=0` (infinite), `transparency=0`, `disposal=2` (restore to background), `optimize=False`, `background=0`, `duration=[frame durations]`.
- The renderer reopens the saved GIF and verifies: format, dimensions, frame count, loop count, transparency index 0, palette slot 0, each frame's duration, disposal method 2 on every frame, and exact RGBA equality for every frame. Any mismatch raises `RenderingError`.
- Rendering is deterministic: repeated renders produce byte-identical GIF, previews, contact sheet, and manifest.

## Previews and manifests

- `preview.png`: first frame enlarged with nearest-neighbor scaling (default 8x, scale 1-32 allowed) over a checkerboard.
- `*_frames.png` / `frames.png`: every frame tiled at the same scale as the preview (up to 4 columns) so individual pixels, poses, and the loop order are easy to inspect.
- `manifest.json`: renderer version, asset metadata, `asset_reused`, GIF file/hash/size/dimensions/frame count/`frame_durations_ms`/cycle duration/transparency/disposal/verification flags, preview and contact sheet details, animation configuration, and quality metrics. No timestamps.

## Inspect and verify

1. Read the GIF (native 16x16) to judge how it actually reads at display size.
2. Inspect the enlarged preview and contact sheet for pixel placement, margins, and adjacent-pose differences.
3. Report actual saved-file verification: frame count, per-frame durations, infinite loop, transparency, disposal, and byte-identical repeated renders.
4. Do not involve AI in timing math, encoding, validation, or routine preview generation; AI only decides the artwork and poses.
