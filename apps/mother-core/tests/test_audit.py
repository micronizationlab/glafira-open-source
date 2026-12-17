from pathlib import Path
import sqlite3
import pytest

from glafira_core.database import Database
from glafira_core.audit import AuditJournal


def test_audit_append_is_durable_and_append_only(tmp_path: Path):
    db = Database(tmp_path / "core.sqlite3")
    db.initialize()
    journal = AuditJournal(db)
    journal.initialize()
    with db.connection() as connection:
        AuditJournal.append(connection, event_id="evt-1", event_class="SECURITY",
                            event_type="session.created",
                            metadata={"actor_type": "OWNER", "action": "session.create"})
    with db.connection() as connection:
        row = connection.execute("SELECT event_class, metadata_json FROM audit_events WHERE event_id='evt-1'").fetchone()
        assert row["event_class"] == "SECURITY"
        with pytest.raises(sqlite3.IntegrityError):
            connection.execute("UPDATE audit_events SET event_type='changed' WHERE event_id='evt-1'")
        with pytest.raises(sqlite3.IntegrityError):
            connection.execute("DELETE FROM audit_events WHERE event_id='evt-1'")


def test_audit_rejects_unallowlisted_or_sensitive_metadata(tmp_path: Path):
    db = Database(tmp_path / "core.sqlite3")
    db.initialize()
    with db.connection() as connection:
        with pytest.raises(ValueError):
            AuditJournal.append(connection, event_id="evt-2", event_class="SECURITY",
                                event_type="bad", metadata={"password": "secret"})
        with pytest.raises(ValueError):
            AuditJournal.append(connection, event_id="evt-3", event_class="SECURITY",
                                event_type="bad", metadata={"free_text": "unsafe"})


def test_legal_hold_is_owner_only(tmp_path: Path):
    db = Database(tmp_path / "core.sqlite3")
    db.initialize()
    with db.connection() as connection:
        with pytest.raises(PermissionError):
            AuditJournal.place_legal_hold(connection, hold_id="h1", selector={"event_class": "SECURITY"},
                                          actor_type="AUDITOR", actor_ref="auditor-1")
