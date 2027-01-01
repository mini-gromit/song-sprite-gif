"""Plants, water, and natural environment motifs."""

from __future__ import annotations

from .base import (
    MotifArtwork,
    blank,
    combine,
    draw_pixels,
    motif,
    paint_ellipse,
    put,
    replace_pixels,
    rows,
    shift_grid,
    tighten,
)

# ---------------------------------------------------------------------------
# Blooming flower - "Bloom" / "Lovely Day" / "Lavender Girl"
# ---------------------------------------------------------------------------

_FLOWER_PALETTE = {
    "P": (246, 122, 168, 255),
    "L": (255, 190, 212, 255),
    "D": (192, 72, 128, 255),
    "Y": (255, 212, 86, 255),
    "O": (236, 150, 48, 255),
    "G": (88, 178, 106, 255),
    "H": (152, 222, 142, 255),
    "S": (48, 126, 84, 255),
}


def _flower_stem() -> list[list[str]]:
    grid = blank()
    for y in range(9, 14):
        put(grid, 7, y, "G")
        put(grid, 8, y, "S")
    # Two spreading leaves
    for x, y, key in (
        (2, 11, "G"), (3, 11, "H"), (4, 11, "G"), (5, 11, "S"), (6, 11, "G"),
        (1, 12, "G"), (2, 12, "G"), (9, 11, "G"), (10, 11, "G"), (11, 11, "H"), (12, 11, "G"), (13, 11, "S"),
        (9, 12, "G"), (10, 12, "S"), (11, 12, "G"), (12, 12, "G"), (13, 12, "G"),
        (1, 10, "H"), (2, 10, "G"), (3, 10, "S"), (4, 10, "G"), (11, 10, "G"), (12, 10, "H"), (13, 10, "S"), (14, 10, "G"),
    ):
        if 0 < x < 15 and 0 < y < 15:
            grid[y][x] = key
    return grid


def _flower_head(state: str) -> list[list[str]]:
    grid = blank()
    if state == "bud":
        paint_ellipse(grid, 7.5, 5.5, 1.8, 3.0, "P")
        for x, y, key in ((6, 4, "L"), (7, 3, "L"), (8, 3, "L"), (9, 5, "D"), (9, 6, "D"), (8, 8, "D"), (6, 7, "G"), (9, 7, "G"), (7, 8, "G"), (8, 8, "G")):
            if 0 < x < 15 and 0 < y < 15:
                grid[y][x] = key
    elif state == "half":
        paint_ellipse(grid, 7.5, 4.0, 1.7, 1.8, "P")
        paint_ellipse(grid, 4.8, 6.2, 1.6, 1.8, "P")
        paint_ellipse(grid, 10.2, 6.2, 1.6, 1.8, "P")
        paint_ellipse(grid, 7.5, 6.4, 1.4, 1.2, "Y")
        for x, y, key in ((5, 5, "L"), (6, 4, "L"), (9, 4, "L"), (10, 6, "D"), (5, 7, "D"), (7, 6, "O"), (8, 7, "O")):
            if grid[y][x] == "P" or grid[y][x] == "Y":
                grid[y][x] = key
    else:  # full
        paint_ellipse(grid, 7.5, 3.0, 2.1, 1.9, "P")
        paint_ellipse(grid, 4.1, 5.2, 2.0, 2.0, "P")
        paint_ellipse(grid, 10.9, 5.2, 2.0, 2.0, "P")
        paint_ellipse(grid, 5.2, 7.9, 1.8, 1.8, "P")
        paint_ellipse(grid, 9.8, 7.9, 1.8, 1.8, "P")
        paint_ellipse(grid, 7.5, 6.0, 2.0, 1.8, "Y")
        for x, y, key in (
            (6, 2, "L"), (7, 2, "L"), (3, 4, "L"), (4, 4, "L"), (10, 4, "L"), (11, 4, "L"),
            (12, 6, "D"), (11, 7, "D"), (10, 8, "D"), (4, 8, "D"), (3, 7, "D"),
            (7, 6, "O"), (8, 7, "O"), (6, 7, "O"), (8, 5, "O"),
        ):
            if 0 < x < 15 and 0 < y < 15 and grid[y][x] != ".":
                grid[y][x] = key
    return grid


def _flower_frame(state: str, head_dx: int = 0) -> tuple[str, ...]:
    grid = blank()
    stem = _flower_stem()
    head = _flower_head(state)
    if head_dx:
        head = [list(row) for row in shift_grid(tighten(head), head_dx, 0)]
        head = [list(row) for row in head]
    for layer in (stem, head):
        for y, row in enumerate(layer):
            for x, ch in enumerate(row):
                if ch != ".":
                    grid[y][x] = ch
    return tighten(grid)


