"""M14 native-grid-first authoring, preservation, and animation tests."""

from __future__ import annotations

import io
import json
from dataclasses import replace

import pytest
from PIL import Image

from song_sprite_gif.animation import generate_frames
from song_sprite_gif.creative_brief import CreativeBrief, CreativeBriefError, PoseSpec
from song_sprite_gif.errors import DrawingError, ValidationError
from song_sprite_gif.ingest import (
    IngestError,
    ingest_image_bytes,
    ingest_single_subject_bytes,
)
from song_sprite_gif.models import (
    AnimationConfig,
    AuthoredFrame,
    DesignMetadata,
    ProvenanceEntry,
    SpriteAsset,
    TRANSPARENT,
)
from song_sprite_gif.native_grid import (
    SOURCE_KIND_EXTERNAL_RASTER,
    SOURCE_KIND_NATIVE_GRID,
    NativeGridError,
    classify_artwork_source,
    detect_native_grid,
    require_native_grid,
)
from song_sprite_gif.pixel_toolkit import (
    Color,
    NativeCanvas,
    NativeSprite,
    Palette,
    cheek,
    eye,
    eyes,
    mouth,
    rgb,
    sparkle,
)
from song_sprite_gif.pixelart import ArtworkCompositionError, prepare_pixel_art
from song_sprite_gif.quality import assess_quality
from song_sprite_gif.renderer import (
    asset_frames_rgba,
    frame_to_rgba,
    render_asset_to_directory,
    verify_gif,
    write_gif,
)
from song_sprite_gif.validation import validate_asset

PALETTE_MAP = {
    "K": Color((34, 30, 58), "outline / eyes"),
    "B": Color((96, 176, 232), "subject base"),
    "L": Color((184, 228, 250), "highlight"),
    "W": Color((255, 250, 240), "eye glint / white"),
    "Y": Color((255, 204, 78), "accent gold"),
    "P": Color((255, 140, 150), "cheek"),
}


def _palette() -> Palette:
    return Palette(PALETTE_MAP)


def _brief() -> CreativeBrief:
    return CreativeBrief(
        title="Test Song",
        artist="Test Artist",
        visual_subject="Round sky-blue character with a gold accent",
        why_it_represents_song="Synthetic brief fixture for tests.",
        main_silhouette="Round body filling the canvas interior",
        distinctive_features=("gold accent", "white eye glints"),
        expression_personality="Cheerful and playful",
        action_movement="Winks while the gold accent flashes",
        primary_palette=("B sky blue base", "K indigo outline"),
        secondary_accent_colors=("Y gold accent", "P pink cheek"),
        poses=(
            PoseSpec("rest", "neutral open eyes", 240),
            PoseSpec("wink", "left eye winks", 110),
            PoseSpec("flash", "gold accent flashes larger", 150),
            PoseSpec("shine", "wink with flash", 110),
        ),
        must_keep_details=("eyes readable at 1x", "gold accent visible"),
        cultural_context=("Synthetic test context only.",),
        alternatives_considered=("A smaller emblem", "A different palette"),
    )


def _build_test_sprite() -> NativeSprite:
    palette = _palette()

    def body(canvas: NativeCanvas) -> None:
        canvas.ellipse(7, 7, 5, 5, "K")
        canvas.ellipse(7, 7, 4, 4, "B")
        canvas.px(5, 5, "L")
        canvas.px(6, 5, "L")
        canvas.px(5, 6, "L")
        eyes(canvas, (5, 7), (9, 7), key="K", glint="W")
        cheek(canvas, 3, 10, "P")
        cheek(canvas, 10, 10, "P")
        mouth(canvas, 6, 10, style="smile", key="K")
        canvas.pixels([(11, 4), (12, 4)], "Y")

    sprite = NativeSprite(
        title="Test Song",
        artist="Test Artist",
        palette=palette,
        brief=_brief(),
        design=DesignMetadata(
            subject_category="character",
            animation_family="expression",
            primary_motion="wink",
            secondary_motion="accent_flash",
            movement_direction="none",
            loop_behavior="hold_and_beat",
            frame_sequence="rest -> wink -> flash -> shine",
        ),
    )
    sprite.base(body)
    sprite.pose("rest", 240)
    sprite.pose(
        "wink",
        110,
        draw=lambda c: (
            c.erase(5, 7),
            c.erase(6, 7),
            c.px(5, 8, "K"),
            c.px(6, 8, "K"),
        ),
    )
    sprite.pose(
        "flash",
        150,
        draw=lambda c: (
            c.px(12, 3, "Y"),
            c.px(13, 4, "Y"),
            c.px(12, 5, "Y"),
            c.px(12, 4, "W"),
        ),
    )
    sprite.pose(
        "shine",
        110,
        draw=lambda c: (
            c.erase(5, 7),
            c.erase(6, 7),
            c.px(5, 8, "K"),
            c.px(6, 8, "K"),
            c.px(12, 3, "Y"),
            c.px(12, 5, "Y"),
            c.px(12, 4, "W"),
        ),
    )
    return sprite


