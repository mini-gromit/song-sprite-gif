---
name: pixel-art-authoring
description: Create polished, distinctive, native 16x16 pixel-art sprite assets directly with readable Python pixel code, a structured creative brief, explicit palettes, and four individually authored animation poses.
---

# Pixel Art Authoring (Native-Grid-First, M14)

## Purpose

Create polished, song-specific animated pixel-art icons at **native 16×16** by drawing the pixels directly in Python. The artwork is constructed on an explicit 16×16 character grid with an explicit RGBA palette and four individually authored poses, then handed to the deterministic validator and renderer.

AI-assisted authoring (the coding agent drawing the sprite) is the primary strategy. Deterministic authoring is the interchangeable alternative using the same asset contract.

**Do not generate a large raster image and downsample it for production artwork.** Image-generation providers are optional research/reference tools only; native-grid artwork goes straight to validation and deterministic rendering.

Read `docs/NATIVE_AUTHORING.md` alongside this skill.

## Visual bar

Aim for the clarity, personality, and economy of the best small animated icons (use the animated Yoto icon collection as a quality reference: bold shapes, deliberate colour blocks, expressive faces, and an action you can read at a glance). Never copy or reproduce reference artwork.

Avoid generic emoji-like shapes, mechanical mirror symmetry, random stray pixels, heavy outlines around every form, and details that dissolve into noise at 16×16. Make every pixel intentional.

## Native canvas and format

- **Native 16×16 is the default and primary artwork format.** Design at 16×16 from the first pixel; never downscale a larger drawing.
- Transparent background (`.`) and an explicit, opaque RGBA palette; typically 5–12 used colours, each with a role. No duplicate palette values, no unused/partial-alpha colours.
- Keep a **1px transparent border on every side in every pose** (safe interior is x/y 1..14). `NativeCanvas` rejects off-border drawing instead of clipping.
- Crisp pixels only: no antialiasing, blur, or soft edges.
- Canvas occupancy usually 35–60%; one strong connected silhouette with deliberate negative space.

## Step 1 — Creative brief before pixels

For every song, write a structured `CreativeBrief` (`song_sprite_gif.creative_brief`) containing:

- song title and artist
- recognizable visual subject (one strong concept, not a word-association prop)
- why that subject represents the song (cultural context / lyrics / style where appropriate)
- main silhouette
- distinctive identifying features
- expression or personality
- action or movement
- primary palette roles
- secondary and accent colours
- the four authored animation poses (`PoseSpec`: name, what changes, duration in ms)
- animation timing (resting hold + quick action beats)
- important details that must remain recognizable at 16×16
- optional cultural context, alternatives considered, and notes

Use the song context resolver (`song-sprite context ...`) for verified facts and cached research. Distinguish verified facts from creative interpretation; never invent franchise/artist associations or quote lyrics.

### Design priorities

- One strong, recognizable visual concept over several competing objects.
- Strong silhouette and oversized key features; fill the canvas intentionally.
- Deliberate clusters (2–5 px), clear colour contrast and selective shading/highlighting with a consistent light direction.
- Expressive faces/characters: glinted eyes, winks, mouths, cheeks, accessories that belong to the subject.
- Purposeful asymmetry and a specific, song-driven action.
- Avoid generic emoji-like forms, overused decorative stars/sparkles, and details that vanish at 1×.

## Step 2 — Draw the native grid with `pixel_toolkit`

Use `song_sprite_gif.pixel_toolkit` (`Palette`, `Color`, `NativeCanvas`, `NativeSprite`, `eye`/`eyes`, `mouth`, `cheek`, `sparkle`). Keep the authoring script readable and editable.

