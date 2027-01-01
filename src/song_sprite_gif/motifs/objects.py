"""Object, vehicle, place, and symbol motifs."""

from __future__ import annotations

from .base import (
    MotifArtwork,
    blank,
    combine,
    draw_pixels,
    mirror,
    motif,
    paint_ellipse,
    put,
    replace_pixels,
    rows,
    shift_grid,
    tighten,
)

# ---------------------------------------------------------------------------
# Electric guitar - "Beat It" / rock songs (object / string_strum)
# ---------------------------------------------------------------------------

_GUITAR_PALETTE = {
    "R": (224, 58, 72, 255),
    "D": (156, 36, 54, 255),
    "L": (255, 118, 108, 255),
    "W": (250, 246, 236, 255),
    "Y": (255, 208, 84, 255),
    "O": (226, 148, 46, 255),
    "K": (38, 32, 56, 255),
    "T": (110, 206, 230, 255),
}


def _guitar_body() -> list[list[str]]:
    grid = blank()
    # Red offset double-cutaway body lower-left
    spans = {
        6: (5, 9),
        7: (4, 10),
        8: (3, 10),
        9: (2, 11),
        10: (2, 11),
        11: (3, 10),
        12: (4, 10),
        13: (5, 9),
    }
    for y, (x0, x1) in spans.items():
        for x in range(x0, x1 + 1):
            put(grid, x, y, "R")
    # Shading and highlight
    for x, y in ((9, 8), (10, 8), (10, 9), (11, 9), (10, 10), (10, 11), (9, 12), (8, 13), (7, 13)):
        grid[y][x] = "D"
    for x, y in ((4, 7), (3, 8), (2, 9), (3, 9), (3, 10)):
        grid[y][x] = "L"
    # White pickguard
    for x, y in ((5, 8), (6, 8), (7, 8), (5, 9), (6, 9), (7, 9), (8, 9), (5, 10), (6, 10), (7, 10), (5, 11), (6, 11)):
        grid[y][x] = "W"
    # Gold pickups / bridge
    for x, y in ((6, 11), (7, 11), (7, 10), (8, 10)):
        grid[y][x] = "Y"
    grid[12][7] = "O"
    # Neck: diagonal maple strip from body to headstock
    for k in range(5):
        x = 8 + k
        y = 6 - k
        grid[y][x] = "Y"
        grid[y - 1][x] = "O"
        grid[y][x + 1] = "W"
    # Headstock
    for x, y, key in (
        (11, 2, "R"), (12, 2, "R"), (13, 2, "R"),
        (11, 3, "R"), (12, 3, "D"), (13, 3, "R"),
        (12, 4, "R"), (13, 4, "D"),
        (11, 3, "K"), (13, 2, "Y"),
    ):
        grid[y][x] = key
    # Strings down the neck to the bridge
    for x, y in ((9, 5), (10, 4), (8, 6), (9, 6), (8, 7), (7, 8), (7, 9)):
        if grid[y][x] != ".":
            grid[y][x] = "K" if (x + y) % 3 else "T"
    # Gold knobs
    grid[8][2] = "K"
    grid[10][9] = "K"
    grid[11][10] = "K"
    return grid


def _guitar_frame(dx: int, flash: str) -> tuple[str, ...]:
    grid = _guitar_body()
    if flash == "left":
        for x, y in ((2, 3), (3, 4), (2, 5), (3, 6), (2, 7)):
            grid[y][x] = "Y"
        for x, y in ((8, 8), (8, 9)):
            grid[y][x] = "W"
    elif flash == "right":
        for x, y in ((12, 1), (12, 6), (13, 7), (12, 8), (11, 9)):
            if 0 < y < 15:
                grid[y][x] = "Y"
        for x, y in ((7, 8), (7, 9)):
            grid[y][x] = "T"
    else:
        for x, y in ((6, 4), (7, 3), (12, 8)):
            if grid[y][x] == ".":
                grid[y][x] = "Y"
    return shift_grid(tighten(grid), dx, 0)


def _build_guitar() -> MotifArtwork:
    return motif(
        "guitar",
        palette=_GUITAR_PALETTE,
        poses=(
            ("lean-left", _guitar_frame(-1, "left")),
            ("rock-center", _guitar_frame(0, "none")),
            ("lean-right", _guitar_frame(1, "right")),
            ("strum-flash", _guitar_frame(0, "right")),
        ),
        durations=(200, 180, 200, 150),
        visual_subject="Red electric guitar with a white pickguard, maple neck, gold hardware, and crackling golden lightning",
        action="The guitar rocks left and right while its strings flash and gold lightning bolts alternate on either side",
        rationale_note=(
            "The song's signature riff makes an electric guitar the natural object; rocking the whole "
            "guitar with flashing strings and alternating gold bolts communicates the rhythm."
        ),
        notes=(
            "Authored 16x16 poses: the guitar leans left, centre, right, then flashes with a strum; "
            "lightning bolts alternate sides."
        ),
        category="object",
        family="rhythm",
        primary="string_strum",
        secondary="bolt_flash",
        direction="horizontal",
        loop="seamless",
        sequence="lean left -> rock centre -> lean right -> strum flash -> loop",
        keywords=("guitar", "guitars", "riff", "strum", "electric", "rock", "band", "ukulele", "bass"),
        phrases=("beat it", "rock and roll", "lead guitar"),
        composition="Diagonal guitar fills the canvas from lower-left body to upper-right headstock; lightning fills the opposite corner.",
        palette_description="crimson red body with dark red shade and coral highlight, warm white pickguard, maple neck, gold hardware, cyan string glints",
    )


