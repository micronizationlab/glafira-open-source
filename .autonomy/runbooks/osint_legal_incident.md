# Runbook: OSINT Legal / Privacy Incident

**Default severity:** SEV1 for unlawful access, sensitive-data exposure or serious rights impact; otherwise classify with privacy/legal owner.
**Autonomy:** the model must not continue collection, identify additional people, publish reports or decide legal basis.

1. Stop affected collection/export workflow without destroying evidence.
2. Restrict access to affected case and preserve source provenance, timestamps, purpose, access log and policy version.
3. Do not copy personal data into prompts, public issues, CI logs or general telemetry.
4. Escalate to human privacy/legal and security owners.
5. Review source legality, purpose limitation, minimization, accuracy, retention and data-subject impact with qualified reviewers.
6. Follow approved containment, notification, correction or deletion decision; record legal basis and approver.
7. Add policy/acceptance tests to prevent recurrence.
8. Resume only after explicit human authorization.

**Exit gate:** legal/privacy review complete, evidence protected, remediation verified and owner authorizes restart.
