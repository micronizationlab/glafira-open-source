# ADR draft — GLF-BLK-041 Central Mother identity authority, enrollment and recovery

- Status: Proposed — Core-owned identity selected in ADR-049; lifecycle and recovery evidence gates remain
- Date: 2026-12-15
- Related: ADR-0010, ADR-0012, ADR-0013, ADR-0016; GLF-BLK-017–020, GLF-BLK-041, GLF-BLK-048

> Requirements draft. The owner has selected Core-owned identity in ADR-049; this document retains the authority, enrollment and recovery contract. Keycloak and Authentik are rejected.

## Context and requirements

The current architecture has one logical owner/device identity authority: the server-hosted Mother Core. Android and Server Desktop are authenticated clients; local caches and external identity providers are never competing domain authorities. The Stage 1 and Stage 2 labels are architecture/deployment metadata, not project phases or an authority handoff. ADR-0013 defines Owner → Device → Session → Permission → Operation and explicit owner-approved enrollment; ADR-0016 defines the owner-authentication cryptographic boundary. ADR-0020 and GLF-BLK-048 separately address Android chat authority/consent and Ed25519 key compatibility; neither creates a second authority.

## Decision

The owner selected **Core-owned identity** in ADR-049. Keycloak and Authentik are rejected; no external IdP is required. The following authority, enrollment and recovery contract remains controlling requirements and evidence for implementation.

1. **Exactly one active authority.** The server-hosted Mother Core is the sole authority for owner identity, device enrollment, session validity, permission grants and revocation. Windows Core Lite, if retained as a development/test harness, is non-authoritative and cannot share production credentials or become a second writer. No authority migration or client-elected authority is implied.
2. Clients hold device credentials and short-lived sessions only; cached identity and cached grants are informational and grant no server authority offline. A client may perform only explicitly device-local operations while disconnected.
3. Enrollment is owner-initiated and owner-confirmed, uses a cryptographically random single-use expiring challenge bound to the intended authority and device public key, and requires device proof-of-possession. Challenge consumption is atomic; replay, expiry, duplicate enrollment and authority mismatch fail closed. Enrollment grants explicit minimal initial scopes only.
4. The active authority authorizes every operation at execution and durable commit. Queued operations are reauthenticated and reauthorized on reconnect against current device status, session validity and permission policy; the original enqueue-time grant is not sufficient.
5. Revocation is committed by the active authority and takes effect for subsequent authorization checks. Every privileged operation checks current authority state at the authorization/commit boundary. Offline clients cannot claim current authorization, extend a session locally, or silently accept stale revocation state.
6. Recovery after loss of all usable sessions requires an independent owner proof path that is not itself a lost session, device credential or provider assertion alone. Recovery is rate-limited, replay-resistant, auditable and requires explicit owner confirmation. It revokes affected sessions and credentials before or atomically with issuing replacement enrollment authority. Never restore bearer tokens, copy private keys, or silently reinstate a revoked device.
7. Stage 1→Stage 2 migration transfers stable owner identifiers, device identifiers, public-key identities, device status, explicit permission grants and required audit provenance through a versioned, integrity-checked migration. It does not transfer bearer/session tokens, private keys, password plaintext, active challenges or transient recovery material. Sessions are invalidated and reissued by the new authority. Cutover has a single-writer boundary and a verified rollback plan; rollback must not resurrect revoked credentials or duplicate accepted operations.
8. **No external IdP is selected or required.** Core owns GLAFIRA owner/device lifecycle, operation permissions, device trust and Mother data authority. Any future external federation would require the owner's explicit reopening of the decision and a separate ADR; it must never receive GLAFIRA authority.

## Alternatives considered

| Alternative | Advantages | Risks |
|---|---|---|
| Mother-owned lifecycle with replaceable provider adapter | Preserves domain authority; provider-neutral | Requires explicit lifecycle and recovery contract |
| External IdP as sole authority | Mature account/session features | Moves device and operation semantics outside Mother |
| Separate local authority per client | Offline convenience | Split-brain identity and conflicting revocation |
| Defer central identity | No provider work now | Blocks authenticated multi-client server mode |

## Required evidence before implementation

