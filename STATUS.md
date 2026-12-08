# GLAFIRA / РРС — Project Status Register

**Baseline:** v0.1 MVP, owner-approved 2026-12-04.
**Meaning:** Active = in v0.1 delivery scope, not proof implementation is complete. Parked = retained backlog, no v0.x implementation. Frozen until v1.0 = explicitly excluded unless the owner changes scope.

## Architecture consistency status

**P0.1 documentation scan completed 2026-12-05.** On 2026-12-06 the owner approved additional decisions covering the owner's own computer as the initial server host, Android's three connectivity states and local credential vault, Qwen-led self-hosted multi-model routing, identity/authorization, 90-day operation retry validity and RPO/RTO targets. Their canonical reconciliation is in PR #151 and is not yet merged. Documentation decisions do not prove implementation or release readiness.

## Implementation register

See [docs/IMPLEMENTATION_REGISTER.md](docs/IMPLEMENTATION_REGISTER.md) for the audited distinction between implemented code, specifications, scaffolds and missing product functions. Android emulator instrumentation remains blocked until real product features and owner-attested evidence exist.

## Selected MVP baseline

**Stage 1 topology (controlling ADRs 0001, 0005–0008):** the owner's own computer is the initial server node for Mother Core, PostgreSQL and Ollama. Android and Server Desktop are authenticated clients; Server Desktop may coexist on the same computer as a separate process. Android also retains an owner-only local credential vault, settings, notes/drafts, permitted files, Android OS-authorized phone operations and optional local inference when Mother is unreachable. These local capabilities do not replace server authority for shared state. Client-local SQLite is not an authority fallback.


- Server: Python 3.12 + FastAPI modular monolith.
- Persistence: PostgreSQL is the source of truth; Redis is transient cache/rate-limit/short-lived coordination only.
- Server inference: Ollama + Qwen2.5-14B-Instruct Q4_K_M.
- Coding models for a later bounded coding workload: Qwen2.5-Coder-14B-Instruct and 7B-Instruct Q4_K_M.
- Android: Kotlin + llama.cpp + Qwen2.5-1.5B-Instruct GGUF Q4_K_M; initial context 1,024 tokens, 2,048 only after benchmarks.
- Coding workers: enabled only for explicit tasks in `.autonomy/tasks/active/*.json`, on GLAFIRA-created branches and exact allowed paths. No bot testing, reviewing, CI analysis, PR creation, deployment or merge.
- Stage 1 user-facing applications are **GLAFIRA Android** and **GLAFIRA Server Desktop**, both authenticated clients of the server-hosted GLAFIRA Mother Core. Android implementation may be sequenced first; that does not defer Server Desktop from the first-release platform boundary. Ordinary GLAFIRA Desktop, iOS and voice remain later/deferred scope.
- Qwen2.5-32B-Instruct Q4_K_M is a gated server upgrade, not the v0.1 default.

## Ownership rule

