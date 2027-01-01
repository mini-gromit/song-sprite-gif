"""Versioned prompt templates and output schemas for optional AI artwork steps.

Bump the version when changing wording or fields that can change output; the
version is part of AI cache keys. Outputs are compact, structured JSON. The
interpretation schema is ``sprite_concept.v2``; v1 replies are still accepted
and upgraded with deterministic defaults so cached concepts remain usable.
"""

from __future__ import annotations

import json
from typing import Any, Mapping

from .concepts import (
    CONCEPT_SCHEMA_VERSION,
    CONCEPT_SCHEMA_VERSION_V1,
    DEFAULT_COMPOSITION,
    DEFAULT_CONSTRAINTS,
    DEFAULT_PALETTE,
    DEFAULT_SEQUENCE,
    MAX_ACTION,
    MAX_LONG,
    MAX_NOTE,
    MAX_RATIONALE,
    MAX_SHORT,
    MAX_SUBJECT,
    normalize_motion_token,
    upgrade_concept_v1,
)
from .taxonomy import (
    ANIMATION_FAMILIES,
    LOOP_BEHAVIORS,
    MAX_FRAME_SEQUENCE,
    MOVEMENT_DIRECTIONS,
    SUBJECT_CATEGORIES,
    is_valid_motion_token,
)

PROMPT_ID = "song_interpretation"
PROMPT_VERSION = "song_interpretation.v2"
IMAGE_PROMPT_ID = "sprite_image_prompt"
IMAGE_PROMPT_VERSION = "sprite_image_prompt.v2"
POSE_SHEET_PROMPT_ID = "sprite_pose_sheet_prompt"
POSE_SHEET_PROMPT_VERSION = "sprite_pose_sheet_prompt.v1"
SINGLE_SUBJECT_PROMPT_ID = "sprite_single_subject_prompt"
SINGLE_SUBJECT_PROMPT_VERSION = "sprite_single_subject_prompt.v3"
SINGLE_SUBJECT_PROMPT_VERSION_V1 = "sprite_single_subject_prompt.v1"
SINGLE_SUBJECT_PROMPT_VERSION_V2 = "sprite_single_subject_prompt.v2"
CONCEPT_SCHEMA_ID = "sprite_concept"

__all__ = [
    "PROMPT_ID",
    "PROMPT_VERSION",
    "IMAGE_PROMPT_ID",
    "IMAGE_PROMPT_VERSION",
    "POSE_SHEET_PROMPT_ID",
    "POSE_SHEET_PROMPT_VERSION",
    "SINGLE_SUBJECT_PROMPT_ID",
    "SINGLE_SUBJECT_PROMPT_VERSION",
    "CONCEPT_SCHEMA_ID",
    "CONCEPT_SCHEMA_VERSION",
    "CONCEPT_SCHEMA_VERSION_V1",
    "CONCEPT_SCHEMA",
    "SYSTEM_PROMPT",
    "build_interpretation_prompt",
    "build_image_prompt",
    "build_pose_sheet_prompt",
    "build_single_subject_prompt",
    "validate_concept",
    "extract_json_object",
]

