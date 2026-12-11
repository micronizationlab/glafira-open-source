# Реестр фактической реализации GLAFIRA Open Source

**Актуальный срез:** `main` — `2451eba21be65d5f8e3d7cc20324988822f1cfa6`, 2026-12-11.

**Правило учёта:** архитектурное решение, ADR, интерфейс или тестовая заглушка сами по себе не считаются реализованной продуктовой функцией. Реализация подтверждается исполняемым кодом и относящимися к нему проверками. У каждого пункта ниже отдельно указано, что именно доказано и что ещё не реализовано.

## 1. Принятая Stage 1 архитектура

Stage 1 — получение работающей связки **Android + Windows Desktop** на имеющемся оборудовании. Отдельный мощный сервер, PostgreSQL, Redis/Valkey, GPU и LLM не являются prerequisites этого этапа.

- **Windows Desktop:** Tauri 2 + React/TypeScript — UI, навигация и узкая интеграция с ОС.
- **Windows Core Lite:** отдельный процесс Python 3.12 / FastAPI; единственное бизнес-ядро Stage 1 и владелец локальной SQLite.
- **Android:** клиент Windows Core Lite; собственные локальные данные остаются под authority устройства. Android не становится вторым общим бизнес-ядром.
- **Stage 2:** полный Mother Core, PostgreSQL и централизованные identity/Bridge/API; Tauri остаётся клиентской оболочкой. Переход должен сохранять доменные интерфейсы и семантику операций, меняя адаптеры хранения, identity и транспорта.

Нормативные решения: [ADR-0010](architecture/adr/0010-stage1-authority-model.md) — authority; [ADR-0011](architecture/adr/0011-core-lite-profile.md) — Core Lite; [ADR-0012](architecture/adr/0012-offline-sync-protocol.md) — offline sync; [ADR-0013](architecture/adr/0013-device-pairing-and-session-model.md) — pairing/security; [ADR-0014](architecture/adr/0014-model-router-boundary.md) — Model Router; [ADR-0015](architecture/adr/0015-temporary-component-policy.md) — временные компоненты и Android lifecycle.

## 2. Реализовано в текущем main

