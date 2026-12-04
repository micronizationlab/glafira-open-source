# GLAFIRA Agent — Security and Lifecycle Contract

**Status:** required design gate before implementing or distributing Agent.
**Primary owners:** WS06 identity/security, WS12 deployment/lifecycle; WS04 task lifecycle; WS14 worker enrollment/scheduling.

## Trust model

Agent is a separately installed node runtime on a user-approved computer or server. It is not trusted merely because it is enrolled or reports its own capabilities. The node operator controls the host; Mother controls assignment policy; Agent enforces local scope and resource budgets. No side may silently expand the other's authority.

## Enrollment

1. An authorized operator initiates enrollment from Mother Console or another approved owner-controlled client.
2. Mother issues a short-lived, single-use enrollment challenge bound to the intended node and requested capability set.
3. Agent generates a node key pair locally; private key material never leaves the node.
4. Enrollment completes only after challenge proof, owner confirmation and policy validation.
5. Mother stores node identity, public key, OS/runtime version, approved capability set, enrollment time and credential expiry.
6. Credentials are scoped to one node and one environment. No shared fleet-wide Agent secret.
7. Rotation, re-enrollment and recovery are explicit auditable operations.

## Task acceptance and execution

Agent accepts only a signed, versioned, unexpired manifest with:
- known task type and schema;
- exact resource/operation scope;
- permitted input/output references;
- policy version and signature key ID;
- CPU, memory, disk, network and wall-clock budgets;
- cancellation and result-submission rules;
- consent requirements and data classification.

Before execution, Agent verifies signature, expiry, replay/idempotency, local operator policy, capability availability, resource budget and consent. Unknown task types, unsigned tasks, expired tasks, excessive scope and over-budget tasks are rejected.

## Isolation

- Do not provide a general-purpose remote shell or unrestricted script executor.
- Start with a small allow-list of declarative tasks (e.g. capability report, bounded file hashing in an approved directory).
- Run task handlers under a dedicated low-privilege OS identity where supported.
- Use a per-task temporary workspace with explicit read/write mounts and no host-root access.
- Deny network egress by default; allow only declared destinations/protocols when the task requires it.
- Apply OS-level process, memory, CPU, disk and time limits where supported; report when a platform cannot enforce a limit.
- Separate privileged OS adapters from task parsing and network protocol code.
- Never mount user home, browser profiles, credential stores or private application data by default.
- Treat task inputs, files, model output and remote instructions as untrusted.

## Revocation, expiry and offline behavior

- Revocation blocks new task acceptance immediately after the node learns of it; short credential leases bound exposure while offline.
- Offline Agent may finish only a previously accepted task if the manifest explicitly permits completion while disconnected and local policy still permits it.
- No new assignment or privilege change is accepted offline.
- On reconnect, Agent fetches current revocation/policy state before accepting work and reconciles outstanding attempts.
- Expired credentials or manifests are rejected. Clock uncertainty must fail closed for privileged tasks.
- Pause stops new work and reaches a documented safe checkpoint; cancel is best-effort and reports whether work actually stopped.
- Mother records unknown outcomes and reconciles by attempt/idempotency key before retrying.

## Owner approval and agent lifecycle authority

- Mother may propose a new agent, its purpose, role and capability set, but only the owner may create/authorize a new agent. This includes temporary agents.
- Mother may propose role and permission changes. The owner must approve the role and scope before they become active; Core and the local execution boundary enforce the resulting capability manifest.
- Mother may assign work only to enrolled, owner-approved agents and only within the approved capability, project, data, resource and time limits.
- For a credible security threat, Mother may temporarily restrict an agent's ability to accept new work or access affected resources. The containment action must be narrowly scoped, time-stamped, evidence-backed and reported to the owner. It does not authorize permanent disablement or deletion.
- Ordinary disablement, retirement, replacement or deletion requires owner approval. Owner-authorized revocation must invalidate credentials and prevent new task acceptance; the audit record must retain actor, reason, target and policy version.
- Mother maintains a performance record from verified outcomes, including quality/correctness, reliability, speed, deadline adherence and frequency/severity of errors. A rating may guide task assignment proposals but cannot automatically grant/revoke permissions or alter the approved agent roster.
- Mother resolves disagreements by evidence review first, then independent review where useful; unresolved material disagreements and reserved decisions are escalated to the owner.

## Update and uninstall

- Packages are signed; Agent verifies publisher and artifact signature before installation/update.
- Updates use staged rollout, health check and rollback to last known-good version.
- Update channel and signing identity are distinct from Desktop and Mother Console.
- Uninstall revokes credentials, stops services and offers an explicit policy for local task artifacts/logs; no silent retention.
- SBOM, dependency provenance and vulnerability response are required for each release.

## Minimum acceptance tests

1. Invalid signature, expired manifest, unknown task type and replay are rejected.
2. Revoked node cannot accept a new task after revocation is observed.
3. Offline node cannot obtain new privileges or assignments.
4. Task cannot read outside allow-listed paths or write outside its workspace.
5. Egress is denied unless the manifest and local policy allow it.
6. CPU/RAM/disk/time budgets are enforced or unsupported enforcement is surfaced.
7. Pause/cancel/timeout/reconnect produce correct lifecycle states and no duplicate side effect.
8. Private keys are not present in logs, crash reports, task payloads or backups in plaintext.
9. Update signature failure prevents installation; failed update rolls back.
10. A clean reinstall cannot reuse revoked credentials.

No Agent OS target, sandbox implementation or cryptographic library is selected here; each needs platform-specific threat review and ADR.
