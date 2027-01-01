"""Application service: orchestrates context, authoring, storage, and rendering."""

from __future__ import annotations

import json
import os
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .animation import generate_frames
from .authoring import AIAssistedAuthoring, AuthoringRequest, DeterministicAuthoring
from .authoring.ai_assisted import workflow_guidance
from .context import SongContext, SongContextResolver
from .diversity import AnimationProfile
from .errors import (
    AuthoringUnavailableError,
    BatchError,
    ContextError,
    SongSpriteError,
    ValidationError,
)
from .models import (
    AUTHORING_STRATEGIES,
    DEFAULT_MAX_OPAQUE_COLORS,
    STRATEGY_AI,
    STRATEGY_DETERMINISTIC,
    SongInfo,
    SpriteAsset,
)
from .quality import QualityReport, assess_quality
from .renderer import (
    DEFAULT_PREVIEW_SCALE,
    RenderResult,
    asset_frames_rgba,
    check_scale,
    render_asset_to_directory,
    write_contact_sheet_png,
    write_gif,
    write_preview_png,
)
from .storage import AssetStore, StoredAsset
from .validation import validate_asset

DEFAULT_STAGING_ROOT = Path("output/staging")
DEFAULT_PREVIEW_ROOT = Path("output/previews")
DEFAULT_OUTPUT_ROOT = Path("output")
PREVIEW_SCALE = DEFAULT_PREVIEW_SCALE


@dataclass(frozen=True)
class StagedAuthoring:
    """Result of writing a deterministic authored asset to a staging path."""

    path: Path
    asset: SpriteAsset
    quality: QualityReport


@dataclass(frozen=True)
class PreviewResult:
    asset: SpriteAsset
    quality: QualityReport
    out_dir: Path
    preview_path: Path
    contact_sheet_path: Path
    frame_count: int
    frame_duration_ms: int
    frame_durations_ms: tuple[int, ...]
    gif_path: Path | None = None


@dataclass(frozen=True)
class GenerationResult:
    asset: SpriteAsset
    asset_id: str
    reused: bool
    stored_path: Path
    render: RenderResult


@dataclass(frozen=True)
class BatchEntryResult:
    title: str
    artist: str | None
    status: str
    asset_id: str | None = None
    reused: bool | None = None
    output_dir: str | None = None
    gif: str | None = None
    preview: str | None = None
    frames_preview: str | None = None
    manifest: str | None = None
    error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "title": self.title,
            "artist": self.artist,
            "status": self.status,
            "asset_id": self.asset_id,
            "reused": self.reused,
            "output_dir": self.output_dir,
            "gif": self.gif,
            "preview": self.preview,
            "frames_preview": self.frames_preview,
            "manifest": self.manifest,
            "error": self.error,
        }


@dataclass(frozen=True)
class BatchResult:
    manifest_path: Path
    entries: tuple[BatchEntryResult, ...]
    strategy: str

    @property
    def succeeded(self) -> int:
        return sum(1 for entry in self.entries if entry.status == "ok")

    @property
    def failed(self) -> int:
        return sum(1 for entry in self.entries if entry.status != "ok")


