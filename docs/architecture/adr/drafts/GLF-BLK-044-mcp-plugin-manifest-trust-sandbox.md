# ADR draft — GLF-BLK-044 MCP and plugin runtime trust boundary

- Status: Proposed — owner SDK selection recorded 2026-12-15; isolated fixture update authorized 2026-12-17; production trust/sandbox evidence gates remain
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

## Owner authorization — isolated fixture update (2026-12-17)\n\nThe owner explicitly authorized updating the existing isolated LangBot interoperability fixture to the official MCP Python SDK 2.3.0 / MCPServer API and merging that fixture integration. This authorization is limited to the disposable loopback-only research fixture. It does not authorize a production Core plugin host, production tool execution, or removal of any manifest, publisher trust/revocation, Core-owned permission, owner-consent, audit or out-of-process sandbox gate.\n\n## Alternatives considered

| Alternative | Advantages | Risks |
|---|---|---|
| MCP plus Core-owned manifest/policy/sandbox | Interoperability with GLAFIRA authority preserved | Requires explicit trust and isolation implementation |
| SDK as policy authority | Fast integration | SDK cannot replace Core authorization |
| In-process plugins | Low overhead | Weak boundary for untrusted extensions |
| Defer plugins | Small attack surface | Reduced extensibility |

## Evidence gates after SDK selection

Manifest signature lifecycle; publisher trust/revocation; capability schema; owner consent UX; sandbox controls on Windows/Android/server; egress/filesystem tests; audit/redaction; malicious plugin test corpus remain required validation. MCP Python SDK is selected; FastMCP is not selected.

## Owner decision — MCP/plugin runtime (2026-12-15)

MCP Python SDK (GLF-CAN-022) is selected. Core-owned trust is mandatory: signed manifest, publisher trust/revocation, capability policy, owner consent, deny-by-default and out-of-process sandbox. SDK does not authorize tools and cannot grant itself permissions. FastMCP is not selected. Exact version, licenses/notices, sandbox enforcement and target-platform compatibility remain evidence gates. No production dependency or production implementation change is authorized by this decision; the isolated fixture update is separately authorized on 2026-12-17.

## Component and license evidence

MCP Python SDK (GLF-CAN-022) is the owner-selected SDK family; FastMCP and Dify are not selected. The isolated fixture now pins official mcp 2.3.0 (MIT): PyPI wheel SHA-256 dd0c44c089d16453e8ae31a3877a0054d7a2314caaa81f5e0541b9b1734b2377; sdist SHA-256 8b147a50441cf059dc88c684e0aeed3687f0aa0f39c6cde7b90330effd2b34d8; signed upstream tag commit 2118f14f8a19bc158d8a1cf90af58d85d187f849. The package supports Python >=3.10, including CPython 3.14. This evidence applies only to the isolated fixture; transitive dependency license/NOTICE audit and production platform compatibility remain open.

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

Критерии и тесты, перечисленные выше, остаются обязательными evidence gates до production-интеграции. Изолированное обновление fixture разрешено, но не доказывает production readiness.

## Migration and exit strategy

Сохранять versioned contracts и обратимый путь; замена компонента не должна менять authority, данные или гарантии безопасности. Rollback должен учитывать уже принятые операции и не терять подтверждённые записи.

## Approval

- Owner decision: Recorded 2026-12-15 — MCP Python SDK (GLF-CAN-022); FastMCP not selected.
- Decision date: Not assigned.
- Conditions: owner review remains required for production integration; isolated fixture update authorized 2026-12-17.

## Governance boundary

Unnumbered working Draft ADR only. The isolated LangBot research fixture code/dependency update is authorized; production plugin host, Core capabilities, manifests and runtime permissions remain outside this authorization. No RRS or WS13–WS16 changes. Voice remains frozen. No production-readiness claim.
