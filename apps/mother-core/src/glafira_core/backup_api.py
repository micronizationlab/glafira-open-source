"""Owner-authenticated pre-update recovery gate for Core Lite."""

from __future__ import annotations

from fastapi import APIRouter, Header, HTTPException, Request
from starlette.concurrency import run_in_threadpool

from .database import Database
from .identity_api import _require_owner_async


def create_backup_router() -> APIRouter:
    router = APIRouter()

    @router.post("/internal/backup/prepare-update")
    async def prepare_update_backup(
        request: Request,
        authorization: str | None = Header(default=None),
    ) -> dict[str, object]:
        await _require_owner_async(request, authorization)
        readiness = getattr(request.app.state, "backup_readiness", {})
        scheduler = getattr(request.app.state, "backup_scheduler", None)
        if (
            scheduler is None
            or readiness.get("key_configured") is not True
            or readiness.get("scheduler_running") is not True
        ):
            raise HTTPException(
                status_code=503,
                detail="Verified pre-update recovery is unavailable; update is blocked",
            )

        try:
            outcome = await run_in_threadpool(scheduler.create_pre_update)
            if "primary" not in outcome.verified_destinations:
                raise RuntimeError("Primary recovery archive was not verified")
            storage = await run_in_threadpool(scheduler.storage_status)
            if storage.over_limit:
                raise RuntimeError("Backup storage is over its configured limit")
            drill = await run_in_threadpool(
                scheduler.restore_drill,
                outcome.backup_id,
                readiness_check=lambda restored_path: Database(restored_path).check_ready(),
            )
            storage = await run_in_threadpool(scheduler.storage_status)
            if storage.over_limit:
                raise RuntimeError("Backup storage is over its configured limit")
        except Exception as error:
            request.app.state.backup_last_event = {
                "event_type": "pre_update_recovery_blocked",
                "code": "verified_recovery_point_unavailable",
            }
            raise HTTPException(
                status_code=503,
                detail="A verified pre-update recovery point could not be prepared; update is blocked",
            ) from error

        return {
            "status": "ready",
            "backup_id": outcome.backup_id,
            "created_at": outcome.created_at,
            "restore_report_id": drill.report_id,
            "verified": True,
            "restore_verified": True,
            "schema_version": drill.schema_version,
            "archive_size_bytes": drill.archive_size_bytes,
            "restored_size_bytes": drill.restored_size_bytes,
            "restore_duration_ms": drill.restore_duration_ms,
            "rpo_seconds": drill.rpo_seconds,
            "rto_seconds": drill.rto_seconds,
        }

    return router
