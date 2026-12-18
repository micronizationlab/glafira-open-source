from __future__ import annotations

import base64
import json
import sqlite3
from contextlib import closing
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
        proof_response = self.client.post(
            f"/devices/{self.device_id}/grant-step-up",
            json={"action": "device.shared_read", "password": "a sufficiently long owner password"},
            headers={"Authorization": f"Bearer {self.owner_token}"},
        )
        self.assertEqual(proof_response.status_code, 200, proof_response.text)
        response = self.client.post(
            f"/devices/{self.device_id}/projects-read",
            json={"enabled": enabled, "proof": proof_response.json()["proof"]},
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

    def test_shared_read_rejects_oversized_public_text_fields(self) -> None:
        self.grant_read(True)
        token = self.issue_session()
        self.seed()
        with self.app.state.database.connection() as connection:
            connection.execute(
                "UPDATE shared_entities SET payload_json=? WHERE domain='tasks' AND aggregate_id='task-a'",
                (json.dumps({"title": "Ship", "description": "x" * 8193}),),
            )
        response = self.client.get(
            "/bridge/v1/tasks",
            headers={"Authorization": f"Bearer {token}"},
        )
        self.assertEqual(response.status_code, 503)
        self.assertNotIn("x" * 128, response.text)


    def test_shared_read_allows_documented_whitespace_control_characters(self) -> None:
        self.grant_read(True)
        token = self.issue_session()
        self.seed()
        with self.app.state.database.connection() as connection:
            connection.execute(
                "UPDATE shared_entities SET payload_json=? WHERE domain='tasks' AND aggregate_id='task-a'",
                (json.dumps({
                    "title": "Ship",
                    "description": "line one\nline two\tcolumn\rreturn",
                    "labels": ["first\nsecond", "tab\tlabel"],
                }),),
            )
        response = self.client.get(
            "/bridge/v1/tasks",
            headers={"Authorization": f"Bearer {token}"},
        )
        self.assertEqual(response.status_code, 200, response.text)
        item = response.json()["items"][0]
        self.assertEqual(item["description"], "line one\nline two\tcolumn\rreturn")
        self.assertEqual(item["labels"], ["first\nsecond", "tab\tlabel"])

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

    def insert_change(
        self, *, domain: str, aggregate_id: str, change_type: str = "upsert",
        version: int = 1, payload: dict | None = None, occurred_at: str = "2026-01-01T00:00:00Z",
    ) -> int:
        with self.app.state.database.connection() as connection:
            cursor = connection.execute(
                """INSERT INTO shared_change_log(
                       domain, aggregate_id, change_type, version, payload_json,
                       created_at, updated_at, occurred_at
                   ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    domain, aggregate_id, change_type, version,
                    json.dumps(payload or {}), occurred_at, occurred_at, occurred_at,
                ),
            )
            return int(cursor.lastrowid)

    def feed_generation(self) -> str:
        with self.app.state.database.connection() as connection:
            row = connection.execute(
                "SELECT feed_generation FROM shared_change_feed_metadata WHERE singleton_id=1"
            ).fetchone()
        return str(row["feed_generation"])

    def test_change_feed_keeps_a_stable_watermark_across_pages_and_new_writes(self) -> None:
        self.grant_read(True)
        headers = {"Authorization": f"Bearer {self.issue_session()}"}
        baseline = self.client.get("/bridge/v1/snapshot", headers=headers)
        self.assertEqual(baseline.status_code, 200, baseline.text)
        baseline_cursor = baseline.json()["cursors"]["projects"]
        self.insert_change(domain="projects", aggregate_id="project-a", payload={"name": "A"})
        self.insert_change(domain="tasks", aggregate_id="task-interleaved", payload={"title": "Other domain"})
        self.insert_change(domain="projects", aggregate_id="project-b", payload={"name": "B"})
        first = self.client.get(
            f"/bridge/v1/changes/projects?limit=1&cursor={baseline_cursor}", headers=headers
        )
        self.assertEqual(first.status_code, 200, first.text)
        self.assertEqual(first.json()["items"][0]["id"], "project-a")
        self.assertFalse(first.json()["complete"])
        first_cursor = first.json()["next_cursor"]
        self.assertEqual(first.json()["window_watermark"], 3)

        self.insert_change(domain="projects", aggregate_id="project-c", payload={"name": "C"})
        second = self.client.get(
            f"/bridge/v1/changes/projects?limit=1&cursor={first_cursor}", headers=headers
        )
        self.assertEqual(second.status_code, 200, second.text)
        self.assertEqual(second.json()["items"][0]["id"], "project-b")
        self.assertTrue(second.json()["complete"])
        self.assertEqual(second.json()["window_watermark"], 3)
        self.assertEqual(
            self.client.get(
                f"/bridge/v1/changes/projects?limit=1&cursor={first_cursor}", headers=headers
            ).json()["items"],
            second.json()["items"],
        )

        next_window = self.client.get(
            "/bridge/v1/changes/projects?limit=1&cursor=" + second.json()["next_cursor"],
            headers=headers,
        )
        self.assertEqual(next_window.status_code, 200, next_window.text)
        self.assertEqual(next_window.json()["items"][0]["id"], "project-c")
        self.assertEqual(next_window.json()["window_watermark"], 4)

    def test_change_feed_advances_cursor_across_windows_without_domain_events(self) -> None:
        self.grant_read(True)
        headers = {"Authorization": f"Bearer {self.issue_session()}"}
        self.insert_change(domain="tasks", aggregate_id="task-only", payload={"title": "Task"})
        baseline = self.client.get("/bridge/v1/snapshot", headers=headers)
        self.assertEqual(baseline.status_code, 200, baseline.text)
        empty = self.client.get(
            "/bridge/v1/changes/projects?cursor=" + baseline.json()["cursors"]["projects"],
            headers=headers,
        )
        self.assertEqual(empty.status_code, 200, empty.text)
        self.assertEqual(empty.json()["items"], [])
        self.assertTrue(empty.json()["complete"])
        self.assertEqual(empty.json()["window_watermark"], 1)

        self.insert_change(domain="projects", aggregate_id="project-after-gap", payload={"name": "After"})
        next_page = self.client.get(
            "/bridge/v1/changes/projects?cursor=" + empty.json()["next_cursor"],
            headers=headers,
        )
        self.assertEqual(next_page.status_code, 200, next_page.text)
        self.assertEqual(next_page.json()["items"][0]["id"], "project-after-gap")
        self.assertEqual(next_page.json()["items"][0]["domain"], "projects")

    def test_change_feed_rejects_cursor_from_previous_restore_generation(self) -> None:
        from glafira_core import read_api

        self.grant_read(True)
        headers = {"Authorization": f"Bearer {self.issue_session()}"}
        self.insert_change(domain="projects", aggregate_id="project-a", payload={"name": "A"})
        old_generation = "a" * 32
        new_generation = "b" * 32
        with self.app.state.database.connection() as connection:
            connection.execute(
                """UPDATE shared_change_feed_metadata
                   SET feed_generation=?, baseline_required=0 WHERE singleton_id=1""",
                (new_generation,),
            )
        old_cursor = read_api._encode_change_cursor("projects", old_generation, 0, 1)
        response = self.client.get(
            f"/bridge/v1/changes/projects?cursor={old_cursor}", headers=headers
        )
        self.assertEqual(response.status_code, 410, response.text)
        self.assertEqual(response.headers.get("x-glafira-resync"), "required")

    def test_legacy_version_one_cursor_requires_full_snapshot(self) -> None:
        self.grant_read(True)
        headers = {"Authorization": f"Bearer {self.issue_session()}"}
        self.insert_change(domain="projects", aggregate_id="project-a", payload={"name": "A"})
        payload = json.dumps([1, "projects", 0, 1], separators=(",", ":")).encode("utf-8")
        legacy_cursor = base64.urlsafe_b64encode(payload).decode("ascii").rstrip("=")
        response = self.client.get(
            f"/bridge/v1/changes/projects?cursor={legacy_cursor}", headers=headers
        )
        self.assertEqual(response.status_code, 410, response.text)
        self.assertEqual(response.headers.get("x-glafira-resync"), "required")

    def test_cursorless_change_feed_requires_initial_snapshot(self) -> None:
        self.grant_read(True)
        headers = {"Authorization": f"Bearer {self.issue_session()}"}
        response = self.client.get("/bridge/v1/changes/projects", headers=headers)
        self.assertEqual(response.status_code, 410)
        self.assertEqual(response.headers.get("x-glafira-resync"), "required")
        snapshot = self.client.get("/bridge/v1/snapshot", headers=headers)
        self.assertEqual(snapshot.status_code, 200, snapshot.text)
        incremental = self.client.get(
            "/bridge/v1/changes/projects?cursor=" + snapshot.json()["cursors"]["projects"],
            headers=headers,
        )
        self.assertEqual(incremental.status_code, 200, incremental.text)

    def test_change_feed_rejects_expired_and_domain_mismatched_cursors(self) -> None:
        from glafira_core import read_api

        self.grant_read(True)
        headers = {"Authorization": f"Bearer {self.issue_session()}"}
        for index in range(5):
            self.insert_change(domain="projects", aggregate_id=f"project-{index}")
        with self.app.state.database.connection() as connection:
            connection.execute(
                """UPDATE shared_change_feed_metadata SET retained_floor_sequence=5
                   WHERE singleton_id=1"""
            )
        expired_cursor = read_api._encode_change_cursor("projects", self.feed_generation(), 3, 4)
        expired = self.client.get(
            f"/bridge/v1/changes/projects?cursor={expired_cursor}", headers=headers
        )
        self.assertEqual(expired.status_code, 410)
        self.assertEqual(expired.headers.get("x-glafira-resync"), "required")
        no_cursor = self.client.get("/bridge/v1/changes/projects", headers=headers)
        self.assertEqual(no_cursor.status_code, 410)
        future_cursor = read_api._encode_change_cursor("projects", self.feed_generation(), 5, 6)
        future = self.client.get(
            f"/bridge/v1/changes/projects?cursor={future_cursor}", headers=headers
        )
        self.assertEqual(future.status_code, 410)
        self.assertEqual(future.headers.get("x-glafira-resync"), "required")
        wrong_domain = read_api._encode_change_cursor("tasks", self.feed_generation(), 4, 5)
        invalid = self.client.get(
            f"/bridge/v1/changes/projects?cursor={wrong_domain}", headers=headers
        )
        self.assertEqual(invalid.status_code, 400)

    def test_change_feed_delivers_delete_event_from_immediately_prior_cursor(self) -> None:
        from glafira_core import read_api

        self.grant_read(True)
        headers = {"Authorization": f"Bearer {self.issue_session()}"}
        self.insert_change(
            domain="projects", aggregate_id="project-history",
            payload={"name": "Before"}, occurred_at="2026-01-01T00:00:00Z",
        )
        self.insert_change(
            domain="projects", aggregate_id="project-history",
            payload={"name": "Updated"}, version=2, occurred_at="2026-01-02T00:00:00Z",
        )
        self.insert_change(
            domain="tasks", aggregate_id="unrelated-task",
            payload={"title": "Interleaved"}, occurred_at="2026-01-03T00:00:00Z",
        )
        delete_sequence = self.insert_change(
            domain="projects", aggregate_id="project-history",
            change_type="delete", version=3, occurred_at="2026-01-04T00:00:00Z",
        )
        with self.app.state.database.connection() as connection:
            connection.execute(
                """UPDATE shared_change_log SET payload_json='{}'
                   WHERE domain='projects' AND aggregate_id='project-history'
                     AND change_type='upsert'"""
            )
            connection.execute(
                """UPDATE shared_change_feed_metadata SET retained_floor_sequence=3
                   WHERE singleton_id=1"""
            )

        caught_up_cursor = read_api._encode_change_cursor("projects", self.feed_generation(), 2, delete_sequence)
        delivered = self.client.get(
            f"/bridge/v1/changes/projects?cursor={caught_up_cursor}", headers=headers
        )
        self.assertEqual(delivered.status_code, 200, delivered.text)
        self.assertEqual(delivered.json()["items"], [{
            "sequence": delete_sequence,
            "domain": "projects",
            "id": "project-history",
            "version": 3,
            "type": "delete",
            "deleted_at": "2026-01-04T00:00:00Z",
        }])

        stale_cursor = read_api._encode_change_cursor("projects", self.feed_generation(), 1, delete_sequence)
        stale = self.client.get(
            f"/bridge/v1/changes/projects?cursor={stale_cursor}", headers=headers
        )
        self.assertEqual(stale.status_code, 410)
        self.assertEqual(stale.headers.get("x-glafira-resync"), "required")

    def test_full_snapshot_includes_live_rows_tombstones_and_matching_cursors(self) -> None:
        from glafira_core import read_api

        self.grant_read(True)
        headers = {"Authorization": f"Bearer {self.issue_session()}"}
        self.seed()
        with self.app.state.database.connection() as connection:
            connection.execute(
                """INSERT INTO operation_tombstones(
                       domain, aggregate_id, operation_id, base_version, device_sequence, created_at
                   ) VALUES ('tasks', 'task-deleted', 'operation-delete', 4, 8, '2026-01-04T00:00:00Z')"""
            )
        self.insert_change(domain="projects", aggregate_id="project-a", payload={"name": "Alpha"})
        snapshot = self.client.get("/bridge/v1/snapshot", headers=headers)
        self.assertEqual(snapshot.status_code, 200, snapshot.text)
        body = snapshot.json()
        self.assertEqual([item["id"] for item in body["projects"]], ["project-a", "project-b"])
        self.assertEqual([item["id"] for item in body["tasks"]], ["task-a"])
        self.assertEqual(body["tombstones"], [{
            "domain": "tasks", "id": "task-deleted", "version": 5,
            "deleted_at": "2026-01-04T00:00:00Z",
        }])
        self.assertEqual(body["watermark_sequence"], 1)
        for domain in ("projects", "tasks"):
            self.assertEqual(
                read_api._decode_change_cursor(body["cursors"][domain], domain),
                (self.feed_generation(), 1, 1),
            )
        self.insert_change(domain="projects", aggregate_id="project-after-snapshot", payload={"name": "Later"})
        incremental = self.client.get(
            "/bridge/v1/changes/projects?cursor=" + body["cursors"]["projects"],
            headers=headers,
        )
        self.assertEqual(incremental.status_code, 200, incremental.text)
        self.assertEqual(incremental.json()["items"][0]["id"], "project-after-snapshot")
        self.assertEqual(incremental.json()["window_watermark"], 2)

    def test_full_snapshot_can_resync_more_than_five_thousand_tombstones(self) -> None:
        self.grant_read(True)
        headers = {"Authorization": f"Bearer {self.issue_session()}"}
        with self.app.state.database.connection() as connection:
            connection.executemany(
                """INSERT INTO operation_tombstones(
                       domain, aggregate_id, operation_id, base_version, device_sequence, created_at
                   ) VALUES ('tasks', ?, ?, 1, 1, '2026-01-01T00:00:00Z')""",
                [(f"deleted-{index}", f"delete-operation-{index}") for index in range(5001)],
            )
        response = self.client.get("/bridge/v1/snapshot", headers=headers)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(len(response.json()["tombstones"]), 5001)


    def test_paged_snapshot_resyncs_more_than_32768_tombstones_with_bounded_pages(self) -> None:
        self.grant_read(True)
        headers = {"Authorization": f"Bearer {self.issue_session()}"}
        tombstone_count = 32769
        with self.app.state.database.connection() as connection:
            connection.executemany(
                """INSERT INTO operation_tombstones(
                       domain, aggregate_id, operation_id, base_version, device_sequence, created_at
                   ) VALUES ('tasks', ?, ?, 1, 1, '2026-01-01T00:00:00Z')""",
                [
                    (f"deleted-{index:05d}", f"delete-operation-{index:05d}")
                    for index in range(tombstone_count)
                ],
            )

        first = self.client.post(
            "/bridge/v1/snapshots?limit=500", headers=headers
        )
        self.assertEqual(first.status_code, 200, first.text)
        self.assertEqual(first.headers.get("cache-control"), "no-store")
        snapshot_id = first.json()["snapshot_id"]
        self.assertFalse(first.json()["complete"])
        self.assertLessEqual(len(first.content), 4 * 1024 * 1024)

        received = [
            item for item in first.json()["items"] if item["kind"] == "tombstone"
        ]
        cursor = first.json()["next_cursor"]
        page_count = 1
        while cursor is not None:
            page = self.client.get(
                f"/bridge/v1/snapshots/{snapshot_id}?limit=500&cursor={cursor}",
                headers=headers,
            )
            self.assertEqual(page.status_code, 200, page.text)
            self.assertLessEqual(len(page.content), 4 * 1024 * 1024)
            self.assertLessEqual(len(page.json()["items"]), 500)
            received.extend(
                item for item in page.json()["items"] if item["kind"] == "tombstone"
            )
            cursor = page.json()["next_cursor"]
            page_count += 1
            self.assertLess(page_count, 100)

        self.assertTrue(page.json()["complete"])
        self.assertGreater(page_count, 1)
        self.assertEqual(len(received), tombstone_count)
        self.assertEqual(
            len({item["data"]["id"] for item in received}), tombstone_count
        )
        with self.app.state.database.connection() as connection:
            retained = connection.execute(
                "SELECT COUNT(*) FROM operation_tombstones"
            ).fetchone()[0]
        self.assertEqual(retained, tombstone_count)

    def test_paged_snapshot_is_immutable_retryable_and_uses_one_watermark(self) -> None:
        self.grant_read(True)
        headers = {"Authorization": f"Bearer {self.issue_session()}"}
        self.seed()
        with self.app.state.database.connection() as connection:
            connection.execute(
                """INSERT INTO operation_tombstones(
                       domain, aggregate_id, operation_id, base_version, device_sequence, created_at
                   ) VALUES ('tasks', 'task-deleted', 'operation-delete', 4, 8, '2026-01-04T00:00:00Z')"""
            )
        self.insert_change(domain="projects", aggregate_id="project-before", payload={"name": "Before"})
        first = self.client.post("/bridge/v1/snapshots?limit=1", headers=headers)
        self.assertEqual(first.status_code, 200, first.text)
        first_body = first.json()
        self.assertEqual(first_body["watermark_sequence"], 1)
        from glafira_core import read_api
        for domain in ("projects", "tasks"):
            self.assertEqual(
                read_api._decode_change_cursor(first_body["cursors"][domain], domain),
                (first_body["feed_generation"], 1, 1),
            )
        self.assertFalse(first_body["complete"])
        cursor = first_body["next_cursor"]

        retry = self.client.get(
            f"/bridge/v1/snapshots/{first_body['snapshot_id']}?limit=1&cursor={cursor}",
            headers=headers,
        )
        self.assertEqual(retry.status_code, 200, retry.text)
        self.assertEqual(retry.json()["items"], self.client.get(
            f"/bridge/v1/snapshots/{first_body['snapshot_id']}?limit=1&cursor={cursor}",
            headers=headers,
        ).json()["items"])

        with self.app.state.database.connection() as connection:
            connection.execute(
                """INSERT INTO shared_entities(
                       domain, aggregate_id, version, payload_json, created_at, updated_at
                   ) VALUES ('projects', 'project-after', 1, ?, '2026-01-05T00:00:00Z', '2026-01-05T00:00:00Z')""",
                (json.dumps({"name": "After"}),),
            )
        all_items = list(first_body["items"])
        next_cursor = first_body["next_cursor"]
        while next_cursor is not None:
            page = self.client.get(
                f"/bridge/v1/snapshots/{first_body['snapshot_id']}?limit=1&cursor={next_cursor}",
                headers=headers,
            )
            self.assertEqual(page.status_code, 200, page.text)
            all_items.extend(page.json()["items"])
            next_cursor = page.json()["next_cursor"]
        self.assertFalse(any(
            item["kind"] == "entity" and item["data"]["id"] == "project-after"
            for item in all_items
        ))
        self.assertTrue(any(
            item["kind"] == "tombstone"
            and item["domain"] == "tasks"
            and item["data"]["domain"] == "tasks"
            and item["data"]["id"] == "task-deleted"
            for item in all_items
        ))
        self.assertEqual(first_body["feed_generation"], self.feed_generation())
        serialized_items = json.dumps(all_items)
        self.assertNotIn("private_note", serialized_items)
        self.assertNotIn("password", serialized_items)

    def test_paged_snapshot_is_bound_to_device_and_rechecks_read_authorization(self) -> None:
        self.grant_read(True)
        token = self.issue_session()
        headers = {"Authorization": f"Bearer {token}"}
        created = self.client.post("/bridge/v1/snapshots", headers=headers)
        self.assertEqual(created.status_code, 200, created.text)
        snapshot_id = created.json()["snapshot_id"]

        other_private_key = Ed25519PrivateKey.generate()
        other_public_key = other_private_key.public_key().public_bytes(
            serialization.Encoding.Raw, serialization.PublicFormat.Raw
        )
        pairing = self.store.start_pairing(self.owner_token)
        claim = self.store.claim_pairing(
            pairing_code=pairing["pairing_code"],
            device_name="Second snapshot test device",
            public_key=base64.b64encode(other_public_key).decode("ascii"),
            signature=base64.b64encode(
                other_private_key.sign(pairing["challenge"].encode("utf-8"))
            ).decode("ascii"),
        )
        other_device_id = claim["device_id"]
        self.store.approve_device(other_device_id, self.owner_token)
        other_proof = self.client.post(
            f"/devices/{other_device_id}/grant-step-up",
            json={
                "action": "device.shared_read",
                "password": "a sufficiently long owner password",
            },
            headers={"Authorization": f"Bearer {self.owner_token}"},
        )
        self.assertEqual(other_proof.status_code, 200, other_proof.text)
        grant = self.client.post(
            f"/devices/{other_device_id}/projects-read",
            json={"enabled": True, "proof": other_proof.json()["proof"]},
            headers={"Authorization": f"Bearer {self.owner_token}"},
        )
        self.assertEqual(grant.status_code, 200, grant.text)
        other_challenge = self.store.start_device_session_challenge(other_device_id)
        other_signature = base64.b64encode(
            other_private_key.sign(other_challenge["signing_message"].encode("utf-8"))
        ).decode("ascii")
        other_token = self.store.issue_device_session(
            other_challenge["challenge_id"], other_signature
        )["access_token"]
        foreign = self.client.get(
            f"/bridge/v1/snapshots/{snapshot_id}",
            headers={"Authorization": f"Bearer {other_token}"},
        )
        self.assertEqual(foreign.status_code, 404)

        self.grant_read(False)
        denied = self.client.get(
            f"/bridge/v1/snapshots/{snapshot_id}", headers=headers
        )
        self.assertEqual(denied.status_code, 401)

    def test_paged_snapshot_expires_and_requires_a_new_transfer(self) -> None:
        self.grant_read(True)
        headers = {"Authorization": f"Bearer {self.issue_session()}"}
        created = self.client.post("/bridge/v1/snapshots", headers=headers)
        self.assertEqual(created.status_code, 200, created.text)
        snapshot_id = created.json()["snapshot_id"]
        snapshot_path = (
            self.app.state.database.path.parent / "bridge-snapshots" /
            f"{snapshot_id}.sqlite3"
        )
        with closing(sqlite3.connect(snapshot_path)) as connection:
            connection.execute(
                "UPDATE bridge_snapshot_meta SET expires_at='2000-01-01T00:00:00Z' WHERE singleton_id=1"
            )
            connection.commit()
        expired = self.client.get(
            f"/bridge/v1/snapshots/{snapshot_id}", headers=headers
        )
        self.assertEqual(expired.status_code, 410, expired.text)
        self.assertEqual(expired.headers.get("x-glafira-resync"), "required")

    def test_full_snapshot_fails_as_a_whole_when_record_limit_is_exceeded(self) -> None:
        from unittest.mock import patch
        from glafira_core import read_api

        self.grant_read(True)
        headers = {"Authorization": f"Bearer {self.issue_session()}"}
        self.seed()
        with patch.object(read_api, "_MAX_SNAPSHOT_RECORDS", 1):
            response = self.client.get("/bridge/v1/snapshot", headers=headers)
        self.assertEqual(response.status_code, 413)
        self.assertNotIn("projects", response.json())

    def test_full_snapshot_fails_as_a_whole_when_payload_limit_is_exceeded(self) -> None:
        from unittest.mock import patch
        from glafira_core import read_api

        self.grant_read(True)
        headers = {"Authorization": f"Bearer {self.issue_session()}"}
        self.seed()
        with patch.object(read_api, "_MAX_SNAPSHOT_PAYLOAD_BYTES", 1):
            response = self.client.get("/bridge/v1/snapshot", headers=headers)
        self.assertEqual(response.status_code, 413)
        self.assertNotIn("tasks", response.json())

    def test_change_feed_and_snapshot_revalidate_read_grant(self) -> None:
        self.grant_read(True)
        token = self.issue_session()
        self.grant_read(False)
        headers = {"Authorization": f"Bearer {token}"}
        self.assertEqual(self.client.get("/bridge/v1/changes/projects", headers=headers).status_code, 401)
        self.assertEqual(self.client.get("/bridge/v1/snapshot", headers=headers).status_code, 401)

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
