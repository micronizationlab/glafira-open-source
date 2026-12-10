# Product Scope Freeze — GLAFIRA Open Source

**Status:** owner-approved scope boundary; topology clarified 2026-12-05  
**Normative decisions:** [ADR-0006](adr/0006-consolidated-owner-decisions-and-v1-scope.md), with Stage 1 topology supersession in [ADR-0007](adr/0007-core-server-bridge-security-release-decisions.md) and [ADR-0005](adr/0005-android-mother-desktop-sync-policy.md).  
**Stage 1 user-facing applications:** GLAFIRA Android and GLAFIRA Server Desktop.

## Scope precedence and topology clarification

The owner-approved 2026-12-05 topology supersession controls over older Stage 1 descriptions in this document and over conflicting Stage 1 topology statements in legacy architecture documents, contracts and ADRs. Until each affected document is reconciled on `main`, its conflicting local-Core, local-authority or Mother-Desktop-journal wording is historical and is not implementation authority. The active topology is server-hosted Mother Core with Android and Server Desktop as authenticated clients. This precedence does not erase compatible protocol, security, retention or delivery constraints; those remain active only where explicitly retained below or in the applicable approved ADR.

- GLAFIRA Mother main Core runs on the server with the three owner-selected autonomous language models, persistent memory/data storage, bot containers and isolated workspaces.
- GLAFIRA Android and GLAFIRA Server Desktop are the two Stage 1 user-facing applications and authenticated clients of that server-hosted Mother.
- Server Desktop provides the ordinary Desktop user-facing capabilities plus server-administration modules.
- Later ordinary GLAFIRA Desktop is a build/profile from the same modular codebase with server-administration modules excluded.
- The server is execution infrastructure, not a third user-facing application.
- Server Desktop does not host a local Mother Core sidecar. Android and Server Desktop do not become authoritative Core instances.
- During server outage, Android may use its owner-only local credential vault, settings, notes/drafts, permitted files, Android OS-authorized phone operations and optional installed local inference. Server-dependent tasks remain pending/unavailable; no silent local authority failover is permitted.

Any older statement in this file describing Stage 1 as Android + local-Core Mother Desktop, two independent local authoritative cores, or a server-free test configuration is superseded and must not be used as implementation authorization.

## Delivery order

1. **Stage 1 — Android + GLAFIRA Server Desktop + server-hosted Mother:** deliver the two client applications, the server-hosted authoritative Core and the authenticated Bridge/API boundary; validate one complete vertical slice and its outage/reconnection behavior.
2. **Subsequent Desktop profile:** derive ordinary GLAFIRA Desktop from the same modular client codebase with server-administration modules excluded, after the Stage 1 boundary and shared contracts are stable. This is not a separate Stage 1 application.
3. **RRS and frozen workstreams:** only after GLAFIRA v1.0 acceptance and an explicit scope-reopening decision. Until then, RRS and WS13–WS16 remain frozen.

**Mandatory scope statement: RRS is out of scope until v1.0 and explicit reopening.**

The order above does not select server hardware, hosting provider, operating system or deployment supervisor, and does not claim that the server runtime or any client feature is already implemented. Do not infer that paid hosting is mandatory.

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

A frozen area may be reopened only after both Stage 1 acceptance and GLAFIRA v1.0 acceptance evidence are approved, GLAFIRA v1.0 scope is explicitly reviewed, and a new ADR records applicable legal, security, privacy, resource, economic and implementation gates. Reviewing the v1.0 scope before acceptance, or accepting Stage 1 alone, does not authorize reopening.

## Stage 1 acceptance gates

At minimum, Stage 1 acceptance must demonstrate:

1. Android and Server Desktop authenticate as distinct clients to the server-hosted Mother.
2. Server-side authorization is enforced independently of client UI state.
3. Exercise both outage states (internet available/server unreachable; and internet/server both unavailable). Verify the Android local credential vault, permitted phone operations and local functions remain usable; server-side tasks remain pending/unavailable and are not reported completed until Mother confirms completion.
4. Reconnection, retry and acknowledgement paths are idempotent and reconcile uncertain outcomes.
5. Server persistence, backup and restore are verified against the declared data ownership and key lifecycle.
6. Model execution, tool execution and agent work are bounded by explicit policy, resource limits and audit.
7. The vertical slice has reproducible tests and evidence; documentation or a narrow CI pass alone is not product acceptance.

Detailed protocol and deployment specifications remain prerequisites for the corresponding implementation work.