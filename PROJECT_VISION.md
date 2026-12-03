# Project Vision

**Status: draft for independent audit.**

## Mission
Build a modular, owner-controlled AI environment that coordinates models, agents, tools, workflows, memory and user devices through a coherent, inspectable system.

## Intended outcomes
- One assistant experience across supported devices.
- Choice between local models and external providers.
- User control over data, permissions, tools and consequential actions.
- Integrations that can be enabled, disabled or replaced.
- Recoverable local data and transparent synchronization.
- Documented extension and integration interfaces.

## Constraints
- Local-first where technically and economically reasonable; document offline limits per feature.
- Free-first: identify unavoidable infrastructure, API, hosting and storage costs before adoption.
- Support constrained devices with configurable resource profiles; do not assume large models fit every device.
- Treat Android, Windows, iOS and self-hosted deployment as distinct targets with capability matrices.
- Avoid dependence on a single model provider, cloud vendor, database or workflow engine.

## Non-goals for the initial design phase
- Rebuilding mature databases, runtimes, workflow engines or identity systems without evidence existing options fail.
- Claiming every feature is free or fully offline.
- Selecting dependencies by popularity alone.
- Reusing GLAFIRA AI HUB architecture or code without separate review.

## Success measures to define
Reliability, task completion quality, startup and resource use, offline capability, recovery success, security posture, accessibility, total cost of ownership and replaceability.

## Questions for reviewers
Identify missing user scenarios, platform constraints, threat assumptions, measurable service objectives and unacceptable external dependencies.
