"""Opt-in, loopback-only Ollama adapter for the owner-selected Qwen profiles.

This adapter never downloads model weights. Full immutable model digests and
runtime release pins remain deployment gates; the prefixes below are the
currently accepted ADR-0001 inventory checks, not release attestations.
"""
from __future__ import annotations

import asyncio
import http.client
import json
import socket
import threading
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlsplit

MAX_REQUEST_BYTES = 1024 * 1024
MAX_RESPONSE_BYTES = 1024 * 1024
MAX_INVENTORY_BYTES = 64 * 1024

APPROVED_PROFILES: dict[str, tuple[str, str]] = {
    "general": ("qwen2.5:14b-instruct-q4_K_M", "7cdf5a0187d5"),
    "coder-14b": ("qwen2.5-coder:14b", "9ec8897f747e"),
    "coder-7b": ("qwen2.5-coder:7b-instruct", "dae161e27b0e"),
}


class ModelRouterError(RuntimeError):
    """Safe, normalized model-adapter failure."""


class ModelUnavailable(ModelRouterError):
    """The configured runtime or approved model is unavailable."""


class ModelTimeout(ModelRouterError):
    """The local runtime exceeded its deadline."""


class ModelPolicyDenied(ModelRouterError):
    """The request or installed model violates the allowlist."""


class ModelInvalidResponse(ModelRouterError):
    """The runtime returned malformed or oversized data."""


class ModelBusy(ModelRouterError):
    """All bounded model request slots are occupied."""


@dataclass(frozen=True, slots=True)
class ModelResult:
    content: str
    profile: str
    model_id: str
    input_tokens: int | None
    output_tokens: int | None
    latency_ms: int


class _RejectRedirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, file_pointer, code, message, headers, new_url):
        del request, file_pointer, code, message, headers, new_url
        return None


def validate_ollama_url(value: str) -> str:
    """Accept only an explicit HTTP IPv4-loopback endpoint with a port."""
    if not isinstance(value, str) or not value or len(value) > 256:
        raise ValueError("Ollama URL must be a non-empty bounded string")
    if any(ord(char) < 0x20 or ord(char) == 0x7F for char in value):
        raise ValueError("Ollama URL contains invalid characters")
    try:
        parsed = urlsplit(value)
        port = parsed.port
    except ValueError as exc:
        raise ValueError("Ollama URL is invalid") from exc
    if (
        parsed.scheme != "http"
        or parsed.hostname != "127.0.0.1"
        or port is None
        or not 1 <= port <= 65535
        or parsed.username is not None
        or parsed.password is not None
        or parsed.path not in ("", "/")
        or parsed.query
        or parsed.fragment
        or parsed.netloc != f"127.0.0.1:{port}"
    ):
        raise ValueError("Ollama URL must be http://127.0.0.1:<port>")
    return f"http://127.0.0.1:{port}"


