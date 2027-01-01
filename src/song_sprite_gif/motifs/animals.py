"""Animal and creature motifs."""

from __future__ import annotations

from .base import (
    MotifArtwork,
    blank,
    combine,
    draw_pixels,
    mirror,
    motif,
    put,
    replace_pixels,
    rows,
    shift_grid,
    tighten,
)

# ---------------------------------------------------------------------------
# Beluga whale - "Baby Beluga" (animal / swim_tail + spout)
# ---------------------------------------------------------------------------

_WHALE_PALETTE = {
    "W": (252, 250, 242, 255),
    "S": (198, 220, 242, 255),
    "D": (132, 172, 212, 255),
    "K": (30, 46, 84, 255),
    "P": (255, 158, 156, 255),
    "C": (214, 244, 252, 255),
    "T": (150, 224, 238, 255),
    "B": (80, 160, 216, 255),
    "N": (44, 104, 170, 255),
}

_WHALE_WAVES_A = (
    ".BBTTBBBBBBTTBB.",
    ".BBBBBBTTBBBBBB.",
    ".TTBBBBBBBBBBTT.",
)
_WHALE_WAVES_B = (
    ".BBTBBBBBBBTBBB.",
    ".BBBBTTBBBBBBBB.",
    ".BBTTBBBBBBTTBB.",
)


def _whale_body(tail: str) -> list[list[str]]:
    grid = blank()
    spans = {
        4: (6, 11),
        5: (5, 12),
        6: (4, 13),
        7: (4, 13),
        8: (4, 13),
        9: (5, 12),
        10: (6, 11),
    }
    for y, (x0, x1) in spans.items():
        for x in range(x0, x1 + 1):
            put(grid, x, y, "W")
    # Belly and right-side shade
    for x, y in (
        (12, 8), (12, 9), (10, 10), (11, 10), (9, 10),
        (6, 10), (7, 10), (5, 9), (4, 8), (4, 7),
    ):
        grid[y][x] = "S"
    for x, y in ((10, 10), (11, 10), (9, 10)):
        grid[y][x] = "D"
    # Tail flukes at the left
    tail_cells = {
        "center": ((2, 6, "S"), (2, 7, "S"), (2, 8, "S"), (2, 9, "S"), (3, 6, "W"), (3, 9, "S")),
        "up": ((2, 4, "S"), (2, 5, "S"), (2, 6, "S"), (2, 7, "S"), (3, 5, "W"), (3, 6, "S")),
        "down": ((2, 8, "S"), (2, 9, "S"), (2, 10, "S"), (2, 11, "S"), (3, 10, "W"), (3, 11, "S")),
    }[tail]
    for x, y, key in tail_cells:
        if grid[y][x] == ".":
            grid[y][x] = key
    # Facial features: big dark eye with glint, pink cheek, small smile
    for x, y, key in (
        (10, 6, "K"), (11, 6, "K"), (10, 7, "K"), (11, 7, "K"),
        (10, 6, "W"),
        (8, 8, "P"), (9, 8, "P"),
        (11, 9, "K"), (12, 9, "K"), (12, 8, "K"),
    ):
        grid[y][x] = key
    return grid


def _whale_spout(mode: str) -> list[list[str]]:
    grid = blank()
    points: dict[str, tuple[tuple[int, int, str], ...]] = {
        "tall": (
            (7, 1, "C"), (8, 1, "C"),
            (6, 2, "C"), (7, 2, "W"), (8, 2, "W"), (9, 2, "C"),
            (7, 3, "C"), (8, 3, "T"), (6, 3, "T"), (9, 3, "T"),
            (7, 4, "T"), (8, 4, "T"),
        ),
        "small": (
            (7, 2, "C"), (8, 2, "W"),
            (6, 3, "T"), (7, 3, "C"), (8, 3, "C"), (9, 3, "T"),
            (7, 4, "C"), (8, 4, "T"),
        ),
        "wide": (
            (4, 2, "T"), (6, 1, "C"), (7, 1, "W"), (8, 1, "W"), (9, 1, "C"), (11, 2, "T"),
            (5, 3, "T"), (6, 3, "C"), (7, 3, "C"), (8, 3, "C"), (9, 3, "C"), (10, 3, "T"),
            (7, 4, "C"), (8, 4, "C"),
        ),
    }
    for x, y, key in points[mode]:
        if 0 < x < 15 and 0 < y < 15:
            grid[y][x] = key
    return grid


