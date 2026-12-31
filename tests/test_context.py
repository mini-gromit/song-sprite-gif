"""Song context resolver tests: honesty, provenance, and cached metadata."""

from __future__ import annotations

import json

import pytest

from song_sprite_gif.context import SongContextResolver
from song_sprite_gif.errors import ContextError
from song_sprite_gif.models import ProvenanceEntry


@pytest.fixture
def resolver():
    return SongContextResolver()


def write_json(path, payload):
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


CATALOG_SONGS = [
    ("Never Gonna Give You Up", "Rick Astley"),
    ("Thriller", "Michael Jackson"),
    ("Eye of the Tiger", "Survivor"),
    ("Twinkle Twinkle Little Star", "Traditional"),
    ("Here Comes the Sun", "The Beatles"),
    ("Under the Sea", "Samuel E. Wright"),
    ("Ghostbusters", "Ray Parker Jr."),
    ("Hedwig's Theme", "John Williams"),
    ("Candle in the Wind", "Elton John"),
    ("Butterfly", "Crazy Town"),
    ("Chattermax", "The Bluey Music Team"),
    ("Walking on Sunshine", "Katrina and the Waves"),
    ("Don't Stop Me Now", "Queen"),
    ("September", "Earth, Wind & Fire"),
    ("Beat It", "Michael Jackson"),
]


@pytest.mark.parametrize("title, artist", CATALOG_SONGS)
def test_catalog_songs_resolve_to_complete_verified_context(resolver, title, artist):
    context = resolver.resolve(title, artist)
    assert context.title == title
    assert context.artist == artist
    assert context.catalog_match is True
    assert context.confidence == "high"
    assert context.verified_associations
    assert all(item.note.strip() for item in context.verified_associations)
    assert all(item.source for item in context.verified_associations)
    assert context.interpretations
    assert len(context.candidate_concepts) >= 2
    assert context.recommended_direction
    assert context.rationale
    assert context.sources
    payload = context.to_dict()
    json.dumps(payload)  # JSON serializable
    assert payload["catalog_match"] is True


def test_catalog_facts_are_song_specific_and_sourced(resolver):
    tiger = resolver.resolve("Eye of the Tiger", "Survivor")
    assert any("Rocky III" in item.note for item in tiger.verified_associations)
    assert any("1982" in item.note for item in tiger.verified_associations)
    assert "Wikipedia - Eye of the Tiger" in tiger.sources

    sea = resolver.resolve("Under the Sea", "Samuel E. Wright")
    assert any("The Little Mermaid" in item.note for item in sea.verified_associations)
    assert any("1989" in item.note for item in sea.verified_associations)

    ghost = resolver.resolve("Ghostbusters", "Ray Parker Jr.")
    assert any("1984" in item.note for item in ghost.verified_associations)

    owl = resolver.resolve("Hedwig's Theme", "John Williams")
    assert any("Harry Potter" in item.note and "Hedwig" in item.note for item in owl.verified_associations)
    assert "Wikipedia - Hedwig's Theme" in owl.sources

    candle = resolver.resolve("Candle in the Wind", "Elton John")
    assert any("Marilyn Monroe" in item.note for item in candle.verified_associations)
    assert any("Diana" in item.note for item in candle.verified_associations)

    butterfly = resolver.resolve("Butterfly", "Crazy Town")
    assert any("Pretty Little Ditty" in item.note for item in butterfly.verified_associations)
    assert any("Billboard Hot 100" in item.note for item in butterfly.verified_associations)

    chattermax = resolver.resolve("Chattermax", "The Bluey Music Team")
    assert any("Dance Mode!" in item.note for item in chattermax.verified_associations)
    assert any("robotic toy bird" in item.note for item in chattermax.verified_associations)

    sunshine = resolver.resolve("Walking on Sunshine", "Katrina and the Waves")
    assert any("Kimberley Rew" in item.note for item in sunshine.verified_associations)
    assert "Wikipedia - Walking on Sunshine (Katrina and the Waves song)" in sunshine.sources

    queen = resolver.resolve("Don't Stop Me Now", "Queen")
    assert any("1978 album Jazz" in item.note for item in queen.verified_associations)

    september = resolver.resolve("September", "Earth, Wind & Fire")
    assert any("Allee Willis" in item.note for item in september.verified_associations)
    assert any("21st night of September" in item.note for item in september.verified_associations)

    beat_it = resolver.resolve("Beat It", "Michael Jackson")
    assert any("Eddie Van Halen" in item.note for item in beat_it.verified_associations)


