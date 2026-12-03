# Glafira / РРС — Technical Audit and MVP Freeze

**Status:** Proposed for approval  
**Owner:** Product / Architecture  
**Date:** 2026-12-04  
**Applies to:** GLAFIRA Core, GLAFIRA Bridge, Android, Desktop, Commercial Network, Кадровик, Intelligence Center, Backup & Recovery

---

## 1. Executive Summary

Проект Glafira / РРС обладает сильной концептуальной архитектурой: распределённая сеть устройств, внутренняя экономика токенов, VPN-слой, ИИ-агенты, модуль Кадровик, контракты `contracts/v1`, нативные клиенты и коммерческая модель.

Однако текущий скоуп слишком широк для ранней стадии. В проекте одновременно присутствуют или обсуждаются:

- Android;
- iOS;
- Windows Desktop;
- Windows Agent;
- Voice Assistant;
- SMM Specialist;
- Accountant;
- Medical / Scientific Consultant;
- Lawyer;
- Commercial Director;
- Intelligence Center;
- ChatGPT integration;
- OSINT Кадровик;
- B2B network;
- micro-tasks;
- distributed compute;
- backup & recovery;
- gamified UI.

Это создаёт риск, что проект станет архитектурно красивым, но не запускаемым как продукт.

Главная рекомендация:

> Сузить проект до одного вертикального MVP-среза:  
> **Android-агент + GLAFIRA Core + Token Ledger + VPN Entitlement + Кадровик.Internal alpha + Backup & Recovery baseline.**

Все остальные модули должны быть переведены в статус `Experimental` или `Frozen`.

---

## 2. Current State Assessment

### 2.1 Strengths

#### 1. Correct Core / Bridge / Clients decomposition

The project already separates:

- GLAFIRA Core;
- GLAFIRA Bridge;
- Android / Desktop / iOS clients;
- Commercial network;
- Intelligence Center.

This is a healthy platform decomposition. It allows:

- avoiding duplicated business logic in clients;
- centralized policy and security control;
- gradual platform adoption;
- contract-driven integration.

#### 2. Presence of `contracts/v1`

Contracts are a strong foundation. If they are used for:

- SDK generation;
- compatibility tests;
- versioning;
- migration planning;
- breaking-change prevention;

they will significantly improve engineering discipline.

#### 3. Attention to Backup & Recovery

For a product involving tokens, VPN profiles, device pairing, and user settings, backup and recovery is not a feature. It is a trust requirement.

#### 4. Commercial model understanding

VPN + tokens + micro-tasks + B2B + distributed compute is not just a chatbot. It is an attempt to build an economic network. Conceptually this is strong.

---

### 2.2 Key Risks

#### Risk 1: Scope creep

Too many roles and platforms are being developed or discussed in parallel. This is the main early-stage risk.

#### Risk 2: Mixing external and internal Кадровик

Currently “Кадровик” can mean:

- HR agent for users;
- OSINT service;
- internal device orchestrator;
- anti-fraud system;
- task router;
- reputation system;
- B2B product.

This must be split into two separate modules.

#### Risk 3: Legal sensitivity of external OSINT

Кадровик.External processes personal data from open sources. Without a clear legal perimeter, this can create regulatory and reputational risks.

#### Risk 4: Android overload

If Android tries to become a full AI device, it will drain battery, consume memory, and damage user trust.

#### Risk 5: Early dependency on external models

Integration with ChatGPT or other external APIs must be an optional provider, not a default core dependency.

#### Risk 6: Lack of formal release gate

There is no strict definition yet of what constitutes MVP, beta, release candidate, or required acceptance criteria.

---

## 3. Governance Principles

This document introduces the following project rules.

### Rule 1: Clients are not the source of truth

GLAFIRA Core is the source of truth for:

- identity;
- device trust;
- token balances;
- VPN entitlements;
- task assignment;
- policy decisions;
- audit logs.

Android and Desktop must not self-authorize economic or security-sensitive operations.

### Rule 2: No silent token mutation