class SongSpriteService:
    """High-level operations used by the CLI and tests."""

    def __init__(
        self,
        *,
        store: AssetStore | None = None,
        resolver: SongContextResolver | None = None,
        deterministic: DeterministicAuthoring | None = None,
        ai_assisted: AIAssistedAuthoring | None = None,
    ) -> None:
        self.store = store if store is not None else AssetStore()
        self.resolver = resolver if resolver is not None else SongContextResolver()
        self.deterministic = deterministic if deterministic is not None else DeterministicAuthoring()
        self.ai_assisted = ai_assisted if ai_assisted is not None else AIAssistedAuthoring()

    # -- context ---------------------------------------------------------

    def resolve_context(
        self, title: str, artist: str | None = None, metadata_path: str | Path | None = None
    ) -> SongContext:
        return self.resolver.resolve(title, artist, metadata_path)

    # -- authoring / import ----------------------------------------------

    def author(
        self,
        title: str,
        artist: str | None = None,
        *,
        strategy: str = STRATEGY_AI,
        out_path: str | Path | None = None,
        metadata_path: str | Path | None = None,
        max_opaque_colors: int = DEFAULT_MAX_OPAQUE_COLORS,
        recent: tuple[AnimationProfile, ...] | list[AnimationProfile] = (),
    ) -> StagedAuthoring:
        """Author a sprite into a staging file (never into the approved library)."""
        strategy = self._check_strategy(strategy)
        if strategy == STRATEGY_AI:
            raise AuthoringUnavailableError(workflow_guidance(title, artist))

        context = self.resolve_context(title, artist, metadata_path)
        asset = self.deterministic.author(AuthoringRequest(context, tuple(recent)))
        result = validate_asset(asset, max_opaque_colors=max_opaque_colors)
        if not result.is_valid:
            raise ValidationError(result.issues)
        quality = assess_quality(asset)
        target = (
            Path(out_path)
            if out_path is not None
            else DEFAULT_STAGING_ROOT / asset.song.slug / "sprite.json"
        )
        _atomic_write_text(target, asset.to_json())
        return StagedAuthoring(path=target, asset=asset, quality=quality)

    def validate_file(
        self, asset_path: str | Path, *, max_opaque_colors: int = DEFAULT_MAX_OPAQUE_COLORS
    ) -> tuple[SpriteAsset, QualityReport]:
        """Load, validate, and assess a sprite JSON file."""
        asset = SpriteAsset.load(asset_path)
        result = validate_asset(asset, max_opaque_colors=max_opaque_colors)
        if not result.is_valid:
            raise ValidationError(result.issues)
        return asset, assess_quality(asset)

    def preview_file(
        self,
        asset_path: str | Path,
        *,
        out_dir: str | Path | None = None,
        scale: int = PREVIEW_SCALE,
        max_opaque_colors: int = DEFAULT_MAX_OPAQUE_COLORS,
    ) -> PreviewResult:
        """Render enlarged nearest-neighbour previews for a sprite JSON file."""
        check_scale(scale)
        asset, quality = self.validate_file(asset_path, max_opaque_colors=max_opaque_colors)
        frames = generate_frames(asset)
        frames_rgba = asset_frames_rgba(asset, frames)
        target_dir = (
            Path(out_dir) if out_dir is not None else DEFAULT_PREVIEW_ROOT / asset.song.slug
        )
        preview_path = target_dir / "preview.png"
        sheet_path = target_dir / "frames.png"
        gif_path = target_dir / "preview.gif"
        write_preview_png(frames_rgba[0], scale, preview_path)
        write_contact_sheet_png(frames_rgba, scale, sheet_path)
        # Candidate animation preview: a real verified GIF, never stored in the
        # approved library until explicit approval.
        write_gif(asset, frames, gif_path, expected_rgba=frames_rgba)
        return PreviewResult(
            asset=asset,
            quality=quality,
            out_dir=target_dir,
            preview_path=preview_path,
            contact_sheet_path=sheet_path,
            frame_count=len(frames),
            frame_duration_ms=asset.animation.frame_duration_ms,
            frame_durations_ms=tuple(frame.duration_ms for frame in frames),
            gif_path=gif_path,
        )

    def approve(
        self,
        asset_path: str | Path,
        *,
        replace: bool = False,
        max_opaque_colors: int = DEFAULT_MAX_OPAQUE_COLORS,
    ) -> StoredAsset:
        """Validate and permanently store an approved sprite asset."""
        asset, _quality = self.validate_file(asset_path, max_opaque_colors=max_opaque_colors)
        path = self.store.save(asset, replace=replace, max_opaque_colors=max_opaque_colors)
        return StoredAsset(asset=asset, path=path)

    # -- generation ------------------------------------------------------

    def generate(
        self,
        title: str,
        artist: str | None = None,
        *,
        strategy: str = STRATEGY_AI,
        out_root: str | Path = DEFAULT_OUTPUT_ROOT,
        scale: int = PREVIEW_SCALE,
        metadata_path: str | Path | None = None,
        max_opaque_colors: int = DEFAULT_MAX_OPAQUE_COLORS,
        recent: tuple[AnimationProfile, ...] | list[AnimationProfile] = (),
    ) -> GenerationResult:
        """Reuse an approved sprite or author a deterministic one, then render."""
        strategy = self._check_strategy(strategy)
        check_scale(scale)
        song = _clean_song(title, artist)

        found = self.store.find(song)
        if found is not None:
            asset = found.asset
            asset_id = found.asset_id
            stored_path = found.path
            reused = True
        else:
            if strategy == STRATEGY_AI:
                raise AuthoringUnavailableError(
                    f"No approved sprite exists for '{song.display_name()}' in {self.store.root}, "
                    "and Python does not invoke AI at runtime.\n\n"
                    + workflow_guidance(song.title, song.artist)
                )
            context = self.resolve_context(song.title, song.artist, metadata_path)
            asset = self.deterministic.author(AuthoringRequest(context, tuple(recent)))
            result = validate_asset(asset, max_opaque_colors=max_opaque_colors)
            if not result.is_valid:
                raise ValidationError(result.issues)
            stored_path = self.store.save(
                asset, replace=False, max_opaque_colors=max_opaque_colors
            )
            asset_id = stored_path.parent.name
            reused = False

        render = render_asset_to_directory(
            asset,
            Path(out_root) / asset_id,
            asset_id=asset_id,
            scale=scale,
            reused=reused,
        )
        return GenerationResult(
            asset=asset,
            asset_id=asset_id,
            reused=reused,
            stored_path=stored_path,
            render=render,
        )

    # -- batch -----------------------------------------------------------

    def batch(
        self,
        songs_path: str | Path,
        *,
        strategy: str = STRATEGY_AI,
        out_root: str | Path = DEFAULT_OUTPUT_ROOT,
        scale: int = PREVIEW_SCALE,
        max_opaque_colors: int = DEFAULT_MAX_OPAQUE_COLORS,
    ) -> BatchResult:
        """Generate sprites for a JSON list of songs and write a batch manifest."""
        strategy = self._check_strategy(strategy)
        check_scale(scale)
        requests = _load_batch_requests(songs_path)
        target_root = Path(out_root)
        target_root.mkdir(parents=True, exist_ok=True)

        entries: list[BatchEntryResult] = []
        recent: list[AnimationProfile] = []
        for request in requests:
            title = request["title"]
            artist = request.get("artist")
            try:
                result = self.generate(
                    title,
                    artist,
                    strategy=strategy,
                    out_root=target_root,
                    scale=scale,
                    max_opaque_colors=max_opaque_colors,
                    recent=recent if strategy == STRATEGY_DETERMINISTIC else (),
                )
            except SongSpriteError as exc:
                entries.append(
                    BatchEntryResult(
                        title=title, artist=artist, status="error", error=str(exc)
                    )
                )
                continue

            if strategy == STRATEGY_DETERMINISTIC and result.reused is False:
                from .diversity import profile_for_asset

                recent.append(profile_for_asset(result.asset, key=result.asset_id))
            relative_dir = result.asset_id
            render = result.render
            entries.append(
                BatchEntryResult(
                    title=title,
                    artist=artist,
                    status="ok",
                    asset_id=result.asset_id,
                    reused=result.reused,
                    output_dir=relative_dir,
                    gif=f"{relative_dir}/{render.gif_path.name}",
                    preview=f"{relative_dir}/{render.preview_path.name}",
                    frames_preview=f"{relative_dir}/{render.contact_sheet_path.name}",
                    manifest=f"{relative_dir}/{render.manifest_path.name}",
                )
            )

        manifest = {
            "strategy": strategy,
            "total": len(entries),
            "succeeded": sum(1 for entry in entries if entry.status == "ok"),
            "failed": sum(1 for entry in entries if entry.status != "ok"),
            "songs": [entry.to_dict() for entry in entries],
        }
        manifest_path = target_root / "batch_manifest.json"
        _atomic_write_text(manifest_path, json.dumps(manifest, indent=2, ensure_ascii=False) + "\n")
        return BatchResult(
            manifest_path=manifest_path, entries=tuple(entries), strategy=strategy
        )

    # -- library ---------------------------------------------------------

    def list_assets(self) -> list[StoredAsset]:
        return self.store.list_assets()

    # -- helpers ---------------------------------------------------------

    @staticmethod
    def _check_strategy(strategy: str) -> str:
        if strategy not in AUTHORING_STRATEGIES:
            raise SongSpriteError(
                f"Unknown authoring strategy '{strategy}'. "
                f"Choose one of: {', '.join(sorted(AUTHORING_STRATEGIES))}."
            )
        return strategy


