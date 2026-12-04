# Owner Decision Queue

**Status:** active queue for genuinely unresolved decisions only. Consolidated owner answers 1–54 are accepted in [ADR-0006](adr/0006-consolidated-owner-decisions-and-v1-scope.md); the 40 follow-up decisions are accepted in [ADR-0007](adr/0007-core-server-bridge-security-release-decisions.md). Do not ask these decisions again. WS13–WS16 backlog questions below are frozen until v1.0 and must not be treated as active questions, planning or assignments. The v0.1 Core/Android baseline remains governed by ADR-0001/0002; current Android + Mother Desktop test topology by ADR-0005. Owner decisions 41–52 are accepted in [ADR-0008](adr/0008-privacy-backup-remote-access-and-contribution-governance.md).

> **RRS scope freeze:** RRS is out of scope until v1.0. WS13–WS16 research has moved to [experimental RRS archive](../experimental/rrs/README.md). Historical queue entries are retained for traceability only.
**Rule:** present one decision block at a time. Record the owner's exact choice and constraints in an ADR before changing a candidate to Accepted.

## Order of discussion

### Gate 1 — Product/platform scope
1. **Resolved by owner decision Q85:** Windows Desktop + Android for the first release; Android connects over home Wi-Fi / local LAN; no mandatory cloud. iOS and Windows Agent are later; Web is excluded. See ADR-0003.
2. **Deferred — iOS is frozen for the current stage.** When iOS is explicitly reopened after Android/Core stabilization, decide accessibility parity (VoiceOver, Dynamic Type, native navigation) as part of the iOS release gate.
3. **Minimum reference profile resolved by owner decision Q86:** the owner's weakest Android device, Realme 8i (RMX3151), 4 GB RAM, 128 GB storage, Android 13 / realme UI. CPU/SoC-specific limits and thermal/battery benchmark thresholds still require measurement. See ADR-0003.

### Gate 2 — Core architecture
4. **Resolved by owner decision 84:** first full Mother release is local-only on one computer. No mandatory remote server or cloud. Local Mother is the control center; core functions and data remain available offline. Network, external models and multi-device sync are optional extensions. Architecture must allow later expansion without rewriting Core.
5. **Resolved by ADR-0006 decision 23:** each external-provider action requires separate explicit owner approval in MVP; persistent standing provider policies are deferred.
6. **Resolved by ADR-0006 decision 4 and ADR-0005:** Android + Mother Desktop synchronization is in the current acceptance scope, with entity-specific CRDT/authority rules.
7. **Resolved by ADR-0006 decisions 4 and 15:** user data/memory/settings/project context use approved CRDT sync; Android transfers dialogue text and minimal client metrics in MVP; other personal data requires separate consent.

### Gate 3 — Data, security and recovery
8. **Resolved by ADR-0006 decision 17:** recovery key/owner backup only; no support bypass or service-side encryption reset; loss of all recovery material means loss of encrypted data.
9. **Resolved by ADR-0007 decisions 14–17:** envelope encryption, Argon2id-derived KEK, random DEK, full SQLite encryption, per-device keys and app-level authentication.
10. **Resolved by ADR-0008 decisions 41–45:** diagnostic retention classes/redaction, owner-controlled conversation retention and archive, metadata-first tool logs with temporary debug capture, protected local plus optional additional backup destinations, 14 automatic daily snapshots and bounded manual snapshots.

### Gate 4 — Framework and implementation choices
11. **Deferred/resolved by ADR-0006 decision 46:** if iOS is reopened after Android/Core stabilization, use KMP domain logic + native SwiftUI. iOS is frozen for the current stage.
12. **Resolved by ADR-0006 decision 2:** Tauri 2 + Rust is accepted for GLAFIRA Mother Desktop and future Desktop Node. Exact frontend libraries/dependency versions remain subject to review.
13. **Resolved by ADR-0006 decision 6:** three memory levels; SQLite locally, PostgreSQL for a separately deployed server Core; prefer maintained sqlite-vec if vector retrieval is justified; no separate vector DB in v0.1.
14. **Resolved by ADR-0007 decisions 23–26:** lightweight Android local capability, Mother local fallback/control, Server primary for heavy tasks when deployed; no silent external-provider fallback; verified manual model downloads and sandbox evaluation.
15. **Resolved by ADR-0006 decisions 24–28:** voice is out of MVP; later begin with local push-to-talk, not wake word/background listening.
16. **Resolved by ADR-0007 decision 27:** typed internal tool contract first; MCP may be added later as an adapter.

### Gate 5 — Distribution and governance
17. **Resolved by ADR-0007 decisions 2, 3, 36–38:** Android signed direct APK for MVP; Mother signed updater with owner-confirmed install; Linux primary for separately deployed Server; exact Windows build support only after tests.
18. **Resolved by ADR-0007 decision 39:** Apache-2.0 selected as project-level license direction, subject to dependency compatibility and notices audit before publishing the LICENSE file.
19. **Resolved by ADR-0008 decision 51:** system/project-owned assets preferred; third-party assets require provenance and license records in ASSETS_LEDGER.md and the machine-readable asset ledger. Model weights remain separately governed by MODEL_LICENSE_LEDGER.md.