# ---------------------------------------------------------------------------
# Rocket - "Don't Stop Me Now" / space songs (vehicle / blast_off)
# ---------------------------------------------------------------------------

_ROCKET_PALETTE = {
    "W": (248, 250, 248, 255),
    "S": (184, 200, 220, 255),
    "D": (112, 132, 168, 255),
    "K": (38, 40, 72, 255),
    "R": (244, 104, 96, 255),
    "A": (184, 50, 72, 255),
    "T": (82, 196, 220, 255),
    "C": (176, 240, 244, 255),
    "Y": (255, 212, 84, 255),
    "O": (242, 144, 48, 255),
}


def _rocket_frame(dy: int, flame: str) -> tuple[str, ...]:
    grid = blank()
    # Rocket body at its base position (rows 2..11), shifted by dy.
    cells = {
        # nose cone
        (7, 2, "R"), (8, 2, "R"),
        (6, 3, "R"), (7, 3, "A"), (8, 3, "R"), (9, 3, "R"),
        (5, 4, "R"), (6, 4, "R"), (7, 4, "A"), (8, 4, "R"), (9, 4, "R"), (10, 4, "R"),
        # body
        (5, 5, "W"), (6, 5, "W"), (7, 5, "W"), (8, 5, "W"), (9, 5, "W"), (10, 5, "W"),
        (5, 6, "W"), (6, 6, "K"), (7, 6, "T"), (8, 6, "T"), (9, 6, "K"), (10, 6, "W"),
        (5, 7, "W"), (6, 7, "K"), (7, 7, "C"), (8, 7, "T"), (9, 7, "K"), (10, 7, "W"),
        (5, 8, "W"), (6, 8, "W"), (7, 8, "W"), (8, 8, "W"), (9, 8, "S"), (10, 8, "S"),
        (5, 9, "W"), (6, 9, "W"), (7, 9, "W"), (8, 9, "S"), (9, 9, "S"), (10, 9, "S"),
        # fins
        (4, 9, "R"), (3, 10, "R"), (4, 10, "R"), (2, 11, "A"), (3, 11, "R"), (4, 11, "R"),
        (11, 9, "R"), (12, 10, "R"), (11, 10, "R"), (13, 11, "A"), (12, 11, "R"), (11, 11, "R"),
        # nozzle
        (6, 10, "D"), (7, 10, "K"), (8, 10, "K"), (9, 10, "D"),
        (6, 11, "D"), (7, 11, "D"), (8, 11, "D"), (9, 11, "D"),
    }
    for x, y, key in cells:
        ny = y + dy
        if 0 < ny < 15:
            grid[ny][x] = key
    # Exhaust flame below the nozzle
    fy = 12 + dy
    shapes = {
        "small": ((7, 0, "O"), (8, 0, "O"), (7, 1, "Y"), (8, 1, "Y"), (7, 2, "O")),
        "big": ((6, 0, "O"), (9, 0, "O"), (6, 1, "Y"), (7, 1, "O"), (8, 1, "O"), (9, 1, "Y"), (7, 2, "Y"), (8, 2, "Y"), (7, 3, "W"), (8, 3, "O")),
        "wide": ((5, 0, "O"), (6, 0, "Y"), (9, 0, "Y"), (10, 0, "O"), (6, 1, "O"), (7, 1, "W"), (8, 1, "W"), (9, 1, "O"), (7, 2, "O"), (8, 2, "Y"), (7, 3, "O")),
        "flicker": ((6, 0, "Y"), (9, 0, "Y"), (7, 1, "O"), (8, 1, "O"), (6, 2, "Y"), (9, 2, "Y"), (7, 3, "O"), (8, 3, "O")),
    }[flame]
    for ox, oy, key in shapes:
        y = fy + oy
        if 0 < y < 15:
            grid[y][ox] = key
    return tighten(grid)


def _build_rocket() -> MotifArtwork:
    return motif(
        "rocket",
        palette=_ROCKET_PALETTE,
        poses=(
            ("launch-low", _rocket_frame(1, "small")),
            ("climb", _rocket_frame(0, "big")),
            ("peak", _rocket_frame(-1, "wide")),
            ("descend-burn", _rocket_frame(0, "flicker")),
        ),
        durations=(180, 200, 240, 180),
        visual_subject="White-and-coral rocket with a teal porthole, coral fins, and a flickering golden exhaust flame",
        action="The rocket lifts up and down on a roaring exhaust that changes from small to big to wide and flickering",
        rationale_note=(
            "An upright white rocket with a coral nose, fins, and teal porthole matches the song's "
            "high-energy launch; the exhaust changes shape and the rocket physically rises."
        ),
        notes=(
            "Authored 16x16 poses: rocket shifts down/centre/up/centre with four distinct flame "
            "shapes; the flame flickers every frame while the body bobs."
        ),
        category="vehicle",
        family="locomotion",
        primary="blast_off",
        secondary="flame_flicker",
        direction="up",
        loop="seamless",
        sequence="launch low small flame -> climb big flame -> peak wide flame -> descend flickering flame -> loop",
        keywords=("rocket", "rockets", "spaceship", "space", "launch", "blast", "blastoff", "comet", "liftoff", "flying"),
        phrases=("don t stop me now", "blast off", "to the moon"),
        composition="Rocket centres vertically with fins widening the lower third and the flame using the bottom centre.",
        palette_description="warm white body with cool grey shade, coral nose and fins, teal porthole, gold and orange exhaust",
    )


