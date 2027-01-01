"""Native 16x16 pixel-grid artwork: detection and lossless preservation.

The engine distinguishes two artwork input kinds explicitly:

* ``native_grid`` - artwork already authored as a 16x16 character grid with an
  explicit flat RGBA palette (schema 1.0-1.2 assets, native authoring scripts,
  or a lossless 16x16 export / clean integer nearest-neighbour upscale of one).
  It must go straight to validation and deterministic rendering. No resizing,
  palette quantization, subject isolation, cleanup, or pixel replacement is
  allowed.
* ``external_raster`` - arbitrary larger, diffusion-generated, or user-supplied
  raster artwork (for example a 512x512 diffusion image). It requires the
  separate lossy conversion pipeline in ``pixelart.py`` / ``ingest.py`` and must
  never silently stand in for native-grid artwork.

This module performs no AI calls, no network access, and no image processing
beyond exact pixel comparison. Detection is deterministic.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

from PIL import Image, ImageOps

from .models import DEFAULT_MAX_OPAQUE_COLORS, DEFAULT_CANVAS_SIZE, RGBA, TRANSPARENT

NATIVE_GRID_SIZE = DEFAULT_CANVAS_SIZE
SOURCE_KIND_NATIVE_GRID = "native_grid"
SOURCE_KIND_EXTERNAL_RASTER = "external_raster"
PALETTE_KEYS = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789"


class NativeGridError(ValueError):
    """Raised when an image is not clean native 16x16 pixel-grid artwork."""


@dataclass(frozen=True)
class NativeGrid:
    """Exact 16x16 character grid and explicit RGBA palette recovered losslessly."""

    width: int
    height: int
    grid: tuple[str, ...]
    palette: Mapping[str, RGBA]
    upscale_factor: int = 1
    source_kind: str = SOURCE_KIND_NATIVE_GRID

    @property
    def opaque_pixels(self) -> int:
        return sum(1 for row in self.grid for ch in row if ch != TRANSPARENT)

    def to_rgba_image(self) -> Image.Image:
        """Render the exact grid back to a native-size RGBA image."""
        image = Image.new("RGBA", (self.width, self.height), (0, 0, 0, 0))
        pixels: list[RGBA] = []
        for row in self.grid:
            for ch in row:
                if ch == TRANSPARENT:
                    pixels.append((0, 0, 0, 0))
                else:
                    pixels.append(self.palette[ch])
        image.putdata(pixels)
        return image

    def to_dict(self) -> dict[str, Any]:
        return {
            "source_kind": self.source_kind,
            "width": self.width,
            "height": self.height,
            "upscale_factor": self.upscale_factor,
            "grid": list(self.grid),
            "palette": {key: list(rgba) for key, rgba in self.palette.items()},
            "opaque_pixels": self.opaque_pixels,
        }


def _prepare_rgba(image: Image.Image) -> Image.Image:
    if getattr(image, "is_animated", False):
        image.seek(0)
    return ImageOps.exif_transpose(image).convert("RGBA")


def _analyze(
    image: Image.Image, *, max_colors: int = DEFAULT_MAX_OPAQUE_COLORS
) -> tuple[NativeGrid | None, str | None]:
    """Return (native_grid, None) or (None, reason) for an image."""
    if not isinstance(image, Image.Image):
        return None, "input is not a Pillow image"
    if isinstance(max_colors, bool) or not isinstance(max_colors, int) or max_colors < 1:
        raise ValueError("max_colors must be a positive integer")
    rgba = _prepare_rgba(image)
    width, height = rgba.size
    if width != height:
        return None, f"image is {width}x{height}; native grid artwork must be square"
    if width % NATIVE_GRID_SIZE != 0:
        return None, (
            f"image is {width}x{height}; native grid artwork must be "
            f"{NATIVE_GRID_SIZE}x{NATIVE_GRID_SIZE} or an integer "
            f"nearest-neighbour upscale of it"
        )
    factor = width // NATIVE_GRID_SIZE
    if factor * NATIVE_GRID_SIZE != width:
        return None, "image size is not an integer multiple of 16"
    if len(PALETTE_KEYS) > 255 and max_colors > 255:  # pragma: no cover - contract limit
        max_colors = 255

    pixels = rgba.load()
    cell_size = factor
    cells: list[list[RGBA | None]] = []
    for gy in range(NATIVE_GRID_SIZE):
        row: list[RGBA | None] = []
        for gx in range(NATIVE_GRID_SIZE):
            first = pixels[gx * cell_size, gy * cell_size]
            uniform = True
            for y in range(gy * cell_size, (gy + 1) * cell_size):
                for x in range(gx * cell_size, (gx + 1) * cell_size):
                    if pixels[x, y] != first:
                        uniform = False
                        break
                if not uniform:
                    break
            if not uniform:
                return None, (
                    f"image is not made of clean {factor}x{factor} uniform pixel blocks "
                    "(likely filtered, antialiased, or non-pixel-aligned)"
                )
            if first[3] == 0:
                row.append(None)
            elif first[3] == 255:
                row.append((first[0], first[1], first[2], 255))
            else:
                return None, (
                    f"partial alpha value {first[3]} found at cell ({gx}, {gy}); "
                    "native grid pixels must be fully transparent or opaque"
                )
        cells.append(row)

    # Native-grid artwork keeps the contract's 1px transparent border.
    for x in range(NATIVE_GRID_SIZE):
        if cells[0][x] is not None or cells[NATIVE_GRID_SIZE - 1][x] is not None:
            return None, "opaque pixel touches the top/bottom border; 1px transparent border required"
    for y in range(NATIVE_GRID_SIZE):
        if cells[y][0] is not None or cells[y][NATIVE_GRID_SIZE - 1] is not None:
            return None, "opaque pixel touches the left/right border; 1px transparent border required"

    opaque_colors: list[RGBA] = []
    for row in cells:
        for value in row:
            if value is not None and value not in opaque_colors:
                opaque_colors.append(value)
    if not opaque_colors:
        return None, "image has no opaque pixels"
    if len(opaque_colors) > max_colors:
        return None, (
            f"image uses {len(opaque_colors)} opaque colors, exceeding the limit of {max_colors}"
        )
    if len(opaque_colors) > len(PALETTE_KEYS):
        return None, "too many opaque colors for the sprite palette"

    key_for_color = {
        color: PALETTE_KEYS[index] for index, color in enumerate(opaque_colors)
    }
    palette = {key_for_color[color]: color for color in opaque_colors}
    rows = tuple(
        "".join(TRANSPARENT if value is None else key_for_color[value] for value in row)
        for row in cells
    )
    return (
        NativeGrid(
            width=NATIVE_GRID_SIZE,
            height=NATIVE_GRID_SIZE,
            grid=rows,
            palette=palette,
            upscale_factor=factor,
        ),
        None,
    )


def detect_native_grid(
    image: Image.Image, *, max_colors: int = DEFAULT_MAX_OPAQUE_COLORS
) -> NativeGrid | None:
    """Return exact native-grid artwork, or ``None`` when the image is not one.

    Accepts a 16x16 image or an exact integer nearest-neighbour upscale
    (32x32, 48x48, 64x64, ...). Every output cell must be a uniform block of
    one fully transparent or fully opaque colour, with the 1px transparent
    border required by the sprite contract. Colours are preserved bit-exactly.
    """
    grid, _reason = _analyze(image, max_colors=max_colors)
    return grid


def require_native_grid(
    image: Image.Image, *, max_colors: int = DEFAULT_MAX_OPAQUE_COLORS
) -> NativeGrid:
    """Return exact native-grid artwork or raise a clear NativeGridError."""
    grid, reason = _analyze(image, max_colors=max_colors)
    if grid is None:
        raise NativeGridError(
            "The image is not clean native 16x16 pixel-grid artwork: "
            f"{reason}. Use the external raster conversion pipeline for non-native images."
        )
    return grid


def classify_artwork_source(
    image: Image.Image, *, max_colors: int = DEFAULT_MAX_OPAQUE_COLORS
) -> str:
    """Classify an image as ``native_grid`` or ``external_raster``."""
    return (
        SOURCE_KIND_NATIVE_GRID
        if detect_native_grid(image, max_colors=max_colors) is not None
        else SOURCE_KIND_EXTERNAL_RASTER
    )


__all__ = [
    "NATIVE_GRID_SIZE",
    "SOURCE_KIND_NATIVE_GRID",
    "SOURCE_KIND_EXTERNAL_RASTER",
    "NativeGrid",
    "NativeGridError",
    "classify_artwork_source",
    "detect_native_grid",
    "require_native_grid",
]
