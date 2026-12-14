import assert from "node:assert/strict";
import test from "node:test";
import {
  installOwnerConfirmedUpdate,
  type OwnerUpdateDependencies,
} from "../src/lib/updater.ts";

function fixture(overrides: Partial<OwnerUpdateDependencies> = {}) {
  const events: string[] = [];
  const dependencies: OwnerUpdateDependencies = {
    candidate: {
      version: "1.2.3",
      async download() { events.push("download"); },
      async install() { events.push("install"); },
    },
    async ownerSessionStatus() { events.push("session"); return true; },
    confirm(version) { events.push("confirm:" + version); return true; },
    async prepareRecovery() { events.push("recovery"); return true; },
    onProgress(stage) { events.push("progress:" + stage); },
    ...overrides,
  };
  return { dependencies, events };
}

test("requires a current owner session before confirmation or recovery", async () => {
  const { dependencies, events } = fixture({
    async ownerSessionStatus() { events.push("session"); return false; },
  });
  assert.equal(await installOwnerConfirmedUpdate(dependencies), "session-expired");
  assert.deepEqual(events, ["session"]);
});

test("does not prepare, download or install when owner declines", async () => {
  const { dependencies, events } = fixture({
    confirm(version) { events.push("confirm:" + version); return false; },
  });
  assert.equal(await installOwnerConfirmedUpdate(dependencies), "cancelled");
  assert.deepEqual(events, ["session", "confirm:1.2.3"]);
});

test("fails closed before download when the recovery gate denies", async () => {
  const { dependencies, events } = fixture({
    async prepareRecovery() { events.push("recovery"); return false; },
  });
  assert.equal(await installOwnerConfirmedUpdate(dependencies), "recovery-denied");
  assert.deepEqual(events, [
    "session", "confirm:1.2.3", "progress:recovery", "recovery",
  ]);
});

test("creates verified recovery before downloading and installing", async () => {
  const { dependencies, events } = fixture();
  assert.equal(await installOwnerConfirmedUpdate(dependencies), "installed");
  assert.deepEqual(events, [
    "session",
    "confirm:1.2.3",
    "progress:recovery",
    "recovery",
    "progress:download",
    "download",
    "session",
    "progress:install",
    "install",
  ]);
});

test("maps native failures to a fixed result without exposing raw errors", async () => {
  const { dependencies } = fixture({
    async prepareRecovery() { throw new Error("C:\\private\\path\\secret"); },
  });
  assert.equal(await installOwnerConfirmedUpdate(dependencies), "failed");
});


test("revalidates the owner session after download and before installation", async () => {
  const { dependencies, events } = fixture({
    async ownerSessionStatus() {
      events.push("session");
      return events.filter((event) => event === "session").length === 1;
    },
  });
  assert.equal(await installOwnerConfirmedUpdate(dependencies), "session-expired");
  assert.deepEqual(events, [
    "session",
    "confirm:1.2.3",
    "progress:recovery",
    "recovery",
    "progress:download",
    "download",
    "session",
  ]);
});
