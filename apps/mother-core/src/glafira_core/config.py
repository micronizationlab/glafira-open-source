"""Validated settings for the local Mother Core profile."""

from __future__ import annotations

import ipaddress
import os
import ssl
import stat
from datetime import datetime, timezone

from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

from .bridge_certificates import BridgeCertificateStore, validate_certificate_pair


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
    model_url: str | None = None
    model_name: str | None = None
    model_timeout_seconds: int = 15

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



def _validate_tls_file_path(path: Path) -> None:
    """Reject symlink/reparse components before reading owner-supplied key material."""
    try:
        metadata = path.lstat()
        if (
            not stat.S_ISREG(metadata.st_mode)
            or stat.S_ISLNK(metadata.st_mode)
            or metadata.st_nlink != 1
        ):
            raise ValueError("Bridge TLS material must be a private regular file")
        if getattr(metadata, "st_file_attributes", 0) & 0x400:
            raise ValueError("Bridge TLS material must not be a reparse point")
        for parent in (path.parent, path.parent.parent):
            parent_metadata = parent.lstat()
            if not stat.S_ISDIR(parent_metadata.st_mode) or stat.S_ISLNK(parent_metadata.st_mode):
                raise ValueError("Bridge TLS path contains an unsafe directory")
            if getattr(parent_metadata, "st_file_attributes", 0) & 0x400:
                raise ValueError("Bridge TLS path contains a reparse point")
    except OSError as error:
        raise ValueError("Bridge TLS material is unavailable") from error


def _validate_tls_pair(certificate: Path, private_key: Path, bind_host: str) -> None:
    """Fail closed on unsafe paths before validating the TLS chain, key and SAN."""
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    try:
        _validate_tls_file_path(certificate)
        _validate_tls_file_path(private_key)
        certificate_pem = certificate.read_bytes()
        private_key_pem = private_key.read_bytes()
        validate_certificate_pair(certificate_pem, private_key_pem, bind_host)
        context.load_cert_chain(certfile=str(certificate), keyfile=str(private_key))
    except (OSError, ssl.SSLError, ValueError) as exc:
        raise ValueError(
            "TLS certificate/private-key pair is invalid, expired or does not cover the Bridge bind host"
        ) from exc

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
        local_appdata = os.getenv("LOCALAPPDATA", "").strip()
        if local_appdata:
            data_dir = Path(local_appdata) / "GLAFIRA" / "Mother"
        elif os.name == "nt":
            data_dir = Path.home() / "AppData" / "Local" / "GLAFIRA" / "Mother"
        else:
            data_dir = Path.home() / ".local" / "share" / "GLAFIRA" / "Mother"
    if not data_dir.is_absolute():
        raise ValueError("GLAFIRA_DATA_DIR must be an absolute path")

    raw_bridge_host = os.getenv("GLAFIRA_BRIDGE_HOST", "").strip()
    bridge_host: str | None = None
    if raw_bridge_host:
        try:
            bridge_address = ipaddress.ip_address(raw_bridge_host)
            if (
                not isinstance(bridge_address, ipaddress.IPv4Address)
                or str(bridge_address) != raw_bridge_host
                or bridge_address.is_loopback
                or bridge_address.is_unspecified
                or bridge_address.is_multicast
            ):
                raise ValueError
        except ValueError as exc:
            raise ValueError("GLAFIRA_BRIDGE_HOST must be a specific non-loopback IPv4 address") from exc
        bridge_host = raw_bridge_host

    raw_cert = os.getenv("GLAFIRA_BRIDGE_TLS_CERT_FILE")
    raw_key = os.getenv("GLAFIRA_BRIDGE_TLS_KEY_FILE")
    tls_cert_file = Path(raw_cert).expanduser() if raw_cert else None
    tls_key_file = Path(raw_key).expanduser() if raw_key else None
    bridge_tls_error: str | None = None
    if bridge_host is not None:
        try:
            if bool(raw_cert) != bool(raw_key):
                raise ValueError("Bridge TLS certificate and private key must be configured together")
            if tls_cert_file is None or tls_key_file is None:
                raise ValueError("Bridge listener requires TLS certificate and private key")
            if not tls_cert_file.is_absolute() or not tls_key_file.is_absolute():
                raise ValueError("Bridge TLS certificate and private key paths must be absolute")
            BridgeCertificateStore(data_dir).protect_generation_key_path(tls_key_file)
            _validate_tls_pair(tls_cert_file, tls_key_file, bridge_host)
        except (ValueError, OSError):
            # Keep the loopback Core control plane available so the owner can
            # replace an expired or damaged Bridge generation. Never start the
            # Bridge with an invalid or partial TLS configuration.
            bridge_tls_error = "Bridge TLS material is invalid or unavailable; Bridge is disabled"
            bridge_host = None
            tls_cert_file = None
            tls_key_file = None
    elif tls_cert_file is not None or tls_key_file is not None:
        bridge_tls_error = "Bridge TLS files require an active Bridge endpoint; Bridge is disabled"
        tls_cert_file = None
        tls_key_file = None

    default_bridge_port = "8765" if bridge_host is not None else "0"
    try:
        bridge_port = int(os.getenv("GLAFIRA_BRIDGE_PORT", default_bridge_port))
    except ValueError as exc:
        raise ValueError("GLAFIRA_BRIDGE_PORT must be an integer") from exc
    if not 0 <= bridge_port <= 65535 or (bridge_host is not None and bridge_port == 0):
        raise ValueError("GLAFIRA_BRIDGE_PORT must be between 1 and 65535 when Bridge is enabled")

    try:
        port = int(os.getenv("GLAFIRA_CORE_PORT", "0"))
    except ValueError as exc:
        raise ValueError("GLAFIRA_CORE_PORT must be an integer") from exc
    if not 0 <= port <= 65535:
        raise ValueError("GLAFIRA_CORE_PORT must be between 0 and 65535")

    raw_model_url = os.getenv("GLAFIRA_MODEL_URL")
    raw_model_name = os.getenv("GLAFIRA_MODEL_NAME")
    raw_model_timeout = os.getenv("GLAFIRA_MODEL_TIMEOUT_SECONDS")
    model_url = raw_model_url.strip() if raw_model_url and raw_model_url.strip() else None
    model_name = raw_model_name.strip() if raw_model_name and raw_model_name.strip() else None
    model_timeout_value = raw_model_timeout.strip() if raw_model_timeout is not None else ""
    if model_url is None:
        if model_name is not None or model_timeout_value:
            raise ValueError("GLAFIRA_MODEL_URL is required when local model settings are supplied")
        model_timeout_seconds = 15
    else:
        if model_name is None:
            raise ValueError("GLAFIRA_MODEL_NAME is required when GLAFIRA_MODEL_URL is configured")
        try:
            model_timeout_seconds = int(model_timeout_value or "15")
        except ValueError as exc:
            raise ValueError("GLAFIRA_MODEL_TIMEOUT_SECONDS must be an integer") from exc
        if not 1 <= model_timeout_seconds <= 30:
            raise ValueError("GLAFIRA_MODEL_TIMEOUT_SECONDS must be between 1 and 30")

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
        model_url=model_url,
        model_name=model_name,
        model_timeout_seconds=model_timeout_seconds,
    )
