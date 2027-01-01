"""Shared, versioned sprite asset contract.

The asset is the only interface exchanged between authoring strategies and the
validation, animation, and rendering pipeline.
"""

from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .errors import ContractError

SCHEMA_VERSION = "1.2"
SUPPORTED_SCHEMA_VERSIONS = frozenset({"1.0", "1.1", SCHEMA_VERSION})

STRATEGY_AI = "ai_assisted"
STRATEGY_DETERMINISTIC = "deterministic"
AUTHORING_STRATEGIES = frozenset({STRATEGY_AI, STRATEGY_DETERMINISTIC})

CONFIDENCE_LEVELS = frozenset({"high", "medium", "low"})
PROVENANCE_TYPES = frozenset({"verified", "interpretation"})

TRANSPARENT = "."
DEFAULT_CANVAS_SIZE = 16
MIN_CANVAS_SIZE = 8
MAX_CANVAS_SIZE = 128
DEFAULT_MAX_OPAQUE_COLORS = 12
MAX_PALETTE_ENTRIES = 255
MAX_FRAME_COUNT = 64

RGBA = tuple[int, int, int, int]


def normalize_text(value: str) -> str:
    """Case-fold and collapse text for identity comparisons."""
    text = unicodedata.normalize("NFKC", value).casefold()
    cleaned = "".join(ch if ch.isalnum() else " " for ch in text)
    return " ".join(cleaned.split())


def _ascii_slug(value: str) -> str:
    decomposed = unicodedata.normalize("NFKD", value)
    ascii_text = decomposed.encode("ascii", "ignore").decode("ascii").casefold()
    return re.sub(r"[^a-z0-9]+", "-", ascii_text).strip("-")


@dataclass(frozen=True)
class SongInfo:
    title: str
    artist: str | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.title, str):
            raise ContractError("song.title must be a string")
        if self.artist is not None and not isinstance(self.artist, str):
            raise ContractError("song.artist must be a string or null")

    @property
    def normalized_title(self) -> str:
        return normalize_text(self.title)

    @property
    def normalized_artist(self) -> str:
        return normalize_text(self.artist) if self.artist else ""

    @property
    def key(self) -> str:
        """Stable identity used to find reusable approved artwork."""
        return f"{self.normalized_title}|{self.normalized_artist}"

    @property
    def slug(self) -> str:
        """Filesystem-safe identifier derived from title and optional artist."""
        parts = [p for p in (_ascii_slug(self.title), _ascii_slug(self.artist or "")) if p]
        if parts:
            return "--".join(parts)
        digest = hashlib.sha1(self.key.encode("utf-8")).hexdigest()[:10]
        return f"sprite-{digest}"

    def display_name(self) -> str:
        return f"{self.title} - {self.artist}" if self.artist else self.title

    def to_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {"title": self.title}
        if self.artist is not None:
            payload["artist"] = self.artist
        return payload

    @classmethod
    def from_dict(cls, data: Any, location: str = "song") -> "SongInfo":
        mapping = _require_mapping(data, location)
        _reject_unknown_keys(mapping, {"title", "artist"}, location)
        title = mapping.get("title")
        if not isinstance(title, str):
            raise ContractError(f"{location}.title must be a string")
        artist = mapping.get("artist")
        if artist is not None and not isinstance(artist, str):
            raise ContractError(f"{location}.artist must be a string or null")
        return cls(title=title, artist=artist)


@dataclass(frozen=True)
class ProvenanceEntry:
    type: str
    note: str
    source: str | None = None

    def to_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {"type": self.type, "note": self.note}
        if self.source:
            payload["source"] = self.source
        return payload

    @classmethod
    def from_dict(cls, data: Any, location: str) -> "ProvenanceEntry":
        mapping = _require_mapping(data, location)
        _reject_unknown_keys(mapping, {"type", "note", "source"}, location)
        entry_type = mapping.get("type")
        note = mapping.get("note")
        source = mapping.get("source")
        if not isinstance(entry_type, str) or entry_type not in PROVENANCE_TYPES:
            raise ContractError(
                f"{location}.type must be one of {sorted(PROVENANCE_TYPES)}"
            )
        if not isinstance(note, str):
            raise ContractError(f"{location}.note must be a string")
        if source is not None and not isinstance(source, str):
            raise ContractError(f"{location}.source must be a string or null")
        return cls(type=entry_type, note=note, source=source)


