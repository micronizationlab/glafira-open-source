# Реестр фактической реализации GLAFIRA / РРС

**Срез аудита:** база `main` at `5eb7fb24b345e7709276f4c69b2b913e6654b48c`, 2026-12-05 (до документационного PR #147). Это проверенный снимок текущего main на указанную дату; при последующих изменениях SHA и статусы необходимо обновлять.
**Правило учёта:** наличие спецификации, схемы или тестового каркаса не считается реализацией продукта. «Реализовано» означает исполняемый код с реальной функцией; «заготовка» — код запускается, но не выполняет продуктовую функцию.

## 1. Реализовано (инструменты разработки и контроля)

| Область | Фактический код | Статус и границы |
|---|---|---|
| Проверка PR-политик | `scripts/bots/pr_audit.py`, `scripts/bots/common/policy.py` | Исполняемый read-only аудит; не является GLAFIRA Core |
| Проверка лицензий и происхождения | `scripts/check_licenses.py` | Исполняемая проверка манифестов и источников; не runtime продукта |
| Проверка архитектурных контрактов и изоляции зависимостей | `scripts/validate_architecture_contracts.py`, `scripts/tests/test_validate_architecture_contracts.py` | Статический валидатор; проверяет выбранные шаблоны PostgreSQL/pgvector/Redis/worker-зависимостей в перечисленных Android/Server Desktop манифестах; запускается обязательным required-ci, который включён в активный Ruleset |
| Обязательный PR Gate для Mother Core | `.github/workflows/pr-gate.yml`, `scripts/run_unit_tests.py`, `apps/mother-core/tests` | Исполняемый Python test gate включает тесты Mother Core; не является реализацией самого серверного Core |
| Проверка дизайн-токенов и контраста | `scripts/validate_design_tokens.py`, `scripts/verify_wcag_contrast.py` | Статические проверки |
| Классификация изменений CI | `scripts/classify_changed_areas.py` | Исполняемый классификатор путей |
| Проверка вывода instrumentation | `scripts/verify_instrumentation_output.py` | Проверяет формат/результат тестового лога, не поведение продукта |
| Контракты данных | `contracts/v1/openapi.yaml`, `contracts/v1/jsonschema/*.json` | Описания API и JSON Schema; сами по себе не сервер |
| Local Core scaffold (не Stage 1 runtime) | `apps/mother-core` | Имеется минимальная локальная FastAPI/SQLite-заготовка с loopback health/readiness и bootstrap схемы. PR #89 добавляет owner authentication и регистрацию доверенных устройств для локального профиля; на срезе 2026-12-05 он открыт как draft на базе `hold/pr-89-no-merge`, поэтому не слит в `main`. Эта заготовка и PR #89 не являются серверным Mother Core, удалённым API или реализацией Stage 1. Исторические CI-результаты относятся только к указанным старым SHA и не подтверждают текущую голову PR #89. |
| Android shell | `apps/android` | Kotlin Activity с демонстрационным счётчиком и SharedPreferences; в репозитории нет Gradle Wrapper (`gradlew`, `gradle/wrapper`), поэтому нет воспроизводимой `./gradlew` точки входа. Текущий PR Gate не собирает APK; сборка на текущем `main` отдельно не подтверждена. UI использует Android Views, а не Compose, выбранный ADR-0001/0002 |

## 2. Только описано / специфицировано

| Область | Где описано | Чего это пока не доказывает |
|---|---|---|
| GLAFIRA Mother server Core и API | `apps/mother-core`, `specs/core/module.yaml`, `contracts/v1/openapi.yaml` | Серверный authoritative runtime Stage 1 не реализован. Локальный scaffold и PR #89 относятся к локальному профилю и не закрывают серверное развёртывание, remote API, server-side persistence, model routing или task execution. |
| AI-провайдеры и локальные модели | `docs/architecture/LOCAL_AI_RUNTIME_V0_1_PLAN.md`, `docs/architecture/adr/*`, `model-manifest.json` | Нет подключённого runtime-провайдера в приложении и подтверждённого inference flow |
| Память и база данных | `docs/architecture/WORKFORCE_DATABASE_SCHEMA.md`, `specs/core/module.yaml` | Нет PostgreSQL migrations, репозиториев данных и работающего memory service |
| Агентная система и оркестрация | `docs/architecture/NETWORK_WORKFORCE_ORCHESTRATOR.md`, `.autonomy/*` | Нет исполняемого планировщика, агентного цикла и безопасного task execution |
| Android ↔ Core Bridge | `specs/bridge/module.yaml`, `docs/architecture/PHONE_SERVER_HYBRID_ARCHITECTURE.md` | Нет pairing, authenticated transport, sync и offline reconciliation |
| Desktop / Windows Agent / iOS | `specs/desktop/module.yaml`, `SUBPROJECTS.md` | Нет приложений/агентов с рабочими сценариями |
| Backup & Recovery | `docs/architecture/BACKUP_RESTORE_VERIFICATION.md`, `STATUS.md` | Нет автоматизированного backup/restore drill |
| Кадровик, Token, ВодородАктив | `docs/products/*`, `docs/research/*`, `specs/kadrovik/module.yaml` | Продуктовые требования и исследования; нет соответствующих рабочих сервисов |
| Роли и рабочие направления | `STATUS.md`, `SUBPROJECTS.md` | Реестр задач не означает наличие реализованных агентов |
| Owner Policy and Micro-Intelligence | `docs/architecture/OWNER_POLICY_AND_MICROINTELLIGENCE.md`, `docs/architecture/MICROINTELLIGENCE_RUNTIME.md` | Описаны owner policy, уровни автономии, deterministic pipeline и offline boundary; нет исполняемого policy evaluator, scheduler, capability registry или workflow executor |
| Secret Manager and credentials | `docs/architecture/SECRET_MANAGER_AND_CREDENTIALS.md` | Определены требования к защищённому хранению, scoped retrieval, rotation/revocation и backup boundary; нет vault, credential broker или platform key-store adapters |
| Device and browser automation | `docs/architecture/DEVICE_AND_BROWSER_AUTOMATION.md` | Описаны Android/Windows/browser capability contracts, permission и evidence boundaries; нет device-control или browser-automation executor |
| API Integration Gateway | `docs/architecture/API_INTEGRATION_GATEWAY.md` | Описаны typed connectors, connection lifecycle, policy, secrets, retry/idempotency и provenance; нет unified gateway или production connector runtime |

## 3. Вообще отсутствует как исполняемая продуктовая функция

- Полноценный чат: отправка/получение сообщений, история, вложения, обработка ошибок.
- Подключение AI-провайдера из приложения, безопасное хранение ключей, выбор модели и реальный inference.
- Выполнение задач агентами, маршрутизация, контроль разрешений и журналирование действий.
- Рабочая память владельца и синхронизация состояния.
- Серверный GLAFIRA Mother Core и его защищённый remote API; локальная заготовка Core и PR #89 не являются этой реализацией.
- Серверная авторизация клиентов Android/Server Desktop, TaskQueue и исполнение задач агентами; локальный scaffold сам по себе этого не обеспечивает.
- Финальный запуск трёх автономных моделей на сервере, серверная память/хранилище, контейнеры агентов и изолированные рабочие пространства. ADR-0001 фиксирует текущий Ollama baseline и general/coding профили; идентичности трёх серверных моделей утверждены по U-03; маршрутизация задач, неизменяемые pins манифестов, ёмкость и подтверждение жизненного цикла остаются открытыми.
- Android–Desktop pairing и двусторонний Bridge.
- Windows Desktop Hub, Windows Agent и iOS-клиент.
- Резервное копирование и проверенное восстановление данных.
- Интеграции Telegram, Instagram и MAX, голосовые команды и share-sheet workflow.
- Owner Policy evaluator, deterministic micro-intelligence runtime, capability registry, scheduler и bounded workflow executor.
- Secret Manager / credential broker, encrypted vault storage, platform key-store adapters, rotation/revocation и verified secret recovery.
- Device and browser automation executors for Android, Windows and user-authorized browser contexts.
- Unified API Integration Gateway, typed production connectors, shared credential lifecycle, rate-limit/retry service and operation provenance.

Исторический PR #26 был смешанным bootstrap PR с документацией, CI/скриптами и Android-заготовкой. Это историческая характеристика, а не описание текущей очереди PR. На момент данного среза PR #40 открыт и ожидает owner approval; позднее PR #40 был исправлен и слит. PR #44–#46 созданы уже после указанного SHA и в этот снимок не входят. Новые изменения должны разделяться по типу результата.

## 4. Разделение PR по типу результата

- **Документальные PR:** Markdown, ADR, roadmap, продуктовые спецификации, исследовательские материалы. Они проходят проверки ссылок/формата/схем, если затронуты.
- **PR исполняемого кода:** Python/Kotlin/Gradle/workflow/schema-validator и тесты. Для них запускаются соответствующие статические, unit, contract и build-проверки.
- **PR приложения:** instrumentation разрешается только после реализации продуктовых функций и заполнения `apps/android/instrumentation-readiness.json` доказательствами по каждой обязательной функции и owner attestation.

## 5. Stage 1 delivery order and implementation prerequisites

The delivery order follows ADR-0006: the first usable product slice is a server-hosted Mother Core vertical slice with authenticated Android and Server Desktop clients and one shared Bridge/API contract. Server foundations are prerequisites to the clients, not a separate product phase that postpones both clients until models and agent orchestration are complete.

1. **Server Core vertical-slice prerequisite:** establish the server-hosted Mother API, PostgreSQL authority, owner/device authentication, sessions, typed task lifecycle and durable per-operation acknowledgement. Keep the API contract shared by both clients.
2. **Android first client delivery:** connect pairing/device trust, authentication, chat/request submission, task status and result reconciliation to the same server Core. Preserve only the approved Android-local cache, drafts, 1 MiB configurable outbox and bounded llama.cpp inference capability.
3. **Server Desktop second client delivery:** connect the same authenticated Bridge/API, complete ordinary Desktop user workflows, and add separately authorized administration modules with fresh server-enforced step-up authentication. Server Desktop never hosts the authoritative Core.
4. **Complete shared server foundations:** expand PostgreSQL schemas/migrations, durable memory, backup/recovery and synchronization journal semantics without changing the authority boundary.
5. **Add server model routing:** use the accepted ADR-0001 Ollama baseline for controlled development; the three server model identities are settled by canonical U-03; task-to-model routing, immutable manifest pins, capacity and lifecycle evidence remain open.
6. **Add isolated agent execution:** policy-gated dispatcher, durable task/effect journal, isolated worker containers and scoped workspaces. Do not put arbitrary code or tool execution in the client.
7. **Run Stage 1 acceptance across both clients:** verify Android and Server Desktop end-to-end user workflows against the same server Core, including restart/reconnect, durable ACK, authorization, administration and recovery; update readiness manifests only from executable evidence.

**Current Android instrumentation readiness: BLOCKED.** A demonstration counter is not an emulator CI test. The active Ruleset requires the stable required-ci status; the PR Gate includes Mother Core tests, but it does not yet run Android build/instrumentation. A green required check therefore does not prove APK buildability or device behavior.

## Historical local Android + Mother Desktop topology — superseded for Stage 1

The earlier 2026-12-04 test-topology text below described two local cores, local SQLite authority and Mother Desktop as the local coordination endpoint. The owner-approved 2026-12-05 Stage 1 clarification in [ADR-0006](architecture/adr/0006-consolidated-owner-decisions-and-v1-scope.md) and [ADR-0007](architecture/adr/0007-core-server-bridge-security-release-decisions.md) supersedes those deployment assumptions.

The earlier REST/WebSocket sync, offline-local-autonomy and local data-authority details must not be used to implement Stage 1 as two independent local Core instances. Only compatible domain-level requirements (for example, durable operation delivery and explicit merge/authority rules) remain candidates after they are mapped to the server-authoritative topology and specified in the actual client/server contracts.

**Current Stage 1:** GLAFIRA Android and GLAFIRA Server Desktop are clients of one server-hosted authoritative Mother Core. Server Desktop includes user-facing Desktop functionality and server administration; it does not host the Core. Server infrastructure is not a third app.

## Consolidated owner decisions 1–54 (2026-12-04)

> **Historical decision snapshot.** This section records the original 2026-12-04 owner-answer set. Its earlier Mother Desktop/local-Core host, product sequence and deployment descriptions are superseded for Stage 1 by the 2026-12-05 topology supersession in ADR-0005/0006/0007 and the current Stage 1 section below. Preserve only compatible technical decisions; do not use the historical host/platform wording as implementation authorization.

[ADR-0006](architecture/adr/0006-consolidated-owner-decisions-and-v1-scope.md) is the normative record for the consolidated owner answers. Key scope changes:

- Stage 1 delivery: GLAFIRA Android + GLAFIRA Server Desktop as authenticated clients of the server-hosted Mother Core; RRS remains frozen until v1.0 scope reopening.
- RRS and WS13–WS16 are frozen until v1.0. Their research is archived under `docs/experimental/rrs/`; Token, distributed compute, Kadrovik and B2B are not active MVP implementation.
- Tauri 2 + Rust is accepted for the Server Desktop client shell, with signed Ed25519 updater and least-privilege capabilities; the shell does not host or supervise Mother Core.
- Stage 1/MVP synchronization uses the versioned Operation Log + tombstones with durable per-event ACK (owner-approved refinement in ADR-0007/0009). CRDT is deferred for later domain-specific evaluation. Ledger, entitlements, device trust, audit, identity, permissions and task lifecycle remain authoritative domain state, not generic CRDT/LWW.
- MVP memory has three levels; memory contradiction audits, AI Scout, voice, general password manager and dynamic agent creation are deferred.

**Implementation status:** these are requirements only. No code, backup provider, updater, CRDT engine, privacy screen, model router or acceptance suite is declared implemented by this register entry.

## Owner-approved implementation refinements — compatible requirements only (2026-12-04)

[ADR-0007](architecture/adr/0007-core-server-bridge-security-release-decisions.md) records the implementation refinements. The following remain requirements where compatible with the server-authoritative Stage 1 topology:
- Server Desktop frontend: React + TypeScript + Vite; Zod, TanStack Query, React Hook Form (or reviewed equivalent), routing, design tokens/themes, accessibility and Vitest/Testing Library/Playwright/MSW test baseline. It is a client/admin interface; server Core and process lifecycle remain server-side.
- MVP synchronization: versioned Operation Log + tombstones; CRDT deferred for later domain-specific evaluation.
- Outbox delivery: at-least-once, idempotent processing; remove an event only after per-event durable-commit ACK; retry/reconcile/dead-letter and user-visible states.
- SQLite: SQLCipher + Room remains a client-local database encryption target only where local client storage is actually required, behind the minimum-device acceptance gate.
- Agent isolation: bounded in-process workers only for restricted typed operations; arbitrary code, shell, repository, network or tool access requires a separate process/container with resource, filesystem, network and secret scopes.

**Superseded for Stage 1:** the Mother ↔ local Core loopback transport, per-run sidecar secret and Windows Tauri/Job Object supervision of the authoritative Mother process. These are not the Stage 1 server API or process lifecycle. They may be reconsidered only for a separately approved future local-only profile.

**Implementation status: NOT IMPLEMENTED / NOT VERIFIED.** This record does not claim a remote API, server runtime, frontend packages, sync protocol, ACK handler, SQLCipher integration, benchmark result or agent sandbox is implemented. Each requires executable evidence and tests.

## 6. Local Core foundation — historical local-profile candidate, not Stage 1

**Status:** the local FastAPI/SQLite foundation is a separate local-profile candidate, not the Stage 1 server-hosted Mother runtime. PR #89 is an open draft based on `hold/pr-89-no-merge`; its owner-authentication/device-enrollment work is not merged and does not implement the Stage 1 remote API. The original baseline and earlier test counts below are historical evidence only and must not be used as current verification.

- Runtime: Python 3.12 / FastAPI local profile; SQLite schema bootstrap v1; loopback-only health endpoints and Host/Origin checks.
- The review-hardening pass additionally covers preflight boundary ordering, duplicate Origin headers, malformed Host/Origin delimiters, read-only readiness checks, concurrent first-start serialization, atomic initial schema migration, and truthful socket-bound startup signaling.
- The Windows workflow uses Windows 2025 / Python 3.12.10, creates an isolated virtual environment, installs the fully pinned runtime/test dependency set, runs `pip check`, the complete unittest suite, and `compileall`.
- Windows 2025 / Python 3.12.10 run on SHA `2e835ba5d7420403d05fb0322d83c79dfb8cad29`: 24 tests passed, including the real Windows process smoke test; `pip --require-hashes` installed every runtime/test/build artifact, clean-venv `pip check` reported no broken requirements, `compileall` passed, and `pip wheel --no-build-isolation` successfully built `glafira-mother-core`. This evidence covers the code candidate before this final register/OpenAPI response documentation commit; the final PR head must pass required checks again. Previous results on `aa14f69c7849b793469af2e9baec20143cb0ec8c` and `85e8c380f0710e04a352c5b8ad32e52c78dfddab` are historical and do not verify subsequent changes.
- Dependencies PostgreSQL, Redis, Docker and an AI model are not required or connected.
- Not implemented: Mother owner/session authentication, task queue/dispatcher, agents, memory, llama.cpp adapter, Bridge, Desktop UI, backup/restore.

This foundation is not a complete Core or a production-ready service. It remains a candidate until the latest branch head passes the required checks and all review conversations are resolved.


## Owner-approved Stage 1 topology clarification — 2026-12-05

The current product topology is **GLAFIRA Android + GLAFIRA Server Desktop**. The GLAFIRA Mother main Core, server-side model runtime; the three accepted server model identities are defined by canonical U-03; routing, immutable pins, capacity and lifecycle evidence remain open, persistent memory/data storage, bot containers and isolated workspaces are server-side runtime infrastructure. They are not a third user-facing application and are not hosted as a local sidecar inside Desktop.

GLAFIRA Server Desktop is intended to include all ordinary Desktop user-facing functions plus server-administration modules. Ordinary GLAFIRA Desktop is a later build/profile derived from the same modular codebase by excluding server-administration modules.

**Implementation status:** this is an owner-approved architecture decision, not evidence of implementation. The existing desktop shell PR #97 supplies only a Tauri/React presentation-shell foundation; it does not implement server-hosted Mother connectivity, server administration, the three model runtimes, persistent server storage, bot containers, workspaces, authentication or the complete user-facing Desktop functions. The current Android scaffold and other register entries must not be reclassified as complete applications because of this decision. Earlier register statements describing two independent local cores or a local Mother Desktop sidecar are superseded for Stage 1 and must not guide new implementation.

## Stage 1 topology — implementation boundary (2026-12-05)

The only Stage 1 user-facing applications are **GLAFIRA Android** and **GLAFIRA Server Desktop**. The authoritative GLAFIRA Mother Core, server-side model runtime; the three accepted server model identities are defined by canonical U-03; routing, immutable pins, capacity and lifecycle evidence remain open, persistent memory/data storage, bot containers and isolated workspaces execute on the server. Server Desktop is a full-featured Desktop client plus server-administration UI; it does not host or supervise the authoritative Core. Ordinary GLAFIRA Desktop is a later build profile from the shared modular codebase with server-admin modules excluded. Server infrastructure is not a third application.

**Local Core scaffold / PR #89:** the repository's local FastAPI/SQLite scaffold and the owner-authentication/device-enrollment candidate in PR #89 are explicitly classified as local-profile groundwork. PR #89 is currently an open draft based on `hold/pr-89-no-merge`; it is not merged and must not be represented as the Stage 1 server runtime. It may be retained as reusable code only after its future product role is separately reconciled; it does not authorize a local sidecar in either Stage 1 client.

**Not implemented as Stage 1 runtime:** server-hosted Mother Core and remote API; server-side authentication/session boundary for Android and Server Desktop; three-model runtime/router; persistent server memory/storage; bot container orchestration and isolated workspaces; end-to-end client chat/task flow. Documentation and API schemas alone do not count as executable implementation.
