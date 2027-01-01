"""Authoring strategies: deterministic templates, AI workflow, and interchangeability."""

from __future__ import annotations

from dataclasses import replace

import pytest

from song_sprite_gif.authoring import (
    AIAssistedAuthoring,
    AuthoringRequest,
    AuthoringStrategy,
    DeterministicAuthoring,
)
from song_sprite_gif.authoring.ai_assisted import workflow_guidance
from song_sprite_gif.context import SongContextResolver
from song_sprite_gif.drawing import PixelCanvas
from song_sprite_gif.errors import AnimationError, AuthoringUnavailableError, DrawingError
from song_sprite_gif.models import (
    SCHEMA_VERSION,
    STRATEGY_AI,
    STRATEGY_DETERMINISTIC,
    AnimationConfig,
    SongInfo,
    SpriteAsset,
)
from song_sprite_gif.planner import FALLBACK_TEMPLATE_ID, plan_deterministic
from song_sprite_gif.quality import assess_quality
from song_sprite_gif.renderer import asset_frames_rgba, render_asset_to_directory
from song_sprite_gif.animation import generate_frames
from song_sprite_gif.templates import TEMPLATE_IDS, build_template, list_templates
from song_sprite_gif.validation import validate_asset

CATALOG_SONGS = [
    ("Never Gonna Give You Up", "Rick Astley"),
    ("Thriller", "Michael Jackson"),
    ("Eye of the Tiger", "Survivor"),
    ("Twinkle Twinkle Little Star", "Traditional"),
    ("Here Comes the Sun", "The Beatles"),
    ("Under the Sea", "Samuel E. Wright"),
    ("Ghostbusters", "Ray Parker Jr."),
]

EXPECTED_TEMPLATES = [
    ("Eye of the Tiger", "Survivor", "tiger", "authored", 16, "high"),
    ("Twinkle Twinkle Little Star", "Traditional", "star", "sparkle", 16, "high"),
    ("Here Comes the Sun", "The Beatles", "sunrise", "authored", 16, "high"),
    ("Under the Sea", "Samuel E. Wright", "fish", "authored", 16, "high"),
    ("Never Gonna Give You Up", "Rick Astley", "dancer", "authored", 16, "medium"),
    ("Ghostbusters", "Ray Parker Jr.", "ghost", "authored", 16, "high"),
]


@pytest.fixture
def resolver():
    return SongContextResolver()


@pytest.fixture
def deterministic():
    return DeterministicAuthoring()


def author_deterministic(resolver, title, artist):
    context = resolver.resolve(title, artist)
    return DeterministicAuthoring().author(AuthoringRequest(context))


# ---------------------------------------------------------------------------
# Deterministic authoring
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("title, artist", CATALOG_SONGS)
def test_deterministic_authoring_produces_valid_quality_assets(resolver, title, artist):
    asset = author_deterministic(resolver, title, artist)
    assert isinstance(asset, SpriteAsset)
    assert asset.schema_version == SCHEMA_VERSION
    assert asset.authoring_strategy == STRATEGY_DETERMINISTIC
    assert asset.song == SongInfo(title, artist)
    assert asset.visual_subject
    assert asset.source_rationale
    assert asset.confidence in {"high", "medium"}
    assert (asset.width, asset.height) == (16, 16)
    if asset.animation.type == "authored":
        assert len(asset.frames) == asset.animation.frame_count >= 2
        assert asset.grid == asset.frames[0].grid
    else:
        assert asset.frames == ()
    assert asset.notes and "Context:" in asset.notes
    assert asset.design is not None
    assert asset.design.subject_category in {
        "character", "animal", "creature", "plant", "object", "vehicle", "food",
        "nature", "celestial", "weather", "place", "environment", "symbol",
    }
    assert asset.design.animation_family
    assert asset.design.primary_motion

    result = validate_asset(asset)
    assert result.is_valid, [issue.message for issue in result.issues]

    quality = assess_quality(asset)
    assert quality.ok, quality.findings
    assert 5 <= quality.opaque_colors <= 12
    assert 0.20 <= quality.occupancy <= 0.80
    assert quality.margins and min(quality.margins.values()) >= 1

    # Verified context facts and creative interpretation are both preserved.
    types = {entry.type for entry in asset.provenance}
    assert types == {"verified", "interpretation"}
    assert any("Wikipedia -" in (entry.source or "") for entry in asset.provenance)


