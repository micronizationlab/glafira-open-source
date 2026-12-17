"""Core Lite-only Bridge TLS saga over the existing filesystem store and SQLite AuditJournal.

This module does not provide production transaction, authority, fencing or multi-instance guarantees.
"""
from __future__ import annotations

import hashlib
import json
import re
import secrets
import sqlite3
import threading
from dataclasses import dataclass
from typing import Any

from .audit import AuditJournal
from .bridge_certificates import (
    BridgeCertificateMismatchError,
    BridgeCertificateStore,
    validate_certificate_pair,
)


_OPERATION_ID = re.compile(r"^[0-9a-f]{32}$")
_FINGERPRINT = re.compile(r"^[0-9a-f]{64}$")
_PHASES = (
    "intent",
    "completed",
    "failed",
    "compensation_started",
    "compensation_completed",
    "reconciliation_required",
)
_TERMINAL_PHASES = {"completed", "failed", "compensation_completed", "reconciliation_required"}


class BridgeTlsOperationConflictError(ValueError):
    """An idempotency key was reused for a different action or request."""


class BridgeTlsOperationFailedError(RuntimeError):
    """The operation did not complete; no success receipt may be returned."""


class BridgeTlsReconciliationRequiredError(RuntimeError):
    """The persisted state is ambiguous and requires Owner reconciliation."""


@dataclass(frozen=True)
class BridgeTlsOperationResult:
    operation_id: str
    action: str
    status: str
    prior_generation: str | None
    target_generation: str | None
    metadata: Any | None = None
    replayed: bool = False
    resource_available: bool = True
    cleanup_pending: bool = False


