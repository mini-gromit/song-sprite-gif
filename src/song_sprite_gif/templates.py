"""Curated 16x16 deterministic sprite templates.

Every template returns a complete native 16x16 icon: palette, pixel grid,
subject metadata, and the animation that gives the subject a fitting action.
Authored frames are explicit pixel grids; procedural sparkle is used only where
twinkling is the action itself. Designs favour bold silhouettes, flat colour
blocks, selective shading, and expressive faces over generic emoji shapes.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from .errors import DrawingError
from .models import RGBA, AnimationConfig, AuthoredFrame

TEMPLATE_IDS = ("tiger", "star", "sun", "fish", "note")
TEMPLATE_SIZE = 16


@dataclass(frozen=True)
class TemplateArtwork:
    template_id: str
    width: int
    height: int
    palette: dict[str, RGBA]
    grid: tuple[str, ...]
    visual_subject: str
    rationale_note: str
    notes: str
    animation: AnimationConfig
    frames: tuple[AuthoredFrame, ...] = ()


def list_templates() -> tuple[str, ...]:
    return TEMPLATE_IDS


def build_template(template_id: str) -> TemplateArtwork:
    builders: dict[str, Callable[[], TemplateArtwork]] = {
        "tiger": _build_tiger,
        "star": _build_star,
        "sun": _build_sun,
        "fish": _build_fish,
        "note": _build_note,
    }
    try:
        builder = builders[template_id]
    except KeyError as exc:
        raise ValueError(
            f"Unknown deterministic template '{template_id}'. Available: {', '.join(TEMPLATE_IDS)}"
        ) from exc
    return builder()


def animation_for(template_id: str) -> AnimationConfig:
    return build_template(template_id).animation


# ---------------------------------------------------------------------------
# Small strict drawing helpers (native 16x16 grids with a 1px transparent border)
# ---------------------------------------------------------------------------


def _blank(width: int = TEMPLATE_SIZE, height: int = TEMPLATE_SIZE) -> list[list[str]]:
    return [["." for _ in range(width)] for _ in range(height)]


def _put(rows: list[list[str]], x: int, y: int, key: str) -> None:
    height, width = len(rows), len(rows[0])
    if not (0 < x < width - 1 and 0 < y < height - 1):
        raise DrawingError(
            f"Template pixel ({x}, {y}) falls outside the safe {width}x{height} pixel area."
        )
    rows[y][x] = key


def _put_mirror(rows: list[list[str]], x: int, y: int, key: str) -> None:
    """Place a pixel and its horizontal mirror (x -> width - 1 - x)."""
    _put(rows, x, y, key)
    _put(rows, len(rows[0]) - 1 - x, y, key)


def _fill_rect(rows: list[list[str]], x0: int, y0: int, x1: int, y1: int, key: str) -> None:
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            _put(rows, x, y, key)


def _grid(rows: list[list[str]]) -> tuple[str, ...]:
    return tuple("".join(row) for row in rows)


# ---------------------------------------------------------------------------
# Tiger face — "Eye of the Tiger" (16x16, authored glare and blink)
# ---------------------------------------------------------------------------


_TIGER_PALETTE: dict[str, RGBA] = {
    "K": (54, 34, 44, 255),      # cocoa stripes / features
    "O": (246, 146, 48, 255),    # tiger orange
    "D": (204, 102, 38, 255),    # orange shade
    "L": (255, 190, 96, 255),    # orange highlight
    "C": (255, 238, 202, 255),   # cream muzzle
    "S": (224, 188, 146, 255),   # cream shade
    "G": (140, 224, 96, 255),    # glowing green eyes
    "W": (255, 250, 240, 255),   # white glints / fangs
    "R": (232, 96, 104, 255),    # coral nose
}


def _tiger_frame(eye_state: str) -> tuple[str, ...]:
    rows = _blank()
    spans = {
        3: (2, 13),
        4: (1, 14),
        5: (1, 14),
        6: (1, 14),
        7: (1, 14),
        8: (1, 14),
        9: (2, 13),
        10: (2, 13),
        11: (3, 12),
        12: (4, 11),
        13: (5, 10),
    }
    for y, (x0, x1) in spans.items():
        _fill_rect(rows, x0, y, x1, y, "O")

    # rounded ears with cocoa tips
    _put(rows, 3, 1, "K")
    _put(rows, 12, 1, "K")
    for x in (2, 4, 11, 13):
        _put(rows, x, 2, "K")
    _put(rows, 3, 2, "O")
    _put(rows, 12, 2, "O")

    # warm highlight upper-left, orange shade lower-right
    for x, y in ((2, 4), (3, 4), (2, 5), (1, 5), (2, 3), (4, 3)):
        _put(rows, x, y, "L")
    for x, y in (
        (13, 4), (14, 5), (14, 6), (14, 7), (13, 8), (12, 9), (13, 9),
        (12, 10), (11, 11), (10, 12), (9, 13), (8, 13),
    ):
        _put(rows, x, y, "D")

    # forehead and cheek stripes
    for x, y in ((7, 3), (8, 3), (7, 4), (8, 4), (5, 4), (10, 4), (4, 3), (11, 3)):
        _put(rows, x, y, "K")
    for x, y in ((2, 7), (1, 8), (2, 8), (3, 8), (2, 10), (3, 10), (3, 6)):
        _put_mirror(rows, x, y, "K")
    for x in (3, 4, 5):
        _put_mirror(rows, x, 4, "K")

    # cream muzzle
    muzzle = {
        7: (6, 9),
        8: (5, 10),
        9: (5, 10),
        10: (5, 10),
        11: (6, 9),
        12: (7, 8),
    }
    for y, (x0, x1) in muzzle.items():
        _fill_rect(rows, x0, y, x1, y, "C")
    for x, y in ((9, 10), (10, 10), (9, 11), (8, 12), (9, 12)):
        _put(rows, x, y, "S")

    # nose, philtrum, smile and little fangs
    for x, y in ((7, 7), (8, 7), (7, 8), (8, 8), (7, 9), (8, 9)):
        _put(rows, x, y, "R")
    for x, y in ((6, 7), (9, 7), (6, 8), (9, 8), (7, 10), (8, 10), (6, 11), (9, 11), (7, 12), (8, 12)):
        _put(rows, x, y, "K")
    _put(rows, 6, 12, "W")
    _put(rows, 9, 12, "W")

    # eyes: open with glint, half-lidded, or closed lash lines
    if eye_state == "open":
        _put_mirror(rows, 3, 5, "W")
        _put_mirror(rows, 4, 5, "G")
        _put_mirror(rows, 3, 6, "G")
        _put_mirror(rows, 4, 6, "K")
    elif eye_state == "half":
        _put_mirror(rows, 3, 5, "O")
        _put_mirror(rows, 4, 5, "O")
        _put_mirror(rows, 3, 6, "G")
        _put_mirror(rows, 4, 6, "G")
    elif eye_state == "closed":
        _put_mirror(rows, 3, 5, "O")
        _put_mirror(rows, 4, 5, "O")
        _put_mirror(rows, 3, 6, "K")
        _put_mirror(rows, 4, 6, "K")
    else:  # pragma: no cover - internal misuse
        raise ValueError(f"Unknown tiger eye state: {eye_state}")
    return _grid(rows)


def _build_tiger() -> TemplateArtwork:
    frames = (
        AuthoredFrame("glare", _tiger_frame("open")),
        AuthoredFrame("half-blink", _tiger_frame("half")),
        AuthoredFrame("closed", _tiger_frame("closed")),
        AuthoredFrame("half-open", _tiger_frame("half")),
    )
    return TemplateArtwork(
        template_id="tiger",
        width=TEMPLATE_SIZE,
        height=TEMPLATE_SIZE,
        palette=dict(_TIGER_PALETTE),
        grid=frames[0].grid,
        visual_subject="Bold orange tiger face with cocoa stripes and glowing green eyes that glare and blink",
        rationale_note=(
            "Curated deterministic 16x16 tiger face: flat tiger orange, cocoa stripes and "
            "glowing green eyes carry the title and its Rocky III grit; a slow glare-and-blink "
            "gives the face attitude."
        ),
        notes=(
            "Authored 16x16 frames with a long glare hold and quick eyelid frames "
            "(820, 70, 130, 70 ms)."
        ),
        animation=AnimationConfig(
            type="authored",
            frame_count=4,
            frame_duration_ms=70,
            params={},
            frame_durations_ms=(820, 70, 130, 70),
        ),
        frames=frames,
    )


# ---------------------------------------------------------------------------
# Smiling star — "Twinkle Twinkle Little Star" (16x16, procedural twinkle)
# ---------------------------------------------------------------------------


_STAR_PALETTE: dict[str, RGBA] = {
    "K": (58, 40, 92, 255),      # deep plum outline and face
    "Y": (255, 210, 74, 255),    # gold
    "O": (242, 156, 46, 255),    # amber shade
    "L": (255, 238, 152, 255),   # pale highlight
    "W": (255, 252, 236, 255),   # twinkle white
    "P": (255, 150, 140, 255),   # rosy cheeks
}

_STAR_ROWS: tuple[str, ...] = (
    "................",
    ".......KK.......",
    "......KLYK......",
    "......KLYK......",
    ".....KLLYYK.....",
    ".....KLYYYK.....",
    "...KKLLYYYYKK...",
    ".KKLLYYYYYYYYKK.",
    ".KLYYYYYYYYYOOK.",
    "..KYYWKYYKWOOK..",
    "...KYKKYYKKOK...",
    "...KPYYKKYYPK...",
    "...KYYK..KYOK...",
    "..KYYK....KYOK..",
    "..KKK......KKK..",
    "................",
)


def _build_star() -> TemplateArtwork:
    for row in _STAR_ROWS:
        if len(row) != TEMPLATE_SIZE:  # pragma: no cover - curated grid check
            raise DrawingError("Curated star grid must be exactly 16x16.")
    return TemplateArtwork(
        template_id="star",
        width=TEMPLATE_SIZE,
        height=TEMPLATE_SIZE,
        palette=dict(_STAR_PALETTE),
        grid=_STAR_ROWS,
        visual_subject="Smiling five-point golden star with rosy cheeks and twinkling sparkles",
        rationale_note=(
            "Curated deterministic 16x16 star: the lullaby's title is taken literally with a "
            "chunky golden silhouette, and staggered sparkles animate the twinkle."
        ),
        notes=(
            "Hand-tuned 16x16 star with deterministic sparkle overlays that alternate between "
            "two free corners inside the transparent border."
        ),
        animation=AnimationConfig(
            type="sparkle",
            frame_count=8,
            frame_duration_ms=140,
            params={
                "points": [
                    {"x": 3, "y": 3, "phase": 0},
                    {"x": 12, "y": 3, "phase": 4},
                ],
                "color": "W",
                "duty": 0.5,
            },
        ),
    )


# ---------------------------------------------------------------------------
# Sun — "Here Comes the Sun" (16x16, authored shimmer and wink)
# ---------------------------------------------------------------------------


_SUN_PALETTE: dict[str, RGBA] = {
    "K": (76, 40, 44, 255),      # cocoa face features
    "Y": (255, 211, 78, 255),    # sun gold
    "L": (255, 240, 170, 255),   # pale gold highlight
    "O": (247, 160, 52, 255),    # amber lower-right shade
    "R": (242, 104, 64, 255),    # coral rays
    "C": (255, 126, 106, 255),   # rosy cheeks / tongue
    "W": (255, 250, 235, 255),   # eye glint
}

_SUN_DISC = {
    3: (6, 9),
    4: (4, 11),
    5: (3, 12),
    6: (3, 12),
    7: (2, 13),
    8: (2, 13),
    9: (3, 12),
    10: (3, 12),
    11: (4, 11),
    12: (6, 9),
}

_SUN_RAY_BLOCKS = (
    ((12, 2), (13, 2), (12, 3), (13, 3), (12, 4)),
    ((2, 2), (3, 2), (2, 3), (3, 3), (3, 4)),
    ((12, 11), (12, 12), (13, 12), (12, 13), (13, 13)),
    ((3, 11), (2, 12), (3, 12), (2, 13), (3, 13)),
)
_SUN_RAY_STUBS = (
    ((12, 3), (12, 4)),
    ((3, 3), (3, 4)),
    ((12, 11), (12, 12)),
    ((3, 11), (3, 12)),
)


def _sun_rays(rows: list[list[str]], state: str) -> None:
    if state == "full":
        _fill_rect(rows, 7, 1, 8, 1, "R")
        _fill_rect(rows, 7, 14, 8, 14, "R")
        _fill_rect(rows, 1, 7, 1, 8, "R")
        _fill_rect(rows, 14, 7, 14, 8, "R")
    _fill_rect(rows, 6, 2, 9, 2, "R")
    _fill_rect(rows, 6, 13, 9, 13, "R")
    _fill_rect(rows, 2, 6, 2, 9, "R")
    _fill_rect(rows, 13, 6, 13, 9, "R")
    cells = _SUN_RAY_BLOCKS if state == "full" else _SUN_RAY_STUBS
    for corner in cells:
        for x, y in corner:
            _put(rows, x, y, "R")


def _sun_disc(rows: list[list[str]]) -> None:
    for y, (x0, x1) in _SUN_DISC.items():
        _fill_rect(rows, x0, y, x1, y, "Y")
    for x, y in ((6, 3), (7, 3), (5, 4), (6, 4), (4, 5), (5, 5), (4, 6)):
        _put(rows, x, y, "L")
    for x, y in (
        (13, 8), (12, 9), (11, 10), (12, 10), (9, 11), (10, 11), (11, 11),
        (8, 12), (9, 12),
    ):
        _put(rows, x, y, "O")


def _sun_frame(ray_state: str, face_state: str) -> tuple[str, ...]:
    rows = _blank()
    _sun_rays(rows, ray_state)
    _sun_disc(rows)
    if face_state == "open":
        for ex in (5, 9):
            _fill_rect(rows, ex, 6, ex + 1, 7, "K")
        _put(rows, 5, 6, "W")
        _put(rows, 9, 6, "W")
        for x in (4, 5, 10, 11):
            _put(rows, x, 9, "C")
        for x, y in ((6, 9), (9, 9), (7, 10), (8, 10)):
            _put(rows, x, y, "K")
    else:
        # right eye open, left eye winking; open laughing mouth with tongue
        _fill_rect(rows, 9, 6, 10, 7, "K")
        _put(rows, 9, 6, "W")
        _put(rows, 5, 7, "K")
        _put(rows, 6, 7, "K")
        _put(rows, 4, 9, "C")
        _put(rows, 11, 9, "C")
        for x in (6, 7, 8, 9):
            _put(rows, x, 9, "K")
        _put(rows, 6, 10, "K")
        _put(rows, 7, 10, "C")
        _put(rows, 8, 10, "C")
        _put(rows, 9, 10, "K")
    return _grid(rows)


def _build_sun() -> TemplateArtwork:
    frames = (
        AuthoredFrame("glow", _sun_frame("full", "open")),
        AuthoredFrame("shimmer", _sun_frame("short", "open")),
        AuthoredFrame("wink", _sun_frame("short", "wink")),
        AuthoredFrame("wink-glow", _sun_frame("full", "wink")),
    )
    return TemplateArtwork(
        template_id="sun",
        width=TEMPLATE_SIZE,
        height=TEMPLATE_SIZE,
        palette=dict(_SUN_PALETTE),
        grid=frames[0].grid,
        visual_subject="Radiant golden sun with chunky coral rays, rosy cheeks, and a playful wink",
        rationale_note=(
            "Curated deterministic 16x16 sun: the song's title is taken literally as a flat "
            "gold disc with chunky coral rays, rosy cheeks and a wink; authored ray and face "
            "poses make the sun shimmer and wink."
        ),
        notes=(
            "Authored 16x16 frames with per-frame durations (620, 110, 280, 110 ms): glow, "
            "shimmer, wink, wink-glow. Rays alternate between full tabs and connected stubs so "
            "the light feels alive without scaling the whole icon."
        ),
        animation=AnimationConfig(
            type="authored",
            frame_count=4,
            frame_duration_ms=110,
            params={},
            frame_durations_ms=(620, 110, 280, 110),
        ),
        frames=frames,
    )


# ---------------------------------------------------------------------------
# Tropical fish — "Under the Sea" (16x16, authored tail flap)
# ---------------------------------------------------------------------------


_FISH_PALETTE: dict[str, RGBA] = {
    "K": (28, 40, 72, 255),      # deep navy outline
    "T": (44, 176, 196, 255),    # teal body
    "D": (26, 112, 150, 255),    # deep teal shade
    "L": (134, 232, 220, 255),   # light aqua highlight / bubbles
    "Y": (255, 214, 84, 255),    # sunny yellow fins
    "O": (250, 142, 62, 255),    # orange fin accent
    "W": (255, 250, 240, 255),   # eye white / bubble glint
    "P": (255, 128, 138, 255),   # coral cheek
}

_FISH_TAILS: dict[str, tuple[tuple[int, int, str], ...]] = {
    "center": (
        (3, 5, "Y"), (4, 5, "Y"),
        (2, 6, "Y"), (3, 6, "Y"),
        (1, 7, "Y"), (2, 7, "O"), (3, 7, "Y"),
        (1, 8, "Y"), (2, 8, "O"), (3, 8, "Y"),
        (2, 9, "Y"), (3, 9, "Y"),
        (3, 10, "Y"), (4, 10, "Y"),
    ),
    "up": (
        (2, 3, "Y"),
        (2, 4, "Y"), (3, 4, "Y"),
        (1, 5, "Y"), (2, 5, "O"), (3, 5, "Y"), (4, 5, "Y"),
        (1, 6, "Y"), (2, 6, "O"), (3, 6, "Y"),
        (2, 7, "Y"), (3, 7, "Y"),
        (3, 8, "Y"),
    ),
    "down": (
        (3, 7, "Y"),
        (2, 8, "Y"), (3, 8, "Y"),
        (1, 9, "Y"), (2, 9, "O"), (3, 9, "Y"), (4, 9, "Y"),
        (1, 10, "Y"), (2, 10, "O"), (3, 10, "Y"),
        (2, 11, "Y"), (3, 11, "Y"),
        (2, 12, "Y"),
    ),
}


def _fish_frame(tail: str) -> tuple[str, ...]:
    rows = _blank()
    # dorsal fin
    for x, y, key in (
        (8, 2, "Y"), (9, 2, "Y"), (6, 3, "Y"), (7, 3, "O"), (8, 3, "O"),
        (9, 3, "Y"), (10, 3, "Y"), (11, 3, "O"),
    ):
        _put(rows, x, y, key)
    # ventral fin
    for x, y, key in (
        (7, 12, "Y"), (8, 12, "O"), (9, 12, "O"), (10, 12, "Y"),
        (8, 13, "Y"), (9, 13, "Y"),
    ):
        _put(rows, x, y, key)

    outline = {
        4: (7, 10), 5: (5, 12), 6: (4, 13), 7: (4, 13), 8: (4, 13),
        9: (4, 13), 10: (5, 12), 11: (6, 11),
    }
    for y, (x0, x1) in outline.items():
        _fill_rect(rows, x0, y, x1, y, "K")
    fill = {
        4: (8, 9), 5: (6, 11), 6: (5, 12), 7: (5, 12), 8: (5, 12),
        9: (5, 12), 10: (6, 11),
    }
    for y, (x0, x1) in fill.items():
        _fill_rect(rows, x0, y, x1, y, "T")

    # highlight top-left, shade bottom-right, one deep stripe
    for x, y in ((6, 5), (7, 5), (5, 6), (6, 6), (5, 7), (5, 8)):
        _put(rows, x, y, "L")
    for x, y in ((8, 10), (9, 10), (10, 10), (11, 10), (12, 9), (12, 8)):
        _put(rows, x, y, "D")
    for y in (6, 7, 8, 9):
        _put(rows, 8, y, "D")

    # big glossy eye
    for x, y in ((9, 5), (10, 5), (11, 5), (9, 6), (11, 6), (9, 7), (10, 7), (11, 7)):
        _put(rows, x, y, "W")
    _put(rows, 10, 6, "W")
    _put(rows, 11, 6, "K")
    _put(rows, 10, 7, "K")
    _put(rows, 11, 7, "K")

    # coral cheek and little smile
    _put(rows, 10, 8, "P")
    _put(rows, 11, 8, "P")
    _put(rows, 11, 9, "K")
    _put(rows, 12, 9, "K")
    _put(rows, 12, 8, "K")

    # bubbles: a diamond ring with a glint plus one drifting dot
    for x, y in ((13, 1), (12, 2), (14, 2), (13, 3)):
        _put(rows, x, y, "L")
    _put(rows, 13, 2, "W")
    _put(rows, 14, 5, "L")

    for x, y, key in _FISH_TAILS[tail]:
        _put(rows, x, y, key)
    return _grid(rows)


def _build_fish() -> TemplateArtwork:
    frames = (
        AuthoredFrame("tail-center", _fish_frame("center")),
        AuthoredFrame("tail-up", _fish_frame("up")),
        AuthoredFrame("tail-center-again", _fish_frame("center")),
        AuthoredFrame("tail-down", _fish_frame("down")),
    )
    return TemplateArtwork(
        template_id="fish",
        width=TEMPLATE_SIZE,
        height=TEMPLATE_SIZE,
        palette=dict(_FISH_PALETTE),
        grid=frames[0].grid,
        visual_subject="Cheerful teal tropical fish with a big eye, coral cheek, bubbles, and a flapping golden tail",
        rationale_note=(
            "Curated deterministic 16x16 fish: a bright teal body, coral cheek, big eye and "
            "golden fins reflect the song's underwater setting; only the tail sweeps up, "
            "center, and down."
        ),
        notes=(
            "Authored 16x16 frames with per-frame durations (240, 110, 100, 110 ms); body and "
            "bubbles stay still while the golden tail flaps."
        ),
        animation=AnimationConfig(
            type="authored",
            frame_count=4,
            frame_duration_ms=110,
            params={},
            frame_durations_ms=(240, 110, 100, 110),
        ),
        frames=frames,
    )


# ---------------------------------------------------------------------------
# Sparkling eighth note — generic musical fallback (16x16, twinkle)
# ---------------------------------------------------------------------------


_NOTE_PALETTE: dict[str, RGBA] = {
    "K": (44, 32, 78, 255),      # deep indigo outline
    "P": (150, 92, 232, 255),    # violet note
    "L": (214, 184, 255, 255),   # lilac highlight
    "D": (98, 58, 180, 255),     # violet shade
    "Y": (255, 206, 86, 255),    # golden flag
    "O": (240, 142, 60, 255),    # golden shade
    "W": (255, 250, 235, 255),   # twinkle sparkles
}


def _build_note() -> TemplateArtwork:
    rows = _blank()
    # stem (head is drawn over its base)
    for y in range(3, 10):
        _put(rows, 9, y, "P")
        _put(rows, 10, y, "K")
    _put(rows, 9, 3, "K")
    # golden flag curling off the stem
    for x, y, key in (
        (10, 2, "Y"), (11, 2, "Y"), (12, 2, "O"),
        (10, 3, "Y"), (11, 3, "Y"), (12, 3, "Y"), (13, 3, "O"),
        (11, 4, "Y"), (12, 4, "Y"), (13, 4, "O"),
        (12, 5, "Y"), (13, 5, "O"),
    ):
        _put(rows, x, y, key)
    # plum note head (ellipses sampled on pixel centres)
    def ellipse(cx: int, cy: int, rx: int, ry: int, key: str) -> None:
        rx_f, ry_f = rx + 0.5, ry + 0.5
        for y in range(cy - ry, cy + ry + 1):
            for x in range(cx - rx, cx + rx + 1):
                dx = (x - cx) / rx_f
                dy = (y - cy) / ry_f
                if dx * dx + dy * dy <= 1.0:
                    _put(rows, x, y, key)

    ellipse(6, 11, 3, 2, "K")
    ellipse(6, 11, 2, 1, "P")
    _put(rows, 5, 10, "L")
    _put(rows, 4, 11, "L")
    _put(rows, 7, 12, "D")
    _put(rows, 8, 11, "D")

    return TemplateArtwork(
        template_id="note",
        width=TEMPLATE_SIZE,
        height=TEMPLATE_SIZE,
        palette=dict(_NOTE_PALETTE),
        grid=_grid(rows),
        visual_subject="Plump violet eighth note with a golden flag and twinkling white sparkles",
        rationale_note=(
            "Curated deterministic musical fallback: a plump violet eighth note with a golden "
            "flag and twinkling sparkles when no title keyword matches a curated template."
        ),
        notes=(
            "Static 16x16 emblem with deterministic sparkle overlays and per-frame durations "
            "(360, 110, 110, 110 ms per twinkle half)."
        ),
        animation=AnimationConfig(
            type="sparkle",
            frame_count=8,
            frame_duration_ms=110,
            params={
                "points": [
                    {"x": 3, "y": 3, "phase": 0},
                    {"x": 13, "y": 9, "phase": 4},
                ],
                "color": "W",
                "duty": 0.5,
            },
            frame_durations_ms=(360, 110, 110, 110, 360, 110, 110, 110),
        ),
    )