@pytest.mark.parametrize("title, artist, template_id, animation_type, size, confidence", EXPECTED_TEMPLATES)
def test_expected_template_and_animation_for_example_songs(
    resolver, title, artist, template_id, animation_type, size, confidence
):
    plan = plan_deterministic(resolver.resolve(title, artist))
    assert plan.template_id == template_id
    assert plan.animation.type == animation_type
    assert plan.confidence == confidence

    asset = author_deterministic(resolver, title, artist)
    assert (asset.width, asset.height) == (size, size)
    assert asset.animation == plan.animation
    assert asset.animation.frame_count >= 4
    assert asset.animation.frame_duration_ms % 10 == 0
    assert f"'{template_id}' motif" in asset.source_rationale or f"'{template_id}' template" in asset.source_rationale


@pytest.mark.parametrize(
    "title, template_id",
    [
        ("Eye of the Tiger", "tiger"),
        ("Tigers in the Night", "tiger"),
        ("Twinkle Twinkle Little Star", "star"),
        ("Stars in the Sky", "star"),
        ("Here Comes the Sun", "sunrise"),
        ("Walking on Sunshine", "sun"),
        ("Sunrise Avenue", "sunrise"),
        ("Under the Sea", "fish"),
        ("Ocean Eyes", "fish"),
        ("Starfish", "boombox"),  # whole-token matching, not substring matching
        ("Unknown Melody", "boombox"),
        ("Baby Beluga", "whale"),
        ("Tractor Tractor", "tractor"),
        ("Candle in the Wind", "candle"),
        ("Butterfly", "butterfly"),
        ("Follow The Light", "lighthouse"),
        ("Ghostbusters", "ghost"),
        ("Spooky Scary Skeletons", "skeleton"),
        ("Ophelia", "water_lily"),
        ("Mr. Blue Sky", "cloud_sun"),
        ("All Star", "shooting_star"),
    ],
)
def test_planner_matches_literal_title_keywords_only(resolver, title, template_id):
    plan = plan_deterministic(resolver.resolve(title))
    assert plan.template_id == template_id


def test_planner_fallback_is_explicit_and_uses_a_neutral_motif(resolver):
    from song_sprite_gif.planner import FALLBACK_MOTIF_IDS

    plan = plan_deterministic(resolver.resolve("Zzyzx", "Nobody"))
    assert plan.template_id in FALLBACK_MOTIF_IDS
    assert plan.template_id != "note"
    assert plan.matched_keyword is None
    assert plan.confidence == "low"
    assert "No title keyword or curated visual cue matched" in plan.rationale
    assert plan.animation.type == "authored"
    assert plan.concept is not None
    assert plan.concept["animation_family"] == "rhythm" or plan.concept["primary_motion"]


def test_diversity_aware_fallback_considers_recent_profiles(resolver):
    from song_sprite_gif.diversity import profile_for_asset

    context = resolver.resolve("Zzyzx", "Nobody")
    first_plan = plan_deterministic(context)
    assert first_plan.template_id in {"boombox", "disco_ball", "shooting_star", "rainbow"}
    first = DeterministicAuthoring().author(AuthoringRequest(context))
    recent = [profile_for_asset(first)]
    second_plan = plan_deterministic(context, recent)
    assert second_plan.template_id in {"boombox", "disco_ball", "shooting_star", "rainbow"}
    assert second_plan.template_id != first_plan.template_id
    assert second_plan.diversity_penalty >= 0
    # A strong title match is not displaced by recent history.
    titanic_context = resolver.resolve("Eye of the Tiger", "Survivor")
    for _ in range(5):
        recent.append(profile_for_asset(first))
    assert plan_deterministic(titanic_context, recent).template_id == "tiger"


def test_deterministic_authoring_is_reproducible(resolver):
    first = author_deterministic(resolver, "Eye of the Tiger", "Survivor")
    second = author_deterministic(resolver, "Eye of the Tiger", "Survivor")
    assert first == second
    assert first.to_json() == second.to_json()


def test_templates_are_distinct_designs():
    grids = set()
    palettes = set()
    subjects = set()
    for template_id in list_templates():
        artwork = build_template(template_id)
        grids.add((artwork.width, artwork.height, artwork.grid))
        palettes.add(tuple(sorted(artwork.palette.values())))
        subjects.add(artwork.visual_subject)
        assert build_template(template_id) == artwork
    assert len(grids) == len(TEMPLATE_IDS)
    assert len(palettes) == len(TEMPLATE_IDS)
    assert len(subjects) == len(TEMPLATE_IDS)
    assert set(TEMPLATE_IDS) == {"tiger", "star", "sun", "fish", "note"}


