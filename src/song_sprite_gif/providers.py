"""Optional AI provider adapters for song interpretation and image generation.

AI is strictly optional: nothing in validation, animation, rendering, or
storage imports this module. Adapters are thin, provider-independent wrappers
around plain HTTP APIs using only the standard library, so no vendor SDK is
required. All functions are deterministic given the same provider response.

Errors are reported as :class:`ProviderError` with a stable ``code`` so hosts
(for example Yoto Studio) can present actionable messages and record usage.
"""

from __future__ import annotations

import base64
import json
import re
import secrets
import socket
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from typing import Any, Callable, Mapping

TEXT_ADAPTERS = ("openai_compatible", "ollama")
IMAGE_ADAPTERS = ("openai_compatible", "runpod_serverless", "local_comfyui")
RUNPOD_DEFAULT_BASE_URL = "https://api.runpod.ai/v2"
RUNPOD_WORKER_KINDS = ("comfyui_flux", "comfyui_sdxl", "sdxl", "artwork_v1")
COMFYUI_FLUX_CHECKPOINT = "flux1-dev-fp8.safetensors"
# M10: ComfyUI SDXL workflow defaults (zero-build worker-comfyui `sdxl` image
# bakes `sd_xl_base_1.0.safetensors`; a LoRA requires an image that includes it).
COMFYUI_SDXL_DEFAULT_CHECKPOINT = "sd_xl_base_1.0.safetensors"
COMFYUI_SDXL_SAMPLERS = (
    "dpmpp_2m",
    "dpmpp_2m_sde",
    "dpmpp_sde",
    "euler",
    "euler_ancestral",
    "ddim",
    "uni_pc",
)
COMFYUI_SDXL_SCHEDULERS = ("karras", "normal", "exponential", "sgm_uniform", "simple", "ddim_uniform", "beta")
_COMFYUI_MODEL_FILENAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,199}$")
RUNPOD_REQUEST_VERSION = "artwork_generation.v1"
RUNPOD_NEGATIVE_PROMPT = (
    "photo, photorealistic, 3d render, blurry, soft focus, gradient, antialiasing, "
    "text, watermark, signature, frame border, drop shadow, busy background, multiple subjects"
)
_ENDPOINT_ID_PATTERN = re.compile(r"^[A-Za-z0-9_.-]{1,128}$")
MAX_JSON_RESPONSE_BYTES = 10 * 1024 * 1024
MAX_IMAGE_BYTES = 20 * 1024 * 1024


class ProviderError(RuntimeError):
    """A provider call failed. ``code`` is stable; ``message`` is for humans."""

    def __init__(
        self,
        message: str,
        *,
        code: str = "AI_PROVIDER_ERROR",
        retryable: bool = False,
        status: int | None = None,
        detail: Mapping[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.code = code
        self.retryable = retryable
        self.status = status
        self.detail = dict(detail or {})


@dataclass(frozen=True)
class TextResult:
    text: str
    model: str
    input_tokens: int | None = None
    output_tokens: int | None = None
    raw: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class ImageResult:
    image_bytes: bytes
    media_type: str
    model: str
    images: int = 1
    revised_prompt: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)
    cost_estimate_usd: float | None = None


# ---------------------------------------------------------------------------
# HTTP helpers (monkeypatched in tests; no network in the test suite)


def _post_json(url: str, payload: dict[str, Any], headers: Mapping[str, str], timeout: float) -> dict[str, Any]:
    data = json.dumps(payload).encode("utf-8")
    request_headers = {"Content-Type": "application/json", "Accept": "application/json", **headers}
    request = urllib.request.Request(url, data=data, headers=request_headers, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            raw = response.read(MAX_JSON_RESPONSE_BYTES + 1)
            if len(raw) > MAX_JSON_RESPONSE_BYTES:
                raise ProviderError(
                    "The provider response was too large.",
                    code="AI_INVALID_RESPONSE",
                )
            body = raw.decode("utf-8", errors="replace")
    except urllib.error.HTTPError as exc:  # noqa: PERF203 - explicit mapping below
        detail = ""
        try:
            detail = exc.read().decode("utf-8", errors="replace")[:500]
        except Exception:  # pragma: no cover - defensive
            pass
        status = int(exc.code)
        if status in (401, 403):
            raise ProviderError(
                "The provider rejected the API key or permissions (authentication failed).",
                code="AI_AUTH_FAILED",
                status=status,
            ) from exc
        if status == 429:
            raise ProviderError(
                "The provider rate-limited the request. Wait a moment and try again.",
                code="AI_RATE_LIMITED",
                retryable=True,
                status=status,
            ) from exc
        if status >= 500:
            raise ProviderError(
                f"The provider is temporarily unavailable (HTTP {status}).",
                code="AI_PROVIDER_UNAVAILABLE",
                retryable=True,
                status=status,
            ) from exc
        raise ProviderError(
            f"The provider rejected the request (HTTP {status}). {detail}".strip(),
            code="AI_REQUEST_REJECTED",
            status=status,
            detail={"response": detail},
        ) from exc
    except (urllib.error.URLError, socket.timeout, TimeoutError, OSError) as exc:
        raise ProviderError(
            f"Could not reach the provider: {exc}",
            code="AI_PROVIDER_UNAVAILABLE",
            retryable=True,
        ) from exc
    try:
        parsed = json.loads(body or "{}")
    except ValueError as exc:
        raise ProviderError(
            "The provider returned a response that is not valid JSON.",
            code="AI_INVALID_RESPONSE",
            retryable=True,
        ) from exc
    if not isinstance(parsed, dict):
        raise ProviderError("The provider returned an unexpected response shape.", code="AI_INVALID_RESPONSE")
    return parsed


def _get_bytes(url: str, headers: Mapping[str, str], timeout: float) -> tuple[bytes, str]:
    scheme = urllib.parse.urlsplit(url).scheme.lower()
    if scheme not in ("http", "https"):
        raise ProviderError(
            "The provider returned an image URL that is not http(s).",
            code="AI_INVALID_RESPONSE",
        )
    request = urllib.request.Request(url, headers=dict(headers), method="GET")
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            content_type = response.headers.get("Content-Type", "image/png")
            data = response.read(MAX_IMAGE_BYTES + 1)
            if len(data) > MAX_IMAGE_BYTES:
                raise ProviderError(
                    "The generated image was too large.",
                    code="AI_INVALID_RESPONSE",
                )
            return data, content_type
    except ProviderError:
        raise
    except (urllib.error.URLError, socket.timeout, TimeoutError, OSError) as exc:
        raise ProviderError(
            f"Could not download the generated image: {exc}",
            code="AI_PROVIDER_UNAVAILABLE",
            retryable=True,
        ) from exc


def _auth_headers(api_key: str | None) -> dict[str, str]:
    return {"Authorization": f"Bearer {api_key}"} if api_key else {}


def _request_json(
    method: str,
    url: str,
    payload: dict[str, Any] | None,
    headers: Mapping[str, str],
    timeout: float,
    *,
    max_retries: int = 0,
    retry_statuses: tuple[int, ...] = (429,),
) -> dict[str, Any]:
    """Send one JSON request with bounded retries for explicitly safe statuses.

    ``max_retries`` is only non-zero where a retry cannot duplicate a billed
    job (for example GET /status or a rate-limited POST /run). Network errors
    and 5xx responses are never retried by default.
    """
    method = method.upper()
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    request_headers = {"Accept": "application/json", **headers}
    if data is not None:
        request_headers.setdefault("Content-Type", "application/json")
    attempts = max(1, int(max_retries) + 1)
    last_error: ProviderError | None = None
    for attempt in range(attempts):
        request = urllib.request.Request(url, data=data, headers=request_headers, method=method)
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                raw = response.read(MAX_JSON_RESPONSE_BYTES + 1)
                if len(raw) > MAX_JSON_RESPONSE_BYTES:
                    raise ProviderError("The provider response was too large.", code="AI_INVALID_RESPONSE")
                body = raw.decode("utf-8", errors="replace")
            try:
                parsed = json.loads(body or "{}")
            except ValueError as exc:
                raise ProviderError(
                    "The provider returned a response that is not valid JSON.",
                    code="AI_INVALID_RESPONSE",
                    retryable=True,
                ) from exc
            if not isinstance(parsed, dict):
                raise ProviderError("The provider returned an unexpected response shape.", code="AI_INVALID_RESPONSE")
            return parsed
        except urllib.error.HTTPError as exc:
            status = int(exc.code)
            detail = ""
            try:
                detail = exc.read().decode("utf-8", errors="replace")[:500]
            except Exception:  # pragma: no cover - defensive
                pass
            if status in (401, 403):
                raise ProviderError(
                    "The provider rejected the API key or permissions (authentication failed).",
                    code="AI_AUTH_FAILED",
                    status=status,
                ) from exc
            if status == 429:
                last_error = ProviderError(
                    "The provider rate-limited the request. Wait a moment and try again.",
                    code="AI_RATE_LIMITED",
                    retryable=True,
                    status=status,
                )
                if attempt + 1 < attempts:
                    time.sleep(min(8.0, 0.5 * (2**attempt)))
                    continue
                raise last_error from exc
            if status >= 500:
                last_error = ProviderError(
                    f"The provider is temporarily unavailable (HTTP {status}).",
                    code="AI_PROVIDER_UNAVAILABLE",
                    retryable=True,
                    status=status,
                )
                if status in retry_statuses and attempt + 1 < attempts:
                    time.sleep(min(4.0, 0.5 * (2**attempt)))
                    continue
                raise last_error from exc
            raise ProviderError(
                f"The provider rejected the request (HTTP {status}). {detail}".strip(),
                code="AI_REQUEST_REJECTED",
                status=status,
                detail={"response": detail},
            ) from exc
        except ProviderError:
            raise
        except (urllib.error.URLError, socket.timeout, TimeoutError, OSError) as exc:
            last_error = ProviderError(
                f"Could not reach the provider: {exc}",
                code="AI_PROVIDER_UNAVAILABLE",
                retryable=True,
            )
            if attempt + 1 < attempts:
                time.sleep(min(4.0, 0.5 * (2**attempt)))
                continue
            raise last_error from exc
    raise last_error or ProviderError("The provider request failed.", code="AI_PROVIDER_UNAVAILABLE", retryable=True)


def _decode_base64_image(text: str) -> bytes:
    compact = "".join(str(text or "").split())
    if not compact:
        raise ProviderError("The provider returned empty image data.", code="AI_INVALID_RESPONSE")
    try:
        data = base64.b64decode(compact, validate=False)
    except Exception as exc:
        raise ProviderError("The provider returned invalid base64 image data.", code="AI_INVALID_RESPONSE") from exc
    if len(data) > MAX_IMAGE_BYTES:
        raise ProviderError("The generated image was too large.", code="AI_INVALID_RESPONSE")
    return data


def _parse_image_size(size: str) -> tuple[int, int]:
    parts = str(size or "").strip().lower().replace(" ", "").split("x")
    if len(parts) != 2 or not all(part.isdigit() for part in parts):
        raise ProviderError("Image size must look like 1024x1024.", code="AI_CONFIG_INVALID")
    width, height = int(parts[0]), int(parts[1])
    if not (256 <= width <= 1536 and 256 <= height <= 1536 and width % 64 == 0 and height % 64 == 0):
        raise ProviderError(
            "Image size must be 256-1536 pixels per side in multiples of 64.",
            code="AI_CONFIG_INVALID",
        )
    return width, height


# ---------------------------------------------------------------------------
# Text providers


class OpenAICompatibleTextProvider:
    """Any OpenAI-compatible ``/chat/completions`` endpoint (hosted or local)."""

    adapter_id = "openai_compatible"

    def __init__(self, *, base_url: str, model: str, api_key: str | None = None, timeout: float = 60.0) -> None:
        if not base_url:
            raise ProviderError("A base URL is required for an OpenAI-compatible provider.", code="AI_CONFIG_INVALID")
        if not model:
            raise ProviderError("A model name is required.", code="AI_CONFIG_INVALID")
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.api_key = api_key
        self.timeout = timeout

    def complete(self, *, system: str, prompt: str, temperature: float = 0.2, max_output_tokens: int = 400) -> TextResult:
        url = f"{self.base_url}/chat/completions"
        headers = _auth_headers(self.api_key)
        base_payload: dict[str, Any] = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": prompt},
            ],
            "temperature": temperature,
            "max_tokens": max_output_tokens,
        }
        try:
            data = _post_json(url, {**base_payload, "response_format": {"type": "json_object"}}, headers, self.timeout)
        except ProviderError as exc:
            if exc.code == "AI_REQUEST_REJECTED" and exc.status == 400:
                # Some compatible servers do not support response_format.
                data = _post_json(url, base_payload, headers, self.timeout)
            else:
                raise
        try:
            choices = data.get("choices") or []
            message = choices[0]["message"]["content"]
            if isinstance(message, list):  # some providers return content parts
                message = "".join(part.get("text", "") for part in message if isinstance(part, dict))
        except (KeyError, IndexError, TypeError) as exc:
            raise ProviderError("The provider response did not contain a message.", code="AI_INVALID_RESPONSE") from exc
        if not isinstance(message, str) or not message.strip():
            raise ProviderError("The provider returned an empty message.", code="AI_INVALID_RESPONSE")
        usage = data.get("usage") or {}
        return TextResult(
            text=message,
            model=str(data.get("model") or self.model),
            input_tokens=usage.get("prompt_tokens"),
            output_tokens=usage.get("completion_tokens"),
            raw=data,
        )


