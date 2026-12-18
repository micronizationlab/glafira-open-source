"""Bounded in-process workers over the existing durable TaskRepository.

The runtime never evaluates task payloads as code, starts subprocesses, loads plugins,
or creates a second queue. Production starts with an empty handler registry and is
therefore disabled until a separately reviewed task-handler contract is registered.
"""

from __future__ import annotations

import copy
import logging
import re
import threading
import time
import uuid
from dataclasses import dataclass
from types import MappingProxyType
from typing import Any, Callable, Mapping

from .tasks import (
    Claimed,
    EffectState,
    TaskConflict,
    TaskEffect,
    TaskLeaseLost,
    TaskRepository,
    TaskStatus,
)

logger = logging.getLogger(__name__)

_TASK_TYPE = re.compile(r"^[a-z][a-z0-9_.-]{0,63}$")
_EFFECT_TYPE = re.compile(r"^[a-z][a-z0-9_.-]{0,95}$")
_FAILURE_CODE = re.compile(r"^[a-z0-9][a-z0-9_.-]{0,63}$")
_UNRESOLVED_EFFECT_STATES = frozenset(
    {EffectState.IN_FLIGHT, EffectState.OUTCOME_UNKNOWN, EffectState.NOT_COMMITTED}
)

MAX_WORKERS = 4
MAX_REGISTERED_TASK_TYPES = 32
MAX_HANDLER_RUNTIME_SECONDS = 900.0
MAX_LEASE_DURATION_SECONDS = 3600.0
DEFAULT_SHUTDOWN_DRAIN_SECONDS = 5.0


class TaskCancelled(Exception):
    """Raised by a cooperative handler after an owner cancellation or shutdown signal."""


class RetryableTaskError(Exception):
    """Leave the current lease to expire; TaskRepository applies retry/backoff on recovery."""


class PermanentTaskError(Exception):
    """A terminal handler failure with a bounded, non-secret machine-readable code."""

    def __init__(self, failure_code: str) -> None:
        if not isinstance(failure_code, str) or not _FAILURE_CODE.fullmatch(failure_code):
            raise ValueError("failure_code must be a bounded machine-readable identifier")
        super().__init__(failure_code)
        self.failure_code = failure_code


@dataclass(frozen=True, slots=True)
class TaskHandlerSpec:
    """A fixed in-process handler declaration; never constructed from task payload data."""

    task_type: str
    handler: Callable[["TaskContext"], None]
    max_runtime_seconds: float = 300.0
    reconcilable_effect_types: frozenset[str] = frozenset()
    external_egress: bool = False
    external_effects: bool = False

    def __post_init__(self) -> None:
        if not isinstance(self.task_type, str) or not _TASK_TYPE.fullmatch(self.task_type):
            raise ValueError("task_type must be a bounded lowercase identifier")
        if not callable(self.handler):
            raise ValueError("handler must be callable")
        if self.external_egress or self.external_effects:
            raise ValueError(
                "external egress/effects require a separate owner-approved task contract"
            )
        if (
            isinstance(self.max_runtime_seconds, bool)
            or not isinstance(self.max_runtime_seconds, (int, float))
            or not 1.0 <= float(self.max_runtime_seconds) <= MAX_HANDLER_RUNTIME_SECONDS
        ):
            raise ValueError("max_runtime_seconds must be between 1 and 900")
        if not isinstance(self.reconcilable_effect_types, (set, frozenset, tuple)):
            raise ValueError("reconcilable_effect_types must be a finite collection")
        normalized = frozenset(self.reconcilable_effect_types)
        if any(not isinstance(item, str) or not _EFFECT_TYPE.fullmatch(item) for item in normalized):
            raise ValueError("effect types must be bounded lowercase identifiers")
        object.__setattr__(self, "reconcilable_effect_types", normalized)


