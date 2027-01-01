"""M12 single-subject artwork pipeline, prompt and quality-gate tests."""

from __future__ import annotations

import base64
import io
import json
from pathlib import Path

import pytest
from PIL import Image, ImageDraw

from song_sprite_gif import ai, prompts, providers
from song_sprite_gif.concepts import upgrade_concept_v1
from song_sprite_gif.ingest import (
    IngestError,
    ingest_image_bytes,
    ingest_single_subject_bytes,
    ingest_single_subject_image,
)
from song_sprite_gif.models import (
    AnimationConfig,
    AuthoredFrame,
    ProvenanceEntry,
    SCHEMA_VERSION,
    SongInfo,
    SpriteAsset,
)
from song_sprite_gif.pixelart import (
    ArtworkCompositionError,
    analyze_artwork,
    prepare_pixel_art,
)
from song_sprite_gif.quality import assess_quality
from song_sprite_gif.validation import validate_asset


def _concept(subject: str = "Round white baby beluga whale", action: str = "swims and spouts water") -> dict:
    return prompts.validate_concept(
        upgrade_concept_v1(
            {
                "visual_subject": subject,
                "action": action,
                "rationale": "Synthetic test concept.",
                "confidence": "high",
                "provenance": [{"type": "interpretation", "note": "Test fixture."}],
            }
        )
    )


def _png(image: Image.Image) -> bytes:
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def _single_subject_image(kind: str = "whale", size: int = 512) -> Image.Image:
    """Synthetic single-subject artwork on a plain solid background."""
    if kind == "whale":
        image = Image.new("RGB", (size, size), (28, 62, 108))
        draw = ImageDraw.Draw(image)
        draw.ellipse((60, 160, 440, 380), fill=(238, 242, 250))
        draw.ellipse((350, 180, 480, 310), fill=(238, 242, 250))
        draw.ellipse((405, 215, 432, 245), fill=(22, 32, 54))
        draw.polygon([(90, 300), (30, 360), (120, 340)], fill=(238, 242, 250))
        draw.ellipse((150, 280, 300, 390), fill=(180, 208, 236))
        draw.rectangle((250, 105, 270, 190), fill=(150, 214, 248))
        draw.ellipse((220, 70, 300, 140), fill=(196, 232, 255))
        return image
    if kind == "guitar":
        image = Image.new("RGB", (size, size), (30, 26, 48))
        draw = ImageDraw.Draw(image)
        draw.ellipse((130, 180, 370, 430), fill=(214, 44, 52))
        draw.ellipse((190, 230, 310, 350), fill=(170, 24, 34))
        draw.polygon([(300, 150), (430, 60), (455, 95), (335, 220)], fill=(120, 78, 46))
        draw.rectangle((405, 45, 470, 100), fill=(238, 190, 70))
        draw.line((170, 310, 410, 90), fill=(245, 235, 210), width=6)
        draw.polygon([(90, 110), (150, 150), (118, 180), (70, 140)], fill=(250, 214, 78))
        return image
    # sky: sun + cloud
    image = Image.new("RGB", (size, size), (66, 138, 212))
    draw = ImageDraw.Draw(image)
    draw.ellipse((250, 90, 430, 270), fill=(255, 204, 62))
    draw.ellipse((80, 220, 320, 400), fill=(248, 246, 242))
    draw.ellipse((200, 180, 400, 360), fill=(248, 246, 242))
    draw.ellipse((120, 300, 380, 420), fill=(238, 244, 250))
    draw.ellipse((170, 260, 195, 290), fill=(36, 62, 96))
    draw.ellipse((240, 260, 265, 290), fill=(36, 62, 96))
    draw.arc((180, 280, 255, 340), 10, 170, fill=(36, 62, 96), width=6)
    return image


