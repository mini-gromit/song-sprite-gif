"""Deterministic animation engine tests."""

from __future__ import annotations

import pytest

from song_sprite_gif.animation import generate_frames
from song_sprite_gif.drawing import PixelCanvas
from song_sprite_gif.errors import AnimationError
from song_sprite_gif.models import AnimationConfig
from song_sprite_gif.validation import validate_asset

from support import (
    BASE_GRID,
    grid_bbox,
    make_asset,
    make_authored_asset,
    make_roomy_asset,
    make_static_asset,
)


def sparkle_asset(points, *, color="D", duty=0.5, frame_count=4, **changes):
    animation = AnimationConfig(
        type="sparkle",
        frame_count=frame_count,
        frame_duration_ms=100,
        params={"points": points, "color": color, "duty": duty},
    )
    return make_asset(animation=animation, **changes)


def big_circle_asset(radius=12, amount=6, frame_count=8, **changes):
    canvas = PixelCanvas(32, 32)
    canvas.fill_circle(15, 15, radius, "A")
    animation = AnimationConfig(
        type="pulse",
        frame_count=frame_count,
        frame_duration_ms=100,
        params={"amount_percent": amount},
    )
    return make_asset(
        width=32,
        height=32,
        palette={"A": (240, 140, 60, 255), "B": (30, 30, 46, 255)},
        grid=canvas.rows(),
        animation=animation,
        **changes,
    )


def opaque_count(grid):
    return sum(1 for row in grid for ch in row if ch != ".")


# ---------------------------------------------------------------------------
# Static and procedural frame generation
# ---------------------------------------------------------------------------


def test_none_animation_returns_a_single_base_frame():
    asset = make_static_asset()
    frames = generate_frames(asset)
    assert len(frames) == 1
    assert frames[0].index == 0
    assert frames[0].name == "base"
    assert frames[0].grid == asset.grid


def test_bob_generates_expected_integer_offsets_and_rest_pose():
    asset = make_roomy_asset(
        animation=AnimationConfig(
            type="bob", frame_count=8, frame_duration_ms=90, params={"amplitude": 2}
        )
    )
    frames = generate_frames(asset)
    assert len(frames) == 8
    assert [frame.index for frame in frames] == list(range(8))
    assert [frame.name for frame in frames] == [f"bob-{index}" for index in range(8)]
    assert frames[0].grid == asset.grid

    base_min_x, base_min_y, base_max_x, base_max_y = grid_bbox(asset.grid)
    offsets = []
    for frame in frames:
        assert len(frame.grid) == asset.height
        assert all(len(row) == asset.width for row in frame.grid)
        x0, y0, x1, y1 = grid_bbox(frame.grid)
        # Vertical bob never shifts horizontally and never distorts the artwork.
        assert (x0, x1 - x0, y1 - y0) == (base_min_x, base_max_x - base_min_x, base_max_y - base_min_y)
        offsets.append(y0 - base_min_y)
    assert offsets == [0, 1, 2, 1, 0, -1, -2, -1]
    assert max(abs(offsets[(i + 1) % 8] - offsets[i]) for i in range(8)) == 1
    assert all(opaque_count(frame.grid) == opaque_count(asset.grid) for frame in frames)


def test_sway_generates_expected_horizontal_offsets():
    asset = make_roomy_asset()
    frames = generate_frames(asset)
    assert asset.animation.type == "sway"
    base_min_x, base_min_y, _, base_max_y = grid_bbox(asset.grid)
    offsets = []
    for frame in frames:
        x0, y0, _, y1 = grid_bbox(frame.grid)
        assert (y0, y1 - y0) == (base_min_y, base_max_y - base_min_y)
        offsets.append(x0 - base_min_x)
    assert offsets == [0, 1, 2, 1, 0, -1, -2, -1]
    assert frames[0].grid == asset.grid


def test_four_frame_bob_offsets_minimal_loop():
    asset = make_asset()  # 4-frame bob amplitude 1 on the 10x10 badge
    frames = generate_frames(asset)
    base_y = grid_bbox(asset.grid)[1]
    assert [grid_bbox(frame.grid)[1] - base_y for frame in frames] == [0, 1, 0, -1]


def test_frame_generation_is_deterministic():
    for asset in (make_roomy_asset(), big_circle_asset(), sparkle_asset([{"x": 7, "y": 7}])):
        first = generate_frames(asset)
        second = generate_frames(asset)
        assert first == second


def test_each_frame_carries_its_effective_playback_duration():
    uniform = generate_frames(make_roomy_asset())
    assert [frame.duration_ms for frame in uniform] == [80] * 8

    timed = make_authored_asset(
        animation=AnimationConfig(
            type="authored",
            frame_count=2,
            frame_duration_ms=120,
            params={},
            frame_durations_ms=(700, 70),
        )
    )
    frames = generate_frames(timed)
    assert [frame.duration_ms for frame in frames] == [700, 70]

    sparkle = make_asset(
        animation=AnimationConfig(
            type="sparkle",
            frame_count=4,
            frame_duration_ms=100,
            params={"points": [{"x": 7, "y": 7}], "color": "D", "duty": 0.5},
            frame_durations_ms=(360, 110, 110, 110),
        )
    )
    assert [frame.duration_ms for frame in generate_frames(sparkle)] == [360, 110, 110, 110]


