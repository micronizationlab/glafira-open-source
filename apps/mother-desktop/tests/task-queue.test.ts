import assert from "node:assert/strict";
import test from "node:test";
import {
  canCancelTask,
  canRetryTask,
  filterTaskQueueItems,
  hasNextTaskQueuePage,
  hasNextTaskQueueEventPage,
  parseTaskQueueEventsPage,
  parseTaskQueueItem,
  parseTaskQueuePage,
  taskQueueErrorKind,
  taskQueueErrorLabel,
  taskQueueStatusLabel,
  TASK_QUEUE_PAGE_SIZE,
  type TaskQueueItem,
} from "../src/task-queue.ts";

const firstTask: TaskQueueItem = {
  task_id: "task-1",
  task_type: "chat.reply",
  status: "pending",
  attempt_count: 0,
  failure_code: null,
  created_at: "2026-12-13T10:00:00Z",
  updated_at: "2026-12-13T10:00:00Z",
};

const secondTask: TaskQueueItem = {
  ...firstTask,
  task_id: "task-2",
  status: "failed",
  attempt_count: 2,
  failure_code: "provider_timeout",
  updated_at: "2026-12-13T10:01:00+00:00",
};

test("task metadata parser projects only safe owner-visible fields", () => {
  const parsed = parseTaskQueueItem({
    ...firstTask,
    payload: { prompt: "private content" },
    idempotency_key: "secret-key",
    worker_id: "worker-secret",
    lease_token: "lease-secret",
    effect_state: "IN_FLIGHT",
  });
  assert.deepEqual(parsed, firstTask);
  assert.deepEqual(Object.keys(parsed).sort(), [
    "attempt_count", "created_at", "failure_code", "status",
    "task_id", "task_type", "updated_at",
  ]);
});

test("task metadata parser rejects invalid identifiers, statuses and timestamps", () => {
  assert.throws(() => parseTaskQueueItem({ ...firstTask, task_id: "../private" }));
  assert.throws(() => parseTaskQueueItem({ ...firstTask, status: "queued-but-not-a-state" }));
  assert.throws(() => parseTaskQueueItem({ ...firstTask, created_at: "yesterday" }));
  assert.throws(() => parseTaskQueueItem({ ...firstTask, attempt_count: 101 }));
  assert.throws(() => parseTaskQueueItem({ ...firstTask, failure_code: "Invalid Code" }));
});

test("task page parser enforces requested bounds and unique task ids", () => {
  const page = parseTaskQueuePage(
    { items: [firstTask, secondTask], limit: TASK_QUEUE_PAGE_SIZE, offset: 0 },
    TASK_QUEUE_PAGE_SIZE,
    0,
  );
  assert.equal(page.items.length, 2);
  assert.throws(() => parseTaskQueuePage(
    { items: [firstTask], limit: TASK_QUEUE_PAGE_SIZE, offset: 50 },
    TASK_QUEUE_PAGE_SIZE,
    0,
  ));
  assert.throws(() => parseTaskQueuePage(
    { items: [firstTask, firstTask], limit: TASK_QUEUE_PAGE_SIZE, offset: 0 },
    TASK_QUEUE_PAGE_SIZE,
    0,
  ));
});

test("event parser accepts ordered same-task transitions and rejects foreign or reordered events", () => {
  const events = parseTaskQueueEventsPage({
    items: [
      {
        event_id: 1,
        task_id: firstTask.task_id,
        from_status: null,
        to_status: "pending",
        occurred_at: firstTask.created_at,
      },
      {
        event_id: 2,
        task_id: firstTask.task_id,
        from_status: "pending",
        to_status: "running",
        occurred_at: "2026-12-13T10:00:01Z",
      },
    ],
  }, firstTask.task_id);
  assert.equal(events.items.length, 2);
  assert.throws(() => parseTaskQueueEventsPage({
    items: [{
      event_id: 1,
      task_id: "other-task",
      from_status: null,
      to_status: "pending",
      occurred_at: firstTask.created_at,
    }],
  }, firstTask.task_id));
  assert.throws(() => parseTaskQueueEventsPage({
    items: [
      { event_id: 2, task_id: firstTask.task_id, from_status: null, to_status: "pending", occurred_at: firstTask.created_at },
      { event_id: 1, task_id: firstTask.task_id, from_status: "pending", to_status: "failed", occurred_at: firstTask.updated_at },
    ],
  }, firstTask.task_id));
});

test("cancel and retry are available only for permitted task states", () => {
  assert.equal(canCancelTask("pending"), true);
  assert.equal(canCancelTask("running"), false);
  assert.equal(canCancelTask("failed"), false);
  assert.equal(canRetryTask("failed"), true);
  assert.equal(canRetryTask("pending"), false);
  assert.equal(canRetryTask("completed"), false);
});

test("status filter is deterministic and does not mutate the source page", () => {
  const source = [firstTask, secondTask];
  assert.deepEqual(filterTaskQueueItems(source, "failed"), [secondTask]);
  assert.deepEqual(filterTaskQueueItems(source, "all"), source);
  assert.equal(source.length, 2);
});

test("server pagination stops at the documented maximum offset", () => {
  assert.equal(hasNextTaskQueuePage({
    items: Array.from({ length: TASK_QUEUE_PAGE_SIZE }, (_, index) => ({
      ...firstTask,
      task_id: "task-" + index,
    })),
    limit: TASK_QUEUE_PAGE_SIZE,
    offset: 0,
  }), true);
  assert.equal(hasNextTaskQueuePage({
    items: Array.from({ length: TASK_QUEUE_PAGE_SIZE }, (_, index) => ({
      ...firstTask,
      task_id: "task-" + index,
    })),
    limit: TASK_QUEUE_PAGE_SIZE,
    offset: 1000,
  }), false);
  assert.equal(hasNextTaskQueuePage({ items: [firstTask], limit: TASK_QUEUE_PAGE_SIZE, offset: 0 }), false);
});

test("task queue errors remain distinct and explain safe recovery", () => {
  assert.equal(taskQueueErrorKind("owner_session_expired"), "session-expired");
  assert.equal(taskQueueErrorKind("task_queue_access_denied"), "session-expired");
  assert.equal(taskQueueErrorKind("core_unavailable"), "core-unavailable");
  assert.equal(taskQueueErrorKind("task_queue_busy"), "busy");
  assert.equal(taskQueueErrorKind("task_conflict"), "conflict");
  assert.equal(taskQueueErrorKind("task_not_found"), "conflict");
  assert.equal(taskQueueErrorKind("task_outcome_unknown"), "outcome-unknown");
  assert.match(taskQueueErrorLabel("outcome-unknown"), /не повторяйте действие автоматически/);
  assert.match(taskQueueErrorLabel("conflict"), /Действие не выполнено/);
  assert.doesNotMatch(taskQueueErrorLabel("conflict"), /состояние задачи изменилось/);
  assert.equal(taskQueueStatusLabel("pending"), "Ожидает");
  assert.equal(taskQueueStatusLabel("running"), "Выполняется");
});

test("task event pagination is bounded by the owner API offset limit", () => {
  assert.equal(hasNextTaskQueueEventPage(100, 0), true);
  assert.equal(hasNextTaskQueueEventPage(99, 0), false);
  assert.equal(hasNextTaskQueueEventPage(100, 900), true);
  assert.equal(hasNextTaskQueueEventPage(100, 1000), false);
});
