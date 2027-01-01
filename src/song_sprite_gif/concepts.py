"""Structured visual concepts (v2) and conversion to design metadata.

``sprite_concept.v1`` described only a subject, an action, a rationale,
confidence, and provenance. Version 2 keeps those core fields and adds the
information needed to direct a tiny animation: subject category, composition,
palette, animation family and motions, environmental elements, frame sequence,
loop behaviour, and visual constraints. Version-1 concepts remain valid and are
upgraded with deterministic heuristics so old cached results keep working.
"""

from __future__ import annotations

from typing import Any, Mapping

from .context import SongContext
from .diversity import infer_subject_category
from .models import DesignMetadata
from .taxonomy import (
    ANIMATION_FAMILIES,
    LOOP_BEHAVIORS,
    MAX_FRAME_SEQUENCE,
    MOVEMENT_DIRECTIONS,
    SUBJECT_CATEGORIES,
    is_valid_motion_token,
)

CONCEPT_SCHEMA_VERSION = "sprite_concept.v2"
CONCEPT_SCHEMA_VERSION_V1 = "sprite_concept.v1"

MAX_SUBJECT = 120
MAX_ACTION = 120
MAX_RATIONALE = 320
MAX_NOTE = 220
MAX_SHORT = 160
MAX_LONG = 240

DEFAULT_COMPOSITION = (
    "Single subject centred and filling most of the 16x16 interior; clear focal point, "
    "1px transparent border, moving parts kept inside the canvas"
)
DEFAULT_PALETTE = (
    "5-10 flat opaque colours: bright base, one highlight, one shade, one accent, "
    "tinted dark outline or features"
)
DEFAULT_CONSTRAINTS = (
    "native 16x16, transparent background, 1px transparent border, bold connected pixel "
    "clusters, no antialiasing, no text, short authored loop"
)
DEFAULT_SEQUENCE = "4-6 authored poses with distinct adjacent frames and a clean loop seam"

_V2_FIELDS = (
    "visual_subject",
    "action",
    "subject_category",
    "composition",
    "palette",
    "animation_family",
    "primary_motion",
    "secondary_motion",
    "environment",
    "movement_direction",
    "frame_sequence",
    "loop_behavior",
    "visual_constraints",
    "rationale",
    "confidence",
    "provenance",
)

_MOTION_ALIASES = {
    "dancing": "dance_step",
    "dance": "dance_step",
    "shuffle": "shuffle_step",
    "blink": "blink_wink",
    "wink": "wink",
    "glow": "glow_pulse",
    "pulse": "pulse",
    "sway": "sway",
    "bob": "bob",
    "float": "float_bob",
    "floating": "float_bob",
    "spin": "spin",
    "spinning": "spin",
    "bloom": "bloom_open",
    "blooming": "bloom_open",
    "flame": "flame_flicker",
    "flicker": "flame_flicker",
    "wave": "wave_roll",
    "flap": "wing_flap",
    "flapping": "wing_flap",
    "swim": "tail_swim",
    "swimming": "tail_swim",
    "drive": "wheel_turn",
    "driving": "wheel_turn",
    "walk": "step_walk",
    "walking": "step_walk",
    "bounce": "bounce",
    "beating": "heartbeat",
    "heartbeat": "heartbeat",
    "sweep": "beam_sweep",
    "sweeping": "beam_sweep",
    "shimmer": "shimmer",
    "radiate": "ray_shimmer",
    "radiates": "ray_shimmer",
    "shines": "glow_pulse",
    "shine": "glow_pulse",
}


def normalize_motion_token(value: str) -> str:
    cleaned = "_".join(
        part for part in "".join(ch.lower() if (ch.isalnum() or ch == "_") else " " for ch in str(value)).split()
    )
    cleaned = _MOTION_ALIASES.get(cleaned, cleaned)
    return cleaned[:40]


