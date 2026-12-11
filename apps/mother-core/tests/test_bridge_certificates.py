from __future__ import annotations

import ctypes

import tempfile
import unittest
from pathlib import Path
from datetime import datetime, timedelta, timezone

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, rsa
from cryptography.x509.oid import NameOID

from glafira_core.bridge_certificates import BridgeCertificateStore, validate_certificate_pair


class _TestKeyProtector:
    """Explicit no-op stand-in for transparent Windows EFS in unit tests."""

    def __call__(self, path: Path) -> None:
        if not path.is_file():
            raise AssertionError("key protector must receive an existing file")


def make_test_store(data_dir):
    return BridgeCertificateStore(data_dir, _key_protector=_TestKeyProtector())


def make_pair(
    *,
    host: str = "192.0.2.10",
    include_san: bool = True,
    not_before: datetime | None = None,
    not_after: datetime | None = None,
):
    key = ec.generate_private_key(ec.SECP256R1())
    now = datetime.now(timezone.utc)
    subject = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "Bridge test")])
    builder = (
        x509.CertificateBuilder()
        .subject_name(subject)
        .issuer_name(subject)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(not_before or now - timedelta(minutes=1))
        .not_valid_after(not_after or now + timedelta(days=1))
    )
    if include_san:
        try:
            san_name = x509.IPAddress(__import__("ipaddress").ip_address(host))
        except ValueError:
            san_name = x509.DNSName(host)
        builder = builder.add_extension(
            x509.SubjectAlternativeName([san_name]), critical=False
        )
    certificate = builder.sign(key, hashes.SHA256())
    return (
        certificate.public_bytes(serialization.Encoding.PEM),
        key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        ),
    )


