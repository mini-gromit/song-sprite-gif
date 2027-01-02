"""Programmatic native-grid authoring workflow (M18 runtime execution path).

This module exposes the existing offline native 16x16 authoring pipeline as one
callable function: resolve song context, select a curated native motif with the
deterministic planner, build a structured :class:`CreativeBrief`, author the
schema 1.2 sprite with individually authored poses, validate it, assess quality,
and render a verified transparent GIF.

It is a thin orchestration layer over existing modules. No raster image is
generated, downsampled, quantized or converted, and no AI provider or network
call is used. Bespoke M14/M15 coding-agent authoring scripts remain separate
(they are authored outside Python at runtime); this module is the deterministic
native-grid path that can run as a standalone worker.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

from .animation import generate_frames
from .authoring.base import AuthoringRequest
from .authoring.deterministic import DeterministicAuthoring
from .context import SongContext, SongContextResolver
from .creative_brief import CreativeBrief, PoseSpec
from .errors import ContextError, ValidationError
from .models import (
    DEFAULT_MAX_OPAQUE_COLORS,
    DesignMetadata,
    SpriteAsset,
)
from .motifs import build_motif
from .motifs.base import MotifArtwork
from .planner import DeterministicPlan, plan_deterministic
from .quality import QualityReport, assess_quality
from .renderer import RenderResult, render_asset_to_directory
from .validation import ValidationResult, validate_asset

DEFAULT_RUNTIME_MAX_POSES = 4

# Legacy curated templates (star, note) are procedural sparkle templates and
# carry no authored frames, so they cannot satisfy the four-authored-pose
# runtime contract. Runtime native authoring redirects them to the closest
# authored motif instead of failing; classic DeterministicAuthoring keeps its
# existing legacy-template behavior.
LEGACY_AUTHORING_FALLBACKS = {
    "star": "shooting_star",
    "note": "boombox",
}
_AUTHORED_FALLBACK_IDS = ("boombox", "disco_ball", "shooting_star", "rainbow")


def _ensure_authored_plan(context: SongContext, plan: DeterministicPlan) -> DeterministicPlan:
    """Redirect a legacy plan with no authored frames to an authored motif."""
    artwork = build_motif(plan.motif_id)
    if artwork.frames:
        return plan
    fallback_id = LEGACY_AUTHORING_FALLBACKS.get(plan.motif_id)
    if fallback_id is None or not build_motif(fallback_id).frames:
        fallback_id = next(
            motif_id
            for motif_id in _AUTHORED_FALLBACK_IDS
            if build_motif(motif_id).frames
        )
    fallback = build_motif(fallback_id)
    rationale = (
        f"Legacy '{plan.motif_id}' template has no authored frames; using the authored "
        f"'{fallback_id}' motif for the four-authored-pose runtime contract. {plan.rationale}"
    ).strip()
    candidate = DeterministicPlan(
        template_id=fallback_id,
        animation=fallback.animation,
        rationale=rationale,
        confidence=plan.confidence,
        matched_keyword=plan.matched_keyword,
        matched_phrase=plan.matched_phrase,
        diversity_penalty=plan.diversity_penalty,
        alternatives=tuple(dict.fromkeys((plan.motif_id, *plan.alternatives)))[:3],
        score=plan.score,
    )
    from .concepts import build_concept_from_motif

    return replace(candidate, concept=build_concept_from_motif(fallback, context, candidate))


@dataclass(frozen=True)
class NativeAuthoringResult:
    """Everything produced by one programmatic native-grid authoring run."""

    context: SongContext
    plan: DeterministicPlan
    artwork: MotifArtwork
    brief: CreativeBrief
    asset: SpriteAsset
    validation: ValidationResult
    quality: QualityReport
    runtime_max_poses: int | None = None
    source_pose_count: int = 0

    @property
    def motif_id(self) -> str:
        return self.plan.motif_id


def _limit_poses(asset: SpriteAsset, max_poses: int) -> SpriteAsset:
    """Keep at most ``max_poses`` authored frames without inventing new ones."""
    if len(asset.frames) <= max_poses:
        return asset
    frames = asset.frames[:max_poses]
    durations = asset.animation.effective_durations()[:max_poses]
    sequence = " -> ".join(frame.name for frame in frames) + " -> loop"
    design: DesignMetadata | None = asset.design
    if design is not None:
        design = replace(design, frame_sequence=sequence)
    notes = (
        f"{asset.notes or ''} Runtime authoring selected the first {len(frames)} of "
        f"{len(asset.frames)} authored poses."
    ).strip()
    return replace(
        asset,
        grid=frames[0].grid,
        frames=frames,
        animation=replace(
            asset.animation,
            frame_count=len(frames),
            frame_duration_ms=min(durations),
            frame_durations_ms=tuple(durations),
        ),
        design=design,
        notes=notes,
    )


def build_native_brief(
    context: SongContext,
    plan: DeterministicPlan,
    artwork: MotifArtwork,
    asset: SpriteAsset,
) -> CreativeBrief:
    """Derive a validated :class:`CreativeBrief` from existing authoring data.

    The brief is project-native provenance for the selected motif and authored
    poses. Fields come from the offline song context, planner rationale, motif
    metadata and the actual authored asset; nothing song-specific is injected.
    """
    design = asset.design
    pose_descriptions = tuple(
        PoseSpec(
            name=frame.name,
            description=(
                f"Authored pose '{frame.name}' of the curated '{plan.motif_id}' motif"
                + (
                    f" ({design.primary_motion})"
                    if design is not None and design.primary_motion
                    else ""
                )
                + "."
            ),
            duration_ms=duration,
        )
        for frame, duration in zip(asset.frames, asset.animation.effective_durations())
    )
    palette_entries = tuple(
        f"{key} #{rgba[0]:02X}{rgba[1]:02X}{rgba[2]:02X}"
        for key, rgba in asset.palette.items()
    )
    features: list[str] = [artwork.visual_subject]
    if design is not None:
        features.append(f"primary motion: {design.primary_motion}")
        if design.secondary_motion:
            features.append(f"secondary motion: {design.secondary_motion}")
    if artwork.composition:
        features.append(artwork.composition)
    must_keep = [
        artwork.visual_subject,
        "1 px transparent border in every authored pose",
        f"{len(asset.frames)} individually authored poses: "
        + ", ".join(frame.name for frame in asset.frames),
        "shared opaque palette across every frame",
    ]
    rationale = " ".join(part.strip() for part in (artwork.rationale_note, plan.rationale) if part).strip()
    if not rationale:
        rationale = artwork.visual_subject
    return CreativeBrief(
        title=asset.song.title,
        artist=asset.song.artist,
        visual_subject=artwork.visual_subject,
        why_it_represents_song=rationale,
        main_silhouette=artwork.composition
        or f"{artwork.visual_subject}, centred with a 1 px transparent border.",
        distinctive_features=tuple(features),
        expression_personality=(
            f"Expressive {design.subject_category if design is not None else 'song'} icon "
            f"whose action is: {artwork.action}"
        ),
        action_movement=artwork.action,
        primary_palette=palette_entries,
        secondary_accent_colors=(
            artwork.palette_description or "high-contrast accent pixels from the shared palette",
        ),
        poses=pose_descriptions,
        must_keep_details=tuple(must_keep),
        cultural_context=tuple(entry.note for entry in context.verified_associations),
        alternatives_considered=tuple(context.candidate_concepts[:3]),
        notes=(
            f"Programmatic native-grid authoring via curated motif '{plan.motif_id}' "
            f"({plan.confidence} confidence). {plan.rationale}"
        ),
        first_glance_read=artwork.visual_subject,
        omit_at_16x16=(
            "fine texture or tiny detail that would turn to noise at native 16x16",
            "extra scenery or props that are not part of the selected motif",
        ),
    )


def author_native_sprite(
    title: str,
    artist: str | None = None,
    *,
    metadata_path: str | Path | None = None,
    max_opaque_colors: int = DEFAULT_MAX_OPAQUE_COLORS,
    max_poses: int | None = DEFAULT_RUNTIME_MAX_POSES,
) -> NativeAuthoringResult:
    """Run the complete offline native-grid authoring pipeline for one song."""
    if not isinstance(title, str) or not title.strip():
        raise ContextError("Song title must not be empty.")
    if max_poses is not None:
        if isinstance(max_poses, bool) or not isinstance(max_poses, int):
            raise ValueError("max_poses must be an integer or None")
        if max_poses < 2:
            raise ValueError("max_poses must be at least 2 authored poses")

    context = SongContextResolver().resolve(title, artist, metadata_path)
    plan = _ensure_authored_plan(context, plan_deterministic(context))
    artwork = build_motif(plan.motif_id)
    source_pose_count = len(artwork.frames)
    asset = DeterministicAuthoring().author_from_plan(context, plan)
    if max_poses is not None:
        asset = _limit_poses(asset, max_poses)
    validation = validate_asset(asset, max_opaque_colors=max_opaque_colors)
    if not validation.is_valid:
        raise ValidationError(validation.issues)
    brief = build_native_brief(context, plan, artwork, asset)
    quality = assess_quality(asset)
    return NativeAuthoringResult(
        context=context,
        plan=plan,
        artwork=artwork,
        brief=brief,
        asset=asset,
        validation=validation,
        quality=quality,
        runtime_max_poses=max_poses,
        source_pose_count=source_pose_count,
    )


def render_native_authoring(
    result: NativeAuthoringResult,
    out_dir: str | Path,
    *,
    asset_id: str | None = None,
    scale: int = 8,
) -> RenderResult:
    """Render the authored asset with the existing deterministic renderer."""
    resolved_id = asset_id or result.asset.song.slug
    return render_asset_to_directory(
        result.asset, Path(out_dir), asset_id=resolved_id, scale=scale, reused=False
    )


def authoring_summary(result: NativeAuthoringResult) -> dict[str, Any]:
    """Compact JSON-safe summary of one authoring result (no file contents)."""
    asset = result.asset
    frames = generate_frames(asset)
    return {
        "authoring_strategy": asset.authoring_strategy,
        "motif_id": result.motif_id,
        "confidence": asset.confidence,
        "visual_subject": asset.visual_subject,
        "design": asset.design.to_dict() if asset.design is not None else None,
        "pose_names": [frame.name for frame in asset.frames],
        "pose_durations_ms": [frame.duration_ms for frame in frames],
        "source_pose_count": result.source_pose_count,
        "runtime_max_poses": result.runtime_max_poses,
        "validation_valid": result.validation.is_valid,
        "validation_issues": [
            {"code": issue.code, "message": issue.message, "location": issue.location}
            for issue in result.validation.issues
        ],
        "quality": result.quality.to_dict(),
    }


__all__ = [
    "DEFAULT_RUNTIME_MAX_POSES",
    "NativeAuthoringResult",
    "author_native_sprite",
    "authoring_summary",
    "build_native_brief",
    "render_native_authoring",
]