@dataclass(frozen=True)
class AnimationConfig:
    type: str
    frame_count: int
    frame_duration_ms: int
    params: Mapping[str, Any] = field(default_factory=dict)
    frame_durations_ms: tuple[int, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "type": self.type,
            "frame_count": self.frame_count,
            "frame_duration_ms": self.frame_duration_ms,
            "params": dict(self.params),
        }
        if self.frame_durations_ms:
            payload["frame_durations_ms"] = list(self.frame_durations_ms)
        return payload

    def effective_durations(self) -> tuple[int, ...]:
        """Per-frame timing to use for playback and GIF encoding."""
        if self.frame_durations_ms:
            return tuple(self.frame_durations_ms)
        return (self.frame_duration_ms,) * self.frame_count

    def timing_summary(self) -> str:
        """Compact human-readable timing, used by CLI output."""
        durations = self.effective_durations()
        if not durations:
            return "no frames"
        if len(set(durations)) == 1:
            return f"{durations[0]} ms per frame"
        joined = ", ".join(str(value) for value in durations)
        return f"per-frame {joined} ms ({sum(durations)} ms loop)"

    @classmethod
    def from_dict(cls, data: Any, location: str = "animation") -> "AnimationConfig":
        mapping = _require_mapping(data, location)
        _reject_unknown_keys(
            mapping,
            {"type", "frame_count", "frame_duration_ms", "params", "frame_durations_ms"},
            location,
        )
        animation_type = mapping.get("type")
        frame_count = mapping.get("frame_count")
        duration = mapping.get("frame_duration_ms")
        params = mapping.get("params", {})
        if not isinstance(animation_type, str):
            raise ContractError(f"{location}.type must be a string")
        if not _is_int(frame_count):
            raise ContractError(f"{location}.frame_count must be an integer")
        if not _is_int(duration):
            raise ContractError(f"{location}.frame_duration_ms must be an integer")
        if not isinstance(params, Mapping):
            raise ContractError(f"{location}.params must be an object")
        raw_durations = mapping.get("frame_durations_ms")
        if raw_durations is None:
            frame_durations: tuple[int, ...] = ()
        else:
            if not isinstance(raw_durations, list) or not all(
                _is_int(value) for value in raw_durations
            ):
                raise ContractError(
                    f"{location}.frame_durations_ms must be a list of integers"
                )
            frame_durations = tuple(raw_durations)
        return cls(
            type=animation_type,
            frame_count=frame_count,
            frame_duration_ms=duration,
            params=dict(params),
            frame_durations_ms=frame_durations,
        )


@dataclass(frozen=True)
class AuthoredFrame:
    name: str
    grid: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return {"name": self.name, "grid": list(self.grid)}

    @classmethod
    def from_dict(cls, data: Any, location: str) -> "AuthoredFrame":
        mapping = _require_mapping(data, location)
        _reject_unknown_keys(mapping, {"name", "grid"}, location)
        name = mapping.get("name")
        grid = mapping.get("grid")
        if not isinstance(name, str):
            raise ContractError(f"{location}.name must be a string")
        return cls(name=name, grid=_parse_grid(grid, f"{location}.grid"))


