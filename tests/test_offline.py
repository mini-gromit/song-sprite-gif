"""Offline operation: the whole pipeline must work with networking disabled."""

from __future__ import annotations

import json
import socket

import pytest

from song_sprite_gif.errors import AuthoringUnavailableError
from song_sprite_gif.models import STRATEGY_AI, STRATEGY_DETERMINISTIC
from song_sprite_gif.service import SongSpriteService
from song_sprite_gif.storage import AssetStore


def block_network(monkeypatch):
    def blocked(*args, **kwargs):
        raise AssertionError("network access was attempted")

    monkeypatch.setattr(socket, "socket", blocked)
    monkeypatch.setattr(socket, "create_connection", blocked)
    monkeypatch.setattr(socket, "getaddrinfo", blocked)


def test_context_authoring_rendering_and_batch_work_offline(monkeypatch, tmp_path):
    block_network(monkeypatch)
    store = AssetStore(tmp_path / "sprites")
    service = SongSpriteService(store=store)

    context = service.resolve_context("Never Gonna Give You Up", "Rick Astley")
    assert context.verified_associations
    assert context.catalog_match is True

    staged = service.author(
        "Eye of the Tiger",
        "Survivor",
        strategy=STRATEGY_DETERMINISTIC,
        out_path=tmp_path / "staging" / "tiger" / "sprite.json",
    )
    preview = service.preview_file(staged.path, out_dir=tmp_path / "previews")
    assert preview.preview_path.is_file()
    stored = service.approve(staged.path)
    assert stored.path.is_file()

    generated = service.generate("Eye of the Tiger", "Survivor", out_root=tmp_path / "out")
    assert generated.reused is True
    assert generated.render.manifest["gif"]["verified"] is True
    assert generated.render.gif_path.is_file()

    songs = tmp_path / "songs.json"
    songs.write_text(
        json.dumps(
            [
                {"title": "Here Comes the Sun", "artist": "The Beatles"},
                {"title": "Twinkle Twinkle Little Star", "artist": "Traditional"},
            ]
        ),
        encoding="utf-8",
    )
    batch = service.batch(
        songs, strategy=STRATEGY_DETERMINISTIC, out_root=tmp_path / "batch", scale=4
    )
    assert batch.succeeded == 2 and batch.failed == 0
    assert batch.manifest_path.is_file()


def test_missing_ai_asset_fails_with_guidance_offline(monkeypatch, tmp_path):
    block_network(monkeypatch)
    service = SongSpriteService(store=AssetStore(tmp_path / "sprites"))
    with pytest.raises(AuthoringUnavailableError, match="song-sprite context"):
        service.generate("Unknown Song", "Unknown Artist", strategy=STRATEGY_AI)
