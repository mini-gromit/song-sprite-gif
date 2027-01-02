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


def test_local_comfyui_provider_uses_exact_sdxl_lightning_workflow_and_reads_history(monkeypatch):
    png = _png_bytes(256)
    calls = []
    views = []

    def fake_request_json(method, url, payload, headers, timeout, **kwargs):
        calls.append((method, url, payload))
        if url.endswith("/prompt"):
            assert method == "POST"
            assert payload["prompt"]["4"]["inputs"]["ckpt_name"] == "sd_xl_base_1.0.safetensors"
            return {"prompt_id": "prompt-1", "number": 1, "node_errors": {}}
        if url.endswith("/history/prompt-1"):
            return {
                "prompt-1": {
                    "status": {"status_str": "success", "completed": True},
                    "outputs": {
                        "9": {
                            "images": [
                                {
                                    "filename": "yoto_artwork_00001_.png",
                                    "subfolder": "",
                                    "type": "output",
                                }
                            ]
                        }
                    },
                }
            }
        if url.endswith("/system_stats"):
            return {"system": {"comfyui_version": "0.50.0"}, "devices": [{"name": "NVIDIA GeForce RTX 2070 SUPER", "vram_total": 8589475840}]}
        raise AssertionError(f"unexpected URL {url}")

    def fake_get_bytes(url, headers, timeout):
        views.append(url)
        return png, "image/png"

    monkeypatch.setattr(providers, "_request_json", fake_request_json)
    monkeypatch.setattr(providers, "_get_bytes", fake_get_bytes)
    provider = providers.make_image_provider(
        "local_comfyui",
        {
            "base_url": "http://127.0.0.1:8188",
            "model": "SDXL-Lightning 4-step local",
            "checkpoint": "sd_xl_base_1.0.safetensors",
            "lora_name": "sdxl_lightning_4step_lora.safetensors",
            "lora_strength": 1.0,
            "lora_model_only": True,
            "sampler_name": "euler",
            "scheduler": "sgm_uniform",
            "num_inference_steps": 4,
            "guidance_scale": 1.0,
            "image_width": 1024,
            "image_height": 1024,
            "seed": 20270101,
            "poll_interval_seconds": 0.05,
            "max_wait_seconds": 5,
        },
        options={"mode": "single_subject", "frames": 4, "max_colors": 12},
    )
    result = provider.generate(prompt="One single red electric guitar.", size="1024x1024")
    assert result.image_bytes == png and result.media_type == "image/png"
    assert result.model == "SDXL-Lightning 4-step local"
    assert result.cost_estimate_usd == 0.0
    prompt_call = next(call for call in calls if call[1].endswith("/prompt"))
    workflow = prompt_call[2]["prompt"]
    assert workflow["4"]["inputs"]["ckpt_name"] == "sd_xl_base_1.0.safetensors"
    assert workflow["10"]["class_type"] == "LoraLoaderModelOnly"
    assert workflow["10"]["inputs"] == {
        "lora_name": "sdxl_lightning_4step_lora.safetensors",
        "strength_model": 1.0,
        "model": ["4", 0],
    }
    assert workflow["3"]["inputs"]["sampler_name"] == "euler"
    assert workflow["3"]["inputs"]["scheduler"] == "sgm_uniform"
    assert workflow["3"]["inputs"]["steps"] == 4
    assert workflow["3"]["inputs"]["cfg"] == 1.0
    assert workflow["3"]["inputs"]["seed"] == 20270101
    assert workflow["5"]["inputs"] == {"width": 1024, "height": 1024, "batch_size": 1}
    assert workflow["7"]["inputs"]["text"] == providers.RUNPOD_NEGATIVE_PROMPT
    metadata = result.metadata
    assert metadata["provider"] == "local_comfyui"
    assert metadata["checkpoint"] == "sd_xl_base_1.0.safetensors"
    assert metadata["lora_name"] == "sdxl_lightning_4step_lora.safetensors"
    assert metadata["seed"] == 20270101
    assert metadata["comfy_prompt_id"] == "prompt-1"
    assert metadata["comfyui_version"] == "0.50.0"
    assert "view?filename=yoto_artwork_00001_.png" in views[0]
    assert providers.provider_cost_estimate("local_comfyui", input_tokens=None, output_tokens=None, images=1) == 0.0

    with pytest.raises(providers.ProviderError) as info:
        providers.make_image_provider("local_comfyui", {"base_url": "", "model": "m"})
    assert info.value.code == "AI_CONFIG_INVALID"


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


