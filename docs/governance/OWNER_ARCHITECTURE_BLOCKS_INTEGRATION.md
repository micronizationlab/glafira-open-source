# Owner Architecture Blocks — Integration Register

**Date:** 2026-12-04  
**Status:** integration register; proposed additions are not automatically accepted architecture decisions  
**Decision owner:** repository owner  
**Scope:** GLAFIRA Open Source only  
**Change type:** documentation and governance planning; no runtime implementation

## 1. Purpose

This register translates the owner-supplied architecture-block proposal into repository artifacts and an implementation sequence. It is an index and reconciliation layer, not a replacement for the existing architecture, ADRs, contracts, workstream specifications or owner decision queue.

The source proposal recommends separating material into:

1. Architecture Decision Records (ADRs) for durable choices.
2. Module specifications for implementation requirements.
3. A scope-freeze register for active, experimental and frozen work.
4. GitHub Issues/milestones for actionable backlog.
5. Real policy/configuration/workflow files where implementation is authorized.
6. Separate implementation PRs with evidence and acceptance criteria.

Do not paste the source proposal wholesale into README. README remains an index.

## 2. Existing repository baseline — do not duplicate

The following artifacts already exist on the default branch and must be reused and reconciled:

| Concern | Existing authoritative or relevant artifact | Integration rule |
|---|---|---|
| v0.1 stack and model baseline | `docs/architecture/adr/0001-mvp-stack-and-models.md` | Do not create a duplicate Python/Core or model ADR. This ADR is owner-accepted for v0.1. |
| Python backend / Kotlin Android boundary | `docs/architecture/adr/0002-python-backend-kotlin-android-client.md` | Already accepted. Keep Python out of the Android production runtime. |
| ADR lifecycle and quality | `docs/architecture/adr/README.md`, `0000-template.md` | New material decisions use the existing ADR sequence and template. |
| Unresolved owner choices | `docs/architecture/OWNER_DECISION_QUEUE.md` | Reconcile conflicts here; do not silently mark proposed technologies accepted. |
| Product boundaries | `docs/architecture/PRODUCT_TOPOLOGY.md` | Reuse its distinction between Mobile, Desktop, Mother, Mother Console and Agent. |
| Cross-product authority and contracts | `docs/architecture/CROSS_PRODUCT_CONTRACTS.md`, `contracts/v1/` | Extend contracts instead of creating parallel authority models. |
| Overall target architecture | `docs/architecture/GLAFIRA_RRS_TARGET_ARCHITECTURE.md`, `MASTER_ARCHITECTURE.md` | Treat as architecture context; verify status and conflicts before promoting a proposal. |
| Backup and restore | `docs/architecture/BACKUP_RESTORE_VERIFICATION.md` | Extend existing requirements and verification plan; do not create a competing backup model. |
| Worker/tester and GitHub automation | `docs/architecture/CODING_WORKER_TESTER_SYSTEM.md`, `docs/architecture/CI_AUTOMATION.md`, `.github/ai-policy.json`, `.github/workflows/trusted-pr-policy-audit.yml` | Current accepted bot scope is narrow; do not expand permissions by documentation implication. |
| Agent permissions/security | `docs/architecture/AGENT_PERMISSION_MATRIX.md`, `AGENT_SECURITY_LIFECYCLE.md` | Reuse the existing least-privilege and role boundaries. |
| Model license evidence | `docs/architecture/MODEL_LICENSE_LEDGER.md` | Model runtime and model-weight licenses remain separate review items. |
| Mother Desktop | `docs/architecture/GLAFIRA_MOTHER_DESKTOP.md` (owner-provided architecture direction; documentation only; not implemented) | Keep Mother Console distinct from user-facing Desktop and Agent. |

## 3. Reconciliation of the supplied blocks

### 3.1 Already accepted decisions

These do not need duplicate ADRs:

- **Python Core / FastAPI modular monolith:** accepted in ADR-0001.
- **Native Kotlin Android; no Python runtime in Android production:** accepted in ADR-0001 and ADR-0002.
- **Qwen model baseline:** ADR-0001 records the v0.1 general model and separate Qwen2.5-Coder 14B/7B profiles. It does not establish one universal “Qwen2.5-Coder model core”.
- **PostgreSQL durable authority and Redis transient-only role:** accepted in ADR-0001.
- **Small, constrained GitHub policy-audit bot scenario:** accepted in ADR-0001 as trusted policy inspection, not autonomous code changes. The current workflow also publishes commit statuses and contains an exact-head squash-merge step with scoped write permissions; that merge capability expands the earlier read-only boundary and must be reconciled explicitly with ADR-0001.

