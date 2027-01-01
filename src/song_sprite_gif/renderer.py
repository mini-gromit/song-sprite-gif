"""Pillow-based GIF rendering, preview generation, and output verification.

Nothing in this module depends on how artwork was authored: the renderer only
sees a validated sprite asset and the frames produced by the animation engine.
"""

from __future__ import annotations

import hashlib
import json
import math
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from PIL import Image

from . import __version__
from .animation import Frame, generate_frames
from .errors import RenderingError
from .models import RGBA, TRANSPARENT, SpriteAsset
from .quality import QualityReport, assess_quality

DEFAULT_PREVIEW_SCALE = 8
DEFAULT_CONTACT_SHEET_COLUMNS = 4
CHECKER_CELL_NATIVE = 2
CHECKER_COLOR_LIGHT = (222, 225, 235)
CHECKER_COLOR_DARK = (186, 190, 204)
CONTACT_SHEET_BACKGROUND = (36, 38, 52)
GIF_PALETTE_TRANSPARENT = (0, 0, 0)
GIF_DISPOSAL = 2
MIN_PREVIEW_SCALE = 1
MAX_PREVIEW_SCALE = 32
MAX_GIF_COLORS = 255


@dataclass(frozen=True)
class RenderResult:
    output_dir: Path
    gif_path: Path
    preview_path: Path
    contact_sheet_path: Path
    manifest_path: Path
    manifest: dict[str, Any]


def asset_frames_rgba(asset: SpriteAsset, frames: list[Frame]) -> list[Image.Image]:
    """Convert animation frames into RGBA Pillow images."""
    return [frame_to_rgba(asset, frame.grid) for frame in frames]


def frame_to_rgba(asset: SpriteAsset, grid: tuple[str, ...]) -> Image.Image:
    """Convert one character grid into a transparent RGBA image."""
    image = Image.new("RGBA", (asset.width, asset.height), (0, 0, 0, 0))
    pixels: list[RGBA] = []
    for row in grid:
        for ch in row:
            pixels.append((0, 0, 0, 0) if ch == TRANSPARENT else asset.palette[ch])
    image.putdata(pixels)
    return image


def check_scale(scale: int) -> int:
    if isinstance(scale, bool) or not isinstance(scale, int) or not MIN_PREVIEW_SCALE <= scale <= MAX_PREVIEW_SCALE:
        raise RenderingError(
            f"Preview scale must be an integer between {MIN_PREVIEW_SCALE} and {MAX_PREVIEW_SCALE}."
        )
    return scale


def build_gif_frames(asset: SpriteAsset, frames: list[Frame]) -> tuple[list[Image.Image], list[tuple[int, int, int]]]:
    """Build indexed P-mode frames with one shared palette (index 0 = transparent).

    Pillow's GIF writer silently merges consecutive frames whose pixels are
    identical, adding their durations to the previous frame. That would change
    the configured frame count and per-frame timing (common for sparkle and
    small pulse motions). To keep every configured frame in the saved file
    using Pillow's public save API, consecutive visually identical frames
    alternate a color between two identical palette slots. The pixels look the
    same, but the index data differs, so Pillow encodes each frame separately.
    """
    color_to_index: dict[RGBA, int] = {}
    palette_rgb: list[tuple[int, int, int]] = [GIF_PALETTE_TRANSPARENT]
    key_to_index: dict[str, int] = {TRANSPARENT: 0}
    for key in asset.palette:
        rgba = asset.palette[key]
        if rgba not in color_to_index:
            index = len(palette_rgb)
            if index > MAX_GIF_COLORS:
                raise RenderingError(
                    f"GIF output supports at most {MAX_GIF_COLORS} opaque colors."
                )
            color_to_index[rgba] = index
            palette_rgb.append((rgba[0], rgba[1], rgba[2]))
        key_to_index[key] = color_to_index[rgba]

    primary_frames: list[list[int]] = [
        [0 if ch == TRANSPARENT else key_to_index[ch] for row in frame.grid for ch in row]
        for frame in frames
    ]
    if not primary_frames or not any(primary_frames[0]):  # pragma: no cover - validation rejects this
        raise RenderingError("Cannot render a GIF without opaque artwork.")

    alt_by_primary: dict[int, int] = {}
    output_frames: list[list[int]] = []
    previous: list[int] | None = None
    in_identical_run = False
    run_toggle: int | None = None
    run_position = 0

    for primary in primary_frames:
        if previous is not None and primary == previous:
            if not in_identical_run:
                in_identical_run = True
                run_toggle = _choose_toggle_color(primary, alt_by_primary)
                run_position = 1
            else:
                run_position += 1
            assert run_toggle is not None
            alt_index = alt_by_primary.get(run_toggle)
            if alt_index is None:
                if len(palette_rgb) >= 256:
                    raise RenderingError(
                        "GIF output ran out of palette slots while preserving consecutive "
                        "identical frames; reduce the number of opaque colors."
                    )
                alt_index = len(palette_rgb)
                palette_rgb.append(palette_rgb[run_toggle])
                alt_by_primary[run_toggle] = alt_index
            if run_position % 2 == 1:
                output_frames.append([alt_index if index == run_toggle else index for index in primary])
            else:
                output_frames.append(list(primary))
        else:
            in_identical_run = False
            run_toggle = None
            run_position = 0
            output_frames.append(list(primary))
        previous = primary

    flat_palette: list[int] = []
    for r, g, b in palette_rgb:
        flat_palette.extend((r, g, b))
    flat_palette.extend([0] * (768 - len(flat_palette)))

    indexed_frames: list[Image.Image] = []
    for indices in output_frames:
        image = Image.new("P", (asset.width, asset.height), 0)
        image.putpalette(flat_palette)
        image.putdata(indices)
        indexed_frames.append(image)
    return indexed_frames, palette_rgb


