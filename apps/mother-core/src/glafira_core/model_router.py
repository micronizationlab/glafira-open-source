"""Provider-independent model routing boundary.

Core domain services depend on this interface only. Stage 1 intentionally ships
with no enabled model adapter; Stage 2 adapters can be registered without
introducing provider SDKs into domain code.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, Protocol, runtime_checkable


MessageRole = Literal["system", "user", "assistant"]


@dataclass(frozen=True, slots=True)
class ModelMessage:
    role: MessageRole
    content: str

    def __post_init__(self) -> None:
        if self.role not in {"system", "user", "assistant"}:
            raise ValueError("model message role is not supported")
        if not isinstance(self.content, str) or not self.content.strip():
            raise ValueError("model message content must not be empty")
        if len(self.content.encode("utf-8")) > 64 * 1024:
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


class ModelUnavailable(RuntimeError):
    """Raised when no approved model adapter can serve a request."""

    code = "model_unavailable"


@runtime_checkable
class ModelRouter(Protocol):
    """Application-facing model boundary; implementations own provider selection."""

    async def generate(self, request: ModelRequest) -> ModelResult:
        """Generate a response or raise a normalized router error."""


class DisabledModelRouter:
    """Safe Stage 1 default when no approved local model adapter is configured."""

    async def generate(self, request: ModelRequest) -> ModelResult:
        del request
        raise ModelUnavailable(
            "No model adapter is enabled. Core Lite remains fully operational without an LLM."
        )
