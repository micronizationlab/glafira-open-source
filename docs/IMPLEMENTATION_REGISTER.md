# Реестр фактической реализации GLAFIRA / РРС

**Срез аудита:** база `main` at `e9050675ccafa34354a20a2b3e20d0caaa3750bb`; кандидат Core находится в `feat/core-local-foundation` и ещё не слит, 2026-12-04. Это зафиксированный снимок, а не динамическое указание на текущий HEAD.
**Правило учёта:** наличие спецификации, схемы или тестового каркаса не считается реализацией продукта. «Реализовано» означает исполняемый код с реальной функцией; «заготовка» — код запускается, но не выполняет продуктовую функцию.

## 1. Реализовано (инструменты разработки и контроля)

| Область | Фактический код | Статус и границы |
|---|---|---|
| Проверка PR-политик | `scripts/bots/pr_audit.py`, `scripts/bots/common/policy.py` | Исполняемый read-only аудит; не является GLAFIRA Core |
| Проверка лицензий и происхождения | `scripts/check_licenses.py` | Исполняемая проверка манифестов и источников; не runtime продукта |
| Проверка архитектурных контрактов | `scripts/validate_architecture_contracts.py` | Статический валидатор |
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

## 3. Вообще отсутствует как исполняемая продуктовая функция

- Полноценный чат: отправка/получение сообщений, история, вложения, обработка ошибок.
- Подключение AI-провайдера из приложения, безопасное хранение ключей, выбор модели и реальный inference.
- Выполнение задач агентами, маршрутизация, контроль разрешений и журналирование действий.
- Рабочая память владельца и синхронизация состояния.
- Серверный GLAFIRA Mother Core и его защищённый remote API; локальная заготовка Core и PR #89 не являются этой реализацией.
- Серверная авторизация клиентов Android/Server Desktop, TaskQueue и исполнение задач агентами; локальный scaffold сам по себе этого не обеспечивает.
- Запуск и управление тремя выбранными моделями на сервере, серверная память/хранилище, контейнеры агентов и изолированные рабочие пространства.
- Android–Desktop pairing и двусторонний Bridge.
- Windows Desktop Hub, Windows Agent и iOS-клиент.
- Резервное копирование и проверенное восстановление данных.
- Интеграции Telegram, Instagram и MAX, голосовые команды и share-sheet workflow.

Исторический PR #26 был смешанным bootstrap PR с документацией, CI/скриптами и Android-заготовкой. Это историческая характеристика, а не описание текущей очереди PR. На момент данного среза PR #40 открыт и ожидает owner approval; позднее PR #40 был исправлен и слит. PR #44–#46 созданы уже после указанного SHA и в этот снимок не входят. Новые изменения должны разделяться по типу результата.

## 4. Разделение PR по типу результата

- **Документальные PR:** Markdown, ADR, roadmap, продуктовые спецификации, исследовательские материалы. Они проходят проверки ссылок/формата/схем, если затронуты.
- **PR исполняемого кода:** Python/Kotlin/Gradle/workflow/schema-validator и тесты. Для них запускаются соответствующие статические, unit, contract и build-проверки.
- **PR приложения:** instrumentation разрешается только после реализации продуктовых функций и заполнения `apps/android/instrumentation-readiness.json` доказательствами по каждой обязательной функции и owner attestation.

## 5. Ближайший фактический порядок разработки

1. Реализовать серверный GLAFIRA Mother Core и его защищённый remote API: health/readiness, owner/device auth, сессии и typed task lifecycle.
2. Реализовать серверное хранилище и память с миграциями, резервным копированием и восстановлением.
3. Подключить три выбранные модели через серверный runtime/router и проверить реальный inference flow.
4. Реализовать policy-gated task dispatcher и изолированное исполнение агентных задач в контейнерах/рабочих пространствах.
5. Подключить Server Desktop как полноценный клиент и административный интерфейс сервера.
6. Подключить GLAFIRA Android к тому же API: авторизация, чат, история и состояние задач.
7. Проверить сквозной сценарий от сообщения клиента до ответа Mother и результата агентной задачи; затем обновить readiness-манифесты и включить проверки реальных пользовательских сценариев.

**Текущий Android instrumentation readiness: BLOCKED.** Демонстрационный счётчик не является основанием для эмуляторного CI. Отдельно: текущий PR Gate не запускает ни Android build, ни instrumentation; его успешный результат не доказывает собираемость APK или поведение приложения.

## Owner-approved Android + Mother Desktop architecture decisions (2026-12-04)

