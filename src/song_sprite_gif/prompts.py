"""Versioned prompt templates and output schemas for optional AI artwork steps.

Bump the version when changing wording or fields that can change output; the
version is part of AI cache keys. Outputs are compact, structured JSON.
"""

from __future__ import annotations

import json
from typing import Any, Mapping

PROMPT_ID = "song_interpretation"
PROMPT_VERSION = "song_interpretation.v1"
IMAGE_PROMPT_ID = "sprite_image_prompt"
IMAGE_PROMPT_VERSION = "sprite_image_prompt.v1"
CONCEPT_SCHEMA_ID = "sprite_concept"
CONCEPT_SCHEMA_VERSION = "sprite_concept.v1"

MAX_SUBJECT = 120
MAX_ACTION = 120
MAX_RATIONALE = 320
MAX_NOTE = 220

CONCEPT_SCHEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "required": ["visual_subject", "action", "rationale", "confidence", "provenance"],
    "properties": {
        "visual_subject": {"type": "string", "minLength": 2, "maxLength": MAX_SUBJECT},
        "action": {"type": "string", "minLength": 2, "maxLength": MAX_ACTION},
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
    "You design tiny 16x16 pixel-art icons for music songs. "
    "Reply with one compact JSON object and nothing else. "
    "Choose ONE recognizable visual subject and ONE clear action it can perform at 16x16 pixels. "
    "Never invent film, TV, game, or franchise associations; mark creative choices as interpretation. "
    "Do not quote lyrics."
)


def build_interpretation_prompt(title: str, artist: str | None, facts: Mapping[str, Any] | None = None) -> str:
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
    lines.append("Return JSON with exactly these keys:")
    lines.append(
        json.dumps(
            {
                "visual_subject": "one concrete subject (<= 12 words)",
                "action": "what the subject does in the animation (<= 12 words)",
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
    return (
        f"Pixel art icon of {subject}, {action}. "
        f"Designed natively for a 16x16 pixel grid: bold silhouette, chunky connected color blocks, "
        f"at most {max_colors} flat opaque colors, no gradients, no text, no border, no drop shadow. "
        "Single centered subject filling most of the frame on a plain solid white background."
    )


def validate_concept(data: Any) -> dict[str, Any]:
    """Validate and normalize a provider's structured concept.

    Raises ``ValueError`` with a readable message on any schema violation.
    """
    if not isinstance(data, Mapping):
        raise ValueError("concept must be a JSON object")
    allowed = {"visual_subject", "action", "rationale", "confidence", "provenance"}
    unknown = sorted(set(data) - allowed)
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
    return {
        "visual_subject": subject,
        "action": action,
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
