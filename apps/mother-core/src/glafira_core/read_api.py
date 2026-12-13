"""Owner-authorized, allowlisted reads of Stage 1 shared projects and tasks."""
from __future__ import annotations

import base64
import json
import os
import re
import shutil
import sqlite3
import stat
import threading
import uuid
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi import APIRouter, Header, HTTPException, Query, Request, Response

from .identity import IdentityStore

_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")
_CURSOR_LIMIT = 512
_CHANGE_CURSOR_VERSION = 2
_FEED_GENERATION_RE = re.compile(r"^[0-9a-f]{32}$")
_MAX_CHANGE_PAGE_SIZE = 500
_MAX_SNAPSHOT_RECORDS = 5_000
_MAX_SNAPSHOT_PAYLOAD_BYTES = 4 * 1024 * 1024
_MAX_SNAPSHOT_PAGE_SIZE = 500
_SNAPSHOT_TTL = timedelta(minutes=30)
_MAX_RETAINED_SNAPSHOTS = 2
_SNAPSHOT_TOKEN_RE = re.compile(r"^[0-9a-f]{32}$")
_SNAPSHOT_CURSOR_VERSION = 1
_PROJECT_FIELDS = frozenset({"name", "description"})
_TASK_FIELDS = frozenset({"title", "description", "project_id", "status", "due_at", "labels"})


def _bearer(authorization: str | None) -> str:
    if not isinstance(authorization, str):
        raise HTTPException(status_code=401, detail="Authentication required")
    scheme, separator, token = authorization.partition(" ")
    if not separator or scheme.lower() != "bearer" or not token or " " in token:
        raise HTTPException(status_code=401, detail="Authentication required")
    return token


def _authorize(connection: sqlite3.Connection, request: Request, authorization: str | None) -> dict:
    token = _bearer(authorization)
    identity = IdentityStore(request.app.state.database)
    session = identity.get_device_session_in_connection(connection, token)
    if session is None:
        raise HTTPException(status_code=401, detail="Device session is invalid or expired")
    if not identity.device_session_has_scope_in_connection(
        connection, token, "device:projects:read"
    ):
        raise HTTPException(status_code=403, detail="Shared project and task read access is not granted")
    return session


def _authorize_owner(
    connection: sqlite3.Connection, request: Request, authorization: str | None
) -> None:
    token = _bearer(authorization)
    identity = IdentityStore(request.app.state.database)
    if not identity.owner_session_is_valid_in_connection(connection, token):
        raise HTTPException(status_code=401, detail="Owner session is invalid or expired")




def cleanup_bridge_snapshot_artifacts(data_dir: Path) -> None:
    directory = data_dir / "bridge-snapshots"
    if not directory.exists():
        return
    metadata = directory.lstat()
    if (
        not stat.S_ISDIR(metadata.st_mode)
        or stat.S_ISLNK(metadata.st_mode)
        or bool(getattr(metadata, "st_file_attributes", 0) & 0x400)
    ):
        return
    try:
        if os.name != "nt":
            directory.chmod(0o700)
        _cleanup_expired_snapshots(directory)
    except OSError:
        return


def _snapshot_directory(request: Request) -> Path:
    directory = request.app.state.database.path.parent / "bridge-snapshots"
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    metadata = directory.lstat()
    if (
        not stat.S_ISDIR(metadata.st_mode)
        or stat.S_ISLNK(metadata.st_mode)
        or bool(getattr(metadata, "st_file_attributes", 0) & 0x400)
    ):
        raise HTTPException(status_code=503, detail="Bridge snapshot storage is unavailable")
    if os.name != "nt":
        directory.chmod(0o700)
    return directory


def _snapshot_path(directory: Path, snapshot_id: str) -> Path:
    if not isinstance(snapshot_id, str) or not _SNAPSHOT_TOKEN_RE.fullmatch(snapshot_id):
        raise HTTPException(status_code=404, detail="Bridge snapshot not found")
    return directory / (snapshot_id + ".sqlite3")


def _snapshot_time(value: str) -> datetime:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError("snapshot timestamp must be timezone-aware")
    return parsed.astimezone(timezone.utc)


def _cleanup_expired_snapshots(
    directory: Path, *, preserve_snapshot_id: str | None = None
) -> None:
    now = datetime.now(timezone.utc)
    for path in directory.glob("*.sqlite3"):
        if preserve_snapshot_id is not None and path.name == preserve_snapshot_id + ".sqlite3":
            continue
        try:
            metadata = path.lstat()
            if (
                not stat.S_ISREG(metadata.st_mode)
                or stat.S_ISLNK(metadata.st_mode)
                or bool(getattr(metadata, "st_file_attributes", 0) & 0x400)
            ):
                continue
            uri = path.resolve().as_uri() + "?mode=ro"
            with closing(sqlite3.connect(uri, uri=True, timeout=0.2)) as connection:
                row = connection.execute(
                    "SELECT expires_at FROM bridge_snapshot_meta WHERE singleton_id=1"
                ).fetchone()
            if row is None or _snapshot_time(str(row[0])) <= now:
                path.unlink(missing_ok=True)
        except (OSError, sqlite3.Error, ValueError):
            # An incomplete or unreadable temporary artifact is never served.
            try:
                path.unlink(missing_ok=True)
            except OSError:
                pass