Every token balance change must be recorded in `token_ledger`.

Allowed operation reasons:

```text
PURCHASE
TASK_REWARD
VPN_SPEND
AI_SPEND
OSINT_SPEND
REFERRAL_BONUS
PENALTY
EXPIRATION
BURN
RESTORE_ADJUSTMENT
```

### Rule 3: No device trust without fingerprint

A device cannot participate in the economy until it has a unique `device_fingerprint`.

### Rule 4: No VPN entitlement without Core approval

Android/Desktop cannot self-issue VPN access. VPN activation must pass through Core policy and entitlement service.

### Rule 5: No external model call without policy check

External APIs such as ChatGPT are optional providers. Before any external call, Core must verify:

- user consent;
- PII masking;
- budget limits;
- allowed data categories;
- audit logging.

### Rule 6: Кадровик.Internal and Кадровик.External must be separated

Internal network orchestration and external OSINT product have different risks, owners, and release gates.

### Rule 7: External OSINT is experimental until legal review

Кадровик.External must not enter beta without:

- legal review;
- source restrictions;
- disclaimers;
- audit logging;
- data retention policy.

### Rule 8: Android local LLM must be resource-governed

Local inference must not run in background. It must degrade or disable under:

- low battery;
- high thermal state;
- low RAM;
- power saver mode;
- background execution.

### Rule 9: Backup & Recovery is P0

Backup and recovery is mandatory before beta. It is a trust requirement, not a nice-to-have.

### Rule 10: Release gate must pass before beta

Functional, security, Android performance, economic, legal, and backup restore checks must pass before release.

---

## 4. MVP Vertical Slice

### 4.1 MVP Goal

The first beta must prove one complete user journey:

```text
install Android agent
→ register
→ receive welcome tokens
→ understand VPN and token model
→ buy tokens in-app or earn them via allowed background activity
→ activate VPN
→ leave app running as a network node
→ spend tokens on VPN / AI / future services
→ restore wallet and entitlement via Backup & Recovery
```

### 4.2 MVP Server Goal

The server must prove:

```text
heartbeat ingestion
→ device registration
→ trust score initialization
→ task queue
→ token ledger emission
→ VPN entitlement activation
→ audit logging
→ backup snapshot
```

### 4.3 MVP Non-goals

The following are explicitly excluded from MVP:

- iOS;
- Voice Assistant;
- SMM Specialist;
- Accountant;
- Medical / Scientific Consultant;
- Lawyer;
- Commercial Director;
- beautiful B2B cabinet;
- full external OSINT Кадровик;
- gamified UI;
- mass review/registration micro-tasks;
- external ChatGPT integration as default;
- distributed rendering;
- heavy procurement / sales bots;
- purchase of 2x RTX 3090 before cloud validation.

---

## 5. Scope Freeze Register

| Module | Status | Owner | Notes |
| :--- | :--- | :--- | :--- |
| GLAFIRA Core | Active MVP | Architecture | Policy, identity, ledger, tasks |
| GLAFIRA Bridge | Active MVP | Security | Pairing, vault, secure exchange |
| Android client | Active MVP | Mobile | Primary user client |
| Desktop tray/node agent | Active MVP lite | Desktop | Tray/node agent only |
| Token Ledger | Active MVP | Economy | Mandatory audit |
| VPN Entitlement | Active MVP | Network | Daily model |
| Кадровик.Internal | Active MVP alpha | Anti-fraud | Trust, routing, honeypot |
| Backup & Recovery | Active P0 | Ops | Trust requirement |
| Кадровик.External OSINT | Experimental | Legal/Product | Not in beta unless approved |
| Intelligence Center | Experimental | AI | Start with router/eval |
| iOS | Frozen | Mobile | Post-Android stabilization |
| Voice Assistant | Frozen | Product | Not core |
| SMM Specialist | Frozen | Roles | Separate product |
| Accountant | Frozen | Roles | High compliance risk |
| Medical / Scientific Consultant | Frozen | Roles | High risk |
| Lawyer | Frozen | Roles | Separate legal product |
| Commercial Director | Frozen | Roles | Not MVP |
| ChatGPT integration | Experimental optional | AI | Fallback only |
| Gamified UI | Frozen | UX | After API/metrics |
| B2B beautiful cabinet | Frozen | Product | API first |
| Mass reviews/registrations | Frozen | Anti-fraud | High fraud risk |
| Purchase 2x RTX 3090 | Deferred | Infra | Cloud test first |