## Evidence required before each decision

For every framework or component choice, bring:
- exact upstream repository and version/revision;
- direct and transitive license evidence;
- security and maintenance review;
- supported-platform matrix;
- resource/performance measurements on the minimum device;
- integration and operational costs;
- data migration and replacement path;
- alternatives, including defer/build-nothing.

The queue is not a survey to answer all at once. The owner may defer any decision. A deferred decision remains Proposed and blocks only the dependent implementation.


## Additional owner decisions — Kadrovik and token economy (WS13–WS15)

These blocks are intentionally scheduled after the user has finished supplying architecture material. They are not an invitation to resume the poll early.

### WS13 — External OSINT product
20. Which customer use cases are in scope at launch: organization due diligence, self-checks, HR/recruiting, security/compliance, investor research? Which are explicitly out of scope?
21. What lawful-purpose/authority standard must a customer satisfy before person-related checks?
22. Should the initial release focus on organizations and self-checks, deferring broad third-party person dossiers until safeguards and legal review pass?
23. Which sources are allowed, and which must be excluded (including account-enumeration tools, court materials, enforcement records and sensitive categories)?
24. What report fields, retention period, correction/appeal process and human-review requirements are acceptable?
25. Is automated risk scoring permitted at all? If yes, what decisions must it never make autonomously?

### WS14 — Internal network workforce
26. Which node types may participate: personal phones, desktops, owner-operated VPS, third-party servers?
27. What explicit opt-in, resource limits, quiet hours, pause/revoke and task visibility must every worker have?
28. Which task categories are allowed for distributed user devices, and which are prohibited?
29. What evidence is sufficient to verify task completion and node capability? What independent/redundant verification is required?
30. How should Trust Score be dimensioned, explained, aged/decayed, appealed and corrected? Which sanctions require human review?
31. Are career levels and rewards desired, and what rights/limits should each level grant?

### WS15 — Token economy
32. Is the first implementation a non-transferable internal service-credit ledger, or should transferable tokens be evaluated? No legal classification is assumed.
33. Which issuance sources are allowed, what caps/reserves apply, and who can authorize issuance?
34. For OSINT and other services, should payment be a burn, treasury transfer, or provider settlement? These are economically different.
35. Are purchases, peer-to-peer transfers, redemption or fiat conversion in scope? Each requires separate legal and accounting review.
36. What happens on failed tasks, disputed results, refunds, chargebacks, fraud reversals and account closure?
37. What economic invariants and reporting must be visible to the owner (supply, liabilities, reserves, issuance, burn, velocity, service margin, reward cost)?

**Frozen until v1.0:** all WS13–WS16 questions in this section and below are historical backlog only. Do not resume this questionnaire, create implementation tasks or infer approval from preserved proposals. Reopening requires a new ADR after Stage 1 acceptance.


### Additional WS14 operating-policy decisions

38. Should the enrollment baseline remain Trust Score 50/100, and should the four proposed access bands be 0–39, 40–69, 70–89 and 90–100?
39. Which Trust Score dimensions and evidence should be visible to the owner and node operator? What score decay, contribution caps and minimum sample sizes are acceptable?
40. Should network type (4G/5G) be used only for routing suitability, with no reputation bonus? Confirm that IP/geolocation changes and root/emulator signals are not automatic penalties.
41. What control-task sampling rate should be tested by task class? The suggested 10–15% is an experiment range, not a fixed global requirement.
42. What review and appeal path is required before quarantine, suspension or account freeze? Which actions require human approval?
43. Confirm XP thresholds (Trainee 0–499; Specialist 500–1,999; Expert 2,000+) and whether the proposed Trust Score gates (60 and 80) are appropriate.
44. Should Expert validation use independent multi-review, and is a refundable WS15 stake/hold acceptable? No token burn or pay-to-validate privilege is assumed.
45. Is a five-minute heartbeat acceptable for a prototype, subject to battery/data/thermal tests and adaptive platform-specific cadence? What telemetry fields are permitted?
46. **Resolved for Core v0.1:** Python 3.12 + FastAPI and PostgreSQL are accepted in ADR-0001. This does not select a separate WS14/WS15 data-store or deployment topology.

### Additional WS14–WS15 data-model decisions

47. What is the approved node identity/enrollment approach (opaque device ID, public-key-bound enrollment, key rotation and recovery)? Hardware-derived fingerprinting is not the default.
48. Which device/task/result/security/audit data may be retained, for how long, and which data must be isolated or encrypted separately?
49. What task lifecycle, retry policy and maximum assignment attempts are required? Which task classes require independent multi-validator verification?
50. What validator independence, conflict-of-interest, collusion and appeal rules are mandatory before a result can be marked verified?
51. Should the first WS15 implementation use non-transferable service credits? Define the asset unit, account types, holds, refunds and reversal authority only after legal/accounting review.
52. For WS14/WS15 data domains, should isolation use separate schemas/tables in the selected Core PostgreSQL deployment, or a separate database/service? Compare workload, trust boundary, backup/restore, concurrency, migration and operating-cost evidence before deciding.

