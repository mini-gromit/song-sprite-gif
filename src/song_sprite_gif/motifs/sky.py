"""Sky, weather, and celestial motifs."""

from __future__ import annotations

from .base import (
    MotifArtwork,
    blank,
    combine,
    draw_pixels,
    mirror,
    motif,
    paint_ellipse,
    paint_ring,
    put,
    replace_pixels,
    rows,
    shift_grid,
    tighten,
)

# ---------------------------------------------------------------------------
# Sunrise - "Here Comes the Sun" (environment / sun_rise)
# ---------------------------------------------------------------------------

_SUNRISE_PALETTE = {
    "Y": (255, 206, 74, 255),
    "L": (255, 240, 168, 255),
    "O": (236, 148, 48, 255),
    "R": (242, 108, 76, 255),
    "B": (64, 148, 208, 255),
    "D": (38, 98, 166, 255),
    "T": (134, 220, 224, 255),
}

_SEA_A = [
    ".BTTBBBBBBBBTBB.",
    ".BBBTTBBBBBBBBB.",
    ".BBBBBBBBTTBBBB.",
    ".BBBBBBBBBBBBBB.",
    ".TTBBBBBBBBBBTT.",
]


def _sunrise_sea(shifted: bool = False) -> list[str]:
    sea = list(_SEA_A)
    if shifted:
        sea[0] = ".BBTBBBBBBBTBBB."
        sea[1] = ".BBBBTTBBBBBBBB."
        sea[2] = ".BBBBBBBBBTBBBB."
        sea[4] = ".BBTBBBBBBBBTBB."
    sea.append("." * 16)
    return sea


def _sunrise_low() -> tuple[str, ...]:
    sky = [
        "................",
        "................",
        "................",
        "................",
        "...R........R...",
        "....R......R....",
        "................",
        ".....R....R.....",
        "................",
        "......OYYO......",
    ]
    return rows(*sky, *_sunrise_sea())


def _sunrise_half(name: str, shifted: bool) -> tuple[str, ...]:
    sky = [
        "................",
        "................",
        "................",
        "...R........R...",
        "....R......R....",
        "......YYYY......",
        ".....YLLYYY.....",
        ".R..YYLYYYYO..R.",
        "....YLLYYYYO....",
        "....YYLYYYYO....",
    ]
    return rows(*sky, *_sunrise_sea(shifted))


def _sunrise_full(shimmer: bool) -> tuple[str, ...]:
    if shimmer:
        rays = [
            "................",
            "................",
            "..R...YYYY...R..",
            "...R.YLLYYY.R...",
            ".....YYLLYYYY...",
            ".....YLLYYYYY...",
            "..R..YLLYYYYO...",
            ".....YYLYYYYO...",
            ".....YYYYYYO....",
            "......YYYO......",
        ]
    else:
        rays = [
            "................",
            ".......RR.......",
            "..R...YYYY...R..",
            "...R.YLLYYY.R...",
            "..R.YYLLYYYY.R..",
            ".....YLLYYYYY...",
            ".R..YLLYYYYO..R.",
            ".....YYLYYYYO...",
            ".....YYYYYYO....",
            "......YYYO......",
        ]
    # Note: rays use 10 sky rows (rows 0-9); sea starts at row 10.
    return rows(*rays, *_sunrise_sea(shimmer))


def _build_sunrise() -> MotifArtwork:
    return motif(
        "sunrise",
        palette=_SUNRISE_PALETTE,
        poses=(
            ("first-light", _sunrise_low()),
            ("half-risen", _sunrise_half("half-risen", False)),
            ("full-rise", _sunrise_full(False)),
            ("ray-shimmer", _sunrise_full(True)),
            ("half-setting", _sunrise_half("half-setting", True)),
        ),
        durations=(140, 180, 460, 170, 170),
        visual_subject="Golden sun rising over a banded ocean horizon with coral rays",
        action="The sun climbs from the horizon, flares its coral rays, then settles halfway back",
        rationale_note=(
            "Literal sunrise imagery from the title: a warm gold disc with coral rays rises "
            "over rolling blue waves, showing the sun arriving rather than twinkling in place."
        ),
        notes=(
            "Five authored 16x16 poses: first light, half risen, full rise, ray shimmer, half "
            "setting; waves shift between states so the sea moves with the sun."
        ),
        category="environment",
        family="environment",
        primary="sun_rise",
        secondary="ray_shimmer",
        environment="ocean_waves",
        direction="up",
        loop="ping_pong",
        sequence="first light -> half risen -> full rise -> ray shimmer -> half setting -> loop",
        keywords=("sunrise", "sunlight", "dawn", "morning", "horizon"),
        phrases=("here comes the sun", "rising sun", "sun comes up"),
        composition="Horizon on the lower third; sun centred with rays using the upper corners; waves anchor the bottom.",
        palette_description="gold and pale-gold sun, amber shade, coral rays, three ocean blues with aqua wave highlights",
        environment_description="Banded ocean surface with shifting aqua wave crests",
    )