---

## 6. Architecture Review

### 6.1 GLAFIRA Core

Core must be the authority layer.

Minimum MVP entities:

```text
users
devices
sessions
wallets / token_balances
token_ledger
vpn_profiles
vpn_entitlements
tasks
task_assignments
task_consensus
trust_events
honeypot_results
audit_logs
backup_snapshots
restore_events
```

Minimum MVP policies:

1. No silent token mutation.
2. No device trust without fingerprint.
3. No VPN entitlement without Core approval.
4. No external model call without policy check.
5. No dangerous tool execution without approval.
6. All actions traceable.

Required trace fields:

```text
trace_id
user_id
device_id
agent_role
tool_called
input_hash
output_hash
policy_decision
tokens_spent
latency
model_version
reviewer_decision
timestamp
```

### 6.2 GLAFIRA Bridge

Bridge must handle secure device exchange.

Minimum responsibilities:

- device pairing;
- owner confirmation;
- credential vault;
- secure command exchange;
- one-shot secret handling;
- buffer wiping after use;
- session rotation;
- audit of pairing events.

### 6.3 Android Client

Android is a thin user agent, not a pocket server.

Responsibilities:

- chat UI;
- local intent recognition;
- balance display;
- in-app payment;
- VPN toggle;
- background heartbeat;
- allowed lightweight tasks;
- resource governor;
- backup prompt / restore.

### 6.4 Desktop / Windows Agent

Desktop is a network and compute node.

Minimum MVP Desktop agent:

- tray agent;
- auto-start;
- heartbeat;
- bandwidth sharing;
- simple task execution;
- token balance display;
- secure pairing with phone;
- credential vault;
- minimal status UI.

Desktop must not become a second full Android client in MVP.

### 6.5 iOS

Status: Frozen.

Reason:

- iOS background limitations;
- higher review friction;
- Android/Desktop are sufficient for initial network validation.

---

## 7. Android Local Model Matrix

### 7.1 Recommended Runtime

```text
llama.cpp / GGUF
```

Reason:

- mature ecosystem;
- supports Qwen GGUF models;
- flexible quantization;
- structured output support;
- easier CPU fallback;
- good fit for hybrid phone/server architecture.

### 7.2 Device Classes and Models

| Device class | Model | Format | Context | Role |
| :--- | :--- | :--- | :--- | :--- |
| Low-end | Qwen2.5-0.5B-Instruct | GGUF Q4_K_M | 512–1024 | intent routing only |
| Mid-range | Qwen2.5-1.5B-Instruct | GGUF Q4_K_M | 1024–2048 | primary local agent |
| High-end | Qwen2.5-3B-Instruct | GGUF Q4_K_M | 2048–4096 | enhanced local chat |

### 7.3 Structured Output Requirement

Local model must not freely generate long text by default.

Minimum output format:

```json
{
  "intent": "buy_tokens",
  "amount": 1000,
  "confidence": 0.93,
  "requires_server": true
}
```

Allowed MVP intents:

```text
check_balance
buy_tokens
activate_vpn
stop_vpn
start_task
pause_task
help
faq
send_message
unknown
```

### 7.4 Resource Governor

| Condition | Action |
| :--- | :--- |
| Battery < 25% | Disable local LLM |
| Thermal state critical | Disable local LLM |
| App in background | Heartbeat/network tasks only, no LLM |
| Low RAM | Fall back to 0.5B or server-only |
| Power saver mode | Disable local LLM |
| Charging + high-end device | Allow 3B local mode |

### 7.5 Prohibited Android Behavior