class OllamaTextProvider:
    """Local Ollama server (``/api/chat``) for lightweight interpretation."""

    adapter_id = "ollama"

    def __init__(self, *, base_url: str = "http://127.0.0.1:11434", model: str, api_key: str | None = None, timeout: float = 120.0) -> None:
        if not model:
            raise ProviderError("A model name is required.", code="AI_CONFIG_INVALID")
        self.base_url = base_url.rstrip("/") or "http://127.0.0.1:11434"
        self.model = model
        self.timeout = timeout

    def complete(self, *, system: str, prompt: str, temperature: float = 0.2, max_output_tokens: int = 400) -> TextResult:
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": prompt},
            ],
            "stream": False,
            "format": "json",
            "options": {"temperature": temperature, "num_predict": max_output_tokens},
        }
        data = _post_json(f"{self.base_url}/api/chat", payload, {}, self.timeout)
        try:
            message = data["message"]["content"]
        except (KeyError, TypeError) as exc:
            raise ProviderError("The Ollama response did not contain a message.", code="AI_INVALID_RESPONSE") from exc
        if not isinstance(message, str) or not message.strip():
            raise ProviderError("Ollama returned an empty message.", code="AI_INVALID_RESPONSE")
        return TextResult(
            text=message,
            model=str(data.get("model") or self.model),
            input_tokens=data.get("prompt_eval_count"),
            output_tokens=data.get("eval_count"),
            raw=data,
        )


# ---------------------------------------------------------------------------
# Image providers


class OpenAICompatibleImageProvider:
    """OpenAI-compatible ``/images/generations`` endpoint."""

    adapter_id = "openai_compatible"

    def __init__(self, *, base_url: str, model: str, api_key: str | None = None, timeout: float = 120.0) -> None:
        if not base_url:
            raise ProviderError("A base URL is required for an OpenAI-compatible image provider.", code="AI_CONFIG_INVALID")
        if not model:
            raise ProviderError("A model name is required.", code="AI_CONFIG_INVALID")
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.api_key = api_key
        self.timeout = timeout

    def generate(self, *, prompt: str, size: str = "1024x1024") -> ImageResult:
        url = f"{self.base_url}/images/generations"
        headers = _auth_headers(self.api_key)
        payload: dict[str, Any] = {"model": self.model, "prompt": prompt, "n": 1, "size": size}
        try:
            data = _post_json(url, {**payload, "response_format": "b64_json"}, headers, self.timeout)
        except ProviderError as exc:
            if exc.code == "AI_REQUEST_REJECTED" and exc.status == 400:
                data = _post_json(url, payload, headers, self.timeout)
            else:
                raise
        try:
            entries = data.get("data") or []
            entry = entries[0]
        except (IndexError, TypeError) as exc:
            raise ProviderError("The provider response did not contain an image.", code="AI_INVALID_RESPONSE") from exc
        if isinstance(entry, dict) and entry.get("b64_json"):
            try:
                image_bytes = base64.b64decode(entry["b64_json"], validate=False)
            except Exception as exc:
                raise ProviderError("The provider returned invalid base64 image data.", code="AI_INVALID_RESPONSE") from exc
            media_type = "image/png"
        elif isinstance(entry, dict) and entry.get("url"):
            image_bytes, media_type = _get_bytes(entry["url"], {}, self.timeout)
        else:
            raise ProviderError("The provider returned no image data.", code="AI_INVALID_RESPONSE")
        if not image_bytes:
            raise ProviderError("The provider returned an empty image.", code="AI_INVALID_RESPONSE")
        return ImageResult(
            image_bytes=image_bytes,
            media_type=media_type.split(";")[0],
            model=str(data.get("model") or self.model),
            images=1,
            revised_prompt=entry.get("revised_prompt") if isinstance(entry, dict) else None,
        )