# ---------------------------------------------------------------------------
# Creative brief


def test_creative_brief_round_trips_and_validates_timing_and_text():
    brief = _brief()
    payload = brief.to_dict()
    assert payload["timing_ms"] == [240, 110, 150, 110]
    restored = CreativeBrief.from_dict(json.loads(brief.to_json()))
    assert restored == brief
    assert "Poses:" in brief.format_text()
    assert "wink (110 ms)" in brief.format_text()

    with pytest.raises(CreativeBriefError):
        PoseSpec("bad", "not a multiple of ten", 115)
    with pytest.raises(CreativeBriefError):
        CreativeBrief.from_dict({**payload, "poses": payload["poses"][:1]})
    with pytest.raises(CreativeBriefError):
        CreativeBrief.from_dict({**payload, "unknown": "x"})
    with pytest.raises(CreativeBriefError):
        CreativeBrief.from_dict({**payload, "timing_ms": [1, 2, 3, 4]})
    bad = dict(payload)
    bad["visual_subject"] = "  "
    with pytest.raises(CreativeBriefError):
        CreativeBrief.from_dict(bad)


def test_creative_brief_optional_recognition_guidance_round_trips():
    base = _brief()
    # Older briefs without the M15 recognition fields still load unchanged.
    assert base.first_glance_read is None and base.omit_at_16x16 == ()
    assert "first_glance_read" not in base.to_dict()
    assert "omit_at_16x16" not in base.to_dict()

    guided = replace(
        base,
        first_glance_read="A dancing figure in a red jacket waving a white glove",
        omit_at_16x16=("facial likeness", "jacket stitching"),
    )
    payload = guided.to_dict()
    assert payload["first_glance_read"] == "A dancing figure in a red jacket waving a white glove"
    assert payload["omit_at_16x16"] == ["facial likeness", "jacket stitching"]
    restored = CreativeBrief.from_dict(json.loads(guided.to_json()))
    assert restored == guided
    text = guided.format_text()
    assert "Expected first-glance read: A dancing figure" in text
    assert "Safe to omit at 16x16: facial likeness; jacket stitching" in text

    with pytest.raises(CreativeBriefError):
        replace(guided, first_glance_read="  ")
    with pytest.raises(CreativeBriefError):
        CreativeBrief.from_dict({**payload, "omit_at_16x16": ["valid", "  "]})
    with pytest.raises(CreativeBriefError):
        CreativeBrief.from_dict({**payload, "first_glance_read": 3})


# ---------------------------------------------------------------------------
# Native authoring toolkit


def test_palette_roles_and_rejections():
    palette = _palette()
    assert palette.keys() == ("K", "B", "L", "W", "Y", "P")
    assert palette["B"] == rgb(96, 176, 232)
    assert palette.role("B") == "subject base"
    assert palette.to_dict()["K"] == (34, 30, 58, 255)
    with pytest.raises(DrawingError, match="already assigned"):
        palette.add("X", Color((96, 176, 232), "duplicate"))
    with pytest.raises(DrawingError):
        Palette({".": Color((1, 2, 3), "bad key")})
    with pytest.raises(DrawingError):
        Color((1, 2, 3, 128), "transparent not allowed")


