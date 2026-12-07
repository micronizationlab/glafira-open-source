import test from "node:test";
import assert from "node:assert/strict";
import {
  ownerAuthModeAfterLogout,
  resolveOwnerAuthMode,
  validateOwnerPassword,
  reconcileFailedOwnerLogin,
  requireFreshOwnerLoginOutcome,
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

test("a failed password retry after a lost login response revokes the recovered session", async () => {
  const calls: string[] = [];
  const invoke = async <T>(command: string): Promise<T> => {
    calls.push(command);
    if (command === "owner_session_status") return true as T;
    return undefined as T;
  };
  const action = await reconcileFailedOwnerLogin(invoke, () => true);
  assert.equal(action, "revoked");
  assert.deepEqual(calls, ["owner_session_status", "owner_logout"]);
});

test("a failed password retry with no active session remains behind the login gate", async () => {
  const calls: string[] = [];
  const invoke = async <T>(command: string): Promise<T> => {
    calls.push(command);
    return false as T;
  };
  const action = await reconcileFailedOwnerLogin(invoke, () => true);
  assert.equal(action, "remain_locked");
  assert.deepEqual(calls, ["owner_session_status"]);
});

test("a stale failed-login response cannot trigger logout or update the next auth attempt", async () => {
  const calls: string[] = [];
  const invoke = async <T>(command: string): Promise<T> => {
    calls.push(command);
    return true as T;
  };
  const action = await reconcileFailedOwnerLogin(invoke, () => false);
  assert.equal(action, "stale");
  assert.deepEqual(calls, ["owner_session_status"]);
});

test("a malformed session status fails closed without attempting logout", async () => {
  const calls: string[] = [];
  const invoke = async <T>(command: string): Promise<T> => {
    calls.push(command);
    return "true" as T;
  };
  await assert.rejects(() => reconcileFailedOwnerLogin(invoke, () => true));
  assert.deepEqual(calls, ["owner_session_status"]);
});

test("a failed logout keeps failed-login reconciliation in the unavailable path", async () => {
  const calls: string[] = [];
  const invoke = async <T>(command: string): Promise<T> => {
    calls.push(command);
    if (command === "owner_session_status") return true as T;
    throw new Error("logout failed");
  };
  await assert.rejects(() => reconcileFailedOwnerLogin(invoke, () => true), /logout failed/);
  assert.deepEqual(calls, ["owner_session_status", "owner_logout"]);
});

test("only an explicit fresh native login outcome is accepted", () => {
  assert.doesNotThrow(() => requireFreshOwnerLoginOutcome("fresh"));
  assert.throws(() => requireFreshOwnerLoginOutcome("recovered"));
  assert.throws(() => requireFreshOwnerLoginOutcome(undefined));
  assert.throws(() => requireFreshOwnerLoginOutcome({ access_token: "must-not-cross-ipc" }));
});