# ---------------------------------------------------------------------------
# Cloud with sun - "Mr. Blue Sky" (weather / cloud_drift + blink)
# ---------------------------------------------------------------------------

_CLOUD_SUN_PALETTE = {
    "C": (126, 196, 246, 255),
    "L": (216, 240, 255, 255),
    "D": (54, 84, 160, 255),
    "K": (36, 44, 84, 255),
    "W": (255, 252, 240, 255),
    "O": (255, 158, 124, 255),
    "Y": (255, 210, 84, 255),
    "A": (255, 244, 180, 255),
    "R": (244, 138, 84, 255),
}


def _cloud_sun_layer(face: str) -> list[list[str]]:
    grid = blank()
    # Cloud body x2..13, rows 4..10 with rounded bumps.
    body_spans = {
        4: (4, 9),
        5: (3, 11),
        6: (2, 13),
        7: (2, 13),
        8: (2, 13),
        9: (3, 12),
        10: (4, 11),
    }
    for y, (x0, x1) in body_spans.items():
        for x in range(x0, x1 + 1):
            put(grid, x, y, "C")
    for x, y in ((4, 4), (5, 4), (3, 5), (4, 5), (2, 6), (3, 6), (2, 7), (3, 7)):
        put(grid, x, y, "L")
    for x, y in ((12, 7), (13, 7), (12, 8), (13, 8), (12, 9), (11, 9), (4, 10), (5, 10), (6, 10), (7, 10), (8, 10), (9, 10), (10, 10), (11, 10)):
        put(grid, x, y, "D")
    # Face
    for x in (4, 10):
        put(grid, x, 7, "W")
    if face == "open":
        for x in (4, 5, 10, 11):
            put(grid, x, 7, "W" if x in (4, 10) else "K")
            put(grid, x, 8, "K")
        put(grid, 5, 7, "K")
        put(grid, 11, 7, "K")
        put(grid, 4, 7, "W")
        put(grid, 10, 7, "W")
    elif face == "wink":
        put(grid, 4, 7, "W")
        put(grid, 5, 7, "K")
        put(grid, 4, 8, "K")
        put(grid, 5, 8, "K")
        put(grid, 10, 8, "K")
        put(grid, 11, 8, "K")
    else:  # closed blink
        for x in (4, 5, 10, 11):
            put(grid, x, 8, "K")
    for x, y in ((3, 9), (12, 9)):
        put(grid, x, y, "O")
    for x in (7, 8):
        put(grid, x, 9, "K")
    if face == "wink":
        put(grid, 7, 10, "K")
    return grid


def _cloud_sun_sun_layer() -> tuple[str, ...]:
    grid = blank()
    for x, y in (
        (4, 2), (5, 2), (6, 2), (7, 2), (8, 2),
        (4, 3), (5, 3), (6, 3), (7, 3), (8, 3), (9, 3),
        (5, 1), (6, 1), (7, 1),
    ):
        put(grid, x, y, "Y")
    for x, y in ((5, 1), (6, 1), (5, 2), (6, 2), (4, 2), (5, 3)):
        put(grid, x, y, "A")
    for x, y in ((2, 2), (11, 2), (3, 1), (10, 1), (2, 4), (11, 4)):
        # Keep rays inside the safe area.
        if 0 < x < 15 and 0 < y < 15:
            put(grid, x, y, "R")
    return tighten(grid)


def _cloud_sun_frame(dx: int, face: str) -> tuple[str, ...]:
    sun = _cloud_sun_sun_layer()
    cloud = shift_grid(tighten(_cloud_sun_layer(face)), dx, 0)
    return combine(sun, cloud)


