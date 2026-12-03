# Subproject Breakdown

**Status: draft WBS, pending user review and independent audit.** Numbering organizes work; it does not assert a final architecture. Split packages further when they have independent interfaces, risks, tests or ownership.

## 00. Project Governance
- **00.01 Architecture governance:** 00.01.01 master architecture; 00.01.02 module interaction rules; 00.01.03 architecture decision records.
- **00.02 OSS registry:** 00.02.01 solution discovery; 00.02.02 alternatives comparison; 00.02.03 license review; 00.02.04 accepted/rejected/replaced registry.
- **00.03 Independent audit:** 00.03.01 subproject audits; 00.03.02 system architecture; 00.03.03 security; 00.03.04 licenses; 00.03.05 cost/autonomy.
- **00.04 Development governance:** 00.04.01 task rules; 00.04.02 PR/review/test rules; 00.04.03 versioning; 00.04.04 documentation.
- **00.05 Licensing/publication:** 00.05.01 project license; 00.05.02 third-party licenses; 00.05.03 attribution/provenance; 00.05.04 publication policy.

## 01. AI Core
- **01.01 Orchestration:** planning/decomposition; agent/tool selection; execution sequencing; retries/errors.
- **01.02 Agent system:** registration/lifecycle; roles/capabilities; delegation; result evaluation.
- **01.03 Context:** task context; project context; transfer/compaction; privacy/retention.
- **01.04 Decision quality:** policies; verification; contradiction detection; human approval gates.
- **01.05 Core API:** API; events/messages; provider adapters; compatibility/versioning.

## 02. AI Engines
- **02.01 Local models:** runtime; model storage; resource management; low-resource optimization.
- **02.02 Cloud models:** provider adapters; credential handling; switching; quota/error handling.
- **02.03 Routing:** task selection; fallback; load balancing; cost/privacy policy.
- **02.04 Compatibility:** normalized requests; response normalization; streaming/tool-call compatibility.
- **02.05 Compute:** CPU; GPU/accelerators; distributed inference; capability detection.

## 03. Memory & Knowledge
- **03.01 Personal memory:** short-term; long-term; user-controlled retention/deletion; provenance.
- **03.02 Knowledge base:** ingestion; parsing; indexing; permission-aware search.
- **03.03 RAG:** chunking; embeddings; retrieval/reranking; citations/source validation.
- **03.04 Knowledge graph:** entities/relations; graph queries; temporal history.
- **03.05 Synchronization:** device sync; conflict resolution; export/import; recovery.

## 04. Workflow & Task Management
- **04.01 Tasks:** creation; decomposition; priorities/dependencies; assignment/progress.
- **04.02 Workflow execution:** sequential/parallel execution; retries; durable state; recovery/compensation.
- **04.03 Automation:** triggers; scenarios; scheduler; event rules.
- **04.04 Execution control:** logs; result validation; stuck-task detection; cancellation.

## 05. Integration Hub
- **05.01 APIs/protocols:** REST; WebSocket/streaming; internal events; API gateway.
- **05.02 MCP/tools:** MCP client; MCP server; tool registry; permissions.
- **05.03 Plugins:** manifest/format; installation/update; isolation; compatibility.
- **05.04 External services:** messengers; mail/calendar; file services; business/app integrations.

## 06. Identity & Security
- **06.01 Identity:** user identity; device registration; trusted devices; session lifecycle.
- **06.02 Authorization:** roles; agent permissions; tool permissions; approval for dangerous actions.
- **06.03 Data protection:** encryption; secrets; local storage protection; key rotation/recovery.
- **06.04 Execution security:** process isolation; prompt-injection defenses; filesystem/network boundaries; audit trail.
- **06.05 Security operations:** threat model; vulnerability management; incident response; security testing.