| Область | Код / доказательство | Фактический статус и границы |
|---|---|---|
| Core Lite runtime | `apps/mother-core` | Python 3.12 / FastAPI запускается как отдельный процесс; использует SQLite в локальном каталоге владельца. Имеются health/readiness endpoints, миграции и тесты Windows-процесса. HTTP listener пока loopback-only. |
| Durable task foundation | `apps/mother-core/src/glafira_core` и tests | SQLite-backed task/effect persistence, guarded state transitions, lease/retry metadata и effect journal. Это хранилище и доменная основа, а не полноценный dispatcher или агентный executor. |
| Operation journal and Bridge intake | Core operation storage/API and tests; PR #153 and #262 | Стабильные operation/idempotency IDs, payload fingerprint, causal metadata, durable pending/terminal receipts, tombstones, quarantine и 90-дневное окно. Core принимает только allowlisted shared project/task operations через owner-authorized per-device write grants; Android network delivery and end-to-end sync are not implemented. |
| Windows Core Lite package | `apps/mother-core/scripts/package_windows.ps1`, `packaging-requirements.lock`, frozen entry point и smoke test; PR #157 | PyInstaller onedir x64 executable с включённым Python runtime. CI проверяет loopback bind и `/health/ready`; упаковочные зависимости зафиксированы хешами и внесены в dependency/license ledger. |
| Windows Desktop shell | `apps/mother-desktop` | Tauri 2 + React/TypeScript; формирует Windows Server Desktop installer. |
| Core Lite process supervision | `apps/mother-desktop/src-tauri/src/core_supervisor.rs`, `src-tauri/src/main.rs`; PRs #160, #236, #258 | Tauri запускает поставляемый Core Lite executable с минимальным environment, проверяет startup record/readiness, сохраняет ограниченный stderr log, отслеживает и завершает/reaps процесс. Supervisor явно передаёт только четыре opt-in Bridge TLS settings, координирует controlled restart/readiness для certificate lifecycle; Bridge remains default-off. Windows process ownership uses Job Object with kill-on-close. |
| Windows Desktop installer | PR #160, Windows workflow run [47647036641](https://github.com/micronizationlab/glafira-open-source/actions/runs/47647036641) | Windows CI успешно выполнил Core tests/build, packaged Core smoke test, Rust supervisor tests и NSIS/MSI installer build. Артефакты Core Lite и Desktop installer были загружены в Actions; срок хранения — 7 дней от сборки. Успех на CI runner не заменяет тест на физическом компьютере владельца и не гарантирует каждую конфигурацию Windows 10. |
| Model Router boundary | `apps/mother-core/src/glafira_core/model_router.py`, tests; PR #162 | Типизированный provider-independent interface и нормализованные ошибки; работает с нулём подключённых adapters. Default-off. Не означает наличия llama.cpp/Ollama adapter или работающего inference. |
| Android lifecycle/build shell | `apps/android`, `.github/workflows/fast-ci.yml`, `.github/workflows/android-build.yml`; PR #252 | Native Kotlin client includes a device-local private-notes MVP and pairing entry flow. Fast CI builds the debug APK and assembles the AndroidTest target; Full CI additionally publishes the instrumentation-test APK. Instrumentation APK is compiled but emulator/instrumentation tests are not run. Product journeys beyond local notes and pairing remain incomplete. |
| Core identity, TLS Bridge and Android pairing | Core identity/Bridge modules and tests; PRs #235, #236, #253, #256, #258, #264 | Core implements owner-approved pairing, Ed25519 proof-bound device sessions and a restricted optional TLS listener. Desktop forwards only explicit Bridge settings; owner-controlled certificate provision/rotation/disable is implemented and Windows EFS protects managed TLS private keys at rest. Android has a Keystore-backed Ed25519 installation identity and signed QR pairing-claim client; HTTP 202 remains pending owner approval. This does not yet provide full Android session renewal/revocation UX or operation sync transport. |
| Android durable outbox and payload schema | `apps/android/app/src/main/java/com/glafira/mobile/sync/*` and Android tests; PRs #206, #216, #261–#263 | Реализованы bounded SQLite-backed FIFO, immutable operation envelopes, persisted retry metadata and versioned allowlisted shared project/task payloads aligned with Core. Private notes are explicitly excluded from transport and retained only in device-local storage. This proves local durable admission/storage and schema validation, not an operational network transport, automatic retry, verified Core receipt/ACK or end-to-end sync. |
| Architecture/contract checks | `scripts/validate_architecture_contracts.py`, `.github/workflows/*` | Статические architecture, contract, DCO, dependency/license и PR checks выполняются в CI в соответствующих сценариях. Они не доказывают продуктовую готовность Android/Bridge. |
| Android pairing client | `apps/android/app/src/main/java/com/glafira/mobile/bridge/*` and Android tests; PRs #230, #253, #256 | Android has a strict QR payload parser, Keystore-backed Ed25519 identity, TLS certificate pinning and a signed claim client that submits the owner-issued challenge proof. HTTP 202 is treated only as a pending claim; the device is not trusted until owner approval. Full device-session lifecycle and physical-device acceptance remain outstanding. |

### Проверяемые Windows build artifacts

PR #160 создал в Actions run `47647036641` следующие артефакты:

- `GLAFIRA-Core-Lite-windows-x64` — около 18.6 MB;
- `GLAFIRA-Server-Desktop-windows-x64` — около 38.1 MB;
- `GLAFIRA-Desktop-Lockfiles` — generated npm/Cargo lockfiles для фиксации зависимостей.

Артефакты предназначены для загрузки из страницы указанного workflow run и автоматически истекают через семь дней. Сборка проверяет упаковку и процессный lifecycle на Windows runner; физическое тестирование установщика на целевом ПК ещё требуется.

## 3. Специфицировано, но ещё не реализовано