def _choose_toggle_color(primary: list[int], alt_by_primary: dict[int, int]) -> int:
    """Pick a deterministic opaque color to toggle for an identical-frame run."""
    counts: dict[int, int] = {}
    for index in primary:
        if index != 0:
            counts[index] = counts.get(index, 0) + 1
    if not counts:
        raise RenderingError("Cannot preserve a frame that contains no opaque pixels.")
    reusable = [index for index in counts if index in alt_by_primary]
    pool = reusable if reusable else list(counts)
    return max(pool, key=lambda index: (counts[index], -index))


def write_gif(
    asset: SpriteAsset,
    frames: list[Frame],
    path: str | Path,
    expected_rgba: list[Image.Image] | None = None,
) -> dict[str, Any]:
    """Write a transparent, infinitely looping GIF and verify the saved file."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    indexed_frames, _ = build_gif_frames(asset, frames)
    durations = [frame.duration_ms for frame in frames]
    try:
        indexed_frames[0].save(
            target,
            format="GIF",
            save_all=True,
            append_images=indexed_frames[1:],
            duration=durations,
            loop=0,
            transparency=0,
            disposal=GIF_DISPOSAL,
            optimize=False,
            background=0,
        )
    except OSError as exc:
        raise RenderingError(f"Cannot write GIF '{target}': {exc}") from exc

    expected = expected_rgba if expected_rgba is not None else asset_frames_rgba(asset, frames)
    verification = verify_gif(target, expected, durations)
    verification["sha256"] = _sha256(target)
    verification["size_bytes"] = target.stat().st_size
    return verification


def verify_gif(
    path: str | Path,
    expected_frames: list[Image.Image],
    expected_duration_ms: int | Sequence[int],
) -> dict[str, Any]:
    """Reopen a saved GIF and check every rendered frame against expectations.

    ``expected_duration_ms`` may be one uniform duration or a per-frame sequence.
    """
    if isinstance(expected_duration_ms, bool):
        raise RenderingError("Expected GIF durations must be an integer or a sequence of integers.")
    if isinstance(expected_duration_ms, int):
        expected_durations = [expected_duration_ms] * len(expected_frames)
    else:
        expected_durations = list(expected_duration_ms)
        if len(expected_durations) != len(expected_frames):
            raise RenderingError(
                f"Expected {len(expected_frames)} frame durations, got "
                f"{len(expected_durations)}."
            )
    target = Path(path)
    try:
        with Image.open(target) as image:
            if image.format != "GIF":
                raise RenderingError(f"'{target}' is not a GIF file.")
            width, height = image.size
            frame_count = image.n_frames
            if frame_count != len(expected_frames):
                raise RenderingError(
                    f"Saved GIF has {frame_count} frame(s); expected {len(expected_frames)}."
                )
            loop = image.info.get("loop")
            if loop != 0:
                raise RenderingError(f"Saved GIF loop count is {loop!r}; expected 0 (infinite).")

            image.seek(0)
            first_frame = image.convert("RGBA")
            if first_frame.size != expected_frames[0].size:
                raise RenderingError(
                    f"Saved GIF dimensions {first_frame.size} do not match expected "
                    f"{expected_frames[0].size}."
                )

            transparent_index = image.info.get("transparency")
            if transparent_index != 0:
                raise RenderingError(
                    f"Saved GIF transparent palette index is {transparent_index!r}; expected 0."
                )
            palette = image.getpalette() or []
            if palette[:3] != list(GIF_PALETTE_TRANSPARENT):
                raise RenderingError(
                    "Saved GIF palette slot 0 must hold the reserved transparent color."
                )

            image.seek(0)
            for index in range(frame_count):
                image.seek(index)
                duration = image.info.get("duration")
                expected_duration = expected_durations[index]
                if duration != expected_duration:
                    raise RenderingError(
                        f"Saved GIF frame {index} duration is {duration!r} ms; expected "
                        f"{expected_duration} ms."
                    )
                disposal = getattr(image, "disposal_method", None)
                if disposal != GIF_DISPOSAL:
                    raise RenderingError(
                        f"Saved GIF frame {index} uses disposal method {disposal!r}; expected "
                        f"{GIF_DISPOSAL} (restore to background)."
                    )
                actual = image.convert("RGBA")
                if actual.size != expected_frames[index].size:
                    raise RenderingError(
                        f"Saved GIF frame {index} dimensions {actual.size} do not match expected "
                        f"{expected_frames[index].size}."
                    )
                _compare_frame(actual, expected_frames[index], index)
    except RenderingError:
        raise
    except OSError as exc:
        raise RenderingError(f"Cannot reopen GIF '{target}' for verification: {exc}") from exc

    return {
        "width": width,
        "height": height,
        "frame_count": frame_count,
        "frame_durations_ms": expected_durations,
        "cycle_duration_ms": sum(expected_durations),
        "loop": 0,
        "transparent_index": 0,
        "disposal": GIF_DISPOSAL,
        "transparent_pixels_verified": True,
    }


def _compare_frame(actual: Image.Image, expected: Image.Image, index: int) -> None:
    actual_bytes = actual.tobytes()
    expected_bytes = expected.tobytes()
    if actual_bytes == expected_bytes:
        return
    width, height = actual.size
    mismatches = 0
    first: tuple[int, int, RGBA, RGBA] | None = None
    for y in range(height):
        for x in range(width):
            offset = (y * width + x) * 4
            a = tuple(actual_bytes[offset : offset + 4])
            e = tuple(expected_bytes[offset : offset + 4])
            if a != e:
                mismatches += 1
                if first is None:
                    first = (x, y, e, a)  # type: ignore[assignment]
    assert first is not None
    x, y, expected_pixel, actual_pixel = first
    raise RenderingError(
        f"Saved GIF frame {index} differs from the expected frame at {mismatches} pixel(s); "
        f"first mismatch at ({x}, {y}): expected RGBA {expected_pixel}, got {actual_pixel}."
    )


def make_checkerboard(width: int, height: int) -> Image.Image:
    """Create a native-size checkerboard RGB image for previews."""
    image = Image.new("RGB", (width, height), CHECKER_COLOR_LIGHT)
    pixels = image.load()
    for y in range(height):
        for x in range(width):
            if ((x // CHECKER_CELL_NATIVE) + (y // CHECKER_CELL_NATIVE)) % 2:
                pixels[x, y] = CHECKER_COLOR_DARK
    return image


def render_preview_image(frame_rgba: Image.Image, scale: int) -> Image.Image:
    """Enlarge a frame with nearest-neighbour scaling over a checkerboard."""
    check_scale(scale)
    width, height = frame_rgba.size
    checker = make_checkerboard(width, height).resize(
        (width * scale, height * scale), Image.Resampling.NEAREST
    )
    enlarged = frame_rgba.resize((width * scale, height * scale), Image.Resampling.NEAREST)
    checker.paste(enlarged, (0, 0), enlarged)
    return checker


def render_contact_sheet(
    frames_rgba: list[Image.Image],
    scale: int,
    columns: int = DEFAULT_CONTACT_SHEET_COLUMNS,
) -> tuple[Image.Image, int, int]:
    """Lay out all frames as nearest-neighbour tiles for visual inspection."""
    check_scale(scale)
    if not frames_rgba:
        raise RenderingError("Cannot build a contact sheet without frames.")
    width, height = frames_rgba[0].size
    cols = max(1, min(columns, len(frames_rgba)))
    rows = math.ceil(len(frames_rgba) / cols)
    tile_w, tile_h = width * scale, height * scale
    gap = CHECKER_CELL_NATIVE * scale
    sheet = Image.new(
        "RGB",
        (cols * tile_w + (cols + 1) * gap, rows * tile_h + (rows + 1) * gap),
        CONTACT_SHEET_BACKGROUND,
    )
    for index, frame in enumerate(frames_rgba):
        row, col = divmod(index, cols)
        tile = render_preview_image(frame, scale)
        sheet.paste(tile, (gap + col * (tile_w + gap), gap + row * (tile_h + gap)))
    return sheet, cols, rows


def write_preview_png(frame_rgba: Image.Image, scale: int, path: str | Path) -> tuple[int, int]:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    preview = render_preview_image(frame_rgba, scale)
    try:
        preview.save(target, format="PNG")
    except OSError as exc:
        raise RenderingError(f"Cannot write preview '{target}': {exc}") from exc
    return preview.size


def write_contact_sheet_png(
    frames_rgba: list[Image.Image],
    scale: int,
    path: str | Path,
    columns: int = DEFAULT_CONTACT_SHEET_COLUMNS,
) -> tuple[int, int, int, int]:
    """Write a contact sheet; returns (width, height, columns, rows)."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    sheet, cols, rows = render_contact_sheet(frames_rgba, scale, columns)
    try:
        sheet.save(target, format="PNG")
    except OSError as exc:
        raise RenderingError(f"Cannot write contact sheet '{target}': {exc}") from exc
    return sheet.size[0], sheet.size[1], cols, rows


