"""GIF renderer, previews, manifests, and saved-file verification tests."""

from __future__ import annotations

import hashlib
import json
from dataclasses import replace

import pytest

from song_sprite_gif import __version__
from PIL import Image

from song_sprite_gif.animation import generate_frames
from song_sprite_gif.errors import RenderingError
from song_sprite_gif.models import STRATEGY_DETERMINISTIC, AnimationConfig
from song_sprite_gif.renderer import (
    CHECKER_COLOR_DARK,
    CHECKER_COLOR_LIGHT,
    asset_frames_rgba,
    frame_to_rgba,
    render_asset_to_directory,
    render_contact_sheet,
    render_preview_image,
    verify_gif,
    write_preview_png,
)

from support import BASE_PALETTE, make_asset, make_authored_asset, make_static_asset


def test_render_outputs_and_manifest(mini_asset, tmp_path):
    result = render_asset_to_directory(
        mini_asset, tmp_path / "out" / "mini", asset_id="mini", scale=8, reused=False
    )
    for path in (
        result.gif_path,
        result.preview_path,
        result.contact_sheet_path,
        result.manifest_path,
    ):
        assert path.is_file() and path.stat().st_size > 0
    assert result.gif_path.name == "mini.gif"
    assert result.preview_path.name == "mini_preview.png"
    assert result.contact_sheet_path.name == "mini_frames.png"

    manifest = json.loads(result.manifest_path.read_text(encoding="utf-8"))
    assert manifest == result.manifest
    assert manifest["renderer_version"] == __version__
    assert manifest["asset"] == {
        "id": "mini",
        "schema_version": "1.2",
        "title": "Mini Song",
        "artist": "Test Artist",
        "authoring_strategy": "ai_assisted",
        "visual_subject": "Small test badge",
        "confidence": "high",
    }
    assert manifest["asset_reused"] is False
    assert manifest["gif"]["file"] == "mini.gif"
    assert manifest["gif"]["sha256"] == hashlib.sha256(result.gif_path.read_bytes()).hexdigest()
    assert manifest["gif"]["size_bytes"] == result.gif_path.stat().st_size
    assert manifest["gif"]["width"] == 10
    assert manifest["gif"]["height"] == 10
    assert manifest["gif"]["frame_count"] == 4
    assert manifest["gif"]["frame_duration_ms"] == 100
    assert manifest["gif"]["frame_durations_ms"] == [100, 100, 100, 100]
    assert manifest["gif"]["cycle_duration_ms"] == 400
    assert manifest["gif"]["loop"] == 0
    assert manifest["gif"]["transparent_index"] == 0
    assert manifest["gif"]["disposal"] == 2
    assert manifest["gif"]["transparent_pixels_verified"] is True
    assert manifest["gif"]["verified"] is True
    assert manifest["preview"] == {
        "file": "mini_preview.png",
        "scale": 8,
        "width": 80,
        "height": 80,
        "resampling": "nearest",
    }
    assert manifest["contact_sheet"] == {
        "file": "mini_frames.png",
        "scale": 8,
        "width": 400,
        "height": 112,
        "columns": 4,
        "rows": 1,
        "resampling": "nearest",
    }
    assert manifest["animation"]["type"] == "bob"
    assert manifest["animation"]["frame_count"] == 4
    assert manifest["quality"]["opaque_colors"] == 5
    assert manifest["quality"]["findings"] == []
    assert "timestamp" not in json.dumps(manifest).lower()


