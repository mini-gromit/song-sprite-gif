"""Strict pixel drawing helpers used by deterministic templates and native authoring.

Every helper refuses to draw outside the canvas instead of clipping silently.
An optional ``safe_margin`` reserves transparent border rows/columns (native
16x16 authoring uses a 1px safe margin).
"""

from __future__ import annotations

import math
from typing import Iterable, Sequence

from .errors import DrawingError
from .models import TRANSPARENT


class PixelCanvas:
    """A mutable character grid addressed by integer pixel coordinates."""

    def __init__(self, width: int, height: int, *, safe_margin: int = 0) -> None:
        if width <= 0 or height <= 0:
            raise DrawingError("Canvas dimensions must be positive.")
        if isinstance(safe_margin, bool) or not isinstance(safe_margin, int) or safe_margin < 0:
            raise DrawingError("safe_margin must be a non-negative integer.")
        if width <= 2 * safe_margin or height <= 2 * safe_margin:
            raise DrawingError(
                f"Canvas {width}x{height} is too small for a {safe_margin}px safe margin."
            )
        self.width = width
        self.height = height
        self.safe_margin = safe_margin
        self._min_x = safe_margin
        self._max_x = width - 1 - safe_margin
        self._min_y = safe_margin
        self._max_y = height - 1 - safe_margin
        self._rows: list[list[str]] = [[TRANSPARENT] * width for _ in range(height)]

    # -- coordinate checks -------------------------------------------------

    def _require_point(self, x: int, y: int, operation: str = "pixel") -> None:
        if isinstance(x, bool) or isinstance(y, bool) or not isinstance(x, int) or not isinstance(y, int):
            raise DrawingError(f"{operation} coordinates must be integers.")
        if not (self._min_x <= x <= self._max_x and self._min_y <= y <= self._max_y):
            suffix = (
                f" inside the safe {self._max_x - self._min_x + 1}x"
                f"{self._max_y - self._min_y + 1} interior"
                if self.safe_margin
                else ""
            )
            raise DrawingError(
                f"{operation} at ({x}, {y}) falls outside the {self.width}x{self.height} "
                f"canvas{suffix}."
            )

    def set(self, x: int, y: int, key: str) -> None:
        self._require_point(x, y, "drawing")
        if len(key) != 1:
            raise DrawingError(f"Pixel key {key!r} must be a single character.")
        self._rows[y][x] = key

    def get(self, x: int, y: int) -> str:
        self._require_point(x, y, "reading")
        return self._rows[y][x]

    def erase(self, x: int, y: int) -> None:
        self.set(x, y, TRANSPARENT)

    def rows(self) -> tuple[str, ...]:
        return tuple("".join(row) for row in self._rows)

    def clone(self) -> "PixelCanvas":
        copy = PixelCanvas(self.width, self.height, safe_margin=self.safe_margin)
        copy._rows = [row[:] for row in self._rows]
        return copy

    def _require_inside(self, x0: int, y0: int, x1: int, y1: int, operation: str) -> None:
        """Reject a primitive before drawing anything if any pixel is off-canvas."""
        if (
            not (self._min_x <= x0 <= x1 <= self._max_x)
            or not (self._min_y <= y0 <= y1 <= self._max_y)
        ):
            suffix = (
                f" inside the safe {self._max_x - self._min_x + 1}x"
                f"{self._max_y - self._min_y + 1} interior"
                if self.safe_margin
                else ""
            )
            raise DrawingError(
                f"{operation} at ({x0}, {y0})-({x1}, {y1}) falls outside the "
                f"{self.width}x{self.height} canvas{suffix}."
            )

    # -- primitives --------------------------------------------------------

    def fill_rect(self, x0: int, y0: int, x1: int, y1: int, key: str) -> None:
        """Fill an inclusive rectangle."""
        if x1 < x0 or y1 < y0:
            raise DrawingError("fill_rect requires x1 >= x0 and y1 >= y0.")
        self._require_inside(x0, y0, x1, y1, "fill_rect")
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                self.set(x, y, key)

    def outline_rect(self, x0: int, y0: int, x1: int, y1: int, key: str) -> None:
        """Draw the 1px perimeter of an inclusive rectangle."""
        if x1 < x0 or y1 < y0:
            raise DrawingError("outline_rect requires x1 >= x0 and y1 >= y0.")
        self._require_inside(x0, y0, x1, y1, "outline_rect")
        for x in range(x0, x1 + 1):
            self.set(x, y0, key)
            self.set(x, y1, key)
        for y in range(y0 + 1, y1):
            self.set(x0, y, key)
            self.set(x1, y, key)

    def hline(self, y: int, x0: int, x1: int, key: str) -> None:
        """Draw an inclusive horizontal line."""
        self.fill_rect(x0, y, x1, y, key)

    def vline(self, x: int, y0: int, y1: int, key: str) -> None:
        """Draw an inclusive vertical line."""
        self.fill_rect(x, y0, x, y1, key)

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

    def fill_ring(
        self,
        cx: int,
        cy: int,
        outer_rx: int,
        outer_ry: int,
        inner_rx: int,
        inner_ry: int,
        key: str,
    ) -> None:
        """Fill an elliptical ring between an outer and an inner ellipse."""
        if min(outer_rx, outer_ry) < 0 or min(inner_rx, inner_ry) < 0:
            raise DrawingError("fill_ring radii must be non-negative.")
        if inner_rx > outer_rx or inner_ry > outer_ry:
            raise DrawingError("fill_ring inner radii must not exceed outer radii.")
        self._require_inside(cx - outer_rx, cy - outer_ry, cx + outer_rx, cy + outer_ry, "fill_ring")
        outer_x, outer_y = outer_rx + 0.5, outer_ry + 0.5
        inner_x, inner_y = inner_rx + 0.5, inner_ry + 0.5
        for y in range(cy - outer_ry, cy + outer_ry + 1):
            for x in range(cx - outer_rx, cx + outer_rx + 1):
                dx = (x - cx) / outer_x
                dy = (y - cy) / outer_y
                if dx * dx + dy * dy > 1.0:
                    continue
                ix = (x - cx) / inner_x
                iy = (y - cy) / inner_y
                if ix * ix + iy * iy > 1.0:
                    self.set(x, y, key)

    def draw_line(self, x0: int, y0: int, x1: int, y1: int, key: str) -> None:
        """Draw a one-pixel Bresenham line including both endpoints."""
        self._require_point(x0, y0, "line endpoint")
        self._require_point(x1, y1, "line endpoint")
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
            self._require_point(x, y, "polygon vertex")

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

    def stamp(
        self,
        x: int,
        y: int,
        pattern: Iterable[str],
        key: str | None,
    ) -> None:
        """Stamp a small character pattern.

        When ``key`` is given, non-'.' cells use that key. When ``key`` is
        ``None`` the pattern's own characters are used as palette keys.
        """
        rows = list(pattern)
        if not rows:
            return
        cells = [
            (x + col_offset, y + row_offset, ch if key is None else key)
            for row_offset, row in enumerate(rows)
            for col_offset, ch in enumerate(row)
            if ch != TRANSPARENT
        ]
        for col_x, col_y, _cell_key in cells:
            self._require_point(col_x, col_y, "stamp")
        for col_x, col_y, cell_key in cells:
            self.set(col_x, col_y, cell_key)
