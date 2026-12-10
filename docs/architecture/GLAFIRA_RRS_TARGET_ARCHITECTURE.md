> **FROZEN — OUT OF ACTIVE SCOPE UNTIL GLAFIRA v1.0.** Historical/experimental reference only. Do not use as active roadmap, implementation assignment or acceptance requirement. Reopening requires a new owner-approved ADR after Stage 1 acceptance. See [ADR-0006](adr/0006-consolidated-owner-decisions-and-v1-scope.md).

# GLAFIRA / РРС — целевая техническая архитектура

**Статус:** owner-provided target architecture baseline, интегрированная в проект 2026-12-04. Документ описывает целевую архитектуру и план, а не подтверждает наличие реализации. Версии зависимостей, лицензии, production deployment, цены и юридические решения проходят отдельные ADR/review.

## 1. Архитектурная формула

**GLAFIRA / РРС — Python-first система с единым авторитетным Core и раздельными клиентами и узлами.**

- Python GLAFIRA Core — источник истины для идентичности, устройств, разрешений, задач, ИИ-оркестрации, экономики, VPN entitlement, Кадровика, аудита, backup и метрик.
- GLAFIRA Mother — серверная платформа, на которой работает Core и управляемые сервисы. Mother — не desktop GUI и не пользовательский Node.
- Desktop Mother Console — административный control plane на Tauri v2 + Rust.
- Desktop Node — отдельный пользовательский фоновый узел сети на Tauri v2 + Rust.
- Android — тонкий нативный клиент на Kotlin + Jetpack Compose. PWA/WebView допустимы только для раннего UX-демо.
- GitHub Actions bot kit — Python.
- Frontend Mother Console: React + TypeScript; Node: Svelte + TypeScript.
- FastAPI/OpenAPI — структурированный интерфейс между Core и клиентами; TypeScript/Rust клиенты генерируются из версионируемого контракта.

Core принимает все критические решения. Клиенты не являются источником истины и не могут самостоятельно начислять/списывать токены, выдавать VPN, подтверждать доверие устройства, выполнять опасные задачи или менять политику.

## 2. Продукты и границы ответственности

### 2.1 GLAFIRA Mother / Python Core

Core владеет пользователями, устройствами, сессиями, pairing, privacy-preserving installation identity и revocation; policy, capabilities, approvals и аудитом; долговременным состоянием задач, назначениями, проверкой результатов и retry; ИИ-маршрутизацией, контекстом и provider adapters; token ledger; VPN entitlements; внутренним Кадровиком; backup snapshots, restore events, observability и feature flags.

В production Core работает как системный сервис, а не как дочерний процесс GUI: Linux systemd; Windows Service либо обоснованный эквивалент через NSSM/Task Scheduler; macOS launchd. Закрытие Mother Console не останавливает Core, Ollama, llama-server или vLLM.

### 2.2 Desktop Mother Console — административное приложение

Tauri v2 + Rust, frontend React + TypeScript. Это privileged admin control plane, а не пользовательский агент. Показывает health сервера/Core, GPU/VRAM, модели и очереди, устройства и сессии, ledger/сводки, VPN entitlements, платежные статусы, ботов, логи, ошибки, audit events, backup snapshots и feature flags. Может выполнять разрешённое управление сервисами и перезапуск через административный API.

Опасные действия выполняются через Rust commands с проверкой capability, пользователя, точных аргументов и целевого ресурса, подтверждением при необходимости и аудитом. Frontend не обходит Rust/Core policy boundary прямыми привилегированными запросами.

### 2.3 Desktop Node — пользовательский узел

Отдельное приложение Tauri v2 + Rust, frontend Svelte + TypeScript. MVP — tray-agent; зрелая версия — Rust daemon и отдельный Tauri UI.

Node выполняет heartbeat, pairing с Android, подписанные ограниченные задачи, показывает баланс и VPN-статус через Core API, хранит device token в OS keychain и соблюдает локальные consent/resource limits/pause/revoke.

Node **не** получает shell, произвольное выполнение команд, restart services, model management, admin logs, production secrets, права Mother или доступ к чужим устройствам. Он не меняет глобальную задачу, ledger или policy.

### 2.4 Android

Production-клиент — Kotlin + Jetpack Compose. Функции: регистрация/авторизация, чат и streaming, баланс, покупка токенов после юридического и платежного допуска, VPN entitlement/статус, heartbeat, разрешённые лёгкие задачи, offline queue, secure storage, privacy-preserving installation identity, backup/restore и resource governor.