# --- RunPod Serverless image adapter (transport monkeypatched; no network) --


def _fake_runpod_transport(monkeypatch, states, *, output=None, health=None, fail_cancel=False):
    calls = []
    state_iter = iter(states)

    def fake_request(method, url, payload, headers, timeout, *, max_retries=0, retry_statuses=(429,)):
        calls.append({"method": method, "url": url, "payload": payload, "headers": dict(headers), "max_retries": max_retries})
        if method == "GET" and url.endswith("/health"):
            return health or {"workers": {"idle": 1, "running": 0}, "jobs": {"inQueue": 0}}
        if method == "POST" and url.endswith("/run"):
            return {"id": "job-abc", "status": "IN_QUEUE"}
        if method == "GET" and "/status/" in url:
            try:
                return next(state_iter)
            except StopIteration:
                return states[-1]
        if method == "POST" and "/cancel/" in url:
            if fail_cancel:
                raise providers.ProviderError("cancel failed", code="AI_PROVIDER_UNAVAILABLE")
            return {"id": "job-abc", "status": "CANCELLED"}
        raise AssertionError(f"unexpected request {method} {url}")

    monkeypatch.setattr(providers, "_request_json", fake_request)
    return calls


def test_runpod_sdxl_provider_submits_polls_and_returns_image(monkeypatch):
    png = _png_bytes()
    b64 = base64.b64encode(png).decode()
    calls = _fake_runpod_transport(
        monkeypatch,
        [
            {"id": "job-abc", "status": "IN_QUEUE"},
            {"id": "job-abc", "status": "IN_PROGRESS"},
            {
                "id": "job-abc",
                "status": "COMPLETED",
                "delayTime": 1000,
                "executionTime": 2500,
                "workerId": "worker-1",
                "output": {"images": [f"data:image/png;base64,{b64}"], "seed": 42},
            },
        ],
    )
    events = []
    provider = providers.RunPodServerlessImageProvider(
        endpoint_id="endpoint-1",
        worker_kind="sdxl",
        model="stabilityai/stable-diffusion-xl-base-1.0",
        api_key="runpod-secret-key",
        base_url="https://runpod.example.invalid/v2/",
        poll_interval_seconds=0.05,
        max_wait_seconds=5,
        on_progress=events.append,
        gpu_price_per_hour=0.75,
        mode="pose_sheet",
        frames=4,
    )
    result = provider.generate(prompt="Pixel art sprite sheet, 2x2 grid", size="1024x1024")
    assert result.image_bytes == png
    assert result.media_type == "image/png"
    assert result.model == "stabilityai/stable-diffusion-xl-base-1.0"
    assert result.metadata["remote_job_id"] == "job-abc"
    assert result.metadata["mode"] == "pose_sheet" and result.metadata["frames"] == 4
    assert result.metadata["seed"] == 42
    assert result.cost_estimate_usd is not None and result.cost_estimate_usd > 0
    assert "runpod-secret-key" not in str(result.metadata)
    assert [event["stage"] for event in events] == ["submitting", "queued", "running", "completed"]

    run_calls = [c for c in calls if c["method"] == "POST" and c["url"].endswith("/run")]
    assert len(run_calls) == 1
    run = run_calls[0]
    assert run["url"] == "https://runpod.example.invalid/v2/endpoint-1/run"
    assert run["headers"]["Authorization"] == "Bearer runpod-secret-key"
    assert run["max_retries"] == 2
    payload = run["payload"]
    assert payload["input"]["width"] == 1024 and payload["input"]["height"] == 1024
    assert payload["input"]["num_images"] == 1
    assert "2x2 grid" in payload["input"]["prompt"]
    assert "runpod-secret-key" not in str(payload)
    assert payload["policy"]["executionTimeout"] == 5000


