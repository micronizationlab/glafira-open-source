import assert from "node:assert/strict";
import test from "node:test";
import {
  canCancelTask,
  canRetryTask,
  filterTaskQueueItems,
  hasNextTaskQueuePage,
  TASK_QUEUE_MAX_OFFSET,
  taskQueueErrorKind,
  taskQueueErrorLabel,
  taskQueueStatusLabel,
  parseTaskQueueEventsPage,
  parseTaskQueueItem,
  parseTaskQueuePage,
  type TaskQueueItem,
  type TaskQueuePage,
} from "../src/task-queue.ts";

const task = (task_id: string, status: TaskQueueItem["status"]): TaskQueueItem => ({
  task_id,
  task_type: "chat.reply",
  status,
  attempt_count: 1,
  failure_code: null,
  created_at: "2026-12-13T10:00:00Z",
  updated_at: "2026-12-13T10:01:00Z",
});

test("cancel and retry are exposed only for their eligible owner transitions", () => {
  assert.equal(canCancelTask("pending"), true);
  assert.equal(canCancelTask("running"), false);
  assert.equal(canCancelTask("completed"), false);
  assert.equal(canCancelTask("failed"), false);
  assert.equal(canCancelTask("cancel_requested"), false);
  assert.equal(canCancelTask("cancelled"), false);
  assert.equal(canRetryTask("failed"), true);
  for (const status of ["pending", "running", "completed", "cancel_requested", "cancelled"] as const) {
    assert.equal(canRetryTask(status), false);
  }
});

test("status filter returns only matching safe queue metadata", () => {
  const items = [
    task("one", "pending"),
    task("two", "failed"),
    task("three", "completed"),
  ];
  assert.deepEqual(filterTaskQueueItems(items, "failed").map(item => item.task_id), ["two"]);
  assert.deepEqual(filterTaskQueueItems(items, "all"), items);
  assert.notEqual(filterTaskQueueItems(items, "all"), items);
});

test("pagination stops at the owner API offset bound", () => {
  const page = (offset: number, items: TaskQueueItem[]): TaskQueuePage => ({
    items, limit: 50, offset,
  });
  assert.equal(hasNextTaskQueuePage(page(0, Array.from({ length: 50 }, (_, i) => task(String(i), "pending")))), true);
  assert.equal(hasNextTaskQueuePage(page(0, [task("one", "pending")])), false);
  assert.equal(hasNextTaskQueuePage(page(TASK_QUEUE_MAX_OFFSET, Array.from({ length: 50 }, (_, i) => task(String(i), "pending")))), false);
});

test("backend failures map to explicit non-secret UI states", () => {
  assert.equal(taskQueueErrorKind("owner_session_expired: invalid"), "session-expired");
  assert.equal(taskQueueErrorKind("core_unavailable: not ready"), "core-unavailable");
  assert.equal(taskQueueErrorKind("task_queue_busy: retry"), "busy");
  assert.equal(taskQueueErrorKind("task_conflict: stale"), "conflict");
  assert.equal(taskQueueErrorKind("task_outcome_unknown: refresh"), "outcome-unknown");
  assert.equal(taskQueueErrorKind("unrecognised failure"), "unknown");
  assert.match(taskQueueErrorLabel("session-expired"), /Сессия владельца истекла/);
  assert.match(taskQueueErrorLabel("conflict"), /проверьте статус/);
  assert.match(taskQueueErrorLabel("outcome-unknown"), /не повторяйте действие автоматически/);
});

test("status labels do not imply work for merely queued tasks", () => {
  assert.equal(taskQueueStatusLabel("pending"), "Ожидает");
  assert.equal(taskQueueStatusLabel("running"), "Выполняется");
});


test("task parser projects only safe metadata and rejects malformed fields", () => {
  const parsed = parseTaskQueueItem({
    ...task("task-1", "pending"),
    private_payload: { secret: "never render" },
    idempotency_key: "private-key",
    lease_token: "private-lease",
  });
  assert.equal(parsed.task_id, "task-1");
  assert.equal("private_payload" in parsed, false);
  assert.equal("idempotency_key" in parsed, false);
  assert.equal("lease_token" in parsed, false);

  assert.throws(() => parseTaskQueueItem({ ...task("bad/id", "pending") }), /invalid task queue metadata/);
  assert.throws(() => parseTaskQueueItem({ ...task("task-1", "pending"), status: "unknown" }), /invalid task queue metadata/);
  assert.throws(() => parseTaskQueueItem({ ...task("task-1", "pending"), created_at: "not-a-date" }), /invalid task queue metadata/);
});

test("task page parser rejects duplicate IDs and pagination mismatches", () => {
  const item = task("task-1", "pending");
  assert.deepEqual(
    parseTaskQueuePage({ items: [item], limit: 50, offset: 0 }, 50, 0).items.map(value => value.task_id),
    ["task-1"],
  );
  assert.throws(() => parseTaskQueuePage({ items: [item, item], limit: 50, offset: 0 }, 50, 0));
  assert.throws(() => parseTaskQueuePage({ items: [item], limit: 100, offset: 0 }, 50, 0));
});

test("task event parser validates task ownership and monotonic event IDs", () => {
  const events = [
    { event_id: 1, task_id: "task-1", from_status: null, to_status: "pending", occurred_at: "2026-12-13T10:00:00Z" },
    { event_id: 2, task_id: "task-1", from_status: "pending", to_status: "running", occurred_at: "2026-12-13T10:01:00Z" },
  ];
  assert.equal(parseTaskQueueEventsPage({ items: events }, "task-1").items.length, 2);
  assert.throws(() => parseTaskQueueEventsPage({ items: [{ ...events[0], task_id: "task-2" }] }, "task-1"));
  assert.throws(() => parseTaskQueueEventsPage({ items: [events[0], { ...events[1], event_id: 1 }] }, "task-1"));
});
