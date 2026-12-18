"""Provider-independent model routing boundary.

Core domain services depend on this interface only. Approved server-side model
profiles are reached through the optional Model Router adapter; the deterministic
Core remains operational when no inference runtime is configured.
"""
from __future__ import annotations

import asyncio
import http.client
import json
import re
import socket
import threading
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from enum import Enum
from typing import Literal, Protocol, runtime_checkable
from urllib.parse import urlsplit


MessageRole = Literal["system", "user", "assistant"]
MAX_MESSAGE_BYTES = 64 * 1024
MAX_RESPONSE_BYTES = 1024 * 1024


class ModelErrorCode(str, Enum):
    UNAVAILABLE = "model_unavailable"
    TIMEOUT = "model_timeout"
    POLICY_DENIED = "model_policy_denied"
    INVALID_RESPONSE = "model_invalid_response"
    REQUEST_TOO_LARGE = "model_request_too_large"
    ADAPTER_FAILURE = "model_adapter_failure"
    CANCELLED = "model_cancelled"


class ModelRouterError(RuntimeError):
    """Normalized failure contract shared by every model adapter."""

    def __init__(
        self,
        code: ModelErrorCode,
        message: str,
        *,
        retryable: bool = False,
    ) -> None:
        if not isinstance(code, ModelErrorCode):
            raise ValueError("model error code must be a ModelErrorCode")
        if not isinstance(message, str) or not message.strip() or len(message) > 1024:
            raise ValueError("model error message must be non-empty and at most 1024 characters")
        if not isinstance(retryable, bool):
            raise ValueError("retryable must be a boolean")
        self.code = code.value
        self.retryable = retryable
        super().__init__(message)


class ModelUnavailable(ModelRouterError):
    """No approved model adapter can serve the request."""

    def __init__(self, message: str = "No approved model adapter is enabled.") -> None:
        super().__init__(ModelErrorCode.UNAVAILABLE, message)


class ModelTimeout(ModelRouterError):
    """The selected adapter exceeded its request deadline."""

    def __init__(self, message: str = "Model request timed out.") -> None:
        super().__init__(ModelErrorCode.TIMEOUT, message, retryable=True)


class ModelPolicyDenied(ModelRouterError):
    """Core or router policy denied the requested model operation."""

    def __init__(self, message: str = "Model request was denied by policy.") -> None:
        super().__init__(ModelErrorCode.POLICY_DENIED, message)


class ModelInvalidResponse(ModelRouterError):
    """An adapter returned a response that violates the normalized contract."""

    def __init__(self, message: str = "Model adapter returned an invalid response.") -> None:
        super().__init__(ModelErrorCode.INVALID_RESPONSE, message)


class ModelRequestTooLarge(ModelRouterError):
    """The serialized local model request exceeds the configured byte limit."""

    def __init__(self, message: str = "Model request exceeded the size limit.") -> None:
        super().__init__(ModelErrorCode.REQUEST_TOO_LARGE, message)


class ModelAdapterFailure(ModelRouterError):
    """An adapter failed for a provider-specific reason."""

    def __init__(
        self,
        message: str = "Model adapter failed.",
        *,
        retryable: bool = False,
    ) -> None:
        super().__init__(ModelErrorCode.ADAPTER_FAILURE, message, retryable=retryable)


class ModelRequestCancelled(ModelRouterError):
    """The request was cancelled by the caller or its deadline owner."""

    def __init__(self, message: str = "Model request was cancelled.") -> None:
        super().__init__(ModelErrorCode.CANCELLED, message)


