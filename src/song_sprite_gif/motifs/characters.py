"""Character, creature, and toy motifs."""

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
# Dancing figure - "Thriller" / dance songs (character / shuffle_step)
# ---------------------------------------------------------------------------

_DANCER_PALETTE = {
    "K": (36, 34, 56, 255),
    "R": (226, 62, 78, 255),
    "D": (160, 40, 62, 255),
    "L": (255, 124, 116, 255),
    "G": (158, 210, 124, 255),
    "S": (100, 158, 96, 255),
    "W": (250, 246, 236, 255),
    "Y": (255, 210, 84, 255),
}


def _dancer_torso() -> list[list[str]]:
    grid = blank()
    # Head
    for x in range(6, 10):
        grid[2][x] = "K"
    for x in range(5, 11):
        grid[3][x] = "K"
    for x, key in zip(range(5, 11), "GKGGKG"):
        grid[4][x] = key
    for x, key in zip(range(5, 11), "GGKKGG"):
        grid[5][x] = key
    grid[4][5] = "G"
    grid[4][10] = "G"
    # Neck + red jacket torso x5..10 rows 6..11
    for x, key in zip(range(5, 11), "RRGGRR"):
        grid[6][x] = key
    for x, key in zip(range(5, 11), "RRWWRR"):
        grid[7][x] = key
    for x, key in zip(range(5, 11), "RLWWDR"):
        grid[8][x] = key
    for x, key in zip(range(5, 11), "RLWWDR"):
        grid[9][x] = key
    for x, key in zip(range(5, 11), "RRWWDR"):
        grid[10][x] = key
    for x in range(6, 10):
        grid[11][x] = "K"
    # Gold belt buckle
    grid[10][7] = "Y"
    grid[10][8] = "Y"
    # Zombie cheek/mouth details
    grid[5][6] = "S"
    grid[5][9] = "S"
    return grid


def _dancer_frame(arms: str, legs: str, dy: int = 0) -> tuple[str, ...]:
    grid = blank()
    torso = _dancer_torso()
    for y, row in enumerate(torso):
        for x, ch in enumerate(row):
            if ch != ".":
                grid[y + dy][x] = ch
    ly = dy
    # Arms (shoulders around rows 7-8, x4 and x11)
    arm_cells: dict[str, tuple[tuple[int, int, str], ...]] = {
        "out-left-up": (
            (4, 7, "R"), (3, 7, "R"), (2, 6, "D"), (2, 5, "L"), (2, 4, "G"),
            (11, 7, "R"), (12, 8, "D"), (12, 9, "R"), (12, 10, "G"),
        ),
        "out-both": (
            (4, 8, "R"), (3, 8, "L"), (2, 7, "D"), (2, 6, "G"),
            (11, 8, "R"), (12, 8, "L"), (13, 7, "D"), (13, 6, "G"),
        ),
        "out-right-up": (
            (4, 7, "R"), (3, 8, "D"), (3, 9, "R"), (3, 10, "G"),
            (11, 7, "R"), (12, 7, "R"), (13, 6, "D"), (13, 5, "L"), (13, 4, "G"),
        ),
        "both-up": (
            (4, 7, "R"), (3, 6, "R"), (2, 5, "D"), (2, 4, "L"), (2, 3, "G"),
            (11, 7, "R"), (12, 6, "R"), (13, 5, "D"), (13, 4, "L"), (13, 3, "G"),
        ),
    }
    for x, y, key in arm_cells[arms]:
        grid[y + ly][x] = key
    # Legs and shoes (pants K, white socks W, dark shoes K)
    leg_cells: dict[str, tuple[tuple[int, int, str], ...]] = {
        "kick-left": (
            (6, 12, "K"), (5, 13, "K"), (4, 13, "K"), (4, 14, "W"), (3, 14, "K"),
            (8, 12, "K"), (9, 13, "K"), (9, 14, "K"), (10, 14, "K"),
        ),
        "apart": (
            (5, 12, "K"), (5, 13, "K"), (5, 14, "W"), (4, 14, "K"),
            (10, 12, "K"), (10, 13, "K"), (10, 14, "W"), (11, 14, "K"),
        ),
        "kick-right": (
            (6, 12, "K"), (6, 13, "K"), (6, 14, "K"), (5, 14, "K"),
            (9, 12, "K"), (10, 13, "K"), (11, 13, "K"), (11, 14, "W"), (12, 14, "K"),
        ),
        "bent-hop": (
            (6, 12, "K"), (5, 13, "K"), (5, 14, "W"), (4, 14, "K"),
            (9, 12, "K"), (10, 13, "K"), (10, 14, "W"), (11, 14, "K"),
        ),
    }
    for x, y, key in leg_cells[legs]:
        grid[y + ly][x] = key
    return tighten(grid)