def _build_cloud_sun() -> MotifArtwork:
    return motif(
        "cloud_sun",
        palette=_CLOUD_SUN_PALETTE,
        poses=(
            ("breeze-left", _cloud_sun_frame(-1, "open")),
            ("center", _cloud_sun_frame(0, "open")),
            ("breeze-right", _cloud_sun_frame(1, "open")),
            ("wink-right", _cloud_sun_frame(1, "wink")),
            ("settle-blink", _cloud_sun_frame(0, "closed")),
        ),
        durations=(220, 200, 240, 180, 120),
        visual_subject="Smiling sky-blue cloud drifting past a small golden sun with coral rays",
        action="The cloud drifts left and right across the sun, then winks and blinks",
        rationale_note=(
            "The title's bright blue sky becomes a cheerful blue cloud with a face; a small sun "
            "peeks from behind while the cloud actually drifts instead of just pulsing."
        ),
        notes=(
            "Authored 16x16 poses: the sun layer stays anchored while the cloud layer shifts "
            "left/center/right, then winks and blinks close."
        ),
        category="weather",
        family="environment",
        primary="cloud_drift",
        secondary="blink_wink",
        direction="horizontal",
        loop="seamless",
        sequence="breeze left -> centre -> breeze right -> wink right -> settle blink -> loop",
        keywords=("cloud", "clouds", "sky", "blue sky", "weather", "breeze"),
        phrases=("mr blue sky", "blue sky", "cloud with sun"),
        composition="Small sun anchored upper-left; wide cloud fills the middle and lower canvas with an oversized face.",
        palette_description="sky-blue cloud with pale highlights and indigo lower shade, gold sun, coral rays, warm cheek accents",
        environment_description="The cloud layer drifts horizontally while the sun stays fixed behind it",
    )


# ---------------------------------------------------------------------------
# Crescent moon - lullaby / night (ambient / moon_sway + cloud drift)
# ---------------------------------------------------------------------------

_MOON_PALETTE = {
    "Y": (255, 214, 96, 255),
    "L": (255, 242, 178, 255),
    "O": (230, 156, 62, 255),
    "K": (44, 44, 88, 255),
    "C": (208, 218, 250, 255),
    "W": (248, 248, 255, 255),
    "D": (136, 150, 214, 255),
    "P": (255, 164, 158, 255),
    "S": (255, 250, 226, 255),
}


def _moon_piece(dx: int) -> list[list[str]]:
    grid = blank()
    # Thick crescent opening to the upper right.
    paint_ellipse(grid, 6.5 + dx, 6.5, 4.5, 4.5, "Y")
    paint_ellipse(grid, 9.5 + dx, 4.5, 3.5, 3.5, ".")
    for x, y in ((5, 2), (4, 3), (3, 4), (3, 5), (2, 6), (2, 7)):
        xx = x + dx
        if 0 < xx < 15 and grid[y][xx] != ".":
            grid[y][xx] = "L"
    for x, y in ((9, 9), (10, 9), (8, 10), (9, 10), (10, 10), (7, 11), (8, 11)):
        xx = x + dx
        if 0 < xx < 15 and grid[y][xx] != ".":
            grid[y][xx] = "O"
    # Sleeping face on the thick left limb.
    for x, y, key in (
        (3, 7, "K"), (4, 7, "K"),
        (3, 8, "P"),
        (4, 9, "K"), (5, 10, "K"), (6, 10, "K"),
    ):
        xx = x + dx
        if 0 < xx < 15:
            grid[y][xx] = key
    return grid


def _moon_cloud(dx: int) -> list[list[str]]:
    grid = blank()
    spans = {11: (4, 8), 12: (2, 11), 13: (2, 13), 14: (3, 12)}
    for y, (x0, x1) in spans.items():
        for x in range(x0 + dx, x1 + dx + 1):
            if 0 < x < 15:
                put(grid, x, y, "C")
    for x, y in ((4, 11), (5, 11), (3, 12), (4, 12), (2, 13), (3, 13)):
        xx = x + dx
        if 0 < xx < 15:
            grid[y][xx] = "W"
    for x, y in ((11, 12), (10, 13), (11, 13), (12, 13), (10, 14), (11, 14), (12, 14), (8, 14), (9, 14), (4, 14), (5, 14), (6, 14), (7, 14), (3, 14), (13, 13), (12, 14)):
        xx = x + dx
        if 0 < xx < 15:
            grid[y][xx] = "D"
    # Restore rounded cloud top pixels after shading.
    for x, y in ((6, 11), (7, 11), (8, 11)):
        xx = x + dx
        if 0 < xx < 15:
            grid[y][xx] = "C"
    return grid


