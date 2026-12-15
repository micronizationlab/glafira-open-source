# ADR draft — GLF-BLK-046 Evidence of need for vector search / RAG

- Status: Proposed — owner selected FTS5 baseline; need-evidence gate remains
- Date: 2026-12-15
- Related: ADR-0028, ADR-0014; GLF-CAN-009–016, 094

> Unnumbered draft. Starts by proving product need; does not select a vector store, framework, embedding model or implementation.

## Context and requirements

Catalogue presence of sqlite-vec, LanceDB, Qdrant, Milvus, pgvector, LlamaIndex and RAGFlow is not evidence that GLAFIRA needs them. Owner-managed memory requires explicit control, provenance, version history, deletion and no automatic extraction. Semantic retrieval cannot become authority.

## Decision

**Owner-selected baseline:** SQLite FTS5 (GLF-CAN-094), combined with structured filters, exact lookup and SQL. Need-evidence comes first. No vector database is selected. A vector database may be reconsidered only after owner-approved evidence demonstrates a repeatable semantic-retrieval need that the FTS5 baseline cannot meet.

### Need-evidence protocol

1. Define concrete tasks that fail or materially underperform with current deterministic retrieval.
2. Build a privacy-safe evaluation corpus from owner-approved sources with ground-truth relevant passages.
3. Establish baseline recall@k, precision@k, provenance, latency, disk/RAM and deletion propagation.
4. Diagnose whether failure is semantic matching, query formulation, metadata filtering, chunking, source quality or missing data; do not label all failures “needs vectors”.
5. Only if a semantic gap is demonstrated, run an offline comparison of lexical and hybrid retrieval on the same corpus.
6. Require source provenance, owner authorization, deletion propagation, version isolation, backup/restore consistency and no autonomous memory creation.

### Go/no-go

Proceed to technology selection only if owner-approved tasks show repeatable improvement beyond thresholds agreed before the experiment, with no unacceptable regression in provenance, privacy, latency, resources or deletion. If baseline meets needs, record no adoption.

## Alternatives considered

| Alternative | Advantages | Risks |
|---|---|---|
| SQLite FTS5 + structured retrieval | No new vector dependency; transparent baseline | May miss semantic matches; measure |
| Hybrid lexical + vector | Potential recall gain | Embeddings, lifecycle, license and storage burden |
| External vector service | Scalable | Network/privacy/operations and data export |
| Defer semantic retrieval | Avoids complexity | Acceptable if baseline suffices |

## Required evidence before technology selection

Publish task set, corpus description, baseline metrics, predeclared thresholds, error analysis, deletion/restore tests and explicit go/no-go. Embeddings are derived personal data; classify and protect them. Versions, model terms, weights and licenses are not confirmed.

## Owner decision — retrieval baseline (2026-12-15)

SQLite FTS5 (GLF-CAN-094) is selected as the lexical baseline. First collect need-evidence using predefined owner-approved tasks and measure lexical/structured retrieval. No vector DB is selected or may proceed to selection/integration until evidence proves necessity and the owner separately decides. No automatic memory extraction. Exact SQLite build/FTS5 availability, corpus, metrics and thresholds remain evidence gates. No implementation or dependency change is authorized.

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

- Owner decision: Recorded 2026-12-15 — SQLite FTS5 baseline (GLF-CAN-094); vector DB deferred pending need-evidence.
- Decision date: Not assigned.
- Conditions: owner review; no implementation authorization.

## Governance boundary

Unnumbered working Draft ADR only. No code, dependencies, manifests, workflows, RRS or WS13–WS16 changes. Voice remains frozen. No production-readiness claim.