State machine for owner/device/session/permission; enrollment/revocation/recovery sequence; offline semantics; migration mapping; audit event schema; threat model; recovery and revocation drills. The owner-selected authority is Core-owned identity; no external IdP comparison is open.

## Рекомендация (не решение)

Зафиксированный выбор владельца — **Core-owned identity** (ADR-049). Keycloak и Authentik отклонены; внешний IdP не требуется. GLAFIRA owner/device/session/permission authority остаётся в Core. Точные реализации, протоколы и библиотеки не выбраны; enrollment, revocation, recovery и threat-model evidence остаются обязательными до реализации.

## Component and license evidence

Все перечисленные компоненты — кандидаты, не утверждённые зависимости. Точные версии, ревизии, editions, прямые/транзитивные лицензии, notices и platform compatibility — **не подтверждено**. Root LICENSE публикует Apache-2.0; аудит лицензий зависимостей и notices остаётся в работе и должен быть завершён отдельно.

## Consequences

### Positive

Сначала фиксируются инварианты и проверяемые требования, затем сравниваются готовые решения; снижается риск преждевременной зависимости от неподходящего стека.

### Negative / trade-offs

Исследование и доказательства предшествуют выбору инструмента и могут отложить интеграцию.

### Security and privacy

Fail closed, least privilege, отсутствие секретов в логах и запрет неявного расширения полномочий.

### Accessibility and platform behavior

Пользовательские и операторские состояния должны быть объяснимы и доступны; ошибки не должны предлагать небезопасный обход.

### Performance, resource use, and cost

Численные утверждения принимаются только по воспроизводимым измерениям на целевых ОС/оборудовании.

## Validation and acceptance criteria

Критерии и тесты, перечисленные выше, должны быть воспроизводимы, документированы и проверены на целевой платформе до owner decision.

## Migration and exit strategy

Сохранять versioned contracts и обратимый путь; замена компонента не должна менять authority, данные или гарантии безопасности. Rollback должен учитывать уже принятые операции и не терять подтверждённые записи.



## Authority and lifecycle model

### Authority by stage

| Stage | Active authority | Client role | Offline rule |
|---|---|---|---|
| Current server-authoritative architecture | One server-hosted Mother Core | Android and Server Desktop are authenticated clients; Mother Core owns shared identity and policy | Clients may use permitted device-local data and queue eligible operations; no shared authority promotion |
| Stage 2 | One server-hosted Mother Core deployment | Android and Server Desktop are authenticated clients; Bridge/API is transport only | No server-authoritative operation without a currently validated authority/session |

The authority identity is a logical deployment identity, not an IP address, hostname, process ID, LAN discovery result or provider account. A deployment transition must explicitly bind clients to the new authority through the approved migration/pairing trust path. Discovery alone never changes authority.

### Entity states and invariants

- **Owner:** provisioned → active → recovery-locked (when recovery abuse controls trigger) → active after owner proof; deactivation/closure is an explicit owner-authorized lifecycle event. No client or provider can create a second owner authority by claiming the same external subject.
- **Device:** pending-enrollment → active → revoked. A revoked device is terminal for that public-key identity; re-entry requires a new owner-approved enrollment and a new key identity. Lost/replaced keys do not inherit the old device's trust.
- **Session:** issued → active → expired or revoked. Expired/revoked sessions are terminal and cannot be renewed. Renewal requires current device proof-of-possession and current owner/device status.
- **Permission grant:** absent → granted with explicit subject/resource/action/scope and bounded validity → revoked or expired. Default is deny; grants are not inferred from role names, provider groups or previous sessions.
- **Challenge:** issued → consumed, expired or revoked. Exactly one terminal transition is allowed; concurrent/replayed consumption must not produce multiple enrollments.

All transitions are serialized by the active authority and produce durable, privacy-safe audit events. Wall-clock timestamps alone do not establish ordering or authority; use authority-assigned identifiers/versions and transaction ordering.

### Enrollment contract

1. The owner starts enrollment from an already trusted administrative session or the independently approved first-owner provisioning/recovery path.
2. The authority issues a random, single-use challenge with explicit expiry, deployment/authority binding, intended device context and nonce. It contains no bearer token, private key or reusable password material.
3. The client proves possession of the corresponding Ed25519 private key over a canonical, versioned challenge transcript. The public key, algorithm, key identifier and transcript version are bound to the enrollment record.
4. The owner reviews the device identity and requested scopes and explicitly approves or rejects. Approval is not implied by scanning a QR code, network reachability, provider login or successful signature alone.
5. Challenge consumption, device creation and initial grants commit atomically. Failure leaves no partially trusted device or reusable challenge.
6. Duplicate requests are idempotently resolved by the enrollment transaction identifier; a retry cannot create a second device or broaden scopes.