def _moon_frame(moon_dx: int, cloud_dx: int, star: bool) -> tuple[str, ...]:
    grid = blank()
    for layer in (_moon_cloud(cloud_dx), _moon_piece(moon_dx)):
        for y, row in enumerate(layer):
            for x, ch in enumerate(row):
                if ch != ".":
                    grid[y][x] = ch
    if star:
        for x, y in ((12, 2), (11, 3), (13, 3), (12, 4)):
            if grid[y][x] == ".":
                grid[y][x] = "S"
    return tighten(grid)


def _build_moon() -> MotifArtwork:
    return motif(
                "moon",
                palette=_MOON_PALETTE,
                poses=(
                    ("rest-left", _moon_frame(-1, 0, True)),
                    ("center", _moon_frame(0, 0, True)),
                    ("rest-right", _moon_frame(1, 0, True)),
                    ("cloud-drift", _moon_frame(1, 1, False)),
                    ("center-return", _moon_frame(0, 0, True)),
                ),
                durations=(320, 180, 180, 220, 180),
                visual_subject="Sleeping golden crescent moon with a rosy cheek resting over a soft periwinkle cloud",
                action="The crescent moon rocks gently while the cloud drifts and a single star glints",
                rationale_note=(
                    "A quiet crescent moon with a closed eye and rosy cheek gives the lullaby a calm "
                    "centre; gentle side-to-side rocking and a drifting cloud communicate sleep."
                ),
                notes=(
                    "Authored 16x16 poses: the crescent moon shifts left, centre, right while the "
                    "cloud drifts under it; one small star glints on the resting poses."
                ),
                category="celestial",
                family="ambient",
                primary="moon_sway",
                secondary="star_glint",
                environment="cloud_drift",
                direction="horizontal",
                loop="ping_pong",
                sequence="rest left -> centre -> rest right -> cloud drift -> centre return -> loop",
                keywords=("moon", "moonlight", "sleep", "sleepy", "lullaby", "night", "dream", "dreams"),
                phrases=("crescent moon", "goodnight", "settle in"),
                composition="Large crescent fills the upper-left two thirds; cloud anchors the base; single star balances the upper-right corner.",
                palette_description="warm gold and pale-gold crescent with amber shade, periwinkle cloud with white highlight and indigo shade, rosy cheek, cream star",
                environment_description="Periwinkle cloud drifts one pixel under the moon",
    )


# ---------------------------------------------------------------------------
# Shooting star - "All Star" / high-energy wish (locomotion / streak_dash)
# ---------------------------------------------------------------------------

_SHOOTING_STAR_PALETTE = {
    "Y": (255, 214, 84, 255),
    "L": (255, 244, 176, 255),
    "O": (238, 152, 48, 255),
    "K": (44, 40, 92, 255),
    "T": (96, 206, 232, 255),
    "C": (186, 240, 248, 255),
    "W": (255, 252, 240, 255),
    "P": (255, 150, 148, 255),
}

_STAR_SHAPE = (
    "...YYY...",
    "..YYYYY..",
    ".YYLLYYY.",
    "YYYYYYYYY",
    ".YYYYYYY.",
    "..YYOYY..",
    "...OOO...",
)


def _big_star(cx: int, cy: int) -> list[list[str]]:
    grid = blank()
    top = cy - 3
    left = cx - 4
    for dy, line in enumerate(_STAR_SHAPE):
        for dx, ch in enumerate(line):
            if ch != ".":
                x, y = left + dx, top + dy
                if 0 < x < 15 and 0 < y < 15:
                    grid[y][x] = ch
    for x, y, key in (
        (cx - 2, top + 3, "K"), (cx - 1, top + 3, "K"),
        (cx + 1, top + 3, "K"), (cx + 2, top + 3, "K"),
        (cx - 1, top + 3, "W"), (cx + 2, top + 3, "W"),
        (cx - 3, top + 4, "P"), (cx + 2, top + 4, "P"),
        (cx - 1, top + 5, "K"), (cx, top + 5, "K"), (cx + 1, top + 5, "K"),
    ):
        if 0 < x < 15 and 0 < y < 15:
            grid[y][x] = key
    return grid