def test_native_canvas_primitives_and_safe_border():
    canvas = NativeCanvas(_palette())
    assert canvas.safe_margin == 1
    with pytest.raises(DrawingError, match="outside"):
        canvas.px(0, 5, "K")
    with pytest.raises(DrawingError, match="outside"):
        canvas.px(15, 5, "K")
    with pytest.raises(DrawingError, match="Palette key"):
        canvas.px(5, 5, "Z")
    with pytest.raises(DrawingError, match="outside"):
        canvas.rect(1, 1, 15, 5, "K")
    assert canvas.opaque_pixels() == 0

    canvas.rect(2, 2, 4, 4, "B")
    assert canvas.bbox() == (2, 2, 4, 4)
    canvas.outline_rect(2, 2, 4, 4, "K")
    assert canvas.get(2, 2) == "K" and canvas.get(3, 3) == "B"
    canvas.hline(6, 2, 5, "Y").vline(7, 2, 6, "Y")
    canvas.line(2, 8, 5, 11, "W")
    canvas.mirror(3, 12, "P")
    assert canvas.get(3, 12) == "P" and canvas.get(12, 12) == "P"
    canvas.pixels([(8, 3), (9, 3)], "L")
    assert canvas.get(8, 3) == "L" and canvas.get(9, 3) == "L"

    disc = NativeCanvas(_palette())
    disc.fill_ellipse(7, 7, 3, 2, "B")
    assert disc.get(7, 7) == "B" and disc.get(4, 7) == "B" and disc.get(1, 7) == TRANSPARENT
    ring = NativeCanvas(_palette())
    ring.fill_ring(7, 7, 4, 4, 2, 2, "Y")
    assert ring.get(3, 7) == "Y" and ring.get(7, 7) == TRANSPARENT

    poly = NativeCanvas(_palette())
    poly.fill_polygon([(3, 3), (12, 4), (8, 12)], "B")
    assert poly.opaque_pixels() > 10

    stamps = NativeCanvas(_palette())
    stamps.stamp(3, 3, ("AB", ".B"), key="Y")
    assert stamps.get(3, 3) == "Y" and stamps.get(4, 4) == "Y"
    stamps.stamp_map(8, 3, ("XY", ".Y"), {"X": "B", "Y": "K"})
    assert stamps.get(8, 3) == "B" and stamps.get(9, 3) == "K" and stamps.get(9, 4) == "K"

    cluster = NativeCanvas(_palette())
    cluster.cluster([(4, 4), (5, 4), (5, 5)], "W")
    assert cluster.get(5, 5) == "W"
    with pytest.raises(DrawingError, match="not one connected"):
        cluster.cluster([(2, 2), (10, 10)], "W")
    with pytest.raises(DrawingError, match="outside"):
        cluster.pixels([(0, 0)], "W")

    edits = NativeCanvas(_palette()).replace_pixels([(4, 4, "B"), (5, 4, "B")])
    assert edits.get(4, 4) == "B"
    edits.replace_pixels([(4, 4, TRANSPARENT)])
    assert edits.get(4, 4) == TRANSPARENT
    outlined = NativeCanvas(_palette())
    outlined.px(7, 7, "B").outline_opaque("K")
    assert outlined.get(6, 7) == "K" and outlined.get(8, 7) == "K"

    copy = canvas.clone()
    copy.px(13, 13, "W")
    assert canvas.get(13, 13) == "." and copy.get(13, 13) == "W"


def test_expression_and_motif_helpers():
    canvas = NativeCanvas(_palette())
    eyes(canvas, (4, 4), (10, 4), key="K", glint="W")
    assert canvas.get(4, 4) == "W" and canvas.get(5, 5) == "K"
    assert canvas.get(10, 4) == "W" and canvas.get(11, 5) == "K"
    canvas2 = NativeCanvas(_palette())
    eyes(canvas2, (4, 4), (10, 4), key="K", state="wink_left")
    assert canvas2.get(4, 4) == "." and canvas2.get(4, 5) == "K"
    assert canvas2.get(10, 4) == "K"
    mouth(canvas2, 6, 8, style="smile", key="K")
    assert canvas2.get(6, 8) == "K" and canvas2.get(7, 9) == "K"
    cheek(canvas2, 3, 8, "P")
    assert canvas2.get(3, 8) == "P" and canvas2.get(4, 8) == "P"
    sparkle(canvas2, 12, 4, "Y", core="W")
    assert canvas2.get(12, 4) == "W" and canvas2.get(11, 4) == "Y"
    with pytest.raises(DrawingError, match="Unknown eyes state"):
        eyes(canvas2, (4, 4), (10, 4), state="nope")
    with pytest.raises(DrawingError, match="Unknown mouth style"):
        mouth(canvas2, 6, 8, style="nope")
    eye(canvas2, 4, 4, state="closed", key="K")
    assert canvas2.get(4, 5) == "K"


