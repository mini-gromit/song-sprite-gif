"""Technical validation tests: contract rules, artwork integrity, animation safety."""

from __future__ import annotations

import pytest

from song_sprite_gif.models import (
    STRATEGY_DETERMINISTIC,
    AnimationConfig,
    AuthoredFrame,
    SongInfo,
)
from song_sprite_gif.validation import validate_asset

from support import (
    BASE_GRID,
    BASE_PALETTE,
    grid_from_pixels,
    make_asset,
    make_authored_asset,
    make_roomy_asset,
    make_static_asset,
    shift_grid,
)


def codes_of(asset, **kwargs):
    return validate_asset(asset, **kwargs).codes()


def test_valid_assets_of_every_animation_kind_pass():
    for asset in (make_asset(), make_authored_asset(), make_static_asset(), make_roomy_asset()):
        result = validate_asset(asset)
        assert result.is_valid, [issue.message for issue in result.issues]
        assert result.errors == []
        assert result.codes() == set()


def test_both_authoring_strategies_are_technically_valid():
    ai = make_asset()
    deterministic = make_asset(authoring_strategy=STRATEGY_DETERMINISTIC)
    assert validate_asset(ai).is_valid
    assert validate_asset(deterministic).is_valid


def test_unsupported_schema_version_is_rejected():
    result = validate_asset(make_asset(schema_version="0.9"))
    assert "unsupported_schema_version" in result.codes()
    assert "Supported: 1.0, 1.1" in result.issues[0].message


def test_legacy_1_0_assets_remain_valid_alongside_1_1_assets():
    legacy = make_asset(schema_version="1.0")
    current = make_asset(schema_version="1.1")
    assert validate_asset(legacy).is_valid
    assert validate_asset(current).is_valid


def test_per_frame_durations_are_validated():
    base = make_authored_asset().animation
    assert base.frame_durations_ms == ()
    valid = make_authored_asset(
        animation=AnimationConfig(
            type="authored",
            frame_count=2,
            frame_duration_ms=120,
            params={},
            frame_durations_ms=(700, 70),
        )
    )
    assert validate_asset(valid).is_valid

    for bad_durations in ((100,), (100, 120, 140), (100, 95), (100, 10), (100, 70_000), (100, True)):
        candidate = make_authored_asset(
            animation=AnimationConfig(
                type="authored",
                frame_count=2,
                frame_duration_ms=120,
                params={},
                frame_durations_ms=bad_durations,
            )
        )
        result = validate_asset(candidate)
        assert "animation" in result.codes(), bad_durations
        issue = next(issue for issue in result.issues if issue.code == "animation")
        assert "frame_durations_ms" in issue.message


@pytest.mark.parametrize(
    "changes, code",
    [
        ({"authoring_strategy": "human"}, "invalid_strategy"),
        ({"confidence": "certain"}, "invalid_confidence"),
        ({"song": SongInfo("   ", "Artist")}, "missing_title"),
        ({"song": SongInfo("Title", "   ")}, "empty_artist"),
        ({"visual_subject": "  "}, "missing_subject"),
        ({"source_rationale": ""}, "missing_rationale"),
    ],
)
def test_metadata_fields_are_validated(changes, code):
    assert code in codes_of(make_asset(**changes))


@pytest.mark.parametrize(
    "changes",
    [{"width": 4}, {"height": 4}, {"width": 200}, {"height": 300}, {"width": True}, {"height": "10"}],
)
def test_canvas_dimensions_are_bounded_integers(changes):
    assert "canvas" in codes_of(make_asset(**changes))


@pytest.mark.parametrize(
    "grid",
    [
        BASE_GRID[:-1],
        BASE_GRID + ("..........",),
        tuple(row[:-1] for row in BASE_GRID),
        ("..........",) * 9 + ("....",),
    ],
)
def test_grid_shape_must_match_canvas(grid):
    result = validate_asset(make_asset(grid=grid))
    assert "grid_shape" in result.codes()
    assert any(issue.location.startswith("grid") for issue in result.issues)


