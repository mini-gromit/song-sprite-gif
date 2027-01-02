# Song Sprite GIF

## Project purpose

Build a reusable Python CLI that converts song titles and optional artists into distinctive, transparent, animated pixel-art GIFs.

The project prioritizes recognizable song-specific artwork, attractive pixel compositions, and expressive animation.

## Ecosystem role

This repository is the independent **artwork and animation engine** behind Yoto Studio. It owns song-to-visual interpretation, the versioned sprite asset contract, authoring strategies, validation and quality metrics, animation, deterministic GIF rendering, approval storage, and (planned) local/hosted AI provider adapters.

- Keep it independently usable, and keep deterministic rendering working without AI.
- It must not depend on `yoto-studio` or `yoto-songbuilder`, and must not import from them.
- Track identity, projects, playlists, background jobs, AI provider configuration/credentials/consent/usage, and export orchestration belong to `yoto-studio`; do not add them here.
- Central instructions and contracts (sibling repository):
  - `../yoto-studio/AGENTS.md` - primary development instructions.
  - `../yoto-studio/docs/contracts/ARTWORK_CONTRACT.md` - sprite contract summary, artwork identity/reuse, approval/versioning, rendering cache, provenance and licensing.
  - `../yoto-studio/docs/contracts/TRACK_CONTRACT.md` - song identity used for artwork lookup.
  - `../yoto-studio/docs/architecture/REPOSITORY_BOUNDARIES.md` - ownership and cross-repository change protocol.
  - `../yoto-studio/docs/architecture/AI_ARCHITECTURE.md` - provider abstraction and optional AI design.
- Relevant central skills:
  - `../yoto-studio/skills/sprite-art-pipeline/SKILL.md`
  - `../yoto-studio/skills/ai-provider-integration/SKILL.md`
  - `../yoto-studio/skills/python-engine-development/SKILL.md`
  - `../yoto-studio/skills/integration-testing/SKILL.md`
  - `../yoto-studio/skills/release-engineering/SKILL.md` (releases only)
- Changing the sprite contract or other interfaces consumed by the studio follows the cross-repository change protocol: update the contract first, then the engine, then the studio adapter.
- This repository's own `docs/SPRITE_CONTRACT.md` remains the canonical technical reference for schema details; do not duplicate it into `yoto-studio`.

Primary authoring strategy: AI-assisted, native-grid-first (M14, refined in M15). A coding agent interprets the song, writes a structured creative brief, states why the subject will read at native 16x16 (expected first-glance read, defining silhouette, key features, safe omissions), and draws the 16x16 character grid directly in readable Python using `pixel_toolkit.py` (explicit palette roles, strict pixel primitives, anchored base + four individually authored poses). No diffusion model or raster downsampling is part of the production path.

Secondary authoring strategy: fully deterministic (curated native 16x16 motifs). M18 adds `native_authoring.py` (`author_native_sprite` / `render_native_authoring` / `build_native_brief`) as the programmatic runtime orchestration of this deterministic path (offline context → planner/motif → runtime `CreativeBrief` → schema 1.2 asset with four authored poses → validation/quality → deterministic renderer), used locally and by the CPU `yoto-studio/workers/runpod-native` worker (`native_authoring.v1`); no AI, no raster generation, no GPU.

Both strategies must produce compatible schema 1.2 assets and use the same validation, animation, and rendering infrastructure.

Artwork input kinds are explicit: **native-grid artwork** (`native_grid.py`, `pixel_toolkit.py`, approved schema assets, clean 16x16 / integer-nearest-upscale images) goes straight to validation and deterministic rendering with no resizing, quantization, subject isolation, cleanup, or pixel replacement; **external raster artwork** (diffusion images, arbitrary imports) uses the separate experimental conversion utilities in `pixelart.py` / `ingest.py` and must never silently enter the native-grid pipeline.

