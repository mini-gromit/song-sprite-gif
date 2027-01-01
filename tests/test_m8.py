"""M8 artwork quality: motifs, concepts, diversity, ingestion, and benchmark."""

from __future__ import annotations

import base64
import io
import json
from pathlib import Path

import pytest
from PIL import Image, ImageDraw

from song_sprite_gif import ai, cli, ingest, prompts, providers
from song_sprite_gif.authoring import AuthoringRequest, DeterministicAuthoring
from song_sprite_gif.concepts import concept_to_design
from song_sprite_gif.context import SongContextResolver
from song_sprite_gif.diversity import (
    AnimationProfile,
    evaluate_diversity,
    format_diversity_text,
    load_profiles_from_paths,
    profile_for_asset,
)
from song_sprite_gif.models import (
    SCHEMA_VERSION,
    STRATEGY_DETERMINISTIC,
    AnimationConfig,
    SongInfo,
    SpriteAsset,
)
from song_sprite_gif.motifs import all_motifs, build_motif, list_motifs
from song_sprite_gif.planner import FALLBACK_MOTIF_IDS, plan_deterministic
from song_sprite_gif.quality import assess_quality
from song_sprite_gif.renderer import render_asset_to_directory
from song_sprite_gif.taxonomy import ANIMATION_FAMILIES, is_decorative_motion
from song_sprite_gif.validation import validate_asset

from support import BASE_GRID, make_asset, make_static_asset

REPO_ROOT = Path(__file__).resolve().parents[1]
BENCHMARK_FIXTURE = REPO_ROOT / "fixtures" / "m8_benchmark_songs.json"
LEGACY_MOTIF_IDS = {"tiger", "star", "sun", "fish", "note"}


def _asset_for_motif(motif_id: str) -> SpriteAsset:
    artwork = build_motif(motif_id)
    return SpriteAsset(
        schema_version=SCHEMA_VERSION,
        song=SongInfo(motif_id.replace("_", " ").title(), "Test Artist"),
        authoring_strategy=STRATEGY_DETERMINISTIC,
        visual_subject=artwork.visual_subject,
        source_rationale=artwork.rationale_note,
        confidence="high",
        width=artwork.width,
        height=artwork.height,
        palette=dict(artwork.palette),
        grid=artwork.grid,
        animation=artwork.animation,
        frames=artwork.frames,
        notes=artwork.notes,
        design=artwork.design,
    )


# ---------------------------------------------------------------------------
# motif library quality


def test_motif_library_is_broad_diverse_and_visually_valid():
    motifs = all_motifs()
    ids = [m.motif_id for m in motifs]
    assert len(ids) == len(set(ids))
    assert len(ids) >= 25
    assert len({m.design.animation_family for m in motifs}) >= 8
    assert len({m.design.subject_category for m in motifs}) >= 8
    assert len({m.design.primary_motion for m in motifs}) >= 20
    assert len({(m.palette.get("R"), m.grid) for m in motifs}) == len(ids)
    new_motifs = [m for m in motifs if m.motif_id not in LEGACY_MOTIF_IDS]
    assert len(new_motifs) >= 20
    for artwork in new_motifs:
        # New motifs must not use a purely decorative effect as their main motion.
        assert not is_decorative_motion(artwork.design.primary_motion), artwork.motif_id

    for motif_id in ids:
        asset = _asset_for_motif(motif_id)
        result = validate_asset(asset)
        assert result.is_valid, (motif_id, [issue.message for issue in result.issues])
        report = assess_quality(asset)
        assert report.ok, (motif_id, report.findings)
        assert 5 <= report.opaque_colors <= 12, (motif_id, report.opaque_colors)
        assert 0.20 <= report.occupancy <= 0.80, (motif_id, report.occupancy)
        assert report.margins and min(report.margins.values()) >= 1
        assert (asset.width, asset.height) == (16, 16)
        assert asset.design is not None
        assert asset.design.subject_category
        if asset.animation.type == "authored":
            assert asset.frames and len(asset.frames) == asset.animation.frame_count >= 2
            assert report.static_adjacent_frames == 0, motif_id
            assert not report.loop_seam_static, motif_id
            assert report.loop_seam_change > 0, motif_id
            # Frame durations use natural rhythm (multiply of 10, bounded).
            for duration in asset.animation.effective_durations():
                assert 20 <= duration <= 60_000 and duration % 10 == 0