CONCEPT_SCHEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "required": ["visual_subject", "action", "rationale", "confidence", "provenance"],
    "properties": {
        "visual_subject": {"type": "string", "minLength": 2, "maxLength": MAX_SUBJECT},
        "action": {"type": "string", "minLength": 2, "maxLength": MAX_ACTION},
        "subject_category": {"type": "string", "enum": list(SUBJECT_CATEGORIES)},
        "composition": {"type": "string", "maxLength": MAX_LONG},
        "palette": {"type": "string", "maxLength": MAX_LONG},
        "animation_family": {"type": "string", "enum": list(ANIMATION_FAMILIES)},
        "primary_motion": {"type": "string", "maxLength": 40},
        "secondary_motion": {"type": "string", "maxLength": 40},
        "environment": {"type": "string", "maxLength": MAX_SHORT},
        "movement_direction": {"type": "string", "enum": list(MOVEMENT_DIRECTIONS)},
        "frame_sequence": {"type": "string", "maxLength": MAX_FRAME_SEQUENCE},
        "loop_behavior": {"type": "string", "enum": list(LOOP_BEHAVIORS)},
        "visual_constraints": {"type": "string", "maxLength": MAX_SHORT},
        "rationale": {"type": "string", "minLength": 2, "maxLength": MAX_RATIONALE},
        "confidence": {"type": "string", "enum": ["high", "medium", "low"]},
        "provenance": {
            "type": "array",
            "maxItems": 8,
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["type", "note"],
                "properties": {
                    "type": {"type": "string", "enum": ["verified", "interpretation"]},
                    "note": {"type": "string", "minLength": 1, "maxLength": MAX_NOTE},
                    "source": {"type": "string", "maxLength": MAX_NOTE},
                },
            },
        },
    },
}

SYSTEM_PROMPT = (
    "You design tiny animated 16x16 pixel-art icons for songs. "
    "Reply with one compact JSON object and nothing else. "
    "Choose ONE concrete, recognizable subject and ONE meaningful action it can perform at 16x16. "
    "Motion must change the subject's shape or pose (dance, walk, swim, drive, bloom, flap, chatter, wave, "
    "sweep, flicker); do not default to sparkles or twinkling. Never invent film, TV, game, or franchise "
    "associations; mark creative choices as interpretation. Do not quote lyrics."
)

_V2_ALLOWED = set(CONCEPT_SCHEMA["properties"])
_V1_ALLOWED = {"visual_subject", "action", "rationale", "confidence", "provenance"}


def build_interpretation_prompt(
    title: str, artist: str | None, facts: Mapping[str, Any] | None = None
) -> str:
    """Build the user prompt for :data:`PROMPT_VERSION` from minimal inputs only.

    Only the title, artist, and any verified facts already known to the app are
    sent; no lyrics, file paths, library contents, or user history.
    """
    facts = facts or {}
    lines = [
        f"Song title: {title}",
        f"Artist: {artist or '(unspecified)'}",
    ]
    verified = facts.get("verified_associations") or []
    if verified:
        lines.append("Known verified associations (use only if relevant):")
        for item in verified[:5]:
            note = str(item.get("note") or "").strip()[:200]
            if note:
                lines.append(f"- {note}")
    direction = str(facts.get("recommended_direction") or "").strip()
    if direction:
        lines.append(f"Offline catalog suggestion: {direction[:240]}")
    lines.append("")
    lines.append(
        "Design for a tiny 16x16 animated sprite: one bold centred subject, a clear action with "
        "3-6 distinct poses, 5-10 flat colours, and a clean loop. Avoid generic sparkle-only motion."
    )
    lines.append("Return JSON with these keys:")
    lines.append(
        json.dumps(
            {
                "visual_subject": "one concrete subject (<= 12 words)",
                "action": "what the subject does, described as visible poses (<= 12 words)",
                "subject_category": " | ".join(SUBJECT_CATEGORIES),
                "composition": "how the subject fills the 16x16 canvas (<= 18 words)",
                "palette": "3-5 colour roles (<= 16 words)",
                "animation_family": " | ".join(ANIMATION_FAMILIES),
                "primary_motion": "snake_case motion, e.g. dance_step, wing_flap, bloom_open",
                "secondary_motion": "snake_case accent or 'none'",
                "environment": "secondary environmental element or 'none'",
                "movement_direction": " | ".join(MOVEMENT_DIRECTIONS),
                "frame_sequence": "ordered beats, e.g. rest -> pose A -> pose B -> loop",
                "loop_behavior": " | ".join(LOOP_BEHAVIORS),
                "visual_constraints": "key 16x16 constraints",
                "rationale": "why it fits the song (<= 2 sentences)",
                "confidence": "high | medium | low",
                "provenance": [{"type": "verified | interpretation", "note": "short evidence or reasoning", "source": "optional url or origin"}],
            },
            ensure_ascii=False,
        )
    )
    return "\n".join(lines)


