"""Shared test builders and fixtures helpers."""

from __future__ import annotations

from song_sprite_gif.models import (
    SCHEMA_VERSION,
    STRATEGY_AI,
    AnimationConfig,
    AuthoredFrame,
    ProvenanceEntry,
    SongInfo,
    SpriteAsset,
    TRANSPARENT,
)

BASE_PALETTE: dict[str, tuple[int, int, int, int]] = {
    "K": (30, 30, 46, 255),
    "A": (240, 140, 60, 255),
    "B": (255, 220, 90, 255),
    "C": (120, 200, 190, 255),
    "D": (255, 250, 240, 255),
}

# 10x10 test badge: 5 opaque colors, 25 opaque pixels, margins >= 2 on every side.
BASE_GRID: tuple[str, ...] = (
    "..........",
    "..........",
    "..KKKKK...",
    "..KAAAK...",
    "..KABAK...",
    "..KACDK...",
    "..KKKKK...",
    "..........",
    "..........",
    "..........",
)


def grid_from_pixels(
    width: int, height: int, pixels: dict[tuple[int, int], str]
) -> tuple[str, ...]:
    """Build a character grid from sparse (x, y) -> key pixels."""
    rows = [[TRANSPARENT] * width for _ in range(height)]
    for (x, y), key in pixels.items():
        rows[y][x] = key
    return tuple("".join(row) for row in rows)


def shift_grid(
    grid: tuple[str, ...], dx: int, dy: int, width: int, height: int
) -> tuple[str, ...]:
    rows = [[TRANSPARENT] * width for _ in range(height)]
    for y, row in enumerate(grid):
        for x, ch in enumerate(row):
            if ch != TRANSPARENT and 0 <= x + dx < width and 0 <= y + dy < height:
                rows[y + dy][x + dx] = ch
    return tuple("".join(row) for row in rows)


def grid_bbox(grid: tuple[str, ...]) -> tuple[int, int, int, int] | None:
    coords = [
        (x, y)
        for y, row in enumerate(grid)
        for x, ch in enumerate(row)
        if ch != TRANSPARENT
    ]
    if not coords:
        return None
    xs = [x for x, _ in coords]
    ys = [y for _, y in coords]
    return min(xs), min(ys), max(xs), max(ys)


def make_asset(**changes: object) -> SpriteAsset:
    """Create a valid AI-strategy fixture asset with selective overrides."""
    fields: dict[str, object] = {
        "schema_version": SCHEMA_VERSION,
        "song": SongInfo("Mini Song", "Test Artist"),
        "authoring_strategy": STRATEGY_AI,
        "visual_subject": "Small test badge",
        "source_rationale": "Synthetic test fixture used only by automated tests.",
        "confidence": "high",
        "width": 10,
        "height": 10,
        "palette": dict(BASE_PALETTE),
        "grid": BASE_GRID,
        "animation": AnimationConfig(
            type="bob", frame_count=4, frame_duration_ms=100, params={"amplitude": 1}
        ),
        "frames": (),
        "provenance": (
            ProvenanceEntry(type="verified", note="Test fixture fact.", source="Unit test"),
            ProvenanceEntry(type="interpretation", note="Test fixture design."),
        ),
        "notes": "Synthetic fixture asset.",
    }
    fields.update(changes)
    return SpriteAsset(**fields)  # type: ignore[arg-type]


def make_authored_asset(**changes: object) -> SpriteAsset:
    """Create a valid authored-animation fixture asset with two explicit frames."""
    frames = (
        AuthoredFrame(name="rest", grid=BASE_GRID),
        AuthoredFrame(name="lean", grid=shift_grid(BASE_GRID, 1, 0, 10, 10)),
    )
    defaults: dict[str, object] = {
        "animation": AnimationConfig(
            type="authored", frame_count=2, frame_duration_ms=120, params={}
        ),
        "frames": frames,
    }
    defaults.update(changes)
    return make_asset(**defaults)  # type: ignore[arg-type]


def make_static_asset(**changes: object) -> SpriteAsset:
    defaults: dict[str, object] = {
        "animation": AnimationConfig(type="none", frame_count=1, frame_duration_ms=100, params={})
    }
    defaults.update(changes)
    return make_asset(**defaults)  # type: ignore[arg-type]


def make_roomy_asset(**changes: object) -> SpriteAsset:
    """16x16 mini badge centred with generous margins for larger motions."""
    grid = shift_grid(BASE_GRID, 3, 3, 16, 16)
    defaults: dict[str, object] = {
        "width": 16,
        "height": 16,
        "grid": grid,
        "animation": AnimationConfig(
            type="sway", frame_count=8, frame_duration_ms=80, params={"amplitude": 2}
        ),
    }
    defaults.update(changes)
    return make_asset(**defaults)  # type: ignore[arg-type]
