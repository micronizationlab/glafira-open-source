# Product Scope Freeze — GLAFIRA Open Source

**Status:** owner-approved scope boundary; topology clarified 2026-12-05  
**Normative decisions:** [ADR-0006](adr/0006-consolidated-owner-decisions-and-v1-scope.md), with Stage 1 topology supersession in [ADR-0007](adr/0007-core-server-bridge-security-release-decisions.md) and [ADR-0005](adr/0005-android-mother-desktop-sync-policy.md).  
**Authenticated client applications:** GLAFIRA Android and GLAFIRA Server Desktop. The server-hosted Mother Core is the sole shared-data and identity authority.

## Scope precedence and topology clarification

The owner-approved 2026-12-05 topology clarification controls over older topology descriptions in this document and conflicting local-Core statements in legacy architecture documents, contracts and ADRs. The active topology is server-hosted Mother Core with Android and Server Desktop as authenticated clients. Windows Core Lite + SQLite is not an alternate authority or production fallback; a retained Core Lite harness is development/test-only and non-authoritative. Compatible protocol, security, retention and recovery constraints remain active where explicitly retained below or in the applicable approved ADR.

- GLAFIRA Mother main Core runs on the server with the three owner-selected autonomous language models, persistent memory/data storage, bot containers and isolated workspaces.
- GLAFIRA Android and GLAFIRA Server Desktop are the two authenticated client applications and authenticated clients of that server-hosted Mother.
- Server Desktop provides the ordinary Desktop user-facing capabilities plus server-administration modules.
- Later ordinary GLAFIRA Desktop is a build/profile from the same modular codebase with server-administration modules excluded.
- The server is execution infrastructure, not a third user-facing application.
- Server Desktop does not host a local Mother Core sidecar. Android and Server Desktop do not become authoritative Core instances.
- During server outage, Android may use its owner-only local credential vault, settings, notes/drafts, permitted files, Android OS-authorized phone operations and optional installed local inference. Server-dependent tasks remain pending/unavailable; no silent local authority failover is permitted.

Any older statement in this file describing Stage 1 as Android + local-Core Mother Desktop, two independent local authoritative cores, or a server-free test configuration is superseded and must not be used as implementation authorization.

## Architecture labels and whole-project scope

“Stage 1” and “Stage 2” are architecture/deployment labels only. They are not project phases, a delivery sequence, priority gates or a reason to defer work. The Stage 1 label identifies the server-authoritative Mother Core topology with Android and Server Desktop as authenticated clients. The Stage 2 label identifies additional deployment/runtime capabilities of the same project architecture; it does not describe a later migration from Windows Core Lite. All non-frozen project capabilities are evaluated and advanced in parallel within their own owner-approved boundaries. Ordinary GLAFIRA Desktop remains a separate product/build profile derived from the shared modular client codebase. RRS and WS13–WS16 remain frozen under the explicit scope boundary until the owner authorizes reopening; this is not a scheduled project phase.

**Mandatory scope statement: RRS is out of scope until v1.0 and explicit reopening.**

This scope statement does not select server hardware, hosting provider, operating system or deployment supervisor, and does not claim that the server runtime or any client feature is already implemented. Do not infer that paid hosting is mandatory.

## Active first-stage scope

