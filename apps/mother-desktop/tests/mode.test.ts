import test from "node:test";
import assert from "node:assert/strict";
import { modeLabel, normalizeMode } from "../src/mode.ts";

test("normalizes only the explicit server mode as server", () => {
  assert.equal(normalizeMode("server"), "server");
  assert.equal(normalizeMode("desktop"), "desktop");
  assert.equal(normalizeMode(undefined), "desktop");
  assert.equal(normalizeMode("unknown"), "desktop");
});

test("provides stable product labels", () => {
  assert.equal(modeLabel("desktop"), "GLAFIRA Desktop");
  assert.equal(modeLabel("server"), "GLAFIRA Server");
});