def test_unknown_pixel_key_is_reported_with_location():
    grid = list(BASE_GRID)
    grid[3] = "..KAXAK..."
    result = validate_asset(make_asset(grid=tuple(grid)))
    issues = [issue for issue in result.issues if issue.code == "unknown_pixel_key"]
    assert issues
    assert "X" in issues[0].message
    assert issues[0].location == "grid[3]"


def test_no_transparent_background_is_rejected():
    result = validate_asset(make_asset(grid=("K" * 10,) * 10))
    assert "no_transparent_background" in result.codes()
    assert "edge_touch" in result.codes()


def test_empty_artwork_is_rejected():
    result = validate_asset(make_asset(grid=("." * 10,) * 10))
    assert "empty_artwork" in result.codes()


def test_opaque_pixels_on_canvas_edge_are_rejected():
    result = validate_asset(make_asset(grid=shift_grid(BASE_GRID, -2, 0, 10, 10)))
    assert "edge_touch" in result.codes()
    edge = next(issue for issue in result.issues if issue.code == "edge_touch")
    assert "1px transparent margin" in edge.message
    assert "(0, 2)" in edge.message


def test_alpha_in_palette_must_be_fully_opaque():
    palette = dict(BASE_PALETTE)
    palette["K"] = (30, 30, 46, 200)
    result = validate_asset(make_asset(palette=palette))
    assert "palette_alpha" in result.codes()
    issue = next(issue for issue in result.issues if issue.code == "palette_alpha")
    assert "use '.' for transparent pixels" in issue.message


def test_palette_channels_must_be_byte_values():
    palette = dict(BASE_PALETTE)
    palette["K"] = (300, -1, 0, 255)
    assert "palette_channel" in codes_of(make_asset(palette=palette))


@pytest.mark.parametrize("bad_key", [".", "AB", " ", "\n"])
def test_palette_keys_must_be_single_visible_non_dot_characters(bad_key):
    palette = dict(BASE_PALETTE)
    palette[bad_key] = (1, 2, 3, 255)
    result = validate_asset(make_asset(palette=palette))
    assert "invalid_palette_key" in result.codes()


def test_empty_and_oversized_palettes_are_rejected():
    empty = validate_asset(make_asset(palette={}))
    assert "palette_empty" in empty.codes()

    palette = dict(BASE_PALETTE)
    index = 0
    while len(palette) < 256:
        palette[chr(0x100 + index)] = (index % 256, 0, 0, 255)
        index += 1
    oversized = validate_asset(make_asset(palette=palette))
    assert "palette_size" in oversized.codes()


@pytest.mark.parametrize(
    "changes, expected_codes",
    [
        ({"grid": BASE_GRID[:-1]}, {"grid_shape"}),
        ({"grid": ("." * 10,) * 10}, {"empty_artwork"}),
        (
            {"grid": shift_grid(BASE_GRID, -2, 0, 10, 10)},
            {"edge_touch"},
        ),
    ],
)
def test_structural_errors_are_clear(changes, expected_codes):
    result = validate_asset(make_asset(**changes))
    assert not result.is_valid
    assert expected_codes <= result.codes()


def test_color_limit_counts_distinct_opaque_colors():
    asset = make_asset()
    assert validate_asset(asset, max_opaque_colors=5).is_valid
    result = validate_asset(asset, max_opaque_colors=4)
    issue = next(issue for issue in result.issues if issue.code == "color_limit")
    assert "5 opaque colors" in issue.message
    assert "limit of 4" in issue.message


def test_unused_palette_entries_do_not_count_toward_color_limit():
    palette = dict(BASE_PALETTE)
    palette["Z"] = (1, 2, 3, 255)
    palette["Y"] = (4, 5, 6, 255)
    assert validate_asset(make_asset(palette=palette), max_opaque_colors=5).is_valid


