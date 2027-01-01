---
name: song-context-resolver
description: Resolve song identity and useful visual context for 16x16 pixel-art sprite creation without inventing cultural or soundtrack associations.
---

# Song Context Resolver

> M8 update: the deterministic planner (`planner.py`) uses this context plus recent artwork profiles to select one of 31 curated motifs with authored animation; offline `recommended_direction` and `candidate_concepts` are scored alongside title phrases/keywords. AI interpretation uses `song_interpretation.v2` / `sprite_concept.v2` (v1 concepts are upgraded deterministically).

## Purpose

Identify useful, reliable visual context for a song using its title and optional artist.

The output should help select one recognizable sprite subject **and a clear action it can perform at 16x16**, not produce a lengthy song analysis.

## Research priorities

Use information in this order:

1. Verified soundtrack, movie, television, or franchise associations.
2. Official music videos and recognizable artist imagery.
3. Established cultural associations.
4. Concrete, distinctive objects or characters suggested by the song.
5. Simple musical or genre-related fallback concepts (for example a sparkling eighth note).

## Efficiency

- Start with the supplied title and artist.
- Use the offline catalog and available cached metadata first.
- Avoid repeated searches for already verified facts.
- Do not perform broad research when a simple visual concept is sufficient.
- Limit the final context to useful creative information and one recommended direction.

## Evidence

Clearly distinguish:
- Verified associations.
- Reasonable creative interpretations.
- Uncertain or unsupported associations.

Never invent soundtrack placements or franchise connections. Do not reproduce full copyrighted lyrics. External research is optional; the pipeline must remain usable offline, and missing or invalid cached metadata fails gracefully with a clear error.

## Output

Return a concise context package:

- Song title.
- Artist.
- Relevant verified associations.
- Candidate visual concepts.
- Recommended visual direction, including the **action** the subject should perform (for example: an owl glances sideways and blinks; a candle flame sways and flares while the candle stays still; a butterfly opens and folds its wings).
- Reason for the recommendation.
- Confidence.
- Sources or provenance where available.

## Choosing a subject and action

- Prefer one strong, song-specific subject over a collection of symbols.
- Prefer subjects that can express a readable action at 16x16. A face that blinks, a flame that flickers, or wings that flap beat a static prop with generic bobbing.
- Avoid recommending an action that cannot fit in 16x16 with a 1px transparent border.
- Keep verified facts separate from the creative choice of subject and animation.
