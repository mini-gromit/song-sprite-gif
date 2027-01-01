"""Technical validation for sprite assets.

Validation covers the contract, artwork integrity, color limits, animation
compatibility, and animation-safe boundaries. It is intentionally separate
from the heuristic visual quality assessment in ``quality.py``.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .animation import generate_frames
from .errors import AnimationError
from .models import (
    AUTHORING_STRATEGIES,
    CONFIDENCE_LEVELS,
    DEFAULT_MAX_OPAQUE_COLORS,
    MAX_CANVAS_SIZE,
    MAX_PALETTE_ENTRIES,
    MIN_CANVAS_SIZE,
    SUPPORTED_SCHEMA_VERSIONS,
    TRANSPARENT,
    SpriteAsset,
)
from .taxonomy import (
    ANIMATION_FAMILIES,
    LOOP_BEHAVIORS,
    MAX_FRAME_SEQUENCE,
    MOVEMENT_DIRECTIONS,
    SCHEMA_WITH_DESIGN,
    SUBJECT_CATEGORIES,
    is_valid_motion_token,
)


@dataclass(frozen=True)
class ValidationIssue:
    code: str
    message: str
    location: str = ""


@dataclass
class ValidationResult:
    issues: list[ValidationIssue] = field(default_factory=list)

    @property
    def is_valid(self) -> bool:
        return not self.issues

    @property
    def errors(self) -> list[ValidationIssue]:
        return list(self.issues)

    def codes(self) -> set[str]:
        return {issue.code for issue in self.issues}


def validate_asset(
    asset: SpriteAsset,
    *,
    max_opaque_colors: int = DEFAULT_MAX_OPAQUE_COLORS,
) -> ValidationResult:
    """Validate an asset and return all issues found."""
    if isinstance(max_opaque_colors, bool) or not isinstance(max_opaque_colors, int):
        raise ValueError("max_opaque_colors must be an integer")
    if not 1 <= max_opaque_colors <= MAX_PALETTE_ENTRIES:
        raise ValueError(f"max_opaque_colors must be between 1 and {MAX_PALETTE_ENTRIES}")

    result = ValidationResult()
    issues = result.issues

    if asset.schema_version not in SUPPORTED_SCHEMA_VERSIONS:
        issues.append(
            ValidationIssue(
                "unsupported_schema_version",
                f"Unsupported schema_version '{asset.schema_version}'. "
                f"Supported: {', '.join(sorted(SUPPORTED_SCHEMA_VERSIONS))}.",
                "schema_version",
            )
        )

    if asset.authoring_strategy not in AUTHORING_STRATEGIES:
        issues.append(
            ValidationIssue(
                "invalid_strategy",
                f"authoring_strategy must be one of {sorted(AUTHORING_STRATEGIES)}.",
                "authoring_strategy",
            )
        )
    if asset.confidence not in CONFIDENCE_LEVELS:
        issues.append(
            ValidationIssue(
                "invalid_confidence",
                f"confidence must be one of {sorted(CONFIDENCE_LEVELS)}.",
                "confidence",
            )
        )
    if not asset.song.title.strip():
        issues.append(ValidationIssue("missing_title", "song.title must not be empty.", "song.title"))
    if asset.song.artist is not None and not asset.song.artist.strip():
        issues.append(
            ValidationIssue(
                "empty_artist",
                "song.artist must be omitted or a non-empty string.",
                "song.artist",
            )
        )
    if not asset.visual_subject.strip():
        issues.append(
            ValidationIssue(
                "missing_subject", "visual_subject must not be empty.", "visual_subject"
            )
        )
    if not asset.source_rationale.strip():
        issues.append(
            ValidationIssue(
                "missing_rationale", "source_rationale must not be empty.", "source_rationale"
            )
        )

    _validate_design(asset, result)

    canvas_ok = _validate_canvas(asset, result)
    palette_ok = _validate_palette(asset, result)
    grid_shape_ok = canvas_ok and _check_grid_shape(asset, asset.grid, "grid", result)

    referenced: set[str] = set()
    if grid_shape_ok:
        _validate_grid_content(asset, asset.grid, "grid", "base artwork", result, referenced)

    if asset.animation.type == "authored":
        for index, frame in enumerate(asset.frames):
            prefix = f"frames[{index}].grid"
            label = f"authored frame '{frame.name or index}'"
            if frame.name.strip() == "":
                issues.append(
                    ValidationIssue(
                        "frame_name",
                        f"Authored frame {index} must have a non-empty name.",
                        f"frames[{index}].name",
                    )
                )
            if not canvas_ok or not _check_grid_shape(asset, frame.grid, prefix, result):
                continue
            _validate_grid_content(asset, frame.grid, prefix, label, result, referenced)
    elif asset.frames:
        issues.append(
            ValidationIssue(
                "unexpected_frames",
                "Authored frames are only allowed when animation.type is 'authored'.",
                "frames",
            )
        )

    if grid_shape_ok and palette_ok and referenced:
        used_colors = {asset.palette[key] for key in referenced if key in asset.palette}
        if len(used_colors) > max_opaque_colors:
            issues.append(
                ValidationIssue(
                    "color_limit",
                    f"Artwork uses {len(used_colors)} opaque colors, exceeding the configured "
                    f"limit of {max_opaque_colors}.",
                    "palette",
                )
            )

    if not issues:
        try:
            generate_frames(asset)
        except AnimationError as exc:
            issues.append(ValidationIssue("animation", str(exc), "animation"))

    return result


def _validate_design(asset: SpriteAsset, result: ValidationResult) -> None:
    design = asset.design
    if design is None:
        return
    issues = result.issues
    if asset.schema_version != SCHEMA_WITH_DESIGN:
        issues.append(
            ValidationIssue(
                "design_schema_version",
                f"Structured design metadata requires schema_version '{SCHEMA_WITH_DESIGN}'.",
                "design",
            )
        )
    if design.subject_category not in SUBJECT_CATEGORIES:
        issues.append(
            ValidationIssue(
                "design_category",
                f"design.subject_category must be one of {sorted(SUBJECT_CATEGORIES)}.",
                "design.subject_category",
            )
        )
    if design.animation_family not in ANIMATION_FAMILIES:
        issues.append(
            ValidationIssue(
                "design_animation_family",
                f"design.animation_family must be one of {sorted(ANIMATION_FAMILIES)}.",
                "design.animation_family",
            )
        )
    for field_name in ("primary_motion", "secondary_motion", "environment_motion"):
        value = getattr(design, field_name)
        if field_name == "primary_motion" and not is_valid_motion_token(value):
            issues.append(
                ValidationIssue(
                    "design_motion",
                    "design.primary_motion must be a lower-case snake_case token (2-40 characters).",
                    f"design.{field_name}",
                )
            )
        elif value is not None and value != "" and not is_valid_motion_token(value):
            issues.append(
                ValidationIssue(
                    "design_motion",
                    f"design.{field_name} must be a lower-case snake_case token (2-40 characters).",
                    f"design.{field_name}",
                )
            )
    if design.movement_direction not in MOVEMENT_DIRECTIONS:
        issues.append(
            ValidationIssue(
                "design_direction",
                f"design.movement_direction must be one of {sorted(MOVEMENT_DIRECTIONS)}.",
                "design.movement_direction",
            )
        )
    if design.loop_behavior not in LOOP_BEHAVIORS:
        issues.append(
            ValidationIssue(
                "design_loop",
                f"design.loop_behavior must be one of {sorted(LOOP_BEHAVIORS)}.",
                "design.loop_behavior",
            )
        )
    if design.frame_sequence and len(design.frame_sequence) > MAX_FRAME_SEQUENCE:
        issues.append(
            ValidationIssue(
                "design_frame_sequence",
                f"design.frame_sequence is too long (max {MAX_FRAME_SEQUENCE} characters).",
                "design.frame_sequence",
            )
        )


def _validate_canvas(asset: SpriteAsset, result: ValidationResult) -> bool:
    ok = True
    for name, value in (("width", asset.width), ("height", asset.height)):
        if isinstance(value, bool) or not isinstance(value, int):
            result.issues.append(
                ValidationIssue("canvas", f"canvas.{name} must be an integer.", f"canvas.{name}")
            )
            ok = False
        elif not MIN_CANVAS_SIZE <= value <= MAX_CANVAS_SIZE:
            result.issues.append(
                ValidationIssue(
                    "canvas",
                    f"canvas.{name} must be between {MIN_CANVAS_SIZE} and {MAX_CANVAS_SIZE}.",
                    f"canvas.{name}",
                )
            )
            ok = False
    return ok


def _validate_palette(asset: SpriteAsset, result: ValidationResult) -> bool:
    issues = result.issues
    palette = asset.palette
    ok = True
    if not palette:
        issues.append(
            ValidationIssue(
                "palette_empty", "palette must define at least one opaque color.", "palette"
            )
        )
        return False
    if len(palette) > MAX_PALETTE_ENTRIES:
        issues.append(
            ValidationIssue(
                "palette_size",
                f"palette has {len(palette)} entries; at most {MAX_PALETTE_ENTRIES} are allowed "
                "(one GIF palette slot is reserved for transparency).",
                "palette",
            )
        )
        ok = False

    for key, rgba in palette.items():
        if len(key) != 1 or key == TRANSPARENT or not key.isprintable() or key.isspace():
            issues.append(
                ValidationIssue(
                    "invalid_palette_key",
                    f"palette key {key!r} must be a single visible character other than '.'.",
                    "palette",
                )
            )
            ok = False
        if len(rgba) != 4 or any(
            isinstance(channel, bool) or not isinstance(channel, int) or not 0 <= channel <= 255
            for channel in rgba
        ):
            issues.append(
                ValidationIssue(
                    "palette_channel",
                    f"palette.{key} channels must be integers between 0 and 255.",
                    f"palette.{key}",
                )
            )
            ok = False
            continue
        if rgba[3] != 255:
            issues.append(
                ValidationIssue(
                    "palette_alpha",
                    f"palette.{key} must be opaque (alpha 255); use '{TRANSPARENT}' for "
                    "transparent pixels.",
                    f"palette.{key}",
                )
            )
            ok = False
    return ok


def _check_grid_shape(
    asset: SpriteAsset, grid: tuple[str, ...], prefix: str, result: ValidationResult
) -> bool:
    if len(grid) != asset.height:
        result.issues.append(
            ValidationIssue(
                "grid_shape",
                f"{prefix} has {len(grid)} row(s); expected canvas.height = {asset.height}.",
                prefix,
            )
        )
        return False
    bad_rows = [index for index, row in enumerate(grid) if len(row) != asset.width]
    if bad_rows:
        index = bad_rows[0]
        result.issues.append(
            ValidationIssue(
                "grid_shape",
                f"{prefix}[{index}] has {len(grid[index])} column(s); expected "
                f"canvas.width = {asset.width} (all rows must match).",
                f"{prefix}[{index}]",
            )
        )
        return False
    return True


def _validate_grid_content(
    asset: SpriteAsset,
    grid: tuple[str, ...],
    prefix: str,
    label: str,
    result: ValidationResult,
    referenced: set[str],
) -> None:
    issues = result.issues
    palette = asset.palette
    unknown: dict[str, tuple[int, int]] = {}
    opaque_count = 0
    transparent_count = 0
    edge_hits: list[tuple[int, int]] = []

    for y, row in enumerate(grid):
        for x, ch in enumerate(row):
            if ch == TRANSPARENT:
                transparent_count += 1
                continue
            opaque_count += 1
            if ch in palette:
                referenced.add(ch)
            else:
                unknown.setdefault(ch, (x, y))
            if x in (0, asset.width - 1) or y in (0, asset.height - 1):
                edge_hits.append((x, y))

    for ch, (x, y) in unknown.items():
        issues.append(
            ValidationIssue(
                "unknown_pixel_key",
                f"{prefix}[{y}][{x}] uses {ch!r}, which is not '{TRANSPARENT}' or a palette key.",
                f"{prefix}[{y}]",
            )
        )
    if opaque_count == 0:
        issues.append(
            ValidationIssue(
                "empty_artwork", f"{label} contains no opaque pixels.", prefix
            )
        )
    if transparent_count == 0:
        issues.append(
            ValidationIssue(
                "no_transparent_background",
                f"{label} has no transparent '{TRANSPARENT}' pixels; the background must be "
                "transparent.",
                prefix,
            )
        )
    if edge_hits:
        shown = ", ".join(f"({x}, {y})" for x, y in edge_hits[:3])
        more = "" if len(edge_hits) <= 3 else f" and {len(edge_hits) - 3} more"
        issues.append(
            ValidationIssue(
                "edge_touch",
                f"{label} has opaque pixel(s) on the canvas edge at {shown}{more}; keep a 1px "
                "transparent margin on every side to avoid clipping.",
                prefix,
            )
        )
