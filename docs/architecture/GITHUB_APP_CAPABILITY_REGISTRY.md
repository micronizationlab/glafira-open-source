# GitHub App Capability Registry

**Status:** preliminary capability inventory; no app is authorized to execute project tasks by this document.
**Repository:** `micronizationlab/glafira-open-source`
**Inventory basis:** eight GitHub Apps named by the repository owner. Product capabilities below are based on vendor documentation linked in this file. The exact installation grants and repository selection for each app have not been independently verified through the available GitHub connection.
**Last reviewed:** 2026-12-04

## 1. Mandatory operating decision

All eight apps remain **HOLD / NOT ASSIGNED for production work**. On 2026-12-04, the owner separately authorized a three-cycle, review-only qualification test. That limited test authorization does not grant code-writing, branch, commit, push, auto-fix, merge, release, deployment or administration authority. The qualification record and exact candidate SHA are tracked in [PR #28](https://github.com/micronizationlab/glafira-open-source/pull/28).

This registry:
- documents product capabilities and risks only;
- does not install, configure, trigger, mention, assign, or otherwise invoke any app;
- does not grant credentials, repository access, branch write access, Actions access, secrets access, or merge authority;
- does not make any app a required reviewer or required status check;
- does not authorize automatic issue/PR event triggers or autonomous repair loops.

The repository's `AGENTS.md`, autonomy policies, task contract and human approval gates remain authoritative.

## 2. Capability classes

| App | Product capability established by vendor material | Preliminary class | Important limitation / risk |
|---|---|---|---|
| ChatGPT Codex Connector (OpenAI) | The ChatGPT GitHub app reads permitted repository content for analysis/search; Codex is a separate coding agent/runtime and can edit files when invoked with suitable permissions. | **Analyst / Coordinator** for the connector; **potential Worker** only when a separately authorized Codex runtime is configured. | Do not confuse read-only GitHub connector access with Codex execution. Codex Action permissions are determined by the workflow; restrict checkout, token permissions, sandbox, network and secrets. |
| Codacy Production | Static analysis, quality/security findings, coverage/status checks and optional AI PR review. Suggested fixes are presented for human acceptance rather than silently applied by the GitHub integration. | **Tester / Static Analyzer / Reviewer** | AI Reviewer and PR summary depend on product plan/settings. It is not the default code-writing worker. |
| codemagpieai | Can create a branch, read/write repository code, run commands, optionally run a configured test command, commit and open a PR; can review PR diffs and optionally auto-fix failed runs. | **Potential Worker**, with secondary review capability | Vendor states Python is the only language it fully verifies in its runtime; non-Python code may be written but is not built/linted/tested by the agent before PR creation. Auto-review/auto-fix are configuration toggles and must remain off until separately approved. |
| coderabbitai (CodeRabbit) | PR/diff review, bug/security/quality analysis and suggestions. Separate Agent/Verify and coding-agent integrations can support test generation or guarded fix workflows. | **Reviewer / QA Analyst**; optional fix-assistant integration is a separate capability | Do not treat the GitHub review app as an independently authorized repository Worker. Any fix workflow must be separately scoped and explicitly approved. |
| Orbi Build | Autonomous issue-to-PR implementation, independent review/fix loop, CI follow-up and release workflow. | **Potential Worker + Reviewer** | Product documentation describes automatic merge/release behavior. This is incompatible with GLAFIRA's owner-controlled merge rule unless those actions are disabled or technically blocked. No autonomous merge, release, deploy or protected-branch write is permitted. |
| ProoflineDev | Reviews a pull request at a pinned commit and ties findings to evidence; can answer/re-review; can generate a fix only when a person with write access asks and an administrator enables fix generation. | **Reviewer / Verification Analyst**; conditional fix assistant | Never merges. Fix generation must remain disabled until separately approved. Review evidence is commit-specific; later commits require a new assessment. |
| Pullfrog | Runs coding agents (Claude Code, Codex CLI or OpenCode) on configured GitHub Actions runners; can plan issues, implement changes, open PRs, review PRs, inspect CI and use a sandboxed shell/browser. | **Potential Worker + Reviewer** | Runs on the configured runner. Shell, network, push and credential policies matter. Keep push disabled or restricted to task branches; no merge permission. Review/plan-only runs cannot push/commit according to vendor documentation. |
| Sourcery AI | Automated PR review with summary, inline suggestions, status checks and optional suggested fixes; GitHub app permissions can include write access to actions/checks/code/statuses/issues/PRs/workflows to support its functions. | **Reviewer / Refactoring Advisor** | Product permissions may be broader than review-only. Suggested fixes are not a blanket authorization to change project code. Scope repository access and permissions narrowly. |

## 3. Preliminary role map

### Candidate Workers — not activated
- codemagpieai
- Pullfrog
- Orbi Build
- Codex runtime only (not the read-only ChatGPT GitHub connector)

### Testers / Reviewers — capability includes secondary review
- Codacy Production
- CodeRabbit
- ProoflineDev
- Sourcery AI
- codemagpieai (secondary PR review)
- Pullfrog (PR review mode)
- Orbi Build (independent review inside its own delivery flow; no standalone activation approved)

### Read-only analyst
- ChatGPT Codex Connector (OpenAI); separate from Codex runtime and not a coding worker.

A capability label is not a permission grant. An app may be technically capable of writing code and still remain unassigned and unauthorized for production work.

## 4. Required permission audit before any activation

The exact installation permissions for each app must be checked in GitHub by the repository owner or an authorized administrator. The current ChatGPT GitHub connection does not expose the required installation-administration details; this registry therefore does **not** claim that the following grants have been inspected.

For each app, record:
1. GitHub App installation identity and publisher;
2. whether the installation includes this exact repository (not merely the account);
3. granted repository permissions and organization permissions;
4. subscribed webhook events and active repository triggers;
5. ability to read/write Contents, Issues, Pull requests, Checks, Commit statuses, Actions and Workflows;
6. whether it can create branches, push commits, change workflow files, access Actions artifacts/logs, or read secrets;
7. whether it has merge, bypass, release, deployment or administration capabilities;
8. vendor-side repository toggles, auto-review/auto-fix settings, runner configuration, model/provider and data-retention/egress settings.

Record the observed values, evidence date and auditor in a future, separate permissions-audit change. Do not infer permissions from product documentation or app display names.

## 5. Minimum GLAFIRA permission policy

When and only when the owner authorizes activation:

### Workers
- task-scoped repository access only;
- task branch only; no direct push to `main` or protected branches;
- no merge, approval, release, deployment, repository administration or ruleset bypass;
- no access to secrets, signing keys, production data or unrestricted user data;
- allowlisted paths, commands, network destinations and resource budgets;

### Testers and Reviewers
- read-only access to the exact candidate commit wherever technically possible;
- may publish findings and test evidence only through explicitly approved channels;
- no implementation edits during the review they are evaluating;
- no approval or merge authority;
- every finding must be actionable, evidence-backed, non-duplicate and tied to the exact commit.

### Orchestrator and owner
- orchestrator selects agents only after a validated task and explicit authorization;
- owner controls activation, permission changes, exceptions and merge;
- no agent can grant itself capabilities or treat a prompt/comment as authorization.

## 6. Vendor references

- OpenAI — [Connecting GitHub to ChatGPT](https://help.openai.com/en/articles/11145903-connecting-github-to-chatgpt); [Codex GitHub Action](https://learn.chatgpt.com/docs/github-action)
- Codacy — [GitHub integration and suggested fixes](https://docs.codacy.com/repositories-configure/integrations/github-integration/); [GitHub permissions](https://docs.codacy.com/getting-started/which-permissions-does-codacy-need-from-my-account/)
- codemagpie — [Documentation](https://codemagpie.com/docs)
- CodeRabbit — [FAQ and product capabilities](https://www.coderabbit.ai/FAQ)
- Orbi — [Open-source agent and workflow](https://github.com/orbi-build/orbi); [agent guide](https://orbi.build/guides/self-hosted-coding-agent/)
- Proofline — [GitHub integration and commit-pinned findings](https://proofline.sh/integrations/github/)
- Pullfrog — [Introduction](https://pullfrog.com/docs); [tools and shell controls](https://pullfrog.com/docs/tools); [security and comparison](https://pullfrog.com/docs/comparison)
- Sourcery — [GitHub quickstart and permissions](https://docs.sourcery.ai/start/quickstart-github/)

## 7. Acceptance status

- [x] Eight owner-named apps listed.
- [x] Product capabilities classified from vendor material.
- [x] Dangerous autonomous merge/release capability explicitly identified.
- [x] Owner-controlled activation and merge policy stated.
- [ ] Exact installation grants for each app audited in GitHub.
- [x] Owner authorizes review-only qualification only; production activation remains unapproved.
- [x] No production task is assigned by this registry; the owner-authorized review-only qualification is tracked separately in PR #28.
