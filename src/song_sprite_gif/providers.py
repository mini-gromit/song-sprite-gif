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
import socket
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from typing import Any, Mapping

TEXT_ADAPTERS = ("openai_compatible", "ollama")
IMAGE_ADAPTERS = ("openai_compatible",)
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


def make_image_provider(adapter_id: str, config: Mapping[str, Any], *, api_key: str | None = None):
    base_url = str(config.get("base_url") or "").strip()
    model = str(config.get("model") or "").strip()
    timeout = float(config.get("timeout_seconds") or 120.0)
    if adapter_id == "openai_compatible":
        return OpenAICompatibleImageProvider(base_url=base_url, model=model, api_key=api_key, timeout=timeout)
    raise ProviderError(f"Unknown image provider adapter: {adapter_id}", code="AI_CONFIG_INVALID")


def provider_cost_estimate(
    adapter_id: str, *, input_tokens: int | None, output_tokens: int | None, images: int | None
) -> float | None:
    """Very rough cost estimate in USD; ``None`` for local providers (free).

    Hosted prices change often; callers should present this as an estimate and
    prefer provider-reported costs when available.
    """
    if adapter_id == "ollama":
        return 0.0
    if images:
        return round(0.04 * images, 6)
    if input_tokens is None and output_tokens is None:
        return None
    return round(((input_tokens or 0) * 0.15 + (output_tokens or 0) * 0.60) / 1_000_000, 6)


def utc_now_iso() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
