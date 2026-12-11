from __future__ import annotations

import base64
import json
import tempfile
import unittest
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from fastapi.testclient import TestClient

from glafira_core.app import create_app
from glafira_core.config import Settings
from glafira_core.identity import IdentityStore


class SharedReadApiTests(unittest.TestCase):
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
        self.store = IdentityStore(self.app.state.database)
        self.store.setup_owner("a sufficiently long owner password")
        self.owner_token = self.store.authenticate("a sufficiently long owner password")
        self.private_key = Ed25519PrivateKey.generate()
        public_key = self.private_key.public_key().public_bytes(
            serialization.Encoding.Raw, serialization.PublicFormat.Raw
        )
        pairing = self.store.start_pairing(self.owner_token)
        claim = self.store.claim_pairing(
            pairing_code=pairing["pairing_code"],
            device_name="Read API test device",
            public_key=base64.b64encode(public_key).decode("ascii"),
            signature=base64.b64encode(
                self.private_key.sign(pairing["challenge"].encode("utf-8"))
            ).decode("ascii"),
        )
        self.device_id = claim["device_id"]
        self.store.approve_device(self.device_id, self.owner_token)

    def tearDown(self) -> None:
        self.client.__exit__(None, None, None)
        self.directory.cleanup()

    def issue_session(self) -> str:
        challenge = self.store.start_device_session_challenge(self.device_id)
        signature = base64.b64encode(
            self.private_key.sign(challenge["signing_message"].encode("utf-8"))
        ).decode("ascii")
        return str(self.store.issue_device_session(
            challenge["challenge_id"], signature
        )["access_token"])

    def grant_read(self, enabled: bool) -> dict:
        response = self.client.post(
            f"/devices/{self.device_id}/projects-read",
            json={"enabled": enabled},
            headers={"Authorization": f"Bearer {self.owner_token}"},
        )
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def seed(self) -> None:
        with self.app.state.database.connection() as connection:
            connection.execute(
                """INSERT INTO shared_entities(
                       domain, aggregate_id, version, payload_json, created_at, updated_at
                   ) VALUES (?, ?, ?, ?, ?, ?)""",
                ("projects", "project-a", 1,
                 json.dumps({"name": "Alpha", "description": "First", "private_note": "hidden",
                             "password": "must-not-leak"}),
                 "2026-01-01T00:00:00Z", "2026-01-01T00:00:00Z"),
            )
            connection.execute(
                """INSERT INTO shared_entities(
                       domain, aggregate_id, version, payload_json, created_at, updated_at
                   ) VALUES (?, ?, ?, ?, ?, ?)""",
                ("projects", "project-b", 1, json.dumps({"name": "Beta"}),
                 "2026-01-02T00:00:00Z", "2026-01-02T00:00:00Z"),
            )
            connection.execute(
                """INSERT INTO shared_entities(
                       domain, aggregate_id, version, payload_json, created_at, updated_at
                   ) VALUES (?, ?, ?, ?, ?, ?)""",
                ("tasks", "task-a", 1,
                 json.dumps({"title": "Ship", "status": "todo", "private_note": "hidden"}),
                 "2026-01-03T00:00:00Z", "2026-01-03T00:00:00Z"),
            )

    def test_read_requires_owner_grant_and_grant_invalidates_existing_session(self) -> None:
        token = self.issue_session()
        denied = self.client.get(
            "/bridge/v1/projects", headers={"Authorization": f"Bearer {token}"}
        )
        self.assertEqual(denied.status_code, 403)

        grant = self.grant_read(True)
        self.assertEqual(grant["scope"], "device:projects:read")
        self.assertTrue(grant["enabled"])
        self.assertTrue(grant["sessions_invalidated"])
        self.assertIsNone(self.store.get_device_session(token))

        new_token = self.issue_session()
        session = self.store.get_device_session(new_token)
        self.assertIn("device:projects:read", session["scopes"])
        self.assertTrue(self.store.device_session_has_scope(new_token, "device:projects:read"))

    def test_project_and_task_lists_are_bounded_paginated_and_allowlisted(self) -> None:
        self.grant_read(True)
        token = self.issue_session()
        headers = {"Authorization": f"Bearer {token}"}
        self.seed()

        first = self.client.get("/bridge/v1/projects?limit=1", headers=headers)
        self.assertEqual(first.status_code, 200, first.text)
        self.assertEqual(first.headers["cache-control"], "no-store")
        self.assertEqual(first.json()["items"][0]["id"], "project-a")
        self.assertNotIn("private_note", first.text)
        self.assertNotIn("password", first.text)
        cursor = first.json()["next_cursor"]
        self.assertTrue(cursor)

        second = self.client.get(
            f"/bridge/v1/projects?limit=1&cursor={cursor}", headers=headers
        )
        self.assertEqual(second.status_code, 200, second.text)
        self.assertEqual(second.json()["items"][0]["id"], "project-b")
        self.assertIsNone(second.json()["next_cursor"])

        tasks = self.client.get("/bridge/v1/tasks", headers=headers)
        self.assertEqual(tasks.status_code, 200, tasks.text)
        self.assertEqual(tasks.json()["items"][0]["title"], "Ship")
        self.assertNotIn("private_note", tasks.text)

    def test_detail_and_invalid_cursor_fail_closed(self) -> None:
        self.grant_read(True)
        token = self.issue_session()
        self.seed()
        headers = {"Authorization": f"Bearer {token}"}
        detail = self.client.get("/bridge/v1/projects/project-a", headers=headers)
        self.assertEqual(detail.status_code, 200, detail.text)
        self.assertEqual(detail.json()["name"], "Alpha")
        self.assertNotIn("password", detail.text)
        missing = self.client.get("/bridge/v1/projects/not-present", headers=headers)
        self.assertEqual(missing.status_code, 404)
        invalid = self.client.get("/bridge/v1/projects?cursor=not-a-valid-cursor", headers=headers)
        self.assertEqual(invalid.status_code, 400)

    def test_read_revocation_invalidates_active_sessions_immediately(self) -> None:
        self.grant_read(True)
        token = self.issue_session()
        self.assertTrue(self.store.device_session_has_scope(token, "device:projects:read"))
        revoked = self.grant_read(False)
        self.assertFalse(revoked["enabled"])
        self.assertTrue(revoked["sessions_invalidated"])
        response = self.client.get(
            "/bridge/v1/projects", headers={"Authorization": f"Bearer {token}"}
        )
        self.assertEqual(response.status_code, 401)
        self.assertFalse(self.store.device_session_has_scope(token, "device:projects:read"))

    def test_unauthenticated_and_wrong_scope_requests_are_rejected(self) -> None:
        unauthenticated = self.client.get("/bridge/v1/projects")
        self.assertEqual(unauthenticated.status_code, 401)
        token = self.issue_session()
        denied = self.client.get(
            "/bridge/v1/tasks/task-a", headers={"Authorization": f"Bearer {token}"}
        )
        self.assertEqual(denied.status_code, 403)


if __name__ == "__main__":
    unittest.main()