def _build_comfyui_sdxl_workflow(
    *,
    prompt: str,
    negative_prompt: str,
    seed: int,
    width: int,
    height: int,
    checkpoint: str,
    lora_name: str | None,
    lora_strength: float,
    lora_model_only: bool,
    sampler_name: str,
    scheduler: str,
    num_inference_steps: int,
    guidance_scale: float,
) -> dict[str, Any]:
    """Build the exact ComfyUI SDXL workflow used by M10-M16 (shared local/hosted)."""
    clip_source: list[Any] = ["10", 1] if lora_name and not lora_model_only else ["4", 1]
    workflow: dict[str, Any] = {
        "3": {
            "inputs": {
                "seed": seed,
                "steps": num_inference_steps,
                "cfg": guidance_scale,
                "sampler_name": sampler_name,
                "scheduler": scheduler,
                "denoise": 1,
                "model": ["10", 0] if lora_name else ["4", 0],
                "positive": ["6", 0],
                "negative": ["7", 0],
                "latent_image": ["5", 0],
            },
            "class_type": "KSampler",
            "_meta": {"title": "KSampler"},
        },
        "4": {
            "inputs": {"ckpt_name": checkpoint},
            "class_type": "CheckpointLoaderSimple",
            "_meta": {"title": "Load Checkpoint"},
        },
        "5": {
            "inputs": {"width": width, "height": height, "batch_size": 1},
            "class_type": "EmptyLatentImage",
            "_meta": {"title": "Empty Latent Image"},
        },
        "6": {
            "inputs": {"text": prompt, "clip": clip_source},
            "class_type": "CLIPTextEncode",
            "_meta": {"title": "CLIP Text Encode (Positive Prompt)"},
        },
        "7": {
            "inputs": {"text": negative_prompt, "clip": clip_source},
            "class_type": "CLIPTextEncode",
            "_meta": {"title": "CLIP Text Encode (Negative Prompt)"},
        },
        "8": {
            "inputs": {"samples": ["3", 0], "vae": ["4", 2]},
            "class_type": "VAEDecode",
            "_meta": {"title": "VAE Decode"},
        },
        "9": {
            "inputs": {"filename_prefix": "yoto_artwork", "images": ["8", 0]},
            "class_type": "SaveImage",
            "_meta": {"title": "Save Image"},
        },
    }
    if lora_name:
        if lora_model_only:
            # Model-only LoRAs (for example SDXL-Lightning) match the
            # official ComfyUI workflow with LoraLoaderModelOnly.
            workflow["10"] = {
                "inputs": {
                    "lora_name": lora_name,
                    "strength_model": lora_strength,
                    "model": ["4", 0],
                },
                "class_type": "LoraLoaderModelOnly",
                "_meta": {"title": "Load LoRA (model only)"},
            }
        else:
            workflow["10"] = {
                "inputs": {
                    "lora_name": lora_name,
                    "strength_model": lora_strength,
                    "strength_clip": lora_strength,
                    "model": ["4", 0],
                    "clip": ["4", 1],
                },
                "class_type": "LoraLoader",
                "_meta": {"title": "Load LoRA"},
            }
    return workflow


