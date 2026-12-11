"""Scheduled, authenticated local encrypted backups for Core Lite."""
from __future__ import annotations
import base64, hashlib, hmac, json, os, re, shutil, sqlite3, stat, tempfile, threading, time, uuid
from dataclasses import dataclass
from datetime import datetime, time as wall_time, timezone
from pathlib import Path
from typing import Callable, Literal
from .backup_retention import DEFAULT_AUTOMATIC_RETENTION, DEFAULT_MANUAL_RETENTION, SnapshotRecord, plan_snapshot_retention
from .encrypted_backup import create_encrypted_backup, restore_encrypted_backup

_MANIFEST_VERSION=1
_MANIFEST_DOMAIN=b"GLAFIRA-CORE-LITE-BACKUP-MANIFEST-V1\x00"
_MAX_MANIFEST_BYTES=64*1024
_DEFAULT_RESERVE_BYTES=256*1024*1024

@dataclass(frozen=True, slots=True)
class BackupEvent:
    event_type: str
    occurred_at: str
    backup_id: str|None=None
    destination_id: str|None=None
    code: str|None=None
    message: str=""

@dataclass(frozen=True, slots=True)
class BackupOutcome:
    backup_id: str
    kind: Literal["automatic","manual","pre_update"]
    created_at: str
    primary_archive: Path
    verified_destinations: tuple[str,...]
    failed_destinations: tuple[str,...]
    storage_used_bytes: int
    warning: str|None=None

@dataclass(frozen=True, slots=True)
class StorageStatus:
    used_bytes: int
    limit_bytes: int
    free_bytes: int
    warning: bool
    over_limit: bool

@dataclass(frozen=True, slots=True)
class BackupRestoreDrillOutcome:
    report_id: str
    backup_id: str
    verified_at: str
    restore_duration_ms: int
    rpo_seconds: int
    archive_size_bytes: int
    restored_size_bytes: int
    schema_version: int

