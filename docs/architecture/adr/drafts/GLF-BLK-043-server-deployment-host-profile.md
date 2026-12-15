# ADR draft — GLF-BLK-043 Project-wide server deployment profile

- Status: Proposed — owner selection recorded 2026-12-15; host and operational evidence gates remain
- Date: 2026-12-15
- Related: ADR-0001, ADR-0010, ADR-0014, ADR-0015; GLF-BLK-006, 007, 026

> Unnumbered draft. OS, hardware and resource envelope must precede supervisor/container selection.

## Context and requirements

The deployment profile hosts authoritative Mother Core and selected services reproducibly, with secrets, TLS, backups, health/readiness, resource limits, upgrades and rollback. Actual host OS, CPU/GPU/RAM/storage and operating constraints are not established here. Local Core Lite is not silent server failover. LLM inference is optional, not required for core authority.

## Decision

No supervisor, container runtime or IaC tool selected. First produce a host inventory and workload envelope.

### Host inventory (required)

OS/distribution and supported version; architecture; CPU model/cores/instructions; RAM/swap; GPU/VRAM/driver if inference enabled; storage type/capacity/IOPS/free-space reserve; network interfaces/bandwidth; availability/power assumptions; backup destination; virtualization/container support; operator access and patch policy.

### Workload envelope

Measure Mother API, PostgreSQL, optional Redis and optional Ollama separately: idle/peak CPU, RAM, disk growth, IOPS, network, concurrency, startup/recovery and model-specific GPU/VRAM. Define minimum and recommended profiles from measurements, not guesses.

### Deployment invariants

Pinned versions and image digests; secrets outside source and logs; TLS before network exposure; readiness distinct from liveness; non-mutating health probes; database-consistent backup; resource quotas; graceful shutdown; upgrade preflight; rollback and restore drill; no public exposure by default.

## Alternatives considered

| Alternative | Advantages | Risks |
|---|---|---|
| Native OS services (systemd/Windows SCM) | Low overhead; platform native | Different adapters per OS |
| Docker/Podman Compose | Reproducible multi-service packaging | Host support, storage and security overhead |
| Kubernetes | Broad orchestration | Complexity without demonstrated scale/HA need |
| Desktop shell supervisor | Familiar local lifecycle | Not automatically suitable for server services |

## Required evidence before supervisor choice

Host inventory; workload benchmarks; disk/network headroom; container support; failure/restart behavior; service account model; upgrade/rollback; backup restore; operational ownership. systemd, Windows Service, Docker, Podman and Compose remain candidates only.

## Рекомендация (не решение)

Предлагается сначала рассмотреть **native OS service supervisor** (systemd на Linux или Windows Service Control Manager на Windows) как базовый кандидат из-за меньшего числа дополнительных слоёв. Docker/Podman Compose — кандидат, если host inventory подтвердит контейнерную поддержку и реальную выгоду воспроизводимой multi-service упаковки. Kubernetes сейчас не рекомендовать: потребность в его масштабе/HA пока не доказана.

Окончательный выбор технологии и решение по переходу к следующей стадии остаются за владельцем. Версии и лицензии — **не подтверждено**.

## Component and license evidence

Все перечисленные компоненты — кандидаты, не утверждённые зависимости. Точные версии, ревизии, editions, прямые/транзитивные лицензии, notices и platform compatibility — **не подтверждено**. Root LICENSE отсутствует и остаётся открытым риском; Apache-2.0 — направление проекта, не опубликованная лицензия.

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

## Approval

- Owner decision: Pending.
- Decision date: Not assigned.
- Conditions: owner review; no implementation authorization.

## Governance boundary

Unnumbered working Draft ADR only. No code, dependencies, manifests, workflows, RRS or WS13–WS16 changes. Voice remains frozen. No production-readiness claim.

## Owner decision addendum — 2026-12-15 (controlling)

The owner selected **Podman** as the server deployment/container runtime. Docker, Kubernetes and Ansible are not selected for this deployment profile. This addendum supersedes earlier statements in this draft that no supervisor/container runtime had been selected and the earlier non-binding recommendation to begin with native OS services.

The selection is limited to Podman as the deployment runtime direction. It does not select a host OS, hardware profile, service topology beyond the existing Mother Core authority boundary, image versions/digests, database configuration, secrets mechanism, TLS configuration, backup schedule, monitoring backend or IaC tool. Rootless/daemonless operation and OCI compatibility are intended constraints, subject to host/platform validation.

Exact Podman version, package/source provenance, license/notices, rootless networking/storage behavior, upgrade/rollback and restore evidence remain gates. No code, deployment configuration, dependency or implementation is authorized by this ADR.