def test_native_sprite_builds_valid_asset_and_preserves_exact_authored_edits():
    sprite = _build_test_sprite()
    asset = sprite.build_asset(
        provenance=(
            ProvenanceEntry("verified", "Synthetic test fact.", "Unit test"),
            ProvenanceEntry("interpretation", "Test character design."),
        )
    )
    assert validate_asset(asset).is_valid
    assert asset.schema_version == "1.2"
    assert asset.width == 16 and asset.height == 16
    assert asset.animation.type == "authored"
    assert asset.animation.frame_count == 4
    assert asset.animation.frame_durations_ms == (240, 110, 150, 110)
    assert [frame.name for frame in asset.frames] == ["rest", "wink", "flash", "shine"]
    assert asset.grid == asset.frames[0].grid
    assert len({frame.grid for frame in asset.frames}) == 4
    assert asset.design is not None and asset.design.primary_motion == "wink"
    assert "Native 16x16 authored sprite" in (asset.notes or "")
    # Deterministic build/serialization.
    again = _build_test_sprite().build_asset(
        provenance=(
            ProvenanceEntry("verified", "Synthetic test fact.", "Unit test"),
            ProvenanceEntry("interpretation", "Test character design."),
        )
    )
    assert again.to_json() == asset.to_json()

    # Exactly the authored pixels changed between poses; nothing was processed.
    rest = asset.frames[0].grid
    flash = asset.frames[2].grid
    changed = [
        (x, y)
        for y in range(16)
        for x in range(16)
        if rest[y][x] != flash[y][x]
    ]
    assert set(changed) == {(12, 3), (12, 4), (12, 5), (13, 4)}
    assert flash[4][12] == "W" and flash[3][12] == "Y"

    # Brief / pose name or timing mismatch is rejected.
    bad = NativeSprite(title="Test Song", artist="Test Artist", palette=_palette(), brief=_brief())
    bad.base(lambda c: c.rect(4, 4, 6, 6, "B"))
    bad.pose("rest", 990)
    with pytest.raises(DrawingError, match="match"):
        bad.build_asset()
    with pytest.raises(DrawingError, match="does not match song title"):
        NativeSprite(title="Other Song", artist="Test Artist", palette=_palette(), brief=_brief())


def test_native_sprite_rejects_invalid_assets_and_safe_area_prevents_clipping():
    sprite = NativeSprite(title="Edge", palette=_palette(), visual_subject="Edge test", source_rationale="Test.")
    with pytest.raises(DrawingError, match="outside"):
        sprite.base(lambda c: c.px(0, 5, "K"))
    # Manually built asset with an edge pixel still fails contract validation.
    grid = tuple(("B" * 16) if y == 5 else ("." * 16) for y in range(16))
    frames = (
        AuthoredFrame("a", grid),
        AuthoredFrame("b", grid[:5] + (grid[5].replace("B", "Y", 1),) + grid[6:]),
    )
    asset = SpriteAsset(
        schema_version="1.2",
        song=sprite.song,
        authoring_strategy="ai_assisted",
        visual_subject="Edge test",
        source_rationale="Test.",
        confidence="high",
        width=16,
        height=16,
        palette=_palette().to_dict(),
        grid=grid,
        animation=AnimationConfig(
            type="authored", frame_count=2, frame_duration_ms=100, params={}, frame_durations_ms=(100, 100)
        ),
        frames=frames,
    )
    assert "edge_touch" in validate_asset(asset).codes()


# ---------------------------------------------------------------------------
# Deterministic rendering of authored poses and timing / loop preservation