def test_artist_is_optional_and_filled_from_catalog(resolver):
    context = resolver.resolve("Eye of the Tiger")
    assert context.artist == "Survivor"
    assert context.catalog_match is True
    assert any("Rocky III" in item.note for item in context.verified_associations)


def test_lookup_normalizes_case_punctuation_and_spacing(resolver):
    context = resolver.resolve("  never   gonna give you up! ", "RICK ASTLEY")
    assert context.catalog_match is True
    assert context.artist == "Rick Astley"
    assert context.verified_associations


def test_artist_mismatch_does_not_borrow_catalog_associations(resolver):
    context = resolver.resolve("Thriller", "Some Other Band")
    assert context.title == "Thriller"
    assert context.artist == "Some Other Band"
    assert context.catalog_match is False
    assert context.verified_associations == []
    assert context.sources == []
    assert context.confidence == "low"
    text = context.format_text()
    assert "Michael Jackson" not in text
    assert "zombie" not in text.lower()
    assert "1983" not in text
    assert "None verified; do not invent associations." in text


def test_unknown_song_falls_back_without_inventing_anything(resolver):
    context = resolver.resolve("Midnight Garden")
    assert context.catalog_match is False
    assert context.verified_associations == []
    assert context.sources == []
    assert context.confidence == "low"
    assert context.candidate_concepts
    assert "Midnight Garden" in context.candidate_concepts[0]
    assert "musical emblem" in context.candidate_concepts[1]
    assert "Do not invent" in context.recommended_direction
    assert "No verified association" in context.rationale
    assert context.interpretations == [
        "Creative interpretation only: take the title literally as imagery for 'Midnight Garden'."
    ]


def test_context_format_includes_all_required_sections(resolver):
    text = resolver.resolve("Thriller", "Michael Jackson").format_text()
    for label in (
        "Song: Thriller",
        "Artist: Michael Jackson",
        "Verified associations:",
        "Creative interpretations (not verified facts):",
        "Candidate visual concepts:",
        "Recommended direction:",
        "Reason:",
        "Confidence: high",
        "Sources:",
    ):
        assert label in text
    assert "1982 song by Michael Jackson" in text


def test_empty_title_and_blank_artist_handling(resolver):
    for bad in ("", "   "):
        with pytest.raises(ContextError, match="title must not be empty"):
            resolver.resolve(bad)
    context = resolver.resolve("Some Unknown Title", "   ")
    assert context.artist is None
    assert context.catalog_match is False


def test_provenance_distinguishes_verified_facts_from_interpretations(resolver):
    context = resolver.resolve("Eye of the Tiger", "Survivor")
    provenance = context.to_provenance()
    assert all(isinstance(entry, ProvenanceEntry) for entry in provenance)
    verified = [entry for entry in provenance if entry.type == "verified"]
    created = [entry for entry in provenance if entry.type == "interpretation"]
    assert verified and created
    assert all(entry.source for entry in verified)
    assert [entry.note for entry in verified] == [
        item.note for item in context.verified_associations
    ]
    assert [entry.note for entry in created] == context.interpretations