@dataclass(frozen=True, slots=True)
class ModelMessage:
    role: MessageRole
    content: str

    def __post_init__(self) -> None:
        if not isinstance(self.role, str) or self.role not in ("system", "user", "assistant"):
            raise ValueError("model message role is not supported")
        if not isinstance(self.content, str) or not self.content.strip():
            raise ValueError("model message content must not be empty")
        # Character-count rejection avoids allocating a second large byte string
        # for obviously oversized untrusted input. UTF-8 byte size is then exact.
        if len(self.content) > MAX_MESSAGE_BYTES:
            raise ValueError("model message content exceeds 64 KiB")
        try:
            encoded_size = len(self.content.encode("utf-8"))
        except UnicodeEncodeError as error:
            raise ValueError("model message content must be valid UTF-8 text") from error
        if encoded_size > MAX_MESSAGE_BYTES:
            raise ValueError("model message content exceeds 64 KiB")


@dataclass(frozen=True, slots=True)
class ModelRequest:
    purpose: str
    messages: tuple[ModelMessage, ...]
    profile: str | None = None
    max_output_tokens: int = 1024
    correlation_id: str | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.purpose, str) or not self.purpose.strip() or len(self.purpose) > 64:
            raise ValueError("model purpose must be a non-empty string of at most 64 characters")
        if not isinstance(self.messages, tuple) or not self.messages:
            raise ValueError("model request must contain at least one message")
        if len(self.messages) > 128 or any(not isinstance(item, ModelMessage) for item in self.messages):
            raise ValueError("model request contains an invalid message list")
        if (
            isinstance(self.max_output_tokens, bool)
            or not isinstance(self.max_output_tokens, int)
            or not 1 <= self.max_output_tokens <= 8192
        ):
            raise ValueError("max_output_tokens must be an integer between 1 and 8192")
        if self.profile is not None and (
            not isinstance(self.profile, str) or not self.profile.strip() or len(self.profile) > 64
        ):
            raise ValueError("model profile must be a non-empty string of at most 64 characters")
        if self.correlation_id is not None and (
            not isinstance(self.correlation_id, str) or not self.correlation_id.strip()
            or len(self.correlation_id) > 128
        ):
            raise ValueError("correlation_id must be a non-empty string of at most 128 characters")


@dataclass(frozen=True, slots=True)
class ModelHealth:
    state: Literal["disabled", "unavailable", "not_ready", "ready", "error"]
    message: str

    def __post_init__(self) -> None:
        if self.state not in ("disabled", "unavailable", "not_ready", "ready", "error"):
            raise ValueError("model health state is invalid")
        if not isinstance(self.message, str) or not self.message or len(self.message) > 256:
            raise ValueError("model health message must be bounded and non-empty")


@dataclass(frozen=True, slots=True)
class ModelResult:
    content: str
    profile: str
    model_id: str
    input_tokens: int | None = None
    output_tokens: int | None = None
    latency_ms: int | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.content, str) or not self.content.strip():
            raise ValueError("model result content must not be empty")
        if len(self.content) > MAX_RESPONSE_BYTES:
            raise ValueError("model result content exceeds 1 MiB")
        try:
            encoded_size = len(self.content.encode("utf-8"))
        except UnicodeEncodeError as error:
            raise ValueError("model result content must be valid UTF-8 text") from error
        if encoded_size > MAX_RESPONSE_BYTES:
            raise ValueError("model result content exceeds 1 MiB")
        if not isinstance(self.profile, str) or not self.profile.strip() or len(self.profile) > 64:
            raise ValueError("model result profile must be a non-empty string of at most 64 characters")
        if not isinstance(self.model_id, str) or not self.model_id.strip() or len(self.model_id) > 128:
            raise ValueError("model result model_id must be a non-empty string of at most 128 characters")
        for field_name in ("input_tokens", "output_tokens", "latency_ms"):
            value = getattr(self, field_name)
            if value is not None and (
                isinstance(value, bool) or not isinstance(value, int) or value < 0
            ):
                raise ValueError(f"{field_name} must be a non-negative integer or None")


@runtime_checkable
class ModelRouter(Protocol):
    """Application-facing model boundary; implementations own provider selection.

    Adapters must map provider exceptions to ModelRouterError subclasses.
    They must not return provider-native exceptions or expose credentials.
    """

    async def generate(self, request: ModelRequest) -> ModelResult:
        """Generate a response or raise a normalized router error."""

    def health_check(self) -> ModelHealth:
        """Return a bounded runtime state without generating or exposing model data."""