class TaskContext:
    """Narrow, lease-bound handler context; the raw lease token is never exposed."""

    def __init__(
        self,
        repository: TaskRepository,
        claim: Claimed,
        task_type: str,
        payload: Mapping[str, Any],
        checkpoint: Mapping[str, Any] | None,
        checkpoint_revision: int,
        reconcilable_effect_types: frozenset[str],
        cancellation_event: threading.Event,
    ) -> None:
        self.task_id = claim.task_id
        self.task_type = task_type
        self.attempt = claim.attempt
        self.payload = MappingProxyType(copy.deepcopy(dict(payload)))
        self.checkpoint = (
            MappingProxyType(copy.deepcopy(dict(checkpoint))) if checkpoint is not None else None
        )
        self._repository = repository
        self._lease_token = claim.lease_token
        self._checkpoint_revision = checkpoint_revision
        self._checkpoint_lock = threading.Lock()
        self._reconcilable_effect_types = reconcilable_effect_types
        self._cancellation_event = cancellation_event

    @property
    def cancellation_requested(self) -> bool:
        return self._cancellation_event.is_set()

    def raise_if_cancelled(self) -> None:
        if self._cancellation_event.is_set():
            raise TaskCancelled()
        try:
            if self._repository.cancellation_requested(
                task_id=self.task_id, lease_token=self._lease_token
            ):
                self._cancellation_event.set()
                raise TaskCancelled()
        except TaskLeaseLost:
            self._cancellation_event.set()
            raise TaskCancelled() from None

    def save_checkpoint(self, checkpoint: Mapping[str, Any]) -> str:
        """Persist a bounded resumable checkpoint under the current lease."""
        with self._checkpoint_lock:
            revision = self._checkpoint_revision + 1
            digest = self._repository.save_checkpoint(
                task_id=self.task_id,
                lease_token=self._lease_token,
                checkpoint=checkpoint,
                revision=revision,
            )
            self._checkpoint_revision = revision
            return digest

    def effects(self) -> tuple[TaskEffect, ...]:
        """Read the task's durable effect journal without exposing the lease token."""
        return self._repository.effects(self.task_id)

    def reconcile_effect(
        self,
        *,
        effect_id: str,
        outcome: EffectState,
        evidence: str,
        provider_reference: str | None = None,
    ) -> TaskEffect:
        """Resolve only an explicitly allowlisted effect type using existing repository logic."""
        effect = next((item for item in self.effects() if item.effect_id == effect_id), None)
        if effect is None:
            raise TaskConflict("effect is missing")
        if effect.effect_type not in self._reconcilable_effect_types:
            raise TaskConflict("handler is not authorized to reconcile this effect type")
        return self._repository.reconcile_effect(
            task_id=self.task_id,
            lease_token=self._lease_token,
            effect_id=effect_id,
            outcome=outcome,
            evidence=evidence,
            provider_reference=provider_reference,
        )


