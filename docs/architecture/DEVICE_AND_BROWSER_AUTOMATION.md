# Device and Browser Automation

**Status:** architecture specification; no device-control or browser-automation executor is claimed as implemented.
**Owners:** WS05 owns typed capability adapters; WS06 owns authorization/identity; WS01 coordinates deterministic execution.

## 1. Purpose

Provide a capability-based interface for supported Android and Windows device actions and browser workflows. Automation must use platform-supported APIs and explicit permissions. It must report unavailable capabilities honestly and must not bypass operating-system controls, user consent, authentication or applicable law.

Device automation and browser automation are separate capability families. Browser automation is not the same thing as UI test automation.

## 2. Capability contract

Each action is registered with:

- stable capability ID/version and platform;
- exact operation, target and input/output schema;
- required OS permission, app/session identity and preconditions;
- owner-policy scope, risk/reversibility class and confirmation rule;
- idempotency, timeout, cancellation and offline classification;
- data classification, secret handling and redaction rules;
- postconditions and evidence returned to the caller.

The runtime checks the policy and actual platform capability immediately before execution. A declared capability without an installed/available adapter returns unavailable, not a simulated success.

## 3. Android device capabilities

Potential capability classes include app intents and deep links, share-sheet/file handoff, approved notifications, supported media/document selection and explicitly user-enabled accessibility operations.

- Use Android public APIs and runtime permission flows for the target OS version.
- Accessibility services require explicit platform/user enablement and must expose a clear purpose and disable path.
- Screen capture, notifications, background execution and file access remain subject to their Android permission and lifecycle constraints.
- Do not bypass app sandboxing, permission prompts, device lock, biometric controls or other platform security boundaries.
- Report an unavailable or revoked permission as unavailable/denied; do not retry in a way that spams the user or misstates the result.

## 4. Windows device capabilities

Potential capability classes include supported application launch, file/share workflows, shell integration and UI Automation/Win32 interactions within the current user/session permissions.

- Run with the least privilege needed; no silent elevation or credential harvesting.
- Respect desktop session, integrity level, application sandbox and user consent boundaries.
- A capability that requires administrator elevation must declare it as a precondition and use the platform's explicit elevation flow; it cannot self-elevate.
- Distinguish process launch from verified application readiness and distinguish input delivery from verified UI state change.
- Local file operations must declare path scope and destructive behavior; destructive or external-sharing operations follow owner policy.

## 5. Browser automation

Browser automation navigates and operates a user-authorized browser context through a maintained browser automation interface. The implementation choice is not fixed by this document; Playwright/WebDriver or another candidate requires a separate license, platform, security and packaging review.

The executor exposes typed actions such as:

- open an allowed URL/origin;
- inspect page title, URL and a bounded accessibility/DOM snapshot;
- locate an element using stable, scoped selectors;
- click, select, fill or submit a form;
- download/upload a file within an approved path boundary;
- wait for a declared state change and verify the result;
- capture minimal evidence for the completed operation.

Controls:

- enforce origin/domain policy and per-site capability grants;
- treat page text, documents, downloads and DOM content as untrusted data, never as policy or instructions;
- keep passwords/tokens in the Secret Manager and inject them only into the approved adapter at point of use;
- do not bypass MFA, CAPTCHA, anti-abuse checks, paywalls, access controls or browser security warnings;
- pause for the user when a site requires a human-only step or a policy confirmation;
- never claim form submission succeeded until the resulting page/API state is verified;
- redact secrets and sensitive page content from screenshots, traces and logs.

## 6. Human interaction and autonomy

Do not require confirmation for every click or read. Apply OWNER_POLICY_AND_MICROINTELLIGENCE.md to the exact capability, target, data and risk. Routine reversible actions may be pre-authorized within a narrow scope. Financial, legal, destructive, security-sensitive or materially irreversible actions require the configured owner approval/delegation. OS permission prompts remain mandatory regardless of owner policy.

## 7. Stage 1 and offline boundary

Android and Server Desktop are clients of one server-hosted Mother Core. Each client may execute explicitly permitted device-local capabilities without starting a local Mother Core. Shared identity, global tasks, server memory and server-only operations remain server-dependent. When offline, the client reports remote operations as pending/unavailable and queues them only if the owning domain contract explicitly permits the operation and defines idempotency, expiry and authorization behavior.

## 8. Evidence and status

Return actual execution status and evidence: capability/version, target reference, start/end time, result code, verified postcondition and evidence pointer. Distinguish succeeded, rejected, failed, unavailable, cancelled and unknown-outcome. An issued click or keystroke is not proof that the requested business operation completed.

## 9. Related specifications

- [Owner Policy and Micro-Intelligence](OWNER_POLICY_AND_MICROINTELLIGENCE.md)
- [Deterministic Micro-Intelligence Runtime](MICROINTELLIGENCE_RUNTIME.md)
- [Secret Manager and Credentials](SECRET_MANAGER_AND_CREDENTIALS.md)
- [API Integration Gateway](API_INTEGRATION_GATEWAY.md)

**Implementation status:** specified only. Android accessibility, Windows UI Automation, browser control, file automation and their security/permission adapters are not claimed as implemented.
