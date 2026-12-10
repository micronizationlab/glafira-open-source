# 08. Data & Backup

**Status: draft.** Defines persistence, file storage, backup, restore, migration and remote-storage adapters.

## Packages
08.01 Databases — structured data, settings, event log and migrations.
08.02 File storage — user/project files, attachments/media and metadata.
08.03 Backup — full/incremental, scheduling, integrity checks and encryption.
08.04 Recovery — device/data restore, migration and restore verification.
08.05 Remote storage — provider adapters, synchronization, conflicts and retention/cost controls.

## Candidate research
[SQLite](https://github.com/sqlite/sqlite), [PostgreSQL](https://github.com/postgres/postgres), [restic](https://github.com/restic/restic), [Kopia](https://github.com/kopia/kopia), [BorgBackup](https://github.com/borgbackup/borg), [MinIO](https://github.com/minio/minio).

Audit license/terms, encryption, integrity, portability, restore drills, mobile fit and storage costs. Verify MinIO's current licensing and distribution terms before considering adoption.


## Ownership boundary with WS03 and WS07

WS08 owns persistence/migrations, backup/restore contracts, manifests, encryption, retention, integrity checks and restore verification. WS03 defines what memory/knowledge means and its classification/retention/deletion semantics. WS07 transports changes and reconciles synchronization cursors/conflicts. A successful sync is not a backup, and a successful backup upload is not a verified restore.
