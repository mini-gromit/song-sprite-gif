---
name: song-context-resolver
description: Resolve song identity and useful visual context for pixel-art sprite creation without inventing cultural or soundtrack associations.
---

# Song Context Resolver

## Purpose

Identify useful, reliable visual context for a song using its title and optional artist.

The output should help select a recognizable sprite subject, not produce a lengthy song analysis.

## Research priorities

Use information in this order:

1. Verified soundtrack, movie, television, or franchise associations.
2. Official music videos and recognizable artist imagery.
3. Established cultural associations.
4. Concrete objects or subjects suggested by the song.
5. Simple musical or genre-related fallback concepts.

## Efficiency

- Start with the supplied title and artist.
- Use available cached metadata.
- Avoid repeated searches for already verified facts.
- Do not perform broad research when a simple visual concept is sufficient.
- Limit the final context to useful creative information.

## Evidence

Clearly distinguish:
- Verified associations.
- Reasonable creative interpretations.
- Uncertain or unsupported associations.

Never invent soundtrack placements or franchise connections.

Do not reproduce full copyrighted lyrics.

## Output

Return a concise context package:

- Song title.
- Artist.
- Relevant verified associations.
- Candidate visual concepts.
- Recommended visual direction.
- Reason for the recommendation.
- Confidence.
- Sources or provenance where available.

The goal is to give the pixel-art author enough information to make one good creative decision.