def _whale_frame(dx: int, tail: str, spout: str, waves: tuple[str, ...]) -> tuple[str, ...]:
    grid = blank()
    whale = shift_grid(tighten(_whale_body(tail)), dx, 0)
    for layer in (_whale_spout(spout), whale):
        for y, row in enumerate(layer):
            for x, ch in enumerate(row):
                if ch != ".":
                    grid[y][x] = ch
    for y, line in enumerate(waves, start=12):
        for x, ch in enumerate(line):
            if ch != ".":
                grid[y][x] = ch
    return tighten(grid)


def _build_whale() -> MotifArtwork:
    return motif(
        "whale",
        palette=_WHALE_PALETTE,
        poses=(
            ("glide-left", _whale_frame(-1, "up", "small", _WHALE_WAVES_B)),
            ("center-puff", _whale_frame(0, "center", "tall", _WHALE_WAVES_A)),
            ("glide-right", _whale_frame(1, "down", "small", _WHALE_WAVES_B)),
            ("spout-splash", _whale_frame(0, "center", "wide", _WHALE_WAVES_A)),
        ),
        durations=(220, 260, 220, 240),
        visual_subject="Round white baby beluga whale with a rosy cheek spouting water above blue waves",
        action="The whale glides left and right with its tail paddling while its spout puffs and splashes",
        rationale_note=(
            "The song names a baby beluga: a round cream-white whale with an oversized eye, rosy "
            "cheek, and a spout that changes shape gives it the right childlike personality."
        ),
        notes=(
            "Authored 16x16 poses: the whale body shifts one pixel left/right while the tail "
            "flukes move up and down, the spout changes from small to tall to wide, and waves shift."
        ),
        category="animal",
        family="locomotion",
        primary="tail_paddle",
        secondary="spout_puff",
        environment="ocean_waves",
        direction="horizontal",
        loop="seamless",
        sequence="glide left -> centre puff -> glide right -> spout splash -> loop",
        keywords=("whale", "beluga", "whales", "belugas"),
        phrases=("baby beluga", "white whale"),
        composition="Round whale fills the centre with the head to the right; spout uses the top centre and waves anchor the base.",
        palette_description="cream white whale with pale blue belly shade, dark navy eye, rosy cheek, aqua spout, ocean blues",
        environment_description="Three rows of banded ocean waves with shifting aqua crests",
    )


# ---------------------------------------------------------------------------
# Bird / crow - "Mr. Jones" and winged songs (animal / wing_flap + beak)
# ---------------------------------------------------------------------------

_BIRD_PALETTE = {
    "N": (52, 60, 88, 255),
    "G": (96, 108, 146, 255),
    "L": (150, 166, 204, 255),
    "K": (26, 28, 52, 255),
    "W": (255, 250, 240, 255),
    "O": (250, 150, 56, 255),
    "D": (196, 96, 40, 255),
    "Y": (255, 210, 84, 255),
    "R": (230, 92, 96, 255),
}