def test_unknown_template_is_rejected():
    with pytest.raises(ValueError, match="Unknown deterministic template"):
        build_template("dragon")


def test_deterministic_templates_are_native_16x16_with_authored_actions(resolver):
    tiger = author_deterministic(resolver, "Eye of the Tiger", "Survivor")
    verified = [entry for entry in tiger.provenance if entry.type == "verified"]
    assert any("Rocky III" in entry.note for entry in verified)
    assert not any("Rocky III" in entry.note for entry in tiger.provenance if entry.type != "verified")
    assert (tiger.width, tiger.height) == (16, 16)
    assert tiger.animation.type == "authored"
    assert [frame.name for frame in tiger.frames] == ["glare", "half-blink", "closed", "half-open"]
    assert tiger.animation.effective_durations() == (820, 70, 130, 70)

    star = author_deterministic(resolver, "Twinkle Twinkle Little Star", "Traditional")
    assert (star.width, star.height) == (16, 16)
    assert star.animation.type == "sparkle"
    assert star.frames == ()
    assert len(generate_frames(star)) == 8

    sun = author_deterministic(resolver, "Here Comes the Sun", "The Beatles")
    assert (sun.width, sun.height) == (16, 16)
    assert sun.visual_subject.startswith("Golden sun rising")
    assert sun.animation.type == "authored"
    assert [frame.name for frame in sun.frames] == [
        "first-light", "half-risen", "full-rise", "ray-shimmer", "half-setting",
    ]
    assert sun.animation.effective_durations() == (140, 180, 460, 170, 170)
    assert [frame.duration_ms for frame in generate_frames(sun)] == [140, 180, 460, 170, 170]

    fish = author_deterministic(resolver, "Under the Sea", "Samuel E. Wright")
    assert (fish.width, fish.height) == (16, 16)
    assert fish.animation.type == "authored"
    assert [frame.name for frame in fish.frames] == [
        "tail-center", "tail-up", "tail-center-again", "tail-down",
    ]
    assert fish.animation.effective_durations() == (240, 110, 100, 110)

    fallback = author_deterministic(resolver, "Unknown Melody", "Nobody")
    assert (fallback.width, fallback.height) == (16, 16)
    assert fallback.animation.type == "authored"
    assert fallback.design is not None and fallback.design.primary_motion


def test_all_templates_are_native_16x16_and_every_frame_keeps_safe_margins():
    for template_id in TEMPLATE_IDS:
        artwork = build_template(template_id)
        assert (artwork.width, artwork.height) == (16, 16)
        asset = author_deterministic(SongContextResolver(), *{
            "tiger": ("Eye of the Tiger", "Survivor"),
            "star": ("Twinkle Twinkle Little Star", "Traditional"),
            "sun": ("Here Comes the Sun", "The Beatles"),
            "fish": ("Under the Sea", "Samuel E. Wright"),
            "note": ("Unknown Melody", None),
        }[template_id])
        assert validate_asset(asset).is_valid
        frames = generate_frames(asset)
        assert len(frames) == asset.animation.frame_count
        for frame in frames:
            assert len(frame.grid) == 16 and all(len(row) == 16 for row in frame.grid)
            assert all(ch == "." for ch in frame.grid[0] + frame.grid[-1])
            assert all(row[0] == "." and row[-1] == "." for row in frame.grid)


def test_authoring_strategies_share_one_interface(deterministic):
    assert issubclass(AIAssistedAuthoring, AuthoringStrategy)
    assert issubclass(DeterministicAuthoring, AuthoringStrategy)
    assert deterministic.name == STRATEGY_DETERMINISTIC
    assert AIAssistedAuthoring.name == STRATEGY_AI


# ---------------------------------------------------------------------------
# AI-assisted authoring workflow
# ---------------------------------------------------------------------------


def test_ai_assisted_authoring_refuses_to_pretend_it_can_call_ai(resolver):
    context = resolver.resolve("Never Gonna Give You Up", "Rick Astley")
    strategy = AIAssistedAuthoring()
    with pytest.raises(AuthoringUnavailableError) as excinfo:
        strategy.author(AuthoringRequest(context))
    message = str(excinfo.value)
    assert "performed by the coding agent" in message
    assert "output/staging/never-gonna-give-you-up--rick-astley/sprite.json" in message
    assert "skills/pixel-art-authoring/SKILL.md" in message
    for command in ("context", "validate", "preview", "approve", "generate"):
        assert f"song-sprite {command}" in message
    assert 'No approved sprite exists' not in message