@micronizationlab is the accountable owner for every WS. A coding worker is assigned only when an active task contract exists under `.autonomy/tasks/active/` and GLAFIRA records the exact task branch and allowed paths. A task file is an instruction, not proof that a bot has started or completed work; report execution only with branch/diff/SHA evidence.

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
| WS07 Device Bridge & Network | Active minimal | @micronizationlab; implementer unassigned | Authenticated Android + Server Desktop client contracts to server Mother; deliver Android first, then Server Desktop connectivity | Pairing, authorization, contract and offline/reconnect tests for both clients |
| WS08 Data & Backup | Deferred implementation; mandatory pre-production release gate | @micronizationlab; implementer unassigned | Complete and evidence the PostgreSQL backup/restore drill before any real user data; see [Backup and Restore Verification](docs/architecture/BACKUP_RESTORE_VERIFICATION.md) | No automated restore drill yet |
| WS09 Client Applications & UI | Active — Android + Server Desktop Stage 1 clients | @micronizationlab; implementer unassigned | Implement Android's first real product flow, then the Server Desktop client boundary and administration UI; instrumentation remains gated | Current Android shell uses classic Views, not the ADR-selected Compose UI; Server Desktop client is not complete; production UI/model not integrated; instrumentation readiness BLOCKED |
| WS10 Voice & Multimodal | Parked | @micronizationlab; implementer unassigned | Preserve voice/OCR requirements for later | Depends on stable Core and separate model/voice license review |
| WS11 Observability & Quality | Active v0.1 | @micronizationlab; implementer unassigned | CI policy audit and Android test evidence | Physical-device thermal, battery and performance matrix |
| WS12 Deployment & Lifecycle | Active minimal — owner-operated server-hosted Mother | @micronizationlab; implementer unassigned | Specify and implement deployment of the server-hosted FastAPI Mother Core, PostgreSQL authority, Ollama model runtime, isolated bot/workspace execution and lifecycle controls on the owner's own computer. No rented server or paid cloud is required. | Exact server OS/hardware/supervisor/container runtime, deployment packaging, health checks, upgrade/rollback and recovery runbook remain unselected or unimplemented |
| WS13 External Kadrovik / OSINT | Frozen until v1.0 | @micronizationlab; implementer unassigned | Research only; docs/experimental/rrs/research/WS13_EXTERNAL_KADROVIK.md; issue #16 | Jurisdiction/source legal review, privacy/abuse review |
| WS14 Internal Kadrovik / Workforce | Frozen until v1.0 | @micronizationlab; implementer unassigned | Research only; [docs/experimental/rrs/research/WS14_INTERNAL_KADROVIK.md](docs/experimental/rrs/research/WS14_INTERNAL_KADROVIK.md); issue #17 | Consent, node security, anti-fraud and resource policy |
| WS15 Token Economy | Frozen until v1.0 | @micronizationlab; implementer unassigned | Research only; docs/experimental/rrs/research/WS15_TOKEN_ECONOMY.md; issue #18 | Legal classification, accounting, economics and security review |
| WS16 Kadrovik B2B Campaigns | Frozen until v1.0 | @micronizationlab; implementer unassigned | Research only; docs/experimental/rrs/research/WS16_KADROVIK_B2B.md | Depends on WS13–WS15 plus tenant/payment/legal gates |

## v0.1 delivery order

1. Android Compose shell + first real product flow (WS09); keep emulator instrumentation blocked until readiness evidence and owner attestation exist.
2. Server Desktop Tauri client shell, authenticated remote API/Bridge integration and approved server-administration UI (WS09); Server Desktop remains a Stage 1 first-release application, not a later product phase.
3. FastAPI server-hosted Mother Core skeleton and typed health/task API (WS01/WS04).
4. PostgreSQL schema/migrations; Redis transient use only (WS03/WS04).
5. Ollama server model runtime and routing adapter (WS02).
6. Authenticated Android + Server Desktop client paths to server Mother (WS06/WS07).
7. llama.cpp Android model spike under RAM/thermal/battery limits (WS02/WS09).
8. Server deployment and restore drill before real user data (WS08/WS12). The server may ultimately be owner-operated/self-hosted, but it is a separate server runtime; neither Android nor Server Desktop hosts an authoritative Mother Core.

## Acceptance gates

- Android CI: launch, first drawn frame, force-stop/relaunch state recovery, UI responsive at simulated 5% battery.
- Server Desktop: install/launch on the approved Windows build, authenticate to server Mother, verify the ordinary Desktop capabilities in the accepted Stage 1 scope through successful end-to-end user workflows (not rendering alone), exercise approved administration workflows, and verify privileged actions are enforced by server authorization rather than UI visibility.
- Model gate: exact revision + quantization digest; cold start, peak RAM, tokens/sec, thermal and battery measured on minimum phone.
- Core gate: health endpoint, typed task lifecycle, PostgreSQL persistence and restart recovery pass.
- Redis gate: losing Redis must not lose authoritative tasks or user data.
- Bot gate: one policy report per PR head SHA; forbidden paths fail. Owner-reserved changes require exact-head `/owner-approve <SHA>` attestation. Critical human-approval categories require explicit owner approval; a second trusted reviewer is not required. Ordinary compliant PRs may be merged under the standing single-owner delegation; worker, tester and reviewer bots cannot merge, branch protection is never bypassed, and auto-merge remains disabled.
- Scope gate: **RRS is out of scope until v1.0**. WS13–WS16 are frozen, archived under docs/experimental/rrs and cannot be assigned or implemented before Stage 1 acceptance and a new owner ADR.

**Last reconciled:** 2026-12-05. Update this file whenever scope, owner, task or blocker changes.