def _bird_body(wing: str, beak: str) -> list[list[str]]:
    grid = blank()
    # Round charcoal body centred right; tail extends left.
    spans = {
        5: (7, 12),
        6: (6, 13),
        7: (5, 13),
        8: (5, 13),
        9: (6, 12),
        10: (6, 11),
    }
    for y, (x0, x1) in spans.items():
        for x in range(x0, x1 + 1):
            put(grid, x, y, "N")
    for x, y in ((7, 6), (8, 6), (6, 7), (7, 7), (6, 8), (7, 8)):
        grid[y][x] = "G"
    for x, y in ((11, 9), (12, 9), (11, 10), (10, 10), (12, 8)):
        grid[y][x] = "G"
    for x, y in ((9, 10), (10, 10), (7, 10), (8, 10)):
        grid[y][x] = "K"
    # Tail feathers
    for x, y in ((3, 8), (4, 8), (2, 9), (3, 9), (4, 9), (2, 10), (3, 10), (4, 10), (1, 10), (2, 11), (3, 11)):
        grid[y][x] = "G" if (x + y) % 2 else "N"
    for x, y in ((3, 7), (4, 7)):
        grid[y][x] = "N"
    # Legs and feet
    for x, y in ((8, 11), (8, 12), (7, 13), (8, 13), (9, 13), (10, 11), (10, 12), (10, 13), (11, 13)):
        if 0 < y < 15:
            grid[y][x] = "O"
    for x, y in ((7, 13), (8, 13), (10, 13), (11, 13)):
        if y == 13:
            grid[y][x] = "D"
    # Eye: white with dark pupil and glint
    for x, y, key in ((11, 6, "W"), (12, 6, "W"), (11, 7, "W"), (12, 7, "K"), (11, 7, "K")):
        grid[y][x] = key
    # Red bow tie (dapper crow)
    for x, y in ((9, 10), (11, 10)):
        grid[y][x] = "R"
    grid[9][10] = "R"
    grid[9][11] = "R"
    # Beak at right
    if beak == "closed":
        for x, y, key in ((13, 7, "O"), (14, 7, "O"), (13, 8, "D"), (14, 8, "D")):
            grid[y][x] = key
    else:
        for x, y, key in ((13, 6, "O"), (14, 6, "O"), (13, 7, "O"), (14, 7, "O"), (13, 8, "D"), (14, 8, "D"), (12, 9, "D"), (13, 9, "D")):
            grid[y][x] = key
    # Wing pose
    if wing == "folded":
        for x, y, key in ((7, 8, "G"), (8, 8, "G"), (7, 9, "G"), (8, 9, "G"), (6, 9, "G"), (9, 9, "N")):
            grid[y][x] = key
    elif wing == "lift":
        for x, y, key in (
            (6, 5, "G"), (7, 5, "G"), (5, 6, "G"), (6, 6, "G"), (7, 6, "G"),
            (4, 7, "G"), (5, 7, "G"), (6, 7, "L"), (7, 7, "G"), (8, 7, "G"),
            (4, 8, "G"), (5, 8, "G"), (6, 8, "G"), (7, 8, "G"),
        ):
            grid[y][x] = key
    else:  # down
        for x, y, key in (
            (5, 8, "G"), (6, 8, "G"), (5, 9, "G"), (6, 9, "G"), (4, 10, "G"),
            (5, 10, "L"), (6, 10, "G"), (4, 11, "G"), (5, 11, "G"),
        ):
            grid[y][x] = key
    return grid


def _bird_frame(wing: str, beak: str, dx: int = 0, dy: int = 0) -> tuple[str, ...]:
    grid = _bird_body(wing, beak)
    # Add a gold coin glint near the beak on caw pose (song-specific accent).
    for x, y, key in ((2, 2, "Y"), (1, 3, "Y"), (3, 3, "Y"), (2, 4, "Y"), (2, 3, "W")):
        grid[y][x] = key
    return shift_grid(tighten(grid), dx, dy)


def _build_bird() -> MotifArtwork:
    return motifs_bird_result()