def _build_dancer() -> MotifArtwork:
    return motif(
        "dancer",
        palette=_DANCER_PALETTE,
        poses=(
            ("shuffle-left", _dancer_frame("out-left-up", "kick-left")),
            ("groove-center", _dancer_frame("out-both", "apart")),
            ("shuffle-right", _dancer_frame("out-right-up", "kick-right")),
            ("shoulder-pop", _dancer_frame("both-up", "bent-hop", -1)),
        ),
        durations=(200, 170, 200, 200),
        visual_subject="Green-faced dancer in a bright red jacket with a white shirt and dark trousers doing a shuffle",
        action="The red-jacketed dancer kicks left, grooves in the middle, kicks right, then pops both arms up in a hop",
        rationale_note=(
            "The red jacket and shuffling green-faced dancer are the song's unmistakable short-film "
            "signature; the four poses give it a real dance cycle instead of a generic bob."
        ),
        notes=(
            "Authored 16x16 poses: shuffle left, centre groove, shuffle right, and a raised-arm "
            "hop; arms and legs swap sides while the head and jacket anchor the character."
        ),
        category="character",
        family="dance",
        primary="shuffle_step",
        secondary="arm_swing",
        direction="horizontal",
        loop="seamless",
        sequence="shuffle left -> groove centre -> shuffle right -> shoulder pop hop -> loop",
        keywords=("dance", "dancing", "dancer", "dancers", "boogie", "groove", "shuffle", "thriller", "zombie", "party", "disco", "singer", "crooner"),
        phrases=("dance floor", "dance with", "get down", "blame it on the boogie", "dancing in the street"),
        composition="Full-body figure fills the centre with wide arm and leg silhouettes reaching toward the bottom corners.",
        palette_description="bright red jacket with dark red shade and coral highlight, white shirt, zombie green face, dark indigo trousers",
    )


# ---------------------------------------------------------------------------
# Skull and crossbones - "Spooky Scary Skeletons" (creature / bone_rattle)
# ---------------------------------------------------------------------------

_SKELETON_PALETTE = {
    "W": (250, 248, 236, 255),
    "S": (196, 192, 214, 255),
    "D": (134, 130, 168, 255),
    "K": (38, 30, 66, 255),
    "Y": (255, 214, 92, 255),
    "O": (244, 140, 54, 255),
    "P": (168, 120, 232, 255),
}


def _skeleton_bones(dx: int) -> list[list[str]]:
    grid = blank()
    # Clean 2px-thick crossed bones visible below and beside the jaw.
    bone_a = (
        (2, 9, "W"), (3, 9, "W"), (2, 10, "S"), (3, 10, "W"),
        (4, 10, "W"), (5, 10, "S"), (4, 11, "S"), (5, 11, "W"),
        (6, 11, "W"), (7, 11, "S"), (6, 12, "S"), (7, 12, "W"),
        (8, 12, "W"), (9, 12, "S"), (8, 13, "S"), (9, 13, "W"),
        (10, 13, "W"), (11, 13, "S"), (10, 14, "S"), (11, 14, "W"),
        (12, 14, "W"), (13, 14, "S"),
    )
    bone_b = (
        (13, 9, "W"), (12, 9, "S"), (13, 10, "W"), (12, 10, "W"),
        (11, 10, "S"), (10, 10, "W"), (11, 11, "W"), (10, 11, "S"),
        (9, 11, "S"), (8, 11, "W"), (9, 12, "W"), (8, 12, "S"),
        (7, 12, "S"), (6, 12, "W"), (7, 13, "W"), (6, 13, "S"),
        (5, 13, "S"), (4, 13, "W"), (5, 14, "W"), (4, 14, "S"),
        (3, 14, "S"), (2, 14, "W"),
    )
    for x, y, key in (*bone_a, *bone_b):
        xx = x + dx
        if 0 < xx < 15:
            grid[y][xx] = key
    return grid


