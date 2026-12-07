import test from "node:test";
import assert from "node:assert/strict";
import {
  ownerAuthModeAfterLogout,
  ownerLoginFailureAction,
  resolveOwnerAuthMode,
  validateOwnerPassword,
} from "../src/auth.ts";

test("first-run Core Lite setup selects owner registration", () => {
  assert.equal(resolveOwnerAuthMode(true, false), "setup");
});

test("initialized Core Lite selects login until a session is confirmed", () => {
  assert.equal(resolveOwnerAuthMode(true, true, false), "login");
});

test("only a confirmed owner session unlocks the application", () => {
  assert.equal(resolveOwnerAuthMode(true, true, true), "authenticated");
});

test("unavailable Core Lite keeps the application behind the auth gate", () => {
  assert.equal(resolveOwnerAuthMode(false), "unavailable");
  assert.equal(resolveOwnerAuthMode(true), "checking");
});

test("successful logout returns the auth gate to login", () => {
  assert.equal(ownerAuthModeAfterLogout(), "login");
});

test("owner password validation uses Unicode character count and enforces bounds", () => {
  assert.equal(validateOwnerPassword("short-pass"), "too_short");
  assert.equal(validateOwnerPassword("twelve-chars"), null);
  assert.equal(validateOwnerPassword("😀".repeat(12)), null);
  assert.equal(validateOwnerPassword("a".repeat(1025)), "too_long");
});

test("first-run setup requires an exact password confirmation", () => {
  assert.equal(
    validateOwnerPassword("correct horse battery", "correct horse battery"),
    null,
  );
  assert.equal(
    validateOwnerPassword("correct horse battery", "correct horse battery!"),
    "confirmation_mismatch",
  );
});

test("a failed password retry revokes a previously active session instead of unlocking", () => {
  assert.equal(ownerLoginFailureAction(true), "revoke");
});

test("a failed password retry with no active session remains behind the login gate", () => {
  assert.equal(ownerLoginFailureAction(false), "remain_locked");
});
