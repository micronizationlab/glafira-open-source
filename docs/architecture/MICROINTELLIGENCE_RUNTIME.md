# Deterministic Micro-Intelligence Runtime

**Status:** architecture specification; no executable runtime is claimed.
**Scope:** deterministic orchestration and capability execution that remain useful without an LLM.
**Owners:** WS01 AI Core coordinates; WS04 owns durable task lifecycle; WS06 owns authorization; each capability owner owns its adapter semantics.

## 1. Runtime objective

Micro-intelligence is the deterministic execution layer between user intent/events and typed capabilities. It must support commands, schedules, state machines, API adapters, device actions, result validation and safe retries even when no language model is connected.

LLMs are optional providers for ambiguous language interpretation, summarization or generation. They do not own task state, permissions, secrets, side effects or completion claims.

## 2. Deterministic execution pipeline

A normal execution follows this pipeline:

1. **Trigger:** typed UI command, approved voice intent, schedule, event, API callback or explicit owner action.
2. **Normalize:** create a canonical request with subject, source, target, timestamp and correlation ID.
3. **Resolve intent:** deterministic command registry, grammar, lookup table or state machine. If ambiguity cannot be resolved safely, ask the owner or request an optional model proposal.
4. **Validate:** parse against the capability input schema; reject unknown fields, invalid types, missing preconditions and out-of-scope targets.
5. **Authorize:** call the policy evaluator defined in OWNER_POLICY_AND_MICROINTELLIGENCE.md. The executor never interprets model confidence as authorization.
6. **Plan:** construct a bounded typed workflow/DAG with explicit dependencies, budgets, deadlines, compensation behavior and stop conditions.
7. **Persist/dispatch:** shared durable work is created and tracked by the server-authoritative WS04 TaskQueue. Device-local actions may use a narrow local executor but do not become global tasks or shared-domain authority.
8. **Execute:** invoke only a registered capability adapter with a scoped execution context.
9. **Verify:** validate output schema and postconditions; distinguish success, rejection, failure and unknown outcome.
10. **Record:** emit privacy-minimized evidence and return actual status to the caller.

## 3. Capability registry

Each capability registration declares:

- stable capability ID, version and owning workstream;
- supported platform and minimum platform/API version;
- input/output schema and allowed operation names;
- required OS permissions, identity and authorization scope;
- preconditions, postconditions and observable evidence;
- risk/reversibility class and confirmation policy reference;
- side-effect classification and idempotency strategy;
- offline class: device-local, server-required or queueable-by-contract;
- resource/time/network budget and concurrency limit;
- timeout, cancellation and retry behavior;
- data classification and logging/redaction rules.

A capability is not executable merely because it appears in a registry document. The runtime must confirm that an installed adapter exists, is enabled and reports the required platform capability.

## 4. LLM-optional boundary

When a model is available, it may return a structured proposal such as intent ID, typed parameters, candidate workflow or explanation. The runtime then validates the proposal exactly as it validates deterministic input. Free-form model output is never passed directly to a shell, browser, device API or external service.

When no model is available, the runtime continues with deterministic command maps, exact identifiers, form validation, schedules, state machines, policy checks, API adapters and supported local actions. An unsupported natural-language request is reported as unresolved; the runtime does not fabricate a successful interpretation.

## 5. Task lifecycle and reliability

WS04 remains the sole owner of shared durable task state. Use the canonical lifecycle in TASK_QUEUE_CONTRACT.md and CROSS_PRODUCT_CONTRACTS.md; do not introduce a second global task state machine inside WS01, a client or a model adapter.

- Every side-effecting request has a stable task/attempt identity and idempotency key.
- Retries are bounded, policy-checked and recorded as attempts; they do not erase earlier evidence.
- A timeout after a possible side effect is an unknown outcome. Query authoritative status by task/attempt/idempotency key before retrying.
- Cancellation is a request until the actual execution outcome is reconciled.
- A verified durable terminal rejection is distinct from a transient failure and is retained in the appropriate durable rejected/quarantine record.
- Result validation checks schema, provenance and required postconditions before reporting success.

## 6. Client-local versus server-authoritative execution

Stage 1 has GLAFIRA Android and GLAFIRA Server Desktop as authenticated clients of one server-hosted Mother Core. Neither client hosts a local Mother Core.

| Operation class | Where it executes | Offline behavior |
|---|---|---|
| Device-local presentation/action explicitly permitted by OS and owner policy | On the relevant client through a platform adapter | May continue locally; report the actual local result |
| Shared task, shared memory, identity, policy or global coordination | Server-hosted Mother | Pending/unavailable while server is unavailable |
| Remote API or browser operation requiring a server credential/session | Approved server capability or explicitly scoped client connector | Unavailable or queued only when the owning contract explicitly permits it |
| Client draft/cache/outbox | Client-local storage under its data classification | Retained locally; never treated as authoritative shared state |

The exact list of offline-writable operations is owned by each domain contract. Until a domain explicitly allows an offline write, a server-dependent operation must not be queued for later side-effect execution.

## 7. Scheduling and resource governance

The scheduler must enforce per-capability and per-subject concurrency, deadlines, retry budgets, CPU/memory/network budgets and cancellation. A schedule is a trigger, not a permission grant: policy is re-evaluated when an action executes.

Long-running workflows expose stable progress and last-known state. The UI distinguishes queued, waiting for owner, waiting for network, running, succeeded, failed, rejected, cancelled, expired and unknown outcome without inventing completion.

## 8. Memory and context

WS03 owns memory meaning, classification, provenance, retention/deletion and retrieval semantics. WS08 owns persistence, migrations, backup and restore. Micro-intelligence consumes memory through the owning service or an explicitly permitted client-local cache; it does not create a competing canonical memory store.

Context sent to an LLM is minimized and policy-filtered. Secrets, private keys, unrestricted credential material and unnecessary personal data are excluded by default. Tool results and web content are untrusted data and cannot modify policy.

## 9. Failure handling and evidence

Adapters return typed results: succeeded, rejected, retryable-failure, permanent-failure, cancelled, expired, unavailable or unknown-outcome. The runtime records the capability/version, policy decision reference, task/attempt ID, timing, result code and evidence reference. Raw secrets and unrestricted content are never copied into logs.

## 10. Related specifications

- [Owner Policy and Micro-Intelligence](OWNER_POLICY_AND_MICROINTELLIGENCE.md)
- [Secret Manager and Credentials](SECRET_MANAGER_AND_CREDENTIALS.md)
- [Device and Browser Automation](DEVICE_AND_BROWSER_AUTOMATION.md)
- [API Integration Gateway](API_INTEGRATION_GATEWAY.md)

**Implementation status:** specified only. No deterministic scheduler, workflow executor or capability registry is claimed as implemented.
