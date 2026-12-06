"""Provider-independent model routing boundary.

Core domain services depend on this interface only. Stage 1 intentionally ships
with no enabled model adapter; Stage 2 adapters can be registered without
introducing provider SDKs into domain code.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Literal, Protocol, runtime_checkable


MessageRole = Literal["system", "user", "assistant"]
MAX_MESSAGE_BYTES = 64 * 1024
MAX_RESPONSE_BYTES = 1024 * 1024


class ModelErrorCode(str, Enum):
    UNAVAILABLE = "model_unavailable"
    TIMEOUT = "model_timeout"
    POLICY_DENIED = "model_policy_denied"
    INVALID_RESPONSE = "model_invalid_response"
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


class DisabledModelRouter:
    """Safe Stage 1 default when no approved local model adapter is configured."""

    async def generate(self, request: ModelRequest) -> ModelResult:
        del request
        raise ModelUnavailable(
            "No model adapter is enabled. Core Lite remains fully operational without an LLM."
        )