def _skeleton_frame(bones_dx: int, jaw_open: bool, glow: str) -> tuple[str, ...]:
    grid = blank()
    # Skull rows 2..8; bigger sockets and a tapered jaw.
    lines = [
        "....WWWWWWWW....",
        "...WWWWWWWWWW...",
        "..WWWWWWWWWWWW..",
        "..WKKKWWWWKKKW..",
        "..WKKKWWWWKKKW..",
        "..WWWWWKKWWWWW..",
        "...WWWWWWWWWW...",
    ]
    for index, line in enumerate(lines, start=2):
        for x, ch in enumerate(line):
            if ch != ".":
                grid[index][x] = ch
    # Gold/amber glow inside the sockets (x3-5 and x10-12, rows 5-6).
    for x in (4, 10):
        grid[5][x] = glow
    if glow == "O":
        grid[6][4] = "O"
        grid[6][10] = "O"
    # Shade right and lower edges so the skull reads on light backgrounds.
    for x, y, key in (
        (12, 4, "S"), (13, 5, "S"), (13, 6, "S"), (12, 7, "S"),
        (11, 8, "S"), (10, 9, "S"), (9, 9, "S"), (8, 10, "S"),
        (6, 4, "S"), (2, 5, "S"), (2, 6, "S"),
    ):
        if grid[y][x] != "." and grid[y][x] not in ("K", "Y", "O", "S"):
            grid[y][x] = key
    # Upper teeth row 9.
    for x in range(4, 12):
        grid[9][x] = "W" if x % 2 else "S"
    for x in (4, 6, 8, 10):
        grid[9][x] = "K"
    # Lower jaw (moves down when the mouth opens).
    if jaw_open:
        for x in range(4, 12):
            grid[10][x] = "K"
            grid[11][x] = "W" if x % 2 else "S"
        for x in (5, 7, 9, 11):
            grid[11][x] = "K"
        grid[10][8] = "P"
        grid[10][9] = "P"
        for x in range(5, 11):
            grid[12][x] = "W" if x % 2 else "S"
    else:
        for x in range(4, 12):
            grid[10][x] = "W" if x % 2 else "S"
        for x in (5, 7, 9, 11):
            grid[10][x] = "K"
    # Crossbones behind the skull and jaw.
    bones = _skeleton_bones(bones_dx)
    for y, row in enumerate(bones):
        for x, ch in enumerate(row):
            if ch != "." and grid[y][x] == ".":
                grid[y][x] = ch
    return tighten(grid)