def test_cached_metadata_merges_into_unknown_song(tmp_path, resolver):
    metadata = write_json(
        tmp_path / "midnight-garden.json",
        {
            "title": "Midnight Garden",
            "artist": "Nova",
            "verified_associations": [
                {"note": "Used as the closing theme of a 2004 stage musical.", "source": "Cached note A"}
            ],
            "interpretations": ["A moonlit topiary garden with glowing fireflies."],
            "candidate_concepts": ["firefly-lit garden arch", "silver moonflower"],
            "recommended_direction": "A moonlit garden arch framed by glowing fireflies.",
            "rationale": "Cached research points to a stage-musical theme song association.",
            "confidence": "medium",
        },
    )
    context = resolver.resolve("Midnight Garden", None, metadata)
    assert context.artist == "Nova"
    assert context.confidence == "medium"
    assert context.verified_associations[0].note.startswith("Used as the closing theme")
    assert context.verified_associations[0].source == "Cached note A"
    assert context.sources == ["Cached note A"]
    assert context.recommended_direction.startswith("A moonlit garden arch")
    assert context.rationale.startswith("Cached research")
    assert "firefly-lit garden arch" in context.candidate_concepts
    assert any("literally named" in item for item in context.candidate_concepts)
    assert "A moonlit topiary garden with glowing fireflies." in context.interpretations
    # The fallback interpretation remains clearly labelled as creative interpretation.
    assert context.interpretations[0].startswith("Creative interpretation only")
    assert context.catalog_match is False


def test_cached_metadata_merges_into_catalog_song_without_duplicates(tmp_path, resolver):
    base = resolver.resolve("Eye of the Tiger", "Survivor")
    existing = base.verified_associations[0]
    metadata = write_json(
        tmp_path / "tiger.json",
        {
            "title": "eye of the tiger",
            "artist": "survivor",
            "verified_associations": [
                {"note": existing.note, "source": existing.source},
                {"note": "Won a Grammy Award for Best Rock Performance by a Duo or Group.", "source": "Cached note B"},
            ],
            "interpretations": ["A tiger's eye glowing in a dark stadium."],
            "sources": ["Cached note B"],
            "confidence": "high",
        },
    )
    merged = resolver.resolve("Eye of the Tiger", "Survivor", metadata)
    assert len(merged.verified_associations) == len(base.verified_associations) + 1
    assert merged.verified_associations[0] == existing
    assert merged.verified_associations[-1].source == "Cached note B"
    assert "Cached note B" in merged.sources
    assert "Wikipedia - Eye of the Tiger" in merged.sources
    assert "A tiger's eye glowing in a dark stadium." in merged.interpretations
    assert merged.confidence == "high"


@pytest.mark.parametrize(
    "payload, message",
    [
        ({"title": "Different Song"}, "does not match"),
        ({"artist": "Wrong Artist"}, "does not match"),
        ({"unknown_field": 1}, "unknown field"),
        ({"confidence": "certain"}, "confidence"),
        ({"verified_associations": "nope"}, "list of objects"),
        ({"verified_associations": [{"source": "x"}]}, "string 'note'"),
        ({"verified_associations": [{"note": "x", "source": 5}]}, "source"),
        ({"interpretations": "not a list"}, "list of strings"),
        ({"interpretations": [1, 2]}, "list of strings"),
        ({"candidate_concepts": "not a list"}, "list of strings"),
        ({"sources": [3]}, "list of strings"),
        ({"recommended_direction": "   "}, "non-empty string"),
        ({"rationale": ""}, "non-empty string"),
        ({"title": 123}, "does not match"),
        ({"artist": 5}, "string or null"),
        (["not", "an", "object"], "JSON object"),
    ],
)
def test_invalid_cached_metadata_is_rejected_clearly(tmp_path, resolver, payload, message):
    metadata = write_json(tmp_path / "meta.json", payload)
    with pytest.raises(ContextError, match=message):
        resolver.resolve("Midnight Garden", "Known Artist", metadata)


def test_missing_or_malformed_metadata_file_fails_gracefully(tmp_path, resolver):
    with pytest.raises(ContextError, match="Cannot read metadata file"):
        resolver.resolve("Midnight Garden", None, tmp_path / "missing.json")

    bad = tmp_path / "bad.json"
    bad.write_text("{oops", encoding="utf-8")
    with pytest.raises(ContextError, match="not valid JSON"):
        resolver.resolve("Midnight Garden", None, bad)
