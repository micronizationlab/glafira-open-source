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
        password = "a sufficiently long owner password"
        self.store.setup_owner(password)
        self.owner_token = self.store.authenticate(password)
        self.private_key = Ed25519PrivateKey.generate()
        public_key = self.private_key.public_key().public_bytes(
            serialization.Encoding.Raw, serialization.PublicFormat.Raw
        )
        pairing = self.store.start_pairing(self.owner_token)
        claim = self.store.claim_pairing(
            pairing_code=pairing["pairing_code"],
            device_name="Shared read test",
            public_key=base64.b64encode(public_key).decode("ascii"),
            signature=base64.b64encode(
                self.private_key.sign(pairing["challenge"].encode("utf-8"))
            ).decode("ascii"),
        )
        self.device_id = claim["device_id"]
        self.store.approve_device(self.device_id, self.owner_token)
        with self.app.state.database.connection() as connection:
            connection.execute(
                """INSERT INTO shared_entities(
                       domain, aggregate_id, version, payload_json, created_at, updated_at
                   ) VALUES ('projects', 'project-read-1', 3, ?, '2026-12-11T00:00:00Z',
                             '2026-12-11T00:00:00Z')""",
                (json.dumps({
                    "name": "Stage 1",
                    "description": "Authoritative Core data",
                    "private_notes": "must not be returned",
                    "credential": "must not be returned",
                    "unrecognized_field": "must not be returned",
                }),),
            )
            connection.execute(
                """INSERT INTO shared_entities(
                       domain, aggregate_id, version, payload_json, created_at, updated_at
                   ) VALUES ('tasks', 'task-read-1', 1, ?, '2026-12-11T00:00:00Z',
                             '2026-12-11T00:00:00Z')""",
                (json.dumps({
                    "title": "Verify read boundary",
                    "description": "Task description",
                    "status": "todo",
                    "labels": ["stage-1"],
                    "project_id": "project-read-1",
                    "private_notes": "must not be returned",
                }),),
            )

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

    def grant_read(self, domain: str, enabled: bool = True):
        return self.client.post(
            f"/devices/{self.device_id}/data-read",
            json={"domain": domain, "enabled": enabled},
            headers={"Authorization": f"Bearer {self.owner_token}"},
        )

    def test_reads_require_authentication_and_explicit_per_device_domain_grant(self) -> None:
        self.assertEqual(self.client.get("/bridge/v1/projects").status_code, 401)
        token = self.issue_session()
        headers = {"Authorization": f"Bearer {token}"}
        self.assertEqual(
            self.client.get("/bridge/v1/projects", headers=headers).status_code, 403
        )
        self.assertEqual(
            self.client.get("/bridge/v1/tasks", headers=headers).status_code, 403
        )

        granted = self.grant_read("projects")
        self.assertEqual(granted.status_code, 200, granted.text)
        self.assertEqual(granted.json()["scope"], "device:projects:read")
        self.assertTrue(granted.json()["sessions_invalidated"])
        self.assertIsNone(self.store.get_device_session(token))

        fresh_token = self.issue_session()
        fresh_headers = {"Authorization": f"Bearer {fresh_token}"}
        projects = self.client.get("/bridge/v1/projects", headers=fresh_headers)
        self.assertEqual(projects.status_code, 200, projects.text)
        body = projects.json()
        self.assertEqual(body["freshness"], "current")
        self.assertEqual(body["items"][0]["id"], "project-read-1")
        self.assertEqual(body["items"][0]["version"], 3)
        self.assertEqual(body["items"][0]["name"], "Stage 1")
        self.assertNotIn("private_notes", body["items"][0])
        self.assertNotIn("credential", body["items"][0])
        self.assertNotIn("unrecognized_field", body["items"][0])
        self.assertEqual(
            self.client.get(
                "/bridge/v1/projects/project-read-1", headers=fresh_headers
            ).json()["item"]["description"],
            "Authoritative Core data",
        )
        self.assertEqual(
            self.client.get("/bridge/v1/tasks", headers=fresh_headers).status_code, 403
        )

    def test_task_read_scope_is_independent_and_field_filtered(self) -> None:
        self.assertEqual(self.grant_read("tasks").status_code, 200)
        token = self.issue_session()
        response = self.client.get(
            "/bridge/v1/tasks?limit=1&offset=0",
            headers={"Authorization": f"Bearer {token}"},
        )
        self.assertEqual(response.status_code, 200, response.text)
        item = response.json()["items"][0]
        self.assertEqual(item["title"], "Verify read boundary")
        self.assertEqual(item["status"], "todo")
        self.assertNotIn("private_notes", item)

    def test_revoking_read_grant_invalidates_session_and_denies_future_access(self) -> None:
        self.assertEqual(self.grant_read("projects").status_code, 200)
        token = self.issue_session()
        revoked = self.grant_read("projects", enabled=False)
        self.assertEqual(revoked.status_code, 200, revoked.text)
        self.assertTrue(revoked.json()["sessions_invalidated"])
        self.assertIsNone(self.store.get_device_session(token))
        new_token = self.issue_session()
        denied = self.client.get(
            "/bridge/v1/projects",
            headers={"Authorization": f"Bearer {new_token}"},
        )
        self.assertEqual(denied.status_code, 403)

    def test_owner_read_grant_endpoint_rejects_missing_owner_session_and_invalid_domain(self) -> None:
        unauthenticated = self.client.post(
            f"/devices/{self.device_id}/data-read",
            json={"domain": "projects", "enabled": True},
        )
        self.assertEqual(unauthenticated.status_code, 401)
        invalid = self.client.post(
            f"/devices/{self.device_id}/data-read",
            json={"domain": "private_notes", "enabled": True},
            headers={"Authorization": f"Bearer {self.owner_token}"},
        )
        self.assertEqual(invalid.status_code, 422)

    def test_invalid_or_missing_record_does_not_leak_data(self) -> None:
        self.assertEqual(self.grant_read("projects").status_code, 200)
        token = self.issue_session()
        headers = {"Authorization": f"Bearer {token}"}
        self.assertEqual(
            self.client.get("/bridge/v1/projects/not-found", headers=headers).status_code,
            404,
        )
        self.assertEqual(
            self.client.get("/bridge/v1/projects/../devices", headers=headers).status_code,
            404,
        )


if __name__ == "__main__":
    unittest.main()