class BackupScheduler:
    """Single-flight scheduler. Lifecycle integration is intentionally external."""
    def __init__(self, *, database_path: str|Path, data_dir: str|Path,
                 key_provider: Callable[[],str],
                 source_instance_id: str,
                 application_version: str = "unreported",
                 additional_destinations: dict[str,str|Path]|None=None,
                 schedule_time: wall_time=wall_time(2,0),
                 clock: Callable[[],datetime]|None=None,
                 event_sink: Callable[[BackupEvent],None]|None=None,
                 total_storage_limit_bytes: int=10*1024**3,
                 minimum_free_space_bytes: int=_DEFAULT_RESERVE_BYTES,
                 warning_percent: int=85,
                 automatic_retention: int=DEFAULT_AUTOMATIC_RETENTION,
                 manual_retention: int=DEFAULT_MANUAL_RETENTION,
                 poll_seconds: float=30.0,
                 retry_seconds: int=3600) -> None:
        if not callable(key_provider): raise TypeError("key_provider must be callable")
        if not isinstance(schedule_time,wall_time) or schedule_time.tzinfo is not None: raise ValueError("schedule_time must be a local wall-clock time")
        if type(total_storage_limit_bytes) is not int or total_storage_limit_bytes<=0: raise ValueError("storage limit must be positive")
        if type(minimum_free_space_bytes) is not int or minimum_free_space_bytes<0: raise ValueError("free-space reserve must be non-negative")
        if type(warning_percent) is not int or not 85<=warning_percent<=90: raise ValueError("warning_percent must be between 85 and 90")
        if type(poll_seconds) not in (int,float) or not 0<poll_seconds<=3600: raise ValueError("poll_seconds must be in (0, 3600]")
        if type(retry_seconds) is not int or not 60<=retry_seconds<=86400: raise ValueError("retry_seconds must be between 60 and 86400")
        if not isinstance(source_instance_id,str) or not re.fullmatch(r"[A-Za-z0-9._:-]{1,128}",source_instance_id): raise ValueError("source_instance_id is invalid")
        if not isinstance(application_version,str) or not re.fullmatch(r"[A-Za-z0-9.+_-]{1,64}",application_version): raise ValueError("application_version is invalid")
        if type(automatic_retention) is not int or not 1<=automatic_retention<=3650: raise ValueError("automatic_retention is invalid")
        if type(manual_retention) is not int or not 3<=manual_retention<=5: raise ValueError("manual_retention is invalid")
        self.database_path=Path(database_path).expanduser().absolute()
        self.data_dir=Path(data_dir).expanduser().absolute()
        self.primary_destination=self.data_dir/"backups"
        self.key_provider=key_provider
        self.source_instance_id=source_instance_id
        self.application_version=application_version
        self.retry_seconds=retry_seconds
        self._last_automatic_attempt_epoch: float|None=None
        self.additional_destinations=dict(additional_destinations or {})
        if any(not isinstance(k,str) or not re.fullmatch(r"[A-Za-z0-9._-]{1,48}",k) for k in self.additional_destinations) or "primary" in self.additional_destinations: raise ValueError("destination identifiers are invalid")
        resolved_destinations=[Path(p).expanduser().resolve(strict=False) for p in self.additional_destinations.values()]
        if len(set(resolved_destinations)) != len(resolved_destinations) or self.primary_destination.resolve(strict=False) in resolved_destinations:
            raise ValueError("backup destinations must be distinct")
        self.schedule_time=schedule_time
        self.clock=clock or (lambda:datetime.now().astimezone())
        self.event_sink=event_sink
        self.total_storage_limit_bytes=total_storage_limit_bytes
        self.minimum_free_space_bytes=minimum_free_space_bytes
        self.warning_percent=warning_percent
        self.automatic_retention=automatic_retention
        self.manual_retention=manual_retention
        self.poll_seconds=float(poll_seconds)
        self._run_lock=threading.Lock()
        self._lifecycle_lock=threading.Lock()
        self._stop_event=threading.Event()
        self._thread:threading.Thread|None=None

    def start(self)->bool:
        with self._lifecycle_lock:
            if self._thread is not None and self._thread.is_alive(): return False
            self._stop_event.clear()
            self._thread=threading.Thread(target=self._run_loop,name="glafira-core-backup-scheduler",daemon=True)
            self._thread.start()
        self._emit("scheduler_started","started")
        return True

    def stop(self,timeout:float=5.0)->bool:
        if type(timeout) not in (int,float) or not 0<=timeout<=60: raise ValueError("timeout must be between zero and 60")
        with self._lifecycle_lock:
            thread=self._thread
            if thread is None: return True
            self._stop_event.set()
        if thread is threading.current_thread(): return False
        thread.join(float(timeout))
        stopped=not thread.is_alive()
        if stopped:
            with self._lifecycle_lock:
                if self._thread is thread: self._thread=None
            self._emit("scheduler_stopped","stopped")
        return stopped

    def run_due_once(self)->BackupOutcome|None:
        if self._now().timetz().replace(tzinfo=None)<self.schedule_time: return None
        if not self._run_lock.acquire(False):
            self._emit("backup_skipped","already_running")
            return None
        try:
            now=self._now()
            if now.timetz().replace(tzinfo=None)<self.schedule_time: return None
            day=now.date().isoformat()
            if any(m.get("kind")=="automatic" and m.get("local_day")==day for m in self._verified_manifests(self.primary_destination)): return None
            if self._last_automatic_attempt_epoch is not None and now.timestamp()-self._last_automatic_attempt_epoch<self.retry_seconds: return None
            self._last_automatic_attempt_epoch=now.timestamp()
            return self._create_locked("automatic")
        finally: self._run_lock.release()

    def create_manual(self)->BackupOutcome: return self._run_explicit("manual")
    def create_pre_update(self)->BackupOutcome: return self._run_explicit("pre_update")

    def restore_drill(
        self,
        backup_id: str,
        *,
        readiness_check: Callable[[Path], bool] | None = None,
        update_gate: bool = False,
    ) -> BackupRestoreDrillOutcome:
        """Restore one verified archive into a fresh isolated directory and record metrics."""
        if readiness_check is not None and not callable(readiness_check):
            raise TypeError("readiness_check must be callable")
        if type(update_gate) is not bool:
            raise TypeError("update_gate must be a boolean")
        if not isinstance(backup_id, str) or not re.fullmatch(r"[0-9a-f]{32}", backup_id):
            raise ValueError("backup identifier is invalid")
        if not self._run_lock.acquire(False):
            raise RuntimeError("backup operation is already running")
        started = time.monotonic()
        try:
            key = self.key_provider()
            manifest_path = self.primary_destination / (backup_id + ".manifest.json")
            self._reject_reparse_components(manifest_path)
            manifest = self._verify_manifest(manifest_path, key)
            if manifest.get("backup_id") != backup_id or manifest.get("verified") is not True:
                raise ValueError("backup manifest is not a verified recovery point")
            if update_gate and manifest.get("kind") != "pre_update":
                raise ValueError("only a pre-update recovery point can authorize an update")
            archive = self.primary_destination / manifest["archive_name"]
            with tempfile.TemporaryDirectory(prefix="glafira-restore-drill-") as temporary:
                restored_path = Path(temporary) / "restored.sqlite3"
                restored = restore_encrypted_backup(archive, restored_path, key)
                connection = sqlite3.connect(restored_path)
                try:
                    integrity = connection.execute("PRAGMA integrity_check").fetchone()
                    user_version = int(connection.execute("PRAGMA user_version").fetchone()[0])
                    tables = {
                        row[0]
                        for row in connection.execute(
                            "SELECT name FROM sqlite_master WHERE type = 'table'"
                        ).fetchall()
                    }
                    if integrity is None or integrity[0] != "ok":
                        raise sqlite3.DatabaseError("restore drill integrity check failed")
                    if user_version != restored.schema_version:
                        raise sqlite3.DatabaseError("restore drill Core schema metadata is invalid")
                    if tables:
                        if "core_metadata" not in tables:
                            raise sqlite3.DatabaseError("restore drill Core metadata table is missing")
                        metadata = connection.execute(
                            "SELECT value FROM core_metadata WHERE key = 'schema_version'"
                        ).fetchone()
                        if metadata is None or str(metadata[0]) != str(user_version):
                            raise sqlite3.DatabaseError("restore drill Core schema version is inconsistent")
                    elif user_version != 0:
                        raise sqlite3.DatabaseError("restore drill Core schema tables are missing")
                finally:
                    connection.close()
                if readiness_check is not None and readiness_check(restored_path) is not True:
                    raise sqlite3.DatabaseError("restored Core database did not pass readiness checks")
                restored_size = restored_path.stat().st_size
            verified_at_dt = self._now().astimezone(timezone.utc)
            created_at = datetime.fromisoformat(
                manifest["created_at"].replace("Z", "+00:00")
            )
            rpo_seconds = max(0, int((verified_at_dt - created_at).total_seconds()))
            duration_ms = max(0, int((time.monotonic() - started) * 1000))
            verified_at = verified_at_dt.isoformat(timespec="seconds").replace("+00:00", "Z")
            gate_expires_at = (
                (verified_at_dt + timedelta(minutes=15)).isoformat(timespec="seconds").replace("+00:00", "Z")
                if update_gate
                else None
            )
            report_id = uuid.uuid4().hex
            report = {
                "report_version": 1,
                "report_id": report_id,
                "backup_id": backup_id,
                "backup_kind": manifest["kind"],
                "source_instance_id": self.source_instance_id,
                "verified": True,
                "integrity_check": "ok",
                "schema_version": restored.schema_version,
                "update_gate_expires_at": gate_expires_at,
                "archive_size_bytes": archive.stat().st_size,
                "restored_size_bytes": restored_size,
                "created_at": manifest["created_at"],
                "verified_at": verified_at,
                "restore_duration_ms": duration_ms,
                "rpo_seconds": rpo_seconds,
                "rto_seconds": duration_ms // 1000,
            }
            report["authentication"] = hmac.new(
                self._manifest_key(key), self._canonical_json(report), hashlib.sha256
            ).hexdigest()
            report_directory = self.data_dir / "security" / "restore-reports"
            self._reject_reparse_components(report_directory)
            report_directory.mkdir(parents=True, exist_ok=True)
            self._reject_reparse_components(report_directory)
            self._write_manifest_atomic(
                report_directory / (report_id + ".restore.json"), report
            )
            self._prune_restore_drill_reports(report_directory)
            self._emit("backup_restore_drill_verified", "verified", backup_id)
            return BackupRestoreDrillOutcome(
                report_id=report_id,
                backup_id=backup_id,
                verified_at=verified_at,
                restore_duration_ms=duration_ms,
                rpo_seconds=rpo_seconds,
                archive_size_bytes=archive.stat().st_size,
                restored_size_bytes=restored_size,
                schema_version=restored.schema_version,
                update_gate_expires_at=gate_expires_at,
            )
        except Exception:
            self._emit("backup_restore_drill_failed", "restore_verification_failed", backup_id)
            raise
        finally:
            self._run_lock.release()

    def prune_manual(self,snapshot_ids:tuple[str,...],*,confirmed:bool)->tuple[str,...]:
        if confirmed is not True: raise PermissionError("manual snapshot cleanup requires explicit owner confirmation")
        if not isinstance(snapshot_ids,tuple) or not snapshot_ids or len(set(snapshot_ids))!=len(snapshot_ids): raise ValueError("snapshot_ids must be a non-empty tuple of unique IDs")
        if not self._run_lock.acquire(False): raise RuntimeError("backup operation is already running")
        try:
            plan=plan_snapshot_retention(self._inventory(self.primary_destination),automatic_limit=self.automatic_retention,manual_limit=self.manual_retention)
            if not set(snapshot_ids).issubset(set(plan.manual_review_candidate_ids)): raise ValueError("manual cleanup may remove only planner-approved excess snapshots")
            if plan.protected_recovery_point_id in snapshot_ids: raise ValueError("only verified recovery point cannot be removed")
            available={m["backup_id"] for m in self._verified_manifests(self.primary_destination)}
            if not set(snapshot_ids).issubset(available): raise ValueError("manual snapshot inventory changed before deletion")
            for item in snapshot_ids: self._remove_snapshot(self.primary_destination,item)
            self._emit("manual_retention_applied","owner_confirmed")
            return snapshot_ids
        finally: self._run_lock.release()

    def latest_verified_backup(self) -> dict | None:
        """Return the newest authenticated backup manifest without exposing its path."""
        manifests = self._verified_manifests(self.primary_destination)
        if not manifests:
            return None
        latest = max(manifests, key=lambda item: (item["created_at"], item["backup_id"]))
        return {
            "backup_id": latest["backup_id"],
            "kind": latest["kind"],
            "created_at": latest["created_at"],
            "archive_size_bytes": latest["archive_size_bytes"],
            "schema_version": latest["schema_version"],
            "verified": True,
        }

    def latest_restore_report(self) -> dict | None:
        """Return the newest authenticated, non-secret restore report."""
        directory = self.data_dir / "security" / "restore-reports"
        if not directory.is_dir():
            return None
        reports = sorted(
            directory.glob("*.restore.json"),
            key=lambda path: path.stat().st_mtime_ns,
            reverse=True,
        )
        if not reports:
            return None
        path = reports[0]
        self._reject_reparse_components(path)
        raw = path.read_bytes()
        if len(raw) > _MAX_MANIFEST_BYTES:
            return None
        report = json.loads(raw.decode("utf-8"))
        if not isinstance(report, dict) or report.get("report_version") != 1:
            return None
        authentication = report.pop("authentication", None)
        if not isinstance(authentication, str) or len(authentication) != 64:
            return None
        expected = hmac.new(
            self._manifest_key(self.key_provider()),
            self._canonical_json(report),
            hashlib.sha256,
        ).hexdigest()
        if not hmac.compare_digest(authentication, expected):
            return None
        if (
            report.get("source_instance_id") != self.source_instance_id
            or report.get("verified") is not True
            or not isinstance(report.get("backup_id"), str)
            or not re.fullmatch(r"[0-9a-f]{32}", report["backup_id"])
        ):
            return None
        return report

    @staticmethod
    def _prune_restore_drill_reports(directory: Path) -> None:
        reports = sorted(
            directory.glob("*.restore.json"),
            key=lambda path: path.stat().st_mtime_ns,
            reverse=True,
        )
        for old_report in reports[_MAX_RESTORE_DRILL_REPORTS:]:
            try:
                BackupScheduler._reject_reparse_components(old_report)
                old_report.unlink(missing_ok=True)
            except OSError:
                continue

    def storage_status(self)->StorageStatus:
        used=self._storage_used(self.primary_destination)
        try: free=shutil.disk_usage(self.primary_destination).free
        except OSError: free=0
        return StorageStatus(used,self.total_storage_limit_bytes,free,
            used*100>=self.total_storage_limit_bytes*self.warning_percent,
            used>self.total_storage_limit_bytes)

    def _run_explicit(self,kind:Literal["manual","pre_update"])->BackupOutcome:
        if not self._run_lock.acquire(False): raise RuntimeError("backup operation is already running")
        try: return self._create_locked(kind)
        finally: self._run_lock.release()

    def _run_loop(self)->None:
        while not self._stop_event.is_set():
            try: self.run_due_once()
            except Exception: self._emit("backup_failed","scheduler_error")
            self._stop_event.wait(self.poll_seconds)

    def _create_locked(self,kind:Literal["automatic","manual","pre_update"])->BackupOutcome:
        now=self._now()
        created=now.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00","Z")
        day=now.date().isoformat()
        backup_id=uuid.uuid4().hex
        key=self.key_provider()
        destinations=[("primary",self.primary_destination)]+[(n,Path(p).expanduser().absolute()) for n,p in self.additional_destinations.items()]
        self._validate_destination(self.primary_destination)
        source_bytes=self.database_path.stat().st_size
        wal_path=self.database_path.with_name(self.database_path.name+"-wal")
        if wal_path.is_file(): source_bytes+=wal_path.stat().st_size
        required=max(source_bytes*2,1024*1024)
        self.primary_destination.parent.mkdir(parents=True,exist_ok=True)
        if shutil.disk_usage(self.primary_destination.parent).free<required+self.minimum_free_space_bytes: raise OSError("primary destination has insufficient free space")
        self._apply_automatic_retention()
        if self._storage_used(self.primary_destination)+required>self.total_storage_limit_bytes:
            self._apply_storage_pressure(required)
        if self._storage_used(self.primary_destination)+required>self.total_storage_limit_bytes:
            raise OSError("backup storage limit would be exceeded")
        primary_archive=None
        verified=[]; failed=[]; warnings=[]
        for name,directory in destinations:
            archive=None
            manifest_path=None
            archive_created=False
            manifest_created=False
            try:
                self._validate_destination(directory)
                directory.mkdir(parents=True,exist_ok=True)
                self._reject_reparse_components(directory)
                self._check_writable(directory)
                if shutil.disk_usage(directory).free<required+self.minimum_free_space_bytes: raise OSError("destination has insufficient free space")
                archive=directory/(backup_id+".glafira")
                manifest_path=directory/(backup_id+".manifest.json")
                if name=="primary":
                    result=create_encrypted_backup(self.database_path,archive,key)
                else:
                    if primary_archive is None: raise OSError("primary backup did not complete")
                    if archive.exists(): raise FileExistsError("backup destination already exists")
                    self._copy_file_atomic(primary_archive,archive)
                    archive_created=True
                    result=self._archive_metadata(archive,key)
                archive_created=True
                self._verify_archive(archive,key)
                completed=self._now().astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00","Z")
                manifest=self._make_manifest(backup_id,kind,created,completed,day,name,archive,result,key)
                self._write_manifest_atomic(manifest_path,manifest)
                manifest_created=True
                self._verify_manifest(manifest_path,key)
                verified.append(name)
                if name=="primary": primary_archive=archive
            except Exception as error:
                if archive_created and archive is not None:
                    archive.unlink(missing_ok=True)
                if manifest_created and manifest_path is not None:
                    manifest_path.unlink(missing_ok=True)
                failed.append(name); code=self._safe_error_code(error); warnings.append(name+":"+code)
                self._emit("backup_destination_failed",code,backup_id,name)
                if name=="primary": break
        if primary_archive is None or "primary" not in verified:
            self._emit("backup_failed","primary_failed",backup_id)
            raise OSError("primary encrypted backup could not be verified")
        self._apply_automatic_retention()
        status=self.storage_status()
        warning=None
        if status.warning:
            warning="storage_warning_threshold_reached"; self._emit("storage_warning",warning,backup_id)
        if status.over_limit:
            warning="storage_limit_exceeded"; self._emit("storage_limit_exceeded",warning,backup_id)
        self._emit("backup_verified","verified",backup_id)
        return BackupOutcome(backup_id,kind,created,primary_archive,tuple(verified),tuple(failed),status.used_bytes,warning or (warnings[0] if warnings else None))

    def _verify_archive(self,archive:Path,key:str)->None:
        with tempfile.TemporaryDirectory(prefix="glafira-backup-verify-") as temp:
            restore_encrypted_backup(archive,Path(temp)/"verified.sqlite3",key)

    def _archive_metadata(self,archive:Path,key:str):
        with tempfile.TemporaryDirectory(prefix="glafira-backup-meta-") as temp:
            restored=restore_encrypted_backup(archive,Path(temp)/"verified.sqlite3",key)
        from .encrypted_backup import EncryptedBackup
        return EncryptedBackup(archive,1,restored.schema_version,restored.size_bytes,archive.stat().st_size,restored.sha256,"AES-256-GCM")

    def _make_manifest(self,backup_id,kind,created,completed,day,name,archive,result,key)->dict:
        payload={"manifest_version":_MANIFEST_VERSION,"backup_id":backup_id,"kind":kind,"created_at":created,"completed_at":completed,"local_day":day,"product":"GLAFIRA","source":"Core Lite SQLite","source_instance_id":self.source_instance_id,"application_version":self.application_version,"backup_mode":"full","data_range_start":None,"data_range_end":None,"migration_chain":[],"object_inventory":[{"name":"core_database","size_bytes":result.plaintext_size_bytes,"sha256":result.plaintext_sha256}],"retention_policy":{"automatic_limit":self.automatic_retention,"manual_limit":self.manual_retention},"storage_location_id":name,"destination_id":name,"archive_name":archive.name,"format_version":result.format_version,"cipher":result.cipher,"schema_version":result.schema_version,"plaintext_size_bytes":result.plaintext_size_bytes,"archive_size_bytes":result.archive_size_bytes,"plaintext_sha256":result.plaintext_sha256,"archive_sha256":self._hash_file(archive),"verified":True}
        payload["authentication"]=hmac.new(self._manifest_key(key),self._canonical_json(payload),hashlib.sha256).hexdigest()
        return payload

    def _verify_manifest(self,path:Path,key:str)->dict:
        self._reject_reparse_components(path)
        if path.is_symlink() or not path.is_file(): raise ValueError("manifest path is not trusted")
        with path.open("rb") as stream: raw=stream.read(_MAX_MANIFEST_BYTES+1)
        if len(raw)>_MAX_MANIFEST_BYTES: raise ValueError("manifest exceeds size limit")
        manifest=json.loads(raw.decode("utf-8"))
        if not isinstance(manifest,dict) or manifest.get("manifest_version")!=_MANIFEST_VERSION: raise ValueError("manifest version is invalid")
        authentication=manifest.pop("authentication",None)
        if not isinstance(authentication,str) or len(authentication)!=64: raise ValueError("manifest authentication is missing")
        expected=hmac.new(self._manifest_key(key),self._canonical_json(manifest),hashlib.sha256).hexdigest()
        if not hmac.compare_digest(authentication,expected): raise ValueError("manifest authentication failed")
        if manifest.get("verified") is not True: raise ValueError("manifest is not verified")
        if (
            not isinstance(manifest.get("source_instance_id"),str)
            or not re.fullmatch(r"[A-Za-z0-9._:-]{1,128}",manifest["source_instance_id"])
            or not isinstance(manifest.get("application_version"),str)
            or not re.fullmatch(r"[A-Za-z0-9.+_-]{1,64}",manifest["application_version"])
            or manifest.get("backup_mode")!="full"
            or manifest.get("data_range_start") is not None or manifest.get("data_range_end") is not None
            or manifest.get("migration_chain")!=[]
            or not isinstance(manifest.get("object_inventory"),list) or len(manifest["object_inventory"])!=1
            or not isinstance(manifest["object_inventory"][0],dict)
            or manifest["object_inventory"][0].get("name")!="core_database"
            or manifest["object_inventory"][0].get("size_bytes")!=manifest.get("plaintext_size_bytes")
            or manifest["object_inventory"][0].get("sha256")!=manifest.get("plaintext_sha256")
            or not isinstance(manifest.get("retention_policy"),dict)
            or manifest.get("storage_location_id")!=manifest.get("destination_id")
            or manifest.get("kind") not in {"automatic","manual","pre_update"}
        ): raise ValueError("manifest metadata is invalid")
        backup_id=manifest.get("backup_id")
        archive_name=manifest.get("archive_name")
        if not isinstance(backup_id,str) or len(backup_id)!=32 or any(c not in "0123456789abcdef" for c in backup_id):
            raise ValueError("manifest backup identifier is invalid")
        if archive_name != backup_id+".glafira":
            raise ValueError("manifest archive name is invalid")
        archive=path.parent/archive_name
        self._reject_reparse_components(archive)
        if (
            archive.is_symlink() or not archive.is_file()
            or archive.stat().st_size != manifest.get("archive_size_bytes")
            or self._hash_file(archive)!=manifest["archive_sha256"]
        ):
            raise ValueError("archive hash mismatch")
        return manifest

    def _verified_manifests(self,directory:Path)->list[dict]:
        if not directory.is_dir(): return []
        key=self.key_provider(); result=[]
        for path in sorted(directory.glob("*.manifest.json")):
            try: result.append(self._verify_manifest(path,key))
            except (OSError,ValueError,KeyError,UnicodeDecodeError,json.JSONDecodeError): continue
        return result

    def _inventory(self,directory:Path)->tuple[SnapshotRecord,...]:
        records=[]
        for m in self._verified_manifests(directory):
            created=datetime.fromisoformat(m["created_at"].replace("Z","+00:00"))
            records.append(SnapshotRecord(m["backup_id"],int(created.timestamp()),"automatic" if m["kind"]=="automatic" else "manual",True,int(m["archive_size_bytes"])))
        return tuple(records)

    def _apply_automatic_retention(self)->None:
        plan=plan_snapshot_retention(self._inventory(self.primary_destination),automatic_limit=self.automatic_retention,manual_limit=self.manual_retention)
        for item in plan.automatic_delete_candidate_ids: self._remove_snapshot(self.primary_destination,item)
        if plan.manual_review_candidate_ids: self._emit("manual_retention_confirmation_required","owner_confirmation_required")

    def _apply_storage_pressure(self,required_bytes:int)->None:
        records=self._inventory(self.primary_destination)
        plan=plan_snapshot_retention(records,automatic_limit=self.automatic_retention,manual_limit=self.manual_retention)
        protected=plan.protected_recovery_point_id
        if protected is None:
            raise OSError("storage limit cannot be met without a verified recovery point")
        oldest=sorted(
            (item for item in records if item.kind=="automatic" and item.snapshot_id!=protected),
            key=lambda item:(item.created_at_epoch_seconds,item.snapshot_id),
        )
        for item in oldest:
            if self._storage_used(self.primary_destination)+required_bytes<=self.total_storage_limit_bytes:
                break
            self._remove_snapshot(self.primary_destination,item.snapshot_id)
        if self._storage_used(self.primary_destination)+required_bytes>self.total_storage_limit_bytes:
            raise OSError("storage limit would require deleting manual or only verified snapshots")

    def _remove_snapshot(self,directory:Path,snapshot_id:str)->None:
        if not snapshot_id or any(c not in "0123456789abcdef" for c in snapshot_id): raise ValueError("snapshot identifier is invalid")
        item=next((m for m in self._verified_manifests(directory) if m["backup_id"]==snapshot_id),None)
        if item is None: raise ValueError("snapshot is not a verified inventory item")
        (directory/item["archive_name"]).unlink()
        (directory/(snapshot_id+".manifest.json")).unlink()

    def _validate_destination(self,directory:Path)->None:
        resolved=directory.resolve(strict=False)
        if resolved in {self.database_path.resolve(strict=False),self.database_path.parent.resolve(strict=False)}: raise ValueError("destination cannot be the live database directory")
        self._reject_reparse_components(directory)

    @staticmethod
    def _reject_reparse_components(path:Path)->None:
        for component in reversed((path.absolute(),*path.absolute().parents)):
            try: info=component.lstat()
            except FileNotFoundError: continue
            if stat.S_ISLNK(info.st_mode) or int(getattr(info,"st_file_attributes",0))&0x400: raise ValueError("destination contains an untrusted path component")

    @staticmethod
    def _check_writable(directory:Path)->None:
        descriptor,name=tempfile.mkstemp(prefix=".glafira-backup-write-check-",dir=directory)
        os.close(descriptor)
        Path(name).unlink()

    @staticmethod
    def _copy_file_atomic(source:Path,destination:Path)->None:
        fd,name=tempfile.mkstemp(prefix="."+destination.name+".",suffix=".copy-tmp",dir=destination.parent)
        temp=Path(name)
        try:
            with os.fdopen(fd,"wb") as output, source.open("rb") as input_stream:
                shutil.copyfileobj(input_stream,output,length=1024*1024)
                output.flush()
                os.fsync(output.fileno())
            os.link(temp,destination)
        finally: temp.unlink(missing_ok=True)

    @staticmethod
    def _write_manifest_atomic(path:Path,manifest:dict)->None:
        raw=BackupScheduler._canonical_json(manifest)
        if len(raw)>_MAX_MANIFEST_BYTES: raise ValueError("manifest exceeds size limit")
        fd,name=tempfile.mkstemp(prefix="."+path.name+".",suffix=".tmp",dir=path.parent)
        temp=Path(name)
        try:
            with os.fdopen(fd,"wb") as stream: stream.write(raw); stream.flush(); os.fsync(stream.fileno())
            os.link(temp,path)
            try: directory_fd=os.open(path.parent,os.O_RDONLY)
            except OSError: return
            try: os.fsync(directory_fd)
            except OSError: pass
            finally: os.close(directory_fd)
        finally: temp.unlink(missing_ok=True)

    @staticmethod
    def _canonical_json(value:dict)->bytes:
        return json.dumps(value,ensure_ascii=True,sort_keys=True,separators=(",",":")).encode("ascii")

    @staticmethod
    def _manifest_key(recovery_key:str)->bytes:
        if not isinstance(recovery_key,str) or not recovery_key or len(recovery_key)>128: raise ValueError("recovery key is invalid")
        try: raw=base64.b64decode((recovery_key+"="*(-len(recovery_key)%4)).encode("ascii"),altchars=b"-_",validate=True)
        except (ValueError,UnicodeEncodeError) as error: raise ValueError("recovery key is invalid") from error
        if len(raw)!=32: raise ValueError("recovery key must contain 32 bytes")
        return hmac.new(raw,_MANIFEST_DOMAIN,hashlib.sha256).digest()

    @staticmethod
    def _hash_file(path:Path)->str:
        digest=hashlib.sha256()
        with path.open("rb") as stream:
            for chunk in iter(lambda:stream.read(1024*1024),b""): digest.update(chunk)
        return digest.hexdigest()

    @staticmethod
    def _storage_used(directory:Path)->int:
        if not directory.is_dir(): return 0
        total=0
        for item in directory.iterdir():
            try:
                if item.is_file() and not item.is_symlink(): total+=item.stat().st_size
            except OSError: continue
        return total

    def _now(self)->datetime:
        value=self.clock()
        if not isinstance(value,datetime): raise TypeError("clock must return datetime")
        return value.astimezone()

    def _emit(self,event_type:str,code:str|None=None,backup_id:str|None=None,destination_id:str|None=None)->None:
        if self.event_sink is None: return
        event=BackupEvent(event_type[:48],self._now().astimezone(timezone.utc).isoformat(timespec="seconds"),backup_id,destination_id,code[:48] if code else None,(code or event_type)[:120])
        try: self.event_sink(event)
        except Exception: return

    @staticmethod
    def _safe_error_code(error:Exception)->str:
        if isinstance(error,PermissionError): return "permission_denied"
        if isinstance(error,FileNotFoundError): return "destination_unavailable"
        if isinstance(error,FileExistsError): return "destination_conflict"
        if isinstance(error,OSError) and "space" in str(error).lower(): return "insufficient_space"
        if isinstance(error,ValueError): return "validation_failed"
        return "backup_operation_failed"
