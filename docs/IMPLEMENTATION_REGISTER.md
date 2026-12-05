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
- Серверная авторизация Android-клиента, Windows Server management API, TaskQueue и исполнение задач агентами; локальный scaffold сам по себе этого не обеспечивает.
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

1. Довести GLAFIRA Windows Server до устанавливаемой Windows-сборки, которая запускает и управляет единственным Mother Core на выбранном Windows-компьютере.
2. Довести GLAFIRA Android до устанавливаемой сборки с подключением к Windows Server.
3. Реализовать минимальный защищённый API, health/readiness и регистрацию доверенных устройств, необходимые для первого LAN-сценария.
4. Установить обе сборки на реальные устройства и проверить подключение и основные пользовательские сценарии в локальной сети с полностью отключённым Интернетом.
5. По результатам реальных испытаний последовательно добавить серверное хранилище/память, три выбранные модели, маршрутизацию, задачи и изолированное исполнение агентов.
6. После успешной LAN-проверки реализовать и проверить подключение через Интернет к тому же authoritative Core.
7. На основе общей кодовой базы Windows Server сформировать обычную Windows Desktop-сборку, исключив серверные модули, без изменения конечной архитектуры и функциональности GLAFIRA.

**Текущий Android instrumentation readiness: BLOCKED.** Демонстрационный счётчик не является основанием для эмуляторного CI. Отдельно: текущий PR Gate не запускает ни Android build, ни instrumentation; его успешный результат не доказывает собираемость APK или поведение приложения.

## Historical local Android + Mother Desktop topology — superseded

The earlier proposal described two local Core instances and Mother Desktop as the local coordination endpoint. It is historical and is not the current Stage 1 delivery sequence. The current owner-approved sequence is Windows Server + Android, first connected over a LAN with Internet access disabled, followed by a later Internet connectivity stage. The Windows Server installation hosts the one authoritative Mother Core; Android remains its client.

## Consolidated owner decisions 1–54 (2026-12-04)

[ADR-0006](architecture/adr/0006-consolidated-owner-decisions-and-v1-scope.md) is the normative record for the consolidated owner answers. Key scope changes:

- Delivery is staged: installable Windows Server + Android builds and LAN acceptance first; Internet connectivity and later Windows Desktop derivation follow; RRS remains frozen until v1.0 scope reopening.
- RRS and WS13–WS16 are frozen until v1.0. Their research is archived under `docs/experimental/rrs/`; Token, distributed compute, Kadrovik and B2B are not active MVP implementation.
- Tauri 2 + Rust is accepted for Mother Desktop and future Desktop Node, with signed Ed25519 updater and least-privilege capabilities.
- Stage 1/MVP synchronization uses the versioned Operation Log + tombstones with durable per-event ACK (owner-approved refinement in ADR-0007/0009). CRDT is deferred for later domain-specific evaluation. Ledger, entitlements, device trust, audit, identity, permissions and task lifecycle remain authoritative domain state, not generic CRDT/LWW.
- MVP memory has three levels; memory contradiction audits, AI Scout, voice, general password manager and dynamic agent creation are deferred.

**Implementation status:** these are requirements only. No code, backup provider, updater, CRDT engine, privacy screen, model router or acceptance suite is declared implemented by this register entry.

## Owner-approved implementation refinements — compatible requirements only (2026-12-04)

[ADR-0007](architecture/adr/0007-core-server-bridge-security-release-decisions.md) records the implementation refinements. The following remain requirements where compatible with the server-authoritative Stage 1 topology:
- Mother Desktop frontend: React + TypeScript + Vite; Zod, TanStack Query, React Hook Form (or reviewed equivalent), routing, design tokens/themes, accessibility and Vitest/Testing Library/Playwright/MSW test baseline.
- MVP synchronization: versioned Operation Log + tombstones; CRDT deferred for later domain-specific evaluation.
- Outbox delivery: at-least-once, idempotent processing; remove an event only after per-event durable-commit ACK; retry/reconcile/dead-letter and user-visible states.
- SQLite: SQLCipher + Room remains a client-local database encryption target only where local client storage is actually required, behind the minimum-device acceptance gate.
- Agent isolation: bounded in-process workers only for restricted typed operations; arbitrary code, shell, repository, network or tool access requires a separate process/container with resource, filesystem, network and secret scopes.

**Superseded for Stage 1:** treating the old loopback-only local Core endpoint and per-run sidecar secret as the Android-to-Server API. Stage 1 requires a LAN-capable authenticated API. The Windows Server installation must manage the authoritative Core lifecycle through a least-privilege host/service boundary; the exact supervisor remains to be selected and tested. Tauri UI must not gain unrestricted process-control privileges.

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


## Owner-approved Stage 1 topology and delivery sequence — 2026-12-05

The two Stage 1 user-facing applications are **GLAFIRA Windows Server** and **GLAFIRA Android**. The Windows Server application is the selected Windows build and hosts/operates the one authoritative Mother Core on the Windows computer selected as the server node. The first integration test installs both applications on real devices and connects Android to Windows Server over the local network with Internet access disabled. Internet connectivity is a later implementation and test stage that connects to the same Core. Ordinary Windows Desktop is derived later from the shared Windows Server codebase by excluding server-hosting and administration modules. The final architecture and planned functionality are unchanged.

**This is an architecture decision, not implementation evidence.** The current FastAPI/SQLite scaffold is loopback-only and does not yet provide the LAN server runtime, authenticated Android API, PostgreSQL persistence, model runtime, agent containers or end-to-end app flow. PR #89 remains a held local-profile candidate and is not proof of these Stage 1 capabilities. The Android scaffold remains a demo shell until a real installed-device scenario passes.