@dataclass(frozen=True)
class DesignMetadata:
    """Structured design and animation attributes used for diversity review.

    Optional on schema 1.2 assets; assets from schema 1.0/1.1 remain valid and
    their animation profile is inferred from the animation configuration.
    """

    subject_category: str
    animation_family: str
    primary_motion: str
    secondary_motion: str | None = None
    environment_motion: str | None = None
    movement_direction: str = "none"
    loop_behavior: str = "seamless"
    frame_sequence: str | None = None

    def to_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "subject_category": self.subject_category,
            "animation_family": self.animation_family,
            "primary_motion": self.primary_motion,
            "movement_direction": self.movement_direction,
            "loop_behavior": self.loop_behavior,
        }
        if self.secondary_motion:
            payload["secondary_motion"] = self.secondary_motion
        if self.environment_motion:
            payload["environment_motion"] = self.environment_motion
        if self.frame_sequence:
            payload["frame_sequence"] = self.frame_sequence
        return payload

    @classmethod
    def from_dict(cls, data: Any, location: str = "design") -> "DesignMetadata":
        mapping = _require_mapping(data, location)
        _reject_unknown_keys(
            mapping,
            {
                "subject_category",
                "animation_family",
                "primary_motion",
                "secondary_motion",
                "environment_motion",
                "movement_direction",
                "loop_behavior",
                "frame_sequence",
            },
            location,
        )
        for key in ("subject_category", "animation_family", "primary_motion"):
            if not isinstance(mapping.get(key), str):
                raise ContractError(f"{location}.{key} must be a string")
        for key in ("secondary_motion", "environment_motion", "frame_sequence"):
            value = mapping.get(key)
            if value is not None and not isinstance(value, str):
                raise ContractError(f"{location}.{key} must be a string or null")
        movement_direction = mapping.get("movement_direction", "none")
        loop_behavior = mapping.get("loop_behavior", "seamless")
        if not isinstance(movement_direction, str):
            raise ContractError(f"{location}.movement_direction must be a string")
        if not isinstance(loop_behavior, str):
            raise ContractError(f"{location}.loop_behavior must be a string")
        return cls(
            subject_category=mapping["subject_category"],
            animation_family=mapping["animation_family"],
            primary_motion=mapping["primary_motion"],
            secondary_motion=mapping.get("secondary_motion"),
            environment_motion=mapping.get("environment_motion"),
            movement_direction=movement_direction,
            loop_behavior=loop_behavior,
            frame_sequence=mapping.get("frame_sequence"),
        )


