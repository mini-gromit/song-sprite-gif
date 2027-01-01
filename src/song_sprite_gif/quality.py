"""Advisory visual quality metrics, separate from technical validation.

These heuristics catch obviously weak compositions (tiny occupancy, too few
colors, edge crowding, static frames, noisy single-pixel specks). They never
replace inspecting the generated preview.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .models import TRANSPARENT, SpriteAsset

TARGET_MIN_COLORS = 5
TARGET_MAX_COLORS = 12
TARGET_MIN_OCCUPANCY = 0.20
TARGET_MAX_OCCUPANCY = 0.80
MAX_ISOLATED_PIXELS = 6


@dataclass
class QualityReport:
    opaque_colors: int
    palette_entries: int
    opaque_pixels: int
    total_pixels: int
    occupancy: float
    bounding_box: tuple[int, int, int, int] | None
    margins: dict[str, int] | None
    findings: list[str] = field(default_factory=list)
    isolated_pixels: int = 0
    frame_change_ratios: list[float] = field(default_factory=list)
    static_adjacent_frames: int = 0
    loop_seam_change: float = 0.0
    loop_seam_static: bool = False

    @property
    def ok(self) -> bool:
        return not self.findings

    def to_dict(self) -> dict[str, Any]:
        return {
            "opaque_colors": self.opaque_colors,
            "palette_entries": self.palette_entries,
            "opaque_pixels": self.opaque_pixels,
            "total_pixels": self.total_pixels,
            "occupancy": round(self.occupancy, 4),
            "bounding_box": list(self.bounding_box) if self.bounding_box else None,
            "margins": self.margins,
            "findings": list(self.findings),
            "isolated_pixels": self.isolated_pixels,
            "frame_change_ratios": [round(value, 4) for value in self.frame_change_ratios],
            "static_adjacent_frames": self.static_adjacent_frames,
            "loop_seam_change": round(self.loop_seam_change, 4),
            "loop_seam_static": self.loop_seam_static,
        }

    def format_text(self) -> str:
        lines = [
            f"Quality metrics: {self.opaque_colors} opaque colors, "
            f"{self.occupancy * 100:.1f}% occupancy ({self.opaque_pixels}/{self.total_pixels} px)"
        ]
        if self.margins:
            lines.append(
                "Margins (left, top, right, bottom): "
                + ", ".join(f"{self.margins[side]}px" for side in ("left", "top", "right", "bottom"))
            )
        if self.frame_change_ratios:
            lines.append(
                f"Animation changes (frame to frame, then loop seam): "
                + ", ".join(f"{value * 100:.0f}%" for value in self.frame_change_ratios)
                + f" seam {self.loop_seam_change * 100:.0f}%"
            )
        if self.findings:
            lines.append("Advisory findings:")
            lines.extend(f"  - {finding}" for finding in self.findings)
        else:
            lines.append("Advisory findings: none (visual inspection is still required)")
        return "\n".join(lines)


def _grid_change_ratio(a: tuple[str, ...], b: tuple[str, ...]) -> float:
    total = 0
    changed = 0
    for row_a, row_b in zip(a, b):
        total += len(row_a)
        for ch_a, ch_b in zip(row_a, row_b):
            if ch_a != ch_b:
                changed += 1
    return changed / total if total else 0.0


def _isolated_pixel_count(grid: tuple[str, ...]) -> int:
    height = len(grid)
    width = len(grid[0]) if height else 0
    isolated = 0
    for y in range(height):
        for x in range(width):
            if grid[y][x] == TRANSPARENT:
                continue
            neighbors = 0
            for nx, ny in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)):
                if 0 <= nx < width and 0 <= ny < height and grid[ny][nx] != TRANSPARENT:
                    neighbors += 1
            if neighbors == 0:
                isolated += 1
    return isolated


def assess_quality(asset: SpriteAsset) -> QualityReport:
    """Compute advisory metrics for an asset without judging artistic merit."""
    grids = [asset.grid]
    if asset.animation.type == "authored":
        grids.extend(frame.grid for frame in asset.frames)

    used_keys: set[str] = set()
    for grid in grids:
        for row in grid:
            for ch in row:
                if ch != TRANSPARENT and ch in asset.palette:
                    used_keys.add(ch)
    used_colors = {asset.palette[key] for key in used_keys}

    opaque_coords: list[tuple[int, int]] = []
    for y, row in enumerate(asset.grid):
        for x, ch in enumerate(row):
            if ch != TRANSPARENT:
                opaque_coords.append((x, y))

    total_pixels = asset.width * asset.height
    opaque_pixels = len(opaque_coords)
    occupancy = opaque_pixels / total_pixels if total_pixels else 0.0

    bounding_box: tuple[int, int, int, int] | None = None
    margins: dict[str, int] | None = None
    if opaque_coords:
        xs = [x for x, _ in opaque_coords]
        ys = [y for _, y in opaque_coords]
        min_x, max_x, min_y, max_y = min(xs), max(xs), min(ys), max(ys)
        bounding_box = (min_x, min_y, max_x, max_y)
        margins = {
            "left": min_x,
            "top": min_y,
            "right": asset.width - 1 - max_x,
            "bottom": asset.height - 1 - max_y,
        }

    isolated = _isolated_pixel_count(asset.grid)

    # Frame-to-frame motion and loop seam diagnostics.
    rendered_grids: list[tuple[str, ...]] = []
    try:
        from .animation import generate_frames

        rendered_grids = [frame.grid for frame in generate_frames(asset)]
    except Exception:
        rendered_grids = [asset.grid]
    frame_changes: list[float] = []
    seam_change = 0.0
    static_adjacent = 0
    seam_static = False
    if len(rendered_grids) > 1:
        for index in range(len(rendered_grids) - 1):
            ratio = _grid_change_ratio(rendered_grids[index], rendered_grids[index + 1])
            frame_changes.append(ratio)
            if ratio == 0:
                static_adjacent += 1
        seam_change = _grid_change_ratio(rendered_grids[-1], rendered_grids[0])
        seam_static = seam_change == 0
        frame_changes.append(seam_change)

    findings: list[str] = []
    if len(used_colors) < TARGET_MIN_COLORS:
        findings.append(
            f"Only {len(used_colors)} opaque color(s) are used; the target is about "
            f"{TARGET_MIN_COLORS}-{TARGET_MAX_COLORS} for readable shading."
        )
    if len(used_colors) > TARGET_MAX_COLORS:
        findings.append(
            f"{len(used_colors)} opaque colors are used; the target is about "
            f"{TARGET_MIN_COLORS}-{TARGET_MAX_COLORS}."
        )
    if occupancy < TARGET_MIN_OCCUPANCY:
        findings.append(
            f"Sparse composition: artwork fills {occupancy * 100:.1f}% of the canvas "
            f"(target roughly {TARGET_MIN_OCCUPANCY * 100:.0f}-{TARGET_MAX_OCCUPANCY * 100:.0f}%)."
        )
    if occupancy > TARGET_MAX_OCCUPANCY:
        findings.append(
            f"Dense composition: artwork fills {occupancy * 100:.1f}% of the canvas "
            f"(target roughly {TARGET_MIN_OCCUPANCY * 100:.0f}-{TARGET_MAX_OCCUPANCY * 100:.0f}%)."
        )
    if margins and min(margins.values()) < 1:
        findings.append("Artwork touches the canvas edge; it needs animation-safe margin.")
    if len(set(asset.palette.values())) < len(asset.palette):
        findings.append("Palette repeats the same RGBA value under more than one key.")
    if isolated > MAX_ISOLATED_PIXELS:
        findings.append(
            f"{isolated} isolated single-pixel specks; prefer connected pixel clusters."
        )
    if asset.animation.type == "authored":
        if static_adjacent:
            findings.append(
                f"{static_adjacent} adjacent authored frame pair(s) are identical; every "
                "frame should change visibly."
            )
        if seam_static:
            findings.append(
                "The loop seam repeats the first frame; adjust the closing pose so the loop "
                "wraps cleanly."
            )

    return QualityReport(
        opaque_colors=len(used_colors),
        palette_entries=len(asset.palette),
        opaque_pixels=opaque_pixels,
        total_pixels=total_pixels,
        occupancy=occupancy,
        bounding_box=bounding_box,
        margins=margins,
        findings=findings,
        isolated_pixels=isolated,
        frame_change_ratios=frame_changes,
        static_adjacent_frames=static_adjacent,
        loop_seam_change=seam_change,
        loop_seam_static=seam_static,
    )