def _infer_animation(subject: str, action: str) -> dict[str, Any]:
    text = f"{subject} {action}".lower()
    action_text = action.lower()

    def has(*words: str) -> bool:
        return any(word in text for word in words)

    def action_has(*words: str) -> bool:
        return any(word in action_text for word in words)

    family = "gesture"
    primary = "authored_pose"
    secondary: str | None = None
    environment: str | None = None

    if action_has("dance", "dancing", "shuffle", "boogie", "groove"):
        family, primary = "dance", "dance_step"
    elif action_has("bloom", "blooming", "opens", "opening", "unfold", "petals"):
        family, primary = "growth_bloom", "bloom_open"
    elif action_has("wing", "wings", "flap", "flapping", "flutter"):
        family, primary = "locomotion", "wing_flap"
    elif action_has("swim", "swimming", "paddle", "paddling", "tail"):
        family, primary = "locomotion", "tail_swim"
    elif action_has("drive", "driving", "rolls", "rolling", "wheels", "chug"):
        family, primary = "locomotion", "wheel_turn"
    elif action_has("launch", "launches", "blast", "blasts", "blasting", "lift", "lifts", "rocket"):
        family, primary = "locomotion", "blast_off"
    elif action_has("float", "floats", "floating", "drift", "drifts"):
        family, primary = "ambient", "float_bob"
    elif action_has("sway", "sways", "swaying", "rock", "rocks", "rocking"):
        family, primary = "ambient", "sway"
    elif action_has("spin", "spins", "spinning", "rotate", "rotates", "turning", "sweep", "sweeps"):
        family, primary = "rotation", "spin"
    elif action_has("blink", "blinks", "wink", "winks", "glance", "glances"):
        family, primary = "expression", "blink_wink"
    elif action_has("wave", "waves", "waving", "taps", "point", "points", "gesture"):
        family, primary = "gesture", "arm_wave"
    elif action_has("beam", "beams", "sweeping"):
        family, primary = "rotation", "beam_sweep"
    elif action_has("flicker", "flickers", "flame", "burns", "fire"):
        family, primary = "ambient", "flame_flicker"
    elif action_has("beat", "beats", "pulse", "pulses", "pumping", "throb"):
        family, primary = "rhythm", "heartbeat"
    elif action_has("glow", "glows", "radiates", "shimmer", "shimmers", "shines"):
        family, primary = "ambient", "glow_pulse"
    elif action_has("crackle", "crackles", "strums", "strum", "plucks"):
        family, primary = "rhythm", "string_strum"
    elif action_has("roll", "rolls", "rolling", "waves", "crash", "crashes"):
        family, primary = "environment", "wave_roll"
    elif action_has("fall", "falls", "rain", "rains"):
        family, primary = "environment", "rain_fall"

    if action_has("sparkle", "sparkles", "sparkling", "twinkle", "twinkles", "twinkling", "glint", "glints"):
        secondary = "sparkle"
    elif action_has("bubble", "bubbles"):
        secondary = "bubble_rise"
    elif action_has("cloud", "clouds", "drift", "drifts"):
        secondary = "cloud_drift"
    elif action_has("smoke", "puff", "puffs"):
        secondary = "smoke_puff"
    elif action_has("wink", "winks", "blink", "blinks") and primary not in ("blink_wink", "wink"):
        secondary = "blink_wink"
    elif action_has("ripple", "ripples", "splash", "splashes"):
        secondary = "water_ripple"

    if has("bubble", "bubbles"):
        environment = "bubble_rise"
    elif has("wave", "waves", "ocean", "sea", "pond", "water"):
        environment = "water_ripple"
    elif has("cloud", "clouds", "sky"):
        environment = "cloud_drift"
    elif has("smoke", "exhaust"):
        environment = "smoke_drift"

    direction = "none"
    if action_has("left"):
        direction = "left"
    if action_has("right"):
        direction = "right"
    if action_has("up", "upward", "rises", "rising", "climbs"):
        direction = "up"
    if action_has("down", "downward", "dips", "falls"):
        direction = "down"
    if action_has("diagonal") or ("up" in action_text and "right" in action_text):
        direction = "up_right"

    loop = "seamless"
    if any(word in action_text for word in ("hold", "holds", "pauses", "settles")):
        loop = "hold_and_beat"
    elif any(word in action_text for word in ("rises", "rising", "climbs", "grows")):
        loop = "cycle"
    elif any(word in action_text for word in ("rock", "rocks", "sway", "sways")):
        loop = "ping_pong"

    return {
        "family": family,
        "primary": primary,
        "secondary": secondary,
        "environment": environment,
        "direction": direction,
        "loop": loop,
    }


def upgrade_concept_v1(data: Mapping[str, Any]) -> dict[str, Any]:
    """Upgrade a validated v1 concept (core fields only) to the v2 shape."""
    subject = str(data.get("visual_subject") or "").strip()
    action = str(data.get("action") or "").strip()
    inferred = _infer_animation(subject, action)
    category = infer_subject_category(f"{subject} {action}")
    if category not in SUBJECT_CATEGORIES:
        category = "symbol"
    return {
        "visual_subject": subject,
        "action": action,
        "subject_category": category,
        "composition": DEFAULT_COMPOSITION,
        "palette": DEFAULT_PALETTE,
        "animation_family": inferred["family"],
        "primary_motion": inferred["primary"],
        "secondary_motion": inferred["secondary"] or "none",
        "environment": inferred["environment"] or "none",
        "movement_direction": inferred["direction"],
        "frame_sequence": DEFAULT_SEQUENCE,
        "loop_behavior": inferred["loop"],
        "visual_constraints": DEFAULT_CONSTRAINTS,
        "rationale": str(data.get("rationale") or "").strip(),
        "confidence": str(data.get("confidence") or "medium"),
        "provenance": [dict(item) for item in (data.get("provenance") or [])],
    }