def test_runpod_artwork_v1_provider_sends_structured_request(monkeypatch):
    png = _png_bytes()
    b64 = base64.b64encode(png).decode()
    calls = _fake_runpod_transport(
        monkeypatch,
        [
            {
                "id": "job-abc",
                "status": "COMPLETED",
                "output": {
                    "schema_version": "artwork_generation.v1",
                    "image_base64": b64,
                    "media_type": "image/png",
                    "model": "sdxl-base-v1",
                    "seed": 7,
                    "metadata": {"mode": "pose_sheet", "frames": 4},
                },
            }
        ],
    )
    provider = providers.make_image_provider(
        "runpod_serverless",
        {
            "endpoint_id": "endpoint-2",
            "model": "ignored-for-label",
            "base_url": "https://runpod.example.invalid/v2",
            "worker_kind": "artwork_v1",
            "worker_kind_note": "unused",
            "seed": 7,
            "poll_interval_seconds": 0.05,
        },
        api_key="key-2",
        options={"mode": "pose_sheet", "frames": 4, "max_colors": 12},
    )
    result = provider.generate(prompt="4-pose sprite sheet", size="768x768")
    input_payload = calls[0]["payload"]["input"]
    assert input_payload["request_version"] == "artwork_generation.v1"
    assert input_payload["task"] == "generate_artwork"
    assert input_payload["mode"] == "pose_sheet" and input_payload["frames"] == 4
    assert input_payload["size"] == {"width": 768, "height": 768}
    assert input_payload["seed"] == 7
    assert input_payload["parameters"]["num_inference_steps"] == 20
    assert result.image_bytes == png
    assert result.model == "sdxl-base-v1"
    assert result.metadata["seed"] == 7
    assert result.metadata["worker_metadata"]["mode"] == "pose_sheet"


def test_runpod_provider_failure_timeout_cancel_and_malformed_output(monkeypatch):
    # Worker failure is terminal and not automatically retried.
    _fake_runpod_transport(monkeypatch, [{"id": "job-abc", "status": "FAILED", "error": "CUDA out of memory"}])
    provider = providers.RunPodServerlessImageProvider(
        endpoint_id="endpoint-1", model="m", api_key="k", poll_interval_seconds=0.05
    )
    with pytest.raises(providers.ProviderError) as info:
        provider.generate(prompt="a sun")
    assert info.value.code == "AI_JOB_FAILED" and info.value.retryable is False
    assert "CUDA out of memory" in info.value.message

    # Timeout cancels the remote job and reports AI_PROVIDER_TIMEOUT.
    calls = _fake_runpod_transport(monkeypatch, [{"id": "job-abc", "status": "IN_QUEUE"}])
    clock = {"now": 0.0}

    def fake_monotonic():
        return clock["now"]

    def fake_sleep(seconds):
        clock["now"] += max(seconds, 0.5)

    monkeypatch.setattr(providers.time, "monotonic", fake_monotonic)
    monkeypatch.setattr(providers.time, "sleep", fake_sleep)
    provider = providers.RunPodServerlessImageProvider(
        endpoint_id="endpoint-1", model="m", api_key="k", poll_interval_seconds=0.05, max_wait_seconds=1.0
    )
    with pytest.raises(providers.ProviderError) as info:
        provider.generate(prompt="a sun")
    assert info.value.code == "AI_PROVIDER_TIMEOUT" and info.value.retryable is False
    assert any(c["method"] == "POST" and "/cancel/job-abc" in c["url"] for c in calls)

    # Caller cancellation checks the flag between polls and cancels remotely.
    calls = _fake_runpod_transport(monkeypatch, [{"id": "job-abc", "status": "IN_PROGRESS"}])
    provider = providers.RunPodServerlessImageProvider(
        endpoint_id="endpoint-1", model="m", api_key="k", poll_interval_seconds=0.05, cancel_check=lambda: True
    )
    with pytest.raises(providers.ProviderError) as info:
        provider.generate(prompt="a sun")
    assert info.value.code == "AI_CANCELLED"
    assert any(c["method"] == "POST" and "/cancel/job-abc" in c["url"] for c in calls)

    # Completed job without output is rejected, never silently accepted.
    _fake_runpod_transport(monkeypatch, [{"id": "job-abc", "status": "COMPLETED"}])
    provider = providers.RunPodServerlessImageProvider(endpoint_id="endpoint-1", model="m", api_key="k")
    with pytest.raises(providers.ProviderError) as info:
        provider.generate(prompt="a sun")
    assert info.value.code == "AI_INVALID_RESPONSE"