Optional runtime AI lives in `providers.py` / `prompts.py` / `ai.py` / `ingest.py` (M5; M17 adds the isolated local ComfyUI image provider `local_comfyui` and conversion-failure provenance detail). Image providers are optional research/reference tools, not production artwork authors; M17 local SDXL validation found output far below the native-grid baseline, so SDXL remains optional creative reference only (ADR-0014). Validation, animation, rendering, and storage must never import those modules; AI output is always a candidate that goes through validation, preview, and explicit approval. Keep prompts and schemas versioned.

## Architecture principles

1. Keep artwork authoring independent from animation and rendering.
2. Use a shared, versioned sprite asset contract.
3. Treat approved artwork as reusable permanent assets.
4. Never require runtime AI APIs or paid generation services.
5. Keep the application functional offline.
6. Make animation and GIF rendering deterministic.
7. Prefer simple, focused modules over unnecessary abstractions.
8. Support switching authoring strategies without rewriting downstream systems.

## AI usage

AI-assisted authoring is the primary creative workflow.

Use the coding agent to:
- Interpret available song context.
- Select one strong visual subject and a clear action it can perform.
- Create pixel artwork designed for native 16x16 viewing.
- Compose with the intended animation in mind.
- Refine artwork only when a meaningful quality issue exists.

Efficiency requirements:
- One focused authoring pass per song.
- One initial design, not multiple competing candidates.
- At most one targeted refinement by default.
- Reuse existing approved assets.
- Do not repeatedly research information already available.
- Do not introduce multi-agent orchestration.
- Do not add mandatory external AI API dependencies.

AI makes creative decisions. Python handles validation, transformations, animation, and rendering.

