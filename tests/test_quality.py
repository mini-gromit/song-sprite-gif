"""Advisory visual quality metrics tests."""

from __future__ import annotations

from song_sprite_gif.models import AnimationConfig, AuthoredFrame
from song_sprite_gif.quality import assess_quality

from support import BASE_GRID, BASE_PALETTE, grid_from_pixels, make_asset, shift_grid


def test_quality_metrics_for_balanced_fixture():
    report = assess_quality(make_asset())
    assert report.ok, report.findings
    assert report.opaque_colors == 5
    assert report.palette_entries == 5
    assert report.opaque_pixels == 25
    assert report.total_pixels == 100
    assert report.occupancy == 0.25
    assert report.bounding_box == (2, 2, 6, 6)
    assert report.margins == {"left": 2, "top": 2, "right": 3, "bottom": 3}

    payload = report.to_dict()
    assert payload["occupancy"] == 0.25
    assert payload["bounding_box"] == [2, 2, 6, 6]
    assert payload["findings"] == []

    text = report.format_text()
    assert "5 opaque colors" in text
    assert "25.0% occupancy" in text
    assert "visual inspection is still required" in text


def test_sparse_artwork_produces_advisory_findings():
    grid = grid_from_pixels(10, 10, {(5, 5): "K"})
    report = assess_quality(make_asset(grid=grid))
    assert not report.ok
    assert any("Only 1 opaque color" in finding for finding in report.findings)
    assert any("Sparse composition" in finding for finding in report.findings)
    assert "Advisory findings:" in report.format_text()


def test_dense_artwork_produces_an_overcrowding_finding():
    grid = tuple(
        "." + ("K" * 30) + "." if 0 < y < 31 else "." * 32 for y in range(32)
    )
    report = assess_quality(make_asset(width=32, height=32, grid=grid))
    assert any("Dense composition" in finding for finding in report.findings)
    assert any("Only 1 opaque color" in finding for finding in report.findings)


def test_too_many_colors_is_flagged_even_within_validation_limit():
    palette = dict(BASE_PALETTE)
    extra_keys = "EFGHIJLMNO"  # avoids the base palette keys K, A, B, C, D
    for index, key in enumerate(extra_keys):
        palette[key] = (index * 20, 50, 200, 255)
    # 5 base colors + 10 extra = 15 > 12 target, drawn on transparent space
    # inside the 1px border so the base colors stay visible.
    pixels = {
        (x, y): ch
        for y, row in enumerate(BASE_GRID)
        for x, ch in enumerate(row)
        if ch != "."
    }
    extra_positions = ((3, 1), (4, 1), (5, 1), (6, 1))
    extra_positions += tuple((3 + index % 3, 7 + index // 3) for index in range(6))
    for key, position in zip(extra_keys, extra_positions):
        pixels[position] = key
    grid = grid_from_pixels(10, 10, pixels)
    report = assess_quality(make_asset(palette=palette, grid=grid))
    assert report.opaque_colors == 15
    assert any("15 opaque colors" in finding for finding in report.findings)


def test_duplicate_palette_values_are_flagged():
    palette = dict(BASE_PALETTE)
    palette["E"] = palette["K"]
    report = assess_quality(make_asset(palette=palette))
    assert any("repeats the same RGBA value" in finding for finding in report.findings)


def test_edge_crowding_is_flagged_by_quality_metrics():
    grid = shift_grid(BASE_GRID, -2, 0, 10, 10)
    report = assess_quality(make_asset(grid=grid))
    assert any("touches the canvas edge" in finding for finding in report.findings)


def test_authored_frames_contribute_to_the_opaque_color_count():
    palette = dict(BASE_PALETTE)
    palette["E"] = (10, 210, 10, 255)
    palette["F"] = (210, 10, 210, 255)
    frame_grid = shift_grid(BASE_GRID, 1, 0, 10, 10)
    frame_pixels = {
        (x, y): ch for y, row in enumerate(frame_grid) for x, ch in enumerate(row) if ch != "."
    }
    frame_pixels[(3, 3)] = "E"
    frame_pixels[(4, 3)] = "F"
    second = grid_from_pixels(10, 10, frame_pixels)
    asset = make_asset(
        palette=palette,
        animation=AnimationConfig(type="authored", frame_count=2, frame_duration_ms=100),
        frames=(AuthoredFrame("a", BASE_GRID), AuthoredFrame("b", second)),
    )
    report = assess_quality(asset)
    assert report.palette_entries == 7
    assert report.opaque_colors == 7
    assert report.opaque_pixels == 25  # base-frame occupancy only
