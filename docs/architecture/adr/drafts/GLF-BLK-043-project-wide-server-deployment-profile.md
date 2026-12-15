# Proposed decision record — GLF-BLK-043 Project-wide server deployment profile

- **Status:** Proposed — owner selection recorded; operational evidence gates remain
- **Decision owner:** Repository owner
- **Decision date:** 2026-12-15
- **Selected deployment engine:** Podman
- **Related:** ADR-0001, ADR-0010, ADR-0014; GLF-BLK-006, 007, 026–029, 043

## Owner decision

The owner selected **Podman** as the project-wide OCI container engine for the server-hosted Mother Core deployment profile.

- Podman is selected with its rootless and daemonless operating model.
- OCI compatibility is the image/runtime boundary.
- Podman's project license is Apache-2.0; exact release, bundled component notices and image-by-image license evidence remain to be verified.
- Docker, Kubernetes and Ansible are explicitly not selected for this deployment decision.
- This decision does not select an orchestration layer, infrastructure-as-code tool, host OS, reverse proxy, or specific PostgreSQL/Redis/Ollama image tags.
- The server-hosted Mother Core remains the sole authority. Windows Core Lite remains a development/test harness only.

## Required deployment contract

The deployment profile must document and verify:
- rootless execution and daemonless lifecycle behavior;
- OCI image provenance and immutable digests;
- secret injection and TLS boundaries;
- network exposure and least-privilege policy;
- health/readiness and restart behavior;
- CPU, memory and storage limits;
- PostgreSQL backup consistency and restore;
- upgrade, rollback and disaster-recovery procedures;
- exact versions and notices for PostgreSQL, Redis, Ollama and all upstream images.

## Alternatives explicitly not selected

| Alternative | Owner decision |
|---|---|
| Docker | Not selected |
| Kubernetes | Not selected |
| Ansible | Not selected |

## Consequences and limits

Podman is REGISTERED as the selected deployment engine for GLF-BLK-043. This does not mean Podman is installed, configured, integrated, tested, or production-ready. Exact release pinning, image digests, host profile, network/security configuration, backup/restore drills and operational validation remain open evidence gates.

No code, dependency, deployment, manifest, lockfile or workflow change is authorized by this record.