| Область | Нормативный документ | Что отсутствует в исполняемом продукте |
|---|---|---|
| Android ↔ Windows Bridge | ADR-0010–0013 | Core exposes a restricted TLS Bridge and owner-authorized task/project operation intake; Desktop supervisor forwards explicit opt-in TLS configuration and supports controlled certificate lifecycle. Managed TLS private keys are protected at rest with Windows EFS. Android Keystore identity and signed QR pairing-claim client exist. The remaining gap is client-side operation delivery/retry, verified durable ACK/status lookup, cursor/tombstone reconciliation, full resync and end-to-end exchange. The Bridge remains default-off; no physical-device acceptance is claimed. |
| Device/session security | ADR-0013 and task/project operation contract | Core-side Ed25519 claim verification, pending/trusted device state, owner approval/revocation, proof-bound sessions and signed renewal are implemented. Android Keystore identity and signed claim client exist; claim remains pending until owner approval. Core now supports an owner-controlled per-device project/task write grant, but Android session renewal/revocation UX and end-to-end reauthorization tests remain incomplete. |
| Android outbox и offline sync | ADR-0012 | Core owner-authorized project/task intake and the matching Android allowlisted payload schema are implemented. Android also retains a bounded local outbox and retry metadata; private notes are excluded. Still absent: integrated transport send/retry worker, Core status lookup by idempotency key, verified durable receipt/ACK lifecycle, cursor management, tombstone reconciliation, full resync and user-visible quarantine. This is not end-to-end sync. |
| Android product client | ADR-0010–0013 | A device-local private-notes MVP and signed QR pairing-claim client exist. The complete chat, projects, memory, task UI, attachments, session lifecycle and integrated shared-state workflow remain incomplete. Android claim returns a pending-owner-approval state; the Bridge remains default-off until explicitly configured. |
| Model inference | ADR-0014 | Нет подключённого Stage 1 model adapter и подтверждённого inference flow. llama.cpp может быть добавлен отдельно и только после проверки ресурсов. |
| Agent execution | Core specifications | Нет полного agent dispatcher/executor, безопасного worker isolation и рабочих агентных сценариев. |
| Backup & Recovery | Backup/restore architecture docs; PRs #239 and #251 | Safe SQLite snapshot/restore-to-new-path and a non-destructive retention planner exist. Backup encryption/recovery-key lifecycle, automatic scheduling/storage integration, supervisor/updater coordination and clean-environment restore drill remain absent; RPO/RTO are targets, not measured guarantees. |
| Stage 2 platform | ADR-0010, ADR-0011, ADR-0015 | PostgreSQL authoritative store, central Mother identity, server Bridge/API, Redis/Valkey для ephemeral coordination, Qwen server runtime, multi-user operations и server deployment. Эти пункты не являются дефектами Stage 1. |
| Остальные продукты РРС | `docs/products/*`, `docs/research/*` | Кадровик, Token, ВодородАктив и связанные направления не входят в текущий Stage 1 delivery scope. |

## 4. Android hardware и lifecycle constraints

- Reference device: **Realme 8i, 4 GB RAM**.
- Android-local LLM inference — experimental и **disabled by default**; оно не является prerequisite для запуска приложения, pairing, sync или acceptance.
- WorkManager предназначен для deferrable/retryable maintenance и eventual sync. Он не является критическим путём срочных пользовательских операций и не гарантирует немедленный запуск.
- User-initiated operation, которая должна продолжаться вне foreground, может использовать только policy-compliant Foreground Service при наличии требуемого service type/permissions, видимого уведомления и поведения stop/cancel. Это не универсальный обход Android background limits.
- Критические локальные действия по возможности выполняются в foreground и сохраняют состояние до передачи управления. Сетевые операции должны быть resumable и idempotent.

Нормативный источник: [ADR-0015](architecture/adr/0015-temporary-component-policy.md).

## 5. Android build and acceptance status

**Android acceptance: BLOCKED.**

Подтверждено по текущему дереву:
- AGP 8.7.3, Kotlin Android plugin 2.0.21, Java 17, compileSdk 35, minSdk 26, targetSdk 35.
- Android UI пока использует platform Views, а не Jetpack Compose.
- Gradle 8.9 bootstrap launcher добавлен (`gradlew`, `gradlew.bat`, `gradle-bootstrap.ps1`): он загружает официальный binary distribution, сверяет закреплённый SHA-256 и кеширует его; бинарный wrapper JAR в репозитории не хранится.
- `.github/workflows/fast-ci.yml` собирает debug APK на каждом PR и проверяет Gradle dependency metadata по committed SHA-256 fingerprint; Full CI вызывает `.github/workflows/android-build.yml` для сборки debug и instrumentation-test APK на push в main, manual dispatch или PR с `full-ci`. Instrumentation APK только компилируется — emulator/instrumentation execution не запускается.
- Исходники launcher/low-battery/persisted-state tests существуют в `app/src/androidTest`, но не являются выполненными CI runtime tests.
- `apps/android/instrumentation-readiness.json` остаётся `blocked`: обязательные продуктовые функции и owner attestation не представлены.
- CI подтверждает сборку APK и компиляцию AndroidTest sources, но не запускает emulator/instrumentation tests и не доказывает pairing/sync на Realme 8i. Signed pairing-claim client существует в коде; физическая приёмка остаётся отдельным этапом.

