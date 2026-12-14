# ADR-0028 — Owner-managed persistent memory v0.1

- **Status:** Accepted for the Stage 1 implementation in Issue #485
- **Date:** 2026-12-14
- **Authority:** ADR-0010; Windows Core Lite remains the sole shared owner-memory authority

## Decision

Implement a deliberately small, deterministic, SQLite-backed owner memory store in Core Lite. Memory is separate from Android private notes, chat history, shared project/task records and task payloads. Only an authenticated owner can create, read, update, roll back, soft-delete or permanently purge an entry.

The implementation does not infer memory from conversations, prompts, model output, files or activity. No model, agent, background indexer, Bridge device session or external provider can write to this domain.

## Storage and version semantics

- Database schema v20 adds `owner_memory_entries` and `owner_memory_versions` in one transactional v19→v20 migration.
- Every create begins at version 1. Every update, rollback and soft-delete appends a new monotonically increasing version in the same SQLite transaction as the current-entry update.
- A rollback copies an earlier version into a new current version; it never rewrites or removes prior history.
- Delete is a soft-delete tombstone. The entry and all versions remain available to the owner for explicit restoration.
- Permanent purge is a separate owner-only route, requires the exact confirmation text `PERMANENTLY PURGE`, an expected current version, and a prior soft-delete. It deletes only the selected entry and its version history from the live database.
- Purge does not alter, rewrite or erase already-created encrypted backup archives. Backup retention remains governed by the existing backup policy; an old backup can still contain a previously purged memory entry until that backup expires under its normal retention rules.

## API and authority

Routes are under `/owner/v1/memory` and use the existing owner-session authentication and bounded `TaskApiRuntime`. Every operation revalidates owner authority in the same SQLite transaction as the read or write. Device-only Bridge sessions are denied. All responses are `Cache-Control: no-store`.

- Create, update, rollback, soft-delete and purge are explicit HTTP actions initiated by the owner.
- Lists return bounded summaries; detail and version routes return content only to the authenticated owner.
- Search uses literal substring matching; `%`, `_` and backslashes are ordinary characters, not SQL wildcard syntax.
- Title, content, source label, source reference, query and pagination are bounded. Unknown request fields are rejected.
- Optional provenance fields are stored only when supplied by the owner. The implementation does not invent source metadata.

## Privacy and egress

Memory content is not written to logs, prompts, chat history, analytics, task payloads or Bridge caches. The repository/API code has no model, network or provider integration. The only shared authority is the local Windows Core Lite database.

## Backup and storage security

The existing encrypted Core Lite backup operates on the whole SQLite database. The new tables therefore travel inside the existing authenticated AES-256-GCM backup archive without introducing a new archive format or key scheme. Regression tests verify that entries and version history survive encrypted backup/restore.

The live SQLite database is **not encrypted at rest by this change**. Its current local protection boundary is the Windows data-directory/profile ACL and host security. The encrypted backup protects backup archives, not the live database file. Do not describe this feature as database-at-rest encryption; that is a separate design/POC under Issue #518 and ADR-0027.

## Explicit exclusions

No automatic memory extraction, summarization, embeddings, RAG, vector database, cloud sync, cloud KMS, external provider, Android synchronization, chat transcript storage, new cryptography, new key format, Stage 2 PostgreSQL migration or arbitrary agent write path is introduced.
