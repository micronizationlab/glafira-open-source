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

    raw_data_dir = os.getenv("GLAFIRA_DATA_DIR")
    if raw_data_dir is not None and not raw_data_dir.strip():
        raise ValueError("GLAFIRA_DATA_DIR must not be empty")

    if raw_data_dir is not None:
        data_dir = Path(raw_data_dir).expanduser()
    else:
        local_appdata = os.getenv("LOCALAPPDATA", "").strip()
        if local_appdata:
            data_dir = Path(local_appdata) / "GLAFIRA" / "Mother"
        elif os.name == "nt":
            data_dir = Path.home() / "AppData" / "Local" / "GLAFIRA" / "Mother"
        else:
            data_dir = Path.home() / ".local" / "share" / "GLAFIRA" / "Mother"
    if not data_dir.is_absolute():
        raise ValueError("GLAFIRA_DATA_DIR must be an absolute path")

    return Settings(
        profile=profile,
        host=host,
        port=port,
        data_dir=data_dir,
        allowed_origins=_parse_origins(os.getenv("GLAFIRA_ALLOWED_ORIGINS")),
    )
