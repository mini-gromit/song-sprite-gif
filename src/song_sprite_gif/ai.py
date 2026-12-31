"""High-level optional AI tasks: interpretation and image generation.

These functions combine a provider (see :mod:`song_sprite_gif.providers`) with
versioned prompts/schemas (see :mod:`song_sprite_gif.prompts`). They never
import or depend on providers unless a caller passes one in, and they do not
write to the artwork library: results are candidates for human review.
"""

from __future__ import annotations

from typing import Any, Mapping

from .ingest import IngestError, ingest_image_bytes
from .models import SpriteAsset
from .prompts import (
    CONCEPT_SCHEMA_VERSION,
    IMAGE_PROMPT_ID,
    IMAGE_PROMPT_VERSION,
    PROMPT_ID,
    PROMPT_VERSION,
    SYSTEM_PROMPT,
    build_image_prompt,
    build_interpretation_prompt,
    extract_json_object,
    validate_concept,
)
from .providers import ImageResult, ProviderError, TextResult


def interpret_song(
    provider: Any,
    title: str,
    artist: str | None = None,
    facts: Mapping[str, Any] | None = None,
    *,
    temperature: float = 0.2,
) -> dict[str, Any]:
    """Ask a text provider for one compact, validated visual concept."""
    if not (title or "").strip():
        raise ProviderError("A song title is required.", code="AI_CONFIG_INVALID")
    prompt = build_interpretation_prompt(title.strip(), (artist or "").strip() or None, facts)
    result: TextResult = provider.complete(
        system=SYSTEM_PROMPT, prompt=prompt, temperature=temperature, max_output_tokens=400
    )
    try:
        concept = validate_concept(extract_json_object(result.text))
    except ValueError as exc:
        raise ProviderError(
            f"The provider returned an unusable concept: {exc}",
            code="AI_INVALID_OUTPUT",
            retryable=True,
            detail={"reply_preview": (result.text or "")[:400]},
        ) from exc
    return {
        "concept": concept,
        "text": result.text,
        "model": result.model,
        "input_tokens": result.input_tokens,
        "output_tokens": result.output_tokens,
        "prompt_id": PROMPT_ID,
        "prompt_version": PROMPT_VERSION,
        "schema_version": CONCEPT_SCHEMA_VERSION,
    }


def generate_candidate_sprite(
    provider: Any,
    concept: Mapping[str, Any],
    title: str,
    artist: str | None = None,
    *,
    size: str = "1024x1024",
    max_colors: int = 12,
) -> tuple[SpriteAsset, ImageResult, dict[str, Any]]:
    """Generate one image candidate and convert it to a native 16x16 sprite.

    Returns ``(sprite_asset, image_result, metadata)``. The sprite is a
    candidate only; callers must validate, preview, and get explicit approval.
    Raises :class:`ProviderError` for provider failures and ``IngestError``
    when the generated image cannot be converted into a valid sprite.
    """
    try:
        validated = validate_concept(concept)
    except ValueError as exc:
        raise ProviderError(f"The concept is not valid: {exc}", code="AI_CONFIG_INVALID") from exc
    prompt = build_image_prompt(validated, max_colors=max_colors)
    image_result: ImageResult = provider.generate(prompt=prompt, size=size)
    try:
        asset = ingest_image_bytes(
            image_result.image_bytes,
            title,
            artist,
            strategy="ai_assisted",
            notes="AI-assisted candidate: generated image converted to a 16x16 pixel grid; review before approving.",
        )
    except IngestError as exc:
        raise ProviderError(
            f"The generated image could not be converted into a valid sprite: {exc}",
            code="AI_INVALID_OUTPUT",
            retryable=True,
        ) from exc
    metadata = {
        "prompt_id": IMAGE_PROMPT_ID,
        "prompt_version": IMAGE_PROMPT_VERSION,
        "prompt": prompt,
        "model": image_result.model,
        "media_type": image_result.media_type,
        "image_bytes": len(image_result.image_bytes),
        "revised_prompt": image_result.revised_prompt,
        "concept": validated,
    }
    return asset, image_result, metadata