def motifs_bird_result() -> MotifArtwork:
    return motif(
        "bird",
        palette=_BIRD_PALETTE,
        poses=(
            ("perch", _bird_frame("folded", "closed")),
            ("wing-up", _bird_frame("lift", "closed")),
            ("caw", _bird_frame("lift", "open", 0, -1)),
            ("wing-down", _bird_frame("down", "closed")),
        ),
        durations=(320, 130, 190, 120),
        visual_subject="Dapper charcoal crow with a bright red bow tie, white eye, orange feet, and a flipping gold coin",
        action="The crow lifts its wing, opens its orange beak to caw, and settles while a gold coin glints nearby",
        rationale_note=(
            "A dapper dark bird with a red bow tie and gold coin echoes the song's counting-crow "
            "character; the wing lift and caw are clear, readable actions at 16x16."
        ),
        notes=(
            "Authored 16x16 poses: folded wing, raised wing, hopping caw with open beak, and "
            "wing-down settle; the body stays anchored except for the tiny hop."
        ),
        category="animal",
        family="locomotion",
        primary="wing_flap",
        secondary="beak_call",
        direction="none",
        loop="seamless",
        sequence="perch folded wing -> wing up -> hop and caw -> wing down -> loop",
        keywords=("bird", "birds", "crow", "crows", "raven", "songbird", "bluebird", "sparrow", "robin", "feather", "feathers"),
        phrases=("mr jones", "black bird", "little bird"),
        composition="Bird fills the centre-right in profile, tail feathers reach lower-left, coin glint balances the upper-left.",
        palette_description="charcoal and slate body with pale blue-grey highlights, white eye, orange beak and feet, red bow tie, gold coin",
    )


# ---------------------------------------------------------------------------
# Snowy owl - "Hedwig's Theme" (animal / glance_blink)
# ---------------------------------------------------------------------------

_OWL_PALETTE = {
    "W": (250, 248, 236, 255),
    "L": (216, 208, 188, 255),
    "D": (158, 146, 130, 255),
    "K": (40, 36, 60, 255),
    "Y": (255, 200, 72, 255),
    "O": (236, 144, 48, 255),
    "P": (255, 154, 146, 255),
    "T": (228, 190, 80, 255),
}


def _owl_body() -> list[list[str]]:
    grid = blank()
    # Round body with ear tufts; body rows 3..13.
    spans = {
        3: (4, 6),
        4: (4, 10),
        5: (3, 12),
        6: (3, 12),
        7: (3, 12),
        8: (3, 12),
        9: (3, 12),
        10: (3, 12),
        11: (4, 11),
        12: (5, 10),
        13: (6, 9),
    }
    for y, (x0, x1) in spans.items():
        for x in range(x0, x1 + 1):
            put(grid, x, y, "W")
    # Ear tufts symmetric
    for x, y in ((3, 2), (4, 3), (12, 2), (11, 3)):
        if x == 3:
            grid[3][4] = "W"
        if x == 12:
            grid[3][11] = "W"
    grid[2][4] = "D"
    grid[2][11] = "D"
    grid[3][3] = "W"
    grid[3][12] = "W"
    # Feather shading
    for x, y in (
        (10, 5), (11, 6), (11, 7), (11, 8), (10, 9), (9, 10), (8, 11), (7, 12),
        (4, 8), (5, 9), (4, 10), (6, 12), (9, 12), (12, 9),
    ):
        grid[y][x] = "L"
    for x, y in ((11, 9), (10, 10), (9, 11), (8, 12), (5, 12), (4, 11), (12, 8)):
        if grid[y][x] != ".":
            grid[y][x] = "D"
    # Wing edge marks
    for x, y in ((4, 9), (5, 10), (5, 11), (11, 10)):
        grid[y][x] = "D"
    # Beak
    for x, y, key in ((7, 7, "O"), (8, 7, "O"), (7, 8, "O"), (8, 8, "O"), (7, 9, "T"), (8, 9, "O")):
        grid[y][x] = key
    # Feet
    for x, y in ((6, 12), (7, 12), (8, 12), (9, 12)):
        grid[y][x] = "T"
    return grid