- local LLM in background;
- 7B model as default;
- long context 8K–32K on phone;
- free-form long generation locally;
- using LLM as a mining mechanism;
- solving server-heavy tasks locally.

---

## 8. Token Economics v0

### 8.1 Token Status

Glafira tokens are internal loyalty units.

They are:

- not cryptocurrency;
- not securities;
- not payment instruments;
- not withdrawable to fiat;
- not exchangeable to rubles outside the service;
- subject to freezing, penalty deduction, or burn under violations.

### 8.2 Emission v0

| Activity | Tokens / day |
| :--- | :--- |
| Mobile passive Wi-Fi | 5 |
| Mobile passive 4G/5G | 10 |
| Desktop passive | 15–20 |
| VPS small | 15–20 |
| VPS medium | 25–35 |
| VPS large | 40–60 |
| Active simple task | 5–20 |
| Expert validation | 10–30 |

### 8.3 Caps

Required caps:

- max tokens per device per day;
- max tokens per user per day;
- progressive decay for excessive nodes;
- no emission for quarantined devices;
- referral bonus caps.

### 8.4 Sinks

Tokens must be spendable on:

- VPN days;
- AI text requests;
- image generation;
- premium speed;
- static IP;
- extra devices;
- Кадровик reports;
- future services.

### 8.5 Ledger Invariant

Every operation must produce a ledger entry:

```text
user_id
amount_delta
balance_after
reason
reference_id
created_at
```

---

## 9. VPN Entitlement Specification

### 9.1 Pricing Model

MVP uses a simple daily model:

```text
1 day = fixed price
no bulk monthly discount in core pricing
```

Tokens may cover VPN days.

### 9.2 Entitlement States

```text
NONE
ACTIVE
EXPIRED
PAUSED
REVOKED
QUARANTINED
```

### 9.3 Activation Flow

1. User requests VPN.
2. Core checks balance / entitlement.
3. Core deducts tokens or accepts payment confirmation.
4. Core generates VPN profile / WireGuard config.
5. Android receives entitlement.
6. Android raises VPN tunnel.
7. Event is written to audit log.

### 9.4 Revocation

VPN may be revoked for:

- payment failure;
- fraud;
- honeypot violation;
- legal request;
- security incident.

---

## 10. Кадровик.Internal Specification

### 10.1 Purpose

Кадровик.Internal manages network quality.

It owns:

- device fingerprint;
- trust score;
- task routing;
- honeypot engine;
- cross-validation;
- quarantine;
- token reward policy;
- audit trail.

### 10.2 Trust Score v0

Default score:

```text
50
```

Range:

```text
0–100
```

Events:

| Event | Effect |
| :--- | :--- |
| Successful validated task | +2 |
| 7-day stable uptime streak | +5 |
| Mobile 4G/5G network confirmed | +10 |
| Honeypot failure | -15 |
| Suspicious rapid identical answers | -20 |
| Emulator/root detected | -10 |
| Sudden geo/IP anomaly | -5 |
| Verified expert validation contribution | +3 |

### 10.3 Thresholds

| Score | Status |
| :--- | :--- |
| 0–39 | Quarantine |
| 40–69 | Standard |
| 70–89 | Reliable |
| 90–100 | Elite |

### 10.4 Honeypot Engine

10–15% of task flow should include control tasks.

Types:

1. Known-answer task.
2. Impossible-condition task.
3. Timing anomaly task.
4. Duplicate fingerprint task.

On honeypot failure:

- record in `honeypot_results`;
- reduce trust score;
- freeze payouts;
- possible quarantine.

### 10.5 Cross-validation v0

For MVP, simple majority consensus is sufficient:

- task sent to 3 devices;
- if 2 answers match, consensus approved;
- outlier receives minor trust penalty;
- all participants receive base reward except honeypot failures.

Later versions:

- weighted by trust score;
- expert validation;
- arbitration.

---

## 11. Кадровик.External OSINT Specification

### 11.1 Status

```text
Experimental
```