def render_asset_to_directory(
    asset: SpriteAsset,
    out_dir: str | Path,
    *,
    asset_id: str,
    scale: int = DEFAULT_PREVIEW_SCALE,
    reused: bool = False,
) -> RenderResult:
    """Render GIF, preview, contact sheet, and manifest for an asset."""
    check_scale(scale)
    frames = generate_frames(asset)
    frames_rgba = asset_frames_rgba(asset, frames)
    target_dir = Path(out_dir)
    target_dir.mkdir(parents=True, exist_ok=True)

    gif_name = f"{asset_id}.gif"
    preview_name = f"{asset_id}_preview.png"
    sheet_name = f"{asset_id}_frames.png"
    manifest_name = "manifest.json"

    gif_info = write_gif(asset, frames, target_dir / gif_name, expected_rgba=frames_rgba)

    preview_size = write_preview_png(frames_rgba[0], scale, target_dir / preview_name)
    sheet_scale = scale
    sheet_w, sheet_h, cols, rows = write_contact_sheet_png(
        frames_rgba, sheet_scale, target_dir / sheet_name
    )

    quality = assess_quality(asset)
    manifest = _build_manifest(
        asset=asset,
        asset_id=asset_id,
        reused=reused,
        gif_name=gif_name,
        gif_info=gif_info,
        preview_name=preview_name,
        preview_size=preview_size,
        preview_scale=scale,
        sheet_name=sheet_name,
        sheet_size=(sheet_w, sheet_h),
        sheet_scale=sheet_scale,
        sheet_columns=cols,
        sheet_rows=rows,
        quality=quality,
    )
    manifest_path = target_dir / manifest_name
    manifest_path.write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return RenderResult(
        output_dir=target_dir,
        gif_path=target_dir / gif_name,
        preview_path=target_dir / preview_name,
        contact_sheet_path=target_dir / sheet_name,
        manifest_path=manifest_path,
        manifest=manifest,
    )