PWA/WebView допустимы для демо, но не заменяют полноценный Android-агент с VPN, foreground service, Keystore, privacy-preserving installation identity и контролем фоновых ресурсов. Python не используется для production Android-клиента.

### 2.5 Запрет смешения

Mother, Mother Console и Node — разные роли и trust zones. Административная учётная запись Mother Console не вытекает из обычного Desktop/Node пользователя. Раздельные app identity, privileges, install/update boundaries, threat models и acceptance criteria обязательны.

## 3. Core API и транспорт

Core предоставляет versioned OpenAPI API для health/metrics; model/runtime status и разрешённых load/unload; devices/sessions/pairing/revocation; tasks/assignments/results; token accounts/balance/ledger; VPN profiles/entitlements; bots status; backup/restore; logs/errors/audit; feature flags; chat streaming.

FastAPI — базовая реализация API. SSE — предпочтительный первый streaming transport: проще для мобильных сетей и reverse proxy. WebSocket добавляется при подтверждённой потребности в двунаправленной realtime-связи.

Контракты типизированы, версионированы и проверяются schema/compatibility tests. TypeScript- и Rust-клиенты генерируются из OpenAPI; tooling фиксируется ADR. API/Bridge не выдаёт полномочий: авторизация проверяется в Core при каждом действии. Удалённый Core не вызывается по голому HTTP: нужны TLS, аутентификация, ротация credentials, replay protection и аудит. Секреты не попадают в model context, обычные логи или frontend state.

## 4. Модели и inference runtime

Модели работают отдельными сервисами, Core управляет ими через API:
- Ollama — dev/MVP runtime;
- vLLM — production/high-load candidate;
- llama-server / llama.cpp — отдельный runtime candidate для подходящих deployment-профилей.

Не встраивать Python, FastAPI, PyTorch, CUDA, модели и inference runtime в единый Tauri installer. Модели загружаются on-demand или управляются отдельным сервисом. Mother Console отображает статус, VRAM, модель, очередь и ошибки, выполняет разрешённые управляющие операции.

Предварительная серверная матрица, требующая benchmark и license review:
- 24 GB VRAM: основной worker Qwen2.5-Coder 14B; tester/reviewer Qwen2.5-Coder 7B; лёгкий router/classifier Qwen2.5 3B или аналог.
- 48 GB VRAM: architect/worker Qwen2.5-Coder 32B; secondary worker 14B; tester/reviewer 7B или 14B.
- DeepSeek-Coder может быть добавлен позднее для A/B сравнения.
- Qwen2.5-Coder — базовая целевая линейка, но точные артефакты, quantization, runtime, throughput и hardware не утверждаются без benchmark, license и cost review.

## 5. Android: локальный ИИ и ресурсные ограничения

Первый Android путь — server-only chat и детерминированная обработка команд. Затем добавляется local intent fallback: rule-based/classifier или компактная модель, распознающая только allow-listed intents: check_balance, buy_tokens, activate_vpn, stop_vpn, start_task, pause_task, help, faq, send_message, unknown.

Далее допускается Qwen2.5-1.5B-Instruct GGUF Q4_K_M для коротких offline answers на подходящих устройствах; Qwen2.5-3B-Instruct — только enhanced mode на мощных телефонах. Qwen 7B не является основной Android-моделью. Локальная модель не исполняет команды без Core policy.

Resource governor обязателен. Локальная LLM не работает в фоне и отключается/деградирует при батарее ниже 25%, critical thermal state, энергосбережении, низком свободном RAM или отсутствии активного взаимодействия. При зарядке и на подходящем устройстве возможен enhanced режим. RAM/thermal thresholds и модельные профили измеряются на поддерживаемом hardware.

Состояния клиента:
- ONLINE_SERVER_OK
- ONLINE_SERVER_DEGRADED
- OFFLINE_LOCAL_INTENT_ONLY
- OFFLINE_NO_LOCAL_MODEL
- AUTH_EXPIRED
- VPN_ACTIVE
- VPN_FAILED
- TOKEN_SYNC_PENDING
- DEVICE_QUARANTINED

UI показывает понятную причину состояния, а не только online/offline.

## 6. Offline queue, idempotency и авторитетное состояние

