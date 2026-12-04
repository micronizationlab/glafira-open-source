# Owner Decision Queue

**Status:** decision register for owner discussion. Unresolved items remain open; decisions already accepted are explicitly marked and retained for traceability. The v0.1 server/Android baseline is recorded in ADR-0001 and ADR-0002. Catalogue entries remain unapproved unless an ADR explicitly accepts them.
**Rule:** present one decision block at a time. Record the owner's exact choice and constraints in an ADR before changing a candidate to Accepted.

## Order of discussion

### Gate 1 — Product/platform scope
1. **Resolved by owner decision 85:** the first usable release must include Windows Desktop (GLAFIRA Mother) and Android (connected client over the owner's LAN). iOS and Windows Agent are deferred to later releases; web/admin is not part of this first-release commitment.
2. Is iOS accessibility parity (VoiceOver, Dynamic Type, native navigation) a hard release gate?
3. **Resolved by owner decision 86:** the minimum Android compatibility target is the owner's weakest device, Realme 8i (RMX3151), 4 GB RAM, 128 GB storage, Android 13 / realme UI. CPU/SoC performance, free storage and thermal/battery limits must be measured on this device before setting quantitative performance guarantees; do not infer them from the model name.

### Gate 2 — Core architecture
4. **Resolved by owner decision 84:** first full Mother deployment is local-only across the owner's personal LAN. GLAFIRA Mother runs on the Windows Desktop computer, and the Android app connects to it over the home Wi-Fi network. No mandatory remote server or cloud is required. Core data and authority remain local; LAN communication must work without internet. Android retains its own local capabilities and queues changes when the Desktop/Mother is unavailable; reconciliation occurs when the LAN connection returns. Remote access, external models and cloud services remain optional future extensions.
5. **Resolved by owner decision 87:** after the owner connects and configures an AI provider, GLAFIRA Mother autonomously orchestrates that provider under the owner's standing configuration: selects/routs tasks, manages provider use and evaluates results. Per-request owner approval is not required for ordinary use within the approved policy. Secrets (API keys, passwords and critical credentials) are never sent to models; new categories of external data disclosure, expanded provider permissions and sensitive-data transfers still require owner approval. Provider use must remain visible, auditable and switchable by the owner.
6. **Resolved by owner decision 88 (memory scope):** device memory remains independent in the first release; no unified synchronized memory between Windows and Android is required. This does not prevent transfer of explicitly selected work data.
7. **Resolved by owner decision 89:** over the local network, Windows and Android exchange tasks, messages, commands and files. Settings, agent statuses and work results are not automatically synchronized.

8. **Resolved by owner decision 90:** files received by Windows from Android first go to a dedicated incoming folder. The owner reviews each file and chooses its final destination; Mother does not automatically classify or move files into destination folders.

### Gate 3 — Data, security and recovery
8. **Owner preference recorded (decision 91):** the owner chooses identity verification as the preferred recovery route, without a separately stored recovery key. **Implementation remains unresolved:** identity verification alone cannot recreate a lost encryption key. Evaluate technically sound owner-controlled recovery designs; do not introduce a service-controlled backdoor or claim encrypted data can be recovered unless the cryptographic mechanism proves it.
9. **Deferred by owner decision 92:** do not accept Argon2id + DEK as the baseline yet. Compare viable encryption/key-management alternatives for security, owner recovery, offline operation, Windows/Android portability, device loss and catastrophic data-loss risk. No cryptographic design is approved until the comparison is reviewed.
10. What are the retention, deletion, export and backup expectations for memory, logs, prompts and tool traces?
11. **Resolved by owner decision 93:** first-release backups are stored locally on the Windows Mother computer and in the owner's Google Drive. A separate USB drive is not mandatory for v1. Backups must be encrypted by GLAFIRA before upload; the cryptographic scheme and recovery mechanism remain deferred under decision 92.
12. **Resolved by owner decision 94:** run backups automatically every day and before every important GLAFIRA update. Define important-update triggers explicitly in the updater workflow.
13. **Resolved by owner decision 95:** retain the latest seven daily backups; monthly archives are not part of v1. Keep pre-update rollback backups outside daily rotation until the update is verified, so rotation cannot remove the only known-good rollback point.
14. **Resolved by owner decision 96:** support both Google Drive and Yandex Disk as independent cloud backup targets alongside the local Windows copy. Failure or unavailability of one cloud must not block local backup or upload to the other; queue and retry failed uploads automatically. Never upload decryption keys or secrets. Encryption design remains deferred under decision 92.
15. **Resolved by owner decision 97:** automatically verify integrity of every backup and periodically test actual restorability in an isolated temporary area, without overwriting production data. Log verification timestamps and results; do not present damaged or unverified copies as restore-ready.
16. **Resolved by owner decision 98:** run an actual restore test weekly in an isolated temporary area. Continue integrity verification on every backup creation. Cover available storage targets over time; log and retry tests skipped because a cloud target was unavailable.
17. **Resolved by owner decision 99:** immediately notify the owner of any failure in local backup creation, Google Drive/Yandex Disk upload, integrity verification or restore testing. Include the affected copy/stage, timestamp, known cause and retry attempts; never include secrets, keys or backup contents. Successful operations may be summarized in routine logs.
18. **Resolved by owner decision 100:** deliver backup-related alerts to both primary clients, Android GLAFIRA and Windows Mother. Queue events while a device is offline and deliver them on its next connection. Telegram is not a required v1 notification channel.
19. **Resolved by owner decision 101:** provide a dedicated Backup section showing local/Google Drive/Yandex Disk status, operation history, integrity/restore-test results and upload queue/errors. Owner can manually create a backup or initiate restore. Before restore, show source, timestamp, scope/size and consequences; verify integrity and require explicit owner confirmation. Never silently overwrite current data; support safe preview or isolated restore and an explicit replacement choice.
20. **Resolved by owner decision 102:** audit all backup-related actions and failed attempts, including viewing metadata, creation, verification, upload/retry, export, deletion, test restore and actual restore. Record timestamp, actor/device, operation, affected backup/storage, outcome and safe error details. Never log backup contents, passwords, tokens or keys. Make the log owner-visible; ordinary agents cannot alter/delete audit records. Retention and tamper-resistance design remain to be specified.
21. **Resolved by owner decision 103:** allow owner-initiated export of the backup audit log to CSV and PDF for independent retention/review. Include selected date range, available filters, export timestamp and integrity-verification metadata. Exclude secrets, keys and backup contents. Log each export operation in the audit log.
22. **Resolved by owner decision 104:** only the owner may manually delete backups or change retention policy. Ordinary agents cannot delete, purge or reduce backup sets. System-managed rotation remains permitted strictly under the owner's approved retention policy (decision 95), must be audited, and must preserve protected pre-update rollback points until update verification completes.
23. **Resolved by owner decision 105:** require a separate explicit owner confirmation before any final manual backup deletion, showing the selected copy, timestamp, storage target and consequences. Apply stronger warning/confirmation to the last known-good copy; block its deletion if no other verified good copy exists, except through a separately confirmed owner emergency override. Audit the confirmation and outcome.

24. **Resolved by owner decision 107 (recovery principle):** the owner selected recovery through pre-registered trusted devices; a password alone must not be the only recovery mechanism. The trusted-device set, required quorum, enrollment/revocation flow and behavior when some or all devices are lost remain unresolved design questions. Identity verification alone cannot recreate a lost cryptographic key. If all trusted devices are lost and no other cryptographic recovery mechanism was provisioned, data may be irrecoverable. Do not introduce server-side key escrow or a hidden decryption bypass without a separate owner decision.

25. **Resolved by owner decision 108 (trusted-device recovery quorum):** one previously registered trusted device is sufficient to authorize recovery; loss of other trusted devices must not block it. Compromise of a single trusted device is a material risk, so the design must include owner notification, device revocation and an audit record. This does not by itself define how new trusted devices are enrolled.

26. **Resolved by owner decision 109 (trusted-device enrollment):** a new trusted device may be enrolled after confirmation on any one currently trusted device, or alternatively by direct owner confirmation on Windows Mother. These are alternative authorization paths. Enrollment must be audited and notify the owner; unavailability of one path must not block the other.

27. **Resolved by owner decision 110 (trusted-device revocation):** a lost, stolen or compromised trusted device may be revoked either through Windows Mother or through any other currently trusted device. Revocation must immediately prevent the device from authorizing recovery or enrolling new devices, be audited and notify the owner. Revoking one device does not automatically revoke the others.

28. **Resolved by owner decision 111 (emergency recovery):** provide a separate emergency recovery code, stored by the owner independently of trusted devices. It must support recovery when all trusted devices are lost and Windows Mother is unavailable. The code must not be stored on a server or uploaded with backup files. Its format, entropy/cryptographic role, issuance and replacement process, and replay protection remain design work; recovery must not be represented as guaranteed until this mechanism is implemented and tested.

29. **Resolved by owner decision 112 (emergency recovery-code format):** use a mnemonic recovery phrase of 12–24 words. Exact word count, entropy source, wordlist, checksum, input format, and cryptographic role require a separate design decision and cross-platform validation on Windows and Android. The phrase must be stored separately from backup files and from the device it is intended to recover.

30. **Resolved by owner decision 113 (recovery phrase lifecycle):** the emergency mnemonic phrase remains reusable until the owner explicitly replaces it. Do not invalidate or rotate it automatically after recovery. Each recovery use must trigger owner notification and an audit record. The design must support explicit replacement/revocation of the previous phrase and clearly communicate the increased exposure from repeated use.

31. **Resolved by owner decision 114 (failed recovery attempts):** protect the emergency recovery phrase against guessing with temporary lockouts and increasing delays after repeated invalid attempts. Lockout must never become permanent or permanently deny the owner recovery. Exact threshold, delay schedule, counter reset, and bypass resistance require threat-model design and validation on Windows and Android. Avoid an unauthenticated denial-of-service path that lets an attacker permanently block owner recovery.

32. **Resolved by owner decision 115 (failed recovery notifications):** notify the owner when the failed-attempt threshold is reached and throttling/temporary lockout is activated, rather than notifying on every failed attempt. Record every attempt in the audit log using safe metadata. The alert should include timestamp, device/source when available, failed-attempt count, and throttling status; never include entered words or secrets.

33. **Resolved by owner decision 116 (recovery security alerts):** deliver threshold-triggered failed-recovery alerts to both Windows Mother and Android GLAFIRA. Queue alerts durably while either client is offline and deliver them on its next connection. Alerts must survive application restarts; record delivery/acknowledgement using safe audit metadata.

34. **Resolved by owner decision 117 (trusted devices after emergency recovery):** do not automatically revoke previously registered trusted devices after emergency-phrase recovery; they remain trusted until the owner explicitly revokes them. Every recovery must notify the owner and be audited. Show the active trusted-device list and provide a clear owner-controlled revocation path. This preserves convenience but retains compromise risk for any lost or compromised old device until manually revoked.

35. **Resolved by owner decision 118 (password after emergency recovery):** require the owner to set a new password after successful emergency-phrase recovery before granting normal GLAFIRA access. The flow must safely re-protect key material without causing data loss, and audit the password-change event and outcome. This does not automatically rotate the reusable emergency phrase; it remains valid until explicitly replaced under Q113.

### Gate 4 — Framework and implementation choices
11. For iOS, UI strategy: Compose Multiplatform with shared UI, or KMP domain logic + native SwiftUI? Android Kotlin + Jetpack Compose is already selected in ADR-0001/0002.
12. For Windows Desktop and Mother Console, should the target Tauri v2 + Rust approach in `GLAFIRA_RRS_TARGET_ARCHITECTURE.md` be accepted, or should native Windows alternatives be compared first? Keep the user Desktop and privileged Mother Console as separate products either way.
13. For memory v1, is SQLite + FTS5 sufficient until measured need justifies vector retrieval?
14. Which model execution tiers are required on the minimum device: local only, optional cloud, or both?
15. Voice: speech-to-text and text-to-speech both in v1, or staged separately?
16. Integration: MCP support in v1, or first a narrow internal tool contract with later MCP adapter?

### Gate 5 — Distribution and governance
17. What distribution modes are planned: personal sideloading, public app stores, downloadable desktop releases, self-hosted server?
18. What project-level license direction is acceptable, considering the actual dependency set and possible copyleft obligations? No license is preselected.
19. Which third-party assets (fonts, icons, logo/flower mark, voice/model weights) may be bundled, and which must remain user-supplied/downloaded?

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

The WS13–WS15 choices must be made independently where possible. A decision to build one service does not automatically approve the other service or a token sale/transfer model.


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

These WS14/WS15 decisions remain unanswered. PostgreSQL is selected for Core v0.1 by ADR-0001; that does not automatically settle separate ledger/workforce isolation or database topology. The schema document remains a proposal, not implementation authorization.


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


24. **Resolved by owner decision 106 — no mandatory server / client-side workload:** v1 has no required always-on GLAFIRA server or remote infrastructure. Windows Mother is the local coordinator; Android connects directly over the owner's LAN. Backup creation, encryption, integrity checks, restore tests, cloud upload/retry and restore execute on owner-controlled devices. Google Drive and Yandex Disk are storage-only destinations for client-side encrypted files; GLAFIRA does not proxy or process backup contents on a remote server. Android remains locally usable while Mother is unavailable and queues eligible exchanges for LAN reconnection. Core LAN operation does not require internet. Optional external services may create their own traffic/workload and remain outside this no-mandatory-server baseline.
