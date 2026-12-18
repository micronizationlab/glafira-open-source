"""Validated settings for the local Mother Core profile."""

from __future__ import annotations

import os

from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

from platformdirs import PlatformDirs

from .model_router import validate_llama_cpp_url, validate_ollama_url


DEFAULT_ALLOWED_ORIGINS = (
    "http://tauri.localhost",
    "https://tauri.localhost",
    "tauri://localhost",
)


@dataclass(frozen=True, slots=True)
class Settings:
    profile: str
    host: str
    port: int
    data_dir: Path
    allowed_origins: tuple[str, ...]
    bridge_host: str | None = None
    bridge_port: int = 8765
    tls_cert_file: Path | None = None
    tls_key_file: Path | None = None
    bridge_tls_error: str | None = None
    llama_cpp_url: str | None = None
    llama_cpp_model: str = "local-model"
    llama_cpp_timeout_seconds: int = 120
    ollama_url: str | None = None
    ollama_timeout_seconds: int = 120

    @property
    def database_path(self) -> Path:
        return self.data_dir / "mother-core.sqlite3"


def _parse_origins(raw: str | None) -> tuple[str, ...]:
    if raw is None:
        return DEFAULT_ALLOWED_ORIGINS
    if not raw.strip():
        raise ValueError("GLAFIRA_ALLOWED_ORIGINS must contain at least one origin")

    raw_entries = raw.split(",")
    if any(not item.strip() for item in raw_entries):
        raise ValueError("GLAFIRA_ALLOWED_ORIGINS must not contain empty entries")

    canonical: list[str] = []
    for item in raw_entries:
        origin = item.strip()
        if "?" in origin or "#" in origin:
            raise ValueError("GLAFIRA_ALLOWED_ORIGINS contains an invalid origin")
        try:
            parsed = urlsplit(origin)
            if (
                parsed.scheme.lower() not in {"http", "https", "tauri"}
                or not parsed.netloc
                or not parsed.hostname
                or parsed.username is not None
                or parsed.password is not None
                or parsed.path not in {"", "/"}
                or parsed.query
                or parsed.fragment
                or parsed.netloc.endswith(":")
            ):
                raise ValueError
            port = parsed.port
        except ValueError as exc:
            raise ValueError("GLAFIRA_ALLOWED_ORIGINS contains an invalid origin") from exc

        hostname = parsed.hostname.lower()
        if any(character.isspace() for character in hostname):
            raise ValueError("GLAFIRA_ALLOWED_ORIGINS contains an invalid hostname")
        if (parsed.scheme.lower(), port) in {("http", 80), ("https", 443)}:
            port = None

        authority_host = f"[{hostname}]" if ":" in hostname else hostname
        authority = authority_host if port is None else f"{authority_host}:{port}"
        canonical.append(f"{parsed.scheme.lower()}://{authority}")

    return tuple(dict.fromkeys(canonical))