class DisabledModelRouter:
    """Safe Stage 1 default when no approved local model adapter is configured."""

    def health_check(self) -> ModelHealth:
        return ModelHealth("disabled", "Local model adapter is disabled.")

    async def generate(self, request: ModelRequest) -> ModelResult:
        del request
        raise ModelUnavailable(
            "No model adapter is enabled. Core Lite remains fully operational without an LLM."
        )



MAX_MODEL_REQUEST_BYTES = 1024 * 1024
MAX_MODEL_HEALTH_BYTES = 4096
_MODEL_ID_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:/-]{0,127}$")


def validate_llama_cpp_url(value: str) -> str:
    """Return a canonical /v1 URL, accepting only literal IPv4 loopback."""
    if not isinstance(value, str) or not value or len(value) > 256:
        raise ValueError("llama.cpp URL must be a non-empty bounded string")
    if any(ord(character) < 0x20 or ord(character) == 0x7F for character in value):
        raise ValueError("llama.cpp URL contains invalid characters")
    try:
        parsed = urlsplit(value)
        port = parsed.port
    except ValueError as error:
        raise ValueError("llama.cpp URL is invalid") from error
    if (
        parsed.scheme != "http"
        or parsed.hostname != "127.0.0.1"
        or port is None
        or not 1 <= port <= 65535
        or parsed.username is not None
        or parsed.password is not None
        or parsed.query
        or parsed.fragment
        or parsed.path not in ("", "/", "/v1")
        or parsed.netloc != f"127.0.0.1:{port}"
    ):
        raise ValueError("llama.cpp URL must be an explicit HTTP 127.0.0.1 endpoint")
    return f"http://127.0.0.1:{port}/v1"


class _RejectRedirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, file_pointer, code, message, headers, new_url):
        del request, file_pointer, code, message, headers, new_url
        return None