def build_concept_from_motif(artwork: Any, context: SongContext, plan: Any) -> dict[str, Any]:
    """Build a complete v2 concept dictionary for a deterministic motif plan."""
    provenance: list[dict[str, str]] = []
    for entry in context.to_provenance():
        item: dict[str, str] = {"type": entry.type, "note": entry.note[:MAX_NOTE]}
        if entry.source:
            item["source"] = entry.source[:MAX_NOTE]
        provenance.append(item)
    if not any(entry["type"] == "interpretation" for entry in provenance):
        provenance.append(
            {
                "type": "interpretation",
                "note": f"Visual concept chosen as '{artwork.motif_id}': {plan.rationale}"[:MAX_NOTE],
            }
        )
    elif plan.rationale:
        provenance.append(
            {
                "type": "interpretation",
                "note": f"Motif selection: {plan.rationale}"[:MAX_NOTE],
            }
        )
    design = artwork.design
    return {
        "visual_subject": artwork.visual_subject[:MAX_SUBJECT],
        "action": artwork.action[:MAX_ACTION],
        "subject_category": design.subject_category,
        "composition": (artwork.composition or DEFAULT_COMPOSITION)[:MAX_LONG],
        "palette": (artwork.palette_description or DEFAULT_PALETTE)[:MAX_LONG],
        "animation_family": design.animation_family,
        "primary_motion": design.primary_motion,
        "secondary_motion": design.secondary_motion or "none",
        "environment": (artwork.environment_description or "none")[:MAX_SHORT],
        "movement_direction": design.movement_direction,
        "frame_sequence": (design.frame_sequence or DEFAULT_SEQUENCE)[:MAX_FRAME_SEQUENCE],
        "loop_behavior": design.loop_behavior,
        "visual_constraints": artwork.visual_constraints[:MAX_SHORT],
        "rationale": f"{artwork.rationale_note} {plan.rationale}".strip()[:MAX_RATIONALE],
        "confidence": plan.confidence,
        "provenance": provenance[:8],
    }


def concept_to_design(concept: Mapping[str, Any]) -> DesignMetadata:
    """Convert a validated v2 concept into sprite design metadata."""
    family = concept.get("animation_family")
    if family not in ANIMATION_FAMILIES:
        family = "gesture"
    category = concept.get("subject_category")
    if category not in SUBJECT_CATEGORIES:
        category = "symbol"
    primary = normalize_motion_token(concept.get("primary_motion") or "authored_pose")
    if not is_valid_motion_token(primary):
        primary = "authored_pose"
    secondary = normalize_motion_token(concept.get("secondary_motion") or "none")
    secondary_value = None if secondary in ("", "none") else secondary
    if secondary_value is not None and not is_valid_motion_token(secondary_value):
        secondary_value = None
    env_text = str(concept.get("environment") or "").lower()
    env_value = None
    for token, words in (
        ("bubble_rise", ("bubble", "bubbles", "spout")),
        ("cloud_drift", ("cloud", "clouds")),
        ("water_ripple", ("wave", "waves", "ripple", "ripples", "pond", "water")),
        ("smoke_drift", ("smoke", "exhaust", "puff")),
        ("rain_fall", ("rain", "raindrop")),
        ("snow_fall", ("snow", "snowflake")),
    ):
        if any(word in env_text for word in words):
            env_value = token
            break
    direct_env = normalize_motion_token(concept.get("environment_motion") or "")
    if is_valid_motion_token(direct_env) and direct_env not in ("", "none"):
        env_value = direct_env
    direction = concept.get("movement_direction")
    if direction not in MOVEMENT_DIRECTIONS:
        direction = "none"
    loop = concept.get("loop_behavior")
    if loop not in LOOP_BEHAVIORS:
        loop = "seamless"
    sequence = concept.get("frame_sequence")
    if not isinstance(sequence, str) or not sequence.strip():
        sequence = None
    else:
        sequence = sequence.strip()[:MAX_FRAME_SEQUENCE]
    return DesignMetadata(
        subject_category=category,
        animation_family=family,
        primary_motion=primary,
        secondary_motion=secondary_value,
        environment_motion=env_value,
        movement_direction=direction,
        loop_behavior=loop,
        frame_sequence=sequence,
    )
