from __future__ import annotations

import hashlib
import sqlite3
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import patch

import tempfile
import unittest
from pathlib import Path

from glafira_core.audit import AuditJournal
from glafira_core.bridge_tls_saga import (
    BridgeTlsOperationConflictError,
    BridgeTlsOperationFailedError,
    BridgeTlsReconciliationRequiredError,
    BridgeTlsSaga,
)
from glafira_core.database import Database


class FakeCertificateStore:
    def __init__(self):
        self.active = None
        self.generations = {}
        self.snapshots = {}
        self.quarantines = {}
        self.stage_calls = 0
        self.purge_calls = 0
        self.staging = set()
        self.fail_stage_after_staging = False
        self.fail_quarantine = False
        self.fail_restore = False

    def active_configuration(self):
        return dict(self.active) if self.active is not None else None

    def active_generation(self):
        return self.active.get("generation") if self.active else None

    def generation_exists(self, generation):
        return generation in self.generations

    def staging_exists(self, generation):
        return generation in self.staging

    def stage(self, certificate_pem, private_key_pem, bind_host, *, generation_id=None):
        self.stage_calls += 1
        self.staging.add(generation_id)
        if self.fail_stage_after_staging:
            raise OSError("injected staging write failure")
        self.generations[generation_id] = _metadata(certificate_pem.decode("ascii"))
        self.staging.discard(generation_id)
        return SimpleNamespace(generation=generation_id)

    def inspect_staged_generation(self, generation, bind_host):
        if generation not in self.generations:
            raise ValueError("missing generation")
        metadata = self.generations[generation]
        if metadata is True:
            metadata = _metadata(generation)
        return SimpleNamespace(generation=generation, metadata=metadata)

    def discard_staged_generation(self, generation):
        self.generations.pop(generation, None)
        self.staging.discard(generation)

    def write_operation_snapshot(self, operation_id, snapshot):
        self.snapshots[operation_id] = dict(snapshot)

    def read_operation_snapshot(self, operation_id):
        snapshot = self.snapshots.get(operation_id)
        return dict(snapshot) if snapshot is not None else None

    def discard_operation_snapshot(self, operation_id):
        self.snapshots.pop(operation_id, None)

    def activate(self, generation, bind_host, bind_port, expected_sha256=None):
        if generation not in self.generations:
            raise ValueError("missing generation")
        self.active = {
            "generation": generation,
            "bind_host": bind_host,
            "bind_port": bind_port,
        }
        return _metadata(generation)

    def disable(self):
        self.active = {"generation": None, "bind_host": None, "bind_port": None}

    def restore_manifest_snapshot(self, operation_id, expected_current):
        if self.fail_restore:
            raise OSError("injected compensation failure")
        if self.active != expected_current:
            raise ValueError("compare-before-write conflict")
        snapshot = self.snapshots[operation_id]
        self.active = snapshot["prior_manifest"]

    def quarantine_generation(self, generation, operation_id):
        if self.fail_quarantine:
            raise OSError("injected quarantine failure")
        if self.active_generation() == generation or generation not in self.generations:
            raise ValueError("generation cannot be quarantined")
        self.quarantines[(operation_id, generation)] = self.generations.pop(generation)

    def quarantine_exists(self, operation_id, generation):
        return (operation_id, generation) in self.quarantines

    def purge_quarantined_generation(self, operation_id, generation):
        self.purge_calls += 1
        self.quarantines.pop((operation_id, generation), None)


def _metadata(seed: str):
    return SimpleNamespace(
        sha256_fingerprint=hashlib.sha256(seed.encode()).hexdigest(),
        not_valid_after=datetime(2030, 1, 1, tzinfo=timezone.utc),
    )


def _patch_certificate_validation():
    return patch(
        "glafira_core.bridge_tls_saga.validate_certificate_pair",
        side_effect=lambda certificate, _key, _host: _metadata(certificate.decode("ascii")),
    )


class BridgeTlsSagaTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database = Database(Path(self.temp_dir.name) / "mother-core.sqlite3")
        self.database.initialize()
        self.store = FakeCertificateStore()
        self.saga = BridgeTlsSaga(self.database, self.store)

    def tearDown(self):
        self.temp_dir.cleanup()


    def test_audit_intent_failure_prevents_filesystem_mutation(self):
        store, saga = self.store, self.saga
        original = AuditJournal.append

        def fail_intent(connection, **kwargs):
            if kwargs["event_type"] == "bridge.tls.operation.intent":
                raise sqlite3.OperationalError("audit unavailable")
            return original(connection, **kwargs)

        with _patch_certificate_validation(), patch.object(AuditJournal, "append", side_effect=fail_intent):
            with self.assertRaises(sqlite3.OperationalError):
                saga.stage("a" * 32, b"cert-a", b"private", "192.0.2.10")
        assert store.stage_calls == 0
        assert store.generations == {}


    def test_stage_replay_is_idempotent_and_changed_payload_conflicts(self):
        store, saga = self.store, self.saga
        with _patch_certificate_validation():
            first = saga.stage("b" * 32, b"cert-a", b"private", "192.0.2.10")
            replay = saga.stage("b" * 32, b"cert-a", b"private", "192.0.2.10")
            assert replay.replayed is True
            assert replay.target_generation == first.target_generation
            assert store.stage_calls == 1
            with self.assertRaises(BridgeTlsOperationConflictError):
                saga.stage("b" * 32, b"cert-b", b"private", "192.0.2.10")


    def test_activate_completion_audit_failure_compensates_exact_prior_manifest(self):
        database, store, saga = self.database, self.store, self.saga
        generation = "c" * 32
        prior = {"generation": "d" * 32, "bind_host": "192.0.2.11", "bind_port": 8765}
        store.active = prior
        store.generations[generation] = True
        original = AuditJournal.append

        def fail_completion(connection, **kwargs):
            if kwargs["event_type"] == "bridge.tls.operation.completed":
                raise sqlite3.OperationalError("completion audit unavailable")
            return original(connection, **kwargs)

        with patch.object(AuditJournal, "append", side_effect=fail_completion):
            with self.assertRaises(BridgeTlsOperationFailedError):
                saga.activate("e" * 32, generation, "192.0.2.10", 8765, _metadata(generation).sha256_fingerprint)

        assert store.active == prior
        assert "e" * 32 not in store.snapshots
        with database.connection() as connection:
            phases = {
                row["event_type"]
                for row in connection.execute("SELECT event_type FROM audit_events").fetchall()
            }
        assert "bridge.tls.operation.compensation_started" in phases
        assert "bridge.tls.operation.compensation_completed" in phases
        assert "bridge.tls.operation.completed" not in phases


    def test_concurrent_manifest_change_is_never_overwritten_by_compensation(self):
        store, saga = self.store, self.saga
        generation = "f" * 32
        prior = {"generation": "1" * 32, "bind_host": "192.0.2.11", "bind_port": 8765}
        newer = {"generation": "2" * 32, "bind_host": "192.0.2.12", "bind_port": 8766}
        store.active = prior
        store.generations[generation] = True
        original = AuditJournal.append

        def change_manifest_before_completion(connection, **kwargs):
            if kwargs["event_type"] == "bridge.tls.operation.completed":
                store.active = newer
                raise sqlite3.OperationalError("completion audit unavailable")
            return original(connection, **kwargs)

        with patch.object(AuditJournal, "append", side_effect=change_manifest_before_completion):
            with self.assertRaises(BridgeTlsReconciliationRequiredError):
                saga.activate("3" * 32, generation, "192.0.2.10", 8765, _metadata(generation).sha256_fingerprint)
        assert store.active == newer


    def test_retire_keeps_quarantine_when_completion_audit_fails(self):
        store, saga = self.store, self.saga
        generation = "4" * 32
        store.generations[generation] = True
        original = AuditJournal.append

        def fail_completion(connection, **kwargs):
            if kwargs["event_type"] == "bridge.tls.operation.completed":
                raise sqlite3.OperationalError("completion audit unavailable")
            return original(connection, **kwargs)

        with patch.object(AuditJournal, "append", side_effect=fail_completion):
            with self.assertRaises(BridgeTlsReconciliationRequiredError):
                saga.retire("5" * 32, generation)
        assert not store.generation_exists(generation)
        assert store.quarantine_exists("5" * 32, generation)
        assert store.purge_calls == 0


    def test_startup_reconciliation_completes_exact_verified_post_state(self):
        database, store, saga = self.database, self.store, self.saga
        operation_id = "6" * 32
        generation = "7" * 32
        prior = {"generation": "8" * 32, "bind_host": "192.0.2.11", "bind_port": 8765}
        target = {"generation": generation, "bind_host": "192.0.2.10", "bind_port": 8765}
        fingerprint = "9" * 64
        store.active = target
        store.generations[generation] = True
        store.snapshots[operation_id] = {
            "operation_id": operation_id,
            "action": "activate",
            "prior_manifest": prior,
            "target_manifest": target,
            "target_generation": generation,
            "request_fingerprint": fingerprint,
        }
        saga._append_phase(
            operation_id=operation_id, action="activate",
            prior_generation=prior["generation"], target_generation=generation,
            request_fingerprint=fingerprint, phase="intent",
        )
        assert saga.reconcile_pending() == []
        assert store.active == target
        assert operation_id not in store.snapshots
        with database.connection() as connection:
            row = connection.execute(
                "SELECT 1 FROM audit_events WHERE event_id=?",
                (f"bridge-tls:{operation_id}:completed",),
            ).fetchone()
        assert row is not None


    def test_startup_unknown_manifest_state_fails_closed(self):
        store, saga = self.store, self.saga
        operation_id = "a" * 32
        generation = "b" * 32
        prior = {"generation": "c" * 32, "bind_host": "192.0.2.11", "bind_port": 8765}
        target = {"generation": generation, "bind_host": "192.0.2.10", "bind_port": 8765}
        fingerprint = "d" * 64
        store.active = {"generation": "e" * 32, "bind_host": "192.0.2.12", "bind_port": 8766}
        store.snapshots[operation_id] = {
            "operation_id": operation_id,
            "action": "activate",
            "prior_manifest": prior,
            "target_manifest": target,
            "target_generation": generation,
            "request_fingerprint": fingerprint,
        }
        saga._append_phase(
            operation_id=operation_id, action="activate",
            prior_generation=prior["generation"], target_generation=generation,
            request_fingerprint=fingerprint, phase="intent",
        )
        assert saga.reconcile_pending() == [operation_id]
        assert store.active["generation"] == "e" * 32


    def test_stage_partial_write_is_cleaned_and_failure_is_audited(self):
        store, saga = self.store, self.saga
        store.fail_stage_after_staging = True
        with _patch_certificate_validation(), self.assertRaises(BridgeTlsOperationFailedError):
            saga.stage("f" * 32, b"cert-partial", b"private", "192.0.2.10")
        assert store.staging == set()
        assert store.generations == {}
        assert "f" * 32 not in store.snapshots


    def test_disable_completion_audit_failure_restores_exact_prior_manifest(self):
        store, saga = self.store, self.saga
        prior = {"generation": "1" * 32, "bind_host": "192.0.2.11", "bind_port": 8765}
        store.active = prior
        original = AuditJournal.append

        def fail_completion(connection, **kwargs):
            if kwargs["event_type"] == "bridge.tls.operation.completed":
                raise sqlite3.OperationalError("completion audit unavailable")
            return original(connection, **kwargs)

        with patch.object(AuditJournal, "append", side_effect=fail_completion):
            with self.assertRaises(BridgeTlsOperationFailedError):
                saga.disable("2" * 32)
        assert store.active == prior
        assert "2" * 32 not in store.snapshots


    def test_activation_compensation_failure_retains_snapshot_and_fails_closed(self):
        store, saga = self.store, self.saga
        generation = "3" * 32
        store.active = {"generation": "4" * 32, "bind_host": "192.0.2.11", "bind_port": 8765}
        store.generations[generation] = True
        store.fail_restore = True
        original = AuditJournal.append

        def fail_completion(connection, **kwargs):
            if kwargs["event_type"] == "bridge.tls.operation.completed":
                raise sqlite3.OperationalError("completion audit unavailable")
            return original(connection, **kwargs)

        with patch.object(AuditJournal, "append", side_effect=fail_completion):
            with self.assertRaises(BridgeTlsReconciliationRequiredError):
                saga.activate("5" * 32, generation, "192.0.2.10", 8765, _metadata(generation).sha256_fingerprint)
        assert store.active["generation"] == generation
        assert "5" * 32 in store.snapshots


    def test_retire_failure_before_quarantine_preserves_generation(self):
        store, saga = self.store, self.saga
        generation = "6" * 32
        store.generations[generation] = True
        store.fail_quarantine = True
        with self.assertRaises(BridgeTlsOperationFailedError):
            saga.retire("7" * 32, generation)
        assert store.generation_exists(generation)
        assert not store.quarantine_exists("7" * 32, generation)
