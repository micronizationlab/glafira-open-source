# WS14 — Internal Kadrovik: Distributed Network Workforce Orchestrator

**Status:** architecture proposal. No server stack, reputation formula, reward rate, device capability standard, or worker implementation is approved.

## 1. Product boundary

Internal Kadrovik is a trusted control-plane service for coordinating opted-in GLAFIRA network nodes: phones, desktops, and self-hosted/VPS workers. It is not the external OSINT product and must not receive its person-search dossiers or customer report contents by default.

The service discovers eligible worker capabilities, assigns bounded tasks, verifies results, manages node reputation, and emits auditable reward events to WS15.

## 2. Core capabilities

### Node identity and enrollment
- Explicit owner-controlled enrollment, device identity, key rotation, revocation and session expiry.
- Separate user, device, worker-agent and task identities.
- Device ownership and operator consent must be established before work is offered.
- Re-enrollment and duplicate identities must not silently inherit reputation.

### Capability and resource profile
- Declare supported task types, OS/architecture, CPU/GPU/RAM, available storage, network class and software versions.
- Use short-lived, privacy-minimized capability reports; avoid collecting unrelated device telemetry.
- Capability claims are not proof of performance or integrity. Benchmark tasks and observed outcomes supplement self-reported data.
- Worker selection must respect user-defined CPU/GPU, memory, network, battery, storage, thermal and quiet-hour budgets.

### Skill-based task routing
- Match tasks to explicit capability requirements, reliability, latency, cost and current resource budget.
- Tasks are signed, scoped, time-limited, idempotent where possible, and carry input/output schemas and maximum resource limits.
- Workers receive only the minimum data needed for a task.
- Offer/accept/decline, pause, cancel, timeout, retry and result-submission states must be explicit.
- No silent remote command execution, unrestricted filesystem access, or arbitrary code execution on personal devices.

### Result validation and anti-fraud
- Validate schema, signatures, provenance, task completion and deterministic checks where available.
- Use redundant execution or independent verification for high-impact outputs.
- Controlled challenge/benchmark tasks may detect faulty or fabricated results, but must not deceive users into unsafe actions or collect unrelated private data.
- Detect Sybil patterns, collusion, replay, duplicate submissions, emulator farms and fabricated capability claims using proportionate signals.
- No single heuristic or hidden score should trigger irreversible exclusion or confiscation.

### Reputation and progression
- Maintain an explainable, versioned Trust Score with evidence, confidence, decay/recency and task-class context.
- Separate reliability, capability, security and policy-compliance dimensions instead of collapsing all behavior into one opaque number.
- New nodes start with limited task scope and earn access through verified performance.
- Proposed progression labels (Trainee → Specialist → Expert) are illustrative and require owner approval.
- Provide reason codes, notice, appeal, human review for severe sanctions, and a correction path for mistaken fraud flags.
- Do not use protected traits or unrelated personal behavior in reputation.

## 3. Security and user control

- Participation is opt-in and revocable. The user can pause work, cap resources, inspect task categories, and remove the node.
- Enforce least privilege, sandboxing, signed task manifests, secure transport, replay protection, output validation and audit trails.
- Separate control-plane commands from worker execution; the worker must independently enforce local policy.
- Never use a user's device for OSINT collection, person profiling, credential discovery, or sensitive-data processing by default. Such workloads require a separate explicit legal, safety and consent review and must not be smuggled into generic compute tasks.
- Protect against malicious task payloads, prompt injection, poisoned inputs, data exfiltration, dependency compromise and malicious coordinators.
- Reputation and payment records must be tamper-evident; do not expose private device telemetry to other participants.

## 4. Logical service boundaries

1. Node identity/enrollment and trust registry.
2. Capability and resource registry.
3. Task catalogue and policy gate.
4. Scheduler/skill-based router.
5. Worker protocol and task lifecycle.
6. Result validation and independent verification.
7. Fraud/risk signal engine and appeal workflow.
8. Reputation/progression service.
9. Audit/observability and operator console.
10. Reward-event publisher to WS15.

The orchestrator publishes signed, idempotent reward events. It does not directly edit user balances or define token supply.

## 5. Reward integrity

- Reward only after a task reaches a defined verified state.
- Distinguish offered, accepted, completed, verified, disputed, rewarded, reversed and expired states.
- Prevent duplicate rewards through idempotency keys and unique task/settlement references.
- Make clawbacks, disputes and reversals explicit ledger transactions; never silently rewrite history.
- Reward policy, task pricing and issuance limits belong to WS15 and require owner approval.

## 6. Acceptance evidence before implementation

- Threat model including Sybil, collusion, replay, fake benchmarks, compromised worker, malicious coordinator and denial-of-service.
- Worker consent, pause/revoke and local resource-budget tests.
- Task sandbox and data-minimization review.
- Measured routing quality and resource impact across minimum phones, desktops and VPS profiles.
- Result-verification false-accept/false-reject evaluation.
- Trust-score explainability, appeal and anti-discrimination review.
- Exactly-once economic settlement tests through WS15.
- Explicit owner decision recorded in ADRs.