def _build_flower() -> MotifArtwork:
    return motif(
        "flower",
        palette=_FLOWER_PALETTE,
        poses=(
            ("bud", _flower_frame("bud")),
            ("opening", _flower_frame("half")),
            ("full-bloom", _flower_frame("full")),
            ("bloom-sway", _flower_frame("full", 1)),
            ("closing", _flower_frame("half")),
        ),
        durations=(360, 160, 440, 220, 160),
        visual_subject="Pink five-petal flower on a green stem with two leaves opening from bud to full bloom",
        action="The flower opens from a tight pink bud into a wide golden-hearted bloom, sways, and folds halfway back",
        rationale_note=(
            "A literal bloom loop for flower songs: a tight bud opens through a half-open pose to a "
            "wide five-petal blossom, giving the title real growth rather than a pulse."
        ),
        notes=(
            "Authored 16x16 poses: bud, half-open, full bloom, right-leaning sway, half-open closing; "
            "stem and leaves stay anchored while the blossom opens outward."
        ),
        category="plant",
        family="growth_bloom",
        primary="bloom_open",
        secondary="leaf_sway",
        direction="outward",
        loop="cycle",
        sequence="bud -> opening -> full bloom -> bloom sway -> closing -> loop",
        keywords=("flower", "flowers", "bloom", "blooms", "blooming", "blossom", "blossoms", "petal", "petals", "lavender", "rose", "daisy", "garden", "sunflower", "tulip"),
        phrases=("paper kites", "in bloom", "flower blooming"),
        composition="Blossom fills the upper centre on the widest pose; the stem anchors the middle and leaves spread into the lower corners.",
        palette_description="rose-pink petals with pale pink highlights and raspberry shade, gold and amber heart, three leaf greens",
    )


# ---------------------------------------------------------------------------
# Water lily - "Ophelia" / "Ripple" (plant / petal_open + ripple)
# ---------------------------------------------------------------------------

_LILY_PALETTE = {
    "P": (250, 148, 190, 255),
    "L": (255, 208, 226, 255),
    "D": (204, 90, 148, 255),
    "Y": (255, 214, 88, 255),
    "O": (236, 152, 48, 255),
    "G": (86, 182, 128, 255),
    "H": (148, 226, 170, 255),
    "S": (44, 126, 104, 255),
    "B": (52, 140, 172, 255),
    "T": (128, 216, 224, 255),
    "W": (240, 252, 252, 255),
}


def _lily_pond(ripple: str) -> list[list[str]]:
    grid = blank()
    # Pond water rows 10..14
    spans = {10: (2, 13), 11: (1, 14), 12: (1, 14), 13: (2, 13), 14: (3, 12)}
    for y, (x0, x1) in spans.items():
        for x in range(x0, x1 + 1):
            put(grid, x, y, "B")
    # Lily pad centred slightly left
    paint_ellipse(grid, 7.5, 11.6, 4.8, 1.7, "G")
    paint_ellipse(grid, 7.5, 11.6, 3.8, 1.0, "H")
    for x, y, key in ((3, 11, "H"), (4, 11, "H"), (9, 12, "S"), (10, 12, "S"), (11, 12, "S"), (12, 11, "S")):
        if 0 < x < 15 and 0 < y < 15 and grid[y][x] != ".":
            grid[y][x] = key
    # Water ripples
    if ripple == "wide":
        for x, y in ((1, 10), (2, 10), (13, 10), (14, 10), (1, 12), (14, 12), (2, 13), (13, 13)):
            if 0 < x < 15 and 0 < y < 15:
                grid[y][x] = "T"
    elif ripple == "tight":
        for x, y in ((2, 10), (3, 10), (12, 10), (13, 10), (2, 13), (13, 13)):
            if 0 < x < 15 and 0 < y < 15:
                grid[y][x] = "T"
    else:
        for x, y in ((1, 10), (14, 10), (3, 13), (12, 13)):
            if 0 < x < 15 and 0 < y < 15:
                grid[y][x] = "W"
    return grid