def _shooting_star_frame(cx: int, cy: int, tail: int) -> tuple[str, ...]:
    grid = blank()
    # Thick tapered tail streaming down-left behind the star.
    bottom = cy + 4
    for step in range(tail):
        bx = cx - 5 - step * 2
        by = bottom - 1 + step * 3
        for ox, oy, key in (
            (0, 0, "T"), (1, 0, "C"), (2, 0, "T"),
            (0, 1, "T"), (1, 1, "T"), (0, 2, "C"), (1, 2, "T"), (0, 3, "T"),
        ):
            x, y = bx + ox, by + oy
            if 0 < x < 15 and 0 < y < 15:
                grid[y][x] = key if step < 2 else "T"
    star = _big_star(cx, cy)
    for y, row in enumerate(star):
        for x, ch in enumerate(row):
            if ch != ".":
                grid[y][x] = ch
    # One small glint ahead of the star.
    gx, gy = cx + 5, cy - 4
    for ox, oy in ((0, 0), (0, -1), (0, 1), (-1, 0), (1, 0)):
        x, y = gx + ox, gy + oy
        if 0 < x < 15 and 0 < y < 15 and grid[y][x] == ".":
            grid[y][x] = "W"
    return tighten(grid)


def _build_shooting_star() -> MotifArtwork:
    return motif(
        "shooting_star",
        palette=_SHOOTING_STAR_PALETTE,
        poses=(
            ("launch", _shooting_star_frame(6, 8, 1)),
            ("climb", _shooting_star_frame(8, 6, 2)),
            ("soar", _shooting_star_frame(9, 5, 1)),
            ("arrive", _shooting_star_frame(10, 4, 1)),
        ),
        durations=(160, 130, 130, 380),
        visual_subject="Smiling golden shooting star with a teal-and-cream tail racing up to the right",
        action="The star streaks diagonally up-right with a flowing tail and pauses as a glint at the top",
        rationale_note=(
            "An energetic star that actually travels across the canvas rather than twinkling in "
            "place; the face keeps it friendly and the diagonal trail conveys speed."
        ),
        notes=(
            "Four authored 16x16 poses move the star along an up-right diagonal; the tail "
            "streams behind in teal and cream."
        ),
        category="celestial",
        family="locomotion",
        primary="streak_dash",
        secondary="star_trail",
        direction="up_right",
        loop="cycle",
        sequence="launch lower-left -> climb -> soar -> arrive upper-right -> loop",
        keywords=("shooting", "meteor", "comet", "wish", "wishes"),
        phrases=("shooting star", "all star", "wish upon a star", "rock star"),
        composition="Diagonal composition from lower-left to upper-right; the star face is the focal point, tail fills the empty corner.",
        palette_description="gold star with pale highlight and amber shade, teal and cream tail, coral cheeks",
    )


# ---------------------------------------------------------------------------
# Rainbow - colours / joy (environment / rainbow_arc + cloud drift)
# ---------------------------------------------------------------------------

_RAINBOW_PALETTE = {
    "R": (238, 96, 110, 255),
    "O": (250, 158, 70, 255),
    "Y": (255, 220, 92, 255),
    "G": (96, 198, 122, 255),
    "B": (86, 164, 232, 255),
    "V": (156, 112, 226, 255),
    "C": (216, 236, 255, 255),
    "W": (255, 252, 244, 255),
    "D": (122, 140, 200, 255),
    "K": (44, 48, 96, 255),
    "P": (255, 160, 156, 255),
}


