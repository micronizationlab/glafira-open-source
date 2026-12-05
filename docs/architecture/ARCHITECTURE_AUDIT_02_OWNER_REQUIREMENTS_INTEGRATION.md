# Architecture Audit 02 — Owner Requirements Integration

**Source:** owner-supplied architecture requirements collected 2026-12-03.
**Status:** integrated as proposed architecture and contract baseline. ADR-0001/0002 later accepted the v0.1 Core/server and Android client stack; implementation, remaining technology versions, legal decisions and production operation remain gated.
**Companion:** [Architecture Audit 01](ARCHITECTURE_AUDIT_01_PLATFORM_MVP_RECONCILIATION.md).

## 1. Confirmed logical architecture

The system is organized into five logical planes:

1. **GLAFIRA Core — brain and policies:** orchestration, identity/policy authority, durable task decisions, authorization and audit.
2. **Bridge — secure exchange:** authenticated device/server transport, pairing, synchronization and message delivery. Bridge is not an authorization authority.
3. **Thin clients — Android/Desktop/iOS:** user interaction, local permissions, status, approvals and bounded local operations. Android is first; Desktop follows its workstation role; iOS follows contract stabilization.
4. **Intelligence Center — models, knowledge and quality:** model routing, runtime adapters, approved knowledge retrieval, evaluation and quality measurement. Model output never authorizes side effects.
5. **Commercial Network — tokens, VPN, billing and B2B:** separately governed ledger, entitlement, payment and tenant-facing commercial domains.

These are logical planes, not five mandatory deployable services. Mother may begin as a modular monolith. Mother Console remains a separate privileged administration app and is not a sixth plane or an ordinary thin client.

## 2. Model and task routing

### Android local model profiles

| Profile | Candidate | Format / quantization | Context | Status |
|---|---|---|---|---|
| Primary | Qwen2.5-1.5B-Instruct | GGUF / Q4_K_M | 1,024 initially; 2,048 only after evidence | Selected v0.1 baseline in ADR-0001; device/release gates remain |
| Low-end | Qwen2.5-0.5B-Instruct | GGUF / Q4_K_M | 1024–2048 | Low-resource candidate |
| High-end | Qwen2.5-3B-Instruct | GGUF / Q4_K_M | 1024–2048 | Higher-capability phone candidate |

Runtime: llama.cpp is selected for v0.1 by ADR-0001. Output contract: structured JSON plus short user-facing text. Exact build revision, tokenizer/template, context allocation, license/distribution obligations, Android ABI, memory/thermal behavior and benchmark quality must be verified before release. The 0.5B and 3B model tiers remain candidates, not approved profiles.

### Specialized server candidates

- Coding: Qwen2.5-Coder 32B or DeepSeek-Coder-V2 33B.
- General analysis: Qwen2.5 / DeepSeek family.
- Complex reasoning: DeepSeek-R1 or another evaluated reasoning model.

Exact model revisions, licenses, quantization, serving runtime, hardware and cost remain open. Do not assume these large models run on Android.

### Workload placement

| Workload | Preferred execution |
|---|---|
| Small | Local Android |
| Medium | Server quantized model |
| Heavy | Server full model or evaluated fine-tuned LoRA |
| External Premium / special task | Optional external API, only under policy and user-visible data-sharing rules |

Local Qwen is the primary phone path. DeepSeek is an eligible model family for evaluated local/server alternatives; it is not an implicit requirement to download an unspecified model to Android. External APIs are fallback/premium/special-task adapters, never mandatory dependencies.

Router decisions consider task class, device RAM/thermal/battery/foreground state, network, privacy classification, user consent, server capacity, latency and cost. Local-only mode must be enforceable. No silent remote fallback. If a route is unavailable, preserve task state and reconcile idempotently.

## 3. Typed intent output

The illustrative classifier result is:

