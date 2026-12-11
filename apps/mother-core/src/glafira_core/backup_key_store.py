"""Windows CurrentUser DPAPI storage for Core Lite backup recovery keys.

The DPAPI blob is stored under data_dir/security, never in the backup directory.
The one-time key returned by create() is the only owner-visible plaintext copy.
"""
from __future__ import annotations

import ctypes
import hmac
import json
import os
import re
import stat
import struct
import tempfile
from pathlib import Path
from typing import Sequence

from .encrypted_backup import _decode_recovery_key, generate_recovery_key

_MAGIC = b"GLAFIRA-KEYSTORE\x00"
_FORMAT_VERSION = 1
_MAX_STORE_BYTES = 64 * 1024
_DPAPI_ENTROPY = b"GLAFIRA-CORE-LITE-BACKUP-KEYSTORE-v1"
_ARCHIVE_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")


class RecoveryKeyStoreError(RuntimeError):
    """A protected recovery-key store could not be safely used."""


def _dpapi_protect(plaintext: bytes) -> bytes:
    """Protect bytes for the current Windows user with application entropy."""
    if os.name != "nt":
        raise OSError("Windows DPAPI is required for recovery-key persistence")
    from ctypes import wintypes

    class DataBlob(ctypes.Structure):
        _fields_ = [
            ("cbData", wintypes.DWORD),
            ("pbData", ctypes.POINTER(ctypes.c_ubyte)),
        ]

    crypt32 = ctypes.WinDLL("crypt32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    protect = crypt32.CryptProtectData
    protect.argtypes = [
        ctypes.POINTER(DataBlob), wintypes.LPCWSTR, ctypes.POINTER(DataBlob),
        ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(DataBlob),
    ]
    protect.restype = wintypes.BOOL
    local_free = kernel32.LocalFree
    local_free.argtypes = [ctypes.c_void_p]
    local_free.restype = ctypes.c_void_p

    plaintext_buffer = (ctypes.c_ubyte * len(plaintext)).from_buffer_copy(plaintext)
    entropy_buffer = (ctypes.c_ubyte * len(_DPAPI_ENTROPY)).from_buffer_copy(_DPAPI_ENTROPY)
    input_blob = DataBlob(len(plaintext), ctypes.cast(plaintext_buffer, ctypes.POINTER(ctypes.c_ubyte)))
    entropy_blob = DataBlob(len(_DPAPI_ENTROPY), ctypes.cast(entropy_buffer, ctypes.POINTER(ctypes.c_ubyte)))
    output_blob = DataBlob()
    if not protect(
        ctypes.byref(input_blob),
        "GLAFIRA Core Lite backup recovery key store",
        ctypes.byref(entropy_blob),
        None,
        None,
        0x1,  # CRYPTPROTECT_UI_FORBIDDEN; CurrentUser is the default scope.
        ctypes.byref(output_blob),
    ):
        raise OSError(ctypes.get_last_error(), "Windows DPAPI protection failed")
    try:
        return ctypes.string_at(output_blob.pbData, output_blob.cbData)
    finally:
        local_free(ctypes.cast(output_blob.pbData, ctypes.c_void_p))


def _dpapi_unprotect(ciphertext: bytes) -> bytes:
    """Unprotect bytes only for the Windows user profile that protected them."""
    if os.name != "nt":
        raise OSError("Windows DPAPI is required for recovery-key persistence")
    from ctypes import wintypes

    class DataBlob(ctypes.Structure):
        _fields_ = [
            ("cbData", wintypes.DWORD),
            ("pbData", ctypes.POINTER(ctypes.c_ubyte)),
        ]

    crypt32 = ctypes.WinDLL("crypt32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    unprotect = crypt32.CryptUnprotectData
    unprotect.argtypes = [
        ctypes.POINTER(DataBlob), ctypes.POINTER(wintypes.LPWSTR),
        ctypes.POINTER(DataBlob), ctypes.c_void_p, ctypes.c_void_p,
        wintypes.DWORD, ctypes.POINTER(DataBlob),
    ]
    unprotect.restype = wintypes.BOOL
    local_free = kernel32.LocalFree
    local_free.argtypes = [ctypes.c_void_p]
    local_free.restype = ctypes.c_void_p

    ciphertext_buffer = (ctypes.c_ubyte * len(ciphertext)).from_buffer_copy(ciphertext)
    entropy_buffer = (ctypes.c_ubyte * len(_DPAPI_ENTROPY)).from_buffer_copy(_DPAPI_ENTROPY)
    input_blob = DataBlob(len(ciphertext), ctypes.cast(ciphertext_buffer, ctypes.POINTER(ctypes.c_ubyte)))
    entropy_blob = DataBlob(len(_DPAPI_ENTROPY), ctypes.cast(entropy_buffer, ctypes.POINTER(ctypes.c_ubyte)))
    output_blob = DataBlob()
    description = wintypes.LPWSTR()
    if not unprotect(
        ctypes.byref(input_blob),
        ctypes.byref(description),
        ctypes.byref(entropy_blob),
        None,
        None,
        0x1,  # CRYPTPROTECT_UI_FORBIDDEN
        ctypes.byref(output_blob),
    ):
        raise OSError(ctypes.get_last_error(), "Windows DPAPI unprotection failed")
    try:
        return ctypes.string_at(output_blob.pbData, output_blob.cbData)
    finally:
        local_free(ctypes.cast(output_blob.pbData, ctypes.c_void_p))
        if description:
            local_free(ctypes.cast(description, ctypes.c_void_p))


class BackupRecoveryKeyStore:
    """Persist a current and optional pending recovery key in a DPAPI blob."""

    def __init__(self, data_dir: str | Path) -> None:
        self.data_dir = Path(data_dir).expanduser().absolute()
        self.security_dir = self.data_dir / "security"
        self.path = self.security_dir / "backup-recovery-key.dpapi"
        self.backup_dir = self.data_dir / "backups"
        if self.path.parent == self.backup_dir:
            raise ValueError("recovery keys must be stored separately from backups")

    @staticmethod
    def _reject_reparse_components(path: Path) -> None:
        """Reject symlinks and Windows reparse points in every existing path component."""
        absolute = path.absolute()
        components = list(reversed((absolute, *absolute.parents)))
        for component in components:
            try:
                metadata = component.lstat()
            except FileNotFoundError:
                continue
            attributes = int(getattr(metadata, "st_file_attributes", 0))
            is_reparse_point = bool(attributes & 0x400)
            if stat.S_ISLNK(metadata.st_mode) or is_reparse_point:
                raise RecoveryKeyStoreError("Recovery-key store path is not trusted")

    def _ensure_directory(self) -> None:
        if os.name != "nt":
            raise OSError("Windows DPAPI is required for recovery-key persistence")
        self._reject_reparse_components(self.data_dir)
        self.security_dir.mkdir(parents=True, exist_ok=True)
        self._reject_reparse_components(self.security_dir)
        if not self.security_dir.is_dir():
            raise RecoveryKeyStoreError("Recovery-key store directory is not trusted")
        if self.path.is_symlink():
            raise RecoveryKeyStoreError("Recovery-key store file is not trusted")

    @staticmethod
    def _encode_payload(current_key: str, pending_key: str | None) -> bytes:
        _decode_recovery_key(current_key)
        if pending_key is not None:
            _decode_recovery_key(pending_key)
        payload = {
            "format_version": _FORMAT_VERSION,
            "current_key": current_key,
            "pending_key": pending_key,
        }
        return json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("ascii")

    @staticmethod
    def _decode_payload(plaintext: bytes) -> dict[str, str | None]:
        if len(plaintext) > 4096:
            raise RecoveryKeyStoreError("Protected recovery-key payload is too large")
        try:
            payload = json.loads(plaintext.decode("ascii"))
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            raise RecoveryKeyStoreError("Protected recovery-key payload is invalid") from error
        if (
            not isinstance(payload, dict)
            or set(payload) != {"format_version", "current_key", "pending_key"}
            or payload["format_version"] != _FORMAT_VERSION
            or not isinstance(payload["current_key"], str)
            or (
                payload["pending_key"] is not None
                and not isinstance(payload["pending_key"], str)
            )
        ):
            raise RecoveryKeyStoreError("Protected recovery-key payload version is unsupported")
        try:
            _decode_recovery_key(payload["current_key"])
            if payload["pending_key"] is not None:
                _decode_recovery_key(payload["pending_key"])
        except ValueError as error:
            raise RecoveryKeyStoreError("Protected recovery-key material is invalid") from error
        return payload

    def _read_payload(self) -> dict[str, str | None] | None:
        self._ensure_directory()
        if not self.path.exists():
            return None
        if self.path.is_symlink() or not self.path.is_file():
            raise RecoveryKeyStoreError("Recovery-key store file is not trusted")
        try:
            with self.path.open("rb") as stream:
                raw = stream.read(_MAX_STORE_BYTES + 1)
        except OSError as error:
            raise RecoveryKeyStoreError("Recovery-key store cannot be read") from error
        if len(raw) < len(_MAGIC) + 5 or len(raw) > _MAX_STORE_BYTES:
            raise RecoveryKeyStoreError("Recovery-key store size is invalid")
        if not raw.startswith(_MAGIC):
            raise RecoveryKeyStoreError("Recovery-key store format is invalid")
        version_offset = len(_MAGIC)
        version = raw[version_offset]
        protected_length = struct.unpack(">I", raw[version_offset + 1:version_offset + 5])[0]
        protected = raw[version_offset + 5:]
        if version != _FORMAT_VERSION or protected_length != len(protected) or not protected:
            raise RecoveryKeyStoreError("Recovery-key store version or length is invalid")
        try:
            plaintext = _dpapi_unprotect(protected)
        except OSError as error:
            raise RecoveryKeyStoreError("Recovery-key store cannot be opened by this Windows user") from error
        return self._decode_payload(plaintext)

    def _pack_store(self, payload: dict[str, str | None]) -> bytes:
        plaintext = self._encode_payload(
            str(payload["current_key"]),
            payload["pending_key"] if isinstance(payload["pending_key"], str) else None,
        )
        try:
            protected = _dpapi_protect(plaintext)
        except OSError as error:
            raise RecoveryKeyStoreError("Windows DPAPI could not protect recovery material") from error
        if not protected or len(protected) > _MAX_STORE_BYTES:
            raise RecoveryKeyStoreError("Protected recovery-key store size is invalid")
        return _MAGIC + bytes([_FORMAT_VERSION]) + struct.pack(">I", len(protected)) + protected

    def _write_payload(self, payload: dict[str, str | None], *, create: bool = False) -> None:
        self._ensure_directory()
        packed = self._pack_store(payload)
        descriptor, temporary_name = tempfile.mkstemp(
            prefix=".backup-key-", suffix=".tmp", dir=self.security_dir
        )
        temporary = Path(temporary_name)
        try:
            with os.fdopen(descriptor, "wb") as output:
                output.write(packed)
                output.flush()
                os.fsync(output.fileno())
            if create:
                # Hard-link publication is atomic and fails if a key store already exists.
                os.link(temporary, self.path)
                temporary.unlink()
            else:
                os.replace(temporary, self.path)
            try:
                directory_fd = os.open(self.security_dir, os.O_RDONLY)
            except OSError:
                return
            try:
                os.fsync(directory_fd)
            except OSError:
                pass
            finally:
                os.close(directory_fd)
        except FileExistsError:
            raise
        except OSError as error:
            raise RecoveryKeyStoreError("Recovery-key store update failed") from error
        finally:
            temporary.unlink(missing_ok=True)

    def create(self) -> str:
        """Create a protected key and return its plaintext exactly once."""
        self._ensure_directory()
        if self.path.exists():
            raise FileExistsError("A recovery key is already configured")
        key = generate_recovery_key()
        self._write_payload({"current_key": key, "pending_key": None}, create=True)
        return key

    def load_current_key(self) -> str | None:
        payload = self._read_payload()
        return None if payload is None else str(payload["current_key"])

    def load_rotation_keys(self) -> tuple[str, str | None]:
        """Internal-only access for a rotation coordinator; never expose in status."""
        payload = self._read_payload()
        if payload is None:
            raise FileNotFoundError("No recovery key is configured")
        current = str(payload["current_key"])
        pending = payload["pending_key"]
        return current, pending if isinstance(pending, str) else None

    def status(self) -> dict[str, bool]:
        payload = self._read_payload()
        return {
            "configured": payload is not None,
            "rotation_pending": bool(payload and payload["pending_key"] is not None),
        }

    def begin_rotation(self, new_key: str) -> None:
        _decode_recovery_key(new_key)
        payload = self._read_payload()
        if payload is None:
            raise FileNotFoundError("No recovery key is configured")
        if payload["pending_key"] is not None:
            raise RecoveryKeyStoreError("A recovery-key rotation is already pending")
        if hmac.compare_digest(str(payload["current_key"]), new_key):
            raise ValueError("New recovery key must differ from the current key")
        payload["pending_key"] = new_key
        self._write_payload(payload)

    def commit_rotation(
        self, expected_pending_key: str, verified_archive_ids: Sequence[str]
    ) -> None:
        _decode_recovery_key(expected_pending_key)
        if (
            not isinstance(verified_archive_ids, Sequence)
            or isinstance(verified_archive_ids, (str, bytes))
            or not verified_archive_ids
            or any(
                not isinstance(archive_id, str) or not _ARCHIVE_ID_RE.fullmatch(archive_id)
                for archive_id in verified_archive_ids
            )
            or len(set(verified_archive_ids)) != len(verified_archive_ids)
        ):
            raise ValueError("At least one unique verified archive identifier is required")
        payload = self._read_payload()
        if payload is None or payload["pending_key"] is None:
            raise RecoveryKeyStoreError("No recovery-key rotation is pending")
        if not hmac.compare_digest(str(payload["pending_key"]), expected_pending_key):
            raise RecoveryKeyStoreError("Pending recovery key does not match")
        payload["current_key"] = payload["pending_key"]
        payload["pending_key"] = None
        self._write_payload(payload)

    def abort_rotation(self, expected_pending_key: str) -> None:
        _decode_recovery_key(expected_pending_key)
        payload = self._read_payload()
        if payload is None or payload["pending_key"] is None:
            raise RecoveryKeyStoreError("No recovery-key rotation is pending")
        if not hmac.compare_digest(str(payload["pending_key"]), expected_pending_key):
            raise RecoveryKeyStoreError("Pending recovery key does not match")
        payload["pending_key"] = None
        self._write_payload(payload)