При потере сети Android ставит команду в локальную очередь со статусом pending и стабильным command_id/idempotency key. После reconnect Core гарантирует, что повторная доставка не повторит side effect. Offline-команда не считается выполненной до подтверждения Core.

Баланс, entitlement, trust, task assignment и permission не используют last-write-wins. Клиент получает authoritative result и обновляет локальное отображение. Тот же принцип действует для Node.

## 7. Python stack и данные Core

Базовый стек: FastAPI, Pydantic v2, SQLAlchemy 2.x, Alembic, PostgreSQL, Redis, Celery или Dramatiq/RQ, httpx, sse-starlette или WebSocket при обосновании, Ollama client или llama-cpp-python adapters, psutil, pynvml, structlog, OpenTelemetry, pytest, ruff, mypy, bandit. Kafka на старте не нужна.

PostgreSQL хранит users, devices, sessions, wallets/token_balances, token_ledger, vpn_profiles, vpn_entitlements, tasks, task_assignments, task_consensus, trust_events, honeypot_results, audit_logs, backup_snapshots и restore_events. Каждое изменение баланса отражается в append-only ledger; молчаливое изменение запрещено. Каждое устройство имеет случайный installation_id и привязанный публичный ключ устройства; аппаратный fingerprint не используется. Участие в экономике требует регистрации устройства и проверки Core.

Внешние модели вызываются только после policy check, consent, PII masking, budget enforcement и audit.

## 8. Token Ledger и VPN entitlement

Токены — внутренняя сервисная единица лояльности, не проектируемая как криптовалюта или ценная бумага; в заданной продуктовой модели они не являются средством вывода в фиат и не обмениваются вне сервиса. Возможное потребление: VPN, AI requests, генерация изображений, premium speed, static IP, дополнительные устройства, Kadrovik reports и будущие сервисы. Юридическая квалификация, продажи/покупки, налоги, платежи и пользовательские раскрытия требуют отдельной проверки по юрисдикциям до реальных платежей.

Ledger operations: PURCHASE, TASK_REWARD, VPN_SPEND, AI_SPEND, OSINT_SPEND, REFERRAL_BONUS, PENALTY, EXPIRATION, BURN, RESTORE_ADJUSTMENT. Ledger поддерживает idempotency, append-only postings, reconciliation, holds, refunds/reversals и audit. Исправления — связанными компенсирующими записями, не переписыванием истории. Клиент не меняет баланс.

VPN entitlement — отдельный объект Core, не выводимый из клиентского состояния. MVP тарифная модель — посуточная фиксированная стоимость как исходная гипотеза. Состояния: NONE, ACTIVE, EXPIRED, PAUSED, REVOKED, QUARANTINED. Активация: проверка баланса/разрешённой оплаты → ledger posting → генерация VPN profile → entitlement → доставка клиенту → audit. Отзыв возможен при payment failure, fraud, honeypot violation, legal request или security incident. Цены, payment integration и VPN provider требуют отдельных решений.

## 9. Кадровик: два изолированных продукта

**Kadrovik.Internal** — внутренний оркестратор сети: installation identity/enrollment, Trust Score evidence, task routing, honeypot, cross-validation, quarantine, reward policy events и audit trail. Он не редактирует ledger напрямую.

Предварительный Trust Score v0: baseline 50, диапазон 0–100; 0–39 quarantine, 40–69 standard, 70–89 reliable, 90–100 elite. Honeypot ориентир 10–15% контрольных задач: known-answer, impossible-condition, timing anomaly, duplicate installation identity or credential reuse. Cross-validation может назначать задачу трём устройствам и использовать 2-of-3 как стартовую политику. Это калибруемые предложения: нужны threat model, false-positive/negative review, appeals и human review. Один сигнал, root/emulator или IP/geolocation change не доказывает fraud автоматически.

**Kadrovik.External** — отдельный экспериментальный OSINT-продукт B2B/B2C. Не входит в beta без legal/privacy review. Только разрешённые открытые источники и lawful-purpose gates; запрещены закрытые базы, stolen data, личные переписки, обход авторизации, stalking и автоматические выводы виновности. Указание источника не разрешает scraping или обход его условий.

Отчёт содержит summary, confirmed facts, contradictions, risk flags, sources, retrieval date, confidence, manual verification recommendation и legal disclaimer. Обязательны data minimization, provenance, tenant isolation, retention/deletion, correction/dispute path и audit. External OSINT не выполняется на пользовательских distributed nodes по умолчанию и не смешивается с Internal telemetry/trust data.

