"""Deterministic conversion of raster images into native 16x16 sprite assets.

Candidate images (from an image-generation provider or a user import) are not
artwork. This module turns them into a valid sprite grid with a transparent
background, a 1px transparent border, and a limited palette, so the result can
go through the same validation, preview, and approval pipeline as any other
sprite. The algorithm is deterministic and uses Pillow only.
"""

from __future__ import annotations

import io
from typing import Iterable

from PIL import Image, ImageOps, UnidentifiedImageError

from .models import (
    DEFAULT_CANVAS_SIZE,
    DEFAULT_MAX_OPAQUE_COLORS,
    TRANSPARENT,
    AnimationConfig,
    ProvenanceEntry,
    SongInfo,
    SpriteAsset,
)
from .validation import validate_asset

PALETTE_KEYS = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789"
STATIC_FRAME_DURATION_MS = 100
# Bounds applied before decoding pixels, so a tiny compressed image cannot
# expand into an unbounded memory allocation.
MAX_IMAGE_DIMENSION = 8192
MAX_IMAGE_PIXELS = 20_000_000
# Color distance (squared, RGB) below which a pixel counts as background.
BACKGROUND_TOLERANCE_SQ = 70 * 70


class IngestError(ValueError):
    """Raised when a raster image cannot be converted into a sprite."""


def _background_color(image: Image.Image) -> tuple[int, int, int]:
    rgb = image.convert("RGB")
    width, height = rgb.size
    pixels = rgb.load()
    corners: list[tuple[int, int, int]] = []
    for x, y in ((0, 0), (width - 1, 0), (0, height - 1), (width - 1, height - 1)):
        for dx, dy in ((0, 0), (1, 0), (0, 1), (1, 1)):
            cx = min(max(x + (dx if x == 0 else -dx), 0), width - 1)
            cy = min(max(y + (dy if y == 0 else -dy), 0), height - 1)
            corners.append(pixels[cx, cy])
    # Median per channel is robust to one corner being part of the subject.
    channels = [sorted(c[i] for c in corners) for i in range(3)]
    return tuple(channels[i][len(channels[i]) // 2] for i in range(3))  # type: ignore[return-value]


def _distance_sq(a: Iterable[int], b: Iterable[int]) -> int:
    return sum((int(x) - int(y)) ** 2 for x, y in zip(a, b))


def ingest_image(image: Image.Image, title: str, artist: str | None = None, *, strategy: str = "deterministic", notes: str | None = None) -> SpriteAsset:
    """Convert a PIL image into a validated 16x16 sprite asset."""
    clean_title = (title or "").strip()
    if not clean_title:
        raise IngestError("A song title is required to create a sprite from an image.")
    clean_artist = (artist or "").strip() or None
    if strategy not in ("deterministic", "ai_assisted"):
        raise IngestError("strategy must be 'deterministic' or 'ai_assisted'")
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
        rgba = ImageOps.exif_transpose(image).convert("RGBA")
    except Exception as exc:
        raise IngestError(f"Could not read the image: {exc}") from exc
    background = _background_color(rgba)
    # Area-average down to the native 16x16 grid, then decide transparency per cell.
    small = rgba.resize((DEFAULT_CANVAS_SIZE, DEFAULT_CANVAS_SIZE), resample=Image.Resampling.BOX)
    cells: list[list[tuple[int, int, int, int] | None]] = []
    for y in range(DEFAULT_CANVAS_SIZE):
        row: list[tuple[int, int, int, int] | None] = []
        for x in range(DEFAULT_CANVAS_SIZE):
            r, g, b, a = small.getpixel((x, y))
            on_border = x in (0, DEFAULT_CANVAS_SIZE - 1) or y in (0, DEFAULT_CANVAS_SIZE - 1)
            if on_border or a < 64 or _distance_sq((r, g, b), background) <= BACKGROUND_TOLERANCE_SQ:
                row.append(None)
            else:
                row.append((int(r), int(g), int(b), 255))
        cells.append(row)

    opaque_colors = sorted({cell[:3] for row in cells for cell in row if cell is not None})
    if not opaque_colors:
        raise IngestError("The image has no remaining subject after removing the background.")
    palette_rgb = _quantize_colors(opaque_colors, DEFAULT_MAX_OPAQUE_COLORS)
    palette = {PALETTE_KEYS[i]: (r, g, b, 255) for i, (r, g, b) in enumerate(palette_rgb)}

    def nearest_key(rgb: tuple[int, int, int]) -> str:
        best_index = 0
        best_distance: int | None = None
        for index, candidate in enumerate(palette_rgb):
            distance = _distance_sq(rgb, candidate)
            if best_distance is None or distance < best_distance:
                best_distance = distance
                best_index = index
        return PALETTE_KEYS[best_index]

    grid_rows: list[str] = []
    for row in cells:
        chars = []
        for cell in row:
            chars.append(TRANSPARENT if cell is None else nearest_key(cell[:3]))
        grid_rows.append("".join(chars))

    asset = SpriteAsset(
        schema_version="1.1",
        song=SongInfo(title=clean_title, artist=clean_artist),
        authoring_strategy=strategy,
        visual_subject=f"Pixelated image for {clean_title}",
        source_rationale=(
            "Converted from a raster image into a native 16x16 sprite by deterministic "
            "background removal, palette quantization, and border enforcement."
        ),
        confidence="medium",
        width=DEFAULT_CANVAS_SIZE,
        height=DEFAULT_CANVAS_SIZE,
        palette=palette,
        grid=tuple(grid_rows),
        animation=AnimationConfig(
            type="none",
            frame_count=1,
            frame_duration_ms=STATIC_FRAME_DURATION_MS,
            params={},
            frame_durations_ms=(),
        ),
        frames=(),
        provenance=(ProvenanceEntry(type="interpretation", note="Derived from an imported raster image; subject is illustrative."),),
        notes=notes,
    )
    result = validate_asset(asset)
    if not result.is_valid:
        messages = "; ".join(f"{issue.code}: {issue.message}" for issue in result.issues)
        raise IngestError(f"The image could not be converted into a valid sprite: {messages}")
    return asset


def ingest_image_bytes(
    data: bytes, title: str, artist: str | None = None, *, strategy: str = "deterministic", notes: str | None = None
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
            return ingest_image(image.copy(), title, artist, strategy=strategy, notes=notes)
    except IngestError:
        raise
    except UnidentifiedImageError as exc:
        raise IngestError("The file is not a supported image (PNG, JPEG, WebP, GIF, or BMP).") from exc
    except Exception as exc:
        raise IngestError(f"The image could not be decoded: {exc}") from exc


def _quantize_colors(colors: list[tuple[int, int, int]], max_colors: int) -> list[tuple[int, int, int]]:
    """Deterministically reduce distinct RGB colors to at most *max_colors*."""
    if len(colors) <= max_colors:
        return list(colors)
    strip = Image.new("RGB", (len(colors), 1))
    strip.putdata(colors)
    quantized = strip.quantize(colors=max_colors, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    palette_data = quantized.getpalette() or []
    used_indices = sorted({index for index in quantized.getdata() if index is not None})
    result: list[tuple[int, int, int]] = []
    for index in used_indices:
        base = index * 3
        rgb = (palette_data[base], palette_data[base + 1], palette_data[base + 2])
        if rgb not in result:
            result.append(rgb)  # type: ignore[arg-type]
    return result[:max_colors]
