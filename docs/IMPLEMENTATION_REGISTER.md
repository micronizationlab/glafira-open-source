# Реестр фактической реализации GLAFIRA Open Source

**Актуальный срез:** 2026-12-18; reconciled against owner-accepted ADR-0010/0011 and current main evidence.

**Правило учёта:** архитектурное решение, ADR, интерфейс или тестовая заглушка сами по себе не считаются реализованной продуктовой функцией. Реализация подтверждается исполняемым кодом и относящимися к нему проверками. У каждого пункта ниже отдельно указано, что именно доказано и что ещё не реализовано.

## 1. Принятая архитектура и граница реализации

Stage 1 product topology is **server-hosted Mother Core + PostgreSQL**, with Android and GLAFIRA Server Desktop as authenticated clients. The Bridge/API is transport only. Windows Core Lite + SQLite is a development/test harness, not the product authority or a production fallback.

- **Mother Core:** server-hosted Python 3.12 / FastAPI modular monolith; the owner's own computer is the accepted initial physical server node (no rented VPS/paid public-cloud host selected). Exact OS, CPU/GPU/RAM/storage and process supervisor remain open. Mother Core owns shared domain logic, identity/session authority, permissions, durable tasks/operations and receipts. PostgreSQL is authoritative persistence; the three owner-selected server model runtimes are active product scope subject to their approved capacity/provenance/license gates.
- **Server Desktop:** Tauri 2 + React/TypeScript authenticated Windows client and approved administration surface; it does not host the product Core.
- **Android:** native Kotlin authenticated client; owns only device-local credentials, settings, private notes/drafts, permitted cache and bounded outbox.
- **Bridge/API:** authenticated transport only; Mother Core validates every privileged operation and commits shared state.
- **Core Lite:** current Python/FastAPI + SQLite code, packaging and Tauri process supervision are retained as isolated development/test harness evidence only.
- **Implementation status:** production Mother Core/PostgreSQL runtime, server deployment, operational backup/restore and full client acceptance are not claimed complete by this register.

Нормативные решения: [ADR-0010](architecture/adr/0010-stage1-authority-model.md) — server authority; [ADR-0011](architecture/adr/0011-core-lite-profile.md) — Core Lite harness boundary; [ADR-0012](architecture/adr/0012-offline-sync-protocol.md) — offline sync; [ADR-0013](architecture/adr/0013-device-pairing-and-session-model.md) — pairing/security; [ADR-0014](architecture/adr/0014-model-router-boundary.md) — Model Router; [ADR-0015](architecture/adr/0015-temporary-component-policy.md) — temporary component policy; [ADR-0016](architecture/adr/0016-stage1-owner-authentication-cryptography.md) — authentication cryptography.

## 2. Реализовано в текущем main

