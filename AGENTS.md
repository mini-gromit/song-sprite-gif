# Song Sprite GIF

## Project purpose

Build a reusable Python CLI that converts song titles and optional artists into distinctive, transparent, animated pixel-art GIFs.

The project prioritizes recognizable song-specific artwork, attractive pixel compositions, and expressive animation.

Primary authoring strategy: AI-assisted.

Secondary authoring strategy: fully deterministic.

Both strategies must produce compatible assets and use the same validation, animation, and rendering infrastructure.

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
- Select one strong visual subject.
- Create pixel artwork.
- Consider animation when composing the artwork.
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

## Artwork requirements

- Default canvas: 32x32 pixels.
- Support configurable dimensions, including 16x16.
- Transparent RGBA background.
- Crisp pixel-art edges.
- Nearest-neighbor scaling only.
- No antialiasing or blurred pixels.
- Configurable opaque color limits.
- Target approximately 5-12 opaque colors.
- Strong silhouettes and effective canvas occupancy.
- Animation-safe margins.
- No silent clipping.

Use a structured pixel-grid representation as the initial canonical artwork format.

Support authored animation frames where actual pose changes materially improve the result.

## Song context

Never invent soundtrack, franchise, artist, or cultural associations.

Distinguish verified facts from creative interpretations.

Use available metadata and cached research efficiently.

Do not download or retain full copyrighted lyrics. Use short contextual concepts rather than reproducing lyrics.

External services must be optional and have graceful failure handling.

## Asset management

Approved assets must be saved and reusable.

Never silently overwrite an approved sprite.

Preserve:
- Song title and artist.
- Selected visual subject.
- Authoring strategy.
- Source rationale.
- Sprite contract version.
- Artwork and palette.
- Animation configuration.
- Relevant provenance and notes.

Keep temporary output and previews separate from permanent assets.

## Animation and rendering

Use Pillow.

Support:
- Procedural animation.
- Authored multi-frame animation.
- Seamless looping.
- Transparent GIF output.
- Enlarged nearest-neighbor previews.

Verify actual saved GIF frames by reopening generated files.

Ensure correct transparency, palette indexing, disposal, frame duration, and infinite looping.

## Quality standards

Technical validity alone is not sufficient.

Prioritize:
1. Song-specific recognizability.
2. Visual clarity.
3. Strong composition.
4. Effective canvas occupancy.
5. Attractive pixel-art style.
6. Animation quality.
7. Technical correctness.

Inspect artwork at native size and enlarged preview size.

## Development practices

- Use Python and Pillow.
- Use pytest.
- Keep dependencies minimal.
- Use type hints.
- Provide clear errors.
- Maintain offline fixtures.
- Test both authoring strategies.
- Avoid unnecessary configuration.
- Do not commit generated GIFs, previews, caches, or temporary output.

## Agent workflow

Read the relevant skill before performing specialized work.

Skills:
- song-context-resolver
- pixel-art-authoring
- pixel-motion-renderer

Follow the repository architecture and existing implementation conventions.

Do not stop for routine decisions.

Do not claim visual quality has been verified without inspecting generated previews.

Report actual test results and known limitations.
