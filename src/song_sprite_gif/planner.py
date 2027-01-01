"""Planner: deterministic, diversity-aware selection of a visual motif and action.

Selection considers the song title first, then any curated visual direction and
creative interpretations from the offline context catalog, and finally the
animation profiles of recently generated artwork. When several motifs fit
reasonably well, the planner prefers the one whose subject category, animation
family, and primary motion have been used less recently. A strong title match
is never overridden by the diversity preference, and a song with no usable
clue picks a low-confidence neutral visual emblem rather than a fixed note.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Iterable, Sequence

from .concepts import build_concept_from_motif
from .context import SongContext
from .diversity import AnimationProfile
from .models import AnimationConfig, normalize_text
from .motifs import all_motifs, build_motif
from .motifs.base import MotifArtwork

FALLBACK_MOTIF_IDS = ("boombox", "disco_ball", "shooting_star", "rainbow")
# Backwards-compatible alias: the old fixed fallback is no longer selected.
FALLBACK_TEMPLATE_ID = "note"

# Diversity penalties applied only among candidates that already match a clue.
_PENALTY_SAME_PRIMARY = 20
_PENALTY_SAME_FAMILY = 10
_PENALTY_SAME_CATEGORY = 8
_PENALTY_SAME_SECONDARY = 4
_PENALTY_SAME_MOTIF_TITLE = 18

_PLURAL_SUFFIXES = ("s", "es")

# Generic musical words are useful title clues but must not make every prose
# description match the boombox or note motif.
_CONTEXT_IGNORED_KEYWORDS = frozenset(
    {"song", "songs", "music", "sound", "beat", "rhythm", "sing", "singing", "tune", "melody", "note", "notes"}
)


@dataclass(frozen=True)
class DeterministicPlan:
    template_id: str
    animation: AnimationConfig
    rationale: str
    confidence: str
    matched_keyword: str | None = None
    matched_phrase: str | None = None
    concept: dict[str, Any] | None = None
    diversity_penalty: int = 0
    alternatives: tuple[str, ...] = ()
    score: int = 0

    @property
    def motif_id(self) -> str:
        return self.template_id


def plan_deterministic(
    context: SongContext,
    recent: Sequence[AnimationProfile] | Iterable[AnimationProfile] = (),
) -> DeterministicPlan:
    """Choose a curated motif using title, curated context cues, and diversity."""
    recent_profiles = tuple(recent)
    title_norm = normalize_text(context.title)
    title_tokens = title_norm.split()
    direction_norm = normalize_text(context.recommended_direction or "") if context.catalog_match else ""
    concepts_text = ""
    if context.catalog_match:
        concepts_text = normalize_text(
            " ".join(
                list(context.candidate_concepts)
                + list(context.interpretations)
                + ([context.rationale] if context.rationale else [])
            )
        )

    scored: list[tuple[int, str, str | None, str | None, MotifArtwork]] = []
    for motif in all_motifs():
        score, keyword, phrase = _score_motif(
            motif, title_norm, title_tokens, direction_norm, concepts_text
        )
        if score > 0:
            scored.append((score, motif.motif_id, keyword, phrase, motif))

    if scored:
        # Highest raw score wins; diversity breaks close ties only.
        best_choice: tuple[int, int, str, str | None, str | None, MotifArtwork] | None = None
        alternatives: list[str] = []
        ranked: list[tuple[int, int, str, str | None, str | None, MotifArtwork]] = []
        for score, motif_id, keyword, phrase, motif in scored:
            penalty = _diversity_penalty(motif, recent_profiles)
            adjusted = score - penalty
            ranked.append((adjusted, score, motif_id, keyword, phrase, motif, penalty))  # type: ignore[arg-type]
        ranked.sort(key=lambda item: (-item[0], -item[1], item[2]))
        best = ranked[0]
        alternatives = tuple(item[2] for item in ranked[1:4])
        adjusted_score, raw_score, motif_id, keyword, phrase, motif, penalty = best
        artwork = build_motif(motif_id)
        confidence = _confidence_for_score(raw_score, keyword, phrase)
        rationale = _matched_rationale(artwork, keyword, phrase, penalty, alternatives)
        plan = DeterministicPlan(
            template_id=motif_id,
            animation=artwork.animation,
            rationale=rationale,
            confidence=confidence,
            matched_keyword=keyword,
            matched_phrase=phrase,
            diversity_penalty=penalty,
            alternatives=alternatives,
            score=raw_score,
        )
        return _with_concept(plan, artwork, context)

    # No clue matched: choose a neutral visual emblem, preferring one whose
    # profile has been used least recently.
    ranked_fallback: list[tuple[int, int, MotifArtwork]] = []
    for index, motif_id in enumerate(FALLBACK_MOTIF_IDS):
        motif = build_motif(motif_id)
        penalty = _diversity_penalty(motif, recent_profiles)
        ranked_fallback.append((penalty, index, motif))
    ranked_fallback.sort(key=lambda item: (item[0], item[1]))
    penalty, _index, chosen = ranked_fallback[0]
    alternatives = tuple(item[2].motif_id for item in ranked_fallback[1:3])
    confidence = "low" if not context.catalog_match else "medium"
    rationale = (
        "No title keyword or curated visual cue matched a specific motif; the neutral "
        f"'{chosen.motif_id}' musical emblem was selected for variety "
        f"(diversity penalty {penalty})."
    )
    plan = DeterministicPlan(
        template_id=chosen.motif_id,
        animation=chosen.animation,
        rationale=rationale,
        confidence=confidence,
        matched_keyword=None,
        matched_phrase=None,
        diversity_penalty=penalty,
        alternatives=alternatives,
        score=0,
    )
    return _with_concept(plan, chosen, context)


def _with_concept(plan: DeterministicPlan, artwork: MotifArtwork, context: SongContext) -> DeterministicPlan:
    from dataclasses import replace

    concept = build_concept_from_motif(artwork, context, plan)
    return replace(plan, concept=concept)


def _token_forms(token: str) -> set[str]:
    forms = {token, token + "s", token + "es"}
    if token.endswith("y") and len(token) > 1:
        forms.add(token[:-1] + "ies")
    if token.endswith("e"):
        forms.add(token + "s")
    return forms


def _keyword_match(keyword: str, tokens: Sequence[str]) -> bool:
    forms = _token_forms(keyword)
    return any(token in forms for token in tokens)


def _keyword_match_text(keyword: str, text_norm: str) -> bool:
    if not text_norm:
        return False
    forms = _token_forms(keyword)
    text_tokens = set(text_norm.split())
    return any(form in text_tokens for form in forms)


def _phrase_match(phrase: str, text_norm: str) -> bool:
    if not phrase or not text_norm:
        return False
    return f" {phrase} " in f" {text_norm} "


def _score_motif(
    motif: MotifArtwork,
    title_norm: str,
    title_tokens: Sequence[str],
    direction_norm: str,
    concepts_text: str,
) -> tuple[int, str | None, str | None]:
    score = 0
    matched_keyword: str | None = None
    matched_phrase: str | None = None

    for phrase in motif.phrases:
        phrase_norm = normalize_text(phrase)
        if _phrase_match(phrase_norm, title_norm):
            # Longer phrase matches are stronger and more specific.
            position = title_norm.find(phrase_norm)
            score += 110 + len(phrase_norm.split()) + max(0, 10 - position // 4)
            matched_phrase = phrase
            break
    title_keyword_hits: list[tuple[int, str]] = []
    for keyword in motif.keywords:
        keyword_norm = normalize_text(keyword)
        if " " in keyword_norm:
            continue
        if _keyword_match(keyword_norm, title_tokens):
            forms = _token_forms(keyword_norm)
            position = next(
                (index for index, token in enumerate(title_tokens) if token in forms),
                len(title_tokens),
            )
            title_keyword_hits.append((position, keyword))
    if title_keyword_hits:
        title_keyword_hits.sort()
        position, keyword = title_keyword_hits[0]
        # Earlier title words are more likely to name the main subject; extra
        # matching keywords add a small confirmation bonus.
        score += 75 + max(0, 10 - position * 2) + 12 * (len(title_keyword_hits) - 1)
        matched_keyword = keyword

    if direction_norm:
        for phrase in motif.phrases:
            phrase_norm = normalize_text(phrase)
            if _phrase_match(phrase_norm, direction_norm):
                score += 52
                if matched_phrase is None:
                    matched_phrase = phrase
                break
        for keyword in motif.keywords:
            keyword_norm = normalize_text(keyword)
            if " " in keyword_norm or keyword_norm in _CONTEXT_IGNORED_KEYWORDS:
                continue
            # Curated directions describe subjects in prose; only the first
            # matching keyword should count so verbose directions do not
            # overwhelm the title score.
            if _keyword_match_text(keyword_norm, direction_norm):
                score += 34
                if matched_keyword is None:
                    matched_keyword = keyword
                break

    if concepts_text:
        for phrase in motif.phrases:
            phrase_norm = normalize_text(phrase)
            if _phrase_match(phrase_norm, concepts_text):
                score += 24
                break
        for keyword in motif.keywords:
            keyword_norm = normalize_text(keyword)
            if " " in keyword_norm or keyword_norm in _CONTEXT_IGNORED_KEYWORDS:
                continue
            if _keyword_match_text(keyword_norm, concepts_text):
                score += 14
                break

    return score, matched_keyword, matched_phrase


def _confidence_for_score(score: int, keyword: str | None, phrase: str | None) -> str:
    if phrase and score >= 100:
        return "high"
    if keyword and score >= 70:
        return "high"
    if score >= 34:
        return "medium"
    return "low"


def _diversity_penalty(motif: MotifArtwork, recent: Sequence[AnimationProfile]) -> int:
    if not recent:
        return 0
    design = motif.design
    penalty = 0
    # Only the most recent window influences selection.
    for profile in recent[-12:]:
        if profile.primary_motion == design.primary_motion:
            penalty += _PENALTY_SAME_PRIMARY
        if profile.animation_family == design.animation_family:
            penalty += _PENALTY_SAME_FAMILY
        if profile.subject_category == design.subject_category:
            penalty += _PENALTY_SAME_CATEGORY
        if (
            design.secondary_motion
            and profile.secondary_motion == design.secondary_motion
        ):
            penalty += _PENALTY_SAME_SECONDARY
        if normalize_text(profile.title) == normalize_text(motif.motif_id):
            penalty += _PENALTY_SAME_MOTIF_TITLE
    return penalty


def _matched_rationale(
    artwork: MotifArtwork,
    keyword: str | None,
    phrase: str | None,
    penalty: int,
    alternatives: Sequence[str],
) -> str:
    reasons: list[str] = []
    if phrase:
        reasons.append(f"title phrase '{phrase}' matched the curated '{artwork.motif_id}' motif")
    elif keyword:
        reasons.append(f"keyword '{keyword}' matched the curated '{artwork.motif_id}' motif")
    else:
        reasons.append(f"curated context cues matched the '{artwork.motif_id}' motif")
    if penalty:
        reasons.append(f"diversity adjustment -{penalty}")
    if alternatives:
        reasons.append(f"alternatives considered: {', '.join(alternatives)}")
    reasons.append(
        f"animation '{artwork.design.primary_motion}' ({artwork.design.animation_family})"
    )
    return "; ".join(reasons) + "."