def test_runpod_comfyui_flux_workflow_and_output_parsing(monkeypatch):
    png = _png_bytes()
    b64 = base64.b64encode(png).decode()
    calls = _fake_runpod_transport(
        monkeypatch,
        [
            {
                "id": "job-abc",
                "status": "COMPLETED",
                "output": {"images": [{"filename": "yoto_00001_.png", "type": "base64", "data": b64}]},
            }
        ],
    )
    provider = providers.RunPodServerlessImageProvider(
        endpoint_id="endpoint-1",
        model="black-forest-labs/FLUX.1-dev",
        api_key="k",
        poll_interval_seconds=0.05,
        num_inference_steps=10,
        seed=99,
    )
    result = provider.generate(prompt="Pixel art sprite sheet, 2x2 grid", size="768x768")
    input_payload = calls[0]["payload"]["input"]
    workflow = input_payload["workflow"]
    assert workflow["6"]["inputs"]["text"] == "Pixel art sprite sheet, 2x2 grid"
    assert workflow["30"]["inputs"]["ckpt_name"] == "flux1-dev-fp8.safetensors"
    assert workflow["27"]["inputs"]["width"] == 768 and workflow["27"]["inputs"]["height"] == 768
    assert workflow["31"]["inputs"]["seed"] == 99 and workflow["31"]["inputs"]["steps"] == 10
    assert workflow["35"]["inputs"]["guidance"] == 3.5
    assert result.image_bytes == png and result.media_type == "image/png"
    assert result.metadata["worker_kind"] == "comfyui_flux" and result.metadata["seed"] == 99
    assert result.model == "black-forest-labs/FLUX.1-dev"


def test_runpod_provider_config_and_health_check(monkeypatch):
    with pytest.raises(providers.ProviderError) as info:
        providers.RunPodServerlessImageProvider(endpoint_id="", model="m", api_key="k")
    assert info.value.code == "AI_CONFIG_INVALID"
    with pytest.raises(providers.ProviderError) as info:
        providers.RunPodServerlessImageProvider(endpoint_id="ep", model="m", api_key=None)
    assert info.value.code == "AI_CONFIG_INVALID"
    with pytest.raises(providers.ProviderError) as info:
        providers.RunPodServerlessImageProvider(endpoint_id="ep", model="m", api_key="k", worker_kind="other")
    assert info.value.code == "AI_CONFIG_INVALID"
    with pytest.raises(providers.ProviderError) as info:
        providers.make_image_provider("runpod_serverless", {"endpoint_id": "ep", "model": "m"}, api_key="k").generate(prompt="x", size="1000x1000")
    assert info.value.code == "AI_CONFIG_INVALID"
    assert providers.provider_cost_estimate("runpod_serverless", input_tokens=None, output_tokens=None, images=1) is None

    calls = _fake_runpod_transport(monkeypatch, [], health={"workers": {"idle": 2}, "jobs": {"inQueue": 0}})
    provider = providers.RunPodServerlessImageProvider(endpoint_id="ep", model="m", api_key="k")
    health = provider.test_connection()
    assert health["endpoint_id"] == "ep"
    assert health["health"]["workers"]["idle"] == 2
    assert len(calls) == 1 and calls[0]["method"] == "GET" and calls[0]["url"].endswith("/ep/health")
    assert not any(c["url"].endswith("/run") for c in calls)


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

