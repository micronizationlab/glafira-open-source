# GLAFIRA / РРС — Project Status Register

**Baseline:** v0.1 MVP, owner-approved 2026-12-04.
**Meaning:** Active = in v0.1 delivery scope, not proof implementation is complete. Parked = retained backlog, no v0.x implementation. Frozen until v1.0 = explicitly excluded unless the owner changes scope.

## Implementation register

See [docs/IMPLEMENTATION_REGISTER.md](docs/IMPLEMENTATION_REGISTER.md) for the audited distinction between implemented code, specifications, scaffolds and missing product functions. Android emulator instrumentation remains blocked until real product features and owner-attested evidence exist.

## Selected MVP baseline

- Server: Python 3.12 + FastAPI modular monolith.
- Persistence: PostgreSQL is the source of truth; Redis is transient cache/rate-limit/short-lived coordination only.
- Server inference: Ollama + Qwen2.5-14B-Instruct Q4_K_M.
- Coding models for a later bounded coding workload: Qwen2.5-Coder-14B-Instruct and 7B-Instruct Q4_K_M.
- Android: Kotlin + llama.cpp + Qwen2.5-1.5B-Instruct GGUF Q4_K_M; initial context 1,024 tokens, 2,048 only after benchmarks.
- GitHub bots: one read-only PR policy-audit scenario. No code-writing worker, review-comment bot, PR creator, deployment or merge.
- Android first; Desktop/iOS and voice are later phases.
- Qwen2.5-32B-Instruct Q4_K_M is a gated server upgrade, not the v0.1 default.

## Ownership rule

@micronizationlab is the accountable owner for every WS. A delivery implementer is **not assigned** unless a named GitHub assignee is recorded on an issue/PR. Do not imply that an agent is already executing a task without an assignment and evidence.

## Workstream register

| WS | Status | Responsible | Current task / next deliverable | Blockers |
|---|---|---|---|---|
| WS00 Governance | Active | @micronizationlab; implementer unassigned | Maintain STATUS, ADRs, AGENTS.md, policy and scope | Named implementers and issue-level acceptance criteria |
| WS01 AI Core | Active v0.1 | @micronizationlab; implementer unassigned | FastAPI modular Core; typed health/task API | No runnable Core service or approved API schema |
| WS02 AI Engines | Active v0.1 | @micronizationlab; implementer unassigned | Ollama/Qwen server adapter and llama.cpp/Qwen Android adapter | Runtime integration and hardware benchmarks |
| WS03 Memory & Knowledge | Active minimal | @micronizationlab; implementer unassigned | PostgreSQL owner/device/task/settings schema; no vector DB/RAG | Migrations, retention and deletion tests |
| WS04 Workflow & Task Management | Active minimal | @micronizationlab; implementer unassigned | Durable task state machine in PostgreSQL; Redis transient only | Retry, cancellation, idempotency and restart recovery |
| WS05 Integration Hub | Active — one scenario | @micronizationlab; implementer unassigned | Candidate policy regression tests in required-ci; trusted authorization audit in trusted-pr-policy-audit | Verify CI enforcement on each candidate SHA |
| WS06 Identity & Security | Active v0.1 | @micronizationlab; implementer unassigned | Owner/device auth and server-side authorization | Threat model, pairing and security tests |
| WS07 Device Bridge & Network | Active minimal | @micronizationlab; implementer unassigned | Authenticated Android ↔ FastAPI contract | Pairing, contract and offline/reconnect tests |
| WS08 Data & Backup | Deferred implementation; mandatory pre-production release gate | @micronizationlab; implementer unassigned | Complete and evidence the PostgreSQL backup/restore drill before any real user data; see [Backup and Restore Verification](docs/architecture/BACKUP_RESTORE_VERIFICATION.md) | No automated restore drill yet |
| WS09 Client Applications & UI | Active — Android first | @micronizationlab; implementer unassigned | Migrate the demonstration shell to Jetpack Compose and implement the first real product flow; instrumentation remains gated | Current shell uses classic Android Views, not the ADR-selected Compose UI; production UI/model not integrated; instrumentation readiness BLOCKED |
| WS10 Voice & Multimodal | Parked | @micronizationlab; implementer unassigned | Preserve voice/OCR requirements for later | Depends on stable Core and separate model/voice license review |
| WS11 Observability & Quality | Active v0.1 | @micronizationlab; implementer unassigned | CI policy audit and Android test evidence | Physical-device thermal, battery and performance matrix |
| WS12 Deployment & Lifecycle | Active minimal | @micronizationlab; implementer unassigned | Local/self-hosted FastAPI + PostgreSQL + Redis + Ollama profile | Compose, health checks, upgrade/rollback not implemented |
| WS13 External Kadrovik / OSINT | Frozen until v1.0 | @micronizationlab; implementer unassigned | Research only; docs/experimental/rrs/research/WS13_EXTERNAL_KADROVIK.md; issue #16 | Jurisdiction/source legal review, privacy/abuse review |
| WS14 Internal Kadrovik / Workforce | Frozen until v1.0 | @micronizationlab; implementer unassigned | Research only; [docs/experimental/rrs/research/WS14_INTERNAL_KADROVIK.md](docs/experimental/rrs/research/WS14_INTERNAL_KADROVIK.md); issue #17 | Consent, node security, anti-fraud and resource policy |
| WS15 Token Economy | Frozen until v1.0 | @micronizationlab; implementer unassigned | Research only; docs/experimental/rrs/research/WS15_TOKEN_ECONOMY.md; issue #18 | Legal classification, accounting, economics and security review |
| WS16 Kadrovik B2B Campaigns | Frozen until v1.0 | @micronizationlab; implementer unassigned | Research only; docs/experimental/rrs/research/WS16_KADROVIK_B2B.md | Depends on WS13–WS15 plus tenant/payment/legal gates |

## v0.1 delivery order

1. Android Compose shell + first real product flow (WS09); keep emulator instrumentation blocked until readiness evidence and owner attestation exist.
2. FastAPI Core skeleton and typed health/task API (WS01/WS04).
3. PostgreSQL schema/migrations; Redis transient use only (WS03/WS04).
4. Ollama server profile and model adapter (WS02).
5. Authenticated Android ↔ Core path (WS06/WS07).
6. llama.cpp Android model spike under RAM/thermal/battery limits (WS02/WS09).
7. Local/self-hosted deployment and restore drill before real user data (WS08/WS12).

## Acceptance gates

- Android CI: launch, first drawn frame, force-stop/relaunch state recovery, UI responsive at simulated 5% battery.
- Model gate: exact revision + quantization digest; cold start, peak RAM, tokens/sec, thermal and battery measured on minimum phone.
- Core gate: health endpoint, typed task lifecycle, PostgreSQL persistence and restart recovery pass.
- Redis gate: losing Redis must not lose authoritative tasks or user data.
- Bot gate: one report per PR head SHA; forbidden paths fail; high-risk requires a non-author human approval bound to the exact current head SHA; for owner-authored PRs, only an immutable owner `/owner-approve <exact-head-sha>` attestation may satisfy the owner gate; no PR-number exceptions and no auto-merge.
- Scope gate: **RRS is out of scope until v1.0**. WS13–WS16 are frozen, archived under docs/experimental/rrs and cannot be assigned or implemented before Stage 1 acceptance and a new owner ADR.

**Last reconciled:** 2026-12-04. Update this file whenever scope, owner, task or blocker changes.