def test_saved_gif_frames_reopen_with_expected_dimensions_transparency_and_timing(mini_asset, tmp_path):
    result = render_asset_to_directory(mini_asset, tmp_path / "out", asset_id="mini", scale=8)
    expected_frames = asset_frames_rgba(mini_asset, generate_frames(mini_asset))
    opaque_colors = {rgba[:3] for rgba in BASE_PALETTE.values()}

    with Image.open(result.gif_path) as image:
        assert image.format == "GIF"
        assert image.size == (10, 10)
        assert image.n_frames == 4
        assert image.info["loop"] == 0
        image.seek(0)
        assert image.mode == "P"
        assert image.info["transparency"] == 0
        assert image.getpalette()[:3] == [0, 0, 0]

        for index in range(4):
            image.seek(index)
            assert image.info["duration"] == 100
            assert image.disposal_method == 2
            rgba = image.convert("RGBA")
            assert rgba.size == (10, 10)
            assert rgba.tobytes() == expected_frames[index].tobytes()

            raw = rgba.tobytes()
            pixels = [tuple(raw[offset : offset + 4]) for offset in range(0, len(raw), 4)]
            assert any(pixel[3] == 0 for pixel in pixels)
            assert all(pixel[3] in (0, 255) for pixel in pixels)
            opaque = {pixel[:3] for pixel in pixels if pixel[3] == 255}
            assert opaque <= opaque_colors


def test_render_is_byte_deterministic_across_runs(mini_asset, tmp_path):
    first = render_asset_to_directory(mini_asset, tmp_path / "a", asset_id="mini", scale=8, reused=False)
    second = render_asset_to_directory(mini_asset, tmp_path / "b", asset_id="mini", scale=8, reused=False)

    assert first.gif_path.read_bytes() == second.gif_path.read_bytes()
    assert first.preview_path.read_bytes() == second.preview_path.read_bytes()
    assert first.contact_sheet_path.read_bytes() == second.contact_sheet_path.read_bytes()
    assert first.manifest_path.read_bytes() == second.manifest_path.read_bytes()
    assert first.manifest["gif"]["sha256"] == second.manifest["gif"]["sha256"]

    reused = render_asset_to_directory(mini_asset, tmp_path / "c", asset_id="mini", scale=8, reused=True)
    assert reused.gif_path.read_bytes() == first.gif_path.read_bytes()
    assert reused.preview_path.read_bytes() == first.preview_path.read_bytes()
    assert reused.contact_sheet_path.read_bytes() == first.contact_sheet_path.read_bytes()
    assert reused.manifest["gif"]["sha256"] == first.manifest["gif"]["sha256"]
    assert reused.manifest["asset_reused"] is True
    assert first.manifest["asset_reused"] is False
    assert reused.manifest != first.manifest


def test_rendering_is_independent_of_authoring_strategy(mini_asset, tmp_path):
    ai_asset = mini_asset
    deterministic_asset = replace(
        replace(mini_asset, authoring_strategy=STRATEGY_DETERMINISTIC),
        provenance=(),
    )
    ai = render_asset_to_directory(ai_asset, tmp_path / "ai", asset_id="same", scale=8)
    det = render_asset_to_directory(
        deterministic_asset, tmp_path / "det", asset_id="same", scale=8
    )

    assert ai.gif_path.read_bytes() == det.gif_path.read_bytes()
    assert ai.preview_path.read_bytes() == det.preview_path.read_bytes()
    assert ai.contact_sheet_path.read_bytes() == det.contact_sheet_path.read_bytes()
    assert ai.manifest["gif"]["sha256"] == det.manifest["gif"]["sha256"]
    assert ai.manifest["asset"]["authoring_strategy"] == "ai_assisted"
    assert det.manifest["asset"]["authoring_strategy"] == "deterministic"
    assert ai.manifest["gif"] == det.manifest["gif"]
    assert ai.manifest["preview"] == det.manifest["preview"]
    assert ai.manifest["contact_sheet"] == det.manifest["contact_sheet"]