These WS14/WS15 questions remain historical and frozen until v1.0. PostgreSQL selection for Core v0.1 does not authorize Token/workforce implementation.


### Additional WS14 cross-validation and consensus decisions

53. Which task classes are eligible for majority, weighted and expert validation, and what minimum independence/sample-size requirements apply to each?
54. What evidence and benchmark results are required to calibrate consensus confidence and task-class acceptance thresholds? What false-accept/false-reject targets are acceptable?
55. Which factors may influence weighted voting, and what cap prevents Trust Score from dominating answer quality? How are calibration drift and correlated errors monitored?
56. What expert qualification, conflict-of-interest, independence, human escalation and appeal requirements are mandatory?
57. Which good-faith participation rewards, consensus bonuses or refundable expert holds (if any) are approved? Define amounts, funding, hold/release/forfeit/refund rules and WS15 authorization.
58. What vote/result retention and privacy policy applies to normalized answers, digests, participant identities and adjudication evidence?
59. Is any B2B confidence/accuracy guarantee permitted, and what representative empirical evidence and ongoing monitoring must exist before making it?


### WS16 B2B Campaign Platform decisions

60. What business verification standard and jurisdictions apply before issuing B2B API credentials?
61. Which task classes and data categories may be sold through B2B campaigns? Which sensitive/high-impact workloads are prohibited or require separate approval?
62. Which validation levels and task-class thresholds may be offered, and what benchmark evidence is required before publishing confidence or accuracy claims?
63. What customer pricing, worker compensation, platform fee, tax treatment, asset unit and budget caps are approved? How are quote expiry and price changes handled?
64. Is the WS15 hold/reservation model sufficient, or is a regulated escrow/custody provider required? Which jurisdictions and legal reviews govern this?
65. Which fiat/payment and (if any) crypto providers are permitted? What KYC/AML, sanctions, refund, chargeback, tax and custody obligations apply?
66. What campaign data retention, geographic aggregation and worker privacy rules are approved? Are any location-based service classes permitted?
67. What webhook signing, retry, ordering, delivery SLA, endpoint verification and customer data disclosure contract is required?
68. Which service-level objectives for throughput, completion time and quality may be published, based on what pilot evidence?
69. Which report statements may be called a certificate or guarantee, and what independent audit/certification regime supports them?


## Additional owner decisions — platform and component boundaries (2026-12-04)

These answers apply only to **GLAFIRA Open Source** and do not import the separate legacy `glafira-ai-hub` project's architecture.

- **Q85 — option 2:** Windows Desktop + Android first; Android over home Wi-Fi / local LAN; cloud is not mandatory; iOS and Windows Agent later; Web excluded.
- **Q86 — weakest-device option:** Realme 8i (RMX3151), 4 GB RAM, 128 GB, Android 13 / realme UI.
- **Core Foundation — option 2:** internal submodule of GLAFIRA Core.
- **Bridge — option 3:** separate transport layer used by Core, Android, Windows Desktop and Windows Agent.
- **GLAFIRA Desktop:** standalone application with its own UI, using Core through Bridge.

Recorded in [ADR-0003](adr/0003-first-release-platform-and-core-bridge-boundaries.md). These decisions do not certify that the corresponding components are implemented.


## Additional owner decisions — Android + Mother Desktop synchronization (2026-12-04)

The following choices apply to the current two-application integration-test configuration. They do not create a third GLAFIRA Server application.

- **20 — Android autonomy:** Android continues operating with its own mobile core and local SQLite while the laptop/Mother Desktop is unavailable; synchronization resumes automatically after reconnection. Offline AI is limited to locally available models/services.
- **21 — conflict authority:** historical answer refined by ADR-0007 decisions 4 and 7. Apply CRDT merge first for compatible user-owned data; use domain-specific authority for unresolved conflicts; never silently overwrite Android concurrent changes.
- **22 — offline changes:** Android retains outbound changes locally and synchronizes them after reconnection.
- **23 — synchronization journal:** full history is stored only on Mother Desktop; Android keeps only operational queue/retry state.
- **24 — retention:** Mother Desktop keeps the synchronization history for 90 days.
- **25 — expiry:** records older than 90 days are deleted automatically without archive.
- **26 — notifications:** notify the owner only about synchronization errors and conflicts; ordinary success is shown as interface status.
- **27 — queue pressure:** limit the outbound synchronization queue and warn the owner as it approaches capacity.
- **28 — queue full:** block only new changes that require synchronization; preserve existing queued changes and allow unrelated local work.
- **29 — initial queue limit:** 1 MiB.
- **30 — owner configuration:** the owner may manually increase the queue limit in GLAFIRA settings.
- **31 — queue visibility:** queue size and remaining capacity are shown only in Mother Desktop.
- **32 — trigger:** synchronization is automatic; no manual “Synchronize now” command.

Recorded in [ADR-0005](adr/0005-android-mother-desktop-sync-policy.md). These are accepted architecture decisions, not proof that implementation or validation is complete.
