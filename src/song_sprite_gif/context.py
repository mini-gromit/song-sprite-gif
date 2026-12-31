"""Song context resolver.

Combines an offline curated catalog with optional cached research metadata.
It never accesses the network and never invents soundtrack, franchise, artist,
or cultural associations.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from importlib import resources
from pathlib import Path
from typing import Any

from .errors import ContextError
from .models import CONFIDENCE_LEVELS, ProvenanceEntry, normalize_text


@dataclass(frozen=True)
class Evidence:
    note: str
    source: str | None = None

    def to_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {"note": self.note}
        if self.source:
            payload["source"] = self.source
        return payload


@dataclass
class SongContext:
    title: str
    artist: str | None
    verified_associations: list[Evidence] = field(default_factory=list)
    interpretations: list[str] = field(default_factory=list)
    candidate_concepts: list[str] = field(default_factory=list)
    recommended_direction: str = ""
    rationale: str = ""
    confidence: str = "low"
    sources: list[str] = field(default_factory=list)
    catalog_match: bool = False

    def to_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {"title": self.title}
        if self.artist is not None:
            payload["artist"] = self.artist
        payload.update(
            {
                "verified_associations": [entry.to_dict() for entry in self.verified_associations],
                "interpretations": list(self.interpretations),
                "candidate_concepts": list(self.candidate_concepts),
                "recommended_direction": self.recommended_direction,
                "rationale": self.rationale,
                "confidence": self.confidence,
                "sources": list(self.sources),
                "catalog_match": self.catalog_match,
            }
        )
        return payload

    def to_provenance(self) -> tuple[ProvenanceEntry, ...]:
        """Convert context evidence into asset provenance entries."""
        entries: list[ProvenanceEntry] = []
        for evidence in self.verified_associations:
            entries.append(
                ProvenanceEntry(type="verified", note=evidence.note, source=evidence.source)
            )
        for interpretation in self.interpretations:
            entries.append(ProvenanceEntry(type="interpretation", note=interpretation))
        return tuple(entries)

    def format_text(self) -> str:
        lines = [f"Song: {self.title}", f"Artist: {self.artist or '(unspecified)'}"]
        lines.append("Verified associations:")
        if self.verified_associations:
            for evidence in self.verified_associations:
                suffix = f" (source: {evidence.source})" if evidence.source else ""
                lines.append(f"  - {evidence.note}{suffix}")
        else:
            lines.append("  - None verified; do not invent associations.")
        lines.append("Creative interpretations (not verified facts):")
        if self.interpretations:
            lines.extend(f"  - {item}" for item in self.interpretations)
        else:
            lines.append("  - None supplied.")
        lines.append("Candidate visual concepts:")
        lines.extend(f"  - {item}" for item in self.candidate_concepts)
        lines.append(f"Recommended direction: {self.recommended_direction}")
        lines.append(f"Reason: {self.rationale}")
        lines.append(f"Confidence: {self.confidence}")
        if self.sources:
            lines.append("Sources:")
            lines.extend(f"  - {source}" for source in self.sources)
        else:
            lines.append("Sources: none")
        return "\n".join(lines)


_METADATA_KEYS = {
    "title",
    "artist",
    "verified_associations",
    "interpretations",
    "candidate_concepts",
    "recommended_direction",
    "rationale",
    "confidence",
    "sources",
}


class SongContextResolver:
    """Resolve song context from offline data only."""

    def __init__(self) -> None:
        self._catalog = _load_catalog()

    def resolve(
        self,
        title: str,
        artist: str | None = None,
        metadata_path: str | Path | None = None,
    ) -> SongContext:
        if not isinstance(title, str) or not title.strip():
            raise ContextError("Song title must not be empty.")
        clean_title = " ".join(title.split())
        clean_artist = " ".join(artist.split()) if artist and artist.strip() else None

        entry = self._find_entry(clean_title, clean_artist)
        if entry is not None:
            context = _context_from_entry(entry)
            if clean_artist is not None and context.artist is None:
                context.artist = clean_artist
        else:
            context = _fallback_context(clean_title, clean_artist)

        if metadata_path is not None:
            context = _merge_metadata(context, Path(metadata_path))
        return context

    def _find_entry(self, title: str, artist: str | None) -> dict[str, Any] | None:
        wanted_title = normalize_text(title)
        wanted_artist = normalize_text(artist) if artist else None
        for entry in self._catalog:
            if normalize_text(str(entry.get("title", ""))) != wanted_title:
                continue
            entry_artist = entry.get("artist")
            if wanted_artist is None or (
                isinstance(entry_artist, str) and normalize_text(entry_artist) == wanted_artist
            ):
                return entry
        return None


def _load_catalog() -> list[dict[str, Any]]:
    try:
        text = (
            resources.files("song_sprite_gif")
            .joinpath("data")
            .joinpath("song_catalog.json")
            .read_text(encoding="utf-8")
        )
        data = json.loads(text)
    except (OSError, json.JSONDecodeError) as exc:  # pragma: no cover - packaging failure
        raise ContextError(f"Cannot load offline song catalog: {exc}") from exc
    songs = data.get("songs") if isinstance(data, dict) else None
    if not isinstance(songs, list):  # pragma: no cover - packaging failure
        raise ContextError("Offline song catalog is malformed: missing 'songs' list.")
    return songs


def _context_from_entry(entry: dict[str, Any]) -> SongContext:
    verified: list[Evidence] = []
    for raw in entry.get("verified_associations", []):
        if isinstance(raw, dict) and isinstance(raw.get("note"), str):
            source = raw.get("source")
            verified.append(
                Evidence(note=raw["note"], source=source if isinstance(source, str) else None)
            )
    return SongContext(
        title=str(entry.get("title", "")),
        artist=entry.get("artist") if isinstance(entry.get("artist"), str) else None,
        verified_associations=verified,
        interpretations=[str(item) for item in entry.get("interpretations", [])],
        candidate_concepts=[str(item) for item in entry.get("candidate_concepts", [])],
        recommended_direction=str(entry.get("recommended_direction", "")),
        rationale=str(entry.get("rationale", "")),
        confidence=str(entry.get("confidence", "low")),
        sources=[str(item) for item in entry.get("sources", [])],
        catalog_match=True,
    )


def _fallback_context(title: str, artist: str | None) -> SongContext:
    return SongContext(
        title=title,
        artist=artist,
        verified_associations=[],
        interpretations=[
            f"Creative interpretation only: take the title literally as imagery for '{title}'."
        ],
        candidate_concepts=[
            f"An object or scene literally named in the title '{title}'",
            "A bold musical emblem: a vinyl record, cassette, or sparkling note",
        ],
        recommended_direction=(
            "Choose one concrete object or scene suggested by the song title, or a distinctive "
            "musical emblem when no clear literal subject exists. Do not invent film, television, "
            "soundtrack, franchise, or artist associations."
        ),
        rationale=(
            "No verified association is available in the offline catalog or supplied metadata; "
            "keep the artwork grounded in the title's literal imagery."
        ),
        confidence="low",
        sources=[],
        catalog_match=False,
    )


def _merge_metadata(context: SongContext, path: Path) -> SongContext:
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise ContextError(f"Cannot read metadata file '{path}': {exc}") from exc
    except json.JSONDecodeError as exc:
        raise ContextError(f"Metadata file '{path}' is not valid JSON: {exc}") from exc

    if not isinstance(raw, dict):
        raise ContextError(f"Metadata file '{path}' must contain a JSON object.")
    unknown = sorted(set(raw) - _METADATA_KEYS)
    if unknown:
        raise ContextError(
            f"Metadata file '{path}' has unknown field(s): {', '.join(unknown)}. "
            f"Allowed: {', '.join(sorted(_METADATA_KEYS))}."
        )

    if "title" in raw:
        if not isinstance(raw["title"], str) or normalize_text(raw["title"]) != normalize_text(
            context.title
        ):
            raise ContextError(
                f"Metadata title {raw['title']!r} does not match the requested song "
                f"{context.title!r}."
            )
    if "artist" in raw and raw["artist"] is not None:
        if not isinstance(raw["artist"], str):
            raise ContextError("Metadata 'artist' must be a string or null.")
        if context.artist is None:
            context.artist = raw["artist"]
        elif normalize_text(raw["artist"]) != normalize_text(context.artist):
            raise ContextError(
                f"Metadata artist {raw['artist']!r} does not match {context.artist!r}."
            )

    def _string_list(key: str) -> list[str]:
        value = raw.get(key, [])
        if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
            raise ContextError(f"Metadata '{key}' must be a list of strings.")
        return [item for item in value if item.strip()]

    for key in ("interpretations", "candidate_concepts", "sources"):
        if key in raw:
            values = _string_list(key)
            existing = getattr(context, key)
            for item in values:
                if item not in existing:
                    existing.append(item)

    if "verified_associations" in raw:
        associations = raw["verified_associations"]
        if not isinstance(associations, list):
            raise ContextError("Metadata 'verified_associations' must be a list of objects.")
        for index, item in enumerate(associations):
            if not isinstance(item, dict) or not isinstance(item.get("note"), str):
                raise ContextError(
                    f"Metadata verified_associations[{index}] must be an object with a string 'note'."
                )
            source = item.get("source")
            if source is not None and not isinstance(source, str):
                raise ContextError(
                    f"Metadata verified_associations[{index}].source must be a string or null."
                )
            evidence = Evidence(note=item["note"], source=source)
            if evidence not in context.verified_associations:
                context.verified_associations.append(evidence)
            if source and source not in context.sources:
                context.sources.append(source)

    for key in ("recommended_direction", "rationale"):
        if key in raw:
            value = raw[key]
            if not isinstance(value, str) or not value.strip():
                raise ContextError(f"Metadata '{key}' must be a non-empty string.")
            setattr(context, key, value)

    if "confidence" in raw:
        value = raw["confidence"]
        if not isinstance(value, str) or value not in CONFIDENCE_LEVELS:
            raise ContextError(
                f"Metadata 'confidence' must be one of {sorted(CONFIDENCE_LEVELS)}."
            )
        context.confidence = value

    if context.verified_associations and not context.sources:
        context.sources = [
            entry.source for entry in context.verified_associations if entry.source
        ]
    return context
