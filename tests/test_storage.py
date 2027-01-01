"""Approved asset storage, lookup, reuse, and overwrite-protection tests."""

from __future__ import annotations

from dataclasses import replace

import pytest

from song_sprite_gif.errors import AssetExistsError, AssetNotFoundError, ContractError, ValidationError
from song_sprite_gif.models import SongInfo
from song_sprite_gif.storage import AssetStore

from support import make_asset


def test_save_find_load_and_list_round_trip(store, mini_asset):
    assert store.list_assets() == []
    assert store.find(mini_asset.song) is None

    path = store.save(mini_asset)
    assert path == store.root / "mini-song--test-artist" / "sprite.json"
    assert path.read_text(encoding="utf-8") == mini_asset.to_json()

    # Only the sprite JSON is stored permanently; previews and GIFs live elsewhere.
    assert sorted(p.name for p in path.parent.iterdir()) == ["sprite.json"]

    for query in (
        SongInfo("Mini Song", "Test Artist"),
        SongInfo("  mini   song! ", "TEST ARTIST"),
    ):
        found = store.find(query)
        assert found is not None
        assert found.asset == mini_asset
        assert found.path == path
        assert found.asset_id == "mini-song--test-artist"
        assert store.get(query) == found

    listed = store.list_assets()
    assert len(listed) == 1
    assert listed[0].asset == mini_asset
    assert listed[0].path == path


def test_artist_is_part_of_song_identity(store, mini_asset):
    store.save(mini_asset)
    assert store.find(SongInfo("Mini Song")) is None
    assert store.find(SongInfo("Mini Song", "Someone Else")) is None
    with pytest.raises(AssetNotFoundError) as excinfo:
        store.get(SongInfo("Mini Song"))
    assert "No approved sprite found for 'Mini Song'" in str(excinfo.value)


def test_find_returns_none_for_unknown_song_and_missing_root(tmp_path, mini_asset):
    store = AssetStore(tmp_path / "does-not-exist")
    assert store.find(mini_asset.song) is None
    assert store.list_assets() == []


def test_save_never_overwrites_an_approved_asset_without_explicit_permission(store, mini_asset):
    path = store.save(mini_asset)
    original_text = path.read_text(encoding="utf-8")

    changed = replace(
        mini_asset,
        visual_subject="A completely different badge",
        source_rationale="Revised design that must not silently replace the approved one.",
        notes="Revised fixture.",
    )
    with pytest.raises(AssetExistsError) as excinfo:
        store.save(changed)
    message = str(excinfo.value)
    assert "already exists" in message
    assert "--replace" in message
    assert path.read_text(encoding="utf-8") == original_text
    assert store.get(mini_asset.song).asset == mini_asset

    # Explicit permission replaces the asset and leaves no temporary file behind.
    returned = store.save(changed, replace=True)
    assert returned == path
    assert path.read_text(encoding="utf-8") == changed.to_json()
    assert store.get(mini_asset.song).asset == changed
    assert sorted(p.name for p in path.parent.iterdir()) == ["sprite.json"]


def test_strategy_switch_cannot_overwrite_approved_artwork(store, mini_asset):
    store.save(mini_asset)
    deterministic_version = replace(mini_asset, authoring_strategy="deterministic")
    with pytest.raises(AssetExistsError):
        store.save(deterministic_version)
    assert store.get(mini_asset.song).asset.authoring_strategy == "ai_assisted"


def test_invalid_assets_are_never_stored(store, mini_asset):
    invalid = replace(mini_asset, confidence="certain")
    with pytest.raises(ValidationError) as excinfo:
        store.save(invalid)
    assert any(issue.code == "invalid_confidence" for issue in excinfo.value.issues)
    assert store.find(mini_asset.song) is None
    assert not store.root.exists() or store.list_assets() == []

    with pytest.raises(ValidationError) as excinfo:
        store.save(mini_asset, max_opaque_colors=4)
    assert any(issue.code == "color_limit" for issue in excinfo.value.issues)
    assert store.find(mini_asset.song) is None


def test_distinct_song_identities_with_colliding_slug_are_stored_separately(store):
    accent = make_asset(song=SongInfo("Café", "Artist"))
    plain = make_asset(song=SongInfo("Cafe", "Artist"))
    assert accent.song.slug == plain.song.slug == "cafe--artist"

    first_path = store.save(accent)
    second_path = store.save(plain)  # must not conflict with or overwrite the first song
    assert first_path == store.root / "cafe--artist" / "sprite.json"
    assert second_path != first_path
    assert second_path.parent.name.startswith("cafe--artist--")
    assert store.find(accent.song).path == first_path
    assert store.find(plain.song).path == second_path
    assert store.find(accent.song).asset == accent
    assert store.find(plain.song).asset == plain

    # Explicit replace targets only its own song identity, never the other one.
    accent_v2 = replace(accent, notes="Second approved revision")
    assert store.save(accent_v2, replace=True) == first_path
    assert store.find(accent.song).asset == accent_v2
    assert store.find(plain.song).asset == plain
    assert sorted(p.name for p in first_path.parent.iterdir()) == ["sprite.json"]


def test_list_assets_is_sorted_by_song_identity(store):
    zulu = make_asset(song=SongInfo("Zulu Nights", "Zed"))
    alpha = make_asset(song=SongInfo("alpha Song", "Beta"))
    middle = make_asset(song=SongInfo("Middle", "Artist"))
    for asset in (zulu, alpha, middle):
        store.save(asset)

    listed = store.list_assets()
    assert [item.asset.song.title for item in listed] == ["alpha Song", "Middle", "Zulu Nights"]
    assert [item.asset_id for item in listed] == [
        "alpha-song--beta",
        "middle--artist",
        "zulu-nights--zed",
    ]


def test_corrupt_stored_asset_is_reported_not_silently_skipped(store, mini_asset):
    bad_dir = store.root / "broken" / "sprite.json"
    bad_dir.parent.mkdir(parents=True)
    bad_dir.write_text("{not json", encoding="utf-8")

    with pytest.raises(ContractError):
        store.list_assets()
    with pytest.raises(ContractError):
        store.find(mini_asset.song)
