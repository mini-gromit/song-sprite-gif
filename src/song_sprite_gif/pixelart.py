"""Deterministic artwork composition analysis and artwork-to-pixel-art conversion.

This module is the M12 processing stage that sits between an image-generation
provider and the sprite contract:

1. Analyse the source artwork composition (background separation, connected
   foreground components, multi-panel/contact-sheet detection).
2. Isolate the main subject (largest connected component plus nearby accent
   components; never blindly crop to the centre).
3. Convert the isolated subject into a clean native pixel grid using
   palette-mode (dominant colour) downsampling instead of smoothing averages,
   with deterministic palette reduction, specks cleanup and transparent
   background.

It uses Pillow only, performs no network calls, and is deterministic: the same
input image and options always produce the same grid, palette and metadata.
"""

from __future__ import annotations

import math
from collections import deque
from dataclasses import dataclass
from typing import Any, Iterable, Mapping, Sequence

from PIL import Image, ImageOps

from .models import DEFAULT_CANVAS_SIZE, DEFAULT_MAX_OPAQUE_COLORS, TRANSPARENT
from .native_grid import SOURCE_KIND_NATIVE_GRID, detect_native_grid

# Bounded working resolution for analysis and conversion.
MAX_ANALYSIS_SIDE = 256
ALPHA_BACKGROUND_THRESHOLD = 32
BACKGROUND_TOLERANCE_SQ = 58 * 58
MIN_BACKGROUND_TOLERANCE = 42
MAX_BACKGROUND_TOLERANCE = 84
PALETTE_KEYS = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789"

# Composition gate thresholds.
MULTIPANEL_SIGNIFICANT_COMPONENTS = 4
MULTIPANEL_LARGEST_COMPONENT_FRACTION = 0.50
BUSY_BORDER_FRACTION = 0.55
LOW_SEPARATION_BORDER_FRACTION = 0.28
CORNER_PATCH_FRACTION = 0.12

# Conversion defaults.
DEFAULT_CONTENT_BOX = 12  # 2px margin, leaves room for 1px song-aware motion
STATIC_CONTENT_BOX = 14  # 1px enforced transparent border
DEFAULT_COVERAGE_THRESHOLD = 0.42
PALETTE_MERGE_DISTANCE_SQ = 18 * 18


class ArtworkCompositionError(ValueError):
    """Raised when the source artwork is not a usable single-subject composition."""

    def __init__(self, message: str, *, analysis: Mapping[str, Any] | None = None) -> None:
        super().__init__(message)
        self.analysis = dict(analysis or {})


@dataclass(frozen=True)
class PixelArtResult:
    """Deterministic pixel-art conversion result."""

    grid: tuple[str, ...]
    palette: dict[str, tuple[int, int, int, int]]
    analysis: dict[str, Any]
    metadata: dict[str, Any]


def _prepare_rgba(image: Image.Image) -> Image.Image:
    if getattr(image, "is_animated", False):
        image.seek(0)
    return ImageOps.exif_transpose(image).convert("RGBA")


def _analysis_copy(rgba: Image.Image) -> Image.Image:
    width, height = rgba.size
    longest = max(width, height)
    if longest <= MAX_ANALYSIS_SIDE:
        return rgba.copy()
    scale = MAX_ANALYSIS_SIDE / float(longest)
    new_size = (max(1, int(round(width * scale))), max(1, int(round(height * scale))))
    return rgba.resize(new_size, Image.Resampling.BOX)


def _has_meaningful_alpha(image: Image.Image) -> bool:
    width, height = image.size
    pixels = image.load()
    total = width * height
    if total <= 0:
        return False
    step = max(1, int(math.sqrt(total / 4000)))
    transparent = sampled = 0
    for y in range(0, height, step):
        for x in range(0, width, step):
            sampled += 1
            if pixels[x, y][3] < ALPHA_BACKGROUND_THRESHOLD:
                transparent += 1
    return sampled > 0 and transparent / sampled > 0.02


def _distance_sq(a: Iterable[int], b: Iterable[int]) -> int:
    return sum((int(x) - int(y)) ** 2 for x, y in zip(a, b))


