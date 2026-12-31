"""Repository-level integration tests for the approved example song collection."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from PIL import Image

from song_sprite_gif.animation import generate_frames
from song_sprite_gif.authoring import AuthoringRequest, DeterministicAuthoring
from song_sprite_gif.context import SongContextResolver
from song_sprite_gif.models import SongInfo
from song_sprite_gif.quality import assess_quality
from song_sprite_gif.service import SongSpriteService
from song_sprite_gif.storage import AssetStore
from song_sprite_gif.validation import validate_asset

REPO_ROOT = Path(__file__).resolve().parents[1]
SPRITES_DIR = REPO_ROOT / "assets" / "sprites"


@pytest.fixture(scope="module")
def stored_assets():
    return AssetStore(SPRITES_DIR).list_assets()


def by_id(stored_assets):
    return {item.asset_id: item.asset for item in stored_assets}


def test_repository_contains_varied_approved_examples(stored_assets):
    assert len(stored_assets) == 7
    strategies = {item.asset.authoring_strategy for item in stored_assets}
    assert strategies == {"ai_assisted", "deterministic"}
    assert sum(1 for item in stored_assets if item.asset.authoring_strategy == "ai_assisted") == 3
    assert sum(1 for item in stored_assets if item.asset.authoring_strategy == "deterministic") == 4

    animation_types = {item.asset.animation.type for item in stored_assets}
    assert {"authored", "bob", "sway", "sparkle", "pulse"} <= animation_types
    sizes = {(item.asset.width, item.asset.height) for item in stored_assets}
    assert {(32, 32), (16, 16)} <= sizes

    for item in stored_assets:
        asset = item.asset
        result = validate_asset(asset)
        assert result.is_valid, [issue.message for issue in result.issues]
        quality = assess_quality(asset)
        assert quality.ok, quality.findings

        assert asset.schema_version == "1.0"
        assert asset.song.title and asset.song.artist
        assert 5 <= quality.opaque_colors <= 12
        assert 0.20 <= quality.occupancy <= 0.80
        assert asset.visual_subject and asset.source_rationale
        provenance_types = {entry.type for entry in asset.provenance}
        assert provenance_types == {"verified", "interpretation"}
        assert any(entry.source for entry in asset.provenance if entry.type == "verified")

        # Approved artwork is stored permanently and alone: no GIFs or previews.
        assert item.path.parent.name == item.asset_id
        assert sorted(path.name for path in item.path.parent.iterdir()) == ["sprite.json"]


def test_ai_assisted_examples_are_real_authored_sprites(stored_assets):
    assets = by_id(stored_assets)
    never = assets["never-gonna-give-you-up--rick-astley"]
    thriller = assets["thriller--michael-jackson"]
    ghost = assets["ghostbusters--ray-parker-jr"]

    for asset in (never, thriller, ghost):
        assert asset.authoring_strategy == "ai_assisted"
        assert (asset.width, asset.height) == (32, 32)
        assert "AI-assisted" in (asset.notes or "")
        assert asset.animation.frame_count >= 4

    assert never.animation.type == "bob"
    assert "crooner" in never.visual_subject.lower()
    assert "microphone" in never.visual_subject.lower()

    assert ghost.animation.type == "bob"
    assert "ghost" in ghost.visual_subject.lower()

    # Explicit multi-frame authored animation with distinct full-canvas poses.
    assert thriller.animation.type == "authored"
    assert thriller.animation.frame_count == 4
    assert [frame.name for frame in thriller.frames] == [
        "sway-left",
        "claws-up",
        "sway-right",
        "groove",
    ]
    assert thriller.grid == thriller.frames[-1].grid  # resting pose is canonical base
    grids = [frame.grid for frame in thriller.frames]
    assert len(set(grids)) == 4
    for frame in thriller.frames:
        assert len(frame.grid) == 32 and all(len(row) == 32 for row in frame.grid)
    # The dance moves the upper body and head left and right.
    assert any(row.count("Y") == 4 for row in grids[0])
    for index, (left, right) in enumerate(zip(grids[0], grids[2])):
        if left != right:
            break
    else:  # pragma: no cover - would mean the sway poses are identical
        pytest.fail("sway-left and sway-right frames should differ")


def test_deterministic_examples_match_reproducible_template_output(stored_assets):
    resolver = SongContextResolver()
    authoring = DeterministicAuthoring()
    deterministic_assets = [
        item.asset for item in stored_assets if item.asset.authoring_strategy == "deterministic"
    ]
    assert len(deterministic_assets) == 4
    for asset in deterministic_assets:
        context = resolver.resolve(asset.song.title, asset.song.artist)
        regenerated = authoring.author(AuthoringRequest(context))
        assert regenerated.authoring_strategy == "deterministic"
        assert regenerated.palette == asset.palette
        assert regenerated.grid == asset.grid
        assert regenerated.animation == asset.animation
        assert regenerated.visual_subject == asset.visual_subject
        assert regenerated.source_rationale == asset.source_rationale
        assert regenerated.notes == asset.notes


def test_example_song_fixture_lists_approved_songs(stored_assets):
    songs = json.loads((REPO_ROOT / "fixtures" / "example_songs.json").read_text(encoding="utf-8"))
    assert len(songs) == 7
    approved_keys = {item.asset.song.key for item in stored_assets}
    for entry in songs:
        key = SongInfo(entry["title"], entry.get("artist")).key
        assert key in approved_keys
    assert len({SongInfo(entry["title"], entry.get("artist")).key for entry in songs}) == 7


def test_all_approved_examples_reuse_and_render_deterministically(stored_assets, tmp_path):
    service = SongSpriteService(store=AssetStore(SPRITES_DIR))
    out_root = tmp_path / "examples_out"

    for item in stored_assets:
        asset = item.asset
        first = service.generate(asset.song.title, asset.song.artist, out_root=out_root)
        assert first.reused is True
        assert first.asset == asset
        assert first.asset_id == item.asset_id
        assert first.stored_path == item.path
        manifest = first.render.manifest
        assert manifest["asset_reused"] is True
        assert manifest["asset"]["authoring_strategy"] == asset.authoring_strategy
        assert manifest["gif"]["verified"] is True
        assert manifest["gif"]["frame_count"] == asset.animation.frame_count
        assert manifest["gif"]["frame_duration_ms"] == asset.animation.frame_duration_ms
        assert manifest["gif"]["width"] == asset.width
        assert manifest["gif"]["height"] == asset.height
        assert manifest["quality"]["findings"] == []

        with Image.open(first.render.gif_path) as image:
            assert image.size == (asset.width, asset.height)
            assert image.n_frames == asset.animation.frame_count
            assert image.info["loop"] == 0
            image.seek(0)
            assert image.info["transparency"] == 0
            for index in range(image.n_frames):
                image.seek(index)
                assert image.info["duration"] == asset.animation.frame_duration_ms
                assert image.disposal_method == 2
                alphas = image.convert("RGBA").tobytes()[3::4]
                assert 0 in alphas and 255 in alphas

        with Image.open(first.render.preview_path) as preview:
            assert preview.size == (asset.width * 8, asset.height * 8)

        gif_bytes = first.render.gif_path.read_bytes()
        preview_bytes = first.render.preview_path.read_bytes()
        sheet_bytes = first.render.contact_sheet_path.read_bytes()
        manifest_bytes = first.render.manifest_path.read_bytes()

        second = service.generate(asset.song.title, asset.song.artist, out_root=out_root)
        assert second.reused is True
        assert second.render.gif_path.read_bytes() == gif_bytes
        assert second.render.preview_path.read_bytes() == preview_bytes
        assert second.render.contact_sheet_path.read_bytes() == sheet_bytes
        assert second.render.manifest_path.read_bytes() == manifest_bytes

        # Rendering the same approved asset really is independent of strategy.
        assert asset.authoring_strategy in {"ai_assisted", "deterministic"}
        frames = generate_frames(asset)
        assert [frame.index for frame in frames] == list(range(asset.animation.frame_count))