class LlamaCppRouter:
    """Opt-in, loopback-only adapter for an owner-installed llama-server."""

    def __init__(
        self,
        base_url: str,
        *,
        model_id: str = "local-model",
        timeout_seconds: int = 120,
    ) -> None:
        self.base_url = validate_llama_cpp_url(base_url)
        if not isinstance(model_id, str) or not _MODEL_ID_PATTERN.fullmatch(model_id):
            raise ValueError("llama.cpp model identifier is invalid")
        if (
            isinstance(timeout_seconds, bool)
            or not isinstance(timeout_seconds, int)
            or not 1 <= timeout_seconds <= 600
        ):
            raise ValueError("llama.cpp timeout must be between 1 and 600 seconds")
        self.model_id = model_id
        self.timeout_seconds = timeout_seconds
        self.health_url = "http://127.0.0.1:{}/health".format(
            urlsplit(self.base_url).port
        )
        self._opener = urllib.request.build_opener(
            urllib.request.ProxyHandler({}),
            _RejectRedirects(),
        )
        self._request_slot = threading.BoundedSemaphore(1)

    def health_check(self) -> ModelHealth:
        """Probe only the configured loopback health endpoint; never send a prompt."""
        try:
            status, _ = self._open(
                self.health_url,
                method="GET",
                body=None,
                max_bytes=MAX_MODEL_HEALTH_BYTES,
                timeout_seconds=min(self.timeout_seconds, 5),
            )
        except ModelTimeout:
            return ModelHealth("not_ready", "Local model runtime health check timed out.")
        except ModelUnavailable:
            return ModelHealth("unavailable", "Local model runtime is not reachable.")
        except ModelRouterError:
            return ModelHealth("error", "Local model runtime health check was rejected.")
        if status == 200:
            return ModelHealth("ready", "Local model runtime is ready.")
        if status == 404:
            return ModelHealth("unavailable", "Local model health endpoint is unavailable.")
        if status in (301, 302, 303, 307, 308, 401, 403):
            return ModelHealth("error", "Local model health endpoint was redirected or denied.")
        return ModelHealth("not_ready", "Local model runtime is not ready.")

    async def generate(self, request: ModelRequest) -> ModelResult:
        if not isinstance(request, ModelRequest):
            raise ValueError("llama.cpp router requires a validated ModelRequest")
        return await asyncio.to_thread(self._generate_with_slot, request)

    def _generate_with_slot(self, request: ModelRequest) -> ModelResult:
        if not self._request_slot.acquire(blocking=False):
            raise ModelAdapterFailure(
                "Local llama.cpp runtime is busy.",
                retryable=True,
            )
        try:
            return self._generate_sync(request)
        finally:
            self._request_slot.release()

    def _open(
        self,
        url: str,
        *,
        method: str,
        body: bytes | None,
        max_bytes: int,
        timeout_seconds: int | None = None,
    ) -> tuple[int, bytes]:
        headers = {"Accept": "application/json"}
        if body is not None:
            headers["Content-Type"] = "application/json"
        request = urllib.request.Request(
            url,
            data=body,
            headers=headers,
            method=method,
        )
        try:
            with self._opener.open(
                request,
                timeout=self.timeout_seconds if timeout_seconds is None else timeout_seconds,
            ) as response:
                status = int(response.status)
                payload = response.read(max_bytes + 1)
        except urllib.error.HTTPError as error:
            try:
                status = int(error.code)
                payload = error.read(max_bytes + 1)
            finally:
                error.close()
        except urllib.error.URLError as error:
            if isinstance(error.reason, (TimeoutError, socket.timeout)):
                raise ModelTimeout("Local llama.cpp runtime timed out.") from None
            raise ModelUnavailable("Local llama.cpp runtime is unavailable.") from None
        except (TimeoutError, socket.timeout):
            raise ModelTimeout("Local llama.cpp runtime timed out.") from None
        except http.client.HTTPException:
            raise ModelUnavailable("Local llama.cpp runtime returned an invalid HTTP response.") from None
        except OSError:
            raise ModelUnavailable("Local llama.cpp runtime is unavailable.") from None
        if len(payload) > max_bytes:
            raise ModelInvalidResponse("Local llama.cpp response exceeded the size limit.")
        return status, payload

    @staticmethod
    def _raise_http_error(status: int) -> None:
        if status in (301, 302, 303, 307, 308, 401, 403):
            raise ModelPolicyDenied("Local llama.cpp request was redirected or denied.")
        if status == 404:
            raise ModelUnavailable("Local llama.cpp endpoint is not available.")
        if status == 408:
            raise ModelTimeout("Local llama.cpp runtime timed out.")
        if status == 429 or status >= 500:
            raise ModelAdapterFailure(
                "Local llama.cpp runtime returned a temporary HTTP failure.",
                retryable=True,
            )
        raise ModelAdapterFailure("Local llama.cpp runtime rejected the request.")

    @staticmethod
    def _usage_count(usage: object, key: str) -> int | None:
        if not isinstance(usage, dict) or key not in usage:
            return None
        value = usage[key]
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            raise ModelInvalidResponse("Local llama.cpp usage metadata is invalid.")
        return value

    def _generate_sync(self, request: ModelRequest) -> ModelResult:
        started = time.perf_counter()
        health_status, _ = self._open(
            self.health_url,
            method="GET",
            body=None,
            max_bytes=MAX_MODEL_HEALTH_BYTES,
        )
        if health_status != 200:
            raise ModelUnavailable("Local llama.cpp runtime is not ready.")

        request_payload = {
            "model": self.model_id,
            "messages": [
                {"role": message.role, "content": message.content}
                for message in request.messages
            ],
            "max_tokens": request.max_output_tokens,
            "stream": False,
        }
        try:
            encoded_request = json.dumps(
                request_payload,
                ensure_ascii=False,
                separators=(",", ":"),
            ).encode("utf-8")
        except (TypeError, UnicodeEncodeError):
            raise ModelInvalidResponse("Model request could not be encoded safely.") from None
        if len(encoded_request) > MAX_MODEL_REQUEST_BYTES:
            raise ModelRequestTooLarge()

        status, response_body = self._open(
            self.base_url + "/chat/completions",
            method="POST",
            body=encoded_request,
            max_bytes=MAX_RESPONSE_BYTES,
        )
        if status != 200:
            self._raise_http_error(status)
        try:
            payload = json.loads(response_body)
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise ModelInvalidResponse("Local llama.cpp returned invalid JSON.") from None
        if not isinstance(payload, dict):
            raise ModelInvalidResponse("Local llama.cpp response must be an object.")
        choices = payload.get("choices")
        if not isinstance(choices, list) or not choices or not isinstance(choices[0], dict):
            raise ModelInvalidResponse("Local llama.cpp response has no completion choice.")
        message = choices[0].get("message")
        if not isinstance(message, dict):
            raise ModelInvalidResponse("Local llama.cpp response has no assistant message.")
        if message.get("role", "assistant") != "assistant":
            raise ModelInvalidResponse("Local llama.cpp returned a non-assistant message.")
        content = message.get("content")
        if not isinstance(content, str) or not content.strip():
            raise ModelInvalidResponse("Local llama.cpp returned empty assistant content.")
        response_model = payload.get("model", self.model_id)
        if (
            not isinstance(response_model, str)
            or not response_model
            or len(response_model) > 128
        ):
            raise ModelInvalidResponse("Local llama.cpp model metadata is invalid.")
        if any(ord(character) < 0x20 or ord(character) == 0x7F for character in response_model):
            raise ModelInvalidResponse("Local llama.cpp model metadata is invalid.")
        if "usage" in payload and not isinstance(payload["usage"], dict):
            raise ModelInvalidResponse("Local llama.cpp usage metadata is invalid.")
        usage = payload.get("usage")
        input_tokens = self._usage_count(usage, "prompt_tokens")
        output_tokens = self._usage_count(usage, "completion_tokens")
        latency_ms = max(0, int((time.perf_counter() - started) * 1000))
        try:
            return ModelResult(
                content=content,
                profile=request.profile or "default",
                model_id=response_model,
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                latency_ms=latency_ms,
            )
        except ValueError:
            raise ModelInvalidResponse("Local llama.cpp completion metadata is invalid.") from None


