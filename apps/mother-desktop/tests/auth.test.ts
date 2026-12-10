import test from "node:test";
import assert from "node:assert/strict";
import {
  confirmFreshOwnerSession,
  isOwnerRecoveryOutcomeUnknown,
  ownerAuthModeAfterLogout,
  resolveOwnerAuthMode,
  validateOwnerPassword,
  reconcileFailedOwnerLogin,
  requireFreshOwnerLoginOutcome,
  submitOwnerLogin,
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
  assert.equal(validateOwnerPassword("😀".repeat(1024)), null);
  assert.equal(validateOwnerPassword("😀".repeat(1025)), "too_long");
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

test("a concurrent owner login submission is rejected without starting a second native IPC attempt", async () => {
  const calls: string[] = [];
  let releaseLogin: ((outcome: unknown) => void) | undefined;
  const invoke = async <T>(command: string): Promise<T> => {
    calls.push(command);
    if (command === "owner_login") {
      return await new Promise<unknown>((resolve) => {
        releaseLogin = resolve;
      }) as T;
    }
    if (command === "owner_session_status") return true as T;
    throw new Error(`unexpected auth command: ${command}`);
  };

  const first = submitOwnerLogin(invoke, "correct owner password", () => true);
  const second = await submitOwnerLogin(invoke, "different second password", () => true);
  assert.deepEqual(second, { kind: "in_flight" });
  assert.equal(calls.filter((command) => command === "owner_login").length, 1);
  assert.ok(releaseLogin);
  releaseLogin("fresh");

  assert.deepEqual(await first, { kind: "accepted" });
  assert.deepEqual(calls, ["owner_login", "owner_session_status"]);
});

test("the production login submission revokes a recovered session after a wrong-password retry", async () => {
  const calls: string[] = [];
  const submittedPassword = "intentionally-wrong-password";
  const invoke = async <T>(command: string, args?: Record<string, unknown>): Promise<T> => {
    calls.push(command);
    if (command === "owner_login") {
      assert.equal(args?.password, submittedPassword);
      throw new Error("invalid owner password");
    }
    if (command === "owner_session_status") return true as T;
    if (command === "owner_logout") return undefined as T;
    throw new Error(`unexpected auth command: ${command}`);
  };

  const result = await submitOwnerLogin(invoke, submittedPassword, () => true);
  assert.deepEqual(result, {
    kind: "rejected",
    action: "revoked",
    error: "invalid owner password",
  });
  assert.deepEqual(calls, ["owner_login", "owner_session_status", "owner_logout"]);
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

test("a transient session-status failure after fresh login keeps confirmation retryable without logout", async () => {
  const calls: string[] = [];
  const invoke = async <T>(command: string): Promise<T> => {
    calls.push(command);
    if (command === "owner_session_status") throw new Error("Core Lite temporarily unavailable");
    if (command === "owner_logout") throw new Error("logout must not be called");
    throw new Error(`unexpected auth command: ${command}`);
  };

  await assert.rejects(() => confirmFreshOwnerSession(invoke), /temporarily unavailable/);
  assert.deepEqual(calls, ["owner_session_status"]);
});

test("an already-active native session is preserved instead of being logged out on a login refusal", async () => {
  const calls: string[] = [];
  const invoke = async <T>(command: string): Promise<T> => {
    calls.push(command);
    if (command === "owner_login") {
      throw new Error("owner_login_active_session: session already exists");
    }
    if (command === "owner_session_status") return true as T;
    if (command === "owner_logout") return undefined as T;
    throw new Error("unexpected auth command: " + command);
  };

  const result = await submitOwnerLogin(invoke, "new password attempt", () => true);
  assert.equal(result.kind, "existing_session");
  assert.deepEqual(calls, ["owner_login"]);
});

test("ambiguous owner recovery responses are distinguished from definite credential rejection", () => {
  assert.equal(
    isOwnerRecoveryOutcomeUnknown("owner_recovery_outcome_unknown: network timeout"),
    true,
  );
  assert.equal(isOwnerRecoveryOutcomeUnknown("invalid owner password"), false);
});

test("a concurrent owner login submission is rejected without starting another native IPC attempt", async () => {
  const calls: string[] = [];
  let releaseLogin: ((outcome: unknown) => void) | undefined;
  const invoke = async <T>(command: string): Promise<T> => {
    calls.push(command);
    if (command === "owner_login") {
      return await new Promise<unknown>((resolve) => {
        releaseLogin = resolve;
      }) as T;
    }
    if (command === "owner_session_status") return true as T;
    throw new Error("unexpected auth command: " + command);
  };

  const first = submitOwnerLogin(invoke, "correct owner password", () => true);
  const second = await submitOwnerLogin(invoke, "different second password", () => true);
  assert.deepEqual(second, { kind: "in_flight" });
  assert.equal(calls.filter((command) => command === "owner_login").length, 1);
  assert.ok(releaseLogin);
  releaseLogin("fresh");

  assert.deepEqual(await first, { kind: "accepted" });
  assert.deepEqual(calls, ["owner_login", "owner_session_status"]);
});

test("the production login submission leaves a freshly committed session locked when confirmation is transiently unavailable", async () => {
  const calls: string[] = [];
  const invoke = async <T>(command: string): Promise<T> => {
    calls.push(command);
    if (command === "owner_login") return "fresh" as T;
    if (command === "owner_session_status") throw new Error("Core Lite temporarily unavailable");
    if (command === "owner_logout") throw new Error("logout must not be called");
    throw new Error(`unexpected auth command: ${command}`);
  };

  const result = await submitOwnerLogin(invoke, "correct horse battery", () => true);
  assert.deepEqual(result, {
    kind: "confirmation_pending",
    error: "Core Lite temporarily unavailable",
  });
  assert.deepEqual(calls, ["owner_login", "owner_session_status"]);
});

test("the production login submission reports reconciliation failure for malformed session status", async () => {
  const calls: string[] = [];
  const invoke = async <T>(command: string): Promise<T> => {
    calls.push(command);
    if (command === "owner_login") throw new Error("invalid owner password");
    if (command === "owner_session_status") return "true" as T;
    throw new Error(`unexpected auth command: ${command}`);
  };

  const result = await submitOwnerLogin(invoke, "wrong password supplied", () => true);
  assert.equal(result.kind, "reconciliation_failed");
  assert.deepEqual(calls, ["owner_login", "owner_session_status"]);
});

test("fresh login confirmation rejects an inactive session without revoking it", async () => {
  const calls: string[] = [];
  const invoke = async <T>(command: string): Promise<T> => {
    calls.push(command);
    return false as T;
  };

  await assert.rejects(() => confirmFreshOwnerSession(invoke), /не подтвердило вход/);
  assert.deepEqual(calls, ["owner_session_status"]);
});

test("only an explicit fresh native login outcome is accepted", () => {
  assert.doesNotThrow(() => requireFreshOwnerLoginOutcome("fresh"));
  assert.throws(() => requireFreshOwnerLoginOutcome("recovered"));
  assert.throws(() => requireFreshOwnerLoginOutcome(undefined));
  assert.throws(() => requireFreshOwnerLoginOutcome({ access_token: "must-not-cross-ipc" }));
});
