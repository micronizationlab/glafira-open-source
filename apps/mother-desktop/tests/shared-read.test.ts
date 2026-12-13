import assert from "node:assert/strict";
import test from "node:test";
import { fetchAllSharedItems, parseSharedReadPage, MAX_SHARED_READ_PAGES, SHARED_READ_PAGE_SIZE, type SharedReadItem, type SharedReadPage, type SharedReadPageRequest } from "../src/shared-read.ts";
const item = (id: string): SharedReadItem => ({ id, version: 1, name: id });

test("loads all pages and forwards opaque cursors unchanged", async () => {
  const requests: SharedReadPageRequest[] = [];
  const pages = new Map<string | undefined, SharedReadPage>([
    [undefined, { items: [item("one")], next_cursor: "opaque_cursor_A" }],
    ["opaque_cursor_A", { items: [item("two")], next_cursor: "opaque_cursor_B" }],
    ["opaque_cursor_B", { items: [], next_cursor: null }],
  ]);
  const result = await fetchAllSharedItems(async request => {
    requests.push(request);
    return pages.get(request.cursor) ?? { items: [], next_cursor: null };
  });
  assert.deepEqual(result.map(value => value.id), ["one", "two"]);
  assert.deepEqual(requests, [
    { limit: SHARED_READ_PAGE_SIZE },
    { limit: SHARED_READ_PAGE_SIZE, cursor: "opaque_cursor_A" },
    { limit: SHARED_READ_PAGE_SIZE, cursor: "opaque_cursor_B" },
  ]);
});
test("accepts an empty inventory", async () => {
  assert.deepEqual(await fetchAllSharedItems(async () => ({ items: [], next_cursor: null })), []);
});
test("rejects malformed pages, invalid items and oversized pages", async () => {
  await assert.rejects(fetchAllSharedItems(async () => ({ items: "bad" as unknown as SharedReadItem[], next_cursor: null })), /invalid shared-data page/);
  await assert.rejects(fetchAllSharedItems(async () => ({ items: [item("")], next_cursor: null })), /invalid or duplicate shared-data identifier/);
  await assert.rejects(fetchAllSharedItems(async () => ({ items: [{ id: "x", version: 0 }], next_cursor: null })), /invalid or duplicate shared-data identifier/);
  const tooMany = Array.from({ length: SHARED_READ_PAGE_SIZE + 1 }, (_, index) => item(`item-${index}`));
  await assert.rejects(fetchAllSharedItems(async () => ({ items: tooMany, next_cursor: null })), /invalid shared-data page/);
});
test("rejects repeated and malformed cursors", async () => {
  let page = 0;
  await assert.rejects(fetchAllSharedItems(async () => {
    page += 1;
    return page === 1
      ? { items: [item("one")], next_cursor: "same" }
      : { items: [item("two")], next_cursor: "same" };
  }), /repeated a shared-data cursor/);
  await assert.rejects(fetchAllSharedItems(async () => ({ items: [item("one")], next_cursor: "bad/cursor" })), /malformed shared-data cursor/);
});
test("rejects duplicate IDs across pages", async () => {
  let page = 0;
  await assert.rejects(fetchAllSharedItems(async () => {
    page += 1;
    return page === 1 ? { items: [item("same")], next_cursor: "next" } : { items: [item("same")], next_cursor: null };
  }), /invalid or duplicate shared-data identifier/);
});
test("never returns a partial inventory when a later page fails", async () => {
  await assert.rejects(fetchAllSharedItems(async request => {
    if (!request.cursor) return { items: [item("one")], next_cursor: "next" };
    throw new Error("second page unavailable");
  }), /second page unavailable/);
});
test("enforces the maximum page count", async () => {
  let calls = 0;
  await assert.rejects(fetchAllSharedItems(async () => {
    calls += 1;
    return { items: [], next_cursor: `cursor_${calls}` };
  }), /exceeded its maximum page count/);
  assert.equal(calls, MAX_SHARED_READ_PAGES);
});


test("parses one bounded shared-read page without accumulating the full inventory", () => {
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

test("rejects invalid shared-read page cursors and oversized item text", () => {
  const valid = {
    items: [item("one")],
    limit: SHARED_READ_PAGE_SIZE,
    next_cursor: null,
  };
  assert.throws(() => parseSharedReadPage({ ...valid, limit: 10 }), /invalid shared-data page/);
  assert.throws(() => parseSharedReadPage({ ...valid, next_cursor: "bad/cursor" }), /malformed shared-data cursor/);
  assert.throws(() => parseSharedReadPage({
    ...valid,
    items: [{ ...item("one"), description: "x".repeat(8193) }],
  }), /invalid shared-data text metadata/);
  assert.throws(() => parseSharedReadPage({
    ...valid,
    items: [item("duplicate"), item("duplicate")],
  }), /invalid or duplicate shared-data identifier/);
});