def _contact_sheet_image(size: int = 512) -> Image.Image:
    """Synthetic multi-panel contact sheet matching the M11 failure mode."""
    image = Image.new("RGB", (size, size), (44, 44, 44))
    draw = ImageDraw.Draw(image)
    cell = size / 4
    for row in range(4):
        for col in range(4):
            x0, y0 = int(col * cell + 8), int(row * cell + 8)
            x1, y1 = int((col + 1) * cell - 8), int((row + 1) * cell - 8)
            draw.rectangle((x0, y0, x1, y1), fill=(60, 110, 170), outline=(230, 210, 150), width=4)
            draw.ellipse(
                (x0 + 16, y0 + 20, x0 + 54, y0 + 56),
                fill=(250, 210, 80) if (row + col) % 2 else (245, 240, 230),
            )
    return image


def test_single_subject_prompt_is_versioned_compact_and_discourages_sheets():
    assert prompts.SINGLE_SUBJECT_PROMPT_ID == "sprite_single_subject_prompt"
    assert prompts.SINGLE_SUBJECT_PROMPT_VERSION == "sprite_single_subject_prompt.v3"
    assert prompts.SINGLE_SUBJECT_PROMPT_VERSION_V2 == "sprite_single_subject_prompt.v2"
    assert prompts.SINGLE_SUBJECT_PROMPT_VERSION_V1 == "sprite_single_subject_prompt.v1"
    concept = _concept()
    prompt = prompts.build_single_subject_prompt(concept)
    assert "Round white baby beluga whale" in prompt
    assert "swims and spouts water" not in prompt  # action scenery cues are omitted in v3
    assert "One single" in prompt and "80%" in prompt
    assert "Plain flat solid" in prompt and "edge to edge" in prompt
    assert "deep navy blue" in prompt
    for phrase in (
        "no scenery", "no landscape", "no sky", "no ocean", "no waves", "no rays",
        "no stripes", "no lines", "no patterns", "no circle", "no vignette", "no frame",
        "no border", "no extra objects",
    ):
        assert phrase in prompt
    # Compact enough for SDXL CLIP 77-token windows (no critical tail truncation).
    assert len(prompt.split()) <= 80
    assert len(prompt) < 620
    # Contrasting background phrase adapts to the subject's dominant colours.
    assert "dark charcoal" in prompts.build_single_subject_prompt(
        _concept("Red electric guitar with crackling lightning bolts", "strums")
    )
    # Existing prompts keep their versions unchanged.
    assert prompts.build_pose_sheet_prompt(concept).startswith("Pixel art sprite sheet")
    assert prompts.IMAGE_PROMPT_VERSION == "sprite_image_prompt.v2"
    assert prompts.POSE_SHEET_PROMPT_VERSION == "sprite_pose_sheet_prompt.v1"


def test_analyze_artwork_accepts_single_subject_and_flags_contact_sheet():
    single = analyze_artwork(_single_subject_image())
    assert single["layout"] == "single_subject"
    assert single["ok"] is True and single["multi_panel"] is False
    assert single["findings"] == []
    assert single["largest_component_fraction"] >= 0.9

    sheet = analyze_artwork(_contact_sheet_image())
    assert sheet["layout"] == "multi_panel"
    assert sheet["ok"] is False and sheet["multi_panel"] is True
    assert "multi_panel_or_collage" in sheet["finding_codes"]
    assert sheet["significant_components"] >= 4


def test_analyze_artwork_detects_offset_subject_and_busy_border():
    # Offset subject in top-right: analysis must find its real bbox, not crop centre.
    image = _single_subject_image("whale")
    shifted = Image.new("RGB", image.size, (28, 62, 108))
    shifted.paste(image.crop((60, 60, 460, 400)), (430, 20))
    report = analyze_artwork(shifted)
    assert report["layout"] == "single_subject"
    bbox = report["subject_bbox"]
    assert bbox is not None and bbox[0] > report["analysis_width"] * 0.4

    # Border-to-border busy artwork is flagged as a low-separation composition.
    busy = Image.new("RGB", (256, 256), (240, 240, 240))
    draw = ImageDraw.Draw(busy)
    border_colours = [(210, 60, 50), (40, 160, 90), (50, 90, 210), (230, 180, 40)]
    for index, offset in enumerate(range(0, 256, 32)):
        draw.rectangle((offset, 0, offset + 31, 31), fill=border_colours[index % 4])
        draw.rectangle((offset, 224, offset + 31, 255), fill=border_colours[(index + 1) % 4])
        draw.rectangle((0, offset, 31, offset + 31), fill=border_colours[(index + 2) % 4])
        draw.rectangle((224, offset, 255, offset + 31), fill=border_colours[(index + 3) % 4])
    draw.ellipse((64, 64, 192, 192), fill=(250, 200, 60))
    busy_report = analyze_artwork(busy)
    assert busy_report["ok"] is False
    assert busy_report["border_foreground_fraction"] > 0.5
    assert "busy_border" in busy_report["finding_codes"]