[ADR-0005](architecture/adr/0005-android-mother-desktop-sync-policy.md) records owner decisions 20–32 for the current two-app test configuration:
- GLAFIRA Android runs on the phone and GLAFIRA Mother Desktop runs on the Windows laptop; there is no third separately deployed GLAFIRA Server application in this test pair.
- Each application has its own local core/runtime and SQLite. Android remains locally usable while the laptop is off.
- Bridge uses the selected REST + WebSocket communication approach and resumes synchronization automatically after reconnection.
- Mother Desktop wins conflicts only for records explicitly designated as shared/synchronized; Android-only local data remains local.
- Android's outbound queue starts at 1 MiB, is owner-adjustable, warns near capacity and blocks only new sync-dependent changes when full. Existing queued work is not silently discarded.
- Full synchronization history is kept only on Mother Desktop for 90 days and then deleted without archive. Android keeps operational queue/retry state only.
- Only errors/conflicts trigger notifications; queue size/capacity is visible only in Mother Desktop; no manual sync command exists.

**Implementation status remains NOT IMPLEMENTED / NOT VERIFIED** unless executable code and tests prove otherwise. These owner decisions do not change the implementation facts in sections 1–3: the current Android shell is still a smoke-test scaffold, and Android–Mother Desktop pairing, Bridge transport, offline reconciliation, queue enforcement and the Mother Desktop runtime are not established as working product features by documentation alone.

## Consolidated owner decisions 1–54 (2026-12-04)

[ADR-0006](architecture/adr/0006-consolidated-owner-decisions-and-v1-scope.md) is the normative record for the consolidated owner answers. Key scope changes:

- Delivery is staged: Android + Mother Desktop acceptance first, Mother Desktop/Core expansion second, RRS only after v1.0 scope reopening.
- RRS and WS13–WS16 are frozen until v1.0. Their research is archived under `docs/experimental/rrs/`; Token, distributed compute, Kadrovik and B2B are not active MVP implementation.
- Tauri 2 + Rust is accepted for Mother Desktop and future Desktop Node, with signed Ed25519 updater and least-privilege capabilities.
- Stage 1/MVP synchronization uses the versioned Operation Log + tombstones with durable per-event ACK (owner-approved refinement in ADR-0007/0009). CRDT is deferred for later domain-specific evaluation. Ledger, entitlements, device trust, audit, identity, permissions and task lifecycle remain authoritative domain state, not generic CRDT/LWW.
- MVP memory has three levels; memory contradiction audits, AI Scout, voice, general password manager and dynamic agent creation are deferred.

**Implementation status:** these are requirements only. No code, backup provider, updater, CRDT engine, privacy screen, model router or acceptance suite is declared implemented by this register entry.

## Owner-approved implementation refinements — 2026-12-04