# ---------------------------------------------------------------------------
# Tractor - "Tractor Tractor" (vehicle / wheel_turn + exhaust)
# ---------------------------------------------------------------------------

_TRACTOR_PALETTE = {
    "G": (88, 180, 96, 255),
    "L": (154, 228, 132, 255),
    "D": (44, 118, 70, 255),
    "K": (32, 42, 54, 255),
    "Y": (255, 214, 84, 255),
    "O": (228, 148, 44, 255),
    "W": (242, 250, 246, 255),
    "C": (206, 220, 224, 255),
    "S": (130, 146, 160, 255),
}


def _tractor_body() -> list[list[str]]:
    grid = blank()
    # Cab x5..10 rows3..7 with roof and white window
    for y in range(3, 8):
        for x in range(5, 11):
            grid[y][x] = "G"
    for x in range(4, 12):
        grid[3][x] = "D"
    grid[3][4] = "L"
    grid[3][5] = "L"
    for y in (4, 5):
        for x in range(6, 10):
            grid[y][x] = "W"
    grid[4][9] = "C"
    grid[5][9] = "C"
    grid[6][5] = "L"
    # Engine hood x10..13 rows6..9
    for y in range(6, 10):
        for x in range(10, 14):
            grid[y][x] = "G"
    for x in (12, 13):
        grid[6][x] = "D"
    grid[9][10] = "D"
    grid[9][11] = "D"
    grid[9][12] = "D"
    grid[9][13] = "D"
    grid[7][10] = "L"
    # Exhaust stack x12-13 rows2..6
    for y in range(3, 6):
        grid[y][12] = "S"
        grid[y][13] = "D"
    grid[2][12] = "D"
    grid[2][13] = "D"
    # Chassis/axle
    for x in range(4, 13):
        grid[10][x] = "D" if x not in (6, 7) else "S"
    grid[9][6] = "L"
    return grid


def _wheel_large(spoke_phase: int) -> list[list[str]]:
    grid = blank()
    paint_ellipse(grid, 4, 11, 3, 3, "K")
    paint_ellipse(grid, 4, 11, 2.3, 2.3, "Y")
    # Shade lower-right tire rim
    for x, y in ((6, 11), (6, 12), (5, 13), (4, 13), (3, 13), (6, 10)):
        if grid[y][x] != ".":
            grid[y][x] = "O"
    # Hub and rotating spokes
    grid[11][4] = "K"
    grid[10][4] = "O" if spoke_phase in (0, 2) else "K"
    grid[12][4] = "O" if spoke_phase in (0, 2) else "K"
    grid[11][3] = "O" if spoke_phase in (1, 3) else "K"
    grid[11][5] = "O" if spoke_phase in (1, 3) else "K"
    return grid


def _wheel_small(spoke_phase: int) -> list[list[str]]:
    grid = blank()
    paint_ellipse(grid, 11, 12, 2, 2, "K")
    paint_ellipse(grid, 11, 12, 1.3, 1.3, "Y")
    grid[12][11] = "O" if spoke_phase in (0, 2) else "K"
    grid[11][11] = "K"
    if spoke_phase in (1, 3):
        grid[11][10] = "O"
        grid[11][12] = "O"
    return grid


def _tractor_frame(phase: int, smoke: str) -> tuple[str, ...]:
    grid = _tractor_body()
    for layer in (_wheel_large(phase), _wheel_small(phase)):
        for y, row in enumerate(layer):
            for x, ch in enumerate(row):
                if ch != ".":
                    grid[y][x] = ch
    smoke_shapes = {
        "puff": ((12, 1, "C"), (13, 1, "C"), (12, 2, "S")),
        "rise": ((11, 1, "C"), (12, 1, "W"), (13, 1, "C"), (14, 2, "C")),
        "wide": ((10, 1, "C"), (11, 1, "W"), (12, 1, "C"), (13, 1, "C"), (14, 1, "C")),
        "thin": ((12, 1, "C"), (13, 1, "W")),
    }[smoke]
    for x, y, key in smoke_shapes:
        if 0 < x < 15 and 0 < y < 15:
            grid[y][x] = key
    return tighten(grid)


def _build_tractor() -> MotifArtwork:
    return motif(
        "tractor",
        palette=_TRACTOR_PALETTE,
        poses=(
            ("chug-a", _tractor_frame(0, "puff")),
            ("chug-b", _tractor_frame(1, "rise")),
            ("chug-c", _tractor_frame(2, "wide")),
            ("chug-d", _tractor_frame(3, "thin")),
        ),
        durations=(170, 170, 170, 150),
        visual_subject="Chunky green farm tractor with a white-windowed cab, yellow spoked wheels, and a puffing exhaust stack",
        action="The big rear wheel and small front wheel turn through four spoke positions while exhaust puffs rise and spread",
        rationale_note=(
            "A green tractor with a white cab window, big rear wheel and small front wheel is "
            "immediately recognizable; the rotating spokes and puffing stack make it chug along."
        ),
        notes=(
            "Authored 16x16 poses: wheel spokes rotate through four phases and the exhaust puff "
            "rises and widens; cab and chassis stay anchored."
        ),
        category="vehicle",
        family="locomotion",
        primary="wheel_turn",
        secondary="smoke_puff",
        environment="smoke_drift",
        direction="right",
        loop="seamless",
        sequence="wheel phase A + small puff -> phase B + rising puff -> phase C + wide puff -> phase D + thin puff -> loop",
        keywords=("tractor", "tractors", "farm", "farmer", "field", "plow", "harvest", "barn"),
        phrases=("tractor tractor", "farm tractor"),
        composition="Tractor fills the lower two thirds with the cab upper-left and hood to the right; smoke rises in the top-right corner.",
        palette_description="leaf green body with pale highlight and deep green shade, yellow wheels with amber shade, white cab window, grey smoke and exhaust",
        environment_description="Exhaust smoke puffs rise and widen above the stack",
    )