```json
{
  "intent": "buy_tokens",
  "amount": 1000,
  "confidence": 0.93,
  "requires_server": true
}
```

The production envelope must additionally carry schema version, request/task ID, parameters with explicit units, origin, routing hint and idempotency key for side effects. Confidence is not permission. A buy request is only a proposal; Core validates account, amount/unit, quote, policy and exact user approval before any payment/ledger operation.

## 4. Contracts v1 and generated SDKs

Canonical assets are under `contracts/v1/`:
- `openapi.yaml`: provisional HTTP surface; transport deployment remains subject to ADR.
- `jsonschema/*.json`: canonical machine-validated request/event schemas.
- `tests/compatibility/`: valid, invalid, replay, authorization and compatibility fixtures.
- `generated/kotlin/`, `generated/swift/`, `generated/csharp/`: reproducible outputs only after generator, version, templates and consumer ownership are recorded in an ADR.

Do not hand-write generated DTOs or commit empty placeholder directories. Generation must be deterministic, compile on supported toolchains, fail on schema drift and run compatibility tests. Breaking changes require a major contract version and migration window.

## 5. Kadrovik separation

**Kadrovik.Internal (WS14):** trust score/reputation evidence, device/node routing, honeypot results, task assignment eligibility, verification and anti-fraud. It does not own identity, global task lifecycle or token balance. Trust scores are explainable decision-support signals with evidence, freshness, appeal and false-positive monitoring; no opaque irreversible penalties.

**Kadrovik.External (WS13/WS16 boundary):** OSINT, candidate reports, company checks, B2B API and legal disclaimers. Public-source access does not by itself establish a lawful purpose. The baseline OSINT bot is limited to public/authorized sources and cannot access private personal data. Any person-related report requires a separately approved lawful-purpose, minimization, source, retention, correction and contestability workflow. External reports do not feed Internal trust scoring by default.

## 6. Trace and audit event

Required fields: `trace_id`, `user_id`, `device_id`, `agent_role`, `tool_called`, `input_hash`, `output_hash`, `policy_decision`, `tokens_spent`, `latency`, `model_version`, `reviewer_decision`, `timestamp`.

Identifiers are opaque scoped references/pseudonyms in telemetry, not raw personal identifiers. Hashes are content digests, not reversible storage. `tokens_spent` means model/inference token usage; commercial ledger debits are separate immutable postings and must be linked by reference, not inferred from this field. Policy and reviewer decisions are separate. General logs must not store raw prompts, outputs, tool arguments or secrets.

## 7. Data and ledger

Initial logical data entities/tables: `users`, `devices`, `tasks`, `task_assignments`, `task_consensus`, `token_ledger`, `trust_events`, `honeypot_results`, `audit_logs`. This is a logical starting inventory, not a final physical schema. Identity, devices, task lifecycle, worker evidence, ledger and audit have distinct ownership and migrations.

Token operation types:
- `purchase`
- `task_reward`
- `vpn_spend`
- `ai_spend`
- `osint_spend`
- `referral_bonus`
- `penalty`
- `expiration`
- `burn`

The ledger is append-only; balances are projections. Use idempotency uniqueness, concurrency-safe account sequencing/locking or equivalent serializable invariant enforcement, atomic balanced postings and reversal entries. A race condition must never permit duplicate spending, overspend or lost updates. `penalty`, `expiration`, `burn` and a reversible hold are distinct operations with separate policy, notice and appeal. Token classification, rates, sale, transfer, expiry and production billing require legal/accounting and owner approval.

## 8. Agent least-privilege baseline

| Agent | Allowed | Explicitly denied / gated |
|---|---|---|
| VPN Agent | Read own/current VPN entitlement and permitted profile status | Spend tokens, mutate ledger, issue or extend own entitlement |
| OSINT Bot | Read public and specifically authorized sources | Access private personal data, credentials, leaked/private sources or unrelated user memory |
| Procurement Bot | Read scoped sales and stock/inventory | Change prices, issue refunds or place orders without exact approval and execution-time policy |
| Code Bot | Read/write files in assigned sandbox/worktree; propose patches | Arbitrary shell/command execution, host escape, unrestricted network or secrets access |