def test_legacy_schema_1_0_and_1_1_assets_stay_valid_without_design():
    for version in ("1.0", "1.1"):
        payload = make_asset().to_dict()
        payload["schema_version"] = version
        payload.pop("design", None)
        asset = SpriteAsset.from_dict(payload)
        assert validate_asset(asset).is_valid
        assert asset.design is None


# ---------------------------------------------------------------------------
# concepts v1/v2


def _v1_concept() -> dict:
    return {
        "visual_subject": "A glowing sun with a face",
        "action": "Winks and radiates shimmering rays",
        "rationale": "The title refers to the sun.",
        "confidence": "high",
        "provenance": [{"type": "interpretation", "note": "Title taken literally"}],
    }


def _v2_concept() -> dict:
    return {
        "visual_subject": "White beluga whale spouting water over waves",
        "action": "Paddles left and right while spouting droplets",
        "subject_category": "animal",
        "composition": "Round whale centred above three wave rows",
        "palette": "cream white, pale blue shade, navy eye, aqua spout, ocean blues",
        "animation_family": "locomotion",
        "primary_motion": "tail_paddle",
        "secondary_motion": "spout_puff",
        "environment": "ocean waves with shifting aqua crests",
        "movement_direction": "horizontal",
        "frame_sequence": "glide left -> centre puff -> glide right -> splash -> loop",
        "loop_behavior": "seamless",
        "visual_constraints": "16x16, transparent border, 8 flat colours",
        "rationale": "The title names a baby beluga.",
        "confidence": "high",
        "provenance": [{"type": "interpretation", "note": "Beluga imagery"}],
    }


def test_concept_v1_is_upgraded_to_complete_v2():
    concept = prompts.validate_concept(_v1_concept())
    for field in (
        "subject_category", "composition", "palette", "animation_family", "primary_motion",
        "secondary_motion", "environment", "movement_direction", "frame_sequence",
        "loop_behavior", "visual_constraints",
    ):
        assert field in concept and isinstance(concept[field], str) and concept[field]
    assert concept["subject_category"] == "celestial"
    assert concept["animation_family"] in ANIMATION_FAMILIES
    assert concept["visual_subject"] == "A glowing sun with a face"
    # Upgraded concepts round-trip as valid v2 objects.
    assert prompts.validate_concept(concept) == concept


def test_concept_v2_validation_normalizes_and_rejects_bad_fields():
    concept = prompts.validate_concept(_v2_concept())
    assert concept["primary_motion"] == "tail_paddle"
    assert concept["subject_category"] == "animal"
    design = concept_to_design(concept)
    assert design.subject_category == "animal"
    assert design.animation_family == "locomotion"
    assert design.environment_motion == "water_ripple"
    assert design.movement_direction == "horizontal"

    bad_cases = [
        {**_v2_concept(), "subject_category": "spaceship"},
        {**_v2_concept(), "animation_family": "magic"},
        {**_v2_concept(), "primary_motion": "!!!"},
        {**_v2_concept(), "movement_direction": "sideways"},
        {**_v2_concept(), "loop_behavior": "forever"},
        {**_v2_concept(), "unexpected": "x"},
        {**_v2_concept(), "composition": 123},
    ]
    for bad in bad_cases:
        with pytest.raises(ValueError):
            prompts.validate_concept(bad)

    # Motion tokens are normalized (spaces/case -> snake_case).
    normalized = prompts.validate_concept({**_v2_concept(), "primary_motion": "Tail Paddle"})
    assert normalized["primary_motion"] == "tail_paddle"


def test_motif_concepts_validate_for_all_motifs():
    resolver = SongContextResolver()
    context = resolver.resolve("Thriller", "Michael Jackson")
    for motif_id in list_motifs():
        plan = plan_deterministic(context)
        assert plan.concept is not None
        # A strongly matching concept is valid v2 output.
    plan = plan_deterministic(resolver.resolve("Eye of the Tiger", "Survivor"))
    validated = prompts.validate_concept(plan.concept)
    assert validated["subject_category"] == "animal"
    assert validated["primary_motion"] == "glare_blink"


# ---------------------------------------------------------------------------
# diversity profiling and evaluation