# The model tags below are the owner-selected ADR-0001 profiles. Prefixes are
# the currently recorded upstream digests; full immutable release digests are
# still required before a production deployment is declared reproducible.
OLLAMA_APPROVED_PROFILES: dict[str, tuple[str, str]] = {
    "general": ("qwen2.5:14b-instruct-q4_K_M", "7cdf5a0187d5"),
    "coder-14b": ("qwen2.5-coder:14b", "9ec8897f747e"),
    "coder-7b": ("qwen2.5-coder:7b-instruct", "dae161e27b0e"),
}


def validate_ollama_url(value: str) -> str:
    """Return a canonical HTTP URL for an Ollama process bound to IPv4 loopback."""
    if not isinstance(value, str) or not value or len(value) > 256:
        raise ValueError("Ollama URL must be a non-empty bounded string")
    if any(ord(character) < 0x20 or ord(character) == 0x7F for character in value):
        raise ValueError("Ollama URL contains invalid characters")
    try:
        parsed = urlsplit(value)
        port = parsed.port
    except ValueError as error:
        raise ValueError("Ollama URL is invalid") from error
    if (
        parsed.scheme != "http"
        or parsed.hostname != "127.0.0.1"
        or port is None
        or not 1 <= port <= 65535
        or parsed.username is not None
        or parsed.password is not None
        or parsed.query
        or parsed.fragment
        or parsed.path not in ("", "/")
        or parsed.netloc != f"127.0.0.1:{port}"
    ):
        raise ValueError("Ollama URL must be an explicit HTTP 127.0.0.1 endpoint")
    return f"http://127.0.0.1:{port}"


