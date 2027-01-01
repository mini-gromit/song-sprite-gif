"""Deterministic conversion of raster images into native 16x16 sprite assets.

Candidate images (from an image-generation provider or a user import) are not
artwork. This module turns them into a valid sprite grid with a transparent
background, a 1px transparent border, a limited flat palette, and clean pixel
clusters. Single images can optionally receive deterministic concept-driven
animation; multi-pose sprite sheets become authored frames directly.

The algorithm uses Pillow only and is deterministic: the same input image and
options always produce byte-identical sprite JSON.
"""

from __future__ import annotations

import io
import math
from collections import deque
from typing import Any, Iterable, Mapping, Sequence

from PIL import Image, ImageOps, UnidentifiedImageError

from .animation import _scale_grid_nearest
from .concepts import concept_to_design, normalize_motion_token
from .pixelart import (
    DEFAULT_CONTENT_BOX,
    STATIC_CONTENT_BOX,
    ArtworkCompositionError,
    PixelArtResult,
    prepare_pixel_art,
)
from .models import (
    DEFAULT_CANVAS_SIZE,
    DEFAULT_MAX_OPAQUE_COLORS,
    SCHEMA_VERSION,
    STRATEGY_AI,
    STRATEGY_DETERMINISTIC,
    TRANSPARENT,
    AnimationConfig,
    AuthoredFrame,
    DesignMetadata,
    ProvenanceEntry,
    SongInfo,
    SpriteAsset,
)
from .native_grid import (
    SOURCE_KIND_EXTERNAL_RASTER,
    SOURCE_KIND_NATIVE_GRID,
    NativeGrid,
    detect_native_grid,
)
from .validation import validate_asset

PALETTE_KEYS = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789"
STATIC_FRAME_DURATION_MS = 100
# Bounds applied before decoding pixels, so a tiny compressed image cannot
# expand into an unbounded memory allocation.
MAX_IMAGE_DIMENSION = 8192
MAX_IMAGE_PIXELS = 20_000_000
# Analysis happens at a bounded working resolution before conversion to 16x16.
MAX_ANALYSIS_SIDE = 256
# Color distance (squared, RGB) below which a border-connected pixel counts as background.
BACKGROUND_TOLERANCE_SQ = 58 * 58
ALPHA_BACKGROUND_THRESHOLD = 32
# Content fits inside a 12x12 box centred in the 16x16 canvas, leaving a 2px
# margin so deterministic concept animation can shift or scale safely.
CONTENT_BOX = 12
SUPERSAMPLE = 4
MAX_POSE_SHEET_FRAMES = 8


class IngestError(ValueError):
    """Raised when a raster image cannot be converted into a sprite."""


# ---------------------------------------------------------------------------
# image preparation and background removal


def _prepare_rgba(image: Image.Image) -> Image.Image:
    width, height = image.size
    if width <= 0 or height <= 0 or width > MAX_IMAGE_DIMENSION or height > MAX_IMAGE_DIMENSION:
        raise IngestError(
            f"The image is too large: maximum dimension is {MAX_IMAGE_DIMENSION} pixels."
        )
    if width * height > MAX_IMAGE_PIXELS:
        raise IngestError(
            f"The image is too large: maximum size is {MAX_IMAGE_PIXELS:,} pixels."
        )
    if getattr(image, "is_animated", False):
        image.seek(0)
    try:
        return ImageOps.exif_transpose(image).convert("RGBA")
    except Exception as exc:
        raise IngestError(f"Could not read the image: {exc}") from exc


def _analysis_copy(rgba: Image.Image) -> Image.Image:
    width, height = rgba.size
    longest = max(width, height)
    if longest <= MAX_ANALYSIS_SIDE:
        return rgba
    scale = MAX_ANALYSIS_SIDE / float(longest)
    new_size = (max(1, int(round(width * scale))), max(1, int(round(height * scale))))
    return rgba.resize(new_size, Image.Resampling.BOX)


def _has_meaningful_alpha(image: Image.Image) -> bool:
    width, height = image.size
    pixels = image.load()
    transparent = 0
    total = width * height
    step = max(1, int(math.sqrt(total / 4000)))
    sampled = 0
    for y in range(0, height, step):
        for x in range(0, width, step):
            sampled += 1
            if pixels[x, y][3] < ALPHA_BACKGROUND_THRESHOLD:
                transparent += 1
    return sampled > 0 and transparent / sampled > 0.02


def _border_background_color(image: Image.Image) -> tuple[int, int, int]:
    width, height = image.size
    pixels = image.load()
    samples: list[tuple[int, int, int]] = []
    for x in range(width):
        for y in (0, height - 1):
            r, g, b, a = pixels[x, y]
            if a >= ALPHA_BACKGROUND_THRESHOLD:
                samples.append((r, g, b))
    for y in range(height):
        for x in (0, width - 1):
            r, g, b, a = pixels[x, y]
            if a >= ALPHA_BACKGROUND_THRESHOLD:
                samples.append((r, g, b))
    if not samples:
        return (255, 255, 255)
    channels = [sorted(sample[i] for sample in samples) for i in range(3)]
    return tuple(channels[i][len(channels[i]) // 2] for i in range(3))  # type: ignore[return-value]


def _distance_sq(a: Iterable[int], b: Iterable[int]) -> int:
    return sum((int(x) - int(y)) ** 2 for x, y in zip(a, b))


def _subject_mask(image: Image.Image) -> list[list[bool]]:
    """Return a mask of subject pixels (True = keep).

    Opaque alpha pixels are used when the image has real transparency. Otherwise
    the background is the set of pixels close to the border colour that are
    connected to the image border, so matching colours inside the subject (for
    example white eyes) are preserved.
    """
    width, height = image.size
    pixels = image.load()
    mask = [[False] * width for _ in range(height)]
    if _has_meaningful_alpha(image):
        for y in range(height):
            row = mask[y]
            for x in range(width):
                row[x] = pixels[x, y][3] >= ALPHA_BACKGROUND_THRESHOLD
        return mask
    background = _border_background_color(image)
    close_to_bg = [[False] * width for _ in range(height)]
    for y in range(height):
        row = close_to_bg[y]
        for x in range(width):
            r, g, b, a = pixels[x, y]
            row[x] = a < ALPHA_BACKGROUND_THRESHOLD or _distance_sq((r, g, b), background) <= BACKGROUND_TOLERANCE_SQ
    background_mask = [[False] * width for _ in range(height)]
    queue: deque[tuple[int, int]] = deque()
    for x in range(width):
        for y in (0, height - 1):
            if close_to_bg[y][x] and not background_mask[y][x]:
                background_mask[y][x] = True
                queue.append((x, y))
    for y in range(height):
        for x in (0, width - 1):
            if close_to_bg[y][x] and not background_mask[y][x]:
                background_mask[y][x] = True
                queue.append((x, y))
    while queue:
        x, y = queue.popleft()
        for nx, ny in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)):
            if 0 <= nx < width and 0 <= ny < height and close_to_bg[ny][nx] and not background_mask[ny][nx]:
                background_mask[ny][nx] = True
                queue.append((nx, ny))
    for y in range(height):
        for x in range(width):
            mask[y][x] = not background_mask[y][x] and pixels[x, y][3] >= ALPHA_BACKGROUND_THRESHOLD
    return mask