def test_invalid_per_frame_duration_lists_are_rejected_directly():
    cases = [
        ((100,), "provide exactly one duration per frame"),
        ((100, 100, 100), "provide exactly one duration per frame"),
        ((100, 95), "multiple of 10"),
        ((100, 10), "between"),
        ((100, True), "must be an integer"),
    ]
    for durations, message in cases:
        asset = make_authored_asset(
            animation=AnimationConfig(
                type="authored",
                frame_count=2,
                frame_duration_ms=120,
                params={},
                frame_durations_ms=durations,
            )
        )
        with pytest.raises(AnimationError, match=message):
            generate_frames(asset)


def test_bob_that_would_cross_the_safe_margin_is_rejected():
    asset = make_asset(
        animation=AnimationConfig(
            type="bob", frame_count=8, frame_duration_ms=100, params={"amplitude": 3}
        )
    )
    with pytest.raises(AnimationError, match="amplitude 3") as excinfo:
        generate_frames(asset)
    assert "canvas edge" in str(excinfo.value)
    assert "transparent margin" in str(excinfo.value)


def test_animation_errors_for_bad_common_configuration():
    with pytest.raises(AnimationError, match="Unsupported animation type"):
        generate_frames(
            make_asset(animation=AnimationConfig(type="wobble", frame_count=4, frame_duration_ms=100))
        )
    with pytest.raises(AnimationError, match="frame_count"):
        generate_frames(
            make_asset(
                animation=AnimationConfig(
                    type="bob", frame_count=3, frame_duration_ms=100, params={"amplitude": 1}
                )
            )
        )
    with pytest.raises(AnimationError, match="multiple of 10"):
        generate_frames(
            make_asset(
                animation=AnimationConfig(
                    type="bob", frame_count=4, frame_duration_ms=95, params={"amplitude": 1}
                )
            )
        )
    with pytest.raises(AnimationError, match="between"):
        generate_frames(
            make_asset(
                animation=AnimationConfig(
                    type="bob", frame_count=4, frame_duration_ms=10, params={"amplitude": 1}
                )
            )
        )


# ---------------------------------------------------------------------------
# Pulse
# ---------------------------------------------------------------------------


def test_pulse_is_a_seamless_nearest_neighbour_breath():
    asset = big_circle_asset(radius=12, amount=6, frame_count=8)
    assert validate_asset(asset).is_valid
    frames = generate_frames(asset)
    assert len(frames) == 8
    assert frames[0].grid == asset.grid

    counts = [opaque_count(frame.grid) for frame in frames]
    assert counts[4] > counts[0]  # peak of the pulse is visibly larger
    assert counts[1] == counts[7]
    assert counts[2] == counts[6]
    assert counts[3] == counts[5]
    assert counts[3] > counts[0]
    assert counts[4] > counts[3]
    assert counts[0] == counts[1] == counts[2] == counts[6] == counts[7]

    # Every generated frame keeps the transparent 1px border.
    for frame in frames:
        for x in range(asset.width):
            assert frame.grid[0][x] == "." and frame.grid[-1][x] == "."
        for row in frame.grid:
            assert row[0] == "." and row[-1] == "."
        assert len(frame.grid) == asset.height
        assert all(len(row) == asset.width for row in frame.grid)


def test_pulse_that_would_reach_the_border_is_rejected():
    asset = big_circle_asset(radius=12, amount=25, frame_count=8)
    with pytest.raises(AnimationError, match="amount_percent 25"):
        generate_frames(asset)


def test_pulse_parameter_validation():
    for params in ({}, {"amount_percent": 0}, {"amount_percent": 26}, {"amount_percent": "6"}):
        asset = make_asset(
            animation=AnimationConfig(
                type="pulse", frame_count=4, frame_duration_ms=100, params=params
            )
        )
        with pytest.raises(AnimationError):
            generate_frames(asset)


# ---------------------------------------------------------------------------
# Sparkle
# ---------------------------------------------------------------------------


def test_sparkle_overlays_a_plus_during_active_frames_only():
    asset = sparkle_asset([{"x": 7, "y": 7, "phase": 0}], duty=0.5, frame_count=4)
    assert asset.grid[7][7] == "."
    frames = generate_frames(asset)
    plus = ((7, 7), (6, 7), (8, 7), (7, 6), (7, 8))

    for index in (0, 1):
        for x, y in plus:
            assert frames[index].grid[y][x] == "D"
    for index in (2, 3):
        assert frames[index].grid == asset.grid  # inactive frames are untouched
        for x, y in plus:
            assert frames[index].grid[y][x] == "."


