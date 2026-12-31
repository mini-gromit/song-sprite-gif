"""Deterministic animation engine.

Turns a validated sprite asset into an ordered list of full-canvas character
grids. Procedural motions use integer pixel operations and simple closed-form
loops; authored animation returns explicit pose frames unchanged.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from .errors import AnimationError
from .models import MAX_FRAME_COUNT, SpriteAsset, TRANSPARENT

SUPPORTED_ANIMATION_TYPES = ("none", "bob", "sway", "pulse", "sparkle", "authored")
PROCEDURAL_ANIMATION_TYPES = ("bob", "sway", "pulse", "sparkle")
AUTHORED_ANIMATION_TYPE = "authored"

MIN_FRAME_DURATION_MS = 20
MAX_FRAME_DURATION_MS = 60_000
MIN_PROCEDURAL_FRAME_COUNT = 4
MAX_SPARKLE_POINTS = 16


@dataclass(frozen=True)
class Frame:
    """One full-canvas frame of an animated sprite with its playback duration."""

    index: int
    name: str
    grid: tuple[str, ...]
    duration_ms: int = 0


def generate_frames(asset: SpriteAsset) -> list[Frame]:
    """Build all frames for an asset, raising AnimationError on invalid setup."""
    animation = asset.animation
    animation_type = animation.type

    if animation_type not in SUPPORTED_ANIMATION_TYPES:
        raise AnimationError(
            f"Unsupported animation type '{animation_type}'. "
            f"Supported types: {', '.join(SUPPORTED_ANIMATION_TYPES)}."
        )
    _check_common_config(animation)

    params = animation.params
    if not isinstance(params, Mapping):
        raise AnimationError("animation.params must be an object")

    if animation_type == "none":
        _require_params(params, set(), animation_type)
        if animation.frame_count != 1:
            raise AnimationError("Animation 'none' must use frame_count 1.")
        built = [Frame(index=0, name="base", grid=asset.grid)]
    elif animation_type in ("bob", "sway"):
        built = _translate_frames(asset)
    elif animation_type == "pulse":
        built = _pulse_frames(asset)
    elif animation_type == "sparkle":
        built = _sparkle_frames(asset)
    else:
        built = _authored_frames(asset)

    durations = animation.effective_durations()
    return [
        Frame(
            index=frame.index,
            name=frame.name,
            grid=frame.grid,
            duration_ms=durations[frame.index],
        )
        for frame in built
    ]


def _check_common_config(animation: Any) -> None:
    frame_count = animation.frame_count
    duration_ms = animation.frame_duration_ms
    if not _is_int(frame_count) or not 1 <= frame_count <= MAX_FRAME_COUNT:
        raise AnimationError(
            f"animation.frame_count must be an integer between 1 and {MAX_FRAME_COUNT}."
        )
    if not _is_int(duration_ms):
        raise AnimationError("animation.frame_duration_ms must be an integer.")
    _check_duration(duration_ms, "animation.frame_duration_ms")

    per_frame = animation.frame_durations_ms
    if per_frame:
        if len(per_frame) != frame_count:
            raise AnimationError(
                f"animation.frame_durations_ms has {len(per_frame)} entries but frame_count is "
                f"{frame_count}; provide exactly one duration per frame."
            )
        for index, value in enumerate(per_frame):
            if not _is_int(value):
                raise AnimationError(
                    f"animation.frame_durations_ms[{index}] must be an integer."
                )
            _check_duration(value, f"animation.frame_durations_ms[{index}]")


def _check_duration(duration_ms: int, label: str) -> None:
    if not MIN_FRAME_DURATION_MS <= duration_ms <= MAX_FRAME_DURATION_MS:
        raise AnimationError(
            f"{label} must be between {MIN_FRAME_DURATION_MS} and {MAX_FRAME_DURATION_MS} ms."
        )
    if duration_ms % 10 != 0:
        raise AnimationError(
            f"{label} must be a multiple of 10 ms so GIF timing is exact."
        )


def _require_params(params: Mapping[str, Any], allowed: set[str], animation_type: str) -> None:
    unknown = sorted(set(params) - allowed)
    if unknown:
        raise AnimationError(
            f"Animation '{animation_type}' has unknown parameter(s): {', '.join(unknown)}."
        )


def _translate_frames(asset: SpriteAsset) -> list[Frame]:
    animation = asset.animation
    animation_type = animation.type
    _require_params(animation.params, {"amplitude"}, animation_type)
    amplitude = animation.params.get("amplitude")
    if not _is_int(amplitude) or not 1 <= amplitude <= 16:
        raise AnimationError(
            f"Animation '{animation_type}' requires integer 'amplitude' between 1 and 16."
        )
    if animation.frame_count < MIN_PROCEDURAL_FRAME_COUNT:
        raise AnimationError(
            f"Animation '{animation_type}' requires frame_count of at least "
            f"{MIN_PROCEDURAL_FRAME_COUNT} for a smooth loop."
        )

    frames: list[Frame] = []
    for index in range(animation.frame_count):
        offset = _sine_offset(amplitude, index, animation.frame_count)
        dx, dy = (offset, 0) if animation_type == "sway" else (0, offset)
        grid = _shift_grid(asset.grid, dx, dy, transparent=TRANSPARENT)
        _assert_animation_margin(
            grid,
            asset.width,
            asset.height,
            animation_type=animation_type,
            parameter=f"amplitude {amplitude}",
            frame_index=index,
        )
        frames.append(Frame(index=index, name=f"{animation_type}-{index}", grid=grid))
    return frames


def _shift_grid(grid: tuple[str, ...], dx: int, dy: int, transparent: str) -> tuple[str, ...]:
    height = len(grid)
    width = len(grid[0])
    rows = [[transparent] * width for _ in range(height)]
    for y, row in enumerate(grid):
        for x, ch in enumerate(row):
            if ch == transparent:
                continue
            nx, ny = x + dx, y + dy
            if 0 <= nx < width and 0 <= ny < height:
                rows[ny][nx] = ch
    return tuple("".join(row) for row in rows)


def _sine_offset(amplitude: int, index: int, frame_count: int) -> int:
    angle = 2.0 * math.pi * index / frame_count
    return int(math.floor(amplitude * math.sin(angle) + 0.5))


def _pulse_frames(asset: SpriteAsset) -> list[Frame]:
    animation = asset.animation
    _require_params(animation.params, {"amount_percent"}, "pulse")
    amount = animation.params.get("amount_percent")
    if not _is_int(amount) or not 1 <= amount <= 25:
        raise AnimationError(
            "Animation 'pulse' requires integer 'amount_percent' between 1 and 25."
        )
    if animation.frame_count < MIN_PROCEDURAL_FRAME_COUNT:
        raise AnimationError(
            "Animation 'pulse' requires frame_count of at least "
            f"{MIN_PROCEDURAL_FRAME_COUNT} for a smooth loop."
        )

    frames: list[Frame] = []
    for index in range(animation.frame_count):
        phase = 0.5 - 0.5 * math.cos(2.0 * math.pi * index / animation.frame_count)
        scale = 1.0 + (amount / 100.0) * phase
        grid = _scale_grid_nearest(asset.grid, scale)
        _assert_animation_margin(
            grid,
            asset.width,
            asset.height,
            animation_type="pulse",
            parameter=f"amount_percent {amount}",
            frame_index=index,
        )
        frames.append(Frame(index=index, name=f"pulse-{index}", grid=grid))
    return frames


def _scale_grid_nearest(grid: tuple[str, ...], scale: float) -> tuple[str, ...]:
    """Scale about the canvas centre with nearest-neighbour sampling."""
    height = len(grid)
    width = len(grid[0])
    if scale == 1.0:
        return grid
    cx = (width - 1) / 2.0
    cy = (height - 1) / 2.0
    rows: list[str] = []
    for y in range(height):
        source_y = int(math.floor(cy + (y - cy) / scale + 0.5))
        row_chars: list[str] = []
        for x in range(width):
            source_x = int(math.floor(cx + (x - cx) / scale + 0.5))
            if 0 <= source_x < width and 0 <= source_y < height:
                row_chars.append(grid[source_y][source_x])
            else:
                row_chars.append(TRANSPARENT)
        rows.append("".join(row_chars))
    return tuple(rows)


def _sparkle_frames(asset: SpriteAsset) -> list[Frame]:
    animation = asset.animation
    _require_params(animation.params, {"points", "color", "duty"}, "sparkle")
    frame_count = animation.frame_count
    if frame_count < MIN_PROCEDURAL_FRAME_COUNT:
        raise AnimationError(
            "Animation 'sparkle' requires frame_count of at least "
            f"{MIN_PROCEDURAL_FRAME_COUNT} for a smooth loop."
        )

    color = animation.params.get("color")
    if not isinstance(color, str) or color == TRANSPARENT or color not in asset.palette:
        raise AnimationError(
            "Animation 'sparkle' requires 'color' to be a palette key "
            "(not the transparent '.' character)."
        )

    duty = animation.params.get("duty", 0.5)
    if isinstance(duty, bool) or not isinstance(duty, (int, float)) or not 0 < duty <= 1:
        raise AnimationError("Animation 'sparkle' requires numeric 'duty' with 0 < duty <= 1.")

    raw_points = animation.params.get("points")
    if not isinstance(raw_points, list) or not 1 <= len(raw_points) <= MAX_SPARKLE_POINTS:
        raise AnimationError(
            "Animation 'sparkle' requires 'points' as a list of 1 to "
            f"{MAX_SPARKLE_POINTS} point objects."
        )

    points: list[tuple[int, int, int]] = []
    for point_index, point in enumerate(raw_points):
        location = f"sparkle point {point_index}"
        if not isinstance(point, Mapping):
            raise AnimationError(f"{location} must be an object with x, y, and optional phase.")
        unknown = sorted(set(point) - {"x", "y", "phase"})
        if unknown:
            raise AnimationError(f"{location} has unknown field(s): {', '.join(unknown)}.")
        x, y = point.get("x"), point.get("y")
        phase = point.get("phase", 0)
        if not _is_int(x) or not _is_int(y):
            raise AnimationError(f"{location} requires integer 'x' and 'y'.")
        if not _is_int(phase):
            raise AnimationError(f"{location} 'phase' must be an integer.")
        if not (2 <= x <= asset.width - 3 and 2 <= y <= asset.height - 3):
            raise AnimationError(
                f"{location} at ({x}, {y}) is too close to the canvas edge; sparkle crosses "
                f"need to stay inside the transparent border (x between 2 and {asset.width - 3}, "
                f"y between 2 and {asset.height - 3})."
            )
        points.append((x, y, phase))

    active_frames = max(1, int(math.floor(frame_count * float(duty) + 0.5)))
    base_rows = [list(row) for row in asset.grid]
    frames: list[Frame] = []
    for index in range(frame_count):
        rows = [row[:] for row in base_rows]
        for x, y, phase in points:
            if (index + phase) % frame_count < active_frames:
                for px, py in ((x, y), (x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)):
                    rows[py][px] = color
        grid = tuple("".join(row) for row in rows)
        _assert_animation_margin(
            grid,
            asset.width,
            asset.height,
            animation_type="sparkle",
            parameter=f"color {color}",
            frame_index=index,
        )
        frames.append(Frame(index=index, name=f"sparkle-{index}", grid=grid))
    return frames


def _authored_frames(asset: SpriteAsset) -> list[Frame]:
    animation = asset.animation
    _require_params(animation.params, set(), AUTHORED_ANIMATION_TYPE)
    if not asset.frames:
        raise AnimationError(
            "Animation 'authored' requires explicit artwork frames; none were provided."
        )
    if len(asset.frames) < 2:
        raise AnimationError("Animation 'authored' requires at least 2 explicit frames.")
    if animation.frame_count != len(asset.frames):
        raise AnimationError(
            f"Animation 'authored' declares frame_count {animation.frame_count} but "
            f"{len(asset.frames)} authored frames were provided."
        )

    seen_names: set[str] = set()
    frames: list[Frame] = []
    for index, authored in enumerate(asset.frames):
        name = authored.name.strip()
        if not name:
            raise AnimationError(f"Authored frame {index} must have a non-empty name.")
        if name in seen_names:
            raise AnimationError(f"Authored frame name '{name}' is duplicated.")
        seen_names.add(name)
        if len(authored.grid) != asset.height or any(
            len(row) != asset.width for row in authored.grid
        ):
            raise AnimationError(
                f"Authored frame '{name}' must be a {asset.width}x{asset.height} grid."
            )
        frames.append(Frame(index=index, name=name, grid=authored.grid))
    return frames


def _assert_animation_margin(
    grid: tuple[str, ...],
    width: int,
    height: int,
    *,
    animation_type: str,
    parameter: str,
    frame_index: int,
) -> None:
    """Reject frames where motion pushes opaque pixels beyond the safe margin."""
    edge_hits: list[tuple[int, int]] = []
    for y in range(height):
        row = grid[y]
        if y in (0, height - 1):
            edge_hits.extend((x, y) for x, ch in enumerate(row) if ch != TRANSPARENT)
        else:
            if row[0] != TRANSPARENT:
                edge_hits.append((0, y))
            if row[width - 1] != TRANSPARENT:
                edge_hits.append((width - 1, y))
    if edge_hits:
        x, y = edge_hits[0]
        raise AnimationError(
            f"Animation '{animation_type}' ({parameter}) would push opaque pixels onto the "
            f"canvas edge or beyond it (frame {frame_index}, first at ({x}, {y})); "
            "reduce the motion or leave more transparent margin around the artwork."
        )


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)