- GLAFIRA Android client on the phone.
- GLAFIRA Server Desktop client on Windows, including ordinary desktop user capabilities and approved server-administration modules.
- GLAFIRA Mother main Core hosted on the server; server is authoritative for server-side identity, device trust, permissions, task lifecycle, memory/project data, agent execution and audit according to domain contracts.
- The three owner-selected autonomous language models hosted/managed as server-side model runtimes; exact model identities, revisions, runtime and capacity must follow their approved model decisions and implementation evidence.
- A versioned, authenticated Bridge/API boundary between Android, Server Desktop and server-hosted Mother. Bridge transports/synchronizes; it does not grant authority.
- Explicit Android-local storage for the owner-only credential vault, settings, permitted phone-operation state, presentation state, cache, drafts and durable outbox. Client-local data does not become server-authoritative.
- Server-authoritative task execution with durable state, idempotency, bounded retries, checkpoints, cancellation/reconciliation and safe restart recovery.
- Domain-specific synchronization, acknowledgements, tombstones, conflict handling, retention and offline semantics must be specified before implementation. The owner-approved 1 MiB configurable outbox limit and queue-full behavior apply to the Android client outbox only; they do not depend on or reinstate the former Mother Desktop endpoint, and no equivalent Server Desktop limit is approved. The owner-approved 90-day full synchronization-journal retention without archive is retained as a Stage 1 requirement and mapped to server-owned storage under the 2026-12-05 Stage 1 clarification to ADR-0006; it does not reactivate Mother Desktop as journal authority. Exclude secrets before journal persistence. Implementation must follow the reconciled ADR-0005/ADR-0006 wording and the server-side synchronization contract.
- Three memory levels: short-term dialogue, long-term owner facts and current project/task memory, with a declared server/client ownership and privacy policy for each.
- Model routing among explicitly approved local/remote providers; each external-provider action requires explicit approval and policy-controlled data egress.
- Privacy controls, secure OS credential storage, encrypted backup and guided restore, mapped to the server/client data boundaries.
- Tauri 2 + Rust for the Windows Server Desktop client shell, subject to exact dependency/version/license checks. Tauri does not supervise or host the server Mother Core.
- Reliable single-agent task execution only within the approved initial vertical slice; broader Agent/node capabilities remain separately scoped and gated.

This is the active requirements boundary, not a claim that these features are already implemented or accepted. The Implementation Register and executable tests determine implementation status.

## Frozen until v1.0 or a later explicit owner decision

- RRS federation and distributed compute.
- WS13 External Kadrovik/OSINT, WS14 Internal Kadrovik/network workforce, WS15 Token economy and WS16 B2B campaigns.
- Token ledger implementation, balances, issuance, rewards, purchases, transfers and economic circulation.
- Node contribution, public/third-party nodes, commercial proxy infrastructure and distributed task rewards.
- iOS, voice assistant/wake word/background voice and AI Scout.
- Shared/team/family or automatic cross-device password vault. The owner-only Android local credential vault is approved for Stage 1 and is not frozen.
- External HR/OSINT, banking/sole-proprietor finance and specialist professional-role products.

Frozen material is retained only under [experimental RRS documentation](../experimental/rrs/README.md) or marked as a frozen reference. It must not be treated as active roadmap work, implementation authorization or v1.0 acceptance criteria. The topology clarification does not reopen any frozen area.

## Reopening gate

A frozen area may be reopened only with explicit owner authorization, a new ADR and review of applicable legal, security, privacy, resource, economic and implementation boundaries. Stage 1/Stage 2 labels and acceptance evidence do not automatically reopen frozen scope.

## Server-authority architecture acceptance criteria

At minimum, acceptance evidence for the server-authoritative architecture must demonstrate:

1. Android and Server Desktop authenticate as distinct clients to the server-hosted Mother.
2. Server-side authorization is enforced independently of client UI state.
3. Exercise both outage states (internet available/server unreachable; and internet/server both unavailable). Verify the Android local credential vault, permitted phone operations and local functions remain usable; server-side tasks remain pending/unavailable and are not reported completed until Mother confirms completion.
4. Reconnection, retry and acknowledgement paths are idempotent and reconcile uncertain outcomes.
5. Server persistence, backup and restore are verified against the declared data ownership and key lifecycle.
6. Model execution, tool execution and agent work are bounded by explicit policy, resource limits and audit.
7. The vertical slice has reproducible tests and evidence; documentation or a narrow CI pass alone is not product acceptance.

Detailed protocol and deployment specifications remain prerequisites for the corresponding implementation work.