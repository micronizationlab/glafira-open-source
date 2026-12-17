"""Validation and secure-storage primitives for owner-supplied local Bridge TLS.

This module performs no key generation, network access, or logging. It owns
bounded secure storage; the caller orchestrates lifecycle transitions.
"""
from __future__ import annotations

import hashlib
import csv
import ipaddress
import json
import os
import re
import secrets
import stat
import subprocess
import threading
from functools import wraps
from dataclasses import dataclass
from datetime import datetime, timezone

from cryptography import x509
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.serialization import load_pem_private_key


_MAX_CERTIFICATE_BYTES = 256 * 1024
_MAX_PRIVATE_KEY_BYTES = 256 * 1024


def _serialized(method):
    """Serialize lifecycle operations on one store instance, including nested calls."""
    @wraps(method)
    def guarded(self, *args, **kwargs):
        with self._lock:
            return method(self, *args, **kwargs)
    return guarded


class BridgeCertificateMismatchError(ValueError):
    """The staged generation differs from the certificate loaded by the listener."""


@dataclass(frozen=True, slots=True)
class ValidatedCertificate:
    """Non-secret metadata for a validated certificate/key pair."""

    sha256_fingerprint: str
    not_valid_before: datetime
    not_valid_after: datetime
    subject: str


@dataclass(frozen=True, slots=True)
class StagedCertificate:
    """Opaque generation identifier and non-secret validation metadata."""

    generation: str
    metadata: ValidatedCertificate


def validate_certificate_pair(
    certificate_pem: bytes,
    private_key_pem: bytes,
    bind_host: str,
    *,
    now: datetime | None = None,
) -> ValidatedCertificate:
    """Validate owner-supplied PEM, key correspondence, validity and SAN.

    The private key is never returned, persisted, or included in an exception.
    SAN matching is exact: no CN fallback and no wildcard expansion.
    """
    if not isinstance(certificate_pem, bytes) or not certificate_pem:
        raise ValueError("TLS certificate PEM is required")
    if not isinstance(private_key_pem, bytes) or not private_key_pem:
        raise ValueError("TLS private-key PEM is required")
    if len(certificate_pem) > _MAX_CERTIFICATE_BYTES:
        raise ValueError("TLS certificate PEM exceeds the size limit")
    if len(private_key_pem) > _MAX_PRIVATE_KEY_BYTES:
        raise ValueError("TLS private-key PEM exceeds the size limit")
    if not isinstance(bind_host, str) or not bind_host or bind_host.strip() != bind_host:
        raise ValueError("Bridge bind host is invalid")

    try:
        certificate = x509.load_pem_x509_certificate(certificate_pem)
        private_key = load_pem_private_key(private_key_pem, password=None)
        certificate_public_key = certificate.public_key().public_bytes(
            serialization.Encoding.DER,
            serialization.PublicFormat.SubjectPublicKeyInfo,
        )
        private_public_key = private_key.public_key().public_bytes(
            serialization.Encoding.DER,
            serialization.PublicFormat.SubjectPublicKeyInfo,
        )
        san = certificate.extensions.get_extension_for_class(
            x509.SubjectAlternativeName
        ).value
    except (ValueError, TypeError, x509.ExtensionNotFound) as error:
        raise ValueError("TLS certificate/private-key PEM is invalid") from error

    if certificate_public_key != private_public_key:
        raise ValueError("TLS certificate and private key do not match")

    current_time = now or datetime.now(timezone.utc)
    if current_time.tzinfo is None or current_time.utcoffset() is None:
        raise ValueError("TLS validation time must be timezone-aware")
    current_time = current_time.astimezone(timezone.utc)
    not_before = certificate.not_valid_before_utc
    not_after = certificate.not_valid_after_utc
    if not_before > current_time or not_after <= current_time:
        raise ValueError("TLS certificate is outside its validity period")

    try:
        address = ipaddress.ip_address(bind_host)
    except ValueError:
        try:
            dns_names = san.get_values_for_type(x509.DNSName)
        except Exception as error:
            raise ValueError("TLS certificate SAN is invalid") from error
        if bind_host.lower() not in {name.lower() for name in dns_names}:
            raise ValueError("TLS certificate SAN does not cover the Bridge bind host")
    else:
        if address not in san.get_values_for_type(x509.IPAddress):
            raise ValueError("TLS certificate SAN does not cover the Bridge bind host")

    return ValidatedCertificate(
        sha256_fingerprint=hashlib.sha256(certificate.public_bytes(
            serialization.Encoding.DER
        )).hexdigest(),
        not_valid_before=not_before,
        not_valid_after=not_after,
        subject=certificate.subject.rfc4514_string(),
    )


