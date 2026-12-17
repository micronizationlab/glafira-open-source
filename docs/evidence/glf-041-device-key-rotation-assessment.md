# GLAFIRA 041 — device public-key rotation evidence assessment

**Governing issue:** #914
**Snapshot:** 2026-12-17
**Status:** DEVICE SESSION-TOKEN ROTATION EXISTS; IN-PLACE DEVICE PUBLIC-KEY ROTATION IS NOT PRESENT IN THE INSPECTED CORE LITE PATH.
**Scope:** Documentation-only source inspection. No runtime, schema, API, Android/Windows code, build, dependency or CI changes.

## 1. Distinguish two different rotations

The current identity implementation contains `IdentityStore.renew_device_session`. It:
- requires a live device session and a one-use renewal challenge bound to that session and device;
- verifies a fresh Ed25519 signature with the currently stored device public key;
- creates a replacement bearer token/session;
- revokes the old session and records the replacement relation in one local SQLite transaction;
- preserves only existing server-granted scopes that remain backed by live grants.

This is **session-token rotation**, not cryptographic device-key rotation. The public key remains the same.

## 2. Device public-key lifecycle evidence

Inspected paths:
- `identity.py`: signed device claim stores `public_key` and `key_fingerprint` when a device is first claimed; owner approval changes the device status to trusted; device revocation changes status to revoked and invalidates associated access.
- `identity_api.py`: routes exist for pending-device approval, grants, step-up proof and device revocation; session renewal routes are separate and are explicitly bound to the existing public key.
- The inspected identity implementation contains updates to trusted-device `last_seen_at`, `status`, and revocation metadata, but no in-place update of `trusted_devices.public_key` or `key_fingerprint` and no owner-authorized device-key replacement endpoint.
- Duplicate claims for an existing device ID are checked against the existing key fingerprint; a different key is not silently accepted as the same trusted device.

**Finding:** no in-place trusted-device public-key rotation path was found in the inspected Core Lite identity implementation/API. Revoke-and-re-enroll is not equivalent to a safe key-rotation protocol and does not by itself define whether identity, grants, notifications or audit lineage transfer.

## 3. Required owner decisions before implementation

A successor contract must decide:
1. Whether rotation preserves the stable Device identity or creates a new Device identity.
2. Required proof: old-key PoP, fresh Owner step-up, recovery ceremony, or a bounded combination when the old key is lost.
3. Whether a bounded old/new key overlap is allowed; if so, its duration and exact permitted operations.
4. Whether all sessions are revoked at rotation start, at commit, or through another explicitly specified transition.
5. Whether existing permissions are preserved, narrowed or require reapproval.
6. How pending recovery challenges, notification obligations and operation receipts bind across rotation.
7. How loss/compromise of the old key differs from planned rotation.
8. How duplicate/replayed rotation requests are idempotently reconciled.
9. What audit events and notification obligations are mandatory, using the owner-approved audit/notification policy once those values are selected.

No values are inferred from the existing 15-minute device-session TTL or from the current token renewal flow.

## 4. Required proof gates

When the owner-approved contract exists, the implementation task must prove:
- old key can authorize only the specifically permitted rotation path;
- a wrong, revoked or stale old key cannot rotate identity;
- new key possession is verified before it becomes trusted;
- old-key invalidation and new-key activation have one unambiguous commit outcome;
- replay and concurrent rotation requests do not create multiple active keys or sessions;
- sessions and permissions follow the exact owner-approved transfer rule;
- recovery and notification obligations remain bound to the correct Device identity;
- failures before/after commit reconcile by stable idempotency identity;
- no secret, private key or proof material enters audit records or logs.

## 5. Disposition

OQ-041-010 remains **OPEN / OWNER CONTRACT AND IMPLEMENTATION REQUIRED**. Current code proves device-session bearer-token rotation under the existing public key; it does not prove public-key rotation. No key-rotation algorithm, grace period, recovery path, persistence, authority, fencing or database mechanism is selected here.

## 6. Non-claims

- This document does not approve revoke-and-re-enroll as the final rotation policy.
- It does not change the pinned identity-transition contract or ADRs.
- It does not select PostgreSQL or production persistence; SQLite remains a Core Lite candidate only.
- It does not touch the Android Ed25519 compatibility anomaly, Android/Windows builds, CI, branch protection, required-ci, P0/P1/P2, CANDIDATE, GAP_CODE, RRS or Voice.
- PR #899 remains Draft; 047 remains paused until 041 is complete.