| Область | Код / доказательство | Фактический статус и границы |
|---|---|---|
| Core Lite harness runtime | `apps/mother-core` | Python 3.12 / FastAPI process with SQLite, health/readiness, migrations and Windows process tests. This is isolated development/test harness code, not the production Mother Core or product shared-data authority. |
| Durable task foundation (harness) | `apps/mother-core/src/glafira_core` и tests | SQLite-backed task/effect persistence, guarded state transitions, lease/retry metadata and effect journal are verified in the Core Lite harness only. Production Mother Core/PostgreSQL task authority and full dispatcher/agent executor remain incomplete. |
| Operation journal and Bridge client primitives | Core operation storage/API and tests; PRs #153, #262 and #315 | Stable operation/idempotency IDs, payload fingerprints, causal metadata, receipts, tombstones, quarantine and owner-authorized allowlisted project/task intake are verified in the Core Lite harness only. Android submit/receipt lookup, bounded retry, verified durable ACK and incremental/paged resync client primitives exist. Production Mother Core/PostgreSQL journal and Bridge intake, plus emulator and physical-device end-to-end acceptance, remain outstanding. |
| Windows Core Lite harness package | `apps/mother-core/scripts/package_windows.ps1`, `packaging-requirements.lock`, frozen entry point and smoke test; PR #157 | PyInstaller onedir x64 executable verified in CI as a development/test harness package only; it is not the product Mother Core server deployment. |
| Windows Server Desktop client shell | `apps/mother-desktop` | Tauri 2 + React/TypeScript Windows client shell; current installer build evidence does not establish production authenticated-client integration or server administration acceptance. |
| Core Lite harness process supervision | `apps/mother-desktop/src-tauri/src/core_supervisor.rs`, `src-tauri/src/main.rs`; PRs #160, #236, #258 and #272 | Tauri supervises the packaged Core Lite development/test harness with bounded environment, readiness, diagnostics, Job Object kill-on-close and restart controls. This is not the product Server Desktop topology; the product Desktop authenticates to the server-hosted Mother Core. |
| Windows harness/client packaging | PR #160, Windows workflow run [47647036641](https://github.com/micronizationlab/glafira-open-source/actions/runs/47647036641) | CI verified the Core Lite harness package and Desktop installer build. This proves build/package mechanics only; it does not prove production Server Desktop ↔ Mother Core connectivity, server deployment or owner-PC acceptance. |
| Model Router boundary | `apps/mother-core/src/glafira_core/model_router.py`, tests; PR #162 | Typed provider-independent interface and normalized errors exist in the Core Lite harness. The three owner-selected server model runtimes are active product scope, but production adapters/runtime/capacity/provenance/license acceptance remain incomplete. Deterministic identity, policy and durable operations do not depend on inference. |
| Android lifecycle/build shell | `apps/android`, `.github/workflows/fast-ci.yml`, `.github/workflows/android-build.yml`; PR #252 | Native Kotlin client includes device-local private notes, signed QR pairing, Bridge session issuance and scoped outbox delivery. Fast CI builds the debug APK and assembles the AndroidTest target; Full CI additionally publishes the instrumentation-test APK. Instrumentation APK is compiled but the scoped emulator lane is not yet accepted; physical-device testing remains outstanding. |
| Core Lite harness identity, TLS Bridge and Android pairing primitives | Core identity/Bridge modules and tests; PRs #235, #236, #253, #256, #258, #264 | Owner-approved pairing, Ed25519 proof-bound sessions, optional TLS listener, certificate lifecycle, Windows EFS key-at-rest protection and Desktop settings UI are verified in the Core Lite harness. Android Keystore identity, signed QR claim and proof-bound session client exist. Production Mother Core identity/session authority, server-side revocation integration, complete Android lifecycle UX and physical-device acceptance remain outstanding. |
| Android durable outbox and payload schema | `apps/android/app/src/main/java/com/glafira/mobile/sync/*` and Android tests; PRs #206, #216, #261–#263 and subsequent sync delivery work | Реализованы bounded SQLite-backed FIFO, immutable operation envelopes, persisted retry metadata and versioned allowlisted shared project/task payloads aligned with Core. Private notes are explicitly excluded from transport and retained only in device-local storage. `BridgeOperationClient` submits operations and looks up receipts; `OutboxSyncWorker` resolves uncertain outcomes before retry, validates receipt identity/status and acknowledges rows only through `VerifiedDurableAcknowledgement`; `OutboxSyncJobService` and `JobScheduler` provide persisted network-constrained execution. `SharedReadClient` invokes `BridgeSyncReconciler` for incremental opaque per-domain cursor/tombstone reconciliation and paged full-resynchronization consumption; the reconciler stages pages and commits the replacement through `OutboxStore`. Emulator and physical-device end-to-end acceptance remain outstanding. |
| Architecture/contract checks | `scripts/validate_architecture_contracts.py`, `.github/workflows/*` | Статические architecture, contract, DCO, dependency/license и PR checks выполняются в CI в соответствующих сценариях. Они не доказывают продуктовую готовность Android/Bridge. |
| Android pairing client | `apps/android/app/src/main/java/com/glafira/mobile/bridge/*` and Android tests; PRs #230, #253, #256 | Android has a strict QR payload parser, Keystore-backed Ed25519 identity, TLS certificate pinning and a signed claim client that submits the owner-issued challenge proof. HTTP 202 is treated only as a pending claim; the device is not trusted until owner approval. Proof-bound session issuance and scoped operation delivery exist; complete owner-facing renewal/revocation UX and physical-device acceptance remain outstanding. |

### Проверяемые Windows build artifacts

PR #160 создал в Actions run `47647036641` следующие артефакты:

- `GLAFIRA-Core-Lite-windows-x64` — около 18.6 MB;
- `GLAFIRA-Server-Desktop-windows-x64` — около 38.1 MB;
- `GLAFIRA-Desktop-Lockfiles` — generated npm/Cargo lockfiles для фиксации зависимостей.

Артефакты предназначены для загрузки из страницы указанного workflow run и автоматически истекают через семь дней. Сборка проверяет упаковку и процессный lifecycle на Windows runner; физическое тестирование установщика на целевом ПК ещё требуется.

## 3. Специфицировано, но ещё не реализовано