APK build baseline воспроизводим и подтверждается CI; это не означает product-ready или acceptance-ready. До снятия Android acceptance blocker необходимо завершить device-session lifecycle, integrated operation sync и оставшиеся product journeys, затем покрыть их feature-level tests. Физическое тестирование на Realme 8i остаётся отдельной acceptance проверкой.

## 6. Следующий Stage 1 delivery order

1. **Android build baseline — implemented:** pinned Gradle 8.9 bootstrap scripts with distribution SHA-256 verification; Fast CI builds the debug APK after validating generated Gradle dependency metadata, while Full CI additionally compiles the instrumentation-test APK. Emulator tests intentionally remain disabled until instrumentation readiness requirements are met.
2. **Bridge certificate lifecycle — implemented:** owner-controlled provisioning, validation, rotation and disable/revoke are in Core; Desktop supervisor coordinates restart/readiness, and Windows EFS protects managed private keys. The Bridge remains default-off; add owner-facing settings UI.
3. **Android pairing claim — implemented:** QR scan/client, Keystore-backed Ed25519 identity, signed claim proof and TLS pinning are present. Complete the Android session lifecycle and physical-device acceptance.
4. **Authenticated operation Bridge — implemented for projects/tasks:** Core accepts only allowlisted operations under owner-controlled per-device grants. Do not broaden domains or scopes without a separate owner decision.
5. **Android client outbox:** integrate network delivery/retry, verified durable receipt/ACK, status lookup and reauthorization with the existing Core task/project API.
6. **Reconnect and conflict tests:** Wi-Fi loss/recovery, Core restart, duplicate/reordered delivery, lost ACK, tombstones, expiry, queue-full, revocation while offline and full resync.
7. **Backup/recovery gate:** complete encryption/recovery-key lifecycle, scheduling/storage integration and supervised restore/rollback drills; measure RPO/RTO on a clean Windows owner-PC environment.
8. **Physical-device acceptance:** install Android APK on Realme 8i and Windows installer on the target Windows PC; verify pairing, two-way exchange, host sleep/restart, reconnect and data persistence.
9. **Only after Stage 1 acceptance:** expand chat and shared user functions. LLM remains optional; do not block Stage 1 due to lack of a powerful server.

## 7. Stage 2 migration boundary

Сохранять без изменения доменной семантики:
- operation IDs, idempotency keys, receipts, tombstones, cursor/causal metadata и audit provenance;
- domain/application service interfaces и Model Router interface;
- typed Bridge/client contracts и security semantics.

Меняемые или планируемые Stage 1 adapters:
- **SQLite → PostgreSQL:** SQLite persistence adapter уже используется Core Lite; Stage 2 заменяет его на PostgreSQL.
- **Local task/operation persistence → authoritative Mother persistence:** SQLite-backed task/effect records и Core-side operation journal существуют; Stage 2 переносит durable truth в Mother/PostgreSQL. Redis/Valkey остаётся только ephemeral coordination, не durable truth.
- **Local owner/device registry → central Mother identity:** Core Lite local owner/device registry, owner-approved pairing and device sessions exist; Stage 2 centralizes this authority while preserving identity and revocation semantics.
- **Local Bridge transport/bootstrap → Stage 2 Bridge/API deployment:** the Core-side optional TLS listener, restricted routes and owner-managed certificate lifecycle exist; the Desktop supervisor forwards explicit opt-in configuration, and Android has a Keystore-backed signed pairing-claim client. The remaining Stage 1 gaps are owner-facing TLS settings UI, complete Android session lifecycle and operation sync transport. Stage 2 must preserve the established authorization and idempotency semantics.

Stage 2 migration требует export/import rehearsal, сверки counts/hashes/receipts/tombstones/cursors и доказательства отсутствия повторных side effects. Не переносить private keys или bearer session tokens как постоянную identity.

## 8. Вне текущего Stage 1

RRS expansion, Token/payments/VPN entitlements, Кадровик, B2B, distributed compute, production infrastructure, rented servers, paid APIs, multi-model server fleet, production backup/recovery и arbitrary agent code execution не входят в Stage 1. Их наличие в исторических документах или research не является разрешением расширять текущий объём работ.

---

**История архитектурных решений:** исходные owner decisions и прежние топологии сохранены в ADR-0006–ADR-0009 как исторические решения/контекст. Для текущего Stage 1 при конфликте применять ADR-0010–ADR-0015 и этот актуальный реестр, а не устаревшие delivery-order абзацы прежних снимков.