class TaskWorkerRuntime:
    """A small bounded worker pool that consumes only statically registered task types."""

    def __init__(
        self,
        repository: TaskRepository,
        *,
        handlers: Mapping[str, TaskHandlerSpec] | None = None,
        max_workers: int = 1,
        lease_duration_seconds: float = 30.0,
        heartbeat_interval_seconds: float = 5.0,
        cancellation_grace_seconds: float = 5.0,
    ) -> None:
        if isinstance(max_workers, bool) or not isinstance(max_workers, int) or not 1 <= max_workers <= MAX_WORKERS:
            raise ValueError(f"max_workers must be between 1 and {MAX_WORKERS}")
        if (
            isinstance(lease_duration_seconds, bool)
            or not isinstance(lease_duration_seconds, (int, float))
            or not 5.0 <= float(lease_duration_seconds) <= MAX_LEASE_DURATION_SECONDS
        ):
            raise ValueError("lease_duration_seconds must be between 5 and 3600")
        if (
            isinstance(heartbeat_interval_seconds, bool)
            or not isinstance(heartbeat_interval_seconds, (int, float))
            or not 0.1 <= float(heartbeat_interval_seconds) < float(lease_duration_seconds) / 2
        ):
            raise ValueError("heartbeat_interval_seconds must be positive and less than half the lease")
        if (
            isinstance(cancellation_grace_seconds, bool)
            or not isinstance(cancellation_grace_seconds, (int, float))
            or not 0.0 <= float(cancellation_grace_seconds) <= 30.0
        ):
            raise ValueError("cancellation_grace_seconds must be between 0 and 30")

        registry = dict(handlers or {})
        if len(registry) > MAX_REGISTERED_TASK_TYPES:
            raise ValueError("handler registry exceeds the task-type limit")
        for task_type, spec in registry.items():
            if not isinstance(spec, TaskHandlerSpec) or task_type != spec.task_type:
                raise ValueError("handler registry keys must match TaskHandlerSpec.task_type")

        self._repository = repository
        self._handlers = MappingProxyType(registry)
        self._max_workers = max_workers
        self._lease_duration = float(lease_duration_seconds)
        self._heartbeat_interval = float(heartbeat_interval_seconds)
        self._cancellation_grace = float(cancellation_grace_seconds)
        self._stop_event = threading.Event()
        self._force_stop_heartbeats = threading.Event()
        self._state_lock = threading.Lock()
        self._active_lock = threading.Lock()
        self._active: dict[str, threading.Event] = {}
        self._blocked_effects: set[str] = set()
        self._threads: list[threading.Thread] = []
        self._guard_lock = threading.Lock()
        self._guard_threads: set[threading.Thread] = set()
        self._state = "not_started" if registry else "disabled_no_handlers"
        self._last_error_code: str | None = None
        self._shutdown_drained: bool | None = None

    def start(self) -> None:
        with self._state_lock:
            if self._state == "disabled_no_handlers":
                return
            if self._state != "not_started":
                raise RuntimeError("task worker runtime is single-use")
            self._state = "running"
            for index in range(self._max_workers):
                thread = threading.Thread(
                    target=self._worker_loop,
                    args=(index,),
                    name=f"glafira-task-worker-{index + 1}",
                    daemon=True,
                )
                self._threads.append(thread)
                thread.start()

    def shutdown(self, timeout_seconds: float = DEFAULT_SHUTDOWN_DRAIN_SECONDS) -> bool:
        if (
            isinstance(timeout_seconds, bool)
            or not isinstance(timeout_seconds, (int, float))
            or not 0.0 <= float(timeout_seconds) <= 30.0
        ):
            raise ValueError("timeout_seconds must be between 0 and 30")
        self._stop_event.set()
        with self._active_lock:
            for cancellation_event in self._active.values():
                cancellation_event.set()

        deadline = time.monotonic() + float(timeout_seconds)
        for thread in self._threads:
            thread.join(max(0.0, deadline - time.monotonic()))
        workers_drained = all(not thread.is_alive() for thread in self._threads)
        if not workers_drained:
            # Do not kill Python threads. Stop renewing leases so abandoned work
            # becomes recoverable through TaskRepository's normal expiry path.
            self._force_stop_heartbeats.set()

        # Lease guards own short-lived SQLite operations independently of their
        # worker thread. Track and join them too, otherwise a guard can retain a
        # database handle after the worker has exited and teardown has begun.
        with self._guard_lock:
            guards = tuple(self._guard_threads)
        for guard in guards:
            guard.join(max(0.0, deadline - time.monotonic()))
        with self._guard_lock:
            guards_drained = not any(guard.is_alive() for guard in self._guard_threads)
        if not guards_drained:
            self._force_stop_heartbeats.set()
            with self._guard_lock:
                remaining_guards = tuple(self._guard_threads)
            for guard in remaining_guards:
                guard.join(max(0.0, deadline - time.monotonic()))
            with self._guard_lock:
                guards_drained = not any(guard.is_alive() for guard in self._guard_threads)

        drained = workers_drained and guards_drained
        with self._state_lock:
            self._shutdown_drained = drained
            self._state = "stopped" if drained else "shutdown_incomplete"
        return drained

    def diagnostics(self) -> dict[str, Any]:
        with self._state_lock, self._active_lock:
            return {
                "status": self._state,
                "registered_task_types": sorted(self._handlers),
                "worker_limit": self._max_workers,
                "workers_started": len(self._threads),
                "active_task_count": len(self._active),
                "blocked_effect_reconciliation_count": len(self._blocked_effects),
                "last_error_code": self._last_error_code,
                "shutdown_drained": self._shutdown_drained,
            }

    def _record_error(self, code: str) -> None:
        with self._state_lock:
            self._last_error_code = code

    def _worker_loop(self, index: int) -> None:
        worker_id = f"core-lite-{uuid.uuid4().hex[:16]}-{index + 1}"
        allowed_types = tuple(self._handlers)
        while not self._stop_event.is_set():
            try:
                claim = self._repository.claim(
                    worker_id=worker_id,
                    lease_duration_seconds=self._lease_duration,
                    allowed_task_types=allowed_types,
                )
            except Exception:
                self._record_error("worker.claim_failed")
                self._stop_event.wait(0.5)
                continue
            if not isinstance(claim, Claimed):
                delay = min(2.0, max(0.05, float(getattr(claim, "retry_after", 1.0))))
                self._stop_event.wait(delay)
                continue
            self._execute_claim(claim)

    def _execute_claim(self, claim: Claimed) -> None:
        try:
            record = self._repository.get(claim.task_id)
        except Exception:
            self._record_error("worker.task_read_failed")
            return
        spec = self._handlers.get(record.task_type)
        if spec is None:
            # The claim filter should make this unreachable; never execute unknown work.
            self._record_error("worker.unsupported_task_type")
            return

        cancellation_event = threading.Event()
        task_done = threading.Event()
        lease_lost = threading.Event()
        timed_out = threading.Event()
        abandoned = threading.Event()
        with self._active_lock:
            self._active[claim.task_id] = cancellation_event

        context = TaskContext(
            self._repository,
            claim,
            record.task_type,
            record.payload,
            claim.checkpoint,
            claim.checkpoint_revision,
            spec.reconcilable_effect_types,
            cancellation_event,
        )
        def run_guard() -> None:
            try:
                self._lease_guard(
                    claim, spec, task_done, cancellation_event, lease_lost, timed_out, abandoned
                )
            finally:
                with self._guard_lock:
                    self._guard_threads.discard(threading.current_thread())

        guard = threading.Thread(
            target=run_guard,
            name="glafira-task-lease-guard",
            daemon=True,
        )
        with self._guard_lock:
            self._guard_threads.add(guard)
        try:
            guard.start()
        except BaseException:
            with self._guard_lock:
                self._guard_threads.discard(guard)
            raise
        try:
            unresolved = self._unresolved_effects(claim.task_id)
            if record.status is TaskStatus.CANCEL_REQUESTED:
                cancellation_event.set()
                if not unresolved:
                    self._finish_cancellation_or_wait(
                        claim, cancellation_event, lease_lost, timed_out, abandoned
                    )
                    return
                if not all(
                    effect.effect_type in spec.reconcilable_effect_types for effect in unresolved
                ):
                    self._wait_for_effect_resolution(
                        claim, cancellation_event, lease_lost, timed_out, abandoned
                    )
                    return
                # A handler with an explicit effect-type allowlist may reconcile
                # existing outcomes before cancellation is acknowledged. It must
                # not start new effects; TaskContext exposes no effect-creation API.
            elif unresolved and not all(
                effect.effect_type in spec.reconcilable_effect_types for effect in unresolved
            ):
                if not self._wait_for_effect_resolution(
                    claim, cancellation_event, lease_lost, timed_out, abandoned
                ):
                    return

            try:
                spec.handler(context)
            except TaskCancelled:
                if lease_lost.is_set() or abandoned.is_set():
                    return
                self._finish_cancellation_or_wait(
                    claim, cancellation_event, lease_lost, timed_out, abandoned
                )
                return
            except RetryableTaskError:
                # An owner cancellation takes precedence once the handler has stopped.
                if self._owner_cancellation_requested(claim, lease_lost):
                    self._finish_cancellation_or_wait(
                        claim, cancellation_event, lease_lost, timed_out, abandoned
                    )
                    return
                # Preserve the running lease until expiry. TaskRepository performs
                # recovery/backoff and converts any IN_FLIGHT effect to OUTCOME_UNKNOWN.
                return
            except PermanentTaskError as error:
                if lease_lost.is_set() or abandoned.is_set():
                    return
                if timed_out.is_set():
                    self._finish_cancellation_or_wait(
                        claim, cancellation_event, lease_lost, timed_out, abandoned
                    )
                    return
                self._finish_failure_or_wait(
                    claim, error.failure_code, cancellation_event, lease_lost, timed_out, abandoned
                )
                return
            except TaskLeaseLost:
                lease_lost.set()
                cancellation_event.set()
                return
            except Exception:
                if lease_lost.is_set() or abandoned.is_set():
                    return
                if timed_out.is_set():
                    self._finish_cancellation_or_wait(
                        claim, cancellation_event, lease_lost, timed_out, abandoned
                    )
                    return
                self._finish_failure_or_wait(
                    claim, "worker.handler_failed", cancellation_event,
                    lease_lost, timed_out, abandoned
                )
                return

            if lease_lost.is_set() or abandoned.is_set():
                return
            if self._owner_cancellation_requested(claim, lease_lost):
                self._finish_cancellation_or_wait(
                    claim, cancellation_event, lease_lost, timed_out, abandoned
                )
                return
            if timed_out.is_set():
                return
            self._finish_success_or_wait(
                claim, cancellation_event, lease_lost, timed_out, abandoned
            )
        finally:
            task_done.set()
            guard.join(timeout=max(0.1, self._heartbeat_interval * 2))
            with self._active_lock:
                self._active.pop(claim.task_id, None)
                self._blocked_effects.discard(claim.task_id)

    def _lease_guard(
        self,
        claim: Claimed,
        spec: TaskHandlerSpec,
        task_done: threading.Event,
        cancellation_event: threading.Event,
        lease_lost: threading.Event,
        timed_out: threading.Event,
        abandoned: threading.Event,
    ) -> None:
        started = time.monotonic()
        while not task_done.wait(self._heartbeat_interval):
            elapsed = time.monotonic() - started
            if self._force_stop_heartbeats.is_set():
                abandoned.set()
                return
            if elapsed >= spec.max_runtime_seconds:
                timed_out.set()
                cancellation_event.set()
            if timed_out.is_set() and elapsed >= spec.max_runtime_seconds + self._cancellation_grace:
                abandoned.set()
                return
            try:
                self._repository.heartbeat(
                    task_id=claim.task_id,
                    lease_token=claim.lease_token,
                    lease_duration_seconds=self._lease_duration,
                )
                if self._owner_cancellation_requested(claim, lease_lost):
                    cancellation_event.set()
            except TaskLeaseLost:
                lease_lost.set()
                cancellation_event.set()
                return
            except Exception:
                self._record_error("worker.heartbeat_failed")
                lease_lost.set()
                cancellation_event.set()
                return

    def _owner_cancellation_requested(self, claim: Claimed, lease_lost: threading.Event) -> bool:
        try:
            return self._repository.cancellation_requested(
                task_id=claim.task_id, lease_token=claim.lease_token
            )
        except TaskLeaseLost:
            lease_lost.set()
            return False
        except Exception:
            self._record_error("worker.cancellation_check_failed")
            return False

    def _unresolved_effects(self, task_id: str) -> tuple[TaskEffect, ...]:
        return tuple(
            effect for effect in self._repository.effects(task_id)
            if effect.status in _UNRESOLVED_EFFECT_STATES
        )

    def _wait_for_effect_resolution(
        self,
        claim: Claimed,
        cancellation_event: threading.Event,
        lease_lost: threading.Event,
        timed_out: threading.Event,
        abandoned: threading.Event,
    ) -> bool:
        with self._active_lock:
            self._blocked_effects.add(claim.task_id)
        while (
            not self._stop_event.is_set()
            and not self._force_stop_heartbeats.is_set()
            and not lease_lost.is_set()
            and not timed_out.is_set()
            and not abandoned.is_set()
        ):
            if not self._unresolved_effects(claim.task_id):
                with self._active_lock:
                    self._blocked_effects.discard(claim.task_id)
                return True
            if cancellation_event.is_set() and self._owner_cancellation_requested(claim, lease_lost):
                try:
                    self._repository.acknowledge_cancellation(
                        task_id=claim.task_id, lease_token=claim.lease_token
                    )
                    return False
                except TaskConflict:
                    pass
                except TaskLeaseLost:
                    lease_lost.set()
                    return False
            time.sleep(0.1)
        return False

    def _finish_success_or_wait(
        self,
        claim: Claimed,
        cancellation_event: threading.Event,
        lease_lost: threading.Event,
        timed_out: threading.Event,
        abandoned: threading.Event,
    ) -> None:
        try:
            self._repository.complete(task_id=claim.task_id, lease_token=claim.lease_token)
        except TaskConflict:
            if self._wait_for_effect_resolution(
                claim, cancellation_event, lease_lost, timed_out, abandoned
            ):
                if not lease_lost.is_set() and not timed_out.is_set() and not abandoned.is_set():
                    try:
                        if self._owner_cancellation_requested(claim, lease_lost):
                            self._repository.acknowledge_cancellation(
                                task_id=claim.task_id, lease_token=claim.lease_token
                            )
                        else:
                            self._repository.complete(
                                task_id=claim.task_id, lease_token=claim.lease_token
                            )
                    except (TaskConflict, TaskLeaseLost):
                        self._record_error("worker.effect_reconciliation_incomplete")
        except TaskLeaseLost:
            lease_lost.set()

    def _finish_failure_or_wait(
        self,
        claim: Claimed,
        failure_code: str,
        cancellation_event: threading.Event,
        lease_lost: threading.Event,
        timed_out: threading.Event,
        abandoned: threading.Event,
    ) -> None:
        if self._owner_cancellation_requested(claim, lease_lost):
            self._finish_cancellation_or_wait(
                claim, cancellation_event, lease_lost, timed_out, abandoned
            )
            return
        try:
            self._repository.fail(
                task_id=claim.task_id,
                lease_token=claim.lease_token,
                failure_code=failure_code,
            )
        except TaskConflict:
            if self._wait_for_effect_resolution(
                claim, cancellation_event, lease_lost, timed_out, abandoned
            ):
                if not lease_lost.is_set() and not timed_out.is_set() and not abandoned.is_set():
                    try:
                        if self._owner_cancellation_requested(claim, lease_lost):
                            self._repository.acknowledge_cancellation(
                                task_id=claim.task_id, lease_token=claim.lease_token
                            )
                        else:
                            self._repository.fail(
                                task_id=claim.task_id,
                                lease_token=claim.lease_token,
                                failure_code=failure_code,
                            )
                    except (TaskConflict, TaskLeaseLost):
                        self._record_error("worker.effect_reconciliation_incomplete")
        except TaskLeaseLost:
            lease_lost.set()

    def _finish_cancellation_or_wait(
        self,
        claim: Claimed,
        cancellation_event: threading.Event,
        lease_lost: threading.Event,
        timed_out: threading.Event,
        abandoned: threading.Event,
    ) -> None:
        if not self._owner_cancellation_requested(claim, lease_lost):
            # Shutdown or handler timeout is not an owner cancellation. Leave the
            # lease to expire so the repository can recover it safely.
            return
        try:
            self._repository.acknowledge_cancellation(
                task_id=claim.task_id, lease_token=claim.lease_token
            )
        except TaskConflict:
            self._wait_for_effect_resolution(
                claim, cancellation_event, lease_lost, timed_out, abandoned
            )
            if not lease_lost.is_set() and not timed_out.is_set() and not abandoned.is_set():
                try:
                    self._repository.acknowledge_cancellation(
                        task_id=claim.task_id, lease_token=claim.lease_token
                    )
                except (TaskConflict, TaskLeaseLost):
                    self._record_error("worker.cancellation_reconciliation_incomplete")
        except TaskLeaseLost:
            lease_lost.set()