def test_runpod_comfyui_sdxl_workflow_settings_lora_and_metadata(monkeypatch):
    png = _png_bytes()
    b64 = base64.b64encode(png).decode()
    calls = _fake_runpod_transport(
        monkeypatch,
        [
            {
                "id": "job-sdxl-1",
                "status": "COMPLETED",
                "delayTime": 1200,
                "executionTime": 8000,
                "output": {"images": [{"filename": "yoto_artwork_00001_.png", "type": "base64", "data": b64}]},
            }
        ],
    )
    provider = providers.make_image_provider(
        "runpod_serverless",
        {
            "endpoint_id": "sdxl-endpoint",
            "model": "stabilityai/stable-diffusion-xl-base-1.0 + pixel-art-xl",
            "base_url": "https://runpod.example.invalid/v2",
            "worker_kind": "comfyui_sdxl",
            "checkpoint": "sd_xl_base_1.0.safetensors",
            "lora_name": "pixel-art-xl.safetensors",
            "lora_strength": 0.85,
            "sampler_name": "dpmpp_2m",
            "scheduler": "karras",
            "num_inference_steps": 28,
            "guidance_scale": 6.5,
            "image_width": 768,
            "image_height": 768,
            "negative_prompt": "blurry, text",
            "seed": 1234,
            "poll_interval_seconds": 0.05,
            "gpu_price_per_hour": 0.58,
        },
        api_key="key-sdxl",
    )
    result = provider.generate(prompt="Pixel art sprite sheet, 2x2 grid", size="1024x1024")
    workflow = calls[0]["payload"]["input"]["workflow"]
    assert workflow["4"]["inputs"]["ckpt_name"] == "sd_xl_base_1.0.safetensors"
    assert workflow["10"]["class_type"] == "LoraLoader"
    assert workflow["10"]["inputs"]["lora_name"] == "pixel-art-xl.safetensors"
    assert workflow["10"]["inputs"]["strength_model"] == 0.85
    assert workflow["10"]["inputs"]["strength_clip"] == 0.85
    assert workflow["3"]["inputs"]["model"] == ["10", 0]
    assert workflow["6"]["inputs"]["clip"] == ["10", 1]
    assert workflow["6"]["inputs"]["text"] == "Pixel art sprite sheet, 2x2 grid"
    assert workflow["7"]["inputs"]["text"] == "blurry, text"
    assert workflow["5"]["inputs"] == {"width": 768, "height": 768, "batch_size": 1}
    sampler = workflow["3"]["inputs"]
    assert sampler["seed"] == 1234 and sampler["steps"] == 28 and sampler["cfg"] == 6.5
    assert sampler["sampler_name"] == "dpmpp_2m" and sampler["scheduler"] == "karras"
    assert workflow["8"]["inputs"]["vae"] == ["4", 2]
    assert result.image_bytes == png and result.metadata["worker_kind"] == "comfyui_sdxl"
    assert result.metadata["checkpoint"] == "sd_xl_base_1.0.safetensors"
    assert result.metadata["lora_name"] == "pixel-art-xl.safetensors"
    assert result.metadata["lora_strength"] == 0.85
    assert result.metadata["sampler_name"] == "dpmpp_2m" and result.metadata["scheduler"] == "karras"
    assert result.metadata["num_inference_steps"] == 28 and result.metadata["guidance_scale"] == 6.5
    assert result.metadata["image_width"] == 768 and result.metadata["image_height"] == 768
    assert result.metadata["seed"] == 1234
    assert "key-sdxl" not in str(result.metadata)
    # cost estimate uses delay + execution + idle timeout at the configured price
    assert result.metadata["billable_estimate_ms"] == 1200 + 8000 + 10_000
    assert result.cost_estimate_usd == round(0.58 * (19200 / 3_600_000), 6)