# ---------------------------------------------------------------------------
# Gem - "Treasure" / jewel songs (object / facet_spin)
# ---------------------------------------------------------------------------

_GEM_PALETTE = {
    "W": (248, 252, 252, 255),
    "L": (196, 246, 250, 255),
    "T": (116, 222, 232, 255),
    "B": (68, 172, 224, 255),
    "D": (38, 112, 180, 255),
    "P": (140, 116, 226, 255),
}


def _gem_frame(phase: int) -> tuple[str, ...]:
    grid = blank()
    spans = {
        3: (4, 11, "T"),
        4: (3, 12, "T"),
        5: (2, 13, "T"),
        6: (2, 13, "T"),
        7: (3, 12, "T"),
        8: (4, 11, "T"),
        9: (5, 10, "T"),
        10: (6, 9, "T"),
        11: (7, 8, "T"),
    }
    for y, (x0, x1, _key) in spans.items():
        for x in range(x0, x1 + 1):
            put(grid, x, y, "T")
    # Base shading: dark right/bottom, purple edge depth
    for y, (x0, x1, _key) in spans.items():
        for x in range(x0, x1 + 1):
            if y >= 6 and x >= 9 + (y - 6) // 2:
                if grid[y][x] != ".":
                    grid[y][x] = "B" if y < 9 else "D"
            elif x == x1 and y >= 4:
                grid[y][x] = "B"
            if y >= 9 and x <= x0 + 1:
                grid[y][x] = "D"
    # Top table facets
    for x in range(4, 12):
        grid[3][x] = "L"
    grid[4][3] = "W"
    grid[4][4] = "L"
    grid[5][2] = "W"
    grid[5][3] = "L"
    grid[6][2] = "L"
    # Phase-driven facet highlights sweeping across crown and pavilion
    sweeps = {
        0: ((5, 4, "W"), (6, 4, "L"), (4, 5, "W"), (5, 5, "L"), (3, 6, "L"), (4, 6, "W"), (5, 7, "L"), (6, 8, "W")),
        1: ((7, 4, "W"), (8, 4, "W"), (6, 5, "L"), (7, 5, "W"), (8, 5, "L"), (5, 6, "L"), (6, 6, "L"), (7, 7, "W"), (8, 8, "L")),
        2: ((9, 4, "L"), (10, 4, "W"), (9, 5, "W"), (10, 5, "L"), (8, 6, "L"), (9, 6, "W"), (8, 7, "L"), (9, 8, "W")),
        3: ((4, 4, "W"), (5, 4, "W"), (4, 5, "L"), (6, 5, "L"), (5, 6, "W"), (4, 7, "L"), (6, 7, "W"), (5, 8, "L"), (7, 9, "W")),
    }[phase]
    for x, y, key in sweeps:
        grid[y][x] = key
    # Moving bright facet star core
    cx, cy = ((5, 5), (7, 5), (10, 5), (6, 7))[phase]
    for x, y, key in ((cx, cy, "W"), (cx - 1, cy, "L"), (cx + 1, cy, "L"), (cx, cy - 1, "L"), (cx, cy + 1, "L")):
        if 0 < x < 15 and 0 < y < 15 and grid[y][x] != ".":
            grid[y][x] = key
    return tighten(grid)


def _build_gem() -> MotifArtwork:
    return motif(
        "gem",
        palette=_GEM_PALETTE,
        poses=(
            ("facet-a", _gem_frame(0)),
            ("facet-b", _gem_frame(1)),
            ("facet-c", _gem_frame(2)),
            ("facet-d", _gem_frame(3)),
        ),
        durations=(200, 170, 200, 170),
        visual_subject="Faceted cyan-blue gemstone with a pale crown table, deep blue pavilion, and a bright facet highlight",
        action="Light sweeps facet by facet across the crown and pavilion as the gem appears to turn",
        rationale_note=(
            "A cut gemstone with moving facet highlights turns treasure and jewel titles into one "
            "bold object; shifting facets read as rotation without changing the silhouette."
        ),
        notes=(
            "Authored 16x16 poses: four light phases move a bright facet and star core across the "
            "crown and pavilion; the gem outline stays fixed."
        ),
        category="object",
        family="rotation",
        primary="facet_spin",
        secondary="light_shift",
        direction="clockwise",
        loop="seamless",
        sequence="facet highlight left -> centre -> right -> lower-left -> loop",
        keywords=("gem", "gems", "diamond", "diamonds", "jewel", "jewels", "treasure", "crystal", "crystals", "gold"),
        phrases=("treasure chest", "shiny diamond", "precious gem"),
        composition="Classic brilliant-cut gem fills the centre from the wide crown to the pointed pavilion.",
        palette_description="pale cyan and aqua crown, cyan-blue and deep blue body, white facet highlights, hints of violet",
    )


# ---------------------------------------------------------------------------
# Candle - "Candle in the Wind" (object / flame_flicker)
# ---------------------------------------------------------------------------