def test_authored_animation_renders_each_explicit_pose_and_clears_previous_frame(authored_asset, tmp_path):
    result = render_asset_to_directory(
        authored_asset, tmp_path / "out", asset_id="authored", scale=8
    )
    expected = asset_frames_rgba(authored_asset, generate_frames(authored_asset))
    assert result.manifest["gif"]["frame_count"] == 2
    assert result.manifest["gif"]["frame_duration_ms"] == 120
    assert result.manifest["animation"]["type"] == "authored"

    with Image.open(result.gif_path) as image:
        assert image.n_frames == 2
        frames = []
        for index in range(2):
            image.seek(index)
            assert image.info["duration"] == 120
            assert image.disposal_method == 2
            frames.append(image.convert("RGBA"))
        assert frames[0].tobytes() == expected[0].tobytes()
        assert frames[1].tobytes() == expected[1].tobytes()
        assert frames[0].tobytes() != frames[1].tobytes()

        # The leftmost column of the badge is occupied in the first pose and
        # vacated in the leaned pose: it must be truly transparent there, not
        # a leftover from the previous frame.
        assert frames[0].getpixel((2, 2))[3] == 255
        assert frames[1].getpixel((2, 2)) == (0, 0, 0, 0)
        assert frames[1].getpixel((7, 2))[3] == 255


def test_static_animation_renders_a_single_transparent_frame(static_asset, tmp_path):
    result = render_asset_to_directory(static_asset, tmp_path / "out", asset_id="static", scale=8)
    with Image.open(result.gif_path) as image:
        assert image.n_frames == 1
        assert image.info["loop"] == 0
        assert image.info["transparency"] == 0
        assert image.info["duration"] == 100
        assert image.convert("RGBA").tobytes() == frame_to_rgba(static_asset, static_asset.grid).tobytes()
    assert result.manifest["gif"]["frame_count"] == 1
    assert result.manifest["gif"]["disposal"] == 2
    assert result.manifest["contact_sheet"]["columns"] == 1
    assert result.manifest["contact_sheet"]["scale"] == 8
    assert result.manifest["contact_sheet"]["width"] == 112
    assert result.manifest["contact_sheet"]["height"] == 112


def test_saved_gif_preserves_consecutive_identical_frames_and_their_durations(tmp_path):
    # A single sparkle with 50% duty is on for four identical frames and off for
    # four identical frames. The saved GIF must still contain all 8 frames, each
    # with its own duration, instead of letting the encoder merge duplicates.
    asset = make_asset(
        animation=AnimationConfig(
            type="sparkle",
            frame_count=8,
            frame_duration_ms=110,
            params={"points": [{"x": 7, "y": 7, "phase": 0}], "color": "D", "duty": 0.5},
        )
    )
    result = render_asset_to_directory(asset, tmp_path / "out", asset_id="sparkle", scale=8)
    expected = asset_frames_rgba(asset, generate_frames(asset))
    assert expected[0].tobytes() == expected[1].tobytes()  # duplicates really exist
    assert expected[4].tobytes() == expected[5].tobytes()

    assert result.manifest["gif"]["frame_count"] == 8
    assert result.manifest["contact_sheet"]["rows"] == 2
    with Image.open(result.gif_path) as image:
        assert image.n_frames == 8
        assert image.info["loop"] == 0
        for index in range(8):
            image.seek(index)
            assert image.info["duration"] == 110
            assert image.disposal_method == 2
            assert image.convert("RGBA").tobytes() == expected[index].tobytes()


def test_per_frame_durations_are_encoded_verified_and_recorded(tmp_path):
    asset = make_authored_asset(
        animation=AnimationConfig(
            type="authored",
            frame_count=2,
            frame_duration_ms=120,
            params={},
            frame_durations_ms=(700, 70),
        )
    )
    result = render_asset_to_directory(asset, tmp_path / "out", asset_id="timed", scale=8)
    assert result.manifest["animation"]["frame_duration_ms"] == 120
    assert result.manifest["animation"]["frame_durations_ms"] == [700, 70]
    assert result.manifest["gif"]["frame_duration_ms"] == 120
    assert result.manifest["gif"]["frame_durations_ms"] == [700, 70]
    assert result.manifest["gif"]["cycle_duration_ms"] == 770
    assert result.manifest["gif"]["frame_count"] == 2

    expected = asset_frames_rgba(asset, generate_frames(asset))
    with Image.open(result.gif_path) as image:
        assert image.n_frames == 2
        durations = []
        for index in range(2):
            image.seek(index)
            durations.append(image.info["duration"])
            assert image.convert("RGBA").tobytes() == expected[index].tobytes()
        assert durations == [700, 70]

    assert verify_gif(result.gif_path, expected, [700, 70])["cycle_duration_ms"] == 770
    with pytest.raises(RenderingError, match="duration"):
        verify_gif(result.gif_path, expected, [70, 700])
    with pytest.raises(RenderingError, match="durations"):
        verify_gif(result.gif_path, expected, [700])