@dataclass(frozen=True)
class SpriteAsset:
    schema_version: str
    song: SongInfo
    authoring_strategy: str
    visual_subject: str
    source_rationale: str
    confidence: str
    width: int
    height: int
    palette: Mapping[str, RGBA]
    grid: tuple[str, ...]
    animation: AnimationConfig
    frames: tuple[AuthoredFrame, ...] = ()
    provenance: tuple[ProvenanceEntry, ...] = ()
    notes: str | None = None
    design: DesignMetadata | None = None

    def to_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "schema_version": self.schema_version,
            "song": self.song.to_dict(),
            "authoring_strategy": self.authoring_strategy,
            "visual_subject": self.visual_subject,
            "source_rationale": self.source_rationale,
            "confidence": self.confidence,
            "canvas": {"width": self.width, "height": self.height},
            "palette": {key: list(rgba) for key, rgba in self.palette.items()},
            "grid": list(self.grid),
            "animation": self.animation.to_dict(),
        }
        if self.frames:
            payload["frames"] = [frame.to_dict() for frame in self.frames]
        if self.provenance:
            payload["provenance"] = [entry.to_dict() for entry in self.provenance]
        if self.notes:
            payload["notes"] = self.notes
        if self.design is not None:
            payload["design"] = self.design.to_dict()
        return payload

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), indent=2, ensure_ascii=False) + "\n"

    @classmethod
    def from_dict(cls, data: Any) -> "SpriteAsset":
        mapping = _require_mapping(data, "asset")
        _reject_unknown_keys(
            mapping,
            {
                "schema_version",
                "song",
                "authoring_strategy",
                "visual_subject",
                "source_rationale",
                "confidence",
                "canvas",
                "palette",
                "grid",
                "animation",
                "frames",
                "provenance",
                "notes",
                "design",
            },
            "asset",
        )
        missing = [
            key
            for key in (
                "schema_version",
                "song",
                "authoring_strategy",
                "visual_subject",
                "source_rationale",
                "confidence",
                "canvas",
                "palette",
                "grid",
                "animation",
            )
            if key not in mapping
        ]
        if missing:
            raise ContractError(f"asset is missing required fields: {', '.join(missing)}")

        schema_version = mapping["schema_version"]
        if not isinstance(schema_version, str):
            raise ContractError("asset.schema_version must be a string")

        for field_name in ("authoring_strategy", "visual_subject", "source_rationale", "confidence"):
            if not isinstance(mapping[field_name], str):
                raise ContractError(f"asset.{field_name} must be a string")

        canvas = _require_mapping(mapping["canvas"], "canvas")
        _reject_unknown_keys(canvas, {"width", "height"}, "canvas")
        width = canvas.get("width")
        height = canvas.get("height")
        if not _is_int(width):
            raise ContractError("canvas.width must be an integer")
        if not _is_int(height):
            raise ContractError("canvas.height must be an integer")

        palette_raw = _require_mapping(mapping["palette"], "palette")
        palette: dict[str, RGBA] = {}
        for key, value in palette_raw.items():
            if not isinstance(key, str):
                raise ContractError("palette keys must be strings")
            if not isinstance(value, (list, tuple)) or len(value) != 4:
                raise ContractError(f"palette.{key} must be a list of four integers [r, g, b, a]")
            if not all(_is_int(channel) for channel in value):
                raise ContractError(f"palette.{key} channels must be integers")
            palette[key] = (value[0], value[1], value[2], value[3])

        frames_raw = mapping.get("frames", [])
        if not isinstance(frames_raw, list):
            raise ContractError("asset.frames must be a list")
        frames = tuple(
            AuthoredFrame.from_dict(frame, f"frames[{index}]")
            for index, frame in enumerate(frames_raw)
        )

        provenance_raw = mapping.get("provenance", [])
        if not isinstance(provenance_raw, list):
            raise ContractError("asset.provenance must be a list")
        provenance = tuple(
            ProvenanceEntry.from_dict(entry, f"provenance[{index}]")
            for index, entry in enumerate(provenance_raw)
        )

        notes = mapping.get("notes")
        if notes is not None and not isinstance(notes, str):
            raise ContractError("asset.notes must be a string or null")

        design_raw = mapping.get("design")
        design = DesignMetadata.from_dict(design_raw, "design") if design_raw is not None else None

        return cls(
            schema_version=schema_version,
            song=SongInfo.from_dict(mapping["song"]),
            authoring_strategy=mapping["authoring_strategy"],
            visual_subject=mapping["visual_subject"],
            source_rationale=mapping["source_rationale"],
            confidence=mapping["confidence"],
            width=width,
            height=height,
            palette=palette,
            grid=_parse_grid(mapping["grid"], "grid"),
            animation=AnimationConfig.from_dict(mapping["animation"]),
            frames=frames,
            provenance=provenance,
            notes=notes,
            design=design,
        )

    @classmethod
    def from_json(cls, text: str) -> "SpriteAsset":
        try:
            data = json.loads(text)
        except json.JSONDecodeError as exc:
            raise ContractError(f"Sprite JSON is not valid JSON: {exc}") from exc
        return cls.from_dict(data)

    @classmethod
    def load(cls, path: str | Path) -> "SpriteAsset":
        source = Path(path)
        try:
            text = source.read_text(encoding="utf-8")
        except OSError as exc:
            raise ContractError(f"Cannot read sprite file '{source}': {exc}") from exc
        try:
            return cls.from_json(text)
        except ContractError as exc:
            raise ContractError(f"{source}: {exc}") from exc


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _require_mapping(value: Any, location: str) -> Mapping[str, Any]:
    if not isinstance(value, Mapping):
        raise ContractError(f"{location} must be a JSON object")
    return value


def _reject_unknown_keys(mapping: Mapping[str, Any], allowed: set[str], location: str) -> None:
    unknown = sorted(set(mapping) - allowed)
    if unknown:
        raise ContractError(f"{location} has unknown field(s): {', '.join(unknown)}")


def _parse_grid(value: Any, location: str) -> tuple[str, ...]:
    if not isinstance(value, list) or not all(isinstance(row, str) for row in value):
        raise ContractError(f"{location} must be a list of strings")
    return tuple(value)
