# ADR draft — GLF-BLK-041 Central Mother identity authority, enrollment and recovery

- Status: Proposed — owner decision pending
- Date: 2026-12-15
- Related: ADR-0010, ADR-0013, ADR-0016; GLF-BLK-017–020

> Unnumbered draft. Authority and lifecycle contract must be decided before selecting an identity provider.

## Context and requirements

Stage 1/2 clients must converge on one server-authoritative owner identity. Desktop, Android and server processes are not independent identity authorities. ADR-0013 defines Owner → Device → Session → Permission → Operation and explicit owner-approved enrollment; ADR-0016 defines Stage 1 owner authentication. Local caches and provider accounts must never become competing authority.

## Decision

No provider selected. First approve the following authority, enrollment and recovery contract.

1. Mother Core is the sole authority for owner, device enrollment, session validity, permission grants and revocation in server mode.
2. Clients hold device credentials and short-lived sessions only; cached identity is informational and grants no server authority offline.
3. Enrollment is owner-initiated, uses a single-use expiring challenge and device proof-of-possession, and grants explicit initial scopes only.
4. Mother authorizes every operation at execution/commit; queued operations are reauthorized on reconnect.
5. Online revocation is authoritative immediately. Offline clients cannot claim current authorization and cannot silently accept stale revocation state.
6. Recovery after loss of all sessions requires a separately defined owner proof path, revokes/replaces lost credentials and records an auditable event. Never restore bearer tokens or export private keys.
7. Migration maps owner/device/public-key metadata and grants; sessions are reissued, not migrated.
8. An optional provider may authenticate principals or federation, but cannot own GLAFIRA operation permissions, device trust or Mother data authority. Provider outage never causes fail-open.

## Alternatives considered

| Alternative | Advantages | Risks |
|---|---|---|
| Mother-owned lifecycle with replaceable provider adapter | Preserves domain authority; provider-neutral | Requires explicit lifecycle and recovery contract |
| External IdP as sole authority | Mature account/session features | Moves device and operation semantics outside Mother |
| Separate local authority per client | Offline convenience | Split-brain identity and conflicting revocation |
| Defer central identity | No provider work now | Blocks authenticated multi-client server mode |

## Required evidence before provider comparison

State machine for owner/device/session/permission; enrollment/revocation/recovery sequence; offline semantics; migration mapping; provider outage behavior; audit event schema; threat model. Candidate Keycloak, Authentik, OpenBao, OPA/Casbin are not preselected.

## Рекомендация (не решение)

Предлагается сохранить **Mother Core как единственную authority**, а внешний identity provider — только как сменный authentication/federation adapter, если будет доказана необходимость. Это лучше, чем отдавать провайдеру GLAFIRA permission/operation semantics: они должны оставаться в Core. Keycloak и Authentik — кандидаты для сравнения, не рекомендации к немедленному внедрению; сначала закрыть enrollment, revocation и owner recovery.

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
