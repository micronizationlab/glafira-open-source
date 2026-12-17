"""Structured, redacted plugin audit events."""

from __future__ import annotations

import json
import logging
import re
from datetime import datetime, timezone
from typing import Callable

_LOG = logging.getLogger("glafira.plugin_host.audit")
_SAFE = re.compile(r"^[a-zA-Z0-9_.:+-]{1,96}$")


class AuditSink:
    """Emit allowlisted metadata only; never accept arguments or exception text."""

    def __init__(self, writer: Callable[[dict], None] | None = None) -> None:
        self._writer = writer or self._write_log

    @staticmethod
    def _write_log(event: dict) -> None:
        _LOG.info("%s", json.dumps(event, sort_keys=True, separators=(",", ":")))

    def record(self, *, plugin_id: str, version: str, tool: str, outcome: str, correlation_id: str) -> None:
        fields = (plugin_id, version, tool, outcome, correlation_id)
        if any(not isinstance(value, str) or not _SAFE.fullmatch(value) for value in fields):
            raise ValueError("audit metadata is invalid")
        self._writer({
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "plugin_id": plugin_id,
            "version": version,
            "tool": tool,
            "outcome": outcome,
            "correlation_id": correlation_id,
        })