def test_prepare_pixel_art_produces_clean_16x16_deterministic_palette_mode_output():
    image = _single_subject_image("guitar")
    first = prepare_pixel_art(image, max_colors=10)
    second = prepare_pixel_art(image, max_colors=10)
    assert first.grid == second.grid
    assert first.palette == second.palette
    assert first.metadata == second.metadata
    assert len(first.grid) == 16 and all(len(row) == 16 for row in first.grid)
    # Exactly a 1px transparent border (none of the canvas edge may be opaque).
    assert all(ch == "." for ch in first.grid[0] + first.grid[-1])
    assert all(row[0] == "." and row[-1] == "." for row in first.grid)
    # Every palette key is used and every used colour is opaque.
    used = {ch for row in first.grid for ch in row if ch != "."}
    assert used == set(first.palette)
    assert all(len(value) == 4 and value[3] == 255 for value in first.palette.values())
    assert 1 <= len(first.palette) <= 10
    assert first.metadata["downsampling"] == "palette_mode_vote_no_averaging"
    assert first.metadata["border_enforced_px"] == 1
    assert first.metadata["source_composition"]["layout"] == "single_subject"
    # Palette-mode voting never invents blended colours: output colours equal
    # quantised palette colours and the subject keeps a solid silhouette.
    components = first.metadata["selected_component_count"]
    assert components >= 1
    # Content fits the 12x12 content box used for safe animation margins.
    assert max(first.metadata["target_size"]) <= 12


def test_prepare_pixel_art_handles_offset_subject_without_centre_cropping():
    original = _single_subject_image("whale")
    canvas = Image.new("RGB", (512, 512), (28, 62, 108))
    # Paste the whale into the lower-left corner region, clearly off-centre.
    canvas.paste(original.crop((40, 80, 480, 400)), (10, 300))
    result = prepare_pixel_art(canvas, max_colors=10)
    assert result.analysis["layout"] == "single_subject"
    assert result.analysis["subject_bbox"][1] > result.analysis["analysis_height"] * 0.4
    opaque = [(x, y) for y, row in enumerate(result.grid) for x, ch in enumerate(row) if ch != "."]
    assert len(opaque) >= 30
    assert result.metadata["subject_source_size"][0] > result.metadata["subject_source_size"][1]


def test_prepare_pixel_art_rejects_low_separation_layout_even_when_not_blocking():
    # M13 live prompt-v3 sky regressed into a cloud wallpaper: the heuristic
    # flagged low subject separation (layout multi_panel) while `ok` stayed true
    # because it was not one of the hard-blocking codes. Strict single-subject
    # conversion must reject any layout other than single_subject.
    image = Image.new("RGB", (512, 512), (24, 44, 86))
    draw = ImageDraw.Draw(image)
    draw.ellipse((130, 130, 382, 382), fill=(245, 222, 120))
    for box in ((0, 170, 34, 350), (478, 170, 511, 350), (170, 0, 350, 34), (170, 478, 350, 511)):
        draw.rectangle(box, fill=(240, 240, 235))
    report = analyze_artwork(image)
    assert report["layout"] == "multi_panel"
    assert report["ok"] is True
    assert "low_subject_separation" in report["finding_codes"]
    with pytest.raises(ArtworkCompositionError, match="single-subject composition gate"):
        prepare_pixel_art(image)
    # Explicit non-strict fallback still processes a usable crop for diagnostics.
    fallback = prepare_pixel_art(image, require_single_subject=False)
    assert len(fallback.grid) == 16