def _build_skeleton() -> MotifArtwork:
    return motif(
        "skeleton",
        palette=_SKELETON_PALETTE,
        poses=(
            ("rattle-left", _skeleton_frame(-1, False, "Y")),
            ("rattle-center", _skeleton_frame(0, False, "Y")),
            ("rattle-right", _skeleton_frame(1, False, "Y")),
            ("chatter-open", _skeleton_frame(1, True, "O")),
            ("rattle-back-open", _skeleton_frame(-1, True, "Y")),
        ),
        durations=(150, 140, 160, 120, 130),
        visual_subject="Cute white skull with glowing golden eye sockets and crossed bones rattling behind it",
        action="The skull's jaw chatters open while its glowing eyes flicker and the crossed bones rattle side to side",
        rationale_note=(
            "A friendly skull over crossed bones with glowing sockets is the song's direct imagery; "
            "jaw chatter and rattling bones give it a spooky seasonal action with no default sparkles."
        ),
        notes=(
            "Authored 16x16 poses: bones shift left, centre, and right behind an anchored skull; "
            "the jaw opens with a purple mouth interior and the eye glow shifts gold to amber."
        ),
        category="creature",
        family="dance",
        primary="bone_rattle",
        secondary="jaw_chatter",
        direction="horizontal",
        loop="seamless",
        sequence="rattle left -> centre -> right -> jaw open chatter -> rattle back open -> loop",
        keywords=("skeleton", "skeletons", "skull", "skulls", "bones", "spooky", "scary", "halloween", "ghostly"),
        phrases=("spooky scary skeletons", "spooky scary", "crossed bones", "skull and bones"),
        composition="Oversized skull dominates the upper two thirds; crossed bones frame the lower corners and rattle behind it.",
        palette_description="warm white bone with cool lilac shade, deep indigo sockets, gold/amber eye glow, purple mouth accent",
    )


# ---------------------------------------------------------------------------
# Friendly ghost - "Ghostbusters" / spooky (creature / float_bob + boo)
# ---------------------------------------------------------------------------

_GHOST_PALETTE = {
    "G": (124, 224, 132, 255),
    "L": (196, 250, 178, 255),
    "D": (64, 172, 108, 255),
    "K": (28, 46, 58, 255),
    "W": (250, 252, 244, 255),
    "P": (255, 148, 156, 255),
    "T": (232, 248, 236, 255),
}


def _ghost_layer(tail: str, mouth: str) -> list[list[str]]:
    grid = blank()
    spans = {
        3: (5, 10),
        4: (4, 11),
        5: (2, 13),
        6: (2, 13),
        7: (2, 13),
        8: (2, 13),
        9: (2, 13),
        10: (2, 13),
        11: (2, 13),
        12: (3, 12),
    }
    for y, (x0, x1) in spans.items():
        for x in range(x0, x1 + 1):
            put(grid, x, y, "G")
    # Highlight upper-left and shade lower-right
    for x, y in ((5, 3), (4, 4), (3, 5), (3, 6), (2, 7), (3, 8), (2, 9), (3, 10)):
        grid[y][x] = "L"
    for x, y in ((11, 8), (12, 8), (12, 9), (12, 10), (11, 11), (11, 12), (10, 11), (4, 12)):
        grid[y][x] = "D"
    # Arms bumps: raise one arm or both by adding rounded shoulders (rows 5-7)
    for x, y in ((2, 5), (3, 5), (2, 6), (12, 5), (13, 5), (13, 6)):
        grid[y][x] = "G"
    grid[5][2] = "L"
    grid[5][13] = "G"
    # Wavy sheet tail
    if tail == "left":
        bottom = ((3, 12, "G"), (4, 12, "G"), (2, 13, "G"), (3, 13, "D"), (6, 13, "G"), (7, 13, "G"), (10, 13, "G"), (11, 13, "G"), (12, 12, "D"))
    elif tail == "right":
        bottom = ((3, 12, "G"), (4, 12, "G"), (5, 13, "G"), (6, 13, "G"), (9, 13, "G"), (10, 13, "D"), (11, 13, "G"), (12, 13, "G"))
    else:
        bottom = ((3, 12, "G"), (4, 12, "G"), (3, 13, "G"), (4, 13, "D"), (7, 13, "G"), (8, 13, "G"), (11, 13, "G"), (12, 13, "D"))
    for x, y, key in bottom:
        grid[y][x] = key
    # Face: big dark eyes with glints
    for x, y in ((5, 6), (6, 6), (5, 7), (6, 7), (9, 6), (10, 6), (9, 7), (10, 7)):
        grid[y][x] = "K"
    grid[6][5] = "W"
    grid[6][9] = "W"
    # Cheeks
    grid[8][4] = "P"
    grid[8][11] = "P"
    # Mouth
    if mouth == "grin":
        for x in (7, 8):
            grid[8][x] = "K"
        grid[9][7] = "K"
        grid[9][8] = "K"
    else:  # boo open
        for x in (7, 8):
            grid[8][x] = "K"
            grid[9][x] = "K"
        grid[8][7] = "P"
        grid[8][8] = "P"
    return grid


