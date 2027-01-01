"""Curated motif registry for deterministic, song-specific native sprites.

Thirty-one native 16x16 motifs (five legacy curated templates plus twenty-six
new subjects) each carry authored poses, palette, composition notes, and a
structured design profile used for diversity-aware selection and evaluation.
"""

from __future__ import annotations

from .. import templates
from ..models import AnimationConfig
from ..taxonomy import SCHEMA_WITH_DESIGN
from .base import MotifArtwork

_REGISTRY: dict[str, MotifArtwork] | None = None

_LEGACY_DESIGNS = {
    "tiger": {
        "category": "animal",
        "family": "expression",
        "primary": "glare_blink",
        "secondary": None,
        "environment": None,
        "direction": "none",
        "loop": "hold_and_beat",
        "sequence": "glare hold -> half blink -> closed -> half open -> loop",
        "keywords": ("tiger", "tigers", "roar", "stripes"),
        "phrases": ("eye of the tiger", "tiger eyes"),
        "composition": "Front-facing tiger head fills the canvas with rounded ears at the top corners and a cream muzzle.",
        "palette_description": "tiger orange with cream muzzle, cocoa stripes, glowing green eyes, coral nose",
    },
    "star": {
        "category": "celestial",
        "family": "ambient",
        "primary": "twinkle",
        "secondary": None,
        "environment": None,
        "direction": "outward",
        "loop": "hold_and_beat",
        "sequence": "star holds with two staggered sparkles alternating in opposite corners",
        "keywords": ("star", "stars", "twinkle", "twinkling", "lullaby", "starlight"),
        "phrases": ("twinkle twinkle little star", "little star", "twinkle twinkle"),
        "composition": "Chunky five-point star centred with a face; sparkle points use the free upper corners.",
        "palette_description": "gold star with amber shade and pale highlight, plum outline, rosy cheeks, white sparkles",
    },
    "sun": {
        "category": "celestial",
        "family": "expression",
        "primary": "ray_shimmer",
        "secondary": "wink",
        "environment": None,
        "direction": "outward",
        "loop": "hold_and_beat",
        "sequence": "glow hold -> ray shimmer -> wink -> wink glow -> loop",
        "keywords": ("sun", "suns", "sunny", "sunshine", "sunlight"),
        "phrases": ("walking on sunshine", "sunshine day"),
        "composition": "Round sun disc centred with chunky coral rays reaching toward the corners and a large friendly face.",
        "palette_description": "gold sun with pale highlight and amber shade, coral rays and cheeks, warm white glints",
    },
    "fish": {
        "category": "animal",
        "family": "locomotion",
        "primary": "tail_swim",
        "secondary": "bubble_rise",
        "environment": "bubble_rise",
        "direction": "left",
        "loop": "seamless",
        "sequence": "tail centre -> tail up -> tail centre -> tail down -> loop",
        "keywords": ("fish", "fishes", "sea", "ocean", "underwater", "mermaid", "coral", "aquarium", "goldfish", "shark"),
        "phrases": ("under the sea", "little fish", "tropical fish"),
        "composition": "Tropical fish fills the centre-right with a big eye and coral cheek; golden tail flaps at the left.",
        "palette_description": "teal body with deep teal shade and light aqua highlight, golden fins, orange accents, coral cheek",
        "environment_description": "Small bubbles rise near the upper-right corner",
    },
    "note": {
        "category": "object",
        "family": "ambient",
        "primary": "twinkle",
        "secondary": None,
        "environment": None,
        "direction": "none",
        "loop": "hold_and_beat",
        "sequence": "eighth note holds while two sparkle points alternate",
        "keywords": ("note", "notes", "eighth note", "melody", "tune"),
        "phrases": ("musical note", "music note"),
        "composition": "Plump violet eighth note on the left half with a golden flag curling into the upper-right.",
        "palette_description": "violet note with lilac highlight and deep violet shade, golden flag, warm white sparkles",
    },
}


def _legacy_motif(template_id: str) -> MotifArtwork:
    artwork = templates.build_template(template_id)
    meta = _LEGACY_DESIGNS[template_id]
    from .base import design as make_design

    return MotifArtwork(
        motif_id=template_id,
        palette=dict(artwork.palette),
        grid=artwork.grid,
        frames=artwork.frames,
        animation=artwork.animation,
        visual_subject=artwork.visual_subject,
        action=artwork.rationale_note.split(";")[-1].strip().rstrip(".") if ";" in artwork.rationale_note else artwork.visual_subject,
        rationale_note=artwork.rationale_note,
        notes=artwork.notes,
        design=make_design(
            meta["category"],
            meta["family"],
            meta["primary"],
            secondary=meta["secondary"],
            environment=meta["environment"],
            direction=meta["direction"],
            loop=meta["loop"],
            sequence=meta["sequence"],
        ),
        keywords=meta["keywords"],
        phrases=meta["phrases"],
        composition=meta["composition"],
        palette_description=meta["palette_description"],
        environment_description=meta.get("environment_description"),
    )


def _load_registry() -> dict[str, MotifArtwork]:
    global _REGISTRY
    if _REGISTRY is not None:
        return _REGISTRY
    from . import animals, characters, nature, objects, sky

    registry: dict[str, MotifArtwork] = {}
    for module in (animals, characters, nature, objects, sky):
        registry.update(module.MOTIFS)
    for legacy_id in templates.list_templates():
        registry.setdefault(legacy_id, _legacy_motif(legacy_id))
    _REGISTRY = registry
    return registry


def list_motifs() -> tuple[str, ...]:
    return tuple(_load_registry().keys())


def build_motif(motif_id: str) -> MotifArtwork:
    registry = _load_registry()
    try:
        return registry[motif_id]
    except KeyError as exc:
        raise ValueError(
            f"Unknown deterministic motif '{motif_id}'. Available: {', '.join(registry)}"
        ) from exc


def all_motifs() -> tuple[MotifArtwork, ...]:
    return tuple(_load_registry().values())


__all__ = [
    "MotifArtwork",
    "SCHEMA_WITH_DESIGN",
    "AnimationConfig",
    "list_motifs",
    "build_motif",
    "all_motifs",
]
