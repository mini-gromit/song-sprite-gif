"""Controlled vocabulary for structured artwork design and animation metadata.

The taxonomy is deliberately small and documented so that diversity can be
evaluated across a collection of sprites. Motion identifiers are lower-case
snake_case tokens; the key vocabulary used by the bundled motifs lives in
``PRIMARY_MOTIONS_USED`` for documentation and tests, but validation accepts any
well-formed token so new motifs do not require a contract change.
"""

from __future__ import annotations

import re

SCHEMA_WITH_DESIGN = "1.2"

SUBJECT_CATEGORIES = (
    "character",
    "animal",
    "creature",
    "plant",
    "object",
    "vehicle",
    "food",
    "nature",
    "celestial",
    "weather",
    "place",
    "environment",
    "symbol",
)

ANIMATION_FAMILIES = (
    "locomotion",
    "dance",
    "gesture",
    "expression",
    "growth_bloom",
    "transform",
    "environment",
    "rotation",
    "rhythm",
    "ambient",
    "static",
)

LOOP_BEHAVIORS = (
    "seamless",
    "hold_and_beat",
    "ping_pong",
    "cycle",
)

MOVEMENT_DIRECTIONS = (
    "none",
    "left",
    "right",
    "up",
    "down",
    "up_left",
    "up_right",
    "down_left",
    "down_right",
    "inward",
    "outward",
    "clockwise",
    "counterclockwise",
    "vertical",
    "horizontal",
)

# Secondary motions that are purely decorative. They are welcome as accents
# but must not become the default way of making a sprite "move".
DECORATIVE_MOTIONS = frozenset(
    {
        "sparkle",
        "twinkle",
        "glitter",
        "float_particles",
        "rising_particles",
        "star_sparkle",
        "shine_glint",
        "glint",
        "flash_glints",
        "light_flecks",
    }
)

MOTION_TOKEN_RE = re.compile(r"^[a-z][a-z0-9_]{1,39}$")

MAX_FRAME_SEQUENCE = 240


def is_valid_motion_token(value: object) -> bool:
    return isinstance(value, str) and bool(MOTION_TOKEN_RE.match(value))


def is_decorative_motion(value: str | None) -> bool:
    if not value:
        return False
    token = value.strip().lower()
    if token in DECORATIVE_MOTIONS:
        return True
    return any(
        word in token
        for word in ("sparkle", "twinkle", "glitter", "particle", "glint", "fleck")
    )
