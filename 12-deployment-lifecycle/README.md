# 12. Deployment & Lifecycle

**Status: draft.** Owns reproducible builds, installation, updates, component lifecycle and deployment profiles.

## Packages
12.01 Build — Android, Windows, iOS and shared components.
12.02 Installation — initial setup, configuration, migration, uninstall/data export.
12.03 Updates — version checks, downloads, signature verification and rollback.
12.04 Component lifecycle — install/disable, replace, dependency tracking and compatibility.
12.05 Deployment — local, self-hosted, containers and offline operation.

## Candidate research
[Moby](https://github.com/moby/moby), [Podman](https://github.com/containers/podman), [Ansible](https://github.com/ansible/ansible), [Caddy](https://github.com/caddyserver/caddy), [Cosign](https://github.com/sigstore/cosign), [Renovate](https://github.com/renovatebot/renovate).

Audit signing and key custody, rollback safety, update authenticity, platform restrictions, reproducible builds, SBOM generation and operating costs.