def _encode_snapshot_cursor(snapshot_id: str, after_ordinal: int) -> str:
    payload = json.dumps(
        [_SNAPSHOT_CURSOR_VERSION, snapshot_id, after_ordinal], separators=(",", ":")
    ).encode("utf-8")
    return base64.urlsafe_b64encode(payload).decode("ascii").rstrip("=")


def _decode_snapshot_cursor(value: str | None, snapshot_id: str) -> int:
    if value is None:
        return 0
    if (
        not isinstance(value, str) or not value or len(value) > _CURSOR_LIMIT
        or any(character not in "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_-"
               for character in value)
    ):
        raise HTTPException(status_code=400, detail="Invalid snapshot page cursor")
    try:
        padded = value + "=" * (-len(value) % 4)
        payload = json.loads(base64.b64decode(
            padded.encode("ascii"), altchars=b"-_", validate=True
        ).decode("utf-8"))
        if (
            not isinstance(payload, list) or len(payload) != 3
            or payload[0] != _SNAPSHOT_CURSOR_VERSION
            or payload[1] != snapshot_id
            or isinstance(payload[2], bool)
            or not isinstance(payload[2], int)
            or payload[2] < 0
        ):
            raise ValueError
        return payload[2]
    except (ValueError, UnicodeDecodeError, json.JSONDecodeError) as error:
        raise HTTPException(status_code=400, detail="Invalid snapshot page cursor") from error

def _encode_cursor(domain: str, created_at: str, aggregate_id: str) -> str:
    payload = json.dumps([domain, created_at, aggregate_id], separators=(",", ":")).encode("utf-8")
    return base64.urlsafe_b64encode(payload).decode("ascii").rstrip("=")


