# Реестр фактической реализации GLAFIRA Open Source

**Актуальный срез:** `main` — `3c94f1f900d2613921cd7825d0c14ec3e1f2de00`, 2026-12-10.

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
| Operation journal | Core operation storage и tests; PR #153, merge `44a84f1` | Стабильные operation/idempotency IDs, payload fingerprint, causal metadata, durable pending/terminal receipts, tombstones, quarantine и 90-дневное окно. Реализация в Core не означает, что Android уже отправляет операции или что Bridge API уже открыт. |
| Windows Core Lite package | `apps/mother-core/scripts/package_windows.ps1`, `packaging-requirements.lock`, frozen entry point и smoke test; PR #157 | PyInstaller onedir x64 executable с включённым Python runtime. CI проверяет loopback bind и `/health/ready`; упаковочные зависимости зафиксированы хешами и внесены в dependency/license ledger. |
| Windows Desktop shell | `apps/mother-desktop` | Tauri 2 + React/TypeScript; формирует Windows Server Desktop installer. |
| Core Lite process supervision | `apps/mother-desktop/src-tauri/src/core_supervisor.rs`, `src-tauri/src/main.rs`; PR #160 | Tauri запускает поставляемый Core Lite executable с минимальным environment, проверяет startup record и readiness, сохраняет ограниченный stderr log, отслеживает статус и завершает/reaps процесс. На Windows используется Job Object с kill-on-close. Это локальная supervision, не LAN Bridge. |
| Windows Desktop installer | PR #160, Windows workflow run [47647036641](https://github.com/micronizationlab/glafira-open-source/actions/runs/47647036641) | Windows CI успешно выполнил Core tests/build, packaged Core smoke test, Rust supervisor tests и NSIS/MSI installer build. Артефакты Core Lite и Desktop installer были загружены в Actions; срок хранения — 7 дней от сборки. Успех на CI runner не заменяет тест на физическом компьютере владельца и не гарантирует каждую конфигурацию Windows 10. |
| Model Router boundary | `apps/mother-core/src/glafira_core/model_router.py`, tests; PR #162 | Типизированный provider-independent interface и нормализованные ошибки; работает с нулём подключённых adapters. Default-off. Не означает наличия llama.cpp/Ollama adapter или работающего inference. |
| Android lifecycle/build shell | `apps/android`, `.github/workflows/fast-ci.yml`, `.github/workflows/android-build.yml` | Kotlin Activity, Android Views and a demonstration counter with local SharedPreferences. Fast CI builds the debug APK and assembles the AndroidTest target on every PR so the full dependency graph is included in Gradle lock/verification metadata; it checks the committed SHA-256 fingerprint and publishes the debug APK. Full CI additionally publishes the instrumentation-test APK; Full CI's debug and instrumentation APK artifacts are retained for seven days (the Fast CI debug artifact is retained for three days). CI compiles the test APK but does not run emulator/instrumentation tests. This is a reproducible test-shell build, not a finished GLAFIRA client. |
| Android durable outbox and payload schema | `apps/android/app/src/main/java/com/glafira/mobile/sync/OutboxBudget.kt`, `OutboxOperation.kt`, `OperationPayloadSchema.kt`, `OutboxStore.kt` and Android tests; PRs #206/#216 | Реализованы локальная SQLite-backed FIFO очередь, configurable byte budget (default 1 MiB), immutable canonical UTF-8 operation envelopes, SHA-256 integrity/fingerprint checks, allowlisted versioned note payload schema, idempotency identity retention (90 days), persisted retry metadata, expiry reconciliation separation and deletion only after a verified durable-acknowledgement object. This proves local durable admission/storage primitives, not an operational transport, Core receipt verification, automatic delivery or end-to-end sync. |
| Architecture/contract checks | `scripts/validate_architecture_contracts.py`, `.github/workflows/*` | Статические architecture, contract, DCO, dependency/license и PR checks выполняются в CI в соответствующих сценариях. Они не доказывают продуктовую готовность Android/Bridge. |

### Проверяемые Windows build artifacts

PR #160 создал в Actions run `47647036641` следующие артефакты:

- `GLAFIRA-Core-Lite-windows-x64` — около 18.6 MB;
- `GLAFIRA-Server-Desktop-windows-x64` — около 38.1 MB;
- `GLAFIRA-Desktop-Lockfiles` — generated npm/Cargo lockfiles для фиксации зависимостей.

Артефакты предназначены для загрузки из страницы указанного workflow run и автоматически истекают через семь дней. Сборка проверяет упаковку и процессный lifecycle на Windows runner; физическое тестирование установщика на целевом ПК ещё требуется.

| Android pairing primitives | `apps/android/app/src/main/java/com/glafira/mobile/bridge/PairingQrPayload.kt`, `BridgeTlsPinning.kt` and Android tests; PR #230 | Реализованы side-effect-free parser для точного `glafira.device-pairing.v1` QR payload, строгая проверка HTTPS endpoint/port, одноразовых кодов, SHA-256 certificate fingerprint и expiry, а также TLS socket-factory primitive с certificate pinning и сохранением стандартной hostname verification. Parser не выполняет сеть и не создаёт доверие; TLS primitive пока не означает завершённый pairing/transport flow. |

## 3. Специфицировано, но ещё не реализовано

