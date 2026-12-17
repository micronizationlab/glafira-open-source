from __future__ import annotations
import base64
import hashlib
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from io import StringIO
from unittest.mock import patch
from cryptography import x509
from cryptography.x509.oid import NameOID
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ed25519
from scripts.derive_spki_pin import main, spki_pin_from_pem


class SpkiPinDeriverTests(unittest.TestCase):
    def setUp(self) -> None:
        self.private_key = ed25519.Ed25519PrivateKey.generate()
        name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "fixture.invalid")])
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        self.certificate = (
            x509.CertificateBuilder()
            .subject_name(name).issuer_name(name)
            .public_key(self.private_key.public_key())
            .serial_number(x509.random_serial_number())
            .not_valid_before(now - timedelta(minutes=1))
            .not_valid_after(now + timedelta(days=1))
            .sign(self.private_key, algorithm=None)
        )
        self.pem = self.certificate.public_bytes(serialization.Encoding.PEM)

    def test_derives_okhttp_spki_pin_not_certificate_der_hash(self) -> None:
        actual = spki_pin_from_pem(self.pem)
        spki = self.certificate.public_key().public_bytes(
            serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo
        )
        expected = "sha256/" + base64.b64encode(hashlib.sha256(spki).digest()).decode("ascii")
        cert_hash = hashlib.sha256(self.certificate.public_bytes(serialization.Encoding.DER)).digest()
        self.assertEqual(actual, expected)
        self.assertNotEqual(actual, "sha256/" + base64.b64encode(cert_hash).decode("ascii"))

    def test_pin_is_deterministic(self) -> None:
        self.assertEqual(spki_pin_from_pem(self.pem), spki_pin_from_pem(self.pem))

    def test_rejects_non_certificate_pem(self) -> None:
        with self.assertRaisesRegex(ValueError, "PEM X.509 certificate"):
            spki_pin_from_pem(b"-----BEGIN PRIVATE KEY-----\ninvalid\n-----END PRIVATE KEY-----")

    def test_rejects_multiple_certificates_and_trailing_data(self) -> None:
        for value in (self.pem + self.pem, self.pem + b"unexpected trailing data"):
            with self.subTest(value=value), self.assertRaisesRegex(
                ValueError, "exactly one PEM X.509 certificate"
            ):
                spki_pin_from_pem(value)

    def test_rejects_malformed_and_empty_input(self) -> None:
        for value in (b"", b"not a certificate"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                spki_pin_from_pem(value)

    def test_cli_prints_only_pin(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "fixture.pem"
            path.write_bytes(self.pem)
            stdout = StringIO()
            with patch("sys.stdout", stdout):
                result = main([str(path)])
            self.assertEqual(result, 0)
            self.assertEqual(stdout.getvalue(), spki_pin_from_pem(self.pem) + "\n")


if __name__ == "__main__":
    unittest.main()
