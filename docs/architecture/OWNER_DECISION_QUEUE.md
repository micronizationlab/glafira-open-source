# Owner Decision Queue

**Status:** prepared for owner discussion; no question has been answered and no candidate is approved.
**Rule:** present one decision block at a time. Record the owner's exact choice and constraints in an ADR before changing a candidate to Accepted.

## Order of discussion

### Gate 1 — Product/platform scope
1. Which platforms are mandatory for the first usable release: Android, iOS, Windows Desktop, Windows Agent, web/admin?
2. Is iOS accessibility parity (VoiceOver, Dynamic Type, native navigation) a hard release gate?
3. What is the weakest supported device profile: RAM, CPU/SoC class, storage, Android/iOS version and thermal/battery expectations?

### Gate 2 — Core architecture
4. Is the first deployment local-only, personal multi-device LAN, self-hosted remote, or hybrid?
5. Is cloud inference allowed only after per-action approval, or may the owner enable a persistent provider policy?
6. Is cross-device synchronization required for v1, or can it follow the first local release?
7. Which data must be synchronized, and which data must remain device-local?

### Gate 3 — Data, security and recovery
8. Is permanent data loss acceptable if the owner loses both the passphrase and every trusted device? If not, what recovery model is acceptable without a service-controlled backdoor?
9. Confirm the review baseline: random high-entropy data-encryption key (DEK), wrapped by an Argon2id-derived key, with device-bound protection kept separate. This is a security design decision, not a UI preference.
10. What are the retention, deletion, export and backup expectations for memory, logs, prompts and tool traces?

### Gate 4 — Framework and implementation choices
11. UI strategy: Compose Multiplatform, KMP domain logic + native SwiftUI, Flutter, or separate platform-native UIs?
12. Is a separate Tauri desktop/admin surface actually required, or should Windows initially use the selected native/shared client?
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