| Область | Нормативный документ | Что отсутствует в исполняемом продукте |
|---|---|---|
| Android ↔ Windows Bridge | ADR-0010–0013 | Отдельный authenticated LAN listener, Android Bridge client, интеграция QR scanner/parser с owner-confirmed enrollment, authenticated transport и end-to-end обмен данными. Core сейчас loopback-only; QR payload parser и TLS pinning primitive сами по себе не открывают Bridge и не выполняют сетевой pairing. |
| Device/session security | ADR-0013 | Не завершены owner-confirmed QR enrollment, Ed25519 installation identity/proof of possession, protected private-key storage, pairing claim/session issuance, scopes, revocation и повторная авторизация queued operations. QR payload validation parser и TLS certificate pinning primitive уже существуют, но не интегрированы в законченный enrollment/Bridge transport. |
| Android outbox и offline sync | ADR-0012 | Локальный durable bounded outbox, immutable operation envelope, payload allowlist и persisted retry metadata реализованы (см. раздел 2). Отсутствуют интегрированные transport send/retry worker, Core status lookup по idempotency key, production receipt verification/ACK flow, cursor management, quarantine UI, tombstone reconciliation и full resync. Core operation journal и Android outbox — существующие storage primitives, а не end-to-end sync. |
| Android product client | ADR-0010–0013 | Полноценный чат, проекты, память, задачи, вложения, pairing UX и реальное отображение состояния Core. Текущий экран — counter. |
| Model inference | ADR-0014 | Нет подключённого Stage 1 model adapter и подтверждённого inference flow. llama.cpp может быть добавлен отдельно и только после проверки ресурсов. |
| Agent execution | Core specifications | Нет полного agent dispatcher/executor, безопасного worker isolation и рабочих агентных сценариев. |
| Backup & Recovery | Backup/restore architecture docs | Нет завершённого автоматизированного backup/restore drill и доказательств RPO/RTO. |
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
- CI подтверждает сборку текущей тестовой оболочки, но не работу полноценного Android клиента, pairing или sync на Realme 8i.

APK build baseline теперь воспроизводим и подтверждается CI; это не означает product-ready или acceptance-ready. До снятия Android acceptance blocker необходимо реализовать минимальный authenticated pairing/Bridge flow и покрыть его feature-level tests. Физическое тестирование на Realme 8i остаётся отдельной acceptance проверкой.

## 6. Следующий Stage 1 delivery order

1. **Android build baseline — implemented:** pinned Gradle 8.9 bootstrap scripts with distribution SHA-256 verification; Fast CI builds the debug APK after validating generated Gradle dependency metadata, while Full CI additionally compiles the instrumentation-test APK. Emulator tests intentionally remain disabled until instrumentation readiness requirements are met.
2. **Device identity and pairing:** QR payload parser и TLS pinning primitive реализованы; завершить owner-confirmed enrollment, Ed25519 installation identity, proof of possession, protected key storage, session/scopes/revocation и интеграцию pinning в transport.
3. **Authenticated Bridge:** открыть отдельный защищённый LAN Bridge listener; сохранить loopback-only границу UI/admin endpoints; добавить typed API и негативные security tests.
4. **Android client outbox:** локальный durable bounded SQLite outbox и immutable operation/idempotency envelopes реализованы; завершить transport delivery/retry, verified durable receipt/ACK, status lookup и reauthorization.
5. **Reconnect and conflict tests:** потеря/восстановление Wi-Fi, Core restart, duplicate/reordered delivery, lost ACK, tombstones, expiry, queue-full, revocation while offline и full resync.
6. **Physical-device acceptance:** установить Android APK на Realme 8i и Windows installer на целевой Windows PC; проверить pairing, двусторонний обмен, host sleep/restart, reconnect и сохранение данных.
7. **Только после подтверждения связки:** расширять чат и общие пользовательские функции. LLM остаётся optional; не блокировать Stage 1 из-за отсутствия мощного сервера.

## 7. Stage 2 migration boundary

Сохранять без изменения доменной семантики:
- operation IDs, idempotency keys, receipts, tombstones, cursor/causal metadata и audit provenance;
- domain/application service interfaces и Model Router interface;
- typed Bridge/client contracts и security semantics.

Меняемые или планируемые Stage 1 adapters:
- **SQLite → PostgreSQL:** SQLite persistence adapter уже используется Core Lite; Stage 2 заменяет его на PostgreSQL.
- **Local task/operation persistence → authoritative Mother persistence:** SQLite-backed task/effect records и Core-side operation journal существуют; Stage 2 переносит durable truth в Mother/PostgreSQL. Redis/Valkey остаётся только ephemeral coordination, не durable truth.
- **Local owner/device registry → central Mother identity:** planned Stage 1 adapter; локальный owner/device registry и pairing ещё не реализованы и должны быть построены до такой миграции.
- **Local Bridge transport/bootstrap → Stage 2 Bridge/API deployment:** planned Stage 1 adapter; authenticated LAN Bridge и Android client ещё не реализованы и должны быть построены до такой миграции.

Stage 2 migration требует export/import rehearsal, сверки counts/hashes/receipts/tombstones/cursors и доказательства отсутствия повторных side effects. Не переносить private keys или bearer session tokens как постоянную identity.

## 8. Вне текущего Stage 1

RRS expansion, Token/payments/VPN entitlements, Кадровик, B2B, distributed compute, production infrastructure, rented servers, paid APIs, multi-model server fleet, production backup/recovery и arbitrary agent code execution не входят в Stage 1. Их наличие в исторических документах или research не является разрешением расширять текущий объём работ.

---

**История архитектурных решений:** исходные owner decisions и прежние топологии сохранены в ADR-0006–ADR-0009 как исторические решения/контекст. Для текущего Stage 1 при конфликте применять ADR-0010–ADR-0015 и этот актуальный реестр, а не устаревшие delivery-order абзацы прежних снимков.
