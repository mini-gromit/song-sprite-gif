"""M18 programmatic native-grid authoring workflow tests."""

from __future__ import annotations

import json

import pytest
from PIL import Image

from song_sprite_gif.animation import generate_frames
from song_sprite_gif.authoring.base import AuthoringRequest
from song_sprite_gif.authoring.deterministic import DeterministicAuthoring
from song_sprite_gif.context import SongContextResolver
from song_sprite_gif.errors import ContextError, ValidationError
from song_sprite_gif.native_authoring import (
    author_native_sprite,
    authoring_summary,
    render_native_authoring,
)
from song_sprite_gif.quality import assess_quality
from song_sprite_gif.renderer import asset_frames_rgba, verify_gif
from song_sprite_gif.validation import validate_asset

REGRESSION_SONGS = (
    ("Beat It", "Michael Jackson", "guitar"),
    ("Baby Beluga", "Raffi", "whale"),
    ("Mr. Blue Sky", "Electric Light Orchestra", "cloud_sun"),
)


@pytest.mark.parametrize(("title", "artist", "expected_motif"), REGRESSION_SONGS)
def test_native_authoring_resolves_song_authors_four_poses_and_validates(title, artist, expected_motif):
    result = author_native_sprite(title, artist)
    assert result.motif_id == expected_motif
    asset = result.asset
    assert result.validation.is_valid
    assert validate_asset(asset).is_valid
    assert asset.width == 16 and asset.height == 16
    assert asset.authoring_strategy == "deterministic"
    assert asset.animation.type == "authored"
    assert len(asset.frames) == 4
    assert len(result.brief.poses) == 4
    assert result.brief.pose_names == tuple(frame.name for frame in asset.frames)
    assert result.brief.timing_ms == asset.animation.effective_durations()
    assert len({frame.grid for frame in asset.frames}) == 4
    assert asset.song.title == title and asset.song.artist == artist
    assert result.brief.first_glance_read
    assert result.brief.omit_at_16x16
    # Every pose keeps a transparent 1 px border and no raster conversion fields exist.
    for frame in asset.frames:
        assert all(ch == "." for ch in frame.grid[0] + frame.grid[-1])
        assert all(row[0] == "." and row[-1] == "." for row in frame.grid)
    assert "processing" not in json.loads(asset.to_json())
    quality = assess_quality(asset)
    assert quality.native_canvas is True
    assert quality.distinct_frame_count == 4
    assert quality.frame_palette_consistent is True
    summary = authoring_summary(result)
    assert summary["pose_names"] == [frame.name for frame in asset.frames]
    assert summary["validation_valid"] is True
    assert summary["design"]["primary_motion"] == asset.design.primary_motion


def test_native_authoring_is_deterministic_and_renders_verified_gif(tmp_path):
    first = author_native_sprite("Baby Beluga", "Raffi")
    second = author_native_sprite("Baby Beluga", "Raffi")
    assert first.asset.to_json() == second.asset.to_json()
    assert first.brief.to_json() == second.brief.to_json()

    render_a = render_native_authoring(first, tmp_path / "a", scale=8)
    render_b = render_native_authoring(second, tmp_path / "b", scale=8)
    assert render_a.gif_path.read_bytes() == render_b.gif_path.read_bytes()
    assert render_a.preview_path.read_bytes() == render_b.preview_path.read_bytes()
    assert render_a.contact_sheet_path.read_bytes() == render_b.contact_sheet_path.read_bytes()
    manifest = json.loads(render_a.manifest_path.read_text(encoding="utf-8"))
    assert manifest["gif"]["verified"] is True
    assert manifest["gif"]["width"] == 16 and manifest["gif"]["height"] == 16
    assert manifest["gif"]["frame_count"] == 4
    assert manifest["gif"]["loop"] == 0
    assert manifest["gif"]["transparent_index"] == 0
    assert manifest["gif"]["transparent_pixels_verified"] is True
    assert manifest["preview"]["resampling"] == "nearest"

    frames = generate_frames(first.asset)
    verify_gif(
        render_a.gif_path,
        asset_frames_rgba(first.asset, frames),
        [frame.duration_ms for frame in frames],
    )
    with Image.open(render_a.gif_path) as gif:
        assert gif.n_frames == 4
        assert gif.info.get("loop") == 0