| Область | Нормативный документ | Что отсутствует в исполняемом продукте |
|---|---|---|
| Android ↔ Core Lite harness Bridge evidence | ADR-0010–0013 | The current restricted TLS Bridge and owner-authorized task/project intake are verified in the Core Lite harness; Desktop supervision and certificate settings are harness integration evidence. Android Keystore identity, signed QR claim, proof-bound session client, operation submit/retry, receipt lookup and verified durable ACK exist. Production Mother Core Bridge/API integration, complete Android session UX and physical-device end-to-end acceptance remain outstanding. The product Bridge remains default-off pending Owner security inputs and production server acceptance. |
| Device/session security primitives | ADR-0013 and task/project operation contract | Core Lite harness has Ed25519 claim verification, pending/trusted device state, owner approval/revocation, proof-bound sessions and per-device write-grant tests. Android Keystore identity and signed claim client exist. Production Mother Core identity/session authority, server-side reauthorization, Android session renewal/revocation UX and end-to-end tests remain incomplete. |
| Android outbox and offline sync primitives | ADR-0012 | Core Lite harness owner-authorized project/task intake and Android allowlisted payload schema are implemented. Android send/retry, status lookup, verified durable receipt/ACK and quarantine exist; `OutboxStore` has atomic incremental-cache and full-snapshot replacement primitives. Android cursor/tombstone reconciliation and paged resync client consumption are implemented. Production Mother Core/PostgreSQL intake and emulator/physical-device end-to-end acceptance remain outstanding. |
| Android product client | ADR-0010–0013 | A device-local private-notes MVP and signed QR pairing-claim client exist. The complete chat, projects, memory, task UI, attachments, session lifecycle and integrated shared-state workflow remain incomplete. Android claim returns a pending-owner-approval state; the Bridge remains default-off until explicitly configured. |
| Model inference | ADR-0014 | No production Mother Core inference adapter or validated product inference flow is claimed. The Core Lite harness contains an optional local llama.cpp adapter; zero adapters remains a valid configuration. Any product adapter is separately gated by resources, license and policy. |
| Agent execution | Core specifications | Нет полного agent dispatcher/executor, безопасного worker isolation и рабочих агентных сценариев. |
| Core Lite harness backup & recovery | Core Lite backup/restore modules and tests; PRs #239, #251 and harness lifecycle work | AES-256-GCM archives, DPAPI-protected recovery-key lifecycle, local harness scheduling and isolated restore-generation staging are verified for the harness. Production Mother Core/PostgreSQL backup, server restore drills, operational retention and measured RPO/RTO remain unimplemented. |
| Production server platform | ADR-0010, ADR-0011, ADR-0015, ADR-0006 | PostgreSQL authoritative persistence, server-hosted Mother Core, central identity/Bridge/API and server deployment are required product architecture but remain implementation work. The three owner-selected server model runtimes are active product scope; exact model revisions/runtime/capacity/provenance/license gates remain. Redis/Valkey is optional ephemeral coordination. |
| Остальные продукты РРС | `docs/products/*`, `docs/research/*` | Кадровик, Token, ВодородАктив и связанные направления не входят в текущий Stage 1 delivery scope. |

## 4. Android hardware и lifecycle constraints

- Reference device: **Realme 8i, 4 GB RAM**.
- Android-local LLM inference — experimental и **disabled by default**; оно не является prerequisite для запуска приложения, pairing, sync или acceptance.
- Android outbox scheduling currently uses platform JobScheduler/JobService; WorkManager is not installed. JobScheduler is deferrable/retryable maintenance and does not guarantee immediate execution.
- User-initiated operation, которая должна продолжаться вне foreground, может использовать только policy-compliant Foreground Service при наличии требуемого service type/permissions, видимого уведомления и поведения stop/cancel. Это не универсальный обход Android background limits.
- Критические локальные действия по возможности выполняются в foreground и сохраняют состояние до передачи управления. Сетевые операции должны быть resumable и idempotent.

Нормативный источник: [ADR-0015](architecture/adr/0015-temporary-component-policy.md).

## 5. Android build and acceptance status

**Android acceptance: BLOCKED.**