Must not enter beta without legal review.

### 11.2 Allowed Sources

Only open sources:

- ФССП;
- Федресурс;
- ГАС «Правосудие»;
- public resumes;
- public social profiles;
- GitHub / Behance / ResearchGate;
- public news mentions;
- breach existence checks without exposing breach data.

### 11.3 Forbidden

- private databases;
- stolen data;
- access to personal correspondence;
- authorization bypass;
- stalking use;
- automatic guilt conclusions.

### 11.4 Required Report Format

Every report must include:

```text
1. Summary
2. Confirmed facts
3. Contradictions
4. Risk flags
5. Sources
6. Retrieval date
7. Confidence level
8. Manual verification recommendation
9. Legal disclaimer
```

### 11.5 Legal Disclaimer Template

```text
Отчёт сформирован на основе открытых источников и носит информационный характер.
Он не является юридическим заключением, доказательством виновности или основанием для дискриминации.
Финальное решение требует ручной проверки уполномоченным лицом.
```

---

## 12. Intelligence Center v0

### 12.1 Do Not Build a Full Learning Brain Immediately

Intelligence Center starts with three simple layers:

1. Model Router;
2. Evaluation Harness;
3. Knowledge Base / RAG.

### 12.2 Model Router v0

Routing:

```text
Simple local intent → Android small model
Normal chat / short answer → server quantized model
Code / OSINT summary → server coder/reasoning model
Premium complex reasoning → optional external API
```

### 12.3 Evaluation Harness

Minimum tests:

- Russian language quality;
- structured JSON validity;
- code compilation / lint smoke;
- latency;
- memory footprint;
- refusal / safety behavior;
- token budget compliance.

### 12.4 RAG

Only after:

- source registry;
- permission model;
- PII redaction;
- citation format;
- freshness policy.

---

## 13. Backup & Recovery Specification

### 13.1 Minimum Coverage

Backup must cover:

- token balance snapshot;
- VPN entitlements;
- device pairing metadata;
- user preferences;
- agent conversation summaries, if permitted;
- task history references;
- restore audit events.

### 13.2 Security Requirements

- encryption at rest;
- no plaintext long-lived secrets;
- restore requires authentication;
- restore events logged;
- versioned snapshots;
- user-visible export where legally required.

### 13.3 Recovery Scenarios

| Scenario | Requirement |
| :--- | :--- |
| Reinstall app | Restore balance and VPN entitlement |
| Change phone | Re-pair device, preserve user wallet |
| Server disaster | Restore from encrypted snapshot |
| Compromised device | Revoke session, rotate keys, freeze suspicious tokens |
| User dispute | Reconstruct token ledger history |

---

## 14. Security Requirements

### 14.1 Credential Vault

- one-shot use where possible;
- wipe buffers after use;
- no logging of passphrases;
- device pairing requires owner confirmation;
- long-lived tokens must be rotatable.

### 14.2 Least Privilege

Each agent/tool gets only required scopes.

Examples:

```text
VPN agent: read entitlement, cannot spend tokens
OSINT bot: read public sources, cannot access private data
Procurement bot: read sales/inventory, cannot change prices without approval
Code bot: write code in sandbox, cannot execute arbitrary host commands
```

### 14.3 Prompt Injection Defense

- tools only via structured function calling;
- model cannot directly access DB;
- money-moving operations require policy check;
- input sanitization;
- output schema validation;
- independent reviewer layer.

---

## 15. Observability Requirements

### 15.1 Metrics

Minimum metrics:

```text
active_devices
online_devices
tasks_completed
tasks_rejected
honeypot_failures
token_issued
token_spent
token_burned
vpn_activations
payment_success_rate
local_model_latency
server_model_latency
gpu_utilization
battery_drain_estimate
crash_rate
android_anr_rate
```

### 15.2 Logs

Structured logs with:

```text
trace_id
user_id
device_id
agent_role
event_type
policy_decision
tokens_delta
latency_ms
model_version
timestamp
```

### 15.3 Alerts