class OllamaRouter:
    """Loopback-only Ollama adapter for the three owner-selected Qwen profiles.

    The adapter never invokes Ollama's /api/pull endpoint. A model is usable
    only when its installed tag and currently recorded digest prefix match the
    approved profile. Model output remains untrusted data.
    """

    def __init__(
        self,
        base_url: str,
        *,
        timeout_seconds: int = 120,
        max_concurrent: int = 2,
    ) -> None:
        self.base_url = validate_ollama_url(base_url)
        if (
            isinstance(timeout_seconds, bool)
            or not isinstance(timeout_seconds, int)
            or not 1 <= timeout_seconds <= 600
        ):
            raise ValueError("Ollama timeout must be between 1 and 600 seconds")
        if (
            isinstance(max_concurrent, bool)
            or not isinstance(max_concurrent, int)
            or not 1 <= max_concurrent <= 2
        ):
            raise ValueError("Ollama concurrency must be between 1 and 2")
        self.timeout_seconds = timeout_seconds
        self._request_slots = threading.BoundedSemaphore(max_concurrent)
        self._opener = urllib.request.build_opener(
            urllib.request.ProxyHandler({}),
            _RejectRedirects(),
        )

    def _open(self, path: str, *, body: bytes | None, max_bytes: int) -> tuple[int, bytes]:
        request = urllib.request.Request(
            self.base_url + path,
            data=body,
            headers={
                "Accept": "application/json",
                **({"Content-Type": "application/json"} if body is not None else {}),
            },
            method="POST" if body is not None else "GET",
        )
        try:
            with self._opener.open(request, timeout=self.timeout_seconds) as response:
                status = int(response.status)
                payload = response.read(max_bytes + 1)
        except urllib.error.HTTPError as error:
            try:
                status = int(error.code)
                payload = error.read(max_bytes + 1)
            finally:
                error.close()
        except urllib.error.URLError as error:
            if isinstance(error.reason, (TimeoutError, socket.timeout)):
                raise ModelTimeout("Ollama request timed out.") from None
            raise ModelUnavailable("Ollama server is unavailable.") from None
        except (TimeoutError, socket.timeout):
            raise ModelTimeout("Ollama request timed out.") from None
        except http.client.HTTPException:
            raise ModelUnavailable("Ollama returned an invalid HTTP response.") from None
        except OSError:
            raise ModelUnavailable("Ollama server is unavailable.") from None
        if len(payload) > max_bytes:
            raise ModelInvalidResponse("Ollama response exceeded the size limit.")
        if status in (301, 302, 303, 307, 308, 401, 403):
            raise ModelPolicyDenied("Ollama endpoint was redirected or denied.")
        if status == 404:
            raise ModelUnavailable("Ollama endpoint is unavailable.")
        if status == 408:
            raise ModelTimeout("Ollama request timed out.")
        if status == 429 or status >= 500:
            raise ModelAdapterFailure("Ollama returned a temporary HTTP failure.", retryable=True)
        if status != 200:
            raise ModelAdapterFailure("Ollama rejected the request.")
        return status, payload

    def _installed_models(self) -> dict[str, str]:
        _, raw = self._open("/api/tags", body=None, max_bytes=64 * 1024)
        try:
            payload = json.loads(raw)
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise ModelInvalidResponse("Ollama model inventory is invalid.") from None
        if not isinstance(payload, dict) or not isinstance(payload.get("models"), list):
            raise ModelInvalidResponse("Ollama model inventory is invalid.")
        installed: dict[str, str] = {}
        for item in payload["models"]:
            if not isinstance(item, dict):
                raise ModelInvalidResponse("Ollama model inventory is invalid.")
            name, digest = item.get("name"), item.get("digest")
            if (
                isinstance(name, str)
                and isinstance(digest, str)
                and len(name) <= 128
                and re.fullmatch(r"[a-fA-F0-9]{32,128}", digest)
            ):
                installed[name] = digest.lower()
        return installed

    def _resolve_profile(self, profile: str | None) -> tuple[str, str, str]:
        selected = "general" if profile is None else profile
        if selected not in OLLAMA_APPROVED_PROFILES:
            raise ModelPolicyDenied("Requested Ollama model profile is not approved.")
        model_id, digest_prefix = OLLAMA_APPROVED_PROFILES[selected]
        installed = self._installed_models()
        digest = installed.get(model_id)
        if digest is None:
            raise ModelUnavailable("The approved Ollama model is not installed.")
        if not digest.startswith(digest_prefix):
            raise ModelPolicyDenied("Installed Ollama model digest does not match the approved profile.")
        return selected, model_id, digest

    def health_check(self) -> ModelHealth:
        try:
            installed = self._installed_models()
        except ModelTimeout:
            return ModelHealth("not_ready", "Ollama health check timed out.")
        except ModelUnavailable:
            return ModelHealth("unavailable", "Ollama server is not reachable.")
        except ModelRouterError:
            return ModelHealth("error", "Ollama model inventory was rejected.")
        ready = sum(
            1
            for model_id, prefix in OLLAMA_APPROVED_PROFILES.values()
            if model_id in installed and installed[model_id].startswith(prefix)
        )
        if ready:
            return ModelHealth("ready", f"{ready}/3 approved Ollama profiles are installed.")
        return ModelHealth("not_ready", "No approved Qwen model profile is installed.")

    async def generate(self, request: ModelRequest) -> ModelResult:
        if not isinstance(request, ModelRequest):
            raise ValueError("Ollama router requires a validated ModelRequest")
        return await asyncio.to_thread(self._generate_with_slot, request)

    def _generate_with_slot(self, request: ModelRequest) -> ModelResult:
        if not self._request_slots.acquire(blocking=False):
            raise ModelAdapterFailure("Ollama concurrency limit reached.", retryable=True)
        try:
            return self._generate_sync(request)
        finally:
            self._request_slots.release()

    def _generate_sync(self, request: ModelRequest) -> ModelResult:
        started = time.perf_counter()
        profile, model_id, _ = self._resolve_profile(request.profile)
        payload = {
            "model": model_id,
            "messages": [
                {"role": message.role, "content": message.content}
                for message in request.messages
            ],
            "stream": False,
            "options": {"num_predict": request.max_output_tokens},
        }
        try:
            encoded = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        except (TypeError, UnicodeEncodeError):
            raise ModelInvalidResponse("Ollama request could not be encoded safely.") from None
        if len(encoded) > MAX_MODEL_REQUEST_BYTES:
            raise ModelRequestTooLarge()
        _, raw = self._open("/api/chat", body=encoded, max_bytes=MAX_RESPONSE_BYTES)
        try:
            response = json.loads(raw)
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise ModelInvalidResponse("Ollama returned invalid JSON.") from None
        if not isinstance(response, dict):
            raise ModelInvalidResponse("Ollama response must be an object.")
        message = response.get("message")
        if not isinstance(message, dict) or message.get("role") != "assistant":
            raise ModelInvalidResponse("Ollama response has no assistant message.")
        content = message.get("content")
        if not isinstance(content, str) or not content.strip():
            raise ModelInvalidResponse("Ollama returned empty assistant content.")
        if response.get("model") != model_id or response.get("done") is not True:
            raise ModelInvalidResponse("Ollama response model or completion state is invalid.")
        counts: dict[str, int | None] = {}
        for field, key in (("input_tokens", "prompt_eval_count"), ("output_tokens", "eval_count")):
            value = response.get(key)
            if value is not None and (
                isinstance(value, bool) or not isinstance(value, int) or value < 0
            ):
                raise ModelInvalidResponse("Ollama token usage metadata is invalid.")
            counts[field] = value
        return ModelResult(
            content=content,
            profile=profile,
            model_id=model_id,
            input_tokens=counts["input_tokens"],
            output_tokens=counts["output_tokens"],
            latency_ms=max(0, int((time.perf_counter() - started) * 1000)),
        )