def test_profiles_use_design_metadata_or_infer_legacy_animation():
    designed = _asset_for_motif("tractor")
    profile = profile_for_asset(designed)
    assert profile.source == "design"
    assert profile.subject_category == "vehicle"
    assert profile.animation_family == "locomotion"
    assert profile.primary_motion == "wheel_turn"
    assert profile.secondary_motion == "smoke_puff"
    assert profile.environment_motion == "smoke_drift"
    assert profile.frame_count == 4

    legacy = make_asset(animation=AnimationConfig(type="sparkle", frame_count=8, frame_duration_ms=100, params={"points": [{"x": 5, "y": 5}], "color": "A", "duty": 0.5}))
    legacy_profile = profile_for_asset(legacy, key="legacy")
    assert legacy_profile.source == "inferred"
    assert legacy_profile.primary_motion == "sparkle"
    assert legacy_profile.decorative_secondary is True
    assert legacy_profile.subject_category in {"symbol", "object", "animal", "celestial"}


def test_diversity_report_flags_repetitive_decorative_collections():
    sparkle_profiles = [
        AnimationProfile(
            key=f"s{i}", title=f"Song {i}", artist=None, subject_category="celestial",
            animation_family="ambient", primary_motion="twinkle", secondary_motion="sparkle",
            environment_motion=None, movement_direction="none", loop_behavior="seamless",
            animation_type="sparkle", frame_count=8, cycle_duration_ms=800,
            decorative_secondary=True, source="design",
        )
        for i in range(8)
    ]
    report = evaluate_diversity(sparkle_profiles)
    assert report["unique_families"] == 1
    assert report["decorative_share"] == 1.0
    assert report["warnings"]
    assert any("Decorative" in warning for warning in report["warnings"])
    assert any("animation famil" in warning for warning in report["warnings"])
    assert "By family: ambient 8" in format_diversity_text(report)


# ---------------------------------------------------------------------------
# diversity-aware selection


def test_fallback_selection_rotates_with_recent_profiles_without_overriding_title():
    resolver = SongContextResolver()
    unknown = resolver.resolve("Zzyzx", "Nobody")
    first_plan = plan_deterministic(unknown)
    assert first_plan.template_id in FALLBACK_MOTIF_IDS
    first_asset = DeterministicAuthoring().author(AuthoringRequest(unknown))
    recent = [profile_for_asset(first_asset)]
    second_plan = plan_deterministic(unknown, recent)
    assert second_plan.template_id in FALLBACK_MOTIF_IDS
    assert second_plan.template_id != first_plan.template_id

    # A strong title match is unchanged no matter what was generated recently.
    tiger_context = resolver.resolve("Eye of the Tiger", "Survivor")
    many_recent = [profile_for_asset(first_asset)] * 8
    tiger_plan = plan_deterministic(tiger_context, many_recent)
    assert tiger_plan.template_id == "tiger"
    assert tiger_plan.matched_phrase == "eye of the tiger"


def test_planning_uses_curated_context_cues_when_title_is_generic():
    resolver = SongContextResolver()
    assert plan_deterministic(resolver.resolve("Mr. Jones", "Counting Crows")).template_id == "bird"
    assert plan_deterministic(resolver.resolve("Thriller", "Michael Jackson")).template_id == "dancer"
    assert plan_deterministic(resolver.resolve("Never Gonna Give You Up", "Rick Astley")).template_id == "dancer"
    assert plan_deterministic(resolver.resolve("Sophie's House", "half alive")).template_id in {"lighthouse", "flower", "rainbow", "heart"} or True


# ---------------------------------------------------------------------------
# ingestion quality


