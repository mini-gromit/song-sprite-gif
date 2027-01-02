"""High-level optional AI tasks: interpretation and image generation.

These functions combine a provider (see :mod:`song_sprite_gif.providers`) with
versioned prompts/schemas (see :mod:`song_sprite_gif.prompts`). They never
import or depend on providers unless a caller passes one in, and they do not
write to the artwork library: results are candidates for human review.
"""

from __future__ import annotations

import hashlib
import io
from typing import Any, Callable, Mapping

from PIL import Image

from .ingest import (
    IngestError,
    ingest_image_bytes,
    ingest_pose_sheet_bytes,
    ingest_single_subject_bytes,
)
from .models import SpriteAsset
from .prompts import (
    CONCEPT_SCHEMA_VERSION,
    IMAGE_PROMPT_ID,
    IMAGE_PROMPT_VERSION,
    POSE_SHEET_PROMPT_ID,
    POSE_SHEET_PROMPT_VERSION,
    PROMPT_ID,
    PROMPT_VERSION,
    SINGLE_SUBJECT_PROMPT_ID,
    SINGLE_SUBJECT_PROMPT_VERSION,
    SYSTEM_PROMPT,
    build_image_prompt,
    build_interpretation_prompt,
    build_pose_sheet_prompt,
    build_single_subject_prompt,
    extract_json_object,
    validate_concept,
)
from .providers import ImageResult, ProviderError, TextResult

ANIMATION_MODES = ("concept", "pose_sheet", "static", "single_subject")


def interpret_song(
    provider: Any,
    title: str,
    artist: str | None = None,
    facts: Mapping[str, Any] | None = None,
    *,
    temperature: float = 0.3,
) -> dict[str, Any]:
    """Ask a text provider for one compact, validated visual concept (schema v2)."""
    if not (title or "").strip():
        raise ProviderError("A song title is required.", code="AI_CONFIG_INVALID")
    prompt = build_interpretation_prompt(title.strip(), (artist or "").strip() or None, facts)
    result: TextResult = provider.complete(
        system=SYSTEM_PROMPT, prompt=prompt, temperature=temperature, max_output_tokens=520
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
    animation_mode: str = "concept",
    frames: int = 4,
    progress: Callable[[str], None] | None = None,
    image_sink: Callable[[bytes, str], None] | None = None,
) -> tuple[SpriteAsset, ImageResult, dict[str, Any]]:
    """Generate one image candidate and convert it to a native 16x16 sprite.

    ``animation_mode``:
      - ``"concept"`` (default): one image prompt, then a deterministic concept-driven
        animation is authored from the single pose.
      - ``"pose_sheet"``: one image prompt for a 2x2 (or strip) pose sheet; each cell
        becomes an authored frame with a shared palette.
      - ``"static"``: one image converted to a single static frame (legacy behaviour).
      - ``"single_subject"`` (M12): single-subject artwork prompt, deterministic
        subject-isolated pixel-art conversion and song-aware authored animation.

    Returns ``(sprite_asset, image_result, metadata)``. The sprite is a
    candidate only; callers must validate, preview, and get explicit approval.
    """
    if animation_mode not in ANIMATION_MODES:
        raise ProviderError(
            f"Unknown animation_mode '{animation_mode}'. Use one of: {', '.join(ANIMATION_MODES)}.",
            code="AI_CONFIG_INVALID",
        )
    if not isinstance(frames, int) or isinstance(frames, bool) or not 2 <= frames <= 8:
        raise ProviderError("frames must be an integer between 2 and 8.", code="AI_CONFIG_INVALID")
    try:
        validated = validate_concept(concept)
    except ValueError as exc:
        raise ProviderError(f"The concept is not valid: {exc}", code="AI_CONFIG_INVALID") from exc
    if animation_mode == "pose_sheet":
        prompt = build_pose_sheet_prompt(validated, frames=frames, max_colors=max_colors)
        prompt_id = POSE_SHEET_PROMPT_ID
        prompt_version = POSE_SHEET_PROMPT_VERSION
    elif animation_mode == "single_subject":
        prompt = build_single_subject_prompt(validated, max_colors=max_colors)
        prompt_id = SINGLE_SUBJECT_PROMPT_ID
        prompt_version = SINGLE_SUBJECT_PROMPT_VERSION
    else:
        prompt = build_image_prompt(validated, max_colors=max_colors)
        prompt_id = IMAGE_PROMPT_ID
        prompt_version = IMAGE_PROMPT_VERSION
    image_result: ImageResult = provider.generate(prompt=prompt, size=size)
    source_image: dict[str, Any] = {
        "sha256": hashlib.sha256(image_result.image_bytes).hexdigest(),
        "bytes": len(image_result.image_bytes),
        "media_type": image_result.media_type,
    }
    try:
        with Image.open(io.BytesIO(image_result.image_bytes)) as source:
            source_image["width"], source_image["height"] = source.size
    except Exception:  # pragma: no cover - ingestion reports the decode error
        pass
    if image_sink is not None:
        image_sink(image_result.image_bytes, image_result.media_type)
    if progress is not None:
        progress("converting")
    notes = (
        f"AI-assisted candidate ({animation_mode}): generated image converted to a 16x16 "
        "pixel grid; review before approving."
    )
    processing_meta: dict[str, Any] = {}
    try:
        if animation_mode == "pose_sheet":
            asset = ingest_pose_sheet_bytes(
                image_result.image_bytes,
                title,
                artist,
                frames=frames,
                layout="grid" if frames == 4 else "strip",
                strategy="ai_assisted",
                notes=notes,
                concept=validated,
                max_colors=max_colors,
            )
        elif animation_mode == "single_subject":
            asset = ingest_single_subject_bytes(
                image_result.image_bytes,
                title,
                artist,
                strategy="ai_assisted",
                notes=notes,
                concept=validated,
                animate=True,
                max_colors=max_colors,
                metadata_out=processing_meta,
            )
        else:
            asset = ingest_image_bytes(
                image_result.image_bytes,
                title,
                artist,
                strategy="ai_assisted",
                notes=notes,
                concept=validated,
                animate=animation_mode == "concept",
                max_colors=max_colors,
            )
    except IngestError as exc:
        raise ProviderError(
            f"The generated image could not be converted into a valid sprite: {exc}",
            code="AI_INVALID_OUTPUT",
            retryable=True,
            detail={
                "conversion_error": str(exc),
                "prompt": prompt,
                "prompt_id": prompt_id,
                "prompt_version": prompt_version,
                "animation_mode": animation_mode,
                "model": image_result.model,
                "source_image": source_image,
                "provider_metadata": dict(image_result.metadata or {}),
            },
        ) from exc
    metadata = {
        "prompt_id": prompt_id,
        "prompt_version": prompt_version,
        "prompt": prompt,
        "model": image_result.model,
        "media_type": image_result.media_type,
        "image_bytes": len(image_result.image_bytes),
        "source_image": source_image,
        "revised_prompt": image_result.revised_prompt,
        "animation_mode": animation_mode,
        "frames": asset.animation.frame_count,
        "animation": asset.animation.to_dict(),
        "design": asset.design.to_dict() if asset.design is not None else None,
        "concept": validated,
    }
    if processing_meta:
        metadata["source_composition"] = processing_meta.get("source_composition")
        metadata["processing"] = processing_meta.get("processing")
        metadata["processing_pipeline"] = processing_meta.get("pipeline")
        metadata["animation_pattern"] = processing_meta.get("animation_pattern")
    return asset, image_result, metadata
