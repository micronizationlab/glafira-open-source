"""Application-owned bounded admission and executor for owner task API operations."""
from __future__ import annotations

import threading
import time
from concurrent.futures import Future, ThreadPoolExecutor
from typing import Callable


class TaskApiShuttingDown(RuntimeError):
    """Raised when task work is submitted after admission has closed."""


class TaskApiCapacityError(RuntimeError):
    """Raised when a bounded task API admission limit is reached."""


class TaskApiRuntime:
    """Owns operation workers and body admission for one FastAPI app instance."""

    def __init__(
        self,
        *,
        max_workers: int = 2,
        max_in_flight: int = 4,
        max_body_reads: int = 4,
    ) -> None:
        if type(max_workers) is not int or max_workers < 1:
            raise ValueError("max_workers must be a positive integer")
        if type(max_in_flight) is not int or max_in_flight < max_workers:
            raise ValueError("max_in_flight must be at least max_workers")
        if type(max_body_reads) is not int or max_body_reads < 1:
            raise ValueError("max_body_reads must be a positive integer")
        self._executor = ThreadPoolExecutor(
            max_workers=max_workers,
            thread_name_prefix="glafira-owner-tasks",
        )
        self._slots = threading.BoundedSemaphore(max_in_flight)
        self._body_slots = threading.BoundedSemaphore(max_body_reads)
        self._condition = threading.Condition()
        self._closed = False
        self._futures: set[Future] = set()
        self._active_body_reads = 0
        self._shutdown_deadline: float | None = None

    def close_admission(self, timeout: float = 5.0) -> None:
        """Close admission, cancel queued work and start the single drain deadline."""
        if type(timeout) not in (int, float) or timeout < 0 or timeout > 60:
            raise ValueError("timeout must be between zero and 60 seconds")
        with self._condition:
            if self._shutdown_deadline is None:
                self._shutdown_deadline = time.monotonic() + float(timeout)
            self._closed = True
            pending = tuple(self._futures)
            self._condition.notify_all()
        # Cancel queued operations before Uvicorn starts waiting for requests.
        # Running operations remain alive and retain access to their resources.
        for future in pending:
            future.cancel()

    def submit(self, operation: Callable, *args, **kwargs) -> Future:
        """Admit and submit one operation, rejecting work after shutdown starts."""
        with self._condition:
            if self._closed:
                raise TaskApiShuttingDown("owner task API is shutting down")
            if not self._slots.acquire(blocking=False):
                raise TaskApiCapacityError("owner task API capacity is exhausted")

            def run_if_open():
                with self._condition:
                    if self._closed:
                        raise TaskApiShuttingDown("owner task API is shutting down")
                return operation(*args, **kwargs)

            try:
                future = self._executor.submit(run_if_open)
            except BaseException:
                self._slots.release()
                raise
            self._futures.add(future)

        def release(completed: Future) -> None:
            with self._condition:
                self._futures.discard(completed)
                self._slots.release()
                self._condition.notify_all()

        future.add_done_callback(release)
        return future

    def acquire_body(self) -> None:
        """Reserve one bounded body-read slot, counted as in-flight during drain."""
        with self._condition:
            if self._closed:
                raise TaskApiShuttingDown("owner task API is shutting down")
            if not self._body_slots.acquire(blocking=False):
                raise TaskApiCapacityError("owner task API body capacity is exhausted")
            self._active_body_reads += 1

    def release_body(self) -> None:
        with self._condition:
            if self._active_body_reads <= 0:
                raise RuntimeError("owner task API body slot released without admission")
            self._active_body_reads -= 1
            self._body_slots.release()
            self._condition.notify_all()

    @property
    def is_closed(self) -> bool:
        with self._condition:
            return self._closed

    @property
    def is_drained(self) -> bool:
        with self._condition:
            return not self._futures and self._active_body_reads == 0

    def shutdown(self, timeout: float = 5.0) -> bool:
        """Close all admission and drain operations/body reads to one deadline."""
        if type(timeout) not in (int, float) or timeout < 0 or timeout > 60:
            raise ValueError("timeout must be between zero and 60 seconds")

        self.close_admission(timeout)
        with self._condition:
            deadline = self._shutdown_deadline
            if deadline is None:
                raise RuntimeError("task API shutdown deadline was not initialized")
            while self._futures or self._active_body_reads:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    break
                self._condition.wait(remaining)
            drained = not self._futures and self._active_body_reads == 0

        # If the deadline expires, do not block the lifespan coroutine. Running
        # workers may finish later; the supervisor owns final process escalation.
        self._executor.shutdown(wait=drained, cancel_futures=True)
        return drained