def _lily_head(state: str) -> list[list[str]]:
    grid = blank()
    if state == "bud":
        paint_ellipse(grid, 7.5, 6.2, 1.7, 3.0, "P")
        for x, y, key in ((6, 4, "L"), (7, 3, "L"), (9, 6, "D"), (9, 7, "D"), (8, 8, "D"), (6, 9, "G"), (7, 9, "G"), (8, 9, "G"), (9, 9, "G")):
            if 0 < x < 15 and 0 < y < 15:
                grid[y][x] = key
    elif state == "half":
        paint_ellipse(grid, 7.5, 4.4, 1.8, 1.8, "P")
        paint_ellipse(grid, 5.1, 6.6, 1.7, 1.6, "P")
        paint_ellipse(grid, 9.9, 6.6, 1.7, 1.6, "P")
        paint_ellipse(grid, 7.5, 7.0, 1.4, 1.2, "Y")
        for x, y, key in ((5, 5, "L"), (6, 4, "L"), (9, 4, "L"), (10, 7, "D"), (5, 8, "D"), (7, 6, "O"), (8, 7, "O")):
            if 0 < x < 15 and 0 < y < 15 and grid[y][x] in ("P", "Y"):
                grid[y][x] = key
    else:
        paint_ellipse(grid, 7.5, 3.4, 2.0, 1.9, "P")
        paint_ellipse(grid, 4.4, 5.5, 1.9, 1.8, "P")
        paint_ellipse(grid, 10.6, 5.5, 1.9, 1.8, "P")
        paint_ellipse(grid, 5.4, 8.0, 1.7, 1.6, "P")
        paint_ellipse(grid, 9.6, 8.0, 1.7, 1.6, "P")
        paint_ellipse(grid, 7.5, 6.4, 2.0, 1.7, "Y")
        for x, y, key in (
            (6, 2, "L"), (7, 2, "L"), (3, 4, "L"), (4, 4, "L"), (10, 4, "L"), (11, 4, "L"),
            (12, 7, "D"), (11, 8, "D"), (4, 8, "D"), (3, 7, "D"),
            (7, 6, "O"), (8, 7, "O"), (6, 7, "O"),
        ):
            if 0 < x < 15 and 0 < y < 15 and grid[y][x] != ".":
                grid[y][x] = key
    return grid


def _lily_frame(state: str, ripple: str) -> tuple[str, ...]:
    grid = blank()
    for layer in (_lily_pond(ripple), _lily_head(state)):
        for y, row in enumerate(layer):
            for x, ch in enumerate(row):
                if ch != ".":
                    grid[y][x] = ch
    return tighten(grid)


def _build_water_lily() -> MotifArtwork:
    return motif(
        "water_lily",
        palette=_LILY_PALETTE,
        poses=(
            ("bud", _lily_frame("bud", "calm")),
            ("opening", _lily_frame("half", "tight")),
            ("full-bloom", _lily_frame("full", "wide")),
            ("ripple-spread", _lily_frame("full", "calm")),
            ("closing", _lily_frame("half", "tight")),
        ),
        durations=(340, 160, 400, 200, 160),
        visual_subject="Pink water lily with a golden heart opening on a green lily pad surrounded by pond ripples",
        action="The water lily opens its petals while aqua ripples spread outward across the teal pond",
        rationale_note=(
            "A lily pad, pink petals, and spreading ripples turn water/flower titles into a small "
            "pond scene; petals open while the environment ripples in response."
        ),
        notes=(
            "Authored 16x16 poses: closed bud, half-open, full bloom with wide ripples, settled "
            "ripples, and a half-open closing pose on the anchored lily pad."
        ),
        category="plant",
        family="growth_bloom",
        primary="petal_open",
        secondary="pad_bob",
        environment="water_ripple",
        direction="outward",
        loop="cycle",
        sequence="bud -> opening -> full bloom with wide ripple -> ripple settles -> closing -> loop",
        keywords=("lily", "lotus", "pond", "lake", "water", "ripple", "ripples", "ophelia"),
        phrases=("water lily", "lily pad", "still water"),
        composition="Pond spans the lower half; lily pad and flower centre the composition with the blossom rising above the waterline.",
        palette_description="pink petals with pale highlights and raspberry shade, gold heart, three pond greens, three teal water tones",
        environment_description="Concentric aqua ripples expand across the pond around the lily pad",
    )


# ---------------------------------------------------------------------------
# Ocean wave - "Riptide" (environment / wave_roll + foam_spray)
# ---------------------------------------------------------------------------

_WAVE_PALETTE = {
    "D": (32, 82, 158, 255),
    "B": (56, 132, 210, 255),
    "T": (92, 190, 224, 255),
    "A": (164, 232, 238, 255),
    "W": (250, 252, 248, 255),
    "C": (208, 236, 242, 255),
    "O": (156, 214, 236, 255),
}


def _wave_grid(lines: tuple[str, ...]) -> tuple[str, ...]:
    return rows(*lines)