def build_image_prompt(concept: Mapping[str, Any], *, max_colors: int = 12) -> str:
    """Build a compact image-generation prompt from a validated concept."""
    subject = str(concept.get("visual_subject") or "").strip()
    action = str(concept.get("action") or "").strip()
    composition = str(concept.get("composition") or "").strip()
    palette = str(concept.get("palette") or "").strip()
    parts = [
        f"Pixel art sprite of {subject}, {action}.",
        "Designed natively for a tiny 16x16 pixel grid, not a detailed illustration:",
        "one bold centred subject filling 70-85% of the frame, chunky connected shapes, strong silhouette, "
        f"at most {max_colors} flat opaque colors, crisp pixel clusters, no antialiasing, no gradients, "
        "no text, no border, no drop shadow, no busy background.",
        "Single pose shown large and centred on a plain solid white background.",
    ]
    if composition:
        parts.append(f"Composition: {composition[:140]}.")
    if palette:
        parts.append(f"Palette: {palette[:140]}.")
    return " ".join(parts)


def build_pose_sheet_prompt(
    concept: Mapping[str, Any], *, frames: int = 4, max_colors: int = 12
) -> str:
    """Build a prompt asking for a horizontal sprite sheet of animation poses."""
    subject = str(concept.get("visual_subject") or "").strip()
    action = str(concept.get("action") or "").strip()
    sequence = str(concept.get("frame_sequence") or "").strip()
    palette = str(concept.get("palette") or "").strip()
    if frames == 4:
        layout_text = (
            "Exactly 4 equal square panels in a 2x2 grid, read left to right then top to bottom, "
            "with the same character, proportions, palette, and scale in every panel."
        )
    else:
        layout_text = (
            f"Exactly {frames} equal square panels in one horizontal row, read left to right, "
            "with the same character, proportions, palette, and scale in every panel."
        )
    parts = [
        f"Pixel art sprite sheet of the same {subject}, showing {frames} animation frames of: {action}.",
        layout_text,
        "Designed natively for a tiny 16x16 pixel-art sprite: chunky connected shapes, strong silhouette, "
        f"at most {max_colors} flat opaque colors, no antialiasing, no gradients, no panel borders, "
        "no text, no labels, plain solid white background.",
        "Keep the subject centred and aligned between panels so the frames loop smoothly.",
    ]
    if sequence:
        parts.append(f"Frame beats: {sequence[:180]}.")
    if palette:
        parts.append(f"Palette: {palette[:140]}.")
    return " ".join(parts)


def _contrasting_background_phrase(subject: str) -> str:
    text = subject.lower()
    pale_subjects = ("white", "cream", "pale", "snow", "cloud", "whale", "ghost", "silver", "moon")
    warm_subjects = ("yellow", "gold", "golden", "sun", "banana", "lemon", "orange", "red", "guitar")
    cool_subjects = ("blue", "sky", "water", "ocean", "ice", "teal")
    if any(word in text for word in pale_subjects):
        return "deep navy blue"
    if any(word in text for word in cool_subjects):
        return "warm dark charcoal"
    if any(word in text for word in warm_subjects):
        return "dark charcoal"
    return "deep navy blue"