class BridgeCertificateValidationTests(unittest.TestCase):
    def test_windows_efs_encrypts_plain_file_and_verifies_encrypted_attribute(self) -> None:
        import tempfile
        from pathlib import Path
        from unittest.mock import MagicMock, patch

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "private-key.pem"
            path.write_bytes(b"")
            kernel32 = MagicMock()
            kernel32.GetFileAttributesW.side_effect = [0x20, 0x4020]
            advapi32 = MagicMock()
            advapi32.EncryptFileW.return_value = 1
            with patch("glafira_core.bridge_certificates.os.name", "nt"):
                with patch("ctypes.WinDLL", create=True, side_effect=[kernel32, advapi32]):
                    BridgeCertificateStore._protect_private_key_with_windows_efs(path)
            advapi32.EncryptFileW.assert_called_once_with(str(path))
            self.assertEqual(kernel32.GetFileAttributesW.call_count, 2)

    def test_windows_efs_skips_already_encrypted_file(self) -> None:
        import tempfile
        from pathlib import Path
        from unittest.mock import MagicMock, patch

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "private-key.pem"
            path.write_bytes(b"encrypted by EFS")
            kernel32 = MagicMock()
            kernel32.GetFileAttributesW.return_value = 0x4020
            advapi32 = MagicMock()
            with patch("glafira_core.bridge_certificates.os.name", "nt"):
                with patch("ctypes.WinDLL", create=True, side_effect=[kernel32, advapi32]):
                    BridgeCertificateStore._protect_private_key_with_windows_efs(path)
            advapi32.EncryptFileW.assert_not_called()
            self.assertEqual(kernel32.GetFileAttributesW.call_count, 1)

    def test_windows_efs_failure_is_fail_closed(self) -> None:
        import tempfile
        from pathlib import Path
        from unittest.mock import MagicMock, patch

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "private-key.pem"
            path.write_bytes(b"")
            kernel32 = MagicMock()
            kernel32.GetFileAttributesW.return_value = 0x20
            advapi32 = MagicMock()
            advapi32.EncryptFileW.return_value = 0
            with patch("glafira_core.bridge_certificates.os.name", "nt"):
                with patch("ctypes.WinDLL", create=True, side_effect=[kernel32, advapi32]):
                    with self.assertRaisesRegex(ValueError, "could not protect"):
                        BridgeCertificateStore._protect_private_key_with_windows_efs(path)

    def test_open_key_descriptor_accepts_efs_encrypted_file_on_windows(self) -> None:
        from types import SimpleNamespace
        from unittest.mock import patch

        with (
            patch("glafira_core.bridge_certificates.os.name", "nt"),
            patch(
                "glafira_core.bridge_certificates.os.fstat",
                return_value=SimpleNamespace(st_file_attributes=0x4000),
            ),
        ):
            BridgeCertificateStore._verify_open_key_file_is_encrypted(123)

    def test_open_key_descriptor_rejects_unencrypted_file_on_windows(self) -> None:
        from types import SimpleNamespace
        from unittest.mock import patch

        with (
            patch("glafira_core.bridge_certificates.os.name", "nt"),
            patch(
                "glafira_core.bridge_certificates.os.fstat",
                return_value=SimpleNamespace(st_file_attributes=0x20),
            ),
        ):
            with self.assertRaisesRegex(ValueError, "not encrypted"):
                BridgeCertificateStore._verify_open_key_file_is_encrypted(123)

    def test_stage_protects_empty_key_file_before_writing_private_bytes(self) -> None:
        import tempfile
        from pathlib import Path

        certificate, private_key = make_pair()
        protected: list[Path] = []

        def protect(path: Path) -> None:
            self.assertEqual(path.read_bytes(), b"")
            protected.append(path)

        with tempfile.TemporaryDirectory() as directory:
            store = BridgeCertificateStore(Path(directory), _key_protector=protect)
            staged = store.stage(certificate, private_key, "192.0.2.10")
            key_path = store.root / staged.generation / "private-key.pem"
            self.assertEqual(len(protected), 1)
            self.assertEqual(protected[0].name, "private-key.pem")
            self.assertTrue(protected[0].parent.name.startswith(".staging-"))
            # The protector observed an empty file before the PEM bytes were written.
            # stage() atomically renames the staging directory after writing, so the
            # captured temporary path no longer exists at this point.
            self.assertEqual(key_path.read_bytes(), private_key)

    def test_stage_removes_unprotected_key_file_when_protection_fails(self) -> None:
        import tempfile
        from pathlib import Path

        certificate, private_key = make_pair()

        def fail_protection(path: Path) -> None:
            raise ValueError("EFS unavailable")

        with tempfile.TemporaryDirectory() as directory:
            store = BridgeCertificateStore(Path(directory), _key_protector=fail_protection)
            with self.assertRaisesRegex(ValueError, "EFS unavailable"):
                store.stage(certificate, private_key, "192.0.2.10")
            self.assertFalse(list(store.root.glob("*/private-key.pem")))
            self.assertFalse(list(store.root.glob(".staging-*")))

    def test_legacy_hard_link_is_rejected_before_key_protection(self) -> None:
        import os
        import tempfile
        from pathlib import Path

        if not hasattr(os, "link"):
            self.skipTest("hard links are unavailable")
        certificate, private_key = make_pair()
        protected: list[Path] = []
        with tempfile.TemporaryDirectory() as directory:
            store = make_test_store(Path(directory))
            staged = store.stage(certificate, private_key, "192.0.2.10")
            key_path = store.root / staged.generation / "private-key.pem"
            external_link = Path(directory) / "external-key-link.pem"
            os.link(key_path, external_link)
            store._key_protector = lambda path: protected.append(path)
            with self.assertRaisesRegex(ValueError, "private regular file"):
                store._ensure_private_key_protected(key_path)
            self.assertEqual(protected, [])
            self.assertEqual(external_link.read_bytes(), private_key)

    def test_managed_key_path_requires_same_file_identity(self) -> None:
        import os
        import tempfile
        from pathlib import Path
        from unittest.mock import patch

        certificate, private_key = make_pair()
        with tempfile.TemporaryDirectory() as directory:
            store = make_test_store(Path(directory))
            staged = store.stage(certificate, private_key, "192.0.2.10")
            _, key_path = store._generation_paths(staged.generation)
            with patch("glafira_core.bridge_certificates.os.path.samefile", return_value=False):
                with self.assertRaisesRegex(ValueError, "not a managed generation"):
                    store.protect_generation_key_path(key_path)

    def test_default_protection_fails_closed_off_windows(self) -> None:
        import os
        import tempfile
        from pathlib import Path

        if os.name == "nt":
            self.skipTest("Windows uses the native EFS provider")
        certificate, private_key = make_pair()
        with tempfile.TemporaryDirectory() as directory:
            store = BridgeCertificateStore(Path(directory))
            with self.assertRaisesRegex(ValueError, "Windows EFS is required"):
                store.stage(certificate, private_key, "192.0.2.10")
            self.assertFalse(list(store.root.glob("*/private-key.pem")))
            self.assertFalse(list(store.root.glob(".staging-*")))

    def test_active_pair_migrates_legacy_plaintext_key_before_exposing_path(self) -> None:
        import tempfile
        from pathlib import Path

        certificate, private_key = make_pair()
        protected: list[Path] = []

        with tempfile.TemporaryDirectory() as directory:
            store = make_test_store(Path(directory))
            staged = store.stage(certificate, private_key, "192.0.2.10")
            store.activate(staged.generation, "192.0.2.10", 8765)
            previous_configuration = store.active_configuration()
            key_path = store.root / staged.generation / "private-key.pem"
            key_path.write_bytes(private_key)  # Simulate a pre-EFS generation.
            store._key_protector = lambda path: protected.append(path)
            active = store.active_pair()
            self.assertEqual(active[1], key_path)
            self.assertEqual(protected, [key_path])
            self.assertEqual(key_path.read_bytes(), private_key)
            self.assertEqual(store.active_configuration(), previous_configuration)

    def test_activate_migrates_legacy_plaintext_key_before_validation(self) -> None:
        import tempfile
        from pathlib import Path

        certificate, private_key = make_pair()
        protected: list[Path] = []

        with tempfile.TemporaryDirectory() as directory:
            store = make_test_store(Path(directory))
            staged = store.stage(certificate, private_key, "192.0.2.10")
            key_path = store.root / staged.generation / "private-key.pem"
            key_path.write_bytes(private_key)
            store._key_protector = lambda path: protected.append(path)
            metadata = store.activate(staged.generation, "192.0.2.10", 8765)
            self.assertEqual(protected, [key_path])
            self.assertEqual(
                metadata.sha256_fingerprint,
                validate_certificate_pair(certificate, private_key, "192.0.2.10").sha256_fingerprint,
            )

    def test_accepts_matching_ip_san_and_returns_non_secret_metadata(self) -> None:
        certificate, private_key = make_pair()
        result = validate_certificate_pair(certificate, private_key, "192.0.2.10")
        self.assertEqual(len(result.sha256_fingerprint), 64)
        self.assertIn("Bridge test", result.subject)
        self.assertNotIn("PRIVATE KEY", repr(result))

    def test_accepts_exact_dns_san(self) -> None:
        certificate, private_key = make_pair(host="bridge.example.test")
        validate_certificate_pair(certificate, private_key, "BRIDGE.example.test")

    def test_rejects_missing_certificate_or_key(self) -> None:
        certificate, private_key = make_pair()
        for cert, key in ((b"", private_key), (certificate, b""), (None, private_key)):
            with self.subTest(cert=cert is None, key=not bool(key)):
                with self.assertRaises(ValueError):
                    validate_certificate_pair(cert, key, "192.0.2.10")

    def test_rejects_malformed_pem_without_echoing_material(self) -> None:
        secret_marker = b"PRIVATE KEY SECRET MARKER"
        with self.assertRaises(ValueError) as raised:
            validate_certificate_pair(b"not a certificate", secret_marker, "192.0.2.10")
        self.assertNotIn(secret_marker.decode(), str(raised.exception))

    def test_rejects_mismatched_private_key(self) -> None:
        certificate, _ = make_pair()
        other_key = ec.generate_private_key(ec.SECP256R1())
        private_key = other_key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        )
        with self.assertRaisesRegex(ValueError, "do not match"):
            validate_certificate_pair(certificate, private_key, "192.0.2.10")

    def test_rejects_expired_and_not_yet_valid_certificates(self) -> None:
        now = datetime.now(timezone.utc)
        for before, after in (
            (now - timedelta(days=3), now - timedelta(days=2)),
            (now + timedelta(days=2), now + timedelta(days=3)),
        ):
            certificate, private_key = make_pair(
                not_before=before, not_after=after
            )
            with self.assertRaisesRegex(ValueError, "validity period"):
                validate_certificate_pair(certificate, private_key, "192.0.2.10", now=now)

    def test_rejects_san_mismatch_and_missing_san(self) -> None:
        certificate, private_key = make_pair(host="192.0.2.11")
        with self.assertRaisesRegex(ValueError, "SAN"):
            validate_certificate_pair(certificate, private_key, "192.0.2.10")
        certificate, private_key = make_pair(include_san=False)
        with self.assertRaises(ValueError):
            validate_certificate_pair(certificate, private_key, "192.0.2.10")

    def test_rejects_invalid_host_and_oversized_inputs(self) -> None:
        certificate, private_key = make_pair()
        with self.assertRaisesRegex(ValueError, "bind host"):
            validate_certificate_pair(certificate, private_key, " 192.0.2.10")
        with self.assertRaisesRegex(ValueError, "size limit"):
            validate_certificate_pair(certificate, b"x" * (256 * 1024 + 1), "192.0.2.10")

    def test_rejects_naive_validation_clock(self) -> None:
        certificate, private_key = make_pair()
        with self.assertRaisesRegex(ValueError, "timezone-aware"):
            validate_certificate_pair(
                certificate, private_key, "192.0.2.10", now=datetime.now()
            )

    def test_store_activates_complete_generation_with_restrictive_posix_permissions(self) -> None:
        import os
        import tempfile
        from pathlib import Path

        certificate, private_key = make_pair()
        with tempfile.TemporaryDirectory() as directory:
            store = make_test_store(Path(directory))
            metadata = store.provision(certificate, private_key, "192.0.2.10", 8765)
            active = store.active_pair()
            self.assertIsNotNone(active)
            cert_path, key_path = active
            self.assertTrue(cert_path.is_file())
            self.assertTrue(key_path.is_file())
            self.assertEqual(metadata.sha256_fingerprint, validate_certificate_pair(
                cert_path.read_bytes(), key_path.read_bytes(), "192.0.2.10"
            ).sha256_fingerprint)
            if os.name != "nt":
                self.assertEqual(cert_path.stat().st_mode & 0o777, 0o600)
                self.assertEqual(key_path.stat().st_mode & 0o777, 0o600)
                self.assertEqual(store.root.stat().st_mode & 0o777, 0o700)

    def test_stage_does_not_change_active_generation_until_activation(self) -> None:
        import tempfile
        from pathlib import Path

        first_certificate, first_key = make_pair()
        second_certificate, second_key = make_pair()
        with tempfile.TemporaryDirectory() as directory:
            store = make_test_store(Path(directory))
            store.provision(first_certificate, first_key, "192.0.2.10", 8765)
            previous = store.active_pair()
            staged = store.stage(second_certificate, second_key, "192.0.2.10")
            self.assertEqual(store.active_pair(), previous)
            staged_certificate = store.root / staged.generation / "certificate.pem"
            self.assertTrue(staged_certificate.is_file())
            activated = store.activate(staged.generation, "192.0.2.10", 8765)
            current = store.active_pair()
            self.assertNotEqual(current, previous)
            self.assertEqual(
                activated.sha256_fingerprint,
                validate_certificate_pair(
                    second_certificate, second_key, "192.0.2.10"
                ).sha256_fingerprint,
            )

    def test_activation_revalidates_san_and_preserves_previous_generation(self) -> None:
        import tempfile
        from pathlib import Path

        first_certificate, first_key = make_pair()
        second_certificate, second_key = make_pair(host="192.0.2.11")
        with tempfile.TemporaryDirectory() as directory:
            store = make_test_store(Path(directory))
            store.provision(first_certificate, first_key, "192.0.2.10", 8765)
            previous = store.active_pair()
            staged = store.stage(second_certificate, second_key, "192.0.2.11")
            with self.assertRaisesRegex(ValueError, "SAN"):
                store.activate(staged.generation, "192.0.2.10", 8765)
            self.assertEqual(store.active_pair(), previous)

    def test_activate_rejects_missing_generation_with_safe_error(self) -> None:
        import tempfile
        from pathlib import Path

        certificate, private_key = make_pair()
        with tempfile.TemporaryDirectory() as directory:
            store = make_test_store(Path(directory))
            store.provision(certificate, private_key, "192.0.2.10", 8765)
            previous = store.active_pair()
            with self.assertRaisesRegex(ValueError, "unavailable"):
                store.activate("0" * 32, "192.0.2.10", 8765)
            self.assertEqual(store.active_pair(), previous)

    def test_activate_rejects_invalid_generation_without_changing_active_pair(self) -> None:
        import tempfile
        from pathlib import Path

        certificate, private_key = make_pair()
        with tempfile.TemporaryDirectory() as directory:
            store = make_test_store(Path(directory))
            store.provision(certificate, private_key, "192.0.2.10", 8765)
            previous = store.active_pair()
            with self.assertRaises(ValueError):
                store.activate("../outside", "192.0.2.10", 8765)
            self.assertEqual(store.active_pair(), previous)

    def test_failed_provisioning_preserves_previous_active_generation(self) -> None:
        import tempfile
        from pathlib import Path

        certificate, private_key = make_pair()
        with tempfile.TemporaryDirectory() as directory:
            store = make_test_store(Path(directory))
            store.provision(certificate, private_key, "192.0.2.10", 8765)
            previous = store.active_pair()
            with self.assertRaises(ValueError):
                store.provision(certificate, b"not a private key", "192.0.2.10", 8765)
            self.assertEqual(store.active_pair(), previous)

    def test_disable_atomically_clears_active_reference_but_retains_recovery_generation(self) -> None:
        import tempfile
        from pathlib import Path

        certificate, private_key = make_pair()
        with tempfile.TemporaryDirectory() as directory:
            store = make_test_store(Path(directory))
            store.provision(certificate, private_key, "192.0.2.10", 8765)
            previous = store.active_pair()
            self.assertIsNotNone(previous)
            store.disable()
            self.assertIsNone(store.active_pair())
            self.assertTrue(previous[0].is_file())
            self.assertTrue(previous[1].is_file())

    def test_windows_directory_acl_uses_inheritable_full_control_syntax(self) -> None:
        import tempfile
        from pathlib import Path
        from types import SimpleNamespace
        from unittest.mock import patch

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            system32 = root / "System32"
            system32.mkdir()
            (system32 / "whoami.exe").touch()
            (system32 / "icacls.exe").touch()
            target = root / "bridge-tls"
            target.mkdir()
            whoami = SimpleNamespace(stdout='"MACHINE","S-1-5-21-1-2-3-1001"')
            with patch.dict("os.environ", {"SystemRoot": str(root)}):
                with patch("glafira_core.bridge_certificates.subprocess.run", return_value=whoami) as run:
                    BridgeCertificateStore._apply_windows_acl(target, directory=True)

            command = run.call_args_list[1].args[0]
            self.assertIn("*S-1-5-21-1-2-3-1001:(OI)(CI)F", command)
            self.assertIn("*S-1-5-18:(OI)(CI)F", command)

    def test_store_rejects_symlinked_storage_ancestor(self) -> None:
        import os
        import tempfile
        from pathlib import Path

        if os.name == "nt":
            self.skipTest("symlink creation may require elevated Windows privileges")
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            actual_parent = root / "actual"
            actual_parent.mkdir()
            redirected_parent = root / "redirected"
            redirected_parent.symlink_to(actual_parent, target_is_directory=True)
            store = make_test_store(redirected_parent / "data")
            certificate, private_key = make_pair()
            with self.assertRaises(ValueError):
                store.provision(certificate, private_key, "192.0.2.10", 8765)
            self.assertFalse((actual_parent / "data").exists())

    def test_store_rejects_symlinked_active_manifest(self) -> None:
        import os
        import tempfile
        from pathlib import Path

        if os.name == "nt":
            self.skipTest("symlink creation may require elevated Windows privileges")
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            store = make_test_store(root)
            store.root.mkdir(mode=0o700)
            target = root / "outside.json"
            target.write_text('{"generation":null}', encoding="utf-8")
            (store.root / "active.json").symlink_to(target)
            with self.assertRaises(ValueError):
                store.active_pair()


    def test_active_manifest_persists_listener_host_and_port_for_desktop_restart(self) -> None:
        certificate, private_key = make_pair()
        with tempfile.TemporaryDirectory() as directory:
            store = make_test_store(Path(directory))
            staged = store.stage(certificate, private_key, "192.0.2.10")
            store.activate(staged.generation, "192.0.2.10", 8765)

            self.assertEqual(
                store.active_configuration(),
                {
                    "generation": staged.generation,
                    "bind_host": "192.0.2.10",
                    "bind_port": 8765,
                },
            )

            store.disable()
            self.assertEqual(
                store.active_configuration(),
                {"generation": None, "bind_host": None, "bind_port": None},
            )

    def test_active_manifest_rejects_legacy_generation_only_schema(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            store = make_test_store(Path(directory))
            store._secure_directory()
            (store.root / "active.json").write_text(
                '{"generation":null}',
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "schema"):
                store.active_configuration()

    def test_restore_migrates_legacy_plaintext_key_before_validation(self) -> None:
        import tempfile
        from pathlib import Path

        first_certificate, first_key = make_pair()
        second_certificate, second_key = make_pair()
        protected: list[Path] = []
        with tempfile.TemporaryDirectory() as directory:
            store = make_test_store(Path(directory))
            first = store.stage(first_certificate, first_key, "192.0.2.10")
            store.activate(first.generation, "192.0.2.10", 8765)
            second = store.stage(second_certificate, second_key, "192.0.2.10")
            store.activate(second.generation, "192.0.2.10", 8765)
            key_path = store.root / first.generation / "private-key.pem"
            key_path.write_bytes(first_key)
            store._key_protector = lambda path: protected.append(path)

            restored = store.restore(first.generation, "192.0.2.10", 8765)

            self.assertEqual(protected, [key_path])
            self.assertEqual(key_path.read_bytes(), first_key)
            self.assertEqual(store.active_generation(), first.generation)
            self.assertEqual(
                restored.sha256_fingerprint,
                validate_certificate_pair(first_certificate, first_key, "192.0.2.10").sha256_fingerprint,
            )

    def test_restore_switches_back_to_previous_valid_generation(self) -> None:
        import tempfile
        from pathlib import Path

        first_certificate, first_key = make_pair()
        second_certificate, second_key = make_pair()
        with tempfile.TemporaryDirectory() as directory:
            store = make_test_store(Path(directory))
            first = store.stage(first_certificate, first_key, "192.0.2.10")
            store.activate(first.generation, "192.0.2.10", 8765)
            second = store.stage(second_certificate, second_key, "192.0.2.10")
            store.activate(second.generation, "192.0.2.10", 8765)

            self.assertEqual(store.active_generation(), second.generation)
            restored = store.restore(first.generation, "192.0.2.10", 8765)

            self.assertEqual(store.active_generation(), first.generation)
            self.assertEqual(
                restored.sha256_fingerprint,
                validate_certificate_pair(first_certificate, first_key, "192.0.2.10").sha256_fingerprint,
            )

    def test_restore_rejects_invalid_generation_without_changing_active_pair(self) -> None:
        import tempfile
        from pathlib import Path

        certificate, private_key = make_pair()
        with tempfile.TemporaryDirectory() as directory:
            store = make_test_store(Path(directory))
            store.provision(certificate, private_key, "192.0.2.10", 8765)
            previous = store.active_pair()

            with self.assertRaisesRegex(ValueError, "generation reference"):
                store.restore("../outside", "192.0.2.10", 8765)

            self.assertEqual(store.active_pair(), previous)

    def test_restore_none_returns_to_disabled_state_without_deleting_recovery_material(self) -> None:
        import tempfile
        from pathlib import Path

        certificate, private_key = make_pair()
        with tempfile.TemporaryDirectory() as directory:
            store = make_test_store(Path(directory))
            store.provision(certificate, private_key, "192.0.2.10", 8765)
            previous = store.active_pair()

            self.assertIsNone(store.restore(None, None, None))
            self.assertIsNone(store.active_pair())
            self.assertTrue(previous[0].is_file())
            self.assertTrue(previous[1].is_file())


    def test_owner_can_retire_active_reference_when_generation_material_is_missing(self) -> None:
        certificate, private_key = make_pair()
        with tempfile.TemporaryDirectory() as directory:
            store = make_test_store(Path(directory))
            staged = store.stage(certificate, private_key, "192.0.2.10")
            store.activate(staged.generation, "192.0.2.10", 8765)
            certificate_path, private_key_path = store._generation_paths(staged.generation)
            certificate_path.unlink()
            private_key_path.unlink()

            self.assertEqual(store.active_generation(), staged.generation)
            with self.assertRaises(ValueError):
                store.active_pair()

            store.disable()
            store.retire_generation(staged.generation)
            self.assertIsNone(store.active_generation())

    def test_retire_generation_rejects_symlinked_generation_directory(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            store = make_test_store(root / "store")
            store._secure_directory()
            generation = "c" * 32
            target = root / "outside-generation"
            target.mkdir()
            sentinel = target / "do-not-delete.pem"
            sentinel.write_text("outside material", encoding="utf-8")
            generation_link = store.root / generation
            try:
                generation_link.symlink_to(target, target_is_directory=True)
            except (OSError, NotImplementedError):
                self.skipTest("symlink creation may require elevated Windows privileges")

            with self.assertRaises(ValueError):
                store.retire_generation(generation)
            self.assertTrue(sentinel.is_file())

    def test_retire_generation_removes_only_inactive_generation_material(self) -> None:
        import tempfile
        from pathlib import Path

        first_certificate, first_key = make_pair()
        second_certificate, second_key = make_pair()
        with tempfile.TemporaryDirectory() as directory:
            store = make_test_store(Path(directory))
            first = store.stage(first_certificate, first_key, "192.0.2.10")
            store.activate(first.generation, "192.0.2.10", 8765)
            second = store.stage(second_certificate, second_key, "192.0.2.10")
            store.activate(second.generation, "192.0.2.10", 8765)

            first_paths = store._generation_paths(first.generation)
            second_paths = store._generation_paths(second.generation)
            store.retire_generation(first.generation)

            self.assertFalse(first_paths[0].exists())
            self.assertFalse(first_paths[1].exists())
            self.assertTrue(second_paths[0].is_file())
            self.assertTrue(second_paths[1].is_file())
            self.assertEqual(store.active_generation(), second.generation)

            with self.assertRaisesRegex(ValueError, "active"):
                store.retire_generation(second.generation)


if __name__ == "__main__":
    unittest.main()
