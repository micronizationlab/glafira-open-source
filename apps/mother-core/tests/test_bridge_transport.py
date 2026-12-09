from __future__ import annotations

import base64
import os
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import NameOID

from glafira_core.app import create_app
from glafira_core.config import Settings, load_settings
from glafira_core.identity import IdentityStore


def write_tls_pair(
    certificate_path: Path,
    key_path: Path,
    *,
    not_valid_before: datetime | None = None,
    not_valid_after: datetime | None = None,
) -> None:
    private_key = ec.generate_private_key(ec.SECP256R1())
    subject = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "GLAFIRA Bridge Test")])
    now = datetime.now(timezone.utc)
    certificate = (
        x509.CertificateBuilder()
        .subject_name(subject)
        .issuer_name(subject)
        .public_key(private_key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(not_valid_before or now - timedelta(minutes=1))
        .not_valid_after(not_valid_after or now + timedelta(days=1))
        .sign(private_key, hashes.SHA256())
    )
    certificate_path.write_bytes(certificate.public_bytes(serialization.Encoding.PEM))
    key_path.write_bytes(private_key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    ))


class BridgeListenerConfigurationTests(unittest.TestCase):
    def test_non_loopback_bind_requires_both_tls_files(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with patch.dict(os.environ, {
                "GLAFIRA_BRIDGE_HOST": "192.0.2.10",
                "GLAFIRA_DATA_DIR": str(root / "data"),
            }, clear=True):
                with self.assertRaisesRegex(ValueError, "requires TLS"):
                    load_settings()

    def test_non_loopback_bind_accepts_existing_tls_pair(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            cert = root / "bridge.crt"
            key = root / "bridge.key"
            write_tls_pair(cert, key)
            with patch.dict(os.environ, {
                "GLAFIRA_BRIDGE_HOST": "192.0.2.10",
                "GLAFIRA_BRIDGE_TLS_CERT_FILE": str(cert),
                "GLAFIRA_BRIDGE_TLS_KEY_FILE": str(key),
                "GLAFIRA_DATA_DIR": str(root / "data"),
            }, clear=True):
                settings = load_settings()
            self.assertEqual(settings.host, "127.0.0.1")
            self.assertEqual(settings.bridge_host, "192.0.2.10")
            self.assertEqual(settings.bridge_port, 8765)
            self.assertEqual(settings.tls_cert_file, cert)
            self.assertEqual(settings.tls_key_file, key)

    def test_non_loopback_bind_rejects_expired_tls_certificate(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            cert = root / "bridge.crt"
            key = root / "bridge.key"
            now = datetime.now(timezone.utc)
            write_tls_pair(
                cert,
                key,
                not_valid_before=now - timedelta(days=2),
                not_valid_after=now - timedelta(days=1),
            )
            with patch.dict(os.environ, {
                "GLAFIRA_BRIDGE_HOST": "192.0.2.10",
                "GLAFIRA_BRIDGE_TLS_CERT_FILE": str(cert),
                "GLAFIRA_BRIDGE_TLS_KEY_FILE": str(key),
                "GLAFIRA_DATA_DIR": str(root / "data"),
            }, clear=True):
                with self.assertRaisesRegex(ValueError, "validity period"):
                    load_settings()

    def test_tls_files_must_be_configured_as_a_pair(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            cert = root / "bridge.crt"
            cert.write_text("certificate placeholder", encoding="utf-8")
            with patch.dict(os.environ, {
                "GLAFIRA_BRIDGE_TLS_CERT_FILE": str(cert),
                "GLAFIRA_DATA_DIR": str(root / "data"),
            }, clear=True):
                with self.assertRaisesRegex(ValueError, "configured together"):
                    load_settings()


class BridgeRemoteBoundaryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory()
        root = Path(self.directory.name)
        cert = root / "bridge.crt"
        key = root / "bridge.key"
        write_tls_pair(cert, key)
        self.settings = Settings(
            profile="local",
            host="127.0.0.1",
            port=0,
            data_dir=root,
            allowed_origins=("http://tauri.localhost",),
            bridge_host="192.0.2.10",
            tls_cert_file=cert,
            tls_key_file=key,
        )
        self.app = create_app(settings=self.settings, setup_token=b"s" * 48)
        self.client = TestClient(
            self.app,
            base_url="https://192.0.2.10:8765",
            client=("192.0.2.11", 12345),
        )

    def tearDown(self) -> None:
        self.client.close()
        self.directory.cleanup()

    def test_remote_health_and_owner_routes_are_not_exposed(self) -> None:
        self.assertEqual(self.client.get("/health/ready").status_code, 403)
        self.assertEqual(self.client.get("/auth/session").status_code, 403)
        self.assertEqual(self.client.get("/devices").status_code, 403)
        self.assertEqual(self.client.post("/devices/claim", json={}).status_code, 403)

    def test_owner_pairing_challenge_includes_bridge_endpoint_and_certificate_pin(self) -> None:
        self.app.state.database.initialize()
        store = IdentityStore(self.app.state.database)
        password = "a sufficiently long owner password"
        store.setup_owner(password)
        token = store.authenticate(password)
        self.assertIsNotNone(token)
        client = TestClient(
            self.app,
            base_url="http://127.0.0.1:8765",
            client=("127.0.0.1", 12346),
        )
        try:
            response = client.post(
                "/devices/pairing",
                headers={"Authorization": f"Bearer {token}"},
            )
            self.assertEqual(response.status_code, 201)
            self.assertEqual(response.headers.get("cache-control"), "no-store")
            payload = response.json()
            self.assertIsNotNone(self.settings.tls_cert_file)
            certificate = x509.load_pem_x509_certificate(
                self.settings.tls_cert_file.read_bytes()
            )
            expected_pin = "sha256:" + certificate.fingerprint(hashes.SHA256()).hex()
            self.assertTrue(payload["bridge_enabled"])
            self.assertEqual(payload["bridge_url"], "https://192.0.2.10:8765")
            self.assertEqual(payload["certificate_sha256"], expected_pin)
            self.assertIn("pairing_code", payload)
            self.assertIn("challenge", payload)
            self.assertIn("expires_at", payload)
            self.assertNotIn("private_key", response.text)
        finally:
            client.close()

    def test_bridge_route_requires_device_bearer_session(self) -> None:
        response = self.client.get("/bridge/v1/session")
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.headers.get("cache-control"), "no-store")

    def test_remote_bridge_rejects_browser_origins(self) -> None:
        response = self.client.get(
            "/bridge/v1/session",
            headers={"Origin": "https://untrusted.example"},
        )
        self.assertEqual(response.status_code, 403)

    def test_remote_bridge_claim_reaches_pairing_validation(self) -> None:
        # This TestClient is intentionally outside the app lifespan context;
        # initialize the SQLite schema before exercising the claim store.
        self.app.state.database.initialize()
        response = self.client.post(
            "/bridge/v1/pairing/claim",
            json={
                "pairing_code": "x" * 32,
                "device_name": "Test Android",
                "public_key": base64.b64encode(b"k" * 32).decode("ascii"),
                "signature": base64.b64encode(b"s" * 64).decode("ascii"),
            },
        )
        # Invalid/unknown pairing codes reach the claim validator; they are
        # not mistaken for an unexposed remote route.
        self.assertEqual(response.status_code, 409)

    def test_remote_bridge_claim_validation_does_not_echo_pairing_secrets(self) -> None:
        response = self.client.post(
            "/bridge/v1/pairing/claim",
            json={"pairing_code": "secret-pairing-code"},
        )
        self.assertEqual(response.status_code, 422)
        self.assertNotIn("secret-pairing-code", response.text)

    def test_remote_bridge_claim_rejects_oversized_body(self) -> None:
        response = self.client.post(
            "/bridge/v1/pairing/claim",
            content=b"x" * (16 * 1024 + 1),
            headers={"Content-Type": "application/json"},
        )
        self.assertEqual(response.status_code, 413)

    def test_remote_bridge_claim_rejects_browser_origins(self) -> None:
        response = self.client.post(
            "/bridge/v1/pairing/claim",
            headers={"Origin": "https://untrusted.example"},
            json={
                "pairing_code": "x" * 32,
                "device_name": "Test Android",
                "public_key": base64.b64encode(b"k" * 32).decode("ascii"),
                "signature": base64.b64encode(b"s" * 64).decode("ascii"),
            },
        )
        self.assertEqual(response.status_code, 403)

    def test_remote_bridge_rejects_wrong_host(self) -> None:
        response = self.client.get(
            "/bridge/v1/session",
            headers={"Host": "192.0.2.99"},
        )
        self.assertEqual(response.status_code, 403)

    def test_remote_bridge_rejects_wrong_port(self) -> None:
        response = self.client.get(
            "/bridge/v1/session",
            headers={"Host": "192.0.2.10:8766"},
        )
        self.assertEqual(response.status_code, 403)

    def test_remote_bridge_rejects_request_body(self) -> None:
        response = self.client.request(
            "GET",
            "/bridge/v1/session",
            content=b"unexpected",
            headers={"Content-Length": "10"},
        )
        self.assertEqual(response.status_code, 403)

    def test_remote_bridge_accepts_zero_content_length_with_leading_zeroes(self) -> None:
        response = self.client.get(
            "/bridge/v1/session",
            headers={"Content-Length": "00"},
        )
        self.assertEqual(response.status_code, 401)

    def test_local_bridge_rejects_request_body(self) -> None:
        client = TestClient(
            self.app,
            base_url="http://127.0.0.1:8765",
            client=("127.0.0.1", 12345),
        )
        try:
            response = client.request(
                "GET",
                "/bridge/v1/session",
                content=b"unexpected",
                headers={"Content-Length": "10"},
            )
            self.assertEqual(response.status_code, 403)
        finally:
            client.close()

    def test_remote_bridge_rejects_plain_http(self) -> None:
        client = TestClient(
            self.app,
            base_url="http://192.0.2.10:8765",
            client=("192.0.2.11", 12345),
        )
        try:
            self.assertEqual(client.get("/bridge/v1/session").status_code, 403)
        finally:
            client.close()


if __name__ == "__main__":
    unittest.main()
