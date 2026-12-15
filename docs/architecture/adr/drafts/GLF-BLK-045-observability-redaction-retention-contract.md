# ADR draft — GLF-BLK-045 Observability redaction and retention contract

- Status: Proposed — owner decision recorded 2026-12-15; privacy/evidence gates remain
- Date: 2026-12-15
- Related: ADR-0008, ADR-0010, ADR-0014; GLF-CAN-061–066, 075, 078–089, 096

> Unnumbered draft. Redaction and retention contract must precede telemetry stack selection.

## Context and requirements

Diagnostics must support reliability/security investigations without becoming a secondary store of conversations, secrets or personal data. ADR-0008 establishes local-first logs, redaction, opt-in export and retention defaults. This draft makes the data contract enforceable for the owner-selected OpenTelemetry SDK and structlog; it does not authorize full-payload capture or external export.

## Decision

**Owner-selected instrumentation/logging:** OpenTelemetry SDK (GLF-CAN-096) plus structlog (GLF-CAN-075). Prometheus, Grafana and Loki are not selected. Redaction, retention and explicit consent are mandatory controls.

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

## Evidence gates after observability component selection

Synthetic secrets/PII must be absent from logs, traces, metrics, crash reports and exports; prove TTL deletion, debug expiry, explicit export consent, local encryption, access control, cardinality limits and backend outage isolation. Prometheus/Grafana/Loki are excluded by owner decision due to AGPLv3 licensing concerns. Exact OpenTelemetry SDK and structlog versions, licenses and notices remain to be verified.

## Owner decision — observability (2026-12-15)

OpenTelemetry SDK (GLF-CAN-096) + structlog (GLF-CAN-075) are selected. Prometheus/Grafana/Loki are not selected. Mandatory: redaction before serialization, deny-by-default fields, defined retention/TTL, debug capture only with explicit owner consent, local-first storage and separate explicit consent before export. Never log message content, prompts/responses, secrets, tokens, private keys or full tool payloads. Exact versions and artifact-level license/notices remain evidence gates. No dependency or implementation change is authorized.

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

Критерии и тесты, перечисленные выше, остаются обязательными evidence gates после owner selection и до любой реализации.

## Migration and exit strategy

Сохранять versioned contracts и обратимый путь; замена компонента не должна менять authority, данные или гарантии безопасности. Rollback должен учитывать уже принятые операции и не терять подтверждённые записи.

## Approval

- Owner decision: Recorded 2026-12-15 — OpenTelemetry SDK (GLF-CAN-096) + structlog (GLF-CAN-075); Prometheus/Grafana/Loki not selected.
- Decision date: Not assigned.
- Conditions: owner review; no implementation authorization.

## Governance boundary

Unnumbered working Draft ADR only. No code, dependencies, manifests, workflows, RRS or WS13–WS16 changes. Voice remains frozen. No production-readiness claim.