## 07. Device Bridge & Network
- **07.01 Device communication:** Android–Windows; Android–iOS; Windows–Windows; pairing/trust.
- **07.02 Network:** LAN; internet/remote access; NAT traversal; intermittent links.
- **07.03 Synchronization:** messages; files; application state; conflict resolution.
- **07.04 Remote control:** command channel; connection monitoring; secure disconnect; user consent.

## 08. Data & Backup
- **08.01 Databases:** structured data; settings; event log; migrations.
- **08.02 File storage:** user files; project files; attachments/media; metadata.
- **08.03 Backup:** full/incremental; scheduling; integrity checks; encryption.
- **08.04 Recovery:** device restore; data restore; migration; restore verification.
- **08.05 Remote storage:** provider adapters; synchronization; conflicts; retention/cost controls.

## 09. Client Applications & UI
- **09.01 Android:** interface; background work; permissions; local model/memory integration.
- **09.02 Windows Desktop Hub:** main UI; agent/device management; diagnostics; settings.
- **09.03 Windows Agent:** system tasks; file access; background processes; sandbox/permissions.
- **09.04 iOS:** interface; platform integrations; sync; platform restrictions.
- **09.05 Design system:** 09.05.01 brand identity and visual principles; 09.05.02 design tokens and semantic status system; 09.05.03 component contracts (StatusChip, ApprovalCard, TaskCard, AgentCard, ModelBadge, QuotaMeter, MemorySnippet, TraceRow, ErrorBanner, RecoveryBanner, DiagnosticsPanel); 09.05.04 platform adaptation (Android/iOS/Windows Desktop/Windows Agent/web-admin); 09.05.05 accessibility (WCAG 2.2 AA target plus native VoiceOver/TalkBack, focus, reduced motion, Dynamic Type); 09.05.06 design QA and cross-stack spike; 09.05.07 asset provenance and license ledger; 09.05.08 diagnostic privacy and sensitive-action interaction rules.
- **09.06 Shared client logic:** 09.06.01 platform-neutral domain models/use cases; 09.06.02 typed networking and serialization; 09.06.03 state/event lifecycle contracts; 09.06.04 locality/provider/session metadata; 09.06.05 approval request presentation contracts (authoritative policy stays in Core); 09.06.06 platform capability interfaces (secure storage, files, notifications, background execution); 09.06.07 design-token bindings/code generation; 09.06.08 native accessibility and platform-security integration.

## 10. Voice & Multimodal
- **10.01 Speech recognition:** Russian; multilingual; offline recognition; command detection.
- **10.02 Speech synthesis:** Russian voices; multilingual voices; voice profiles; offline synthesis.
- **10.03 Audio:** recording; playback; noise processing; realtime audio.
- **10.04 Images/documents:** image understanding; OCR; document extraction; file safety.
- **10.05 Multimodal models:** audio input; image input; mixed input/output; capability routing.

## 11. Observability & Quality
- **11.01 Monitoring:** component health; resource use; network metrics; alerts.
- **11.02 Logging:** system events; agent actions; errors; privacy-safe retention.
- **11.03 Testing:** unit; integration; system/end-to-end; compatibility.
- **11.04 Performance:** startup; memory; CPU/GPU; battery/network.
- **11.05 AI quality:** response validation; task completion; regression/evaluation; safety checks.

## 12. Deployment & Lifecycle
- **12.01 Build:** Android; Windows; iOS; shared components.
- **12.02 Installation:** initial setup; configuration; migration; uninstall/data export.
- **12.03 Updates:** version checks; downloads; signature verification; rollback.
- **12.04 Component lifecycle:** install/disable; replace; dependency tracking; compatibility.
- **12.05 Deployment:** local; self-hosted; containers; offline operation.

## WBS maintenance rules
Each leaf package has one accountable owner, scope, inputs/outputs, dependencies, acceptance criteria, test evidence and audit status. Split work further when it cannot be estimated, reviewed or tested as one unit. Avoid duplicate ownership and overlapping responsibilities.
