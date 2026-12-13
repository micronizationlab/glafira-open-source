import assert from "node:assert/strict";
import test from "node:test";
import { parseSharedReadPage, SHARED_READ_PAGE_SIZE, type SharedReadItem } from "../src/shared-read.ts";

const item = (id: string): SharedReadItem => ({ id, version: 1, title: id });

test("parses a single bounded page without accumulating the full inventory", () => {
  const items = Array.from({ length: SHARED_READ_PAGE_SIZE }, (_, index) => ({
    id: "task-" + index,
    version: 1,
    title: "Task " + index,
    description: "x".repeat(32),
    labels: ["local"],
    private_payload: "must not reach the UI",
  }));
  const page = parseSharedReadPage({
    items,
    limit: SHARED_READ_PAGE_SIZE,
    next_cursor: "opaque_cursor_A",
  });
  assert.equal(page.items.length, SHARED_READ_PAGE_SIZE);
  assert.equal(page.next_cursor, "opaque_cursor_A");
  assert.equal("private_payload" in page.items[0], false);
});

test("accepts the final and empty pages", () => {
  assert.deepEqual(
    parseSharedReadPage({ items: [item("one")], limit: SHARED_READ_PAGE_SIZE, next_cursor: null }),
    { items: [item("one")], next_cursor: null },
  );
  assert.deepEqual(
    parseSharedReadPage({ items: [], limit: SHARED_READ_PAGE_SIZE, next_cursor: null }),
    { items: [], next_cursor: null },
  );
});

test("rejects invalid page shape, limits, cursors and empty continuation pages", () => {
  assert.throws(() => parseSharedReadPage({ items: "bad", limit: 100, next_cursor: null }), /invalid shared-data page/);
  assert.throws(() => parseSharedReadPage({ items: [item("one")], limit: 10, next_cursor: null }), /invalid shared-data page/);
  assert.throws(() => parseSharedReadPage({ items: [item("one")], limit: 100, next_cursor: "bad/cursor" }), /malformed shared-data cursor/);
  assert.throws(() => parseSharedReadPage({ items: [], limit: 100, next_cursor: "opaque_cursor" }), /empty page with a continuation cursor/);
  const tooMany = Array.from({ length: SHARED_READ_PAGE_SIZE + 1 }, (_, index) => item("task-" + index));
  assert.throws(() => parseSharedReadPage({ items: tooMany, limit: 100, next_cursor: null }), /invalid shared-data page/);
});

test("rejects invalid and duplicate identifiers and oversized metadata", () => {
  const base = { limit: SHARED_READ_PAGE_SIZE, next_cursor: null };
  assert.throws(() => parseSharedReadPage({ ...base, items: [item("")] }), /invalid or duplicate shared-data identifier/);
  assert.throws(() => parseSharedReadPage({ ...base, items: [{ id: "x", version: 0 }] }), /invalid or duplicate shared-data identifier/);
  assert.throws(() => parseSharedReadPage({ ...base, items: [item("duplicate"), item("duplicate")] }), /invalid or duplicate shared-data identifier/);
  assert.throws(() => parseSharedReadPage({ ...base, items: [{ ...item("one"), description: "x".repeat(8193) }] }), /invalid shared-data text metadata/);
  assert.throws(() => parseSharedReadPage({ ...base, items: [{ ...item("one"), labels: [" "] }] }), /invalid shared-data labels/);
});


test("counts Unicode code points consistently with Core Lite", () => {
  const base = { limit: SHARED_READ_PAGE_SIZE, next_cursor: null };
  const accepted = "😀".repeat(129);
  const rejected = "😀".repeat(257);
  const page = parseSharedReadPage({
    ...base,
    items: [{ ...item("unicode"), title: accepted, labels: ["😀".repeat(128)] }],
  });
  assert.equal(page.items[0].title, accepted);
  assert.deepEqual(page.items[0].labels, ["😀".repeat(128)]);
  assert.throws(
    () => parseSharedReadPage({ ...base, items: [{ ...item("too-long"), title: rejected }] }),
    /invalid shared-data text metadata/,
  );
});