class RunPodServerlessImageProvider:
    """RunPod Serverless queue endpoint adapter (``/run``, ``/status``, ``/cancel``).

    Supports three worker styles:

    - ``comfyui_flux`` (default) — the public ``runpod-workers/worker-comfyui``
      Hub worker with FLUX.1-dev fp8 baked in. The adapter builds the bundled
      FLUX text-to-image workflow and reads the base64 image from
      ``output.images[0]``. This release publishes CUDA 12.8-13.2 support and
      fits the 24 GB ``AMPERE_24`` serverless pool.
    - ``comfyui_sdxl`` (M10) — the same ComfyUI worker contract using an SDXL
      workflow (``CheckpointLoaderSimple`` → optional ``LoraLoader`` →
      ``CLIPTextEncode`` ×2 → ``EmptyLatentImage`` → ``KSampler`` →
      ``VAEDecode`` → ``SaveImage``). The checkpoint name, optional LoRA,
      sampler, scheduler, steps, CFG, image size, and negative prompt are
      configurable; the FLUX workflow path above is untouched.
    - ``sdxl`` — the public ``runpod-workers/worker-sdxl`` Hub worker. The
      request is mapped onto its documented input fields and the image is read
      from ``output.images[0]`` (data URL or URL).
    - ``artwork_v1`` — the reproducible worker in ``workers/runpod-artwork``.
      The request is the versioned structured contract
      ``artwork_generation.v1`` (mode, frames, prompt, size, parameters) and
      the response carries base64 image bytes plus model/seed metadata.

    All requests go through the RunPod public Serverless HTTP API
    (``https://api.runpod.ai/v2/{endpoint_id}/...``) using the standard library
    only. The API key is sent only in the Authorization header and never
    appears in error messages or recorded metadata.
    """

    adapter_id = "runpod_serverless"

    def __init__(
        self,
        *,
        endpoint_id: str,
        model: str,
        api_key: str | None = None,
        base_url: str = RUNPOD_DEFAULT_BASE_URL,
        worker_kind: str = "comfyui_flux",
        timeout: float = 60.0,
        max_wait_seconds: float = 600.0,
        poll_interval_seconds: float = 1.5,
        on_progress: Callable[[dict[str, Any]], None] | None = None,
        cancel_check: Callable[[], bool] | None = None,
        mode: str = "concept",
        frames: int = 4,
        max_colors: int = 12,
        seed: int | None = None,
        num_inference_steps: int = 20,
        refiner_inference_steps: int = 20,
        guidance_scale: float | None = None,
        gpu_price_per_hour: float | None = None,
        idle_timeout_seconds: float = 10.0,
        checkpoint: str = COMFYUI_SDXL_DEFAULT_CHECKPOINT,
        lora_name: str | None = None,
        lora_strength: float = 1.0,
        lora_model_only: bool = False,
        sampler_name: str = "dpmpp_2m",
        scheduler: str = "karras",
        image_width: int | None = None,
        image_height: int | None = None,
        negative_prompt: str | None = None,
    ) -> None:
        endpoint_id = str(endpoint_id or "").strip()
        if not _ENDPOINT_ID_PATTERN.match(endpoint_id):
            raise ProviderError(
                "A RunPod endpoint ID is required (letters, digits, '.', '_' or '-').",
                code="AI_CONFIG_INVALID",
            )
        if not str(model or "").strip():
            raise ProviderError("A model name is required.", code="AI_CONFIG_INVALID")
        if not api_key:
            raise ProviderError("A RunPod API key is required for a hosted endpoint.", code="AI_CONFIG_INVALID")
        base_url = str(base_url or RUNPOD_DEFAULT_BASE_URL).strip().rstrip("/")
        if not base_url.lower().startswith(("http://", "https://")):
            raise ProviderError("The RunPod API base URL must start with http:// or https://.", code="AI_CONFIG_INVALID")
        if worker_kind not in RUNPOD_WORKER_KINDS:
            raise ProviderError(
                f"Unknown RunPod worker kind '{worker_kind}'. Use one of: {', '.join(RUNPOD_WORKER_KINDS)}.",
                code="AI_CONFIG_INVALID",
            )
        if mode not in ("concept", "pose_sheet", "static", "single_subject"):
            raise ProviderError(f"Unknown animation mode '{mode}'.", code="AI_CONFIG_INVALID")
        if not isinstance(frames, int) or isinstance(frames, bool) or not 2 <= frames <= 8:
            raise ProviderError("frames must be an integer between 2 and 8.", code="AI_CONFIG_INVALID")
        if not 1 <= max_colors <= 255:
            raise ProviderError("max_colors must be between 1 and 255.", code="AI_CONFIG_INVALID")
        if not 1.0 <= timeout <= 600.0:
            raise ProviderError("timeout_seconds must be between 1 and 600.", code="AI_CONFIG_INVALID")
        if not 1.0 <= max_wait_seconds <= 7200.0:
            raise ProviderError("max_wait_seconds must be between 1 and 7200.", code="AI_CONFIG_INVALID")
        if not 0.05 <= poll_interval_seconds <= 60.0:
            raise ProviderError("poll_interval_seconds must be between 0.05 and 60.", code="AI_CONFIG_INVALID")
        for name, value in (("num_inference_steps", num_inference_steps), ("refiner_inference_steps", refiner_inference_steps)):
            if not isinstance(value, int) or isinstance(value, bool) or not 1 <= value <= 80:
                raise ProviderError(f"{name} must be an integer between 1 and 80.", code="AI_CONFIG_INVALID")
        if guidance_scale is None:
            guidance_scale = 3.5 if worker_kind == "comfyui_flux" else 7.5
        if not 1.0 <= guidance_scale <= 20.0:
            raise ProviderError("guidance_scale must be between 1 and 20.", code="AI_CONFIG_INVALID")
        if seed is not None and (not isinstance(seed, int) or isinstance(seed, bool) or seed < 0):
            raise ProviderError("seed must be a non-negative integer.", code="AI_CONFIG_INVALID")
        if gpu_price_per_hour is not None and gpu_price_per_hour < 0:
            raise ProviderError("gpu_price_per_hour must be zero or positive.", code="AI_CONFIG_INVALID")
        if not 0.0 <= idle_timeout_seconds <= 600.0:
            raise ProviderError("idle_timeout_seconds must be between 0 and 600.", code="AI_CONFIG_INVALID")
        checkpoint = str(checkpoint or COMFYUI_SDXL_DEFAULT_CHECKPOINT).strip()
        if not _COMFYUI_MODEL_FILENAME.match(checkpoint) or ".." in checkpoint:
            raise ProviderError("checkpoint must be a plain model filename (letters, digits, '.', '_', '-').", code="AI_CONFIG_INVALID")
        lora_name = str(lora_name).strip() if lora_name not in (None, "") else None
        if lora_name is not None and (not _COMFYUI_MODEL_FILENAME.match(lora_name) or ".." in lora_name):
            raise ProviderError("lora_name must be a plain model filename (letters, digits, '.', '_', '-').", code="AI_CONFIG_INVALID")
        try:
            lora_strength = float(lora_strength)
        except (TypeError, ValueError) as exc:
            raise ProviderError("lora_strength must be a number between 0 and 2.", code="AI_CONFIG_INVALID") from exc
        if not 0.0 <= lora_strength <= 2.0:
            raise ProviderError("lora_strength must be between 0 and 2.", code="AI_CONFIG_INVALID")
        if not isinstance(lora_model_only, bool):
            raise ProviderError("lora_model_only must be true or false.", code="AI_CONFIG_INVALID")
        sampler_name = str(sampler_name or "dpmpp_2m").strip()
        if sampler_name not in COMFYUI_SDXL_SAMPLERS:
            raise ProviderError(
                f"Unknown sampler_name '{sampler_name}'. Use one of: {', '.join(COMFYUI_SDXL_SAMPLERS)}.",
                code="AI_CONFIG_INVALID",
            )
        scheduler = str(scheduler or "karras").strip()
        if scheduler not in COMFYUI_SDXL_SCHEDULERS:
            raise ProviderError(
                f"Unknown scheduler '{scheduler}'. Use one of: {', '.join(COMFYUI_SDXL_SCHEDULERS)}.",
                code="AI_CONFIG_INVALID",
            )
        for name, value in (("image_width", image_width), ("image_height", image_height)):
            if value is None:
                continue
            if isinstance(value, bool) or not isinstance(value, int) or not 256 <= value <= 1536 or value % 64:
                raise ProviderError(f"{name} must be an integer between 256 and 1536 in multiples of 64.", code="AI_CONFIG_INVALID")
        if negative_prompt is None:
            negative_prompt = RUNPOD_NEGATIVE_PROMPT
        if not isinstance(negative_prompt, str):
            raise ProviderError("negative_prompt must be a string.", code="AI_CONFIG_INVALID")
        negative_prompt = negative_prompt.strip()
        if len(negative_prompt) > 1000:
            raise ProviderError("negative_prompt is too long (max 1000 characters).", code="AI_CONFIG_INVALID")
        self.endpoint_id = endpoint_id
        self.model = str(model).strip()
        self.api_key = api_key
        self.base_url = base_url
        self.worker_kind = worker_kind
        self.timeout = float(timeout)
        self.max_wait_seconds = float(max_wait_seconds)
        self.poll_interval_seconds = float(poll_interval_seconds)
        self.on_progress = on_progress
        self.cancel_check = cancel_check
        self.mode = mode
        self.frames = frames
        self.max_colors = max_colors
        self.seed = seed
        self.num_inference_steps = num_inference_steps
        self.refiner_inference_steps = refiner_inference_steps
        self.guidance_scale = float(guidance_scale)
        self.gpu_price_per_hour = float(gpu_price_per_hour) if gpu_price_per_hour is not None else None
        self.idle_timeout_seconds = float(idle_timeout_seconds)
        self.checkpoint = checkpoint
        self.lora_name = lora_name
        self.lora_strength = lora_strength
        self.lora_model_only = lora_model_only
        self.sampler_name = sampler_name
        self.scheduler = scheduler
        self.image_width = image_width
        self.image_height = image_height
        self.negative_prompt = negative_prompt

    # -- HTTP -------------------------------------------------------------

    def _url(self, path: str = "") -> str:
        suffix = f"/{path.lstrip('/')}" if path else ""
        return f"{self.base_url}/{urllib.parse.quote(self.endpoint_id, safe='')}{suffix}"

    def _headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.api_key}"}

    def _call(
        self,
        method: str,
        path: str,
        payload: dict[str, Any] | None = None,
        *,
        timeout: float | None = None,
        max_retries: int = 0,
        retry_statuses: tuple[int, ...] = (429,),
    ) -> dict[str, Any]:
        try:
            return _request_json(
                method,
                self._url(path),
                payload,
                self._headers(),
                timeout if timeout is not None else self.timeout,
                max_retries=max_retries,
                retry_statuses=retry_statuses,
            )
        except ProviderError as exc:
            if exc.status == 404:
                raise ProviderError(
                    f"RunPod endpoint “{self.endpoint_id}” was not found (HTTP 404). "
                    "Check the endpoint ID and that it belongs to this account.",
                    code="AI_REQUEST_REJECTED",
                    status=404,
                    detail={"endpoint_id": self.endpoint_id},
                ) from exc
            raise

    def _emit(self, stage: str, message: str, **extra: Any) -> None:
        if self.on_progress is None:
            return
        try:
            self.on_progress({"stage": stage, "message": message, **extra})
        except Exception:  # pragma: no cover - progress reporting must not break generation
            pass

    # -- public operations ------------------------------------------------

    def test_connection(self) -> dict[str, Any]:
        """Free endpoint health read; no GPU job is submitted."""
        data = self._call(
            "GET",
            "health",
            timeout=min(self.timeout, 30.0),
            max_retries=1,
            retry_statuses=(429, 503),
        )
        return {"endpoint_id": self.endpoint_id, "health": data}

    def generate(self, *, prompt: str, size: str = "1024x1024") -> ImageResult:
        started = time.monotonic()
        width, height = _parse_image_size(size)
        prompt_text = (prompt or "").strip()
        if not prompt_text or len(prompt_text) > 4000:
            raise ProviderError(
                "The image prompt must be between 1 and 4000 characters.",
                code="AI_CONFIG_INVALID",
            )
        request_seed = self.seed if self.seed is not None else secrets.randbelow(2**31 - 1)
        request_input = self._build_input(prompt_text, width, height, request_seed)
        self._emit("submitting", f"Submitting image request to RunPod endpoint “{self.endpoint_id}”")
        timeout_ms = int(self.max_wait_seconds * 1000)
        submitted = self._call(
            "POST",
            "run",
            {
                "input": request_input,
                "policy": {"executionTimeout": timeout_ms, "ttl": timeout_ms + 120_000},
            },
            max_retries=2,
            retry_statuses=(429,),
        )
        remote_job_id = str(submitted.get("id") or "").strip()
        if not remote_job_id:
            raise ProviderError("RunPod did not return a job ID.", code="AI_INVALID_RESPONSE")
        self._emit(
            "queued",
            f"RunPod job {remote_job_id} queued; a GPU worker will start if none is warm",
            remote_job_id=remote_job_id,
            runpod_status=submitted.get("status"),
        )
        status = self._wait_for_job(remote_job_id, started, str(submitted.get("status") or "").upper())
        elapsed_ms = int((time.monotonic() - started) * 1000)
        image_bytes, media_type, model, metadata = self._parse_output(status.get("output"), status, elapsed_ms)
        metadata.setdefault("mode", self.mode)
        metadata.setdefault("frames", self.frames)
        metadata.setdefault("endpoint_id", self.endpoint_id)
        metadata.setdefault("worker_kind", self.worker_kind)
        metadata.setdefault("seed", request_seed)
        if self.worker_kind == "comfyui_sdxl":
            effective_width = self.image_width if self.image_width is not None else width
            effective_height = self.image_height if self.image_height is not None else height
            metadata.update(
                {
                    "checkpoint": self.checkpoint,
                    "lora_name": self.lora_name,
                    "lora_strength": self.lora_strength if self.lora_name else None,
                    "lora_model_only": self.lora_model_only if self.lora_name else None,
                    "sampler_name": self.sampler_name,
                    "scheduler": self.scheduler,
                    "num_inference_steps": self.num_inference_steps,
                    "guidance_scale": self.guidance_scale,
                    "image_width": effective_width,
                    "image_height": effective_height,
                    "negative_prompt": self.negative_prompt,
                }
            )
        metadata["remote_job_id"] = remote_job_id
        billable_ms = elapsed_ms
        delay_ms = metadata.get("delay_ms")
        execution_ms = metadata.get("execution_ms")
        if isinstance(delay_ms, (int, float)) or isinstance(execution_ms, (int, float)):
            billable_ms = int(delay_ms or 0) + int(execution_ms or 0) + int(self.idle_timeout_seconds * 1000)
        estimated_cost: float | None = None
        if self.gpu_price_per_hour is not None:
            estimated_cost = round(self.gpu_price_per_hour * (billable_ms / 3_600_000.0), 6)
            metadata["billable_estimate_ms"] = billable_ms
            metadata["gpu_price_per_hour_usd"] = self.gpu_price_per_hour
            metadata["cost_estimate_usd"] = estimated_cost
        return ImageResult(
            image_bytes=image_bytes,
            media_type=media_type,
            model=model,
            images=1,
            revised_prompt=None,
            metadata=metadata,
            cost_estimate_usd=estimated_cost,
        )

    # -- internals --------------------------------------------------------

    def _build_input(self, prompt: str, width: int, height: int, seed: int) -> dict[str, Any]:
        if self.worker_kind == "artwork_v1":
            return {
                "request_version": RUNPOD_REQUEST_VERSION,
                "task": "generate_artwork",
                "mode": self.mode,
                "frames": self.frames,
                "max_colors": self.max_colors,
                "prompt": prompt,
                "negative_prompt": RUNPOD_NEGATIVE_PROMPT,
                "size": {"width": width, "height": height},
                "seed": seed,
                "parameters": {
                    "num_inference_steps": self.num_inference_steps,
                    "guidance_scale": self.guidance_scale,
                },
            }
        if self.worker_kind == "comfyui_flux":
            # Mirrors the worker-comfyui FLUX.1-dev fp8 example workflow
            # (test_resources/workflows/flux_dev_checkpoint_example.json).
            workflow = {
                "6": {
                    "inputs": {"text": prompt, "clip": ["30", 1]},
                    "class_type": "CLIPTextEncode",
                    "_meta": {"title": "CLIP Text Encode (Positive Prompt)"},
                },
                "8": {
                    "inputs": {"samples": ["31", 0], "vae": ["30", 2]},
                    "class_type": "VAEDecode",
                    "_meta": {"title": "VAE Decode"},
                },
                "9": {
                    "inputs": {"filename_prefix": "yoto_artwork", "images": ["8", 0]},
                    "class_type": "SaveImage",
                    "_meta": {"title": "Save Image"},
                },
                "27": {
                    "inputs": {"width": width, "height": height, "batch_size": 1},
                    "class_type": "EmptySD3LatentImage",
                    "_meta": {"title": "EmptySD3LatentImage"},
                },
                "30": {
                    "inputs": {"ckpt_name": COMFYUI_FLUX_CHECKPOINT},
                    "class_type": "CheckpointLoaderSimple",
                    "_meta": {"title": "Load Checkpoint"},
                },
                "31": {
                    "inputs": {
                        "seed": seed,
                        "steps": self.num_inference_steps,
                        "cfg": 1,
                        "sampler_name": "euler",
                        "scheduler": "simple",
                        "denoise": 1,
                        "model": ["30", 0],
                        "positive": ["35", 0],
                        "negative": ["33", 0],
                        "latent_image": ["27", 0],
                    },
                    "class_type": "KSampler",
                    "_meta": {"title": "KSampler"},
                },
                "33": {
                    "inputs": {"text": "", "clip": ["30", 1]},
                    "class_type": "CLIPTextEncode",
                    "_meta": {"title": "CLIP Text Encode (Negative Prompt)"},
                },
                "35": {
                    "inputs": {"guidance": self.guidance_scale, "conditioning": ["6", 0]},
                    "class_type": "FluxGuidance",
                    "_meta": {"title": "FluxGuidance"},
                },
            }
            return {"workflow": workflow}
        if self.worker_kind == "comfyui_sdxl":
            width = self.image_width if self.image_width is not None else width
            height = self.image_height if self.image_height is not None else height
            workflow = _build_comfyui_sdxl_workflow(
                prompt=prompt,
                negative_prompt=self.negative_prompt,
                seed=seed,
                width=width,
                height=height,
                checkpoint=self.checkpoint,
                lora_name=self.lora_name,
                lora_strength=self.lora_strength,
                lora_model_only=self.lora_model_only,
                sampler_name=self.sampler_name,
                scheduler=self.scheduler,
                num_inference_steps=self.num_inference_steps,
                guidance_scale=self.guidance_scale,
            )
            return {"workflow": workflow}
        return {
            "prompt": prompt,
            "negative_prompt": RUNPOD_NEGATIVE_PROMPT,
            "width": width,
            "height": height,
            "num_inference_steps": self.num_inference_steps,
            "refiner_inference_steps": self.refiner_inference_steps,
            "guidance_scale": self.guidance_scale,
            "num_images": 1,
            "scheduler": "K_EULER",
            "high_noise_frac": 0.8,
            "seed": seed,
        }

    def _wait_for_job(self, remote_job_id: str, started: float, initial_state: str = "") -> dict[str, Any]:
        deadline = started + self.max_wait_seconds
        interval = self.poll_interval_seconds
        last_state = initial_state
        quoted_id = urllib.parse.quote(remote_job_id, safe="")
        while True:
            if self.cancel_check is not None and self.cancel_check():
                self._cancel_remote(quoted_id)
                raise ProviderError(
                    "The generation request was cancelled.",
                    code="AI_CANCELLED",
                    retryable=False,
                    detail={"job_id": remote_job_id},
                )
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                self._cancel_remote(quoted_id)
                raise ProviderError(
                    f"RunPod did not finish within {self.max_wait_seconds:g} seconds; the remote job was cancelled.",
                    code="AI_PROVIDER_TIMEOUT",
                    retryable=False,
                    detail={"job_id": remote_job_id, "timeout_seconds": self.max_wait_seconds},
                )
            status = self._call(
                "GET",
                f"status/{quoted_id}",
                timeout=min(self.timeout, 30.0),
                max_retries=3,
                retry_statuses=(429, 500, 502, 503, 504),
            )
            state = str(status.get("status") or "").upper()
            if state != last_state:
                last_state = state
                if state == "IN_QUEUE":
                    self._emit(
                        "queued",
                        f"RunPod job {remote_job_id} is waiting for a GPU worker",
                        remote_job_id=remote_job_id,
                        runpod_status=state,
                    )
                elif state == "IN_PROGRESS":
                    self._emit(
                        "running",
                        f"RunPod is generating the image (job {remote_job_id})",
                        remote_job_id=remote_job_id,
                        runpod_status=state,
                    )
            if state == "COMPLETED":
                self._emit(
                    "completed",
                    "Generated image received from RunPod",
                    remote_job_id=remote_job_id,
                    runpod_status=state,
                )
                return status
            if state in ("FAILED", "TIMED_OUT", "CANCELLED"):
                self._raise_terminal_error(state, status, remote_job_id)
            sleep_for = min(interval, max(0.05, deadline - time.monotonic()))
            time.sleep(sleep_for)
            interval = min(interval * 1.5, 10.0)

    def _cancel_remote(self, quoted_id: str) -> None:
        try:
            self._call(
                "POST",
                f"cancel/{quoted_id}",
                {},
                timeout=min(self.timeout, 15.0),
                max_retries=0,
            )
        except Exception:  # pragma: no cover - best-effort remote cancellation
            pass

    def _raise_terminal_error(self, state: str, status: dict[str, Any], remote_job_id: str) -> None:
        detail_text = ""
        error = status.get("error")
        if isinstance(error, str) and error.strip():
            detail_text = error.strip()[:400]
        elif isinstance(error, dict):
            detail_text = str(error.get("message") or error.get("error") or error)[:400]
        else:
            output = status.get("output")
            if isinstance(output, dict) and output.get("error"):
                detail_text = str(output.get("error"))[:400]
            elif isinstance(output, str) and output.strip():
                detail_text = output.strip()[:400]
        code = {
            "FAILED": "AI_JOB_FAILED",
            "TIMED_OUT": "AI_PROVIDER_TIMEOUT",
            "CANCELLED": "AI_CANCELLED",
        }[state]
        message = {
            "FAILED": f"RunPod job {remote_job_id} failed on the worker.",
            "TIMED_OUT": f"RunPod job {remote_job_id} timed out on the worker.",
            "CANCELLED": f"RunPod job {remote_job_id} was cancelled.",
        }[state]
        if detail_text:
            message = f"{message} {detail_text}"
        raise ProviderError(
            message,
            code=code,
            retryable=False,
            detail={"job_id": remote_job_id, "status": state, "error": detail_text},
        )

    def _decode_image_ref(self, ref: str) -> tuple[bytes, str]:
        ref = ref.strip()
        if ref.startswith("data:"):
            header, separator, payload = ref.partition(",")
            if not separator or ";base64" not in header.lower():
                raise ProviderError("The RunPod worker returned an unsupported data URL.", code="AI_INVALID_RESPONSE")
            media_type = header[5:].split(";")[0] or "image/png"
            return _decode_base64_image(payload), media_type
        if ref.lower().startswith(("http://", "https://")):
            data, media_type = _get_bytes(ref, {}, self.timeout)
            return data, media_type.split(";")[0] or "image/png"
        return _decode_base64_image(ref), "image/png"

    def _parse_output(
        self, output: Any, status: dict[str, Any], elapsed_ms: int
    ) -> tuple[bytes, str, str, dict[str, Any]]:
        if isinstance(output, dict) and output.get("error"):
            detail_text = str(output.get("error"))[:400]
            raise ProviderError(
                f"RunPod worker reported an error: {detail_text}",
                code="AI_JOB_FAILED",
                retryable=False,
                detail={"response": detail_text},
            )
        metadata: dict[str, Any] = {
            "provider": "runpod_serverless",
            "delay_ms": status.get("delayTime"),
            "execution_ms": status.get("executionTime"),
            "worker_id": status.get("workerId"),
            "elapsed_ms": elapsed_ms,
            "runpod_status": status.get("status"),
        }
        model = self.model
        if isinstance(output, dict) and (
            output.get("schema_version") == RUNPOD_REQUEST_VERSION or "image_base64" in output
        ):
            image_bytes = _decode_base64_image(str(output.get("image_base64") or ""))
            media_type = str(output.get("media_type") or "image/png").split(";")[0] or "image/png"
            model = str(output.get("model") or model)
            if output.get("seed") is not None:
                metadata["seed"] = output.get("seed")
            if isinstance(output.get("metadata"), dict):
                metadata["worker_metadata"] = output["metadata"]
        elif isinstance(output, dict):
            entries = output.get("images")
            image_ref: Any = None
            media_type_hint: str | None = None
            if isinstance(entries, list) and entries:
                first = entries[0]
                if isinstance(first, dict):
                    data_ref = first.get("data") or first.get("image")
                    if isinstance(data_ref, str):
                        image_ref = data_ref
                    if first.get("type") == "base64":
                        media_type_hint = "image/png"
                    elif isinstance(data_ref, str) and data_ref.lower().startswith(("http://", "https://")):
                        media_type_hint = None
                elif isinstance(first, str):
                    image_ref = first
            elif output.get("image_url"):
                image_ref = output.get("image_url")
            elif output.get("image"):
                image_ref = output.get("image")
            if not isinstance(image_ref, str) or not image_ref.strip():
                errors = output.get("errors")
                detail = f" ({str(errors)[:300]})" if errors else ""
                raise ProviderError(f"The RunPod worker returned no image.{detail}", code="AI_INVALID_RESPONSE")
            image_bytes, media_type = self._decode_image_ref(image_ref)
            if media_type_hint:
                media_type = media_type_hint
            if output.get("seed") is not None:
                metadata["seed"] = output.get("seed")
        elif isinstance(output, str) and output.strip():
            image_bytes, media_type = self._decode_image_ref(output)
        else:
            raise ProviderError("The RunPod worker returned no output.", code="AI_INVALID_RESPONSE")
        if not image_bytes:
            raise ProviderError("The RunPod worker returned an empty image.", code="AI_INVALID_RESPONSE")
        return image_bytes, media_type, model, metadata