class OllamaRouter:
    """Bounded Ollama client that only serves installed, approved Qwen models."""

    def __init__(
        self,
        base_url: str,
        *,
        timeout_seconds: int = 120,
        max_concurrent: int = 2,
    ) -> None:
        self.base_url = validate_ollama_url(base_url)
        if isinstance(timeout_seconds, bool) or not isinstance(timeout_seconds, int) or not 1 <= timeout_seconds <= 600:
            raise ValueError("Ollama timeout must be between 1 and 600 seconds")
        if isinstance(max_concurrent, bool) or not isinstance(max_concurrent, int) or not 1 <= max_concurrent <= 2:
            raise ValueError("Ollama concurrency must be between 1 and 2")
        self.timeout_seconds = timeout_seconds
        self._slots = threading.BoundedSemaphore(max_concurrent)
        self._opener = urllib.request.build_opener(
            urllib.request.ProxyHandler({}),
            _RejectRedirects(),
        )

    def _request(self, path: str, *, payload: dict[str, Any] | None, max_bytes: int) -> dict[str, Any]:
        body = None if payload is None else json.dumps(payload, separators=(",", ":")).encode("utf-8")
        if body is not None and len(body) > MAX_REQUEST_BYTES:
            raise ModelInvalidResponse("Model request exceeded the configured size limit.")
        request = urllib.request.Request(
            self.base_url + path,
            data=body,
            headers={"Accept": "application/json", **({"Content-Type": "application/json"} if body else {})},
            method="GET" if body is None else "POST",
        )
        started = time.monotonic()
        try:
            with self._opener.open(request, timeout=self.timeout_seconds) as response:
                status = int(response.status)
                raw = response.read(max_bytes + 1)
        except urllib.error.HTTPError as exc:
            try:
                status = int(exc.code)
                raw = exc.read(max_bytes + 1)
            finally:
                exc.close()
        except urllib.error.URLError as exc:
            if isinstance(exc.reason, (TimeoutError, socket.timeout)):
                raise ModelTimeout("Ollama request timed out.") from None
            raise ModelUnavailable("Ollama is not reachable on the configured loopback endpoint.") from None
        except (TimeoutError, socket.timeout):
            raise ModelTimeout("Ollama request timed out.") from None
        except (OSError, http.client.HTTPException):
            raise ModelUnavailable("Ollama returned an invalid or unavailable HTTP response.") from None
        del started
        if status in (301, 302, 303, 307, 308, 401, 403):
            raise ModelPolicyDenied("Ollama endpoint was redirected or denied.")
        if status == 404:
            raise ModelUnavailable("Ollama API endpoint or approved model is unavailable.")
        if status == 408:
            raise ModelTimeout("Ollama request timed out.")
        if status == 429 or status >= 500:
            raise ModelUnavailable("Ollama is temporarily unable to serve the request.")
        if status != 200:
            raise ModelPolicyDenied("Ollama rejected the request.")
        if len(raw) > max_bytes:
            raise ModelInvalidResponse("Ollama response exceeded the configured size limit.")
        try:
            value = json.loads(raw)
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise ModelInvalidResponse("Ollama returned invalid JSON.") from None
        if not isinstance(value, dict):
            raise ModelInvalidResponse("Ollama returned an invalid response object.")
        return value

    def _verify_installed_model(self, profile: str) -> str:
        if profile not in APPROVED_PROFILES:
            raise ModelPolicyDenied("Requested model profile is not approved.")
        expected_tag, expected_digest_prefix = APPROVED_PROFILES[profile]
        inventory = self._request("/api/tags", payload=None, max_bytes=MAX_INVENTORY_BYTES)
        models = inventory.get("models")
        if not isinstance(models, list):
            raise ModelInvalidResponse("Ollama model inventory is invalid.")
        for item in models:
            if not isinstance(item, dict) or item.get("name") != expected_tag:
                continue
            digest = item.get("digest")
            if isinstance(digest, str) and digest.lower().startswith(expected_digest_prefix):
                return expected_tag
            raise ModelPolicyDenied("Installed model digest does not match the approved profile.")
        raise ModelUnavailable("Approved Qwen profile is not installed; automatic download is disabled.")

    def _generate_sync(
        self,
        profile: str,
        messages: list[dict[str, str]],
        max_output_tokens: int,
    ) -> ModelResult:
        if not self._slots.acquire(blocking=False):
            raise ModelBusy("Ollama request capacity is full.")
        try:
            model_tag = self._verify_installed_model(profile)
            started = time.monotonic()
            response = self._request(
                "/api/chat",
                payload={
                    "model": model_tag,
                    "messages": messages,
                    "stream": False,
                    "options": {"num_predict": max_output_tokens},
                },
                max_bytes=MAX_RESPONSE_BYTES,
            )
            elapsed_ms = max(0, int((time.monotonic() - started) * 1000))
            message = response.get("message")
            content = message.get("content") if isinstance(message, dict) else None
            if not isinstance(content, str) or not content.strip():
                raise ModelInvalidResponse("Ollama response content is missing or oversized.")
            try:
                content_size = len(content.encode("utf-8"))
            except UnicodeEncodeError:
                raise ModelInvalidResponse("Ollama response content is not valid UTF-8 text.") from None
            if content_size > MAX_RESPONSE_BYTES:
                raise ModelInvalidResponse("Ollama response content is missing or oversized.")
            input_tokens = response.get("prompt_eval_count")
            output_tokens = response.get("eval_count")
            for value in (input_tokens, output_tokens):
                if value is not None and (isinstance(value, bool) or not isinstance(value, int) or value < 0):
                    raise ModelInvalidResponse("Ollama token usage metadata is invalid.")
            return ModelResult(content, profile, model_tag, input_tokens, output_tokens, elapsed_ms)
        finally:
            self._slots.release()

    async def generate(
        self,
        profile: str,
        messages: list[dict[str, str]],
        *,
        max_output_tokens: int = 1024,
    ) -> ModelResult:
        if profile not in APPROVED_PROFILES:
            raise ModelPolicyDenied("Requested model profile is not approved.")
        if not isinstance(messages, list) or not messages or len(messages) > 128:
            raise ValueError("messages must contain between 1 and 128 entries")
        allowed_roles = {"system", "user", "assistant"}
        for item in messages:
            if not isinstance(item, dict) or set(item) != {"role", "content"}:
                raise ValueError("each message must contain only role and content")
            if not isinstance(item["role"], str) or item["role"] not in allowed_roles:
                raise ValueError("model message role/content is invalid")
            if not isinstance(item["content"], str) or not item["content"].strip():
                raise ValueError("model message role/content is invalid")
        if isinstance(max_output_tokens, bool) or not isinstance(max_output_tokens, int) or not 1 <= max_output_tokens <= 8192:
            raise ValueError("max_output_tokens must be between 1 and 8192")
        encoded = json.dumps(messages, ensure_ascii=False).encode("utf-8")
        if len(encoded) > MAX_REQUEST_BYTES:
            raise ValueError("model messages exceed the configured request size")
        return await asyncio.to_thread(self._generate_sync, profile, messages, max_output_tokens)
