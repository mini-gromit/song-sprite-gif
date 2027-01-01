"""Tests for the shared, versioned sprite asset contract."""

from __future__ import annotations

import copy
import json
import re

import pytest

from song_sprite_gif.errors import ContractError
from song_sprite_gif.models import (
    AUTHORING_STRATEGIES,
    DEFAULT_CANVAS_SIZE,
    SCHEMA_VERSION,
    STRATEGY_AI,
    STRATEGY_DETERMINISTIC,
    SUPPORTED_SCHEMA_VERSIONS,
    AnimationConfig,
    AuthoredFrame,
    ProvenanceEntry,
    SongInfo,
    SpriteAsset,
    normalize_text,
)

from support import BASE_GRID, make_asset, make_authored_asset


def test_schema_version_and_strategies_are_exposed():
    assert SCHEMA_VERSION == "1.2"
    assert SUPPORTED_SCHEMA_VERSIONS == {"1.0", "1.1", "1.2"}
    assert AUTHORING_STRATEGIES == {"ai_assisted", "deterministic"}
    assert DEFAULT_CANVAS_SIZE == 16


def test_asset_round_trips_through_json_with_all_optional_fields():
    asset = make_authored_asset()
    payload = asset.to_dict()

    assert payload["schema_version"] == "1.2"
    assert payload["song"] == {"title": "Mini Song", "artist": "Test Artist"}
    assert payload["authoring_strategy"] == "ai_assisted"
    assert payload["confidence"] == "high"
    assert payload["canvas"] == {"width": 10, "height": 10}
    assert payload["palette"]["K"] == [30, 30, 46, 255]
    assert len(payload["grid"]) == 10
    assert payload["animation"] == {
        "type": "authored",
        "frame_count": 2,
        "frame_duration_ms": 120,
        "params": {},
    }
    assert [frame["name"] for frame in payload["frames"]] == ["rest", "lean"]
    assert payload["provenance"][0] == {
        "type": "verified",
        "note": "Test fixture fact.",
        "source": "Unit test",
    }
    assert payload["notes"] == "Synthetic fixture asset."

    restored = SpriteAsset.from_json(asset.to_json())
    assert restored == asset


def test_optional_fields_are_omitted_when_empty():
    asset = make_asset(provenance=(), notes=None, frames=())
    payload = asset.to_dict()
    assert "frames" not in payload
    assert "provenance" not in payload
    assert "notes" not in payload
    assert SpriteAsset.from_dict(payload) == asset


def test_serialization_is_deterministic():
    asset = make_authored_asset()
    assert asset.to_json() == asset.to_json()
    assert asset.to_json().endswith("\n")
    # Palette order is preserved from insertion order.
    payload = json.loads(asset.to_json())
    assert list(payload["palette"]) == list(asset.palette)


def test_artist_is_optional_in_song_metadata():
    asset = make_asset(song=SongInfo("Solo Title"))
    payload = asset.to_dict()
    assert payload["song"] == {"title": "Solo Title"}
    assert "artist" not in payload["song"]
    assert SpriteAsset.from_json(asset.to_json()).song == SongInfo("Solo Title")


