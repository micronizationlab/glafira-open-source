"""Pure, non-destructive retention planning for Core Lite snapshots.

This module proposes candidates only. It never inspects or mutates the filesystem.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence


DEFAULT_AUTOMATIC_RETENTION = 14
DEFAULT_MANUAL_RETENTION = 5
MAX_AUTOMATIC_RETENTION = 3650


@dataclass(frozen=True, slots=True)
class SnapshotRecord:
    """Metadata required to make a deterministic retention decision."""

    snapshot_id: str
    created_at_epoch_seconds: int
    kind: str
    verified: bool
    size_bytes: int


@dataclass(frozen=True, slots=True)
class RetentionPlan:
    """Proposed retention actions; no filesystem operation is performed."""

    automatic_delete_candidate_ids: tuple[str, ...]
    manual_review_candidate_ids: tuple[str, ...]
    protected_recovery_point_id: str | None
    warnings: tuple[str, ...]


def plan_snapshot_retention(
    snapshots: Sequence[SnapshotRecord],
    *,
    automatic_limit: int = DEFAULT_AUTOMATIC_RETENTION,
    manual_limit: int = DEFAULT_MANUAL_RETENTION,
) -> RetentionPlan:
    """Plan snapshot retention without deleting or modifying any snapshot.

    Automatic snapshots beyond the configured limit are proposed oldest-first.
    Excess manual snapshots are only surfaced for explicit owner review. The
    newest verified snapshot is always protected, even when that means keeping
    more than the configured count. If no verified recovery point exists, the
    planner fails closed and proposes no candidates.
    """
    _validate_limits(automatic_limit, manual_limit)
    records = tuple(snapshots)
    _validate_snapshots(records)

    verified = tuple(record for record in records if record.verified)
    if not verified:
        return RetentionPlan((), (), None, ("no_verified_recovery_point",))

    # Keep the same tie-break order as the per-kind retention lists so a
    # protected recovery point cannot fall beyond the cutoff on equal times.
    protected = min(
        verified,
        key=lambda record: (-record.created_at_epoch_seconds, record.snapshot_id),
    )
    automatic = sorted(
        (record for record in records if record.kind == "automatic"),
        key=lambda record: (-record.created_at_epoch_seconds, record.snapshot_id),
    )
    manual = sorted(
        (record for record in records if record.kind == "manual"),
        key=lambda record: (-record.created_at_epoch_seconds, record.snapshot_id),
    )

    automatic_excess = automatic[automatic_limit:]
    manual_excess = manual[manual_limit:]
    automatic_candidates = tuple(
        record.snapshot_id
        for record in sorted(
            (r for r in automatic_excess if r.snapshot_id != protected.snapshot_id),
            key=lambda record: (record.created_at_epoch_seconds, record.snapshot_id),
        )
    )
    manual_candidates = tuple(
        record.snapshot_id
        for record in sorted(
            (r for r in manual_excess if r.snapshot_id != protected.snapshot_id),
            key=lambda record: (record.created_at_epoch_seconds, record.snapshot_id),
        )
    )

    warnings: list[str] = []
    if manual_candidates:
        warnings.append("manual_snapshots_require_owner_confirmation")
    if protected.snapshot_id in (
        {record.snapshot_id for record in automatic_excess}
        | {record.snapshot_id for record in manual_excess}
    ):
        warnings.append("retention_limit_exceeded_to_preserve_recovery_point")

    return RetentionPlan(
        automatic_candidates,
        manual_candidates,
        protected.snapshot_id,
        tuple(warnings),
    )


def _validate_limits(automatic_limit: int, manual_limit: int) -> None:
    if type(automatic_limit) is not int or not 1 <= automatic_limit <= MAX_AUTOMATIC_RETENTION:
        raise ValueError("automatic_limit must be an integer between 1 and 3650")
    if type(manual_limit) is not int or not 3 <= manual_limit <= DEFAULT_MANUAL_RETENTION:
        raise ValueError("manual_limit must be an integer between 3 and 5")


def _validate_snapshots(snapshots: tuple[SnapshotRecord, ...]) -> None:
    seen_ids: set[str] = set()
    for record in snapshots:
        if not isinstance(record, SnapshotRecord):
            raise TypeError("snapshots must contain only SnapshotRecord values")
        if not isinstance(record.snapshot_id, str) or not record.snapshot_id.strip():
            raise ValueError("snapshot_id must be a non-empty string")
        if record.snapshot_id in seen_ids:
            raise ValueError("snapshot IDs must be unique")
        seen_ids.add(record.snapshot_id)
        if type(record.created_at_epoch_seconds) is not int or record.created_at_epoch_seconds < 0:
            raise ValueError("snapshot timestamps must be non-negative integers")
        if not isinstance(record.kind, str) or record.kind not in {"automatic", "manual"}:
            raise ValueError("snapshot kind must be 'automatic' or 'manual'")
        if type(record.verified) is not bool:
            raise ValueError("snapshot verified flag must be a boolean")
        if type(record.size_bytes) is not int or record.size_bytes < 0:
            raise ValueError("snapshot sizes must be non-negative integers")