```python
from song_sprite_gif.creative_brief import CreativeBrief, PoseSpec
from song_sprite_gif.models import DesignMetadata, ProvenanceEntry
from song_sprite_gif.pixel_toolkit import Color, Palette, NativeSprite, eyes, mouth

PALETTE = Palette({
    "K": Color((34, 34, 74), "deep indigo outline and eyes"),
    "B": Color((96, 176, 234), "sky-blue base"),
    "L": Color((176, 224, 250), "pale highlight"),
    "W": Color((255, 252, 244), "white glint"),
    "Y": Color((255, 206, 84), "gold accent"),
})

BRIEF = CreativeBrief(
    title="...", artist="...",
    visual_subject="...", why_it_represents_song="...",
    main_silhouette="...", distinctive_features=(...),
    expression_personality="...", action_movement="...",
    primary_palette=(...), secondary_accent_colors=(...),
    poses=(
        PoseSpec("rest", "neutral hold", 260),
        PoseSpec("wink", "one eye closes", 110),
        PoseSpec("action", "main action beat", 160),
        PoseSpec("settle", "return beat", 110),
    ),
    must_keep_details=(...),
)

sprite = NativeSprite(
    title=BRIEF.title, artist=BRIEF.artist, palette=PALETTE, brief=BRIEF,
    design=DesignMetadata(
        subject_category="character", animation_family="expression",
        primary_motion="wink", secondary_motion="accent_flash",
        movement_direction="none", loop_behavior="hold_and_beat",
        frame_sequence="rest -> wink -> action -> settle -> loop",
    ),
)

def body(canvas):
    canvas.ellipse(7, 7, 5, 5, "K")
    canvas.ellipse(7, 7, 4, 4, "B")
    eyes(canvas, (5, 6), (9, 6), key="K", glint="W")
    mouth(canvas, 6, 9, style="smile", key="K")
    canvas.pixels([(11, 3), (12, 3)], "Y")

sprite.base(body)
sprite.pose("rest", 260)
sprite.pose("wink", 110, edits=[(5, 6, "."), (6, 6, ".")])
sprite.pose("action", 160, draw=lambda c: c.replace_pixels([(12, 4, "W")]))
sprite.pose("settle", 110, draw=lambda c: c.px(11, 4, "Y"))

asset = sprite.build_asset(provenance=(
    ProvenanceEntry("verified", "Verified song fact ...", "Source"),
    ProvenanceEntry("interpretation", "Design interpretation ..."),
))
```

Toolkit primitives: `px`, `hline`, `vline`, `rect`/`fill_rect`, `outline_rect`, `line`, `ellipse`/`disc`, `ring`, `poly`, `stamp`, `stamp_map`, `pixels`, `cluster` (validates 8-connectivity), `mirror`, `outline_opaque`, `replace_pixels`, `clear`, `clone`. Expressions: `eye`, `eyes`, `mouth`, `cheek`, `sparkle`. `NativeSprite.pose(...)` clones the anchored base and applies edits/draw callbacks; `build_asset()` validates and returns schema 1.2. Iterative refinement is individual pixel edits, never regenerating the whole artwork.

## Step 3 — Four authored animation poses

- Use **four individually authored poses** (3–6 generally) that change the expressive/action part while the body anchor stays stable.
- Each pose should have a clear job: resting hold, anticipation/action, accent, settle/loop.
- Small deliberate changes beat whole-sprite movement. **Do not use whole-sprite translation, scaling, or quadrant shuffling as the default animation.**
- Use natural timing: resting holds of a few hundred ms plus quick action beats of roughly 70–150 ms via `frame_durations_ms`. Avoid a mechanical uniform metronome unless the action truly calls for it.
- Adjacent poses and the loop seam (last→first) must differ visibly. Duplicate non-adjacent settle/open poses are acceptable only as genuine closing/opening beats.
- Never rely on clipping; every pose must keep the 1px transparent border.

## Step 4 — Validate, preview, inspect, approve

1. `song-sprite validate <sprite.json>` — contract + advisory metrics.
2. `song-sprite preview <sprite.json>` — enlarged preview, all-frame contact sheet, verified preview GIF.
3. Inspect **native 16×16 size first** (and a native 1× strip), then the enlarged nearest-neighbor preview and all-frame sheet. Confirm silhouette, readability, palette roles, clusters, margins, expression, pose differences, and loop.
4. Perform at most one targeted refinement pass for the most important visual weakness.
5. Approve only with explicit permission: `song-sprite approve <sprite.json>` (no `--replace` unless the user explicitly asked to replace approved artwork). Store the creative brief with the work as provenance.
6. `song-sprite generate "Title" --artist "Artist"` renders the final verified GIF.

## Native-grid protection

- Native-grid assets are never passed through `ingest.prepare_pixel_art`, palette quantization, subject isolation, resizing, cleanup, or automatic pixel replacement.
- Imported raster images are `external_raster` and may use the separate experimental conversion utilities, but must never silently enter the native-grid pipeline or be approved as production artwork without human review.

## Quality gate

Inspect and confirm:

- Native 16×16: subject recognizable at actual size, silhouette reads, expression clear, no muddy clusters.
- Enlarged preview: balanced composition, effective occupancy (roughly 25–65%), every pixel intentional.
- Palette: 5–12 used opaque colours with distinct roles, contrast on light and dark backgrounds.
- Transparency/margin: 1px transparent border in every frame, no clipping.
- Animation: subject-specific action, meaningful pose differences, stable identity, natural timing, seamless loop.
- Metadata/brief: subject, rationale, confidence, provenance (verified vs interpretation), notes, and timing accurately describe the design.

A technically valid but visually weak or generically animated design is not complete.