def _owl_frame(eyes: str, turn: bool = False) -> tuple[str, ...]:
    grid = _owl_body()
    # Eye discs
    for cx in (5, 10):
        for x in range(cx - 1, cx + 2):
            for y in range(5, 8):
                grid[y][x] = "Y"
        # dark ring
        for x, y in ((cx - 2, 6), (cx + 2, 6)):
            grid[y][x] = "L"
    if eyes == "open":
        for cx in (5, 10):
            grid[6][cx] = "K"
            grid[6][cx - 1 if cx == 5 else cx] = "K"
            grid[6][cx + (0 if cx == 5 else -1)] = "K"
        for x, y in ((5, 6), (10, 6), (4, 6), (5, 6), (9, 6), (10, 6)):
            if grid[y][x] == "K":
                pass
        # 2x2 amber eye with pupil and glint
        for x, y, key in (
            (4, 5, "Y"), (5, 5, "Y"), (6, 5, "Y"),
            (4, 6, "K"), (5, 6, "K"), (6, 6, "Y"),
            (4, 7, "Y"), (5, 7, "Y"), (6, 7, "Y"),
            (9, 5, "Y"), (10, 5, "Y"), (11, 5, "Y"),
            (9, 6, "Y"), (10, 6, "K"), (11, 6, "K"),
            (9, 7, "Y"), (10, 7, "Y"), (11, 7, "Y"),
            (4, 5, "W"), (10, 6, "W"),
        ):
            grid[y][x] = key
    elif eyes == "right":
        for x, y, key in (
            (4, 5, "Y"), (5, 5, "Y"), (6, 5, "Y"),
            (4, 6, "Y"), (5, 6, "K"), (6, 6, "K"),
            (4, 7, "Y"), (5, 7, "Y"), (6, 7, "Y"),
            (9, 5, "Y"), (10, 5, "Y"), (11, 5, "Y"),
            (9, 6, "K"), (10, 6, "K"), (11, 6, "K"),
            (9, 7, "Y"), (10, 7, "Y"), (11, 7, "Y"),
            (5, 6, "W"), (10, 6, "W"),
        ):
            grid[y][x] = key
    elif eyes == "left":
        for x, y, key in (
            (4, 5, "Y"), (5, 5, "Y"), (6, 5, "Y"),
            (4, 6, "K"), (5, 6, "K"), (6, 6, "Y"),
            (4, 7, "Y"), (5, 7, "Y"), (6, 7, "Y"),
            (9, 5, "Y"), (10, 5, "Y"), (11, 5, "Y"),
            (9, 6, "K"), (10, 6, "K"), (11, 6, "Y"),
            (9, 7, "Y"), (10, 7, "Y"), (11, 7, "Y"),
            (4, 6, "W"), (10, 6, "W"),
        ):
            grid[y][x] = key
    elif eyes == "half":
        for cx in (5, 10):
            for x in (cx - 1, cx, cx + 1):
                grid[5][x] = "Y"
                grid[6][x] = "O"
                grid[7][x] = "Y"
            grid[7][cx - 1] = "K"
            grid[7][cx + 1] = "K"
    else:  # blink
        for cx in (5, 10):
            for x in (cx - 1, cx, cx + 1):
                grid[5][x] = "L"
                grid[6][x] = "K"
                grid[7][x] = "Y"
    if turn:
        grid = shift_grid(tighten(grid), 1, 0)
    return tighten(grid)


def _build_owl() -> MotifArtwork:
    return motif(
        "owl",
        palette=_OWL_PALETTE,
        poses=(
            ("glance-right", _owl_frame("right")),
            ("front", _owl_frame("open")),
            ("half-lid", _owl_frame("half")),
            ("blink", _owl_frame("blink")),
            ("glance-left", _owl_frame("left")),
            ("front-reopen", _owl_frame("open")),
        ),
        durations=(340, 180, 120, 100, 300, 180),
        visual_subject="Round snowy white owl with ear tufts, big amber eyes, and a small orange beak",
        action="The owl's big amber eyes glance right, blink shut, then glance left while its body stays still",
        rationale_note=(
            "A round snowy owl with oversized amber eyes makes the theme instantly recognizable; "
            "keeping the body anchored lets the eye glance and slow blink carry the personality."
        ),
        notes=(
            "Authored 16x16 poses: glance right, front, half-lidded, blink, glance left, reopen; "
            "body and feet remain still so the eyes are the animation."
        ),
        category="animal",
        family="expression",
        primary="glance_blink",
        secondary="feather_ruffle",
        direction="horizontal",
        loop="seamless",
        sequence="glance right -> front -> half-lid -> blink -> glance left -> front reopen -> loop",
        keywords=("owl", "owls", "hoot", "hedwig"),
        phrases=("snowy owl", "hedwig s theme", "the owl"),
        composition="Round owl fills the centre with ear tufts near the top corners; oversized eyes dominate the upper half.",
        palette_description="snowy white and warm cream feathers with grey-taupe shade, amber eyes with orange lids, orange beak, gold feet",
    )


