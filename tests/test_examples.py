"""Repository-level integration tests for approved assets and the visual benchmark."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest
from PIL import Image

from song_sprite_gif.animation import generate_frames
from song_sprite_gif.authoring import AuthoringRequest, DeterministicAuthoring
from song_sprite_gif.context import SongContextResolver
from song_sprite_gif.models import SongInfo
from song_sprite_gif.quality import assess_quality
from song_sprite_gif.service import SongSpriteService
from song_sprite_gif.storage import AssetStore
from song_sprite_gif.validation import validate_asset

REPO_ROOT = Path(__file__).resolve().parents[1]
SPRITES_DIR = REPO_ROOT / "assets" / "sprites"

BENCHMARK_IDS = {
    "here-comes-the-sun--the-beatles",
    "hedwig-s-theme--john-williams",
    "candle-in-the-wind--elton-john",
    "butterfly--crazy-town",
}
LEGACY_IDS = {
    "eye-of-the-tiger--survivor",
    "ghostbusters--ray-parker-jr",
    "never-gonna-give-you-up--rick-astley",
    "thriller--michael-jackson",
    "twinkle-twinkle-little-star--traditional",
    "under-the-sea--samuel-e-wright",
}
SLICE_IDS = (
    "chattermax--the-bluey-music-team",
    "walking-on-sunshine--katrina-and-the-waves",
    "don-t-stop-me-now--queen",
    "september--earth-wind-fire",
    "beat-it--michael-jackson",
)
PLAYLIST_49_IDS = (
    "chattermax--the-bluey-music-team",
    "walking-on-sunshine--katrina-and-the-waves",
    "don-t-stop-me-now--queen",
    "september--earth-wind-fire",
    "beat-it--michael-jackson",
    "blame-it-on-the-boogie--the-jacksons",
    "abc--michael-jackson-and-the-jackson-5",
    "i-want-you-back--the-jackson-five",
    "sir-duke--stevie-wonder",
    "dancing-in-the-street--martha-reeves-the-vandellas",
    "best-of-my-love--the-emotions",
    "we-are-family--sister-sledge",
    "canned-heat-radio-edit--jamiroquai",
    "let-s-go-back--jungle",
    "tongue-tied--grouplove",
    "electric-love--borns",
    "all-star--smash-mouth",
    "treasure--bruno-mars",
    "baby-feat-ludacris--justin-bieber",
    "i-knew-it-i-knew-you--taylor-swift",
    "man-i-need--olivia-dean",
    "choosin-texas--ella-langley",
    "ripple--good-neighbours",
    "sophie-s-house--half-alive",
    "young-folks--peter-bjorn-and-john",
    "ophelia--the-lumineers",
    "send-me-on-my-way--rusted-root",
    "riptide--vance-joy",
    "saturday-sun--vance-joy",
    "rock-with-you--michael-jackson",
    "the-way-you-make-me-feel--michael-jackson",
    "better-together--jack-johnson",
    "lovely-day--bill-withers",
    "here-comes-the-sun--the-beatles",
    "mr-blue-sky--electric-light-orchestra",
    "everybody-wants-to-rule-the-world--tears-for-fears",
    "mr-jones--counting-crows",
    "lavender-girl--caamp",
    "bloom--the-paper-kites",
    "little-bitty-pretty-one--thurston-harris-the-sharps",
    "back-pocket--vulfpeck",
    "god-made-me--andrew-peterson-randall-goodgame",
    "tractor-tractor--andrew-peterson-randall-goodgame",
    "settle-in-my-child-and-sleep--andrew-peterson",
    "the-lord-bless-and-keep-you--andrew-peterson",
    "baby-beluga--raffi",
    "follow-the-light--brandon-engman-phil-wickham-angel",
    "girl-dad--zoe-levert",
    "spooky-scary-skeletons-radio-edit-break--andrew-gold",
)
PLAYLIST_49_NEW_IDS = tuple(
    asset_id for asset_id in PLAYLIST_49_IDS if asset_id not in SLICE_IDS and asset_id != "here-comes-the-sun--the-beatles"
)


@pytest.fixture(scope="module")
def stored_assets():
    # Approved artwork is local-only (gitignored), so a fresh clone has no assets/sprites library.
    # These tests verify the library when it is present and skip cleanly when it is not.
    if not SPRITES_DIR.is_dir():
        pytest.skip("Approved sprite library not present at assets/sprites (local-only, not committed).")
    stored = AssetStore(SPRITES_DIR).list_assets()
    if not stored:
        pytest.skip("Approved sprite library at assets/sprites is empty (local-only, not committed).")
    return stored


def by_id(stored_assets):
    return {item.asset_id: item.asset for item in stored_assets}


def bbox_width(grid: tuple[str, ...]) -> int:
    xs = [x for row in grid for x, ch in enumerate(row) if ch != "."]
    return max(xs) - min(xs) + 1


def test_repository_contains_varied_approved_examples(stored_assets):
    assert len(stored_assets) == 58
    assets = by_id(stored_assets)
    assert set(assets) == BENCHMARK_IDS | LEGACY_IDS | set(PLAYLIST_49_IDS)
    assert len(PLAYLIST_49_IDS) == 49 and len(set(PLAYLIST_49_IDS)) == 49
    assert len(PLAYLIST_49_NEW_IDS) == 43

    strategies = {item.asset.authoring_strategy for item in stored_assets}
    assert strategies == {"ai_assisted", "deterministic"}
    assert sum(1 for item in stored_assets if item.asset.authoring_strategy == "ai_assisted") == 54
    assert sum(1 for item in stored_assets if item.asset.authoring_strategy == "deterministic") == 4
    assert {item.asset.schema_version for item in stored_assets} == {"1.0", "1.1"}

    animation_types = {item.asset.animation.type for item in stored_assets}
    assert {"authored", "bob", "sway", "sparkle"} <= animation_types
    sizes = {(item.asset.width, item.asset.height) for item in stored_assets}
    assert {(32, 32), (16, 16)} <= sizes

    for item in stored_assets:
        asset = item.asset
        result = validate_asset(asset)
        assert result.is_valid, [issue.message for issue in result.issues]
        quality = assess_quality(asset)
        assert quality.ok, quality.findings

        assert asset.song.title and asset.song.artist
        assert 5 <= quality.opaque_colors <= 12
        assert 0.20 <= quality.occupancy <= 0.80
        assert asset.visual_subject and asset.source_rationale
        provenance_types = {entry.type for entry in asset.provenance}
        assert provenance_types == {"verified", "interpretation"}
        assert any(entry.source for entry in asset.provenance if entry.type == "verified")

        # Approved artwork is stored permanently and alone: no GIFs or previews.
        assert item.path.parent.name == item.asset_id
        assert sorted(path.name for path in item.path.parent.iterdir()) == ["sprite.json"]

    # Benchmark icons and all 49 playlist icons follow the 16x16 standard; older examples remain valid legacy assets.
    for asset_id in BENCHMARK_IDS | set(PLAYLIST_49_IDS):
        assert assets[asset_id].schema_version == "1.1"
        assert (assets[asset_id].width, assets[asset_id].height) == (16, 16)
    for asset_id in LEGACY_IDS:
        assert assets[asset_id].schema_version == "1.0"


def test_playlist_slice_01_first_five_songs_are_native_16x16_ai_icons(stored_assets):
    assets = by_id(stored_assets)
    slugs = {SongInfo(t, a).slug for t, a in (
        ("Chattermax", "The Bluey Music Team"),
        ("Walking on Sunshine", "Katrina and the Waves"),
        ("Don't Stop Me Now", "Queen"),
        ("September", "Earth, Wind & Fire"),
        ("Beat It", "Michael Jackson"),
    )}
    assert set(SLICE_IDS) == slugs
    assert set(SLICE_IDS) <= set(assets)
    for asset_id in SLICE_IDS:
        asset = assets[asset_id]
        assert asset.schema_version == "1.1"
        assert asset.authoring_strategy == "ai_assisted"
        assert (asset.width, asset.height) == (16, 16)
        assert asset.animation.type == "authored"
        assert asset.animation.frame_count == len(asset.frames) == 4
        assert asset.grid == asset.frames[0].grid
        durations = asset.animation.effective_durations()
        assert len(durations) == 4 and len(set(durations)) > 1
        assert all(value >= 70 and value % 10 == 0 for value in durations)
        grids = [frame.grid for frame in asset.frames]
        for index in range(4):
            assert grids[index] != grids[(index + 1) % 4], (asset_id, index)
        assert validate_asset(asset).is_valid
        quality = assess_quality(asset)
        assert quality.ok, quality.findings
        assert 6 <= quality.opaque_colors <= 9
        assert 0.35 <= quality.occupancy <= 0.50
        assert "16x16" in (asset.notes or "")
        assert {entry.type for entry in asset.provenance} == {"verified", "interpretation"}

    # Each icon keeps its subject anchored while the action moves.
    chatter = assets["chattermax--the-bluey-music-team"]
    assert [frame.name for frame in chatter.frames] == ["perch", "chatter-up", "chatter-down", "flap-up"]
    assert chatter.animation.effective_durations() == (300, 90, 100, 90)
    assert len({frame.grid[11:15] for frame in chatter.frames}) == 1  # lower body and feet stay fixed

    sunshine = assets["walking-on-sunshine--katrina-and-the-waves"]
    assert [frame.name for frame in sunshine.frames] == ["stand", "step-left", "stand-again", "step-right"]
    assert sunshine.animation.effective_durations() == (180, 110, 180, 110)
    assert sunshine.frames[0].grid == sunshine.frames[2].grid
    assert sunshine.frames[0].grid[:10] == sunshine.frames[1].grid[:10]  # sun face stays anchored

    rocket = assets["don-t-stop-me-now--queen"]
    assert [frame.name for frame in rocket.frames] == ["burn", "pulse", "flicker", "burn-again"]
    assert rocket.animation.effective_durations() == (240, 90, 140, 90)
    # The rocket body (columns 4..11, rows 0..11) stays anchored while flame and stars animate.
    anchors = {tuple(row[4:12] for row in frame.grid[:12]) for frame in rocket.frames}
    assert len(anchors) == 1

    calendar = assets["september--earth-wind-fire"]
    assert [frame.name for frame in calendar.frames] == ["leaf-A", "leaf-B", "leaf-C", "leaf-D"]
    assert calendar.animation.effective_durations() == (190, 130, 190, 130)
    calendar_anchor = [row[:11] for row in calendar.frames[0].grid]
    for frame in calendar.frames:
        # The calendar page, ring, and "21" columns never move; only the leaf at x>=12 changes.
        assert [row[:11] for row in frame.grid] == calendar_anchor

    guitar = assets["beat-it--michael-jackson"]
    assert [frame.name for frame in guitar.frames] == ["riff", "crackle", "answer", "snap"]
    assert guitar.animation.effective_durations() == (230, 90, 150, 90)
    assert guitar.grid == guitar.frames[0].grid
    assert len({frame.grid for frame in guitar.frames}) == 4  # every lightning pattern is distinct
    assert len({frame.grid[7:] for frame in guitar.frames}) == 1  # guitar body rows stay fixed


def test_playlist_all_49_new_icons_follow_the_16x16_authored_standard(stored_assets):
    assets = by_id(stored_assets)
    for asset_id in PLAYLIST_49_NEW_IDS:
        asset = assets[asset_id]
        assert asset.schema_version == "1.1"
        assert asset.authoring_strategy == "ai_assisted"
        assert (asset.width, asset.height) == (16, 16)
        assert asset.animation.type == "authored"
        assert asset.animation.params == {}
        assert asset.animation.frame_count == len(asset.frames) == 4
        assert asset.grid == asset.frames[0].grid
        durations = asset.animation.effective_durations()
        assert len(durations) == 4 and len(set(durations)) > 1
        assert all(value >= 70 and value % 10 == 0 for value in durations)
        grids = [frame.grid for frame in asset.frames]
        for index in range(4):
            assert grids[index] != grids[(index + 1) % 4], (asset_id, index)
        result = validate_asset(asset)
        assert result.is_valid, [issue.message for issue in result.issues]
        quality = assess_quality(asset)
        assert quality.ok, (asset_id, quality.findings)
        assert 5 <= quality.opaque_colors <= 12
        assert 0.20 <= quality.occupancy <= 0.80
        assert quality.margins and min(quality.margins.values()) >= 1
        assert "16x16" in (asset.notes or "")
        assert {entry.type for entry in asset.provenance} == {"verified", "interpretation"}
        assert any(entry.source and entry.source != "draft_full_49.txt" for entry in asset.provenance if entry.type == "verified")

    # Recovered playlist metadata: track 41 had a missing header but its file path names Back Pocket by Vulfpeck.
    back_pocket = assets["back-pocket--vulfpeck"]
    assert (back_pocket.song.title, back_pocket.song.artist) == ("Back Pocket", "Vulfpeck")
    assert any("missing" in entry.note.lower() and "Back Pocket" in entry.note
               for entry in back_pocket.provenance if entry.type == "verified")

    # Track 24's artist used a control character in the source header and was sanitized to 'half alive'.
    assert assets["sophie-s-house--half-alive"].song.artist == "half alive"
    # Tracks 20 and 49 use cleaned playlist titles.
    assert assets["i-knew-it-i-knew-you--taylor-swift"].song.title == "I Knew It, I Knew You"
    assert assets["spooky-scary-skeletons-radio-edit-break--andrew-gold"].song.title == (
        "Spooky Scary Skeletons (Radio Edit) BREAK"
    )
    # Track 34 reuses the existing approved Here Comes the Sun benchmark rather than duplicating it.
    assert assets["here-comes-the-sun--the-beatles"].authoring_strategy == "deterministic"
    assert sum(1 for item in stored_assets if item.asset_id == "here-comes-the-sun--the-beatles") == 1


def test_playlist_all_49_batch_reuses_and_renders_all_forty_nine(stored_assets, tmp_path):
    service = SongSpriteService(store=AssetStore(SPRITES_DIR))
    out_root = tmp_path / "playlist_all_49"
    result = service.batch(REPO_ROOT / "fixtures" / "playlist_all_49.json", out_root=out_root)

    assert result.succeeded == 49 and result.failed == 0
    assert [entry.asset_id for entry in result.entries] == list(PLAYLIST_49_IDS)
    assert all(entry.status == "ok" and entry.reused is True for entry in result.entries)
    batch_manifest = json.loads(result.manifest_path.read_text(encoding="utf-8"))
    assert batch_manifest["total"] == 49
    assert batch_manifest["succeeded"] == 49 and batch_manifest["failed"] == 0
    assert all(entry["reused"] is True for entry in batch_manifest["songs"])

    assets = by_id(stored_assets)
    for entry in result.entries:
        asset = assets[entry.asset_id]
        assert (out_root / entry.gif).is_file()
        assert (out_root / entry.preview).is_file()
        assert (out_root / entry.frames_preview).is_file()
        song_manifest = json.loads((out_root / entry.manifest).read_text(encoding="utf-8"))
        gif = song_manifest["gif"]
        assert song_manifest["asset_reused"] is True
        assert gif["width"] == 16 and gif["height"] == 16
        assert gif["frame_count"] == asset.animation.frame_count
        assert gif["frame_durations_ms"] == list(asset.animation.effective_durations())
        assert gif["loop"] == 0
        assert gif["transparent_index"] == 0
        assert gif["disposal"] == 2
        assert gif["verified"] is True

    # The export helper copies the rendered GIFs into one flat, ordered folder.
    script = REPO_ROOT / "scripts" / "export_final_gifs.py"
    spec = importlib.util.spec_from_file_location("export_final_gifs", script)
    assert spec is not None and spec.loader is not None
    export_module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(export_module)
    export_dir = tmp_path / "final_gifs"
    written = export_module.export_gifs(
        REPO_ROOT / "fixtures" / "playlist_all_49.json", out_root, export_dir
    )
    assert len(written) == 49
    names = sorted(path.name for path in export_dir.glob("*.gif"))
    assert names == [path.name for path in written]
    assert names[0] == "01 - The Bluey Music Team - Chattermax.gif"
    assert names[33] == "34 - The Beatles - Here Comes the Sun.gif"
    assert names[40] == "41 - Vulfpeck - Back Pocket.gif"
    assert names[48] == "49 - Andrew Gold - Spooky Scary Skeletons (Radio Edit) BREAK.gif"
    for entry, destination in zip(result.entries, written):
        assert destination.read_bytes() == (out_root / entry.gif).read_bytes()

    # Existing GIFs in the export folder are replaced, not accumulated.
    (export_dir / "stale.gif").write_bytes(b"stale")
    export_module.export_gifs(REPO_ROOT / "fixtures" / "playlist_all_49.json", out_root, export_dir)
    assert not (export_dir / "stale.gif").exists()
    assert len(list(export_dir.glob("*.gif"))) == 49


def test_benchmark_icons_are_native_16x16_with_expressive_authored_animation(stored_assets):
    assets = {asset_id: by_id(stored_assets)[asset_id] for asset_id in BENCHMARK_IDS}

    for asset_id, asset in assets.items():
        assert asset.animation.type == "authored", asset_id
        assert asset.animation.params == {}
        assert asset.frames, asset_id
        assert asset.animation.frame_count == len(asset.frames) in (4, 5)
        assert asset.grid == asset.frames[0].grid
        durations = asset.animation.effective_durations()
        assert len(durations) == asset.animation.frame_count
        assert len(set(durations)) > 1, f"{asset_id} should use per-frame timing, not a metronome"
        assert all(value >= 70 and value % 10 == 0 for value in durations)
        assert asset.animation.frame_duration_ms % 10 == 0

        # Every adjacent pair, including the loop seam, is a different pose: no dead frames.
        grids = [frame.grid for frame in asset.frames]
        for index in range(len(grids)):
            assert grids[index] != grids[(index + 1) % len(grids)], (asset_id, index)

        quality = assess_quality(asset)
        assert 5 <= quality.opaque_colors <= 12
        assert 0.25 <= quality.occupancy <= 0.65
        assert quality.margins and min(quality.margins.values()) >= 1
        assert "16x16" in (asset.notes or ""), asset_id

        frames = generate_frames(asset)
        assert [frame.duration_ms for frame in frames] == list(durations)
        for frame in frames:
            assert len(frame.grid) == 16 and all(len(row) == 16 for row in frame.grid)
            assert all(ch == "." for ch in frame.grid[0] + frame.grid[-1])
            assert all(row[0] == "." and row[-1] == "." for row in frame.grid)

    # Sun: deterministic, ray shimmer plus a wink.
    sun = assets["here-comes-the-sun--the-beatles"]
    assert sun.authoring_strategy == "deterministic"
    assert [frame.name for frame in sun.frames] == ["glow", "shimmer", "wink", "wink-glow"]
    assert sun.animation.effective_durations() == (620, 110, 280, 110)
    assert "wink" in sun.visual_subject.lower()

    # Owl: AI-authored glance and blink; closed frame has no amber iris pixels.
    owl = assets["hedwig-s-theme--john-williams"]
    assert owl.authoring_strategy == "ai_assisted"
    assert [frame.name for frame in owl.frames] == [
        "awake", "glance-left", "half-blink", "closed", "half-open",
    ]
    assert owl.animation.effective_durations() == (700, 420, 70, 150, 70)
    assert sum(row.count("Y") for row in owl.frames[0].grid) > 0
    assert sum(row.count("Y") for row in owl.frames[3].grid) == 0
    assert owl.frames[1].grid != owl.frames[0].grid  # pupils actually glance
    assert owl.frames[2].grid == owl.frames[4].grid  # half-closed on the way in and out

    # Candle: only the flame rows change; wick, wax body, and brass dish stay put.
    candle = assets["candle-in-the-wind--elton-john"]
    assert candle.authoring_strategy == "ai_assisted"
    assert [frame.name for frame in candle.frames] == [
        "tall", "lean-right", "wide", "lean-left", "short",
    ]
    assert candle.animation.effective_durations() == (380, 110, 130, 110, 120)
    for frame in candle.frames:
        assert frame.grid[6:] == candle.frames[0].grid[6:]
    flame_shapes = {frame.grid[1:6] for frame in candle.frames}
    assert len(flame_shapes) == 5

    # Butterfly: articulated wings open wide, fold, and reopen around a fixed body.
    butterfly = assets["butterfly--crazy-town"]
    assert butterfly.authoring_strategy == "ai_assisted"
    assert [frame.name for frame in butterfly.frames] == [
        "wings-open", "wings-half", "wings-closed", "wings-half-again",
    ]
    assert butterfly.animation.effective_durations() == (220, 90, 140, 90)
    assert [bbox_width(frame.grid) for frame in butterfly.frames] == [14, 10, 6, 10]
    assert butterfly.frames[1].grid == butterfly.frames[3].grid


def test_legacy_examples_stay_valid_and_sun_matches_the_current_template(stored_assets):
    assets = by_id(stored_assets)
    for asset_id in LEGACY_IDS:
        asset = assets[asset_id]
        assert asset.schema_version == "1.0"
        assert validate_asset(asset).is_valid
        assert assess_quality(asset).ok
    # Legacy AI-authored sprites remain readable, untouched artwork from before the 16x16 standard.
    for asset_id in ("never-gonna-give-you-up--rick-astley", "thriller--michael-jackson", "ghostbusters--ray-parker-jr"):
        assert assets[asset_id].authoring_strategy == "ai_assisted"
        assert "AI-assisted" in (assets[asset_id].notes or "")

    # The legacy sun template remains reproducible, while new deterministic
    # authoring now chooses the richer sunrise motif with structured design data.
    from song_sprite_gif.templates import build_template

    sun = assets["here-comes-the-sun--the-beatles"]
    legacy = build_template("sun")
    assert legacy.palette == sun.palette
    assert legacy.grid == sun.grid
    assert legacy.frames == sun.frames
    assert legacy.animation == sun.animation
    assert legacy.visual_subject == sun.visual_subject
    assert sun.source_rationale.startswith(legacy.rationale_note)

    resolver = SongContextResolver()
    context = resolver.resolve(sun.song.title, sun.song.artist)
    regenerated = DeterministicAuthoring().author(AuthoringRequest(context))
    assert regenerated.schema_version == "1.2"
    assert regenerated.authoring_strategy == "deterministic"
    assert regenerated.design is not None
    assert regenerated.visual_subject != sun.visual_subject
    assert validate_asset(regenerated).is_valid


def test_playlist_slice_batch_reuses_and_renders_all_five(stored_assets, tmp_path):
    service = SongSpriteService(store=AssetStore(SPRITES_DIR))
    out_root = tmp_path / "playlist_slice_01"
    result = service.batch(REPO_ROOT / "fixtures" / "playlist_slice_01.json", out_root=out_root)

    assert result.succeeded == 5 and result.failed == 0
    assert [entry.asset_id for entry in result.entries] == list(SLICE_IDS)
    assert all(entry.status == "ok" and entry.reused is True for entry in result.entries)
    batch_manifest = json.loads(result.manifest_path.read_text(encoding="utf-8"))
    assert batch_manifest["total"] == 5
    assert batch_manifest["succeeded"] == 5 and batch_manifest["failed"] == 0
    assert all(entry["reused"] is True for entry in batch_manifest["songs"])

    assets = by_id(stored_assets)
    for entry in result.entries:
        asset = assets[entry.asset_id]
        assert (out_root / entry.gif).is_file()
        assert (out_root / entry.preview).is_file()
        assert (out_root / entry.frames_preview).is_file()
        song_manifest = json.loads((out_root / entry.manifest).read_text(encoding="utf-8"))
        gif = song_manifest["gif"]
        assert song_manifest["asset_reused"] is True
        assert gif["width"] == 16 and gif["height"] == 16
        assert gif["frame_count"] == 4
        assert gif["frame_durations_ms"] == list(asset.animation.effective_durations())
        assert gif["cycle_duration_ms"] == sum(asset.animation.effective_durations())
        assert gif["loop"] == 0
        assert gif["transparent_index"] == 0
        assert gif["disposal"] == 2
        assert gif["verified"] is True


def test_example_and_benchmark_song_fixtures_list_approved_songs(stored_assets):
    approved_keys = {item.asset.song.key for item in stored_assets}

    examples = json.loads((REPO_ROOT / "fixtures" / "example_songs.json").read_text(encoding="utf-8"))
    assert len(examples) == 7
    for entry in examples:
        key = SongInfo(entry["title"], entry.get("artist")).key
        assert key in approved_keys
    assert len({SongInfo(entry["title"], entry.get("artist")).key for entry in examples}) == 7

    benchmark = json.loads(
        (REPO_ROOT / "fixtures" / "benchmark_songs.json").read_text(encoding="utf-8")
    )
    assert len(benchmark) == 4
    benchmark_keys = {SongInfo(entry["title"], entry.get("artist")).key for entry in benchmark}
    assert len(benchmark_keys) == 4
    assert benchmark_keys <= approved_keys
    benchmark_slugs = {SongInfo(entry["title"], entry.get("artist")).slug for entry in benchmark}
    assert benchmark_slugs == BENCHMARK_IDS

    slice_songs = json.loads(
        (REPO_ROOT / "fixtures" / "playlist_slice_01.json").read_text(encoding="utf-8")
    )
    assert [(entry["title"], entry.get("artist")) for entry in slice_songs] == [
        ("Chattermax", "The Bluey Music Team"),
        ("Walking on Sunshine", "Katrina and the Waves"),
        ("Don't Stop Me Now", "Queen"),
        ("September", "Earth, Wind & Fire"),
        ("Beat It", "Michael Jackson"),
    ]
    slice_slugs = tuple(SongInfo(entry["title"], entry.get("artist")).slug for entry in slice_songs)
    assert slice_slugs == SLICE_IDS
    approved_slugs = {item.asset_id for item in stored_assets}
    assert set(slice_slugs) <= approved_slugs

    all_songs = json.loads(
        (REPO_ROOT / "fixtures" / "playlist_all_49.json").read_text(encoding="utf-8")
    )
    assert len(all_songs) == 49
    assert [entry["title"] for entry in all_songs[:5]] == [
        "Chattermax",
        "Walking on Sunshine",
        "Don't Stop Me Now",
        "September",
        "Beat It",
    ]
    assert all(entry.get("artist") for entry in all_songs)
    assert all_songs[33] == {"title": "Here Comes the Sun", "artist": "The Beatles"}
    assert all_songs[40] == {"title": "Back Pocket", "artist": "Vulfpeck"}
    all_slugs = tuple(SongInfo(entry["title"], entry.get("artist")).slug for entry in all_songs)
    assert all_slugs == PLAYLIST_49_IDS
    assert set(all_slugs) == set(PLAYLIST_49_IDS) <= approved_slugs
    assert len(set(all_slugs)) == 49


def test_all_approved_examples_reuse_and_render_deterministically(stored_assets, tmp_path):
    service = SongSpriteService(store=AssetStore(SPRITES_DIR))
    out_root = tmp_path / "examples_out"

    for item in stored_assets:
        asset = item.asset
        durations = list(asset.animation.effective_durations())
        first = service.generate(asset.song.title, asset.song.artist, out_root=out_root)
        assert first.reused is True
        assert first.asset == asset
        assert first.asset_id == item.asset_id
        assert first.stored_path == item.path
        manifest = first.render.manifest
        assert manifest["asset_reused"] is True
        assert manifest["asset"]["authoring_strategy"] == asset.authoring_strategy
        assert manifest["gif"]["verified"] is True
        assert manifest["gif"]["frame_count"] == asset.animation.frame_count
        assert manifest["gif"]["frame_durations_ms"] == durations
        assert manifest["gif"]["cycle_duration_ms"] == sum(durations)
        assert manifest["gif"]["width"] == asset.width
        assert manifest["gif"]["height"] == asset.height
        assert manifest["quality"]["findings"] == []

        with Image.open(first.render.gif_path) as image:
            assert image.size == (asset.width, asset.height)
            assert image.n_frames == asset.animation.frame_count
            assert image.info["loop"] == 0
            image.seek(0)
            assert image.info["transparency"] == 0
            for index in range(image.n_frames):
                image.seek(index)
                assert image.info["duration"] == durations[index]
                assert image.disposal_method == 2
                alphas = image.convert("RGBA").tobytes()[3::4]
                assert 0 in alphas and 255 in alphas

        with Image.open(first.render.preview_path) as preview:
            assert preview.size == (asset.width * 8, asset.height * 8)

        gif_bytes = first.render.gif_path.read_bytes()
        preview_bytes = first.render.preview_path.read_bytes()
        sheet_bytes = first.render.contact_sheet_path.read_bytes()
        manifest_bytes = first.render.manifest_path.read_bytes()

        second = service.generate(asset.song.title, asset.song.artist, out_root=out_root)
        assert second.reused is True
        assert second.render.gif_path.read_bytes() == gif_bytes
        assert second.render.preview_path.read_bytes() == preview_bytes
        assert second.render.contact_sheet_path.read_bytes() == sheet_bytes
        assert second.render.manifest_path.read_bytes() == manifest_bytes

        frames = generate_frames(asset)
        assert [frame.index for frame in frames] == list(range(asset.animation.frame_count))
        for frame, duration in zip(frames, durations):
            assert frame.duration_ms == duration