def _bbox(mask: list[list[bool]]) -> tuple[int, int, int, int] | None:
    height = len(mask)
    width = len(mask[0]) if height else 0
    min_x, min_y, max_x, max_y = width, height, -1, -1
    for y in range(height):
        row = mask[y]
        for x in range(width):
            if row[x]:
                if x < min_x:
                    min_x = x
                if x > max_x:
                    max_x = x
                if y < min_y:
                    min_y = y
                if y > max_y:
                    max_y = y
    if max_x < 0:
        return None
    return min_x, min_y, max_x, max_y


def _quantize_colors(colors: list[tuple[int, int, int]], max_colors: int) -> list[tuple[int, int, int]]:
    """Deterministically reduce distinct RGB colors to at most *max_colors*."""
    if len(colors) <= max_colors:
        return list(colors)
    strip = Image.new("RGB", (len(colors), 1))
    strip.putdata(colors)
    quantized = strip.quantize(colors=max_colors, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    palette_data = quantized.getpalette() or []
    used_indices = sorted(index for _count, index in (quantized.getcolors(256) or []))
    result: list[tuple[int, int, int]] = []
    for index in used_indices:
        base = index * 3
        rgb = (palette_data[base], palette_data[base + 1], palette_data[base + 2])
        if rgb not in result:
            result.append(rgb)  # type: ignore[arg-type]
    return result[:max_colors]


def _nearest_index(rgb: tuple[int, int, int], palette: Sequence[tuple[int, int, int]]) -> int:
    best_index = 0
    best_distance: int | None = None
    for index, candidate in enumerate(palette):
        distance = _distance_sq(rgb, candidate)
        if best_distance is None or distance < best_distance:
            best_distance = distance
            best_index = index
    return best_index


class _PreparedCell:
    """One background-removed subject crop ready for pixel-grid conversion."""

    def __init__(self, image: Image.Image, bbox: tuple[int, int, int, int]) -> None:
        self.image = image
        self.bbox = bbox

    @property
    def source_size(self) -> tuple[int, int]:
        min_x, min_y, max_x, max_y = self.bbox
        return max_x - min_x + 1, max_y - min_y + 1


def _clean_subject_image(analysis: Image.Image) -> _PreparedCell:
    mask = _subject_mask(analysis)
    bbox = _bbox(mask)
    if bbox is None:
        raise IngestError("The image has no remaining subject after removing the background.")
    width, height = analysis.size
    pixels = analysis.load()
    for y in range(height):
        row = mask[y]
        for x in range(width):
            if not row[x]:
                pixels[x, y] = (0, 0, 0, 0)
    return _PreparedCell(analysis, bbox)


def _prepare_cell(rgba: Image.Image) -> _PreparedCell:
    return _clean_subject_image(_analysis_copy(rgba))


def _cell_subpixels(cell: _PreparedCell, target_size: tuple[int, int], mask: list[list[bool]] | None = None) -> list[list[tuple[int, int, int] | None]]:
    """Sample a cropped cell into a target_size x target_size RGBA grid."""
    min_x, min_y, max_x, max_y = cell.bbox
    cropped = cell.image.crop((min_x, min_y, max_x + 1, max_y + 1))
    tw, th = target_size
    resized = cropped.resize((max(1, tw * SUPERSAMPLE), max(1, th * SUPERSAMPLE)), Image.Resampling.BOX)
    pixels = resized.load()
    width, height = resized.size
    result: list[list[tuple[int, int, int] | None]] = []
    for y in range(th):
        row: list[tuple[int, int, int] | None] = []
        y0 = int(round(y * height / th))
        y1 = max(y0 + 1, int(round((y + 1) * height / th)))
        for x in range(tw):
            x0 = int(round(x * width / tw))
            x1 = max(x0 + 1, int(round((x + 1) * width / tw)))
            r_sum = g_sum = b_sum = count = 0
            for sy in range(y0, min(y1, height)):
                for sx in range(x0, min(x1, width)):
                    r, g, b, a = pixels[sx, sy]
                    if a >= ALPHA_BACKGROUND_THRESHOLD:
                        r_sum += r
                        g_sum += g
                        b_sum += b
                        count += 1
            if count == 0:
                row.append(None)
            else:
                row.append((r_sum // count, g_sum // count, b_sum // count))
        result.append(row)
    return result


def _build_cell_grid(
    cell: _PreparedCell,
    target_size: tuple[int, int],
    palette: Sequence[tuple[int, int, int]],
    max_colors: int,
) -> list[list[str | None]]:
    """Downsample a cell with majority palette voting per output pixel."""
    min_x, min_y, max_x, max_y = cell.bbox
    cropped = cell.image.crop((min_x, min_y, max_x + 1, max_y + 1))
    tw, th = target_size
    resized = cropped.resize(
        (max(1, tw * SUPERSAMPLE), max(1, th * SUPERSAMPLE)), Image.Resampling.BOX
    )
    pixels = resized.load()
    width, height = resized.size
    grid: list[list[str | None]] = []
    for y in range(th):
        row: list[str | None] = []
        y0 = int(round(y * height / th))
        y1 = max(y0 + 1, int(round((y + 1) * height / th)))
        for x in range(tw):
            x0 = int(round(x * width / tw))
            x1 = max(x0 + 1, int(round((x + 1) * width / tw)))
            counts: dict[int, int] = {}
            r_sum = g_sum = b_sum = opaque = 0
            total = max(1, (y1 - y0) * (x1 - x0))
            for sy in range(y0, min(y1, height)):
                for sx in range(x0, min(x1, width)):
                    r, g, b, a = pixels[sx, sy]
                    if a < ALPHA_BACKGROUND_THRESHOLD:
                        continue
                    opaque += 1
                    r_sum += r
                    g_sum += g
                    b_sum += b
                    index = _nearest_index((r, g, b), palette)
                    counts[index] = counts.get(index, 0) + 1
            if opaque / total < 0.25 or not counts:
                row.append(None)
                continue
            mean = (r_sum // opaque, g_sum // opaque, b_sum // opaque)
            best_index = max(
                counts,
                key=lambda index: (counts[index], -_distance_sq(mean, palette[index]), -index),
            )
            row.append(PALETTE_KEYS[best_index])
        grid.append(row)
    return grid


def _clean_grid(grid: list[list[str | None]]) -> None:
    """Remove single-pixel specks without touching meaningful clusters."""
    size = len(grid)
    for _ in range(2):
        removals: list[tuple[int, int]] = []
        for y in range(1, size - 1):
            for x in range(1, size - 1):
                if grid[y][x] is None:
                    continue
                neighbors = 0
                for nx, ny in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)):
                    if 0 <= nx < size and 0 <= ny < size and grid[ny][nx] is not None:
                        neighbors += 1
                if neighbors == 0:
                    removals.append((x, y))
        if not removals:
            break
        for x, y in removals:
            grid[y][x] = None


def _compose_grid(cell_grids: Sequence[list[list[str | None]]]) -> tuple[list[list[str | None]], list[tuple[int, int, int]]]:
    """Place one or more cell grids in the 16x16 canvas, sharing one palette."""
    canvas: list[list[str | None]] = [
        [None for _ in range(DEFAULT_CANVAS_SIZE)] for _ in range(DEFAULT_CANVAS_SIZE)
    ]
    for grid in cell_grids:
        th = len(grid)
        tw = len(grid[0]) if th else 0
        offset_x = (DEFAULT_CANVAS_SIZE - tw) // 2
        offset_y = (DEFAULT_CANVAS_SIZE - th) // 2
        for y in range(th):
            for x in range(tw):
                if grid[y][x] is not None and 0 < offset_x + x < DEFAULT_CANVAS_SIZE - 1 and 0 < offset_y + y < DEFAULT_CANVAS_SIZE - 1:
                    canvas[offset_y + y][offset_x + x] = grid[y][x]
    _clean_grid(canvas)
    used_colors = sorted(
        {PALETTE_KEYS.index(ch) for row in canvas for ch in row if ch is not None}
    )
    # Rebuild with ordered palette keys; colors are assigned by the caller.
    return canvas, []


def _finalize_grid(canvas: list[list[str | None]], palette: Sequence[tuple[int, int, int]]) -> tuple[tuple[str, ...], dict[str, tuple[int, int, int, int]]]:
    """Convert an index-keyed canvas into a sprite grid with a compact palette."""
    used_values = sorted(
        {palette[PALETTE_KEYS.index(ch)] for row in canvas for ch in row if ch is not None}
    )
    key_for_color = {color: PALETTE_KEYS[index] for index, color in enumerate(used_values)}
    rows_out: list[str] = []
    for row in canvas:
        chars: list[str] = []
        for ch in row:
            if ch is None:
                chars.append(TRANSPARENT)
            else:
                chars.append(key_for_color[palette[PALETTE_KEYS.index(ch)]])
        rows_out.append("".join(chars))
    sprite_palette = {
        key_for_color[color]: (color[0], color[1], color[2], 255) for color in used_values
    }
    return tuple(rows_out), sprite_palette


def _fit_sizes(cells: Sequence[_PreparedCell], content_box: int = CONTENT_BOX) -> list[tuple[int, int]]:
    max_w = max(cell.source_size[0] for cell in cells)
    max_h = max(cell.source_size[1] for cell in cells)
    scale = min(content_box / max_w, content_box / max_h)
    sizes: list[tuple[int, int]] = []
    for cell in cells:
        w, h = cell.source_size
        sizes.append(
            (
                max(1, min(content_box, int(round(w * scale)))),
                max(1, min(content_box, int(round(h * scale)))),
            )
        )
    return sizes


def _shared_palette(
    cells: Sequence[_PreparedCell],
    sizes: Sequence[tuple[int, int]],
    max_colors: int,
) -> list[tuple[int, int, int]]:
    samples: list[tuple[int, int, int]] = []
    for cell, size in zip(cells, sizes):
        sub = _cell_subpixels(cell, size)
        for row in sub:
            for value in row:
                if value is not None:
                    samples.append(value)
    if not samples:
        raise IngestError("The image has no remaining subject after removing the background.")
    # Deterministic sampling cap while keeping color distribution representative.
    distinct = sorted(set(samples))
    return _quantize_colors(distinct, max_colors)


def _grids_from_image(
    rgba: Image.Image, *, max_colors: int, content_box: int = CONTENT_BOX
) -> list[tuple[str, ...]]:
    cell = _prepare_cell(rgba)
    sizes = _fit_sizes([cell], content_box)
    palette = _shared_palette([cell], sizes, max_colors)
    cell_grid = _build_cell_grid(cell, sizes[0], palette, max_colors)
    canvas, _ = _compose_grid([cell_grid])
    grid, _sprite_palette = _finalize_grid(canvas, palette)
    return [grid]


def _ingest_single_grid(
    rgba: Image.Image, *, max_colors: int, content_box: int = CONTENT_BOX
) -> tuple[tuple[str, ...], dict[str, tuple[int, int, int, int]]]:
    cell = _prepare_cell(rgba)
    sizes = _fit_sizes([cell], content_box)
    palette = _shared_palette([cell], sizes, max_colors)
    cell_grid = _build_cell_grid(cell, sizes[0], palette, max_colors)
    canvas, _ = _compose_grid([cell_grid])
    return _finalize_grid(canvas, palette)


# ---------------------------------------------------------------------------
# deterministic concept-driven animation for single-pose images


def _shift_safe(grid: Sequence[str], dx: int, dy: int) -> tuple[str, ...]:
    size = DEFAULT_CANVAS_SIZE
    out = [["." for _ in range(size)] for _ in range(size)]
    for y, row in enumerate(grid):
        for x, ch in enumerate(row):
            if ch == TRANSPARENT:
                continue
            nx, ny = x + dx, y + dy
            if 1 <= nx <= size - 2 and 1 <= ny <= size - 2:
                out[ny][nx] = ch
    return tuple("".join(row) for row in out)


def _flip_horizontal(grid: Sequence[str]) -> tuple[str, ...]:
    return tuple(row[::-1] for row in grid)


def _scale_safe(grid: tuple[str, ...], scale: float) -> tuple[str, ...]:
    scaled = _scale_grid_nearest(grid, scale)
    # Keep the 1px transparent border guarantee even for unusual content.
    rows_out = list(scaled)
    rows_out[0] = "." * DEFAULT_CANVAS_SIZE
    rows_out[-1] = "." * DEFAULT_CANVAS_SIZE
    rows_out = [
        ("." + row[1:-1] + ".") if row else row for row in rows_out
    ]
    return tuple(rows_out)


def _distinct_cycle(frames: Sequence[tuple[str, ...]]) -> bool:
    if len(frames) < 2:
        return False
    for index in range(len(frames)):
        if frames[index] == frames[(index + 1) % len(frames)]:
            return False
    return len(set(frames)) >= 2


def _animation_pattern(design: DesignMetadata | None) -> str:
    if design is None:
        return "pulse"
    primary = design.primary_motion
    family = design.animation_family
    if family == "dance" or any(word in primary for word in ("dance", "shuffle", "boogie", "groove")):
        return "dance"
    if any(word in primary for word in ("flap", "wing", "spin", "rotat", "turn", "facet")):
        return "spin"
    if family == "growth_bloom" or any(word in primary for word in ("bloom", "open", "grow")):
        return "grow"
    if family == "locomotion" or any(word in primary for word in ("walk", "run", "swim", "drive", "launch", "blast", "glide")):
        return "stride"
    if family == "ambient" or any(word in primary for word in ("float", "drift", "sway", "bob")):
        return "float"
    if family == "rotation":
        return "spin"
    if family == "environment":
        return "float"
    return "pulse"


def _synthesize_frames(
    grid: tuple[str, ...], design: DesignMetadata | None
) -> tuple[tuple[tuple[str, ...], ...], tuple[int, ...]]:
    pattern = _animation_pattern(design)
    if pattern == "dance":
        frames = [
            _shift_safe(grid, -1, 0),
            _shift_safe(grid, 0, -1),
            _shift_safe(grid, 1, 0),
            _shift_safe(grid, 0, 1),
        ]
        durations = (190, 150, 190, 150)
    elif pattern == "spin":
        up = _shift_safe(grid, 0, -1)
        frames = [grid, _flip_horizontal(grid), up, _flip_horizontal(up)]
        durations = (160, 130, 170, 130)
    elif pattern == "grow":
        frames = [
            _scale_safe(grid, 0.84),
            _scale_safe(grid, 0.94),
            _scale_safe(grid, 1.06),
            _scale_safe(grid, 0.94),
        ]
        durations = (360, 160, 360, 160)
    elif pattern == "stride":
        frames = [
            _shift_safe(grid, -1, 0),
            _shift_safe(grid, 0, -1),
            _shift_safe(grid, 1, 0),
            _shift_safe(grid, 0, -1),
        ]
        # Frame 1 and 3 may be identical; nudge frame 3 down instead.
        frames[3] = _shift_safe(grid, 0, 1)
        durations = (170, 140, 170, 140)
    elif pattern == "float":
        frames = [
            grid,
            _shift_safe(grid, 0, -1),
            _shift_safe(grid, 1, -1),
            _shift_safe(grid, 1, 0),
        ]
        durations = (260, 190, 190, 220)
    else:  # pulse
        frames = [
            _scale_safe(grid, 0.86),
            _scale_safe(grid, 0.95),
            _scale_safe(grid, 1.06),
            _scale_safe(grid, 0.95),
        ]
        durations = (240, 140, 260, 140)
    if not _distinct_cycle(frames):
        # Guaranteed-changing fallback for tiny or symmetric images.
        frames = [
            _shift_safe(grid, 0, 0),
            _shift_safe(grid, 0, -1),
            _shift_safe(grid, 1, 0),
            _shift_safe(grid, 0, 1),
        ]
        durations = (220, 170, 200, 170)
    if not _distinct_cycle(frames):
        raise IngestError("The image is too small to animate into distinct frames.")
    return tuple(frames), durations


def _design_from_optional_concept(concept: Mapping[str, Any] | None) -> DesignMetadata | None:
    if concept is None:
        return None
    return concept_to_design(concept)


# ---------------------------------------------------------------------------
# M12: single-subject artwork -> deterministic song-aware animation


_SINGLE_SUBJECT_PATTERNS = ("swim", "strum", "drift", "bloom", "flutter")


def _single_subject_pattern(
    design: DesignMetadata | None, concept: Mapping[str, Any] | None = None
) -> str:
    """Choose a short, meaningful deterministic motion profile from the concept.

    Motion is selected from the concept's subject/action/motion tokens so the
    same motion is not applied to every song, while staying fully offline and
    deterministic. All profiles translate/scale inside the 2px safe margin.
    """
    tokens: list[str] = []
    if design is not None:
        tokens.extend(
            [
                design.primary_motion,
                design.secondary_motion,
                design.environment_motion,
                design.subject_category,
                design.animation_family,
            ]
        )
    if concept is not None:
        tokens.extend(
            [
                str(concept.get("visual_subject") or ""),
                str(concept.get("action") or ""),
            ]
        )
    text = " ".join(token.lower().replace("_", " ") for token in tokens if token)

    def _has(*words: str) -> bool:
        return any(word in text for word in words)

    if _has("swim", "glide", "whale", "fish", "ocean", "water", "wave", "spout", "splash"):
        return "swim"
    if _has("strum", "guitar", "rock", "beat", "groove", "dance", "stomp", "pluck", "music", "note"):
        return "strum"
    if _has("bloom", "grow", "flower", "open", "breathe", "pulse", "heart"):
        return "bloom"
    if _has("flap", "wing", "flutter", "spin", "fly", "bird", "butterfly"):
        return "flutter"
    if _has("drift", "float", "cloud", "sky", "sun", "shine", "peek", "glow", "breeze", "wind", "ambient"):
        return "drift"
    return "drift"


def _synthesize_single_subject_frames(
    grid: tuple[str, ...], pattern: str
) -> tuple[tuple[tuple[str, ...], ...], tuple[int, ...]]:
    """Build 4 authored poses from one clean pixel-art grid."""
    if pattern == "swim":
        # Gentle horizontal glide with a one-pixel rise: reads as swimming.
        frames = [
            grid,
            _shift_safe(grid, 1, 0),
            _shift_safe(grid, 1, -1),
            _shift_safe(grid, 0, -1),
        ]
        durations = (220, 170, 200, 180)
    elif pattern == "strum":
        # Rhythmic quick diagonal bounce: reads as a strummed instrument.
        frames = [
            grid,
            _shift_safe(grid, 0, -1),
            _shift_safe(grid, 1, -1),
            _shift_safe(grid, 1, 0),
        ]
        durations = (140, 110, 140, 110)
    elif pattern == "bloom":
        frames = [
            _scale_safe(grid, 0.88),
            _scale_safe(grid, 0.96),
            _scale_safe(grid, 1.06),
            _scale_safe(grid, 0.96),
        ]
        durations = (300, 150, 300, 150)
    elif pattern == "flutter":
        frames = [
            _shift_safe(grid, 0, -1),
            grid,
            _shift_safe(grid, 0, 1),
            _shift_safe(grid, 1, 0),
        ]
        durations = (150, 140, 150, 140)
    else:  # drift (cloud/sky/sun/ambient)
        frames = [
            grid,
            _shift_safe(grid, -1, 0),
            _shift_safe(grid, -1, -1),
            _shift_safe(grid, 0, -1),
        ]
        durations = (280, 200, 200, 240)
    if not _distinct_cycle(frames):
        frames = [
            grid,
            _shift_safe(grid, 0, -1),
            _shift_safe(grid, 1, -1),
            _shift_safe(grid, 1, 0),
        ]
        durations = (220, 170, 200, 170)
    if not _distinct_cycle(frames):
        raise IngestError("The image is too small to animate into distinct frames.")
    return tuple(frames), durations


# ---------------------------------------------------------------------------
# native-grid passthrough (lossless)


def _native_passthrough_asset(
    grid: NativeGrid,
    *,
    title: str,
    artist: str | None,
    strategy: str,
    notes: str | None,
    max_colors: int,
) -> SpriteAsset:
    """Wrap exact native-grid artwork in a static asset without any processing."""
    asset = SpriteAsset(
        schema_version=SCHEMA_VERSION,
        song=SongInfo(title=title, artist=artist),
        authoring_strategy=strategy,
        visual_subject=f"Native 16x16 pixel-grid artwork for {title}",
        source_rationale=(
            "Preserved losslessly from native-grid artwork (16x16 or an exact integer "
            "nearest-neighbour upscale): exact pixel coordinates, colours, transparency "
            "and authored pixels are kept; no resizing, quantization, subject isolation, "
            "cleanup, or automatic animation synthesis was applied."
        ),
        confidence="medium",
        width=grid.width,
        height=grid.height,
        palette=dict(grid.palette),
        grid=grid.grid,
        animation=AnimationConfig(
            type="none",
            frame_count=1,
            frame_duration_ms=STATIC_FRAME_DURATION_MS,
            params={},
            frame_durations_ms=(),
        ),
        provenance=(
            ProvenanceEntry(
                type="interpretation",
                note=(
                    "Lossless native-grid passthrough: source artwork was already a clean "
                    "16x16 pixel grid with an explicit flat palette and a transparent border."
                ),
            ),
        ),
        notes=notes,
    )
    result = validate_asset(asset, max_opaque_colors=max_colors)
    if not result.is_valid:
        messages = "; ".join(f"{issue.code}: {issue.message}" for issue in result.issues)
        raise IngestError(
            f"Native-grid artwork could not be preserved as a valid sprite: {messages}"
        )
    return asset


# ---------------------------------------------------------------------------
# public ingestion API


def ingest_image(
    image: Image.Image,
    title: str,
    artist: str | None = None,
    *,
    strategy: str = STRATEGY_DETERMINISTIC,
    notes: str | None = None,
    concept: Mapping[str, Any] | None = None,
    animate: bool = False,
    max_colors: int = DEFAULT_MAX_OPAQUE_COLORS,
) -> SpriteAsset:
    """Convert a PIL image into a validated native 16x16 sprite asset.

    Without ``concept``/``animate`` the sprite is static (one ``none`` frame).
    With a v2 concept and ``animate=True`` the single image becomes a short
    authored animation derived deterministically from the concept's motion.
    """
    clean_title = (title or "").strip()
    if not clean_title:
        raise IngestError("A song title is required to create a sprite from an image.")
    clean_artist = (artist or "").strip() or None
    if strategy not in (STRATEGY_DETERMINISTIC, STRATEGY_AI):
        raise IngestError("strategy must be 'deterministic' or 'ai_assisted'")
    if not isinstance(max_colors, int) or isinstance(max_colors, bool) or not 1 <= max_colors <= 255:
        raise IngestError("max_colors must be an integer between 1 and 255.")
    rgba = _prepare_rgba(image)
    # Native-grid artwork bypasses the lossy raster conversion entirely.
    native = detect_native_grid(rgba, max_colors=255)
    if native is not None:
        if len(native.palette) > max_colors:
            raise IngestError(
                f"Native-grid artwork uses {len(native.palette)} opaque colors, exceeding "
                f"max_colors={max_colors}."
            )
        return _native_passthrough_asset(
            native,
            title=clean_title,
            artist=clean_artist,
            strategy=strategy,
            notes=notes,
            max_colors=max_colors,
        )
    grid, palette = _ingest_single_grid(rgba, max_colors=max_colors)
    design = _design_from_optional_concept(concept)
    frames: tuple[AuthoredFrame, ...] = ()
    if animate and design is not None:
        frame_grids, durations = _synthesize_frames(grid, design)
        frames = tuple(
            AuthoredFrame(name=f"pose-{index + 1}", grid=frame_grid)
            for index, frame_grid in enumerate(frame_grids)
        )
        animation = AnimationConfig(
            type="authored",
            frame_count=len(frames),
            frame_duration_ms=min(durations),
            params={},
            frame_durations_ms=durations,
        )
        # Keep the base grid equal to the first authored pose.
        grid = frames[0].grid
        sequence = design.frame_sequence or "concept-driven loop of four authored poses"
        design = DesignMetadata(
            subject_category=design.subject_category,
            animation_family=design.animation_family,
            primary_motion=design.primary_motion,
            secondary_motion=design.secondary_motion,
            environment_motion=design.environment_motion,
            movement_direction=design.movement_direction,
            loop_behavior=design.loop_behavior,
            frame_sequence=sequence,
        )
    else:
        animation = AnimationConfig(
            type="none",
            frame_count=1,
            frame_duration_ms=STATIC_FRAME_DURATION_MS,
            params={},
            frame_durations_ms=(),
        )

    provenance = [
        ProvenanceEntry(
            type="interpretation",
            note="Derived from an imported raster image; subject is illustrative.",
        )
    ]
    if concept and isinstance(concept.get("provenance"), list):
        for item in concept["provenance"][:6]:
            if isinstance(item, Mapping) and isinstance(item.get("note"), str):
                provenance.append(
                    ProvenanceEntry(
                        type=str(item.get("type") or "interpretation")
                        if item.get("type") in ("verified", "interpretation")
                        else "interpretation",
                        note=str(item["note"])[:220],
                        source=str(item["source"])[:220] if item.get("source") else None,
                    )
                )

    asset = SpriteAsset(
        schema_version=SCHEMA_VERSION,
        song=SongInfo(title=clean_title, artist=clean_artist),
        authoring_strategy=strategy,
        visual_subject=f"Image-derived sprite for {clean_title}",
        source_rationale=(
            "Converted from a raster image into a native 16x16 sprite by deterministic "
            "background removal, subject cropping, palette quantization, cluster cleanup, "
            "and border enforcement."
            + (
                " Animated with deterministic concept-driven poses."
                if frames
                else ""
            )
        ),
        confidence="medium",
        width=DEFAULT_CANVAS_SIZE,
        height=DEFAULT_CANVAS_SIZE,
        palette=palette,
        grid=grid,
        animation=animation,
        frames=frames,
        provenance=tuple(provenance),
        notes=notes,
        design=design,
    )
    result = validate_asset(asset, max_opaque_colors=max_colors)
    if not result.is_valid:
        messages = "; ".join(f"{issue.code}: {issue.message}" for issue in result.issues)
        raise IngestError(f"The image could not be converted into a valid sprite: {messages}")
    return asset


def ingest_image_bytes(
    data: bytes,
    title: str,
    artist: str | None = None,
    *,
    strategy: str = STRATEGY_DETERMINISTIC,
    notes: str | None = None,
    concept: Mapping[str, Any] | None = None,
    animate: bool = False,
    max_colors: int = DEFAULT_MAX_OPAQUE_COLORS,
) -> SpriteAsset:
    """Convert encoded image bytes (PNG/JPEG/WebP/GIF/BMP) into a sprite asset."""
    if not data:
        raise IngestError("The image file is empty.")
    try:
        with Image.open(io.BytesIO(data)) as image:
            width, height = image.size
            if width <= 0 or height <= 0 or width > MAX_IMAGE_DIMENSION or height > MAX_IMAGE_DIMENSION:
                raise IngestError(
                    f"The image is too large: maximum dimension is {MAX_IMAGE_DIMENSION} pixels."
                )
            if width * height > MAX_IMAGE_PIXELS:
                raise IngestError(
                    f"The image is too large: maximum size is {MAX_IMAGE_PIXELS:,} pixels."
                )
            image.load()
            return ingest_image(
                image.copy(),
                title,
                artist,
                strategy=strategy,
                notes=notes,
                concept=concept,
                animate=animate,
                max_colors=max_colors,
            )
    except IngestError:
        raise
    except UnidentifiedImageError as exc:
        raise IngestError("The file is not a supported image (PNG, JPEG, WebP, GIF, or BMP).") from exc
    except Exception as exc:
        raise IngestError(f"The image could not be decoded: {exc}") from exc


def ingest_pose_sheet(
    image: Image.Image,
    title: str,
    artist: str | None = None,
    *,
    frames: int = 4,
    layout: str = "strip",
    strategy: str = STRATEGY_AI,
    notes: str | None = None,
    concept: Mapping[str, Any] | None = None,
    max_colors: int = DEFAULT_MAX_OPAQUE_COLORS,
) -> SpriteAsset:
    """Convert one strip/grid image containing several poses into authored frames."""
    clean_title = (title or "").strip()
    if not clean_title:
        raise IngestError("A song title is required to create a sprite from an image.")
    clean_artist = (artist or "").strip() or None
    if not isinstance(frames, int) or isinstance(frames, bool) or not 2 <= frames <= MAX_POSE_SHEET_FRAMES:
        raise IngestError(f"frames must be an integer between 2 and {MAX_POSE_SHEET_FRAMES}.")
    if layout not in ("strip", "grid"):
        raise IngestError("layout must be 'strip' or 'grid'.")
    rgba = _prepare_rgba(image)
    width, height = rgba.size
    if layout == "strip":
        if width < frames * 4:
            raise IngestError("The pose sheet is too narrow for the requested number of frames.")
        cell_w = width / frames
        boxes = [
            (int(round(i * cell_w)), 0, int(round((i + 1) * cell_w)), height)
            for i in range(frames)
        ]
    else:
        cols = 2 if frames == 4 else int(math.ceil(math.sqrt(frames)))
        rows_count = int(math.ceil(frames / cols))
        cell_w = width / cols
        cell_h = height / rows_count
        boxes = []
        for index in range(frames):
            row, col = divmod(index, cols)
            boxes.append(
                (
                    int(round(col * cell_w)),
                    int(round(row * cell_h)),
                    int(round((col + 1) * cell_w)),
                    int(round((row + 1) * cell_h)),
                )
            )
    cells: list[_PreparedCell] = []
    for box in boxes:
        crop = rgba.crop(box)
        analysis = _analysis_copy(crop)
        cells.append(_clean_subject_image(analysis))
    sizes = _fit_sizes(cells)
    palette = _shared_palette(cells, sizes, max_colors)
    cell_grids = [
        _build_cell_grid(cell, size, palette, max_colors) for cell, size in zip(cells, sizes)
    ]
    # Compose each cell independently on its own 16x16 canvas, sharing palette keys,
    # then build one common palette across all frames.
    canvases: list[list[list[str | None]]] = []
    for grid in cell_grids:
        canvas, _ = _compose_grid([grid])
        canvases.append(canvas)
    # Finalize with a shared palette mapping based on the union of used colors.
    used_values = sorted(
        {
            palette[PALETTE_KEYS.index(ch)]
            for canvas in canvases
            for row in canvas
            for ch in row
            if ch is not None
        }
    )
    key_for_color = {color: PALETTE_KEYS[index] for index, color in enumerate(used_values)}
    sprite_palette = {
        key_for_color[color]: (color[0], color[1], color[2], 255) for color in used_values
    }
    frame_grids: list[tuple[str, ...]] = []
    for canvas in canvases:
        rows_out: list[str] = []
        for row in canvas:
            chars: list[str] = []
            for ch in row:
                if ch is None:
                    chars.append(TRANSPARENT)
                else:
                    chars.append(key_for_color[palette[PALETTE_KEYS.index(ch)]])
            rows_out.append("".join(chars))
        frame_grids.append(tuple(rows_out))

    durations = _durations_for_frames(frames)
    authored = tuple(
        AuthoredFrame(name=f"pose-{index + 1}", grid=grid)
        for index, grid in enumerate(frame_grids)
    )
    design = _design_from_optional_concept(concept)
    if design is not None:
        sequence = design.frame_sequence or f"{frames}-cell pose sheet in reading order"
        design = DesignMetadata(
            subject_category=design.subject_category,
            animation_family=design.animation_family,
            primary_motion=design.primary_motion,
            secondary_motion=design.secondary_motion,
            environment_motion=design.environment_motion,
            movement_direction=design.movement_direction,
            loop_behavior=design.loop_behavior,
            frame_sequence=sequence,
        )
    asset = SpriteAsset(
        schema_version=SCHEMA_VERSION,
        song=SongInfo(title=clean_title, artist=clean_artist),
        authoring_strategy=strategy,
        visual_subject=f"Image-derived animated sprite for {clean_title}",
        source_rationale=(
            "Converted from a multi-pose sprite sheet into a native 16x16 authored "
            "animation by deterministic background removal, shared palette quantization, "
            "cluster cleanup, and border enforcement."
        ),
        confidence="medium",
        width=DEFAULT_CANVAS_SIZE,
        height=DEFAULT_CANVAS_SIZE,
        palette=sprite_palette,
        grid=frame_grids[0],
        animation=AnimationConfig(
            type="authored",
            frame_count=frames,
            frame_duration_ms=min(durations),
            params={},
            frame_durations_ms=durations,
        ),
        frames=authored,
        provenance=(
            ProvenanceEntry(
                type="interpretation",
                note="Derived from a multi-pose raster sheet; subject is illustrative.",
            ),
        ),
        notes=notes,
        design=design,
    )
    result = validate_asset(asset, max_opaque_colors=max_colors)
    if not result.is_valid:
        messages = "; ".join(f"{issue.code}: {issue.message}" for issue in result.issues)
        raise IngestError(f"The pose sheet could not be converted into a valid sprite: {messages}")
    return asset


def ingest_single_subject_image(
    image: Image.Image,
    title: str,
    artist: str | None = None,
    *,
    strategy: str = STRATEGY_AI,
    notes: str | None = None,
    concept: Mapping[str, Any] | None = None,
    animate: bool = True,
    max_colors: int = DEFAULT_MAX_OPAQUE_COLORS,
    content_box: int | None = None,
    anchor: str = "center",
    require_single_subject: bool = True,
    conversion: PixelArtResult | None = None,
    metadata_out: dict[str, Any] | None = None,
) -> SpriteAsset:
    """Convert single-subject source artwork into a native 16x16 sprite.

    Unlike :func:`ingest_image`, this uses the M12 deterministic pixel-art
    pipeline (subject isolation, palette-mode downsampling, specks cleanup) and
    emits a short song-aware authored animation derived from the concept's
    subject/action/motion tokens. Multi-panel/collage source artwork is
    rejected by the composition gate unless ``require_single_subject=False``.
    """
    clean_title = (title or "").strip()
    if not clean_title:
        raise IngestError("A song title is required to create a sprite from an image.")
    clean_artist = (artist or "").strip() or None
    if strategy not in (STRATEGY_DETERMINISTIC, STRATEGY_AI):
        raise IngestError("strategy must be 'deterministic' or 'ai_assisted'")
    if not isinstance(max_colors, int) or isinstance(max_colors, bool) or not 1 <= max_colors <= 255:
        raise IngestError("max_colors must be an integer between 1 and 255.")
    rgba = _prepare_rgba(image)
    # Native-grid artwork must never enter the destructive M12 conversion.
    native = detect_native_grid(rgba, max_colors=255)
    if native is not None:
        if len(native.palette) > max_colors:
            raise IngestError(
                f"Native-grid artwork uses {len(native.palette)} opaque colors, exceeding "
                f"max_colors={max_colors}."
            )
        asset = _native_passthrough_asset(
            native,
            title=clean_title,
            artist=clean_artist,
            strategy=strategy,
            notes=notes,
            max_colors=max_colors,
        )
        if metadata_out is not None:
            metadata_out.update(
                {
                    "pipeline": "native_grid_passthrough.v1",
                    "source_kind": SOURCE_KIND_NATIVE_GRID,
                    "source_composition": {
                        "layout": "native_grid",
                        "source_kind": SOURCE_KIND_NATIVE_GRID,
                        "ok": True,
                    },
                    "processing": {
                        "passthrough": True,
                        "upscale_factor": native.upscale_factor,
                        "resized": False,
                        "quantized": False,
                        "cleaned": False,
                        "transparent_background": True,
                        "border_enforced_px": 1,
                        "opaque_pixels": native.opaque_pixels,
                    },
                    "animation_pattern": "static",
                    "frames": 1,
                    "frame_durations_ms": [STATIC_FRAME_DURATION_MS],
                }
            )
        return asset
    box = content_box if content_box is not None else (CONTENT_BOX if animate else STATIC_CONTENT_BOX)
    design = _design_from_optional_concept(concept)
    try:
        if conversion is None:
            conversion = prepare_pixel_art(
                rgba,
                max_colors=max_colors,
                content_box=box,
                anchor=anchor,
                require_single_subject=require_single_subject,
            )
    except ArtworkCompositionError as exc:
        raise IngestError(str(exc)) from exc
    grid = conversion.grid
    palette = dict(conversion.palette)
    frames: tuple[AuthoredFrame, ...] = ()
    pattern = "static"
    if animate:
        pattern = _single_subject_pattern(design, concept)
        frame_grids, durations = _synthesize_single_subject_frames(grid, pattern)
        frames = tuple(
            AuthoredFrame(name=f"pose-{index + 1}", grid=frame_grid)
            for index, frame_grid in enumerate(frame_grids)
        )
        animation = AnimationConfig(
            type="authored",
            frame_count=len(frames),
            frame_duration_ms=min(durations),
            params={},
            frame_durations_ms=durations,
        )
        grid = frames[0].grid
        if design is not None:
            sequence = f"4-pose {pattern} loop derived from one source artwork"
            design = DesignMetadata(
                subject_category=design.subject_category,
                animation_family=design.animation_family,
                primary_motion=design.primary_motion,
                secondary_motion=design.secondary_motion,
                environment_motion=design.environment_motion,
                movement_direction=design.movement_direction,
                loop_behavior=design.loop_behavior,
                frame_sequence=sequence,
            )
    else:
        animation = AnimationConfig(
            type="none",
            frame_count=1,
            frame_duration_ms=STATIC_FRAME_DURATION_MS,
            params={},
            frame_durations_ms=(),
        )
    provenance = [
        ProvenanceEntry(
            type="interpretation",
            note="Derived from single-subject source artwork; subject is illustrative.",
        )
    ]
    if concept and isinstance(concept.get("provenance"), list):
        for item in concept["provenance"][:6]:
            if isinstance(item, Mapping) and isinstance(item.get("note"), str):
                provenance.append(
                    ProvenanceEntry(
                        type=str(item.get("type") or "interpretation")
                        if item.get("type") in ("verified", "interpretation")
                        else "interpretation",
                        note=str(item["note"])[:220],
                        source=str(item["source"])[:220] if item.get("source") else None,
                    )
                )
    asset = SpriteAsset(
        schema_version=SCHEMA_VERSION,
        song=SongInfo(title=clean_title, artist=clean_artist),
        authoring_strategy=strategy,
        visual_subject=f"Single-subject artwork sprite for {clean_title}",
        source_rationale=(
            "Converted from single-subject source artwork into a native 16x16 sprite by "
            "deterministic subject isolation, palette-mode downsampling without smoothing, "
            "palette reduction, specks cleanup, transparent background and border enforcement."
            + (
                f" Animated with a deterministic song-aware '{pattern}' 4-pose loop."
                if frames
                else ""
            )
        ),
        confidence="medium",
        width=DEFAULT_CANVAS_SIZE,
        height=DEFAULT_CANVAS_SIZE,
        palette=palette,
        grid=grid,
        animation=animation,
        frames=frames,
        provenance=tuple(provenance),
        notes=notes,
        design=design,
    )
    try:
        result = validate_asset(asset, max_opaque_colors=max_colors)
    except Exception as exc:
        raise IngestError(f"The source artwork could not be converted into a valid sprite: {exc}") from exc
    if not result.is_valid:
        messages = "; ".join(f"{issue.code}: {issue.message}" for issue in result.issues)
        raise IngestError(f"The source artwork could not be converted into a valid sprite: {messages}")
    if metadata_out is not None:
        metadata_out.update(
            {
                "pipeline": "single_subject_pixel_art.v1",
                "source_kind": SOURCE_KIND_EXTERNAL_RASTER,
                "source_composition": conversion.analysis,
                "processing": conversion.metadata,
                "animation_pattern": pattern,
                "frames": len(frames) if frames else 1,
                "frame_durations_ms": list(animation.effective_durations()),
            }
        )
    return asset


def ingest_single_subject_bytes(
    data: bytes,
    title: str,
    artist: str | None = None,
    *,
    strategy: str = STRATEGY_AI,
    notes: str | None = None,
    concept: Mapping[str, Any] | None = None,
    animate: bool = True,
    max_colors: int = DEFAULT_MAX_OPAQUE_COLORS,
    content_box: int | None = None,
    anchor: str = "center",
    require_single_subject: bool = True,
    metadata_out: dict[str, Any] | None = None,
) -> SpriteAsset:
    """Decode image bytes and convert them with the single-subject pipeline."""
    if not data:
        raise IngestError("The image file is empty.")
    try:
        with Image.open(io.BytesIO(data)) as image:
            width, height = image.size
            if width <= 0 or height <= 0 or width > MAX_IMAGE_DIMENSION or height > MAX_IMAGE_DIMENSION:
                raise IngestError(
                    f"The image is too large: maximum dimension is {MAX_IMAGE_DIMENSION} pixels."
                )
            if width * height > MAX_IMAGE_PIXELS:
                raise IngestError(
                    f"The image is too large: maximum size is {MAX_IMAGE_PIXELS:,} pixels."
                )
            image.load()
            return ingest_single_subject_image(
                image.copy(),
                title,
                artist,
                strategy=strategy,
                notes=notes,
                concept=concept,
                animate=animate,
                max_colors=max_colors,
                content_box=content_box,
                anchor=anchor,
                require_single_subject=require_single_subject,
                metadata_out=metadata_out,
            )
    except IngestError:
        raise
    except UnidentifiedImageError as exc:
        raise IngestError("The file is not a supported image (PNG, JPEG, WebP, GIF, or BMP).") from exc
    except Exception as exc:
        raise IngestError(f"The image could not be decoded: {exc}") from exc


def _durations_for_frames(frames: int) -> tuple[int, ...]:
    patterns = {
        2: (340, 180),
        3: (280, 150, 170),
        4: (240, 140, 200, 140),
        5: (260, 130, 170, 130, 160),
        6: (220, 120, 150, 120, 150, 140),
    }
    if frames in patterns:
        return patterns[frames]
    return tuple(160 for _ in range(frames))


def ingest_pose_sheet_bytes(
    data: bytes,
    title: str,
    artist: str | None = None,
    *,
    frames: int = 4,
    layout: str = "strip",
    strategy: str = STRATEGY_AI,
    notes: str | None = None,
    concept: Mapping[str, Any] | None = None,
    max_colors: int = DEFAULT_MAX_OPAQUE_COLORS,
) -> SpriteAsset:
    if not data:
        raise IngestError("The image file is empty.")
    try:
        with Image.open(io.BytesIO(data)) as image:
            width, height = image.size
            if width <= 0 or height <= 0 or width > MAX_IMAGE_DIMENSION or height > MAX_IMAGE_DIMENSION:
                raise IngestError(
                    f"The image is too large: maximum dimension is {MAX_IMAGE_DIMENSION} pixels."
                )
            if width * height > MAX_IMAGE_PIXELS:
                raise IngestError(
                    f"The image is too large: maximum size is {MAX_IMAGE_PIXELS:,} pixels."
                )
            image.load()
            return ingest_pose_sheet(
                image.copy(),
                title,
                artist,
                frames=frames,
                layout=layout,
                strategy=strategy,
                notes=notes,
                concept=concept,
                max_colors=max_colors,
            )
    except IngestError:
        raise
    except UnidentifiedImageError as exc:
        raise IngestError("The file is not a supported image (PNG, JPEG, WebP, GIF, or BMP).") from exc
    except Exception as exc:
        raise IngestError(f"The image could not be decoded: {exc}") from exc
