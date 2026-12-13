"""Opt-in llama.cpp adapter restricted to an explicit loopback IPv4 endpoint."""

from __future__ import annotations

import asyncio
import ipaddress
import json
import time
from urllib.parse import urlsplit

from .model_router import (
    ModelAdapterFailure,
    ModelInvalidResponse,
    ModelPolicyDenied,
    ModelRequest,
    ModelRequestCancelled,
    ModelResult,
    ModelTimeout,
    ModelUnavailable,
)

MAX_MESSAGES = 32
MAX_REQUEST_BYTES = 256 * 1024
MAX_RESPONSE_BYTES = 1024 * 1024
MAX_HEALTH_BYTES = 16 * 1024
MAX_OUTPUT_TOKENS = 4096
MAX_TIMEOUT_SECONDS = 30
MAX_HEADER_BYTES = 16 * 1024
MAX_HEADER_LINE_BYTES = 8192


class LlamaCppModelRouter:
    """OpenAI-compatible llama-server adapter with no proxy, DNS or redirect support."""

    def __init__(
        self,
        base_url: str,
        model_name: str,
        *,
        timeout_seconds: int = 15,
    ) -> None:
        self._host, self._port = self._parse_endpoint(base_url)
        if (
            not isinstance(model_name, str)
            or not model_name.strip()
            or len(model_name) > 128
            or any(not character.isprintable() or character.isspace() for character in model_name)
        ):
            raise ModelPolicyDenied("Local model name is invalid.")
        if (
            isinstance(timeout_seconds, bool)
            or not isinstance(timeout_seconds, int)
            or not 1 <= timeout_seconds <= MAX_TIMEOUT_SECONDS
        ):
            raise ModelPolicyDenied("Local model timeout must be between 1 and 30 seconds.")
        self.model_name = model_name
        self.timeout_seconds = timeout_seconds

    @staticmethod
    def _parse_endpoint(base_url: str) -> tuple[str, int]:
        if not isinstance(base_url, str) or not base_url or len(base_url) > 2048:
            raise ModelPolicyDenied("Local model URL is invalid.")
        try:
            parsed = urlsplit(base_url)
            host = parsed.hostname
            port = parsed.port
        except ValueError as error:
            raise ModelPolicyDenied("Local model URL is invalid.") from error

        if (
            parsed.scheme.lower() != "http"
            or not parsed.netloc
            or host is None
            or parsed.username is not None
            or parsed.password is not None
            or parsed.path not in ("", "/")
            or parsed.query
            or parsed.fragment
            or port is None
        ):
            raise ModelPolicyDenied("Local model URL must be a plain HTTP loopback IPv4 endpoint.")
        try:
            address = ipaddress.ip_address(host)
        except ValueError as error:
            raise ModelPolicyDenied("Local model URL must use a literal loopback IPv4 address.") from error
        if (
            not isinstance(address, ipaddress.IPv4Address)
            or not address.is_loopback
            or str(address) != host
            or not 1 <= port <= 65535
            or parsed.netloc != f"{address}:{port}"
        ):
            raise ModelPolicyDenied("Local model URL must use a canonical loopback IPv4 endpoint.")
        return str(address), port

    async def generate(self, request: ModelRequest) -> ModelResult:
        if not isinstance(request, ModelRequest):
            raise ModelPolicyDenied("Local model request is invalid.")
        if len(request.messages) > MAX_MESSAGES:
            raise ModelPolicyDenied("Local model request exceeds the message-count limit.")

        payload = {
            "model": self.model_name,
            "messages": [
                {"role": message.role, "content": message.content}
                for message in request.messages
            ],
            "max_tokens": min(request.max_output_tokens, MAX_OUTPUT_TOKENS),
            "stream": False,
        }
        try:
            encoded_request = json.dumps(
                payload,
                ensure_ascii=False,
                separators=(",", ":"),
            ).encode("utf-8")
        except (TypeError, UnicodeError) as error:
            raise ModelPolicyDenied("Local model request cannot be encoded.") from error
        if len(encoded_request) > MAX_REQUEST_BYTES:
            raise ModelPolicyDenied("Local model request exceeds the 256 KiB limit.")

        started_ns = time.monotonic_ns()
        try:
            return await asyncio.wait_for(
                self._generate(request, encoded_request, started_ns),
                timeout=self.timeout_seconds,
            )
        except asyncio.TimeoutError as error:
            raise ModelTimeout("Local model request exceeded its deadline.") from error
        except asyncio.CancelledError as error:
            raise ModelRequestCancelled("Local model request was cancelled.") from error
        except (ConnectionError, OSError) as error:
            raise ModelUnavailable("The configured local llama-server is unavailable.") from error

    async def _generate(
        self,
        request: ModelRequest,
        encoded_request: bytes,
        started_ns: int,
    ) -> ModelResult:
        health_status, health_body = await self._http_request(
            "GET",
            "/health",
            None,
            MAX_HEALTH_BYTES,
        )
        if health_status == 503:
            raise ModelUnavailable("The local llama-server is not ready.")
        self._raise_http_error(health_status)
        health = self._decode_json(health_body, "health")
        if not isinstance(health, dict) or health.get("status") != "ok":
            raise ModelUnavailable("The local llama-server has not reported ready.")

        response_status, response_body = await self._http_request(
            "POST",
            "/v1/chat/completions",
            encoded_request,
            MAX_RESPONSE_BYTES,
        )
        self._raise_http_error(response_status)
        response = self._decode_json(response_body, "chat completion")
        if not isinstance(response, dict):
            raise ModelInvalidResponse("Local model response must be a JSON object.")

        choices = response.get("choices")
        if not isinstance(choices, list) or not choices or not isinstance(choices[0], dict):
            raise ModelInvalidResponse("Local model response has no assistant choice.")
        message = choices[0].get("message")
        if not isinstance(message, dict):
            raise ModelInvalidResponse("Local model response has no assistant message.")
        content = message.get("content")
        if not isinstance(content, str) or not content.strip():
            raise ModelInvalidResponse("Local model returned empty assistant content.")

        input_tokens: int | None = None
        output_tokens: int | None = None
        usage = response.get("usage")
        if usage is not None:
            if not isinstance(usage, dict):
                raise ModelInvalidResponse("Local model usage metadata is invalid.")
            input_tokens = self._optional_token_count(usage, "prompt_tokens")
            output_tokens = self._optional_token_count(usage, "completion_tokens")

        latency_ms = max(0, (time.monotonic_ns() - started_ns) // 1_000_000)
        return ModelResult(
            content=content,
            profile=request.profile or "general",
            model_id=self.model_name,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            latency_ms=latency_ms,
        )

    async def _http_request(
        self,
        method: str,
        path: str,
        body: bytes | None,
        max_response_bytes: int,
    ) -> tuple[int, bytes]:
        reader, writer = await asyncio.open_connection(
            self._host,
            self._port,
            limit=MAX_HEADER_LINE_BYTES,
        )
        try:
            request_headers = [
                f"{method} {path} HTTP/1.1",
                f"Host: {self._host}:{self._port}",
                "Connection: close",
                "Accept: application/json",
            ]
            if body is not None:
                request_headers.extend(
                    [
                        "Content-Type: application/json",
                        f"Content-Length: {len(body)}",
                    ]
                )
            writer.write(("\r\n".join(request_headers) + "\r\n\r\n").encode("ascii"))
            if body is not None:
                writer.write(body)
            await writer.drain()

            status_line = await reader.readline()
            if not status_line or len(status_line) > MAX_HEADER_LINE_BYTES:
                raise ModelInvalidResponse("Local model returned an invalid HTTP status line.")
            try:
                status_parts = status_line.decode("ascii").rstrip("\r\n").split(" ", 2)
                if (
                    len(status_parts) < 2
                    or status_parts[0] not in {"HTTP/1.0", "HTTP/1.1"}
                    or not status_parts[1].isdecimal()
                ):
                    raise ValueError
                status = int(status_parts[1])
            except (UnicodeDecodeError, ValueError) as error:
                raise ModelInvalidResponse("Local model returned an invalid HTTP status line.") from error
            if not 100 <= status <= 599:
                raise ModelInvalidResponse("Local model returned an invalid HTTP status code.")

            headers: dict[str, str] = {}
            total_header_bytes = 0
            while True:
                line = await reader.readline()
                total_header_bytes += len(line)
                if total_header_bytes > MAX_HEADER_BYTES:
                    raise ModelInvalidResponse("Local model response headers exceed the size limit.")
                if line in (b"\r\n", b"\n"):
                    break
                if not line or not line.endswith(b"\r\n"):
                    raise ModelInvalidResponse("Local model returned malformed HTTP headers.")
                name, separator, raw_value = line[:-2].partition(b":")
                if not separator or not name:
                    raise ModelInvalidResponse("Local model returned malformed HTTP headers.")
                try:
                    header_name = name.decode("ascii").lower()
                    header_value = raw_value.decode("latin-1").strip()
                except UnicodeDecodeError as error:
                    raise ModelInvalidResponse("Local model returned malformed HTTP headers.") from error
                if (
                    not header_name
                    or any(not (character.isalnum() or character == "-") for character in header_name)
                    or header_name in headers
                ):
                    raise ModelInvalidResponse("Local model returned duplicate or invalid HTTP headers.")
                headers[header_name] = header_value

            if 300 <= status < 400:
                raise ModelPolicyDenied("Redirects from the local model server are forbidden.")
            if status >= 400:
                return status, b""
            if "transfer-encoding" in headers:
                raise ModelInvalidResponse("Chunked local model responses are not supported.")
            if headers.get("content-encoding", "identity").lower() != "identity":
                raise ModelInvalidResponse("Compressed local model responses are not supported.")
            content_length = headers.get("content-length")
            if (
                content_length is None
                or not content_length.isascii()
                or not content_length.isdecimal()
            ):
                raise ModelInvalidResponse("Local model response has no valid Content-Length.")
            response_length = int(content_length)
            if response_length > max_response_bytes:
                raise ModelInvalidResponse("Local model response exceeds the configured size limit.")
            try:
                response_body = await reader.readexactly(response_length)
            except asyncio.IncompleteReadError as error:
                raise ModelInvalidResponse("Local model response ended before Content-Length.") from error
            return status, response_body
        except (asyncio.LimitOverrunError, ValueError) as error:
            raise ModelInvalidResponse("Local model response headers exceed the size limit.") from error
        finally:
            writer.close()
            try:
                await writer.wait_closed()
            except OSError:
                pass

    @staticmethod
    def _decode_json(body: bytes, description: str) -> object:
        try:
            return json.loads(body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            raise ModelInvalidResponse(f"Local model returned invalid {description} JSON.") from error

    @staticmethod
    def _optional_token_count(usage: dict[str, object], key: str) -> int | None:
        value = usage.get(key)
        if value is None:
            return None
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            raise ModelInvalidResponse("Local model usage metadata contains an invalid token count.")
        return value

    @staticmethod
    def _raise_http_error(status: int) -> None:
        if 200 <= status < 300:
            return
        if status in {401, 403}:
            raise ModelPolicyDenied("The local model server denied the request.")
        if status in {408, 504}:
            raise ModelTimeout("The local model server timed out.")
        if status == 429 or 500 <= status <= 599:
            raise ModelAdapterFailure(
                "The local model server returned a temporary HTTP failure.",
                retryable=True,
            )
        raise ModelAdapterFailure("The local model server returned an HTTP failure.")
