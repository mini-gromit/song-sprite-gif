# Visual Guide: Polished 16x16 Animated Icons

This guide turns the visual-quality upgrade into repeatable criteria for future artwork. The animated Yoto icon collection at <https://www.yotoeverything.com/icons/animated> was studied as a quality reference only; none of its artwork is copied or reproduced in this project.

## What the reference collection does well

Eight animated icons from the reference collection were inspected frame by frame with Pillow (owl blinking, butterfly flapping, candle flickering, present popping, alien glowing, ghost floating, star shining, storm cloud flashing). Useful observations:

- **Every icon is native 16x16** - no downscaled illustrations, no hidden extra resolution.
- **Bold, flat shapes fill most of the canvas.** Icons are built from large connected colour regions with minimal outlines. The silhouette alone usually identifies the subject.
- **Tiny, deliberate palettes.** The studied icons use roughly 2-10 opaque colours, often 2-3 tones for one material plus one accent. Highlights and shadows are single clean clusters, not dithering.
- **Faces and key motifs are oversized.** Eyes, flame cores, wings, and faces get the pixels they need; secondary detail is dropped.
- **Animation is an action, not a transform.** The owl's eyes close and reopen; the butterfly's wings sweep through open, half, and folded poses; the candle body never moves while the flame changes shape; the present lid opens and settles. None of these rely on whole-sprite bouncing or scaling as the main idea.
- **Timing has rhythm.** Holds of 0.6-2.4 seconds sit next to 70-210 ms action beats. Frame counts stay small (4-12), with per-frame durations rather than padding.
- **Every frame changes the read.** Adjacent frames differ; loops return naturally to the starting pose.

## M14 native-grid-first standard

Production artwork is authored directly on the 16×16 grid in readable Python with `song_sprite_gif.pixel_toolkit` (see [`NATIVE_AUTHORING.md`](NATIVE_AUTHORING.md)). Before drawing, write a structured `CreativeBrief` with one strong recognizable subject, why it fits the song, silhouette, distinctive features, expression, action, palette roles, four authored poses with timing, and details that must survive at 1×. Draw with explicit palette roles and strict coordinates (no silent clipping); build poses from a stable anchored base with deliberate expression/part changes. Native-grid artwork goes straight to validation and deterministic rendering — never through raster generation, downsampling, quantization, or M12 `prepare_pixel_art`. Diffusion/imported raster conversion is experimental/reference only.

M14 pilot references (isolated under `output/m14_native_authoring/`): Mr. Blue Sky (dapper cloud gentleman tipping his top hat as a gold sun pops out), Baby Beluga (white beluga calf blowing bubbles and flicking her tail above a curling wave), Beat It (red zipper jacket with a snapping white glove and golden lightning crackle). Each uses 7 opaque colours, ~47–57% occupancy, 4 authored poses with hold-and-beat timing, and passes validation plus visual inspection at native 16×16 and 8×. The original 49 icons remain the visual quality baseline. The M15 pass (isolated under `output/m15_subject_recognition/`) replaced the ambiguous M14 Beat It jacket bust with a full-body dancing figure in the red jacket and white glove, rebuilt Baby Beluga as one connected white whale silhouette, and kept the clear Mr. Blue Sky unchanged.

## M15 subject recognition standard

A polished animation whose subject cannot be identified is not finished. Before drawing pixels, state the intended subject, why it fits the song, the defining silhouette, the key identifying features, the primary pose, the four animation poses, palette/contrast roles, details safely omitted at 16×16, and the expected first-glance read (recorded in the creative brief as `first_glance_read` and `omit_at_16x16`). Then check every icon against:

- **A — First-glance recognition:** someone can identify the subject without being told the song title. The subject need not be literal, but its intended identity must be apparent.
- **B — Silhouette recognition:** as a single solid silhouette the subject still reads as a person, animal, vehicle, instrument or object — not an unrelated abstract shape. Parts connect; no floating limbs or detached tail lobes.
- **C — Key-feature recognition:** the few defining features are visually distinguishable and get the scarce pixels.
- **D — Composition:** one coherent subject. Decoration never competes with the defining form.
- **E — Animation consistency:** the subject stays recognizable across all four frames and the loop seam; movement reinforces identity.
- **F — Native-resolution readability:** judge the actual 16×16 pixels first. Enlargement, smoothing or effects must not be needed to make an unclear sprite acceptable.

When an icon is polished but ambiguous, the fix is usually a different silhouette, pose, angle, feature arrangement, simpler composition or metaphor — not automatically more pixels, colours or detail. Leave strong artwork unchanged; compare original and revised sprites side by side at 1× and enlarged nearest-neighbour scale, and keep the original recoverable.

## Practical criteria for Song Sprite GIF

### 1. Canvas and composition
- Native 16x16 with a 1px transparent border on every side in every frame.
- Subject fills about 35-60% of the canvas; keep moving room for rays, wings, ears, or flame.
- One subject and one action. A strong subject that can *do* something beats a busier static emblem.
- Use negative space intentionally; do not fill corners with decoration.
- Break symmetry where it adds personality: one winking eye, an off-centre flame tip, asymmetric spots or highlights.