def build_single_subject_prompt(
    concept: Mapping[str, Any], *, max_colors: int = 12
) -> str:
    """Build a compact single-subject artwork prompt for diffusion models.

    M11 showed that words such as "sprite sheet", "panels" and "frames" push
    SDXL (especially SDXL-Lightning with CFG 1.0, where the negative prompt is
    ignored) into producing contact sheets of many small illustrations.

    M12 v1 asked for a single subject but live M13 output added scenic
    backgrounds (sky rays, ocean waves, radial stripes), which the
    deterministic background-removal/subject-isolation stage cannot cleanly
    separate. v2 asked for an isolated die-cut sticker, but live M13 showed
    "sticker" produces a bordered badge/circle and the action phrase still
    implies scenery (waves/ocean). v3 uses only the visual subject (no action
    scenery cues), avoids sticker/border wording, and asks for a flat solid
    background filling the entire image edge to edge, while staying compact
    enough for SDXL CLIP windows. The deterministic pixel-art pipeline performs
    the 16x16 conversion afterwards; the model is never asked for a finished
    sprite.
    """
    subject = str(concept.get("visual_subject") or "").strip()
    background = _contrasting_background_phrase(subject)
    parts = [
        f"One single {subject}.",
        f"Plain flat solid {background} background filling the entire image from edge to edge.",
        "Subject centered, filling 80% of frame, clean bold silhouette, simple flat shapes, "
        "bright cohesive colors, minimal shading.",
        "Nothing else: no scenery, no landscape, no sky, no ocean, no waves, no rays, "
        "no stripes, no lines, no patterns, no circle, no vignette, no frame, no border, no text, "
        "no extra objects.",
    ]
    return " ".join(parts)