def _ghost_frame(dx: int, dy: int, tail: str, mouth: str) -> tuple[str, ...]:
    layer = tighten(_ghost_layer(tail, mouth))
    return shift_grid(layer, dx, dy)


def _build_ghost() -> MotifArtwork:
    return motif(
        "ghost",
        palette=_GHOST_PALETTE,
        poses=(
            ("float-left", _ghost_frame(-1, 0, "left", "grin")),
            ("float-up", _ghost_frame(0, -1, "center", "grin")),
            ("float-right", _ghost_frame(1, 0, "right", "grin")),
            ("boo-open", _ghost_frame(0, 0, "center", "boo")),
        ),
        durations=(240, 260, 240, 200),
        visual_subject="Friendly bright-green sheet ghost with big dark eyes, rosy cheeks, raised arms, and a wavy tail",
        action="The ghost floats left, rises, drifts right, then opens its mouth wide for a little boo",
        rationale_note=(
            "A goofy green sheet ghost with raised arms and a wavy hem turns the ghost title into a "
            "character; floating and the boo mouth are clear at native size without relying on sparkles."
        ),
        notes=(
            "Authored 16x16 poses: ghost shifts left/up/right with changing wavy tail, then opens a "
            "pink-tongued boo mouth while holding centre."
        ),
        category="creature",
        family="ambient",
        primary="float_bob",
        secondary="sheet_wag",
        direction="vertical",
        loop="seamless",
        sequence="float left -> float up -> float right -> boo open -> loop",
        keywords=("ghost", "ghosts", "ghostbusters", "spirit", "haunted", "boo", "phantom"),
        phrases=("ghost busters", "ghostbusters", "friendly ghost"),
        composition="Plump sheet ghost fills the centre with raised arm bumps near the upper corners and a wavy hem at the base.",
        palette_description="bright spring green with pale highlight and darker shade, dark navy eyes, white glints, coral cheeks and tongue",
    )


# ---------------------------------------------------------------------------
# Toy robot - "Chattermax" / robot songs (character / arm_wave + antenna)
# ---------------------------------------------------------------------------

_ROBOT_PALETTE = {
    "M": (190, 186, 232, 255),
    "L": (232, 230, 252, 255),
    "D": (124, 116, 184, 255),
    "K": (40, 38, 74, 255),
    "B": (76, 190, 208, 255),
    "T": (160, 238, 236, 255),
    "Y": (255, 218, 86, 255),
    "R": (246, 112, 92, 255),
    "G": (132, 222, 132, 255),
    "W": (250, 252, 244, 255),
}