## 10. GitHub Actions Python bot kit

Bot kit остаётся Python. Целевая структура:
- .github/ai-policy.yaml, .github/CODEOWNERS;
- requirements-bots.txt;
- scripts/bots/common/policy.py, github_api.py, report.py;
- scripts/bots/worker_adapter.py, tester_adapter.py, reviewer_adapter.py;
- scripts/bots/run_project_checks.sh, scripts/validate_contracts.py;
- .github/workflows/ai-worker.yml, ai-tester.yml, ai-reviewer.yml.

Триггеры: labels ai-plan / ai-worker либо команды /plan, /worker от OWNER, MEMBER или COLLABORATOR. Игнорировать github-actions[bot] и dependabot[bot] во избежание рекурсии.

Worker по умолчанию dry-run без WORKER_BOT_CMD. /plan только формирует план. /worker вызывает существующего Python bot, проверяет изменённые файлы и policy, запрещает forbidden paths, ограничивает diff и создаёт branch + draft PR. High-risk всегда требует needs-human-review.

Tester запускает детерминированные build/unit/lint/contract/security checks и публикует ai-tests-passed или ai-tests-failed. Его комментарий не заменяет CI и human approval. Reviewer оценивает diff/risk и помечает contract/token/VPN/Kadrovik/security changes; LLM-review advisory.

Auto-merge допустим только после отдельного policy decision для low-risk docs/markdown/test fixtures/labels. Запрещён для token ledger, payments, VPN entitlement, contracts, security, device trust, honeypot rules, OSINT legal logic, backup keys и production infrastructure. GPU-задачи не запускаются на обычном GitHub-hosted runner как будто GPU доступен. Self-hosted runner изолируется от production secrets и ограничивается по сети.

Для MVP допустим BOT_PAT с минимальными repository-scoped permissions и сроком 30–90 дней; GitHub App — последующая схема с granular permissions и short-lived installation tokens. Наличие App само по себе не делает бота автономным: автономность ограничивается task policy, sandbox, budgets, audit и human approval.

## 11. Backup and Recovery — P0

Backup and Recovery — P0. Состав: token balance/ledger snapshot, VPN entitlements, pairing metadata, preferences, разрешённые summaries агентских диалогов, task history references и restore audit events.

Требования: encryption at rest, отсутствие plaintext long-lived secrets, authentication для restore, versioned snapshots, logged restore events, юридически необходимые user-visible exports. Сценарии: reinstall, смена телефона и повторный pairing, server disaster, compromised device (revoke session/rotate keys/freeze suspicious tokens), dispute reconstruction по ledger history. Backup и sync — разные контракты.

## 12. Security, least privilege и prompt injection

- Credential vault, one-shot use где возможно, wipe sensitive buffers, no passphrase logging, rotatable long-lived tokens.
- Pairing требует owner confirmation; ключи и сессии отзываются и ротируются.
- VPN agent читает entitlement, но не тратит токены.
- OSINT bot читает только разрешённые открытые источники, не личные данные.
- Procurement bot читает продажи/остатки, но не меняет цены без approval.
- Code bot пишет код в sandbox, но не выполняет произвольные host commands.
- Инструменты вызываются только через structured function calling; модель не имеет прямого доступа к БД.
- Policy check, input sanitization, output schema validation, independent reviewer и audit обязательны для чувствительных операций.
- Money-moving operations требуют deterministic policy и exact-action approval.

## 13. Observability

Метрики: active/online devices, tasks completed/rejected, honeypot failures, token issued/spent/burned, VPN activations, payment success rate, local/server model latency, GPU utilization, battery drain estimate, crash rate и Android ANR rate.

Структурированные логи: trace_id, user_id, device_id, agent_role, event_type, policy_decision, tokens_delta, latency_ms, model_version, timestamp. Секреты и PII редактируются по умолчанию. Алерты: ledger mismatch, honeypot spike, VPN activation failure, payment webhook failure, Android crash/ANR spike, battery anomaly, model latency regression и duplicate installation IDs or credential-reuse signals.

## 14. Beta release gate и acceptance

Functional: registration, welcome tokens, ledger, in-app payment sandbox/approved flow, VPN activation, heartbeat, desktop node join, backup restore.