def validate_concept(data: Any) -> dict[str, Any]:
    """Validate and normalize a provider's structured concept to schema v2.

    Accepts both v2 objects and legacy v1 objects (only the five core fields).
    Raises ``ValueError`` with a readable message on any schema violation.
    """
    if not isinstance(data, Mapping):
        raise ValueError("concept must be a JSON object")
    keys = set(data)
    if "extra" in keys or not keys <= _V2_ALLOWED:
        unknown = sorted(keys - _V2_ALLOWED)
        if unknown:
            raise ValueError("unexpected field(s): " + ", ".join(map(str, unknown)))
    for key in ("visual_subject", "action", "rationale"):
        value = data.get(key)
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"'{key}' must be a non-empty string")
    subject = str(data["visual_subject"]).strip()
    action = str(data["action"]).strip()
    rationale = str(data["rationale"]).strip()
    if len(subject) > MAX_SUBJECT:
        raise ValueError(f"'visual_subject' is too long (max {MAX_SUBJECT} characters)")
    if len(action) > MAX_ACTION:
        raise ValueError(f"'action' is too long (max {MAX_ACTION} characters)")
    if len(rationale) > MAX_RATIONALE:
        raise ValueError(f"'rationale' is too long (max {MAX_RATIONALE} characters)")
    confidence = data.get("confidence")
    if confidence not in ("high", "medium", "low"):
        raise ValueError("'confidence' must be high, medium, or low")
    provenance_in = data.get("provenance")
    if not isinstance(provenance_in, list) or not provenance_in:
        raise ValueError("'provenance' must be a non-empty list")
    if len(provenance_in) > 8:
        raise ValueError("'provenance' has too many entries (max 8)")
    provenance: list[dict[str, str]] = []
    for item in provenance_in:
        if not isinstance(item, Mapping):
            raise ValueError("provenance entries must be objects")
        if set(item) - {"type", "note", "source"}:
            raise ValueError("provenance entries contain unexpected fields")
        if item.get("type") not in ("verified", "interpretation"):
            raise ValueError("provenance type must be 'verified' or 'interpretation'")
        note = item.get("note")
        if not isinstance(note, str) or not note.strip():
            raise ValueError("provenance note must be a non-empty string")
        if len(note) > MAX_NOTE:
            raise ValueError(f"provenance note is too long (max {MAX_NOTE} characters)")
        entry = {"type": str(item["type"]), "note": note.strip()}
        source = item.get("source")
        if source is not None:
            if not isinstance(source, str) or len(source) > MAX_NOTE:
                raise ValueError("provenance source must be a short string")
            if source.strip():
                entry["source"] = source.strip()
        provenance.append(entry)

    base = {
        "visual_subject": subject,
        "action": action,
        "rationale": rationale,
        "confidence": confidence,
        "provenance": provenance,
    }
    # Legacy v1 concept: derive the structured v2 fields deterministically.
    if not any(key in keys for key in _V2_ALLOWED - _V1_ALLOWED):
        return upgrade_concept_v1(base)
    upgraded = upgrade_concept_v1(base)

    def _string_field(name: str, *, maximum: int, default: str) -> str:
        value = data.get(name, default)
        if not isinstance(value, str):
            raise ValueError(f"'{name}' must be a string")
        cleaned = value.strip()
        if len(cleaned) > maximum:
            raise ValueError(f"'{name}' is too long (max {maximum} characters)")
        return cleaned or default

    category = data.get("subject_category", upgraded["subject_category"])
    if not isinstance(category, str) or category not in SUBJECT_CATEGORIES:
        raise ValueError(f"'subject_category' must be one of {sorted(SUBJECT_CATEGORIES)}")
    family = data.get("animation_family", upgraded["animation_family"])
    if not isinstance(family, str) or family not in ANIMATION_FAMILIES:
        raise ValueError(f"'animation_family' must be one of {sorted(ANIMATION_FAMILIES)}")
    primary_raw = data.get("primary_motion", upgraded["primary_motion"])
    if not isinstance(primary_raw, str):
        raise ValueError("'primary_motion' must be a string")
    primary = normalize_motion_token(primary_raw)
    if not is_valid_motion_token(primary):
        raise ValueError("'primary_motion' must be a short snake_case token")
    secondary_raw = data.get("secondary_motion", upgraded["secondary_motion"])
    if not isinstance(secondary_raw, str):
        raise ValueError("'secondary_motion' must be a string or 'none'")
    secondary = normalize_motion_token(secondary_raw) if secondary_raw.strip() else "none"
    if secondary and secondary != "none" and not is_valid_motion_token(secondary):
        raise ValueError("'secondary_motion' must be a short snake_case token or 'none'")
    direction = data.get("movement_direction", upgraded["movement_direction"])
    if not isinstance(direction, str) or direction not in MOVEMENT_DIRECTIONS:
        raise ValueError(f"'movement_direction' must be one of {sorted(MOVEMENT_DIRECTIONS)}")
    loop = data.get("loop_behavior", upgraded["loop_behavior"])
    if not isinstance(loop, str) or loop not in LOOP_BEHAVIORS:
        raise ValueError(f"'loop_behavior' must be one of {sorted(LOOP_BEHAVIORS)}")
    frame_sequence = _string_field(
        "frame_sequence", maximum=MAX_FRAME_SEQUENCE, default=upgraded["frame_sequence"] or DEFAULT_SEQUENCE
    )
    return {
        "visual_subject": subject,
        "action": action,
        "subject_category": category,
        "composition": _string_field("composition", maximum=MAX_LONG, default=DEFAULT_COMPOSITION),
        "palette": _string_field("palette", maximum=MAX_LONG, default=DEFAULT_PALETTE),
        "animation_family": family,
        "primary_motion": primary,
        "secondary_motion": secondary,
        "environment": _string_field("environment", maximum=MAX_SHORT, default=upgraded["environment"] or "none"),
        "movement_direction": direction,
        "frame_sequence": frame_sequence,
        "loop_behavior": loop,
        "visual_constraints": _string_field(
            "visual_constraints", maximum=MAX_SHORT, default=DEFAULT_CONSTRAINTS
        ),
        "rationale": rationale,
        "confidence": confidence,
        "provenance": provenance,
    }


def extract_json_object(text: str) -> dict[str, Any]:
    """Extract the first JSON object from a model reply (tolerates code fences)."""
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.strip("`")
        if cleaned.lower().startswith("json"):
            cleaned = cleaned[4:]
        cleaned = cleaned.strip()
    try:
        value = json.loads(cleaned)
    except ValueError:
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start == -1 or end <= start:
            raise ValueError("reply did not contain a JSON object")
        try:
            value = json.loads(cleaned[start : end + 1])
        except ValueError as exc:
            raise ValueError(f"reply was not valid JSON: {exc}") from exc
    if not isinstance(value, dict):
        raise ValueError("reply JSON was not an object")
    return value