def test_preview_uses_nearest_neighbour_scaling_over_a_checkerboard(mini_asset):
    frame = frame_to_rgba(mini_asset, mini_asset.grid)
    preview = render_preview_image(frame, 8)
    assert preview.mode == "RGB"
    assert preview.size == (80, 80)

    # Opaque pixel (3, 3) is palette color A; its entire 8x8 block is identical.
    expected_color = BASE_PALETTE["A"][:3]
    block = preview.crop((3 * 8, 3 * 8, 4 * 8, 4 * 8))
    assert block.getcolors() == [(64, expected_color)]

    # Transparent areas show the crisp checkerboard (native cell = 2 px, scaled to 16 px).
    assert preview.getpixel((0, 0)) == CHECKER_COLOR_LIGHT
    assert preview.getpixel((15, 0)) == CHECKER_COLOR_LIGHT
    assert preview.getpixel((16, 0)) == CHECKER_COLOR_DARK
    assert preview.getpixel((0, 16)) == CHECKER_COLOR_DARK
    transparent_block = preview.crop((0, 0, 8, 8))
    assert transparent_block.getcolors() == [(64, CHECKER_COLOR_LIGHT)]

    # Native-size preview is supported and exact.
    native = render_preview_image(frame, 1)
    assert native.size == (10, 10)
    assert native.getpixel((3, 3)) == expected_color


def test_contact_sheet_layout_scales_and_multiple_rows(mini_asset):
    frames = asset_frames_rgba(mini_asset, generate_frames(mini_asset))
    sheet, cols, rows = render_contact_sheet(frames, scale=4, columns=4)
    assert (cols, rows) == (4, 1)
    assert sheet.size == (200, 56)

    doubled = frames + frames
    sheet2, cols2, rows2 = render_contact_sheet(doubled, scale=4, columns=4)
    assert (cols2, rows2) == (4, 2)
    assert sheet2.size == (200, 104)

    with pytest.raises(RenderingError, match="without frames"):
        render_contact_sheet([], scale=4)


@pytest.mark.parametrize("scale", [0, -1, 33, 100, True])
def test_invalid_scales_are_rejected(mini_asset, tmp_path, scale):
    frame = frame_to_rgba(mini_asset, mini_asset.grid)
    with pytest.raises(RenderingError, match="scale"):
        render_preview_image(frame, scale)
    with pytest.raises(RenderingError, match="scale"):
        write_preview_png(frame, scale, tmp_path / "x.png")
    with pytest.raises(RenderingError, match="scale"):
        render_asset_to_directory(mini_asset, tmp_path / "out", asset_id="mini", scale=scale)


def test_verify_gif_detects_timing_frame_count_and_pixel_mismatches(mini_asset, tmp_path):
    result = render_asset_to_directory(mini_asset, tmp_path / "out", asset_id="mini", scale=8)
    expected = asset_frames_rgba(mini_asset, generate_frames(mini_asset))

    assert verify_gif(result.gif_path, expected, 100)["transparent_pixels_verified"] is True

    with pytest.raises(RenderingError, match="duration"):
        verify_gif(result.gif_path, expected, 90)
    with pytest.raises(RenderingError, match="frame\\(s\\)"):
        verify_gif(result.gif_path, expected[:-1], 100)

    altered = [frame.copy() for frame in expected]
    altered[1].putpixel((3, 2), (1, 2, 3, 255))
    with pytest.raises(RenderingError, match="differs from the expected frame"):
        verify_gif(result.gif_path, altered, 100)

    with pytest.raises(RenderingError, match="Cannot reopen"):
        verify_gif(tmp_path / "missing.gif", expected, 100)