### 3.2 Existing direction that still needs explicit owner reconciliation

| Supplied block | Current repository state | Required next step |
|---|---|---|
| Tauri/Rust Desktop | Tauri v2 appears as a target direction in architecture material and Mother Desktop documentation, but the Owner Decision Queue still asks whether to accept it or compare native Windows alternatives. | Resolve the queue item; then create a new ADR only if the owner confirms the decision and evidence requirements are met. |
| Qwen2.5-Coder as model core | Coder 14B and 7B profiles are already listed in ADR-0001. General-purpose and Android model choices are separately defined. | Clarify whether “model core” means coding-only default, general orchestration model, or a family of task-specific profiles. Update the model matrix and license ledger; do not collapse distinct roles. |
| GitHub Actions bot kit | Existing automation performs trusted policy inspection, publishes commit statuses, and includes an exact-head squash-merge step with scoped write permissions. The merge capability expands the earlier read-only boundary and requires explicit reconciliation with ADR-0001. | Any worker/tester/reviewer workflow expansion requires a separate security design, permission review, sandbox/budget model and owner approval. |
| Expanded Active MVP | The supplied list includes Token Ledger, VPN Entitlement, Kadrovik.Internal and Desktop Node. ADR-0001 currently places WS13–WS15 outside v0.x and defers Desktop/iOS; its original read-only bot boundary has since been expanded by the current trusted workflow's status publication and scoped exact-head merge step, which still requires explicit reconciliation. | This is a material scope conflict. Do not overwrite ADR-0001 or claim the expanded list is accepted until the owner explicitly resolves whether this is a new MVP baseline or a later phase. |
| Token Ledger invariant | Token/economy material exists, but ADR-0001 excludes WS13–WS15 from v0.x. | Preserve ledger invariants as a future design constraint; implementation priority depends on the scope decision and a dedicated accepted ADR/spec. |
| VPN entitlement Core-only | The authority boundary is consistent with ADR-0002 and product/security architecture: clients and VPN Agent must not mint or grant entitlements. | Consolidate the rule in the cross-product contract and a focused spec/ADR if it changes or adds a material invariant. |
| Backup & Recovery P0 | Backup/restore requirements and verification material already exist. | Retain P0 as a proposed delivery priority; reconcile the exact data inventory, encryption/key recovery, restore authorization and evidence with the existing backup specification. |
| Kadrovik Internal / External split | WS13 External and WS14 Internal already have distinct product/architecture documents. | Reuse these documents; do not create duplicate specifications. Confirm launch gates and scope separately. |
| Device fingerprint | ADR-0002 explicitly rejects covert hardware fingerprinting and requires random installation identifiers and scoped device-session identifiers. | Use privacy-preserving installation identity; do not implement IMEI/serial/MAC/advertising-ID collection. Expand only through an explicit privacy/security ADR. |

### 3.3 Scope freeze — draft reconciliation, not an accepted replacement

The supplied proposal suggests this scope:

- **Proposed active MVP:** Core, Bridge, Android, Desktop Node, Token Ledger, VPN Entitlement, Kadrovik.Internal alpha, Backup & Recovery baseline.
- **Proposed experimental:** Kadrovik.External OSINT, Intelligence Center, ChatGPT integration, minimal B2B API, advanced micro-tasks.
- **Proposed frozen:** iOS, Voice Assistant, SMM Specialist, Accountant, Medical/Scientific Consultant, Lawyer, Commercial Director, gamified UI, elaborate B2B cabinet, mass reviews/registrations, and purchase of 2× RTX 3090 before cloud validation.

This proposed scope is not yet reconciled with ADR-0001. In particular, ADR-0001 states that WS13–WS15 are outside v0.x, Desktop/iOS are later, and the current trusted PR policy workflow performs policy inspection, publishes commit statuses and includes a scoped exact-head merge step; broader worker/tester automation remains unapproved. The expanded MVP would change delivery commitments and must therefore be explicitly confirmed before it is promoted to an accepted scope freeze.