# ---------------------------------------------------------------------------
# Butterfly - "Butterfly" (animal / wing_flap)
# ---------------------------------------------------------------------------

_BUTTERFLY_PALETTE = {
    "V": (156, 112, 228, 255),
    "L": (216, 190, 252, 255),
    "D": (96, 62, 168, 255),
    "Y": (255, 214, 84, 255),
    "C": (255, 128, 112, 255),
    "K": (42, 34, 78, 255),
    "W": (255, 250, 240, 255),
}


def _butterfly_wing(open_state: str, side: int) -> list[list[str]]:
    """Return wing pixels for the left (side=-1) or right (side=+1) side."""
    grid = blank()
    if open_state == "open":
        upper = (
            (3, 4), (2, 5), (3, 5), (4, 5), (1, 6), (2, 6), (3, 6), (4, 6), (5, 6),
            (1, 7), (2, 7), (3, 7), (4, 7), (5, 7), (2, 8), (3, 8), (4, 8), (5, 8),
            (3, 9), (4, 9), (5, 9),
        )
        lower = (
            (3, 10), (4, 10), (5, 10), (4, 11), (5, 11), (6, 11),
            (5, 12), (6, 12), (5, 13), (6, 13),
        )
    elif open_state == "half":
        upper = (
            (4, 4), (3, 5), (4, 5), (5, 5),
            (3, 6), (4, 6), (5, 6), (3, 7), (4, 7), (5, 7),
            (4, 8), (5, 8), (4, 9), (5, 9),
        )
        lower = (
            (4, 10), (5, 10), (5, 11), (6, 11), (6, 12), (6, 13),
        )
    else:  # folded
        upper = ((5, 4), (5, 5), (5, 6), (6, 6), (5, 7), (6, 7), (6, 8), (6, 9))
        lower = ((6, 10), (6, 11), (6, 12), (6, 13))
    for x, y in upper:
        xx = 7 - x if side < 0 else 8 + x
        if 0 < xx < 15:
            put(grid, xx, y, "V")
    for x, y in lower:
        xx = 7 - x if side < 0 else 8 + x
        if 0 < xx < 15:
            put(grid, xx, y, "C" if y >= 10 else "V")
    return grid


def _butterfly_frame(state: str) -> tuple[str, ...]:
    grid = blank()
    for side in (-1, 1):
        wing = _butterfly_wing(state, side)
        for y, row in enumerate(wing):
            for x, ch in enumerate(row):
                if ch != ".":
                    grid[y][x] = ch
    # Highlights and spots on wings
    if state == "open":
        for x, y, key in (
            (2, 6, "L"), (3, 6, "L"), (2, 7, "L"),
            (12, 6, "L"), (13, 6, "L"), (13, 7, "L"),
            (4, 6, "Y"), (10, 6, "Y"), (4, 8, "C"), (10, 8, "C"),
            (4, 12, "Y"), (10, 12, "Y"),
        ):
            grid[y][x] = key
    elif state == "half":
        for x, y, key in ((4, 6, "Y"), (11, 6, "Y"), (4, 8, "C"), (11, 8, "C")):
            grid[y][x] = key
    # Body and antennae
    for y in range(4, 13):
        grid[y][8] = "K"
        if y in (5, 6, 7, 8, 9, 10, 11, 12):
            grid[y][7] = "D" if y < 12 else "K"
    for x, y, key in ((7, 4, "K"), (8, 5, "K"), (8, 12, "K"), (7, 13, "K")):
        grid[y][x] = key
    for x, y in ((6, 2), (5, 1), (9, 2), (10, 1)):
        grid[y][x] = "K"
    # Tiny eyes
    grid[5][8] = "W"
    grid[5][7] = "K"
    return tighten(grid)