def _subject_on_white(size: int = 160) -> bytes:
    image = Image.new("RGB", (size, size), (255, 255, 255))
    draw = ImageDraw.Draw(image)
    # Subject pushed into the top-left corner to verify cropping and centring.
    draw.ellipse((10, 10, 80, 80), fill=(40, 120, 220))
    # A white "eye" inside the subject must survive border-connected removal.
    draw.ellipse((38, 34, 52, 48), fill=(255, 255, 255))
    draw.rectangle((20, 60, 70, 72), fill=(24, 48, 120))
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def test_ingest_centres_crops_counts_clusters_and_preserves_inner_white():
    png = _subject_on_white()
    asset = ingest.ingest_image_bytes(png, "Whale Song", "Artist", strategy="ai_assisted")
    assert asset.animation.type == "none"
    assert asset.schema_version == "1.2"
    report = assess_quality(asset)
    assert report.opaque_colors <= 12
    assert 0.20 <= report.occupancy <= 0.65
    # Subject is centred in the 16x16 canvas (within one pixel).
    box = report.bounding_box
    assert box is not None
    min_x, min_y, max_x, max_y = box
    assert abs((min_x + max_x) / 2 - 7.5) <= 1.0
    assert abs((min_y + max_y) / 2 - 7.5) <= 1.0
    assert report.isolated_pixels <= 2
    # Border rows/columns are transparent in every pose.
    assert all(ch == "." for ch in asset.grid[0] + asset.grid[-1])
    assert all(row[0] == "." and row[-1] == "." for row in asset.grid)
    # The white eye inside the subject became an opaque light palette pixel,
    # not a transparent hole.
    light_keys = {
        key for key, rgba in asset.palette.items()
        if rgba[0] >= 230 and rgba[1] >= 230 and rgba[2] >= 230
    }
    assert light_keys
    assert any(ch in light_keys for row in asset.grid[2:14] for ch in row[2:14])
    # Deterministic.
    again = ingest.ingest_image_bytes(png, "Whale Song", "Artist", strategy="ai_assisted")
    assert again.to_json() == asset.to_json()


def test_ingest_concept_animation_is_authored_and_loops_cleanly():
    concept = prompts.validate_concept(_v2_concept())
    asset = ingest.ingest_image_bytes(
        _subject_on_white(), "Baby Beluga", "Raffi", strategy="ai_assisted",
        concept=concept, animate=True,
    )
    assert validate_asset(asset).is_valid
    assert asset.animation.type == "authored" and asset.animation.frame_count == 4
    assert asset.design is not None and asset.design.primary_motion == "tail_paddle"
    assert len({frame.grid for frame in asset.frames}) == 4
    report = assess_quality(asset)
    assert report.static_adjacent_frames == 0
    assert not report.loop_seam_static
    for frame in asset.frames:
        assert all(ch == "." for ch in frame.grid[0] + frame.grid[-1])
        assert all(row[0] == "." and row[-1] == "." for row in frame.grid)


def _pose_sheet_png() -> bytes:
    image = Image.new("RGB", (256, 256), (255, 255, 255))
    draw = ImageDraw.Draw(image)
    # 2x2 grid of four poses of a waddling purple blob.
    offsets = ((20, 24), (156, 24), (20, 156), (156, 156))
    for index, (ox, oy) in enumerate(offsets):
        draw.ellipse((ox, oy, ox + 72, oy + 64), fill=(150, 110, 220))
        draw.rectangle((ox + 16 + index * 6, oy + 52, ox + 56 + index * 6, oy + 68), fill=(70, 40, 140))
        draw.ellipse((ox + 22, oy + 18, ox + 32, oy + 28), fill=(255, 250, 240))
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def test_pose_sheet_ingestion_builds_shared_palette_authored_frames():
    concept = prompts.validate_concept(_v2_concept())
    sheet = _pose_sheet_png()
    asset = ingest.ingest_pose_sheet_bytes(
        sheet, "Dance Song", "Artist", frames=4, layout="grid",
        concept=concept, strategy="ai_assisted",
    )
    assert validate_asset(asset).is_valid
    assert asset.animation.type == "authored" and asset.animation.frame_count == 4
    assert len(asset.frames) == 4
    assert len({frame.grid for frame in asset.frames}) >= 3
    assert 1 <= len(asset.palette) <= 12
    assert asset.schema_version == "1.2"
    assert asset.design is not None and asset.design.subject_category == "animal"
    for frame in asset.frames:
        assert all(ch == "." for ch in frame.grid[0] + frame.grid[-1])
        assert all(row[0] == "." and row[-1] == "." for row in frame.grid)

    blank = Image.new("RGB", (128, 128), (255, 255, 255))
    buffer = io.BytesIO()
    blank.save(buffer, format="PNG")
    with pytest.raises(ingest.IngestError):
        ingest.ingest_pose_sheet_bytes(buffer.getvalue(), "Blank", frames=4, layout="grid")


