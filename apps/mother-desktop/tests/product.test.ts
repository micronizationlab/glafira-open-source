import test from "node:test";
import assert from "node:assert/strict";
import {
  getModuleGroups,
  getNavigation,
  getProductName,
  resolveProductVariant,
} from "../src/product.ts";

test("Server Desktop is the safe default product profile", () => {
  assert.equal(resolveProductVariant(undefined), "server");
  assert.equal(resolveProductVariant("unknown"), "server");
  assert.equal(getProductName(resolveProductVariant(undefined)), "GLAFIRA Server Desktop");
});

test("ordinary Desktop is an explicit future build profile", () => {
  assert.equal(resolveProductVariant("desktop"), "desktop");
  assert.equal(getProductName("desktop"), "GLAFIRA Desktop");
});

test("both product profiles share the same user-facing modules", () => {
  const server = getModuleGroups("server").common.map((item) => item.id);
  const desktop = getModuleGroups("desktop").common.map((item) => item.id);
  assert.deepEqual(server, desktop);
  assert.deepEqual(server, [
    "overview", "dialogue", "projects", "memory", "tasks", "task-queue",
    "agents", "models", "devices", "settings",
  ]);
});

test("only Server Desktop exposes server administration modules", () => {
  const serverModules = getModuleGroups("server").server.map((item) => item.id);
  const desktopModules = getModuleGroups("desktop").server;
  assert.deepEqual(serverModules, [
    "mother", "server-models", "containers", "workspaces",
    "storage", "monitoring", "security", "bridge",
  ]);
  assert.deepEqual(desktopModules, []);
  assert.equal(getNavigation("desktop").some((item) => item.scope === "server"), false);
  assert.equal(getNavigation("server").some((item) => item.scope === "server"), true);
});