class BridgeCertificateStore:
    """Generation-based certificate store with an atomic active-manifest switch.

    Previous generations are retained so the caller can roll back if the
    supervised Core restart or listener readiness check fails.
    """

    def __init__(self, data_dir, *, _key_protector=None, _key_verifier=None):
        from pathlib import Path

        self.root = Path(data_dir) / "bridge-tls"
        self._lock = threading.RLock()
        self._key_protector = (
            _key_protector if _key_protector is not None
            else self._protect_private_key_with_windows_efs
        )
        # An injected protector is a test/platform seam; its verifier must be
        # injected too, or explicitly bypassed for tests using a no-op protector.
        self._key_verifier = (
            _key_verifier if _key_verifier is not None
            else (lambda _descriptor: None) if _key_protector is not None
            else self._verify_open_key_file_is_encrypted
        )

    @staticmethod
    def _protect_private_key_with_windows_efs(path) -> None:
        """Encrypt a key file in place with the current Windows user's EFS key."""
        import ctypes

        if os.name != "nt":
            raise ValueError("Windows EFS is required for Bridge TLS private-key storage")
        BridgeCertificateStore._reject_reparse(path)
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        get_attributes = kernel32.GetFileAttributesW
        get_attributes.argtypes = [ctypes.c_wchar_p]
        get_attributes.restype = ctypes.c_uint32
        invalid_attributes = 0xFFFFFFFF
        encrypted_attribute = 0x4000

        attributes = get_attributes(str(path))
        if attributes == invalid_attributes:
            raise ValueError("Bridge TLS private-key protection state is unavailable")
        if attributes & encrypted_attribute:
            return

        advapi32 = ctypes.WinDLL("advapi32", use_last_error=True)
        encrypt_file = advapi32.EncryptFileW
        encrypt_file.argtypes = [ctypes.c_wchar_p]
        encrypt_file.restype = ctypes.c_int
        if not encrypt_file(str(path)):
            raise ValueError("Windows EFS could not protect the Bridge TLS private key")

        attributes = get_attributes(str(path))
        if attributes == invalid_attributes or not attributes & encrypted_attribute:
            raise ValueError("Windows EFS protection of the Bridge TLS private key could not be verified")
        BridgeCertificateStore._reject_reparse(path)

    @staticmethod
    def _verify_open_key_file_is_encrypted(descriptor) -> None:
        """Fail closed unless the opened file handle is EFS-encrypted and not a reparse point."""
        if os.name != "nt":
            return
        try:
            attributes = os.fstat(descriptor).st_file_attributes
        except (AttributeError, OSError) as error:
            raise ValueError("Bridge TLS private-key encryption state could not be verified") from error
        if attributes & 0x400:
            raise ValueError("Bridge TLS private-key file must not be a reparse point")
        if not attributes & 0x4000:
            raise ValueError("Bridge TLS private-key file is not encrypted with Windows EFS")

    def _ensure_private_key_protected(self, path) -> None:
        """Idempotently protect legacy material before any caller reads it."""
        self._reject_reparse(path)
        try:
            metadata = path.lstat()
        except OSError as error:
            raise ValueError("Bridge TLS private-key file is unavailable") from error
        if not stat.S_ISREG(metadata.st_mode) or metadata.st_nlink != 1:
            raise ValueError("Bridge TLS private-key file must be a private regular file")
        try:
            self._key_protector(path)
        except ValueError:
            raise
        except Exception as error:
            raise ValueError("Bridge TLS private-key protection failed") from error
        self._reject_reparse(path)
        if not path.is_file():
            raise ValueError("Bridge TLS private-key file is unavailable")

    @_serialized
    def protect_generation_key_path(self, path) -> None:
        """Protect a managed generation key before startup config reads it."""
        from pathlib import Path

        self._secure_directory()
        key_path = Path(path)
        generation = key_path.parent.name
        _, expected_key_path = self._generation_paths(generation)
        try:
            same_file = os.path.samefile(key_path, expected_key_path)
        except OSError as error:
            raise ValueError("Bridge TLS key path is not a managed generation") from error
        if not same_file:
            raise ValueError("Bridge TLS key path is not a managed generation")
        self._ensure_private_key_protected(expected_key_path)

    @staticmethod
    def _reject_reparse(path) -> None:
        try:
            metadata = path.lstat()
        except OSError as error:
            raise ValueError("Bridge TLS storage path is unavailable") from error
        attributes = getattr(metadata, "st_file_attributes", 0)
        if stat.S_ISLNK(metadata.st_mode) or attributes & 0x400:
            raise ValueError("Bridge TLS storage must not contain links or reparse points")

    def _secure_directory(self) -> None:
        # Inspect the existing path chain before creating anything. Calling
        # mkdir(parents=True) first would follow a redirected ancestor and
        # create directories outside the intended Core data tree.
        missing = []
        cursor = self.root
        while not cursor.exists() and not cursor.is_symlink():
            missing.append(cursor)
            parent = cursor.parent
            if parent == cursor:
                break
            cursor = parent

        for component in (cursor, *cursor.parents):
            self._reject_reparse(component)
            if not component.is_dir():
                raise ValueError("Bridge TLS storage ancestor is not a directory")

        for component in reversed(missing):
            self._reject_reparse(component.parent)
            component.mkdir(mode=0o700, exist_ok=True)
            self._reject_reparse(component)
            if not component.is_dir():
                raise ValueError("Bridge TLS storage path is not a directory")

        self._reject_reparse(self.root)
        if not self.root.is_dir():
            raise ValueError("Bridge TLS storage path is not a directory")
        if os.name == "nt":
            self._apply_windows_acl(self.root, directory=True)
        else:
            os.chmod(self.root, 0o700)

    @staticmethod
    def _apply_windows_acl(path, *, directory: bool) -> None:
        import os
        from pathlib import Path

        system_root = os.environ.get("SystemRoot", r"C:\\Windows")
        system32 = Path(system_root) / "System32"
        whoami = system32 / "whoami.exe"
        icacls = system32 / "icacls.exe"
        if not whoami.is_file() or not icacls.is_file():
            raise ValueError("Windows ACL tools are unavailable; refusing Bridge TLS storage")
        try:
            identity = subprocess.run(
                [str(whoami), "/user", "/fo", "csv", "/nh"],
                check=True, capture_output=True, text=True, timeout=5,
            )
            row = next(csv.reader(identity.stdout.splitlines()))
            sid = row[-1].strip()
        except (OSError, subprocess.SubprocessError, StopIteration, csv.Error) as error:
            raise ValueError("Cannot determine the current Windows owner SID") from error
        if not re.fullmatch(r"S-1-(?:[0-9]+-){1,14}[0-9]+", sid):
            raise ValueError("Current Windows owner SID is invalid")
        rights = "(OI)(CI)F" if directory else "F"
        try:
            subprocess.run(
                [
                    str(icacls), str(path), "/inheritance:r", "/grant:r",
                    f"*{sid}:{rights}", f"*S-1-5-18:{rights}",
                ],
                check=True, capture_output=True, text=True, timeout=10,
            )
        except (OSError, subprocess.SubprocessError) as error:
            raise ValueError("Cannot apply restrictive Windows Bridge TLS ACLs") from error

    def _atomic_manifest(
        self,
        generation: str | None,
        bind_host: str | None = None,
        bind_port: int | None = None,
    ) -> None:
        if generation is None:
            if bind_host is not None or bind_port is not None:
                raise ValueError("Disabled Bridge TLS manifest cannot contain an endpoint")
        else:
            if (
                not isinstance(generation, str)
                or not re.fullmatch(r"[0-9a-f]{32}", generation)
                or not isinstance(bind_host, str)
                or not isinstance(bind_port, int)
                or isinstance(bind_port, bool)
                or not 1 <= bind_port <= 65535
            ):
                raise ValueError("Bridge TLS manifest configuration is invalid")
            try:
                address = ipaddress.ip_address(bind_host)
            except ValueError as error:
                raise ValueError("Bridge TLS manifest bind host is invalid") from error
            if (
                not isinstance(address, ipaddress.IPv4Address)
                or address.is_loopback
                or address.is_unspecified
                or address.is_multicast
                or str(address) != bind_host
            ):
                raise ValueError("Bridge TLS manifest bind host is invalid")
        self._secure_directory()
        manifest = self.root / "active.json"
        temporary = self.root / f".active-{secrets.token_hex(12)}.tmp"
        payload = json.dumps(
            {"generation": generation, "bind_host": bind_host, "bind_port": bind_port},
            separators=(",", ":"),
        ).encode()
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
        if hasattr(os, "O_NOFOLLOW"):
            flags |= os.O_NOFOLLOW
        descriptor = os.open(temporary, flags, 0o600)
        try:
            with os.fdopen(descriptor, "wb", closefd=True) as stream:
                stream.write(payload)
                stream.flush()
                os.fsync(stream.fileno())
            if os.name == "nt":
                self._apply_windows_acl(temporary, directory=False)
            else:
                os.chmod(temporary, 0o600)
            os.replace(temporary, manifest)
        except Exception:
            try:
                temporary.unlink(missing_ok=True)
            finally:
                raise

    @_serialized
    def stage(
        self, certificate_pem: bytes, private_key_pem: bytes, bind_host: str,
        *, generation_id: str | None = None,
    ) -> StagedCertificate:
        """Write and validate an immutable generation without changing the active pair."""
        metadata = validate_certificate_pair(certificate_pem, private_key_pem, bind_host)
        self._secure_directory()
        generation = secrets.token_hex(16) if generation_id is None else generation_id
        if not isinstance(generation, str) or not re.fullmatch(r"[0-9a-f]{32}", generation):
            raise ValueError("Bridge TLS generation reference is invalid")
        staging = self.root / f".staging-{generation}"
        final = self.root / generation
        for candidate in (staging, final):
            try:
                candidate.lstat()
            except FileNotFoundError:
                continue
            self._reject_reparse(candidate)
            raise ValueError("Bridge TLS generation already exists")
        staging.mkdir(mode=0o700)
        try:
            self._reject_reparse(staging)
            if os.name == "nt":
                self._apply_windows_acl(staging, directory=True)
            else:
                os.chmod(staging, 0o700)
            certificate_path = staging / "certificate.pem"
            key_path = staging / "private-key.pem"
            for path, content, mode in (
                (certificate_path, certificate_pem, 0o600),
                (key_path, private_key_pem, 0o600),
            ):
                flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
                if hasattr(os, "O_NOFOLLOW"):
                    flags |= os.O_NOFOLLOW
                descriptor = os.open(path, flags, mode)
                os.close(descriptor)
                if os.name == "nt":
                    self._apply_windows_acl(path, directory=False)
                else:
                    os.chmod(path, mode)

                if path == key_path:
                    # Protect the empty file before opening the write handle.
                    self._key_protector(path)
                    descriptor = os.open(path, os.O_WRONLY)
                    try:
                        self._reject_reparse(path)
                        self._key_verifier(descriptor)
                    except Exception:
                        os.close(descriptor)
                        raise
                else:
                    descriptor = os.open(path, os.O_WRONLY)
                with os.fdopen(descriptor, "wb", closefd=True) as stream:
                    stream.write(content)
                    stream.flush()
                    os.fsync(stream.fileno())
                if os.name == "nt":
                    self._apply_windows_acl(path, directory=False)
                else:
                    os.chmod(path, mode)
            os.replace(staging, final)
            self._reject_reparse(final)
            return StagedCertificate(generation=generation, metadata=metadata)
        except Exception:
            import shutil
            shutil.rmtree(staging, ignore_errors=True)
            # If the directory rename succeeded but the final path validation
            # failed, remove the still-inactive generation as well.
            shutil.rmtree(final, ignore_errors=True)
            raise

    @_serialized
    def _generation_paths(self, generation: str):
        if not isinstance(generation, str) or not re.fullmatch(r"[0-9a-f]{32}", generation):
            raise ValueError("Bridge TLS generation reference is invalid")
        directory = self.root / generation
        try:
            self._reject_reparse(directory)
        except OSError as error:
            raise ValueError("Bridge TLS generation is unavailable") from error
        if not directory.is_dir():
            raise ValueError("Bridge TLS generation is unavailable")
        certificate = directory / "certificate.pem"
        private_key = directory / "private-key.pem"
        self._reject_reparse(certificate)
        self._reject_reparse(private_key)
        if not certificate.is_file() or not private_key.is_file():
            raise ValueError("Bridge TLS generation is incomplete")
        return certificate, private_key

    @_serialized
    def activate(
        self,
        generation: str,
        bind_host: str,
        bind_port: int,
        expected_sha256: str | None = None,
    ) -> ValidatedCertificate:
        """Atomically switch the active pointer to a previously staged generation."""
        self._secure_directory()
        certificate, private_key = self._generation_paths(generation)
        self._ensure_private_key_protected(private_key)
        try:
            certificate_pem = certificate.read_bytes()
            private_key_pem = private_key.read_bytes()
        except OSError as error:
            raise ValueError("Bridge TLS generation cannot be read") from error
        metadata = validate_certificate_pair(certificate_pem, private_key_pem, bind_host)
        if expected_sha256 is not None and metadata.sha256_fingerprint != expected_sha256:
            raise BridgeCertificateMismatchError(
                "Staged Bridge TLS generation differs from the listener certificate"
            )
        self._atomic_manifest(generation, bind_host, bind_port)
        return metadata

    @_serialized
    def provision(self, certificate_pem: bytes, private_key_pem: bytes, bind_host: str, bind_port: int):
        """Compatibility helper: stage and immediately activate a complete pair."""
        staged = self.stage(certificate_pem, private_key_pem, bind_host)
        try:
            self.activate(staged.generation, bind_host, bind_port)
        except Exception:
            import shutil
            shutil.rmtree(self.root / staged.generation, ignore_errors=True)
            raise
        return staged.metadata

    @_serialized
    def _read_manifest(self):
        self._secure_directory()
        manifest = self.root / "active.json"
        try:
            manifest.lstat()
        except FileNotFoundError:
            return None
        metadata = manifest.lstat()
        self._reject_reparse(manifest)
        if metadata.st_size > 1024 or metadata.st_nlink != 1:
            raise ValueError("Bridge TLS active manifest is not a private bounded file")
        try:
            flags = os.O_RDONLY
            if hasattr(os, "O_NOFOLLOW"):
                flags |= os.O_NOFOLLOW
            descriptor = os.open(manifest, flags)
            with os.fdopen(descriptor, "rb") as stream:
                payload = stream.read(1025)
            if len(payload) > 1024:
                raise ValueError("Bridge TLS active manifest exceeds its size limit")
            data = json.loads(payload.decode("utf-8"))
        except (OSError, ValueError, AttributeError) as error:
            raise ValueError("Bridge TLS active manifest is invalid") from error
        if not isinstance(data, dict) or set(data) != {"generation", "bind_host", "bind_port"}:
            raise ValueError("Bridge TLS active manifest schema is invalid")
        generation = data["generation"]
        bind_host = data["bind_host"]
        bind_port = data["bind_port"]
        if generation is None:
            if bind_host is not None or bind_port is not None:
                raise ValueError("Disabled Bridge TLS manifest is invalid")
            return {"generation": None, "bind_host": None, "bind_port": None}
        if not isinstance(generation, str) or not re.fullmatch(r"[0-9a-f]{32}", generation):
            raise ValueError("Bridge TLS generation reference is invalid")
        if not isinstance(bind_host, str) or not isinstance(bind_port, int) or isinstance(bind_port, bool):
            raise ValueError("Bridge TLS active endpoint is invalid")
        if not 1 <= bind_port <= 65535:
            raise ValueError("Bridge TLS active endpoint is invalid")
        try:
            address = ipaddress.ip_address(bind_host)
        except ValueError as error:
            raise ValueError("Bridge TLS active endpoint is invalid") from error
        if (
            not isinstance(address, ipaddress.IPv4Address)
            or address.is_loopback
            or address.is_unspecified
            or address.is_multicast
            or str(address) != bind_host
        ):
            raise ValueError("Bridge TLS active endpoint is invalid")
        return {"generation": generation, "bind_host": bind_host, "bind_port": bind_port}

    @_serialized
    def active_configuration(self):
        """Return the persisted generation and listener endpoint, if configured."""
        return self._read_manifest()

    @_serialized
    def active_pair(self):
        """Return active paths only after validating the manifest and generation."""
        data = self._read_manifest()
        if data is None or data["generation"] is None:
            return None
        generation = data["generation"]
        directory = self.root / generation
        try:
            self._reject_reparse(directory)
        except OSError as error:
            raise ValueError("Bridge TLS active generation is unavailable") from error
        if not directory.is_dir():
            raise ValueError("Bridge TLS active generation is unavailable")
        certificate = directory / "certificate.pem"
        private_key = directory / "private-key.pem"
        self._reject_reparse(certificate)
        self._reject_reparse(private_key)
        if not certificate.is_file() or not private_key.is_file():
            raise ValueError("Bridge TLS active generation is incomplete")
        self._ensure_private_key_protected(private_key)
        return certificate, private_key

    @_serialized
    def disable(self) -> None:
        """Atomically disable the active reference; retain generations for rollback."""
        self._atomic_manifest(None)

    @_serialized
    def active_generation(self) -> str | None:
        """Return the manifest generation even if its material is damaged or missing."""
        data = self._read_manifest()
        if data is None:
            return None
        return data["generation"]

    @staticmethod
    def _read_bounded_active_file(path, limit: int) -> bytes:
        """Read one protected generation file without following links or trusting its size."""
        flags = os.O_RDONLY | getattr(os, "O_BINARY", 0)
        if hasattr(os, "O_NOFOLLOW"):
            flags |= os.O_NOFOLLOW
        try:
            descriptor = os.open(path, flags)
            with os.fdopen(descriptor, "rb") as stream:
                metadata = os.fstat(stream.fileno())
                if (
                    not stat.S_ISREG(metadata.st_mode)
                    or metadata.st_nlink != 1
                    or metadata.st_size > limit
                    or getattr(metadata, "st_file_attributes", 0) & 0x400
                ):
                    raise ValueError("Bridge TLS active material is not a bounded private file")
                payload = stream.read(limit + 1)
        except OSError as error:
            raise ValueError("Bridge TLS active material cannot be read") from error
        if len(payload) > limit:
            raise ValueError("Bridge TLS active material exceeds its size limit")
        return payload

    @_serialized
    def active_certificate_metadata(self):
        """Return only validated, non-secret metadata for the active certificate."""
        configuration = self._read_manifest()
        if configuration is None or configuration["generation"] is None:
            return None
        generation = configuration["generation"]
        certificate, private_key = self._generation_paths(generation)
        self._ensure_private_key_protected(private_key)
        certificate_pem = self._read_bounded_active_file(
            certificate, _MAX_CERTIFICATE_BYTES
        )
        private_key_pem = self._read_bounded_active_file(
            private_key, _MAX_PRIVATE_KEY_BYTES
        )
        metadata = validate_certificate_pair(
            certificate_pem, private_key_pem, configuration["bind_host"]
        )
        return {
            "generation": generation,
            "metadata": metadata,
        }

    @_serialized
    def restore(
        self, generation: str | None, bind_host: str | None, bind_port: int | None
    ) -> ValidatedCertificate | None:
        """Restore a previously staged generation after a failed supervised restart.

        The generation is revalidated immediately before the atomic manifest
        switch. Passing None restores the disabled state.
        """
        if generation is None:
            self._atomic_manifest(None)
            return None
        certificate, private_key = self._generation_paths(generation)
        self._ensure_private_key_protected(private_key)
        try:
            certificate_pem = certificate.read_bytes()
            private_key_pem = private_key.read_bytes()
        except OSError as error:
            raise ValueError("Bridge TLS generation cannot be read") from error
        metadata = validate_certificate_pair(certificate_pem, private_key_pem, bind_host)
        self._atomic_manifest(generation, bind_host, bind_port)
        return metadata

    @_serialized
    def retire_generation(self, generation: str) -> None:
        """Remove an inactive generation after the replacement listener is ready.

        The active generation is never eligible for retirement. Callers must
        retain the previous generation until restart/readiness succeeds so a
        failed activation can still be rolled back.
        """
        if not isinstance(generation, str) or not re.fullmatch(r"[0-9a-f]{32}", generation):
            raise ValueError("Bridge TLS generation reference is invalid")
        if self.active_generation() == generation:
            raise ValueError("Cannot retire the active Bridge TLS generation")
        directory = self.root / generation
        try:
            directory.lstat()
        except FileNotFoundError:
            return
        self._reject_reparse(directory)
        if not directory.is_dir():
            raise ValueError("Bridge TLS generation path is not a directory")
        # Retirement must also clean up a disabled generation whose certificate
        # material is already missing or incomplete. Validate the parent before
        # inspecting children; never traverse a generation-directory symlink.
        for material in (directory / "certificate.pem", directory / "private-key.pem"):
            try:
                material.lstat()
            except FileNotFoundError:
                continue
            self._reject_reparse(material)
            if not material.is_file():
                raise ValueError("Bridge TLS generation material is not a regular file")
            material.unlink()
        directory.rmdir()


    @staticmethod
    def _validate_operation_id(operation_id: str) -> None:
        if not isinstance(operation_id, str) or not re.fullmatch(r"[0-9a-f]{32}", operation_id):
            raise ValueError("Bridge TLS operation reference is invalid")

    @_serialized
    def _saga_directory(self):
        self._secure_directory()
        directory = self.root / ".saga"
        self._reject_reparse(directory)
        if not directory.exists():
            directory.mkdir(mode=0o700)
        self._reject_reparse(directory)
        if not directory.is_dir():
            raise ValueError("Bridge TLS saga storage is not a directory")
        if os.name == "nt":
            self._apply_windows_acl(directory, directory=True)
        else:
            os.chmod(directory, 0o700)
        return directory

    @_serialized
    def write_operation_snapshot(self, operation_id: str, snapshot: dict) -> None:
        """Persist a bounded Core Lite recovery record; never store PEM or private-key bytes."""
        self._validate_operation_id(operation_id)
        if not isinstance(snapshot, dict):
            raise ValueError("Bridge TLS operation snapshot must be an object")
        allowed = {
            "operation_id", "action", "prior_manifest", "target_manifest",
            "bind_host", "bind_port", "certificate_sha256", "expected_sha256",
            "target_generation", "request_fingerprint",
        }
        if set(snapshot) - allowed or snapshot.get("operation_id") != operation_id:
            raise ValueError("Bridge TLS operation snapshot contains unsupported fields")
        if snapshot.get("action") not in {"stage", "activate", "disable", "retire"}:
            raise ValueError("Bridge TLS operation snapshot action is invalid")
        for key in ("prior_manifest", "target_manifest"):
            manifest = snapshot.get(key)
            if manifest is not None:
                if not isinstance(manifest, dict) or set(manifest) != {"generation", "bind_host", "bind_port"}:
                    raise ValueError("Bridge TLS operation snapshot manifest is invalid")
                generation = manifest["generation"]
                if generation is not None and (
                    not isinstance(generation, str) or not re.fullmatch(r"[0-9a-f]{32}", generation)
                ):
                    raise ValueError("Bridge TLS operation snapshot generation is invalid")
                if manifest["bind_host"] is not None and not isinstance(manifest["bind_host"], str):
                    raise ValueError("Bridge TLS operation snapshot host is invalid")
                if manifest["bind_port"] is not None and (
                    not isinstance(manifest["bind_port"], int) or isinstance(manifest["bind_port"], bool)
                ):
                    raise ValueError("Bridge TLS operation snapshot port is invalid")
        for key in ("certificate_sha256", "expected_sha256", "request_fingerprint"):
            value = snapshot.get(key)
            if value is not None and (
                not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{64}", value)
            ):
                raise ValueError("Bridge TLS operation snapshot fingerprint is invalid")
        target_generation = snapshot.get("target_generation")
        if target_generation is not None and (
            not isinstance(target_generation, str) or not re.fullmatch(r"[0-9a-f]{32}", target_generation)
        ):
            raise ValueError("Bridge TLS operation snapshot target is invalid")
        payload = json.dumps(snapshot, sort_keys=True, separators=(",", ":")).encode("utf-8")
        if len(payload) > 4096:
            raise ValueError("Bridge TLS operation snapshot exceeds its size limit")
        directory = self._saga_directory()
        path = directory / f"{operation_id}.json"
        self._reject_reparse(path)
        if path.exists():
            if path.read_bytes() == payload:
                return
            raise ValueError("Bridge TLS operation snapshot conflicts with an existing record")
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
        if hasattr(os, "O_NOFOLLOW"):
            flags |= os.O_NOFOLLOW
        descriptor = os.open(path, flags, 0o600)
        with os.fdopen(descriptor, "wb", closefd=True) as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        if os.name == "nt":
            self._apply_windows_acl(path, directory=False)
        else:
            os.chmod(path, 0o600)

    @_serialized
    def read_operation_snapshot(self, operation_id: str) -> dict | None:
        self._validate_operation_id(operation_id)
        directory = self._saga_directory()
        path = directory / f"{operation_id}.json"
        try:
            path.lstat()
        except FileNotFoundError:
            return None
        self._reject_reparse(path)
        if not path.is_file() or path.stat().st_size > 4096:
            raise ValueError("Bridge TLS operation snapshot is unavailable")
        snapshot = json.loads(path.read_text(encoding="utf-8"))
        allowed = {
            "operation_id", "action", "prior_manifest", "target_manifest",
            "bind_host", "bind_port", "certificate_sha256", "expected_sha256",
            "target_generation", "request_fingerprint",
        }
        if (
            not isinstance(snapshot, dict)
            or snapshot.get("operation_id") != operation_id
            or set(snapshot) - allowed
            or snapshot.get("action") not in {"stage", "activate", "disable", "retire"}
        ):
            raise ValueError("Bridge TLS operation snapshot is invalid")
        for key in ("certificate_sha256", "expected_sha256", "request_fingerprint"):
            value = snapshot.get(key)
            if value is not None and (
                not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{64}", value)
            ):
                raise ValueError("Bridge TLS operation snapshot fingerprint is invalid")
        return snapshot

    @_serialized
    def discard_operation_snapshot(self, operation_id: str) -> None:
        self._validate_operation_id(operation_id)
        directory = self._saga_directory()
        path = directory / f"{operation_id}.json"
        try:
            path.lstat()
        except FileNotFoundError:
            return
        self._reject_reparse(path)
        if not path.is_file():
            raise ValueError("Bridge TLS operation snapshot is not a regular file")
        path.unlink()

    @_serialized
    def inspect_staged_generation(self, generation: str, bind_host: str) -> StagedCertificate:
        certificate, private_key = self._generation_paths(generation)
        self._ensure_private_key_protected(private_key)
        metadata = validate_certificate_pair(certificate.read_bytes(), private_key.read_bytes(), bind_host)
        return StagedCertificate(generation=generation, metadata=metadata)

    @_serialized
    def generation_exists(self, generation: str) -> bool:
        if not isinstance(generation, str) or not re.fullmatch(r"[0-9a-f]{32}", generation):
            raise ValueError("Bridge TLS generation reference is invalid")
        path = self.root / generation
        try:
            path.lstat()
        except FileNotFoundError:
            return False
        self._reject_reparse(path)
        return path.is_dir()

    @_serialized
    def staging_exists(self, generation: str) -> bool:
        if not isinstance(generation, str) or not re.fullmatch(r"[0-9a-f]{32}", generation):
            raise ValueError("Bridge TLS generation reference is invalid")
        path = self.root / f".staging-{generation}"
        try:
            path.lstat()
        except FileNotFoundError:
            return False
        self._reject_reparse(path)
        return path.is_dir()

    @_serialized
    def discard_staged_generation(self, generation: str) -> None:
        """Delete only the exact inactive generation or staging directory named by the intent."""
        if not isinstance(generation, str) or not re.fullmatch(r"[0-9a-f]{32}", generation):
            raise ValueError("Bridge TLS generation reference is invalid")
        self._secure_directory()
        if self.active_generation() == generation:
            raise ValueError("Cannot discard the active Bridge TLS generation")
        for directory in (self.root / f".staging-{generation}", self.root / generation):
            try:
                directory.lstat()
            except FileNotFoundError:
                continue
            self._reject_reparse(directory)
            if not directory.is_dir():
                raise ValueError("Bridge TLS staging path is not a directory")
            for material in (directory / "certificate.pem", directory / "private-key.pem"):
                try:
                    material.lstat()
                except FileNotFoundError:
                    continue
                self._reject_reparse(material)
                if not material.is_file():
                    raise ValueError("Bridge TLS staging material is not a regular file")
                material.unlink()
            directory.rmdir()

    @_serialized
    def _quarantine_path(self, operation_id: str, generation: str):
        self._validate_operation_id(operation_id)
        if not isinstance(generation, str) or not re.fullmatch(r"[0-9a-f]{32}", generation):
            raise ValueError("Bridge TLS generation reference is invalid")
        return self.root / f".quarantine-{operation_id}-{generation}"

    @_serialized
    def quarantine_exists(self, operation_id: str, generation: str) -> bool:
        path = self._quarantine_path(operation_id, generation)
        try:
            path.lstat()
        except FileNotFoundError:
            return False
        self._reject_reparse(path)
        return path.is_dir()

    @_serialized
    def quarantine_generation(self, generation: str, operation_id: str) -> None:
        """Atomically move an inactive generation into an operation-scoped quarantine."""
        self._secure_directory()
        if self.active_generation() == generation:
            raise ValueError("Cannot retire the active Bridge TLS generation")
        source = self.root / generation
        quarantine = self._quarantine_path(operation_id, generation)
        try:
            source.lstat()
        except FileNotFoundError:
            if quarantine.exists():
                self._reject_reparse(quarantine)
                return
            raise ValueError("Bridge TLS generation is unavailable")
        self._reject_reparse(source)
        if not source.is_dir():
            raise ValueError("Bridge TLS generation path is not a directory")
        try:
            quarantine.lstat()
        except FileNotFoundError:
            pass
        else:
            self._reject_reparse(quarantine)
            raise ValueError("Bridge TLS quarantine already exists")
        for material in (source / "certificate.pem", source / "private-key.pem"):
            try:
                material.lstat()
            except FileNotFoundError:
                continue
            self._reject_reparse(material)
            if not material.is_file():
                raise ValueError("Bridge TLS generation material is not a regular file")
        os.replace(source, quarantine)
        self._reject_reparse(quarantine)

    @_serialized
    def purge_quarantined_generation(self, operation_id: str, generation: str) -> None:
        """Purge a quarantined generation only after its Audit completion event is committed."""
        self._secure_directory()
        quarantine = self._quarantine_path(operation_id, generation)
        try:
            quarantine.lstat()
        except FileNotFoundError:
            return
        self._reject_reparse(quarantine)
        if not quarantine.is_dir():
            raise ValueError("Bridge TLS quarantine is not a directory")
        for material in (quarantine / "certificate.pem", quarantine / "private-key.pem"):
            try:
                material.lstat()
            except FileNotFoundError:
                continue
            self._reject_reparse(material)
            if not material.is_file():
                raise ValueError("Bridge TLS quarantine material is not a regular file")
            material.unlink()
        quarantine.rmdir()

    @_serialized
    def restore_manifest_snapshot(self, operation_id: str, expected_current: dict | None) -> dict | None:
        """Restore the prior manifest only when the current manifest still matches this operation."""
        snapshot = self.read_operation_snapshot(operation_id)
        if snapshot is None:
            raise ValueError("Bridge TLS operation snapshot is missing")
        current = self.active_configuration()
        if current != expected_current:
            raise ValueError("Bridge TLS manifest changed before compensation")
        prior = snapshot.get("prior_manifest")
        if prior is None:
            manifest = self.root / "active.json"
            try:
                manifest.lstat()
            except FileNotFoundError:
                self.discard_operation_snapshot(operation_id)
                return None
            self._reject_reparse(manifest)
            if not manifest.is_file():
                raise ValueError("Bridge TLS manifest is not a regular file")
            manifest.unlink()
        elif prior.get("generation") is None:
            self._atomic_manifest(None)
        else:
            self.restore(prior["generation"], prior["bind_host"], prior["bind_port"])
        self.discard_operation_snapshot(operation_id)
        return self.active_configuration()
