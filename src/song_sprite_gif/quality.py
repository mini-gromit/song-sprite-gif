"""Advisory visual quality metrics, separate from technical validation.

These heuristics catch obviously weak compositions (tiny occupancy, too few
colors, edge crowding, static frames, noisy single-pixel specks, fragmented
silhouettes, inconsistent animation frames). They never replace inspecting the
generated preview and explicit human approval.

M12 adds stronger composition/readability checks because M11 showed that
occupancy, colour count and technical validity alone could not distinguish a
recognizable icon from a noisy grid filling the same canvas area.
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

# M12 composition/readability gate thresholds (advisory but meaningful).
FRAGMENTED_COMPONENT_MIN = 3
FRAGMENTED_LARGEST_FRACTION = 0.50
FRAGMENTED_CLUSTER_MIN = 20
FRAGMENTED_MEAN_CLUSTER_MAX = 4.0
NOISY_CLUSTER_MIN = 36
NOISY_MEAN_CLUSTER_MAX = 3.3
NOISY_MIN_OPAQUE_PIXELS = 40
LOW_CONTRAST_LUMINANCE_RANGE = 28.0
MIN_FRAME_MASK_IOU = 0.15
MIN_FRAME_PALETTE_OVERLAP = 0.25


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
    # M12 stronger readability/composition metrics.
    opaque_component_count: int = 0
    largest_component_fraction: float = 1.0
    color_cluster_count: int = 0
    mean_color_cluster_size: float = 0.0
    color_transition_ratio: float = 0.0
    luminance_range: float = 0.0
    frame_mask_iou_min: float | None = None
    frame_palette_overlap_min: float | None = None
    silhouette_readable: bool = True
    # M14 additional authored-frame / validation diagnostics (advisory).
    native_canvas: bool = False
    distinct_frame_count: int = 1
    cycle_duration_ms: int = 0
    frame_isolated_pixels_max: int = 0
    frame_margin_min: int = 0
    frame_palette_consistent: bool = True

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
            "opaque_component_count": self.opaque_component_count,
            "largest_component_fraction": round(self.largest_component_fraction, 4),
            "color_cluster_count": self.color_cluster_count,
            "mean_color_cluster_size": round(self.mean_color_cluster_size, 3),
            "color_transition_ratio": round(self.color_transition_ratio, 4),
            "luminance_range": round(self.luminance_range, 2),
            "frame_mask_iou_min": None if self.frame_mask_iou_min is None else round(self.frame_mask_iou_min, 4),
            "frame_palette_overlap_min": None if self.frame_palette_overlap_min is None else round(self.frame_palette_overlap_min, 4),
            "silhouette_readable": self.silhouette_readable,
            "native_canvas": self.native_canvas,
            "distinct_frame_count": self.distinct_frame_count,
            "cycle_duration_ms": self.cycle_duration_ms,
            "frame_isolated_pixels_max": self.frame_isolated_pixels_max,
            "frame_margin_min": self.frame_margin_min,
            "frame_palette_consistent": self.frame_palette_consistent,
            "human_visual_review_required": True,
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
        lines.append(
            f"Silhouette: {self.opaque_component_count} opaque component(s), largest "
            f"{self.largest_component_fraction * 100:.0f}%; colour clusters {self.color_cluster_count} "
            f"(mean {self.mean_color_cluster_size:.1f} px); noise ratio "
            f"{self.color_transition_ratio * 100:.0f}%"
        )
        if self.frame_change_ratios:
            lines.append(
                f"Animation changes (frame to frame, then loop seam): "
                + ", ".join(f"{value * 100:.0f}%" for value in self.frame_change_ratios)
                + f" seam {self.loop_seam_change * 100:.0f}%"
            )
        if self.frame_mask_iou_min is not None:
            lines.append(f"Minimum adjacent frame silhouette overlap: {self.frame_mask_iou_min * 100:.0f}%")
        lines.append(
            f"Frames: {self.distinct_frame_count} distinct pose(s), cycle {self.cycle_duration_ms} ms, "
            f"min margin {self.frame_margin_min}px, max isolated pixels per frame "
            f"{self.frame_isolated_pixels_max}, palette consistent across frames: "
            f"{'yes' if self.frame_palette_consistent else 'no'}"
        )
        if self.findings:
            lines.append("Advisory findings:")
            lines.extend(f"  - {finding}" for finding in self.findings)
        else:
            lines.append("Advisory findings: none (visual inspection is still required and human approval is mandatory)")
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


def _opaque_component_sizes(grid: tuple[str, ...]) -> list[int]:
    height = len(grid)
    width = len(grid[0]) if height else 0
    seen = [[False] * width for _ in range(height)]
    sizes: list[int] = []
    for y in range(height):
        for x in range(width):
            if grid[y][x] == TRANSPARENT or seen[y][x]:
                continue
            stack = [(x, y)]
            seen[y][x] = True
            area = 0
            while stack:
                cx, cy = stack.pop()
                area += 1
                for ny in range(max(0, cy - 1), min(height, cy + 2)):
                    for nx in range(max(0, cx - 1), min(width, cx + 2)):
                        if grid[ny][nx] != TRANSPARENT and not seen[ny][nx]:
                            seen[ny][nx] = True
                            stack.append((nx, ny))
            sizes.append(area)
    sizes.sort(reverse=True)
    return sizes


def _color_cluster_sizes(grid: tuple[str, ...]) -> list[int]:
    """Connected same-colour clusters (8-connected)."""
    height = len(grid)
    width = len(grid[0]) if height else 0
    seen = [[False] * width for _ in range(height)]
    sizes: list[int] = []
    for y in range(height):
        for x in range(width):
            colour = grid[y][x]
            if colour == TRANSPARENT or seen[y][x]:
                continue
            stack = [(x, y)]
            seen[y][x] = True
            area = 0
            while stack:
                cx, cy = stack.pop()
                area += 1
                for ny in range(max(0, cy - 1), min(height, cy + 2)):
                    for nx in range(max(0, cx - 1), min(width, cx + 2)):
                        if grid[ny][nx] == colour and not seen[ny][nx]:
                            seen[ny][nx] = True
                            stack.append((nx, ny))
            sizes.append(area)
    return sizes


def _color_transition_ratio(grid: tuple[str, ...]) -> float:
    height = len(grid)
    width = len(grid[0]) if height else 0
    same = different = 0
    for y in range(height):
        for x in range(width):
            colour = grid[y][x]
            if colour == TRANSPARENT:
                continue
            for nx, ny in ((x + 1, y), (x, y + 1)):
                if nx < width and ny < height and grid[ny][nx] != TRANSPARENT:
                    if grid[ny][nx] == colour:
                        same += 1
                    else:
                        different += 1
    total = same + different
    return different / total if total else 0.0


def _mask_iou(a: tuple[str, ...], b: tuple[str, ...]) -> float:
    height = len(a)
    width = len(a[0]) if height else 0
    intersection = union = 0
    for y in range(height):
        for x in range(width):
            opaque_a = a[y][x] != TRANSPARENT
            opaque_b = y < len(b) and x < len(b[y]) and b[y][x] != TRANSPARENT
            if opaque_a or opaque_b:
                union += 1
            if opaque_a and opaque_b:
                intersection += 1
    return intersection / union if union else 0.0


def _frame_palette_overlap(a: tuple[str, ...], b: tuple[str, ...]) -> float:
    keys_a = {ch for row in a for ch in row if ch != TRANSPARENT}
    keys_b = {ch for row in b for ch in row if ch != TRANSPARENT}
    if not keys_a and not keys_b:
        return 1.0
    union = keys_a | keys_b
    return len(keys_a & keys_b) / len(union) if union else 1.0


def _luminance(rgba: tuple[int, int, int, int]) -> float:
    return 0.2126 * rgba[0] + 0.7152 * rgba[1] + 0.0722 * rgba[2]


def _grid_margin_min(grid: tuple[str, ...]) -> int:
    height = len(grid)
    width = len(grid[0]) if height else 0
    coords = [
        (x, y)
        for y, row in enumerate(grid)
        for x, ch in enumerate(row)
        if ch != TRANSPARENT
    ]
    if not coords or width == 0 or height == 0:
        return 0
    xs = [x for x, _ in coords]
    ys = [y for _, y in coords]
    return min(min(xs), min(ys), width - 1 - max(xs), height - 1 - max(ys))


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
    component_sizes = _opaque_component_sizes(asset.grid)
    opaque_component_count = len(component_sizes)
    largest_component_fraction = (
        component_sizes[0] / opaque_pixels if component_sizes and opaque_pixels else 1.0
    )
    cluster_sizes = _color_cluster_sizes(asset.grid)
    color_cluster_count = len(cluster_sizes)
    mean_color_cluster_size = (
        sum(cluster_sizes) / color_cluster_count if color_cluster_count else 0.0
    )
    transition_ratio = _color_transition_ratio(asset.grid)
    lumas = sorted(_luminance(colour) for colour in used_colors)
    luminance_range = lumas[-1] - lumas[0] if len(lumas) >= 2 else 0.0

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
    frame_iou_min: float | None = None
    frame_palette_overlap_min: float | None = None
    if len(rendered_grids) > 1:
        ious: list[float] = []
        overlaps: list[float] = []
        for index in range(len(rendered_grids)):
            next_index = (index + 1) % len(rendered_grids)
            ratio = _grid_change_ratio(rendered_grids[index], rendered_grids[next_index])
            ious.append(_mask_iou(rendered_grids[index], rendered_grids[next_index]))
            overlaps.append(
                _frame_palette_overlap(rendered_grids[index], rendered_grids[next_index])
            )
            if index < len(rendered_grids) - 1:
                frame_changes.append(ratio)
                if ratio == 0:
                    static_adjacent += 1
        seam_change = _grid_change_ratio(rendered_grids[-1], rendered_grids[0])
        seam_static = seam_change == 0
        frame_changes.append(seam_change)
        frame_iou_min = min(ious)
        frame_palette_overlap_min = min(overlaps)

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
    if (
        opaque_pixels >= NOISY_MIN_OPAQUE_PIXELS
        and opaque_component_count >= FRAGMENTED_COMPONENT_MIN
        and largest_component_fraction < FRAGMENTED_LARGEST_FRACTION
        and color_cluster_count >= FRAGMENTED_CLUSTER_MIN
        and mean_color_cluster_size <= FRAGMENTED_MEAN_CLUSTER_MAX
    ):
        findings.append(
            f"Fragmented silhouette: the largest connected shape covers only "
            f"{largest_component_fraction * 100:.0f}% of {opaque_pixels} opaque pixels "
            f"across {opaque_component_count} components; the subject will not read as one icon."
        )
    if (
        opaque_pixels >= NOISY_MIN_OPAQUE_PIXELS
        and color_cluster_count >= NOISY_CLUSTER_MIN
        and mean_color_cluster_size <= NOISY_MEAN_CLUSTER_MAX
    ):
        findings.append(
            f"Noisy pixel pattern: {color_cluster_count} same-colour clusters averaging "
            f"{mean_color_cluster_size:.1f} px look like downsampled noise rather than "
            "deliberate pixel-art shapes."
        )
    if len(used_colors) >= 2 and luminance_range < LOW_CONTRAST_LUMINANCE_RANGE:
        findings.append(
            f"Low contrast: palette luminance range is only {luminance_range:.0f}; "
            "the subject needs a clearer light/dark separation."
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
        if frame_iou_min is not None and frame_iou_min < MIN_FRAME_MASK_IOU:
            findings.append(
                f"Frames are not visually consistent: adjacent frame silhouettes overlap only "
                f"{frame_iou_min * 100:.0f}% (minimum {MIN_FRAME_MASK_IOU * 100:.0f}%); animation "
                "should preserve the subject identity."
            )
        if frame_palette_overlap_min is not None and frame_palette_overlap_min < MIN_FRAME_PALETTE_OVERLAP:
            findings.append(
                f"Palette is not consistent across frames: adjacent frames share only "
                f"{frame_palette_overlap_min * 100:.0f}% of their colours."
            )

    noisy_pattern = (
        opaque_pixels >= NOISY_MIN_OPAQUE_PIXELS
        and color_cluster_count >= NOISY_CLUSTER_MIN
        and mean_color_cluster_size <= NOISY_MEAN_CLUSTER_MAX
    )
    fragmented_silhouette = (
        opaque_pixels >= NOISY_MIN_OPAQUE_PIXELS
        and opaque_component_count >= FRAGMENTED_COMPONENT_MIN
        and largest_component_fraction < FRAGMENTED_LARGEST_FRACTION
        and color_cluster_count >= FRAGMENTED_CLUSTER_MIN
        and mean_color_cluster_size <= FRAGMENTED_MEAN_CLUSTER_MAX
    )
    silhouette_readable = opaque_pixels >= 20 and not noisy_pattern and not fragmented_silhouette

    frame_isolated_pixels_max = max(
        (_isolated_pixel_count(grid) for grid in rendered_grids), default=0
    )
    frame_margin_min = min((_grid_margin_min(grid) for grid in rendered_grids), default=0)
    palette_keys = set(asset.palette)
    frame_palette_consistent = all(
        ch == TRANSPARENT or ch in palette_keys
        for grid in rendered_grids
        for row in grid
        for ch in row
    )
    durations = asset.animation.effective_durations()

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
        opaque_component_count=opaque_component_count,
        largest_component_fraction=largest_component_fraction,
        color_cluster_count=color_cluster_count,
        mean_color_cluster_size=mean_color_cluster_size,
        color_transition_ratio=transition_ratio,
        luminance_range=luminance_range,
        frame_mask_iou_min=frame_iou_min,
        frame_palette_overlap_min=frame_palette_overlap_min,
        silhouette_readable=silhouette_readable,
        native_canvas=asset.width == 16 and asset.height == 16,
        distinct_frame_count=len(set(rendered_grids)),
        cycle_duration_ms=sum(durations),
        frame_isolated_pixels_max=frame_isolated_pixels_max,
        frame_margin_min=frame_margin_min,
        frame_palette_consistent=frame_palette_consistent,
    )