def test_prepare_pixel_art_rejects_multipanel_and_handles_fallback_gracefully():
    with pytest.raises(ArtworkCompositionError) as info:
        prepare_pixel_art(_contact_sheet_image())
    assert "single-subject composition gate" in str(info.value)
    assert info.value.analysis["layout"] == "multi_panel"

    # Non-strict fallback processes only the largest component instead of crashing.
    fallback = prepare_pixel_art(_contact_sheet_image(), require_single_subject=False)
    assert len(fallback.grid) == 16 and len(fallback.palette) >= 1
    assert fallback.metadata["source_composition"]["layout"] == "multi_panel"

    # A completely blank image fails gracefully with a readable error.
    blank = Image.new("RGB", (128, 128), (255, 255, 255))
    with pytest.raises(ArtworkCompositionError, match="(?i)no subject"):
        prepare_pixel_art(blank)


def test_prepare_pixel_art_accepts_transparent_source_without_background_removal():
    image = Image.new("RGBA", (256, 256), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    draw.ellipse((50, 60, 206, 200), fill=(230, 80, 60, 255))
    draw.ellipse((90, 95, 120, 125), fill=(255, 240, 220, 255))
    result = prepare_pixel_art(image, max_colors=8)
    assert result.analysis["background_method"] == "alpha"
    assert result.analysis["layout"] == "single_subject"
    assert result.metadata["transparent_background"] is True
    assert len(result.palette) >= 2


@pytest.mark.parametrize(
    "kind, subject, action, expected_pattern",
    [
        ("sky", "Fluffy smiling sky-blue cloud with a small golden sun", "cloud drifts and sun peeks out", "drift"),
        ("whale", "Round white baby beluga whale", "swims and spouts water", "swim"),
        ("guitar", "Red electric guitar with crackling lightning bolts", "strums with lightning crackling", "strum"),
    ],
)
def test_ingest_single_subject_creates_song_specific_animated_sprite(
    kind, subject, action, expected_pattern
):
    concept = _concept(subject, action)
    payload = _png(_single_subject_image(kind))
    metadata: dict = {}
    asset = ingest_single_subject_bytes(
        payload, "Test Song", "Test Artist", concept=concept, metadata_out=metadata
    )
    assert validate_asset(asset).is_valid
    assert asset.width == 16 and asset.height == 16
    assert asset.animation.type == "authored" and asset.animation.frame_count == 4
    assert asset.grid == asset.frames[0].grid
    assert len({frame.grid for frame in asset.frames}) == 4
    assert metadata["animation_pattern"] == expected_pattern
    assert metadata["processing"]["downsampling"] == "palette_mode_vote_no_averaging"
    assert metadata["source_composition"]["layout"] == "single_subject"
    for frame in asset.frames:
        assert all(ch == "." for ch in frame.grid[0] + frame.grid[-1])
        assert all(row[0] == "." and row[-1] == "." for row in frame.grid)
    # Deterministic: identical input and options give byte-identical sprite JSON.
    again = ingest_single_subject_bytes(payload, "Test Song", "Test Artist", concept=concept)
    assert again.to_json() == asset.to_json()
    quality = assess_quality(asset)
    assert quality.opaque_component_count >= 1
    assert quality.frame_mask_iou_min is not None and quality.frame_mask_iou_min >= 0.15


def test_ingest_single_subject_static_and_rejects_multipanel_source():
    concept = _concept()
    asset = ingest_single_subject_bytes(
        _png(_single_subject_image("whale")),
        "Baby Beluga",
        "Raffi",
        concept=concept,
        animate=False,
    )
    assert asset.animation.type == "none" and asset.animation.frame_count == 1
    assert asset.frames == ()
    with pytest.raises(IngestError) as info:
        ingest_single_subject_bytes(
            _png(_contact_sheet_image()), "Mr. Blue Sky", "ELO", concept=concept
        )
    assert "single-subject composition gate" in str(info.value)


def test_ingest_single_subject_respects_max_colors_and_rejects_bad_input():
    image = _single_subject_image("guitar")
    asset = ingest_single_subject_image(image, "Beat It", "Michael Jackson", concept=_concept(), max_colors=6)
    assert len(asset.palette) <= 6
    with pytest.raises(IngestError):
        ingest_single_subject_bytes(b"not an image", "Title", concept=_concept())
    with pytest.raises(IngestError):
        ingest_single_subject_bytes(_png(image), "   ", concept=_concept())
    # Existing multi-pose ingestion is unchanged.
    pose_png = _png(_contact_sheet_image())
    legacy = ingest_image_bytes(pose_png, "Title")
    assert legacy.width == 16 and legacy.height == 16


def test_generate_candidate_sprite_single_subject_uses_new_prompt_and_processing_metadata(monkeypatch):
    png = _png(_single_subject_image("whale"))
    calls = []

    def fake_post(url, payload, headers, timeout):
        calls.append(payload)
        return {"model": "img-test", "data": [{"b64_json": base64.b64encode(png).decode()}]}

    monkeypatch.setattr(providers, "_post_json", fake_post)
    provider = providers.make_image_provider(
        "openai_compatible", {"base_url": "https://example.invalid/v1", "model": "img-test"}
    )
    asset, image_result, metadata = ai.generate_candidate_sprite(
        provider, _concept(), "Baby Beluga", "Raffi", animation_mode="single_subject"
    )
    assert asset.animation.frame_count == 4
    assert metadata["animation_mode"] == "single_subject"
    assert metadata["prompt_id"] == prompts.SINGLE_SUBJECT_PROMPT_ID
    assert metadata["prompt_version"] == prompts.SINGLE_SUBJECT_PROMPT_VERSION
    assert metadata["prompt"] == calls[0]["prompt"]
    assert metadata["processing_pipeline"] == "single_subject_pixel_art.v1"
    assert metadata["source_composition"]["layout"] == "single_subject"
    assert metadata["processing"]["downsampling"] == "palette_mode_vote_no_averaging"
    assert metadata["animation_pattern"] == "swim"

    # A multi-panel source image is rejected by the gate rather than turned into noise.
    sheet_png = _png(_contact_sheet_image())
    monkeypatch.setattr(
        providers,
        "_post_json",
        lambda *a, **k: {"data": [{"b64_json": base64.b64encode(sheet_png).decode()}]},
    )
    with pytest.raises(providers.ProviderError) as info:
        ai.generate_candidate_sprite(provider, _concept(), "Baby Beluga", animation_mode="single_subject")
    assert info.value.code == "AI_INVALID_OUTPUT"
    assert "single-subject composition gate" in info.value.message


def test_runpod_sdxl_lightning_single_subject_workflow_is_reproducible(monkeypatch):
    png = _png(_single_subject_image("guitar"))
    b64 = base64.b64encode(png).decode()
    calls = []

    def fake_request(method, url, payload, headers, timeout, *, max_retries=0, retry_statuses=(429,)):
        calls.append({"method": method, "url": url, "payload": payload})
        if method == "POST" and url.endswith("/run"):
            return {"id": "job-1", "status": "IN_QUEUE"}
        if method == "GET" and "/status/" in url:
            return {
                "id": "job-1",
                "status": "COMPLETED",
                "delayTime": 100,
                "executionTime": 2000,
                "output": {"images": [f"data:image/png;base64,{b64}"]},
            }
        raise AssertionError(f"unexpected {method} {url}")

    monkeypatch.setattr(providers, "_request_json", fake_request)
    kwargs = dict(
        endpoint_id="ep-m12",
        model="stabilityai/stable-diffusion-xl-base-1.0 + ByteDance/SDXL-Lightning",
        api_key="runpod-key",
        worker_kind="comfyui_sdxl",
        checkpoint="sd_xl_base_1.0.safetensors",
        lora_name="sdxl_lightning_4step_lora.safetensors",
        lora_strength=1.0,
        lora_model_only=True,
        sampler_name="euler",
        scheduler="sgm_uniform",
        num_inference_steps=4,
        guidance_scale=1.0,
        image_width=768,
        image_height=768,
        seed=20270103,
        mode="single_subject",
        poll_interval_seconds=0.05,
        max_wait_seconds=5.0,
    )
    provider = providers.RunPodServerlessImageProvider(**kwargs)
    prompt = prompts.build_single_subject_prompt(_concept("Red electric guitar", "strums"), max_colors=12)
    first = provider.generate(prompt=prompt, size="1024x1024")
    second = provider.generate(prompt=prompt, size="1024x1024")
    run_calls = [call for call in calls if call["method"] == "POST"]
    assert len(run_calls) == 2
    workflow_a = run_calls[0]["payload"]["input"]["workflow"]
    workflow_b = run_calls[1]["payload"]["input"]["workflow"]
    assert workflow_a == workflow_b  # reproducible seed and settings
    assert workflow_a["3"]["inputs"]["seed"] == 20270103
    assert workflow_a["3"]["inputs"]["steps"] == 4
    assert workflow_a["3"]["inputs"]["cfg"] == 1.0
    assert workflow_a["3"]["inputs"]["sampler_name"] == "euler"
    assert workflow_a["3"]["inputs"]["scheduler"] == "sgm_uniform"
    assert workflow_a["10"]["class_type"] == "LoraLoaderModelOnly"
    assert workflow_a["10"]["inputs"]["lora_name"] == "sdxl_lightning_4step_lora.safetensors"
    assert workflow_a["4"]["inputs"]["ckpt_name"] == "sd_xl_base_1.0.safetensors"
    assert workflow_a["5"]["inputs"]["width"] == 768 and workflow_a["5"]["inputs"]["height"] == 768
    assert workflow_a["6"]["inputs"]["text"] == prompt
    assert first.metadata["seed"] == second.metadata["seed"] == 20270103
    assert first.metadata["mode"] == "single_subject"
    assert first.metadata["lora_model_only"] is True
    assert first.metadata["image_width"] == 768


def test_quality_gates_detect_noise_fragmentation_and_inconsistent_frames():
    noisy_grid = tuple(
        "".join("." if x in (0, 15) or y in (0, 15) else "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789"[(x * 7 + y * 13) % 30]
                 for x in range(16))
        for y in range(16)
    )
    palette = {
        "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789"[i]: (
            (i * 53) % 256,
            (i * 97) % 256,
            (i * 151) % 256,
            255,
        )
        for i in range(30)
    }
    # Reduce to a valid <=12-colour grid by remapping to 12 palette keys.
    keys = "ABCDEFGHIJKL"
    remap = {ch: keys[i % 12] for i, ch in enumerate("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789")}
    grid = tuple("".join("." if ch == "." else remap[ch] for ch in row) for row in noisy_grid)
    small_palette = {keys[i]: palette["ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789"[i]] for i in range(12)}
    asset = SpriteAsset(
        schema_version=SCHEMA_VERSION,
        song=SongInfo("Noise", "Test"),
        authoring_strategy="ai_assisted",
        visual_subject="Noise",
        source_rationale="Test fixture.",
        confidence="medium",
        width=16,
        height=16,
        palette=small_palette,
        grid=grid,
        animation=AnimationConfig(type="none", frame_count=1, frame_duration_ms=100, params={}),
        frames=(),
        provenance=(ProvenanceEntry(type="interpretation", note="Test fixture."),),
        design=None,
    )
    report = assess_quality(asset)
    assert not report.ok
    assert any("Noisy pixel pattern" in finding for finding in report.findings)
    assert report.silhouette_readable is False
    assert report.to_dict()["human_visual_review_required"] is True

    # Two frames in opposite corners: low silhouette overlap and palette overlap.
    def _block(x0, y0, x1, y1, key):
        return tuple(
            "".join(key if x0 <= x <= x1 and y0 <= y <= y1 and 0 < x < 15 and 0 < y < 15 else "." for x in range(16))
            for y in range(16)
        )

    grid_a = _block(2, 2, 7, 7, "A")
    grid_b = _block(8, 8, 13, 13, "B")
    base_palette = {"A": (240, 60, 60, 255), "B": (60, 120, 240, 255)}
    framed = SpriteAsset(
        schema_version=SCHEMA_VERSION,
        song=SongInfo("Frames", "Test"),
        authoring_strategy="ai_assisted",
        visual_subject="Frames",
        source_rationale="Test fixture.",
        confidence="medium",
        width=16,
        height=16,
        palette=base_palette,
        grid=grid_a,
        animation=AnimationConfig(type="authored", frame_count=2, frame_duration_ms=200, params={}),
        frames=(AuthoredFrame("a", grid_a), AuthoredFrame("b", grid_b)),
        provenance=(ProvenanceEntry(type="interpretation", note="Test fixture."),),
        design=None,
    )
    framed_report = assess_quality(framed)
    assert framed_report.frame_mask_iou_min == 0.0
    assert framed_report.frame_palette_overlap_min == 0.0
    assert any("not visually consistent" in finding for finding in framed_report.findings)
    assert any("Palette is not consistent" in finding for finding in framed_report.findings)

    # Low-contrast two-colour composition is flagged.
    low = _block(2, 2, 13, 13, "A")
    low = tuple(row[:4] + row[4:].replace("A", "B", 4) for row in low)
    low_contrast = SpriteAsset(
        schema_version=SCHEMA_VERSION,
        song=SongInfo("Faint", "Test"),
        authoring_strategy="ai_assisted",
        visual_subject="Faint",
        source_rationale="Test fixture.",
        confidence="medium",
        width=16,
        height=16,
        palette={"A": (90, 90, 90, 255), "B": (100, 100, 100, 255)},
        grid=low,
        animation=AnimationConfig(type="none", frame_count=1, frame_duration_ms=100, params={}),
        frames=(),
        provenance=(ProvenanceEntry(type="interpretation", note="Test fixture."),),
        design=None,
    )
    assert any("Low contrast" in finding for finding in assess_quality(low_contrast).findings)


def test_m11_raw_artwork_and_sprites_are_flagged_when_local_artifacts_exist():
    """Optional local regression check against the gitignored M11 benchmark output."""
    m11_dir = Path(__file__).resolve().parents[1].parent / "yoto-studio" / "output" / "m11_benchmark_live"
    if not m11_dir.is_dir():
        pytest.skip("M11 benchmark artifacts are not present on this machine")
    raws = sorted(m11_dir.glob("*-raw.png"))
    sprite_files = sorted(m11_dir.glob("*-sprite.json"))
    if not raws or not sprite_files:
        pytest.skip("M11 benchmark artifacts are incomplete")
    for raw in raws:
        with Image.open(raw) as image:
            report = analyze_artwork(image)
        assert report["layout"] == "multi_panel", raw.name
        assert report["ok"] is False
        assert report["findings"]
    for sprite_file in sprite_files:
        payload = json.loads(sprite_file.read_text(encoding="utf-8"))
        frames = tuple(
            AuthoredFrame(f"pose-{index + 1}", tuple(frame["grid"]))
            for index, frame in enumerate(payload.get("frames", []))
        )
        animation = AnimationConfig(
            type="authored" if frames else "none",
            frame_count=len(frames) if frames else 1,
            frame_duration_ms=140 if frames else 100,
            params={},
            frame_durations_ms=tuple(payload["animation"]["frame_durations_ms"]) if frames else (),
        )
        asset = SpriteAsset(
            schema_version="1.2",
            song=SongInfo("M11", "Benchmark"),
            authoring_strategy="ai_assisted",
            visual_subject="M11 candidate",
            source_rationale="M11 benchmark artifact.",
            confidence="medium",
            width=16,
            height=16,
            palette={key: tuple(value) for key, value in payload["palette"].items()},
            grid=tuple(payload["grid"]),
            animation=animation,
            frames=frames,
            provenance=(ProvenanceEntry(type="interpretation", note="M11 artifact."),),
            design=None,
        )
        report = assess_quality(asset)
        assert report.ok is False, sprite_file.name
        assert report.silhouette_readable is False, sprite_file.name