def _build_butterfly() -> MotifArtwork:
    return motif(
        "butterfly",
        palette=_BUTTERFLY_PALETTE,
        poses=(
            ("wings-open", _butterfly_frame("open")),
            ("wings-half", _butterfly_frame("half")),
            ("wings-folded", _butterfly_frame("folded")),
            ("wings-half-open", _butterfly_frame("half")),
        ),
        durations=(260, 90, 150, 90),
        visual_subject="Violet butterfly with golden forewing spots and coral lower wings opening and folding",
        action="The butterfly spreads its wings wide, folds them halfway and shut, then reopens",
        rationale_note=(
            "The title names a butterfly: a violet butterfly with golden and coral wing spots "
            "flaps through four clear whole-wing poses instead of floating decoratively."
        ),
        notes=(
            "Authored 16x16 poses: open wings, half-fold, folded, half-open; the dark body and "
            "antennae stay anchored while both wings move symmetrically."
        ),
        category="animal",
        family="locomotion",
        primary="wing_flap",
        secondary="wing_spot_glint",
        direction="none",
        loop="seamless",
        sequence="wings open -> wings half -> wings folded -> wings half open -> loop",
        keywords=("butterfly", "butterflies", "moth", "wing", "wings"),
        phrases=("butterfly wings",),
        composition="Symmetric open wings span nearly the full interior width on the widest pose; the body is the vertical anchor.",
        palette_description="violet wings with lilac highlights and deep purple shade, golden spots, coral lower wings, dark indigo body",
    )


# ---------------------------------------------------------------------------
# Duck - paddling duckling (animal / paddle_ripple)
# ---------------------------------------------------------------------------

_DUCK_PALETTE = {
    "Y": (255, 216, 88, 255),
    "L": (255, 242, 168, 255),
    "O": (240, 152, 44, 255),
    "K": (46, 36, 54, 255),
    "W": (255, 250, 236, 255),
    "P": (255, 150, 130, 255),
    "B": (84, 168, 220, 255),
    "T": (160, 228, 238, 255),
    "D": (42, 108, 172, 255),
}


def _duck_body(head_dy: int, tail: str) -> list[list[str]]:
    grid = blank()
    # Body on the water
    spans = {
        7: (3, 10),
        8: (2, 12),
        9: (2, 12),
        10: (3, 11),
    }
    for y, (x0, x1) in spans.items():
        for x in range(x0, x1 + 1):
            put(grid, x, y, "Y")
    # Body shading and wing
    for x, y, key in (
        (9, 9, "O"), (10, 9, "O"), (11, 9, "O"), (9, 10, "O"), (10, 10, "O"),
        (4, 9, "L"), (5, 9, "L"), (6, 8, "L"),
        (6, 9, "O"), (7, 9, "O"), (6, 10, "O"),
    ):
        grid[y][x] = key
    # Head and neck (moves one pixel up/down)
    hy = 3 + head_dy
    for x, y, key in (
        (9, hy, "Y"), (10, hy, "Y"), (11, hy, "Y"),
        (8, hy + 1, "Y"), (9, hy + 1, "L"), (10, hy + 1, "L"), (11, hy + 1, "Y"), (12, hy + 1, "Y"),
        (8, hy + 2, "Y"), (9, hy + 2, "Y"), (10, hy + 2, "Y"), (11, hy + 2, "Y"), (12, hy + 2, "Y"),
        (8, hy + 3, "Y"), (9, hy + 3, "Y"), (10, hy + 3, "Y"), (11, hy + 3, "Y"),
    ):
        if 0 < x < 15 and 0 < y < 15:
            grid[y][x] = key
    # Eye and rosy cheek
    ey = hy + 2
    grid[ey][10] = "K"
    grid[ey][11] = "W"
    grid[ey + 1][9] = "P"
    # Orange bill
    for x, y, key in ((13, hy + 2, "O"), (14, hy + 2, "O"), (13, hy + 3, "O"), (14, hy + 3, "O"), (12, hy + 3, "O")):
        if 0 < x < 15 and 0 < y < 15:
            grid[y][x] = key
    # Tail wiggle
    if tail == "up":
        for x, y in ((2, 6), (3, 6), (1, 7), (2, 7)):
            grid[y][x] = "Y"
    elif tail == "down":
        for x, y in ((1, 9), (2, 9), (1, 10)):
            grid[y][x] = "Y"
    else:
        for x, y in ((1, 8), (2, 8), (1, 9)):
            grid[y][x] = "Y"
    return grid