The concrete QR/wire representation, cryptographic transcript encoding and UI sequence remain subject to the transport and Android key-compatibility evidence in ADR-020 and GLF-BLK-048. This ADR does not select a provider or cryptographic library.

### Session and operation authorization

- A session is bound to owner ID, device ID, authority deployment ID, issued scopes, issue/expiry times and a server-side revocation state.
- Session credentials are opaque, high-entropy, short-lived bearer material only where the transport contract requires it; clients store them in platform-protected storage. The authority stores only a verifier/hash where applicable, never a recoverable raw bearer token.
- Renewal requires proof of possession by the enrolled device key and re-checks owner status, device status, policy version and any required step-up condition.
- Every command is checked against current session, device, owner and permission state at execution and again at the durable commit boundary where a state change could race with revocation.
- The durable operation record carries identity references and authorization provenance, never session tokens or private keys. Queued work is reauthorized when delivered; stale or revoked work is rejected or quarantined with a durable reason.
- Session caps, password throttling and Stage 1 password recovery details remain governed by ADR-0016; this ADR does not silently alter those accepted parameters.

### Revocation and offline behavior

Revocation is an authority-side state transition, not a client-side cache deletion. The authority records actor, target, reason class, authority version and timestamp without logging secrets. Subsequent operations and session renewals are denied. Connected clients may be notified, but notification delivery is not the security control: every request is checked against authoritative state.

An offline client must not:
- perform shared or privileged operations as though its cached session/grants were current;
- renew or extend server-issued sessions using local time;
- clear a pin, replace an authority, or accept a new device identity automatically;
- replay queued operations without current reauthorization.

Device-local drafts and settings remain available according to ADR-0010. Shared mutations remain pending until the active authority validates them.

### Owner recovery contract

Recovery is a distinct, high-risk owner lifecycle operation, not ordinary login and not a provider password-reset shortcut.

- The recovery proof must be independent of all sessions and device credentials declared lost. The owner selected Core-generated recovery material with a stored verifier; no external cryptographic library is introduced for this capability. Recovery-flow threat-model, rate-limit and failure-injection evidence remains required before implementation.
- Provider authentication alone, email possession alone, LAN access, possession of a QR code, or an unauthenticated support request is insufficient proof of GLAFIRA owner authority.
- Recovery initiation is rate-limited and creates a short-lived, single-use recovery transaction. Replays and concurrent attempts cannot issue multiple replacement authorities.
- The owner must review the affected devices and confirm revocation/re-enrollment consequences. If the owner cannot be reliably authenticated, recovery fails closed; no support/operator backdoor is implied.
- Commit revokes the selected lost sessions/devices and all credentials explicitly covered by the recovery scope, increments the owner security version, and emits an audit event. Replacement enrollment follows the normal owner-approved enrollment flow.
- Recovery never restores old bearer tokens or exports/reconstructs private keys. A lost device is re-enrolled as a new device identity.
- Recovery after a suspected owner-account compromise may require broader session/device revocation. The exact blast radius and any recovery delay remain open owner decisions.

### Stage migration and cutover

1. Freeze identity writes on the Stage 1 authority for the migration window; clients may retain local queues but cannot mutate shared identity state during cutover.
2. Export a versioned, allowlisted identity snapshot: owner IDs/status, device IDs/status/public keys/algorithms, permission grants and required audit sequence/provenance. Exclude secrets and ephemeral challenges/sessions.
3. Verify snapshot integrity, schema version, record counts, uniqueness constraints, foreign-key relationships and monotonic authority version before import.
4. Import into Stage 2 Mother Core in a non-authoritative staging state; validate owner/device/grant relationships and revocation tombstones.
5. Perform an explicit cutover that activates exactly one writer. Rebind clients to the new authority using the approved authenticated transport/pinning flow; issue fresh sessions and reauthorize pending operations.
6. Reconcile queued operations using the existing ADR-0012 operation IDs, idempotency outcomes, tombstones and durable ACK rules. Do not mint new operation IDs merely because authority moved.
7. Retain a protected, integrity-verified pre-cutover snapshot and migration manifest for the approved rollback window. Rollback is a controlled authority transition, never simultaneous dual-write. Any rollback must preserve revocations and already committed operation receipts.
8. Close the migration only after reconciliation evidence is recorded. This sequence is a design contract, not evidence that migration or backup/restore is implemented.