_CANDLE_PALETTE = {
    "C": (250, 240, 208, 255),
    "W": (255, 252, 238, 255),
    "S": (204, 180, 144, 255),
    "K": (48, 38, 48, 255),
    "Y": (255, 214, 86, 255),
    "O": (244, 146, 48, 255),
    "R": (240, 92, 72, 255),
    "B": (238, 188, 84, 255),
    "H": (204, 148, 52, 255),
}


def _candle_frame(flame: tuple[str, ...]) -> tuple[str, ...]:
    grid = blank()
    # Brass holder base rows 12-13
    for x in range(4, 12):
        grid[12][x] = "Y"
    for x in range(3, 13):
        grid[13][x] = "B" if x not in (3, 12) else "H"
    for x in (4, 5, 6, 7, 8, 9, 10, 11):
        if x in (9, 10, 11):
            grid[12][x] = "H"
    # Candle body x6..9 rows 6..11
    for y in range(6, 12):
        grid[y][6] = "W"
        grid[y][7] = "C"
        grid[y][8] = "C"
        grid[y][9] = "S"
    # Wax drips
    grid[8][5] = "C"
    grid[9][5] = "S"
    grid[7][10] = "S"
    # Wick
    grid[5][7] = "K"
    grid[5][8] = "K"
    # Flame rows 1..4 supplied as four strings (rows 1..4)
    for offset, line in enumerate(flame, start=1):
        for x, ch in enumerate(line):
            if ch != ".":
                grid[offset][x] = ch
    return tighten(grid)


def _build_candle() -> MotifArtwork:
    flames = {
        "steady": (
            ".......Y........",
            "......YOY.......",
            "......YOY.......",
            ".....YWWY.......",
        ),
        "sway-left": (
            "......Y.........",
            ".....YOY........",
            ".....YWOY.......",
            "......YWY.......",
        ),
        "flare": (
            "......YY........",
            ".....YOYY.......",
            "....YOWWOY......",
            ".....YWWY.......",
        ),
        "dip": (
            "................",
            ".......Y........",
            "......YOY.......",
            ".....YWWY.......",
        ),
        "leap": (
            "........Y.......",
            ".......YOY......",
            "......YWOY......",
            ".....YWWY.......",
        ),
    }
    return motif(
        "candle",
        palette=_CANDLE_PALETTE,
        poses=tuple((name, _candle_frame(rows_)) for name, rows_ in flames.items()),
        durations=(420, 110, 150, 110, 130),
        visual_subject="Ivory candle in a brass holder with a gold-and-white flame that sways, flares, dips, and leaps",
        action="Only the flame changes shape: it holds steady, sways left, flares wide, dips low, then leaps",
        rationale_note=(
            "The song's single candle is kept still while the flame sways, flares, dips, and leaps; "
            "keeping the wax body anchored makes every flame change readable at 16x16."
        ),
        notes=(
            "Authored 16x16 poses: steady flame, left sway, wide flare, low dip, and tall leap with "
            "per-frame timing; candle body and brass holder never move."
        ),
        category="object",
        family="ambient",
        primary="flame_flicker",
        secondary="wax_glow",
        direction="none",
        loop="seamless",
        sequence="steady hold -> sway left -> flare -> dip -> leap -> loop",
        keywords=("candle", "candles", "flame", "flames", "wick", "wax", "lantern", "fire"),
        phrases=("candle in the wind", "candle light"),
        composition="Candle centred vertically with a wide brass base anchoring the bottom; the flame uses the upper centre.",
        palette_description="warm ivory wax with cream highlight and tan shade, gold and amber brass, gold/amber/white flame with a coral ember",
    )


# ---------------------------------------------------------------------------
# Lighthouse - "Follow The Light" (place / beam_sweep)
# ---------------------------------------------------------------------------

_LIGHTHOUSE_PALETTE = {
    "R": (230, 74, 84, 255),
    "D": (164, 42, 64, 255),
    "W": (250, 246, 236, 255),
    "S": (204, 198, 186, 255),
    "K": (38, 44, 76, 255),
    "Y": (255, 216, 88, 255),
    "L": (255, 244, 176, 255),
    "O": (236, 160, 60, 255),
    "C": (124, 132, 164, 255),
    "G": (74, 82, 112, 255),
}


def _lighthouse_tower() -> list[list[str]]:
    grid = blank()
    # Rocks
    for x in range(2, 14):
        grid[14][x] = "G"
    for x, y, key in ((3, 13, "C"), (4, 13, "G"), (5, 13, "C"), (6, 13, "G"), (7, 13, "C"), (8, 13, "G"), (9, 13, "C"), (10, 13, "G"), (11, 13, "C"), (12, 13, "G")):
        grid[y][x] = key
    # Tower rows 5..12 tapering slightly at top: x5..10 top to x4..11 bottom
    rows_spans = {5: (6, 9), 6: (6, 9), 7: (5, 10), 8: (5, 10), 9: (5, 10), 10: (4, 11), 11: (4, 11), 12: (4, 11)}
    for y, (x0, x1) in rows_spans.items():
        for x in range(x0, x1 + 1):
            grid[y][x] = "W"
    # Red stripes
    for y in (6, 7, 10):
        x0, x1 = rows_spans[y]
        for x in range(x0, x1 + 1):
            grid[y][x] = "R"
    for y in (8, 9, 11):
        x0, x1 = rows_spans[y]
        for x in range(x0, x1 + 1):
            grid[y][x] = "W"
    # Shade right side
    for x, y, key in ((9, 5, "S"), (9, 6, "D"), (10, 7, "D"), (10, 8, "S"), (9, 9, "S"), (11, 10, "D"), (11, 11, "S"), (10, 12, "S"), (11, 12, "S")):
        if grid[y][x] != ".":
            grid[y][x] = key
    # Gallery/roof and lantern rows 2..4
    for x in range(4, 12):
        grid[4][x] = "K"
    for x in range(5, 11):
        grid[3][x] = "K"
    for y in (2, 3):
        grid[y][7] = "Y"
        grid[y][8] = "Y"
    grid[2][6] = "K"
    grid[2][9] = "K"
    grid[2][7] = "L"
    grid[2][8] = "Y"
    grid[2][5] = "K"
    grid[2][10] = "K"
    grid[1][7] = "K"
    grid[1][8] = "K"
    # Door
    grid[11][7] = "K"
    grid[11][8] = "K"
    grid[12][7] = "K"
    grid[12][8] = "K"
    return grid