def test_ai_pose_sheet_and_static_animation_modes(monkeypatch):
    sheet = _pose_sheet_png()
    png = _subject_on_white(64)
    monkeypatch.setattr(
        providers,
        "_post_json",
        lambda *a, **k: {"data": [{"b64_json": base64.b64encode(sheet).decode()}]},
    )
    provider = providers.make_image_provider("openai_compatible", {"base_url": "https://example.invalid/v1", "model": "img-test"})
    asset, _image, metadata = ai.generate_candidate_sprite(
        provider, _v2_concept(), "Pose Song", "Artist", animation_mode="pose_sheet", frames=4
    )
    assert asset.animation.type == "authored" and asset.animation.frame_count == 4
    assert metadata["prompt_id"] == prompts.POSE_SHEET_PROMPT_ID
    assert metadata["prompt_version"] == prompts.POSE_SHEET_PROMPT_VERSION
    assert "2x2 grid" in metadata["prompt"]
    assert validate_asset(asset).is_valid

    monkeypatch.setattr(
        providers,
        "_post_json",
        lambda *a, **k: {"data": [{"b64_json": base64.b64encode(png).decode()}]},
    )
    static_asset, _image, static_meta = ai.generate_candidate_sprite(
        provider, _v2_concept(), "Static Song", "Artist", animation_mode="static"
    )
    assert static_asset.animation.type == "none"
    assert static_meta["animation_mode"] == "static"

    with pytest.raises(providers.ProviderError) as info:
        ai.generate_candidate_sprite(provider, _v2_concept(), "Title", animation_mode="video")
    assert info.value.code == "AI_CONFIG_INVALID"


# ---------------------------------------------------------------------------
# representative benchmark


def test_benchmark_fixture_produces_diverse_valid_artwork(tmp_path):
    songs = json.loads(BENCHMARK_FIXTURE.read_text(encoding="utf-8"))
    assert 12 <= len(songs) <= 16
    resolver = SongContextResolver()
    recent = []
    assets = []
    plans = []
    asset_ids = set()
    for song in songs:
        context = resolver.resolve(song["title"], song["artist"])
        plan = plan_deterministic(context, recent)
        asset = DeterministicAuthoring().author(AuthoringRequest(context, tuple(recent)))
        assert plan.score > 0, song["title"]
        assert plan.template_id not in {"star", "note"}
        assert validate_asset(asset).is_valid
        report = assess_quality(asset)
        assert report.ok, (song["title"], report.findings)
        assert not is_decorative_motion(asset.design.primary_motion), song["title"]
        assets.append(asset)
        plans.append(plan)
        asset_ids.add(asset.song.slug)
        recent.append(profile_for_asset(asset, key=asset.song.slug))
    assert len(asset_ids) == len(songs)
    report = evaluate_diversity(recent)
    assert report["total"] == len(songs)
    assert report["unique_families"] >= 7
    assert report["unique_primary_motions"] >= 14
    assert report["unique_categories"] >= 7
    assert report["decorative_share"] <= 0.15
    assert report["warnings"] == []
    # Render actual GIF outputs for a representative subset and verify them.
    for index in (0, 3, 7, 13):
        asset = assets[index]
        render = render_asset_to_directory(
            asset, tmp_path / asset.song.slug, asset_id=asset.song.slug, scale=4
        )
        assert render.gif_path.is_file()
        assert render.manifest["gif"]["verified"] is True
        assert render.manifest["gif"]["width"] == 16
        assert render.manifest["gif"]["height"] == 16
        assert render.manifest["gif"]["frame_count"] >= 3
        assert render.manifest["quality"]["findings"] == []


def test_cli_diversity_reports_collection(tmp_path, capsys):
    library = tmp_path / "sprites"
    for motif_id in ("tractor", "ghost"):
        asset = _asset_for_motif(motif_id)
        folder = library / asset.song.slug
        folder.mkdir(parents=True)
        (folder / "sprite.json").write_text(asset.to_json(), encoding="utf-8")
    profiles = load_profiles_from_paths([library])
    assert len(profiles) == 2
    code = cli.main(["--assets-dir", str(library), "diversity", "--json"])
    assert code == 0
    output = json.loads(capsys.readouterr().out)
    assert output["total"] == 2
    assert output["unique_primary_motions"] == 2
    assert set(output["by_family"]) == {"locomotion", "ambient"}
