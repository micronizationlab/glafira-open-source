from __future__ import annotations

import hashlib
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from glafira_core.audit import AuditJournal
from glafira_core.database import Database
from glafira_core.identity import IdentityStore


_PASSWORD = "a sufficiently long owner password"


class OwnerSessionAuditTests(unittest.TestCase):
    def setUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory()
        self.database = Database(Path(self.directory.name) / "owner-audit.sqlite3")
        self.database.initialize()
        self.store = IdentityStore(self.database)

    def tearDown(self) -> None:
        self.directory.cleanup()

    def test_owner_bootstrap_audit_failure_leaves_owner_uninitialized(self) -> None:
        with patch.object(
            AuditJournal, "append",
            side_effect=sqlite3.IntegrityError("injected owner bootstrap audit failure"),
        ):
            with self.assertRaises(sqlite3.IntegrityError):
                self.store.setup_owner(_PASSWORD)
        self.assertFalse(self.store.owner_exists())

        recovery_key = self.store.setup_owner(_PASSWORD)
        self.assertTrue(recovery_key)
        with self.database.connection() as connection:
            row = connection.execute(
                "SELECT event_class,event_type,metadata_json FROM audit_events WHERE event_id='owner:bootstrap:1'"
            ).fetchone()
        self.assertEqual(row["event_class"], "AUTHORITY")
        self.assertEqual(row["event_type"], "owner.initialized")
        metadata = json.loads(row["metadata_json"])
        self.assertEqual(metadata["action"], "owner.setup")
        self.assertNotIn("recovery", row["metadata_json"].lower())

    def test_password_login_and_logout_fail_closed_on_audit_append(self) -> None:
        self.store.setup_owner(_PASSWORD)
        with patch.object(
            AuditJournal, "append",
            side_effect=sqlite3.IntegrityError("injected owner login audit failure"),
        ):
            with self.assertRaises(sqlite3.IntegrityError):
                self.store.authenticate(_PASSWORD)
        with self.database.connection() as connection:
            self.assertEqual(connection.execute(
                "SELECT COUNT(*) FROM auth_sessions"
            ).fetchone()[0], 0)

        token = self.store.authenticate(_PASSWORD)
        self.assertIsInstance(token, str)
        with self.database.connection() as connection:
            login = connection.execute(
                "SELECT event_class,metadata_json FROM audit_events WHERE event_type='owner.session.issued'"
            ).fetchone()
        self.assertEqual(login["event_class"], "SECURITY")
        login_metadata = json.loads(login["metadata_json"])
        self.assertEqual(login_metadata["action"], "owner.login")
        self.assertTrue(login_metadata["session_ref"])
        self.assertNotIn(token, login["metadata_json"])

        with patch.object(
            AuditJournal, "append",
            side_effect=sqlite3.IntegrityError("injected owner logout audit failure"),
        ):
            with self.assertRaises(sqlite3.IntegrityError):
                self.store.revoke_session(token)
        self.assertTrue(self.store.session_is_valid(token))

        self.assertTrue(self.store.revoke_session(token))
        self.assertFalse(self.store.session_is_valid(token))
        with self.database.connection() as connection:
            logout = connection.execute(
                "SELECT event_class,metadata_json FROM audit_events WHERE event_type='owner.session.revoked'"
            ).fetchone()
            self.assertEqual(connection.execute(
                "SELECT COUNT(*) FROM audit_events WHERE event_type='owner.session.revoked'"
            ).fetchone()[0], 1)
        self.assertEqual(logout["event_class"], "SECURITY")
        logout_metadata = json.loads(logout["metadata_json"])
        self.assertEqual(logout_metadata["action"], "owner.logout")
        self.assertEqual(logout_metadata["session_ref"], login_metadata["session_ref"])
        self.assertNotIn(token, logout["metadata_json"])

    def test_desktop_login_is_audited_only_when_handoff_commits(self) -> None:
        self.store.setup_owner(_PASSWORD)
        client_id = self.store.get_or_create_desktop_client_id()
        request_id = hashlib.sha256(b"desktop-login-audit").hexdigest()
        token = self.store.authenticate(_PASSWORD, client_id, request_id)
        self.assertIsInstance(token, str)
        with self.database.connection() as connection:
            self.assertEqual(connection.execute(
                "SELECT COUNT(*) FROM audit_events WHERE event_type='owner.desktop_login.committed'"
            ).fetchone()[0], 0)

        with patch.object(
            AuditJournal, "append",
            side_effect=sqlite3.IntegrityError("injected desktop login audit failure"),
        ):
            with self.assertRaises(sqlite3.IntegrityError):
                self.store.commit_login(token, client_id, request_id)
        with self.database.connection() as connection:
            committed = connection.execute(
                "SELECT 1 FROM core_metadata WHERE key=?",
                (f"desktop_login_committed:{request_id}",),
            ).fetchone()
            self.assertIsNone(committed)

        self.assertTrue(self.store.commit_login(token, client_id, request_id))
        self.assertTrue(self.store.commit_login(token, client_id, request_id))
        with self.database.connection() as connection:
            rows = connection.execute(
                "SELECT event_class,metadata_json FROM audit_events "
                "WHERE event_type='owner.desktop_login.committed'"
            ).fetchall()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["event_class"], "SECURITY")


if __name__ == "__main__":
    unittest.main()