def _build_manifest(
    *,
    asset: SpriteAsset,
    asset_id: str,
    reused: bool,
    gif_name: str,
    gif_info: dict[str, Any],
    preview_name: str,
    preview_size: tuple[int, int],
    preview_scale: int,
    sheet_name: str,
    sheet_size: tuple[int, int],
    sheet_scale: int,
    sheet_columns: int,
    sheet_rows: int,
    quality: QualityReport,
) -> dict[str, Any]:
    return {
        "renderer_version": __version__,
        "asset": {
            "id": asset_id,
            "schema_version": asset.schema_version,
            "title": asset.song.title,
            "artist": asset.song.artist,
            "authoring_strategy": asset.authoring_strategy,
            "visual_subject": asset.visual_subject,
            "confidence": asset.confidence,
        },
        "asset_reused": reused,
        "gif": {
            "file": gif_name,
            "sha256": gif_info["sha256"],
            "size_bytes": gif_info["size_bytes"],
            "width": gif_info["width"],
            "height": gif_info["height"],
            "frame_count": gif_info["frame_count"],
            "frame_duration_ms": asset.animation.frame_duration_ms,
            "frame_durations_ms": gif_info["frame_durations_ms"],
            "cycle_duration_ms": gif_info["cycle_duration_ms"],
            "loop": gif_info["loop"],
            "transparent_index": gif_info["transparent_index"],
            "disposal": gif_info["disposal"],
            "transparent_pixels_verified": gif_info["transparent_pixels_verified"],
            "verified": True,
        },
        "preview": {
            "file": preview_name,
            "scale": preview_scale,
            "width": preview_size[0],
            "height": preview_size[1],
            "resampling": "nearest",
        },
        "contact_sheet": {
            "file": sheet_name,
            "scale": sheet_scale,
            "width": sheet_size[0],
            "height": sheet_size[1],
            "columns": sheet_columns,
            "rows": sheet_rows,
            "resampling": "nearest",
        },
        "animation": asset.animation.to_dict(),
        "design": asset.design.to_dict() if asset.design is not None else None,
        "quality": quality.to_dict(),
    }


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()