### Audit event minimum

The authority must emit append-only, privacy-safe events for owner provisioning/recovery, enrollment request/approval/rejection, device activation/revocation, session issuance/renewal/revocation/expiry, permission grant/revocation/expiry, authority cutover and migration outcome. Each event records event ID, authority/deployment ID, monotonic sequence/version, actor and target references, event type, outcome/reason class and correlation ID. Never record passwords, bearer tokens, private keys, recovery secrets, full challenge contents or sensitive payloads.

## Threats and failure behavior

| Threat/failure | Required behavior |
|---|---|
| Replayed, expired or cross-authority enrollment challenge | Reject; no device or grant is created |
| Duplicate/concurrent enrollment request | One atomic outcome; no duplicate device or scope expansion |
| Device key loss or compromise | Revoke old identity; new owner-approved enrollment; never export old key |
| Stale/offline session or cached permission | Deny server-authoritative operation until revalidated |
| Revocation races with queued operation | Re-check at commit; reject/quarantine if no longer authorized |
| External IdP outage or account deletion | No fail-open; local domain authority and recovery policy remain explicit |
| Stage migration interrupted before cutover | Keep Stage 1 as sole writer; discard/repair staging import |
| Migration interrupted after cutover | One authority only; resume or controlled rollback preserving revocations/receipts |
| Recovery proof unavailable or ambiguous | Fail closed; no operator backdoor or automatic downgrade |
| Audit sink/storage failure | Security-sensitive transition fails closed unless durable audit is committed atomically |

## Required evidence before owner decision

Before an owner can decide on recovery mechanisms or provider comparison, produce:
- state-transition and sequence diagrams for first-owner provisioning, device enrollment, session renewal, revocation, owner recovery and Stage 1→2 cutover;
- canonical challenge transcript and replay/concurrency tests;
- explicit recovery threat model, proof-factor independence analysis, rate limits and lockout/availability trade-offs;
- migration schema/mapping with integrity checks, authority-version fencing, revocation preservation and rollback drills;
- audit-event schema, retention/access controls and secret-redaction tests;
- provider adapter boundary and outage/federation behavior, without assigning authority to the provider;
- compatibility evidence against ADR-0013, ADR-0016, ADR-0020, ADR-0012 and the proposed GLF-BLK-020 / GLF-BLK-048 constraints.

## Acceptance criteria

The draft is ready for owner review only when each item has reproducible evidence or is explicitly marked as an unresolved owner choice:
1. There is exactly one active writer/authority in every stage and during cutover.
2. Enrollment challenges are single-use, expiring, authority-bound and resistant to replay and concurrent consumption.
3. Device proof-of-possession is bound to the exact canonical challenge and public-key identity.
4. Owner approval is explicit and initial scopes are least-privilege.
5. Sessions are device-bound, short-lived, revocable and never migrated as identity.
6. Every privileged operation rechecks current authority, session, device and permission state.
7. Offline clients cannot claim current authorization or promote cached identity.
8. Recovery proof is independent of lost credentials, rate-limited, auditable and fail-closed; Core-generated recovery material and stored verifier are the owner-selected mechanism. Operational evidence remains open.
9. Migration preserves stable identity, grants, revocations, audit provenance and operation receipts without copying secrets or creating dual writers.
10. Provider failure never transfers domain authority or opens access.
11. No private key, bearer token, password or recovery secret appears in logs, exports or audit events.
12. No code/dependency/provider choice or production-readiness claim is implied by this draft.

## Owner decisions (P) — recorded 2026-12-15

The owner has answered all five P questions. These are binding product/security requirements for subsequent design work; they do not select an identity provider, authorize implementation, or change this ADR's lifecycle status.