class LocalComfyUIImageProvider:
    """Local ComfyUI HTTP server adapter (``/prompt``, ``/history``, ``/view``).

    Uses the same ``comfyui_sdxl`` workflow as the RunPod worker kind (exact
    node graph, checkpoint/LoRA/sampler/scheduler/steps/CFG/size/seed), but
    talks to a ComfyUI instance the user runs locally (default
    ``http://127.0.0.1:8188``). No API key, no network upload, no per-call
    cost. The local endpoint configuration is isolated in its own provider
    record and never changes FLUX or RunPod defaults.
    """

    adapter_id = "local_comfyui"

    def __init__(
        self,
        *,
        base_url: str,
        model: str,
        timeout: float = 60.0,
        max_wait_seconds: float = 1200.0,
        poll_interval_seconds: float = 1.0,
        on_progress: Callable[[dict[str, Any]], None] | None = None,
        cancel_check: Callable[[], bool] | None = None,
        mode: str = "concept",
        frames: int = 4,
        max_colors: int = 12,
        seed: int | None = None,
        num_inference_steps: int = 20,
        guidance_scale: float | None = None,
        checkpoint: str = COMFYUI_SDXL_DEFAULT_CHECKPOINT,
        lora_name: str | None = None,
        lora_strength: float = 1.0,
        lora_model_only: bool = False,
        sampler_name: str = "dpmpp_2m",
        scheduler: str = "karras",
        image_width: int | None = None,
        image_height: int | None = None,
        negative_prompt: str | None = None,
    ) -> None:
        base_url = str(base_url or "").strip().rstrip("/")
        if not base_url.lower().startswith(("http://", "https://")):
            raise ProviderError("A local ComfyUI base URL starting with http:// or https:// is required.", code="AI_CONFIG_INVALID")
        if not str(model or "").strip():
            raise ProviderError("A model name is required.", code="AI_CONFIG_INVALID")
        if mode not in ("concept", "pose_sheet", "static", "single_subject"):
            raise ProviderError(f"Unknown animation mode '{mode}'.", code="AI_CONFIG_INVALID")
        if not isinstance(frames, int) or isinstance(frames, bool) or not 2 <= frames <= 8:
            raise ProviderError("frames must be an integer between 2 and 8.", code="AI_CONFIG_INVALID")
        if not 1 <= max_colors <= 255:
            raise ProviderError("max_colors must be between 1 and 255.", code="AI_CONFIG_INVALID")
        if not 1.0 <= timeout <= 600.0:
            raise ProviderError("timeout_seconds must be between 1 and 600.", code="AI_CONFIG_INVALID")
        if not 1.0 <= max_wait_seconds <= 7200.0:
            raise ProviderError("max_wait_seconds must be between 1 and 7200.", code="AI_CONFIG_INVALID")
        if not 0.05 <= poll_interval_seconds <= 60.0:
            raise ProviderError("poll_interval_seconds must be between 0.05 and 60.", code="AI_CONFIG_INVALID")
        if not isinstance(num_inference_steps, int) or isinstance(num_inference_steps, bool) or not 1 <= num_inference_steps <= 80:
            raise ProviderError("num_inference_steps must be an integer between 1 and 80.", code="AI_CONFIG_INVALID")
        if guidance_scale is None:
            guidance_scale = 7.5
        if not 1.0 <= float(guidance_scale) <= 20.0:
            raise ProviderError("guidance_scale must be between 1 and 20.", code="AI_CONFIG_INVALID")
        if seed is not None and (not isinstance(seed, int) or isinstance(seed, bool) or seed < 0):
            raise ProviderError("seed must be a non-negative integer.", code="AI_CONFIG_INVALID")
        checkpoint = str(checkpoint or COMFYUI_SDXL_DEFAULT_CHECKPOINT).strip()
        if not _COMFYUI_MODEL_FILENAME.match(checkpoint) or ".." in checkpoint:
            raise ProviderError("checkpoint must be a plain model filename (letters, digits, '.', '_', '-').", code="AI_CONFIG_INVALID")
        lora_name = str(lora_name).strip() if lora_name not in (None, "") else None
        if lora_name is not None and (not _COMFYUI_MODEL_FILENAME.match(lora_name) or ".." in lora_name):
            raise ProviderError("lora_name must be a plain model filename (letters, digits, '.', '_', '-').", code="AI_CONFIG_INVALID")
        try:
            lora_strength = float(lora_strength)
        except (TypeError, ValueError) as exc:
            raise ProviderError("lora_strength must be a number between 0 and 2.", code="AI_CONFIG_INVALID") from exc
        if not 0.0 <= lora_strength <= 2.0:
            raise ProviderError("lora_strength must be between 0 and 2.", code="AI_CONFIG_INVALID")
        if not isinstance(lora_model_only, bool):
            raise ProviderError("lora_model_only must be true or false.", code="AI_CONFIG_INVALID")
        sampler_name = str(sampler_name or "dpmpp_2m").strip()
        if sampler_name not in COMFYUI_SDXL_SAMPLERS:
            raise ProviderError(
                f"Unknown sampler_name '{sampler_name}'. Use one of: {', '.join(COMFYUI_SDXL_SAMPLERS)}.",
                code="AI_CONFIG_INVALID",
            )
        scheduler = str(scheduler or "karras").strip()
        if scheduler not in COMFYUI_SDXL_SCHEDULERS:
            raise ProviderError(
                f"Unknown scheduler '{scheduler}'. Use one of: {', '.join(COMFYUI_SDXL_SCHEDULERS)}.",
                code="AI_CONFIG_INVALID",
            )
        for name, value in (("image_width", image_width), ("image_height", image_height)):
            if value is None:
                continue
            if isinstance(value, bool) or not isinstance(value, int) or not 256 <= value <= 1536 or value % 64:
                raise ProviderError(f"{name} must be an integer between 256 and 1536 in multiples of 64.", code="AI_CONFIG_INVALID")
        if negative_prompt is None:
            negative_prompt = RUNPOD_NEGATIVE_PROMPT
        if not isinstance(negative_prompt, str):
            raise ProviderError("negative_prompt must be a string.", code="AI_CONFIG_INVALID")
        negative_prompt = negative_prompt.strip()
        if len(negative_prompt) > 1000:
            raise ProviderError("negative_prompt is too long (max 1000 characters).", code="AI_CONFIG_INVALID")
        self.base_url = base_url
        self.model = str(model).strip()
        self.timeout = float(timeout)
        self.max_wait_seconds = float(max_wait_seconds)
        self.poll_interval_seconds = float(poll_interval_seconds)
        self.on_progress = on_progress
        self.cancel_check = cancel_check
        self.mode = mode
        self.frames = frames
        self.max_colors = max_colors
        self.seed = seed
        self.num_inference_steps = num_inference_steps
        self.guidance_scale = float(guidance_scale)
        self.checkpoint = checkpoint
        self.lora_name = lora_name
        self.lora_strength = lora_strength
        self.lora_model_only = lora_model_only
        self.sampler_name = sampler_name
        self.scheduler = scheduler
        self.image_width = image_width
        self.image_height = image_height
        self.negative_prompt = negative_prompt

    # -- HTTP -------------------------------------------------------------

    def _url(self, path: str = "") -> str:
        suffix = f"/{path.lstrip('/')}" if path else ""
        return f"{self.base_url}{suffix}"

    def _call(
        self,
        method: str,
        path: str,
        payload: dict[str, Any] | None = None,
        *,
        timeout: float | None = None,
        max_retries: int = 0,
        retry_statuses: tuple[int, ...] = (),
    ) -> dict[str, Any]:
        return _request_json(
            method,
            self._url(path),
            payload,
            {},
            timeout if timeout is not None else self.timeout,
            max_retries=max_retries,
            retry_statuses=retry_statuses,
        )

    def _emit(self, stage: str, message: str, **extra: Any) -> None:
        if self.on_progress is None:
            return
        try:
            self.on_progress({"stage": stage, "message": message, **extra})
        except Exception:  # pragma: no cover - progress reporting must not break generation
            pass

    # -- public operations ------------------------------------------------

    def test_connection(self) -> dict[str, Any]:
        """Read ComfyUI server stats; submits no prompt."""
        stats = self._call("GET", "system_stats", timeout=min(self.timeout, 30.0))
        return {"comfyui": stats}

    def generate(self, *, prompt: str, size: str = "1024x1024") -> ImageResult:
        started = time.monotonic()
        width, height = _parse_image_size(size)
        prompt_text = (prompt or "").strip()
        if not prompt_text or len(prompt_text) > 4000:
            raise ProviderError("The image prompt must be between 1 and 4000 characters.", code="AI_CONFIG_INVALID")
        width = self.image_width if self.image_width is not None else width
        height = self.image_height if self.image_height is not None else height
        request_seed = self.seed if self.seed is not None else secrets.randbelow(2**31 - 1)
        workflow = _build_comfyui_sdxl_workflow(
            prompt=prompt_text,
            negative_prompt=self.negative_prompt,
            seed=request_seed,
            width=width,
            height=height,
            checkpoint=self.checkpoint,
            lora_name=self.lora_name,
            lora_strength=self.lora_strength,
            lora_model_only=self.lora_model_only,
            sampler_name=self.sampler_name,
            scheduler=self.scheduler,
            num_inference_steps=self.num_inference_steps,
            guidance_scale=self.guidance_scale,
        )
        self._emit("submitting", f"Submitting image request to local ComfyUI at {self.base_url}")
        submitted = self._call(
            "POST",
            "prompt",
            {"prompt": workflow, "client_id": secrets.token_hex(16)},
            timeout=min(self.timeout, 60.0),
        )
        prompt_id = str(submitted.get("prompt_id") or "").strip()
        if not prompt_id:
            detail = submitted.get("node_errors") or submitted.get("error") or ""
            raise ProviderError(
                f"Local ComfyUI did not accept the workflow. {str(detail)[:400]}".strip(),
                code="AI_REQUEST_REJECTED",
            )
        self._emit("queued", f"ComfyUI prompt {prompt_id} queued", remote_job_id=prompt_id, runpod_status="QUEUED")
        execution_started = time.monotonic()
        history = self._wait_for_history(prompt_id, started)
        generation_ms = int((time.monotonic() - execution_started) * 1000)
        images = self._history_images(history)
        if not images:
            raise ProviderError("Local ComfyUI finished without returning an image.", code="AI_INVALID_RESPONSE")
        image_info = images[0]
        filename = str(image_info.get("filename") or "")
        if not filename:
            raise ProviderError("Local ComfyUI returned an image entry without a filename.", code="AI_INVALID_RESPONSE")
        query = urllib.parse.urlencode(
            {
                "filename": filename,
                "subfolder": str(image_info.get("subfolder") or ""),
                "type": str(image_info.get("type") or "output"),
            }
        )
        image_bytes, media_type = _get_bytes(self._url(f"view?{query}"), {}, self.timeout)
        if not image_bytes:
            raise ProviderError("Local ComfyUI returned an empty image.", code="AI_INVALID_RESPONSE")
        elapsed_ms = int((time.monotonic() - started) * 1000)
        system_stats: dict[str, Any] = {}
        try:
            system_stats = self._call("GET", "system_stats", timeout=min(self.timeout, 10.0))
        except ProviderError:  # pragma: no cover - optional diagnostics
            system_stats = {}
        devices = system_stats.get("devices") if isinstance(system_stats, dict) else None
        device = devices[0] if isinstance(devices, list) and devices else {}
        metadata: dict[str, Any] = {
            "provider": "local_comfyui",
            "endpoint": self.base_url,
            "comfy_prompt_id": prompt_id,
            "elapsed_ms": elapsed_ms,
            "generation_ms": generation_ms,
            "seed": request_seed,
            "worker_kind": "comfyui_sdxl",
            "mode": self.mode,
            "frames": self.frames,
            "checkpoint": self.checkpoint,
            "lora_name": self.lora_name,
            "lora_strength": self.lora_strength if self.lora_name else None,
            "lora_model_only": self.lora_model_only if self.lora_name else None,
            "sampler_name": self.sampler_name,
            "scheduler": self.scheduler,
            "num_inference_steps": self.num_inference_steps,
            "guidance_scale": self.guidance_scale,
            "image_width": width,
            "image_height": height,
            "negative_prompt": self.negative_prompt,
            "workflow": workflow,
            "comfyui_version": (system_stats.get("system") or {}).get("comfyui_version") if isinstance(system_stats, dict) else None,
            "device_name": device.get("name") if isinstance(device, dict) else None,
            "vram_total_bytes": device.get("vram_total") if isinstance(device, dict) else None,
            "torch_vram_total_bytes": device.get("torch_vram_total") if isinstance(device, dict) else None,
            "torch_vram_free_bytes": device.get("torch_vram_free") if isinstance(device, dict) else None,
        }
        self._emit("completed", "Generated image received from local ComfyUI", remote_job_id=prompt_id, runpod_status="COMPLETED")
        return ImageResult(
            image_bytes=image_bytes,
            media_type=media_type.split(";")[0] or "image/png",
            model=self.model,
            images=1,
            revised_prompt=None,
            metadata=metadata,
            cost_estimate_usd=0.0,
        )

    def _wait_for_history(self, prompt_id: str, started: float) -> dict[str, Any]:
        deadline = started + self.max_wait_seconds
        interval = self.poll_interval_seconds
        quoted = urllib.parse.quote(prompt_id, safe="")
        while True:
            if self.cancel_check is not None and self.cancel_check():
                self._interrupt_best_effort()
                raise ProviderError(
                    "The generation request was cancelled.",
                    code="AI_CANCELLED",
                    retryable=False,
                    detail={"job_id": prompt_id},
                )
            if time.monotonic() >= deadline:
                raise ProviderError(
                    f"Local ComfyUI did not finish within {self.max_wait_seconds:g} seconds.",
                    code="AI_PROVIDER_TIMEOUT",
                    retryable=False,
                    detail={"job_id": prompt_id, "timeout_seconds": self.max_wait_seconds},
                )
            history = self._call("GET", f"history/{quoted}", timeout=min(self.timeout, 30.0))
            entry = history.get(prompt_id) if isinstance(history, dict) else None
            if isinstance(entry, dict):
                status = entry.get("status") if isinstance(entry.get("status"), dict) else {}
                if status.get("status_str") == "error":
                    detail = ""
                    messages = status.get("messages")
                    if isinstance(messages, list) and messages:
                        detail = str(messages[-1])[:400]
                    raise ProviderError(
                        f"Local ComfyUI reported an error while executing the workflow. {detail}".strip(),
                        code="AI_JOB_FAILED",
                        retryable=False,
                        detail={"job_id": prompt_id, "status": status},
                    )
                if self._history_images(entry):
                    self._emit("running", f"Local ComfyUI completed prompt {prompt_id}", remote_job_id=prompt_id, runpod_status="COMPLETED")
                    return entry
                if status.get("completed") is True and not self._history_images(entry):
                    raise ProviderError("Local ComfyUI completed the workflow without output images.", code="AI_INVALID_RESPONSE", detail={"job_id": prompt_id})
            sleep_for = min(interval, max(0.05, deadline - time.monotonic()))
            time.sleep(sleep_for)
            interval = min(interval * 1.25, 5.0)

    @staticmethod
    def _history_images(entry: dict[str, Any]) -> list[dict[str, Any]]:
        outputs = entry.get("outputs") if isinstance(entry.get("outputs"), dict) else {}
        images: list[dict[str, Any]] = []
        for node_output in outputs.values():
            if isinstance(node_output, dict) and isinstance(node_output.get("images"), list):
                for image in node_output["images"]:
                    if isinstance(image, dict):
                        images.append(image)
        return images

    def _interrupt_best_effort(self) -> None:
        try:
            self._call("POST", "interrupt", {}, timeout=min(self.timeout, 10.0))
        except Exception:  # pragma: no cover - best-effort cancellation
            pass