def _build_wave() -> MotifArtwork:
    swell = replace_pixels(
        _wave_grid(
            (
                "................",
                "................",
                "................",
                "................",
                "................",
                ".......WW.......",
                "......WWWW......",
                ".....WWTTWW.....",
                "....WTTTBBBW....",
                "...WTTBBBBBBW...",
                "..TTBBBBBBBBBB..",
                ".TBBBBBBBBBBBBB.",
                ".BBBBBBBBBBBBBB.",
                "..BBBBBBBBBBBB..",
                "...DDDDDDDDDD...",
                "................",
            )
        ),
        ((5, 9, "A"), (6, 10, "A"), (4, 10, "A"), (8, 11, "A"), (10, 9, "C")),
    )
    curl = replace_pixels(
        _wave_grid(
            (
                "................",
                "......WWWW......",
                ".....WWTTWW.....",
                "....WWTTTBBW....",
                "..WWTTTTTBBBBWW.",
                "..WWTTTBBBBBBWW.",
                "..WTTTBBBB......",
                "..WTTBBBBB......",
                "..WTTBBBBBBB....",
                ".WTTBBBBBBBBB...",
                ".TTBBBBBBBBBBBB.",
                ".BBBBBBBBBBBBBB.",
                ".BBBBBBBBBBBBBB.",
                "..BBBBBBBBBBBB..",
                "...DDDDDDDDDD...",
                "................",
            )
        ),
        (
            (13, 7, "W"), (12, 8, "T"), (13, 9, "W"), (4, 6, "C"), (5, 8, "A"), (4, 9, "A"),
            (6, 10, "A"), (7, 11, "A"), (3, 10, "A"), (10, 11, "D"), (11, 12, "D"), (12, 13, "D"),
        ),
    )
    crash = replace_pixels(
        _wave_grid(
            (
                "................",
                "................",
                "..W..WW...W.....",
                ".WWWWWWWWWWW....",
                ".WWTTTTTTTWW....",
                "..WTTBBBBBBW....",
                "..TTBBBBBBBBW...",
                ".TTBBBBBBBBBBB..",
                ".TBBBBBBBBBBBBB.",
                ".BBBBBBBBBBBBBB.",
                ".BBBBBBBBBBBBBB.",
                ".BBBBBBBBBBBBBB.",
                "..BBBBBBBBBBBB..",
                "...BBBBBBBBBB...",
                "....DDDDDDDD....",
                "................",
            )
        ),
        ((4, 7, "A"), (5, 8, "A"), (3, 9, "A"), (6, 10, "A"), (8, 11, "A"), (7, 4, "C"), (9, 4, "A")),
    )
    settle = replace_pixels(
        _wave_grid(
            (
                "................",
                "................",
                "................",
                "................",
                "..W...W....W....",
                "....W...W.......",
                "....WWTTTW......",
                "..WWTTTTTTTW....",
                ".WTTTBBBBBBBW...",
                ".TTBBBBBBBBBBB..",
                ".BBBBBBBBBBBBBB.",
                ".BBBBBBBBBBBBBB.",
                "..BBBBBBBBBBBB..",
                "...BBBBBBBBBB...",
                "....DDDDDDDD....",
                "................",
            )
        ),
        ((5, 8, "A"), (4, 9, "A"), (6, 10, "A"), (8, 11, "A"), (7, 7, "C")),
    )
    return motif(
        "wave",
        palette=_WAVE_PALETTE,
        poses=(
            ("curl", curl),
            ("crash", crash),
            ("settle", settle),
            ("swell", swell),
        ),
        durations=(260, 150, 280, 180),
        visual_subject="Curling deep-blue ocean wave with teal water, a white foam crest, and flying spray",
        action="The wave swells, curls over into a white foaming crest, crashes, and gathers itself again",
        rationale_note=(
            "A literal tidal wave for riptide and ocean titles: the whole shape changes from swell "
            "to curl to crash, so the motion is the subject rather than an effect around it."
        ),
        notes=(
            "Authored 16x16 poses: swell, curl, crash with scattered white foam, and settling "
            "water; adjacent poses change the silhouette visibly."
        ),
        category="environment",
        family="environment",
        primary="wave_roll",
        secondary="foam_spray",
        direction="right",
        loop="seamless",
        sequence="curl -> crash -> settle -> swell -> loop",
        keywords=("wave", "waves", "ocean", "sea", "tide", "riptide", "surf", "surfing", "waterfall", "water"),
        phrases=("ocean wave", "big wave", "ride the wave", "riptide"),
        composition="The breaking crest fills the upper-left to centre while the water mass anchors the lower two thirds.",
        palette_description="deep ocean blue, ocean blue, teal, aqua highlight, and three white/foam shades",
        environment_description="The entire wave shape rolls and breaks as the primary subject",
    )


MOTIFS: dict[str, MotifArtwork] = {
    item.motif_id: item
    for item in (
        _build_flower(),
        _build_water_lily(),
        _build_wave(),
    )
}