1. **Owner recovery — independent recovery key.** At first-owner setup, create a dedicated recovery key. The owner stores it offline (paper copy and/or hardware token). Email and support-assisted recovery are not accepted. Recovery requires the recovery key plus proof-of-possession. Without the recovery key, the owner permanently loses access; this is an explicitly accepted risk. No provider reset or operator backdoor is implied.
2. **Recovery delay and notification.** Apply a 24-hour waiting period. Notify every active device. Where an existing device is available, require both the recovery key and confirmation from that device. If no active device remains, require the recovery key and completion of the 24-hour waiting period; no email/support substitute.
3. **Session lifetime and step-up.** Maximum session lifetime is 7 days. Require step-up reauthentication for recovery-key change, revoke-all-devices, data export and permission changes. Step-up accepts password, device biometric or recovery key, subject to the operation's available secure proof path. A step-up does not extend the 7-day maximum session lifetime.
4. **Compromise revocation scope.** Default compromise response revokes all sessions and all devices. Single-device revocation is allowed only when the owner explicitly selects that scope. If the recovery key is compromised, revoke all devices and require recovery-key replacement before normal owner administration resumes.
5. **External identity provider.** No external IdP is required in Stage 1; Core Lite owns GLAFIRA identity. Stage 2 Mother Core owns GLAFIRA identity. An external IdP may be introduced only at the owner's explicit request under a separate ADR. Federation claims are not accepted without a separate ADR. An external IdP never receives GLAFIRA owner, device, permission or operation authority.

### Consequences and implementation boundaries

- Recovery-key generation, encoding, entropy, backup format, secure verification, rotation and replacement UX require a separate technical design/evidence; this ADR does not select a provider or cryptographic library.
- The 24-hour delay must be enforced by the active authority and survive restart, clock rollback and concurrent recovery attempts. Notifications are best-effort delivery plus durable audit; notification failure must not silently shorten the delay.
- “All active devices” means all currently enrolled, non-revoked devices known to the active authority at recovery initiation; newly enrolled devices cannot be added during the pending recovery transaction.
- Session expiry is authority-enforced. Clients cannot extend sessions using local clocks or cached state.
- Biometric step-up is device-local proof gated by platform authentication; biometric templates never leave the device. Password/recovery-key step-up must not place secrets in logs or operation payloads.
- Owner selection of Core-owned identity is recorded in ADR-049. This requirements draft remains **Proposed** while lifecycle, recovery and security evidence gates remain; no implementation, external IdP, federation protocol or dependency is authorized.

## Approval

- Owner decisions P-1…P-5: Recorded; requirements fixed.
- ADR status: Proposed — owner selection fixed in ADR-049; lifecycle/security evidence pending.
- Owner decision date: 2026-12-15.
- Implementation authorization: Not granted.

## Governance boundary

Requirements/evidence draft; provider direction is fixed by ADR-049. No code, dependencies, manifests, workflows, RRS or WS13–WS16 changes. Voice remains frozen. No production-readiness claim.


## Implementation component options — owner decision recorded below

The authority choice is closed: identity lifecycle and authorization remain Core-owned. This section compares implementation approaches only. It does not reopen identity-provider selection, authorize a new dependency, or change the Proposed status.

| Capability | Option A — stdlib / existing stack | Option B — focused library or framework | Evaluation questions; no selection |
|---|---|---|---|
| Session management | Core-owned opaque session records, cryptographically random token material, expiry/revocation/version checks; Python `secrets`, `hashlib`, `hmac`, `datetime`, and existing persistence/transaction layer | Authlib session/token primitives or a narrowly scoped session package; framework middleware only as an adapter, never as authority | Token format, verifier storage, rotation, revocation latency, concurrency, cookie/bearer transport boundaries, license and maintenance |
| Permission checks | Explicit policy functions and typed domain records in Core; deny-by-default checks inside the transaction/operation service | Casbin (Python) or Oso as policy engine, with Core remaining policy owner and enforcement point | Policy expressiveness vs. reviewability, policy versioning, transaction-bound checks, auditability, policy migration, dependency footprint |
| Enrollment challenge | `secrets.token_urlsafe()` / `secrets.token_bytes()`, monotonic/UTC expiry handling, unique database row and atomic consume transaction | No dedicated package necessarily; a protocol/validation library only if canonical transcript encoding or schema validation warrants it | Entropy, challenge binding, single-use atomicity, replay/concurrency tests, expiry clock behavior |
| Recovery key | Core-generated high-entropy one-time recovery material; store verifier/hash rather than recoverable secret; existing `hashlib`/`hmac` or current `cryptography` primitives where needed | `cryptography` for envelope/signature/KDF primitives if the required operation is not already covered by accepted dependencies; dedicated secret manager only if operational custody requires it | Recovery-factor independence, verifier parameters, rotation, offline custody, key-loss behavior, secret redaction |
| Proof-of-possession | Existing accepted Ed25519 contract and current `cryptography` dependency where applicable; protocol transcript and signature verification remain Core domain logic | Alternative Ed25519 implementations only as candidates if platform/packaging evidence shows a gap; no replacement chosen | Existing Android key compatibility, canonical transcript, algorithm agility, constant-time/library guarantees, provenance and licenses |

