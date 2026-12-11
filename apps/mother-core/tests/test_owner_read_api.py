from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from glafira_core.app import create_app
from glafira_core.config import Settings
from glafira_core.identity import IdentityStore


class OwnerSharedReadApiTests(unittest.TestCase):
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

    def tearDown(self) -> None:
        self.client.__exit__(None, None, None)
        self.directory.cleanup()

    def seed(self) -> None:
        with self.app.state.database.connection() as connection:
            connection.execute(
                """INSERT INTO shared_entities(
                       domain, aggregate_id, version, payload_json, created_at, updated_at
                   ) VALUES (?, ?, ?, ?, ?, ?)""",
                ("projects", "desktop-project", 1,
                 json.dumps({"name": "Desktop project", "description": "Owner view",
                             "private_note": "must not leak", "password": "secret"}),
                 "2026-02-01T00:00:00Z", "2026-02-01T00:00:00Z"),
            )
            connection.execute(
                """INSERT INTO shared_entities(
                       domain, aggregate_id, version, payload_json, created_at, updated_at
                   ) VALUES (?, ?, ?, ?, ?, ?)""",
                ("tasks", "desktop-task", 1,
                 json.dumps({"title": "Desktop task", "status": "todo",
                             "private_note": "must not leak"}),
                 "2026-02-02T00:00:00Z", "2026-02-02T00:00:00Z"),
            )

    def test_owner_session_reads_allowlisted_projects_and_tasks(self) -> None:
        self.seed()
        headers = {"Authorization": f"Bearer {self.owner_token}"}
        projects = self.client.get("/owner/v1/projects", headers=headers)
        self.assertEqual(projects.status_code, 200, projects.text)
        self.assertEqual(projects.headers["cache-control"], "no-store")
        self.assertEqual(projects.json()["items"][0]["name"], "Desktop project")
        self.assertNotIn("private_note", projects.text)
        self.assertNotIn("password", projects.text)

        project = self.client.get(
            "/owner/v1/projects/desktop-project", headers=headers
        )
        self.assertEqual(project.status_code, 200, project.text)
        self.assertEqual(project.json()["id"], "desktop-project")
        self.assertNotIn("password", project.text)

        tasks = self.client.get("/owner/v1/tasks", headers=headers)
        self.assertEqual(tasks.status_code, 200, tasks.text)
        self.assertEqual(tasks.json()["items"][0]["title"], "Desktop task")
        self.assertNotIn("private_note", tasks.text)

        task = self.client.get("/owner/v1/tasks/desktop-task", headers=headers)
        self.assertEqual(task.status_code, 200, task.text)
        self.assertEqual(task.json()["id"], "desktop-task")

    def test_owner_routes_reject_missing_or_invalid_owner_session(self) -> None:
        missing = self.client.get("/owner/v1/projects")
        self.assertEqual(missing.status_code, 401)
        invalid = self.client.get(
            "/owner/v1/projects",
            headers={"Authorization": "Bearer invalid-owner-session-token"},
        )
        self.assertEqual(invalid.status_code, 401)

    def test_owner_routes_are_loopback_only(self) -> None:
        remote = TestClient(
            self.app, base_url="http://127.0.0.1", client=("192.0.2.44", 23456)
        )
        response = remote.get(
            "/owner/v1/projects",
            headers={"Authorization": f"Bearer {self.owner_token}"},
        )
        self.assertEqual(response.status_code, 403)

    def test_owner_token_is_not_accepted_as_a_device_bridge_session(self) -> None:
        response = self.client.get(
            "/bridge/v1/projects",
            headers={"Authorization": f"Bearer {self.owner_token}"},
        )
        self.assertEqual(response.status_code, 401)


if __name__ == "__main__":
    unittest.main()