def _border_samples(image: Image.Image) -> list[tuple[int, int, int]]:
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
    return samples


def _border_background_color(image: Image.Image) -> tuple[int, int, int]:
    samples = _border_samples(image)
    if not samples:
        return (255, 255, 255)
    channels = [sorted(sample[i] for sample in samples) for i in range(3)]
    return tuple(channels[i][len(channels[i]) // 2] for i in range(3))  # type: ignore[return-value]


def _border_tolerance(samples: Sequence[tuple[int, int, int]], background: tuple[int, int, int]) -> int:
    if not samples:
        return 58
    deviations = sorted(
        math.sqrt(_distance_sq(sample, background)) for sample in samples
    )
    median = deviations[len(deviations) // 2]
    return int(min(MAX_BACKGROUND_TOLERANCE, max(MIN_BACKGROUND_TOLERANCE, 48 + median * 1.5)))


def _foreground_mask(image: Image.Image) -> tuple[list[list[bool]], dict[str, Any]]:
    """Return (mask, source facts) separating the subject from its background.

    Opaque alpha pixels are used when the image has real transparency. Otherwise
    the background is the set of pixels close to the border colour that are
    connected to the image border, so matching colours inside the subject (for
    example white eyes) are preserved.
    """
    width, height = image.size
    pixels = image.load()
    mask = [[False] * width for _ in range(height)]
    info: dict[str, Any] = {
        "background_method": "alpha",
        "background_color": None,
        "background_tolerance": None,
        "background_uniformity": None,
    }
    if _has_meaningful_alpha(image):
        for y in range(height):
            row = mask[y]
            for x in range(width):
                row[x] = pixels[x, y][3] >= ALPHA_BACKGROUND_THRESHOLD
        return mask, info

    samples = _border_samples(image)
    background = _border_background_color(image)
    tolerance = _border_tolerance(samples, background)
    tolerance_sq = tolerance * tolerance
    border_match = (
        sum(1 for sample in samples if _distance_sq(sample, background) <= tolerance_sq)
        / len(samples)
        if samples
        else 1.0
    )
    info.update(
        {
            "background_method": "border_flood_fill",
            "background_color": list(background),
            "background_tolerance": tolerance,
            "background_uniformity": round(border_match, 4),
        }
    )
    close_to_bg = [[False] * width for _ in range(height)]
    for y in range(height):
        row = close_to_bg[y]
        for x in range(width):
            r, g, b, a = pixels[x, y]
            row[x] = a < ALPHA_BACKGROUND_THRESHOLD or _distance_sq((r, g, b), background) <= tolerance_sq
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
            if (
                0 <= nx < width
                and 0 <= ny < height
                and close_to_bg[ny][nx]
                and not background_mask[ny][nx]
            ):
                background_mask[ny][nx] = True
                queue.append((nx, ny))
    for y in range(height):
        for x in range(width):
            mask[y][x] = not background_mask[y][x] and pixels[x, y][3] >= ALPHA_BACKGROUND_THRESHOLD
    return mask, info


def _components(mask: Sequence[Sequence[bool]]) -> list[dict[str, Any]]:
    """8-connected foreground components ordered largest first, then position."""
    height = len(mask)
    width = len(mask[0]) if height else 0
    seen = [[False] * width for _ in range(height)]
    components: list[dict[str, Any]] = []
    for y in range(height):
        for x in range(width):
            if not mask[y][x] or seen[y][x]:
                continue
            queue: deque[tuple[int, int]] = deque([(x, y)])
            seen[y][x] = True
            area = 0
            min_x = max_x = x
            min_y = max_y = y
            while queue:
                cx, cy = queue.popleft()
                area += 1
                if cx < min_x:
                    min_x = cx
                if cx > max_x:
                    max_x = cx
                if cy < min_y:
                    min_y = cy
                if cy > max_y:
                    max_y = cy
                for ny in range(max(0, cy - 1), min(height, cy + 2)):
                    row = mask[ny]
                    seen_row = seen[ny]
                    for nx in range(max(0, cx - 1), min(width, cx + 2)):
                        if row[nx] and not seen_row[nx]:
                            seen_row[nx] = True
                            queue.append((nx, ny))
            components.append(
                {
                    "area": area,
                    "bbox": (min_x, min_y, max_x, max_y),
                    "touches_border": min_x == 0 or min_y == 0 or max_x == width - 1 or max_y == height - 1,
                }
            )
    components.sort(key=lambda item: (-item["area"], item["bbox"]))
    return components


def _bbox_gap(a: tuple[int, int, int, int], b: tuple[int, int, int, int]) -> int:
    dx = max(0, max(a[0], b[0]) - min(a[2], b[2]))
    dy = max(0, max(a[1], b[1]) - min(a[3], b[3]))
    return max(dx, dy)


def _component_label_map(mask: Sequence[Sequence[bool]], selected: Iterable[dict[str, Any]]) -> list[list[bool]]:
    """Return a mask containing only selected connected components.

    The component bboxes are re-walked against the original mask so we keep
    exact pixel membership without storing per-component pixel lists.
    """
    height = len(mask)
    width = len(mask[0]) if height else 0
    selected_boxes = {tuple(component["bbox"]) for component in selected}
    if not selected_boxes:
        return [[False] * width for _ in range(height)]
    seen = [[False] * width for _ in range(height)]
    output = [[False] * width for _ in range(height)]
    for y in range(height):
        for x in range(width):
            if not mask[y][x] or seen[y][x]:
                continue
            queue: deque[tuple[int, int]] = deque([(x, y)])
            seen[y][x] = True
            pixels: list[tuple[int, int]] = []
            min_x = max_x = x
            min_y = max_y = y
            while queue:
                cx, cy = queue.popleft()
                pixels.append((cx, cy))
                if cx < min_x:
                    min_x = cx
                if cx > max_x:
                    max_x = cx
                if cy < min_y:
                    min_y = cy
                if cy > max_y:
                    max_y = cy
                for ny in range(max(0, cy - 1), min(height, cy + 2)):
                    row = mask[ny]
                    seen_row = seen[ny]
                    for nx in range(max(0, cx - 1), min(width, cx + 2)):
                        if row[nx] and not seen_row[nx]:
                            seen_row[nx] = True
                            queue.append((nx, ny))
            if (min_x, min_y, max_x, max_y) in selected_boxes:
                for px, py in pixels:
                    output[py][px] = True
    return output


def _mask_bbox(mask: Sequence[Sequence[bool]]) -> tuple[int, int, int, int] | None:
    height = len(mask)
    width = len(mask[0]) if height else 0
    min_x, min_y, max_x, max_y = width, height, -1, -1
    for y in range(height):
        for x in range(width):
            if mask[y][x]:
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


def analyze_artwork(image: Image.Image) -> dict[str, Any]:
    """Analyse source artwork composition and return a deterministic report.

    The report includes a composition gate (`layout`, `ok`, `findings`) that
    detects multi-panel / contact-sheet / collage output which previously passed
    simple 16x16 occupancy checks.
    """
    rgba = _prepare_rgba(image)
    analysis = _analysis_copy(rgba)
    width, height = analysis.size
    mask, background = _foreground_mask(analysis)
    components = _components(mask)
    foreground_pixels = sum(component["area"] for component in components)
    total_pixels = max(1, width * height)
    findings: list[str] = []
    codes: list[str] = []

    def _flag(code: str, message: str) -> None:
        codes.append(code)
        findings.append(message)

    if not components or foreground_pixels == 0:
        _flag("no_subject", "No subject was found after removing the background.")
        layout = "empty"
        largest_fraction = 0.0
        significant = 0
        border_fraction = 0.0
        corner_fraction = 0.0
        subject_bbox = None
        occupancy = 0.0
        bbox_fill = 0.0
    else:
        largest = components[0]
        largest_fraction = largest["area"] / foreground_pixels
        significant = sum(
            1
            for component in components
            if component["area"] >= max(12, int(largest["area"] * 0.06))
        )
        border_foreground = 0
        border_total = 0
        for x in range(width):
            for y in (0, height - 1):
                border_total += 1
                if mask[y][x]:
                    border_foreground += 1
        for y in range(height):
            for x in (0, width - 1):
                border_total += 1
                if mask[y][x]:
                    border_foreground += 1
        border_fraction = border_foreground / max(1, border_total)

        patch_w = max(1, int(round(width * CORNER_PATCH_FRACTION)))
        patch_h = max(1, int(round(height * CORNER_PATCH_FRACTION)))
        corner_total = corner_foreground = 0
        corners = (
            (0, 0, patch_w, patch_h),
            (width - patch_w, 0, width, patch_h),
            (0, height - patch_h, patch_w, height),
            (width - patch_w, height - patch_h, width, height),
        )
        for x0, y0, x1, y1 in corners:
            for y in range(y0, y1):
                for x in range(x0, x1):
                    corner_total += 1
                    if mask[y][x]:
                        corner_foreground += 1
        corner_fraction = corner_foreground / max(1, corner_total)

        subject_bbox = largest["bbox"]
        occupancy = foreground_pixels / total_pixels
        bbox_w = subject_bbox[2] - subject_bbox[0] + 1
        bbox_h = subject_bbox[3] - subject_bbox[1] + 1
        bbox_fill = largest["area"] / max(1, bbox_w * bbox_h)

        # Multi-panel / contact-sheet gate. These are the exact failure modes
        # seen in M11: many equal-sized components, framed/busy borders, and
        # corner panels instead of a plain background around one subject.
        if significant >= MULTIPANEL_SIGNIFICANT_COMPONENTS and largest_fraction < MULTIPANEL_LARGEST_COMPONENT_FRACTION:
            _flag(
                "multi_panel_or_collage",
                f"Source artwork looks like a multi-panel sheet or collage: {significant} significant "
                f"components, largest covers {largest_fraction * 100:.0f}% of the foreground.",
            )
        if border_fraction > BUSY_BORDER_FRACTION:
            _flag(
                "busy_border",
                f"Source artwork fills the frame edge ({border_fraction * 100:.0f}% of border pixels are "
                "foreground); expected one subject on a simple background.",
            )
        elif border_fraction > LOW_SEPARATION_BORDER_FRACTION:
            _flag(
                "low_subject_separation",
                f"Subject is not separated from the background edge ({border_fraction * 100:.0f}% of "
                "border pixels are foreground).",
            )
        if corner_fraction > 0.40 or (corner_fraction > 0.30 and border_fraction > 0.15):
            _flag(
                "busy_corners",
                "All four image corners contain artwork content; expected a plain background around one subject.",
            )
        if occupancy < 0.04:
            _flag(
                "subject_too_small",
                f"Main subject covers only {occupancy * 100:.1f}% of the source image.",
            )
        if occupancy > 0.97 and background["background_method"] == "border_flood_fill":
            _flag(
                "no_distinct_background",
                "No distinct background was found; subject separation is ambiguous.",
            )

    multi_panel = any(
        code in ("multi_panel_or_collage", "busy_border", "busy_corners", "low_subject_separation")
        for code in codes
    )
    if not components or foreground_pixels == 0:
        layout = "empty"
    elif multi_panel:
        layout = "multi_panel"
    elif "no_distinct_background" in codes:
        layout = "ambiguous"
    else:
        layout = "single_subject"
    blocking = any(
        code in ("multi_panel_or_collage", "busy_border", "busy_corners", "no_subject")
        for code in codes
    )
    return {
        "width": rgba.size[0],
        "height": rgba.size[1],
        "analysis_width": width,
        "analysis_height": height,
        "layout": layout,
        "ok": not blocking,
        "blocking": blocking,
        "multi_panel": multi_panel,
        "findings": findings,
        "finding_codes": codes,
        "component_count": len(components),
        "significant_components": significant if components else 0,
        "largest_component_fraction": round(largest_fraction, 4),
        "foreground_occupancy": round(foreground_pixels / total_pixels, 4),
        "subject_occupancy": round(foreground_pixels / total_pixels, 4),
        "border_foreground_fraction": round(border_fraction, 4),
        "corner_foreground_fraction": round(corner_fraction, 4),
        "subject_bbox": list(subject_bbox) if subject_bbox else None,
        "subject_bbox_fill": round(bbox_fill, 4),
        "background_method": background["background_method"],
        "background_color": background["background_color"],
        "background_uniformity": background["background_uniformity"],
        "background_tolerance": background["background_tolerance"],
    }


def _select_subject_components(
    components: Sequence[dict[str, Any]], image_side: int
) -> list[dict[str, Any]]:
    """Pick the main component plus nearby meaningful accent components."""
    if not components:
        return []
    largest = components[0]
    selected = [largest]
    max_gap = max(2, int(round(image_side * 0.15)))
    for component in components[1:]:
        if component["area"] < max(6, int(largest["area"] * 0.01)):
            continue
        if component["area"] > largest["area"] * 0.90:
            # A second nearly-equal component is a separate panel/design.
            continue
        if _bbox_gap(largest["bbox"], component["bbox"]) <= max_gap:
            selected.append(component)
    return selected


def _quantize_subject_palette(
    image: Image.Image,
    mask: Sequence[Sequence[bool]],
    bbox: tuple[int, int, int, int],
    max_colors: int,
) -> list[tuple[int, int, int]]:
    """Deterministically reduce subject colours to a compact flat palette."""
    min_x, min_y, max_x, max_y = bbox
    pixels = image.load()
    samples: list[tuple[int, int, int]] = []
    for y in range(min_y, max_y + 1):
        row = mask[y]
        for x in range(min_x, max_x + 1):
            if row[x]:
                r, g, b, _a = pixels[x, y]
                samples.append((r, g, b))
    if not samples:
        return []
    # Deterministic sample cap keeps quantisation fast for large images.
    max_samples = 24000
    if len(samples) > max_samples:
        step = len(samples) / float(max_samples)
        samples = [samples[int(i * step)] for i in range(max_samples)]
    strip = Image.new("RGB", (len(samples), 1))
    strip.putdata(samples)
    quantized = strip.quantize(
        colors=max_colors,
        method=Image.Quantize.MEDIANCUT,
        dither=Image.Dither.NONE,
    )
    palette_data = quantized.getpalette() or []
    counts: dict[tuple[int, int, int], int] = {}
    for count, index in quantized.getcolors(256) or []:
        base = index * 3
        if base + 2 >= len(palette_data):
            continue
        rgb = (palette_data[base], palette_data[base + 1], palette_data[base + 2])
        counts[rgb] = counts.get(rgb, 0) + int(count)
    ordered = sorted(counts.items(), key=lambda item: (-item[1], item[0]))

    # Merge near-duplicate colours (gradient banding) into the more frequent one.
    merged: list[tuple[tuple[int, int, int], int]] = []
    for rgb, count in ordered:
        duplicate = None
        for index, (existing, existing_count) in enumerate(merged):
            if _distance_sq(rgb, existing) <= PALETTE_MERGE_DISTANCE_SQ:
                duplicate = index
                merged[index] = (existing, existing_count + count)
                break
        if duplicate is None:
            merged.append((rgb, count))
    merged.sort(key=lambda item: (-item[1], item[0]))
    return [rgb for rgb, _count in merged[:max_colors]]


def _nearest_index(rgb: Sequence[int], palette: Sequence[tuple[int, int, int]]) -> int:
    best_index = 0
    best_distance: int | None = None
    for index, candidate in enumerate(palette):
        distance = _distance_sq(rgb, candidate)
        if best_distance is None or distance < best_distance:
            best_distance = distance
            best_index = index
    return best_index


def _downsample_to_grid(
    image: Image.Image,
    mask: Sequence[Sequence[bool]],
    bbox: tuple[int, int, int, int],
    palette: Sequence[tuple[int, int, int]],
    target_size: tuple[int, int],
    coverage_threshold: float,
    *,
    preserve_accents: bool = True,
) -> list[list[int | None]]:
    """Palette-mode downsampling: each output pixel votes for a palette colour.

    No RGB averaging is used, so colour boundaries stay crisp and new blended
    colours are never invented by smoothing. Small high-contrast features
    (eyes, a spout, lightning) that straddle cell boundaries are retained when
    they occupy a meaningful share of the cell instead of being voted away by
    the surrounding base colour.
    """
    min_x, min_y, max_x, max_y = bbox
    crop_w = max_x - min_x + 1
    crop_h = max_y - min_y + 1
    target_w, target_h = target_size
    pixels = image.load()
    # Pre-map source pixels inside the subject bbox to palette indices once.
    index_cache: dict[tuple[int, int], int] = {}
    grid: list[list[int | None]] = []
    for ty in range(target_h):
        y0 = min_y + int(math.floor(ty * crop_h / target_h))
        y1 = min_y + int(math.ceil((ty + 1) * crop_h / target_h))
        y1 = max(y0 + 1, min(max_y + 1, y1))
        row_out: list[int | None] = []
        for tx in range(target_w):
            x0 = min_x + int(math.floor(tx * crop_w / target_w))
            x1 = min_x + int(math.ceil((tx + 1) * crop_w / target_w))
            x1 = max(x0 + 1, min(max_x + 1, x1))
            total = max(1, (x1 - x0) * (y1 - y0))
            subject_count = 0
            votes: dict[int, int] = {}
            for sy in range(y0, y1):
                mask_row = mask[sy]
                for sx in range(x0, x1):
                    if not mask_row[sx]:
                        continue
                    subject_count += 1
                    cached = index_cache.get((sx, sy))
                    if cached is None:
                        r, g, b, _a = pixels[sx, sy]
                        cached = _nearest_index((r, g, b), palette)
                        index_cache[(sx, sy)] = cached
                    votes[cached] = votes.get(cached, 0) + 1
            if subject_count / total < coverage_threshold or not votes:
                row_out.append(None)
                continue
            best = max(votes, key=lambda index: (votes[index], -index))
            if preserve_accents and len(votes) > 1:
                accent_candidates = []
                for colour_index, count in votes.items():
                    if colour_index == best:
                        continue
                    share = count / subject_count
                    coverage = count / total
                    contrast = _distance_sq(palette[colour_index], palette[best])
                    if share >= 0.12 and coverage >= 0.06 and contrast >= 75 * 75:
                        accent_candidates.append((count, contrast, colour_index))
                if accent_candidates:
                    accent_candidates.sort(key=lambda item: (-item[0], -item[1], item[2]))
                    best = accent_candidates[0][2]
            row_out.append(best)
        grid.append(row_out)
    return grid


def _clean_pixel_grid(
    grid: list[list[int | None]],
    *,
    remove_specks: bool = True,
    smooth_specks: bool = True,
) -> None:
    """Remove isolated pixels and single-pixel colour specks deterministically."""
    height = len(grid)
    width = len(grid[0]) if height else 0
    if remove_specks:
        for _ in range(2):
            removals: list[tuple[int, int]] = []
            for y in range(1, height - 1):
                for x in range(1, width - 1):
                    if grid[y][x] is None:
                        continue
                    neighbours = 0
                    for nx, ny in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)):
                        if grid[ny][nx] is not None:
                            neighbours += 1
                    if neighbours == 0:
                        removals.append((x, y))
            if not removals:
                break
            for x, y in removals:
                grid[y][x] = None
    if smooth_specks:
        changes: list[tuple[int, int, int]] = []
        for y in range(1, height - 1):
            for x in range(1, width - 1):
                current = grid[y][x]
                if current is None:
                    continue
                neighbours = [
                    grid[y][x - 1],
                    grid[y][x + 1],
                    grid[y - 1][x],
                    grid[y + 1][x],
                ]
                if any(value is None for value in neighbours):
                    continue
                counts: dict[int, int] = {}
                for value in neighbours:
                    if value is not None:
                        counts[value] = counts.get(value, 0) + 1
                if not counts:
                    continue
                majority, count = max(counts.items(), key=lambda item: (item[1], -item[0]))
                if majority != current and count >= 3:
                    changes.append((x, y, majority))
        for x, y, value in changes:
            grid[y][x] = value


def _compose_canvas(
    grid: list[list[int | None]],
    *,
    content_box: int,
    anchor: str,
) -> tuple[list[list[int | None]], tuple[int, int]]:
    size = DEFAULT_CANVAS_SIZE
    height = len(grid)
    width = len(grid[0]) if height else 0
    if anchor == "bottom":
        offset_x = (size - width) // 2
        offset_y = max(1, size - 2 - height)
    elif anchor == "top":
        offset_x = (size - width) // 2
        offset_y = 1
    else:
        offset_x = (size - width) // 2
        offset_y = (size - height) // 2
    offset_x = max(1, min(size - 1 - width, offset_x))
    offset_y = max(1, min(size - 1 - height, offset_y))
    canvas: list[list[int | None]] = [[None] * size for _ in range(size)]
    for y in range(height):
        for x in range(width):
            value = grid[y][x]
            if value is None:
                continue
            cx = offset_x + x
            cy = offset_y + y
            if 1 <= cx <= size - 2 and 1 <= cy <= size - 2:
                canvas[cy][cx] = value
    return canvas, (offset_x, offset_y)


def prepare_pixel_art(
    image: Image.Image,
    *,
    max_colors: int = DEFAULT_MAX_OPAQUE_COLORS,
    content_box: int = DEFAULT_CONTENT_BOX,
    coverage_threshold: float = DEFAULT_COVERAGE_THRESHOLD,
    anchor: str = "center",
    require_single_subject: bool = True,
    remove_specks: bool = True,
    smooth_specks: bool = True,
    preserve_accents: bool = True,
) -> PixelArtResult:
    """Convert source artwork into a clean 16x16 pixel-art grid and palette.

    The conversion isolates the main subject, removes unnecessary margins, uses
    palette-mode downsampling, enforces a transparent background and a 1px
    transparent border, and returns deterministic processing metadata.
    """
    if not isinstance(max_colors, int) or isinstance(max_colors, bool) or not 1 <= max_colors <= 255:
        raise ValueError("max_colors must be an integer between 1 and 255.")
    if not isinstance(content_box, int) or isinstance(content_box, bool) or not 1 <= content_box <= 14:
        raise ValueError("content_box must be an integer between 1 and 14.")
    if anchor not in ("center", "top", "bottom"):
        raise ValueError("anchor must be 'center', 'top', or 'bottom'.")
    if not 0.05 <= coverage_threshold <= 0.95:
        raise ValueError("coverage_threshold must be between 0.05 and 0.95.")

    rgba = _prepare_rgba(image)
    # Native-grid artwork must never pass through lossy conversion. A clean
    # 16x16 grid (or exact integer upscale) is preserved directly via
    # native_grid.require_native_grid() and the deterministic renderer.
    if detect_native_grid(rgba, max_colors=255) is not None:
        raise ArtworkCompositionError(
            "The source is already clean native 16x16 pixel-grid artwork; refusing to run "
            "subject isolation, palette quantization, or downsampling on it. Preserve it "
            "losslessly with native_grid.require_native_grid() or ingest it through the "
            "native-grid passthrough path instead.",
            analysis={
                "source_kind": SOURCE_KIND_NATIVE_GRID,
                "layout": "native_grid",
                "ok": False,
                "blocking": True,
                "native_grid_protected": True,
            },
        )
    analysis = analyze_artwork(rgba)
    if require_single_subject and (not analysis["ok"] or analysis["layout"] != "single_subject"):
        summary = "; ".join(analysis["findings"]) or "the composition is not a usable single subject"
        raise ArtworkCompositionError(
            f"The source artwork failed the single-subject composition gate: {summary}",
            analysis=analysis,
        )

    working = _analysis_copy(rgba)
    mask, _background = _foreground_mask(working)
    components = _components(mask)
    if not components:
        raise ArtworkCompositionError(
            "The source artwork has no subject after removing the background.",
            analysis=analysis,
        )
    if analysis["multi_panel"] or analysis["layout"] == "empty":
        # Strict mode rejected above; non-strict path keeps only the largest
        # component and records that the artwork was ambiguous/multi-panel.
        selected = [components[0]]
        selection_mode = "largest_component_only (multi-panel source)"
    else:
        selected = _select_subject_components(components, max(working.size))
        selection_mode = "main_component_plus_nearby_accents" if len(selected) > 1 else "largest_component"
    selected_mask = _component_label_map(mask, selected)
    bbox = _mask_bbox(selected_mask)
    if bbox is None:
        raise ArtworkCompositionError(
            "The source artwork has no usable subject after removing the background.",
            analysis=analysis,
        )
    min_x, min_y, max_x, max_y = bbox
    subject_w = max_x - min_x + 1
    subject_h = max_y - min_y + 1

    palette_rgb = _quantize_subject_palette(working, selected_mask, bbox, max_colors)
    if not palette_rgb:
        raise ArtworkCompositionError(
            "The source artwork subject has no usable colours.",
            analysis=analysis,
        )
    scale = min(content_box / float(subject_w), content_box / float(subject_h))
    target_w = max(1, min(content_box, int(round(subject_w * scale))))
    target_h = max(1, min(content_box, int(round(subject_h * scale))))
    # Avoid collapsing a useful wide/tall subject to a single pixel when the
    # aspect ratio is extreme; keep at least two pixels on the short axis if
    # the content box allows it.
    if content_box >= 4:
        if target_w == 1 and subject_w > 1:
            target_w = 2
        if target_h == 1 and subject_h > 1:
            target_h = 2
        target_w = min(content_box, target_w)
        target_h = min(content_box, target_h)

    cell_grid = _downsample_to_grid(
        working,
        selected_mask,
        bbox,
        palette_rgb,
        (target_w, target_h),
        coverage_threshold,
        preserve_accents=preserve_accents,
    )
    _clean_pixel_grid(cell_grid, remove_specks=remove_specks, smooth_specks=smooth_specks)
    canvas, offset = _compose_canvas(cell_grid, content_box=content_box, anchor=anchor)

    used_indices = sorted(
        {value for row in canvas for value in row if value is not None}
    )
    key_for_index = {index: PALETTE_KEYS[position] for position, index in enumerate(used_indices)}
    used_rgb = [palette_rgb[index] for index in used_indices]
    palette = {
        key_for_index[index]: (rgb[0], rgb[1], rgb[2], 255)
        for index, rgb in zip(used_indices, used_rgb)
    }
    grid_rows = tuple(
        "".join(TRANSPARENT if value is None else key_for_index[value] for value in row)
        for row in canvas
    )
    opaque_pixels = sum(1 for row in grid_rows for ch in row if ch != TRANSPARENT)
    metadata = {
        "stage": "deterministic_pixel_art",
        "algorithm": "subject_isolation+palette_mode_downsampling+v1",
        "max_colors": max_colors,
        "palette_colors_used": len(used_rgb),
        "content_box": content_box,
        "coverage_threshold": coverage_threshold,
        "anchor": anchor,
        "target_size": [target_w, target_h],
        "canvas_offset": [offset[0], offset[1]],
        "subject_bbox": [min_x, min_y, max_x, max_y],
        "subject_source_size": [subject_w, subject_h],
        "subject_selection": selection_mode,
        "selected_component_count": len(selected),
        "downsampling": "palette_mode_vote_no_averaging",
        "preserve_accents": preserve_accents,
        "transparent_background": True,
        "border_enforced_px": 1,
        "opaque_pixels": opaque_pixels,
        "occupancy": round(opaque_pixels / float(DEFAULT_CANVAS_SIZE * DEFAULT_CANVAS_SIZE), 4),
        "source_composition": analysis,
    }
    return PixelArtResult(
        grid=grid_rows,
        palette=palette,
        analysis=analysis,
        metadata=metadata,
    )


__all__ = [
    "ArtworkCompositionError",
    "PixelArtResult",
    "analyze_artwork",
    "prepare_pixel_art",
    "DEFAULT_CONTENT_BOX",
    "STATIC_CONTENT_BOX",
    "DEFAULT_COVERAGE_THRESHOLD",
]