def test_runpod_comfyui_sdxl_model_only_lora_uses_lora_loader_model_only(monkeypatch):
    png = _png_bytes()
    b64 = base64.b64encode(png).decode()
    calls = _fake_runpod_transport(
        monkeypatch,
        [
            {
                "id": "job-lightning-1",
                "status": "COMPLETED",
                "delayTime": 500,
                "executionTime": 2500,
                "output": {"images": [{"type": "base64", "data": b64}]},
            }
        ],
    )
    provider = providers.make_image_provider(
        "runpod_serverless",
        {
            "endpoint_id": "sdxl-lightning-endpoint",
            "model": "stabilityai/stable-diffusion-xl-base-1.0 + SDXL-Lightning 4-step LoRA",
            "base_url": "https://runpod.example.invalid/v2",
            "worker_kind": "comfyui_sdxl",
            "checkpoint": "sd_xl_base_1.0.safetensors",
            "lora_name": "sdxl_lightning_4step_lora.safetensors",
            "lora_strength": 1.0,
            "lora_model_only": True,
            "sampler_name": "euler",
            "scheduler": "sgm_uniform",
            "num_inference_steps": 4,
            "guidance_scale": 1.0,
            "image_width": 1024,
            "image_height": 1024,
            "seed": 77,
            "poll_interval_seconds": 0.05,
        },
        api_key="key-lightning",
    )
    result = provider.generate(prompt="pixel art sprite sheet", size="1024x1024")
    workflow = calls[0]["payload"]["input"]["workflow"]
    assert workflow["10"]["class_type"] == "LoraLoaderModelOnly"
    assert workflow["10"]["inputs"] == {
        "lora_name": "sdxl_lightning_4step_lora.safetensors",
        "strength_model": 1.0,
        "model": ["4", 0],
    }
    # Model-only LoRA leaves CLIP on the checkpoint encoder.
    assert workflow["6"]["inputs"]["clip"] == ["4", 1]
    assert workflow["7"]["inputs"]["clip"] == ["4", 1]
    assert workflow["3"]["inputs"]["model"] == ["10", 0]
    assert workflow["3"]["inputs"]["steps"] == 4
    assert workflow["3"]["inputs"]["cfg"] == 1.0
    assert workflow["3"]["inputs"]["sampler_name"] == "euler"
    assert workflow["3"]["inputs"]["scheduler"] == "sgm_uniform"
    assert result.metadata["lora_model_only"] is True
    assert result.metadata["lora_name"] == "sdxl_lightning_4step_lora.safetensors"

    for override in ({"lora_model_only": "yes"}, {"lora_model_only": 1}):
        with pytest.raises(providers.ProviderError) as info:
            providers.make_image_provider(
                "runpod_serverless",
                {"endpoint_id": "ep", "model": "m", "worker_kind": "comfyui_sdxl", **override},
                api_key="k",
            )
        assert info.value.code == "AI_CONFIG_INVALID"


def test_runpod_comfyui_sdxl_base_workflow_has_no_lora_node(monkeypatch):
    png = _png_bytes()
    b64 = base64.b64encode(png).decode()
    calls = _fake_runpod_transport(
        monkeypatch,
        [{"id": "job-sdxl-2", "status": "COMPLETED", "output": {"images": [{"type": "base64", "data": b64}]}}],
    )
    provider = providers.RunPodServerlessImageProvider(
        endpoint_id="ep",
        model="stabilityai/stable-diffusion-xl-base-1.0",
        api_key="k",
        worker_kind="comfyui_sdxl",
        poll_interval_seconds=0.05,
        seed=5,
    )
    provider.generate(prompt="pixel art whale", size="512x512")
    workflow = calls[0]["payload"]["input"]["workflow"]
    assert "10" not in workflow
    assert workflow["3"]["inputs"]["model"] == ["4", 0]
    assert workflow["6"]["inputs"]["clip"] == ["4", 1]
    assert workflow["5"]["inputs"] == {"width": 512, "height": 512, "batch_size": 1}
    assert workflow["3"]["inputs"]["cfg"] == 7.5
    assert workflow["3"]["inputs"]["steps"] == 20
    assert workflow["7"]["inputs"]["text"] == providers.RUNPOD_NEGATIVE_PROMPT


def test_runpod_comfyui_sdxl_config_validation():
    assert "comfyui_sdxl" in providers.RUNPOD_WORKER_KINDS
    base = {"endpoint_id": "ep", "model": "m", "worker_kind": "comfyui_sdxl"}
    cases = [
        {"checkpoint": "../escape.safetensors"},
        {"checkpoint": "dir/model.safetensors"},
        {"lora_name": "bad/lora.safetensors"},
        {"lora_strength": 3.0},
        {"lora_model_only": "yes"},
        {"lora_strength": -0.1},
        {"sampler_name": "not-a-sampler"},
        {"scheduler": "not-a-scheduler"},
        {"image_width": 1000},
        {"image_height": 100},
        {"negative_prompt": "x" * 1001},
    ]
    for override in cases:
        with pytest.raises(providers.ProviderError) as info:
            providers.make_image_provider("runpod_serverless", {**base, **override}, api_key="k")
        assert info.value.code == "AI_CONFIG_INVALID", override
