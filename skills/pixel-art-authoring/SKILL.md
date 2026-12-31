---
name: pixel-art-authoring
description: Create polished, distinctive, animation-friendly 16x16 pixel-art sprite assets with intentional pixel placement, expressive character, and a clear subject-specific action.
---

# Pixel Art Authoring

## Purpose

Create polished, song-specific animated pixel-art icons at native 16x16 that read on a small screen and feel alive.

AI-assisted authoring is the primary strategy. Deterministic authoring is an interchangeable supported alternative using the same asset contract.

## Visual bar

Aim for the clarity, personality, and economy of the best small animated icons (use the animated Yoto icon collection as a quality reference: bold shapes, deliberate colour blocks, expressive faces, and an action you can read at a glance). Never copy or reproduce reference artwork.

Avoid generic emoji-like shapes, heavy symmetrical outlines around every form, random decorative pixels, and details that dissolve into noise at 16x16. The goal is not more complexity; it is making every pixel intentional.

## Canvas and format

- **Native 16x16 is the default and primary artwork format.** Design at 16x16 from the first pixel; never downscale a larger drawing.
- Larger canvases (for example 32x32) are supported mainly for legacy assets or when a subject genuinely needs them.
- Use a transparent background (`.`) and an explicit opaque RGBA palette; typically 5-12 used opaque colours.
- Keep a 1px transparent border on every side in every pose. The validator rejects any opaque pixel on the outer edge.
- Reserve room for moving parts (rays, wings, eyelids, tail, flame) so no pose is clipped.
- Crisp pixels only: no antialiasing, blur, or soft edges.

## Practical 16x16 standards

### Silhouette and composition
- Design a silhouette that stays recognizable as a single solid shape. The subject should usually fill 35-60% of the 16x16 canvas without crowding the border.
- One subject, one clear action. Prefer a subject that can *do* something (owl glances and blinks, candle flame flickers, butterfly flaps, sun winks and shimmers).
- Use bold, simple masses: a round owl body, a chunky sun disc, a clean candle pillar, a spread-wing butterfly. Avoid intricate parts that collapse into noise.
- Use negative space deliberately: clean transparent gaps between wings/limbs/rays; do not fill empty corners just because they exist.
- Break symmetry where it adds life: asymmetric highlights, ray shapes, wing spots, antennae, or pupil glances. Perfect mirror symmetry often looks mechanical.

### Pixel placement
- Work in clusters of 2-4 pixels for highlights, cheeks, spots, and glints. Avoid lone stray pixels unless they are a deliberate sparkle.
- Prefer clean stair-stepped curves (2-3 px steps) over jagged 1px bumps.
- Keep forms connected: adjacent limbs, fins, flames, and ears should attach cleanly unless floating is the point.
- Remove any pixel that does not change the read at native size. If a detail disappears at 1x, simplify it.

### Palette, contrast, and shading
- Assign each colour a job: base, highlight, shade, outline/dark feature, accent. Skip unused colours.
- Use 2-3 tones per material with a consistent light direction (usually upper-left highlight, lower-right shade). Warm highlights and slightly cooler or deeper shades add depth.
- Prefer large flat colour blocks over noisy dithering. Selective dark lines are fine for facial features or to separate overlapping light shapes; avoid outlining everything in near-black.
- Test readability on both light and dark backgrounds. White or pale subjects (snowy owl, candle wax) need a tinted outline or coloured neighbour shape to hold their silhouette.
- Use pure white sparingly for eye glints, bubble glints, or sparkle cores. Off-white and tinted dark colours feel richer.

### Character and expression
- Faces sell small icons: 2x2 or 1x2 dark eyes with a 1px white glint, tiny mouths, rosy cheeks, and a visible expression change.
- Pick one expression/action beat and make it unmistakable. For a wink, close one eye completely while the other stays open; for a blink, show open - half - closed - half.
- Keep the body anchored while the expressive part moves (eyes for a blink, flame for a candle, wings for a butterfly). That contrast makes the motion readable and intentional.

## Animation-first authoring process

1. Review the supplied song context.
2. Select one strong subject and the specific action it will perform.
3. Decide the action form before drawing:
   - **Authored multi-frame poses** when the subject changes shape or pose: wing flap, flame flicker, blink, glance, dance, pop-open.
   - **Procedural motion** only when it is the natural secondary action: twinkling sparkles, floating/bobbing, gentle sway, pulse. Do not use generic whole-sprite bobbing or pulsing as a substitute for a real action.
4. Choose palette, composition, and timing. Plan holds plus quick action beats; use `frame_durations_ms` rather than padding frame count.
5. Draw one complete design (palette, base grid, authored poses if used), checking margins as you go.
6. Validate, render, and inspect: native 16x16 result first, then enlarged preview and all-frame contact sheet.
7. Identify the single most important visual weakness. Perform at most one targeted refinement; do not generate competing candidates.
8. Approve and save with enough metadata to reproduce the output.

## Animation guidance

- Use the smallest number of frames that tells the action cleanly: usually 3-6 authored poses. Reference icons often use 4-8 frames with variable timing.
- Every frame should contribute. Adjacent frames, including the loop seam, must look different. Identical poses are acceptable only as non-adjacent closing/opening beats (for example half-closed on the way in and out of a blink).
- Hold resting poses for 300-900 ms; keep action frames short (70-200 ms) with occasional longer accents. Avoid a mechanical uniform metronome unless the motion truly calls for it.
- Keep a clear anchor: the candle body, owl torso, butterfly body, or sun disc stays recognizable while the action happens around it.
- Loop cleanly: the last pose flows naturally back into the first with no jump in size, position, or palette.
- Never rely on clipping; moving parts must stay inside the 1px border in every frame.

## Asset contract

Use the project's documented sprite contract (`docs/SPRITE_CONTRACT.md`).

- Canonical artwork: character grid + explicit RGBA palette, schema version 1.1 (legacy 1.0 assets remain valid).
- Authored poses: `frames` holds full-canvas named grids; `animation.type` is `"authored"`, `frame_count` equals the number of frames, and `frame_durations_ms` holds one duration per frame.
- Procedural animations (`none`, `bob`, `sway`, `pulse`, `sparkle`) may also use `frame_durations_ms`.
- Keep artwork metadata and animation metadata separate. The resting pose is the canonical base `grid`.

## Quality gate

Inspect and confirm:

- Native 16x16: subject is recognizable at actual size, silhouette reads, expression is clear, no muddy clusters.
- Enlarged preview: composition is balanced, occupancy is effective (roughly 25-65% for most icons), every pixel is intentional.
- Palette: 5-12 used opaque colours, clear highlight/shade roles, enough contrast on light and dark backgrounds.
- Transparency and margin: 1px transparent border in all frames, no clipping.
- Animation: action is visible and subject-specific; adjacent frames differ; timing has natural holds and quick beats; loop seam is seamless.
- Metadata: subject, rationale, confidence, provenance (verified vs interpretation), and notes accurately describe the design; timing is recorded.

A technically valid but visually weak or generically animated design is not complete.
