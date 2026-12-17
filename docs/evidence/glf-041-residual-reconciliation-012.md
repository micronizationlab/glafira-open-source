# GLAFIRA 041 — controlling residual status delta 012

**Snapshot:** 2026-12-17
**Issue:** #1114
**Disposition:** GLAFIRA 041 remains **INCOMPLETE**. DeepSeek control review remains **NOT_PERFORMED**.

## 1. New merged decision packets

- **Step-up action register draft 012 — PR #1097 MERGED.** Current API actions and candidate risk/proof tiers are inventoried. Risk model C is accepted, but the proposed per-action tiers, factors, freshness and TTLs are not. Owner acceptance is still required. Existing Device revoke proof remains unchanged: fresh Owner password, one-time, bound to Owner session/action/exact Device ID, 60-second TTL. No generic step-up runtime is authorized.
- **Device rotation exception options 013 — PR #1102 MERGED.** The accepted planned rotation path remains unchanged. For lost, inaccessible or compromised old keys, options A/B/C/D are presented; no option is selected. Until Owner selection, fail closed: no old-key bypass, no permission transfer and no replacement session.

## 2. Current controlling status

| Area | Current state | Remaining gate |
|---|---|---|
| Audit OQ-041-005 | Owner policy accepted; Core Lite source-transition, reader/export, retention/legal-hold, fail-closed journal and export-redaction slices are implemented by #959/#964/#965/#966/#967/#970/#978/#983 | Production authorization, storage/durability and delivery guarantees; jurisdiction-specific legal validation |
| Notifications OQ-041-006 | Owner policy accepted; Core Lite outbox, event-time recipient snapshot and authenticated Device polling/ACK are implemented by #932/#964/#979 | Production delivery service, availability and production persistence/commit boundary |
| Planned Device rotation OQ-041-010 | Planned old/new-key proof and 24-hour transition accepted | Lost/compromised-old-key option A/B/C/D requires Owner selection; critical grant map and commit boundary remain open |
| Step-up OQ-041-009 | Risk model C accepted; draft action register merged | Owner acceptance of each action's tier, factor, freshness and TTL; generic runtime remains blocked |
| Android TLS OQ-041-012 | OkHttp CertificatePinner + SPKI current/backup direction accepted | Authenticated pin values, canonical production hostname and permitted no-build source-validation path |
| Session OQ-041-008 | Seven-day absolute family ceiling accepted; PR #925 Core Lite slice merged | Production clock, persistence and authority semantics |
| Policy revision OQ-041-004 | PR #921 Core Lite stale-revision guard merged | Production persistence, authority and cross-instance enforcement |
| Core Lite isolation OQ-041-015 | Closed only for loopback-only executable boundary by #919/#922 | No production deployment claim |
| Bridge TLS saga | PR #1058 merged as Core Lite filesystem/SQLite evidence | No production cross-resource atomicity, distributed crash consistency or fencing claim |

## 3. Desktop and portfolio work

- **Desktop Store/Window State integration:** PR #1100 is open. Store is limited to non-sensitive navigation preference; Window State excludes visibility; updater remains signed. Required CI is running. Workflow-file changes require the repository's per-SHA Owner approval before merge.
- **Tauri community source cache:** PR #1112 is open separately from 041. It acquires 51 community entries / 48 repositories as source only; no runtime adoption or capability grant.

## 4. Production and control gates remain unchanged

1. Do not select PostgreSQL or any production database.
2. Do not select production persistence, authority topology, authority epoch, fencing or multi-instance semantics.
3. Production Audit/Notifications durability, delivery and commit guarantees remain blocked until those boundaries are decided; the documented Core Lite slices are already implemented.
4. Do not implement Android pinning until authenticated pin material and hostname are available and a no-build validation path is approved.
5. Do not implement lost-key Device recovery or generic step-up until the respective Owner decisions are accepted.
6. DeepSeek control review remains NOT_PERFORMED.
7. 047 and 042 remain paused.

## 5. Owner decisions needed to advance 041

- Device rotation: select A, B, C or D in the merged exception packet.
- Step-up: accept or amend the per-action register, including R2/R3 proof factors and TTLs.
- Production authority/persistence: remains a separate reserved decision; this delta makes no selection.

No implementation or architecture approval is inferred from merging the decision packets. 041 remains **INCOMPLETE**.


**Superseding decision note:** The Owner selected Device rotation exception Option A on 2026-12-17 23:29 UTC. The earlier statement in this historical delta that A/B/C/D were unselected is superseded by delta 013. The Step-up scope/factor clarification is also recorded in delta 013; per-action matrix acceptance remains pending.