def _decode_cursor(value: str | None, domain: str) -> tuple[str, str] | None:
    if value is None:
        return None
    if (
        not isinstance(value, str) or not value or len(value) > _CURSOR_LIMIT
        or any(character not in "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_-" for character in value)
    ):
        raise HTTPException(status_code=400, detail="Invalid page cursor")
    try:
        padded = value + "=" * (-len(value) % 4)
        decoded = base64.b64decode(padded.encode("ascii"), altchars=b"-_", validate=True)
        payload = json.loads(decoded.decode("utf-8"))
        if (
            not isinstance(payload, list) or len(payload) != 3
            or payload[0] != domain
            or not isinstance(payload[1], str) or len(payload[1]) > 40
            or not isinstance(payload[2], str) or not _ID_RE.fullmatch(payload[2])
        ):
            raise ValueError
        parsed = datetime.fromisoformat(payload[1].replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            raise ValueError
        return payload[1], payload[2]
    except (ValueError, UnicodeDecodeError, json.JSONDecodeError) as error:
        raise HTTPException(status_code=400, detail="Invalid page cursor") from error


def _encode_change_cursor(
    domain: str, feed_generation: str, after_sequence: int, through_sequence: int
) -> str:
    payload = json.dumps(
        [_CHANGE_CURSOR_VERSION, domain, feed_generation, after_sequence, through_sequence],
        separators=(",", ":"),
    ).encode("utf-8")
    return base64.urlsafe_b64encode(payload).decode("ascii").rstrip("=")


def _decode_change_cursor(
    value: str | None, domain: str
) -> tuple[str | None, int, int] | None:
    if value is None:
        return None
    if (
        not isinstance(value, str) or not value or len(value) > _CURSOR_LIMIT
        or any(character not in "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_-"
               for character in value)
    ):
        raise HTTPException(status_code=400, detail="Invalid change cursor")
    try:
        padded = value + "=" * (-len(value) % 4)
        decoded = base64.b64decode(padded.encode("ascii"), altchars=b"-_", validate=True)
        payload = json.loads(decoded.decode("utf-8"))
        if not isinstance(payload, list) or len(payload) < 2 or payload[1] != domain:
            raise ValueError
        version = payload[0]
        if isinstance(version, bool):
            raise ValueError
        if version == 1 and len(payload) == 4:
            generation: str | None = None
            after_sequence, through_sequence = payload[2], payload[3]
        elif version == _CHANGE_CURSOR_VERSION and len(payload) == 5:
            generation = payload[2]
            after_sequence, through_sequence = payload[3], payload[4]
            if not isinstance(generation, str) or not _FEED_GENERATION_RE.fullmatch(generation):
                raise ValueError
        else:
            raise ValueError
        if (
            isinstance(after_sequence, bool) or not isinstance(after_sequence, int) or after_sequence < 0
            or isinstance(through_sequence, bool) or not isinstance(through_sequence, int)
            or through_sequence < 0 or after_sequence > through_sequence
        ):
            raise ValueError
        return generation, after_sequence, through_sequence
    except (ValueError, UnicodeDecodeError, json.JSONDecodeError) as error:
        raise HTTPException(status_code=400, detail="Invalid change cursor") from error


def _public_entity(row: sqlite3.Row, domain: str) -> dict:
    try:
        payload = json.loads(str(row["payload_json"]))
    except (TypeError, ValueError, json.JSONDecodeError) as error:
        raise HTTPException(status_code=503, detail="Core shared data is unavailable") from error
    if not isinstance(payload, dict):
        raise HTTPException(status_code=503, detail="Core shared data is unavailable")
    allowed = _PROJECT_FIELDS if domain == "projects" else _TASK_FIELDS
    item = {
        "id": str(row["aggregate_id"]),
        "version": int(row["version"]),
        "created_at": str(row["created_at"]),
        "updated_at": str(row["updated_at"]),
    }
    string_limits = (
        {"name": 256, "description": 8192} if domain == "projects"
        else {"title": 256, "description": 8192, "project_id": 128, "status": 64, "due_at": 64}
    )
    for key in allowed:
        if key not in payload:
            continue
        value = payload[key]
        if key in string_limits and (
            not isinstance(value, str)
            or len(value) > string_limits[key]
            or any(ord(char) < 32 and char not in "\\t\\n\\r" for char in value)
        ):
            raise HTTPException(status_code=503, detail="Core shared data is unavailable")
        if key == "labels" and (
            not isinstance(value, list)
            or len(value) > 64
            or any(
                not isinstance(label, str)
                or not label.strip()
                or len(label) > 128
                or any(ord(char) < 32 and char not in "\\t\\n\\r" for char in label)
                for label in value
            )
        ):
            raise HTTPException(status_code=503, detail="Core shared data is unavailable")
        item[key] = value
    return item


def create_shared_read_router() -> APIRouter:
    router = APIRouter()

    def list_entities(
        domain: str,
        request: Request,
        response: Response,
        authorization: str | None,
        limit: int,
        cursor: str | None,
        owner: bool = False,
    ) -> dict:
        response.headers["Cache-Control"] = "no-store"
        after = _decode_cursor(cursor, domain)
        try:
            with request.app.state.database.connection() as connection:
                connection.execute("BEGIN")
                if owner:
                    _authorize_owner(connection, request, authorization)
                else:
                    _authorize(connection, request, authorization)
                if after is None:
                    rows = connection.execute(
                        """SELECT aggregate_id, version, payload_json, created_at, updated_at
                           FROM shared_entities WHERE domain=?
                           ORDER BY created_at, aggregate_id LIMIT ?""",
                        (domain, limit + 1),
                    ).fetchall()
                else:
                    rows = connection.execute(
                        """SELECT aggregate_id, version, payload_json, created_at, updated_at
                           FROM shared_entities
                           WHERE domain=? AND (created_at>? OR (created_at=? AND aggregate_id>?))
                           ORDER BY created_at, aggregate_id LIMIT ?""",
                        (domain, after[0], after[0], after[1], limit + 1),
                    ).fetchall()
        except sqlite3.OperationalError as error:
            message = str(error).lower()
            if "locked" in message or "busy" in message:
                raise HTTPException(
                    status_code=503, detail="Core database is temporarily busy",
                    headers={"Retry-After": "1"},
                ) from error
            raise
        has_more = len(rows) > limit
        page = rows[:limit]
        result = {"items": [_public_entity(row, domain) for row in page], "limit": limit}
        if has_more and page:
            last = page[-1]
            result["next_cursor"] = _encode_cursor(domain, str(last["created_at"]), str(last["aggregate_id"]))
        else:
            result["next_cursor"] = None
        return result

    def get_entity(
        domain: str,
        aggregate_id: str,
        request: Request,
        response: Response,
        authorization: str | None,
        owner: bool = False,
    ) -> dict:
        response.headers["Cache-Control"] = "no-store"
        if not _ID_RE.fullmatch(aggregate_id):
            raise HTTPException(status_code=404, detail="Shared item not found")
        try:
            with request.app.state.database.connection() as connection:
                connection.execute("BEGIN")
                if owner:
                    _authorize_owner(connection, request, authorization)
                else:
                    _authorize(connection, request, authorization)
                row = connection.execute(
                    """SELECT aggregate_id, version, payload_json, created_at, updated_at
                       FROM shared_entities WHERE domain=? AND aggregate_id=?""",
                    (domain, aggregate_id),
                ).fetchone()
        except sqlite3.OperationalError as error:
            message = str(error).lower()
            if "locked" in message or "busy" in message:
                raise HTTPException(
                    status_code=503, detail="Core database is temporarily busy",
                    headers={"Retry-After": "1"},
                ) from error
            raise
        if row is None:
            raise HTTPException(status_code=404, detail="Shared item not found")
        return _public_entity(row, domain)


    @router.get("/bridge/v1/changes/{domain}")
    def list_changes(
        domain: str,
        request: Request,
        response: Response,
        authorization: str | None = Header(default=None),
        limit: int = Query(default=100, ge=1, le=_MAX_CHANGE_PAGE_SIZE),
        cursor: str | None = Query(default=None, min_length=1, max_length=_CURSOR_LIMIT),
    ):
        response.headers["Cache-Control"] = "no-store"
        if domain not in {"projects", "tasks"}:
            raise HTTPException(status_code=404, detail="Shared change domain not found")
        decoded_cursor = _decode_change_cursor(cursor, domain)
        try:
            with request.app.state.database.connection() as connection:
                connection.execute("BEGIN")
                _authorize(connection, request, authorization)
                metadata = connection.execute(
                    """SELECT retained_floor_sequence, baseline_required, feed_generation
                       FROM shared_change_feed_metadata WHERE singleton_id=1"""
                ).fetchone()
                if metadata is None:
                    raise HTTPException(status_code=503, detail="Shared change feed is unavailable")
                retained_floor = int(metadata["retained_floor_sequence"])
                feed_generation = str(metadata["feed_generation"])
                if not _FEED_GENERATION_RE.fullmatch(feed_generation):
                    raise HTTPException(status_code=503, detail="Shared change feed generation is unavailable")
                max_sequence = int(connection.execute(
                    "SELECT COALESCE(MAX(sequence), 0) FROM shared_change_log"
                ).fetchone()[0])
                if decoded_cursor is None:
                    if bool(metadata["baseline_required"]):
                        raise HTTPException(
                            status_code=410,
                            detail="Initial shared-data snapshot required before incremental sync",
                            headers={"X-GLAFIRA-Resync": "required"},
                        )
                    after_sequence = 0
                    through_sequence = max_sequence
                else:
                    cursor_generation, after_sequence, through_sequence = decoded_cursor
                    if cursor_generation is None or cursor_generation != feed_generation:
                        raise HTTPException(
                            status_code=410,
                            detail="Change cursor belongs to a previous Core generation; request a full snapshot",
                            headers={"X-GLAFIRA-Resync": "required"},
                        )
                    if through_sequence > max_sequence:
                        raise HTTPException(
                            status_code=410,
                            detail="Change cursor is ahead of the restored Core watermark; request a full snapshot",
                            headers={"X-GLAFIRA-Resync": "required"},
                        )
                    # A completed cursor starts a new bounded window. An incomplete
                    # cursor retains its original watermark across all pages.
                    if after_sequence == through_sequence:
                        through_sequence = max_sequence
                if after_sequence < retained_floor - 1:
                    raise HTTPException(
                        status_code=410,
                        detail="Change cursor expired; request a full snapshot",
                        headers={"X-GLAFIRA-Resync": "required"},
                    )
                rows = connection.execute(
                    """SELECT sequence, domain, aggregate_id, change_type, version,
                              payload_json, created_at, updated_at, occurred_at
                       FROM shared_change_log
                       WHERE domain=? AND sequence>? AND sequence<=?
                       ORDER BY sequence LIMIT ?""",
                    (domain, after_sequence, through_sequence, limit + 1),
                ).fetchall()
        except sqlite3.OperationalError as error:
            message = str(error).lower()
            if "locked" in message or "busy" in message:
                raise HTTPException(
                    status_code=503, detail="Core database is temporarily busy",
                    headers={"Retry-After": "1"},
                ) from error
            raise

        has_more = len(rows) > limit
        page = rows[:limit]
        items: list[dict] = []
        for row in page:
            sequence = int(row["sequence"])
            if row["change_type"] == "upsert":
                item = _public_entity(row, domain)
                item.update({"sequence": sequence, "domain": domain, "type": "upsert"})
            else:
                item = {
                    "sequence": sequence,
                    "domain": domain,
                    "id": str(row["aggregate_id"]),
                    "version": int(row["version"]),
                    "type": "delete",
                    "deleted_at": str(row["occurred_at"]),
                }
            items.append(item)
        next_after = int(page[-1]["sequence"]) if has_more and page else through_sequence
        return {
            "items": items,
            "limit": limit,
            "next_cursor": _encode_change_cursor(
                domain, feed_generation, next_after, through_sequence
            ),
            "window_watermark": through_sequence,
            "retained_floor_sequence": retained_floor,
            "complete": not has_more,
        }


    snapshot_build_lock = threading.Lock()

    def read_snapshot_page(
        snapshot_id: str,
        request: Request,
        response: Response,
        authorization: str | None,
        limit: int,
        cursor: str | None,
    ) -> dict:
        response.headers["Cache-Control"] = "no-store"
        directory = _snapshot_directory(request)
        _cleanup_expired_snapshots(directory, preserve_snapshot_id=snapshot_id)
        path = _snapshot_path(directory, snapshot_id)
        after_ordinal = _decode_snapshot_cursor(cursor, snapshot_id)
        try:
            with request.app.state.database.connection() as connection:
                connection.execute("BEGIN")
                session = _authorize(connection, request, authorization)
            metadata = path.lstat()
            if (
                not stat.S_ISREG(metadata.st_mode)
                or stat.S_ISLNK(metadata.st_mode)
                or bool(getattr(metadata, "st_file_attributes", 0) & 0x400)
            ):
                raise HTTPException(status_code=404, detail="Bridge snapshot not found")
            uri = path.resolve().as_uri() + "?mode=ro"
            with closing(sqlite3.connect(uri, uri=True, timeout=1.0)) as snapshot:
                snapshot.row_factory = sqlite3.Row
                meta = snapshot.execute(
                    """SELECT snapshot_id, device_id, expires_at, watermark_sequence,
                              retained_floor_sequence, feed_generation
                       FROM bridge_snapshot_meta WHERE singleton_id=1"""
                ).fetchone()
                if meta is None or str(meta["snapshot_id"]) != snapshot_id:
                    raise HTTPException(status_code=404, detail="Bridge snapshot not found")
                if str(meta["device_id"]) != str(session["device_id"]):
                    raise HTTPException(status_code=404, detail="Bridge snapshot not found")
                expires_at = _snapshot_time(str(meta["expires_at"]))
                if expires_at <= datetime.now(timezone.utc):
                    raise HTTPException(
                        status_code=410,
                        detail="Bridge snapshot expired; start a new full snapshot",
                        headers={"X-GLAFIRA-Resync": "required"},
                    )
                total_items = int(snapshot.execute(
                    "SELECT COUNT(*) FROM bridge_snapshot_items"
                ).fetchone()[0])
                if after_ordinal > total_items:
                    raise HTTPException(status_code=400, detail="Invalid snapshot page cursor")
                rows = snapshot.execute(
                    """SELECT ordinal, kind, domain, payload_json
                       FROM bridge_snapshot_items
                       WHERE ordinal > ?
                       ORDER BY ordinal
                       LIMIT ?""",
                    (after_ordinal, limit + 1),
                )
                items: list[dict] = []
                item_bytes = 0
                has_more = False
                last_ordinal = after_ordinal
                while True:
                    row = rows.fetchone()
                    if row is None:
                        break
                    if len(items) >= limit:
                        has_more = True
                        break
                    try:
                        payload = json.loads(str(row["payload_json"]))
                    except (TypeError, ValueError, json.JSONDecodeError) as error:
                        raise HTTPException(
                            status_code=503, detail="Bridge snapshot is unavailable"
                        ) from error
                    item = {
                        "kind": str(row["kind"]),
                        "domain": str(row["domain"]),
                        "data": payload,
                    }
                    encoded_size = len(json.dumps(
                        item, ensure_ascii=False, separators=(",", ":")
                    ).encode("utf-8"))
                    if item_bytes + encoded_size + 1024 > _MAX_SNAPSHOT_PAYLOAD_BYTES:
                        if not items:
                            raise HTTPException(
                                status_code=413,
                                detail="A shared record exceeds the bounded snapshot page size",
                            )
                        has_more = True
                        break
                    items.append(item)
                    item_bytes += encoded_size
                    last_ordinal = int(row["ordinal"])
                result = {
                    "snapshot_id": snapshot_id,
                    "expires_at": str(meta["expires_at"]),
                    "watermark_sequence": int(meta["watermark_sequence"]),
                    "retained_floor_sequence": int(meta["retained_floor_sequence"]),
                    "feed_generation": str(meta["feed_generation"]),
                    "cursors": {
                        domain: _encode_change_cursor(
                            domain, str(meta["feed_generation"]),
                            int(meta["watermark_sequence"]), int(meta["watermark_sequence"]),
                        )
                        for domain in ("projects", "tasks")
                    },
                    "items": items,
                    "next_cursor": (
                        _encode_snapshot_cursor(snapshot_id, last_ordinal)
                        if has_more else None
                    ),
                    "complete": not has_more,
                }
                serialized_size = len(json.dumps(
                    result, ensure_ascii=False, separators=(",", ":")
                ).encode("utf-8"))
                if serialized_size > _MAX_SNAPSHOT_PAYLOAD_BYTES:
                    raise HTTPException(
                        status_code=413, detail="Snapshot page exceeds the response byte limit"
                    )
                return result
        except HTTPException as error:
            if error.status_code == 410:
                path.unlink(missing_ok=True)
            raise
        except FileNotFoundError as error:
            raise HTTPException(status_code=404, detail="Bridge snapshot not found") from error
        except (OSError, sqlite3.Error, ValueError) as error:
            message = str(error).lower()
            if "locked" in message or "busy" in message:
                raise HTTPException(
                    status_code=503, detail="Core database is temporarily busy",
                    headers={"Retry-After": "1"},
                ) from error
            raise HTTPException(status_code=503, detail="Bridge snapshot is unavailable") from error

    @router.post("/bridge/v1/snapshots")
    def create_paged_snapshot(
        request: Request,
        response: Response,
        authorization: str | None = Header(default=None),
        limit: int = Query(default=250, ge=1, le=_MAX_SNAPSHOT_PAGE_SIZE),
    ):
        response.headers["Cache-Control"] = "no-store"
        if not snapshot_build_lock.acquire(blocking=False):
            raise HTTPException(
                status_code=503, detail="A Bridge snapshot is already being created",
                headers={"Retry-After": "2"},
            )
        snapshot_id = uuid.uuid4().hex
        path = None
        try:
            directory = _snapshot_directory(request)
            path = _snapshot_path(directory, snapshot_id)
            _cleanup_expired_snapshots(directory)
            retained = list(directory.glob("*.sqlite3"))
            if len(retained) >= _MAX_RETAINED_SNAPSHOTS:
                raise HTTPException(
                    status_code=429, detail="The Bridge snapshot retention limit is reached",
                    headers={"Retry-After": "30"},
                )
            with request.app.state.database.connection() as source:
                source.execute("BEGIN")
                session = _authorize(source, request, authorization)
                feed = source.execute(
                    """SELECT retained_floor_sequence, feed_generation
                       FROM shared_change_feed_metadata WHERE singleton_id=1"""
                ).fetchone()
                if feed is None:
                    raise HTTPException(status_code=503, detail="Shared change feed is unavailable")
                feed_generation = str(feed["feed_generation"])
                if not _FEED_GENERATION_RE.fullmatch(feed_generation):
                    raise HTTPException(status_code=503, detail="Shared change feed generation is unavailable")
                watermark = int(source.execute(
                    "SELECT COALESCE(MAX(sequence), 0) FROM shared_change_log"
                ).fetchone()[0])
                stats = source.execute(
                    """SELECT COUNT(*) AS records,
                              COALESCE(SUM(length(CAST(payload_json AS BLOB))), 0) AS payload_bytes
                       FROM shared_entities WHERE domain IN ('projects', 'tasks')"""
                ).fetchone()
                tombstone_count = int(source.execute(
                    """SELECT COUNT(*) FROM operation_tombstones
                       WHERE domain IN ('projects', 'tasks')"""
                ).fetchone()[0])
                estimated_bytes = (
                    int(stats["payload_bytes"]) + int(stats["records"]) * 512
                    + tombstone_count * 256 + 1024 * 1024
                )
                free_bytes = shutil.disk_usage(directory).free
                if free_bytes < int(estimated_bytes * 1.25):
                    raise HTTPException(
                        status_code=507,
                        detail="Insufficient free space for a bounded Bridge snapshot",
                    )
                created_at = datetime.now(timezone.utc)
                expires_at = created_at + _SNAPSHOT_TTL
                destination = sqlite3.connect(path, timeout=1.0)
                try:
                    destination.execute(
                        """CREATE TABLE bridge_snapshot_meta (
                            singleton_id INTEGER PRIMARY KEY CHECK (singleton_id = 1),
                            snapshot_id TEXT NOT NULL,
                            device_id TEXT NOT NULL,
                            created_at TEXT NOT NULL,
                            expires_at TEXT NOT NULL,
                            watermark_sequence INTEGER NOT NULL,
                            retained_floor_sequence INTEGER NOT NULL,
                            feed_generation TEXT NOT NULL
                        )"""
                    )
                    destination.execute(
                        """CREATE TABLE bridge_snapshot_items (
                            ordinal INTEGER PRIMARY KEY AUTOINCREMENT,
                            kind TEXT NOT NULL CHECK (kind IN ('entity', 'tombstone')),
                            domain TEXT NOT NULL,
                            payload_json TEXT NOT NULL
                        )"""
                    )
                    destination.execute(
                        """INSERT INTO bridge_snapshot_meta(
                               singleton_id, snapshot_id, device_id, created_at, expires_at,
                               watermark_sequence, retained_floor_sequence, feed_generation
                           ) VALUES (1, ?, ?, ?, ?, ?, ?, ?)""",
                        (
                            snapshot_id, str(session["device_id"]),
                            created_at.isoformat().replace("+00:00", "Z"),
                            expires_at.isoformat().replace("+00:00", "Z"),
                            watermark, int(feed["retained_floor_sequence"]), feed_generation,
                        ),
                    )
                    entity_rows = source.execute(
                        """SELECT domain, aggregate_id, version, payload_json, created_at, updated_at
                           FROM shared_entities
                           WHERE domain IN ('projects', 'tasks')
                           ORDER BY domain, aggregate_id"""
                    )
                    while True:
                        batch = entity_rows.fetchmany(256)
                        if not batch:
                            break
                        values = []
                        for row in batch:
                            domain = str(row["domain"])
                            public_entity = _public_entity(row, domain)
                            values.append((
                                "entity", domain,
                                json.dumps(public_entity, ensure_ascii=False, separators=(",", ":")),
                            ))
                        destination.executemany(
                            """INSERT INTO bridge_snapshot_items(kind, domain, payload_json)
                               VALUES (?, ?, ?)""",
                            values,
                        )
                    tombstone_rows = source.execute(
                        """SELECT domain, aggregate_id, base_version, created_at
                           FROM operation_tombstones
                           WHERE domain IN ('projects', 'tasks')
                           ORDER BY domain, aggregate_id"""
                    )
                    while True:
                        batch = tombstone_rows.fetchmany(256)
                        if not batch:
                            break
                        values = []
                        for row in batch:
                            values.append((
                                "tombstone", str(row["domain"]),
                                json.dumps({
                                    "domain": str(row["domain"]),
                                    "id": str(row["aggregate_id"]),
                                    "version": int(row["base_version"]) + 1,
                                    "deleted_at": str(row["created_at"]),
                                }, separators=(",", ":")),
                            ))
                        destination.executemany(
                            """INSERT INTO bridge_snapshot_items(kind, domain, payload_json)
                               VALUES (?, ?, ?)""",
                            values,
                        )
                    destination.commit()
                    integrity = destination.execute("PRAGMA quick_check").fetchone()
                    if integrity is None or str(integrity[0]).lower() != "ok":
                        raise sqlite3.DatabaseError("snapshot integrity check failed")
                finally:
                    destination.close()
            return read_snapshot_page(
                snapshot_id, request, response, authorization, limit, None
            )
        except HTTPException:
            if path is not None:
                path.unlink(missing_ok=True)
            raise
        except (OSError, sqlite3.Error, ValueError) as error:
            if path is not None:
                path.unlink(missing_ok=True)
            message = str(error).lower()
            if "database or disk is full" in message or "no space left" in message:
                raise HTTPException(
                    status_code=507, detail="Insufficient free disk space for a bounded Bridge snapshot"
                ) from error
            if "locked" in message or "busy" in message:
                raise HTTPException(
                    status_code=503, detail="Core database is temporarily busy",
                    headers={"Retry-After": "1"},
                ) from error
            raise HTTPException(status_code=503, detail="Bridge snapshot could not be created") from error
        finally:
            snapshot_build_lock.release()

    @router.get("/bridge/v1/snapshots/{snapshot_id}")
    def get_paged_snapshot(
        snapshot_id: str,
        request: Request,
        response: Response,
        authorization: str | None = Header(default=None),
        limit: int = Query(default=250, ge=1, le=_MAX_SNAPSHOT_PAGE_SIZE),
        cursor: str | None = Query(default=None, min_length=1, max_length=_CURSOR_LIMIT),
    ):
        return read_snapshot_page(
            snapshot_id, request, response, authorization, limit, cursor
        )

    @router.get("/bridge/v1/snapshot")
    def shared_snapshot(
        request: Request,
        response: Response,
        authorization: str | None = Header(default=None),
    ):
        """Return live entities and tombstones from one SQLite read snapshot."""
        response.headers["Cache-Control"] = "no-store"
        try:
            with request.app.state.database.connection() as connection:
                connection.execute("BEGIN")
                _authorize(connection, request, authorization)
                watermark = int(connection.execute(
                    "SELECT COALESCE(MAX(sequence), 0) FROM shared_change_log"
                ).fetchone()[0])
                metadata = connection.execute(
                    """SELECT retained_floor_sequence, feed_generation
                       FROM shared_change_feed_metadata WHERE singleton_id=1"""
                ).fetchone()
                if metadata is None:
                    raise HTTPException(status_code=503, detail="Shared change feed is unavailable")
                retained_floor = int(metadata["retained_floor_sequence"])
                feed_generation = str(metadata["feed_generation"])
                if not _FEED_GENERATION_RE.fullmatch(feed_generation):
                    raise HTTPException(status_code=503, detail="Shared change feed generation is unavailable")
                live_stats = connection.execute(
                    """SELECT COUNT(*) AS record_count,
                              COALESCE(SUM(length(CAST(payload_json AS BLOB))), 0) AS payload_bytes
                       FROM shared_entities"""
                ).fetchone()
                tombstone_count = int(connection.execute(
                    """SELECT COUNT(*) FROM operation_tombstones
                       WHERE domain IN ('projects', 'tasks')"""
                ).fetchone()[0])
                live_record_count = int(live_stats["record_count"])
                # Tombstones are small metadata records and are not charged
                # against the live-entity count cap. Their bytes remain inside
                # the total response budget so a long deletion history cannot
                # make the full-resync response unbounded.
                estimated_bytes = (
                    int(live_stats["payload_bytes"])
                    + live_record_count * 256
                    + tombstone_count * 128
                )
                if (
                    live_record_count > _MAX_SNAPSHOT_RECORDS
                    or estimated_bytes > _MAX_SNAPSHOT_PAYLOAD_BYTES
                ):
                    raise HTTPException(
                        status_code=413,
                        detail="Full snapshot exceeds the bounded record or payload limit",
                    )
                live_rows = connection.execute(
                    """SELECT domain, aggregate_id, version, payload_json, created_at, updated_at
                       FROM shared_entities
                       ORDER BY domain, created_at, aggregate_id"""
                ).fetchall()
                tombstone_rows = connection.execute(
                    """SELECT domain, aggregate_id, base_version, created_at
                       FROM operation_tombstones
                       WHERE domain IN ('projects', 'tasks')
                       ORDER BY domain, aggregate_id"""
                ).fetchall()
        except sqlite3.OperationalError as error:
            message = str(error).lower()
            if "locked" in message or "busy" in message:
                raise HTTPException(
                    status_code=503, detail="Core database is temporarily busy",
                    headers={"Retry-After": "1"},
                ) from error
            raise

        projects = [
            _public_entity(row, "projects") for row in live_rows
            if row["domain"] == "projects"
        ]
        tasks = [
            _public_entity(row, "tasks") for row in live_rows
            if row["domain"] == "tasks"
        ]
        tombstones = [
            {
                "domain": str(row["domain"]),
                "id": str(row["aggregate_id"]),
                "version": int(row["base_version"]) + 1,
                "deleted_at": str(row["created_at"]),
            }
            for row in tombstone_rows
        ]
        return {
            "projects": projects,
            "tasks": tasks,
            "tombstones": tombstones,
            "watermark_sequence": watermark,
            "retained_floor_sequence": retained_floor,
            "cursors": {
                "projects": _encode_change_cursor(
                    "projects", feed_generation, watermark, watermark
                ),
                "tasks": _encode_change_cursor(
                    "tasks", feed_generation, watermark, watermark
                ),
            },
        }

    @router.get("/owner/v1/projects")
    def list_owner_projects(
        request: Request,
        response: Response,
        authorization: str | None = Header(default=None),
        limit: int = Query(default=50, ge=1, le=100),
        cursor: str | None = Query(default=None, min_length=1, max_length=_CURSOR_LIMIT),
    ):
        return list_entities("projects", request, response, authorization, limit, cursor, owner=True)

    @router.get("/owner/v1/projects/{project_id}")
    def get_owner_project(
        project_id: str,
        request: Request,
        response: Response,
        authorization: str | None = Header(default=None),
    ):
        return get_entity("projects", project_id, request, response, authorization, owner=True)

    @router.get("/owner/v1/tasks")
    def list_owner_tasks(
        request: Request,
        response: Response,
        authorization: str | None = Header(default=None),
        limit: int = Query(default=50, ge=1, le=100),
        cursor: str | None = Query(default=None, min_length=1, max_length=_CURSOR_LIMIT),
    ):
        return list_entities("tasks", request, response, authorization, limit, cursor, owner=True)

    @router.get("/owner/v1/tasks/{task_id}")
    def get_owner_task(
        task_id: str,
        request: Request,
        response: Response,
        authorization: str | None = Header(default=None),
    ):
        return get_entity("tasks", task_id, request, response, authorization, owner=True)

    @router.get("/bridge/v1/projects")
    def list_projects(
        request: Request,
        response: Response,
        authorization: str | None = Header(default=None),
        limit: int = Query(default=50, ge=1, le=100),
        cursor: str | None = Query(default=None, min_length=1, max_length=_CURSOR_LIMIT),
    ):
        return list_entities("projects", request, response, authorization, limit, cursor)

    @router.get("/bridge/v1/projects/{project_id}")
    def get_project(
        project_id: str,
        request: Request,
        response: Response,
        authorization: str | None = Header(default=None),
    ):
        return get_entity("projects", project_id, request, response, authorization)

    @router.get("/bridge/v1/tasks")
    def list_tasks(
        request: Request,
        response: Response,
        authorization: str | None = Header(default=None),
        limit: int = Query(default=50, ge=1, le=100),
        cursor: str | None = Query(default=None, min_length=1, max_length=_CURSOR_LIMIT),
    ):
        return list_entities("tasks", request, response, authorization, limit, cursor)

    @router.get("/bridge/v1/tasks/{task_id}")
    def get_task(
        task_id: str,
        request: Request,
        response: Response,
        authorization: str | None = Header(default=None),
    ):
        return get_entity("tasks", task_id, request, response, authorization)

    return router
