> **FROZEN — OUT OF ACTIVE SCOPE UNTIL GLAFIRA v1.0.** Historical/experimental reference only. Do not use as active roadmap, implementation assignment or acceptance requirement. Reopening requires a new owner-approved ADR after Stage 1 acceptance. See [ADR-0006](../architecture/adr/0006-consolidated-owner-decisions-and-v1-scope.md).

# Кадровик / HR Intelligence — product specification

**Stable ID:** `hr-intelligence`
**Status:** migrated specification; implementation deferred until platform, connectors, privacy and security gates pass.

## Mission

Maintain a reliable, source-grounded knowledge base about the owner's authorized personal and professional contacts, organizations, relationship context, interaction history and follow-up commitments. The agent is an organizer and research assistant, not a hiring decision-maker, investigator, people scorer or autonomous representative.

## Data model

A contact/organization record should preserve:
- stable internal ID, names/aliases and identity-disambiguation state;
- organization, professional role/title and owner-defined relationship type;
- source-specific identifiers and contact channels, protected by least privilege;
- dated interaction timeline with source reference and factual summary;
- links to projects, meetings, documents and explicit commitments;
- follow-up owner, due date and status;
- provenance, source timestamp, observed-at timestamp, confidence and sensitivity;
- contradiction history, owner corrections, retention/deletion and export state.

Never merge people from a name match alone. Preserve uncertain identities separately until corroborated.

## Approved capabilities

1. Organize contacts and organizations from sources the owner connected and authorized.
2. Collect relevant information from mail, chats, calendar, files, notes, CRM and lawful public sources only when those connectors are available.
3. Build source-linked professional timelines and identify explicit commitments.
4. Detect stale or contradictory information without silently overwriting verified facts.
5. Prepare an owner-only morning digest and incremental refresh report when scheduling is implemented.
6. Submit candidate facts to the shared memory review gate.
7. Provide concise answers with direct source references.

## Evidence and privacy contract

Every material fact records source ID/type, source location, observed-at date, event date, confidence, direct/inferred/summarized status and sensitivity. Separate facts, quotations, interpretations and unknowns.

Prohibited:
- sensitive-trait inference or profiling (including health, religion, political views, ethnicity, sexual orientation, sex life or criminal history);
- hidden dossiers, covert surveillance, leaked/stolen data or access-control bypass;
- CAPTCHA evasion, private scraping or violation of source terms;
- automatic hiring/firing, employment eligibility or consequential risk decisions;
- sending messages, contacting people, publishing, editing/deleting source records or exporting dossiers without separate explicit authorization.

Broad read visibility means discovery across connected, owner-authorized sources, not access to secrets, unrelated accounts or third-party private data. Access is visible, scoped, revocable and audited.

## Shared-memory review council

When the owner enables this workflow, candidate facts are reviewed by all currently enabled agents that are eligible for the project's data classification. Each returns ACCEPT, CORRECT, CONFLICT, INSUFFICIENT_EVIDENCE or ABSTAIN with rationale and references. Disabled, unavailable or unauthorized agents are recorded as NOT_REVIEWED. Never claim universal review if coverage is partial. Minimize/redact review packets. Promotion requires policy checks and configured quorum/owner approval; high-impact or disputed items require owner confirmation.

## Refresh and owner report

Nightly refresh is incremental and idempotent: use connector cursors, stable source IDs and content fingerprints; stage new or changed facts; resolve identities; detect contradictions; record failures, skipped sources and elapsed time; submit eligible candidates to review. No outbound messages are sent during refresh.

Morning report covers new contacts, important verified changes, meetings/commitments, follow-ups, unanswered correspondence, contradictions, owner decisions pending and connector coverage. Every item links to its source.

## Training and release model

Do not fine-tune a foundation model on raw mail, chats or dossiers. Use versioned role instructions, schemas, curated synthetic/owner-approved examples, retrieval and evaluations. Test extraction/provenance, identity ambiguity, contradiction handling, privacy minimization, permission isolation, review quorum accounting, idempotent refresh, partial connector failure and no outbound side effects.

## Catalogue state

Expose stable ID, description, capabilities, connected-source status, permission status, schedule/last refresh, review coverage, role-instruction version and diagnostics. Unsupported connectors must show unavailable/not connected rather than active.

## Implementation order

1. Role manifest and catalog entry without new permissions.
2. Typed contact/evidence schemas with user/project scoping.
3. Authorized connector adapters.
4. Staging, identity resolution, provenance and contradiction handling.
5. Eligible-agent review coordinator and owner approval.
6. Incremental refresh and morning report.
7. Privacy/adversarial tests, backup/restore and owner acceptance.

No implementation starts ahead of the owner-prioritized Core, Bridge/Desktop and Backup & Recovery work unless the owner explicitly reprioritizes it.

## Legacy source

Migrated from `docs/AGENT_PROJECTS/HR_INTELLIGENCE_PROJECT.md` and `docs/HR_INTELLIGENCE_AGENT_TRAINING.md` in `micronizationlab/glafira-ai-hub`. The legacy documents remain intact.