def test_workflow_guidance_includes_artist_flag_only_when_provided():
    with_artist = workflow_guidance("Eye of the Tiger", "Survivor")
    assert '--artist "Survivor"' in with_artist
    without_artist = workflow_guidance("Solo Song")
    assert "--artist" not in without_artist


def test_deterministic_and_ai_assets_render_identically_when_art_matches(resolver, tmp_path):
    deterministic_asset = author_deterministic(resolver, "Eye of the Tiger", "Survivor")
    ai_variant = replace(
        deterministic_asset,
        authoring_strategy=STRATEGY_AI,
        source_rationale="Hypothetical AI-authored version of the same artwork.",
    )
    assert validate_asset(deterministic_asset).is_valid
    assert validate_asset(ai_variant).is_valid
    assert generate_frames(deterministic_asset) == generate_frames(ai_variant)

    det_render = render_asset_to_directory(
        deterministic_asset, tmp_path / "det", asset_id="tiger", scale=8
    )
    ai_render = render_asset_to_directory(ai_variant, tmp_path / "ai", asset_id="tiger", scale=8)
    assert det_render.gif_path.read_bytes() == ai_render.gif_path.read_bytes()
    assert det_render.preview_path.read_bytes() == ai_render.preview_path.read_bytes()
    assert det_render.contact_sheet_path.read_bytes() == ai_render.contact_sheet_path.read_bytes()
    assert det_render.manifest["gif"] == ai_render.manifest["gif"]
    assert det_render.manifest["asset"]["authoring_strategy"] == "deterministic"
    assert ai_render.manifest["asset"]["authoring_strategy"] == "ai_assisted"


def test_switching_strategy_requires_no_downstream_changes(resolver, tmp_path):
    asset = author_deterministic(resolver, "Here Comes the Sun", "The Beatles")
    switched = replace(asset, authoring_strategy=STRATEGY_AI)
    for candidate in (asset, switched):
        assert validate_asset(candidate).is_valid
        frames = generate_frames(candidate)
        assert len(frames) == candidate.animation.frame_count >= 4
        rgba = asset_frames_rgba(candidate, frames)
        assert len(rgba) == len(frames) == 5
        render = render_asset_to_directory(candidate, tmp_path / candidate.authoring_strategy, asset_id="sun")
        assert render.manifest["gif"]["verified"] is True


# ---------------------------------------------------------------------------
# Strict drawing helpers
# ---------------------------------------------------------------------------


def test_drawing_helpers_never_silently_clip():
    canvas = PixelCanvas(8, 8)
    with pytest.raises(DrawingError, match="outside"):
        canvas.set(8, 0, "K")
    with pytest.raises(DrawingError, match="outside"):
        canvas.set(-1, 0, "K")
    with pytest.raises(DrawingError, match="outside"):
        canvas.fill_rect(6, 6, 9, 9, "K")
    with pytest.raises(DrawingError, match="outside"):
        canvas.fill_ellipse(1, 1, 3, 3, "K")
    with pytest.raises(DrawingError, match="outside"):
        canvas.draw_line(0, 0, 9, 0, "K")
    with pytest.raises(DrawingError, match="outside"):
        canvas.fill_polygon([(0, 0), (8, 0), (0, 4)], "K")
    with pytest.raises(DrawingError, match="outside"):
        canvas.stamp(7, 7, ("KK", "KK"), "K")
    with pytest.raises(DrawingError, match="x1 >= x0"):
        canvas.fill_rect(4, 4, 2, 2, "K")
    with pytest.raises(DrawingError, match="three points"):
        canvas.fill_polygon([(1, 1), (2, 2)], "K")
    with pytest.raises(DrawingError, match="positive"):
        PixelCanvas(0, 8)
    assert canvas.rows() == ("........",) * 8


def test_drawing_primitives_render_expected_shapes():
    canvas = PixelCanvas(8, 8)
    canvas.fill_rect(1, 1, 3, 3, "A")
    assert canvas.rows()[:5] == (
        "........",
        ".AAA....",
        ".AAA....",
        ".AAA....",
        "........",
    )
    canvas.stamp(5, 5, ("K.", ".K"), "B")
    assert canvas.get(5, 5) == "B" and canvas.get(6, 5) == "." and canvas.get(6, 6) == "B"
    canvas.erase(1, 1)
    assert canvas.get(1, 1) == "."
    circle = PixelCanvas(7, 7)
    circle.fill_circle(3, 3, 2, "C")
    assert circle.get(3, 3) == "C" and circle.get(1, 3) == "C" and circle.get(0, 0) == "."
