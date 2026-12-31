"""Curated deterministic sprite templates built with procedural drawing helpers.

Each template returns a complete design: palette, pixel grid, subject metadata,
and the animation configuration that suits the subject. Templates are static,
reviewed designs; only parameters such as canvas size and palette are reusable
building blocks for new templates.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from .drawing import PixelCanvas
from .models import RGBA, AnimationConfig

TEMPLATE_IDS = ("tiger", "star", "sun", "fish", "note")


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


def _mirror_x(width: int, x: int) -> int:
    return width - 1 - x


def _grid_from_rows(rows: tuple[str, ...], width: int, height: int) -> tuple[str, ...]:
    if len(rows) != height or any(len(row) != width for row in rows):
        raise ValueError(f"Curated template grid must be exactly {width}x{height}.")
    return rows


# ---------------------------------------------------------------------------
# Tiger head — "Eye of the Tiger" (32x32, horizontal sway)
# ---------------------------------------------------------------------------


def _build_tiger() -> TemplateArtwork:
    width = height = 32
    palette: dict[str, RGBA] = {
        "K": (34, 24, 34, 255),  # outline and stripes
        "O": (242, 140, 44, 255),  # main orange
        "D": (201, 95, 34, 255),  # shadow orange
        "L": (252, 192, 88, 255),  # highlight orange
        "C": (255, 238, 204, 255),  # cream muzzle
        "S": (230, 196, 150, 255),  # cream shadow
        "W": (255, 250, 240, 255),  # white glints
        "G": (150, 228, 86, 255),  # glowing green iris
        "R": (226, 88, 86, 255),  # nose and inner ears
    }
    c = PixelCanvas(width, height)

    # Ears (behind the head).
    c.fill_polygon([(4, 10), (6, 3), (12, 6)], "K")
    c.fill_polygon([(27, 10), (25, 3), (19, 6)], "K")
    c.fill_polygon([(5, 9), (7, 5), (10, 7)], "O")
    c.fill_polygon([(26, 9), (24, 5), (21, 7)], "O")
    c.fill_polygon([(7, 8), (8, 6), (9, 7)], "R")
    c.fill_polygon([(24, 8), (23, 6), (22, 7)], "R")

    # Cheek ruff tufts (behind the head circle).
    for pts in (
        [(6, 15), (4, 17), (6, 18)],
        [(5, 18), (3, 20), (6, 21)],
        [(6, 21), (4, 23), (8, 23)],
    ):
        c.fill_polygon(pts, "K")
        c.fill_polygon([(pts[0][0] + 1, pts[0][1]), (pts[1][0] + 1, pts[1][1]), (pts[2][0], pts[2][1])], "O")
    for pts in (
        [(25, 15), (27, 17), (25, 18)],
        [(26, 18), (28, 20), (25, 21)],
        [(25, 21), (27, 23), (23, 23)],
    ):
        c.fill_polygon(pts, "K")
        c.fill_polygon([(pts[0][0] - 1, pts[0][1]), (pts[1][0] - 1, pts[1][1]), (pts[2][0], pts[2][1])], "O")

    # Head silhouette and orange fill, symmetric about the canvas centre.
    for cx in (15, 16):
        c.fill_ellipse(cx, 16, 10, 10, "K")
    for cx in (15, 16):
        c.fill_ellipse(cx, 16, 9, 9, "O")

    # Cel shading: warm highlight upper-left, deeper orange lower-right.
    for x, y in ((10, 9), (11, 8), (12, 8), (13, 7), (9, 10), (10, 10)):
        if c.get(x, y) == "O":
            c.set(x, y, "L")
    for x, y in ((23, 21), (24, 20), (24, 19), (22, 23), (23, 22), (25, 18), (25, 17), (25, 16)):
        if c.get(x, y) == "O":
            c.set(x, y, "D")

    # Side stripes, mirrored.
    left_stripes = (
        (6, 11, 8, 11),
        (5, 13, 7, 13),
        (5, 15, 7, 15),
        (4, 17, 6, 17),
        (4, 19, 6, 19),
        (4, 21, 5, 21),
    )
    for x0, y0, x1, y1 in left_stripes:
        c.draw_line(x0, y0, x1, y1, "K")
        c.draw_line(_mirror_x(width, x1), y1, _mirror_x(width, x0), y0, "K")

    # Forehead "王" stripes.
    for y in range(6, 11):
        c.set(15, y, "K")
        c.set(16, y, "K")
    for x in range(12, 15):
        c.set(x, 7, "K")
        c.set(_mirror_x(width, x), 7, "K")
    for x in range(11, 14):
        c.set(x, 9, "K")
        c.set(_mirror_x(width, x), 9, "K")
    # Brow strokes flanking the forehead mark.
    for x0, y0, x1, y1 in ((8, 9, 10, 10), (7, 10, 8, 11)):
        c.draw_line(x0, y0, x1, y1, "K")
        c.draw_line(_mirror_x(width, x1), y1, _mirror_x(width, x0), y0, "K")

    # Glowing green eyes with heavy brows.
    eyes = (
        # (left-eye pixel run, fill key)
        ((8, 11), (9, 11), "K"),
        ((10, 11), (12, 11), "K"),
        ((8, 12), (8, 12), "K"),
        ((9, 12), (11, 12), "G"),
        ((12, 12), (12, 12), "K"),
        ((9, 13), (9, 13), "K"),
        ((10, 13), (10, 13), "W"),
        ((11, 13), (11, 13), "G"),
        ((12, 13), (12, 13), "K"),
    )
    for (x0, y0), (x1, y1), key in eyes:
        c.fill_rect(x0, y0, x1, y1, key)
        c.fill_rect(_mirror_x(width, x1), y0, _mirror_x(width, x0), y1, key)

    # Muzzle.
    for cx in (15, 16):
        c.fill_ellipse(cx, 21, 6, 5, "K")
    for cx in (15, 16):
        c.fill_ellipse(cx, 21, 5, 4, "C")
    # Soft shading at the bottom of the muzzle.
    for x, y in ((13, 24), (14, 25), (15, 25), (16, 25), (17, 25), (18, 24)):
        c.set(x, y, "S")

    # Nose (rounded triangle).
    c.fill_rect(14, 17, 17, 17, "K")
    c.fill_rect(13, 18, 13, 18, "K")
    c.fill_rect(18, 18, 18, 18, "K")
    c.fill_rect(14, 18, 17, 18, "R")
    c.fill_rect(14, 19, 14, 19, "K")
    c.fill_rect(17, 19, 17, 19, "K")
    c.fill_rect(15, 19, 16, 19, "R")
    c.fill_rect(15, 20, 16, 20, "K")

    # Mouth: split philtrum with a wide feline smile and white fangs.
    c.set(15, 21, "K")
    c.set(16, 21, "K")
    for x, y in ((14, 22), (15, 22), (16, 22), (17, 22)):
        c.set(x, y, "K")
    for x, y in ((13, 23), (18, 23)):
        c.set(x, y, "K")
    for x, y in ((12, 22), (19, 22)):
        c.set(x, y, "K")
    # Fangs.
    for x in (12, 19):
        c.set(x, 23, "W")
        c.set(x, 24, "W")

    return TemplateArtwork(
        template_id="tiger",
        width=width,
        height=height,
        palette=palette,
        grid=c.rows(),
        visual_subject="Front-facing tiger head with glowing green eyes and bold black stripes",
        rationale_note=(
            "Curated deterministic tiger template: the 32x32 head uses the title's tiger imagery "
            "and the song's Rocky III boxing association through a boxer's side-to-side sway."
        ),
        notes=(
            "Procedurally drawn with PixelCanvas helpers; palette and grid are fixed so the asset "
            "is reproducible without AI or network access."
        ),
        animation=AnimationConfig(type="sway", frame_count=8, frame_duration_ms=90, params={"amplitude": 2}),
    )


# ---------------------------------------------------------------------------
# Smiling star — "Twinkle Twinkle Little Star" (16x16, sparkle)
# ---------------------------------------------------------------------------


def _build_star() -> TemplateArtwork:
    width = height = 16
    palette: dict[str, RGBA] = {
        "K": (58, 40, 92, 255),  # deep plum outline and face
        "Y": (255, 210, 74, 255),  # gold
        "O": (242, 156, 46, 255),  # amber shade
        "L": (255, 238, 152, 255),  # pale highlight
        "W": (255, 252, 236, 255),  # twinkle white
        "P": (255, 150, 140, 255),  # rosy cheeks
    }
    # Hand-tuned symmetric five-point star for the 16x16 canvas: a chunky
    # silhouette with a clean three-row face. L = highlight, O = shade.
    grid = _grid_from_rows(
        (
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
        ),
        width,
        height,
    )

    return TemplateArtwork(
        template_id="star",
        width=width,
        height=height,
        palette=palette,
        grid=grid,
        visual_subject="Smiling five-point golden star with rosy cheeks and twinkling sparkles",
        rationale_note=(
            "Curated deterministic 16x16 star template: the lullaby's title is taken literally, "
            "and staggered diamond sparkles animate the twinkle."
        ),
        notes=(
            "Smallest supported canvas example; sparkles are deterministic overlays that stay "
            "inside the transparent border."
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
# Sun — "Here Comes the Sun" (32x32, pulse)
# ---------------------------------------------------------------------------


def _build_sun() -> TemplateArtwork:
    width = height = 32
    palette: dict[str, RGBA] = {
        "K": (92, 42, 34, 255),  # warm deep outline
        "Y": (255, 214, 78, 255),  # sun yellow
        "O": (249, 152, 52, 255),  # warm orange
        "R": (236, 104, 56, 255),  # ray orange-red
        "L": (255, 242, 168, 255),  # pale highlight
        "P": (255, 132, 104, 255),  # cheeks
    }
    c = PixelCanvas(width, height)

    # Cardinal rays (outlined rounded rays drawn under the disc).
    def ray(x0: int, y0: int, x1: int, y1: int) -> None:
        c.fill_rect(x0, y0, x1, y1, "K")

    # North, South, West, East outer blocks.
    ray(13, 3, 18, 9)
    ray(13, 22, 18, 28)
    ray(3, 13, 9, 18)
    ray(22, 13, 28, 18)
    for x0, y0, x1, y1 in ((13, 3, 18, 9), (13, 22, 18, 28), (3, 13, 9, 18), (22, 13, 28, 18)):
        c.fill_rect(x0 + 1, y0 + 1, x1 - 1, y1 - 1, "R")
    # Rounded ray tips.
    c.set(13, 3, ".")
    c.set(18, 3, ".")
    c.set(13, 28, ".")
    c.set(18, 28, ".")
    c.set(3, 13, ".")
    c.set(3, 18, ".")
    c.set(28, 13, ".")
    c.set(28, 18, ".")

    # Diagonal rays: compact rounded ray tiles tucked under the disc.
    for bx, by in ((20, 4), (7, 4), (7, 23), (20, 23)):
        c.fill_rect(bx, by, bx + 4, by + 4, "K")
        c.fill_rect(bx + 1, by + 1, bx + 3, by + 3, "R")
        for corner_x, corner_y in (
            (bx, by),
            (bx + 4, by),
            (bx, by + 4),
            (bx + 4, by + 4),
        ):
            c.erase(corner_x, corner_y)

    # Sun disc (four overlapping circles give a symmetric 15x15 body).
    for cx, cy in ((15, 15), (16, 15), (15, 16), (16, 16)):
        c.fill_ellipse(cx, cy, 9, 9, "K")
    for cx, cy in ((15, 15), (16, 15), (15, 16), (16, 16)):
        c.fill_ellipse(cx, cy, 8, 8, "Y")

    # Lower-right amber shading, upper-left pale highlight.
    for y in range(8, 25):
        for x in range(8, 25):
            if c.get(x, y) == "Y":
                dx, dy = x - 15.5, y - 15.5
                if dx + dy > 10.5:
                    c.set(x, y, "O")
                elif dx + dy < -12.5:
                    c.set(x, y, "L")

    # Face: closed happy eyes, rosy cheeks, gentle smile.
    for x, y in ((10, 15), (11, 14), (12, 15), (19, 15), (20, 14), (21, 15)):
        c.set(x, y, "K")
    for x, y in ((9, 18), (10, 18), (21, 18), (22, 18)):
        c.set(x, y, "P")
    for x, y in ((13, 19), (14, 20), (15, 20), (16, 20), (17, 20), (18, 19)):
        c.set(x, y, "K")
    c.set(14, 21, "P")
    c.set(17, 21, "P")

    return TemplateArtwork(
        template_id="sun",
        width=width,
        height=height,
        palette=palette,
        grid=c.rows(),
        visual_subject="Warm orange-and-gold sun with a calm smiling face and chunky rays",
        rationale_note=(
            "Curated deterministic sun template: the Beatles song's title is taken literally "
            "with a bright retro palette; a gentle nearest-neighbour pulse makes the rays breathe."
        ),
        notes="Pulse uses integer nearest-neighbour sampling about the canvas centre; no blur or antialiasing.",
        animation=AnimationConfig(type="pulse", frame_count=8, frame_duration_ms=110, params={"amount_percent": 6}),
    )


# ---------------------------------------------------------------------------
# Tropical fish — "Under the Sea" (32x32, sway)
# ---------------------------------------------------------------------------


def _build_fish() -> TemplateArtwork:
    width = height = 32
    palette: dict[str, RGBA] = {
        "K": (22, 34, 62, 255),  # deep navy outline
        "T": (40, 174, 194, 255),  # teal body
        "D": (26, 112, 150, 255),  # deep teal shade/stripes
        "L": (134, 232, 220, 255),  # light aqua highlight
        "Y": (255, 214, 84, 255),  # sunny yellow fins
        "O": (250, 142, 62, 255),  # orange fin shade
        "W": (255, 250, 240, 255),  # white eye glint
        "P": (255, 128, 138, 255),  # coral cheek/fin accent
        "U": (162, 226, 250, 255),  # pale bubble blue
    }
    c = PixelCanvas(width, height)

    # Forked tail: two leaf-shaped lobes meeting under the body.
    c.fill_polygon([(11, 12), (8, 6), (4, 7), (5, 11), (8, 16)], "K")
    c.fill_polygon([(11, 20), (8, 26), (4, 25), (5, 21), (8, 16)], "K")
    c.fill_polygon([(10, 12), (8, 9), (6, 9), (7, 12), (9, 15)], "Y")
    c.fill_polygon([(10, 20), (8, 23), (6, 23), (7, 20), (9, 17)], "Y")
    c.draw_line(7, 11, 9, 13, "O")
    c.draw_line(7, 21, 9, 19, "O")

    # Dorsal fin sweeping back from the top of the body.
    c.fill_polygon([(11, 12), (13, 7), (17, 5), (21, 7), (23, 12)], "K")
    c.fill_polygon([(13, 11), (15, 8), (17, 7), (20, 8), (21, 11)], "Y")
    c.draw_line(16, 10, 17, 8, "O")
    c.draw_line(19, 10, 18, 8, "O")

    # Ventral fin.
    c.fill_polygon([(14, 21), (15, 26), (18, 27), (21, 26), (21, 21)], "K")
    c.fill_polygon([(16, 22), (16, 25), (18, 26), (20, 25), (20, 22)], "Y")
    c.draw_line(18, 23, 18, 25, "O")

    # Body.
    c.fill_ellipse(17, 16, 9, 7, "K")
    c.fill_ellipse(17, 16, 8, 6, "T")

    # Two deep-teal bands clipped to the teal body.
    for x0, x1 in ((12, 13), (16, 17)):
        for y in range(10, 23):
            for x in range(x0, x1 + 1):
                if c.get(x, y) == "T":
                    c.set(x, y, "D")

    # Light aqua top highlight and deeper lower shading.
    for x, y in ((15, 10), (16, 10), (13, 11), (14, 11), (11, 12), (12, 12), (10, 13), (10, 14), (11, 15)):
        if c.get(x, y) == "T":
            c.set(x, y, "L")
    for x, y in ((22, 19), (23, 20), (22, 20), (21, 21), (20, 21), (19, 22), (18, 22), (17, 22), (16, 21), (15, 21), (24, 18)):
        if c.get(x, y) == "T":
            c.set(x, y, "D")

    # Big glossy eye near the front.
    for x, y in (
        (19, 11), (20, 11), (21, 11),
        (18, 12), (19, 12), (20, 12), (22, 12),
        (18, 13), (19, 13), (22, 13),
        (19, 14), (20, 14), (21, 14),
    ):
        c.set(x, y, "W")
    for x, y in ((21, 12), (20, 13), (21, 13)):
        c.set(x, y, "K")

    # Coral cheek and a small smile.
    for x, y in ((21, 16), (22, 16), (21, 17)):
        if c.get(x, y) in ("T", "D"):
            c.set(x, y, "P")
    for x, y in ((22, 19), (23, 20), (24, 19)):
        c.set(x, y, "K")

    # Bubbles drifting up and to the right.
    for x, y in ((26, 5), (25, 6), (27, 6), (26, 7)):
        c.set(x, y, "U")
    c.set(26, 6, "W")
    c.set(28, 10, "U")
    c.set(28, 12, "U")

    return TemplateArtwork(
        template_id="fish",
        width=width,
        height=height,
        palette=palette,
        grid=c.rows(),
        visual_subject="Cheerful teal tropical fish with sunny yellow fins, coral cheek, and rising bubbles",
        rationale_note=(
            "Curated deterministic tropical-fish template: it reflects the underwater setting of "
            "'Under the Sea' without depicting or claiming any specific film character."
        ),
        notes="Side-to-side sway uses integer pixel offsets and keeps one transparent pixel of margin at every extreme.",
        animation=AnimationConfig(type="sway", frame_count=8, frame_duration_ms=100, params={"amplitude": 2}),
    )


# ---------------------------------------------------------------------------
# Sparkling beamed notes — generic musical fallback (32x32, bob)
# ---------------------------------------------------------------------------


def _build_note() -> TemplateArtwork:
    width = height = 32
    palette: dict[str, RGBA] = {
        "K": (38, 28, 70, 255),  # deep indigo outline
        "P": (150, 92, 240, 255),  # violet note body
        "L": (208, 172, 255, 255),  # lavender highlight
        "D": (98, 58, 180, 255),  # deep violet shade
        "Y": (255, 206, 86, 255),  # golden beam
        "O": (240, 144, 60, 255),  # beam shade
        "W": (255, 250, 235, 255),  # white sparkle
        "C": (96, 212, 232, 255),  # cyan sparkle accent
    }
    c = PixelCanvas(width, height)

    # Stems.
    c.fill_rect(14, 10, 16, 22, "K")
    c.fill_rect(15, 11, 15, 21, "P")
    c.fill_rect(25, 6, 27, 18, "K")
    c.fill_rect(26, 7, 26, 17, "P")

    # Slanted beam.
    c.fill_polygon([(14, 8), (27, 4), (27, 10), (14, 14)], "K")
    c.fill_polygon([(15, 10), (26, 6), (26, 9), (15, 13)], "Y")
    c.fill_rect(16, 12, 25, 12, "O")

    # Note heads.
    for cx, cy in ((11, 23), (22, 20)):
        c.fill_ellipse(cx, cy, 5, 4, "K")
        c.fill_ellipse(cx, cy, 4, 3, "P")
        for x, y in ((cx - 3, cy - 2), (cx - 2, cy - 2), (cx - 3, cy - 1), (cx - 2, cy - 1), (cx - 1, cy - 1)):
            if c.get(x, y) == "P":
                c.set(x, y, "L")
        for x, y in ((cx + 2, cy + 1), (cx + 3, cy), (cx + 1, cy + 2), (cx + 2, cy + 2), (cx, cy + 2)):
            if c.get(x, y) == "P":
                c.set(x, y, "D")

    # Sparkle accents (static).
    for x, y in ((7, 6), (8, 6), (6, 7), (7, 7), (8, 7), (7, 8)):
        c.set(x, y, "W")
    for x, y in ((7, 6), (7, 8), (6, 7), (8, 7)):
        c.set(x, y, "W")
    for x, y in ((25, 26), (24, 27), (25, 27), (26, 27), (25, 28)):
        c.set(x, y, "C")
    c.set(25, 27, "W")
    c.set(29, 20, "C")
    c.set(4, 15, "C")

    return TemplateArtwork(
        template_id="note",
        width=width,
        height=height,
        palette=palette,
        grid=c.rows(),
        visual_subject="Glowing violet beamed eighth notes beneath a golden beam with tiny sparkles",
        rationale_note=(
            "Curated deterministic musical fallback: when a title suggests no concrete template, "
            "the planner selects a distinctive musical emblem rather than inventing associations."
        ),
        notes="Fallback template for songs without a keyword-matched curated design.",
        animation=AnimationConfig(type="bob", frame_count=8, frame_duration_ms=90, params={"amplitude": 2}),
    )