def _rainbow_arc(shift: int = 0, lighter: bool = False) -> list[list[str]]:
    grid = blank()
    # Semicircular bands from outer red to inner violet, centre (7.5, 11).
    bands = (
        (7.4, "R"),
        (6.4, "O"),
        (5.4, "Y"),
        (4.4, "G"),
        (3.4, "B"),
        (2.4, "V"),
    )
    if lighter:
        bands = (
            (7.4, "R"),
            (6.4, "O"),
            (5.4, "Y"),
            (4.4, "G"),
            (3.4, "B"),
            (2.4, "V"),
        )
    for radius, key in bands:
        for y in range(1, 12):
            for x in range(1, 15):
                if y > 10:
                    continue
                dx = (x - 7.5 + shift) / (radius + 0.5)
                dy = (y - 11.0) / (radius * 0.92 + 0.5)
                if dx * dx + dy * dy <= 1.0:
                    # Keep only the ring cell not covered by closer-to-centre bands.
                    covered = False
                    for inner_r, _ in bands:
                        if inner_r >= radius:
                            continue
                        idx = (x - 7.5 + shift) / (inner_r + 0.5)
                        idy = (y - 11.0) / (inner_r * 0.92 + 0.5)
                        if idx * idx + idy * idy <= 1.0:
                            covered = True
                            break
                    if not covered:
                        put(grid, x, y, key)
    if lighter:
        # Brighten the top of each band with a highlight pixel.
        for x, y, key in ((6, 3, "W"), (9, 3, "W"), (4, 6, "W"), (11, 6, "W")):
            if grid[y][x] != ".":
                grid[y][x] = key
    return grid


def _rainbow_cloud(cx: int, cy: int, flip: bool) -> list[list[str]]:
    grid = blank()
    cells = {
        (0, 0): "C", (1, 0): "W", (2, 0): "C",
        (-1, 1): "W", (0, 1): "C", (1, 1): "C", (2, 1): "C", (3, 1): "W",
        (-1, 2): "D", (0, 2): "C", (1, 2): "C", (2, 2): "C", (3, 2): "D",
        (0, 3): "D", (1, 3): "D", (2, 3): "D",
    }
    for (dx, dy), key in cells.items():
        x = cx + (-dx if flip else dx)
        y = cy + dy
        if 0 < x < 15 and 0 < y < 15:
            grid[y][x] = key
    return grid


def _rainbow_frame(cloud_dx: int, lighter: bool, sparkle: bool) -> tuple[str, ...]:
    grid = blank()
    for layer in (_rainbow_arc(0, lighter), _rainbow_cloud(3 + cloud_dx, 8, False), _rainbow_cloud(12 + cloud_dx, 8, True)):
        for y, row in enumerate(layer):
            for x, ch in enumerate(row):
                if ch != ".":
                    grid[y][x] = ch
    # Add a small face on each cloud? Keep clouds simple; add tiny dark eyes on left cloud.
    if sparkle:
        for x, y in ((7, 1), (8, 1)):
            grid[y][x] = "W"
    return tighten(grid)


def _build_rainbow() -> MotifArtwork:
    return motif(
                "rainbow",
                palette=_RAINBOW_PALETTE,
                poses=(
                    ("clouds-left", _rainbow_frame(-1, False, False)),
                    ("clouds-center", _rainbow_frame(0, False, False)),
                    ("clouds-right", _rainbow_frame(1, False, False)),
                    ("rainbow-bright", _rainbow_frame(1, True, True)),
                    ("clouds-return", _rainbow_frame(0, False, False)),
                ),
                durations=(200, 180, 190, 260, 170),
                visual_subject="Six-band rainbow arch between two soft white-and-blue clouds",
                action="The clouds drift apart and together while the rainbow bands brighten at the crest",
                rationale_note=(
                    "A cheerful six-colour rainbow with drifting clouds gives colourful, optimistic "
                    "songs a clear symbol with environmental motion rather than a pulsing emblem."
                ),
                notes=(
                    "Authored 16x16 poses: two clouds shift left/centre/right; highlight pixels "
                    "brighten the rainbow crest on the held pose."
                ),
                category="weather",
                family="environment",
                primary="cloud_drift",
                secondary="rainbow_glow",
                environment="cloud_drift",
                direction="horizontal",
                loop="ping_pong",
                sequence="clouds left -> centre -> clouds right -> rainbow bright -> clouds return -> loop",
                keywords=("rainbow", "colours", "colors", "prism", "sky"),
                phrases=("over the rainbow", "rainbow sky"),
                composition="Rainbow arch spans the full interior width; clouds anchor both bottom corners.",
                palette_description="six flat rainbow bands, pale cloud white and sky blue with periwinkle shade",
                environment_description="Clouds drift horizontally at both ends of the arch",
    )


MOTIFS: dict[str, MotifArtwork] = {
    item.motif_id: item
    for item in (
        _build_sunrise(),
        _build_cloud_sun(),
        _build_moon(),
        _build_shooting_star(),
        _build_rainbow(),
    )
}
