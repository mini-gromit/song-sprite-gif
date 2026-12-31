"""Pytest fixtures shared across the test suite."""

from __future__ import annotations

from pathlib import Path

import pytest

from song_sprite_gif.service import SongSpriteService
from song_sprite_gif.storage import AssetStore

from support import make_asset, make_authored_asset, make_roomy_asset, make_static_asset

REPO_ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def mini_asset():
    return make_asset()


@pytest.fixture
def authored_asset():
    return make_authored_asset()


@pytest.fixture
def static_asset():
    return make_static_asset()


@pytest.fixture
def roomy_asset():
    return make_roomy_asset()


@pytest.fixture
def store(tmp_path):
    return AssetStore(tmp_path / "assets" / "sprites")


@pytest.fixture
def service(store, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    return SongSpriteService(store=store)


@pytest.fixture(scope="session")
def repo_root() -> Path:
    return REPO_ROOT