Permissions are enforced by Core and the execution boundary on every call, not by prompt text. Scopes are resource/action-specific, expiring and revocable. Approval binds to exact action, arguments, target and expiry. Denials and attempted privilege escalation are audited.

## 9. Implementation slices and proposed commit themes

- `feat(android): local intent router` — typed local classification, schema validation, confidence handling, local/server routing hints; no side-effect execution authority.
- `fix(core): token ledger race condition` — concurrency and idempotency invariants, race/replay tests, balanced atomic postings.
- `docs(kadrovik): internal trust score spec` — evidence, calibration, fairness, appeals and separation from External.
- `chore(contracts): generate kotlin DTOs` — only after generator ADR and reproducible generation/compile/drift checks. Swift/C# follow supported consumers and same generator policy.

These are suggested change categories, not claims that code changes already exist.

## 10. Acceptance gates

1. Intent JSON passes schema validation; malformed/unknown intent is rejected safely.
2. Confidence never bypasses Core policy or exact approval.
3. Local-only mode produces no inference egress; external routing is explicit and auditable.
4. Router correctly separates small/local, medium/quantized server, heavy/full-or-LoRA server and optional external premium.
5. Agent negative tests prove each forbidden operation is denied server-side.
6. Ledger concurrency/replay tests prove no duplicate postings, overspend or invariant break.
7. Trust-score tests cover calibration, evidence provenance, Sybil/collusion, false positives, appeal and score decay/freshness.
8. External OSINT tests prove tenant isolation, source provenance, data minimization and no unauthorized personal-data access.
9. Trace schema rejects raw content/secrets and preserves correlation across Core, Bridge, Intelligence Center and Commercial Network.
10. Compatibility fixtures and generated SDKs are reproducible once the generator ADR is accepted.

## 11. Explicitly unresolved

ADR-0001 selects the v0.1 model artifacts/profiles and FastAPI/PostgreSQL/Redis/Ollama baseline; ADR-0002 selects the Python/Kotlin boundary. The server model's full immutable Ollama manifest digest, production distribution/release clearance, hardware, hosting provider, API generator, OpenAPI deployment, production database isolation, Trust Score formula, token rate/legal classification, OSINT source list, B2B price, payment provider and VPN operating model remain unapproved and require evidence plus separate owner decisions.


## Current integration-test scope clarification (owner decision, 2026-12-04)

The server/local model-placement and orchestration proposals in this document describe possible target capabilities. The current test deployment is only GLAFIRA Android on the phone plus GLAFIRA Mother Desktop on the Windows laptop. Mother Desktop contains a small local Mother core; Android has its own mobile core; both retain local SQLite. They connect through Bridge using REST + WebSocket. No third GLAFIRA Server application is required for this pair. Android continues locally while the laptop is off. Mother Desktop is authoritative for conflicts only on shared synchronized records; Android-only data remains local. See [ADR-0005](adr/0005-android-mother-desktop-sync-policy.md).

Do not interpret model-routing tiers labelled “server” as proof that a separate server is currently deployed or as a mandatory dependency of the current test pair. Local AI availability is device-specific; offline Android can use only models/services actually available on the phone.
> **Superseded for Stage 1 by the owner decision dated 2026-12-05:** The integration-test scope clarification immediately above records the historical 2026-12-04 Android + Mother Desktop local test proposal. Stage 1 is now GLAFIRA Android and GLAFIRA Server Desktop as authenticated clients of one server-hosted Mother Core. The former local cores, laptop-offline authority, Mother Desktop conflict preference and “no third Server” statements above remain audit history only and are not implementation authorization. Follow ADR-0006/ADR-0007 and the canonical P0.1 baseline.