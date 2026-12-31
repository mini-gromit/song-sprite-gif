"""Strict pixel drawing helpers used by deterministic templates.

Every helper refuses to draw outside the canvas instead of clipping silently.
"""

from __future__ import annotations

import math
from typing import Iterable, Sequence

from .errors import DrawingError
from .models import TRANSPARENT


class PixelCanvas:
    """A mutable character grid addressed by integer pixel coordinates."""

    def __init__(self, width: int, height: int) -> None:
        if width <= 0 or height <= 0:
            raise DrawingError("Canvas dimensions must be positive.")
        self.width = width
        self.height = height
        self._rows: list[list[str]] = [[TRANSPARENT] * width for _ in range(height)]

    def set(self, x: int, y: int, key: str) -> None:
        if not (0 <= x < self.width and 0 <= y < self.height):
            raise DrawingError(
                f"Drawing at ({x}, {y}) falls outside the {self.width}x{self.height} canvas."
            )
        if len(key) != 1:
            raise DrawingError(f"Pixel key {key!r} must be a single character.")
        self._rows[y][x] = key

    def get(self, x: int, y: int) -> str:
        if not (0 <= x < self.width and 0 <= y < self.height):
            raise DrawingError(
                f"Reading ({x}, {y}) falls outside the {self.width}x{self.height} canvas."
            )
        return self._rows[y][x]

    def erase(self, x: int, y: int) -> None:
        self.set(x, y, TRANSPARENT)

    def rows(self) -> tuple[str, ...]:
        return tuple("".join(row) for row in self._rows)

    def _require_inside(self, x0: int, y0: int, x1: int, y1: int, operation: str) -> None:
        """Reject a primitive before drawing anything if any pixel is off-canvas."""
        if not (0 <= x0 <= x1 < self.width and 0 <= y0 <= y1 < self.height):
            raise DrawingError(
                f"{operation} at ({x0}, {y0})-({x1}, {y1}) falls outside the "
                f"{self.width}x{self.height} canvas."
            )

    def fill_rect(self, x0: int, y0: int, x1: int, y1: int, key: str) -> None:
        """Fill an inclusive rectangle."""
        if x1 < x0 or y1 < y0:
            raise DrawingError("fill_rect requires x1 >= x0 and y1 >= y0.")
        self._require_inside(x0, y0, x1, y1, "fill_rect")
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                self.set(x, y, key)

    def fill_ellipse(self, cx: int, cy: int, rx: int, ry: int, key: str) -> None:
        """Fill a pixel ellipse centred on (cx, cy) with radii rx and ry."""
        if rx < 0 or ry < 0:
            raise DrawingError("fill_ellipse radii must be non-negative.")
        self._require_inside(cx - rx, cy - ry, cx + rx, cy + ry, "fill_ellipse")
        rx_f, ry_f = rx + 0.5, ry + 0.5
        for y in range(cy - ry, cy + ry + 1):
            for x in range(cx - rx, cx + rx + 1):
                dx = (x - cx) / rx_f
                dy = (y - cy) / ry_f
                if dx * dx + dy * dy <= 1.0:
                    self.set(x, y, key)

    def fill_circle(self, cx: int, cy: int, radius: int, key: str) -> None:
        self.fill_ellipse(cx, cy, radius, radius, key)

    def draw_line(self, x0: int, y0: int, x1: int, y1: int, key: str) -> None:
        """Draw a one-pixel Bresenham line including both endpoints."""
        for x, y in ((x0, y0), (x1, y1)):
            if not (0 <= x < self.width and 0 <= y < self.height):
                raise DrawingError(
                    f"Line endpoint ({x}, {y}) falls outside the "
                    f"{self.width}x{self.height} canvas."
                )
        dx = abs(x1 - x0)
        dy = -abs(y1 - y0)
        sx = 1 if x0 < x1 else -1
        sy = 1 if y0 < y1 else -1
        err = dx + dy
        x, y = x0, y0
        while True:
            self.set(x, y, key)
            if x == x1 and y == y1:
                break
            doubled = 2 * err
            if doubled >= dy:
                err += dy
                x += sx
            if doubled <= dx:
                err += dx
                y += sy

    def fill_polygon(self, points: Sequence[tuple[int, int]], key: str) -> None:
        """Fill a polygon and stroke its edges so thin tips stay visible."""
        if len(points) < 3:
            raise DrawingError("fill_polygon requires at least three points.")
        for x, y in points:
            if not (0 <= x < self.width and 0 <= y < self.height):
                raise DrawingError(
                    f"Polygon vertex ({x}, {y}) falls outside the "
                    f"{self.width}x{self.height} canvas."
                )

        ys = [y for _, y in points]
        min_y, max_y = min(ys), max(ys)
        for y in range(min_y, max_y + 1):
            center_y = y + 0.5
            crossings: list[float] = []
            for index, (x0, y0) in enumerate(points):
                x1, y1 = points[(index + 1) % len(points)]
                if (y0 <= center_y < y1) or (y1 <= center_y < y0):
                    t = (center_y - y0) / (y1 - y0)
                    crossings.append(x0 + t * (x1 - x0))
            crossings.sort()
            for left, right in zip(crossings[0::2], crossings[1::2]):
                x_start = math.ceil(left - 0.5)
                x_end = math.ceil(right - 0.5) - 1
                for x in range(x_start, x_end + 1):
                    self.set(x, y, key)
        for index, (x0, y0) in enumerate(points):
            x1, y1 = points[(index + 1) % len(points)]
            self.draw_line(x0, y0, x1, y1, key)

    def stamp(self, x: int, y: int, pattern: Iterable[str], key: str) -> None:
        """Stamp a small character pattern; non-'.' cells use ``key``."""
        rows = list(pattern)
        cells = [
            (x + col_offset, y + row_offset)
            for row_offset, row in enumerate(rows)
            for col_offset, ch in enumerate(row)
            if ch != TRANSPARENT
        ]
        for col_x, col_y in cells:
            if not (0 <= col_x < self.width and 0 <= col_y < self.height):
                raise DrawingError(
                    f"Stamp at ({x}, {y}) falls outside the {self.width}x{self.height} canvas."
                )
        for col_x, col_y in cells:
            self.set(col_x, col_y, key)