@pytest.mark.parametrize(
    "mutation, expected",
    [
        (lambda d: d.pop("schema_version"), "missing required fields"),
        (lambda d: d.pop("song"), "missing required fields"),
        (lambda d: d.pop("palette"), "missing required fields"),
        (lambda d: d.pop("animation"), "missing required fields"),
        (lambda d: d.update(extra=1), "unknown field"),
        (lambda d: d["song"].pop("title"), "song.title"),
        (lambda d: d["song"].update(extra="x"), "song has unknown field"),
        (lambda d: d.update(schema_version=1), "schema_version must be a string"),
        (lambda d: d.update(authoring_strategy=None), "authoring_strategy must be a string"),
        (lambda d: d["canvas"].update(width="10"), "canvas.width must be an integer"),
        (lambda d: d["canvas"].update(width=True), "canvas.width must be an integer"),
        (lambda d: d["canvas"].pop("height"), "canvas.height must be an integer"),
        (lambda d: d["canvas"].update(extra=1), "canvas has unknown field"),
        (lambda d: d.update(palette=[]), "palette must be a JSON object"),
        (lambda d: d["palette"].update(K=[1, 2, 3]), "four integers"),
        (lambda d: d["palette"].update(K=[1, 2, 3, "x"]), "channels must be integers"),
        (lambda d: d.update(grid="not-a-list"), "grid must be a list of strings"),
        (lambda d: d.update(grid=[1, 2]), "grid must be a list of strings"),
        (lambda d: d["animation"].update(frame_count="4"), "frame_count must be an integer"),
        (lambda d: d["animation"].update(params=[]), "params must be an object"),
        (lambda d: d["animation"].pop("type"), "animation.type must be a string"),
        (
            lambda d: d["animation"].update(frame_durations_ms=100),
            "frame_durations_ms must be a list of integers",
        ),
        (
            lambda d: d["animation"].update(frame_durations_ms=[100, "120"]),
            "frame_durations_ms must be a list of integers",
        ),
        (
            lambda d: d["animation"].update(frame_durations_ms=[100, True]),
            "frame_durations_ms must be a list of integers",
        ),
        (lambda d: d.update(frames={}), "asset.frames must be a list"),
        (lambda d: d.update(frames=[{"name": "a"}]), "frames[0].grid"),
        (lambda d: d.update(provenance={}), "asset.provenance must be a list"),
        (
            lambda d: d.update(provenance=[{"type": "rumor", "note": "x"}]),
            "provenance[0].type",
        ),
        (lambda d: d.update(notes=123), "notes must be a string"),
    ],
)
def test_from_dict_reports_clear_contract_errors(mutation, expected):
    payload = copy.deepcopy(make_authored_asset().to_dict())
    mutation(payload)
    with pytest.raises(ContractError, match=re.escape(expected)):
        SpriteAsset.from_dict(payload)


def test_from_json_rejects_malformed_json():
    with pytest.raises(ContractError, match="not valid JSON"):
        SpriteAsset.from_json("{not json")


def test_load_reports_path_and_missing_file(tmp_path):
    missing = tmp_path / "missing.json"
    with pytest.raises(ContractError, match="Cannot read sprite file"):
        SpriteAsset.load(missing)

    bad = tmp_path / "bad.json"
    bad.write_text("{broken", encoding="utf-8")
    with pytest.raises(ContractError, match="bad.json"):
        SpriteAsset.load(bad)


def test_load_reads_valid_asset_file(tmp_path):
    asset = make_authored_asset()
    path = tmp_path / "sprite.json"
    path.write_text(asset.to_json(), encoding="utf-8")
    assert SpriteAsset.load(path) == asset


def test_normalize_text_is_case_and_punctuation_insensitive():
    assert normalize_text("  Never   Gonna Give You Up! ") == "never gonna give you up"
    assert normalize_text("AC/DC") == "ac dc"
    assert normalize_text("Café") == "café"
    assert normalize_text("...") == ""


def test_song_key_matches_variants_and_slug_is_stable():
    a = SongInfo("Never Gonna Give You Up", "Rick Astley")
    b = SongInfo("never gonna give you up!", "  RICK   astley ")
    assert a.key == b.key
    assert a.slug == b.slug == "never-gonna-give-you-up--rick-astley"
    assert SongInfo("Solo Song").slug == "solo-song"


def test_song_slug_handles_unicode_with_stable_fallback():
    song = SongInfo("東京の夜", "歌手")
    assert song.slug.startswith("sprite-")
    assert len(song.slug) == len("sprite-") + 10
    assert song.slug == SongInfo("東京の夜", "歌手").slug
    assert song.slug != SongInfo("東京の朝", "歌手").slug


def test_song_display_name_uses_ascii_separator():
    assert SongInfo("Title", "Artist").display_name() == "Title - Artist"
    assert SongInfo("Title").display_name() == "Title"


def test_provenance_and_frame_helpers_round_trip():
    entry = ProvenanceEntry(type="interpretation", note="An idea.")
    assert entry.to_dict() == {"type": "interpretation", "note": "An idea."}
    assert ProvenanceEntry.from_dict(entry.to_dict(), "p") == entry
    frame = AuthoredFrame(name="blink", grid=BASE_GRID)
    assert frame.to_dict() == {"name": "blink", "grid": list(BASE_GRID)}
    assert AuthoredFrame.from_dict(frame.to_dict(), "f") == frame


