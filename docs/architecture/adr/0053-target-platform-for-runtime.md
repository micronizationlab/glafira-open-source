# ADR-0053: Target platform for PostgreSQL and Podman runtime artifacts

- **Status:** Proposed — owner platform decision required; no runtime download is authorized.
- **Date:** 2026-12-20
- **Decision owner:** Project owner
- **Related workstreams/issues:** WS-12 Deployment & Lifecycle; GLF-BLK-043; ADR-0010; ADR-0052; `docs/dependencies/GLUE_PACK_MVP.md`

## Context and requirements

The Mother Core requires PostgreSQL as its authoritative persistence service. Podman is the owner-selected deployment/container runtime direction (GLF-BLK-043), but the host operating system, supported release and CPU architecture have not been fixed. The project identifies the owner's own computer as the initial physical server node; its OS, architecture and workload/resource envelope are not yet recorded.

A safe runtime acquisition must identify a specific upstream release and platform artifact, use the publisher's exact HTTPS download URL, verify a publisher-provided SHA-256 (or a digest independently derived from authenticated upstream release metadata), and record provenance and license evidence. A checksum for one OS/architecture must never be reused for another artifact.

This ADR selects only the host target. It does not select PostgreSQL or Podman versions, change the existing server architecture, authorize production deployment, or authorize downloading model weights or unrelated subprojects.

## Decision

**Pending owner selection.** Choose one host profile below and record it in the Approval section (or a dated owner-decision addendum). Before acceptance, record at minimum:

- OS/distribution and exact supported release;
- CPU architecture (for example, x86_64/amd64 or aarch64/arm64);
- whether PostgreSQL will be installed as a native host package or run as a pinned OCI image;
- whether Podman is required on that host and the supported installation channel;
- available CPU, RAM, storage and filesystem constraints needed for the PostgreSQL/Podman workload.

### Standard host profiles for owner consideration

| Option | Profile | Advantages | Risks / evidence still required |
|---|---|---|---|
| A | Ubuntu Server 22.04 LTS, x86_64 (amd64) | Broad vendor package and Podman documentation; established server ecosystem | Confirm support window, host compatibility, resource envelope and exact package channel |
| B | Debian 12, x86_64 (amd64) | Stable minimal server base; native PostgreSQL packages | Confirm required Podman release/channel and compatibility with the actual host |
| C | Ubuntu Server 24.04 LTS, x86_64 (amd64) | Newer LTS base and current package ecosystem | Confirm host support, package versions and operational compatibility |
| D | Owner's existing Windows host, x86_64 | May avoid introducing a separate server OS if this is the actual initial physical node | Exact Windows edition/build and virtualization support must be inventoried; Podman machine introduces a Linux VM and storage/network boundary |
| E | OCI deployment profile on a confirmed Linux host | Reproducible service packaging; PostgreSQL and other services can use pinned images | An OCI image does **not** remove the host OS/architecture requirement; pin image digests and validate volumes, rootless networking and backup/restore |

No option is selected by this proposal. The examples are decision candidates, not statements about the owner's actual machine.

## Alternatives considered

| Alternative | Advantages | Disadvantages / risks | Evidence |
|---|---|---|---|
| Select a specific Linux distribution and architecture | Enables exact native packages, release assets and reproducible host tests | Requires confirming the physical host and operator support | Host inventory and vendor support matrix required |
| Use OCI images for PostgreSQL on Podman | Reproducible image version/digest and isolated service packaging | Host platform still required; persistent volumes, SELinux, rootless networking and restore behavior need testing | GLF-BLK-043; image digest and restore-drill evidence pending |
| Defer platform selection | Avoids downloading the wrong binary or package | Blocks checksum-pinned runtime acquisition and end-to-end deployment validation | Current host profile is not recorded |

## Component and license evidence

This ADR deliberately does not pin component versions or hashes.

- PostgreSQL upstream: https://www.postgresql.org/
- Podman upstream: https://github.com/containers/podman
- Exact version/revision: pending platform decision and release review.
- Exact artifact URLs and SHA-256: pending selection of OS, release, architecture and installation mode.
- Direct/transitive licenses and notices: must be recorded for the exact selected artifacts before acquisition.
- Maintenance/security review and platform support: pending exact release review.

Do not insert placeholders, guessed hashes, mutable "latest" URLs or checksums copied from a different platform. Do not modify `scripts/fetch-required-components.sh` until exact artifacts and publisher-verifiable SHA-256 values are established.

## Consequences

### Positive

- Runtime downloads can be selected for a real, explicit platform rather than an assumption.
- PostgreSQL and Podman artifacts can be independently pinned and verified.
- The owner retains control over the initial server's operating environment.

### Negative / trade-offs

- Runtime acquisition and deployment validation remain blocked until the owner records the host profile.
- Different host profiles may require different installation and operational procedures.

### Security and privacy

- HTTPS only; verify SHA-256 before installation and fail closed on mismatch.
- Prefer authenticated upstream release metadata and immutable versioned artifacts.
- Keep secrets out of the repository, command-line logs and generated configuration.
- Do not expose PostgreSQL or Podman control sockets to untrusted networks.
- Container images must be pinned by immutable digest; tags alone are not integrity pins.

### Accessibility and platform behavior

Operator procedures must match the selected host, include recovery/error messages and avoid undocumented manual privilege escalation.

### Performance, resource use, and cost

Record host CPU, RAM, storage capacity/free-space reserve and filesystem characteristics. Do not infer a production workload envelope from development CI.

## Validation and acceptance criteria

After owner selection:

1. Verify the selected OS release and CPU architecture on the actual initial server host.
2. Select exact supported PostgreSQL and Podman releases/install channels for that platform.
3. Record immutable upstream URLs, publisher SHA-256 values, release metadata, licenses and notices.
4. Add only those exact artifacts to the acquisition inventory/script; reject missing or malformed hashes.
5. Verify download hashes before installation; verify package/image identity after installation.
6. Test PostgreSQL startup, bounded loopback access, migration execution and readiness.
7. Test Podman rootless operation, networking, persistent storage, restart and upgrade/rollback.
8. Complete a database-consistent backup and restore drill before production use.

## Migration and exit strategy

Keep database schema/migrations independent of host package layout. Preserve PostgreSQL logical backups and tested restore procedures. Podman image replacement must use immutable digests and a rollback path that does not silently roll back committed database state. Revisit this ADR if the physical host, OS support lifecycle or architecture changes.

## Approval

- Owner decision: **Pending — choose and record one host profile (or provide an equivalent exact OS/release/architecture profile).**
- Decision date: Not assigned.
- Conditions: No runtime acquisition, installation or deployment until the selected profile and exact artifact evidence are recorded.
