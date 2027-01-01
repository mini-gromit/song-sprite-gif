"""Shared building blocks for curated native 16x16 motifs."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Sequence

from ..errors import DrawingError
from ..models import RGBA, AnimationConfig, AuthoredFrame, DesignMetadata
from ..taxonomy import is_valid_motion_token

SIZE = 16


@dataclass(frozen=True)
class MotifArtwork:
    motif_id: str
    palette: dict[str, RGBA]
    grid: tuple[str, ...]
    frames: tuple[AuthoredFrame, ...]
    animation: AnimationConfig
    visual_subject: str
    action: str
    rationale_note: str
    notes: str
    design: DesignMetadata
    keywords: tuple[str, ...] = ()
    phrases: tuple[str, ...] = ()
    composition: str = ""
    palette_description: str = ""
    environment_description: str | None = None
    visual_constraints: str = (
        "native 16x16, transparent background, 1px transparent border, "
        "<=12 opaque colours, authored poses, no antialiasing"
    )
    width: int = SIZE
    height: int = SIZE


def rows(*lines: str) -> tuple[str, ...]:
    if len(lines) != SIZE:
        raise DrawingError(f"Expected {SIZE} rows, got {len(lines)}.")
    for index, line in enumerate(lines):
        if len(line) != SIZE:
            raise DrawingError(f"Row {index} has {len(line)} columns; expected {SIZE}: {line!r}")
    for line in (lines[0], lines[-1]):
        if any(ch != "." for ch in line):
            raise DrawingError("Artwork must keep a transparent top and bottom border row.")
    for line in lines:
        if line[0] != "." or line[-1] != ".":
            raise DrawingError("Artwork must keep transparent left and right border columns.")
    return tuple(lines)


def blank() -> list[list[str]]:
    return [["." for _ in range(SIZE)] for _ in range(SIZE)]


def put(grid: list[list[str]], x: int, y: int, key: str) -> None:
    if not (0 < x < SIZE - 1 and 0 < y < SIZE - 1):
        raise DrawingError(f"Pixel ({x}, {y}) is outside the safe 14x14 interior.")
    grid[y][x] = key


def fill(grid: list[list[str]], x0: int, y0: int, x1: int, y1: int, key: str) -> None:
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            put(grid, x, y, key)


def mirror(grid: list[list[str]], x: int, y: int, key: str) -> None:
    put(grid, x, y, key)
    put(grid, SIZE - 1 - x, y, key)


def tighten(grid: list[list[str]]) -> tuple[str, ...]:
    return tuple("".join(row) for row in grid)


def paint_ellipse(
    grid: list[list[str]],
    cx: float,
    cy: float,
    rx: float,
    ry: float,
    key: str,
    *,
    predicate=None,
) -> None:
    """Paint pixels whose centres fall inside an ellipse (optionally filtered)."""
    for y in range(1, SIZE - 1):
        for x in range(1, SIZE - 1):
            dx = (x - cx) / (rx + 0.5)
            dy = (y - cy) / (ry + 0.5)
            if dx * dx + dy * dy <= 1.0:
                if predicate is None or predicate(x, y):
                    put(grid, x, y, key)


def paint_ring(
    grid: list[list[str]],
    cx: float,
    cy: float,
    outer_rx: float,
    outer_ry: float,
    inner_rx: float,
    inner_ry: float,
    key: str,
    *,
    predicate=None,
) -> None:
    for y in range(1, SIZE - 1):
        for x in range(1, SIZE - 1):
            ox = (x - cx) / (outer_rx + 0.5)
            oy = (y - cy) / (outer_ry + 0.5)
            ix = (x - cx) / (inner_rx + 0.5)
            iy = (y - cy) / (inner_ry + 0.5)
            if ox * ox + oy * oy <= 1.0 and ix * ix + iy * iy > 1.0:
                if predicate is None or predicate(x, y):
                    put(grid, x, y, key)


def replace_pixels(base: Sequence[str], edits: Iterable[tuple[int, int, str]]) -> tuple[str, ...]:
    """Return a copy of *base* with individual pixels changed ('.' erases)."""
    grid = [list(row) for row in base]
    for x, y, key in edits:
        if not (0 < x < SIZE - 1 and 0 < y < SIZE - 1):
            raise DrawingError(f"Pixel ({x}, {y}) is outside the safe 14x14 interior.")
        if len(key) != 1:
            raise DrawingError("Pixel key must be a single character.")
        grid[y][x] = key
    return tuple("".join(row) for row in grid)


def shift_grid(base: Sequence[str], dx: int, dy: int) -> tuple[str, ...]:
    """Translate the whole drawing while preserving the 1px transparent border."""
    out = [["." for _ in range(SIZE)] for _ in range(SIZE)]
    for y, row in enumerate(base):
        for x, ch in enumerate(row):
            if ch == ".":
                continue
            nx, ny = x + dx, y + dy
            if not (1 <= nx <= SIZE - 2 and 1 <= ny <= SIZE - 2):
                raise DrawingError(
                    f"Shift ({dx}, {dy}) moves pixel ({x}, {y}) outside the safe 14x14 interior."
                )
            out[ny][nx] = ch
    return tuple("".join(row) for row in out)


def combine(*layers: Sequence[str]) -> tuple[str, ...]:
    """Overlay non-transparent pixels of later layers on earlier layers."""
    out = [list(row) for row in layers[0]]
    for layer in layers[1:]:
        for y, row in enumerate(layer):
            for x, ch in enumerate(row):
                if ch != ".":
                    out[y][x] = ch
    return tuple("".join(row) for row in out)


def blank_grid() -> tuple[str, ...]:
    return tuple("." * SIZE for _ in range(SIZE))


def draw_pixels(points: Iterable[tuple[int, int, str]], base: Sequence[str] | None = None) -> tuple[str, ...]:
    grid = [list(row) for row in (base if base is not None else blank_grid())]
    for x, y, key in points:
        if not (0 < x < SIZE - 1 and 0 < y < SIZE - 1):
            raise DrawingError(f"Pixel ({x}, {y}) is outside the safe 14x14 interior.")
        grid[y][x] = key
    return tuple("".join(row) for row in grid)


def authored(
    names_and_grids: Sequence[tuple[str, tuple[str, ...]]],
    durations: Sequence[int],
) -> tuple[AnimationConfig, tuple[AuthoredFrame, ...]]:
    if len(names_and_grids) < 2:
        raise DrawingError("Authored animation needs at least two poses.")
    if len(names_and_grids) != len(durations):
        raise DrawingError("Per-frame durations must match the number of poses.")
    frames = tuple(AuthoredFrame(name=name, grid=grid) for name, grid in names_and_grids)
    for frame in frames:
        rows(*frame.grid)
    animation = AnimationConfig(
        type="authored",
        frame_count=len(frames),
        frame_duration_ms=100,
        params={},
        frame_durations_ms=tuple(durations),
    )
    return animation, frames


def design(
    category: str,
    family: str,
    primary: str,
    *,
    secondary: str | None = None,
    environment: str | None = None,
    direction: str = "none",
    loop: str = "seamless",
    sequence: str | None = None,
) -> DesignMetadata:
    for motion in (primary, secondary, environment):
        if motion is not None and not is_valid_motion_token(motion):
            raise DrawingError(f"Invalid motion token: {motion!r}")
    return DesignMetadata(
        subject_category=category,
        animation_family=family,
        primary_motion=primary,
        secondary_motion=secondary,
        environment_motion=environment,
        movement_direction=direction,
        loop_behavior=loop,
        frame_sequence=sequence,
    )


def motif(
    motif_id: str,
    *,
    palette: dict[str, RGBA],
    poses: Sequence[tuple[str, tuple[str, ...]]],
    durations: Sequence[int],
    visual_subject: str,
    action: str,
    rationale_note: str,
    notes: str,
    category: str,
    family: str,
    primary: str,
    secondary: str | None = None,
    environment: str | None = None,
    direction: str = "none",
    loop: str = "seamless",
    sequence: str | None = None,
    keywords: tuple[str, ...] = (),
    phrases: tuple[str, ...] = (),
    composition: str = "",
    palette_description: str = "",
    environment_description: str | None = None,
) -> MotifArtwork:
    animation, frames = authored(poses, durations)
    base_grid = frames[0].grid
    return MotifArtwork(
        motif_id=motif_id,
        palette=dict(palette),
        grid=base_grid,
        frames=frames,
        animation=animation,
        visual_subject=visual_subject,
        action=action,
        rationale_note=rationale_note,
        notes=notes,
        design=design(
            category,
            family,
            primary,
            secondary=secondary,
            environment=environment,
            direction=direction,
            loop=loop,
            sequence=sequence,
        ),
        keywords=keywords,
        phrases=phrases,
        composition=composition,
        palette_description=palette_description,
        environment_description=environment_description,
    )