def _clean_song(title: str, artist: str | None) -> SongInfo:
    if not isinstance(title, str) or not title.strip():
        raise ContextError("Song title must not be empty.")
    clean_title = " ".join(title.split())
    clean_artist = " ".join(artist.split()) if artist and artist.strip() else None
    return SongInfo(title=clean_title, artist=clean_artist)


def _load_batch_requests(songs_path: str | Path) -> list[dict[str, Any]]:
    source = Path(songs_path)
    try:
        raw = json.loads(source.read_text(encoding="utf-8"))
    except OSError as exc:
        raise BatchError(f"Cannot read batch file '{source}': {exc}") from exc
    except json.JSONDecodeError as exc:
        raise BatchError(f"Batch file '{source}' is not valid JSON: {exc}") from exc

    if isinstance(raw, dict) and "songs" in raw:
        raw = raw["songs"]
    if not isinstance(raw, list) or not raw:
        raise BatchError(
            f"Batch file '{source}' must contain a non-empty JSON list of song objects "
            '(for example [{"title": "Song", "artist": "Artist"}]).'
        )
    requests: list[dict[str, Any]] = []
    for index, entry in enumerate(raw):
        if not isinstance(entry, dict):
            raise BatchError(f"Batch entry {index} must be a JSON object with 'title'.")
        unknown = sorted(set(entry) - {"title", "artist"})
        if unknown:
            raise BatchError(
                f"Batch entry {index} has unknown field(s): {', '.join(unknown)}."
            )
        title = entry.get("title")
        artist = entry.get("artist")
        if not isinstance(title, str) or not title.strip():
            raise BatchError(f"Batch entry {index} requires a non-empty string 'title'.")
        if artist is not None and not isinstance(artist, str):
            raise BatchError(f"Batch entry {index} 'artist' must be a string or null.")
        requests.append({"title": title, "artist": artist})
    return requests


def _atomic_write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=str(path.parent))
    temp_path = Path(temp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
        os.replace(temp_path, path)
    except BaseException:
        try:
            temp_path.unlink()
        except OSError:
            pass
        raise