Quality reference: the animated Yoto icon collection (https://www.yotoeverything.com/icons/animated) is a visual bar for economy, personality, and readable motion at tiny sizes. Study its principles; never copy or reproduce its artwork.

## Artwork requirements

- **Default and primary canvas: 16x16 pixels.** Artwork must be designed natively for 16x16, not downscaled from a larger drawing.
- Larger canvases (including legacy 32x32 assets) remain supported where genuinely needed or for backward compatibility; they are not the default.
- Transparent RGBA background.
- Crisp pixel-art edges.
- Nearest-neighbor scaling only.
- No antialiasing or blurred pixels.
- Configurable opaque color limits.
- Target approximately 5-12 opaque colors, each with a clear role.
- Strong silhouettes and effective canvas occupancy (typically 35-60% of a 16x16 canvas).
- Bold, connected color blocks and intentional clusters of 2-4 pixels; avoid random stray pixels, noise, and generic emoji-like forms.
- Selective shading and highlights with a consistent light direction; avoid outlining every shape.
- Expressive faces/personality where the subject allows (eyes with glints, winks, small mouths, cheeks).
- Purposeful asymmetry and negative space; avoid mechanical mirror symmetry.
- Animation-safe margins and no silent clipping: every pose keeps a 1px transparent border on all sides.
- Details must remain readable at actual 16x16 size; remove anything that turns to noise at 1x.
- **Subject recognition (M15):** every icon must pass first-glance recognition without the song title, silhouette recognition as one connected subject, key-feature readability, one coherent composition, consistency across all four frames, and native-16x16 readability. The creative brief records `first_glance_read` and `omit_at_16x16`; refine ambiguous icons by changing silhouette/pose/composition rather than adding noise, and leave strong icons unchanged.

Use a structured pixel-grid representation with an explicit RGBA palette as the canonical artwork format (schema 1.2; legacy 1.0/1.1 assets stay valid). Do not replace the format without a concrete benefit; the M14 authoring layer builds the existing format directly.

Support authored multi-frame poses where actual changes to shape or pose improve the result, with per-frame durations. **Four individually authored poses are the M14 default** (stable anchored base + deliberate expression/part changes). Keep animation metadata separate from artwork data. Generic whole-sprite translation/scaling/quadrant shuffling is not the default animation.

## Song context

Never invent soundtrack, franchise, artist, or cultural associations.

Distinguish verified facts from creative interpretations.

Use available metadata and cached research efficiently.

Recommend both a visual subject and a clear action the subject can perform at 16x16.

Do not download or retain full copyrighted lyrics. Use short contextual concepts rather than reproducing lyrics.

External services must be optional and have graceful failure handling. The application and its tests must work offline.

## Asset management

Approved assets must be saved and reusable.

Never silently overwrite an approved sprite. Replacement requires explicit permission (`--replace` / `replace=True`).

Preserve:
- Song title and artist.
- Selected visual subject.
- Authoring strategy.
- Source rationale.
- Sprite contract version.
- Artwork and palette (and authored frames when present).
- Animation configuration and per-frame timing.
- Relevant provenance and notes.

Keep temporary output and previews separate from permanent assets. Only `sprite.json` belongs in `assets/sprites/<asset-id>/`.

The approved library is local-only: `assets/sprites/` is gitignored and is not committed, so a fresh clone starts with an empty library. Never delete or rewrite a user's local approved library to "clean" the repository.

## Animation and rendering

Use Pillow.

Animation should give each subject personality and communicate what it is doing:
- Use authored multi-frame poses as the default when the action changes shape or pose (blinking/glancing owl, flickering candle flame with a still body, butterfly wing flap, winking sun, tipping a hat, snapping a glove, pop-open props).
- Use procedural motion (`bob`, `sway`, `pulse`, `sparkle`) only for natural secondary movement such as floating or twinkling.
- Do not apply the same generic bobbing or pulsing to every subject as a substitute for meaningful animation.
- Do not use whole-sprite translation or scaling as the default for newly authored artwork; the M12 whole-sprite synthesis in external-raster ingestion is experimental/legacy only.
- Keep an anchor stable while the moving part acts.
- Use natural timing: resting holds (hundreds of ms) plus quick action beats (tens to ~150 ms) through `frame_durations_ms`, rather than padding frame count.
- Every frame should contribute; adjacent frames including the loop seam must differ visibly. Use non-adjacent duplicate poses only when they are genuine closing/opening beats.
- 3-6 well-chosen poses usually beat a long uniform loop.

Technical requirements:
- Procedural animation.
- Authored multi-frame animation.
- Seamless looping.
- Transparent GIF output.
- Enlarged nearest-neighbor previews and all-frame contact sheets at the same scale.
- Deterministic output, verified by reopening saved GIFs (dimensions, frame count, per-frame durations, infinite looping, transparency index, disposal, actual RGBA frames).
- Legacy 1.0 assets render through the same pipeline.

## Quality standards

Technical validity alone is not sufficient.

Prioritize:
1. Song-specific recognizability and first-glance subject recognition without the song title (M15 standard in `docs/NATIVE_AUTHORING.md` / `docs/VISUAL_GUIDE.md`).
2. Strong silhouette and visual clarity at native 16x16.
3. Intentional composition and pixel placement.
4. Effective canvas occupancy and negative space.
5. Deliberate palette, contrast, shading, and highlights.
6. Expressive character and subject-specific action.
7. Animation timing and seamless loop quality.
8. Technical correctness.

Inspect artwork at actual 16x16 size first, then at enlarged preview and all-frame contact-sheet size. A technically valid but visually weak or generically animated sprite is not complete.

## Development practices

- Use Python and Pillow.
- Use pytest.
- Keep dependencies minimal.
- Use type hints.
- Provide clear errors.
- Maintain offline fixtures.
- Test both authoring strategies.
- Avoid unnecessary configuration.
- Preserve backward compatibility where practical (schema 1.0 assets remain readable).
- Do not commit generated GIFs, previews, caches, temporary output, or the local `assets/sprites/` library.

## Agent workflow

Read the relevant skill before performing specialized work.

Skills:
- song-context-resolver
- pixel-art-authoring (native-grid-first M14 authoring workflow)
- pixel-motion-renderer

Follow the repository architecture and existing implementation conventions. See `docs/NATIVE_AUTHORING.md` for the M14 native-grid-first workflow, creative brief, and `pixel_toolkit` reference; `docs/VISUAL_GUIDE.md` for the practical visual standard; and `docs/SPRITE_CONTRACT.md` for the asset and animation contract.

Do not stop for routine decisions.

Do not claim visual quality has been verified without inspecting generated previews. Report actual test results and known limitations.
