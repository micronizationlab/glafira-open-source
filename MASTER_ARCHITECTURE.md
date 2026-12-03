# Master Architecture Proposal

**Status: conceptual draft; no component or technology is approved.**

## Logical layers
1. **Clients:** Android, Windows Desktop Hub, Windows Agent and iOS.
2. **Access and integration:** authenticated APIs, event transport, MCP/tool adapters and external connectors.
3. **Application services:** tasks/workflows, memory/knowledge, identity/permissions, backup and observability.
4. **AI coordination:** orchestration, agent lifecycle, context handling, decision verification and model routing.
5. **Execution providers:** local runtimes, remote model APIs, tools and isolated workers.
6. **Persistence and operations:** databases, file storage, backups, logs, metrics, packaging and updates.

This is a logical separation, not a prescribed deployment topology. Small installations may combine services; larger installations may separate them.

## Boundary rules
- Define contracts before coupling implementations.
- Keep provider-specific behavior inside adapters.
- Separate authorization policy from model-generated suggestions.
- Check permissions at the point of tool execution.
- Treat external inputs, retrieved documents and model output as untrusted.
- Audit security-sensitive actions.
- Make export, backup and restore independent of one vendor.
- Version APIs and data formats; document migrations.

## High-level request flow
Client → identity/authorization → task service → orchestration/context → policy-checked model/tool routing → execution → validation → persistence/audit → response.

A model cannot grant itself permissions. Sensitive actions require deterministic policy checks and, where configured, explicit user approval.

## Deployment profiles to investigate
Single-device/local-only; personal multi-device LAN; self-hosted remote access; hybrid local/cloud providers.

## Architecture decisions
Record alternatives, evidence, constraints, consequences, migration path and review date for every material choice.

## Separation from GLAFIRA AI HUB
No existing code, dependencies or design decisions are inherited automatically. Reuse requires independent provenance, license, security, fitness and maintenance review.
