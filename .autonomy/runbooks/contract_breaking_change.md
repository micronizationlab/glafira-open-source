# Runbook: Contract Breaking Change

**Default severity:** SEV2 when deployed consumers may fail or data meaning/authority changes.
**Autonomy:** breaking changes require human approval; no direct regeneration or merge bypass.

1. Freeze promotion of the candidate contract change.
2. Identify affected schemas, API operations, generated clients, Android/Desktop/B2B consumers and compatibility fixtures.
3. Classify the change: additive optional, validation tightening, semantic/unit change, removal or authority change.
4. For a breaking change, propose a new contract version, migration notes and compatibility window.
5. Run schema validation, old/new consumer fixtures and generated-client reproducibility checks where tooling exists.
6. Obtain contract owner and human approval bound to exact candidate commit.
7. Merge through protected PR workflow and verify consumers against merged contract.

**Exit gate:** compatibility evidence, migration/rollback plan and approvals recorded.