def load_settings() -> Settings:
    profile = os.getenv("GLAFIRA_CORE_PROFILE", "local").strip().lower()
    if profile != "local":
        raise ValueError("This executable currently supports only the local profile")

    host = os.getenv("GLAFIRA_CORE_HOST", "127.0.0.1").strip()
    if host != "127.0.0.1":
        raise ValueError("GLAFIRA_CORE_HOST must remain 127.0.0.1")

    raw_data_dir = os.getenv("GLAFIRA_DATA_DIR")
    if raw_data_dir is not None and not raw_data_dir.strip():
        raise ValueError("GLAFIRA_DATA_DIR must not be empty")

    if raw_data_dir is not None:
        data_dir = Path(raw_data_dir).expanduser()
    else:
        if os.name == "nt":
            data_dir = PlatformDirs(
                appname="Mother",
                appauthor="GLAFIRA",
                roaming=False,
            ).user_data_path
        else:
            # appauthor is Windows-only in platformdirs. Keep the established
            # GLAFIRA/Mother hierarchy on Unix while using the platform base.
            data_dir = (
                PlatformDirs(
                    appname="GLAFIRA",
                    appauthor=False,
                    roaming=False,
                ).user_data_path
                / "Mother"
            )
    if not data_dir.is_absolute():
        raise ValueError("GLAFIRA_DATA_DIR must be an absolute path")

    # ADR-0011: the local Core Lite profile is a dev/test harness and must
    # never expose a product Bridge listener or accept Android production traffic.
    # Retain legacy environment names only to fail safely during upgrades.
    legacy_bridge_configured = any(
        os.getenv(name, "").strip()
        for name in (
            "GLAFIRA_BRIDGE_HOST",
            "GLAFIRA_BRIDGE_PORT",
            "GLAFIRA_BRIDGE_TLS_CERT_FILE",
            "GLAFIRA_BRIDGE_TLS_KEY_FILE",
        )
    )
    bridge_host: str | None = None
    bridge_port = 0
    tls_cert_file: Path | None = None
    tls_key_file: Path | None = None
    bridge_tls_error = (
        "Bridge listener is disabled in the local Core Lite profile"
        if legacy_bridge_configured else None
    )

    raw_llama_cpp_url = os.getenv("GLAFIRA_LLAMA_CPP_URL")
    raw_llama_cpp_model = os.getenv("GLAFIRA_LLAMA_CPP_MODEL")
    raw_llama_cpp_timeout = os.getenv("GLAFIRA_LLAMA_CPP_TIMEOUT_SECONDS")
    llama_cpp_url: str | None = None
    llama_cpp_model = "local-model"
    llama_cpp_timeout_seconds = 120
    if raw_llama_cpp_url is None or not raw_llama_cpp_url.strip():
        if raw_llama_cpp_model is not None or raw_llama_cpp_timeout is not None:
            raise ValueError("GLAFIRA_LLAMA_CPP_MODEL and timeout require GLAFIRA_LLAMA_CPP_URL")
    else:
        llama_cpp_url = validate_llama_cpp_url(raw_llama_cpp_url.strip())
        if raw_llama_cpp_model is not None:
            llama_cpp_model = raw_llama_cpp_model.strip()
            if not llama_cpp_model or len(llama_cpp_model) > 128:
                raise ValueError("GLAFIRA_LLAMA_CPP_MODEL must be 1 to 128 characters")
        if raw_llama_cpp_timeout is not None:
            try:
                llama_cpp_timeout_seconds = int(raw_llama_cpp_timeout)
            except ValueError as exc:
                raise ValueError("GLAFIRA_LLAMA_CPP_TIMEOUT_SECONDS must be an integer") from exc
            if not 1 <= llama_cpp_timeout_seconds <= 600:
                raise ValueError("GLAFIRA_LLAMA_CPP_TIMEOUT_SECONDS must be between 1 and 600")

    raw_ollama_url = os.getenv("GLAFIRA_OLLAMA_URL")
    raw_ollama_timeout = os.getenv("GLAFIRA_OLLAMA_TIMEOUT_SECONDS")
    ollama_url: str | None = None
    ollama_timeout_seconds = 120
    if raw_ollama_url is None or not raw_ollama_url.strip():
        if raw_ollama_timeout is not None:
            raise ValueError("GLAFIRA_OLLAMA_TIMEOUT_SECONDS requires GLAFIRA_OLLAMA_URL")
    else:
        ollama_url = validate_ollama_url(raw_ollama_url.strip())
        if raw_ollama_timeout is not None:
            try:
                ollama_timeout_seconds = int(raw_ollama_timeout)
            except ValueError as exc:
                raise ValueError("GLAFIRA_OLLAMA_TIMEOUT_SECONDS must be an integer") from exc
            if not 1 <= ollama_timeout_seconds <= 600:
                raise ValueError("GLAFIRA_OLLAMA_TIMEOUT_SECONDS must be between 1 and 600")
    if ollama_url is not None and llama_cpp_url is not None:
        raise ValueError("Configure only one Mother Core model runtime; Ollama and llama.cpp cannot share this router")

    try:
        port = int(os.getenv("GLAFIRA_CORE_PORT", "0"))
    except ValueError as exc:
        raise ValueError("GLAFIRA_CORE_PORT must be an integer") from exc
    if not 0 <= port <= 65535:
        raise ValueError("GLAFIRA_CORE_PORT must be between 0 and 65535")


    return Settings(
        profile=profile,
        host=host,
        port=port,
        data_dir=data_dir,
        allowed_origins=_parse_origins(os.getenv("GLAFIRA_ALLOWED_ORIGINS")),
        bridge_host=bridge_host,
        bridge_port=bridge_port,
        tls_cert_file=tls_cert_file,
        tls_key_file=tls_key_file,
        bridge_tls_error=bridge_tls_error,
        llama_cpp_url=llama_cpp_url,
        llama_cpp_model=llama_cpp_model,
        llama_cpp_timeout_seconds=llama_cpp_timeout_seconds,
        ollama_url=ollama_url,
        ollama_timeout_seconds=ollama_timeout_seconds,
    )
