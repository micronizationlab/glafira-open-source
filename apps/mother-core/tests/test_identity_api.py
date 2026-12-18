from __future__ import annotations

import asyncio
import base64
import dataclasses
import hashlib
import hmac
import ipaddress
import json
import sqlite3
import tempfile
import unittest
from contextlib import contextmanager
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from threading import Barrier, BoundedSemaphore, Event, Lock
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from cryptography import x509
from cryptography.x509.oid import NameOID
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from glafira_core.app import create_app
from glafira_core.bridge_certificates import BridgeCertificateStore
from glafira_core.config import Settings
from glafira_core.database import Database, SCHEMA_VERSION
from glafira_core.identity import IdentityBusyError, IdentityError, IdentitySessionLimitError, IdentityStore
from glafira_core.identity_api import RequestBodyLimitMiddleware
import glafira_core.identity as identity_module
import glafira_core.identity_api as identity_api_module


def _shutdown_challenge_headers(secret: bytes, nonce: str) -> dict[str, str]:
    proof = hmac.new(
        secret,
        b"GET\n/internal/bridge/shutdown/challenge\n" + bytes.fromhex(nonce),
        hashlib.sha256,
    ).hexdigest()
    return {"X-GLAFIRA-Bridge-Shutdown-Request": proof}


class OwnerAuthenticationApiTests(unittest.TestCase):
    def setUp(self) -> None:
        with identity_api_module._DEVICE_CLAIM_RATE_LIMITER_LOCK:
            identity_api_module._DEVICE_CLAIM_RATE_LIMITER.clear()
        with identity_api_module._VALIDATED_OWNER_TOKEN_CACHE_LOCK:
            identity_api_module._VALIDATED_OWNER_TOKEN_CACHE.clear()
        self.directory = tempfile.TemporaryDirectory()
        self.settings = Settings(
            profile="local",
            host="127.0.0.1",
            port=0,
            data_dir=Path(self.directory.name),
            allowed_origins=("http://tauri.localhost",),
        )

    def tearDown(self) -> None:
        self.directory.cleanup()

    def client(self, setup_token: str = "", *, settings: Settings | None = None) -> TestClient:
        app = create_app(
            settings=settings if settings is not None else self.settings,
            setup_token=setup_token.encode("utf-8") if setup_token else None,
        )
        return TestClient(
            app,
            base_url="http://127.0.0.1",
            client=("127.0.0.1", 12345),
        )

    def _owner_session(self, store: IdentityStore) -> str:
        password = "a sufficiently long owner password"
        store.setup_owner(password)
        token = store.authenticate(password)
        self.assertIsNotNone(token)
        return token

    def _device_revoke_proof(
        self,
        client: TestClient,
        device_id: str,
        headers: dict[str, str],
        password: str,
    ) -> str:
        response = client.post(
            f"/devices/{device_id}/revoke-proof",
            json={"password": password},
            headers=headers,
        )
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.headers.get("cache-control"), "no-store")
        proof = response.json()["proof"]
        self.assertIsInstance(proof, str)
        self.assertLessEqual(response.json()["expires_in_seconds"], 60)
        return proof

    def test_setup_token_state_owns_an_independent_zeroizable_buffer(self) -> None:
        original = bytearray(b"f" * 48)
        state = identity_api_module.SetupTokenState(original)
        for index in range(len(original)):
            original[index] = 0
        self.assertTrue(state.available())
        self.assertTrue(state.matches(b"f" * 48))
        state.consume()
        self.assertFalse(state.available())

    def test_setup_fails_closed_without_supervisor_token(self) -> None:
        with self.client() as client:
            response = client.post(
                "/auth/setup",
                json={"password": "a sufficiently long owner password"},
                headers={"X-GLAFIRA-Setup-Token": "x" * 48},
            )
        self.assertEqual(response.status_code, 503)

    def test_environment_variables_are_not_bootstrap_or_bridge_credentials(self) -> None:
        setup_secret = "v" * 48
        bridge_secret = "a" * 64
        with patch.dict(
            "os.environ",
            {
                "GLAFIRA_OWNER_SETUP_TOKEN": setup_secret,
                "GLAFIRA_CORE_BRIDGE_SECRET": bridge_secret,
            },
        ):
            app = create_app(settings=self.settings)
        with TestClient(
            app,
            base_url="http://127.0.0.1",
            client=("127.0.0.1", 12345),
        ) as client:
            setup = client.post(
                "/auth/setup",
                json={"password": "a sufficiently long owner password"},
                headers={"X-GLAFIRA-Setup-Token": setup_secret},
            )
            challenge = client.get(f"/internal/bridge/challenge?nonce={'ab' * 32}")
        self.assertEqual(setup.status_code, 503)
        self.assertEqual(challenge.status_code, 503)

    def test_setup_requires_exact_bootstrap_token_and_is_one_time(self) -> None:
        secret = "a" * 48
        with self.client(secret) as client:
            password = "a sufficiently long owner password"
            status_before = client.get("/auth/setup/status")
            self.assertEqual(status_before.status_code, 200)
            self.assertEqual(status_before.json(), {"owner_initialized": False})
            self.assertNotIn(secret, status_before.text)
            denied = client.post(
                "/auth/setup",
                json={"password": password},
                headers={"X-GLAFIRA-Setup-Token": "b" * 48},
            )
            self.assertEqual(denied.status_code, 403)
            extra = client.post(
                "/auth/setup",
                json={"password": password, "unexpected": "field"},
                headers={"X-GLAFIRA-Setup-Token": secret},
            )
            self.assertEqual(extra.status_code, 422)
            initialized = client.post(
                "/auth/setup",
                json={"password": password},
                headers={"X-GLAFIRA-Setup-Token": secret},
            )
            self.assertEqual(initialized.status_code, 201)
            recovery_key = initialized.json()["recovery_key"]
            self.assertRegex(recovery_key, r"^[A-Za-z0-9_-]{40,128}$")
            with client.app.state.database.connection() as connection:
                stored_recovery_verifier = connection.execute(
                    "SELECT value FROM core_metadata WHERE key='owner_recovery_key_verifier'"
                ).fetchone()["value"]
            self.assertNotEqual(stored_recovery_verifier, recovery_key)
            self.assertNotIn(recovery_key, stored_recovery_verifier)
            # Prove successful setup consumes the token without relying on
            # the setup-status endpoint as a second token-consumption path.
            repeated = client.post(
                "/auth/setup",
                json={"password": password},
                headers={"X-GLAFIRA-Setup-Token": secret},
            )
            self.assertEqual(repeated.status_code, 503)
            status_after = client.get("/auth/setup/status")
            self.assertEqual(status_after.status_code, 200)
            self.assertEqual(status_after.json(), {"owner_initialized": True})
            self.assertNotIn(secret, status_after.text)

    def test_existing_owner_consumes_fresh_setup_token_before_serving(self) -> None:
        database = Database(self.settings.database_path)
        database.initialize()
        IdentityStore(database).setup_owner("a sufficiently long owner password")
        secret = "z" * 48
        app = create_app(settings=self.settings, setup_token=secret.encode("utf-8"))
        with TestClient(
            app,
            base_url="http://127.0.0.1",
            client=("127.0.0.1", 12345),
        ) as client:
            # Do not call setup/status first: lifespan must consume the token.
            response = client.post(
                "/auth/setup",
                json={"password": "another sufficiently long password"},
                headers={"X-GLAFIRA-Setup-Token": secret},
            )
            self.assertEqual(response.status_code, 503)

    def test_core_bridge_challenge_proves_process_identity_without_disclosing_secret(self) -> None:
        bridge_secret = bytearray(b"b" * 64)
        app = create_app(settings=self.settings, bridge_secret=bridge_secret)
        with TestClient(
            app,
            base_url="http://127.0.0.1",
            client=("127.0.0.1", 12345),
        ) as client:
            nonce = "ab" * 32
            response = client.get(f"/internal/bridge/challenge?nonce={nonce}")
            expected = hmac.new(
                bridge_secret, bytes.fromhex(nonce), hashlib.sha256
            ).hexdigest()
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json(), {"proof": expected})
            self.assertEqual(response.headers.get("cache-control"), "no-store")
            self.assertNotIn(bridge_secret.decode("ascii"), response.text)
            self.assertEqual(
                client.get("/internal/bridge/challenge?nonce=not-a-valid-nonce").status_code,
                400,
            )

        with self.client() as client:
            unavailable = client.get(
                f"/internal/bridge/challenge?nonce={'cd' * 32}"
            )
            self.assertEqual(unavailable.status_code, 503)

    def test_shutdown_challenge_store_is_bounded_and_wrong_peer_cannot_consume(self) -> None:
        store = identity_api_module.BridgeShutdownChallengeStore(
            max_entries=1, ttl_seconds=5.0
        )
        first_peer = ("127.0.0.1", 12345)
        other_peer = ("127.0.0.1", 12346)
        self.assertTrue(store.issue("a" * 64, first_peer))
        self.assertFalse(store.issue("b" * 64, other_peer))
        self.assertFalse(store.consume("a" * 64, other_peer))
        self.assertTrue(store.consume("a" * 64, first_peer))
        self.assertFalse(store.consume("a" * 64, first_peer))

    def test_desktop_shutdown_requires_local_same_peer_one_use_hmac(self) -> None:
        secret = b"a" * 64
        app = create_app(settings=self.settings, bridge_secret=bytearray(secret))
        app.state.local_control_port = 80
        app.state.shutdown_requested = asyncio.Event()
        nonce = hashlib.sha256(b"desktop-shutdown-valid").hexdigest()
        with TestClient(
            app, base_url="http://127.0.0.1", client=("127.0.0.1", 12345)
        ) as client:
            challenge = client.get(
                f"/internal/bridge/shutdown/challenge?nonce={nonce}",
                headers=_shutdown_challenge_headers(secret, nonce),
            )
            self.assertEqual(challenge.status_code, 200)
            expected_server_proof = hmac.new(
                secret, bytes.fromhex(nonce), hashlib.sha256
            ).hexdigest()
            self.assertEqual(challenge.json()["proof"], expected_server_proof)

            rejected = client.post(
                "/internal/bridge/shutdown",
                headers={
                    "Content-Length": "0",
                    "X-GLAFIRA-Bridge-Shutdown-Nonce": nonce,
                    "X-GLAFIRA-Bridge-Shutdown-Proof": "0" * 64,
                },
                content=b"",
            )
            self.assertEqual(rejected.status_code, 403)
            self.assertFalse(app.state.shutdown_requested.is_set())

            peer_nonce = hashlib.sha256(b"desktop-shutdown-peer").hexdigest()
            peer_challenge = client.get(
                f"/internal/bridge/shutdown/challenge?nonce={peer_nonce}",
                headers=_shutdown_challenge_headers(secret, peer_nonce),
            )
            self.assertEqual(peer_challenge.status_code, 200)
            peer_proof = hmac.new(
                secret,
                b"POST\n/internal/bridge/shutdown\n" + bytes.fromhex(peer_nonce),
                hashlib.sha256,
            ).hexdigest()
            other_settings = dataclasses.replace(
                self.settings,
                data_dir=self.settings.data_dir / "other-shutdown-test",
            )
            other_app = create_app(
                settings=other_settings, bridge_secret=bytearray(secret)
            )
            other_app.state.local_control_port = 80
            other_app.state.shutdown_requested = asyncio.Event()
            other_app.state.bridge_shutdown_challenge_store = (
                app.state.bridge_shutdown_challenge_store
            )
            with TestClient(
                other_app, base_url="http://127.0.0.1", client=("127.0.0.1", 12346)
            ) as other_peer:
                wrong_peer = other_peer.post(
                    "/internal/bridge/shutdown",
                    headers={
                        "X-GLAFIRA-Bridge-Shutdown-Nonce": peer_nonce,
                        "X-GLAFIRA-Bridge-Shutdown-Proof": peer_proof,
                    },
                    content=b"",
                )
            self.assertEqual(wrong_peer.status_code, 403)
            self.assertFalse(app.state.shutdown_requested.is_set())

            replay_nonce = hashlib.sha256(b"desktop-shutdown-replay").hexdigest()
            replay_challenge = client.get(
                f"/internal/bridge/shutdown/challenge?nonce={replay_nonce}",
                headers=_shutdown_challenge_headers(secret, replay_nonce),
            )
            self.assertEqual(replay_challenge.status_code, 200)
            replay_proof = hmac.new(
                secret,
                b"POST\n/internal/bridge/shutdown\n" + bytes.fromhex(replay_nonce),
                hashlib.sha256,
            ).hexdigest()
            accepted = client.post(
                "/internal/bridge/shutdown",
                headers={
                    "Content-Length": "0",
                    "X-GLAFIRA-Bridge-Shutdown-Nonce": replay_nonce,
                    "X-GLAFIRA-Bridge-Shutdown-Proof": replay_proof,
                },
                content=b"",
            )
            self.assertEqual(accepted.status_code, 202)
            self.assertEqual(accepted.json()["status"], "shutting_down")
            self.assertTrue(app.state.shutdown_requested.is_set())

            readiness = client.get("/health/ready")
            self.assertEqual(readiness.status_code, 503)
            new_work = client.get("/auth/client-id")
            self.assertEqual(new_work.status_code, 503)

            duplicate_nonce = hashlib.sha256(b"desktop-shutdown-idempotent").hexdigest()
            duplicate_challenge = client.get(
                f"/internal/bridge/shutdown/challenge?nonce={duplicate_nonce}",
                headers=_shutdown_challenge_headers(secret, duplicate_nonce),
            )
            self.assertEqual(duplicate_challenge.status_code, 200)
            duplicate_proof = hmac.new(
                secret,
                b"POST\n/internal/bridge/shutdown\n" + bytes.fromhex(duplicate_nonce),
                hashlib.sha256,
            ).hexdigest()
            duplicate = client.post(
                "/internal/bridge/shutdown",
                headers={
                    "Content-Length": "0",
                    "X-GLAFIRA-Bridge-Shutdown-Nonce": duplicate_nonce,
                    "X-GLAFIRA-Bridge-Shutdown-Proof": duplicate_proof,
                },
                content=b"",
            )
            self.assertEqual(duplicate.status_code, 202)

            replayed = client.post(
                "/internal/bridge/shutdown",
                headers={
                    "Content-Length": "0",
                    "X-GLAFIRA-Bridge-Shutdown-Nonce": replay_nonce,
                    "X-GLAFIRA-Bridge-Shutdown-Proof": replay_proof,
                },
                content=b"",
            )
            self.assertEqual(replayed.status_code, 403)


    def test_unauthenticated_shutdown_challenges_do_not_consume_store_capacity(self) -> None:
        secret = b"d" * 64
        app = create_app(settings=self.settings, bridge_secret=bytearray(secret))
        app.state.local_control_port = 80
        app.state.shutdown_requested = asyncio.Event()
        app.state.bridge_shutdown_challenge_store = (
            identity_api_module.BridgeShutdownChallengeStore(max_entries=1)
        )
        nonce = hashlib.sha256(b"unauthenticated-cannot-reserve").hexdigest()
        with TestClient(
            app, base_url="http://127.0.0.1", client=("127.0.0.1", 12345)
        ) as client:
            rejected = client.get(
                f"/internal/bridge/shutdown/challenge?nonce={nonce}"
            )
            self.assertEqual(rejected.status_code, 403)
            authorized = client.get(
                f"/internal/bridge/shutdown/challenge?nonce={nonce}",
                headers=_shutdown_challenge_headers(secret, nonce),
            )
            self.assertEqual(authorized.status_code, 200, authorized.text)

    def test_desktop_shutdown_rejects_browser_origin_and_nonlocal_listener(self) -> None:
        secret = b"b" * 64
        app = create_app(settings=self.settings, bridge_secret=bytearray(secret))
        app.state.local_control_port = 80
        app.state.shutdown_requested = asyncio.Event()
        nonce = hashlib.sha256(b"desktop-shutdown-origin").hexdigest()
        with TestClient(
            app, base_url="http://127.0.0.1", client=("127.0.0.1", 12345)
        ) as client:
            browser = client.get(
                f"/internal/bridge/shutdown/challenge?nonce={nonce}",
                headers={"Origin": "http://tauri.localhost"},
            )
            self.assertEqual(browser.status_code, 403)

        other_app = create_app(settings=self.settings, bridge_secret=bytearray(secret))
        other_app.state.local_control_port = 80
        other_app.state.shutdown_requested = asyncio.Event()
        with TestClient(
            other_app,
            base_url="http://127.0.0.1:8081",
            client=("127.0.0.1", 12346),
        ) as other_client:
            wrong_listener = other_client.get(
                f"/internal/bridge/shutdown/challenge?nonce={nonce}"
            )
            self.assertEqual(wrong_listener.status_code, 403)

    def test_desktop_shutdown_rejects_request_body(self) -> None:
        secret = b"c" * 64
        app = create_app(settings=self.settings, bridge_secret=bytearray(secret))
        app.state.local_control_port = 80
        app.state.shutdown_requested = asyncio.Event()
        with TestClient(
            app, base_url="http://127.0.0.1", client=("127.0.0.1", 12345)
        ) as client:
            response = client.post(
                "/internal/bridge/shutdown",
                headers={
                    "Content-Length": "2",
                    "X-GLAFIRA-Bridge-Shutdown-Nonce": "0" * 64,
                    "X-GLAFIRA-Bridge-Shutdown-Proof": "0" * 64,
                },
                content=b"{}",
            )
            self.assertEqual(response.status_code, 400, response.text)

    def test_desktop_shutdown_rejects_body_bytes_with_zero_content_length(self) -> None:
        sent = []

        async def downstream(scope, receive, send):
            raise AssertionError("shutdown request with a body reached the router")

        middleware = RequestBodyLimitMiddleware(downstream)
        scope = {
            "type": "http",
            "method": "POST",
            "path": "/internal/bridge/shutdown",
            "headers": [(b"content-length", b"0")],
        }

        async def receive():
            return {"type": "http.request", "body": b"{}", "more_body": False}

        async def send(message):
            sent.append(message)

        asyncio.run(middleware(scope, receive, send))
        self.assertEqual(sent[0]["status"], 400)

    def test_desktop_client_id_is_stable_and_replaces_only_its_own_session(self) -> None:
        secret = "d" * 48
        password = "a sufficiently long owner password"
        with self.client(secret) as client:
            self.assertEqual(
                client.post(
                    "/auth/setup",
                    json={"password": password},
                    headers={"X-GLAFIRA-Setup-Token": secret},
                ).status_code,
                201,
            )
            client_id = client.get("/auth/client-id").json()["client_id"]
            self.assertEqual(len(client_id), 32)
            self.assertEqual(
                client.get("/auth/client-id").json()["client_id"], client_id
            )
            first_request_id = "1" * 64
            first = client.post(
                "/auth/login",
                json={
                    "password": password,
                    "client_id": client_id,
                    "request_id": first_request_id,
                },
            )
            self.assertEqual(first.status_code, 200)
            first_token = first.json()["access_token"]
            first_headers = {"Authorization": f"Bearer {first_token}"}
            first_token_hash = hashlib.sha256(first_token.encode("utf-8")).hexdigest()
            with client.app.state.database.connection() as connection:
                absolute_before_commit = connection.execute(
                    "SELECT absolute_expires_at FROM auth_sessions WHERE token_hash=?",
                    (first_token_hash,),
                ).fetchone()["absolute_expires_at"]
            first_commit = client.post(
                "/auth/login/commit",
                json={"client_id": client_id, "request_id": first_request_id},
                headers=first_headers,
            )
            self.assertEqual(first_commit.status_code, 200)
            with client.app.state.database.connection() as connection:
                absolute_after_commit = connection.execute(
                    "SELECT absolute_expires_at FROM auth_sessions WHERE token_hash=?",
                    (first_token_hash,),
                ).fetchone()["absolute_expires_at"]
            self.assertEqual(absolute_after_commit, absolute_before_commit)
            self.assertTrue(identity_api_module._has_recently_validated_owner_token(first_token))

        # A new Core/TestClient process reads the same persistent client ID.
        with self.client("e" * 48) as client:
            self.assertEqual(client.get("/auth/client-id").json()["client_id"], client_id)
            second_request_id = "2" * 64
            second = client.post(
                "/auth/login",
                json={
                    "password": password,
                    "client_id": client_id,
                    "request_id": second_request_id,
                },
            )
            self.assertEqual(second.status_code, 200)
            second_token = second.json()["access_token"]
            second_headers = {"Authorization": f"Bearer {second_token}"}
            self.assertFalse(identity_api_module._has_recently_validated_owner_token(first_token))
            self.assertTrue(identity_api_module._has_recently_validated_owner_token(second_token))
            self.assertEqual(client.get("/auth/session", headers=first_headers).status_code, 200)
            self.assertEqual(client.get("/auth/session", headers=second_headers).status_code, 200)
            second_commit = client.post(
                "/auth/login/commit",
                json={"client_id": client_id, "request_id": second_request_id},
                headers=second_headers,
            )
            self.assertEqual(second_commit.status_code, 200)
            self.assertEqual(client.get("/auth/session", headers=first_headers).status_code, 200)
            self.assertEqual(client.get("/auth/session", headers=second_headers).status_code, 200)

            other_client_id = "o" * 32
            other = client.post(
                "/auth/login",
                json={
                    "password": password,
                    "client_id": other_client_id,
                    "request_id": "f" * 64,
                },
            )
            self.assertEqual(other.status_code, 401)
            self.assertEqual(client.get("/auth/session", headers=second_headers).status_code, 200)
            independent = client.post("/auth/login", json={"password": password})
            self.assertEqual(independent.status_code, 200)
            self.assertEqual(client.get("/auth/session", headers=second_headers).status_code, 200)

    def test_owner_session_login_validation_and_revocation(self) -> None:
        secret = "c" * 48
        password = "a sufficiently long owner password"
        with self.client(secret) as client:
            self.assertEqual(
                client.post(
                    "/auth/setup",
                    json={"password": password},
                    headers={"X-GLAFIRA-Setup-Token": secret},
                ).status_code,
                201,
            )
            self.assertEqual(client.get("/auth/session").status_code, 401)
            login = client.post("/auth/login", json={"password": password})
            self.assertEqual(login.status_code, 200)
            payload = login.json()
            self.assertEqual(payload["token_type"], "Bearer")
            self.assertEqual(payload["expires_in"], 43200)
            token = payload["access_token"]
            token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
            with client.app.state.database.connection() as connection:
                stored_session = connection.execute(
                    """SELECT created_at, absolute_expires_at
                       FROM auth_sessions WHERE token_hash=?""",
                    (token_hash,),
                ).fetchone()
            created_at = datetime.fromisoformat(
                stored_session["created_at"].replace("Z", "+00:00")
            )
            absolute_expires_at = datetime.fromisoformat(
                stored_session["absolute_expires_at"].replace("Z", "+00:00")
            )
            self.assertEqual(
                absolute_expires_at, created_at + timedelta(days=7)
            )
            headers = {"Authorization": f"Bearer {token}"}
            session_status = client.get("/auth/session", headers=headers)
            self.assertEqual(session_status.status_code, 200)
            self.assertEqual(session_status.headers.get("cache-control"), "no-store")
            self.assertEqual(client.post("/auth/logout", headers=headers).status_code, 204)
            # A replayed or concurrent logout cannot report a second success.
            self.assertEqual(client.post("/auth/logout", headers=headers).status_code, 401)
            self.assertEqual(client.get("/auth/session", headers=headers).status_code, 401)

    def test_owner_session_absolute_expiry_is_enforced(self) -> None:
        secret = "d" * 48
        password = "a sufficiently long owner password"
        with self.client(secret) as client:
            self.assertEqual(
                client.post(
                    "/auth/setup",
                    json={"password": password},
                    headers={"X-GLAFIRA-Setup-Token": secret},
                ).status_code,
                201,
            )
            token = client.post(
                "/auth/login", json={"password": password}
            ).json()["access_token"]
            token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
            with client.app.state.database.connection() as connection:
                absolute = connection.execute(
                    "SELECT absolute_expires_at FROM auth_sessions WHERE token_hash=?",
                    (token_hash,),
                ).fetchone()["absolute_expires_at"]
                self.assertIsNotNone(absolute)
                connection.execute(
                    "UPDATE auth_sessions SET absolute_expires_at=? WHERE token_hash=?",
                    ("2000-01-01T00:00:00Z", token_hash),
                )
            headers = {"Authorization": f"Bearer {token}"}
            self.assertEqual(client.get("/auth/session", headers=headers).status_code, 401)
            self.assertEqual(client.post("/auth/logout", headers=headers).status_code, 401)
            with client.app.state.database.connection() as connection:
                revoked_at = connection.execute(
                    "SELECT revoked_at FROM auth_sessions WHERE token_hash=?",
                    (token_hash,),
                ).fetchone()["revoked_at"]
            self.assertIsNone(revoked_at)

    def test_desktop_login_does_not_store_or_recover_raw_bearer_tokens(self) -> None:
        secret = "r" * 48
        password = "a sufficiently long owner password"
        request_id = "b" * 64
        with self.client(secret) as client:
            self.assertEqual(
                client.post(
                    "/auth/setup",
                    json={"password": password},
                    headers={"X-GLAFIRA-Setup-Token": secret},
                ).status_code,
                201,
            )
            client_id = client.get("/auth/client-id").json()["client_id"]
            login = client.post(
                "/auth/login",
                json={
                    "password": password,
                    "client_id": client_id,
                    "request_id": request_id,
                },
            )
            self.assertEqual(login.status_code, 200)
            token = login.json()["access_token"]
            self.assertEqual(login.json()["expires_in"], 60)
            self.assertEqual(
                client.post(
                    "/auth/login/recover",
                    json={"client_id": client_id, "request_id": request_id},
                ).status_code,
                404,
            )
            token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
            with client.app.state.database.connection() as connection:
                stored_hash = connection.execute(
                    "SELECT token_hash FROM auth_sessions WHERE client_id=?",
                    (client_id,),
                ).fetchone()["token_hash"]
                metadata_values = [
                    str(row["value"])
                    for row in connection.execute("SELECT value FROM core_metadata").fetchall()
                ]
            self.assertEqual(stored_hash, token_hash)
            self.assertTrue(all(token not in value for value in metadata_values))
            cancelled = client.post(
                "/auth/login/cancel",
                json={"client_id": client_id, "request_id": request_id},
                headers={"Authorization": f"Bearer {token}"},
            )
            self.assertEqual(cancelled.status_code, 200)
            self.assertEqual(cancelled.json()["state"], "cancelled")

    def test_mismatched_committed_handoff_credentials_preserve_retry_record(self) -> None:
        secret = "q" * 48
        password = "a sufficiently long owner password"
        request_id = "e" * 64
        with self.client(secret) as client:
            self.assertEqual(
                client.post(
                    "/auth/setup",
                    json={"password": password},
                    headers={"X-GLAFIRA-Setup-Token": secret},
                ).status_code,
                201,
            )
            client_id = client.get("/auth/client-id").json()["client_id"]
            login = client.post(
                "/auth/login",
                json={"password": password, "client_id": client_id, "request_id": request_id},
            )
            self.assertEqual(login.status_code, 200)
            token = login.json()["access_token"]
            headers = {"Authorization": f"Bearer {token}"}
            body = {"client_id": client_id, "request_id": request_id}
            committed = client.post("/auth/login/commit", json=body, headers=headers)
            self.assertEqual(committed.status_code, 200)

            other_login = client.post("/auth/login", json={"password": password})
            self.assertEqual(other_login.status_code, 200)
            other_token = other_login.json()["access_token"]
            wrong_headers = {"Authorization": f"Bearer {other_token}"}
            wrong_commit = client.post(
                "/auth/login/commit", json=body, headers=wrong_headers
            )
            self.assertEqual(wrong_commit.status_code, 409)
            wrong_cancel = client.post(
                "/auth/login/cancel", json=body, headers=wrong_headers
            )
            self.assertEqual(wrong_cancel.status_code, 200)
            self.assertEqual(wrong_cancel.json()["state"], "not_found")

            retry = client.post("/auth/login/commit", json=body, headers=headers)
            self.assertEqual(retry.status_code, 200)
            self.assertEqual(retry.json(), {"committed": True})

    def test_desktop_login_handoff_expiry_is_checked_after_writer_lock(self) -> None:
        secret = "w" * 48
        password = "a sufficiently long owner password"
        request_id = "f" * 64
        with self.client(secret) as client:
            self.assertEqual(
                client.post(
                    "/auth/setup",
                    json={"password": password},
                    headers={"X-GLAFIRA-Setup-Token": secret},
                ).status_code,
                201,
            )
            client_id = client.get("/auth/client-id").json()["client_id"]
            login = client.post(
                "/auth/login",
                json={"password": password, "client_id": client_id, "request_id": request_id},
            )
            self.assertEqual(login.status_code, 200)
            token = login.json()["access_token"]
            database = client.app.state.database
            pending_key = f"desktop_login_pending:{request_id}"
            start = datetime.now(timezone.utc)
            expired_at = identity_module._stamp(start + timedelta(seconds=5))
            with database.connection() as connection:
                row = connection.execute(
                    "SELECT value FROM core_metadata WHERE key=?", (pending_key,)
                ).fetchone()
                pending = json.loads(row["value"])
                pending["expires_at"] = expired_at
                connection.execute(
                    "UPDATE core_metadata SET value=? WHERE key=?",
                    (json.dumps(pending, separators=(",", ":"), sort_keys=True), pending_key),
                )

            store = IdentityStore(database)
            sampled_time = Event()
            current_time = [start]

            def fake_now():
                sampled_time.set()
                return current_time[0]

            class ConnectionProxy:
                def __init__(self, connection):
                    self._connection = connection

                def execute(self, sql, *args, **kwargs):
                    if sql.strip().upper() == "BEGIN IMMEDIATE":
                        begin_attempted.set()
                    return self._connection.execute(sql, *args, **kwargs)

                def __getattr__(self, name):
                    return getattr(self._connection, name)

            @contextmanager
            def tracked_connection():
                with original_connection() as connection:
                    yield ConnectionProxy(connection)

            begin_attempted = Event()
            original_connection = database.connection
            with original_connection() as writer:
                writer.execute("BEGIN IMMEDIATE")
                with patch.object(database, "connection", side_effect=tracked_connection):
                    with patch.object(identity_module, "_now", side_effect=fake_now):
                        with ThreadPoolExecutor(max_workers=1) as executor:
                            future = executor.submit(
                                store.commit_login, token, client_id, request_id
                            )
                            # The proxy signals immediately before BEGIN IMMEDIATE
                            # blocks on the held writer lock.
                            self.assertTrue(begin_attempted.wait(2))
                            self.assertFalse(sampled_time.is_set())
                            current_time[0] = start + timedelta(seconds=10)
                            writer.commit()
                            self.assertTrue(sampled_time.wait(2))
                            self.assertFalse(future.result(timeout=3))

            self.assertFalse(store.session_is_valid(token))

    def test_cancelled_reservation_keeps_slot_until_executor_finishes(self) -> None:
        async def exercise_cancellation() -> None:
            slots = BoundedSemaphore(1)
            started = Event()
            release = Event()

            def blocking_reservation() -> None:
                started.set()
                if not release.wait(5):
                    raise TimeoutError("test reservation worker was not released")

            with ThreadPoolExecutor(max_workers=1) as executor:
                task = asyncio.create_task(
                    identity_api_module._run_auth_with_slot(
                        slots, executor, blocking_reservation
                    )
                )
                self.assertTrue(await asyncio.to_thread(started.wait, 2))
                task.cancel()
                with self.assertRaises(asyncio.CancelledError):
                    await task

                # The HTTP task is gone, but its worker still owns the slot.
                self.assertFalse(slots.acquire(blocking=False))
                release.set()
                for _ in range(100):
                    if slots.acquire(blocking=False):
                        slots.release()
                        break
                    await asyncio.sleep(0.01)
                else:
                    self.fail("reservation slot was not released after worker completion")

        asyncio.run(exercise_cancellation())

    def test_cancelled_reservation_consumes_late_worker_exception(self) -> None:
        async def exercise_cancellation() -> None:
            slots = BoundedSemaphore(1)
            started = Event()
            release = Event()
            loop = asyncio.get_running_loop()
            unhandled = []
            previous_handler = loop.get_exception_handler()
            loop.set_exception_handler(lambda _loop, context: unhandled.append(context))

            def failing_reservation() -> None:
                started.set()
                if not release.wait(5):
                    raise TimeoutError("test reservation worker was not released")
                raise sqlite3.OperationalError("database is locked")

            try:
                with ThreadPoolExecutor(max_workers=1) as executor:
                    task = asyncio.create_task(
                        identity_api_module._run_auth_with_slot(
                            slots, executor, failing_reservation
                        )
                    )
                    self.assertTrue(await asyncio.to_thread(started.wait, 2))
                    task.cancel()
                    with self.assertRaises(asyncio.CancelledError):
                        await task
                    release.set()
                    for _ in range(100):
                        if slots.acquire(blocking=False):
                            slots.release()
                            break
                        await asyncio.sleep(0.01)
                    else:
                        self.fail("reservation slot was not released after worker failure")
                    await asyncio.sleep(0)
                    self.assertEqual(unhandled, [])
            finally:
                loop.set_exception_handler(previous_handler)

        asyncio.run(exercise_cancellation())

    def test_desktop_login_reservations_follow_request_submission_order(self) -> None:
        secret = "q" * 48
        password = "a sufficiently long owner password"
        reservation_executor = identity_api_module._AUTH_LOGIN_RESERVATION_EXECUTOR
        self.assertEqual(reservation_executor._max_workers, 1)
        with self.client(secret) as client:
            self.assertEqual(
                client.post(
                    "/auth/setup",
                    json={"password": password},
                    headers={"X-GLAFIRA-Setup-Token": secret},
                ).status_code,
                201,
            )
            client_id = client.get("/auth/client-id").json()["client_id"]
            first_started = Event()
            second_submitted = Event()
            second_started = Event()
            release_first = Event()
            generations = []
            calls_lock = Lock()
            submissions = 0
            original_reservation = IdentityStore.reserve_desktop_login_generation
            original_submit = reservation_executor.submit

            def tracked_reservation(store, requested_client_id):
                if not first_started.is_set():
                    first_started.set()
                    if not release_first.wait(5):
                        raise TimeoutError("first reservation was not released")
                else:
                    second_started.set()
                generation = original_reservation(store, requested_client_id)
                with calls_lock:
                    generations.append(generation)
                return generation

            def observe_submit(function, *args, **kwargs):
                nonlocal submissions
                future = original_submit(function, *args, **kwargs)
                with calls_lock:
                    submissions += 1
                    if submissions == 2:
                        second_submitted.set()
                return future

            with (
                patch.object(
                    IdentityStore,
                    "reserve_desktop_login_generation",
                    autospec=True,
                    side_effect=tracked_reservation,
                ),
                patch.object(reservation_executor, "submit", side_effect=observe_submit),
            ):
                with ThreadPoolExecutor(max_workers=2) as callers:
                    first = callers.submit(
                        client.post,
                        "/auth/login",
                        json={
                            "password": password,
                            "client_id": client_id,
                            "request_id": "1" * 64,
                        },
                    )
                    self.assertTrue(first_started.wait(2))
                    second = callers.submit(
                        client.post,
                        "/auth/login",
                        json={
                            "password": password,
                            "client_id": client_id,
                            "request_id": "2" * 64,
                        },
                    )
                    self.assertTrue(second_submitted.wait(2))
                    self.assertFalse(second_started.is_set())
                    release_first.set()
                    first_response = first.result(timeout=8)
                    second_response = second.result(timeout=8)

            self.assertIn(first_response.status_code, (200, 409))
            self.assertEqual(second_response.status_code, 200)
            self.assertEqual(len(generations), 2)
            self.assertLess(generations[0], generations[1])

    def test_client_id_reads_are_isolated_from_general_auth_work(self) -> None:
        with self.client() as client:
            entered_count = 0
            entered_lock = Lock()
            all_entered = Event()
            release = Event()

            def block_auth_worker():
                nonlocal entered_count
                with entered_lock:
                    entered_count += 1
                    if entered_count == 8:
                        all_entered.set()
                if not release.wait(10):
                    raise TimeoutError("test auth worker was not released")

            reservations = [
                identity_api_module._AUTH_GENERAL_EXECUTOR.submit(block_auth_worker)
                for _ in range(8)
            ]
            self.assertTrue(all_entered.wait(2))
            try:
                with ThreadPoolExecutor(max_workers=1) as caller:
                    request = caller.submit(client.get, "/auth/client-id")
                    response = request.result(timeout=3)
                self.assertEqual(response.status_code, 200)
                self.assertIsInstance(response.json()["client_id"], str)
            finally:
                release.set()
            for reservation in reservations:
                reservation.result(timeout=3)

    def test_orphaned_reservation_does_not_invalidate_pending_handoff(self) -> None:
        secret = "v" * 48
        password = "a sufficiently long owner password"
        request_id = "7" * 64
        with self.client(secret) as client:
            self.assertEqual(
                client.post(
                    "/auth/setup",
                    json={"password": password},
                    headers={"X-GLAFIRA-Setup-Token": secret},
                ).status_code,
                201,
            )
            client_id = client.get("/auth/client-id").json()["client_id"]
            login = client.post(
                "/auth/login",
                json={"password": password, "client_id": client_id, "request_id": request_id},
            )
            self.assertEqual(login.status_code, 200)
            token = login.json()["access_token"]

            # A cancelled request can leave a generation counter increment
            # behind, but only a successful password authentication updates
            # desktop_login_latest_valid and can supersede a pending handoff.
            store = IdentityStore(client.app.state.database)
            self.assertGreater(store.reserve_desktop_login_generation(client_id), 1)

            committed = client.post(
                "/auth/login/commit",
                json={"client_id": client_id, "request_id": request_id},
                headers={"Authorization": f"Bearer {token}"},
            )
            self.assertEqual(committed.status_code, 200)
            self.assertEqual(committed.json(), {"committed": True})

    def test_cancel_pending_desktop_login_preserves_previous_session(self) -> None:
        secret = "s" * 48
        password = "a sufficiently long owner password"
        with self.client(secret) as client:
            self.assertEqual(
                client.post(
                    "/auth/setup",
                    json={"password": password},
                    headers={"X-GLAFIRA-Setup-Token": secret},
                ).status_code,
                201,
            )
            client_id = client.get("/auth/client-id").json()["client_id"]
            first_request_id = "3" * 64
            first = client.post(
                "/auth/login",
                json={"password": password, "client_id": client_id, "request_id": first_request_id},
            )
            first_token = first.json()["access_token"]
            first_headers = {"Authorization": f"Bearer {first_token}"}
            self.assertEqual(
                client.post(
                    "/auth/login/commit",
                    json={"client_id": client_id, "request_id": first_request_id},
                    headers=first_headers,
                ).status_code,
                200,
            )

            second_request_id = "4" * 64
            second = client.post(
                "/auth/login",
                json={"password": password, "client_id": client_id, "request_id": second_request_id},
            )
            second_token = second.json()["access_token"]
            second_headers = {"Authorization": f"Bearer {second_token}"}
            cancelled = client.post(
                "/auth/login/cancel",
                json={"client_id": client_id, "request_id": second_request_id},
                headers=second_headers,
            )
            self.assertEqual(cancelled.status_code, 200)
            self.assertEqual(cancelled.json()["state"], "cancelled")
            self.assertEqual(client.get("/auth/session", headers=first_headers).status_code, 200)
            self.assertEqual(client.get("/auth/session", headers=second_headers).status_code, 401)

    def test_newer_valid_desktop_login_supersedes_older_pending_commit(self) -> None:
        secret = "t" * 48
        password = "a sufficiently long owner password"
        with self.client(secret) as client:
            self.assertEqual(
                client.post(
                    "/auth/setup",
                    json={"password": password},
                    headers={"X-GLAFIRA-Setup-Token": secret},
                ).status_code,
                201,
            )
            client_id = client.get("/auth/client-id").json()["client_id"]
            older_request_id = "5" * 64
            newer_request_id = "6" * 64
            older = client.post(
                "/auth/login",
                json={"password": password, "client_id": client_id, "request_id": older_request_id},
            )
            newer = client.post(
                "/auth/login",
                json={"password": password, "client_id": client_id, "request_id": newer_request_id},
            )
            older_headers = {"Authorization": f"Bearer {older.json()['access_token']}"}
            newer_headers = {"Authorization": f"Bearer {newer.json()['access_token']}"}
            self.assertEqual(client.get("/auth/session", headers=older_headers).status_code, 401)
            self.assertEqual(client.get("/auth/session", headers=newer_headers).status_code, 200)
            stale_commit = client.post(
                "/auth/login/commit",
                json={"client_id": client_id, "request_id": older_request_id},
                headers=older_headers,
            )
            self.assertEqual(stale_commit.status_code, 409)
            current_commit = client.post(
                "/auth/login/commit",
                json={"client_id": client_id, "request_id": newer_request_id},
                headers=newer_headers,
            )
            self.assertEqual(current_commit.status_code, 200)
            self.assertEqual(client.get("/auth/session", headers=older_headers).status_code, 401)
            self.assertEqual(client.get("/auth/session", headers=newer_headers).status_code, 200)

    def test_expired_pending_login_preserves_previous_committed_session(self) -> None:
        secret = "v" * 48
        password = "a sufficiently long owner password"
        with self.client(secret) as client:
            self.assertEqual(
                client.post(
                    "/auth/setup",
                    json={"password": password},
                    headers={"X-GLAFIRA-Setup-Token": secret},
                ).status_code,
                201,
            )
            client_id = client.get("/auth/client-id").json()["client_id"]
            first_request_id = "9" * 64
            first = client.post(
                "/auth/login",
                json={"password": password, "client_id": client_id, "request_id": first_request_id},
            )
            first_headers = {"Authorization": f"Bearer {first.json()['access_token']}"}
            self.assertEqual(
                client.post(
                    "/auth/login/commit",
                    json={"client_id": client_id, "request_id": first_request_id},
                    headers=first_headers,
                ).status_code,
                200,
            )

            pending_request_id = "a" * 64
            pending = client.post(
                "/auth/login",
                json={"password": password, "client_id": client_id, "request_id": pending_request_id},
            )
            pending_headers = {"Authorization": f"Bearer {pending.json()['access_token']}"}
            future = identity_module._now() + timedelta(seconds=61)
            with patch.object(identity_module, "_now", return_value=future):
                expired_commit = client.post(
                    "/auth/login/commit",
                    json={"client_id": client_id, "request_id": pending_request_id},
                    headers=pending_headers,
                )
            self.assertEqual(expired_commit.status_code, 409)
            self.assertEqual(client.get("/auth/session", headers=first_headers).status_code, 200)
            self.assertEqual(client.get("/auth/session", headers=pending_headers).status_code, 401)

    def test_invalid_newer_login_does_not_supersede_valid_pending_login(self) -> None:
        secret = "u" * 48
        password = "a sufficiently long owner password"
        with self.client(secret) as client:
            self.assertEqual(
                client.post(
                    "/auth/setup",
                    json={"password": password},
                    headers={"X-GLAFIRA-Setup-Token": secret},
                ).status_code,
                201,
            )
            client_id = client.get("/auth/client-id").json()["client_id"]
            older_request_id = "7" * 64
            newer_request_id = "8" * 64
            older = client.post(
                "/auth/login",
                json={"password": password, "client_id": client_id, "request_id": older_request_id},
            )
            self.assertEqual(older.status_code, 200)
            newer_invalid = client.post(
                "/auth/login",
                json={
                    "password": "an incorrect owner password",
                    "client_id": client_id,
                    "request_id": newer_request_id,
                },
            )
            self.assertEqual(newer_invalid.status_code, 401)
            older_headers = {"Authorization": f"Bearer {older.json()['access_token']}"}
            committed = client.post(
                "/auth/login/commit",
                json={"client_id": client_id, "request_id": older_request_id},
                headers=older_headers,
            )
            self.assertEqual(committed.status_code, 200)
            self.assertEqual(client.get("/auth/session", headers=older_headers).status_code, 200)

    def test_logout_rejects_an_expired_session_without_revoking_it(self) -> None:
        secret = "x" * 48
        password = "a sufficiently long owner password"
        with self.client(secret) as client:
            self.assertEqual(
                client.post(
                    "/auth/setup",
                    json={"password": password},
                    headers={"X-GLAFIRA-Setup-Token": secret},
                ).status_code,
                201,
            )
            token = client.post("/auth/login", json={"password": password}).json()["access_token"]
            token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
            with client.app.state.database.connection() as connection:
                connection.execute(
                    "UPDATE auth_sessions SET expires_at=? WHERE token_hash=?",
                    ("2000-01-01T00:00:00Z", token_hash),
                )
            self.assertEqual(
                client.post("/auth/logout", headers={"Authorization": f"Bearer {token}"}).status_code,
                401,
            )
            with client.app.state.database.connection() as connection:
                revoked_at = connection.execute(
                    "SELECT revoked_at FROM auth_sessions WHERE token_hash=?",
                    (token_hash,),
                ).fetchone()["revoked_at"]
            self.assertIsNone(revoked_at)

    def test_logout_rechecks_expiry_after_waiting_for_sqlite_writer_lock(self) -> None:
        import time

        secret = "y" * 48
        password = "a sufficiently long owner password"
        with self.client(secret) as client:
            self.assertEqual(
                client.post(
                    "/auth/setup",
                    json={"password": password},
                    headers={"X-GLAFIRA-Setup-Token": secret},
                ).status_code,
                201,
            )
            token = client.post("/auth/login", json={"password": password}).json()["access_token"]
            token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
            expires_at = identity_module._stamp(
                identity_module._now() + timedelta(milliseconds=500)
            )
            with client.app.state.database.connection() as connection:
                connection.execute(
                    "UPDATE auth_sessions SET expires_at=? WHERE token_hash=?",
                    (expires_at, token_hash),
                )

            stamp_sampled = Event()
            original_stamp = identity_module._stamp

            def observe_stamp(value=None):
                stamp_sampled.set()
                return original_stamp(value)

            with client.app.state.database.connection() as blocker:
                blocker.execute("BEGIN IMMEDIATE")
                with patch.object(identity_module, "_stamp", observe_stamp):
                    with ThreadPoolExecutor(max_workers=1) as executor:
                        pending_revoke = executor.submit(
                            IdentityStore(client.app.state.database).revoke_session, token
                        )
                        # A revocation waiting for the writer lock must not
                        # sample expiry until the lock is actually acquired.
                        self.assertFalse(stamp_sampled.wait(timeout=0.1))
                        time.sleep(0.7)
                        blocker.rollback()
                        self.assertTrue(stamp_sampled.wait(timeout=2))
                        self.assertFalse(pending_revoke.result(timeout=4))

            with client.app.state.database.connection() as connection:
                revoked_at = connection.execute(
                    "SELECT revoked_at FROM auth_sessions WHERE token_hash=?",
                    (token_hash,),
                ).fetchone()["revoked_at"]
            self.assertIsNone(revoked_at)

    def test_password_and_bearer_tokens_are_never_stored_in_plaintext(self) -> None:
        secret = "e" * 48
        password = "a sufficiently long owner password"
        with self.client(secret) as client:
            self.assertEqual(
                client.post(
                    "/auth/setup",
                    json={"password": password},
                    headers={"X-GLAFIRA-Setup-Token": secret},
                ).status_code,
                201,
            )
            login = client.post("/auth/login", json={"password": password})
            token = login.json()["access_token"]
            with client.app.state.database.connection() as connection:
                owner = connection.execute(
                    "SELECT password_hash FROM owner_credentials WHERE singleton_id=1"
                ).fetchone()
                session = connection.execute(
                    "SELECT token_hash FROM auth_sessions"
                ).fetchone()
            self.assertTrue(owner["password_hash"].startswith("$argon2id$"))
            self.assertNotIn(password, owner["password_hash"])
            self.assertTrue(identity_module._PASSWORDS.verify(owner["password_hash"], password))
            self.assertNotIn(token, session["token_hash"])
            self.assertEqual(session["token_hash"], hashlib.sha256(token.encode("utf-8")).hexdigest())

    def test_repeated_setup_rejects_before_argon2_hashing(self) -> None:
        database = Database(Path(self.directory.name) / "setup-once.sqlite3")
        database.initialize()
        store = IdentityStore(database)
        password = "a sufficiently long owner password"
        store.setup_owner(password)
        hash_calls = []
        class HashForbidden:
            def hash(self, value: str) -> str:
                hash_calls.append(value)
                raise AssertionError("must not hash")
        with patch.object(identity_module, "_PASSWORDS", HashForbidden()):
            with self.assertRaises(IdentityError):
                store.setup_owner(password)
        self.assertEqual(hash_calls, [])

    def test_setup_hashing_uses_shared_argon2_concurrency_bound(self) -> None:
        database = Database(Path(self.directory.name) / "setup-bound.sqlite3")
        database.initialize()
        store = IdentityStore(database)
        import threading
        slots = threading.BoundedSemaphore(1)
        with patch.object(identity_module, "_AUTH_VERIFY_SLOTS", slots):
            self.assertTrue(slots.acquire(blocking=False))
            try:
                hash_calls = []
                class HashForbidden:
                    def hash(self, value: str) -> str:
                        hash_calls.append(value)
                        raise AssertionError("must not hash")
                with patch.object(identity_module, "_PASSWORDS", HashForbidden()):
                    with self.assertRaises(IdentityError):
                        store.setup_owner("a sufficiently long owner password")
                self.assertEqual(hash_calls, [])
            finally:
                slots.release()

    def test_login_session_cap_preserves_existing_sessions(self) -> None:
        database = Database(Path(self.directory.name) / "session-cap.sqlite3")
        database.initialize()
        store = IdentityStore(database)
        password = "a sufficiently long owner password"
        store.setup_owner(password)

        class AlwaysVerify:
            def verify(self, encoded: str, candidate: str) -> bool:
                return True

        with patch.object(identity_module, "_PASSWORDS", AlwaysVerify()), patch.object(
            identity_module, "_MAX_ACTIVE_SESSIONS", 2
        ):
            tokens = [store.authenticate(password) for _ in range(2)]
            with self.assertRaises(IdentitySessionLimitError):
                store.authenticate(password)

        with database.connection() as connection:
            active = connection.execute(
                "SELECT COUNT(*) FROM auth_sessions WHERE revoked_at IS NULL"
            ).fetchone()[0]
        self.assertEqual(active, 2)
        self.assertTrue(all(store.session_is_valid(token) for token in tokens))

    def test_login_session_limit_returns_409_without_revoking_existing_sessions(self) -> None:
        secret = "k" * 48
        password = "a sufficiently long owner password"
        with self.client(secret) as client:
            self.assertEqual(
                client.post(
                    "/auth/setup",
                    json={"password": password},
                    headers={"X-GLAFIRA-Setup-Token": secret},
                ).status_code,
                201,
            )
            first = client.post("/auth/login", json={"password": password})
            self.assertEqual(first.status_code, 200)
            with patch.object(identity_module, "_MAX_ACTIVE_SESSIONS", 1):
                limited = client.post("/auth/login", json={"password": password})
            self.assertEqual(limited.status_code, 409)
            token = first.json()["access_token"]
            self.assertEqual(
                client.get("/auth/session", headers={"Authorization": f"Bearer {token}"}).status_code,
                200,
            )

    def test_desktop_login_at_session_cap_does_not_evict_existing_session(self) -> None:
        secret = "m" * 48
        password = "a sufficiently long owner password"
        with self.client(secret) as client:
            self.assertEqual(
                client.post(
                    "/auth/setup",
                    json={"password": password},
                    headers={"X-GLAFIRA-Setup-Token": secret},
                ).status_code,
                201,
            )
            client_id = client.get("/auth/client-id").json()["client_id"]
            first_request_id = "c" * 64
            first = client.post(
                "/auth/login",
                json={"password": password, "client_id": client_id, "request_id": first_request_id},
            )
            self.assertEqual(first.status_code, 200)
            first_headers = {"Authorization": f"Bearer {first.json()['access_token']}"}
            self.assertEqual(
                client.post(
                    "/auth/login/commit",
                    json={"client_id": client_id, "request_id": first_request_id},
                    headers=first_headers,
                ).status_code,
                200,
            )
            with patch.object(identity_module, "_MAX_ACTIVE_SESSIONS", 1):
                limited = client.post(
                    "/auth/login",
                    json={
                        "password": password,
                        "client_id": client_id,
                        "request_id": "d" * 64,
                    },
                )
            self.assertEqual(limited.status_code, 409)
            self.assertEqual(client.get("/auth/session", headers=first_headers).status_code, 200)

    def test_cooldown_does_not_lock_owner_out_and_failed_attempts_do_not_extend_it(self) -> None:
        database = Database(Path(self.directory.name) / "locked-login.sqlite3")
        database.initialize()
        store = IdentityStore(database)
        password = "a sufficiently long owner password"
        store.setup_owner(password)
        start = datetime(2026, 12, 6, 12, 0, tzinfo=timezone.utc)
        expiry = identity_module._stamp(start + timedelta(minutes=5))
        with database.connection() as connection:
            connection.execute(
                "UPDATE owner_credentials SET failed_attempts=5, locked_until=? WHERE singleton_id=1",
                (expiry,),
            )

        class RejectVerify:
            def verify(self, encoded: str, candidate: str) -> bool:
                return False

        with patch("glafira_core.identity._now", return_value=start), patch.object(
            identity_module, "_PASSWORDS", RejectVerify()
        ), patch.object(identity_module, "_COOLDOWN_VERIFY_INTERVAL_SECONDS", 0.0):
            with self.assertLogs("glafira.auth", level="WARNING") as captured:
                self.assertIsNone(store.authenticate("incorrect password"))
        self.assertIn("owner_authentication_locked", captured.output[0])
        with database.connection() as connection:
            persisted = connection.execute(
                "SELECT locked_until FROM owner_credentials WHERE singleton_id=1"
            ).fetchone()["locked_until"]
            locked_event = connection.execute(
                "SELECT metadata_json FROM audit_events "
                "WHERE event_type='owner.authentication.failed' ORDER BY occurred_at DESC LIMIT 1"
            ).fetchone()
        self.assertEqual(persisted, expiry)
        self.assertIsNotNone(locked_event)
        self.assertEqual(json.loads(locked_event["metadata_json"])["reason_code"], "cooldown_active")

        class AcceptVerify:
            def verify(self, encoded: str, candidate: str) -> bool:
                return candidate == password

        with patch("glafira_core.identity._now", return_value=start + timedelta(minutes=1)), patch.object(
            identity_module, "_PASSWORDS", AcceptVerify()
        ), patch.object(identity_module, "_COOLDOWN_VERIFY_INTERVAL_SECONDS", 0.0):
            self.assertIsNotNone(store.authenticate(password))

    def test_failed_owner_password_attempt_is_audited_in_same_transaction(self) -> None:
        database = Database(Path(self.directory.name) / "failed-login-audit.sqlite3")
        database.initialize()
        store = IdentityStore(database)
        store.setup_owner("a sufficiently long owner password")
        now = datetime(2026, 12, 17, 12, 0, tzinfo=timezone.utc)

        class RejectVerify:
            def verify(self, encoded: str, candidate: str) -> bool:
                return False

        with patch("glafira_core.identity._now", return_value=now), patch.object(
            identity_module, "_PASSWORDS", RejectVerify()
        ), patch.object(identity_module, "_COOLDOWN_VERIFY_INTERVAL_SECONDS", 0.0):
            self.assertIsNone(store.authenticate("incorrect password"))

        with database.connection() as connection:
            owner = connection.execute(
                "SELECT failed_attempts FROM owner_credentials WHERE singleton_id=1"
            ).fetchone()
            event = connection.execute(
                "SELECT event_class,event_type,occurred_at,metadata_json FROM audit_events "
                "WHERE event_type='owner.authentication.failed'"
            ).fetchone()
        self.assertEqual(owner["failed_attempts"], 1)
        self.assertIsNotNone(event)
        self.assertEqual(event["event_class"], "SECURITY")
        self.assertEqual(event["occurred_at"], identity_module._stamp(now))
        metadata = json.loads(event["metadata_json"])
        self.assertEqual(metadata["reason_code"], "invalid_password")
        self.assertEqual(metadata["outcome"], "rejected")
        self.assertNotIn("incorrect password", event["metadata_json"])

    def test_failed_owner_password_audit_failure_rolls_back_attempt_counter(self) -> None:
        database = Database(Path(self.directory.name) / "failed-login-audit-rollback.sqlite3")
        database.initialize()
        store = IdentityStore(database)
        store.setup_owner("a sufficiently long owner password")

        class RejectVerify:
            def verify(self, encoded: str, candidate: str) -> bool:
                return False

        with patch.object(identity_module, "_PASSWORDS", RejectVerify()), patch.object(
            identity_module, "_COOLDOWN_VERIFY_INTERVAL_SECONDS", 0.0
        ), patch.object(
            identity_module.AuditJournal, "append",
            side_effect=sqlite3.IntegrityError("injected failed-login audit error"),
        ):
            with self.assertRaises(sqlite3.IntegrityError):
                store.authenticate("incorrect password")

        with database.connection() as connection:
            owner = connection.execute(
                "SELECT failed_attempts FROM owner_credentials WHERE singleton_id=1"
            ).fetchone()
            event = connection.execute(
                "SELECT 1 FROM audit_events WHERE event_type='owner.authentication.failed'"
            ).fetchone()
        self.assertEqual(owner["failed_attempts"], 0)
        self.assertIsNone(event)

    def test_failed_owner_audit_append_rolls_back_cooldown_lock_transition(self) -> None:
        database = Database(Path(self.directory.name) / "failed-login-lockout-rollback.sqlite3")
        database.initialize()
        store = IdentityStore(database)
        store.setup_owner("a sufficiently long owner password")
        with database.connection() as connection:
            connection.execute(
                "UPDATE owner_credentials SET failed_attempts=4, locked_until=NULL WHERE singleton_id=1"
            )

        class RejectVerify:
            def verify(self, encoded: str, candidate: str) -> bool:
                return False

        with patch.object(identity_module, "_PASSWORDS", RejectVerify()), patch.object(
            identity_module, "_COOLDOWN_VERIFY_INTERVAL_SECONDS", 0.0
        ), patch.object(
            identity_module.AuditJournal, "append",
            side_effect=sqlite3.IntegrityError("injected failed-login audit error"),
        ):
            with self.assertRaises(sqlite3.IntegrityError):
                store.authenticate("incorrect password")

        with database.connection() as connection:
            owner = connection.execute(
                "SELECT failed_attempts,locked_until FROM owner_credentials WHERE singleton_id=1"
            ).fetchone()
            event = connection.execute(
                "SELECT 1 FROM audit_events WHERE event_type='owner.authentication.failed'"
            ).fetchone()
        self.assertEqual(owner["failed_attempts"], 4)
        self.assertIsNone(owner["locked_until"])
        self.assertIsNone(event)

    def test_persisted_login_cooldown_allows_correct_password_before_expiry(self) -> None:
        database = Database(Path(self.directory.name) / "cooldown.sqlite3")
        database.initialize()
        store = IdentityStore(database)
        password = "a sufficiently long owner password"
        store.setup_owner(password)
        start = datetime(2026, 12, 6, 0, 0, tzinfo=timezone.utc)
        with patch("glafira_core.identity._now", return_value=start):
            for _ in range(5):
                self.assertIsNone(store.authenticate("incorrect password"))
        with patch("glafira_core.identity._now", return_value=start + timedelta(minutes=4)), patch.object(
            identity_module, "_COOLDOWN_VERIFY_INTERVAL_SECONDS", 0.0
        ):
            self.assertIsNotNone(store.authenticate(password))
        with patch("glafira_core.identity._now", return_value=start + timedelta(minutes=6)):
            self.assertIsNotNone(store.authenticate(password))

    def test_owner_password_can_recover_orphaned_sessions(self) -> None:
        secret = "m" * 48
        password = "a sufficiently long owner password"
        with self.client(secret) as client:
            self.assertEqual(
                client.post(
                    "/auth/setup",
                    json={"password": password},
                    headers={"X-GLAFIRA-Setup-Token": secret},
                ).status_code,
                201,
            )
            first = client.post("/auth/login", json={"password": password})
            self.assertEqual(first.status_code, 200)
            tokens = [first.json()["access_token"]]

            class AlwaysVerify:
                def verify(self, encoded: str, candidate: str) -> bool:
                    return True

            # Fill the session limit with a test verifier, then exercise recovery
            # with the real password verifier after this patch is removed.
            with patch.object(identity_module, "_PASSWORDS", AlwaysVerify()):
                for _ in range(9):
                    login = client.post("/auth/login", json={"password": password})
                    self.assertEqual(login.status_code, 200)
                    tokens.append(login.json()["access_token"])

            recovery_id = "a" * 32
            missing_receipt = client.post(
                "/auth/sessions/recover/status",
                json={"recovery_id": recovery_id},
                headers={"Idempotency-Key": recovery_id},
            )
            self.assertEqual(missing_receipt.status_code, 404)
            self.assertEqual(
                client.get("/auth/session", headers={"Authorization": f"Bearer {tokens[0]}"}).status_code,
                200,
            )
            # Deliberately discard the first response to model a committed
            # recovery whose HTTP reply was lost in transit.
            client.post(
                "/auth/sessions/recover",
                json={"password": password, "recovery_id": recovery_id, "attempt_id": "11111111111111111111111111111111"},
                headers={"Idempotency-Key": recovery_id},
            )
            self.assertFalse(identity_api_module._has_recently_validated_owner_token(tokens[0]))
            with client.app.state.database.connection() as connection:
                stored_receipts = connection.execute(
                    "SELECT key, value FROM core_metadata "
                    "WHERE key LIKE 'owner_session_recovery:%'"
                ).fetchall()
            self.assertEqual(len(stored_receipts), 1)
            expected_receipt_key = (
                "owner_session_recovery:"
                + hashlib.sha256(recovery_id.encode("ascii")).hexdigest()
            )
            self.assertEqual(stored_receipts[0]["key"], expected_receipt_key)
            self.assertNotIn(recovery_id, stored_receipts[0]["key"])
            self.assertNotIn(recovery_id, stored_receipts[0]["value"])
            with client.app.state.database.connection() as connection:
                connection.execute(
                    "UPDATE core_metadata SET value=? WHERE key=?",
                    (json.dumps({"revoked_sessions": 10, "expires_at": "2099-01-01T00:00:00Z"}), expected_receipt_key),
                )
            malformed_replay = client.post(
                "/auth/sessions/recover",
                json={"password": password, "recovery_id": recovery_id, "attempt_id": "11111111111111111111111111111111"},
                headers={"Idempotency-Key": recovery_id},
            )
            self.assertEqual(malformed_replay.status_code, 503)
            malformed_status = client.post(
                "/auth/sessions/recover/status",
                json={"recovery_id": recovery_id},
                headers={"Idempotency-Key": recovery_id},
            )
            self.assertEqual(malformed_status.status_code, 503)
            with client.app.state.database.connection() as connection:
                connection.execute(
                    "UPDATE core_metadata SET value=? WHERE key=?",
                    (stored_receipts[0]["value"], expected_receipt_key),
                )
            distinct_recovery_id = "b" * 32
            distinct_status = client.post(
                "/auth/sessions/recover/status",
                json={"recovery_id": distinct_recovery_id},
                headers={"Idempotency-Key": distinct_recovery_id},
            )
            self.assertEqual(distinct_status.status_code, 404)
            for token in tokens:
                self.assertEqual(
                    client.get("/auth/session", headers={"Authorization": f"Bearer {token}"}).status_code,
                    401,
                )
            later_login = client.post("/auth/login", json={"password": password})
            self.assertEqual(later_login.status_code, 200)
            later_token = later_login.json()["access_token"]
            self.assertEqual(
                client.get("/auth/session", headers={"Authorization": f"Bearer {later_token}"}).status_code,
                200,
            )
            self.assertTrue(identity_api_module._has_recently_validated_owner_token(later_token))
            # Replaying the same recovery ID returns its durable receipt and must
            # not revoke a session created after the original recovery committed.
            replay = client.post(
                "/auth/sessions/recover",
                json={"password": password, "recovery_id": recovery_id, "attempt_id": "11111111111111111111111111111111"},
                headers={"Idempotency-Key": recovery_id},
            )
            self.assertEqual(replay.status_code, 200)
            self.assertEqual(replay.json()["revoked_sessions"], 10)
            self.assertEqual(replay.json()["status"], "committed")
            self.assertTrue(replay.json()["completed_at"])
            self.assertTrue(identity_api_module._has_recently_validated_owner_token(later_token))
            # An existing receipt must not turn a new wrong-password
            # submission into an apparent successful recovery.
            wrong_password_replay = client.post(
                "/auth/sessions/recover",
                json={"password": "incorrect owner password", "recovery_id": recovery_id, "attempt_id": "22222222222222222222222222222222"},
                headers={"Idempotency-Key": recovery_id},
            )
            self.assertEqual(wrong_password_replay.status_code, 401)
            # Check the actual session after confirming the cache was retained;
            # this prevents the request itself from hiding a cache eviction.
            self.assertEqual(
                client.get(
                    "/auth/session",
                    headers={"Authorization": f"Bearer {later_token}"},
                ).status_code,
                200,
            )
            receipt = client.post(
                "/auth/sessions/recover/status",
                json={"recovery_id": recovery_id},
                headers={"Idempotency-Key": recovery_id},
            )
            self.assertEqual(receipt.status_code, 200)
            self.assertEqual(receipt.json()["revoked_sessions"], 10)
            self.assertEqual(receipt.json()["recovery_id"], recovery_id)
            self.assertEqual(receipt.json(), replay.json())
            with patch(
                "glafira_core.identity._now",
                return_value=datetime.now(timezone.utc) + timedelta(days=91),
            ):
                # Create a session at the advanced clock so it is still live
                # while the original recovery receipt is expired.
                later_login_at_expiry = client.post("/auth/login", json={"password": password})
                self.assertEqual(later_login_at_expiry.status_code, 200)
                later_token_at_expiry = later_login_at_expiry.json()["access_token"]
                expired = client.post(
                    "/auth/sessions/recover/status",
                    json={"recovery_id": recovery_id},
                    headers={"Idempotency-Key": recovery_id},
                )
                self.assertEqual(expired.status_code, 410)
                expired_replay = client.post(
                    "/auth/sessions/recover",
                    json={"password": password, "recovery_id": recovery_id, "attempt_id": "11111111111111111111111111111111"},
                    headers={"Idempotency-Key": recovery_id},
                )
                self.assertEqual(expired_replay.status_code, 410)
                self.assertEqual(
                    client.get(
                        "/auth/session",
                        headers={"Authorization": f"Bearer {later_token_at_expiry}"},
                    ).status_code,
                    200,
                )
                with client.app.state.database.connection() as connection:
                    expired_tombstone = connection.execute(
                        "SELECT value FROM core_metadata WHERE key=?",
                        (expected_receipt_key,),
                    ).fetchone()
                self.assertEqual(expired_tombstone["value"], '{"status":"expired"}')
            self.assertEqual(
                client.get(
                    "/auth/session",
                    headers={"Authorization": f"Bearer {later_token_at_expiry}"},
                ).status_code,
                200,
            )
            second_id = "b" * 32
            second_recovery = client.post(
                "/auth/sessions/recover",
                json={"password": password, "recovery_id": second_id, "attempt_id": "33333333333333333333333333333333"},
                headers={"Idempotency-Key": second_id},
            )
            self.assertEqual(second_recovery.status_code, 200)
            with client.app.state.database.connection() as connection:
                all_receipts = connection.execute(
                    "SELECT key, value FROM core_metadata "
                    "WHERE key LIKE 'owner_session_recovery:%'"
                ).fetchall()
            expected_keys = {
                "owner_session_recovery:"
                + identity_module.hashlib.sha256(value.encode("ascii")).hexdigest()
                for value in (recovery_id, second_id)
            }
            self.assertEqual({row["key"] for row in all_receipts}, expected_keys)
            self.assertNotIn(recovery_id, all_receipts[0]["value"])
            self.assertNotIn(second_id, all_receipts[1]["value"])
            self.assertEqual(
                sum('"status":"expired"' in row["value"] for row in all_receipts),
                1,
            )

            # A lost 401 followed by a retry with the same operation ID must
            # count one failed password attempt, while a later correct password
            # may still complete that operation.
            failed_recovery_id = "e" * 32
            wrong_attempt = {
                "password": "incorrect owner password",
                "recovery_id": failed_recovery_id,
                "attempt_id": "44444444444444444444444444444444",
            }
            wrong_headers = {"Idempotency-Key": failed_recovery_id}
            first_rejection = client.post(
                "/auth/sessions/recover",
                json=wrong_attempt,
                headers=wrong_headers,
            )
            self.assertEqual(first_rejection.status_code, 401)
            with client.app.state.database.connection() as connection:
                first_failure_count = connection.execute(
                    "SELECT failed_attempts FROM owner_credentials WHERE singleton_id=1"
                ).fetchone()["failed_attempts"]
            self.assertEqual(first_failure_count, 1)

            retried_rejection = client.post(
                "/auth/sessions/recover",
                json=wrong_attempt,
                headers=wrong_headers,
            )
            self.assertEqual(retried_rejection.status_code, 401)
            with client.app.state.database.connection() as connection:
                retry_failure_count = connection.execute(
                    "SELECT failed_attempts FROM owner_credentials WHERE singleton_id=1"
                ).fetchone()["failed_attempts"]
            self.assertEqual(retry_failure_count, first_failure_count)

            # A different password is a distinct guess even when the caller
            # reuses the same recovery operation identifier.
            different_guess = client.post(
                "/auth/sessions/recover",
                json={
                    "password": "another incorrect owner password",
                    "recovery_id": failed_recovery_id,
                    "attempt_id": "44444444444444444444444444444444",
                },
                headers=wrong_headers,
            )
            self.assertEqual(different_guess.status_code, 401)
            with client.app.state.database.connection() as connection:
                distinct_failure_count = connection.execute(
                    "SELECT failed_attempts FROM owner_credentials WHERE singleton_id=1"
                ).fetchone()["failed_attempts"]
            self.assertEqual(distinct_failure_count, 2)

            # A retry of either already-counted password remains deduplicated,
            # even after another failed password submission for this operation.
            retried_first_guess = client.post(
                "/auth/sessions/recover",
                json=wrong_attempt,
                headers=wrong_headers,
            )
            self.assertEqual(retried_first_guess.status_code, 401)
            with client.app.state.database.connection() as connection:
                after_retry_count = connection.execute(
                    "SELECT failed_attempts FROM owner_credentials WHERE singleton_id=1"
                ).fetchone()["failed_attempts"]
            self.assertEqual(after_retry_count, distinct_failure_count)

            # The same wrong password submitted as a new user attempt must
            # count again because its attempt identifier is fresh.
            repeated_password_new_attempt = client.post(
                "/auth/sessions/recover",
                json={
                    "password": "another incorrect owner password",
                    "recovery_id": failed_recovery_id,
                    "attempt_id": "88888888888888888888888888888888",
                },
                headers=wrong_headers,
            )
            self.assertEqual(repeated_password_new_attempt.status_code, 401)
            with client.app.state.database.connection() as connection:
                fresh_attempt_count = connection.execute(
                    "SELECT failed_attempts FROM owner_credentials WHERE singleton_id=1"
                ).fetchone()["failed_attempts"]
            self.assertEqual(fresh_attempt_count, 3)

            # A second operation must not overwrite the first operation's
            # retry record; replaying A after B still deduplicates correctly.
            second_recovery_id = "a" * 32
            second_operation = client.post(
                "/auth/sessions/recover",
                json={
                    "password": "third incorrect owner password",
                    "recovery_id": second_recovery_id,
                    "attempt_id": "66666666666666666666666666666666",
                },
                headers={"Idempotency-Key": second_recovery_id},
            )
            self.assertEqual(second_operation.status_code, 401)
            with client.app.state.database.connection() as connection:
                second_operation_count = connection.execute(
                    "SELECT failed_attempts FROM owner_credentials WHERE singleton_id=1"
                ).fetchone()["failed_attempts"]
            self.assertEqual(second_operation_count, 4)
            retried_second_guess = client.post(
                "/auth/sessions/recover",
                json={
                    "password": "another incorrect owner password",
                    "recovery_id": failed_recovery_id,
                    "attempt_id": "44444444444444444444444444444444",
                },
                headers=wrong_headers,
            )
            self.assertEqual(retried_second_guess.status_code, 401)
            with client.app.state.database.connection() as connection:
                cross_operation_count = connection.execute(
                    "SELECT failed_attempts FROM owner_credentials WHERE singleton_id=1"
                ).fetchone()["failed_attempts"]
            self.assertEqual(cross_operation_count, second_operation_count)
            with client.app.state.database.connection() as connection:
                stored_failure_marker = connection.execute(
                    "SELECT value FROM core_metadata WHERE key=?",
                    (
                        "owner_session_recovery_failure:"
                        + hashlib.sha256(failed_recovery_id.encode("ascii")).hexdigest(),
                    ),
                ).fetchone()["value"]
            self.assertNotIn("incorrect owner password", stored_failure_marker)
            self.assertNotIn("44444444444444444444444444444444", stored_failure_marker)

            corrected_attempt = client.post(
                "/auth/sessions/recover",
                json={
                    "password": password,
                    "recovery_id": failed_recovery_id,
                    "attempt_id": "77777777777777777777777777777777",
                },
                headers=wrong_headers,
            )
            self.assertEqual(corrected_attempt.status_code, 200)
            with client.app.state.database.connection() as connection:
                final_failure_count = connection.execute(
                    "SELECT failed_attempts FROM owner_credentials WHERE singleton_id=1"
                ).fetchone()["failed_attempts"]
                failure_marker = connection.execute(
                    "SELECT value FROM core_metadata WHERE key=?",
                    (
                        "owner_session_recovery_failure:"
                        + hashlib.sha256(failed_recovery_id.encode("ascii")).hexdigest(),
                    ),
                ).fetchone()
            self.assertEqual(final_failure_count, 0)
            self.assertIsNotNone(failure_marker)
            # A delayed retransmission of an already-counted wrong password
            # remains idempotent even after a corrected password commits.
            delayed_wrong_retry = client.post(
                "/auth/sessions/recover",
                json=wrong_attempt,
                headers=wrong_headers,
            )
            self.assertEqual(delayed_wrong_retry.status_code, 401)
            with client.app.state.database.connection() as connection:
                delayed_retry_count = connection.execute(
                    "SELECT failed_attempts FROM owner_credentials WHERE singleton_id=1"
                ).fetchone()["failed_attempts"]
            self.assertEqual(delayed_retry_count, 0)
            # A successful recovery keeps retry history for both this operation
            # and another operation until their original five-minute expiry.
            with client.app.state.database.connection() as connection:
                unrelated_marker = connection.execute(
                    "SELECT value FROM core_metadata WHERE key=?",
                    (
                        "owner_session_recovery_failure:"
                        + hashlib.sha256(second_recovery_id.encode("ascii")).hexdigest(),
                    ),
                ).fetchone()
            self.assertIsNotNone(unrelated_marker)

    def test_recovery_failure_marker_decoder_handles_deeply_nested_json(self) -> None:
        deeply_nested = "[" * 1200 + "0" + "]" * 1200
        self.assertEqual(identity_module._decode_recovery_failure_marker(deeply_nested), {})

    def test_recovery_prunes_deeply_nested_failure_marker_without_http_500(self) -> None:
        secret = "s" * 48
        password = "a sufficiently long owner password"
        recovery_id = "f" * 32
        foreign_recovery_id = "e" * 32
        foreign_marker_key = (
            "owner_session_recovery_failure:"
            + hashlib.sha256(foreign_recovery_id.encode("ascii")).hexdigest()
        )
        deeply_nested = "[" * 1200 + "0" + "]" * 1200
        with self.client(secret) as client:
            self.assertEqual(
                client.post(
                    "/auth/setup",
                    json={"password": password},
                    headers={"X-GLAFIRA-Setup-Token": secret},
                ).status_code,
                201,
            )
            with client.app.state.database.connection() as connection:
                connection.execute(
                    "INSERT INTO core_metadata(key, value) VALUES (?, ?)",
                    (foreign_marker_key, deeply_nested),
                )
            response = client.post(
                "/auth/sessions/recover",
                json={
                    "password": "incorrect owner password",
                    "recovery_id": recovery_id,
                    "attempt_id": "a" * 32,
                },
                headers={"Idempotency-Key": recovery_id},
            )
            self.assertEqual(response.status_code, 401)
            with client.app.state.database.connection() as connection:
                pruned = connection.execute(
                    "SELECT value FROM core_metadata WHERE key=?",
                    (foreign_marker_key,),
                ).fetchone()
            self.assertIsNone(pruned)

    def test_recovery_retry_history_survives_login_counter_reset(self) -> None:
        secret = "t" * 48
        password = "a sufficiently long owner password"
        recovery_id = "f" * 32
        headers = {"Idempotency-Key": recovery_id}
        first_attempt = {
            "password": "incorrect owner password",
            "recovery_id": recovery_id,
            "attempt_id": "1" * 32,
        }
        with self.client(secret) as client:
            self.assertEqual(
                client.post(
                    "/auth/setup",
                    json={"password": password},
                    headers={"X-GLAFIRA-Setup-Token": secret},
                ).status_code,
                201,
            )
            # Four distinct guesses fill most of the initial lockout window.
            for digit in "1234":
                response = client.post(
                    "/auth/sessions/recover",
                    json={**first_attempt, "attempt_id": digit * 32},
                    headers=headers,
                )
                self.assertEqual(response.status_code, 401)

            # A successful normal login resets the counter, but must not erase
            # the still-live retry IDs for the earlier recovery submissions.
            login = client.post("/auth/login", json={"password": password})
            self.assertEqual(login.status_code, 200)
            with client.app.state.database.connection() as connection:
                self.assertEqual(
                    connection.execute(
                        "SELECT failed_attempts FROM owner_credentials WHERE singleton_id=1"
                    ).fetchone()["failed_attempts"],
                    0,
                )

            for digit in "56":
                response = client.post(
                    "/auth/sessions/recover",
                    json={**first_attempt, "attempt_id": digit * 32},
                    headers=headers,
                )
                self.assertEqual(response.status_code, 401)

            # The oldest submission is still within the five-minute retry
            # window. Replaying it must not count as a seventh guess.
            replay = client.post(
                "/auth/sessions/recover",
                json={**first_attempt, "attempt_id": "1" * 32},
                headers=headers,
            )
            self.assertEqual(replay.status_code, 401)
            with client.app.state.database.connection() as connection:
                failure_count = connection.execute(
                    "SELECT failed_attempts FROM owner_credentials WHERE singleton_id=1"
                ).fetchone()["failed_attempts"]
            self.assertEqual(failure_count, 2)

            # Reach the lockout threshold, then submit one new attempt during
            # cooldown. It must be recorded for replay deduplication without
            # consuming another failure.
            for digit in "789":
                response = client.post(
                    "/auth/sessions/recover",
                    json={**first_attempt, "attempt_id": digit * 32},
                    headers=headers,
                )
                self.assertEqual(response.status_code, 401)
            cooldown_attempt = {**first_attempt, "attempt_id": "a" * 32}
            with self.assertLogs("glafira.auth", level="WARNING") as recovery_logs:
                cooldown_rejection = client.post(
                    "/auth/sessions/recover",
                    json=cooldown_attempt,
                    headers=headers,
                )
            self.assertEqual(cooldown_rejection.status_code, 401)
            rejection_events = [
                entry for entry in recovery_logs.output
                if "owner_session_recovery_rejected" in entry
            ]
            self.assertEqual(len(rejection_events), 1)
            with client.app.state.database.connection() as connection:
                cooldown_count = connection.execute(
                    "SELECT failed_attempts FROM owner_credentials WHERE singleton_id=1"
                ).fetchone()["failed_attempts"]
                cooldown_marker = connection.execute(
                    "SELECT value FROM core_metadata WHERE key=?",
                    (f"owner_session_recovery_failure:{hashlib.sha256(recovery_id.encode('ascii')).hexdigest()}",),
                ).fetchone()["value"]
            self.assertEqual(cooldown_count, 5)
            self.assertIn(hashlib.sha256(("a" * 32).encode("ascii")).hexdigest(), cooldown_marker)

            # Model a later successful authentication resetting the cooldown.
            # Replaying the same cooldown rejection must remain a no-op.
            with client.app.state.database.connection() as connection:
                connection.execute(
                    "UPDATE owner_credentials SET failed_attempts=0, locked_until=NULL WHERE singleton_id=1"
                )
            cooldown_replay = client.post(
                "/auth/sessions/recover",
                json=cooldown_attempt,
                headers=headers,
            )
            self.assertEqual(cooldown_replay.status_code, 401)
            with client.app.state.database.connection() as connection:
                after_cooldown_replay = connection.execute(
                    "SELECT failed_attempts FROM owner_credentials WHERE singleton_id=1"
                ).fetchone()["failed_attempts"]
            self.assertEqual(after_cooldown_replay, 0)

    def test_recovery_retry_history_capacity_preserves_live_attempts(self) -> None:
        secret = "r" * 48
        password = "a sufficiently long owner password"
        bad_password = "incorrect owner password"
        recovery_id = "c" * 32
        first_attempt_id = f"{1:032x}"
        recovery_key = hashlib.sha256(recovery_id.encode("ascii")).hexdigest()
        marker_key = f"owner_session_recovery_failure:{recovery_key}"
        expires_at = identity_module._stamp(datetime.now(timezone.utc) + timedelta(minutes=5))
        fingerprint = hmac.new(
            identity_module._RECOVERY_ATTEMPT_FINGERPRINT_KEY,
            bad_password.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        attempts = [
            {
                "attempt_id_hash": hashlib.sha256(
                    f"{index:032x}".encode("ascii")
                ).hexdigest(),
                "password_fingerprint": fingerprint,
                "expires_at": expires_at,
            }
            for index in range(1, 128)
        ]
        marker = json.dumps({"attempts": attempts, "expires_at": expires_at})
        with self.client(secret) as client:
            self.assertEqual(
                client.post(
                    "/auth/setup",
                    json={"password": password},
                    headers={"X-GLAFIRA-Setup-Token": secret},
                ).status_code,
                201,
            )
            with client.app.state.database.connection() as connection:
                connection.execute(
                    "UPDATE owner_credentials SET failed_attempts=2, locked_until=NULL "
                    "WHERE singleton_id=1"
                )
                connection.execute(
                    "INSERT INTO core_metadata(key, value) VALUES (?, ?)",
                    (marker_key, marker),
                )

            full_capacity = client.post(
                "/auth/sessions/recover",
                json={
                    "password": bad_password,
                    "recovery_id": recovery_id,
                    "attempt_id": "f" * 32,
                },
                headers={"Idempotency-Key": recovery_id},
            )
            self.assertEqual(full_capacity.status_code, 503)

            replay = client.post(
                "/auth/sessions/recover",
                json={
                    "password": bad_password,
                    "recovery_id": recovery_id,
                    "attempt_id": first_attempt_id,
                },
                headers={"Idempotency-Key": recovery_id},
            )
            self.assertEqual(replay.status_code, 401)
            with client.app.state.database.connection() as connection:
                credential_state = connection.execute(
                    "SELECT failed_attempts, locked_until FROM owner_credentials WHERE singleton_id=1"
                ).fetchone()
                retained = json.loads(
                    connection.execute(
                        "SELECT value FROM core_metadata WHERE key=?", (marker_key,)
                    ).fetchone()["value"]
                )["attempts"]
            self.assertEqual(credential_state["failed_attempts"], 5)
            self.assertIsNotNone(credential_state["locked_until"])
            self.assertGreater(
                identity_module._parse_utc_timestamp(credential_state["locked_until"]),
                datetime.now(timezone.utc),
            )
            self.assertEqual(len(retained), 127)
            self.assertEqual(
                retained[0]["attempt_id_hash"],
                hashlib.sha256(first_attempt_id.encode("ascii")).hexdigest(),
            )

    def test_global_recovery_retry_marker_capacity_does_not_evict_live_records(self) -> None:
        secret = "g" * 48
        password = "a sufficiently long owner password"
        bad_password = "incorrect owner password"
        expires_at = identity_module._stamp(datetime.now(timezone.utc) + timedelta(minutes=5))
        fingerprint = hmac.new(
            identity_module._RECOVERY_ATTEMPT_FINGERPRINT_KEY,
            bad_password.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        with self.client(secret) as client:
            self.assertEqual(
                client.post(
                    "/auth/setup",
                    json={"password": password},
                    headers={"X-GLAFIRA-Setup-Token": secret},
                ).status_code,
                201,
            )
            with client.app.state.database.connection() as connection:
                connection.execute(
                    "UPDATE owner_credentials SET failed_attempts=2, locked_until=NULL "
                    "WHERE singleton_id=1"
                )
                for index in range(1, 128):
                    recovery_id = f"{index:032x}"
                    key = "owner_session_recovery_failure:" + hashlib.sha256(
                        recovery_id.encode("ascii")
                    ).hexdigest()
                    attempt_id = f"{index:032x}"
                    marker = json.dumps(
                        {
                            "attempts": [
                                {
                                    "attempt_id_hash": hashlib.sha256(
                                        attempt_id.encode("ascii")
                                    ).hexdigest(),
                                    "password_fingerprint": fingerprint,
                                    "expires_at": expires_at,
                                }
                            ],
                            "expires_at": expires_at,
                        }
                    )
                    connection.execute(
                        "INSERT INTO core_metadata(key, value) VALUES (?, ?)",
                        (key, marker),
                    )

            recovery_id = "f" * 32
            response = client.post(
                "/auth/sessions/recover",
                json={
                    "password": bad_password,
                    "recovery_id": recovery_id,
                    "attempt_id": "e" * 32,
                },
                headers={"Idempotency-Key": recovery_id},
            )
            self.assertEqual(response.status_code, 503)
            first_recovery_id = f"{1:032x}"
            first_marker_key = "owner_session_recovery_failure:" + hashlib.sha256(
                first_recovery_id.encode("ascii")
            ).hexdigest()
            new_marker_key = "owner_session_recovery_failure:" + hashlib.sha256(
                recovery_id.encode("ascii")
            ).hexdigest()
            with client.app.state.database.connection() as connection:
                credential_state = connection.execute(
                    "SELECT failed_attempts, locked_until FROM owner_credentials WHERE singleton_id=1"
                ).fetchone()
                marker_count = connection.execute(
                    "SELECT COUNT(*) AS count FROM core_metadata "
                    "WHERE key GLOB 'owner_session_recovery_failure:*'"
                ).fetchone()["count"]
                first_marker_exists = connection.execute(
                    "SELECT 1 FROM core_metadata WHERE key=?", (first_marker_key,)
                ).fetchone() is not None
                new_marker_exists = connection.execute(
                    "SELECT 1 FROM core_metadata WHERE key=?", (new_marker_key,)
                ).fetchone() is not None
            self.assertEqual(credential_state["failed_attempts"], 5)
            self.assertIsNotNone(credential_state["locked_until"])
            self.assertGreater(
                identity_module._parse_utc_timestamp(credential_state["locked_until"]),
                datetime.now(timezone.utc),
            )
            self.assertEqual(marker_count, 127)
            self.assertTrue(first_marker_exists)
            self.assertFalse(new_marker_exists)

    def test_recovery_receipt_replay_preserves_unrelated_failure_retry_markers(self) -> None:
        secret = "s" * 48
        password = "a sufficiently long owner password"
        with self.client(secret) as client:
            self.assertEqual(
                client.post(
                    "/auth/setup",
                    json={"password": password},
                    headers={"X-GLAFIRA-Setup-Token": secret},
                ).status_code,
                201,
            )
            committed_id = "a" * 32
            committed = client.post(
                "/auth/sessions/recover",
                json={
                    "password": password,
                    "recovery_id": committed_id,
                    "attempt_id": "1" * 32,
                },
                headers={"Idempotency-Key": committed_id},
            )
            self.assertEqual(committed.status_code, 200)

            failed_id = "b" * 32
            failed_attempt = {
                "password": "incorrect owner password",
                "recovery_id": failed_id,
                "attempt_id": "2" * 32,
            }
            failed_headers = {"Idempotency-Key": failed_id}
            first_failure = client.post(
                "/auth/sessions/recover",
                json=failed_attempt,
                headers=failed_headers,
            )
            self.assertEqual(first_failure.status_code, 401)
            with client.app.state.database.connection() as connection:
                before_replay = connection.execute(
                    "SELECT failed_attempts FROM owner_credentials WHERE singleton_id=1"
                ).fetchone()["failed_attempts"]
            self.assertEqual(before_replay, 1)

            receipt_replay = client.post(
                "/auth/sessions/recover",
                json={
                    "password": password,
                    "recovery_id": committed_id,
                    "attempt_id": "3" * 32,
                },
                headers={"Idempotency-Key": committed_id},
            )
            self.assertEqual(receipt_replay.status_code, 200)

            retried_failure = client.post(
                "/auth/sessions/recover",
                json=failed_attempt,
                headers=failed_headers,
            )
            self.assertEqual(retried_failure.status_code, 401)
            with client.app.state.database.connection() as connection:
                after_retry = connection.execute(
                    "SELECT failed_attempts FROM owner_credentials WHERE singleton_id=1"
                ).fetchone()["failed_attempts"]
            self.assertEqual(after_retry, before_replay)

    def test_recovery_status_rejects_malformed_expiry_timestamp(self) -> None:
        database = Database(Path(self.directory.name) / "recovery-malformed-expiry.sqlite3")
        database.initialize()
        store = IdentityStore(database)
        recovery_id = "f" * 32
        recovery_key = hashlib.sha256(recovery_id.encode("ascii")).hexdigest()
        with database.connection() as connection:
            connection.execute(
                "INSERT INTO core_metadata(key, value) VALUES (?, ?)",
                (
                    f"owner_session_recovery:{recovery_key}",
                    json.dumps(
                        {
                            "revoked_sessions": 1,
                            "completed_at": identity_module._stamp(),
                            "expires_at": "",
                        }
                    ),
                ),
            )

        with self.assertRaises(identity_module.IdentityRecoveryReceiptUnavailableError):
            store.get_recovery_receipt(recovery_id)

    def test_successful_login_compacts_expired_recovery_receipts(self) -> None:
        secret = "m" * 48
        password = "a sufficiently long owner password"
        recovery_id = "9" * 32
        with self.client(secret) as client:
            self.assertEqual(
                client.post(
                    "/auth/setup",
                    json={"password": password},
                    headers={"X-GLAFIRA-Setup-Token": secret},
                ).status_code,
                201,
            )
            now = datetime.now(timezone.utc)
            receipt_key = (
                "owner_session_recovery:"
                + hashlib.sha256(recovery_id.encode("ascii")).hexdigest()
            )
            expired_receipt = json.dumps(
                {
                    "revoked_sessions": 1,
                    "completed_at": identity_module._stamp(now - timedelta(days=91)),
                    "expires_at": identity_module._stamp(now - timedelta(days=1)),
                },
                separators=(",", ":"),
                sort_keys=True,
            )
            with client.app.state.database.connection() as connection:
                connection.execute(
                    "INSERT INTO core_metadata(key, value) VALUES (?, ?)",
                    (receipt_key, expired_receipt),
                )

            login = client.post("/auth/login", json={"password": password})
            self.assertEqual(login.status_code, 200)
            with client.app.state.database.connection() as connection:
                stored = connection.execute(
                    "SELECT value FROM core_metadata WHERE key=?", (receipt_key,)
                ).fetchone()
            self.assertEqual(stored["value"], '{"status":"expired"}')

    def test_recovery_receipt_normalizes_validated_completion_timestamp(self) -> None:
        database = Database(Path(self.directory.name) / "recovery-completion-time.sqlite3")
        database.initialize()
        store = IdentityStore(database)
        recovery_id = "6" * 32
        recovery_key = hashlib.sha256(recovery_id.encode("ascii")).hexdigest()
        completed_at = "2026-12-07 10:00:00+00:00"
        expires_at = identity_module._stamp(
            datetime(2027, 3, 7, 10, 0, tzinfo=timezone.utc)
        )
        with database.connection() as connection:
            connection.execute(
                "INSERT INTO core_metadata(key, value) VALUES (?, ?)",
                (
                    f"owner_session_recovery:{recovery_key}",
                    json.dumps(
                        {
                            "status": "committed",
                            "revoked_sessions": 2,
                            "completed_at": completed_at,
                            "expires_at": expires_at,
                        }
                    ),
                ),
            )
        receipt = store.get_recovery_receipt(recovery_id)
        self.assertIsNotNone(receipt)
        self.assertEqual(receipt["completed_at"], "2026-12-07T10:00:00.000Z")

    def test_recovery_compaction_and_lookup_handle_deeply_nested_receipts(self) -> None:
        database = Database(Path(self.directory.name) / "recovery-compaction-nested.sqlite3")
        database.initialize()
        recovery_id = "8" * 32
        recovery_key = hashlib.sha256(recovery_id.encode("ascii")).hexdigest()
        key = f"owner_session_recovery:{recovery_key}"
        deeply_nested = "[" * 1200 + "]" * 1200
        store = IdentityStore(database)
        with database.connection() as connection:
            connection.execute(
                "INSERT INTO core_metadata(key, value) VALUES (?, ?)",
                (key, deeply_nested),
            )
            IdentityStore._compact_expired_recovery_receipts(
                connection,
                identity_module._stamp(),
            )
            stored = connection.execute(
                "SELECT value FROM core_metadata WHERE key=?",
                (key,),
            ).fetchone()["value"]
        self.assertEqual(stored, deeply_nested)
        with self.assertRaises(identity_module.IdentityRecoveryReceiptUnavailableError):
            store.get_recovery_receipt(recovery_id)

    def test_recovery_replay_fails_closed_for_deeply_nested_receipt(self) -> None:
        secret = "w" * 48
        password = "a sufficiently long owner password"
        recovery_id = "7" * 32
        attempt_id = "b" * 32
        with self.client(secret) as client:
            self.assertEqual(
                client.post(
                    "/auth/setup",
                    json={"password": password},
                    headers={"X-GLAFIRA-Setup-Token": secret},
                ).status_code,
                201,
            )
            receipt_key = (
                "owner_session_recovery:"
                + hashlib.sha256(recovery_id.encode("ascii")).hexdigest()
            )
            with client.app.state.database.connection() as connection:
                connection.execute(
                    "INSERT INTO core_metadata(key, value) VALUES (?, ?)",
                    (receipt_key, "[" * 1200 + "]" * 1200),
                )
            response = client.post(
                "/auth/sessions/recover",
                json={
                    "password": password,
                    "recovery_id": recovery_id,
                    "attempt_id": attempt_id,
                },
                headers={"Idempotency-Key": recovery_id},
            )
        self.assertEqual(response.status_code, 503)
        self.assertIn("receipt is unreadable", response.json()["detail"])

    def test_recovery_compaction_does_not_tombstone_malformed_receipt(self) -> None:
        database = Database(Path(self.directory.name) / "recovery-compaction-malformed.sqlite3")
        database.initialize()
        recovery_id = "9" * 32
        recovery_key = hashlib.sha256(recovery_id.encode("ascii")).hexdigest()
        key = f"owner_session_recovery:{recovery_key}"
        malformed = json.dumps(
            {
                "revoked_sessions": 1,
                "completed_at": identity_module._stamp(),
                "expires_at": "",
            }
        )
        with database.connection() as connection:
            connection.execute(
                "INSERT INTO core_metadata(key, value) VALUES (?, ?)",
                (key, malformed),
            )
            IdentityStore._compact_expired_recovery_receipts(
                connection,
                identity_module._stamp(),
            )
            stored = connection.execute(
                "SELECT value FROM core_metadata WHERE key=?",
                (key,),
            ).fetchone()["value"]
        self.assertEqual(stored, malformed)

    def test_recovery_receipt_followup_handles_sqlite_busy_and_expiry(self) -> None:
        secret = "r" * 48
        password = "a sufficiently long owner password"
        recovery_id = "c" * 32
        with self.client(secret) as client:
            self.assertEqual(
                client.post(
                    "/auth/setup",
                    json={"password": password},
                    headers={"X-GLAFIRA-Setup-Token": secret},
                ).status_code,
                201,
            )
            login = client.post("/auth/login", json={"password": password})
            self.assertEqual(login.status_code, 200)

            with patch.object(
                IdentityStore,
                "get_recovery_receipt",
                side_effect=sqlite3.OperationalError("database is locked"),
            ):
                busy = client.post(
                    "/auth/sessions/recover",
                    json={"password": password, "recovery_id": recovery_id, "attempt_id": "11111111111111111111111111111111"},
                    headers={"Idempotency-Key": recovery_id},
                )
            self.assertEqual(busy.status_code, 503)
            self.assertEqual(busy.headers.get("retry-after"), "1")

            saturated_id = "d" * 32
            with patch.object(
                IdentityStore,
                "get_recovery_receipt",
                side_effect=IdentityBusyError("Authentication capacity is temporarily exhausted"),
            ):
                saturated = client.post(
                    "/auth/sessions/recover",
                    json={"password": password, "recovery_id": saturated_id, "attempt_id": "88888888888888888888888888888888"},
                    headers={"Idempotency-Key": saturated_id},
                )
            self.assertEqual(saturated.status_code, 503)
            self.assertEqual(saturated.headers.get("retry-after"), "1")

            # Simulate expiry between the idempotent replay check and the
            # endpoint's follow-up receipt lookup.
            with patch.object(
                IdentityStore,
                "get_recovery_receipt",
                return_value={"status": "expired"},
            ):
                expired = client.post(
                    "/auth/sessions/recover",
                    json={"password": password, "recovery_id": recovery_id, "attempt_id": "11111111111111111111111111111111"},
                    headers={"Idempotency-Key": recovery_id},
                )
            self.assertEqual(expired.status_code, 410)

            with patch.object(
                IdentityStore,
                "get_recovery_receipt",
                side_effect=IdentityBusyError("Authentication capacity is temporarily exhausted"),
            ):
                status_busy = client.post(
                    "/auth/sessions/recover/status",
                    json={"recovery_id": recovery_id},
                    headers={"Idempotency-Key": recovery_id},
                )
            self.assertEqual(status_busy.status_code, 503)
            self.assertEqual(status_busy.headers.get("retry-after"), "1")

    def test_invalid_password_cannot_recover_sessions(self) -> None:
        secret = "n" * 48
        password = "a sufficiently long owner password"
        with self.client(secret) as client:
            self.assertEqual(
                client.post(
                    "/auth/setup",
                    json={"password": password},
                    headers={"X-GLAFIRA-Setup-Token": secret},
                ).status_code,
                201,
            )
            login = client.post("/auth/login", json={"password": password})
            token = login.json()["access_token"]
            legacy_password_only = client.post(
                "/auth/sessions/recover",
                json={"password": password},
            )
            self.assertEqual(legacy_password_only.status_code, 422)
            malformed = client.post(
                "/auth/sessions/recover",
                json={"password": password, "recovery_id": "not-a-random-id", "attempt_id": "99999999999999999999999999999999"},
                headers={"Idempotency-Key": "not-a-random-id"},
            )
            self.assertEqual(malformed.status_code, 422)
            missing_receipt = client.post(
                "/auth/sessions/recover/status",
                json={"recovery_id": "c" * 32},
                headers={"Idempotency-Key": "c" * 32},
            )
            self.assertEqual(missing_receipt.status_code, 404)
            recovery = client.post(
                "/auth/sessions/recover",
                json={"password": "incorrect owner password", "recovery_id": "b" * 32, "attempt_id": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"},
                headers={"Idempotency-Key": "b" * 32},
            )
            self.assertEqual(recovery.status_code, 401)
            self.assertEqual(
                client.get("/auth/session", headers={"Authorization": f"Bearer {token}"}).status_code,
                200,
            )

    def test_verification_slot_is_released_when_cooldown_lookup_fails(self) -> None:
        database = Database(Path(self.directory.name) / "cooldown-read-error.sqlite3")
        database.initialize()
        slots = __import__("threading").BoundedSemaphore(1)
        with patch.object(identity_module, "_AUTH_VERIFY_SLOTS", slots), patch.object(
            identity_module,
            "_owner_cooldown_active",
            side_effect=[False, sqlite3.OperationalError("database is locked")],
        ):
            with self.assertRaises(sqlite3.OperationalError):
                identity_module._acquire_verification_slot(database)
            self.assertTrue(slots.acquire(blocking=False))
            slots.release()

    def test_verification_slot_wait_budget_includes_initial_cooldown_lookup(self) -> None:
        class Clock:
            now = 100.0

            def monotonic(self) -> float:
                return self.now

        class RecordingSemaphore:
            timeout: float | None = None

            def acquire(self, timeout: float | None = None) -> bool:
                self.timeout = timeout
                return False

            def release(self) -> None:
                raise AssertionError("an unacquired verification slot must not be released")

        clock = Clock()
        semaphore = RecordingSemaphore()

        def slow_no_cooldown_lookup(database) -> bool:
            clock.now += 0.05
            return False

        with patch.object(identity_module.time, "monotonic", side_effect=clock.monotonic), patch.object(
            identity_module, "_AUTH_VERIFY_SLOTS", semaphore
        ), patch.object(
            identity_module, "_AUTH_VERIFY_SLOT_WAIT_SECONDS", 0.2
        ), patch.object(
            identity_module, "_owner_cooldown_active", side_effect=slow_no_cooldown_lookup
        ):
            with self.assertRaises(IdentityBusyError):
                identity_module._acquire_verification_slot(object())

        self.assertAlmostEqual(semaphore.timeout, 0.15, delta=0.001)

    def test_correct_cooldown_login_waits_for_a_free_argon_slot(self) -> None:
        import threading

        database = Database(Path(self.directory.name) / "cooldown-slot.sqlite3")
        database.initialize()
        store = IdentityStore(database)
        password = "a sufficiently long owner password"
        store.setup_owner(password)
        with database.connection() as connection:
            connection.execute(
                "UPDATE owner_credentials SET failed_attempts=5, locked_until=? WHERE singleton_id=1",
                (identity_module._stamp(identity_module._now() + timedelta(minutes=5)),),
            )
        slots = threading.BoundedSemaphore(2)
        slots.acquire()
        slots.acquire()
        release_timer = threading.Timer(0.05, slots.release)
        release_timer.start()
        try:
            with patch.object(identity_module, "_AUTH_VERIFY_SLOTS", slots), patch.object(
                identity_module, "_AUTH_VERIFY_SLOT_WAIT_SECONDS", 0.5
            ), patch.object(identity_module, "_LAST_COOLDOWN_VERIFY_COMPLETED_AT", None), patch.object(
                identity_module, "_COOLDOWN_VERIFY_INTERVAL_SECONDS", 0.0
            ):
                token = store.authenticate(password)
        finally:
            release_timer.join(timeout=1)
            slots.release()
        self.assertIsNotNone(token)

    def test_login_refreshes_expiry_after_slow_password_verification(self) -> None:
        import time

        database = Database(Path(self.directory.name) / "expiry-refresh.sqlite3")
        database.initialize()
        store = IdentityStore(database)
        password = "a sufficiently long owner password"
        store.setup_owner(password)
        expiry = identity_module._stamp(identity_module._now() + timedelta(milliseconds=10))
        with database.connection() as connection:
            for index in range(identity_module._MAX_ACTIVE_SESSIONS):
                connection.execute(
                    """INSERT INTO auth_sessions(
                           session_id, token_hash, created_at, expires_at, absolute_expires_at
                       ) VALUES (?, ?, ?, ?, ?)""",
                    (
                        f"old-{index}", f"hash-{index}", identity_module._stamp(),
                        expiry,
                        identity_module._stamp(
                            identity_module._now() + timedelta(days=7)
                        ),
                    ),
                )

        class SlowVerifier:
            def verify(self, encoded: str, candidate: str) -> bool:
                time.sleep(0.03)
                return candidate == password

        with patch.object(identity_module, "_PASSWORDS", SlowVerifier()):
            token = store.authenticate(password)
        self.assertIsNotNone(token)
        with database.connection() as connection:
            active = connection.execute(
                "SELECT COUNT(*) FROM auth_sessions WHERE revoked_at IS NULL AND expires_at > ?",
                (identity_module._stamp(),),
            ).fetchone()[0]
        self.assertEqual(active, 1)

    def test_cooldown_admission_rejects_overloaded_or_impossible_queue_immediately(self) -> None:
        import time
        from collections import deque

        full_queue = deque(range(identity_module._MAX_COOLDOWN_ADMISSION_QUEUE))
        with patch.object(identity_module, "_COOLDOWN_ADMISSION_QUEUE", full_queue):
            with self.assertRaises(IdentityBusyError):
                identity_module._acquire_cooldown_admission(time.monotonic() + 30.0)
        self.assertEqual(len(full_queue), identity_module._MAX_COOLDOWN_ADMISSION_QUEUE)

        delayed_queue = deque(range(5))
        with patch.object(identity_module, "_COOLDOWN_ADMISSION_QUEUE", delayed_queue), patch.object(
            identity_module, "_COOLDOWN_VERIFY_INTERVAL_SECONDS", 1.0
        ):
            with self.assertRaises(IdentityBusyError):
                identity_module._acquire_cooldown_admission(time.monotonic() + 4.0)
        self.assertEqual(len(delayed_queue), 5)

    def test_locally_acquired_cooldown_ticket_is_released_on_every_exit(self) -> None:
        import time
        from collections import deque

        database = Database(Path(self.directory.name) / "local-cooldown-ticket.sqlite3")
        database.initialize()
        store = IdentityStore(database)
        password = "a sufficiently long owner password"
        store.setup_owner(password)
        with database.connection() as connection:
            encoded = connection.execute(
                "SELECT password_hash FROM owner_credentials WHERE singleton_id=1"
            ).fetchone()[0]
            connection.execute(
                "UPDATE owner_credentials SET failed_attempts=5, locked_until=? WHERE singleton_id=1",
                (identity_module._stamp(identity_module._now() + timedelta(minutes=5)),),
            )

        timeout_queue = deque()
        with patch.object(identity_module, "_COOLDOWN_ADMISSION_QUEUE", timeout_queue), patch.object(
            identity_module, "_COOLDOWN_VERIFY_INTERVAL_SECONDS", 1.0
        ), patch.object(
            identity_module, "_LAST_COOLDOWN_VERIFY_COMPLETED_AT", time.monotonic()
        ):
            with self.assertRaises(IdentityBusyError):
                IdentityStore._verify_password(
                    encoded, "incorrect password", None, time.monotonic() + 0.05, database
                )
        self.assertEqual(len(timeout_queue), 0, "a timed-out local ticket must be released")

        success_queue = deque()
        with patch.object(identity_module, "_COOLDOWN_ADMISSION_QUEUE", success_queue), patch.object(
            identity_module, "_COOLDOWN_VERIFY_INTERVAL_SECONDS", 0.0
        ), patch.object(identity_module, "_LAST_COOLDOWN_VERIFY_COMPLETED_AT", None):
            self.assertTrue(
                IdentityStore._verify_password(
                    encoded, password, None, time.monotonic() + 3.0, database
                )
            )
        self.assertEqual(len(success_queue), 0, "a successful local ticket must be released")

    def test_session_checks_use_reserved_executor_when_general_auth_pool_is_saturated(self) -> None:
        import threading

        secret = "s" * 48
        password = "a sufficiently long owner password"
        with self.client(secret) as client:
            setup = client.post(
                "/auth/setup",
                json={"password": password},
                headers={"X-GLAFIRA-Setup-Token": secret},
            )
            self.assertEqual(setup.status_code, 201)
            login = client.post("/auth/login", json={"password": password})
            self.assertEqual(login.status_code, 200)
            token = login.json()["access_token"]

            general_executor = ThreadPoolExecutor(max_workers=1)
            release_worker = threading.Event()
            worker_started = threading.Event()

            def occupy_general_worker() -> None:
                worker_started.set()
                release_worker.wait(timeout=3)

            blocked = general_executor.submit(occupy_general_worker)
            self.assertTrue(worker_started.wait(timeout=1))
            try:
                with patch.object(
                    general_executor,
                    "submit",
                    side_effect=AssertionError("session inspection must not use the general executor"),
                ), patch.object(identity_api_module, "_AUTH_GENERAL_EXECUTOR", general_executor):
                    response = client.get(
                        "/auth/session",
                        headers={"Authorization": f"Bearer {token}"},
                    )
                self.assertEqual(response.status_code, 200)
                self.assertTrue(response.json()["authenticated"])
            finally:
                release_worker.set()
                blocked.result(timeout=2)
                general_executor.shutdown(wait=True)

    def test_cooldown_queue_reserves_one_slot_for_session_recovery(self) -> None:
        import time
        import threading
        from collections import deque

        queue = deque(range(identity_module._MAX_COOLDOWN_ADMISSION_QUEUE - 1))
        admitted = threading.Event()
        result = []
        errors = []

        def admit_recovery() -> None:
            try:
                ticket = identity_module._acquire_cooldown_admission(
                    time.monotonic() + 2.0, reserve_recovery_slot=True
                )
                result.append(ticket)
            except BaseException as error:
                errors.append(error)
            finally:
                admitted.set()

        with patch.object(identity_module, "_COOLDOWN_ADMISSION_QUEUE", queue), patch.object(
            identity_module, "_COOLDOWN_NEXT_TICKET", 100
        ), patch.object(identity_module, "_COOLDOWN_VERIFY_INTERVAL_SECONDS", 0.0):
            with self.assertRaises(IdentityBusyError):
                identity_module._acquire_cooldown_admission(time.monotonic() + 2.0)
            worker = threading.Thread(target=admit_recovery)
            worker.start()
            queue_length = 0
            try:
                deadline = time.monotonic() + 1.0
                while len(queue) < identity_module._MAX_COOLDOWN_ADMISSION_QUEUE and time.monotonic() < deadline:
                    time.sleep(0.005)
                queue_length = len(queue)
                with identity_module._COOLDOWN_ADMISSION_CONDITION:
                    while queue and queue[0] != 100:
                        queue.popleft()
                    identity_module._COOLDOWN_ADMISSION_CONDITION.notify_all()
                self.assertTrue(admitted.wait(timeout=1.0))
            finally:
                with identity_module._COOLDOWN_ADMISSION_CONDITION:
                    while queue and queue[0] != 100:
                        queue.popleft()
                    identity_module._COOLDOWN_ADMISSION_CONDITION.notify_all()
                worker.join(timeout=2.0)
                if result:
                    identity_module._release_cooldown_admission(result[0])
            self.assertFalse(worker.is_alive())
            self.assertEqual(queue_length, identity_module._MAX_COOLDOWN_ADMISSION_QUEUE)
            self.assertEqual(errors, [])


    def test_cooldown_verifier_does_not_hold_admission_condition_during_argon2(self) -> None:
        import threading

        database = Database(Path(self.directory.name) / "cooldown-condition.sqlite3")
        database.initialize()
        store = IdentityStore(database)
        password = "a sufficiently long owner password"
        store.setup_owner(password)
        with database.connection() as connection:
            connection.execute(
                "UPDATE owner_credentials SET failed_attempts=5, locked_until=? WHERE singleton_id=1",
                (identity_module._stamp(identity_module._now() + timedelta(minutes=5)),),
            )
        started = threading.Event()
        release = threading.Event()

        class BlockingVerifier:
            def verify(self, encoded: str, candidate: str) -> bool:
                started.set()
                release.wait(timeout=3)
                return False

        with patch.object(identity_module, "_PASSWORDS", BlockingVerifier()), patch.object(
            identity_module, "_COOLDOWN_VERIFY_INTERVAL_SECONDS", 0.0
        ), patch.object(identity_module, "_LAST_COOLDOWN_VERIFY_COMPLETED_AT", None):
            with ThreadPoolExecutor(max_workers=1) as executor:
                future = executor.submit(store.authenticate, "incorrect password")
                self.assertTrue(started.wait(timeout=2))
                acquired = identity_module._COOLDOWN_ADMISSION_CONDITION.acquire(timeout=0.2)
                self.assertTrue(acquired, "Argon2 must not hold the admission condition lock")
                if acquired:
                    identity_module._COOLDOWN_ADMISSION_CONDITION.release()
                release.set()
                self.assertIsNone(future.result(timeout=3))

    def test_cooldown_pacing_expires_before_argon2_without_starting_verifier(self) -> None:
        import time

        database = Database(Path(self.directory.name) / "cooldown-deadline.sqlite3")
        database.initialize()
        store = IdentityStore(database)
        store.setup_owner("a sufficiently long owner password")
        with database.connection() as connection:
            connection.execute(
                "UPDATE owner_credentials SET failed_attempts=5, locked_until=? WHERE singleton_id=1",
                (identity_module._stamp(identity_module._now() + timedelta(minutes=5)),),
            )
        verifier_calls = []

        class NeverStartVerifier:
            def verify(self, encoded: str, candidate: str) -> bool:
                verifier_calls.append(candidate)
                return False

        with patch.object(identity_module, "_PASSWORDS", NeverStartVerifier()), patch.object(
            identity_module, "_AUTH_VERIFY_SLOT_WAIT_SECONDS", 0.02
        ), patch.object(identity_module, "_COOLDOWN_VERIFY_INTERVAL_SECONDS", 1.0), patch.object(
            identity_module, "_LAST_COOLDOWN_VERIFY_COMPLETED_AT", time.monotonic()
        ):
            with self.assertRaises(IdentityBusyError):
                store.authenticate("incorrect password")
        self.assertEqual(verifier_calls, [])

    def test_cooldown_transition_commits_without_draining_existing_checks(self) -> None:
        import threading
        import time

        database = Database(Path(self.directory.name) / "cooldown-transition.sqlite3")
        database.initialize()
        store = IdentityStore(database)
        store.setup_owner("a sufficiently long owner password")
        with database.connection() as connection:
            connection.execute(
                "UPDATE owner_credentials SET failed_attempts=4, locked_until=NULL WHERE singleton_id=1"
            )

        inflight_started = threading.Event()
        trigger_started = threading.Event()
        new_started = threading.Event()
        release_inflight = threading.Event()
        transition_committed = threading.Event()
        release_transition = threading.Event()
        original_end_transition = identity_module._end_cooldown_transition

        def hold_transition_end():
            transition_committed.set()
            release_transition.wait(timeout=3)
            original_end_transition()

        class ConcurrentVerifier:
            def verify(self, encoded: str, candidate: str) -> bool:
                if candidate == "inflight":
                    inflight_started.set()
                    release_inflight.wait(timeout=3)
                elif candidate == "trigger":
                    trigger_started.set()
                elif candidate == "new":
                    if not identity_module._owner_cooldown_active(database):
                        raise AssertionError("new verifier started before cooldown was committed")
                    new_started.set()
                return False

        with patch.object(identity_module, "_PASSWORDS", ConcurrentVerifier()), patch.object(
            identity_module, "_AUTH_VERIFY_SLOT_WAIT_SECONDS", 3.0
        ), patch.object(identity_module, "_COOLDOWN_VERIFY_INTERVAL_SECONDS", 0.0), patch.object(
            identity_module, "_LAST_COOLDOWN_VERIFY_COMPLETED_AT", None
        ), patch.object(identity_module, "_COOLDOWN_TRANSITION_PENDING", False
        ), patch.object(identity_module, "_UNPACED_VERIFY_COUNT", 0), patch.object(
            identity_module, "_AUTH_VERIFY_SLOTS", threading.BoundedSemaphore(3)
        ), patch.object(
            identity_module, "_end_cooldown_transition", hold_transition_end
        ):
            with ThreadPoolExecutor(max_workers=3) as executor:
                inflight = executor.submit(store.authenticate, "inflight")
                self.assertTrue(inflight_started.wait(timeout=2))
                trigger = executor.submit(store.authenticate, "trigger")
                self.assertTrue(trigger_started.wait(timeout=2))

                self.assertTrue(
                    transition_committed.wait(timeout=2),
                    "fifth failure must commit the cooldown before releasing the gate",
                )
                # The fifth failure commits while the pre-existing verifier is
                # still blocked, so it does not hold SQLite's writer lock to drain it.
                self.assertFalse(inflight.done())
                queued = executor.submit(store.authenticate, "new")
                self.assertFalse(new_started.wait(timeout=0.05))
                release_transition.set()
                self.assertIsNone(trigger.result(timeout=2))
                # Paced verification stays behind the pre-commit verifier.
                self.assertFalse(new_started.wait(timeout=0.05))
                release_inflight.set()
                self.assertIsNone(inflight.result(timeout=3))
                self.assertIsNone(queued.result(timeout=3))

        self.assertTrue(new_started.is_set())
        with database.connection() as connection:
            owner = connection.execute(
                "SELECT failed_attempts, locked_until FROM owner_credentials WHERE singleton_id=1"
            ).fetchone()
        self.assertEqual(owner["failed_attempts"], 5)
        self.assertIsNotNone(owner["locked_until"])

    def test_cooldown_verifier_start_spacing_is_enforced_at_actual_invocation(self) -> None:
        import time
        import threading

        database = Database(Path(self.directory.name) / "cooldown-start-spacing.sqlite3")
        database.initialize()
        store = IdentityStore(database)
        password = "a sufficiently long owner password"
        store.setup_owner(password)
        with database.connection() as connection:
            connection.execute(
                "UPDATE owner_credentials SET failed_attempts=5, locked_until=? WHERE singleton_id=1",
                (identity_module._stamp(identity_module._now() + timedelta(minutes=5)),),
            )

        starts = []
        starts_lock = Lock()

        class SlowVerifier:
            def verify(self, encoded: str, candidate: str) -> bool:
                with starts_lock:
                    starts.append(time.monotonic())
                time.sleep(0.02)
                return False

        gate = threading.Barrier(3)

        def attempt() -> None:
            gate.wait(timeout=3)
            store.authenticate("incorrect password")

        with patch.object(identity_module, "_PASSWORDS", SlowVerifier()), patch.object(
            identity_module, "_COOLDOWN_VERIFY_INTERVAL_SECONDS", 0.1
        ), patch.object(identity_module, "_LAST_COOLDOWN_VERIFY_COMPLETED_AT", None):
            with ThreadPoolExecutor(max_workers=2) as executor:
                futures = [executor.submit(attempt) for _ in range(2)]
                gate.wait(timeout=3)
                for future in futures:
                    future.result(timeout=5)

        self.assertEqual(len(starts), 2)
        self.assertGreaterEqual(starts[1] - starts[0], 0.1)

    def test_cooldown_limits_failed_guess_rate_without_blocking_owner(self) -> None:
        database = Database(Path(self.directory.name) / "cooldown-rate.sqlite3")
        database.initialize()
        store = IdentityStore(database)
        password = "a sufficiently long owner password"
        store.setup_owner(password)
        with database.connection() as connection:
            connection.execute(
                "UPDATE owner_credentials SET failed_attempts=5, locked_until=? WHERE singleton_id=1",
                (identity_module._stamp(identity_module._now() + timedelta(minutes=5)),),
            )
        verify_calls = []

        class PasswordVerifier:
            def verify(self, encoded: str, candidate: str) -> bool:
                verify_calls.append(candidate)
                return candidate == password

        class FakeClock:
            def __init__(self) -> None:
                self.now = 100.0

            def monotonic(self) -> float:
                return self.now

            def sleep(self, seconds: float) -> None:
                self.now += seconds

        clock = FakeClock()
        with patch.object(identity_module, "_PASSWORDS", PasswordVerifier()), patch.object(
            identity_module, "_COOLDOWN_VERIFY_INTERVAL_SECONDS", 1.0
        ), patch.object(identity_module, "_LAST_COOLDOWN_VERIFY_COMPLETED_AT", None), patch(
            "glafira_core.identity.time.monotonic", side_effect=clock.monotonic
        ), patch(
            "glafira_core.identity.time.sleep", side_effect=clock.sleep
        ) as sleep:
            self.assertIsNone(store.authenticate("incorrect password"))
            token = store.authenticate(password)
        self.assertIsNotNone(token)
        sleep.assert_called_once_with(1.0)
        self.assertEqual(verify_calls, ["incorrect password", password])

    def test_sqlite_busy_errors_map_to_retryable_503(self) -> None:
        secret = "p" * 48
        password = "a sufficiently long owner password"
        with self.client(secret) as client:
            with patch.object(
                IdentityStore, "setup_owner", side_effect=sqlite3.OperationalError("database is locked")
            ):
                setup = client.post(
                    "/auth/setup",
                    json={"password": password},
                    headers={"X-GLAFIRA-Setup-Token": secret},
                )
            self.assertEqual(setup.status_code, 503)
            self.assertEqual(setup.headers.get("retry-after"), "1")
            with patch.object(
                IdentityStore, "authenticate", side_effect=sqlite3.OperationalError("database is busy")
            ):
                login = client.post("/auth/login", json={"password": password})
            self.assertEqual(login.status_code, 503)
            self.assertEqual(login.headers.get("retry-after"), "1")

    def test_argon_capacity_wait_is_bounded(self) -> None:
        import threading

        database = Database(Path(self.directory.name) / "capacity.sqlite3")
        database.initialize()
        store = IdentityStore(database)
        password = "a sufficiently long owner password"
        store.setup_owner(password)
        slots = threading.BoundedSemaphore(2)
        slots.acquire()
        slots.acquire()
        try:
            with patch.object(identity_module, "_AUTH_VERIFY_SLOTS", slots), patch.object(
                identity_module, "_AUTH_VERIFY_SLOT_WAIT_SECONDS", 0.01
            ):
                with self.assertRaises(IdentityBusyError):
                    store.authenticate(password)
        finally:
            slots.release()
            slots.release()

    def test_argon_resource_errors_return_retryable_capacity_failure(self) -> None:
        import threading

        database = Database(Path(self.directory.name) / "argon-resource.sqlite3")
        database.initialize()
        store = IdentityStore(database)
        password = "a sufficiently long owner password"
        store.setup_owner(password)

        class ResourceFailingHasher:
            def hash(self, candidate: str) -> str:
                raise identity_module.HashingError("Memory allocation error")

            def verify(self, encoded: str, candidate: str) -> bool:
                raise identity_module.VerificationError("Memory allocation error")

        with database.connection() as connection:
            before = connection.execute(
                "SELECT failed_attempts FROM owner_credentials WHERE singleton_id=1"
            ).fetchone()[0]
        with patch.object(identity_module, "_PASSWORDS", ResourceFailingHasher()):
            with self.assertRaises(IdentityBusyError):
                store.authenticate(password)
            fresh = Database(Path(self.directory.name) / "argon-setup.sqlite3")
            fresh.initialize()
            with patch.object(identity_module, "_AUTH_VERIFY_SLOTS", threading.BoundedSemaphore(1)):
                with self.assertRaises(IdentityBusyError):
                    IdentityStore(fresh).setup_owner(password)
        with database.connection() as connection:
            after = connection.execute(
                "SELECT failed_attempts FROM owner_credentials WHERE singleton_id=1"
            ).fetchone()[0]
        self.assertEqual(after, before)

    def test_session_and_logout_sqlite_busy_errors_return_retryable_503(self) -> None:
        secret = "s" * 48
        password = "a sufficiently long owner password"
        with self.client(secret) as client:
            self.assertEqual(
                client.post(
                    "/auth/setup",
                    json={"password": password},
                    headers={"X-GLAFIRA-Setup-Token": secret},
                ).status_code,
                201,
            )
            token = client.post("/auth/login", json={"password": password}).json()["access_token"]
            headers = {"Authorization": f"Bearer {token}"}
            with patch.object(
                IdentityStore, "session_is_valid",
                side_effect=AssertionError("session status must use one database lookup"),
            ), patch.object(IdentityStore, "session_remaining_seconds", return_value=120):
                session = client.get("/auth/session", headers=headers)
            self.assertEqual(session.status_code, 200)
            self.assertEqual(session.json(), {"authenticated": True, "expires_in": 120})
            with patch.object(
                IdentityStore, "session_remaining_seconds",
                side_effect=sqlite3.OperationalError("database is busy"),
            ):
                session = client.get("/auth/session", headers=headers)
            self.assertEqual(session.status_code, 503)
            self.assertEqual(session.headers.get("retry-after"), "1")
            with patch.object(IdentityStore, "session_is_valid", return_value=True), patch.object(
                IdentityStore, "revoke_session",
                side_effect=sqlite3.OperationalError("database is locked"),
            ):
                logout = client.post("/auth/logout", headers=headers)
            self.assertEqual(logout.status_code, 503)
            self.assertEqual(logout.headers.get("retry-after"), "1")

    def test_auth_capacity_returns_retryable_503_for_setup_and_login(self) -> None:
        import threading

        secret = "j" * 48
        password = "a sufficiently long owner password"
        with self.client(secret) as client:
            self.assertEqual(
                client.post(
                    "/auth/setup",
                    json={"password": password},
                    headers={"X-GLAFIRA-Setup-Token": secret},
                ).status_code,
                201,
            )
            slots = threading.BoundedSemaphore(2)
            slots.acquire()
            slots.acquire()
            try:
                with patch.object(identity_module, "_AUTH_VERIFY_SLOTS", slots), patch.object(
                    identity_module, "_AUTH_VERIFY_SLOT_WAIT_SECONDS", 0.01
                ):
                    login = client.post("/auth/login", json={"password": password})
                    self.assertEqual(login.status_code, 503)
                    self.assertEqual(login.headers.get("retry-after"), "1")
            finally:
                slots.release()
                slots.release()

        fresh_directory = tempfile.TemporaryDirectory()
        fresh_settings = Settings(
            profile="local",
            host="127.0.0.1",
            port=0,
            data_dir=Path(fresh_directory.name),
            allowed_origins=("http://tauri.localhost",),
        )
        try:
            with self.client(secret, settings=fresh_settings) as client:
                slots = threading.BoundedSemaphore(1)
                slots.acquire()
                try:
                    with patch.object(identity_module, "_AUTH_VERIFY_SLOTS", slots):
                        setup = client.post(
                            "/auth/setup",
                            json={"password": password},
                            headers={"X-GLAFIRA-Setup-Token": secret},
                        )
                        self.assertEqual(setup.status_code, 503)
                        self.assertEqual(setup.headers.get("retry-after"), "1")
                finally:
                    slots.release()
        finally:
            fresh_directory.cleanup()

    def test_invalid_login_never_returns_session(self) -> None:
        secret = "d" * 48
        with self.client(secret) as client:
            self.assertEqual(
                client.post(
                    "/auth/setup",
                    json={"password": "a sufficiently long owner password"},
                    headers={"X-GLAFIRA-Setup-Token": secret},
                ).status_code,
                201,
            )
            response = client.post("/auth/login", json={"password": "incorrect password"})
            self.assertEqual(response.status_code, 401)
            self.assertNotIn("access_token", response.json())

    def test_auth_cors_preflight_allows_only_declared_auth_headers(self) -> None:
        with self.client("f" * 48) as client:
            response = client.options(
                "/auth/login",
                headers={
                    "Origin": "http://tauri.localhost",
                    "Access-Control-Request-Method": "POST",
                    "Access-Control-Request-Headers": "authorization,content-type,x-glafira-setup-token,idempotency-key",
                },
            )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers.get("access-control-allow-origin"), "http://tauri.localhost")
        self.assertIn("POST", response.headers.get("access-control-allow-methods", ""))
        allowed_headers = response.headers.get("access-control-allow-headers", "").lower()
        self.assertEqual(
            set(allowed_headers.split(", ")),
            {
                "accept", "accept-language", "authorization",
                "content-language", "content-type", "x-glafira-setup-token", "idempotency-key",
            },
        )
        with self.client("f" * 48) as client:
            rejected = client.options(
                "/auth/login",
                headers={
                    "Origin": "http://tauri.localhost",
                    "Access-Control-Request-Method": "POST",
                    "Access-Control-Request-Headers": "x-unapproved-secret",
                },
            )
        self.assertEqual(rejected.status_code, 400)

    def test_oversized_auth_body_is_rejected_before_json_parsing(self) -> None:
        with self.client("g" * 48) as client:
            response = client.post(
                "/auth/login",
                content=b"x" * (16 * 1024 + 1),
                headers={
                    "Content-Type": "application/json",
                    "Origin": "http://tauri.localhost",
                },
            )
        self.assertEqual(response.status_code, 413)
        self.assertEqual(response.headers.get("access-control-allow-origin"), "http://tauri.localhost")

    def test_chunked_auth_body_is_bounded_before_route_execution(self) -> None:
        messages = [
            {"type": "http.request", "body": b"x" * (16 * 1024), "more_body": True},
            {"type": "http.request", "body": b"y", "more_body": False},
        ]
        sent = []
        downstream_called = False

        async def receive():
            return messages.pop(0)

        async def send(message):
            sent.append(message)

        async def downstream(scope, receive, send):
            nonlocal downstream_called
            downstream_called = True

        middleware = RequestBodyLimitMiddleware(downstream)
        scope = {
            "type": "http",
            "method": "POST",
            "path": "/auth/login",
            "headers": [],
        }
        import asyncio
        asyncio.run(middleware(scope, receive, send))
        start = next(item for item in sent if item["type"] == "http.response.start")
        self.assertEqual(start["status"], 413)
        self.assertFalse(downstream_called)

    def test_disconnected_auth_upload_completes_middleware_response(self) -> None:
        import asyncio

        sent = []
        downstream_called = False

        async def receive():
            return {"type": "http.disconnect"}

        async def send(message):
            sent.append(message)

        async def downstream(scope, receive, send):
            nonlocal downstream_called
            downstream_called = True

        middleware = RequestBodyLimitMiddleware(downstream)
        scope = {"type": "http", "method": "POST", "path": "/auth/login", "headers": []}
        asyncio.run(middleware(scope, receive, send))
        start = next(item for item in sent if item["type"] == "http.response.start")
        self.assertEqual(start["status"], 400)
        self.assertFalse(downstream_called)

    def test_slow_auth_body_times_out_before_route_execution(self) -> None:
        import asyncio

        sent = []
        downstream_called = False

        async def receive():
            await asyncio.sleep(1)
            return {"type": "http.request", "body": b"{}", "more_body": False}

        async def send(message):
            sent.append(message)

        async def downstream(scope, receive, send):
            nonlocal downstream_called
            downstream_called = True

        middleware = RequestBodyLimitMiddleware(downstream)
        scope = {"type": "http", "method": "POST", "path": "/auth/login", "headers": []}
        with patch("glafira_core.identity_api._BODY_READ_TIMEOUT_SECONDS", 0.01), patch(
            "glafira_core.identity_api._BODY_CHUNK_TIMEOUT_SECONDS", 0.01
        ):
            asyncio.run(middleware(scope, receive, send))
        start = next(item for item in sent if item["type"] == "http.response.start")
        self.assertEqual(start["status"], 408)
        self.assertFalse(downstream_called)

    def test_auth_middleware_rejects_excess_concurrent_requests(self) -> None:
        import asyncio
        import threading

        sent = []
        semaphore = threading.BoundedSemaphore(1)
        semaphore.acquire()
        async def receive():
            return {"type": "http.request", "body": b"{}", "more_body": False}
        async def send(message):
            sent.append(message)
        async def downstream(scope, receive, send):
            raise AssertionError("downstream must not run")
        middleware = RequestBodyLimitMiddleware(downstream)
        scope = {"type": "http", "method": "POST", "path": "/auth/login", "headers": []}
        try:
            with patch("glafira_core.identity_api._AUTH_REQUEST_SLOTS", semaphore):
                asyncio.run(middleware(scope, receive, send))
        finally:
            semaphore.release()
        start = next(item for item in sent if item["type"] == "http.response.start")
        self.assertEqual(start["status"], 429)

    def test_logout_and_recovery_keep_reserved_admission_when_general_slots_are_full(self) -> None:
        import asyncio
        import threading

        general_slots = threading.BoundedSemaphore(1)
        logout_slots = threading.BoundedSemaphore(1)
        recovery_slots = threading.BoundedSemaphore(1)
        session_slots = threading.BoundedSemaphore(1)
        self.assertTrue(general_slots.acquire(blocking=False))
        try:
            for method, path, body in (
                ("POST", "/auth/logout", b""),
                ("POST", "/auth/sessions/recover", b'{"password":"a sufficiently long password"}'),
                ("GET", "/auth/session", b""),
            ):
                downstream_called = False

                async def receive():
                    return {"type": "http.request", "body": body, "more_body": False}

                async def send(message):
                    return None

                async def downstream(scope, receive, send):
                    nonlocal downstream_called
                    downstream_called = True

                middleware = RequestBodyLimitMiddleware(downstream)
                scope = {
                    "type": "http",
                    "method": method,
                    "path": path,
                    "headers": [],
                }
                with patch("glafira_core.identity_api._AUTH_REQUEST_SLOTS", general_slots), patch(
                    "glafira_core.identity_api._AUTH_LOGOUT_REQUEST_SLOTS", logout_slots
                ), patch(
                    "glafira_core.identity_api._AUTH_RECOVERY_REQUEST_SLOTS", recovery_slots
                ), patch(
                    "glafira_core.identity_api._AUTH_SESSION_REQUEST_SLOTS", session_slots
                ):
                    asyncio.run(middleware(scope, receive, send))
                self.assertTrue(downstream_called, path)
        finally:
            general_slots.release()

    def test_auth_validation_errors_never_echo_password_or_setup_token(self) -> None:
        secret = "q" * 48
        rejected_password = "wrongpw"
        with self.client(secret) as client:
            setup = client.post(
                "/auth/setup",
                json={
                    "password": rejected_password,
                    "secret-property-name": "must-not-echo",
                },
                headers={"X-GLAFIRA-Setup-Token": secret},
            )
            login = client.post("/auth/login", json={"password": rejected_password})
        self.assertEqual(setup.status_code, 422)
        self.assertEqual(login.status_code, 422)
        self.assertNotIn(rejected_password, setup.text)
        self.assertNotIn(rejected_password, login.text)
        self.assertNotIn(secret, setup.text)
        self.assertNotIn(secret, login.text)
        self.assertNotIn("secret-property-name", setup.text)
        self.assertNotIn("must-not-echo", setup.text)

    def test_non_ascii_setup_token_returns_403_not_server_error(self) -> None:
        with self.client("я" * 48) as client:
            response = client.post(
                "/auth/setup",
                json={"password": "a sufficiently long owner password"},
                headers={"X-GLAFIRA-Setup-Token": "h" * 48},
            )
        self.assertEqual(response.status_code, 403)

    def test_argon2_verification_is_limited_to_two_concurrent_requests(self) -> None:
        database = Database(Path(self.directory.name) / "concurrency.sqlite3")
        database.initialize()
        store = IdentityStore(database)
        store.setup_owner("a sufficiently long owner password")
        release = Event()
        both_started = Event()
        third_started = Event()
        started = 0
        active = 0
        maximum_active = 0
        counter_lock = Lock()

        def slow_verify(encoded: str, password: str) -> bool:
            nonlocal started, active, maximum_active
            with counter_lock:
                started += 1
                active += 1
                maximum_active = max(maximum_active, active)
                if started >= 2:
                    both_started.set()
                if started >= 3:
                    third_started.set()
            release.wait(timeout=5)
            with counter_lock:
                active -= 1
            return False

        original_hasher = identity_module._PASSWORDS

        class SlowHasher:
            def hash(self, password: str) -> str:
                return original_hasher.hash(password)

            def verify(self, encoded: str, password: str) -> bool:
                return slow_verify(encoded, password)

        with patch.object(identity_module, "_PASSWORDS", SlowHasher()), patch.object(
            identity_module, "_AUTH_VERIFY_SLOT_WAIT_SECONDS", 5.0
        ):
            with ThreadPoolExecutor(max_workers=3) as executor:
                futures = [
                    executor.submit(store.authenticate, "incorrect password")
                    for _ in range(2)
                ]
                self.assertTrue(both_started.wait(timeout=5))
                third = executor.submit(store.authenticate, "incorrect password")
                self.assertFalse(third_started.wait(timeout=0.05))
                release.set()
                self.assertEqual([future.result(timeout=5) for future in futures], [None, None])
                self.assertIsNone(third.result(timeout=5))
        self.assertTrue(third_started.is_set())
        self.assertEqual(maximum_active, 2)

    def test_consumed_pairing_claim_cannot_be_replayed_after_24_hours(self) -> None:
        database = Database(Path(self.directory.name) / "pairing.sqlite3")
        database.initialize()
        store = IdentityStore(database)
        owner_token = self._owner_session(store)
        pairing = store.start_pairing(owner_token)
        private_key = Ed25519PrivateKey.generate()
        public_key = private_key.public_key().public_bytes(
            encoding=serialization.Encoding.Raw,
            format=serialization.PublicFormat.Raw,
        )
        public_encoded = base64.b64encode(public_key).decode("ascii")
        signature = base64.b64encode(
            private_key.sign(pairing["challenge"].encode("utf-8"))
        ).decode("ascii")
        claim = {
            "pairing_code": pairing["pairing_code"],
            "device_name": "Android",
            "public_key": public_encoded,
            "signature": signature,
        }
        first = store.claim_pairing(**claim)
        self.assertEqual(first["status"], "pending")
        old = (datetime.now(timezone.utc) - timedelta(hours=25)).isoformat(
            timespec="milliseconds"
        ).replace("+00:00", "Z")
        with database.connection() as connection:
            connection.execute(
                "UPDATE pairing_codes SET consumed_at=? WHERE code_hash=?",
                (old, hashlib.sha256(pairing["pairing_code"].encode("utf-8")).hexdigest()),
            )
        with self.assertRaises(IdentityError):
            store.claim_pairing(**claim)

    def test_device_ids_reject_non_strings_and_transition_timestamps_match_audit(self) -> None:
        database = Database(Path(self.directory.name) / "device-timestamps.sqlite3")
        database.initialize()
        store = IdentityStore(database)
        owner_token = self._owner_session(store)
        for invalid in (None, [], {}, 42):
            with self.subTest(device_id=invalid):
                with self.assertRaises(IdentityError):
                    store.approve_device(invalid, owner_token)
                with self.assertRaises(IdentityError):
                    store.revoke_device(invalid, owner_token, "p" * 43)
                with self.assertRaises(IdentityError):
                    store.device_events(invalid, owner_token)

        pairing = store.start_pairing(owner_token)
        private_key = Ed25519PrivateKey.generate()
        public_key = private_key.public_key().public_bytes(
            encoding=serialization.Encoding.Raw,
            format=serialization.PublicFormat.Raw,
        )
        claim = store.claim_pairing(
            pairing_code=pairing["pairing_code"],
            device_name="Android",
            public_key=base64.b64encode(public_key).decode("ascii"),
            signature=base64.b64encode(
                private_key.sign(pairing["challenge"].encode("utf-8"))
            ).decode("ascii"),
        )
        device_id = claim["device_id"]
        with database.connection() as connection:
            claim_audit = connection.execute(
                "SELECT event_class,event_type,metadata_json FROM audit_events "
                "WHERE event_type='device.claimed'"
            ).fetchone()
        self.assertIsNotNone(claim_audit)
        self.assertEqual(claim_audit["event_class"], "SECURITY")
        self.assertEqual(json.loads(claim_audit["metadata_json"])["device_ref"], device_id)

        with patch.object(
            identity_module.AuditJournal, "append",
            side_effect=sqlite3.IntegrityError("injected audit append failure"),
        ):
            with self.assertRaises(sqlite3.IntegrityError):
                store.approve_device(device_id, owner_token)
        with database.connection() as connection:
            state = connection.execute(
                "SELECT status FROM trusted_devices WHERE device_id=?", (device_id,)
            ).fetchone()
            no_approval = connection.execute(
                "SELECT 1 FROM identity_events WHERE device_id=? AND event_type='device_approved'",
                (device_id,),
            ).fetchone()
        self.assertEqual(state["status"], "pending")
        self.assertIsNone(no_approval)

        store.approve_device(device_id, owner_token)
        with database.connection() as connection:
            approved_at = connection.execute(
                "SELECT approved_at FROM trusted_devices WHERE device_id=?",
                (device_id,),
            ).fetchone()[0]
            approved_event_at = connection.execute(
                "SELECT occurred_at FROM identity_events WHERE device_id=? AND event_type='device_approved'",
                (device_id,),
            ).fetchone()[0]
            approved_audit = connection.execute(
                "SELECT occurred_at,event_class FROM audit_events WHERE event_type='device.approved'"
            ).fetchone()
        self.assertEqual(approved_at, approved_event_at)
        self.assertEqual(approved_audit["occurred_at"], approved_at)
        self.assertEqual(approved_audit["event_class"], "AUTHORITY")

        with patch.object(
            identity_module.AuditJournal, "append",
            side_effect=sqlite3.IntegrityError("injected grant audit failure"),
        ):
            with self.assertRaises(sqlite3.IntegrityError):
                store.set_device_operations_write(device_id, True, owner_token)
        with database.connection() as connection:
            no_grant = connection.execute(
                "SELECT 1 FROM device_operation_grants WHERE device_id=? AND revoked_at IS NULL",
                (device_id,),
            ).fetchone()
        self.assertIsNone(no_grant)

        store.set_device_operations_write(device_id, True, owner_token)
        store.set_device_shared_read(device_id, True, owner_token)
        with database.connection() as connection:
            grant_audit = connection.execute(
                "SELECT event_type,event_class,metadata_json FROM audit_events "
                "WHERE event_type IN ('device.operations_write.granted','device.shared_read.granted') "
                "ORDER BY event_id"
            ).fetchall()
        self.assertEqual(
            [row["event_type"] for row in grant_audit],
            ["device.operations_write.granted", "device.shared_read.granted"],
        )
        self.assertTrue(all(row["event_class"] == "AUTHORITY" for row in grant_audit))
        self.assertTrue(all(json.loads(row["metadata_json"])["device_ref"] == device_id for row in grant_audit))
        store.set_device_operations_write(device_id, False, owner_token)
        store.set_device_shared_read(device_id, False, owner_token)
        with database.connection() as connection:
            revoked_grant_events = connection.execute(
                "SELECT event_type FROM audit_events WHERE event_type IN "
                "('device.operations_write.revoked','device.shared_read.revoked') ORDER BY event_type"
            ).fetchall()
        self.assertEqual(
            [row["event_type"] for row in revoked_grant_events],
            ["device.operations_write.revoked", "device.shared_read.revoked"],
        )

        proof = store.issue_owner_action_proof(
            device_id, owner_token, "a sufficiently long owner password"
        )
        self.assertIsNotNone(proof)
        with patch.object(
            identity_module.AuditJournal, "append",
            side_effect=sqlite3.IntegrityError("injected revoke audit failure"),
        ):
            with self.assertRaises(sqlite3.IntegrityError):
                store.revoke_device(device_id, owner_token, proof)
        with database.connection() as connection:
            still_trusted = connection.execute(
                "SELECT status FROM trusted_devices WHERE device_id=?", (device_id,)
            ).fetchone()
            proof_state = connection.execute(
                "SELECT consumed_at FROM owner_action_proofs WHERE proof_hash=?",
                (identity_module._token_hash(proof),),
            ).fetchone()
        self.assertEqual(still_trusted["status"], "trusted")
        self.assertIsNone(proof_state["consumed_at"])

        store.revoke_device(device_id, owner_token, proof)
        with database.connection() as connection:
            revoked_at = connection.execute(
                "SELECT revoked_at FROM trusted_devices WHERE device_id=?",
                (device_id,),
            ).fetchone()[0]
            revoked_event_at = connection.execute(
                "SELECT occurred_at FROM identity_events WHERE device_id=? AND event_type='device_revoked'",
                (device_id,),
            ).fetchone()[0]
            revoked_audit = connection.execute(
                "SELECT occurred_at,event_class FROM audit_events WHERE event_type='device.revoked'"
            ).fetchone()
        self.assertEqual(revoked_at, revoked_event_at)
        self.assertEqual(revoked_audit["occurred_at"], revoked_at)
        self.assertEqual(revoked_audit["event_class"], "AUTHORITY")

    def test_identity_events_cannot_be_replaced(self) -> None:
        database = Database(Path(self.directory.name) / "identity-events.sqlite3")
        database.initialize()
        store = IdentityStore(database)
        owner_token = self._owner_session(store)
        pairing = store.start_pairing(owner_token)
        private_key = Ed25519PrivateKey.generate()
        public_key = private_key.public_key().public_bytes(
            encoding=serialization.Encoding.Raw,
            format=serialization.PublicFormat.Raw,
        )
        store.claim_pairing(
            pairing_code=pairing["pairing_code"],
            device_name="Android",
            public_key=base64.b64encode(public_key).decode("ascii"),
            signature=base64.b64encode(
                private_key.sign(pairing["challenge"].encode("utf-8"))
            ).decode("ascii"),
        )
        with database.connection() as connection:
            self.assertEqual(connection.execute("PRAGMA recursive_triggers").fetchone()[0], 1)
            original = connection.execute(
                "SELECT * FROM identity_events ORDER BY event_id LIMIT 1"
            ).fetchone()
            with self.assertRaises(sqlite3.IntegrityError):
                connection.execute(
                    """INSERT OR REPLACE INTO identity_events(
                           event_id, event_type, actor, device_id, occurred_at
                       ) VALUES (?, ?, ?, ?, ?)""",
                    (original["event_id"], "device_revoked", "owner", original["device_id"],
                     "2026-12-06T00:00:00.000Z"),
                )
            after = connection.execute(
                "SELECT * FROM identity_events WHERE event_id=?",
                (original["event_id"],),
            ).fetchone()
            self.assertEqual(tuple(after), tuple(original))

    def test_identity_schema_migrates_from_v9_without_losing_operation_journal(self) -> None:
        database = Database(Path(self.directory.name) / "mother-core.sqlite3")
        database.initialize()
        self.assertEqual(SCHEMA_VERSION, 23)
        with database.connection() as connection:
            connection.execute(
                """INSERT INTO operation_log(
                    operation_id, idempotency_key, request_fingerprint, owner_id,
                    device_id, session_id, domain, aggregate_id, operation_type,
                    schema_version, payload_json, payload_sha256, base_version,
                    device_sequence, causal_parent_id, status, result_json,
                    failure_code, created_at, expires_at, committed_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    "migration-op-1", "migration-idem-1", "f" * 64, "owner-1",
                    "device-1", "session-1", "notes", "note-1", "note.create",
                    1, "{}", hashlib.sha256(b"{}").hexdigest(), 0, 1, None,
                    "applied", '{"accepted":true}', None,
                    "2026-12-06T00:00:00.000Z", "2027-03-06T00:00:00.000Z",
                    "2026-12-06T00:00:00.000Z",
                ),
            )
            connection.execute(
                """INSERT INTO operation_tombstones(
                    domain, aggregate_id, operation_id, base_version,
                    device_sequence, created_at
                ) VALUES (?, ?, ?, ?, ?, ?)""",
                ("notes", "deleted-note-1", "migration-op-delete", 3, 2, "2026-12-06T00:00:00.000Z"),
            )
            connection.execute("DROP TRIGGER identity_events_no_update")
            connection.execute("DROP TRIGGER identity_events_no_delete")
            connection.execute("DROP TRIGGER device_session_events_no_update")
            connection.execute("DROP TRIGGER device_session_events_no_delete")
            connection.execute("DROP TRIGGER device_operation_grant_events_no_update")
            connection.execute("DROP TRIGGER device_operation_grant_events_no_delete")
            connection.execute("DROP INDEX idx_operation_tombstones_created_at")
            connection.execute("DROP TABLE owner_memory_versions")
            connection.execute("DROP TABLE owner_memory_entries")
            for table in (
                "device_operation_grant_events",
                "device_operation_grants",
                "shared_entities",
                "shared_change_log",
                "shared_change_feed_metadata",
                "device_session_events",
                "device_auth_challenges",
                "device_sessions",
                "identity_events",
                "pairing_codes",
                "trusted_devices",
                "auth_sessions",
                "owner_credentials",
            ):
                connection.execute(f"DROP TABLE {table}")
            connection.execute(
                "UPDATE core_metadata SET value='9' WHERE key='schema_version'"
            )
            connection.execute("PRAGMA user_version = 9")
        database.initialize()
        self.assertTrue(database.check_ready())
        with database.connection() as connection:
            tables = {
                row["name"]
                for row in connection.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                )
            }
            self.assertEqual(connection.execute("PRAGMA user_version").fetchone()[0], 23)
            self.assertIn("operation_log", tables)
            self.assertIn("operation_tombstones", tables)
            self.assertIn("owner_credentials", tables)
            self.assertIn("auth_sessions", tables)
            auth_session_columns = {
                row["name"] for row in connection.execute("PRAGMA table_info(auth_sessions)")
            }
            self.assertIn("client_id", auth_session_columns)
            self.assertIn("trusted_devices", tables)
            self.assertIn("pairing_codes", tables)
            self.assertIn("identity_events", tables)
            operation = connection.execute(
                "SELECT operation_id, result_json, committed_at FROM operation_log WHERE operation_id=?",
                ("migration-op-1",),
            ).fetchone()
            self.assertEqual(operation["operation_id"], "migration-op-1")
            self.assertEqual(operation["result_json"], '{"accepted":true}')
            self.assertEqual(operation["committed_at"], "2026-12-06T00:00:00.000Z")
            tombstone = connection.execute(
                "SELECT operation_id, base_version FROM operation_tombstones WHERE aggregate_id=?",
                ("deleted-note-1",),
            ).fetchone()
            self.assertEqual(tombstone["operation_id"], "migration-op-delete")
            self.assertEqual(tombstone["base_version"], 3)



    def test_desktop_pairing_requires_bridge_without_creating_an_unusable_challenge(self) -> None:
        secret = "g" * 48
        password = "a sufficiently long owner password"
        with self.client(secret) as client:
            setup = client.post(
                "/auth/setup",
                json={"password": password},
                headers={"X-GLAFIRA-Setup-Token": secret},
            )
            self.assertEqual(setup.status_code, 201)
            login = client.post("/auth/login", json={"password": password})
            self.assertEqual(login.status_code, 200)
            headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

            desktop_pairing = client.post(
                "/devices/pairing?require_bridge=true", headers=headers
            )
            self.assertEqual(desktop_pairing.status_code, 201)
            self.assertFalse(desktop_pairing.json()["bridge_enabled"])
            self.assertNotIn("pairing_code", desktop_pairing.json())
            self.assertEqual(
                client.post("/devices/pairing/cancel", headers=headers).json()["cancelled"],
                0,
            )

            # Local Core pairing remains available to internal callers.
            local_pairing = client.post("/devices/pairing", headers=headers)
            self.assertEqual(local_pairing.status_code, 201)
            self.assertTrue(local_pairing.json()["pairing_code"])

    def test_device_management_api_requires_owner_and_tracks_pairing_transitions(self) -> None:
        secret = "d" * 48
        password = "a sufficiently long owner password"
        with self.client(secret) as client:
            self.assertEqual(client.get("/devices").status_code, 401)
            self.assertEqual(client.post("/devices/pairing").status_code, 401)
            self.assertEqual(
                client.post("/devices/example-device/approve").status_code, 401
            )
            setup = client.post(
                "/auth/setup",
                json={"password": password},
                headers={"X-GLAFIRA-Setup-Token": secret},
            )
            self.assertEqual(setup.status_code, 201)
            login = client.post("/auth/login", json={"password": password})
            self.assertEqual(login.status_code, 200)
            owner_headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

            pairing_response = client.post(
                "/devices/pairing", headers=owner_headers
            )
            self.assertEqual(pairing_response.status_code, 201)
            self.assertEqual(pairing_response.headers.get("cache-control"), "no-store")
            pairing = pairing_response.json()
            self.assertTrue(pairing["pairing_code"])
            self.assertTrue(pairing["challenge"])
            self.assertTrue(pairing["expires_at"])

            private_key = Ed25519PrivateKey.generate()
            public_key = private_key.public_key().public_bytes(
                encoding=serialization.Encoding.Raw,
                format=serialization.PublicFormat.Raw,
            )
            claim_body = {
                "pairing_code": pairing["pairing_code"],
                "device_name": "Realme 8i",
                "public_key": base64.b64encode(public_key).decode("ascii"),
                "signature": base64.b64encode(
                    private_key.sign(pairing["challenge"].encode("utf-8"))
                ).decode("ascii"),
            }
            claimed = client.post("/devices/claim", json=claim_body)
            self.assertEqual(claimed.status_code, 202)
            claim = claimed.json()
            self.assertEqual(claim["status"], "pending")
            device_id = claim["device_id"]

            # A lost response can be retried with the same pairing code and key.
            replay = client.post("/devices/claim", json=claim_body)
            self.assertEqual(replay.status_code, 202)
            self.assertEqual(replay.json()["device_id"], device_id)

            second_pairing = client.post("/devices/pairing", headers=owner_headers).json()
            second_private_key = Ed25519PrivateKey.generate()
            second_public_key = second_private_key.public_key().public_bytes(
                encoding=serialization.Encoding.Raw,
                format=serialization.PublicFormat.Raw,
            )
            second_claim = client.post(
                "/devices/claim",
                json={
                    "pairing_code": second_pairing["pairing_code"],
                    "device_name": "Windows",
                    "public_key": base64.b64encode(second_public_key).decode("ascii"),
                    "signature": base64.b64encode(
                        second_private_key.sign(second_pairing["challenge"].encode("utf-8"))
                    ).decode("ascii"),
                },
            )
            self.assertEqual(second_claim.status_code, 202)

            devices = client.get("/devices", headers=owner_headers)
            self.assertEqual(devices.status_code, 200)
            self.assertEqual(devices.headers.get("cache-control"), "no-store")
            self.assertEqual(len(devices.json()["devices"]), 2)
            self.assertEqual(devices.json()["devices"][0]["status"], "pending")
            self.assertNotIn("public_key", devices.json()["devices"][0])
            self.assertEqual(devices.json()["limit"], 50)
            self.assertNotIn("next_cursor", devices.json())
            first_page = client.get("/devices?limit=1", headers=owner_headers)
            self.assertEqual(first_page.status_code, 200)
            next_cursor = first_page.json()["next_cursor"]
            self.assertIsInstance(next_cursor, str)
            second_page = client.get(
                "/devices", params={"limit": 1, "cursor": next_cursor}, headers=owner_headers
            )
            self.assertEqual(second_page.status_code, 200)
            self.assertEqual(len(second_page.json()["devices"]), 1)
            self.assertNotEqual(
                first_page.json()["devices"][0]["device_id"],
                second_page.json()["devices"][0]["device_id"],
            )
            self.assertNotIn("next_cursor", second_page.json())
            invalid_page = client.get(
                "/devices?limit=sentinel-invalid", headers=owner_headers
            )
            self.assertEqual(invalid_page.status_code, 422)
            self.assertNotIn("sentinel-invalid", invalid_page.text)
            self.assertEqual(
                client.get("/devices?limit=101", headers=owner_headers).status_code,
                422,
            )

            approved = client.post(
                f"/devices/{device_id}/approve", headers=owner_headers
            )
            self.assertEqual(approved.status_code, 200)
            self.assertEqual(approved.json()["status"], "trusted")

            events = client.get(
                f"/devices/{device_id}/events", headers=owner_headers
            )
            self.assertEqual(events.status_code, 200)
            self.assertEqual(
                [event["event_type"] for event in events.json()["events"]],
                ["device_claimed", "device_approved"],
            )

            proof = self._device_revoke_proof(
                client, device_id, owner_headers, password
            )
            revoked = client.post(
                f"/devices/{device_id}/revoke",
                json={"proof": proof},
                headers=owner_headers,
            )
            self.assertEqual(revoked.status_code, 200)
            self.assertEqual(revoked.json()["status"], "revoked")
            final_devices = client.get("/devices", headers=owner_headers)
            final_device = next(
                item for item in final_devices.json()["devices"]
                if item["device_id"] == device_id
            )
            self.assertEqual(final_device["status"], "revoked")

    def test_device_revocation_requires_password_proof_bound_to_session_and_device(self) -> None:
        password = "a sufficiently long owner password"
        with self.client() as client:
            store = IdentityStore(client.app.state.database)
            owner_token = self._owner_session(store)
            headers = {"Authorization": f"Bearer {owner_token}"}
            pairing = store.start_pairing(owner_token)
            private_key = Ed25519PrivateKey.generate()
            public_key = private_key.public_key().public_bytes(
                encoding=serialization.Encoding.Raw,
                format=serialization.PublicFormat.Raw,
            )
            claim = store.claim_pairing(
                pairing_code=pairing["pairing_code"],
                device_name="Step-up test Android",
                public_key=base64.b64encode(public_key).decode("ascii"),
                signature=base64.b64encode(
                    private_key.sign(pairing["challenge"].encode("utf-8"))
                ).decode("ascii"),
            )
            device_id = claim["device_id"]
            store.approve_device(device_id, owner_token)
            store.set_device_operations_write(device_id, True, owner_token)
            store.set_device_shared_read(device_id, True, owner_token)

            with client.app.state.database.connection() as connection:
                sessions_before = connection.execute(
                    "SELECT COUNT(*) FROM auth_sessions WHERE revoked_at IS NULL"
                ).fetchone()[0]
                pending_before = connection.execute(
                    "SELECT COUNT(*) FROM core_metadata WHERE key LIKE 'desktop_login_pending:%'"
                ).fetchone()[0]

            missing_proof = client.post(
                f"/devices/{device_id}/revoke",
                headers=headers,
            )
            self.assertEqual(missing_proof.status_code, 422)

            wrong_password = client.post(
                f"/devices/{device_id}/revoke-proof",
                json={"password": "a definitely incorrect password"},
                headers=headers,
            )
            self.assertEqual(wrong_password.status_code, 403)
            with client.app.state.database.connection() as connection:
                self.assertEqual(
                    connection.execute("SELECT COUNT(*) FROM owner_action_proofs").fetchone()[0],
                    0,
                )

            proof_response = client.post(
                f"/devices/{device_id}/revoke-proof",
                json={"password": password},
                headers=headers,
            )
            self.assertEqual(proof_response.status_code, 200)
            self.assertEqual(proof_response.headers.get("cache-control"), "no-store")
            proof = proof_response.json()["proof"]
            proof_hash = hashlib.sha256(proof.encode("utf-8")).hexdigest()

            with client.app.state.database.connection() as connection:
                sessions_after = connection.execute(
                    "SELECT COUNT(*) FROM auth_sessions WHERE revoked_at IS NULL"
                ).fetchone()[0]
                pending_after = connection.execute(
                    "SELECT COUNT(*) FROM core_metadata WHERE key LIKE 'desktop_login_pending:%'"
                ).fetchone()[0]
                stored = connection.execute(
                    """SELECT proof_hash, owner_session_token_hash, action, resource_id,
                              consumed_at
                       FROM owner_action_proofs"""
                ).fetchone()
            self.assertEqual(sessions_after, sessions_before)
            self.assertEqual(pending_after, pending_before)
            self.assertEqual(stored["proof_hash"], proof_hash)
            self.assertEqual(
                stored["owner_session_token_hash"],
                hashlib.sha256(owner_token.encode("utf-8")).hexdigest(),
            )
            self.assertNotEqual(stored["proof_hash"], proof)
            self.assertEqual(stored["action"], "device.revoke")
            self.assertEqual(stored["resource_id"], device_id)
            self.assertIsNone(stored["consumed_at"])

            wrong_device = client.post(
                f"/devices/{'z' * 24}/revoke",
                json={"proof": proof},
                headers=headers,
            )
            self.assertEqual(wrong_device.status_code, 403)
            with client.app.state.database.connection() as connection:
                self.assertIsNone(
                    connection.execute(
                        "SELECT consumed_at FROM owner_action_proofs WHERE proof_hash=?",
                        (proof_hash,),
                    ).fetchone()["consumed_at"]
                )

            revoked = client.post(
                f"/devices/{device_id}/revoke",
                json={"proof": proof},
                headers=headers,
            )
            self.assertEqual(revoked.status_code, 200)
            replay = client.post(
                f"/devices/{device_id}/revoke",
                json={"proof": proof},
                headers=headers,
            )
            self.assertEqual(replay.status_code, 403)

            with client.app.state.database.connection() as connection:
                self.assertIsNotNone(
                    connection.execute(
                        "SELECT revoked_at FROM device_operation_grants WHERE device_id=?",
                        (device_id,),
                    ).fetchone()["revoked_at"]
                )
                self.assertIsNotNone(
                    connection.execute(
                        "SELECT revoked_at FROM device_shared_read_grants WHERE device_id=?",
                        (device_id,),
                    ).fetchone()["revoked_at"]
                )
                self.assertIsNotNone(
                    connection.execute(
                        "SELECT consumed_at FROM owner_action_proofs WHERE proof_hash=?",
                        (proof_hash,),
                    ).fetchone()["consumed_at"]
                )

    def test_lost_old_key_option_a_reenrolls_new_device_without_session_or_grant_transfer(self) -> None:
        password = "a sufficiently long owner password"
        with self.client() as client:
            store = IdentityStore(client.app.state.database)
            owner_token = self._owner_session(store)
            owner_headers = {"Authorization": f"Bearer {owner_token}"}

            def enroll_device(name: str):
                pairing = store.start_pairing(owner_token)
                private_key = Ed25519PrivateKey.generate()
                public_key = private_key.public_key().public_bytes(
                    encoding=serialization.Encoding.Raw,
                    format=serialization.PublicFormat.Raw,
                )
                claim = store.claim_pairing(
                    pairing_code=pairing["pairing_code"],
                    device_name=name,
                    public_key=base64.b64encode(public_key).decode("ascii"),
                    signature=base64.b64encode(
                        private_key.sign(pairing["challenge"].encode("utf-8"))
                    ).decode("ascii"),
                )
                store.approve_device(claim["device_id"], owner_token)
                return claim["device_id"], private_key

            old_device_id, old_private_key = enroll_device("Lost-key old Device")
            store.set_device_operations_write(old_device_id, True, owner_token)
            store.set_device_shared_read(old_device_id, True, owner_token)

            old_challenge = store.start_device_session_challenge(old_device_id)
            old_session = store.issue_device_session(
                old_challenge["challenge_id"],
                base64.b64encode(
                    old_private_key.sign(old_challenge["signing_message"].encode("utf-8"))
                ).decode("ascii"),
            )
            self.assertIn("device:operations:write", old_session["scopes"])
            self.assertIn("device:projects:read", old_session["scopes"])
            self.assertIsNotNone(store.get_device_session(old_session["access_token"]))

            # The old private key is unavailable for rotation. Option A uses the
            # existing Owner revoke proof, not a replacement-key bypass.
            proof = self._device_revoke_proof(
                client, old_device_id, owner_headers, password
            )
            proof_hash = hashlib.sha256(proof.encode("utf-8")).hexdigest()
            with client.app.state.database.connection() as connection:
                stored_proof = connection.execute(
                    """SELECT expires_at, owner_session_token_hash, action, resource_id,
                              consumed_at
                       FROM owner_action_proofs WHERE proof_hash=?""",
                    (proof_hash,),
                ).fetchone()
            self.assertEqual(
                stored_proof["owner_session_token_hash"],
                hashlib.sha256(owner_token.encode("utf-8")).hexdigest(),
            )
            self.assertEqual(stored_proof["action"], "device.revoke")
            self.assertEqual(stored_proof["resource_id"], old_device_id)
            self.assertIsNone(stored_proof["consumed_at"])
            expires_at = datetime.fromisoformat(
                stored_proof["expires_at"].replace("Z", "+00:00")
            )
            ttl_seconds = (expires_at - datetime.now(timezone.utc)).total_seconds()
            self.assertGreater(ttl_seconds, 45)
            self.assertLessEqual(ttl_seconds, 60)

            revoked = client.post(
                f"/devices/{old_device_id}/revoke",
                json={"proof": proof},
                headers=owner_headers,
            )
            self.assertEqual(revoked.status_code, 200)
            self.assertEqual(revoked.json()["status"], "revoked")
            replay = client.post(
                f"/devices/{old_device_id}/revoke",
                json={"proof": proof},
                headers=owner_headers,
            )
            self.assertEqual(replay.status_code, 403)
            self.assertIsNone(store.get_device_session(old_session["access_token"]))

            with client.app.state.database.connection() as connection:
                old_operation_grant = connection.execute(
                    "SELECT revoked_at FROM device_operation_grants WHERE device_id=?",
                    (old_device_id,),
                ).fetchone()
                old_read_grant = connection.execute(
                    "SELECT revoked_at FROM device_shared_read_grants WHERE device_id=?",
                    (old_device_id,),
                ).fetchone()
                old_session_row = connection.execute(
                    "SELECT revoked_at FROM device_sessions WHERE device_id=?",
                    (old_device_id,),
                ).fetchone()
            self.assertIsNotNone(old_operation_grant["revoked_at"])
            self.assertIsNotNone(old_read_grant["revoked_at"])
            self.assertIsNotNone(old_session_row["revoked_at"])

            new_device_id, new_private_key = enroll_device("Replacement Device")
            self.assertNotEqual(new_device_id, old_device_id)
            self.assertNotEqual(
                old_private_key.public_key().public_bytes(
                    encoding=serialization.Encoding.Raw,
                    format=serialization.PublicFormat.Raw,
                ),
                new_private_key.public_key().public_bytes(
                    encoding=serialization.Encoding.Raw,
                    format=serialization.PublicFormat.Raw,
                ),
            )

            new_challenge = store.start_device_session_challenge(new_device_id)
            new_session = store.issue_device_session(
                new_challenge["challenge_id"],
                base64.b64encode(
                    new_private_key.sign(new_challenge["signing_message"].encode("utf-8"))
                ).decode("ascii"),
            )
            self.assertEqual(set(new_session["scopes"]), {"device:session:self"})
            self.assertFalse(
                store.device_session_has_scope(
                    new_session["access_token"], "device:operations:write"
                )
            )
            self.assertFalse(
                store.device_session_has_scope(
                    new_session["access_token"], "device:projects:read"
                )
            )

            with client.app.state.database.connection() as connection:
                self.assertEqual(
                    connection.execute(
                        "SELECT COUNT(*) FROM device_operation_grants WHERE device_id=?",
                        (new_device_id,),
                    ).fetchone()[0],
                    0,
                )
                self.assertEqual(
                    connection.execute(
                        "SELECT COUNT(*) FROM device_shared_read_grants WHERE device_id=?",
                        (new_device_id,),
                    ).fetchone()[0],
                    0,
                )

            old_events = client.get(
                f"/devices/{old_device_id}/events", headers=owner_headers
            ).json()["events"]
            new_events = client.get(
                f"/devices/{new_device_id}/events", headers=owner_headers
            ).json()["events"]
            self.assertIn("device_revoked", [event["event_type"] for event in old_events])
            self.assertIn("device_claimed", [event["event_type"] for event in new_events])
            self.assertIn("device_approved", [event["event_type"] for event in new_events])
            self.assertNotIn("device_revoked", [event["event_type"] for event in new_events])

    def test_device_claim_rejects_bad_proof_and_redacts_validation_input(self) -> None:
        secret = "e" * 48
        password = "a sufficiently long owner password"
        with self.client(secret) as client:
            self.assertEqual(
                client.post(
                    "/auth/setup",
                    json={"password": password},
                    headers={"X-GLAFIRA-Setup-Token": secret},
                ).status_code,
                201,
            )
            owner = client.post("/auth/login", json={"password": password}).json()
            headers = {"Authorization": f"Bearer {owner['access_token']}"}
            pairing = client.post("/devices/pairing", headers=headers).json()
            private_key = Ed25519PrivateKey.generate()
            public_key = private_key.public_key().public_bytes(
                encoding=serialization.Encoding.Raw,
                format=serialization.PublicFormat.Raw,
            )
            invalid_proof = {
                "pairing_code": pairing["pairing_code"],
                "device_name": "Android",
                "public_key": base64.b64encode(public_key).decode("ascii"),
                "signature": base64.b64encode(b"\x00" * 64).decode("ascii"),
            }
            rejected = client.post("/devices/claim", json=invalid_proof)
            self.assertEqual(rejected.status_code, 409)

            malformed = client.post(
                "/devices/claim",
                json={**invalid_proof, "untrusted_field": "do-not-echo-this"},
            )
            self.assertEqual(malformed.status_code, 422)
            self.assertNotIn("do-not-echo-this", malformed.text)
            self.assertNotIn(pairing["pairing_code"], malformed.text)

            # Failed proof does not consume the one-time pairing code.
            valid_proof = {
                **invalid_proof,
                "signature": base64.b64encode(
                    private_key.sign(pairing["challenge"].encode("utf-8"))
                ).decode("ascii"),
            }
            accepted = client.post("/devices/claim", json=valid_proof)
            self.assertEqual(accepted.status_code, 202)


    def test_active_pairing_challenges_are_bounded_and_released_after_claim(self) -> None:
        secret = "f" * 48
        password = "a sufficiently long owner password"
        with self.client(secret) as client:
            self.assertEqual(
                client.post(
                    "/auth/setup",
                    json={"password": password},
                    headers={"X-GLAFIRA-Setup-Token": secret},
                ).status_code,
                201,
            )
            owner = client.post("/auth/login", json={"password": password}).json()
            headers = {"Authorization": f"Bearer {owner['access_token']}"}
            pairings = []
            for _ in range(5):
                response = client.post("/devices/pairing", headers=headers)
                self.assertEqual(response.status_code, 201)
                pairings.append(response.json())

            limited = client.post("/devices/pairing", headers=headers)
            self.assertEqual(limited.status_code, 429)
            self.assertGreaterEqual(int(limited.headers["retry-after"]), 1)

            private_key = Ed25519PrivateKey.generate()
            public_key = private_key.public_key().public_bytes(
                encoding=serialization.Encoding.Raw,
                format=serialization.PublicFormat.Raw,
            )
            claim = client.post(
                "/devices/claim",
                json={
                    "pairing_code": pairings[0]["pairing_code"],
                    "device_name": "Android",
                    "public_key": base64.b64encode(public_key).decode("ascii"),
                    "signature": base64.b64encode(
                        private_key.sign(pairings[0]["challenge"].encode("utf-8"))
                    ).decode("ascii"),
                },
            )
            self.assertEqual(claim.status_code, 202)
            replacement = client.post("/devices/pairing", headers=headers)
            self.assertEqual(replacement.status_code, 201)

    def test_owner_can_cancel_unconsumed_pairings_after_lost_response(self) -> None:
        secret = "j" * 48
        password = "a sufficiently long owner password"
        with self.client(secret) as client:
            self.assertEqual(
                client.post(
                    "/auth/setup",
                    json={"password": password},
                    headers={"X-GLAFIRA-Setup-Token": secret},
                ).status_code,
                201,
            )
            login = client.post("/auth/login", json={"password": password})
            headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
            for _ in range(5):
                self.assertEqual(
                    client.post("/devices/pairing", headers=headers).status_code,
                    201,
                )

            self.assertEqual(
                client.post("/devices/pairing", headers=headers).status_code,
                429,
            )
            cancelled = client.post("/devices/pairing/cancel", headers=headers)
            self.assertEqual(cancelled.status_code, 200)
            self.assertEqual(cancelled.json(), {"cancelled": 5})
            self.assertEqual(
                client.post("/devices/pairing", headers=headers).status_code,
                201,
            )

            self.assertEqual(
                client.post("/devices/pairing/cancel").status_code,
                401,
            )

    def test_invalid_pairing_proof_does_not_take_sqlite_writer_lock(self) -> None:
        with self.client("k" * 48) as client:
            store = IdentityStore(client.app.state.database)
            owner_token = self._owner_session(store)
            pairing = store.start_pairing(owner_token)
            private_key = Ed25519PrivateKey.generate()
            public_key = private_key.public_key().public_bytes(
                encoding=serialization.Encoding.Raw,
                format=serialization.PublicFormat.Raw,
            )
            invalid_signature = base64.b64encode(b"\x00" * 64).decode("ascii")

            # A competing owner write holds SQLite's writer lock. Invalid proof
            # must be rejected by the read/verification phase without waiting
            # for that lock or delaying the owner's operation.
            with client.app.state.database.connection() as writer:
                writer.execute("BEGIN IMMEDIATE")
                with self.assertRaises(IdentityError):
                    store.claim_pairing(
                        pairing_code=pairing["pairing_code"],
                        device_name="Untrusted",
                        public_key=base64.b64encode(public_key).decode("ascii"),
                        signature=invalid_signature,
                    )

    def test_device_owner_writes_revalidate_session_inside_transaction(self) -> None:
        secret = "h" * 48
        password = "a sufficiently long owner password"
        with self.client(secret) as client:
            self.assertEqual(
                client.post(
                    "/auth/setup",
                    json={"password": password},
                    headers={"X-GLAFIRA-Setup-Token": secret},
                ).status_code,
                201,
            )
            store = IdentityStore(client.app.state.database)

            def login_headers() -> dict[str, str]:
                login = client.post("/auth/login", json={"password": password})
                self.assertEqual(login.status_code, 200)
                return {"Authorization": f"Bearer {login.json()['access_token']}"}

            original_require = identity_api_module._require_owner_async

            async def revoke_after_preflight(request, authorization, *, executor):
                token = await original_require(
                    request, authorization, executor=executor
                )
                self.assertTrue(IdentityStore(request.app.state.database).revoke_session(token))
                return token

            # A session revoked immediately after the route's fast preflight
            # must not be able to create a pairing challenge.
            headers = login_headers()
            with patch.object(
                identity_api_module, "_require_owner_async", new=revoke_after_preflight
            ):
                rejected_pairing = client.post("/devices/pairing", headers=headers)
            self.assertEqual(rejected_pairing.status_code, 401)
            with client.app.state.database.connection() as connection:
                self.assertEqual(
                    connection.execute("SELECT COUNT(*) FROM pairing_codes").fetchone()[0],
                    0,
                )

            # Prepare a pending device under a fresh owner session.
            headers = login_headers()
            pairing = client.post("/devices/pairing", headers=headers).json()
            private_key = Ed25519PrivateKey.generate()
            public_key = private_key.public_key().public_bytes(
                encoding=serialization.Encoding.Raw,
                format=serialization.PublicFormat.Raw,
            )
            claim = client.post(
                "/devices/claim",
                json={
                    "pairing_code": pairing["pairing_code"],
                    "device_name": "Android",
                    "public_key": base64.b64encode(public_key).decode("ascii"),
                    "signature": base64.b64encode(
                        private_key.sign(pairing["challenge"].encode("utf-8"))
                    ).decode("ascii"),
                },
            )
            self.assertEqual(claim.status_code, 202)
            device_id = claim.json()["device_id"]

            # Approval must revalidate the session after acquiring the writer lock.
            headers = login_headers()
            with patch.object(
                identity_api_module, "_require_owner_async", new=revoke_after_preflight
            ):
                rejected_approval = client.post(
                    f"/devices/{device_id}/approve", headers=headers
                )
            self.assertEqual(rejected_approval.status_code, 401)
            with client.app.state.database.connection() as connection:
                self.assertEqual(
                    connection.execute(
                        "SELECT status FROM trusted_devices WHERE device_id=?", (device_id,)
                    ).fetchone()["status"],
                    "pending",
                )

            # Revoke has its own lane, but it also performs the same transaction-time
            # owner-session validation before changing trusted-device state.
            headers = login_headers()
            self.assertEqual(
                client.post(f"/devices/{device_id}/approve", headers=headers).status_code,
                200,
            )
            headers = login_headers()
            with patch.object(
                identity_api_module, "_require_owner_async", new=revoke_after_preflight
            ):
                rejected_list = client.get("/devices", headers=headers)
            self.assertEqual(rejected_list.status_code, 401)

            headers = login_headers()
            with patch.object(
                identity_api_module, "_require_owner_async", new=revoke_after_preflight
            ):
                rejected_events = client.get(
                    f"/devices/{device_id}/events", headers=headers
                )
            self.assertEqual(rejected_events.status_code, 401)

            headers = login_headers()
            proof = self._device_revoke_proof(client, device_id, headers, password)
            with patch.object(
                identity_api_module, "_require_owner_async", new=revoke_after_preflight
            ):
                rejected_revoke = client.post(
                    f"/devices/{device_id}/revoke",
                    json={"proof": proof},
                    headers=headers,
                )
            self.assertEqual(rejected_revoke.status_code, 401)
            with client.app.state.database.connection() as connection:
                self.assertEqual(
                    connection.execute(
                        "SELECT status FROM trusted_devices WHERE device_id=?", (device_id,)
                    ).fetchone()["status"],
                    "trusted",
                )

    def test_device_write_holds_writer_lock_across_session_validation_and_commit(self) -> None:
        secret = "j" * 48
        password = "a sufficiently long owner password"
        with self.client(secret) as client:
            self.assertEqual(
                client.post(
                    "/auth/setup",
                    json={"password": password},
                    headers={"X-GLAFIRA-Setup-Token": secret},
                ).status_code,
                201,
            )
            login = client.post("/auth/login", json={"password": password}).json()
            token = login["access_token"]
            store = IdentityStore(client.app.state.database)
            pairing = client.post(
                "/devices/pairing", headers={"Authorization": f"Bearer {token}"}
            ).json()
            private_key = Ed25519PrivateKey.generate()
            public_key = private_key.public_key().public_bytes(
                encoding=serialization.Encoding.Raw,
                format=serialization.PublicFormat.Raw,
            )
            claim = client.post(
                "/devices/claim",
                json={
                    "pairing_code": pairing["pairing_code"],
                    "device_name": "Android",
                    "public_key": base64.b64encode(public_key).decode("ascii"),
                    "signature": base64.b64encode(
                        private_key.sign(pairing["challenge"].encode("utf-8"))
                    ).decode("ascii"),
                },
            )
            self.assertEqual(claim.status_code, 202)
            device_id = claim.json()["device_id"]

            check_entered = Event()
            release_check = Event()
            revoke_started = Event()
            revoke_finished = Event()
            original_check = IdentityStore._require_active_owner_session

            def gated_check(connection, owner_session_token, operation_time):
                check_entered.set()
                if not release_check.wait(5):
                    raise TimeoutError("test did not release transaction-time session check")
                return original_check(connection, owner_session_token, operation_time)

            def revoke_owner_session():
                revoke_started.set()
                result = store.revoke_session(token)
                revoke_finished.set()
                return result

            try:
                with patch.object(
                    IdentityStore,
                    "_require_active_owner_session",
                    new=staticmethod(gated_check),
                ):
                    with ThreadPoolExecutor(max_workers=2) as pool:
                        approval = pool.submit(store.approve_device, device_id, token)
                        self.assertTrue(check_entered.wait(3))
                        revocation = pool.submit(revoke_owner_session)
                        self.assertTrue(revoke_started.wait(2))
                        # BEGIN IMMEDIATE must already hold the writer lock when
                        # the transaction-time session check is reached. A competing
                        # logout cannot commit until approval commits or rolls back.
                        self.assertFalse(revoke_finished.wait(0.15))
                        release_check.set()
                        approval.result(timeout=5)
                        self.assertTrue(revocation.result(timeout=5))
            finally:
                release_check.set()

            with client.app.state.database.connection() as connection:
                self.assertEqual(
                    connection.execute(
                        "SELECT status FROM trusted_devices WHERE device_id=?", (device_id,)
                    ).fetchone()["status"],
                    "trusted",
                )

    def test_recovery_status_admission_is_independent_from_submissions(self) -> None:
        with self.client() as client:
            entered = [Event(), Event()]
            release = Event()

            def occupy_submission_worker(ready: Event) -> None:
                ready.set()
                if not release.wait(5):
                    raise TimeoutError("test did not release recovery submission worker")

            with ThreadPoolExecutor(max_workers=2) as submission_pool:
                workers = [
                    submission_pool.submit(occupy_submission_worker, ready)
                    for ready in entered
                ]
                try:
                    self.assertTrue(all(ready.wait(2) for ready in entered))
                    with patch.object(
                        identity_api_module,
                        "_AUTH_RECOVERY_EXECUTOR",
                        submission_pool,
                    ):
                        with ThreadPoolExecutor(max_workers=1) as request_pool:
                            status_request = request_pool.submit(
                                client.post,
                                "/auth/sessions/recover/status",
                                json={"recovery_id": "a" * 32},
                                headers={"Idempotency-Key": "a" * 32},
                            )
                            try:
                                response = status_request.result(timeout=2)
                            except TimeoutError:
                                release.set()
                                self.fail(
                                    "receipt lookup queued behind occupied password-recovery workers"
                                )
                    # A missing receipt is expected, but the status executor
                    # must serve it while both password workers remain occupied.
                    self.assertEqual(response.status_code, 404)
                finally:
                    release.set()
                    for worker in workers:
                        worker.result(timeout=2)

    def test_unauthenticated_device_mutations_do_not_consume_owner_slots(self) -> None:
        with self.client() as client:
            with (
                patch.object(
                    identity_api_module,
                    "_AUTH_DEVICE_OWNER_REQUEST_SLOTS",
                    identity_api_module.threading.BoundedSemaphore(0),
                ),
                patch.object(
                    identity_api_module,
                    "_AUTH_DEVICE_REVOKE_REQUEST_SLOTS",
                    identity_api_module.threading.BoundedSemaphore(0),
                ),
            ):
                for path in (
                    "/devices/pairing",
                    "/devices/pairing/cancel",
                    "/devices/example-device/approve",
                    "/devices/example-device/revoke",
                ):
                    with self.subTest(path=path):
                        response = client.post(
                            path, headers={"Authorization": "Bearer invalid-session-token"}
                        )
                        self.assertEqual(response.status_code, 401)

    def test_pairing_preflight_saturation_does_not_starve_device_revocation(self) -> None:
        secret = "k" * 48
        password = "a sufficiently long owner password"
        with self.client(secret) as client:
            self.assertEqual(
                client.post(
                    "/auth/setup",
                    json={"password": password},
                    headers={"X-GLAFIRA-Setup-Token": secret},
                ).status_code,
                201,
            )
            login = client.post("/auth/login", json={"password": password})
            self.assertEqual(login.status_code, 200)
            headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
            pairing = client.post("/devices/pairing", headers=headers).json()
            private_key = Ed25519PrivateKey.generate()
            public_key = private_key.public_key().public_bytes(
                encoding=serialization.Encoding.Raw,
                format=serialization.PublicFormat.Raw,
            )
            claim = client.post(
                "/devices/claim",
                json={
                    "pairing_code": pairing["pairing_code"],
                    "device_name": "Android",
                    "public_key": base64.b64encode(public_key).decode("ascii"),
                    "signature": base64.b64encode(
                        private_key.sign(pairing["challenge"].encode("utf-8"))
                    ).decode("ascii"),
                },
            )
            self.assertEqual(claim.status_code, 202)
            device_id = claim.json()["device_id"]
            self.assertEqual(
                client.post(f"/devices/{device_id}/approve", headers=headers).status_code,
                200,
            )
            proof = self._device_revoke_proof(client, device_id, headers, password)
            # Occupy both pairing preflight workers. Revocation has a
            # dedicated preflight executor and must remain available.
            preflight_executor = ThreadPoolExecutor(max_workers=2)
            release_preflight = Event()
            preflight_started = Event()
            started_lock = Lock()
            started_count = 0

            def occupy_preflight_worker() -> None:
                nonlocal started_count
                with started_lock:
                    started_count += 1
                    if started_count == 2:
                        preflight_started.set()
                release_preflight.wait(timeout=10)

            blockers = [
                preflight_executor.submit(occupy_preflight_worker)
                for _ in range(2)
            ]
            caller = ThreadPoolExecutor(max_workers=1)
            try:
                self.assertTrue(preflight_started.wait(timeout=3))
                with patch.object(
                    identity_api_module,
                    "_AUTH_DEVICE_PREFLIGHT_EXECUTOR",
                    preflight_executor,
                ):
                    revoke_future = caller.submit(
                        client.post,
                        f"/devices/{device_id}/revoke",
                        json={"proof": proof},
                        headers=headers,
                    )
                    revoked = revoke_future.result(timeout=3)
                self.assertEqual(revoked.status_code, 200)
            finally:
                release_preflight.set()
                for blocker in blockers:
                    blocker.result(timeout=3)
                preflight_executor.shutdown(wait=True)
                caller.shutdown(wait=True)

    def test_untrusted_claim_admission_cannot_starve_owner_device_revocation(self) -> None:
        secret = "i" * 48
        password = "a sufficiently long owner password"
        with self.client(secret) as client:
            self.assertEqual(
                client.post(
                    "/auth/setup",
                    json={"password": password},
                    headers={"X-GLAFIRA-Setup-Token": secret},
                ).status_code,
                201,
            )
            login = client.post("/auth/login", json={"password": password})
            headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
            pairing = client.post("/devices/pairing", headers=headers).json()
            private_key = Ed25519PrivateKey.generate()
            public_key = private_key.public_key().public_bytes(
                encoding=serialization.Encoding.Raw,
                format=serialization.PublicFormat.Raw,
            )
            claim = client.post(
                "/devices/claim",
                json={
                    "pairing_code": pairing["pairing_code"],
                    "device_name": "Android",
                    "public_key": base64.b64encode(public_key).decode("ascii"),
                    "signature": base64.b64encode(
                        private_key.sign(pairing["challenge"].encode("utf-8"))
                    ).decode("ascii"),
                },
            )
            device_id = claim.json()["device_id"]
            self.assertEqual(
                client.post(f"/devices/{device_id}/approve", headers=headers).status_code,
                200,
            )

            # Exhaust unauthenticated claim admission; this must not consume
            # the authenticated owner's reserved revocation capacity.
            exhausted_claim_slots = identity_api_module.threading.BoundedSemaphore(0)
            with patch.object(
                identity_api_module,
                "_AUTH_DEVICE_CLAIM_REQUEST_SLOTS",
                exhausted_claim_slots,
            ):
                rejected_claim = client.post(
                    "/devices/claim",
                    json={
                        "pairing_code": "x" * 40,
                        "device_name": "noise",
                        "public_key": "x" * 44,
                        "signature": "x" * 88,
                    },
                )
                self.assertEqual(rejected_claim.status_code, 429)

            class RecordingSemaphore:
                def __init__(self) -> None:
                    self.delegate = identity_api_module.threading.BoundedSemaphore(1)
                    self.acquire_calls = 0

                def acquire(self, blocking: bool = True) -> bool:
                    self.acquire_calls += 1
                    return self.delegate.acquire(blocking=blocking)

                def release(self) -> None:
                    self.delegate.release()

            proof = self._device_revoke_proof(client, device_id, headers, password)
            revoke_slots = RecordingSemaphore()
            with patch.object(
                identity_api_module, "_AUTH_DEVICE_REVOKE_REQUEST_SLOTS", revoke_slots
            ):
                # Invalid callers are rejected before they can occupy the reserved
                # owner revocation slot.
                unauthenticated = client.post(f"/devices/{device_id}/revoke")
                self.assertEqual(unauthenticated.status_code, 401)
                self.assertEqual(revoke_slots.acquire_calls, 0)

                # Occupy every claim worker. Owner revocation must still finish
                # on its separate executor before those workers are released.
                claim_executor = ThreadPoolExecutor(max_workers=2)
                release_claim_workers = Event()
                claim_workers_started = Event()
                started_lock = Lock()
                started_count = 0

                def occupy_claim_worker() -> None:
                    nonlocal started_count
                    with started_lock:
                        started_count += 1
                        if started_count == 2:
                            claim_workers_started.set()
                    release_claim_workers.wait(timeout=10)

                blockers = [
                    claim_executor.submit(occupy_claim_worker)
                    for _ in range(2)
                ]
                caller = ThreadPoolExecutor(max_workers=1)
                try:
                    self.assertTrue(claim_workers_started.wait(timeout=3))
                    with patch.object(
                        identity_api_module,
                        "_AUTH_DEVICE_CLAIM_EXECUTOR",
                        claim_executor,
                    ):
                        revoke_future = caller.submit(
                            client.post,
                            f"/devices/{device_id}/revoke",
                            json={"proof": proof},
                            headers=headers,
                        )
                        revoked = revoke_future.result(timeout=3)
                    self.assertEqual(revoked.status_code, 200)
                    self.assertEqual(revoked.json()["status"], "revoked")
                    self.assertEqual(revoke_slots.acquire_calls, 1)
                finally:
                    release_claim_workers.set()
                    for blocker in blockers:
                        blocker.result(timeout=3)
                    claim_executor.shutdown(wait=True)
                    caller.shutdown(wait=True)

    def test_recently_validated_owner_has_reserved_revocation_preflight(self) -> None:
        secret = "r" * 48
        password = "a sufficiently long owner password"
        with self.client(secret) as client:
            self.assertEqual(
                client.post(
                    "/auth/setup",
                    json={"password": password},
                    headers={"X-GLAFIRA-Setup-Token": secret},
                ).status_code,
                201,
            )
            login = client.post("/auth/login", json={"password": password})
            self.assertEqual(login.status_code, 200)
            headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
            pairing = client.post("/devices/pairing", headers=headers).json()
            private_key = Ed25519PrivateKey.generate()
            public_key = private_key.public_key().public_bytes(
                encoding=serialization.Encoding.Raw,
                format=serialization.PublicFormat.Raw,
            )
            claim = client.post(
                "/devices/claim",
                json={
                    "pairing_code": pairing["pairing_code"],
                    "device_name": "Android",
                    "public_key": base64.b64encode(public_key).decode("ascii"),
                    "signature": base64.b64encode(
                        private_key.sign(pairing["challenge"].encode("utf-8"))
                    ).decode("ascii"),
                },
            )
            self.assertEqual(claim.status_code, 202)
            device_id = claim.json()["device_id"]
            self.assertEqual(
                client.post(f"/devices/{device_id}/approve", headers=headers).status_code,
                200,
            )

            # Issue the proof while the owner session is fresh, then verify
            # the reserved preflight lane still admits the final transaction.
            proof = self._device_revoke_proof(client, device_id, headers, password)
            with patch.object(
                identity_api_module,
                "_AUTH_DEVICE_REVOKE_PREFLIGHT_SLOTS",
                identity_api_module.threading.BoundedSemaphore(0),
            ):
                revoked = client.post(
                    f"/devices/{device_id}/revoke",
                    json={"proof": proof},
                    headers=headers,
                )
            self.assertEqual(revoked.status_code, 200)
            self.assertEqual(revoked.json()["status"], "revoked")

    def test_device_claim_attempts_are_limited_per_pairing_challenge(self) -> None:
        secret = "v" * 48
        password = "a sufficiently long owner password"
        with self.client(secret) as client:
            self.assertEqual(
                client.post(
                    "/auth/setup",
                    json={"password": password},
                    headers={"X-GLAFIRA-Setup-Token": secret},
                ).status_code,
                201,
            )
            login = client.post("/auth/login", json={"password": password})
            self.assertEqual(login.status_code, 200)
            headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
            first_pairing = client.post("/devices/pairing", headers=headers).json()
            second_pairing = client.post("/devices/pairing", headers=headers).json()
            private_key = Ed25519PrivateKey.generate()
            public_key = private_key.public_key().public_bytes(
                encoding=serialization.Encoding.Raw,
                format=serialization.PublicFormat.Raw,
            )
            invalid_signature = base64.b64encode(
                private_key.sign(b"not-the-issued-pairing-challenge")
            ).decode("ascii")
            body = {
                "device_name": "Android",
                "public_key": base64.b64encode(public_key).decode("ascii"),
                "signature": invalid_signature,
            }
            with identity_api_module._DEVICE_CLAIM_RATE_LIMITER_LOCK:
                identity_api_module._DEVICE_CLAIM_RATE_LIMITER.clear()
            with patch.object(identity_api_module, "_DEVICE_CLAIM_RATE_LIMIT", 1):
                first = client.post(
                    "/devices/claim",
                    json={**body, "pairing_code": first_pairing["pairing_code"]},
                )
                unrelated = client.post(
                    "/devices/claim",
                    json={**body, "pairing_code": second_pairing["pairing_code"]},
                )
                limited = client.post(
                    "/devices/claim",
                    json={**body, "pairing_code": first_pairing["pairing_code"]},
                )
            self.assertEqual(first.status_code, 409)
            self.assertEqual(unrelated.status_code, 409)
            self.assertEqual(limited.status_code, 429)
            retry_after = int(limited.headers["Retry-After"])
            self.assertGreaterEqual(retry_after, 1)
            self.assertLessEqual(retry_after, 60)

    def test_recently_validated_owner_inventory_uses_reserved_read_preflight(self) -> None:
        with self.client() as client:
            store = IdentityStore(client.app.state.database)
            token = self._owner_session(store)
            identity_api_module._remember_validated_owner_token(token)
            with patch.object(
                identity_api_module,
                "_AUTH_DEVICE_READ_PREFLIGHT_SLOTS",
                identity_api_module.threading.BoundedSemaphore(0),
            ):
                response = client.get(
                    "/devices", headers={"Authorization": f"Bearer {token}"}
                )
            self.assertEqual(response.status_code, 200)

    def test_revoked_owner_tokens_are_removed_from_reserved_cache(self) -> None:
        with self.client() as client:
            store = IdentityStore(client.app.state.database)
            token = self._owner_session(store)
            identity_api_module._remember_validated_owner_token(token)
            self.assertTrue(identity_api_module._has_recently_validated_owner_token(token))
            self.assertTrue(store.revoke_session(token))
            response = client.get(
                "/devices", headers={"Authorization": f"Bearer {token}"}
            )
            self.assertEqual(response.status_code, 401)
            self.assertFalse(identity_api_module._has_recently_validated_owner_token(token))

    def test_logout_invalidates_reserved_owner_token_cache(self) -> None:
        secret = "w" * 48
        password = "a sufficiently long owner password"
        with self.client(secret) as client:
            self.assertEqual(
                client.post(
                    "/auth/setup",
                    json={"password": password},
                    headers={"X-GLAFIRA-Setup-Token": secret},
                ).status_code,
                201,
            )
            token = client.post("/auth/login", json={"password": password}).json()["access_token"]
            self.assertTrue(identity_api_module._has_recently_validated_owner_token(token))
            self.assertEqual(
                client.post(
                    "/auth/logout", headers={"Authorization": f"Bearer {token}"}
                ).status_code,
                204,
            )
            self.assertFalse(identity_api_module._has_recently_validated_owner_token(token))

    def test_successful_device_inventory_read_refreshes_owner_revocation_eligibility(self) -> None:
        with self.client() as client:
            store = IdentityStore(client.app.state.database)
            token = self._owner_session(store)
            fingerprint = identity_api_module._owner_token_fingerprint(token)
            with identity_api_module._VALIDATED_OWNER_TOKEN_CACHE_LOCK:
                identity_api_module._VALIDATED_OWNER_TOKEN_CACHE[fingerprint] = 0.0
            response = client.get(
                "/devices", headers={"Authorization": f"Bearer {token}"}
            )
            self.assertEqual(response.status_code, 200)
            self.assertTrue(
                identity_api_module._has_recently_validated_owner_token(token)
            )

    def test_unauthenticated_device_reads_do_not_consume_owner_read_slots(self) -> None:
        class RecordingSemaphore:
            def __init__(self) -> None:
                self.delegate = identity_api_module.threading.BoundedSemaphore(4)
                self.acquire_calls = 0

            def acquire(self, blocking: bool = True) -> bool:
                self.acquire_calls += 1
                return self.delegate.acquire(blocking=blocking)

            def release(self) -> None:
                self.delegate.release()

        slots = RecordingSemaphore()
        with self.client("h" * 48) as client:
            with patch.object(
                identity_api_module, "_AUTH_DEVICE_READ_REQUEST_SLOTS", slots
            ):
                self.assertEqual(client.get("/devices").status_code, 401)
                self.assertEqual(
                    client.get("/devices/example-device/events").status_code, 401
                )
            self.assertEqual(slots.acquire_calls, 0)

    def test_device_read_routes_reject_excess_concurrency_before_queuing_work(self) -> None:
        secret = "g" * 48
        password = "a sufficiently long owner password"
        with self.client(secret) as client:
            self.assertEqual(
                client.post(
                    "/auth/setup",
                    json={"password": password},
                    headers={"X-GLAFIRA-Setup-Token": secret},
                ).status_code,
                201,
            )
            owner = client.post("/auth/login", json={"password": password}).json()
            headers = {"Authorization": f"Bearer {owner['access_token']}"}
            blocked = identity_api_module.threading.BoundedSemaphore(0)
            with patch.object(identity_api_module, "_AUTH_DEVICE_READ_REQUEST_SLOTS", blocked):
                self.assertEqual(client.get("/devices", headers=headers).status_code, 429)
                self.assertEqual(
                    client.get("/devices/example-device/events", headers=headers).status_code,
                    429,
                )

    def test_bridge_tls_owner_api_stages_activates_disables_and_retires_generations(self) -> None:
        # API lifecycle tests run on non-Windows CI; explicitly inject a test-only EFS stand-in.
        efs_patcher = patch.object(
            BridgeCertificateStore,
            "_protect_private_key_with_windows_efs",
            new=staticmethod(lambda _path: None),
        )
        verifier_patcher = patch.object(
            BridgeCertificateStore,
            "_verify_open_key_file_is_encrypted",
            new=staticmethod(lambda _descriptor: None),
        )
        efs_patcher.start()
        verifier_patcher.start()
        path_guard_patcher = patch.object(
            BridgeCertificateStore,
            "_reject_reparse",
            new=staticmethod(lambda _path: None),
        )
        path_guard_patcher.start()
        self.addCleanup(efs_patcher.stop)
        self.addCleanup(verifier_patcher.stop)
        self.addCleanup(path_guard_patcher.stop)
        local_data = tempfile.TemporaryDirectory()
        self.addCleanup(local_data.cleanup)
        test_settings = Settings(
            profile="local",
            host="127.0.0.1",
            port=0,
            data_dir=Path(local_data.name),
            allowed_origins=("http://tauri.localhost",),
        )
        secret = "w" * 48
        password = "a sufficiently long owner password"
        with self.client(secret, settings=test_settings) as client:
            self.assertEqual(
                client.post(
                    "/auth/setup",
                    json={"password": password},
                    headers={"X-GLAFIRA-Setup-Token": secret},
                ).status_code,
                201,
            )
            login = client.post("/auth/login", json={"password": password})
            headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

            private_key = Ed25519PrivateKey.generate()
            now = datetime.now(timezone.utc).replace(tzinfo=None)
            subject = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "GLAFIRA Bridge")])
            certificate = (
                x509.CertificateBuilder()
                .subject_name(subject)
                .issuer_name(subject)
                .public_key(private_key.public_key())
                .serial_number(x509.random_serial_number())
                .not_valid_before(now - timedelta(minutes=1))
                .not_valid_after(now + timedelta(days=30))
                .add_extension(
                    x509.SubjectAlternativeName(
                        [x509.IPAddress(ipaddress.ip_address("192.0.2.10"))]
                    ),
                    critical=False,
                )
                .sign(private_key, algorithm=None)
            )
            certificate_pem = certificate.public_bytes(serialization.Encoding.PEM).decode("ascii")
            private_key_pem = private_key.private_bytes(
                serialization.Encoding.PEM,
                serialization.PrivateFormat.PKCS8,
                serialization.NoEncryption(),
            ).decode("ascii")

            staged = client.post(
                "/bridge/tls/stage",
                headers={**headers, "Idempotency-Key": "a" * 32},
                json={
                    "bind_host": "192.0.2.10",
                    "bind_port": 8765,
                    "certificate_pem": certificate_pem,
                    "private_key_pem": private_key_pem,
                },
            )
            self.assertEqual(staged.status_code, 201, staged.text)
            staged_data = staged.json()
            generation = staged_data["generation"]
            self.assertEqual(len(generation), 32)
            self.assertTrue(Path(staged_data["certificate_path"]).is_file())
            self.assertTrue(Path(staged_data["private_key_path"]).is_file())
            self.assertNotIn(private_key_pem, staged.text)
            staged_replay = client.post(
                "/bridge/tls/stage",
                headers={**headers, "Idempotency-Key": "a" * 32},
                json={
                    "bind_host": "192.0.2.10",
                    "bind_port": 8765,
                    "certificate_pem": certificate_pem,
                    "private_key_pem": private_key_pem,
                },
            )
            self.assertEqual(staged_replay.status_code, 201, staged_replay.text)
            self.assertTrue(staged_replay.json()["replayed"])
            self.assertEqual(staged_replay.json()["generation"], generation)

            original_settings = client.app.state.settings
            blocked_activation = client.post(
                "/bridge/tls/activate",
                headers={**headers, "Idempotency-Key": "b" * 32},
                json={"generation": generation, "bind_host": "192.0.2.10", "bind_port": 8765},
            )
            self.assertEqual(blocked_activation.status_code, 409)
            client.app.state.settings = dataclasses.replace(
                original_settings,
                bridge_host="192.0.2.10",
                bridge_port=8765,
                tls_cert_file=Path(staged_data["certificate_path"]),
                tls_key_file=Path(staged_data["private_key_path"]),
            )
            client.app.state.bridge_listener_ready = True
            client.app.state.bridge_certificate_sha256 = "0" * 64
            fingerprint_mismatch = client.post(
                "/bridge/tls/activate",
                headers={**headers, "Idempotency-Key": "b" * 32},
                json={"generation": generation, "bind_host": "192.0.2.10", "bind_port": 8765},
            )
            self.assertEqual(fingerprint_mismatch.status_code, 409)
            client.app.state.bridge_certificate_sha256 = staged_data["certificate_sha256"]
            activated = client.post(
                "/bridge/tls/activate",
                headers={**headers, "Idempotency-Key": "b" * 32},
                json={"generation": generation, "bind_host": "192.0.2.10", "bind_port": 8765},
            )
            self.assertEqual(activated.status_code, 200, activated.text)
            self.assertEqual(activated.json()["generation"], generation)
            activated_replay = client.post(
                "/bridge/tls/activate",
                headers={**headers, "Idempotency-Key": "b" * 32},
                json={"generation": generation, "bind_host": "192.0.2.10", "bind_port": 8765},
            )
            self.assertEqual(activated_replay.status_code, 200, activated_replay.text)
            self.assertTrue(activated_replay.json()["replayed"])
            changed_replay = client.post(
                "/bridge/tls/activate",
                headers={**headers, "Idempotency-Key": "b" * 32},
                json={"generation": generation, "bind_host": "192.0.2.10", "bind_port": 8766},
            )
            self.assertEqual(changed_replay.status_code, 409)
            self.assertEqual(
                client.get("/bridge/tls/status", headers=headers).json(),
                {
                    "enabled": True,
                    "active_generation": generation,
                    "listener_ready": True,
                    "configuration_error": None,
                    "certificate_sha256": staged_data["certificate_sha256"],
                    "not_valid_before": certificate.not_valid_before_utc.isoformat(),
                    "not_valid_after": certificate.not_valid_after_utc.isoformat(),
                },
            )
            status_response = client.get("/bridge/tls/status", headers=headers)
            self.assertEqual(status_response.status_code, 200)
            self.assertNotIn("certificate_pem", status_response.text)
            self.assertNotIn("private_key_pem", status_response.text)
            self.assertNotIn("private-key.pem", status_response.text)
            self.assertNotIn("certificate_path", status_response.text)

            certificate_path = Path(staged_data["certificate_path"])
            original_certificate = certificate_path.read_bytes()
            certificate_path.write_bytes(b"not a valid certificate")
            damaged_status = client.get("/bridge/tls/status", headers=headers)
            self.assertEqual(damaged_status.status_code, 503)
            certificate_path.write_bytes(original_certificate)

            active_retire = client.post(
                "/bridge/tls/retire",
                headers={**headers, "Idempotency-Key": "d" * 32},
                json={"generation": generation},
            )
            self.assertEqual(active_retire.status_code, 400)

            blocked_disable = client.post("/bridge/tls/disable", headers={**headers, "Idempotency-Key": "c" * 32})
            self.assertEqual(blocked_disable.status_code, 409)

            client.app.state.settings = original_settings
            client.app.state.bridge_listener_ready = False
            disabled = client.post("/bridge/tls/disable", headers={**headers, "Idempotency-Key": "c" * 32})
            self.assertEqual(disabled.status_code, 200, disabled.text)
            self.assertEqual(disabled.json(), {
                "operation_id": "c" * 32,
                "replayed": False,
                "enabled": False,
                "previous_generation": generation,
            })
            disabled_replay = client.post(
                "/bridge/tls/disable",
                headers={**headers, "Idempotency-Key": "c" * 32},
            )
            self.assertEqual(disabled_replay.status_code, 200, disabled_replay.text)
            self.assertTrue(disabled_replay.json()["replayed"])
            retired = client.post(
                "/bridge/tls/retire",
                headers={**headers, "Idempotency-Key": "d" * 32},
                json={"generation": generation},
            )
            self.assertEqual(retired.status_code, 200, retired.text)
            self.assertEqual(retired.json(), {
                "operation_id": "d" * 32,
                "replayed": False,
                "retired": True,
                "generation": generation,
            })
            retired_replay = client.post(
                "/bridge/tls/retire",
                headers={**headers, "Idempotency-Key": "d" * 32},
                json={"generation": generation},
            )
            self.assertEqual(retired_replay.status_code, 200, retired_replay.text)
            self.assertTrue(retired_replay.json()["replayed"])
            self.assertFalse(Path(staged_data["certificate_path"]).exists())
            self.assertFalse(Path(staged_data["private_key_path"]).exists())
            self.assertEqual(
                client.get("/bridge/tls/status", headers=headers).json(),
                {
                    "enabled": False,
                    "active_generation": None,
                    "listener_ready": False,
                    "configuration_error": None,
                    "certificate_sha256": None,
                    "not_valid_before": None,
                    "not_valid_after": None,
                },
            )

    def test_bridge_tls_control_routes_require_owner_and_redact_pem_validation_errors(self) -> None:
        secret = "v" * 48
        password = "a sufficiently long owner password"
        with self.client(secret) as client:
            self.assertEqual(
                client.get("/bridge/tls/status").status_code,
                401,
            )
            self.assertEqual(
                client.post(
                    "/bridge/tls/stage",
                    headers={"Idempotency-Key": "e" * 32},
                    json={
                        "bind_host": "192.0.2.10",
                        "bind_port": 8765,
                        "certificate_pem": "PRIVATE_CERTIFICATE_SENTINEL",
                        "private_key_pem": "PRIVATE_KEY_SENTINEL",
                    },
                ).status_code,
                401,
            )
            self.assertEqual(
                client.post(
                    "/auth/setup",
                    json={"password": password},
                    headers={"X-GLAFIRA-Setup-Token": secret},
                ).status_code,
                201,
            )
            login = client.post("/auth/login", json={"password": password})
            self.assertEqual(login.status_code, 200)
            headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

            status = client.get("/bridge/tls/status", headers=headers)
            self.assertEqual(status.status_code, 200)
            self.assertEqual(
                status.json(),
                {
                    "enabled": False,
                    "active_generation": None,
                    "listener_ready": False,
                    "configuration_error": None,
                    "certificate_sha256": None,
                    "not_valid_before": None,
                    "not_valid_after": None,
                },
            )
            self.assertEqual(status.headers.get("cache-control"), "no-store")

            invalid = client.post(
                "/bridge/tls/stage",
                headers={**headers, "Idempotency-Key": "e" * 32},
                json={
                    "bind_host": "192.0.2.10",
                    "bind_port": 8765,
                    "certificate_pem": "PRIVATE_CERTIFICATE_SENTINEL",
                    "private_key_pem": "PRIVATE_KEY_SENTINEL",
                },
            )
            self.assertEqual(invalid.status_code, 400)
            self.assertNotIn("PRIVATE_CERTIFICATE_SENTINEL", invalid.text)
            self.assertNotIn("PRIVATE_KEY_SENTINEL", invalid.text)

            unsafe_host = client.post(
                "/bridge/tls/stage",
                headers={**headers, "Idempotency-Key": "f" * 32},
                json={
                    "bind_host": "127.0.0.1",
                    "bind_port": 8765,
                    "certificate_pem": "certificate",
                    "private_key_pem": "private-key",
                },
            )
            self.assertEqual(unsafe_host.status_code, 400)

            invalid_session = client.get(
                "/bridge/tls/status",
                headers={"Authorization": "Bearer invalid-device-or-owner-token"},
            )
            self.assertEqual(invalid_session.status_code, 401)

    def test_owner_recovery_key_rotation_invalidates_the_previous_key(self) -> None:
        secret = "r" * 48
        password = "a sufficiently long owner password"
        with self.client(secret) as client:
            setup = client.post(
                "/auth/setup",
                json={"password": password},
                headers={"X-GLAFIRA-Setup-Token": secret},
            )
            self.assertEqual(setup.status_code, 201, setup.text)
            original_key = setup.json()["recovery_key"]
            login = client.post("/auth/login", json={"password": password})
            self.assertEqual(login.status_code, 200, login.text)
            headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
            rotated = client.post(
                "/auth/recovery-key/rotate",
                json={"password": password},
                headers=headers,
            )
            self.assertEqual(rotated.status_code, 200, rotated.text)
            replacement_key = rotated.json()["recovery_key"]
            self.assertNotEqual(original_key, replacement_key)
            self.assertEqual(
                client.post(
                    "/auth/recovery/start",
                    json={"recovery_id": "1" * 32, "recovery_key": original_key},
                    headers={"Idempotency-Key": "1" * 32},
                ).status_code,
                401,
            )
            accepted = client.post(
                "/auth/recovery/start",
                json={"recovery_id": "2" * 32, "recovery_key": replacement_key},
                headers={"Idempotency-Key": "2" * 32},
            )
            self.assertEqual(accepted.status_code, 202, accepted.text)
            self.assertEqual(accepted.json()["remaining_seconds"], 86400)

    def test_owner_recovery_requires_full_monotonic_delay_and_revokes_old_sessions(self) -> None:
        secret = "s" * 48
        password = "a sufficiently long owner password"
        new_password = "a different sufficiently long password"
        recovery_id = "3" * 32
        now = [100_000_000_000]
        with self.client(secret) as client:
            setup = client.post(
                "/auth/setup",
                json={"password": password},
                headers={"X-GLAFIRA-Setup-Token": secret},
            )
            self.assertEqual(setup.status_code, 201, setup.text)
            recovery_key = setup.json()["recovery_key"]
            login = client.post("/auth/login", json={"password": password})
            self.assertEqual(login.status_code, 200, login.text)
            old_token = login.json()["access_token"]
            with patch.object(identity_module.time, "monotonic_ns", side_effect=lambda: now[0]):
                started = client.post(
                    "/auth/recovery/start",
                    json={"recovery_id": recovery_id, "recovery_key": recovery_key},
                    headers={"Idempotency-Key": recovery_id},
                )
                self.assertEqual(started.status_code, 202, started.text)
                self.assertEqual(started.json()["remaining_seconds"], 86400)
                early = client.post(
                    "/auth/recovery/complete",
                    json={
                        "recovery_id": recovery_id,
                        "recovery_key": recovery_key,
                        "new_password": new_password,
                    },
                    headers={"Idempotency-Key": recovery_id},
                )
                self.assertEqual(early.status_code, 425, early.text)
                self.assertEqual(early.headers.get("retry-after"), "86400")
                now[0] += 24 * 60 * 60 * 1_000_000_000
                completed = client.post(
                    "/auth/recovery/complete",
                    json={
                        "recovery_id": recovery_id,
                        "recovery_key": recovery_key,
                        "new_password": new_password,
                    },
                    headers={"Idempotency-Key": recovery_id},
                )
                self.assertEqual(completed.status_code, 200, completed.text)
                self.assertEqual(completed.json()["status"], "committed")
                self.assertGreaterEqual(completed.json()["revoked_sessions"], 1)
                replay = client.post(
                    "/auth/recovery/complete",
                    json={
                        "recovery_id": recovery_id,
                        "recovery_key": recovery_key,
                        "new_password": new_password,
                    },
                    headers={"Idempotency-Key": recovery_id},
                )
                self.assertEqual(replay.status_code, 200, replay.text)
                self.assertEqual(replay.json()["completed_at"], completed.json()["completed_at"])
                old_session = client.get(
                    "/auth/session",
                    headers={"Authorization": f"Bearer {old_token}"},
                )
                self.assertEqual(old_session.status_code, 401)
                self.assertEqual(client.post("/auth/login", json={"password": password}).status_code, 401)
                new_login = client.post("/auth/login", json={"password": new_password})
                self.assertEqual(new_login.status_code, 200, new_login.text)
                # The recovery key does not expire after a successful recovery.
                next_id = "4" * 32
                next_start = client.post(
                    "/auth/recovery/start",
                    json={"recovery_id": next_id, "recovery_key": recovery_key},
                    headers={"Idempotency-Key": next_id},
                )
                self.assertEqual(next_start.status_code, 202, next_start.text)

    def test_owner_recovery_process_restart_resets_the_full_delay(self) -> None:
        secret = "t" * 48
        password = "a sufficiently long owner password"
        recovery_id = "5" * 32
        now = [500_000_000_000]
        with self.client(secret) as client:
            setup = client.post(
                "/auth/setup",
                json={"password": password},
                headers={"X-GLAFIRA-Setup-Token": secret},
            )
            self.assertEqual(setup.status_code, 201, setup.text)
            recovery_key = setup.json()["recovery_key"]
            with patch.object(identity_module.time, "monotonic_ns", side_effect=lambda: now[0]):
                started = client.post(
                    "/auth/recovery/start",
                    json={"recovery_id": recovery_id, "recovery_key": recovery_key},
                    headers={"Idempotency-Key": recovery_id},
                )
                self.assertEqual(started.status_code, 202, started.text)
                now[0] += 12 * 60 * 60 * 1_000_000_000
                with patch.object(identity_module, "_RECOVERY_CLOCK_EPOCH", "simulated-new-process"):
                    reset = client.post(
                        "/auth/recovery/complete",
                        json={
                            "recovery_id": recovery_id,
                            "recovery_key": recovery_key,
                            "new_password": "a different sufficiently long password",
                        },
                        headers={"Idempotency-Key": recovery_id},
                    )
                    self.assertEqual(reset.status_code, 425, reset.text)
                    self.assertEqual(reset.headers.get("retry-after"), "86400")
                    resumed = client.post(
                        "/auth/recovery/start",
                        json={"recovery_id": recovery_id, "recovery_key": recovery_key},
                        headers={"Idempotency-Key": recovery_id},
                    )
                    self.assertEqual(resumed.status_code, 202, resumed.text)
                    self.assertEqual(resumed.json()["remaining_seconds"], 86400)
                    now[0] += 24 * 60 * 60 * 1_000_000_000
                    completed = client.post(
                        "/auth/recovery/complete",
                        json={
                            "recovery_id": recovery_id,
                            "recovery_key": recovery_key,
                            "new_password": "a different sufficiently long password",
                        },
                        headers={"Idempotency-Key": recovery_id},
                    )
                    self.assertEqual(completed.status_code, 200, completed.text)

    def test_owner_recovery_requires_live_trusted_device_proof_when_device_exists(self) -> None:
        secret = "u" * 48
        password = "a sufficiently long owner password"
        recovery_id = "6" * 32
        device_id = "device_recovery_0001"
        now = [900_000_000_000]
        private_key = Ed25519PrivateKey.generate()
        public_bytes = private_key.public_key().public_bytes(
            serialization.Encoding.Raw,
            serialization.PublicFormat.Raw,
        )
        public_key = base64.b64encode(public_bytes).decode("ascii")
        fingerprint = hashlib.sha256(public_bytes).hexdigest()
        with self.client(secret) as client:
            setup = client.post(
                "/auth/setup",
                json={"password": password},
                headers={"X-GLAFIRA-Setup-Token": secret},
            )
            self.assertEqual(setup.status_code, 201, setup.text)
            recovery_key = setup.json()["recovery_key"]
            with client.app.state.database.connection() as connection:
                occurred_at = identity_module._stamp()
                connection.execute(
                    """INSERT INTO trusted_devices(
                           device_id, device_name, public_key, key_fingerprint, status,
                           created_at, approved_at, revoked_at, last_seen_at
                       ) VALUES (?, ?, ?, ?, 'trusted', ?, ?, NULL, NULL)""",
                    (device_id, "Recovery test device", public_key, fingerprint, occurred_at, occurred_at),
                )
            with patch.object(identity_module.time, "monotonic_ns", side_effect=lambda: now[0]):
                started = client.post(
                    "/auth/recovery/start",
                    json={"recovery_id": recovery_id, "recovery_key": recovery_key},
                    headers={"Idempotency-Key": recovery_id},
                )
                self.assertEqual(started.status_code, 202, started.text)
                self.assertTrue(started.json()["trusted_device_proof_required"])
                too_early = client.post(
                    "/auth/recovery/challenge",
                    json={
                        "recovery_id": recovery_id,
                        "recovery_key": recovery_key,
                        "device_id": device_id,
                    },
                    headers={"Idempotency-Key": recovery_id},
                )
                self.assertEqual(too_early.status_code, 425, too_early.text)
                now[0] += 24 * 60 * 60 * 1_000_000_000
                challenge = client.post(
                    "/auth/recovery/challenge",
                    json={
                        "recovery_id": recovery_id,
                        "recovery_key": recovery_key,
                        "device_id": device_id,
                    },
                    headers={"Idempotency-Key": recovery_id},
                )
                self.assertEqual(challenge.status_code, 201, challenge.text)
                proof = base64.b64encode(
                    private_key.sign(challenge.json()["signing_message"].encode("utf-8"))
                ).decode("ascii")
                wrong_signature = base64.b64encode(
                    Ed25519PrivateKey.generate().sign(
                        challenge.json()["signing_message"].encode("utf-8")
                    )
                ).decode("ascii")
                missing_proof = client.post(
                    "/auth/recovery/complete",
                    json={
                        "recovery_id": recovery_id,
                        "recovery_key": recovery_key,
                        "new_password": "a different sufficiently long password",
                    },
                    headers={"Idempotency-Key": recovery_id},
                )
                self.assertEqual(missing_proof.status_code, 409, missing_proof.text)
                invalid = client.post(
                    "/auth/recovery/complete",
                    json={
                        "recovery_id": recovery_id,
                        "recovery_key": recovery_key,
                        "new_password": "a different sufficiently long password",
                        "device_id": device_id,
                        "challenge_id": challenge.json()["challenge_id"],
                        "signature": wrong_signature,
                    },
                    headers={"Idempotency-Key": recovery_id},
                )
                self.assertEqual(invalid.status_code, 403, invalid.text)
                now[0] += 61 * 1_000_000_000
                expired = client.post(
                    "/auth/recovery/complete",
                    json={
                        "recovery_id": recovery_id,
                        "recovery_key": recovery_key,
                        "new_password": "a different sufficiently long password",
                        "device_id": device_id,
                        "challenge_id": challenge.json()["challenge_id"],
                        "signature": proof,
                    },
                    headers={"Idempotency-Key": recovery_id},
                )
                self.assertEqual(expired.status_code, 403, expired.text)
                renewed_challenge = client.post(
                    "/auth/recovery/challenge",
                    json={
                        "recovery_id": recovery_id,
                        "recovery_key": recovery_key,
                        "device_id": device_id,
                    },
                    headers={"Idempotency-Key": recovery_id},
                )
                self.assertEqual(renewed_challenge.status_code, 201, renewed_challenge.text)
                renewed_proof = base64.b64encode(
                    private_key.sign(renewed_challenge.json()["signing_message"].encode("utf-8"))
                ).decode("ascii")
                completed = client.post(
                    "/auth/recovery/complete",
                    json={
                        "recovery_id": recovery_id,
                        "recovery_key": recovery_key,
                        "new_password": "a different sufficiently long password",
                        "device_id": device_id,
                        "challenge_id": renewed_challenge.json()["challenge_id"],
                        "signature": renewed_proof,
                    },
                    headers={"Idempotency-Key": recovery_id},
                )
                self.assertEqual(completed.status_code, 200, completed.text)

    def test_owner_recovery_rejects_missing_key_and_email_support_assertions(self) -> None:
        secret = "w" * 48
        password = "a sufficiently long owner password"
        with self.client(secret) as client:
            setup = client.post(
                "/auth/setup",
                json={"password": password},
                headers={"X-GLAFIRA-Setup-Token": secret},
            )
            self.assertEqual(setup.status_code, 201, setup.text)
            recovery_key = setup.json()["recovery_key"]
            missing_key = client.post(
                "/auth/recovery/start",
                json={"recovery_id": "7" * 32, "recovery_key": "x" * 43},
                headers={"Idempotency-Key": "7" * 32},
            )
            self.assertEqual(missing_key.status_code, 401)
            unsupported_evidence = client.post(
                "/auth/recovery/start",
                json={
                    "recovery_id": "8" * 32,
                    "recovery_key": recovery_key,
                    "email_verified": True,
                    "support_ticket": "approved",
                },
                headers={"Idempotency-Key": "8" * 32},
            )
            self.assertEqual(unsupported_evidence.status_code, 422)
            with client.app.state.database.connection() as connection:
                connection.execute(
                    "DELETE FROM core_metadata WHERE key='owner_recovery_key_verifier'"
                )
            absent_key = client.post(
                "/auth/recovery/start",
                json={"recovery_id": "9" * 32, "recovery_key": recovery_key},
                headers={"Idempotency-Key": "9" * 32},
            )
            self.assertEqual(absent_key.status_code, 401)


    def test_owner_recovery_distinct_id_conflicts_and_restart_preserves_pending_id(self) -> None:
        secret = "x" * 48
        password = "a sufficiently long owner password"
        first_id = "a" * 32
        second_id = "b" * 32
        now = [1_000_000_000_000]
        with self.client(secret) as client:
            setup = client.post(
                "/auth/setup",
                json={"password": password},
                headers={"X-GLAFIRA-Setup-Token": secret},
            )
            self.assertEqual(setup.status_code, 201, setup.text)
            recovery_key = setup.json()["recovery_key"]
            with patch.object(identity_module.time, "monotonic_ns", side_effect=lambda: now[0]):
                first = client.post(
                    "/auth/recovery/start",
                    json={"recovery_id": first_id, "recovery_key": recovery_key},
                    headers={"Idempotency-Key": first_id},
                )
                self.assertEqual(first.status_code, 202, first.text)
                self.assertEqual(first.json()["remaining_seconds"], 86400)

                same_id_retry = client.post(
                    "/auth/recovery/start",
                    json={"recovery_id": first_id, "recovery_key": recovery_key},
                    headers={"Idempotency-Key": first_id},
                )
                self.assertEqual(same_id_retry.status_code, 202, same_id_retry.text)
                with client.app.state.database.connection() as connection:
                    pending_before_conflict = connection.execute(
                        "SELECT value FROM core_metadata WHERE key='owner_recovery_pending'"
                    ).fetchone()["value"]

                now[0] += 1_000_000_000
                conflict = client.post(
                    "/auth/recovery/start",
                    json={"recovery_id": second_id, "recovery_key": recovery_key},
                    headers={"Idempotency-Key": second_id},
                )
                self.assertEqual(conflict.status_code, 409, conflict.text)
                with client.app.state.database.connection() as connection:
                    pending_after_conflict = connection.execute(
                        "SELECT value FROM core_metadata WHERE key='owner_recovery_pending'"
                    ).fetchone()["value"]
                self.assertEqual(pending_after_conflict, pending_before_conflict)

                # A process epoch change resets elapsed time for the accepted ID,
                # but a competing ID still cannot replace it.
                with patch.object(identity_module, "_RECOVERY_CLOCK_EPOCH", "simulated-new-process"):
                    conflict_after_restart = client.post(
                        "/auth/recovery/start",
                        json={"recovery_id": second_id, "recovery_key": recovery_key},
                        headers={"Idempotency-Key": second_id},
                    )
                    self.assertEqual(conflict_after_restart.status_code, 409, conflict_after_restart.text)
                    resumed = client.post(
                        "/auth/recovery/start",
                        json={"recovery_id": first_id, "recovery_key": recovery_key},
                        headers={"Idempotency-Key": first_id},
                    )
                    self.assertEqual(resumed.status_code, 202, resumed.text)
                    self.assertEqual(resumed.json()["remaining_seconds"], 86400)
                    with client.app.state.database.connection() as connection:
                        pending_after_restart = json.loads(connection.execute(
                            "SELECT value FROM core_metadata WHERE key='owner_recovery_pending'"
                        ).fetchone()["value"])
                    self.assertEqual(
                        pending_after_restart["recovery_id_hash"],
                        hashlib.sha256(first_id.encode("ascii")).hexdigest(),
                    )
                    self.assertEqual(
                        pending_after_restart["clock_epoch"],
                        "simulated-new-process",
                    )

    def test_owner_recovery_competing_starts_accept_only_one_pending_id(self) -> None:
        database = Database(Path(self.directory.name) / "owner-recovery-competing-starts.sqlite3")
        database.initialize()
        store = IdentityStore(database)
        recovery_key = store.setup_owner("a sufficiently long owner password")
        first_id = "c" * 32
        second_id = "d" * 32
        barrier = Barrier(2)
        original_verify = store._verified_owner_recovery_verifier

        def verify_then_wait(candidate_key: str) -> str | None:
            verifier = original_verify(candidate_key)
            barrier.wait(timeout=5)
            return verifier

        with (
            patch.object(store, "_verified_owner_recovery_verifier", side_effect=verify_then_wait),
            patch.object(identity_module.time, "monotonic_ns", return_value=2_000_000_000_000),
            ThreadPoolExecutor(max_workers=2) as executor,
        ):
            futures = {
                first_id: executor.submit(store.start_owner_recovery, recovery_key, first_id),
                second_id: executor.submit(store.start_owner_recovery, recovery_key, second_id),
            }
            outcomes: dict[str, tuple[str, object | None]] = {}
            for recovery_id, future in futures.items():
                try:
                    outcomes[recovery_id] = ("accepted", future.result(timeout=10))
                except identity_module.IdentityOwnerRecoveryConflictError:
                    outcomes[recovery_id] = ("conflict", None)

        self.assertCountEqual(
            [outcome[0] for outcome in outcomes.values()],
            ["accepted", "conflict"],
        )
        winner_id = next(
            recovery_id for recovery_id, outcome in outcomes.items()
            if outcome[0] == "accepted"
        )
        loser_id = second_id if winner_id == first_id else first_id
        with database.connection() as connection:
            pending = json.loads(connection.execute(
                "SELECT value FROM core_metadata WHERE key='owner_recovery_pending'"
            ).fetchone()["value"])
        self.assertEqual(
            pending["recovery_id_hash"],
            hashlib.sha256(winner_id.encode("ascii")).hexdigest(),
        )
        with self.assertRaises(identity_module.IdentityOwnerRecoveryConflictError):
            store.start_owner_recovery(recovery_key, loser_id)
        with patch.object(identity_module.time, "monotonic_ns", return_value=2_000_000_000_000):
            resumed = store.start_owner_recovery(recovery_key, winner_id)
        self.assertIsNotNone(resumed)
        self.assertEqual(resumed["recovery_id"], winner_id)


if __name__ == "__main__":
    unittest.main()
