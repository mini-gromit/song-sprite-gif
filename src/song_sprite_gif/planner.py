"""Planner: deterministic selection of a visual direction and animation.

For AI-assisted authoring, the plan is the recommended direction in the song
context. For deterministic authoring, this module maps title keywords to
curated templates and their animation configuration.
"""

from __future__ import annotations

from dataclasses import dataclass

from .context import SongContext
from .models import AnimationConfig, normalize_text
from .templates import animation_for

FALLBACK_TEMPLATE_ID = "note"

# Order matters: the first matching rule wins.
TEMPLATE_RULES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("tiger", ("tiger",)),
    ("star", ("star", "twinkle", "lullaby")),
    ("sun", ("sun", "sunrise", "sunshine")),
    ("fish", ("sea", "ocean", "fish", "underwater", "mermaid", "coral")),
)

_PLURAL_SUFFIXES = ("s", "es")


@dataclass(frozen=True)
class DeterministicPlan:
    template_id: str
    animation: AnimationConfig
    rationale: str
    confidence: str
    matched_keyword: str | None = None


def plan_deterministic(context: SongContext) -> DeterministicPlan:
    """Choose a curated template using literal title keywords only."""
    tokens = normalize_text(context.title).split()
    for template_id, keywords in TEMPLATE_RULES:
        matched = _first_matching_token(tokens, keywords)
        if matched is not None:
            return DeterministicPlan(
                template_id=template_id,
                animation=animation_for(template_id),
                rationale=(
                    f"Title keyword '{matched}' selected the curated '{template_id}' template "
                    f"and its '{animation_for(template_id).type}' animation."
                ),
                confidence="high",
                matched_keyword=matched,
            )
    return DeterministicPlan(
        template_id=FALLBACK_TEMPLATE_ID,
        animation=animation_for(FALLBACK_TEMPLATE_ID),
        rationale=(
            "No title keyword matched a curated template; the generic sparkling-notes fallback "
            "was selected instead of inventing song associations."
        ),
        confidence="medium",
        matched_keyword=None,
    )


def _first_matching_token(tokens: list[str], keywords: tuple[str, ...]) -> str | None:
    for token in tokens:
        for keyword in keywords:
            if token == keyword or token in tuple(keyword + suffix for suffix in _PLURAL_SUFFIXES):
                return token
    return None