Alerts for:

- token ledger mismatch;
- sudden honeypot failure spike;
- VPN activation failure spike;
- payment webhook failure;
- Android crash spike;
- battery drain anomaly;
- model latency regression;
- suspicious device fingerprint duplication.

---

## 16. Release Gate Checklist

Beta may be released only if all checklist items pass.

### Functional

- [ ] User can register.
- [ ] User receives welcome tokens.
- [ ] Token ledger records welcome issuance.
- [ ] User can view balance.
- [ ] User can buy tokens in-app.
- [ ] Payment webhook credits tokens exactly once.
- [ ] User can activate VPN.
- [ ] VPN entitlement expires correctly.
- [ ] Background heartbeat works.
- [ ] Desktop node can join network.
- [ ] Backup snapshot can be restored.

### Security

- [ ] No plaintext secrets in logs.
- [ ] Credential vault wipes buffers.
- [ ] Device fingerprint uniqueness enforced.
- [ ] Token mutation requires ledger entry.
- [ ] Tool calls are schema-validated.
- [ ] External model calls require policy check.
- [ ] Prompt injection test suite passes.
- [ ] Quarantine blocks token rewards.

### Android Performance

- [ ] Local model does not run in background.
- [ ] Battery < 25% disables local LLM.
- [ ] Thermal throttle disables local LLM.
- [ ] Low RAM falls back to 0.5B or server-only.
- [ ] ANR rate below agreed threshold.
- [ ] Crash rate below agreed threshold.
- [ ] Local intent latency acceptable.

### Economic

- [ ] Token issuance caps work.
- [ ] Honeypot penalties work.
- [ ] No double spending.
- [ ] No negative balances without audit.
- [ ] Referral bonuses capped.
- [ ] VPN pricing consistent.

### Legal / Compliance

- [ ] User agreement updated.
- [ ] Token status clearly defined as internal loyalty units.
- [ ] OSINT external module disabled unless approved.
- [ ] Data retention policy published.
- [ ] Backup consent explicit.
- [ ] Disclaimer present for analytical reports.

---

## 17. Beta Acceptance Criteria

Closed beta is successful if:

1. At least 80% of testers complete the full user journey.
2. There are zero known token double-spends.
3. There are zero unexplained balance changes.
4. 100% token operations have ledger entries.
5. VPN entitlement cannot be forged by client.
6. Android local LLM never runs in background.
7. Battery/thermal guards work.
8. Desktop node can contribute safely.
9. Backup restore preserves wallet and entitlement.
10. External OSINT remains disabled or separately approved.

---

## 18. 90-Day Roadmap

### Days 1–15: Freeze and Spec

- approve this audit document;
- publish scope freeze register;
- split docs;
- define MVP definition of done;
- lock Android local model matrix;
- define token ledger invariants;
- legal review for Кадровик.External.

### Days 16–30: Core Skeleton

- users/devices;
- token ledger;
- task queue;
- trust score v0;
- heartbeat API;
- audit log;
- VPN entitlement v0;
- backup snapshot schema.

### Days 31–45: Android Alpha

- chat UI;
- local intent router;
- structured output;
- in-app payment;
- VPN toggle;
- background service;
- resource governor;
- restore flow basic.

### Days 46–60: Desktop Node Alpha

- tray agent;
- heartbeat;
- bandwidth sharing;
- simple task execution;
- pairing with phone;
- node status UI minimal.

### Days 61–75: Кадровик.Internal Alpha

- device fingerprint;
- honeypot v0;
- cross-validation v0;
- quarantine;
- trust events;
- anti-fraud rules.

### Days 76–90: Closed Beta

- 50–200 users;
- real payments;
- metrics dashboards;
- crash/ANR monitoring;
- token economy review;
- first B2B pilot API only if stable.

---

## 19. Documentation Migration Proposal

This document does not require immediate physical file moves. It proposes the following target structure.

