# ADR draft — GLF-BLK-044 MCP and plugin runtime trust boundary

- Status: Proposed — owner decision recorded 2026-12-15; trust/sandbox evidence gates remain
- Date: 2026-12-15
- Related: ADR-0010, ADR-0013, ADR-0014; GLF-CAN-022, 023, 082

> Unnumbered draft. Manifest trust and sandbox boundaries precede SDK/runtime selection.

## Context and requirements

MCP/plugin integration exposes external tools and capabilities. Protocol/runtime is transport and invocation machinery, never authority. Mother Core remains the policy enforcement point for owner, device, session, permission and operation. A plugin cannot grant itself permission or bypass owner confirmation.

## Decision

**Owner-selected SDK:** MCP Python SDK (GLF-CAN-022). FastMCP is not selected. The SDK is protocol/invocation machinery only; Core-owned trust, authorization and sandbox policy remain mandatory.

### Manifest trust

Manifest declares immutable plugin ID, publisher identity, version, entrypoint/transport, tools and schemas, requested capabilities, data classes, network destinations, filesystem scopes, secret requirements, update channel, integrity digest/signature and license/provenance. Unknown/changed publisher or invalid signature fails closed. Reject downgrade/replay. Updates require signature validation and explicit policy.

### Permission and invocation

Core evaluates every invocation against owner/device/session scopes and risk class; default deny. High-impact actions require explicit owner confirmation. Arguments/results are untrusted data, schema-validated and size/time bounded. Audit metadata records plugin identity/version/tool/policy outcome/correlation ID without secrets or full payload by default.

### Sandbox

Specify OS user, process boundary, filesystem allowlist, network egress allowlist, CPU/memory/time limits, child-process policy, secret injection, temporary storage cleanup and crash containment. Plugins cannot access Core database, identity keys, arbitrary shell, unrestricted filesystem or ambient credentials. If a platform cannot enforce the declared isolation, that plugin must not run at that level.

## Alternatives considered

| Alternative | Advantages | Risks |
|---|---|---|
| MCP plus Core-owned manifest/policy/sandbox | Interoperability with GLAFIRA authority preserved | Requires explicit trust and isolation implementation |
| SDK as policy authority | Fast integration | SDK cannot replace Core authorization |
| In-process plugins | Low overhead | Weak boundary for untrusted extensions |
| Defer plugins | Small attack surface | Reduced extensibility |

## Required evidence before SDK choice

Manifest signature lifecycle; publisher trust/revocation; capability schema; owner consent UX; sandbox controls on Windows/Android/server; egress/filesystem tests; audit/redaction; malicious plugin test corpus. MCP Python SDK is selected; FastMCP is not selected. Manifest signature lifecycle; publisher trust/revocation; capability schema; owner consent UX; sandbox controls on Windows/Android/server; egress/filesystem tests; audit/redaction; malicious plugin test corpus remain required validation.

## Owner decision — MCP/plugin runtime (2026-12-15)

MCP Python SDK (GLF-CAN-022) is selected. Core-owned trust is mandatory: signed manifest, publisher trust/revocation, capability policy, owner consent, deny-by-default and out-of-process sandbox. SDK does not authorize tools and cannot grant itself permissions. FastMCP is not selected. Exact version, licenses/notices, sandbox enforcement and target-platform compatibility remain evidence gates. No dependency or implementation change is authorized.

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

- Owner decision: Recorded 2026-12-15 — MCP Python SDK (GLF-CAN-022); FastMCP not selected.
- Decision date: Not assigned.
- Conditions: owner review; no implementation authorization.

## Governance boundary

Unnumbered working Draft ADR only. No code, dependencies, manifests, workflows, RRS or WS13–WS16 changes. Voice remains frozen. No production-readiness claim.