Подтверждено по текущему дереву:
- AGP 8.7.3, Kotlin Android plugin 2.0.21, Java 17, compileSdk 35, minSdk 26, targetSdk 35.
- Android UI uses Jetpack Compose/Material 3 and Navigation Compose; do not describe the current shell as platform Views.
- Gradle 8.9 bootstrap launcher добавлен (`gradlew`, `gradlew.bat`, `gradle-bootstrap.ps1`): он загружает официальный binary distribution, сверяет закреплённый SHA-256 и кеширует его; бинарный wrapper JAR в репозитории не хранится.
- `.github/workflows/fast-ci.yml` собирает debug APK на каждом PR и проверяет Gradle dependency metadata по committed SHA-256 fingerprint; Full CI вызывает `.github/workflows/android-build.yml` для сборки debug и instrumentation-test APK на push в main, manual dispatch или PR с `full-ci`. Instrumentation APK только компилируется — emulator/instrumentation execution не запускается.
- Исходники launcher/low-battery/persisted-state tests существуют в `app/src/androidTest`, но не являются выполненными CI runtime tests.
- `apps/android/instrumentation-readiness.json` остаётся `blocked`: обязательные продуктовые функции и owner attestation не представлены.
- CI подтверждает сборку APK и компиляцию AndroidTest sources, но не запускает emulator/instrumentation tests и не доказывает pairing/sync на Realme 8i. Signed pairing-claim client существует в коде; физическая приёмка остаётся отдельным этапом.

APK build baseline воспроизводим и подтверждается CI; это не означает product-ready или acceptance-ready. До снятия Android acceptance blocker необходимо завершить device-session lifecycle, integrated operation sync и оставшиеся product journeys, затем покрыть их feature-level tests. Физическое тестирование на Realme 8i остаётся отдельной acceptance проверкой.

## 6. Parallel product implementation tracks

Per ADR-0010 and PRODUCT_SCOPE_FREEZE.md, non-frozen workstreams advance in parallel; the tracks below are not a sequential delivery dependency.

- **Server Mother Core track:** implement the server runtime, PostgreSQL persistence, identity/policy, durable operation journal, server Bridge/API, three owner-selected model runtimes, backup and deployment.
- **Android client track:** continue local journeys, enrollment/session lifecycle, TLS/pinning under Owner security inputs, bounded outbox, offline behavior and receipt reconciliation.
- **Server Desktop client track:** continue authenticated client integration, approved administration UI, Windows OS integration and client release lifecycle; do not make Desktop a Core Lite host.
- **Shared integration track:** define and validate versioned contracts, operation IDs, idempotency, receipts, revocation and degraded-mode behavior across all tracks.
- **Recovery/operations track:** implement PostgreSQL backup/restore, server recovery and measured RPO/RTO; retain Core Lite backup/restore only as harness evidence.

**Integration acceptance gates (not workstream order):** Android → authenticated Bridge/API → Mother Core → PostgreSQL commit/receipt → Android durable ACK; server/client outage and reconnect behavior; production server restore and client release acceptance. These gates require integrated environments but do not block independent parallel implementation work.

## 7. Server-authoritative implementation boundary

There is no product migration from a local Core Lite authority to Mother Core. The product authority is server-hosted Mother Core from the start; PostgreSQL is its required durable store. The current Core Lite/SQLite implementation is retained as a development/test harness and as evidence for reusable domain contracts, operation semantics and adapter tests.

Preserve without changing domain semantics:
- operation IDs, idempotency keys, receipts, tombstones, cursor/causal metadata and audit provenance;
- domain/application service interfaces and Model Router interface;
- typed Bridge/client contracts and security semantics.

Still required for product implementation:
- implement the production Mother Core server runtime and PostgreSQL persistence/migrations;
- implement server-side owner/device/session identity and policy authority;
- deploy the authenticated Bridge/API without creating a second client authority;
- implement production server backup/restore and operational recovery;
- connect Android and Server Desktop as authenticated clients and complete end-to-end acceptance.

Core Lite SQLite, local owner/device registry, harness task/operation persistence, local model adapter and Tauri process supervision remain test-harness evidence only. Redis/Valkey remains optional ephemeral coordination, never durable truth.

## 8. Вне текущего scope

RRS expansion, Token/payments/VPN entitlements, Кадровик, B2B, distributed compute, paid hosting/provider selection, arbitrary server model fleets beyond the three owner-selected profiles and arbitrary agent code execution remain gated or frozen. The owner's own computer is the accepted initial server node; no paid hosting provider is selected. The server-hosted Mother Core, PostgreSQL and three owner-selected server model runtimes are part of active product scope; their implementation and operations are incomplete, not out of scope.

---

**История архитектурных решений:** исходные owner decisions и прежние топологии сохранены в ADR-0006–ADR-0009 как исторические решения/контекст. Для текущего Stage 1 при конфликте применять ADR-0010–ADR-0015 и этот актуальный реестр, а не устаревшие delivery-order абзацы прежних снимков.