def test_sparkle_phase_staggers_points_for_a_twinkle():
    points = [{"x": 7, "y": 7, "phase": 0}, {"x": 7, "y": 2, "phase": 2}]
    asset = sparkle_asset(points, duty=0.5, frame_count=4)
    frames = generate_frames(asset)
    assert [frame.grid[7][7] == "D" for frame in frames] == [True, True, False, False]
    assert [frame.grid[2][7] == "D" for frame in frames] == [False, False, True, True]
    # Overlaying on existing artwork replaces those pixels only while active.
    assert frames[2].grid[2][6] == "D" and frames[2].grid[2][8] == "D"


def test_sparkle_duty_one_keeps_sparkles_visible_on_every_frame():
    asset = sparkle_asset([{"x": 7, "y": 7}], duty=1.0, frame_count=4)
    for frame in generate_frames(asset):
        assert frame.grid[7][7] == "D"


def test_sparkle_low_duty_shows_at_least_one_frame():
    asset = sparkle_asset([{"x": 7, "y": 7}], duty=0.1, frame_count=4)
    frames = generate_frames(asset)
    assert [frame.grid[7][7] == "D" for frame in frames] == [True, False, False, False]


@pytest.mark.parametrize(
    "params, message",
    [
        ({"points": [], "color": "D", "duty": 0.5}, "points"),
        ({"points": [{"x": 7, "y": 7}], "color": "D", "duty": 0.5, "extra": 1}, "unknown"),
        ({"points": [{"x": 7, "y": 7}], "color": "Z", "duty": 0.5}, "color"),
        ({"points": [{"x": 7, "y": 7}], "color": ".", "duty": 0.5}, "color"),
        ({"points": [{"x": 7, "y": 7}], "color": "D", "duty": 0}, "duty"),
        ({"points": [{"x": 7, "y": 7}], "color": "D", "duty": 1.5}, "duty"),
        ({"points": "nope", "color": "D", "duty": 0.5}, "points"),
        ({"points": ["nope"], "color": "D", "duty": 0.5}, "point 0"),
        ({"points": [{"x": 7}], "color": "D", "duty": 0.5}, "x"),
        ({"points": [{"x": 7.5, "y": 7}], "color": "D", "duty": 0.5}, "integer"),
        ({"points": [{"x": 7, "y": 7, "size": 3}], "color": "D", "duty": 0.5}, "unknown"),
        ({"points": [{"x": 1, "y": 7}], "color": "D", "duty": 0.5}, "edge"),
        ({"points": [{"x": 7, "y": 8}], "color": "D", "duty": 0.5}, "edge"),
    ],
)
def test_sparkle_configuration_errors_are_specific(params, message):
    asset = make_asset(
        animation=AnimationConfig(
            type="sparkle", frame_count=4, frame_duration_ms=100, params=params
        )
    )
    with pytest.raises(AnimationError, match=message):
        generate_frames(asset)


def test_sparkle_requires_at_least_four_frames():
    asset = sparkle_asset([{"x": 7, "y": 7}], frame_count=2)
    with pytest.raises(AnimationError, match="at least 4"):
        generate_frames(asset)


# ---------------------------------------------------------------------------
# Authored animation
# ---------------------------------------------------------------------------


def test_authored_animation_returns_explicit_frames_in_order():
    asset = make_authored_asset()
    frames = generate_frames(asset)
    assert [(frame.index, frame.name) for frame in frames] == [(0, "rest"), (1, "lean")]
    assert frames[0].grid == asset.frames[0].grid
    assert frames[1].grid == asset.frames[1].grid
    assert frames[0].grid != frames[1].grid


def test_authored_animation_errors_when_frames_are_missing_or_inconsistent():
    no_frames = make_authored_asset(
        frames=(), animation=AnimationConfig(type="authored", frame_count=2, frame_duration_ms=100)
    )
    with pytest.raises(AnimationError, match="requires explicit artwork frames"):
        generate_frames(no_frames)

    mismatch = make_authored_asset(
        animation=AnimationConfig(type="authored", frame_count=3, frame_duration_ms=100)
    )
    with pytest.raises(AnimationError, match="declares frame_count 3"):
        generate_frames(mismatch)


def test_authored_animation_rejects_bad_frame_names_and_shapes():
    from song_sprite_gif.models import AuthoredFrame

    frames = (AuthoredFrame("pose", BASE_GRID), AuthoredFrame("pose", BASE_GRID))
    duplicate = make_authored_asset(frames=frames)
    with pytest.raises(AnimationError, match="duplicated"):
        generate_frames(duplicate)

    blank = make_authored_asset(
        frames=(AuthoredFrame(" ", BASE_GRID), AuthoredFrame("b", BASE_GRID))
    )
    with pytest.raises(AnimationError, match="non-empty name"):
        generate_frames(blank)

    bad_shape = make_authored_asset(
        frames=(AuthoredFrame("a", BASE_GRID), AuthoredFrame("b", BASE_GRID[:-1]))
    )
    with pytest.raises(AnimationError, match="10x10 grid"):
        generate_frames(bad_shape)
