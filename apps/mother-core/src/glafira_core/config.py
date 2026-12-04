"""Validated settings for the local Mother Core profile."""

from __future__ import annotations

import ipaddress
import os
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit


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

    @property
    def database_path(self) -> Path:
        return self.data_dir / "mother-core.sqlite3"


def _parse_origins(raw: str | None) -> tuple[str, ...]:
    if raw is None or not raw.strip():
        return DEFAULT_ALLOWED_ORIGINS

    origins = tuple(item.strip().rstrip("/") for item in raw.split(",") if item.strip())
    for origin in origins:
        parsed = urlsplit(origin)
        if parsed.scheme not in {"http", "https", "tauri"} or not parsed.netloc:
            raise ValueError("GLAFIRA_ALLOWED_ORIGINS contains an invalid origin")
        if parsed.username or parsed.password or parsed.path not in {"", "/"}:
            raise ValueError("GLAFIRA_ALLOWED_ORIGINS must contain origins only")
    return origins


def load_settings() -> Settings:
    profile = os.getenv("GLAFIRA_CORE_PROFILE", "local").strip().lower()
    if profile != "local":
        raise ValueError("This executable currently supports only the local profile")

    host = os.getenv("GLAFIRA_CORE_HOST", "127.0.0.1").strip()
    try:
        if not ipaddress.ip_address(host).is_loopback or host != "127.0.0.1":
            raise ValueError
    except ValueError as exc:
        raise ValueError("GLAFIRA_CORE_HOST must be 127.0.0.1") from exc

    try:
        port = int(os.getenv("GLAFIRA_CORE_PORT", "0"))
    except ValueError as exc:
        raise ValueError("GLAFIRA_CORE_PORT must be an integer") from exc
    if not 0 <= port <= 65535:
        raise ValueError("GLAFIRA_CORE_PORT must be between 0 and 65535")

    default_data_dir = Path(os.getenv("LOCALAPPDATA", Path.home() / ".local")) / "GLAFIRA" / "Mother"
    data_dir = Path(os.getenv("GLAFIRA_DATA_DIR", str(default_data_dir))).expanduser()

    return Settings(
        profile=profile,
        host=host,
        port=port,
        data_dir=data_dir,
        allowed_origins=_parse_origins(os.getenv("GLAFIRA_ALLOWED_ORIGINS")),
    )