def _duck_frame(head_dy: int, tail: str, ripple: str) -> tuple[str, ...]:
    grid = blank()
    body = _duck_body(head_dy, tail)
    for y, row in enumerate(body):
        for x, ch in enumerate(row):
            if ch != ".":
                grid[y][x] = ch
    # Water line and ripples
    waves = {
        "tight": ((2, 11), (3, 11), (11, 11), (12, 11)),
        "wide": ((1, 11), (2, 11), (13, 11), (14, 11), (1, 12), (14, 12)),
        "calm": ((2, 11), (3, 11), (12, 11)),
    }[ripple]
    for x, y in waves:
        if 0 < x < 15 and 0 < y < 15:
            grid[y][x] = "B"
    # Water base rows 11-13 with aqua highlights
    water = (
        ".BBTTBBBBBBBBTT." if ripple == "wide" else ".BBTTBBBBBBTTBB.",
        ".BBBBTTBBBBBBBB." if ripple == "wide" else ".BBBBBBTTBBBBBB.",
        ".TTBBBBBBBBBBTT." if ripple == "wide" else ".BBTBBBBBBBBTBB.",
    )
    for y, line in enumerate(water, start=11):
        for x, ch in enumerate(line):
            if ch != ".":
                if grid[y][x] == "." or (grid[y][x] == "B" and ch in ("B", "T")):
                    grid[y][x] = ch if grid[y][x] == "." else ch
    return tighten(grid)


def _build_duck() -> MotifArtwork:
    return motif(
        "duck",
        palette=_DUCK_PALETTE,
        poses=(
            ("float", _duck_frame(0, "center", "tight")),
            ("head-up", _duck_frame(-1, "up", "calm")),
            ("bob-down", _duck_frame(1, "down", "wide")),
            ("head-up-again", _duck_frame(-1, "up", "tight")),
        ),
        durations=(260, 180, 200, 160),
        visual_subject="Bright yellow duckling with an orange bill and rosy cheek paddling on blue water",
        action="The duckling bobs its head up and down, wiggles its tail, and sends ripples across the water",
        rationale_note=(
            "A cheerful yellow duckling with an oversized orange bill is instantly readable; "
            "its head bob, tail wiggle, and spreading ripples give it a lively paddling action."
        ),
        notes=(
            "Authored 16x16 poses: the head and neck move up and down over the anchored body, "
            "the tail flips, and water ripples widen and settle."
        ),
        category="animal",
        family="locomotion",
        primary="paddle_ripple",
        secondary="head_bob",
        environment="water_ripple",
        direction="horizontal",
        loop="seamless",
        sequence="float -> head up -> bob down with wide ripple -> head up again -> loop",
        keywords=("duck", "ducks", "duckling", "ducklings", "quack", "pond", "lake"),
        phrases=("rubber duck", "little duck"),
        composition="Duckling fills the centre with the head upper-right and bill projecting right; water anchors the lower third.",
        palette_description="sunny yellow duckling with pale highlight and amber shade, orange bill, rosy cheek, three water blues",
        environment_description="Water surface rows with expanding aqua ripples around the duck",
    )


MOTIFS: dict[str, MotifArtwork] = {
    item.motif_id: item
    for item in (
        _build_whale(),
        _build_bird(),
        _build_owl(),
        _build_butterfly(),
        _build_duck(),
    )
}