Security: no secrets in logs, credential vault wipe, installation ID uniqueness and public-key binding, schema-validated tool calls, prompt injection tests, quarantine blocks unauthorized rewards.

Android: local LLM never in background; battery/thermal guards; low-RAM fallback; crash/ANR thresholds measured and approved.

Economic: no double-spending, no unexplained balance changes, token caps, honeypot penalties and 100% ledger coverage for token operations.

Legal: user agreement, token classification/disclosures, OSINT disabled or separately approved, retention policy.

Beta acceptance target: at least 80% of testers complete install → register → receive tokens → understand token/VPN model → buy or earn tokens → activate VPN → background node → spend tokens → restore wallet/entitlement. Zero known double-spends and unexplained balance changes; 100% token operations have ledger entries; client cannot forge VPN entitlement; Android local LLM never runs in background; guards work; Node contributes safely; restore preserves wallet and entitlement. Это цели, не утверждение о текущем состоянии.

## 15. 90-day planning roadmap

Owner-provided planning horizon, не гарантия сроков и не разрешение параллельно реализовывать все продукты.

- **Days 1–15:** scope freeze, architecture/security audit, scope register, split docs, MVP DoD, Android local-model policy, token ledger invariants и Kadrovik.External legal review.
- **Days 16–30:** Core skeleton — users/devices, ledger, task queue, Trust Score v0, heartbeat API, audit log, VPN entitlement v0, backup snapshot schema.
- **Days 31–45:** Android alpha — chat UI, local intent router, structured output, payment sandbox, VPN toggle, background service, resource governor, basic restore.
- **Days 46–60:** Desktop Node alpha — tray agent, heartbeat, permitted task execution, phone pairing и minimal node status UI.
- **Days 61–75:** Kadrovik.Internal alpha — privacy-preserving installation identity/enrollment, honeypot v0, cross-validation v0, quarantine, trust events и anti-fraud rules.
- **Days 76–90:** closed beta 50–200 users, payment only after approval, metrics dashboards, crash/ANR monitoring, token economy review; B2B pilot API only if stable.

## 16. Scope freeze

**Active MVP:** GLAFIRA Core, GLAFIRA Bridge, Android client, Desktop tray/Node agent, Token Ledger, VPN Entitlement, Kadrovik.Internal alpha, Backup and Recovery baseline.

**Experimental:** Kadrovik.External OSINT, Intelligence Center, ChatGPT integration, minimal B2B API, advanced micro-tasks.

**Frozen:** iOS, Voice Assistant, SMM Specialist, Accountant, Medical/Scientific Consultant, Lawyer, Commercial Director, gamified UI, elaborate B2B cabinet, mass reviews/registrations, purchase of 2× RTX 3090 before cloud validation.

Не разрабатывать два desktop-продукта или Android/Desktop как равноценные полнофункциональные приложения одновременно. Сначала Android critical path: auth → server chat streaming → token balance → approved payment flow → VPN entitlement → heartbeat → offline queue → resource governor. Затем Mother Console как control plane и отдельно Desktop Node в установленной последовательности. iOS и voice остаются frozen до отдельного решения.

## 17. Обязательные запреты

1. Не смешивать Mother и Node, их privileges, app identities и trust zones.
2. Не давать клиентам власть над ledger, VPN entitlement, trust, security policy или опасными задачами.
3. Не использовать голый HTTP для удалённого Core.
4. Не встраивать Python/CUDA/модели в Tauri installer.
5. Не запускать Core как дочерний процесс GUI без service supervisor.
6. Не запускать локальную LLM Android в фоне.
7. Не разрешать high-risk autonomous merge ботов.
8. Не считать документированную функцию реализованной.
9. Не выпускать Kadrovik.External или реальные платежи до соответствующих legal/security gates.

## 18. Связь с существующей архитектурой

Документ конкретизирует общую архитектуру и читается вместе с Master Architecture, Master Roadmap, Product Topology, Cross-Product Contracts, Contracts v1 и STATUS.md.

При расхождении ранних candidate-only формулировок с данным owner-provided baseline приоритет имеет этот baseline для продуктовых границ и порядка MVP. Конкретные версии, лицензии, цены, production deployment и юридические решения требуют отдельных ADR/review. Архитектурная запись остаётся спецификацией, пока реализация и evidence не подтверждены отдельно.
