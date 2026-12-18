from __future__ import annotations

import base64
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from fastapi import HTTPException
from fastapi.testclient import TestClient

from glafira_core.app import create_app
from glafira_core.config import Settings
from glafira_core.identity import IdentityStore
from glafira_core.owner_memory_api import _MemoryRateLimiter


class OwnerMemoryApiTests(unittest.TestCase):
    def setUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory()
        settings = Settings(
            profile="local",
            host="127.0.0.1",
            port=0,
            data_dir=Path(self.directory.name),
            allowed_origins=("http://tauri.localhost",),
        )
        self.app = create_app(settings=settings)
        self.client = TestClient(
            self.app, base_url="http://127.0.0.1", client=("127.0.0.1", 12345)
        )
        self.client.__enter__()
        self.identity = IdentityStore(self.app.state.database)
        self.identity.setup_owner("a sufficiently long owner password")
        self.owner_token = self.identity.authenticate("a sufficiently long owner password")
        private_key = Ed25519PrivateKey.generate()
        public_key = private_key.public_key().public_bytes(
            serialization.Encoding.Raw, serialization.PublicFormat.Raw
        )
        pairing = self.identity.start_pairing(self.owner_token)
        claim = self.identity.claim_pairing(
            pairing_code=pairing["pairing_code"],
            device_name="Memory API test device",
            public_key=base64.b64encode(public_key).decode("ascii"),
            signature=base64.b64encode(
                private_key.sign(pairing["challenge"].encode("utf-8"))
            ).decode("ascii"),
        )
        self.identity.approve_device(claim["device_id"], self.owner_token)
        challenge = self.identity.start_device_session_challenge(claim["device_id"])
        issued = self.identity.issue_device_session(
            challenge["challenge_id"],
            base64.b64encode(
                private_key.sign(challenge["signing_message"].encode("utf-8"))
            ).decode("ascii"),
        )
        self.device_token = issued["access_token"]

    def tearDown(self) -> None:
        self.client.__exit__(None, None, None)
        self.directory.cleanup()

    def headers(self, token: str | None = None) -> dict[str, str]:
        return {} if token is None else {"Authorization": f"Bearer {token}"}

    def create(self, *, token: str | None = None, title: str = "Owner note", content: str = "confirmed content"):
        return self.client.post(
            "/owner/v1/memory",
            headers=self.headers(token),
            json={"title": title, "content": content, "source_label": "owner supplied"},
        )

    def test_local_cors_allows_owner_memory_put_and_delete(self) -> None:
        response = self.client.options(
            "/owner/v1/memory/example",
            headers={
                "Origin": "http://tauri.localhost",
                "Access-Control-Request-Method": "PUT",
                "Access-Control-Request-Headers": "authorization,content-type",
            },
        )
        self.assertEqual(response.status_code, 200, response.text)
        allowed = response.headers.get("access-control-allow-methods", "")
        self.assertIn("PUT", allowed)
        self.assertIn("DELETE", allowed)

    def test_memory_request_rate_limiter_is_bounded_and_recovers_after_window(self) -> None:
        limiter = _MemoryRateLimiter(max_requests=1, window_seconds=60)
        with patch(
            "glafira_core.owner_memory_api.time.monotonic",
            side_effect=[100.0, 100.0, 161.0],
        ):
            limiter.check()
            with self.assertRaises(HTTPException) as raised:
                limiter.check()
            self.assertEqual(raised.exception.status_code, 429)
            self.assertEqual(raised.exception.headers["Retry-After"], "60")
            limiter.check()

    def test_owner_can_create_read_update_and_search_memory(self) -> None:
        created = self.create(token=self.owner_token)
        self.assertEqual(created.status_code, 200, created.text)
        self.assertEqual(created.headers["cache-control"], "no-store")
        item = created.json()
        self.assertEqual(item["version"], 1)
        self.assertEqual(item["source_label"], "owner supplied")
        self.assertNotIn("prompt", created.text)
        memory_id = item["memory_id"]

        updated = self.client.put(
            f"/owner/v1/memory/{memory_id}",
            headers=self.headers(self.owner_token),
            json={
                "expected_version": 1, "title": "Owner note",
                "content": "updated confirmed content",
                "source_label": "owner supplied", "source_reference": None,
            },
        )
        self.assertEqual(updated.status_code, 200, updated.text)
        self.assertEqual(updated.json()["version"], 2)
        detail = self.client.get(
            f"/owner/v1/memory/{memory_id}", headers=self.headers(self.owner_token)
        )
        self.assertEqual(detail.status_code, 200, detail.text)
        self.assertEqual(detail.json()["content"], "updated confirmed content")
        search = self.client.get(
            "/owner/v1/memory?query=confirmed&limit=10",
            headers=self.headers(self.owner_token),
        )
        self.assertEqual(search.status_code, 200, search.text)
        self.assertEqual(search.json()["items"][0]["memory_id"], memory_id)
        self.assertNotIn("content", search.json()["items"][0])

    def test_device_only_and_unauthenticated_sessions_cannot_access_memory(self) -> None:
        created = self.create(token=self.owner_token)
        memory_id = created.json()["memory_id"]
        for token in (None, self.device_token):
            denied_list = self.client.get(
                "/owner/v1/memory", headers=self.headers(token)
            )
            self.assertEqual(denied_list.status_code, 401)
            self.assertEqual(denied_list.headers["cache-control"], "no-store")
            self.assertEqual(
                self.client.get(
                    f"/owner/v1/memory/{memory_id}", headers=self.headers(token)
                ).status_code,
                401,
            )
            self.assertEqual(
                self.client.post(
                    "/owner/v1/memory",
                    headers=self.headers(token),
                    json={"title": "no", "content": "no"},
                ).status_code,
                401,
            )

    def test_revoked_owner_session_cannot_commit_memory_mutation(self) -> None:
        self.identity.revoke_session(self.owner_token)
        response = self.client.post(
            "/owner/v1/memory",
            headers=self.headers(self.owner_token),
            json={"title": "Revoked", "content": "must not persist"},
        )
        self.assertEqual(response.status_code, 401, response.text)
        self.assertEqual(
            self.client.get(
                "/owner/v1/memory", headers=self.headers(self.owner_token)
            ).status_code,
            401,
        )

    def test_versions_rollback_soft_delete_and_explicit_permanent_purge(self) -> None:
        created = self.create(token=self.owner_token)
        memory_id = created.json()["memory_id"]
        updated = self.client.put(
            f"/owner/v1/memory/{memory_id}",
            headers=self.headers(self.owner_token),
            json={"expected_version": 1, "title": "Owner note", "content": "second"},
        )
        self.assertEqual(updated.status_code, 200, updated.text)
        versions = self.client.get(
            f"/owner/v1/memory/{memory_id}/versions",
            headers=self.headers(self.owner_token),
        )
        self.assertEqual([v["version"] for v in versions.json()["items"]], [2, 1])
        restored = self.client.post(
            f"/owner/v1/memory/{memory_id}/rollback",
            headers=self.headers(self.owner_token),
            json={"expected_version": 2, "target_version": 1},
        )
        self.assertEqual(restored.status_code, 200, restored.text)
        self.assertEqual(restored.json()["content"], "confirmed content")
        deleted = self.client.request(
            "DELETE",
            f"/owner/v1/memory/{memory_id}",
            headers=self.headers(self.owner_token),
            json={"expected_version": 3},
        )
        self.assertEqual(deleted.status_code, 200, deleted.text)
        self.assertIsNotNone(deleted.json()["deleted_at"])
        self.assertEqual(
            self.client.get(
                f"/owner/v1/memory/{memory_id}", headers=self.headers(self.owner_token)
            ).status_code,
            404,
        )
        denied = self.client.post(
            f"/owner/v1/memory/{memory_id}/purge",
            headers=self.headers(self.owner_token),
            json={"expected_version": 4, "confirmation": "yes"},
        )
        self.assertEqual(denied.status_code, 422)
        purged = self.client.post(
            f"/owner/v1/memory/{memory_id}/purge",
            headers=self.headers(self.owner_token),
            json={"expected_version": 4, "confirmation": "PERMANENTLY PURGE"},
        )
        self.assertEqual(purged.status_code, 403, purged.text)
        self.assertEqual(
            purged.json()["detail"],
            {"code": "R3_SECOND_FACTOR_UNAVAILABLE"},
        )
        self.assertEqual(purged.headers["cache-control"], "no-store")
        self.assertNotIn("confirmed content", purged.text)
        versions_after_denied_purge = self.client.get(
            f"/owner/v1/memory/{memory_id}/versions",
            headers=self.headers(self.owner_token),
        )
        self.assertEqual(versions_after_denied_purge.status_code, 200)
        self.assertTrue(versions_after_denied_purge.json()["items"])

    def test_unauthenticated_and_device_sessions_cannot_attempt_permanent_purge(self) -> None:
        created = self.create(token=self.owner_token)
        memory_id = created.json()["memory_id"]
        for token in (None, self.device_token):
            denied = self.client.post(
                f"/owner/v1/memory/{memory_id}/purge",
                headers=self.headers(token),
                json={"expected_version": 1, "confirmation": "PERMANENTLY PURGE"},
            )
            self.assertEqual(denied.status_code, 401, denied.text)
            self.assertEqual(denied.headers["cache-control"], "no-store")
        still_present = self.client.get(
            f"/owner/v1/memory/{memory_id}", headers=self.headers(self.owner_token)
        )
        self.assertEqual(still_present.status_code, 200)
        self.assertEqual(still_present.json()["content"], "confirmed content")

    def test_stale_version_unknown_fields_and_bounds_are_rejected(self) -> None:
        created = self.create(token=self.owner_token)
        memory_id = created.json()["memory_id"]
        stale = self.client.put(
            f"/owner/v1/memory/{memory_id}",
            headers=self.headers(self.owner_token),
            json={"expected_version": 0, "title": "x", "content": "y"},
        )
        self.assertEqual(stale.status_code, 422)
        unknown = self.client.post(
            "/owner/v1/memory",
            headers=self.headers(self.owner_token),
            json={"title": "x", "content": "y", "automatic_memory": True},
        )
        self.assertEqual(unknown.status_code, 422)
        oversized = self.client.post(
            "/owner/v1/memory",
            headers=self.headers(self.owner_token),
            json={"title": "x", "content": "z" * 17_000},
        )
        self.assertEqual(oversized.status_code, 422)
        self.assertEqual(
            self.client.get(
                "/owner/v1/memory?limit=101",
                headers=self.headers(self.owner_token),
            ).status_code,
            422,
        )


if __name__ == "__main__":
    unittest.main()
