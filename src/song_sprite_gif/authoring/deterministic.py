"""Deterministic authoring via the planner and curated procedural templates."""

from __future__ import annotations

from ..models import (
    STRATEGY_DETERMINISTIC,
    SCHEMA_VERSION,
    ProvenanceEntry,
    SongInfo,
    SpriteAsset,
)
from ..planner import plan_deterministic
from ..templates import build_template
from .base import AuthoringRequest, AuthoringStrategy


class DeterministicAuthoring(AuthoringStrategy):
    """Build sprite assets from curated templates without AI or randomness."""

    name = STRATEGY_DETERMINISTIC

    def author(self, request: AuthoringRequest) -> SpriteAsset:
        context = request.context
        plan = plan_deterministic(context)
        artwork = build_template(plan.template_id)

        provenance = list(context.to_provenance())
        provenance.append(
            ProvenanceEntry(
                type="interpretation",
                note=f"Deterministic template '{plan.template_id}': {plan.rationale}",
            )
        )

        return SpriteAsset(
            schema_version=SCHEMA_VERSION,
            song=SongInfo(title=context.title, artist=context.artist),
            authoring_strategy=STRATEGY_DETERMINISTIC,
            visual_subject=artwork.visual_subject,
            source_rationale=f"{artwork.rationale_note} {plan.rationale}",
            confidence=plan.confidence,
            width=artwork.width,
            height=artwork.height,
            palette=dict(artwork.palette),
            grid=artwork.grid,
            animation=plan.animation,
            frames=artwork.frames,
            provenance=tuple(provenance),
            notes=(
                f"{artwork.notes} Selection: {plan.rationale} "
                f"Context: {context.rationale}"
            ),
        )