def test_native_authored_poses_render_exactly_with_timing_and_loop(tmp_path):
    sprite = _build_test_sprite()
    asset = sprite.build_asset(
        provenance=(ProvenanceEntry("interpretation", "Test character design."),)
    )
    frames = generate_frames(asset)
    assert [frame.grid for frame in frames] == [f.grid for f in asset.frames]
    assert [frame.duration_ms for frame in frames] == [240, 110, 150, 110]

    # Exact RGBA for every authored pose (coordinates, colours, transparency).
    expected_rgba = asset_frames_rgba(asset, frames)
    for frame, image in zip(frames, expected_rgba):
        for y in range(16):
            for x in range(16):
                key = frame.grid[y][x]
                expected = (0, 0, 0, 0) if key == TRANSPARENT else asset.palette[key]
                assert image.getpixel((x, y)) == expected

    out = render_asset_to_directory(asset, tmp_path / "render", asset_id="test-song--test-artist", scale=8)
    assert out.gif_path.exists() and out.preview_path.exists() and out.contact_sheet_path.exists()
    manifest = json.loads(out.manifest_path.read_text(encoding="utf-8"))
    assert manifest["gif"]["verified"] is True
    assert manifest["gif"]["width"] == 16 and manifest["gif"]["height"] == 16
    assert manifest["gif"]["frame_count"] == 4
    assert manifest["gif"]["frame_durations_ms"] == [240, 110, 150, 110]
    assert manifest["gif"]["cycle_duration_ms"] == 610
    assert manifest["gif"]["loop"] == 0
    assert manifest["gif"]["transparent_pixels_verified"] is True
    assert manifest["preview"]["resampling"] == "nearest"
    assert manifest["quality"]["native_canvas"] is True
    assert manifest["quality"]["distinct_frame_count"] == 4
    assert manifest["quality"]["frame_margin_min"] >= 1
    assert manifest["quality"]["frame_palette_consistent"] is True
    assert manifest["quality"]["frame_isolated_pixels_max"] == 0
    assert manifest["quality"]["findings"] == []
    verify_gif(out.gif_path, expected_rgba, [240, 110, 150, 110])

    # Deterministic re-render is byte-identical.
    out2 = render_asset_to_directory(asset, tmp_path / "render2", asset_id="test-song--test-artist", scale=8)
    assert out.gif_path.read_bytes() == out2.gif_path.read_bytes()
    assert out.preview_path.read_bytes() == out2.preview_path.read_bytes()
    assert out.contact_sheet_path.read_bytes() == out2.contact_sheet_path.read_bytes()

    quality = assess_quality(asset)
    assert quality.native_canvas and quality.distinct_frame_count == 4
    assert quality.cycle_duration_ms == 610
    assert quality.frame_margin_min >= 1
    assert quality.frame_palette_consistent is True
    assert quality.static_adjacent_frames == 0
    assert not quality.loop_seam_static
    assert quality.frame_mask_iou_min is not None and quality.frame_mask_iou_min > 0.9


def test_validation_catches_clipping_palette_and_animation_errors_in_authored_poses():
    asset = _build_test_sprite().build_asset()
    # Edge touching authored pose is rejected.
    bad_frames = list(asset.frames)
    clipped_grid = list(bad_frames[1].grid)
    clipped_grid[5] = "K" + clipped_grid[5][1:]
    bad_frames[1] = AuthoredFrame(bad_frames[1].name, tuple(clipped_grid))
    clipped = replace(asset, frames=tuple(bad_frames))
    assert "edge_touch" in validate_asset(clipped).codes()
    # Unknown palette key in an authored pose is rejected.
    bad_grid = list(asset.frames[2].grid)
    bad_grid[6] = bad_grid[6][:3] + "Z" + bad_grid[6][4:]
    unknown = replace(
        asset,
        frames=(
            asset.frames[0],
            asset.frames[1],
            AuthoredFrame(asset.frames[2].name, tuple(bad_grid)),
            asset.frames[3],
        ),
    )
    assert "unknown_pixel_key" in validate_asset(unknown).codes()
    # Static loop / identical frame timing is caught by quality and validation.
    static_asset = replace(
        asset,
        frames=(
            asset.frames[0],
            AuthoredFrame("same", asset.frames[0].grid),
        ),
        animation=AnimationConfig(
            type="authored", frame_count=2, frame_duration_ms=100, params={}, frame_durations_ms=(100, 100)
        ),
    )
    report = assess_quality(static_asset)
    assert report.static_adjacent_frames == 1 and report.loop_seam_static
    assert any("identical" in finding for finding in report.findings)


# ---------------------------------------------------------------------------
# Native-grid detection and lossless passthrough (no destructive processing)


def _native_reference_image(scale: int = 1) -> Image.Image:
    sprite = _build_test_sprite()
    asset = sprite.build_asset()
    image = frame_to_rgba(asset, asset.frames[2].grid)
    # Preserve transparency exactly; only opaque regions scale cleanly.
    if scale > 1:
        image = image.resize((16 * scale, 16 * scale), Image.Resampling.NEAREST)
    return image


