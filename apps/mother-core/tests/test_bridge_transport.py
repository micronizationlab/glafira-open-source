from __future__ import annotations

import asyncio
import ipaddress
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
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.x509.oid import NameOID

from glafira_core.app import create_app
from glafira_core.config import Settings, load_settings
from glafira_core.identity import IdentityStore
from glafira_core.identity_api import RequestBodyLimitMiddleware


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
        .add_extension(
            x509.SubjectAlternativeName([x509.IPAddress(ipaddress.ip_address("192.0.2.10"))]),
            critical=False,
        )
        .sign(private_key, hashes.SHA256())
    )
    certificate_path.write_bytes(certificate.public_bytes(serialization.Encoding.PEM))
    key_path.write_bytes(private_key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    ))


class BridgeListenerConfigurationTests(unittest.TestCase):
    def test_invalid_or_missing_tls_keeps_local_core_available_and_disables_bridge(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with patch.dict(os.environ, {
                "GLAFIRA_BRIDGE_HOST": "192.0.2.10",
                "GLAFIRA_DATA_DIR": str(root / "data"),
            }, clear=True):
                settings = load_settings()
            self.assertIsNone(settings.bridge_host)
            self.assertIsNone(settings.tls_cert_file)
            self.assertIsNotNone(settings.bridge_tls_error)

    def test_non_loopback_bind_accepts_existing_tls_pair(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            cert = root / "bridge.crt"
            key = root / "bridge.key"
            write_tls_pair(cert, key)
            from glafira_core.bridge_certificates import BridgeCertificateStore
            data_dir = root / "data"
            store = BridgeCertificateStore(data_dir, _key_protector=lambda _path: None)
            staged = store.stage(cert.read_bytes(), key.read_bytes(), "192.0.2.10")
            cert, key = store._generation_paths(staged.generation)
            with patch.dict(os.environ, {
                "GLAFIRA_BRIDGE_HOST": "192.0.2.10",
                "GLAFIRA_BRIDGE_TLS_CERT_FILE": str(cert),
                "GLAFIRA_BRIDGE_TLS_KEY_FILE": str(key),
                "GLAFIRA_DATA_DIR": str(data_dir),
            }, clear=True), patch.object(
                BridgeCertificateStore, "_protect_private_key_with_windows_efs",
                new=staticmethod(lambda _path: None),
            ):
                settings = load_settings()
            self.assertEqual(settings.host, "127.0.0.1")
            self.assertEqual(settings.bridge_host, "192.0.2.10")
            self.assertEqual(settings.bridge_port, 8765)
            self.assertEqual(settings.tls_cert_file, cert)
            self.assertEqual(settings.tls_key_file, key)

    def test_wrong_san_disables_bridge_without_stopping_local_core(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            cert = root / "bridge.crt"
            key = root / "bridge.key"
            private_key = ec.generate_private_key(ec.SECP256R1())
            now = datetime.now(timezone.utc)
            subject = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "GLAFIRA Bridge Test")])
            certificate = (
                x509.CertificateBuilder()
                .subject_name(subject)
                .issuer_name(subject)
                .public_key(private_key.public_key())
                .serial_number(x509.random_serial_number())
                .not_valid_before(now - timedelta(minutes=1))
                .not_valid_after(now + timedelta(days=1))
                .add_extension(
                    x509.SubjectAlternativeName([x509.IPAddress(ipaddress.ip_address("192.0.2.11"))]),
                    critical=False,
                )
                .sign(private_key, hashes.SHA256())
            )
            cert.write_bytes(certificate.public_bytes(serialization.Encoding.PEM))
            key.write_bytes(private_key.private_bytes(
                serialization.Encoding.PEM,
                serialization.PrivateFormat.PKCS8,
                serialization.NoEncryption(),
            ))
            with patch.dict(os.environ, {
                "GLAFIRA_BRIDGE_HOST": "192.0.2.10",
                "GLAFIRA_BRIDGE_TLS_CERT_FILE": str(cert),
                "GLAFIRA_BRIDGE_TLS_KEY_FILE": str(key),
                "GLAFIRA_DATA_DIR": str(root / "data"),
            }, clear=True):
                settings = load_settings()
            self.assertIsNone(settings.bridge_host)
            self.assertIsNone(settings.tls_cert_file)
            self.assertIn("Bridge is disabled", settings.bridge_tls_error)

    def test_expired_tls_disables_bridge_without_stopping_local_core(self) -> None:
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
                settings = load_settings()
            self.assertIsNone(settings.bridge_host)
            self.assertIsNone(settings.tls_cert_file)
            self.assertIn("Bridge is disabled", settings.bridge_tls_error)

    def test_partial_tls_files_disable_bridge_without_stopping_local_core(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            cert = root / "bridge.crt"
            cert.write_text("certificate placeholder", encoding="utf-8")
            with patch.dict(os.environ, {
                "GLAFIRA_BRIDGE_TLS_CERT_FILE": str(cert),
                "GLAFIRA_DATA_DIR": str(root / "data"),
            }, clear=True):
                settings = load_settings()
            self.assertIsNone(settings.bridge_host)
            self.assertIsNone(settings.tls_key_file)
            self.assertIn("Bridge is disabled", settings.bridge_tls_error)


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

    def _create_trusted_device(self):
        self.app.state.database.initialize()
        store = IdentityStore(self.app.state.database)
        password = "a sufficiently long owner password"
        store.setup_owner(password)
        owner_token = store.authenticate(password)
        self.assertIsNotNone(owner_token)
        private_key = Ed25519PrivateKey.generate()
        public_key = private_key.public_key().public_bytes(
            serialization.Encoding.Raw, serialization.PublicFormat.Raw
        )
        pairing = store.start_pairing(owner_token)
        claim = store.claim_pairing(
            pairing_code=pairing["pairing_code"],
            device_name="Bridge Test Android",
            public_key=base64.b64encode(public_key).decode("ascii"),
            signature=base64.b64encode(
                private_key.sign(pairing["challenge"].encode("utf-8"))
            ).decode("ascii"),
        )
        store.approve_device(claim["device_id"], owner_token)
        return store, claim["device_id"], private_key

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

    def test_bridge_session_read_rejects_body_without_content_length(self) -> None:
        async def downstream(scope, receive, send):
            raise AssertionError("A non-empty Bridge GET body must not reach the route")

        middleware = RequestBodyLimitMiddleware(downstream)
        incoming = [{"type": "http.request", "body": b"unexpected", "more_body": False}]
        outgoing = []

        async def receive():
            return incoming.pop(0) if incoming else {"type": "http.disconnect"}

        async def send(message):
            outgoing.append(message)

        scope = {
            "type": "http",
            "method": "GET",
            "path": "/bridge/v1/session",
            "headers": [],
        }
        asyncio.run(middleware(scope, receive, send))
        response_start = next(
            message for message in outgoing if message["type"] == "http.response.start"
        )
        self.assertEqual(response_start["status"], 400)
        self.assertIn(
            (b"cache-control", b"no-store"),
            response_start["headers"],
        )

    def test_remote_bridge_session_lifecycle_requires_ed25519_proof_and_rotates_tokens(self) -> None:
        _store, device_id, private_key = self._create_trusted_device()

        challenge = self.client.post(
            f"/bridge/v1/devices/{device_id}/session/challenge"
        )
        self.assertEqual(challenge.status_code, 201)
        self.assertEqual(challenge.headers.get("cache-control"), "no-store")
        challenge_payload = challenge.json()
        signature = base64.b64encode(
            private_key.sign(challenge_payload["signing_message"].encode("utf-8"))
        ).decode("ascii")

        issued = self.client.post(
            "/bridge/v1/session",
            json={
                "challenge_id": challenge_payload["challenge_id"],
                "signature": signature,
            },
        )
        self.assertEqual(issued.status_code, 201)
        self.assertEqual(issued.headers.get("cache-control"), "no-store")
        issued_payload = issued.json()
        old_token = issued_payload["access_token"]
        self.assertEqual(issued_payload["scopes"], ["device:session:self"])

        current = self.client.get(
            "/bridge/v1/session",
            headers={"Authorization": f"Bearer {old_token}"},
        )
        self.assertEqual(current.status_code, 200)
        self.assertEqual(current.json()["device_id"], device_id)
        self.assertEqual(current.headers.get("cache-control"), "no-store")

        renewal_challenge = self.client.post(
            "/bridge/v1/session/renew/challenge",
            headers={"Authorization": f"Bearer {old_token}"},
        )
        self.assertEqual(renewal_challenge.status_code, 201)
        renewal_payload = renewal_challenge.json()
        renewal_signature = base64.b64encode(
            private_key.sign(renewal_payload["signing_message"].encode("utf-8"))
        ).decode("ascii")
        renewed = self.client.post(
            "/bridge/v1/session/renew",
            headers={"Authorization": f"Bearer {old_token}"},
            json={
                "challenge_id": renewal_payload["challenge_id"],
                "signature": renewal_signature,
            },
        )
        self.assertEqual(renewed.status_code, 200)
        new_token = renewed.json()["access_token"]
        self.assertNotEqual(new_token, old_token)
        self.assertEqual(renewed.json()["scopes"], ["device:session:self"])

        self.assertEqual(
            self.client.get(
                "/bridge/v1/session",
                headers={"Authorization": f"Bearer {old_token}"},
            ).status_code,
            401,
        )
        self.assertEqual(
            self.client.get(
                "/bridge/v1/session",
                headers={"Authorization": f"Bearer {new_token}"},
            ).status_code,
            200,
        )

        logout = self.client.post(
            "/bridge/v1/session/logout",
            headers={"Authorization": f"Bearer {new_token}"},
        )
        self.assertEqual(logout.status_code, 204)
        self.assertEqual(
            self.client.get(
                "/bridge/v1/session",
                headers={"Authorization": f"Bearer {new_token}"},
            ).status_code,
            401,
        )

    def test_remote_bridge_session_validation_does_not_echo_proof_material(self) -> None:
        response = self.client.post(
            "/bridge/v1/session",
            json={"challenge_id": "c" * 24, "signature": "private-proof-material"},
        )
        self.assertEqual(response.status_code, 422)
        self.assertEqual(response.headers.get("cache-control"), "no-store")
        self.assertNotIn("private-proof-material", response.text)

    def test_remote_bridge_session_challenge_rejects_request_body(self) -> None:
        response = self.client.post(
            f"/bridge/v1/devices/{'d' * 24}/session/challenge",
            content=b"unexpected",
            headers={"Content-Type": "application/json"},
        )
        self.assertEqual(response.status_code, 403)

    def test_remote_bridge_session_routes_reject_browser_origins(self) -> None:
        response = self.client.post(
            "/bridge/v1/session",
            headers={"Origin": "https://untrusted.example"},
            json={"challenge_id": "c" * 24, "signature": "s" * 88},
        )
        self.assertEqual(response.status_code, 403)

    def test_remote_bridge_paged_snapshot_routes_are_allowlisted(self) -> None:
        create = self.client.post("/bridge/v1/snapshots?limit=1")
        self.assertEqual(create.status_code, 401)
        self.assertEqual(create.headers.get("cache-control"), "no-store")

        page = self.client.get(f"/bridge/v1/snapshots/{'a' * 32}?limit=1")
        self.assertEqual(page.status_code, 401)

    def test_remote_bridge_paged_snapshot_creation_rejects_request_body(self) -> None:
        response = self.client.post(
            "/bridge/v1/snapshots?limit=1",
            content=b"{}",
            headers={"Content-Type": "application/json"},
        )
        self.assertEqual(response.status_code, 403)

    def test_remote_bridge_paged_snapshot_allowlist_rejects_malformed_paths_and_methods(self) -> None:
        snapshot_id = "a" * 32
        rejected = (
            self.client.get("/bridge/v1/snapshots/not-a-snapshot-id?limit=1"),
            self.client.get(f"/bridge/v1/snapshots/{snapshot_id}/extra?limit=1"),
            self.client.post(f"/bridge/v1/snapshots/{snapshot_id}?limit=1"),
            self.client.put(f"/bridge/v1/snapshots/{snapshot_id}?limit=1"),
        )
        self.assertEqual([response.status_code for response in rejected], [403, 403, 403, 403])

    def test_remote_bridge_session_routes_enforce_body_limit(self) -> None:
        response = self.client.post(
            "/bridge/v1/session",
            content=b"x" * (16 * 1024 + 1),
            headers={"Content-Type": "application/json"},
        )
        self.assertEqual(response.status_code, 413)

    def test_remote_bridge_does_not_expose_local_device_session_routes(self) -> None:
        self.assertEqual(
            self.client.post(
                f"/devices/{'d' * 24}/session/challenge"
            ).status_code,
            403,
        )
        self.assertEqual(
            self.client.post(
                "/devices/session",
                json={"challenge_id": "c" * 24, "signature": "s" * 88},
            ).status_code,
            403,
        )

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