def _lighthouse_frame(beam: str) -> tuple[str, ...]:
    grid = _lighthouse_tower()
    beam_cells: dict[str, tuple[tuple[int, int, str], ...]] = {
        "left-level": (
            (1, 3, "L"), (2, 3, "L"), (3, 3, "Y"), (4, 3, "L"),
            (2, 2, "L"), (3, 2, "Y"), (4, 2, "L"), (5, 2, "Y"),
            (3, 4, "Y"), (4, 4, "L"), (5, 4, "L"),
        ),
        "right-level": (
            (10, 2, "Y"), (11, 2, "L"), (12, 2, "Y"), (13, 2, "L"),
            (10, 3, "L"), (11, 3, "Y"), (12, 3, "L"), (13, 3, "L"),
            (10, 4, "L"), (11, 4, "L"), (12, 4, "Y"),
        ),
        "up-glow": (
            (6, 1, "L"), (7, 1, "Y"), (8, 1, "Y"), (9, 1, "L"),
            (5, 2, "Y"), (6, 2, "L"), (9, 2, "L"), (10, 2, "Y"),
            (4, 3, "L"), (11, 3, "L"),
        ),
        "sweep-down": (
            (2, 4, "L"), (3, 4, "Y"), (4, 4, "L"), (5, 4, "Y"),
            (2, 5, "L"), (3, 5, "L"), (4, 5, "Y"),
            (10, 4, "Y"), (11, 4, "L"), (12, 4, "L"), (13, 4, "Y"),
            (10, 5, "L"), (11, 5, "Y"), (12, 5, "L"),
        ),
    }[beam]
    for x, y, key in beam_cells:
        if grid[y][x] == "." or key in ("Y", "L"):
            grid[y][x] = key
    return tighten(grid)


def _build_lighthouse() -> MotifArtwork:
    return motif(
        "lighthouse",
        palette=_LIGHTHOUSE_PALETTE,
        poses=(
            ("beam-left", _lighthouse_frame("left-level")),
            ("beam-glow", _lighthouse_frame("up-glow")),
            ("beam-right", _lighthouse_frame("right-level")),
            ("beam-sweep", _lighthouse_frame("sweep-down")),
        ),
        durations=(240, 140, 240, 180),
        visual_subject="Red-and-cream striped lighthouse on dark rocks sweeping a golden beam across the sky",
        action="The lighthouse lantern shines while its golden beam sweeps left, glows upward, sweeps right, and lowers",
        rationale_note=(
            "A striped lighthouse with a bright lantern and moving golden beam turns the title's "
            "guiding-light imagery into a place with directional, environmental motion."
        ),
        notes=(
            "Authored 16x16 poses: the tower and rocks stay anchored while the beam moves from the "
            "left sky to an upward glow, right sky, and a low sweep."
        ),
        category="place",
        family="rotation",
        primary="beam_sweep",
        secondary="lens_glow",
        direction="clockwise",
        loop="cycle",
        sequence="beam left -> lantern glow up -> beam right -> low sweep -> loop",
        keywords=("lighthouse", "beacon", "harbor", "harbour", "coast", "shore", "sailor", "guiding", "guidance"),
        phrases=("follow the light", "guiding light", "lighthouse beam"),
        composition="Tower fills the vertical centre with the lantern near the top third; beams extend into the empty upper corners and rocks anchor the base.",
        palette_description="red and cream striped tower with cool grey shade, dark navy lantern roof, gold beacon with pale yellow beam, charcoal rocks",
    )


# ---------------------------------------------------------------------------
# Disco ball - "Blame It on the Boogie" / party (object / ball_spin)
# ---------------------------------------------------------------------------

_DISCO_PALETTE = {
    "V": (150, 108, 224, 255),
    "L": (214, 188, 252, 255),
    "D": (88, 56, 160, 255),
    "T": (108, 224, 236, 255),
    "B": (62, 158, 220, 255),
    "Y": (255, 214, 88, 255),
    "W": (255, 252, 244, 255),
    "K": (38, 32, 68, 255),
}


