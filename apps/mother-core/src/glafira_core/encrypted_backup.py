"""Authenticated encryption for owner-held Core Lite recovery archives.

Recovery keys are generated for the caller and are never persisted by this module.
Archives use a versioned AES-256-GCM envelope with authenticated metadata.
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import secrets
import shutil
import sqlite3
import struct
import tempfile
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import BinaryIO

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

from .backup import SQLiteSnapshot, create_sqlite_backup

_MAGIC = b"GLAFIRA-CORE-BACKUP\x00"
_FORMAT_VERSION = 1
_CIPHER = "AES-256-GCM"
_KEY_BYTES = 32
_NONCE_BYTES = 12
_TAG_BYTES = 16
_HEADER_LIMIT = 4096
_CHUNK_SIZE = 1024 * 1024


@dataclass(frozen=True, slots=True)
class EncryptedBackup:
    """Verified encrypted archive metadata; never includes recovery material."""

    path: Path
    format_version: int
    schema_version: int
    plaintext_size_bytes: int
    archive_size_bytes: int
    plaintext_sha256: str
    cipher: str


def generate_recovery_key() -> str:
    """Generate a 256-bit recovery key for the owner to store separately."""
    return base64.urlsafe_b64encode(secrets.token_bytes(_KEY_BYTES)).decode("ascii").rstrip("=")


def _decode_recovery_key(value: str) -> bytes:
    if not isinstance(value, str) or not value or len(value) > 128:
        raise ValueError("recovery key is invalid")
    try:
        padded = value + "=" * (-len(value) % 4)
        key = base64.b64decode(padded.encode("ascii"), altchars=b"-_", validate=True)
    except (ValueError, UnicodeEncodeError) as error:
        raise ValueError("recovery key is invalid") from error
    if len(key) != _KEY_BYTES:
        raise ValueError("recovery key must contain exactly 32 bytes")
    return key


def _canonical_header(header: dict) -> bytes:
    return json.dumps(
        header, ensure_ascii=True, sort_keys=True, separators=(",", ":")
    ).encode("ascii")


def _read_header(stream: BinaryIO, archive_size: int) -> tuple[dict, bytes, int]:
    prefix = stream.read(len(_MAGIC))
    if prefix != _MAGIC:
        raise ValueError("encrypted backup format is invalid")
    raw_length = stream.read(4)
    if len(raw_length) != 4:
        raise ValueError("encrypted backup header is truncated")
    header_length = struct.unpack(">I", raw_length)[0]
    if not 1 <= header_length <= _HEADER_LIMIT:
        raise ValueError("encrypted backup header length is invalid")
    header_bytes = stream.read(header_length)
    if len(header_bytes) != header_length:
        raise ValueError("encrypted backup header is truncated")
    try:
        header = json.loads(header_bytes.decode("ascii"))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ValueError("encrypted backup header is invalid") from error
    if not isinstance(header, dict) or _canonical_header(header) != header_bytes:
        raise ValueError("encrypted backup header is not canonical")
    expected = {
        "cipher", "created_at", "format_version", "nonce",
        "plaintext_sha256", "plaintext_size_bytes", "schema_version",
    }
    if set(header) != expected:
        raise ValueError("encrypted backup metadata fields are invalid")
    if header["format_version"] != _FORMAT_VERSION or header["cipher"] != _CIPHER:
        raise ValueError("encrypted backup version or cipher is unsupported")
    if (
        type(header["schema_version"]) is not int or header["schema_version"] < 0
        or type(header["plaintext_size_bytes"]) is not int or header["plaintext_size_bytes"] < 0
        or not isinstance(header["plaintext_sha256"], str)
        or len(header["plaintext_sha256"]) != 64
        or any(c not in "0123456789abcdef" for c in header["plaintext_sha256"])
        or not isinstance(header["created_at"], str)
    ):
        raise ValueError("encrypted backup metadata values are invalid")
    try:
        nonce = bytes.fromhex(header["nonce"])
    except (TypeError, ValueError) as error:
        raise ValueError("encrypted backup nonce is invalid") from error
    if len(nonce) != _NONCE_BYTES:
        raise ValueError("encrypted backup nonce is invalid")
    header_end = len(_MAGIC) + 4 + header_length
    ciphertext_size = archive_size - header_end - _TAG_BYTES
    if ciphertext_size < 0 or ciphertext_size != header["plaintext_size_bytes"]:
        raise ValueError("encrypted backup payload length is invalid")
    return header, _MAGIC + raw_length + header_bytes, ciphertext_size


def _verify_sqlite(path: Path, expected_schema_version: int) -> None:
    connection = sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True, timeout=5.0)
    try:
        result = connection.execute("PRAGMA integrity_check").fetchone()
        if result is None or result[0] != "ok":
            raise sqlite3.DatabaseError("restored SQLite archive failed integrity_check")
        version = int(connection.execute("PRAGMA user_version").fetchone()[0])
        if version != expected_schema_version:
            raise sqlite3.DatabaseError("restored SQLite schema version does not match archive metadata")
    finally:
        connection.close()


def _decrypt_to_file(
    archive_path: Path, destination: Path, recovery_key: str
) -> tuple[dict, str]:
    key = _decode_recovery_key(recovery_key)
    archive_size = archive_path.stat().st_size
    with archive_path.open("rb") as source:
        header, aad, ciphertext_size = _read_header(source, archive_size)
        nonce = bytes.fromhex(header["nonce"])
        tag_offset = len(_MAGIC) + 4 + len(_canonical_header(header)) + ciphertext_size
        source.seek(tag_offset)
        tag = source.read(_TAG_BYTES)
        if len(tag) != _TAG_BYTES or source.read(1):
            raise ValueError("encrypted backup authentication tag is invalid")
        source.seek(len(aad))
        decryptor = Cipher(algorithms.AES(key), modes.GCM(nonce, tag)).decryptor()
        decryptor.authenticate_additional_data(aad)
        digest = hashlib.sha256()
        written = 0
        try:
            with destination.open("xb") as output:
                remaining = ciphertext_size
                while remaining:
                    chunk = source.read(min(_CHUNK_SIZE, remaining))
                    if not chunk:
                        raise ValueError("encrypted backup payload is truncated")
                    remaining -= len(chunk)
                    plaintext = decryptor.update(chunk)
                    if plaintext:
                        output.write(plaintext)
                        digest.update(plaintext)
                        written += len(plaintext)
                final = decryptor.finalize()
                if final:
                    output.write(final)
                    digest.update(final)
                    written += len(final)
                output.flush()
                os.fsync(output.fileno())
        except InvalidTag as error:
            try:
                destination.unlink()
            except FileNotFoundError:
                pass
            raise ValueError("encrypted backup authentication failed") from error
    if written != header["plaintext_size_bytes"] or digest.hexdigest() != header["plaintext_sha256"]:
        destination.unlink(missing_ok=True)
        raise ValueError("encrypted backup plaintext integrity check failed")
    return header, digest.hexdigest()


def _destination_preflight(destination: Path, required_bytes: int) -> None:
    if not destination.parent.is_dir():
        raise FileNotFoundError("backup destination directory does not exist")
    if destination.exists():
        raise FileExistsError("backup destination already exists")
    if not os.access(destination.parent, os.W_OK):
        raise PermissionError("backup destination is not writable")
    if shutil.disk_usage(destination.parent).free < required_bytes:
        raise OSError("backup destination has insufficient free space")


def _publish_no_replace(temporary: Path, destination: Path) -> None:
    os.link(temporary, destination)
    temporary.unlink()
    try:
        descriptor = os.open(destination.parent, os.O_RDONLY)
    except OSError:
        return
    try:
        os.fsync(descriptor)
    except OSError:
        pass
    finally:
        os.close(descriptor)


def create_encrypted_backup(
    source_path: str | Path, archive_path: str | Path, recovery_key: str
) -> EncryptedBackup:
    """Create and verify an encrypted snapshot without publishing plaintext."""
    key = _decode_recovery_key(recovery_key)
    source = Path(source_path).expanduser().resolve(strict=True)
    destination = Path(archive_path).expanduser().resolve(strict=False)
    if not source.is_file():
        raise ValueError("SQLite source must be a regular file")
    if source == destination:
        raise ValueError("SQLite source and archive must be different files")
    source_bytes = source.stat().st_size
    wal_path = source.with_name(source.name + "-wal")
    if wal_path.is_file():
        source_bytes += wal_path.stat().st_size
    _destination_preflight(destination, source_bytes + _HEADER_LIMIT + _TAG_BYTES + 4 + len(_MAGIC))

    with tempfile.TemporaryDirectory(prefix="glafira-backup-") as private_dir:
        snapshot_path = Path(private_dir) / "snapshot.sqlite3"
        snapshot: SQLiteSnapshot = create_sqlite_backup(source, snapshot_path)
        nonce = secrets.token_bytes(_NONCE_BYTES)
        header = {
            "cipher": _CIPHER,
            "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
            "format_version": _FORMAT_VERSION,
            "nonce": nonce.hex(),
            "plaintext_sha256": snapshot.sha256,
            "plaintext_size_bytes": snapshot.size_bytes,
            "schema_version": snapshot.schema_version,
        }
        header_bytes = _canonical_header(header)
        if len(header_bytes) > _HEADER_LIMIT:
            raise ValueError("encrypted backup metadata exceeds the format limit")
        raw_length = struct.pack(">I", len(header_bytes))
        aad = _MAGIC + raw_length + header_bytes
        descriptor, temporary_name = tempfile.mkstemp(
            prefix=f".{destination.name}.", suffix=".encrypted-tmp", dir=destination.parent
        )
        os.close(descriptor)
        temporary = Path(temporary_name)
        try:
            encryptor = Cipher(algorithms.AES(key), modes.GCM(nonce)).encryptor()
            encryptor.authenticate_additional_data(aad)
            with temporary.open("wb") as output, snapshot_path.open("rb") as source_stream:
                output.write(aad)
                while True:
                    chunk = source_stream.read(_CHUNK_SIZE)
                    if not chunk:
                        break
                    encrypted = encryptor.update(chunk)
                    if encrypted:
                        output.write(encrypted)
                final = encryptor.finalize()
                if final:
                    output.write(final)
                output.write(encryptor.tag)
                output.flush()
                os.fsync(output.fileno())

            # Verify the completed ciphertext and its SQLite payload before publication.
            verify_path = Path(private_dir) / "verified.sqlite3"
            verified_header, digest = _decrypt_to_file(temporary, verify_path, recovery_key)
            _verify_sqlite(verify_path, int(verified_header["schema_version"]))
            if digest != snapshot.sha256:
                raise ValueError("encrypted backup verification failed")
            _publish_no_replace(temporary, destination)
        finally:
            temporary.unlink(missing_ok=True)

    return EncryptedBackup(
        path=destination,
        format_version=_FORMAT_VERSION,
        schema_version=snapshot.schema_version,
        plaintext_size_bytes=snapshot.size_bytes,
        archive_size_bytes=destination.stat().st_size,
        plaintext_sha256=snapshot.sha256,
        cipher=_CIPHER,
    )


def restore_encrypted_backup(
    archive_path: str | Path, destination_path: str | Path, recovery_key: str
) -> SQLiteSnapshot:
    """Authenticate and restore an archive to a new SQLite path."""
    _decode_recovery_key(recovery_key)
    archive = Path(archive_path).expanduser().resolve(strict=True)
    destination = Path(destination_path).expanduser().resolve(strict=False)
    if not archive.is_file():
        raise ValueError("encrypted backup archive must be a regular file")
    if archive == destination:
        raise ValueError("archive and restore destination must be different files")
    _destination_preflight(destination, archive.stat().st_size)
    with tempfile.TemporaryDirectory(prefix="glafira-restore-") as private_dir:
        plaintext = Path(private_dir) / "restored.sqlite3"
        header, digest = _decrypt_to_file(archive, plaintext, recovery_key)
        _verify_sqlite(plaintext, int(header["schema_version"]))
        _publish_no_replace(plaintext, destination)
    return SQLiteSnapshot(
        path=destination,
        schema_version=int(header["schema_version"]),
        size_bytes=destination.stat().st_size,
        sha256=digest,
    )


def rotate_recovery_key(
    archive_path: str | Path,
    old_recovery_key: str,
    new_archive_path: str | Path,
    new_recovery_key: str,
) -> EncryptedBackup:
    """Re-encrypt an archive under a new owner-held key without exposing plaintext."""
    _decode_recovery_key(old_recovery_key)
    _decode_recovery_key(new_recovery_key)
    archive = Path(archive_path).expanduser().resolve(strict=True)
    destination = Path(new_archive_path).expanduser().resolve(strict=False)
    if archive == destination:
        raise ValueError("key rotation must write a separate archive")
    _destination_preflight(destination, archive.stat().st_size)
    with tempfile.TemporaryDirectory(prefix="glafira-key-rotation-") as private_dir:
        plaintext = Path(private_dir) / "rotated.sqlite3"
        header, _ = _decrypt_to_file(archive, plaintext, old_recovery_key)
        _verify_sqlite(plaintext, int(header["schema_version"]))
        return create_encrypted_backup(plaintext, destination, new_recovery_key)