def _robot_frame(arm: str, antenna: str, eyes: str) -> tuple[str, ...]:
    grid = blank()
    # Antenna
    grid[1][7] = antenna
    grid[1][8] = antenna
    grid[2][7] = "D"
    grid[2][8] = "D"
    # Head box x3..12 rows 3..6
    for y in range(3, 7):
        for x in range(3, 13):
            grid[y][x] = "M"
    for x in range(3, 13):
        grid[6][x] = "D"
    for x in range(3, 13):
        grid[3][x] = "L"
    grid[3][3] = "D"
    grid[3][12] = "D"
    # Screen/face x5..10 rows 4..5
    for y in (4, 5):
        for x in range(5, 11):
            grid[y][x] = "K"
    # Eyes on screen
    if eyes == "open":
        for x, y in ((6, 4), (7, 4), (6, 5), (7, 5), (9, 4), (10, 4), (9, 5), (10, 5)):
            grid[y][x] = "T"
        grid[4][6] = "W"
        grid[4][9] = "W"
    else:  # blink
        for x in (6, 7, 9, 10):
            grid[5][x] = "T"
    # Ears
    grid[4][2] = "R"
    grid[5][2] = "D"
    grid[4][13] = "R"
    grid[5][13] = "D"
    # Body box x4..11 rows 7..11
    for y in range(7, 12):
        for x in range(4, 12):
            grid[y][x] = "M"
    for x in range(4, 12):
        grid[11][x] = "D"
    grid[7][4] = "L"
    grid[7][5] = "L"
    grid[7][11] = "D"
    # Chest panel with lights
    for y in (8, 9):
        for x in range(6, 10):
            grid[y][x] = "B"
    if eyes == "open":
        grid[8][6] = "Y"
        grid[8][9] = "Y"
        grid[9][7] = "G"
        grid[9][8] = "T"
    else:
        grid[8][7] = "Y"
        grid[8][8] = "Y"
        grid[9][6] = "G"
        grid[9][9] = "T"
    # Legs x5-6 and x9-10 rows 12-14
    for y in (12, 13):
        for x in (5, 6, 9, 10):
            grid[y][x] = "D" if x in (6, 10) else "M"
    for x in (4, 5, 6, 9, 10, 11):
        grid[14][x] = "K"
    # Left arm fixed ring-down
    for x, y, key in ((3, 8, "D"), (2, 9, "R"), (2, 10, "R"), (2, 11, "Y")):
        grid[y][x] = key
    # Right arm wave pose
    if arm == "down":
        for x, y, key in ((12, 8, "D"), (13, 9, "R"), (13, 10, "R"), (13, 11, "Y")):
            grid[y][x] = key
    elif arm == "out":
        for x, y, key in ((12, 8, "D"), (13, 8, "R"), (13, 9, "R"), (13, 10, "Y")):
            grid[y][x] = key
    elif arm == "up":
        for x, y, key in ((12, 7, "D"), (13, 6, "R"), (13, 5, "R"), (13, 4, "Y")):
            grid[y][x] = key
    else:  # wave high
        for x, y, key in ((12, 6, "D"), (13, 5, "R"), (13, 4, "R"), (12, 3, "Y")):
            grid[y][x] = key
    return tighten(grid)


def _build_robot() -> MotifArtwork:
    return motif(
        "robot",
        palette=_ROBOT_PALETTE,
        poses=(
            ("arm-down", _robot_frame("down", "R", "open")),
            ("arm-out", _robot_frame("out", "R", "open")),
            ("arm-up", _robot_frame("up", "Y", "open")),
            ("wave-blink", _robot_frame("wave", "R", "blink")),
            ("arm-down-again", _robot_frame("down", "Y", "open")),
        ),
        durations=(220, 170, 180, 130, 180),
        visual_subject="Boxy lavender toy robot with a teal screen face, red ear knobs, glowing antenna, and a waving arm",
        action="The robot raises its right arm to wave, its antenna blinks red and gold, and its screen eyes blink",
        rationale_note=(
            "A colourful boxy toy robot with a screen face and antenna captures playful robotic-toy "
            "songs; the arm wave, antenna blink, and screen blink are distinct readable gestures."
        ),
        notes=(
            "Authored 16x16 poses: right arm moves down/out/up/wave while the antenna alternates red "
            "and gold and the screen eyes blink."
        ),
        category="character",
        family="gesture",
        primary="arm_wave",
        secondary="antenna_blink",
        direction="none",
        loop="seamless",
        sequence="arm down -> arm out -> arm up -> wave with blink -> arm down with gold antenna -> loop",
        keywords=("robot", "robots", "robotic", "android", "machine", "toy", "toys", "chattermax", "gadget"),
        phrases=("toy bird", "robot dance"),
        composition="Tall boxy robot fills the centre from antenna to feet; the waving arm uses the right margin and the left arm balances.",
        palette_description="lavender metal with pale highlight and indigo shade, teal screen and chest lights, coral ear knobs, gold antenna and hands",
    )


MOTIFS: dict[str, MotifArtwork] = {
    item.motif_id: item
    for item in (
        _build_dancer(),
        _build_skeleton(),
        _build_ghost(),
        _build_robot(),
    )
}