[ADR-0007 implementation refinements (ADR-0009 index entry)](architecture/adr/0007-core-server-bridge-security-release-decisions.md#owner-approved-implementation-refinements-2026-12-04--adr-0009) records the latest owner decisions:
- Mother Desktop frontend: React + TypeScript + Vite; Zod, TanStack Query, React Hook Form (or reviewed equivalent), routing, design tokens/themes, accessibility and Vitest/Testing Library/Playwright/MSW test baseline.
- Mother ↔ local Core: HTTP bound to 127.0.0.1 plus SSE for initial streaming; WebSocket only for demonstrated bidirectional needs; randomized high port, short-lived per-run secret, strict Origin/Host validation, limits and health endpoints.
- Windows Mother Core: Tauri-supervised user-session sidecar, no Windows Service in MVP, Job Object with KILL_ON_JOB_CLOSE, graceful shutdown and bounded restart.
- MVP synchronization: versioned Operation Log + tombstones; CRDT deferred for later domain-specific evaluation.
- Outbox delivery: at-least-once, idempotent processing; remove an event only after per-event durable-commit ACK; retry/reconcile/dead-letter and user-visible states.
- SQLite: SQLCipher + Room is the full-database target behind a minimum-device acceptance gate. Until it passes, AES-GCM field-level encryption is an explicitly partial fallback, not full database encryption.
- Agent isolation: bounded in-process workers only for restricted typed operations; arbitrary code, shell, repository, network or tool access requires a separate process/container with resource, filesystem, network and secret scopes.

**Implementation status: NOT IMPLEMENTED / NOT VERIFIED by this documentation update.** No frontend packages, local Core transport, process supervisor, sync protocol, ACK handler, SQLCipher integration, benchmark result or agent sandbox is declared implemented here. Each must be evidenced by code and tests before its status changes.

## 6. Mother Local Core foundation — current candidate

**Status:** first executable foundation is implemented on `feat/core-local-foundation`; not yet merged into `main`. The original baseline and earlier test counts below are historical evidence only and must not be used as the current candidate's verification result.

- Runtime: Python 3.12 / FastAPI local profile; SQLite schema bootstrap v1; loopback-only health endpoints and Host/Origin checks.
- The review-hardening pass additionally covers preflight boundary ordering, duplicate Origin headers, malformed Host/Origin delimiters, read-only readiness checks, concurrent first-start serialization, atomic initial schema migration, and truthful socket-bound startup signaling.
- The Windows workflow uses Windows 2025 / Python 3.12.10, creates an isolated virtual environment, installs the fully pinned runtime/test dependency set, runs `pip check`, the complete unittest suite, and `compileall`.
- Windows 2025 / Python 3.12.10 run on SHA `2e835ba5d7420403d05fb0322d83c79dfb8cad29`: 24 tests passed, including the real Windows process smoke test; `pip --require-hashes` installed every runtime/test/build artifact, clean-venv `pip check` reported no broken requirements, `compileall` passed, and `pip wheel --no-build-isolation` successfully built `glafira-mother-core`. This evidence covers the code candidate before this final register/OpenAPI response documentation commit; the final PR head must pass required checks again. Previous results on `aa14f69c7849b793469af2e9baec20143cb0ec8c` and `85e8c380f0710e04a352c5b8ad32e52c78dfddab` are historical and do not verify subsequent changes.
- Dependencies PostgreSQL, Redis, Docker and an AI model are not required or connected.
- Not implemented: Mother owner/session authentication, task queue/dispatcher, agents, memory, llama.cpp adapter, Bridge, Desktop UI, backup/restore.

This foundation is not a complete Core or a production-ready service. It remains a candidate until the latest branch head passes the required checks and all review conversations are resolved.


## Owner-approved Stage 1 topology clarification — 2026-12-05

The current product topology is **GLAFIRA Android + GLAFIRA Server Desktop**. The GLAFIRA Mother main Core, three owner-selected autonomous language models, persistent memory/data storage, bot containers and isolated workspaces are server-side runtime infrastructure. They are not a third user-facing application and are not hosted as a local sidecar inside Desktop.

GLAFIRA Server Desktop is intended to include all ordinary Desktop user-facing functions plus server-administration modules. Ordinary GLAFIRA Desktop is a later build/profile derived from the same modular codebase by excluding server-administration modules.

**Implementation status:** this is an owner-approved architecture decision, not evidence of implementation. The existing desktop shell PR #97 supplies only a Tauri/React presentation-shell foundation; it does not implement server-hosted Mother connectivity, server administration, the three model runtimes, persistent server storage, bot containers, workspaces, authentication or the complete user-facing Desktop functions. The current Android scaffold and other register entries must not be reclassified as complete applications because of this decision. Earlier register statements describing two independent local cores or a local Mother Desktop sidecar are superseded for Stage 1 and must not guide new implementation.

## Stage 1 topology — implementation boundary (2026-12-05)

The only Stage 1 user-facing applications are **GLAFIRA Android** and **GLAFIRA Server Desktop**. The authoritative GLAFIRA Mother Core, all three owner-selected autonomous language models, persistent memory/data storage, bot containers and isolated workspaces execute on the server. Server Desktop is a full-featured Desktop client plus server-administration UI; it does not host or supervise the authoritative Core. Ordinary GLAFIRA Desktop is a later build profile from the shared modular codebase with server-admin modules excluded. Server infrastructure is not a third application.

**Local Core scaffold / PR #89:** the repository's local FastAPI/SQLite scaffold and the owner-authentication/device-enrollment candidate in PR #89 are explicitly classified as local-profile groundwork. PR #89 is currently an open draft based on `hold/pr-89-no-merge`; it is not merged and must not be represented as the Stage 1 server runtime. It may be retained as reusable code only after its future product role is separately reconciled; it does not authorize a local sidecar in either Stage 1 client.

**Not implemented as Stage 1 runtime:** server-hosted Mother Core and remote API; server-side authentication/session boundary for Android and Server Desktop; three-model runtime/router; persistent server memory/storage; bot container orchestration and isolated workspaces; end-to-end client chat/task flow. Documentation and API schemas alone do not count as executable implementation.