Until that confirmation, use the accepted ADR-0001 v0.1 baseline for implementation planning. Do not interpret this draft list as permission to start frozen or experimental work.

## 4. Artifact map and proposed repository structure

Use the existing repository layout and naming conventions. Prefer updating existing documents over creating parallel trees.

| Artifact type | Canonical location / action | Content |
|---|---|---|
| ADRs | `docs/architecture/adr/` | One decision per file, sequential numbering after ADR-0002; alternatives, evidence, consequences, owner approval and revisit conditions. |
| Core specification | [`specs/core/module.yaml`](../../specs/core/module.yaml), existing Core/architecture documents and `contracts/v1/` | Reconcile the machine-readable Core module spec and its ledger/entitlement constraints with the shared contracts before drafting any additional specification. |
| Android specification | Existing `docs/architecture/ANDROID_BACKEND_BOUNDARY.md` and Android docs | Auth, chat streaming, local model adapter, offline queue, native resource governor and client-side authority limits. |
| Mother Console specification | `docs/architecture/GLAFIRA_MOTHER_DESKTOP.md` (owner-provided architecture direction; documentation only; not implemented) | Owner administration UI; must remain separate from user-facing Desktop and Agent. |
| Desktop Node specification | Existing Agent lifecycle/security and product topology docs | Node enrollment, heartbeat, signed task manifest, bounded execution, resource limits and revocation. |
| Bot specification | Existing worker/tester system and CI automation docs | Threat model, trusted/untrusted workflow boundary, permissions, sandbox, budgets, audit and human approval. |
| Token invariants | [`specs/core/module.yaml`](../../specs/core/module.yaml), existing economy/contract material; add a focused spec only after scope confirmation | Reconcile the existing Core module's ledger constraints first; preserve append-only ledger, idempotency, no client mutation, reconciliation and audit. |
| VPN entitlement | [`specs/core/module.yaml`](../../specs/core/module.yaml), existing cross-product/security contracts; add focused spec if needed | Reconcile the existing Core module's entitlement constraints first; Core alone grants/revokes, while Agent validates and enforces but never issues or spends tokens. |
| Backup & Recovery | `docs/architecture/BACKUP_RESTORE_VERIFICATION.md` | Snapshot schema, encryption, key recovery, restore authorization, disaster scenarios and verification. |
| Scope freeze | New `docs/governance/MVP_SCOPE_FREEZE.md` after owner reconciliation | Active / experimental / frozen scope, explicit exclusions, change-control rule and superseded baseline links. |
| Release gate | New `docs/governance/RELEASE_GATE_CHECKLIST.md` after mapping current CI and verification evidence | Required checks, security/legal gates, backup restore proof, owner approval and release evidence. |
| Bot policy/config | Existing `.github/ai-policy.json` and trusted workflow | Do not create a second policy source such as `.github/ai-policy.yaml` without migration and compatibility plan. |
| GitHub issues/milestones | Repository issue tracker | Create actionable issues only after the scope and acceptance criteria are reconciled. |

The illustrative `docs/adr/` and `docs/specs/` tree from the source proposal is not copied literally: this repository already uses `docs/architecture/adr/`, existing workstream documents and `contracts/v1/`.

## 5. Backlog decomposition — proposed, not yet created as executable work

The source proposal's backlog should be converted into issues only after the scope gate is resolved. The following grouping prevents duplicate or premature work.

### P0 — governance and safety foundation

1. Resolve the expanded MVP scope against ADR-0001.
2. Consolidate the token ledger invariants and define their activation gate.
3. Consolidate Core-only VPN entitlement authority and negative client tests.
4. Reconcile Backup & Recovery P0 requirements with the existing verification document.
5. Define a release gate based on checks that actually exist; distinguish required evidence from planned checks.
6. Reconcile bot policy and workflow expansion with the current trusted policy inspection, commit-status publication and scoped exact-head merge behavior.

### P1 — product specifications and operational contracts

