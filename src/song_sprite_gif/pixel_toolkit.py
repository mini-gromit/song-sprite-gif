"""Native 16x16 pixel-art authoring toolkit.

A small, readable Python layer for coding agents and humans to construct native
16x16 sprite grids directly: explicit palette roles, strict pixel primitives,
named authored poses, stable base canvases, and a schema 1.2 asset builder.

The toolkit never generates raster images, never downsamples, and never calls
an AI provider. Every drawn pixel is an explicit coordinate and palette key.
The output is the same canonical sprite asset used by validation, preview,
approval, the deterministic animation engine, and the GIF renderer.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Iterable, Mapping, Sequence

from .creative_brief import CreativeBrief, PoseSpec
from .drawing import PixelCanvas
from .errors import DrawingError, ValidationError
from .models import (
    RGBA,
    SCHEMA_VERSION,
    STRATEGY_AI,
    AnimationConfig,
    AuthoredFrame,
    DesignMetadata,
    ProvenanceEntry,
    SongInfo,
    SpriteAsset,
    TRANSPARENT,
)
from .validation import validate_asset

NATIVE_SIZE = 16
NATIVE_SAFE_MARGIN = 1
MIN_POSES = 2
MAX_POSES = 64
MIN_DURATION_MS = 20
MAX_DURATION_MS = 60_000


def rgb(r: int, g: int, b: int) -> RGBA:
    """Convenience constructor for an opaque RGBA colour."""
    return (r, g, b, 255)


@dataclass(frozen=True)
class Color:
    """One palette entry: an opaque RGBA colour and its visual role."""

    rgba: tuple[int, ...]
    role: str = ""

    def __post_init__(self) -> None:
        value = tuple(self.rgba)
        if len(value) == 3:
            value = (*value, 255)
        if len(value) != 4:
            raise DrawingError("Color requires an (r, g, b) or (r, g, b, a) tuple.")
        if any(isinstance(channel, bool) or not isinstance(channel, int) for channel in value):
            raise DrawingError("Color channels must be integers.")
        if any(not 0 <= channel <= 255 for channel in value):
            raise DrawingError("Color channels must be between 0 and 255.")
        if value[3] != 255:
            raise DrawingError(
                "Palette colours must be opaque (alpha 255); use the transparent pixel instead."
            )
        object.__setattr__(self, "rgba", (value[0], value[1], value[2], 255))
        if not isinstance(self.role, str):
            raise DrawingError("Color role must be a string.")


class Palette:
    """Explicit flat RGBA palette with single-character keys and named roles."""

    def __init__(self, entries: Mapping[str, Color | Sequence[int] | Mapping[str, Any]] | None = None):
        self._colors: dict[str, RGBA] = {}
        self._roles: dict[str, str] = {}
        if entries:
            if not isinstance(entries, Mapping):
                raise DrawingError("Palette entries must be a mapping of key -> colour.")
            for key, value in entries.items():
                self.add(key, value)

    @staticmethod
    def _validate_key(key: str) -> str:
        if (
            not isinstance(key, str)
            or len(key) != 1
            or key == TRANSPARENT
            or not key.isprintable()
            or key.isspace()
        ):
            raise DrawingError(
                f"Palette key {key!r} must be one visible non-'.' character."
            )
        return key

    def add(self, key: str, value: Color | Sequence[int] | Mapping[str, Any]) -> "Palette":
        key = self._validate_key(key)
        if isinstance(value, Color):
            color = value
        elif isinstance(value, Mapping):
            color = Color(value.get("rgba", ()), str(value.get("role", "")))
        elif isinstance(value, (tuple, list)):
            color = Color(tuple(value))
        else:
            raise DrawingError(f"Unsupported palette colour value for {key!r}.")
        if color.rgba in self._colors.values():
            existing = next(k for k, rgba in self._colors.items() if rgba == color.rgba)
            raise DrawingError(
                f"Palette colour {color.rgba} is already assigned to key {existing!r}; "
                "give every palette role a distinct RGBA value."
            )
        self._colors[key] = color.rgba
        if color.role:
            self._roles[key] = color.role
        return self

    def __contains__(self, key: object) -> bool:
        return key in self._colors

    def __getitem__(self, key: str) -> RGBA:
        return self._colors[key]

    def __len__(self) -> int:
        return len(self._colors)

    def keys(self) -> tuple[str, ...]:
        return tuple(self._colors)

    def items(self) -> tuple[tuple[str, RGBA], ...]:
        return tuple(self._colors.items())

    def values(self) -> tuple[RGBA, ...]:
        return tuple(self._colors.values())

    def role(self, key: str) -> str:
        return self._roles.get(key, "")

    def roles(self) -> dict[str, str]:
        return dict(self._roles)

    def to_dict(self) -> dict[str, RGBA]:
        return dict(self._colors)


class NativeCanvas(PixelCanvas):
    """16x16-safe drawing canvas with strict palette validation and chainable primitives."""

    def __init__(
        self,
        palette: Palette | Mapping[str, Color | Sequence[int]],
        *,
        width: int = NATIVE_SIZE,
        height: int = NATIVE_SIZE,
        safe_margin: int = NATIVE_SAFE_MARGIN,
        name: str = "",
    ) -> None:
        if palette is None:
            raise DrawingError("NativeCanvas requires a palette.")
        self.palette = palette if isinstance(palette, Palette) else Palette(palette)
        super().__init__(width, height, safe_margin=safe_margin)
        self.name = name

    # -- palette-aware validation -----------------------------------------

    def _check_key(self, key: str) -> str:
        if not isinstance(key, str) or len(key) != 1:
            raise DrawingError(f"Pixel key {key!r} must be a single character.")
        if key == TRANSPARENT:
            return key
        if key not in self.palette:
            raise DrawingError(
                f"Palette key {key!r} is not defined in the palette {self.palette.keys()}."
            )
        return key

    def clone(self) -> "NativeCanvas":
        copy = NativeCanvas(
            self.palette,
            width=self.width,
            height=self.height,
            safe_margin=self.safe_margin,
            name=self.name,
        )
        copy._rows = [row[:] for row in self._rows]
        return copy

    def _copy_from(self, other: "NativeCanvas") -> "NativeCanvas":
        if other.width != self.width or other.height != self.height:
            raise DrawingError(
                f"Canvas size {other.width}x{other.height} does not match "
                f"{self.width}x{self.height}."
            )
        for y, row in enumerate(other.rows()):
            for x, ch in enumerate(row):
                self._check_key(ch)
                self._rows[y][x] = ch
        return self

    # -- chainable primitives ---------------------------------------------

    def set(self, x: int, y: int, key: str) -> "NativeCanvas":  # type: ignore[override]
        self._check_key(key)
        super().set(x, y, key)
        return self

    def px(self, x: int, y: int, key: str) -> "NativeCanvas":
        """Place one pixel at (x, y)."""
        return self.set(x, y, key)

    def erase(self, x: int, y: int) -> "NativeCanvas":  # type: ignore[override]
        super().set(x, y, TRANSPARENT)
        return self

    def clear(self) -> "NativeCanvas":
        """Erase every pixel back to transparent."""
        self._rows = [[TRANSPARENT] * self.width for _ in range(self.height)]
        return self

    def fill_rect(self, x0: int, y0: int, x1: int, y1: int, key: str) -> "NativeCanvas":  # type: ignore[override]
        self._check_key(key)
        super().fill_rect(x0, y0, x1, y1, key)
        return self

    def rect(self, x0: int, y0: int, x1: int, y1: int, key: str) -> "NativeCanvas":
        return self.fill_rect(x0, y0, x1, y1, key)

    def outline_rect(self, x0: int, y0: int, x1: int, y1: int, key: str) -> "NativeCanvas":  # type: ignore[override]
        self._check_key(key)
        super().outline_rect(x0, y0, x1, y1, key)
        return self

    def hline(self, y: int, x0: int, x1: int, key: str) -> "NativeCanvas":  # type: ignore[override]
        return self.fill_rect(x0, y, x1, y, key)

    def vline(self, x: int, y0: int, y1: int, key: str) -> "NativeCanvas":  # type: ignore[override]
        return self.fill_rect(x, y0, x, y1, key)

    def fill_ellipse(self, cx: int, cy: int, rx: int, ry: int, key: str) -> "NativeCanvas":  # type: ignore[override]
        self._check_key(key)
        super().fill_ellipse(cx, cy, rx, ry, key)
        return self

    def ellipse(self, cx: int, cy: int, rx: int, ry: int, key: str) -> "NativeCanvas":
        return self.fill_ellipse(cx, cy, rx, ry, key)

    def fill_circle(self, cx: int, cy: int, radius: int, key: str) -> "NativeCanvas":  # type: ignore[override]
        return self.fill_ellipse(cx, cy, radius, radius, key)

    def disc(self, cx: int, cy: int, radius: int, key: str) -> "NativeCanvas":
        return self.fill_circle(cx, cy, radius, key)

    def fill_ring(
        self,
        cx: int,
        cy: int,
        outer_rx: int,
        outer_ry: int,
        inner_rx: int,
        inner_ry: int,
        key: str,
    ) -> "NativeCanvas":  # type: ignore[override]
        self._check_key(key)
        super().fill_ring(cx, cy, outer_rx, outer_ry, inner_rx, inner_ry, key)
        return self

    def ring(
        self,
        cx: int,
        cy: int,
        outer_rx: int,
        outer_ry: int,
        inner_rx: int,
        inner_ry: int,
        key: str,
    ) -> "NativeCanvas":
        return self.fill_ring(cx, cy, outer_rx, outer_ry, inner_rx, inner_ry, key)

    def draw_line(self, x0: int, y0: int, x1: int, y1: int, key: str) -> "NativeCanvas":  # type: ignore[override]
        self._check_key(key)
        super().draw_line(x0, y0, x1, y1, key)
        return self

    def line(self, x0: int, y0: int, x1: int, y1: int, key: str) -> "NativeCanvas":
        return self.draw_line(x0, y0, x1, y1, key)

    def fill_polygon(self, points: Sequence[tuple[int, int]], key: str) -> "NativeCanvas":  # type: ignore[override]
        self._check_key(key)
        super().fill_polygon(points, key)
        return self

    def poly(self, points: Sequence[tuple[int, int]], key: str) -> "NativeCanvas":
        return self.fill_polygon(points, key)

    def stamp(
        self,
        x: int,
        y: int,
        pattern: Iterable[str],
        key: str | None = None,
    ) -> "NativeCanvas":  # type: ignore[override]
        rows = list(pattern)
        cells: list[tuple[int, int, str]] = []
        for row_offset, row in enumerate(rows):
            for col_offset, ch in enumerate(row):
                if ch == TRANSPARENT:
                    continue
                cell_key = ch if key is None else key
                self._check_key(cell_key)
                cells.append((x + col_offset, y + row_offset, cell_key))
        for col_x, col_y, _cell_key in cells:
            self._require_point(col_x, col_y, "stamp")
        for col_x, col_y, cell_key in cells:
            self._rows[col_y][col_x] = cell_key
        return self

    def stamp_map(
        self,
        x: int,
        y: int,
        pattern: Iterable[str],
        mapping: Mapping[str, str],
    ) -> "NativeCanvas":
        """Stamp a pattern, remapping each non-'.' character through ``mapping``."""
        rows = list(pattern)
        cells: list[tuple[int, int, str]] = []
        for row_offset, row in enumerate(rows):
            for col_offset, ch in enumerate(row):
                if ch == TRANSPARENT:
                    continue
                if ch not in mapping:
                    raise DrawingError(f"Pattern character {ch!r} has no mapping in stamp_map.")
                cell_key = mapping[ch]
                if cell_key == TRANSPARENT:
                    continue
                self._check_key(cell_key)
                cells.append((x + col_offset, y + row_offset, cell_key))
        for col_x, col_y, _cell_key in cells:
            self._require_point(col_x, col_y, "stamp_map")
        for col_x, col_y, cell_key in cells:
            self._rows[col_y][col_x] = cell_key
        return self

    def pixels(self, points: Iterable[tuple[int, int]], key: str) -> "NativeCanvas":
        """Place a collection of individual pixels."""
        self._check_key(key)
        coords = list(points)
        for x, y in coords:
            self._require_point(x, y, "pixels")
        for x, y in coords:
            self._rows[y][x] = key
        return self

    def cluster(self, points: Iterable[tuple[int, int]], key: str) -> "NativeCanvas":
        """Draw a single 8-connected pixel cluster (raises if points are disconnected)."""
        self._check_key(key)
        coords = list(dict.fromkeys(points))
        if not coords:
            raise DrawingError("cluster requires at least one pixel.")
        for x, y in coords:
            self._require_point(x, y, "cluster")
        remaining = set(coords)
        start = coords[0]
        stack = [start]
        remaining.discard(start)
        while stack:
            cx, cy = stack.pop()
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    if dx == 0 and dy == 0:
                        continue
                    neighbour = (cx + dx, cy + dy)
                    if neighbour in remaining:
                        remaining.discard(neighbour)
                        stack.append(neighbour)
        if remaining:
            raise DrawingError(
                f"cluster points are not one connected 8-connected group; "
                f"{len(remaining)} pixel(s) are disconnected."
            )
        for x, y in coords:
            self._rows[y][x] = key
        return self

    def mirror(self, x: int, y: int, key: str, *, axis: str = "vertical") -> "NativeCanvas":
        """Draw a pixel and its mirrored twin across the canvas axis."""
        self._check_key(key)
        if axis == "vertical":
            twin = (self.width - 1 - x, y)
        elif axis == "horizontal":
            twin = (x, self.height - 1 - y)
        else:
            raise DrawingError("mirror axis must be 'vertical' or 'horizontal'.")
        self._require_point(x, y, "mirror")
        self._require_point(twin[0], twin[1], "mirror")
        self._rows[y][x] = key
        self._rows[twin[1]][twin[0]] = key
        return self

    def replace_pixels(self, edits: Iterable[tuple[int, int, str]]) -> "NativeCanvas":
        """Apply individual pixel edits (use '.' to erase)."""
        prepared: list[tuple[int, int, str]] = []
        for edit in edits:
            if len(edit) != 3:
                raise DrawingError("Each pixel edit must be (x, y, key).")
            x, y, key = edit
            self._require_point(x, y, "pixel edit")
            self._check_key(key)
            prepared.append((x, y, key))
        for x, y, key in prepared:
            self._rows[y][x] = key
        return self

    def outline_opaque(self, key: str) -> "NativeCanvas":
        """Add a 1px outline in transparent cells adjacent to opaque pixels."""
        self._check_key(key)
        additions: list[tuple[int, int]] = []
        for y in range(self._min_y, self._max_y + 1):
            for x in range(self._min_x, self._max_x + 1):
                if self._rows[y][x] != TRANSPARENT:
                    continue
                for nx, ny in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)):
                    if (
                        self._min_x <= nx <= self._max_x
                        and self._min_y <= ny <= self._max_y
                        and self._rows[ny][nx] != TRANSPARENT
                    ):
                        additions.append((x, y))
                        break
        for x, y in additions:
            self._rows[y][x] = key
        return self

    def used_keys(self) -> set[str]:
        return {ch for row in self._rows for ch in row if ch != TRANSPARENT}

    def opaque_pixels(self) -> int:
        return sum(1 for row in self._rows for ch in row if ch != TRANSPARENT)

    def bbox(self) -> tuple[int, int, int, int] | None:
        coords = [
            (x, y)
            for y, row in enumerate(self._rows)
            for x, ch in enumerate(row)
            if ch != TRANSPARENT
        ]
        if not coords:
            return None
        xs = [x for x, _ in coords]
        ys = [y for _, y in coords]
        return min(xs), min(ys), max(xs), max(ys)


# ---------------------------------------------------------------------------
# Small reusable expression / motif helpers


def eye(
    canvas: NativeCanvas,
    x: int,
    y: int,
    *,
    key: str = "K",
    glint: str | None = None,
    state: str = "open",
) -> NativeCanvas:
    """Draw a 2x2 eye whose top-left pixel is (x, y)."""
    if state == "open":
        canvas.rect(x, y, x + 1, y + 1, key)
        if glint is not None:
            canvas.px(x, y, glint)
    elif state in ("closed", "blink", "wink"):
        canvas.hline(y + 1, x, x + 1, key)
    else:
        raise DrawingError(f"Unknown eye state {state!r}.")
    return canvas


def eyes(
    canvas: NativeCanvas,
    left: tuple[int, int],
    right: tuple[int, int],
    *,
    key: str = "K",
    glint: str | None = None,
    state: str = "open",
) -> NativeCanvas:
    """Draw a pair of eyes with a shared expression state."""
    if state not in ("open", "blink", "wink_left", "wink_right"):
        raise DrawingError(
            f"Unknown eyes state {state!r}; use 'open', 'blink', 'wink_left', or 'wink_right'."
        )
    left_state = "open"
    right_state = "open"
    if state == "blink":
        left_state = right_state = "closed"
    elif state == "wink_left":
        left_state = "closed"
    elif state == "wink_right":
        right_state = "closed"
    eye(canvas, left[0], left[1], key=key, glint=glint, state=left_state)
    eye(canvas, right[0], right[1], key=key, glint=glint, state=right_state)
    return canvas


MOUTH_PATTERNS: dict[str, tuple[str, ...]] = {
    "smile": ("K..K", ".KK."),
    "smile_small": ("K.K", ".K."),
    "open": ("KKKK", ".KK."),
    "grin": ("K..K", "KKKK"),
    "flat": ("KKKK",),
    "frown": (".KK.", "K..K"),
    "smirk": ("...K", ".KK."),
    "o": (".KK.", ".KK."),
}


def mouth(
    canvas: NativeCanvas,
    x: int,
    y: int,
    *,
    style: str = "smile",
    key: str = "K",
) -> NativeCanvas:
    """Stamp a small pixel mouth with top-left at (x, y)."""
    if style not in MOUTH_PATTERNS:
        raise DrawingError(
            f"Unknown mouth style {style!r}; choose one of {sorted(MOUTH_PATTERNS)}."
        )
    return canvas.stamp_map(x, y, MOUTH_PATTERNS[style], {"K": key})


def cheek(canvas: NativeCanvas, x: int, y: int, key: str) -> NativeCanvas:
    """Draw a 2x1 rosy cheek cluster starting at (x, y)."""
    return canvas.hline(y, x, x + 1, key)


def sparkle(
    canvas: NativeCanvas,
    x: int,
    y: int,
    key: str,
    *,
    core: str | None = None,
) -> NativeCanvas:
    """Draw a 5-pixel plus-shaped sparkle centred on (x, y)."""
    canvas.pixels([(x, y), (x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)], key)
    if core is not None:
        canvas.px(x, y, core)
    return canvas


# ---------------------------------------------------------------------------
# Named pose construction and asset builder


@dataclass(frozen=True)
class NativePose:
    name: str
    duration_ms: int
    grid: tuple[str, ...]


class NativeSprite:
    """Build one native-authored sprite from an anchored base and named poses."""

    def __init__(
        self,
        *,
        title: str,
        artist: str | None = None,
        palette: Palette | Mapping[str, Color | Sequence[int]],
        brief: CreativeBrief | None = None,
        visual_subject: str | None = None,
        source_rationale: str | None = None,
        confidence: str = "high",
        strategy: str = STRATEGY_AI,
        design: DesignMetadata | None = None,
        width: int = NATIVE_SIZE,
        height: int = NATIVE_SIZE,
        safe_margin: int = NATIVE_SAFE_MARGIN,
    ) -> None:
        self.song = SongInfo(title, artist)
        self.palette = palette if isinstance(palette, Palette) else Palette(palette)
        if brief is not None:
            if brief.title.strip().casefold() != self.song.title.strip().casefold():
                raise DrawingError(
                    f"Creative brief title {brief.title!r} does not match song title "
                    f"{self.song.title!r}."
                )
            if (brief.artist or "").strip().casefold() != (self.song.artist or "").strip().casefold():
                raise DrawingError(
                    f"Creative brief artist {brief.artist!r} does not match song artist "
                    f"{self.song.artist!r}."
                )
        self.brief = brief
        self.visual_subject = visual_subject
        self.source_rationale = source_rationale
        self.confidence = confidence
        self.strategy = strategy
        self.design = design
        self.width = width
        self.height = height
        self.safe_margin = safe_margin
        self._base: NativeCanvas | None = None
        self._poses: list[NativePose] = []

    def new_canvas(self, name: str = "") -> NativeCanvas:
        return NativeCanvas(
            self.palette,
            width=self.width,
            height=self.height,
            safe_margin=self.safe_margin,
            name=name,
        )

    @property
    def poses(self) -> tuple[NativePose, ...]:
        return tuple(self._poses)

    def _apply_drawing(
        self,
        canvas: NativeCanvas,
        drawing: Any,
        edits: Iterable[tuple[int, int, str]] | None,
    ) -> NativeCanvas:
        if edits is not None:
            canvas.replace_pixels(edits)
        if drawing is None:
            return canvas
        if isinstance(drawing, NativeCanvas):
            canvas._copy_from(drawing)
            return canvas
        if callable(drawing):
            result = drawing(canvas)
            if isinstance(result, NativeCanvas) and result is not canvas:
                canvas._copy_from(result)
            return canvas
        if isinstance(drawing, (list, tuple)):
            canvas.replace_pixels(drawing)
            return canvas
        raise DrawingError(
            "drawing must be a callable, NativeCanvas, or iterable of (x, y, key) edits."
        )

    def base(self, drawing: Any = None, *, edits: Iterable[tuple[int, int, str]] | None = None) -> "NativeSprite":
        """Register the anchored base drawing shared by all poses."""
        canvas = self._apply_drawing(self.new_canvas("base"), drawing, edits)
        self._base = canvas
        return self

    def pose(
        self,
        name: str,
        duration_ms: int,
        *,
        draw: Any = None,
        edits: Iterable[tuple[int, int, str]] | None = None,
        from_base: bool = True,
        canvas: NativeCanvas | None = None,
        description: str | None = None,
    ) -> "NativeSprite":
        """Add a named authored pose (cloned from the anchored base by default)."""
        if not isinstance(name, str) or not name.strip():
            raise DrawingError("Pose name must be a non-empty string.")
        if any(pose.name == name for pose in self._poses):
            raise DrawingError(f"Pose name {name!r} is duplicated.")
        if isinstance(duration_ms, bool) or not isinstance(duration_ms, int):
            raise DrawingError(f"Pose {name!r} duration_ms must be an integer.")
        if not MIN_DURATION_MS <= duration_ms <= MAX_DURATION_MS or duration_ms % 10 != 0:
            raise DrawingError(
                f"Pose {name!r} duration {duration_ms} ms must be a multiple of 10 ms "
                f"between {MIN_DURATION_MS} and {MAX_DURATION_MS} ms."
            )
        if len(self._poses) >= MAX_POSES:
            raise DrawingError(f"A sprite can have at most {MAX_POSES} authored poses.")
        if canvas is not None:
            working = self.new_canvas(name)
            working._copy_from(canvas)
        elif from_base:
            if self._base is None:
                raise DrawingError("Register an anchored base() before adding base-derived poses.")
            working = self._base.clone()
            working.name = name
        else:
            working = self.new_canvas(name)
        working = self._apply_drawing(working, draw, edits)
        self._poses.append(NativePose(name=name.strip(), duration_ms=duration_ms, grid=working.rows()))
        return self

    def _resolve_brief(self, brief: CreativeBrief | None) -> CreativeBrief | None:
        resolved = brief if brief is not None else self.brief
        if resolved is None:
            return None
        if len(self._poses) != len(resolved.poses):
            raise DrawingError(
                f"Creative brief lists {len(resolved.poses)} poses but sprite has "
                f"{len(self._poses)}; they must match."
            )
        for pose, spec in zip(self._poses, resolved.poses):
            if pose.name != spec.name or pose.duration_ms != spec.duration_ms:
                raise DrawingError(
                    f"Pose {pose.name!r} ({pose.duration_ms} ms) does not match creative brief "
                    f"{spec.name!r} ({spec.duration_ms} ms); names, order, and timing must match."
                )
        return resolved

    def build_asset(
        self,
        *,
        notes: str | None = None,
        provenance: Iterable[ProvenanceEntry] = (),
        design: DesignMetadata | None = None,
        confidence: str | None = None,
        visual_subject: str | None = None,
        source_rationale: str | None = None,
        brief: CreativeBrief | None = None,
        validate: bool = True,
    ) -> SpriteAsset:
        """Build the canonical schema 1.2 SpriteAsset from the authored poses."""
        resolved_brief = self._resolve_brief(brief)
        poses = list(self._poses)
        if len(poses) < MIN_POSES:
            raise DrawingError(
                f"Native authored animation needs at least {MIN_POSES} poses; got {len(poses)}."
            )
        subject = visual_subject or self.visual_subject or (
            resolved_brief.visual_subject if resolved_brief else None
        )
        if not subject or not subject.strip():
            raise DrawingError("visual_subject is required to build a sprite asset.")
        rationale = source_rationale or self.source_rationale or (
            resolved_brief.why_it_represents_song if resolved_brief else None
        )
        if not rationale or not rationale.strip():
            raise DrawingError("source_rationale is required to build a sprite asset.")
        durations = tuple(pose.duration_ms for pose in poses)
        frames = tuple(AuthoredFrame(name=pose.name, grid=pose.grid) for pose in poses)
        provenance_entries = list(provenance)
        if not provenance_entries and resolved_brief is not None:
            provenance_entries.append(
                ProvenanceEntry(type="interpretation", note=resolved_brief.to_provenance_note())
            )
        if notes is None:
            if resolved_brief is not None:
                pose_summary = ", ".join(
                    f"{pose.name} ({pose.duration_ms} ms)" for pose in poses
                )
                notes = (
                    f"Native 16x16 authored sprite. Action: {resolved_brief.action_movement}. "
                    f"Authored poses: {pose_summary}. Anchored base kept while authored "
                    "expression/part changes animate the loop."
                )
            else:
                notes = "Native 16x16 authored sprite with individually authored poses."
        asset = SpriteAsset(
            schema_version=SCHEMA_VERSION,
            song=self.song,
            authoring_strategy=self.strategy,
            visual_subject=subject,
            source_rationale=rationale,
            confidence=confidence or self.confidence,
            width=self.width,
            height=self.height,
            palette=self.palette.to_dict(),
            grid=frames[0].grid,
            animation=AnimationConfig(
                type="authored",
                frame_count=len(frames),
                frame_duration_ms=min(durations),
                params={},
                frame_durations_ms=durations,
            ),
            frames=frames,
            provenance=tuple(provenance_entries),
            notes=notes,
            design=design if design is not None else self.design,
        )
        if validate:
            result = validate_asset(asset)
            if not result.is_valid:
                raise ValidationError(result.issues)
        return asset

    def write_sprite(self, path: Any, **kwargs: Any) -> SpriteAsset:
        """Build the asset and write its canonical sprite JSON to ``path``."""
        from pathlib import Path

        asset = self.build_asset(**kwargs)
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(asset.to_json(), encoding="utf-8")
        return asset


__all__ = [
    "Color",
    "MOUTH_PATTERNS",
    "NATIVE_SAFE_MARGIN",
    "NATIVE_SIZE",
    "NativeCanvas",
    "NativePose",
    "NativeSprite",
    "Palette",
    "cheek",
    "eye",
    "eyes",
    "mouth",
    "rgb",
    "sparkle",
]