def test_native_authoring_keeps_existing_deterministic_authoring_unchanged():
    context = SongContextResolver().resolve("Mr. Blue Sky", "Electric Light Orchestra")
    existing = DeterministicAuthoring().author(AuthoringRequest(context))
    assert len(existing.frames) == 5

    unbounded = author_native_sprite("Mr. Blue Sky", "Electric Light Orchestra", max_poses=None)
    assert unbounded.asset.to_json() == existing.to_json()
    assert unbounded.source_pose_count == 5

    bounded = author_native_sprite("Mr. Blue Sky", "Electric Light Orchestra")
    assert bounded.source_pose_count == 5
    assert len(bounded.asset.frames) == 4
    assert [frame.name for frame in bounded.asset.frames] == [
        frame.name for frame in existing.frames[:4]
    ]
    assert bounded.asset.design.frame_sequence.endswith("-> loop")
    assert "selected the first 4 of 5" in (bounded.asset.notes or "")


def test_native_authoring_rejects_invalid_requests_and_metadata(tmp_path):
    with pytest.raises(ContextError):
        author_native_sprite("   ")
    with pytest.raises(ValueError):
        author_native_sprite("Beat It", max_poses=1)
    with pytest.raises(ValueError):
        author_native_sprite("Beat It", max_poses=True)  # type: ignore[arg-type]
    with pytest.raises(ValidationError):
        author_native_sprite("Beat It", max_opaque_colors=2)
    bad_metadata = tmp_path / "meta.json"
    bad_metadata.write_text("{not json", encoding="utf-8")
    with pytest.raises(ContextError):
        author_native_sprite("Beat It", metadata_path=bad_metadata)


@pytest.mark.parametrize(
    ("title", "artist", "expected_motif"),
    (
        ("Twinkle Twinkle Little Star", "Traditional", "shooting_star"),
        ("Star", None, "shooting_star"),
        ("Note", None, "boombox"),
    ),
)
def test_native_authoring_redirects_legacy_templates_to_authored_motifs(title, artist, expected_motif):
    result = author_native_sprite(title, artist)
    assert result.motif_id == expected_motif
    assert result.asset.animation.type == "authored"
    assert len(result.asset.frames) == 4
    assert result.validation.is_valid
    assert validate_asset(result.asset).is_valid
    assert "no authored frames" in result.plan.rationale

    # Classic deterministic authoring keeps its legacy procedural template behavior.
    context = SongContextResolver().resolve(title, artist)
    legacy = DeterministicAuthoring().author(AuthoringRequest(context))
    assert legacy.animation.type in {"sparkle", "authored"}


@pytest.mark.parametrize(
    ("title", "expected_motif"),
    (
        ("Butterfly", "butterfly"),
        ("Duck", "duck"),
        ("Heart", "heart"),
        ("Tiger", "tiger"),
        ("Fish", "fish"),
        ("Boombox", "boombox"),
    ),
)
def test_native_authoring_supports_ping_pong_authored_motifs(title, expected_motif):
    result = author_native_sprite(title)
    assert result.motif_id == expected_motif
    assert len(result.asset.frames) == 4
    assert result.validation.is_valid
    assert validate_asset(result.asset).is_valid
    grids = [frame.grid for frame in result.asset.frames]
    # Ping-pong motifs may revisit a non-adjacent pose, but every adjacent pair
    # (including the loop seam) differs.
    assert len(set(grids)) >= 2
    for index in range(len(grids)):
        assert grids[index] != grids[(index + 1) % len(grids)]
    brief_names = [pose["name"] for pose in result.brief.to_dict()["poses"]]
    assert brief_names == [frame.name for frame in result.asset.frames]


def test_native_authored_asset_is_lossless_native_grid_not_external_raster(tmp_path):
    from song_sprite_gif.native_grid import classify_artwork_source, SOURCE_KIND_NATIVE_GRID

    result = author_native_sprite("Beat It", "Michael Jackson")
    frames = asset_frames_rgba(result.asset, generate_frames(result.asset))
    for image in frames:
        assert classify_artwork_source(image) == SOURCE_KIND_NATIVE_GRID
    render = render_native_authoring(result, tmp_path / "out", scale=8)
    assert render.gif_path.exists()
    with Image.open(render.preview_path) as preview:
        assert preview.size == (128, 128)