1. Core MVP requirements and vertical-slice acceptance criteria.
2. Android auth, server chat streaming, offline/reconciliation and resource governance.
3. Mother Console health/administration contract alignment.
4. Desktop Node enrollment, heartbeat, bounded execution and revocation.
5. Kadrovik.Internal and Kadrovik.External boundary and launch gates.
6. Model profile matrix, hardware envelope and license evidence.
7. Structured observability events, privacy redaction and retention.

### P2 — explicitly deferred or experimental domains

1. Kadrovik.External OSINT beyond its separately approved legal/safety scope.
2. Intelligence Center expansions not needed for the first vertical slice.
3. Minimal B2B API.
4. Advanced micro-tasks and additional autonomous roles.
5. Voice and other frozen roles only after an explicit scope change.

These are planning groups, not a claim that corresponding issues, milestones, code or workflows have been created.

## 6. GitHub bot policy — boundary to preserve

The source proposal describes worker, tester and reviewer workflows. This is a future design target, not permission to install autonomous agents or broaden repository write access.

Any future bot kit must:

- keep trusted policy evaluation separate from untrusted PR-controlled code;
- use least-privilege, repository-scoped permissions and short-lived credentials where practical;
- run candidate code only in an isolated, disposable environment with bounded network, CPU, memory, time and artifact access;
- treat model output as untrusted data and validate structured outputs;
- prohibit model-issued arbitrary host shell commands;
- keep secrets out of untrusted pull-request execution;
- require exact-head owner/human approval for privileged or high-risk changes;
- make audit logs and provenance available;
- never autonomously grant itself permissions, approve its own work or merge high-risk changes.

The current `.github/ai-policy.json` remains the policy source until an explicitly reviewed migration says otherwise. Do not create parallel YAML and JSON policy files.

## 7. Change-control rules

1. An existing Accepted ADR is not silently superseded by a new planning document.
2. A new decision receives the next unused ADR number; never reuse ADR-0001 or ADR-0002.
3. A proposed technology, scope item or priority is not accepted merely because it appears in a document or PR.
4. A specification does not prove implementation. Runtime capability requires code and reproducible verification evidence.
5. Documentation PRs, policy/workflow PRs and implementation PRs remain separate.
6. Do not create implementation issues for experimental/frozen items before the scope gate is resolved.
7. Update README only with links and concise project status; keep detailed requirements in their canonical documents.
8. Changes to accepted scope require an owner decision and a traceable ADR or explicit scope-change record.

## 8. Suggested PR sequence

| Order | PR | Scope | Gate |
|---|---|---|---|
| 1 | PR #40 — PR Gate regression runner and trusted merge workflow hardening | Execute required Python suites, preserve independent static-validation results, and add a trusted exact-head squash-merge step with narrowly scoped write permissions; this expands the previously read-only bot scope and must be reconciled with ADR-0001 and the accepted bot boundary | CI + Python regression checks; workflow and policy changes use the reserved-path owner gate |
| 2 | PR #44 — governance integration register and dependency-graph corrections | Map supplied blocks to existing repository artifacts, expose scope conflicts and validate dependency-edge semantics; workflow changes already on `main` are not part of this PR | Documentation/configuration checks; no product runtime changes |
| 3 | Scope freeze + release gate | Publish accepted active/experimental/frozen scope and evidence-based release checklist | Requires owner resolution of the ADR-0001 scope conflict |
| 4 | Focused ADR/spec reconciliation | Only decisions explicitly accepted by owner and not already recorded | One decision/spec concern per PR where practical |
| 5 | GitHub bot policy/workflow kit | Separate trusted policy, worker/tester/reviewer sandbox and permissions | Security review and explicit owner approval |
| 6 | Implementation slices | Core → Android → Mother Console / Desktop Node according to accepted critical path | Contracts, tests, recovery and release gates |

No PR in this sequence should combine unrelated documentation, workflows and application code.

## 9. Non-goals of this register

- It does not implement Core, Android, Mother Console, Desktop Node, Token Ledger, VPN, backup, Kadrovik or bot workflows.
- It does not authorize a model/runtime dependency or purchase of hardware.
- It does not create GitHub issues, milestones, labels, Actions workflows, secrets or policy changes.
- It does not change the accepted v0.1 scope in ADR-0001.
- It does not resume a paused project audit.

This register exists to make the next owner decisions and implementation PRs traceable, bounded and consistent with the repository's current accepted baseline.
