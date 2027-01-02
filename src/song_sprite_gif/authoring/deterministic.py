"""Deterministic authoring via the planner and curated native motifs."""

from __future__ import annotations

from ..context import SongContext
from ..models import (
    SCHEMA_VERSION,
    STRATEGY_DETERMINISTIC,
    ProvenanceEntry,
    SongInfo,
    SpriteAsset,
)
from ..motifs import build_motif
from ..planner import DeterministicPlan, plan_deterministic
from .base import AuthoringRequest, AuthoringStrategy


class DeterministicAuthoring(AuthoringStrategy):
    """Build sprite assets from curated motifs without AI or randomness."""

    name = STRATEGY_DETERMINISTIC

    def author(self, request: AuthoringRequest) -> SpriteAsset:
        context = request.context
        plan = plan_deterministic(context, request.recent)
        return self.author_from_plan(context, plan)

    def author_from_plan(self, context: SongContext, plan: DeterministicPlan) -> SpriteAsset:
        """Build the sprite asset for an explicit deterministic plan.

        Used by the planner path and by runtime native authoring when a
        legacy template without authored poses is redirected to an authored
        motif. It does not alter planning or pixels.
        """
        artwork = build_motif(plan.motif_id)

        provenance = list(context.to_provenance())
        provenance.append(
            ProvenanceEntry(
                type="interpretation",
                note=f"Deterministic motif '{plan.motif_id}': {plan.rationale}",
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
            design=artwork.design,
        )