| Current reference | Proposed target |
| :--- | :--- |
| GLAFIRA_CORE_FOUNDATION_SPEC.md | docs/core/GLAFIRA_CORE_FOUNDATION_SPEC.md |
| GLAFIRA_BRIDGE.md | docs/bridge/GLAFIRA_BRIDGE.md |
| GLAFIRA_DESKTOP.md | docs/clients/desktop/GLAFIRA_DESKTOP.md |
| VOICE_ASSISTANT_PLUGIN.md | docs/roles/experimental/VOICE_ASSISTANT_PLUGIN.md |
| SMM_SPECIALIST_ROLE.md | docs/roles/frozen/SMM_SPECIALIST_ROLE.md |
| SPECIALIST_ROLES.md | docs/roles/frozen/SPECIALIST_ROLES.md |
| GLAFIRA_INTELLIGENCE_CENTER.md | docs/intelligence/GLAFIRA_INTELLIGENCE_CENTER.md |
| GLAFIRA_BACKUP_AND_RECOVERY.md | docs/operations/GLAFIRA_BACKUP_AND_RECOVERY.md |
| IMPLEMENTATION_ROADMAP.md | docs/operations/IMPLEMENTATION_ROADMAP.md |
| GLAFIRA Network | docs/commercial/GLAFIRA_NETWORK.md |
| Account Auth and Identity | docs/core/ACCOUNT_AUTH_AND_IDENTITY.md |

Important:

> Actual file moves should be done only after confirming exact paths in the repository. Physical reorganization should be a separate PR.

---

## 20. Final Recommendation

Main recommendation:

> Do not build all roles and all platforms at once. First make one reliable vertical slice: Android + Core + Token Ledger + VPN + Кадровик.Internal.

If this slice works securely, economically balanced, and does not drain the user’s phone, then gradually enable:

- Desktop compute;
- Intelligence Center;
- B2B API;
- Кадровик.External;
- micro-tasks;
- premium models;
- gamified UI.

If the team continues developing all directions in parallel, the project risks remaining architecturally beautiful but operationally unfocused.

---

## Appendix A. Compact Scope Freeze Register

| Module | Status |
| :--- | :--- |
| GLAFIRA Core | Active MVP |
| Bridge | Active MVP |
| Android | Active MVP |
| Desktop | Active MVP lite |
| Token Ledger | Active MVP |
| VPN Entitlement | Active MVP |
| Кадровик.Internal | Active MVP alpha |
| Backup & Recovery | Active P0 |
| Кадровик.External OSINT | Experimental |
| Intelligence Center | Experimental |
| ChatGPT integration | Experimental optional |
| iOS | Frozen |
| Voice Assistant | Frozen |
| SMM Specialist | Frozen |
| Accountant | Frozen |
| Medical / Scientific | Frozen |
| Lawyer | Frozen |
| Commercial Director | Frozen |
| Gamified UI | Frozen |
| B2B cabinet | Frozen |
| Mass reviews/registrations | Frozen |
| 2x RTX 3090 purchase | Deferred |

---

## Appendix B. Compact Release Gate Checklist

```markdown
## Functional
- [ ] Registration works
- [ ] Welcome tokens credited
- [ ] Token ledger records all changes
- [ ] In-app payment works
- [ ] VPN activation works
- [ ] Background heartbeat works
- [ ] Desktop node joins
- [ ] Backup restore works

## Security
- [ ] No secrets in logs
- [ ] Credential vault wipes buffers
- [ ] Device fingerprint uniqueness enforced
- [ ] Tool calls schema-validated
- [ ] Prompt injection tests pass
- [ ] Quarantine blocks rewards

## Android
- [ ] No local LLM in background
- [ ] Battery guard works
- [ ] Thermal guard works
- [ ] Low RAM fallback works
- [ ] Crash/ANR thresholds met

## Economic
- [ ] No double spending
- [ ] No unexplained balance changes
- [ ] Token caps work
- [ ] Honeypot penalties work

## Legal
- [ ] User agreement updated
- [ ] Token status defined
- [ ] OSINT external module disabled or approved
- [ ] Data retention policy published
```