# ---------------------------------------------------------------------------
# Factories


def make_text_provider(adapter_id: str, config: Mapping[str, Any], *, api_key: str | None = None):
    base_url = str(config.get("base_url") or "").strip()
    model = str(config.get("model") or "").strip()
    timeout = float(config.get("timeout_seconds") or 60.0)
    if adapter_id == "openai_compatible":
        return OpenAICompatibleTextProvider(base_url=base_url, model=model, api_key=api_key, timeout=timeout)
    if adapter_id == "ollama":
        return OllamaTextProvider(base_url=base_url or "http://127.0.0.1:11434", model=model, timeout=timeout)
    raise ProviderError(f"Unknown text provider adapter: {adapter_id}", code="AI_CONFIG_INVALID")


def make_image_provider(
    adapter_id: str,
    config: Mapping[str, Any],
    *,
    api_key: str | None = None,
    on_progress: Callable[[dict[str, Any]], None] | None = None,
    cancel_check: Callable[[], bool] | None = None,
    options: Mapping[str, Any] | None = None,
):
    base_url = str(config.get("base_url") or "").strip()
    model = str(config.get("model") or "").strip()
    if adapter_id == "openai_compatible":
        timeout = float(config.get("timeout_seconds") or 120.0)
        return OpenAICompatibleImageProvider(base_url=base_url, model=model, api_key=api_key, timeout=timeout)
    if adapter_id == "local_comfyui":
        opts = dict(options or {})
        try:
            seed_value = config.get("seed")
            return LocalComfyUIImageProvider(
                base_url=base_url,
                model=model,
                timeout=float(config.get("timeout_seconds") or 60.0),
                max_wait_seconds=float(config.get("max_wait_seconds") or 1200.0),
                poll_interval_seconds=float(config.get("poll_interval_seconds") or 1.0),
                on_progress=on_progress,
                cancel_check=cancel_check,
                mode=str(opts.get("mode") or "concept"),
                frames=int(opts.get("frames") or 4),
                max_colors=int(opts.get("max_colors") or 12),
                seed=int(seed_value) if seed_value not in (None, "") else None,
                num_inference_steps=int(config.get("num_inference_steps") or 20),
                guidance_scale=float(config["guidance_scale"]) if config.get("guidance_scale") not in (None, "") else None,
                checkpoint=str(config.get("checkpoint") or COMFYUI_SDXL_DEFAULT_CHECKPOINT).strip(),
                lora_name=str(config.get("lora_name")).strip() if config.get("lora_name") not in (None, "") else None,
                lora_strength=float(config.get("lora_strength")) if config.get("lora_strength") not in (None, "") else 1.0,
                lora_model_only=config.get("lora_model_only", False),
                sampler_name=str(config.get("sampler_name") or "dpmpp_2m").strip(),
                scheduler=str(config.get("scheduler") or "karras").strip(),
                image_width=int(config["image_width"]) if config.get("image_width") not in (None, "") else None,
                image_height=int(config["image_height"]) if config.get("image_height") not in (None, "") else None,
                negative_prompt=config["negative_prompt"] if config.get("negative_prompt") not in (None, "") else None,
            )
        except ProviderError:
            raise
        except (TypeError, ValueError) as exc:
            raise ProviderError(f"Invalid local ComfyUI provider configuration: {exc}", code="AI_CONFIG_INVALID") from exc
    if adapter_id == "runpod_serverless":
        opts = dict(options or {})
        try:
            seed_value = config.get("seed")
            price_value = config.get("gpu_price_per_hour")
            return RunPodServerlessImageProvider(
                endpoint_id=str(config.get("endpoint_id") or "").strip(),
                model=model,
                api_key=api_key,
                base_url=base_url or RUNPOD_DEFAULT_BASE_URL,
                worker_kind=str(config.get("worker_kind") or "comfyui_flux").strip() or "comfyui_flux",
                timeout=float(config.get("timeout_seconds") or 60.0),
                max_wait_seconds=float(config.get("max_wait_seconds") or 600.0),
                poll_interval_seconds=float(config.get("poll_interval_seconds") or 1.5),
                on_progress=on_progress,
                cancel_check=cancel_check,
                mode=str(opts.get("mode") or "concept"),
                frames=int(opts.get("frames") or 4),
                max_colors=int(opts.get("max_colors") or 12),
                seed=int(seed_value) if seed_value not in (None, "") else None,
                num_inference_steps=int(config.get("num_inference_steps") or 20),
                refiner_inference_steps=int(config.get("refiner_inference_steps") or 20),
                guidance_scale=float(config["guidance_scale"]) if config.get("guidance_scale") not in (None, "") else None,
                gpu_price_per_hour=float(price_value) if price_value not in (None, "") else None,
                idle_timeout_seconds=float(config.get("idle_timeout_seconds") or 10.0),
                checkpoint=str(config.get("checkpoint") or COMFYUI_SDXL_DEFAULT_CHECKPOINT).strip(),
                lora_name=str(config.get("lora_name")).strip() if config.get("lora_name") not in (None, "") else None,
                lora_strength=float(config.get("lora_strength")) if config.get("lora_strength") not in (None, "") else 1.0,
                lora_model_only=config.get("lora_model_only", False),
                sampler_name=str(config.get("sampler_name") or "dpmpp_2m").strip(),
                scheduler=str(config.get("scheduler") or "karras").strip(),
                image_width=int(config["image_width"]) if config.get("image_width") not in (None, "") else None,
                image_height=int(config["image_height"]) if config.get("image_height") not in (None, "") else None,
                negative_prompt=config["negative_prompt"] if config.get("negative_prompt") not in (None, "") else None,
            )
        except ProviderError:
            raise
        except (TypeError, ValueError) as exc:
            raise ProviderError(f"Invalid RunPod provider configuration: {exc}", code="AI_CONFIG_INVALID") from exc
    raise ProviderError(f"Unknown image provider adapter: {adapter_id}", code="AI_CONFIG_INVALID")


def provider_cost_estimate(
    adapter_id: str, *, input_tokens: int | None, output_tokens: int | None, images: int | None
) -> float | None:
    """Very rough cost estimate in USD; ``None`` for local providers (free).

    Hosted prices change often; callers should present this as an estimate and
    prefer provider-reported costs when available.
    """
    if adapter_id in ("ollama", "local_comfyui"):
        return 0.0
    if adapter_id == "runpod_serverless":
        # Serverless GPU billing depends on worker/cold-start time and the
        # instance price; the adapter returns an estimate when the provider
        # config includes gpu_price_per_hour.
        return None
    if images:
        return round(0.04 * images, 6)
    if input_tokens is None and output_tokens is None:
        return None
    return round(((input_tokens or 0) * 0.15 + (output_tokens or 0) * 0.60) / 1_000_000, 6)


def utc_now_iso() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
