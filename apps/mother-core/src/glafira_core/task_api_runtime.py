"""Application-owned bounded executor for owner task API operations."""
from __future__ import annotations

import threading
from concurrent.futures import Future, ThreadPoolExecutor, wait
from functools import partial
from typing import Callable


class TaskApiShuttingDown(RuntimeError):
    """Raised when task work is submitted after admission has closed."""


class TaskApiCapacityError(RuntimeError):
    """Raised when the bounded task API admission limit is reached."""


class TaskApiRuntime:
    """Owns task API admission and worker threads for one FastAPI app instance."""

    def __init__(self, *, max_workers: int = 2, max_in_flight: int = 4) -> None:
        if type(max_workers) is not int or max_workers < 1:
            raise ValueError("max_workers must be a positive integer")
        if type(max_in_flight) is not int or max_in_flight < max_workers:
            raise ValueError("max_in_flight must be at least max_workers")
        self._executor = ThreadPoolExecutor(
            max_workers=max_workers,
            thread_name_prefix="glafira-owner-tasks",
        )
        self._slots = threading.BoundedSemaphore(max_in_flight)
        self._lock = threading.Lock()
        self._closed = False
        self._futures: set[Future] = set()

    def submit(self, operation: Callable, *args, **kwargs) -> Future:
        """Admit and submit one operation, rejecting work after shutdown starts."""
        with self._lock:
            if self._closed:
                raise TaskApiShuttingDown("owner task API is shutting down")
            if not self._slots.acquire(blocking=False):
                raise TaskApiCapacityError("owner task API capacity is exhausted")
            try:
                future = self._executor.submit(partial(operation, *args, **kwargs))
            except BaseException:
                self._slots.release()
                raise
            self._futures.add(future)

        def release(completed: Future) -> None:
            try:
                if not completed.cancelled():
                    completed.exception()
            finally:
                with self._lock:
                    self._futures.discard(completed)
                self._slots.release()

        future.add_done_callback(release)
        return future

    @property
    def is_closed(self) -> bool:
        with self._lock:
            return self._closed

    def shutdown(self, timeout: float = 5.0) -> bool:
        """Close admission, cancel queued work and drain running work to one deadline."""
        if type(timeout) not in (int, float) or timeout < 0 or timeout > 60:
            raise ValueError("timeout must be between zero and 60 seconds")
        with self._lock:
            self._closed = True
            pending = tuple(self._futures)

        for future in pending:
            future.cancel()

        if pending:
            _, not_done = wait(pending, timeout=float(timeout))
        else:
            not_done = set()

        # Do not block past the deadline. Running operations may finish later;
        # the caller must treat False as an incomplete shutdown and keep any
        # resources they may still use available until process termination.
        self._executor.shutdown(wait=not not_done, cancel_futures=True)
        return not not_done
