"""Offline tests for optional AI provider adapters, prompts, and ingestion."""

from __future__ import annotations

import base64
import io

import pytest
from PIL import Image

from song_sprite_gif import ai, ingest, prompts, providers
from song_sprite_gif.models import SpriteAsset
from song_sprite_gif.validation import validate_asset


def _png_bytes(size: int = 64) -> bytes:
    image = Image.new("RGB", (size, size), (255, 255, 255))
    for y in range(size // 4, size - size // 4):
        for x in range(size // 4, size - size // 4):
            image.putpixel((x, y), (220, 40, 60))
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def _concept() -> dict:
    return {
        "visual_subject": "A glowing sun with a face",
        "action": "Winks and radiates shimmering rays",
        "rationale": "The title refers to the sun.",
        "confidence": "high",
        "provenance": [{"type": "interpretation", "note": "Title taken literally"}],
    }


# --- prompts and schema ----------------------------------------------------


def test_validate_concept_accepts_compact_object_and_rejects_bad_shapes():
    concept = prompts.validate_concept(_concept())
    assert concept["visual_subject"] == "A glowing sun with a face"
    assert concept["provenance"][0]["type"] == "interpretation"

    bad_cases = [
        {**_concept(), "extra": 1},
        {**_concept(), "confidence": "certain"},
        {**_concept(), "visual_subject": ""},
        {**_concept(), "provenance": []},
        {**_concept(), "provenance": [{"type": "guess", "note": "x"}]},
        {**_concept(), "action": "x" * 200},
    ]
    for bad in bad_cases:
        with pytest.raises(ValueError):
            prompts.validate_concept(bad)


def test_extract_json_object_tolerates_code_fences_and_prose():
    assert prompts.extract_json_object('```json\n{"a": 1}\n```') == {"a": 1}
    assert prompts.extract_json_object('Here you go: {"a": 2} thanks') == {"a": 2}
    with pytest.raises(ValueError):
        prompts.extract_json_object("no json here")


def test_prompts_are_compact_and_versioned():
    prompt = prompts.build_interpretation_prompt("Here Comes the Sun", "The Beatles", {"verified_associations": [{"note": "Abbey Road track"}], "recommended_direction": "A smiling sun"})
    assert "Here Comes the Sun" in prompt and "A smiling sun" in prompt
    assert len(prompt) < 2200
    assert prompts.PROMPT_VERSION == "song_interpretation.v2"
    assert prompts.CONCEPT_SCHEMA_VERSION == "sprite_concept.v2"
    image_prompt = prompts.build_image_prompt(_concept(), max_colors=10)
    assert "16x16" in image_prompt and "10 flat opaque colors" in image_prompt
    assert prompts.CONCEPT_SCHEMA["required"][0] == "visual_subject"
    sheet_prompt = prompts.build_pose_sheet_prompt(_concept(), frames=4, max_colors=10)
    assert "2x2 grid" in sheet_prompt and "16x16" in sheet_prompt


# --- provider adapters (transport monkeypatched; no network) ---------------


def test_openai_text_provider_parses_response_and_falls_back_without_json_mode(monkeypatch):
    calls = []

    def fake_post(url, payload, headers, timeout):
        calls.append((url, payload, headers))
        if "response_format" in payload:
            raise providers.ProviderError("bad", code="AI_REQUEST_REJECTED", status=400)
        return {
            "model": "gpt-test",
            "choices": [{"message": {"content": prompts.json.dumps(_concept())}}],
            "usage": {"prompt_tokens": 80, "completion_tokens": 60},
        }

    monkeypatch.setattr(providers, "_post_json", fake_post)
    provider = providers.OpenAICompatibleTextProvider(base_url="https://example.invalid/v1/", model="gpt-test", api_key="secret-key")
    result = ai.interpret_song(provider, "Here Comes the Sun", "The Beatles")
    assert result["concept"]["visual_subject"] == "A glowing sun with a face"
    assert result["input_tokens"] == 80 and result["output_tokens"] == 60
    assert result["prompt_version"] == "song_interpretation.v2"
    assert len(calls) == 2  # tried json mode, fell back
    assert calls[1][0] == "https://example.invalid/v1/chat/completions"
    assert calls[1][2]["Authorization"] == "Bearer secret-key"
    assert "secret-key" not in str(result)


def test_ollama_text_provider_parses_local_response(monkeypatch):
    captured = {}

    def fake_post(url, payload, headers, timeout):
        captured["url"] = url
        captured["payload"] = payload
        return {"model": "llama-test", "message": {"content": prompts.json.dumps(_concept())}, "prompt_eval_count": 12, "eval_count": 34}

    monkeypatch.setattr(providers, "_post_json", fake_post)
    provider = providers.make_text_provider("ollama", {"base_url": "http://127.0.0.1:11434", "model": "llama-test"})
    result = ai.interpret_song(provider, "Here Comes the Sun")
    assert captured["url"] == "http://127.0.0.1:11434/api/chat"
    assert captured["payload"]["format"] == "json" and captured["payload"]["stream"] is False
    assert result["input_tokens"] == 12 and result["output_tokens"] == 34


def test_invalid_provider_output_raises_structured_error(monkeypatch):
    monkeypatch.setattr(providers, "_post_json", lambda *a, **k: {"choices": [{"message": {"content": "not json at all"}}]})
    provider = providers.OpenAICompatibleTextProvider(base_url="https://example.invalid/v1", model="m")
    with pytest.raises(providers.ProviderError) as info:
        ai.interpret_song(provider, "Title")
    assert info.value.code == "AI_INVALID_OUTPUT" and info.value.retryable is True


def test_provider_factory_validation_and_error_mapping():
    with pytest.raises(providers.ProviderError) as info:
        providers.make_text_provider("unknown", {})
    assert info.value.code == "AI_CONFIG_INVALID"
    with pytest.raises(providers.ProviderError) as info:
        providers.make_image_provider("openai_compatible", {"model": ""})
    assert info.value.code == "AI_CONFIG_INVALID"
    assert providers.provider_cost_estimate("ollama", input_tokens=100, output_tokens=100, images=None) == 0.0
    assert providers.provider_cost_estimate("openai_compatible", input_tokens=1_000_000, output_tokens=1_000_000, images=None) > 0


def test_post_json_maps_http_errors(monkeypatch):
    import urllib.error

    class FakeHTTPError(urllib.error.HTTPError):
        def __init__(self, code):
            super().__init__("https://example.invalid", code, "err", {}, io.BytesIO(b"detail"))

    for status, code, retryable in ((401, "AI_AUTH_FAILED", False), (429, "AI_RATE_LIMITED", True), (503, "AI_PROVIDER_UNAVAILABLE", True), (400, "AI_REQUEST_REJECTED", False)):
        def fake_urlopen(request, timeout=None, _status=status):
            raise FakeHTTPError(_status)

        monkeypatch.setattr(providers.urllib.request, "urlopen", fake_urlopen)
        with pytest.raises(providers.ProviderError) as info:
            providers._post_json("https://example.invalid", {}, {}, 5)
        assert info.value.code == code and info.value.retryable is retryable


def test_image_provider_handles_base64_and_url(monkeypatch):
    png = _png_bytes()
    monkeypatch.setattr(
        providers,
        "_post_json",
        lambda url, payload, headers, timeout: {"model": "img-test", "data": [{"b64_json": base64.b64encode(png).decode()}]},
    )
    provider = providers.make_image_provider("openai_compatible", {"base_url": "https://example.invalid/v1", "model": "img-test"})
    result = provider.generate(prompt="a sun")
    assert result.image_bytes == png and result.model == "img-test"

    monkeypatch.setattr(providers, "_post_json", lambda url, payload, headers, timeout: {"data": [{"url": "https://cdn.example.invalid/a.png"}]})
    monkeypatch.setattr(providers, "_get_bytes", lambda url, headers, timeout: (png, "image/png"))
    assert provider.generate(prompt="a sun").image_bytes == png


# --- candidate image -> sprite ingestion -----------------------------------


def test_generate_candidate_sprite_is_valid_deterministic_16x16(monkeypatch):
    png = _png_bytes()
    monkeypatch.setattr(providers, "_post_json", lambda *a, **k: {"data": [{"b64_json": base64.b64encode(png).decode()}]})
    provider = providers.make_image_provider("openai_compatible", {"base_url": "https://example.invalid/v1", "model": "img-test"})
    asset, image_result, metadata = ai.generate_candidate_sprite(provider, _concept(), "Here Comes the Sun", "The Beatles")
    assert isinstance(asset, SpriteAsset)
    assert asset.width == 16 and asset.height == 16
    assert asset.authoring_strategy == "ai_assisted"
    assert validate_asset(asset).is_valid
    # Default mode: single image + deterministic concept-driven animation.
    assert asset.animation.type == "authored" and asset.animation.frame_count == 4
    assert asset.design is not None and asset.design.animation_family
    assert len({frame.grid for frame in asset.frames}) >= 2
    # 1px transparent border on every side
    for frame in asset.frames:
        assert all(ch == "." for ch in frame.grid[0] + frame.grid[-1])
        assert all(row[0] == "." and row[-1] == "." for row in frame.grid)
    assert 1 <= len(asset.palette) <= 12
    assert metadata["prompt_version"] == "sprite_image_prompt.v2"
    assert metadata["animation_mode"] == "concept"
    # static ingestion remains available and deterministic
    static_asset = ingest.ingest_image_bytes(png, "Here Comes the Sun", "The Beatles", strategy="ai_assisted", notes=asset.notes)
    assert static_asset.animation.type == "none"
    again = ingest.ingest_image_bytes(png, "Here Comes the Sun", "The Beatles", strategy="ai_assisted", notes=asset.notes)
    assert again.to_json() == static_asset.to_json()
    # round-trips through the contract
    assert SpriteAsset.from_json(asset.to_json()).frames == asset.frames


def test_generate_candidate_sprite_rejects_unusable_images_and_bad_concepts(monkeypatch):
    blank = io.BytesIO()
    Image.new("RGB", (32, 32), (255, 255, 255)).save(blank, format="PNG")
    monkeypatch.setattr(providers, "_post_json", lambda *a, **k: {"data": [{"b64_json": base64.b64encode(blank.getvalue()).decode()}]})
    provider = providers.make_image_provider("openai_compatible", {"base_url": "https://example.invalid/v1", "model": "img-test"})
    with pytest.raises(providers.ProviderError) as info:
        ai.generate_candidate_sprite(provider, _concept(), "Title")
    assert info.value.code == "AI_INVALID_OUTPUT"

    with pytest.raises(providers.ProviderError) as info:
        ai.generate_candidate_sprite(provider, {"visual_subject": "x"}, "Title")
    assert info.value.code == "AI_CONFIG_INVALID"


def test_ingest_rejects_garbage_and_empty_title():
    with pytest.raises(ingest.IngestError):
        ingest.ingest_image_bytes(b"not an image", "Title")
    with pytest.raises(ingest.IngestError):
        ingest.ingest_image_bytes(_png_bytes(), "   ")


def test_ingest_rejects_oversized_dimensions_and_truncated_bytes():
    oversized = io.BytesIO()
    Image.new("RGB", (ingest.MAX_IMAGE_DIMENSION + 1, 1), (20, 40, 60)).save(oversized, format="PNG")
    with pytest.raises(ingest.IngestError, match="too large"):
        ingest.ingest_image_bytes(oversized.getvalue(), "Big")

    truncated = _png_bytes()[:30]
    with pytest.raises(ingest.IngestError):
        ingest.ingest_image_bytes(truncated, "Broken")


def test_provider_http_bounds_and_image_url_scheme(monkeypatch):
    class FakeResponse:
        def __init__(self, payload: bytes):
            self.payload = payload
            self.headers = {"Content-Type": "image/png"}

        def read(self, amount=-1):
            if amount is None or amount < 0:
                return self.payload
            return self.payload[:amount]

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

    # JSON responses above the cap are rejected without buffering the whole body.
    monkeypatch.setattr(
        providers.urllib.request,
        "urlopen",
        lambda request, timeout=None: FakeResponse(b"x" * (providers.MAX_JSON_RESPONSE_BYTES + 1)),
    )
    with pytest.raises(providers.ProviderError) as info:
        providers._post_json("https://example.invalid", {}, {}, 5)
    assert info.value.code == "AI_INVALID_RESPONSE"

    # Non-HTTP(S) image URLs are rejected before any network access.
    with pytest.raises(providers.ProviderError) as info:
        providers._get_bytes("file:///etc/passwd", {}, 5)
    assert info.value.code == "AI_INVALID_RESPONSE"

    # Oversized image downloads are rejected.
    monkeypatch.setattr(
        providers.urllib.request,
        "urlopen",
        lambda request, timeout=None: FakeResponse(b"\x89PNG" * 10),
    )
    monkeypatch.setattr(providers, "MAX_IMAGE_BYTES", 8)
    with pytest.raises(providers.ProviderError) as info:
        providers._get_bytes("https://cdn.example.invalid/a.png", {}, 5)
    assert info.value.code == "AI_INVALID_RESPONSE"