### 2. Silhouette and pixel placement
- Check the silhouette as a single solid shape; if it could be confused with an unrelated blob, the pose needs simplification.
- Build with clean colour clusters and stair-stepped curves; avoid single-pixel noise and jagged 1px bumps.
- Keep moving parts attached cleanly to the body/anchor.
- Remove details that vanish at actual 16x16. If it only works enlarged, it does not work.

### 3. Palette, contrast, and shading
- 5-12 used opaque colours is a good target; fewer is fine when every colour has a job. Do not leave unused palette entries.
- Use 2-3 tones per material (highlight, base, shade) with a consistent light direction (upper-left light is a safe default).
- Prefer flat fills and selective dark lines for features/separation over near-black outlines around every shape.
- Light subjects (snow, wax) need a tinted outline or coloured neighbour shapes to read on light backgrounds.
- Reserve bright white for glints and sparkle cores; use off-white and tinted darks elsewhere.

### 4. Character and expression
- Eyes carry tiny characters: 2x2 amber irises with dark pupils and one white glint, or 2x2 dark eyes with a glint.
- Give the face a clearable beat: a sideways glance, a wink, a slow blink, a small smile, a tongue in an open mouth.
- Keep the body anchored while the expressive part moves. That contrast reads better than moving everything at once.

### 5. Animation quality
- Choose authored multi-frame poses when the subject changes shape or pose: wing flap, flame flicker, blink/glance, wink, pop-open, dance.
- Use procedural motion only where it fits: twinkling sparkles around a star/note, gentle floating for a ghost. Avoid applying generic `bob` or `pulse` to every subject.
- Plan timing: a resting hold plus quick action beats, for example `[620, 110, 280, 110]` ms for a sun shimmer-and-wink or `[700, 420, 70, 150, 70]` ms for a glance followed by a blink.
- Keep authored frames small in number but distinct. 4-6 frames usually tell an action better than 10 padded ones.
- Adjacent frames and the loop seam must differ visibly. Duplicate poses are acceptable only as non-adjacent closing/opening beats (for example, half-closed eyes on the way into and out of a blink).
- Verify the loop returns to the first pose without a jump in position, size, or expression.

### 6. Review workflow
1. Validate the asset technically.
2. Render the GIF and previews.
3. Look at the GIF at native 16x16 (or a 1:1 frame strip) first: does the subject and action read instantly without the song title? Apply the M15 recognition checks A–F.
4. Inspect the enlarged first-frame preview and the all-frame contact sheet: composition, pixel clusters, palette, margins, and pose differences.
5. Name the single most important weakness (recognition first, then craft). Make at most one targeted refinement, comparing before and after at native 1×.
6. Approve and store only after native and enlarged inspection.

## M8 curated motif library and benchmark

The M8 motif library (`src/song_sprite_gif/motifs/`) contains 31 native 16×16 subjects built to these criteria: 5–11 flat colours, bold silhouettes, 20–58% occupancy, authored 4–5 pose cycles, a 1 px transparent border, and structured `design` metadata. Each motif is exercised by `tests/test_m8.py` (validation, quality, adjacent-frame and loop-seam change) and rendered in the 16-song benchmark `fixtures/m8_benchmark_songs.json` via `python scripts/m8_benchmark.py`. The benchmark’s contact sheet and gallery show every frame, the enlarged nearest-neighbor preview, and the literal 16×16 view; inspection of those outputs drove the skeleton, wave, heart, flower, shooting-star, and moon refinements recorded in `../yoto-studio/docs/M8_BENCHMARK_RESULTS.md`.

## Legacy benchmark assets

| Asset | Strategy | Native canvas | Action | Frames | Per-frame durations (ms) |
| --- | --- | --- | --- | --- | --- |
| Here Comes the Sun | deterministic | 16x16 | Coral rays flare and settle; the sun winks and laughs | 4 | 620, 110, 280, 110 |
| Hedwig's Theme | AI-assisted | 16x16 | Snowy owl glances sideways, then blinks and reopens | 5 | 700, 420, 70, 150, 70 |
| Candle in the Wind | AI-assisted | 16x16 | Flame sways, flares, dips, and leaps while the candle and brass holder stay still | 5 | 380, 110, 130, 110, 120 |
| Butterfly | AI-assisted | 16x16 | Wings open wide, half-fold, close, and half-open again | 4 | 220, 90, 140, 90 |

Legacy approved assets from schema 1.0 (32x32 samples and the earlier star) remain valid and reusable, but new work should meet the native-16x16 standard above.

## Source files for the benchmark artwork

- Deterministic templates and authored sun frames: `src/song_sprite_gif/templates.py`
- AI-assisted approved artwork: `assets/sprites/` (owl, candle, butterfly)
- Benchmark song list: `fixtures/benchmark_songs.json`
- Rendered outputs (gitignored): `output/benchmark/`
