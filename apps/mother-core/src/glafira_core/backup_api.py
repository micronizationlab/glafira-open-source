"""Local owner-authenticated pre-update, restore-drill and staged-generation endpoints."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Header, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field

from .backup_update import (
    BackupUpdateError,
    find_verified_backup,
    load_recovery_metrics,
    persist_recovery_metrics,
    run_restore_drill,
    stage_verified_backup_generation,
)
from .read_api import _authorize_owner

router = APIRouter()


class RestoreDrillRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    backup_id: str = Field(min_length=32, max_length=32, pattern=r"^[0-9a-f]{32}$")


class StageRestoreGenerationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    backup_id: str = Field(min_length=32, max_length=32, pattern=r"^[0-9a-f]{32}$")


def _authorize(request: Request, authorization: str | None) -> None:
    database = request.app.state.database
    with database.connection() as connection:
        _authorize_owner(connection, request, authorization)


def _backup_components(request: Request) -> tuple[Any, Any, Any]:
    app_state = request.app.state
    scheduler = getattr(app_state, "backup_scheduler", None)
    key_store = getattr(app_state, "backup_key_store", None)
    data_dir = getattr(app_state, "data_dir", None)
    if scheduler is None or key_store is None or data_dir is None:
        raise HTTPException(
            status_code=503,
            detail={"update_allowed": False, "code": "backup_not_ready"},
        )
    return scheduler, key_store, data_dir


def _readiness_state(request: Request) -> dict[str, Any]:
    value = getattr(request.app.state, "backup_readiness", {})
    if not isinstance(value, dict):
        return {"status": "unavailable", "key_configured": False, "scheduler_running": False}
    allowed = {"status", "key_configured", "rotation_pending", "scheduler_running"}
    return {key: value[key] for key in allowed if key in value}


def _set_no_store(response: Response) -> None:
    response.headers["Cache-Control"] = "no-store"


@router.get("/owner/v1/backup/status")
def backup_status(
    request: Request,
    response: Response,
    authorization: str | None = Header(default=None),
) -> dict[str, Any]:
    _authorize(request, authorization)
    _set_no_store(response)
    try:
        records = load_recovery_metrics(request.app.state.data_dir)
        metrics_status = "available"
    except BackupUpdateError:
        records = []
        metrics_status = "unavailable"
    readiness = _readiness_state(request)
    return {
        "readiness": readiness,
        "metrics_status": metrics_status,
        "last_recovery": records[-1] if records else None,
        "recovery_record_count": len(records),
        "update_allowed": False,
    }


@router.post("/owner/v1/backup/pre-update")
def prepare_pre_update(
    request: Request,
    response: Response,
    authorization: str | None = Header(default=None),
) -> dict[str, Any]:
    _authorize(request, authorization)
    _set_no_store(response)
    scheduler, key_store, data_dir = _backup_components(request)
    recovery_key: str | None = None
    try:
        outcome = scheduler.create_pre_update()
        manifest, archive = find_verified_backup(scheduler, outcome.backup_id)
        if manifest.get("kind") != "pre_update":
            raise BackupUpdateError("pre_update_snapshot_kind_invalid")
        recovery_key = key_store.load_current_key()
        if not isinstance(recovery_key, str) or not recovery_key:
            raise BackupUpdateError("recovery_key_unavailable")
        result = run_restore_drill(
            archive_path=archive,
            backup_id=outcome.backup_id,
            kind="pre_update",
            created_at=outcome.created_at,
            recovery_key=recovery_key,
            data_dir=data_dir,
        )
        persist_recovery_metrics(data_dir, result)
        return {"update_allowed": True, **result.to_dict()}
    except FileNotFoundError as error:
        raise HTTPException(
            status_code=503,
            detail={"update_allowed": False, "code": "verified_backup_missing"},
        ) from error
    except BackupUpdateError as error:
        raise HTTPException(
            status_code=503,
            detail={"update_allowed": False, "code": error.code},
        ) from error
    except RuntimeError as error:
        code = "backup_busy" if "already running" in str(error).lower() else "backup_gate_failed"
        raise HTTPException(
            status_code=409 if code == "backup_busy" else 503,
            detail={"update_allowed": False, "code": code},
        ) from error
    except Exception as error:
        raise HTTPException(
            status_code=503,
            detail={"update_allowed": False, "code": "backup_gate_failed"},
        ) from error
    finally:
        recovery_key = None


@router.post("/owner/v1/backup/restore-drill")
def restore_drill(
    payload: RestoreDrillRequest,
    request: Request,
    response: Response,
    authorization: str | None = Header(default=None),
) -> dict[str, Any]:
    _authorize(request, authorization)
    _set_no_store(response)
    scheduler, key_store, data_dir = _backup_components(request)
    recovery_key: str | None = None
    try:
        manifest, archive = find_verified_backup(scheduler, payload.backup_id)
        recovery_key = key_store.load_current_key()
        if not isinstance(recovery_key, str) or not recovery_key:
            raise BackupUpdateError("recovery_key_unavailable")
        result = run_restore_drill(
            archive_path=archive,
            backup_id=payload.backup_id,
            kind=str(manifest["kind"]),
            created_at=str(manifest["created_at"]),
            recovery_key=recovery_key,
            data_dir=data_dir,
        )
        persist_recovery_metrics(data_dir, result)
        return result.to_dict()
    except FileNotFoundError as error:
        raise HTTPException(
            status_code=404, detail={"code": "verified_backup_not_found"}
        ) from error
    except BackupUpdateError as error:
        raise HTTPException(
            status_code=503, detail={"code": error.code}
        ) from error
    except Exception as error:
        raise HTTPException(
            status_code=503, detail={"code": "restore_drill_failed"}
        ) from error
    finally:
        recovery_key = None


@router.post("/owner/v1/backup/stage-restore")
def stage_restore_generation(
    payload: StageRestoreGenerationRequest,
    request: Request,
    response: Response,
    authorization: str | None = Header(default=None),
) -> dict[str, Any]:
    """Stage a verified pre-update archive without mutating the active Core data."""
    _authorize(request, authorization)
    _set_no_store(response)
    scheduler, key_store, data_dir = _backup_components(request)
    recovery_key: str | None = None
    try:
        manifest, _archive = find_verified_backup(scheduler, payload.backup_id)
        if manifest.get("kind") != "pre_update" or manifest.get("verified") is not True:
            raise BackupUpdateError("pre_update_snapshot_not_verified")
        recovery_key = key_store.load_current_key()
        if not isinstance(recovery_key, str) or not recovery_key:
            raise BackupUpdateError("recovery_key_unavailable")
        return stage_verified_backup_generation(
            scheduler=scheduler,
            backup_id=payload.backup_id,
            recovery_key=recovery_key,
            data_dir=data_dir,
        )
    except FileNotFoundError as error:
        raise HTTPException(
            status_code=404,
            detail={"code": "verified_backup_not_found"},
        ) from error
    except BackupUpdateError as error:
        status_code = 409 if error.code == "backup_busy" else 503
        raise HTTPException(
            status_code=status_code,
            detail={"code": error.code},
        ) from error
    except Exception as error:
        raise HTTPException(
            status_code=503,
            detail={"code": "staged_restore_failed"},
        ) from error
    finally:
        recovery_key = None