class BridgeTlsSaga:
    """Serialize Core Lite Bridge TLS operations and reconcile cross-resource crash windows."""

    def __init__(self, database, store: BridgeCertificateStore):
        self.database = database
        self.store = store
        self._lock = threading.RLock()

    @staticmethod
    def _validate_operation_id(operation_id: str) -> None:
        if not isinstance(operation_id, str) or not _OPERATION_ID.fullmatch(operation_id):
            raise ValueError("Idempotency-Key must be 32 lowercase hexadecimal characters")

    @staticmethod
    def _fingerprint(action: str, values: dict[str, Any]) -> str:
        canonical = json.dumps(
            {"action": action, **values},
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=True,
        ).encode("ascii")
        return hashlib.sha256(canonical).hexdigest()

    @staticmethod
    def _event_id(operation_id: str, phase: str) -> str:
        return f"bridge-tls:{operation_id}:{phase}"

    def _read_phase(self, operation_id: str, phase: str) -> dict | None:
        with self.database.connection() as connection:
            AuditJournal.ensure_schema(connection)
            row = connection.execute(
                "SELECT metadata_json FROM audit_events WHERE event_id=?",
                (self._event_id(operation_id, phase),),
            ).fetchone()
        return json.loads(row["metadata_json"]) if row is not None else None

    def _append_phase(
        self,
        *,
        operation_id: str,
        action: str,
        prior_generation: str | None,
        target_generation: str | None,
        request_fingerprint: str,
        phase: str,
        reason_code: str | None = None,
    ) -> None:
        if phase not in _PHASES:
            raise ValueError("Bridge TLS operation phase is invalid")
        metadata = {
            "actor_type": "OWNER",
            "action": f"bridge.tls.{action}",
            "operation_id": operation_id,
            "prior_generation": prior_generation,
            "target_generation": target_generation,
            "request_fingerprint": request_fingerprint,
            "outcome": phase,
            "reason_code": reason_code,
            "policy_revision": 1,
        }
        event_id = self._event_id(operation_id, phase)
        try:
            with self.database.connection() as connection:
                AuditJournal.append(
                    connection,
                    event_id=event_id,
                    event_class="OPERATION",
                    event_type=f"bridge.tls.operation.{phase}",
                    metadata=metadata,
                    policy_revision=1,
                )
        except sqlite3.IntegrityError:
            existing = self._read_phase(operation_id, phase)
            if existing != metadata:
                raise BridgeTlsOperationConflictError(
                    "Bridge TLS operation phase conflicts with an existing Audit event"
                )

    def _intent(self, operation_id: str) -> dict | None:
        return self._read_phase(operation_id, "intent")

    def _terminal_phase(self, operation_id: str) -> str | None:
        for phase in ("completed", "failed", "compensation_completed", "reconciliation_required"):
            if self._read_phase(operation_id, phase) is not None:
                return phase
        return None

    def _pending_intents(self, operation_id: str | None = None) -> list[dict]:
        with self.database.connection() as connection:
            AuditJournal.ensure_schema(connection)
            rows = connection.execute(
                """SELECT metadata_json FROM audit_events
                   WHERE event_type='bridge.tls.operation.intent'
                   ORDER BY occurred_at,event_id"""
            ).fetchall()
        intents = [json.loads(row["metadata_json"]) for row in rows]
        if operation_id is not None:
            intents = [item for item in intents if item.get("operation_id") == operation_id]
        return intents

    def _check_existing(
        self, operation_id: str, action: str, request_fingerprint: str
    ) -> tuple[dict, str] | None:
        intent = self._intent(operation_id)
        if intent is None:
            unresolved = self.reconcile_pending()
            if unresolved:
                raise BridgeTlsReconciliationRequiredError(
                    "A previous Bridge TLS operation requires reconciliation"
                )
            return None
        if (
            intent.get("action") != f"bridge.tls.{action}"
            or intent.get("request_fingerprint") != request_fingerprint
        ):
            raise BridgeTlsOperationConflictError(
                "Idempotency-Key was already used for a different Bridge TLS request"
            )
        terminal = self._terminal_phase(operation_id)
        if terminal is None:
            self.reconcile_pending(operation_id=operation_id)
            terminal = self._terminal_phase(operation_id)
        if terminal is None or terminal == "reconciliation_required":
            raise BridgeTlsReconciliationRequiredError(
                "Bridge TLS operation state is pending reconciliation"
            )
        if terminal in {"failed", "compensation_completed"}:
            raise BridgeTlsOperationFailedError(
                "The prior Bridge TLS operation did not complete"
            )
        return intent, terminal

    def replay(
        self, operation_id: str, action: str, values: dict[str, Any]
    ) -> BridgeTlsOperationResult | None:
        """Return an existing terminal receipt before external readiness preconditions."""
        self._validate_operation_id(operation_id)
        if action not in {"activate", "disable", "retire"}:
            raise ValueError("Bridge TLS replay action is invalid")
        fingerprint = self._fingerprint(action, values)
        with self._lock:
            existing = self._check_existing(operation_id, action, fingerprint)
            if existing is None:
                return None
            intent, _ = existing
            return self._result(
                intent,
                replayed=True,
                resource_available=action != "retire",
            )

    def _append_failure(
        self, intent: dict, reason_code: str
    ) -> None:
        self._append_phase(
            operation_id=intent["operation_id"],
            action=intent["action"].removeprefix("bridge.tls."),
            prior_generation=intent.get("prior_generation"),
            target_generation=intent.get("target_generation"),
            request_fingerprint=intent["request_fingerprint"],
            phase="failed",
            reason_code=reason_code,
        )

    def _append_reconciliation_required(self, intent: dict, reason_code: str) -> None:
        self._append_phase(
            operation_id=intent["operation_id"],
            action=intent["action"].removeprefix("bridge.tls."),
            prior_generation=intent.get("prior_generation"),
            target_generation=intent.get("target_generation"),
            request_fingerprint=intent["request_fingerprint"],
            phase="reconciliation_required",
            reason_code=reason_code,
        )

    def _result(
        self,
        intent: dict,
        *,
        metadata: Any | None = None,
        replayed: bool = False,
        resource_available: bool = True,
        cleanup_pending: bool = False,
    ) -> BridgeTlsOperationResult:
        return BridgeTlsOperationResult(
            operation_id=intent["operation_id"],
            action=intent["action"].removeprefix("bridge.tls."),
            status="completed",
            prior_generation=intent.get("prior_generation"),
            target_generation=intent.get("target_generation"),
            metadata=metadata,
            replayed=replayed,
            resource_available=resource_available,
            cleanup_pending=cleanup_pending,
        )

    def stage(
        self,
        operation_id: str,
        certificate_pem: bytes,
        private_key_pem: bytes,
        bind_host: str,
    ) -> BridgeTlsOperationResult:
        self._validate_operation_id(operation_id)
        with self._lock:
            metadata = validate_certificate_pair(certificate_pem, private_key_pem, bind_host)
            fingerprint = self._fingerprint(
                "stage",
                {"certificate_sha256": metadata.sha256_fingerprint, "bind_host": bind_host},
            )
            existing = self._check_existing(operation_id, "stage", fingerprint)
            if existing is not None:
                intent, _ = existing
                generation = intent["target_generation"]
                available = self.store.generation_exists(generation)
                return self._result(
                    intent,
                    metadata=metadata,
                    replayed=True,
                    resource_available=available,
                )

            prior_manifest = self.store.active_configuration()
            prior_generation = prior_manifest.get("generation") if prior_manifest else None
            target_generation = secrets.token_hex(16)
            intent = {
                "operation_id": operation_id,
                "action": "bridge.tls.stage",
                "prior_generation": prior_generation,
                "target_generation": target_generation,
                "request_fingerprint": fingerprint,
            }
            self._append_phase(
                operation_id=operation_id,
                action="stage",
                prior_generation=prior_generation,
                target_generation=target_generation,
                request_fingerprint=fingerprint,
                phase="intent",
            )
            snapshot = {
                "operation_id": operation_id,
                "action": "stage",
                "prior_manifest": prior_manifest,
                "target_manifest": None,
                "bind_host": bind_host,
                "certificate_sha256": metadata.sha256_fingerprint,
                "target_generation": target_generation,
                "request_fingerprint": fingerprint,
            }
            try:
                self.store.write_operation_snapshot(operation_id, snapshot)
                self.store.stage(
                    certificate_pem,
                    private_key_pem,
                    bind_host,
                    generation_id=target_generation,
                )
                verified = self.store.inspect_staged_generation(target_generation, bind_host)
                if verified.metadata.sha256_fingerprint != metadata.sha256_fingerprint:
                    raise ValueError("Staged Bridge TLS certificate changed during verification")
                self._append_phase(
                    operation_id=operation_id,
                    action="stage",
                    prior_generation=prior_generation,
                    target_generation=target_generation,
                    request_fingerprint=fingerprint,
                    phase="completed",
                )
                cleanup_pending = False
                try:
                    self.store.discard_operation_snapshot(operation_id)
                except Exception:
                    cleanup_pending = True
                return self._result(intent, metadata=verified.metadata, cleanup_pending=cleanup_pending)
            except Exception as error:
                try:
                    staged_resource_exists = (
                        self.store.generation_exists(target_generation)
                        or self.store.staging_exists(target_generation)
                    )
                except Exception:
                    staged_resource_exists = True
                if staged_resource_exists:
                    try:
                        self._append_phase(
                            operation_id=operation_id, action="stage",
                            prior_generation=prior_generation, target_generation=target_generation,
                            request_fingerprint=fingerprint, phase="compensation_started",
                        )
                        self.store.discard_staged_generation(target_generation)
                        self._append_phase(
                            operation_id=operation_id, action="stage",
                            prior_generation=prior_generation, target_generation=target_generation,
                            request_fingerprint=fingerprint, phase="compensation_completed",
                        )
                        self.store.discard_operation_snapshot(operation_id)
                    except Exception as compensation_error:
                        try:
                            self._append_reconciliation_required(intent, "stage_compensation_failed")
                        except Exception:
                            pass
                        raise BridgeTlsReconciliationRequiredError(
                            "Bridge TLS stage compensation requires reconciliation"
                        ) from compensation_error
                else:
                    try:
                        self._append_failure(intent, "stage_failed")
                        self.store.discard_operation_snapshot(operation_id)
                    except Exception as audit_error:
                        raise BridgeTlsReconciliationRequiredError(
                            "Bridge TLS stage failure could not be durably recorded"
                        ) from audit_error
                raise BridgeTlsOperationFailedError("Bridge TLS stage did not complete") from error

    def activate(
        self,
        operation_id: str,
        generation: str,
        bind_host: str,
        bind_port: int,
        expected_sha256: str | None = None,
    ) -> BridgeTlsOperationResult:
        self._validate_operation_id(operation_id)
        with self._lock:
            fingerprint = self._fingerprint(
                "activate",
                {
                    "generation": generation,
                    "bind_host": bind_host,
                    "bind_port": bind_port,
                },
            )
            existing = self._check_existing(operation_id, "activate", fingerprint)
            if existing is not None:
                intent, _ = existing
                try:
                    current_metadata = self.store.inspect_staged_generation(generation, bind_host).metadata
                    available = True
                except (OSError, ValueError):
                    current_metadata = None
                    available = False
                return self._result(intent, metadata=current_metadata, replayed=True, resource_available=available)

            staged = self.store.inspect_staged_generation(generation, bind_host)
            if expected_sha256 is not None and staged.metadata.sha256_fingerprint != expected_sha256:
                raise BridgeCertificateMismatchError("Staged Bridge TLS generation differs from the requested certificate fingerprint")
            prior_manifest = self.store.active_configuration()
            prior_generation = prior_manifest.get("generation") if prior_manifest else None
            target_manifest = {
                "generation": generation,
                "bind_host": bind_host,
                "bind_port": bind_port,
            }
            intent = {
                "operation_id": operation_id, "action": "bridge.tls.activate",
                "prior_generation": prior_generation, "target_generation": generation,
                "request_fingerprint": fingerprint,
            }
            self._append_phase(
                operation_id=operation_id, action="activate",
                prior_generation=prior_generation, target_generation=generation,
                request_fingerprint=fingerprint, phase="intent",
            )
            snapshot = {
                "operation_id": operation_id, "action": "activate",
                "prior_manifest": prior_manifest, "target_manifest": target_manifest,
                "bind_host": bind_host, "bind_port": bind_port,
                "expected_sha256": expected_sha256, "target_generation": generation,
                "request_fingerprint": fingerprint,
            }
            try:
                self.store.write_operation_snapshot(operation_id, snapshot)
                metadata = self.store.activate(generation, bind_host, bind_port, expected_sha256)
                if self.store.active_configuration() != target_manifest:
                    raise ValueError("Bridge TLS activation post-state did not match the request")
                self._append_phase(
                    operation_id=operation_id, action="activate",
                    prior_generation=prior_generation, target_generation=generation,
                    request_fingerprint=fingerprint, phase="completed",
                )
                cleanup_pending = False
                try:
                    self.store.discard_operation_snapshot(operation_id)
                except Exception:
                    cleanup_pending = True
                return self._result(intent, metadata=metadata, cleanup_pending=cleanup_pending)
            except Exception as error:
                current = self.store.active_configuration()
                if current == target_manifest:
                    try:
                        try:
                            self._append_phase(
                                operation_id=operation_id, action="activate",
                                prior_generation=prior_generation, target_generation=generation,
                                request_fingerprint=fingerprint, phase="compensation_started",
                            )
                        except Exception:
                            pass
                        self.store.restore_manifest_snapshot(operation_id, target_manifest)
                        self._append_phase(
                            operation_id=operation_id, action="activate",
                            prior_generation=prior_generation, target_generation=generation,
                            request_fingerprint=fingerprint, phase="compensation_completed",
                        )
                        self.store.discard_operation_snapshot(operation_id)
                    except Exception as compensation_error:
                        try:
                            self._append_reconciliation_required(intent, "activate_compensation_failed")
                        except Exception:
                            pass
                        raise BridgeTlsReconciliationRequiredError(
                            "Bridge TLS activation compensation requires reconciliation"
                        ) from compensation_error
                elif current == prior_manifest:
                    try:
                        self._append_failure(intent, "activate_failed")
                        self.store.discard_operation_snapshot(operation_id)
                    except Exception as audit_error:
                        raise BridgeTlsReconciliationRequiredError(
                            "Bridge TLS activation failure could not be durably recorded"
                        ) from audit_error
                else:
                    try:
                        self._append_reconciliation_required(intent, "activate_state_unknown")
                    except Exception:
                        pass
                    raise BridgeTlsReconciliationRequiredError(
                        "Bridge TLS activation state requires reconciliation"
                    ) from error
                raise BridgeTlsOperationFailedError("Bridge TLS activation did not complete") from error

    def disable(self, operation_id: str) -> BridgeTlsOperationResult:
        self._validate_operation_id(operation_id)
        with self._lock:
            prior_manifest = self.store.active_configuration()
            prior_generation = prior_manifest.get("generation") if prior_manifest else None
            fingerprint = self._fingerprint("disable", {})
            existing = self._check_existing(operation_id, "disable", fingerprint)
            if existing is not None:
                intent, _ = existing
                return self._result(intent, replayed=True)
            target_manifest = {"generation": None, "bind_host": None, "bind_port": None}
            intent = {
                "operation_id": operation_id, "action": "bridge.tls.disable",
                "prior_generation": prior_generation, "target_generation": None,
                "request_fingerprint": fingerprint,
            }
            self._append_phase(
                operation_id=operation_id, action="disable",
                prior_generation=prior_generation, target_generation=None,
                request_fingerprint=fingerprint, phase="intent",
            )
            snapshot = {
                "operation_id": operation_id, "action": "disable",
                "prior_manifest": prior_manifest, "target_manifest": target_manifest,
                "target_generation": None, "request_fingerprint": fingerprint,
            }
            try:
                self.store.write_operation_snapshot(operation_id, snapshot)
                self.store.disable()
                if self.store.active_configuration() != target_manifest:
                    raise ValueError("Bridge TLS disable post-state did not match the request")
                self._append_phase(
                    operation_id=operation_id, action="disable",
                    prior_generation=prior_generation, target_generation=None,
                    request_fingerprint=fingerprint, phase="completed",
                )
                cleanup_pending = False
                try:
                    self.store.discard_operation_snapshot(operation_id)
                except Exception:
                    cleanup_pending = True
                return self._result(intent, cleanup_pending=cleanup_pending)
            except Exception as error:
                current = self.store.active_configuration()
                if current == target_manifest:
                    try:
                        try:
                            self._append_phase(
                                operation_id=operation_id, action="disable",
                                prior_generation=prior_generation, target_generation=None,
                                request_fingerprint=fingerprint, phase="compensation_started",
                            )
                        except Exception:
                            pass
                        self.store.restore_manifest_snapshot(operation_id, target_manifest)
                        self._append_phase(
                            operation_id=operation_id, action="disable",
                            prior_generation=prior_generation, target_generation=None,
                            request_fingerprint=fingerprint, phase="compensation_completed",
                        )
                        self.store.discard_operation_snapshot(operation_id)
                    except Exception as compensation_error:
                        try:
                            self._append_reconciliation_required(intent, "disable_compensation_failed")
                        except Exception:
                            pass
                        raise BridgeTlsReconciliationRequiredError(
                            "Bridge TLS disable compensation requires reconciliation"
                        ) from compensation_error
                elif current == prior_manifest:
                    try:
                        self._append_failure(intent, "disable_failed")
                        self.store.discard_operation_snapshot(operation_id)
                    except Exception as audit_error:
                        raise BridgeTlsReconciliationRequiredError(
                            "Bridge TLS disable failure could not be durably recorded"
                        ) from audit_error
                else:
                    try:
                        self._append_reconciliation_required(intent, "disable_state_unknown")
                    except Exception:
                        pass
                    raise BridgeTlsReconciliationRequiredError(
                        "Bridge TLS disable state requires reconciliation"
                    ) from error
                raise BridgeTlsOperationFailedError("Bridge TLS disable did not complete") from error

    def retire(self, operation_id: str, generation: str) -> BridgeTlsOperationResult:
        self._validate_operation_id(operation_id)
        if not isinstance(generation, str) or not re.fullmatch(r"[0-9a-f]{32}", generation):
            raise ValueError("Bridge TLS generation reference is invalid")
        with self._lock:
            fingerprint = self._fingerprint("retire", {"generation": generation})
            existing = self._check_existing(operation_id, "retire", fingerprint)
            if existing is not None:
                intent, _ = existing
                cleanup_pending = False
                try:
                    self.store.purge_quarantined_generation(operation_id, generation)
                    self.store.discard_operation_snapshot(operation_id)
                except Exception:
                    cleanup_pending = True
                return self._result(intent, replayed=True, resource_available=False, cleanup_pending=cleanup_pending)
            if self.store.active_generation() == generation:
                raise ValueError("Cannot retire the active Bridge TLS generation")
            prior_manifest = self.store.active_configuration()
            prior_generation = prior_manifest.get("generation") if prior_manifest else None
            intent = {
                "operation_id": operation_id, "action": "bridge.tls.retire",
                "prior_generation": prior_generation, "target_generation": generation,
                "request_fingerprint": fingerprint,
            }
            self._append_phase(
                operation_id=operation_id, action="retire",
                prior_generation=prior_generation, target_generation=generation,
                request_fingerprint=fingerprint, phase="intent",
            )
            snapshot = {
                "operation_id": operation_id, "action": "retire",
                "prior_manifest": prior_manifest, "target_manifest": None,
                "target_generation": generation, "request_fingerprint": fingerprint,
            }
            try:
                self.store.write_operation_snapshot(operation_id, snapshot)
                self.store.quarantine_generation(generation, operation_id)
                if self.store.generation_exists(generation) or not self.store.quarantine_exists(operation_id, generation):
                    raise ValueError("Bridge TLS retirement quarantine post-state is invalid")
                self._append_phase(
                    operation_id=operation_id, action="retire",
                    prior_generation=prior_generation, target_generation=generation,
                    request_fingerprint=fingerprint, phase="completed",
                )
                cleanup_pending = False
                try:
                    self.store.purge_quarantined_generation(operation_id, generation)
                    self.store.discard_operation_snapshot(operation_id)
                except Exception:
                    cleanup_pending = True
                return self._result(intent, resource_available=False, cleanup_pending=cleanup_pending)
            except Exception as error:
                if self.store.quarantine_exists(operation_id, generation):
                    # The state is known: leave the intent pending so startup/retry can
                    # append completion and then purge the quarantine.
                    raise BridgeTlsReconciliationRequiredError(
                        "Bridge TLS retirement is quarantined pending Audit completion"
                    ) from error
                try:
                    self._append_failure(intent, "retire_failed")
                    self.store.discard_operation_snapshot(operation_id)
                except Exception as audit_error:
                    raise BridgeTlsReconciliationRequiredError(
                        "Bridge TLS retirement failure could not be durably recorded"
                    ) from audit_error
                raise BridgeTlsOperationFailedError("Bridge TLS retirement did not complete") from error

    def reconcile_pending(self, operation_id: str | None = None) -> list[str]:
        """Resolve exact crash states; leave ambiguous state fail-closed for Owner review."""
        with self._lock:
            unresolved: list[str] = []
            for intent in self._pending_intents(operation_id):
                op_id = intent["operation_id"]
                action = intent["action"].removeprefix("bridge.tls.")
                terminal = self._terminal_phase(op_id)
                target = intent.get("target_generation")
                if terminal == "reconciliation_required":
                    unresolved.append(op_id)
                    continue
                if terminal in {"failed", "compensation_completed"}:
                    if action == "stage" and target:
                        try:
                            self.store.discard_staged_generation(target)
                        except (OSError, ValueError):
                            unresolved.append(op_id)
                            continue
                    try:
                        self.store.discard_operation_snapshot(op_id)
                    except Exception:
                        unresolved.append(op_id)
                    continue
                if terminal == "completed":
                    if action == "retire" and target:
                        try:
                            self.store.purge_quarantined_generation(op_id, target)
                        except Exception:
                            unresolved.append(op_id)
                            continue
                    try:
                        self.store.discard_operation_snapshot(op_id)
                    except Exception:
                        unresolved.append(op_id)
                    continue

                snapshot = self.store.read_operation_snapshot(op_id)
                current = self.store.active_configuration()
                phase: str | None = None

                compensation_started = self._read_phase(op_id, "compensation_started")
                if compensation_started is not None:
                    try:
                        if action == "stage" and target:
                            self.store.discard_staged_generation(target)
                            self._append_phase(
                                operation_id=op_id, action=action,
                                prior_generation=intent.get("prior_generation"),
                                target_generation=target,
                                request_fingerprint=intent["request_fingerprint"],
                                phase="compensation_completed",
                            )
                            self.store.discard_operation_snapshot(op_id)
                            continue
                        if action in {"activate", "disable"} and snapshot is not None:
                            prior = snapshot.get("prior_manifest")
                            desired = snapshot.get("target_manifest")
                            if current == desired:
                                self.store.restore_manifest_snapshot(op_id, desired)
                                current = self.store.active_configuration()
                            if current == prior:
                                self._append_phase(
                                    operation_id=op_id, action=action,
                                    prior_generation=intent.get("prior_generation"),
                                    target_generation=target,
                                    request_fingerprint=intent["request_fingerprint"],
                                    phase="compensation_completed",
                                )
                                self.store.discard_operation_snapshot(op_id)
                                continue
                        self._append_reconciliation_required(intent, "compensation_state_unknown")
                    except Exception:
                        try:
                            self._append_reconciliation_required(intent, "compensation_recovery_failed")
                        except Exception:
                            pass
                    unresolved.append(op_id)
                    continue
                reason = "startup_reconciliation"
                if action == "stage":
                    bind_host = snapshot.get("bind_host") if snapshot else None
                    if target and self.store.generation_exists(target) and bind_host:
                        try:
                            self.store.inspect_staged_generation(target, bind_host)
                            phase = "completed"
                        except (OSError, ValueError):
                            phase = "reconciliation_required"
                            reason = "staged_generation_unverifiable"
                    elif target and self.store.staging_exists(target):
                        try:
                            self.store.discard_staged_generation(target)
                            phase = "failed"
                        except (OSError, ValueError):
                            phase = "reconciliation_required"
                            reason = "incomplete_stage_cleanup_failed"
                    elif target and not self.store.generation_exists(target):
                        phase = "failed"
                    else:
                        phase = "reconciliation_required"
                        reason = "stage_state_unknown"
                elif action in {"activate", "disable"}:
                    if snapshot is not None:
                        prior = snapshot.get("prior_manifest")
                        desired = snapshot.get("target_manifest")
                        if current == desired:
                            if action == "activate":
                                try:
                                    self.store.inspect_staged_generation(
                                        target, desired["bind_host"]
                                    )
                                    phase = "completed"
                                except (OSError, ValueError, TypeError):
                                    phase = "reconciliation_required"
                                    reason = "activate_generation_unverifiable"
                            else:
                                phase = "completed"
                        elif current == prior:
                            phase = "failed"
                        else:
                            phase = "reconciliation_required"
                            reason = f"{action}_manifest_state_unknown"
                    elif action == "activate" and (
                        (current.get("generation") if current else None) == intent.get("prior_generation")
                    ):
                        phase = "failed"
                    elif action == "disable" and (current is None or current.get("generation") is None):
                        phase = "completed"
                    elif (current.get("generation") if current else None) == intent.get("prior_generation"):
                        phase = "failed"
                    else:
                        phase = "reconciliation_required"
                        reason = f"{action}_snapshot_missing"
                elif action == "retire" and target:
                    quarantined = self.store.quarantine_exists(op_id, target)
                    present = self.store.generation_exists(target)
                    if quarantined and not present:
                        phase = "completed"
                    elif present and not quarantined:
                        phase = "failed"
                    else:
                        phase = "reconciliation_required"
                        reason = "retire_quarantine_state_unknown"
                else:
                    phase = "reconciliation_required"
                    reason = "unknown_operation_action"

                try:
                    self._append_phase(
                        operation_id=op_id,
                        action=action,
                        prior_generation=intent.get("prior_generation"),
                        target_generation=target,
                        request_fingerprint=intent["request_fingerprint"],
                        phase=phase,
                        reason_code=reason if phase != "completed" else None,
                    )
                    if phase == "completed" and action == "retire" and target:
                        self.store.purge_quarantined_generation(op_id, target)
                    if phase in {"completed", "failed"}:
                        self.store.discard_operation_snapshot(op_id)
                    if phase == "reconciliation_required":
                        unresolved.append(op_id)
                except Exception:
                    unresolved.append(op_id)
            return sorted(set(unresolved))
