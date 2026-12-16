# Android identity and state UX specification v0.1

**Status:** documentation-only client UX contract. No implementation or architecture mechanism is selected.

## Authority and presentation rules

- Mother Core is the sole authority for Owner, Device, Session, Permission and accepted Operation state.
- Android is an authenticated client. Local cache, Room records and outbox are not authority.
- Core Lite is a development/test harness only. Bridge/API is authenticated transport only.
- No silent cloud fallback, local authority failover or client-side trust restoration.
- Never show passwords, recovery keys, private keys, bearer/session tokens, raw challenges, credentials, prompts, model outputs, chat payloads or owner-memory content.
- A server response is not a durable receipt unless the contract identifies it as a Mother Core durable ACK.
- Unknown or stale state must be labelled as unknown/stale, never rendered as active.

## Device states

| State | Short user-facing copy | UI behavior |
|---|---|---|
| Unregistered | “This device is not connected.” | Offer owner-confirmed pairing; no trusted actions. |
| enrollment_pending | “Waiting for owner confirmation.” | Show pending progress; QR scan alone does not grant trust. |
| Active | “Device connected.” | Show safe device metadata and current freshness. |
| Suspended | “Device access is paused.” | Disable protected actions; explain owner action is required. |
| Revoked | “Device access was revoked.” | Clear affected client cache; no same-identity self-restoration. |
| Expired | “Device registration expired.” | Require a new owner-authorized enrollment. |

## Session states

| State | Short user-facing copy | UI behavior |
|---|---|---|
| challenge_pending | “Confirm this sign-in.” | Show scoped confirmation; never expose challenge material. |
| Active | “Session active.” | Show session status and safe expiry information only when authoritative. |
| renewal_pending | “Refreshing session…” | Keep protected actions unavailable until Core confirms renewal. |
| Revoked | “This session was revoked.” | Stop protected actions and clear cached session state. |
| Expired | “Please sign in again.” | Require fresh authentication; do not revive the old session. |
| Invalidated | “Sign-in is required again.” | Explain that a parent identity/device/policy change invalidated the session. |

## Permission states

| State | Short user-facing copy | UI behavior |
|---|---|---|
| not_granted | “Permission not granted.” | Show request path if available; no action. |
| pending | “Waiting for approval.” | Read-only pending state. |
| active | “Permission available.” | Enable only the specific owner/device/action/resource scope returned by Core. |
| suspended | “Permission temporarily paused.” | Disable affected actions. |
| revoked | “Permission removed.” | Disable affected actions immediately after authoritative update. |
| expired | “Permission expired.” | Request a new grant; never silently renew. |

Device registration, pairing or an active session does not itself grant write permission. Cached permission state is display-only. Policy-version mismatch is shown as “Permissions need refreshing”; protected actions remain denied until Core re-evaluates.

## Pairing and trust

- Pairing QR is a request to begin a bounded flow, not proof of trust or authorization.
- Show an explicit owner confirmation summary: device identity, requested scope and consequence.
- “Approve” must be an explicit action; “Cancel” is always available.
- No silent trust, automatic enrollment or trust inferred from LAN presence.
- A revoked device cannot restore its former session by itself.
- Never display raw QR challenge, proof, secret or token.

## Operations and offline state

- Outbox pending: “Waiting to sync.” Show that the operation is not yet accepted.
- Durable ACK received: “Saved by Mother Core.” Show a receipt/reference only if the server supplied a durable receipt.
- Transport success without durable ACK remains pending.
- Offline cache: “Showing saved information — may be out of date.” Show last successful sync time when known.
- Offline mode never authorizes protected writes and never triggers cloud fallback.
- A pending operation must not be represented as completed.

## Status flower freshness

The GLAFIRA flower is a status visualization only, not an identity or trust credential. Pair it with text and an accessible label:
- Fresh: “Up to date.”
- Stale: “Last update may be old.”
- Offline: “Not connected.”
- Unknown: “Status unavailable.”
Never rely on color, animation or flower shape alone to communicate state. A cached “fresh” indicator must become stale when its freshness evidence expires; no client-side clock mechanism is selected here.

## Error presentation

Use short, actionable messages; keep raw class names in diagnostics, not primary UI copy. Map the GLAFIRA 041 failure taxonomy without changing its retry or terminality rules:

| Contract failure class | Primary UI copy |
|---|---|
| INVALID_FORMAT | “Check the information and try again.” |
| MISSING_EVIDENCE | “More confirmation is required.” |
| UNKNOWN_DEVICE | “Connect this device first.” |
| UNKNOWN_SESSION | “Please sign in again.” |
| UNKNOWN_PERMISSION | “Permission is not available.” |
| OWNER_NOT_ACTIVE / OWNER_LOCKED | “Owner access is currently unavailable.” |
| OWNER_RECOVERY_PENDING | “Account recovery is in progress.” |
| OWNER_COMPROMISED | “Account protection requires recovery.” |
| DEVICE_NOT_ACTIVE / DEVICE_SUSPENDED | “This device is not currently active.” |
| DEVICE_REVOKED / DEVICE_EXPIRED | “This device must be connected again.” |
| SESSION_REVOKED / SESSION_EXPIRED / SESSION_INVALIDATED | “This session is no longer active.” |
| PERMISSION_NOT_GRANTED / PENDING / SUSPENDED / REVOKED / EXPIRED | “This action is not currently permitted.” |
| POLICY_VERSION_MISMATCH | “Permissions need refreshing.” |
| STEP_UP_REQUIRED / STEP_UP_INVALID | “Confirm this action again.” |
| CHALLENGE_ALREADY_CONSUMED / CHALLENGE_EXPIRED | “This confirmation has expired. Start again.” |
| REPLAY_DETECTED | “This request could not be verified.” |
| IDEMPOTENCY_CONFLICT | “This request conflicts with an earlier request.” |
| AUTHORIZATION_FAILED_AT_COMMIT | “Access changed before this action was saved.” |
| AUDIT_UNAVAILABLE | “Protected actions are temporarily unavailable.” |
| NOTIFICATION_OBLIGATION_FAILED | “The action status needs checking.” |
| RECOVERY_DEADLINE_NOT_MET | “Recovery is not ready yet.” |
| CLOCK_SOURCE_UNSAFE | “Time verification is unavailable; protected actions are paused.” |
| AUTHORITY_EPOCH_UNKNOWN | “The server state cannot be verified.” |
| STORAGE_UNAVAILABLE | “Saving is temporarily unavailable.” |
| TRANSITION_NOT_ALLOWED | “This action is not available in the current state.” |
| CONCURRENCY_CONFLICT | “The state changed. Refresh before continuing.” |

Retry guidance must follow the contract. Do not offer blind retry for terminal, replay, conflicting-fingerprint or non-idempotent operations. No UI copy should promise that a failed action had no partial effect unless the authoritative contract says so.

## Accessibility and motion

- Every status uses text and semantic accessibility labels, not color alone.
- Interactive touch targets are at least 48 dp; preserve spacing and avoid adjacent destructive controls.
- Support screen readers, font scaling, high contrast and logical focus order.
- Provide visible focus indication.
- Respect system reduced-motion preference; status changes must remain understandable without animation.
- Avoid flashing, pulsing or motion that implies authority or urgency without a defined policy.

## Change boundary

This is a design/UX specification only. It does not select persistence, database, token, challenge, lock, cryptographic, clock-safety, notification-delivery or audit-storage mechanisms. No code, dependency, lockfile, ADR status, BLOCK_REGISTRY status, CI or workflow is changed.