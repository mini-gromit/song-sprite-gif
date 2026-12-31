"""Permanent, reusable approved sprite storage.

Layout: ``<assets_dir>/<asset-id>/sprite.json``. Generated GIFs and previews
never live here. Existing approved assets are never overwritten unless the
caller explicitly passes ``replace=True``.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from .errors import AssetExistsError, AssetNotFoundError, ValidationError
from .models import (
    DEFAULT_MAX_OPAQUE_COLORS,
    SongInfo,
    SpriteAsset,
    normalize_text,
)
from .validation import validate_asset

DEFAULT_ASSETS_DIR = Path("assets/sprites")
SPRITE_FILENAME = "sprite.json"


@dataclass(frozen=True)
class StoredAsset:
    asset: SpriteAsset
    path: Path

    @property
    def asset_id(self) -> str:
        return self.path.parent.name


class AssetStore:
    """Filesystem-backed library of approved sprite assets."""

    def __init__(self, root: str | Path = DEFAULT_ASSETS_DIR) -> None:
        self.root = Path(root)

    def path_for(self, song: SongInfo) -> Path:
        return self.root / song.slug / SPRITE_FILENAME

    def list_assets(self) -> list[StoredAsset]:
        if not self.root.exists():
            return []
        stored: list[StoredAsset] = []
        for path in sorted(self.root.glob(f"*/{SPRITE_FILENAME}")):
            stored.append(StoredAsset(asset=SpriteAsset.load(path), path=path))
        stored.sort(
            key=lambda item: (
                item.asset.song.normalized_title,
                item.asset.song.normalized_artist,
                item.asset_id,
            )
        )
        return stored

    def find(self, song: SongInfo) -> StoredAsset | None:
        if not self.root.exists():
            return None
        wanted = song.key
        matches: list[StoredAsset] = []
        for path in sorted(self.root.glob(f"*/{SPRITE_FILENAME}")):
            asset = SpriteAsset.load(path)
            if _song_key(asset.song) == wanted:
                matches.append(StoredAsset(asset=asset, path=path))
        if not matches:
            return None
        return matches[0]

    def get(self, song: SongInfo) -> StoredAsset:
        found = self.find(song)
        if found is None:
            artist_part = f" by {song.artist}" if song.artist else ""
            raise AssetNotFoundError(
                f"No approved sprite found for '{song.title}'{artist_part} in {self.root}."
            )
        return found

    def save(
        self,
        asset: SpriteAsset,
        *,
        replace: bool = False,
        max_opaque_colors: int = DEFAULT_MAX_OPAQUE_COLORS,
    ) -> Path:
        """Validate and store an approved asset without silent overwrites."""
        result = validate_asset(asset, max_opaque_colors=max_opaque_colors)
        if not result.is_valid:
            raise ValidationError(result.issues)

        path = self.path_for(asset.song)
        if path.exists():
            if not replace:
                raise AssetExistsError(
                    f"Approved asset already exists at '{path}'. It will not be overwritten "
                    "silently; pass replace=True (CLI: --replace) only with explicit permission."
                )
            if not path.is_file():
                raise AssetExistsError(f"Approved asset path '{path}' is not a regular file.")

        path.parent.mkdir(parents=True, exist_ok=True)
        temp_path = path.with_name(path.name + ".tmp")
        temp_path.write_text(asset.to_json(), encoding="utf-8")
        os.replace(temp_path, path)
        return path


def _song_key(song: SongInfo) -> str:
    return f"{normalize_text(song.title)}|{normalize_text(song.artist or '')}"
