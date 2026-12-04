# Contributing Architecture Research

We welcome contributions from developers, architects, security researchers, maintainers and users.

## Developer Certificate of Origin (DCO)\n\nThe project uses the [Developer Certificate of Origin 1.1](https://developercertificate.org/), not a CLA. Every non-merge commit authored by an external contributor must include a `Signed-off-by: Full Name <email>` trailer matching the contributor's commit identity. Repository-owner-authored commits are exempt; externally authored commits remain subject to DCO even if cherry-picked by a maintainer. Use `git commit -s` for each commit (or `git rebase --signoff` when correcting an existing series). Pull requests without valid sign-offs fail the required DCO check and cannot be merged. The sign-off is a public contribution attestation; use an email address you are comfortable associating with the public commit history.\n\n## Before posting
- For any code or documentation pull request, read and follow the [Independent Pull Request Policy](docs/governance/INDEPENDENT_PULL_REQUEST_POLICY.md). All PRs must be single-subject, independently based on `main`, and created by the repository owner account `@micronizationlab` by default (or an explicitly owner-designated orchestrator). Contributors hand off a completed branch by commenting on its governing GitHub issue/task with the subject, branch, exact head SHA, changed paths and verification evidence, then wait for explicit acceptance. Do not open a PR directly.
- Read the project vision, master architecture proposal, WBS and component selection process.
- Search the existing workstream issues to avoid duplicate discussions.
- Keep one focused proposal per comment or issue where practical.

## What is useful
A replacement for an existing candidate; a missing OSS component; a better composition of components; a simpler architecture; a platform-specific constraint; a security/privacy issue; a license concern; measured performance or operational experience.

## Proposal format
- **WBS area:**
- **Proposal:** replace / complement / new capability / concern
- **Project and exact version:**
- **Requirement addressed:**
- **Evidence and documentation:**
- **License and distribution implications:**
- **Platforms and offline behavior:**
- **Resource and operating cost:**
- **Advantages / disadvantages:**
- **Integration and migration effort:**
- **Alternatives considered:**

Incomplete proposals are still welcome; mark unknown details clearly rather than guessing.

## Review principles
- Be constructive and respectful.
- Separate facts, experience, assumptions and opinion.
- Do not treat a suggestion as an accepted dependency.
- Do not post secrets, private data or credentials.
- Report security vulnerabilities privately to the repository owner rather than publishing exploit details in an issue.

A proposal is accepted only after review and a recorded architecture decision. The project license direction is Apache-2.0, subject to the dependency and notice audit in [LICENSE_POLICY.md](LICENSE_POLICY.md). DCO sign-off does not change third-party licenses or grant rights beyond the DCO terms.