def test_detect_native_grid_accepts_exact_and_integer_upscale_preserving_pixels():
    for scale in (1, 2, 4, 8):
        image = _native_reference_image(scale)
        grid = require_native_grid(image)
        assert grid.width == 16 and grid.height == 16
        assert grid.upscale_factor == scale
        assert grid.source_kind == SOURCE_KIND_NATIVE_GRID
        assert len(grid.grid) == 16 and all(len(row) == 16 for row in grid.grid)
        assert len(grid.palette) == 6
        restored = grid.to_rgba_image()
        expected = image.resize((16, 16), Image.Resampling.NEAREST) if scale > 1 else image
        assert restored.tobytes() == expected.convert("RGBA").tobytes()
        assert classify_artwork_source(image) == SOURCE_KIND_NATIVE_GRID

    # Translucent / opaque-border / non-block-aligned / smooth images are external rasters.
    rgba = _native_reference_image(1).convert("RGBA")
    partial = rgba.copy()
    partial.putpixel((5, 5), (10, 20, 30, 128))
    assert detect_native_grid(partial) is None
    opaque_border = rgba.copy()
    for x in range(16):
        opaque_border.putpixel((x, 0), (1, 2, 3, 255))
    assert detect_native_grid(opaque_border) is None
    smooth = Image.new("RGB", (512, 512), (40, 80, 140))
    assert detect_native_grid(smooth) is None
    assert classify_artwork_source(smooth) == SOURCE_KIND_EXTERNAL_RASTER
    with pytest.raises(NativeGridError, match="not clean native"):
        require_native_grid(smooth)
    # Too many colors is rejected at the requested limit, not quantized.
    assert detect_native_grid(rgba, max_colors=2) is None


def test_native_grid_never_enters_destructive_pixelart_or_ingest_pipeline(monkeypatch):
    native_image = _native_reference_image(4)
    with pytest.raises(ArtworkCompositionError, match="native"):
        prepare_pixel_art(native_image)
    with pytest.raises(ArtworkCompositionError, match="native"):
        prepare_pixel_art(native_image, require_single_subject=False)

    def fail_if_called(*_args, **_kwargs):  # pragma: no cover - guard
        raise AssertionError("prepare_pixel_art must not be called for native-grid artwork")

    monkeypatch.setattr("song_sprite_gif.ingest.prepare_pixel_art", fail_if_called)
    payload = io.BytesIO()
    native_image.save(payload, format="PNG")
    metadata: dict = {}
    asset = ingest_single_subject_bytes(
        payload.getvalue(),
        "Test Song",
        "Test Artist",
        animate=True,
        metadata_out=metadata,
    )
    assert asset.animation.type == "none"
    assert asset.frames == ()
    assert asset.grid == require_native_grid(native_image).grid
    assert asset.palette == require_native_grid(native_image).palette
    assert metadata["source_kind"] == SOURCE_KIND_NATIVE_GRID
    assert metadata["pipeline"] == "native_grid_passthrough.v1"
    assert metadata["processing"]["passthrough"] is True
    assert metadata["processing"]["resized"] is False
    assert metadata["processing"]["quantized"] is False
    assert validate_asset(asset).is_valid

    # Legacy ingest path also preserves native grids exactly instead of converting.
    legacy = ingest_image_bytes(payload.getvalue(), "Test Song", "Test Artist")
    assert legacy.grid == asset.grid and legacy.palette == asset.palette
    assert legacy.animation.type == "none"

    # Exceeding max_colors is a clear error, never a silent destructive conversion.
    with pytest.raises(IngestError, match="exceeding max_colors"):
        ingest_single_subject_bytes(payload.getvalue(), "Test Song", "Test Artist", max_colors=2)


def test_external_raster_still_reports_external_source_kind():
    image = Image.new("RGB", (256, 256), (28, 62, 108))
    from PIL import ImageDraw

    draw = ImageDraw.Draw(image)
    draw.ellipse((50, 60, 206, 200), fill=(230, 240, 250))
    draw.ellipse((120, 100, 150, 130), fill=(22, 32, 54))
    payload = io.BytesIO()
    image.save(payload, format="PNG")
    metadata: dict = {}
    asset = ingest_single_subject_bytes(
        payload.getvalue(), "External Test", "Artist", animate=False, metadata_out=metadata
    )
    assert metadata["source_kind"] == SOURCE_KIND_EXTERNAL_RASTER
    assert metadata["pipeline"] == "single_subject_pixel_art.v1"
    assert asset.animation.type == "none"