def test_duplicate_palette_colors_count_as_one_opaque_color():
    palette = dict(BASE_PALETTE)
    palette["E"] = palette["K"]
    grid = list(BASE_GRID)
    grid[3] = "..KAEAK..."  # E references the same RGBA as K
    result = validate_asset(make_asset(palette=palette, grid=tuple(grid)), max_opaque_colors=5)
    assert result.is_valid


def test_invalid_max_color_arguments_raise_value_error(mini_asset):
    for bad in (0, 256, -1, True, "5"):
        with pytest.raises(ValueError):
            validate_asset(mini_asset, max_opaque_colors=bad)  # type: ignore[arg-type]


# ---------------------------------------------------------------------------
# Authored animation validation
# ---------------------------------------------------------------------------


def test_authored_frame_name_must_not_be_empty():
    frames = (
        AuthoredFrame("rest", BASE_GRID),
        AuthoredFrame("   ", shift_grid(BASE_GRID, 1, 0, 10, 10)),
    )
    result = validate_asset(make_authored_asset(frames=frames))
    assert "frame_name" in result.codes()


def test_authored_frame_names_must_be_unique():
    frames = (
        AuthoredFrame("idle", BASE_GRID),
        AuthoredFrame("idle", shift_grid(BASE_GRID, 1, 0, 10, 10)),
    )
    result = validate_asset(make_authored_asset(frames=frames))
    issue = next(issue for issue in result.issues if issue.code == "animation")
    assert "duplicated" in issue.message


def test_authored_frame_count_must_match_frame_list():
    result = validate_asset(
        make_authored_asset(
            animation=AnimationConfig(type="authored", frame_count=3, frame_duration_ms=120)
        )
    )
    issue = next(issue for issue in result.issues if issue.code == "animation")
    assert "frame_count 3" in issue.message and "2 authored frames" in issue.message


def test_authored_animation_requires_frames_and_at_least_two():
    missing = validate_asset(
        make_authored_asset(
            frames=(), animation=AnimationConfig(type="authored", frame_count=2, frame_duration_ms=120)
        )
    )
    assert "animation" in missing.codes()
    single = validate_asset(
        make_authored_asset(
            frames=(AuthoredFrame("only", BASE_GRID),),
            animation=AnimationConfig(type="authored", frame_count=1, frame_duration_ms=120),
        )
    )
    assert "animation" in single.codes()


@pytest.mark.parametrize(
    "bad_frame, code",
    [
        (shift_grid(BASE_GRID, 1, 0, 10, 10)[:-1], "grid_shape"),
        (shift_grid(BASE_GRID, -3, 0, 10, 10), "edge_touch"),
        (("." * 10,) * 10, "empty_artwork"),
        (tuple("K" * 10 for _ in range(10)), "no_transparent_background"),
        (
            tuple(row.replace("A", "X") for row in shift_grid(BASE_GRID, 1, 0, 10, 10)),
            "unknown_pixel_key",
        ),
    ],
)
def test_authored_frames_follow_the_same_rules_as_static_artwork(bad_frame, code):
    frames = (AuthoredFrame("rest", BASE_GRID), AuthoredFrame("bad", bad_frame))
    result = validate_asset(make_authored_asset(frames=frames))
    assert code in result.codes()
    assert any(issue.location.startswith("frames[1]") for issue in result.issues)


def test_authored_frame_colors_count_toward_the_limit():
    palette = dict(BASE_PALETTE)
    palette["E"] = (10, 210, 10, 255)
    palette["F"] = (210, 10, 210, 255)
    # Build the extra colors inside the shifted badge.
    second_grid = grid_from_pixels(
        10,
        10,
        {
            **{
                (x, y): ch
                for y, row in enumerate(shift_grid(BASE_GRID, 1, 0, 10, 10))
                for x, ch in enumerate(row)
                if ch != "."
            },
            (3, 3): "E",
            (4, 3): "F",
        },
    )
    frames = (AuthoredFrame("rest", BASE_GRID), AuthoredFrame("extra", second_grid))
    result = validate_asset(make_authored_asset(palette=palette, frames=frames), max_opaque_colors=5)
    assert "color_limit" in result.codes()