def test_strategy_constants_used_by_animation_config():
    animation = AnimationConfig.from_dict(
        {"type": "bob", "frame_count": 8, "frame_duration_ms": 90, "params": {"amplitude": 2}}
    )
    assert animation.type == "bob"
    assert animation.frame_count == 8
    assert animation.params == {"amplitude": 2}
    assert animation.to_dict()["params"] == {"amplitude": 2}
    assert "frame_durations_ms" not in animation.to_dict()
    assert animation.effective_durations() == (90,) * 8
    assert animation.timing_summary() == "90 ms per frame"
    assert STRATEGY_AI != STRATEGY_DETERMINISTIC


def test_per_frame_durations_round_trip_and_summary():
    animation = AnimationConfig(
        type="authored",
        frame_count=3,
        frame_duration_ms=100,
        params={},
        frame_durations_ms=(700, 70, 140),
    )
    payload = animation.to_dict()
    assert payload["frame_durations_ms"] == [700, 70, 140]
    assert payload["frame_duration_ms"] == 100
    restored = AnimationConfig.from_dict(payload)
    assert restored == animation
    assert restored.effective_durations() == (700, 70, 140)
    assert restored.timing_summary() == "per-frame 700, 70, 140 ms (910 ms loop)"


def test_schema_1_0_assets_without_per_frame_durations_remain_supported():
    payload = make_asset().to_dict()
    payload["schema_version"] = "1.0"
    payload["animation"] = {
        "type": "bob",
        "frame_count": 4,
        "frame_duration_ms": 100,
        "params": {"amplitude": 1},
    }
    restored = SpriteAsset.from_dict(payload)
    assert restored.schema_version == "1.0"
    assert restored.animation.frame_durations_ms == ()
    assert restored.animation.effective_durations() == (100, 100, 100, 100)
    assert SpriteAsset.from_json(restored.to_json()) == restored


def test_design_metadata_round_trips_and_requires_schema_1_2():
    from song_sprite_gif.models import DesignMetadata

    design = DesignMetadata(
        subject_category="animal",
        animation_family="locomotion",
        primary_motion="wing_flap",
        secondary_motion="wing_spot_glint",
        environment_motion="cloud_drift",
        movement_direction="right",
        loop_behavior="seamless",
        frame_sequence="open -> half -> folded -> half -> loop",
    )
    asset = make_authored_asset(design=design)
    payload = asset.to_dict()
    assert payload["design"]["animation_family"] == "locomotion"
    assert payload["design"]["primary_motion"] == "wing_flap"
    restored = SpriteAsset.from_json(asset.to_json())
    assert restored.design == design

    # Legacy schema versions may not carry structured design metadata.
    legacy_payload = copy.deepcopy(payload)
    legacy_payload["schema_version"] = "1.1"
    from song_sprite_gif.validation import validate_asset

    result = validate_asset(SpriteAsset.from_dict(legacy_payload))
    assert "design_schema_version" in result.codes()

    bad_design = copy.deepcopy(payload)
    bad_design["design"]["subject_category"] = "not-a-category"
    assert "design_category" in validate_asset(SpriteAsset.from_dict(bad_design)).codes()

    bad_motion = copy.deepcopy(payload)
    bad_motion["design"]["primary_motion"] = "Not A Token!"
    assert "design_motion" in validate_asset(SpriteAsset.from_dict(bad_motion)).codes()

    bad_fields = copy.deepcopy(payload)
    bad_fields["design"]["extra"] = 1
    with pytest.raises(ContractError, match="design has unknown field"):
        SpriteAsset.from_dict(bad_fields)


def test_optional_frame_durations_are_omitted_when_uniform():
    asset = make_asset(
        animation=AnimationConfig(
            type="authored",
            frame_count=2,
            frame_duration_ms=120,
            params={},
            frame_durations_ms=(),
        )
    )
    assert "frame_durations_ms" not in asset.to_dict()["animation"]
    assert asset.animation.effective_durations() == (120, 120)