### Boundary and reuse inventory

- Python standard-library candidates: `secrets` (challenge/session entropy), `hashlib` and `hmac` (verifiers and comparisons), `dataclasses` / typing (domain records), `datetime` / `time` (expiry semantics), `uuid` only where an identifier format is required. These do not provide persistence, policy lifecycle, or cryptographic protocol design by themselves.
- Existing repository decisions include Python 3.12, FastAPI, PostgreSQL/SQLite, Argon2id via `argon2-cffi`, and `cryptography` for the accepted Ed25519 verification path. Their presence does not prove that a separate session or policy library is needed.
- FastAPI dependency injection/middleware may transport an authenticated principal to Core services; it must not become an independent authorization authority.
- SQL transactions and uniqueness constraints may provide atomic challenge consumption and durable session revocation. Any implementation must demonstrate race-safe semantics across concurrent requests.
- Argon2id remains the accepted password-hashing foundation under ADR-0016; it is not a session manager, authorization engine, or substitute for independent recovery proof.

### Comparison and evidence required before selecting components

1. Produce a capability-to-requirement matrix proving whether stdlib plus current dependencies covers each capability without bespoke cryptographic construction.
2. For every proposed third-party package, record exact package/artifact, version, transitive tree, license/notices, maintenance/security history, Python 3.12 compatibility, platform support and reproducible lock evidence.
3. Threat-model session theft/replay, token database disclosure, concurrent revocation, permission TOCTOU, challenge replay, recovery abuse, device-key loss and authority migration.
4. Test atomic challenge consumption, session expiry/revocation under concurrency, permission change racing with commit, replayed proof transcript, recovery rate limits and audit redaction.
5. Compare operational burden and attack surface against the stdlib/current-dependency option. Do not add a dependency merely to wrap a small, auditable domain operation.
6. Preserve the rule that all privileged operation checks execute in Core against current authoritative state; library middleware or cached claims cannot grant authority.

### Non-decisions

The owner-selected implementation components are recorded in the following section: stdlib/current-stack sessions and enrollment challenge, Core policy functions, Core-generated recovery material with stored verifier, and Ed25519 via the existing `cryptography` dependency. Authlib, Casbin, Oso, dedicated protocol components, external crypto libraries for recovery, Keycloak and Authentik are rejected. Core-owned identity remains fixed. The ADR lifecycle status remains **Proposed**; implementation and security evidence gates remain open.


## Owner decision — implementation components (2026-12-15)

**Selected by the project owner; do not reopen or substitute these choices.**

- Session management: Core-owned sessions implemented with Python stdlib and the existing stack. Authlib is rejected.
- Permission checks: Core-owned policy functions. Casbin and Oso are rejected.
- Enrollment challenge: stdlib `secrets` plus an atomic database transaction. Dedicated protocol components are rejected.
- Recovery key: Core-generated recovery material plus stored verifier. No external cryptographic library is to be introduced for this capability.
- Proof-of-possession: Ed25519 using the existing `cryptography` dependency. Alternative implementations are rejected.
- Overall: Core-owned identity on stdlib plus the existing stack; no new dependencies. Keycloak and Authentik remain rejected.

This records the owner's component decisions; it does not authorize implementation in this ADR change, dependency changes, or a production-readiness claim. The ADR lifecycle status remains **Proposed**; no Accepted status is assigned.
