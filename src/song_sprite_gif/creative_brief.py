"""Structured creative brief for native 16x16 pixel-art authoring.

A creative brief is the bridge between song interpretation and pixel drawing.
It records the single strong visual concept, why it belongs to the song, its
silhouette/expression/palette, and the four authored animation poses with
per-frame timing. The sprite asset contract stays unchanged; the brief is
authoring provenance stored alongside each native-authored asset.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping

MAX_FRAME_DURATION_MS = 60_000
MIN_FRAME_DURATION_MS = 20


class CreativeBriefError(ValueError):
    """Raised when a creative brief is incomplete or malformed."""


@dataclass(frozen=True)
class PoseSpec:
    """One authored animation pose: name, what changes, and its duration."""

    name: str
    description: str
    duration_ms: int

    def __post_init__(self) -> None:
        if not isinstance(self.name, str) or not self.name.strip():
            raise CreativeBriefError("pose.name must be a non-empty string")
        if not isinstance(self.description, str) or not self.description.strip():
            raise CreativeBriefError(f"pose '{self.name}' needs a non-empty description")
        if isinstance(self.duration_ms, bool) or not isinstance(self.duration_ms, int):
            raise CreativeBriefError(f"pose '{self.name}' duration_ms must be an integer")
        if not MIN_FRAME_DURATION_MS <= self.duration_ms <= MAX_FRAME_DURATION_MS:
            raise CreativeBriefError(
                f"pose '{self.name}' duration {self.duration_ms} ms must be between "
                f"{MIN_FRAME_DURATION_MS} and {MAX_FRAME_DURATION_MS} ms"
            )
        if self.duration_ms % 10 != 0:
            raise CreativeBriefError(
                f"pose '{self.name}' duration {self.duration_ms} ms must be a multiple of 10 ms"
            )

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "duration_ms": self.duration_ms,
        }

    @classmethod
    def from_dict(cls, data: Any, location: str = "pose") -> "PoseSpec":
        if not isinstance(data, Mapping):
            raise CreativeBriefError(f"{location} must be an object")
        unknown = sorted(set(data) - {"name", "description", "duration_ms"})
        if unknown:
            raise CreativeBriefError(f"{location} has unknown field(s): {', '.join(unknown)}")
        return cls(
            name=data.get("name"),
            description=data.get("description"),
            duration_ms=data.get("duration_ms"),
        )


def _require_text(value: Any, field_name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise CreativeBriefError(f"{field_name} must be a non-empty string")
    return value


def _require_string_tuple(value: Any, field_name: str, *, allow_empty: bool = False) -> tuple[str, ...]:
    if not isinstance(value, (list, tuple)):
        raise CreativeBriefError(f"{field_name} must be a list of strings")
    items: list[str] = []
    for index, item in enumerate(value):
        if not isinstance(item, str) or not item.strip():
            raise CreativeBriefError(f"{field_name}[{index}] must be a non-empty string")
        items.append(item)
    if not items and not allow_empty:
        raise CreativeBriefError(f"{field_name} must contain at least one entry")
    return tuple(items)


@dataclass(frozen=True)
class CreativeBrief:
    """Structured design brief for one song's native 16x16 pixel art."""

    title: str
    artist: str | None
    visual_subject: str
    why_it_represents_song: str
    main_silhouette: str
    distinctive_features: tuple[str, ...]
    expression_personality: str
    action_movement: str
    primary_palette: tuple[str, ...]
    secondary_accent_colors: tuple[str, ...]
    poses: tuple[PoseSpec, ...]
    must_keep_details: tuple[str, ...]
    cultural_context: tuple[str, ...] = ()
    alternatives_considered: tuple[str, ...] = ()
    notes: str | None = None
    first_glance_read: str | None = None
    omit_at_16x16: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        _require_text(self.title, "title")
        if self.artist is not None and (not isinstance(self.artist, str) or not self.artist.strip()):
            raise CreativeBriefError("artist must be a non-empty string or null")
        _require_text(self.visual_subject, "visual_subject")
        _require_text(self.why_it_represents_song, "why_it_represents_song")
        _require_text(self.main_silhouette, "main_silhouette")
        _require_text(self.expression_personality, "expression_personality")
        _require_text(self.action_movement, "action_movement")
        for field_name in (
            "distinctive_features",
            "primary_palette",
            "secondary_accent_colors",
            "must_keep_details",
        ):
            object.__setattr__(
                self, field_name, _require_string_tuple(getattr(self, field_name), field_name)
            )
        for field_name in ("cultural_context", "alternatives_considered"):
            object.__setattr__(
                self,
                field_name,
                _require_string_tuple(getattr(self, field_name), field_name, allow_empty=True),
            )
        if not isinstance(self.poses, (list, tuple)) or len(self.poses) < 2:
            raise CreativeBriefError("poses must contain at least two authored poses")
        for pose in self.poses:
            if not isinstance(pose, PoseSpec):
                raise CreativeBriefError("poses entries must be PoseSpec objects")
        names = [pose.name for pose in self.poses]
        if len(set(names)) != len(names):
            raise CreativeBriefError("pose names must be unique")
        object.__setattr__(self, "poses", tuple(self.poses))
        if self.notes is not None and (not isinstance(self.notes, str) or not self.notes.strip()):
            raise CreativeBriefError("notes must be a non-empty string or null")
        if self.first_glance_read is not None and (
            not isinstance(self.first_glance_read, str) or not self.first_glance_read.strip()
        ):
            raise CreativeBriefError("first_glance_read must be a non-empty string or null")
        object.__setattr__(
            self,
            "omit_at_16x16",
            _require_string_tuple(self.omit_at_16x16, "omit_at_16x16", allow_empty=True),
        )

    @property
    def timing_ms(self) -> tuple[int, ...]:
        return tuple(pose.duration_ms for pose in self.poses)

    @property
    def pose_names(self) -> tuple[str, ...]:
        return tuple(pose.name for pose in self.poses)

    def to_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "title": self.title,
            "artist": self.artist,
            "visual_subject": self.visual_subject,
            "why_it_represents_song": self.why_it_represents_song,
            "main_silhouette": self.main_silhouette,
            "distinctive_features": list(self.distinctive_features),
            "expression_personality": self.expression_personality,
            "action_movement": self.action_movement,
            "primary_palette": list(self.primary_palette),
            "secondary_accent_colors": list(self.secondary_accent_colors),
            "poses": [pose.to_dict() for pose in self.poses],
            "timing_ms": list(self.timing_ms),
            "must_keep_details": list(self.must_keep_details),
        }
        if self.cultural_context:
            payload["cultural_context"] = list(self.cultural_context)
        if self.alternatives_considered:
            payload["alternatives_considered"] = list(self.alternatives_considered)
        if self.notes:
            payload["notes"] = self.notes
        if self.first_glance_read:
            payload["first_glance_read"] = self.first_glance_read
        if self.omit_at_16x16:
            payload["omit_at_16x16"] = list(self.omit_at_16x16)
        return payload

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), indent=2, ensure_ascii=False) + "\n"

    def save(self, path: str | Path) -> Path:
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(self.to_json(), encoding="utf-8")
        return target

    def to_provenance_note(self) -> str:
        return (
            f"Creative brief: {self.visual_subject}. {self.why_it_represents_song} "
            f"Action: {self.action_movement}."
        )

    def format_text(self) -> str:
        lines = [
            f"Song: {self.title}" + (f" - {self.artist}" if self.artist else ""),
            f"Visual subject: {self.visual_subject}",
            f"Why it represents the song: {self.why_it_represents_song}",
            f"Main silhouette: {self.main_silhouette}",
            "Distinctive features: " + "; ".join(self.distinctive_features),
            f"Expression / personality: {self.expression_personality}",
            f"Action / movement: {self.action_movement}",
            "Primary palette: " + "; ".join(self.primary_palette),
            "Secondary / accent colors: " + "; ".join(self.secondary_accent_colors),
            "Poses:",
        ]
        for pose in self.poses:
            lines.append(f"  - {pose.name} ({pose.duration_ms} ms): {pose.description}")
        lines.append("Must keep at 16x16: " + "; ".join(self.must_keep_details))
        if self.first_glance_read:
            lines.append(f"Expected first-glance read: {self.first_glance_read}")
        if self.omit_at_16x16:
            lines.append("Safe to omit at 16x16: " + "; ".join(self.omit_at_16x16))
        if self.cultural_context:
            lines.append("Cultural context: " + " | ".join(self.cultural_context))
        if self.alternatives_considered:
            lines.append("Alternatives considered: " + " | ".join(self.alternatives_considered))
        if self.notes:
            lines.append(f"Notes: {self.notes}")
        return "\n".join(lines)

    @classmethod
    def from_dict(cls, data: Any) -> "CreativeBrief":
        if not isinstance(data, Mapping):
            raise CreativeBriefError("creative brief must be a JSON object")
        allowed = {
            "title",
            "artist",
            "visual_subject",
            "why_it_represents_song",
            "main_silhouette",
            "distinctive_features",
            "expression_personality",
            "action_movement",
            "primary_palette",
            "secondary_accent_colors",
            "poses",
            "timing_ms",
            "must_keep_details",
            "cultural_context",
            "alternatives_considered",
            "notes",
            "first_glance_read",
            "omit_at_16x16",
        }
        unknown = sorted(set(data) - allowed)
        if unknown:
            raise CreativeBriefError(f"creative brief has unknown field(s): {', '.join(unknown)}")
        required = (
            "title",
            "visual_subject",
            "why_it_represents_song",
            "main_silhouette",
            "distinctive_features",
            "expression_personality",
            "action_movement",
            "primary_palette",
            "secondary_accent_colors",
            "poses",
            "must_keep_details",
        )
        missing = [key for key in required if key not in data]
        if missing:
            raise CreativeBriefError(f"creative brief is missing field(s): {', '.join(missing)}")
        raw_poses = data.get("poses")
        if not isinstance(raw_poses, list):
            raise CreativeBriefError("poses must be a list of pose objects")
        poses = tuple(PoseSpec.from_dict(item, f"poses[{index}]") for index, item in enumerate(raw_poses))
        brief = cls(
            title=data.get("title"),
            artist=data.get("artist"),
            visual_subject=data.get("visual_subject"),
            why_it_represents_song=data.get("why_it_represents_song"),
            main_silhouette=data.get("main_silhouette"),
            distinctive_features=_require_string_tuple(data.get("distinctive_features"), "distinctive_features"),
            expression_personality=data.get("expression_personality"),
            action_movement=data.get("action_movement"),
            primary_palette=_require_string_tuple(data.get("primary_palette"), "primary_palette"),
            secondary_accent_colors=_require_string_tuple(
                data.get("secondary_accent_colors"), "secondary_accent_colors"
            ),
            poses=poses,
            must_keep_details=_require_string_tuple(data.get("must_keep_details"), "must_keep_details"),
            cultural_context=_require_string_tuple(
                data.get("cultural_context", []), "cultural_context", allow_empty=True
            ),
            alternatives_considered=_require_string_tuple(
                data.get("alternatives_considered", []), "alternatives_considered", allow_empty=True
            ),
            notes=data.get("notes"),
            first_glance_read=data.get("first_glance_read"),
            omit_at_16x16=_require_string_tuple(
                data.get("omit_at_16x16", []), "omit_at_16x16", allow_empty=True
            ),
        )
        timing = data.get("timing_ms")
        if timing is not None:
            if not isinstance(timing, list) or tuple(timing) != brief.timing_ms:
                raise CreativeBriefError("timing_ms must match the pose durations in order")
        return brief

    @classmethod
    def load(cls, path: str | Path) -> "CreativeBrief":
        source = Path(path)
        try:
            data = json.loads(source.read_text(encoding="utf-8"))
        except OSError as exc:
            raise CreativeBriefError(f"Cannot read creative brief '{source}': {exc}") from exc
        except json.JSONDecodeError as exc:
            raise CreativeBriefError(f"Creative brief '{source}' is not valid JSON: {exc}") from exc
        return cls.from_dict(data)


__all__ = ["CreativeBrief", "CreativeBriefError", "PoseSpec"]
