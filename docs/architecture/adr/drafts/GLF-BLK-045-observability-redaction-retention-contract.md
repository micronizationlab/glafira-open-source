# ADR draft — GLF-BLK-045 Observability redaction and retention contract

- Status: Proposed — owner decision pending
- Date: 2026-12-15
- Related: ADR-0008, ADR-0010, ADR-0014; GLF-CAN-061–066, 075, 078–089, 096

> Unnumbered draft. Redaction and retention contract must precede telemetry stack selection.

## Context and requirements

Diagnostics must support reliability/security investigations without becoming a secondary store of conversations, secrets or personal data. ADR-0008 establishes local-first logs, redaction, opt-in export and retention defaults. This draft makes the data contract enforceable before selecting OpenTelemetry, Prometheus, Grafana, Loki or alternatives.

## Decision

No observability stack selected. First approve and test the following collection/redaction/retention contract.

### Collection defaults

- Allowed: event type, timestamp, correlation ID, component/version, coarse outcome, latency, resource counters, error class/code, policy allow/deny metadata.
- Excluded: passwords, bearer/session/API tokens, private keys, recovery codes, raw prompts/responses, message content, full tool arguments/results, sensitive PII, database rows and request bodies.
- Debug capture: temporary, visible, owner-enabled session only; explicit scope, redaction, automatic expiry (ADR-0008 MVP range 1–4 hours), audited enable/disable; never silent.
- Export: local by default; external transfer only after explicit owner action and preview.

### Retention

Preserve ADR-0008 defaults unless owner revises them: diagnostics 30 days; debug/trace 7 days; crash reports 14–30 days; security/audit metadata per event class after separate privacy/legal review. Enforce retention at storage and export boundaries; report cleanup failures. No indefinite retention assumption.

### Redaction

Redact before serialization/export. Use typed allowlists; deny unknown fields. Test nested objects, exceptions, URLs/query strings, headers, SQL parameters, tool payloads and crash dumps. Hashing is not automatically anonymization; stable identifiers require explicit purpose and retention.

## Alternatives considered

| Alternative | Advantages | Risks |
|---|---|---|
| Contract-first structured telemetry with local retention | Privacy boundary and replaceable backend | Requires shared schema and redaction tests |
| Full payload logging | Debug context | Excessive privacy/security risk |
| Hosted telemetry by default | Fleet aggregation | Conflicts with local-first/explicit export posture |
| No telemetry | Minimal collection | Poor diagnosis and operations |

## Required evidence before stack choice

Synthetic secrets/PII must be absent from logs, traces, metrics, crash reports and exports; prove TTL deletion, debug expiry, export consent, local encryption, access control, cardinality limits and backend outage isolation. Grafana/Loki edition/version licenses require artifact-specific review; no family-wide license assumption.

## Рекомендация (не решение)

Предлагается **contract-first structured telemetry** с локальным хранилищем и явным экспортом; OpenTelemetry можно оценивать как vendor-neutral instrumentation API, но не как автоматическое разрешение собирать payload. Backend выбирать только после redaction/retention tests. Prometheus/Grafana/Loki сравнивать по конкретным artifacts/editions и лицензиям; hosted telemetry по умолчанию не рекомендовать.

Окончательный выбор технологии и решение по переходу к следующей стадии остаются за владельцем. Версии и лицензии — **не подтверждено**.

## Component and license evidence

Все перечисленные компоненты — кандидаты, не утверждённые зависимости. Точные версии, ревизии, editions, прямые/транзитивные лицензии, notices и platform compatibility — **не подтверждено**. Root LICENSE публикует Apache-2.0; аудит лицензий зависимостей и notices остаётся в работе и должен быть завершён отдельно. Перечисленные компоненты остаются кандидатами, не утверждёнными зависимостями.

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