def test_authored_frames_are_not_allowed_for_procedural_animations():
    result = validate_asset(make_asset(frames=(AuthoredFrame("pose", BASE_GRID),)))
    assert "unexpected_frames" in result.codes()


# ---------------------------------------------------------------------------
# Animation compatibility and clipping
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "animation, params, frame_count, duration",
    [
        ("zoom", {}, 4, 100),
        ("bob", {"amplitude": 0}, 4, 100),
        ("bob", {"amplitude": 3}, 4, 100),
        ("bob", {"amplitude": True}, 4, 100),
        ("bob", {"amplitude": 1, "speed": 2}, 4, 100),
        ("bob", {"amplitude": 1}, 2, 100),
        ("bob", {"amplitude": 1}, 4, 95),
        ("bob", {"amplitude": 1}, 4, 10),
        ("bob", {"amplitude": 1}, 4, 70_000),
        ("bob", {"amplitude": 1}, 0, 100),
        ("bob", {"amplitude": 1}, 65, 100),
        ("sway", {"amplitude": 3}, 8, 100),
        ("pulse", {"amount_percent": 0}, 8, 100),
        ("pulse", {"amount_percent": 26}, 4, 100),
        ("pulse", {"amount_percent": 6}, 2, 100),
        ("pulse", {"amount_percent": 6}, 4, 105),
        ("sparkle", {"points": [{"x": 7, "y": 7}], "color": "Z", "duty": 0.5}, 4, 100),
        ("sparkle", {"points": [{"x": 1, "y": 7}], "color": "D", "duty": 0.5}, 4, 100),
        ("sparkle", {"points": [{"x": 8, "y": 4}], "color": "D", "duty": 0.5}, 4, 100),
        ("sparkle", {"points": [], "color": "D", "duty": 0.5}, 4, 100),
        ("sparkle", {"points": [{"x": 7, "y": 7}], "color": "D", "duty": 0}, 4, 100),
        (
            "sparkle",
            {"points": [{"x": 7, "y": 7, "size": 3}], "color": "D", "duty": 0.5},
            4,
            100,
        ),
        (
            "sparkle",
            {"points": [{"x": 7, "y": 7}], "color": "D", "duty": 0.5, "extra": 1},
            4,
            100,
        ),
        ("none", {}, 2, 100),
        ("none", {"amplitude": 1}, 1, 100),
    ],
)
def test_invalid_animation_configuration_is_reported(animation, params, frame_count, duration):
    asset = make_asset(
        animation=AnimationConfig(
            type=animation,
            frame_count=frame_count,
            frame_duration_ms=duration,
            params=params,
        )
    )
    result = validate_asset(asset)
    assert not result.is_valid
    assert "animation" in result.codes()
    assert all(issue.location == "animation" for issue in result.issues if issue.code == "animation")


def test_clipping_message_explains_margin_and_parameter():
    asset = make_asset(
        animation=AnimationConfig(
            type="bob", frame_count=4, frame_duration_ms=100, params={"amplitude": 3}
        )
    )
    issue = next(issue for issue in validate_asset(asset).issues if issue.code == "animation")
    assert "amplitude 3" in issue.message
    assert "canvas edge" in issue.message
    assert "transparent margin" in issue.message


def test_validation_collects_multiple_independent_issues():
    result = validate_asset(
        make_asset(
            confidence="maybe",
            grid=shift_grid(BASE_GRID, -2, 0, 10, 10),
            animation=AnimationConfig(
                type="bob", frame_count=4, frame_duration_ms=95, params={"amplitude": 1}
            ),
        )
    )
    assert {"invalid_confidence", "edge_touch"} <= result.codes()
    assert len(result.errors) >= 2