def _disco_ball_frame(phase: int, dx: int) -> tuple[str, ...]:
    grid = blank()
    # Hanging cord
    for y in range(1, 4):
        grid[y][7] = "K"
        grid[y][8] = "D"
    # Ball centred at (7,7) radius 4
    paint_ellipse(grid, 7.5, 7, 4, 4, "V")
    colors = ("V", "L", "D", "T", "B", "Y")
    for y in range(1, 15):
        for x in range(1, 15):
            if grid[y][x] != ".":
                tile = ((x // 2) + (y // 2) * 2 + phase) % 6
                key = colors[tile]
                if key == "L" and y > 8:
                    key = "V"
                grid[y][x] = key
    # Sparkle glints at facet corners (moving with the tile phase)
    glints = {
        0: ((4, 4), (10, 5), (6, 9)),
        1: ((5, 5), (11, 6), (7, 10)),
        2: ((6, 4), (11, 7), (8, 10)),
        3: ((4, 5), (9, 6), (5, 9)),
    }[phase]
    for x, y in glints:
        if grid[y][x] != ".":
            grid[y][x] = "W"
    return shift_grid(tighten(grid), dx, 0)


def _build_disco_ball() -> MotifArtwork:
    return motif(
        "disco_ball",
        palette=_DISCO_PALETTE,
        poses=(
            ("swing-left", _disco_ball_frame(0, -1)),
            ("spin-a", _disco_ball_frame(1, 0)),
            ("swing-right", _disco_ball_frame(2, 1)),
            ("spin-b", _disco_ball_frame(3, 0)),
        ),
        durations=(200, 160, 200, 160),
        visual_subject="Faceted purple disco ball with lavender, cyan, and gold mirror tiles spinning on a cord",
        action="The mirror-ball tiles rotate through four patterns while the ball swings left and right on its cord",
        rationale_note=(
            "A colourful mirror ball swinging and rotating tile patterns fits boogie and party songs; "
            "the tile rotation reads as spinning rather than adding ambient sparkles."
        ),
        notes=(
            "Authored 16x16 poses: tile colour pattern advances each frame while the ball swings "
            "left/centre/right/centre; white glints jump between tiles."
        ),
        category="object",
        family="rotation",
        primary="ball_spin",
        secondary="cord_swing",
        direction="clockwise",
        loop="seamless",
        sequence="swing left tile phase A -> centre phase B -> swing right phase C -> centre phase D -> loop",
        keywords=("disco", "mirror ball", "party", "boogie", "groove", "dance floor", "celebration", "funk"),
        phrases=("disco ball", "mirror ball", "blame it on the boogie"),
        composition="Round mirror ball fills the centre with a hanging cord at the top and mirrored tiles across the whole silhouette.",
        palette_description="purple base with lavender highlights and deep violet shade, cyan and ocean-blue tiles, gold tiles, white glints",
    )


# ---------------------------------------------------------------------------
# Boombox - "Dancing In The Street" / musical fallback (object / speaker_pump)
# ---------------------------------------------------------------------------

_BOOMBOX_PALETTE = {
    "P": (118, 88, 208, 255),
    "L": (178, 154, 244, 255),
    "D": (66, 48, 138, 255),
    "K": (32, 28, 62, 255),
    "C": (244, 96, 104, 255),
    "R": (182, 48, 68, 255),
    "T": (72, 196, 212, 255),
    "A": (166, 236, 238, 255),
    "Y": (255, 214, 88, 255),
    "W": (250, 248, 240, 255),
}


def _boombox_frame(pulse: int, reel: int) -> tuple[str, ...]:
    grid = blank()
    # Gold handle arch rows 2..5
    for x, y in ((4, 5), (5, 4), (6, 3), (7, 2), (8, 2), (9, 3), (10, 4), (11, 5)):
        grid[y][x] = "Y"
    grid[2][7] = "L"
    grid[2][8] = "Y"
    # Main body box x1..14 rows 5..13
    for y in range(5, 14):
        for x in range(1, 15):
            grid[y][x] = "P"
    for x in range(1, 15):
        grid[5][x] = "L"
        grid[12][x] = "D"
        grid[13][x] = "D"
    for x in (1, 14):
        for y in range(5, 14):
            grid[y][x] = "D"
    grid[5][1] = "D"
    grid[5][14] = "D"
    grid[6][2] = "L"
    # Speakers: left centred (4,9), right centred (11,9)
    for cx in (4, 11):
        paint_ellipse(grid, cx, 9, 2, 2, "K")
        paint_ellipse(grid, cx, 9, 1.5, 1.5, "C")
        if pulse == 0:
            grid[9][cx] = "R"
            grid[9][cx - 1] = "R"
            grid[9][cx + 1] = "R"
        elif pulse == 1:
            fill_speaker = ((cx, 9, "R"), (cx - 1, 9, "R"), (cx + 1, 9, "R"), (cx, 8, "R"), (cx, 10, "R"))
            for x, y, key in fill_speaker:
                grid[y][x] = key
        else:
            grid[9][cx] = "W"
            grid[9][cx - 1] = "R"
            grid[9][cx + 1] = "R"
    # Cassette deck centre x6..9 rows 7..10
    for y in range(7, 11):
        for x in range(6, 10):
            grid[y][x] = "T"
    grid[7][6] = "A"
    grid[7][7] = "A"
    # Tape reels
    if reel == 0:
        for x, y in ((7, 8), (9, 8), (7, 9), (9, 9)):
            grid[y][x] = "W"
    else:
        for x, y in ((7, 8), (9, 9), (8, 8), (8, 9)):
            grid[y][x] = "W"
    # Top buttons
    for x in (4, 6, 8, 10):
        grid[5][x] = "Y" if x != 8 else "C"
    # Speaker pulse ticks outside? keep inside frame
    if pulse == 1:
        for x, y in ((2, 7), (13, 7), (2, 11), (13, 11)):
            grid[y][x] = "A"
    return tighten(grid)


def _build_boombox() -> MotifArtwork:
    return motif(
        "boombox",
        palette=_BOOMBOX_PALETTE,
        poses=(
            ("pulse-soft", _boombox_frame(0, 0)),
            ("pulse-big", _boombox_frame(1, 1)),
            ("pulse-flash", _boombox_frame(2, 0)),
            ("pulse-big-b", _boombox_frame(1, 1)),
        ),
        durations=(190, 150, 170, 150),
        visual_subject="Purple-and-indigo retro boombox with coral speakers, a teal cassette deck, and a golden handle",
        action="The coral speakers pump between soft, big, and flashing beats while the cassette reels spin",
        rationale_note=(
            "A retro boombox with pumping coral speakers and spinning cassette reels is a strong "
            "musical emblem for street-dance and song-about-music titles; it animates on the beat."
        ),
        notes=(
            "Authored 16x16 poses: speaker cones expand and flash while cassette reels alternate; "
            "handle, buttons, and body stay anchored."
        ),
        category="object",
        family="rhythm",
        primary="speaker_pump",
        secondary="reel_spin",
        direction="none",
        loop="seamless",
        sequence="soft speakers -> big pulse -> flash pulse -> big pulse again -> loop",
        keywords=("boombox", "radio", "stereo", "speaker", "speakers", "cassette", "music", "song", "songs", "melody", "tune", "sing", "singing", "sound", "beat", "rhythm"),
        phrases=("dancing in the street", "turn it up", "on the radio"),
        composition="Wide boombox spans nearly the full interior width; twin speakers anchor both sides and the handle uses the top.",
        palette_description="purple body with lavender highlight and deep indigo shade, coral speakers with dark red cones, teal cassette deck, gold handle and buttons",
    )


# ---------------------------------------------------------------------------
# Heart - "I Want You Back" / "Better Together" / love songs (symbol / heartbeat)
# ---------------------------------------------------------------------------

_HEART_PALETTE = {
    "R": (238, 78, 96, 255),
    "D": (174, 42, 78, 255),
    "L": (255, 142, 144, 255),
    "P": (255, 196, 206, 255),
    "W": (255, 250, 244, 255),
    "K": (60, 32, 64, 255),
}


def _heart_shape(size: str) -> tuple[str, ...]:
    if size == "medium":
        return rows(
            "................",
            "................",
            "...RRRR..RRRR...",
            "..RRRRRRRRRRRR..",
            "..RWLRRRRRRRRDR.",
            "..RLPRRRRRRRRDR.",
            "..RPPRRRRRRRRDR.",
            "...RRRRRRRRRRD..",
            "....RRRRRRRRD...",
            ".....RRRRRRD....",
            "......RRRRD.....",
            ".......RRD......",
            "........R.......",
            "................",
            "................",
            "................",
        )
    if size == "big":
        return rows(
            "................",
            "...RRRR..RRRR...",
            "..RRRRRRRRRRRR..",
            ".RRRRRRRRRRRRRR.",
            ".RRLWRRRRRRRRDR.",
            ".RLPPRRRRRRRRDR.",
            ".RPPRRRRRRRRRDR.",
            "..RRRRRRRRRRRD..",
            "...RRRRRRRRRDD..",
            "....RRRRRRRDD...",
            ".....RRRRRDD....",
            "......RRRDD.....",
            ".......RRD......",
            "........R.......",
            "................",
            "................",
        )
    # beat - the fullest pose
    return rows(
        "................",
        "..RRRR....RRRR..",
        ".RRRRRRRRRRRRRR.",
        ".RRRRRRRRRRRRRR.",
        ".RRLWRRRRRRRRDR.",
        ".RLLPRRRRRRRRDR.",
        ".RPPPRRRRRRRRDR.",
        ".RRRRRRRRRRRRRD.",
        "..RRRRRRRRRRRD..",
        "...RRRRRRRRRD...",
        "....RRRRRRRD....",
        ".....RRRRRD.....",
        "......RRRD......",
        ".......RR.......",
        "................",
        "................",
    )


def _build_heart() -> MotifArtwork:
    return motif(
        "heart",
        palette=_HEART_PALETTE,
        poses=(
            ("rest", _heart_shape("medium")),
            ("swell", _heart_shape("big")),
            ("beat", _heart_shape("beat")),
            ("settle", _heart_shape("big")),
        ),
        durations=(260, 130, 180, 130),
        visual_subject="Coral-red heart with pink highlights and a dark rose shade growing and settling like a heartbeat",
        action="The heart swells from a small resting shape to a big full beat and settles back",
        rationale_note=(
            "A bold red heart with clean highlights gives love and family songs a clear symbol; "
            "the whole silhouette grows and settles on a heartbeat rhythm."
        ),
        notes=(
            "Authored 16x16 poses: small heart, medium, big beat, medium settle; the silhouette "
            "changes size on a 700 ms heartbeat loop."
        ),
        category="symbol",
        family="rhythm",
        primary="heartbeat",
        secondary="highlight_glow",
        direction="outward",
        loop="hold_and_beat",
        sequence="rest -> swell -> big beat -> settle -> loop",
        keywords=("heart", "hearts", "love", "lover", "loving", "valentine", "family", "together", "dear", "sweetheart"),
        phrases=("i want you back", "better together", "best of my love", "we are family", "all my love"),
        composition="Heart centred with the big beat pose filling most of the interior; the notch and point read clearly at native size.",
        palette_description="coral-red heart with dark rose shade, bright coral and pale pink highlights, warm white glint",
    )


MOTIFS: dict[str, MotifArtwork] = {
    item.motif_id: item
    for item in (
        _build_guitar(),
        _build_rocket(),
        _build_tractor(),
        _build_gem(),
        _build_candle(),
        _build_lighthouse(),
        _build_disco_ball(),
        _build_boombox(),
        _build_heart(),
    )
}
