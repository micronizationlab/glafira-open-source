export type TaskQueueStatus =
  | "pending"
  | "running"
  | "completed"
  | "failed"
  | "cancel_requested"
  | "cancelled";

export type TaskQueueFilter = "all" | TaskQueueStatus;

export type TaskQueueItem = {
  task_id: string;
  task_type: string;
  status: TaskQueueStatus;
  attempt_count: number;
  failure_code: string | null;
  created_at: string;
  updated_at: string;
};

export type TaskQueueEvent = {
  event_id: number;
  task_id: string;
  from_status: TaskQueueStatus | null;
  to_status: TaskQueueStatus;
  occurred_at: string;
};

export type TaskQueuePage = {
  items: TaskQueueItem[];
  limit: number;
  offset: number;
};

export type TaskQueueEventsPage = { items: TaskQueueEvent[] };

export const TASK_QUEUE_PAGE_SIZE = 50;
export const TASK_QUEUE_EVENT_LIMIT = 100;
export const TASK_QUEUE_MAX_OFFSET = 1000;

const TASK_ID = /^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$/;
const TASK_TYPE = /^[a-z][a-z0-9_.-]{0,63}$/;
const FAILURE_CODE = /^[a-z0-9][a-z0-9_.-]{0,63}$/;
const RFC3339 = /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})$/;
const STATUSES = new Set<TaskQueueStatus>([
  "pending", "running", "completed", "failed", "cancel_requested", "cancelled",
]);

function invalidTaskQueueResponse(): Error {
  return new Error("Core Lite returned invalid task queue metadata");
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function validTimestamp(value: unknown): value is string {
  return typeof value === "string"
    && value.length <= 64
    && RFC3339.test(value)
    && Number.isFinite(Date.parse(value));
}

function isTaskQueueStatus(value: unknown): value is TaskQueueStatus {
  return typeof value === "string" && STATUSES.has(value as TaskQueueStatus);
}

/** Copy only the safe owner-visible fields; discard any unexpected private fields. */
export function parseTaskQueueItem(value: unknown): TaskQueueItem {
  if (!isRecord(value)
    || typeof value.task_id !== "string" || !TASK_ID.test(value.task_id)
    || typeof value.task_type !== "string" || !TASK_TYPE.test(value.task_type)
    || !isTaskQueueStatus(value.status)
    || !Number.isSafeInteger(value.attempt_count)
    || (value.attempt_count as number) < 0 || (value.attempt_count as number) > 100
    || !(value.failure_code === null
      || (typeof value.failure_code === "string" && FAILURE_CODE.test(value.failure_code)))
    || !validTimestamp(value.created_at)
    || !validTimestamp(value.updated_at)) {
    throw invalidTaskQueueResponse();
  }
  return {
    task_id: value.task_id,
    task_type: value.task_type,
    status: value.status,
    attempt_count: value.attempt_count as number,
    failure_code: value.failure_code,
    created_at: value.created_at,
    updated_at: value.updated_at,
  };
}

export function parseTaskQueuePage(
  value: unknown,
  expectedLimit: number,
  expectedOffset: number,
): TaskQueuePage {
  if (!isRecord(value)
    || value.limit !== expectedLimit
    || value.offset !== expectedOffset
    || !Array.isArray(value.items)
    || value.items.length > expectedLimit) {
    throw invalidTaskQueueResponse();
  }
  const items = value.items.map(parseTaskQueueItem);
  const ids = new Set<string>();
  for (const item of items) {
    if (ids.has(item.task_id)) throw invalidTaskQueueResponse();
    ids.add(item.task_id);
  }
  return { items, limit: expectedLimit, offset: expectedOffset };
}

export function parseTaskQueueEventsPage(
  value: unknown,
  expectedTaskId: string,
): TaskQueueEventsPage {
  if (!isRecord(value) || !Array.isArray(value.items) || value.items.length > TASK_QUEUE_EVENT_LIMIT) {
    throw invalidTaskQueueResponse();
  }
  let previousEventId = 0;
  const items = value.items.map((raw): TaskQueueEvent => {
    if (!isRecord(raw)
      || !Number.isSafeInteger(raw.event_id)
      || (raw.event_id as number) <= previousEventId
      || raw.task_id !== expectedTaskId
      || !(raw.from_status === null || isTaskQueueStatus(raw.from_status))
      || !isTaskQueueStatus(raw.to_status)
      || !validTimestamp(raw.occurred_at)) {
      throw invalidTaskQueueResponse();
    }
    previousEventId = raw.event_id as number;
    return {
      event_id: raw.event_id as number,
      task_id: expectedTaskId,
      from_status: raw.from_status,
      to_status: raw.to_status,
      occurred_at: raw.occurred_at,
    };
  });
  return { items };
}

export function canCancelTask(status: TaskQueueStatus): boolean {
  return status === "pending";
}

export function canRetryTask(status: TaskQueueStatus): boolean {
  return status === "failed";
}

export function filterTaskQueueItems(
  items: readonly TaskQueueItem[],
  filter: TaskQueueFilter,
): TaskQueueItem[] {
  return filter === "all" ? [...items] : items.filter(item => item.status === filter);
}

export function hasNextTaskQueuePage(page: TaskQueuePage): boolean {
  return page.items.length === page.limit && page.offset + page.limit <= TASK_QUEUE_MAX_OFFSET;
}

export function hasNextTaskQueueEventPage(eventCount: number, offset: number): boolean {
  return eventCount === TASK_QUEUE_EVENT_LIMIT && offset + TASK_QUEUE_EVENT_LIMIT <= TASK_QUEUE_MAX_OFFSET;
}

export function taskQueueErrorKind(error: unknown):
  | "session-expired"
  | "core-unavailable"
  | "busy"
  | "conflict"
  | "outcome-unknown"
  | "unknown" {
  const message = typeof error === "string"
    ? error
    : error instanceof Error
      ? error.message
      : String(error ?? "");
  if (message.includes("owner_session_expired") || message.includes("task_queue_access_denied")) return "session-expired";
  if (message.includes("core_unavailable")) return "core-unavailable";
  if (message.includes("task_queue_busy") || message.includes("temporarily unavailable")) return "busy";
  if (message.includes("task_outcome_unknown")) return "outcome-unknown";
  if (message.includes("task_conflict") || message.includes("task_not_found")) return "conflict";
  return "unknown";
}

export function taskQueueErrorLabel(kind: ReturnType<typeof taskQueueErrorKind>): string {
  switch (kind) {
    case "session-expired": return "Сессия владельца недействительна или доступ отозван. Войдите снова.";
    case "core-unavailable": return "Core Lite недоступно. Очередь не обновлена.";
    case "busy": return "Core Lite занято или временно недоступно. Повторите позже.";
    case "conflict": return "Действие не выполнено. Проверьте текущий статус задачи и доступность этой операции.";
    case "outcome-unknown": return "Результат операции не подтверждён. Состояние обновлено; не повторяйте действие автоматически.";
    default: return "Не удалось получить данные очереди задач.";
  }
}

export function taskQueueStatusLabel(status: TaskQueueStatus): string {
  switch (status) {
    case "pending": return "Ожидает";
    case "running": return "Выполняется";
    case "completed": return "Завершена";
    case "failed": return "Ошибка";
    case "cancel_requested": return "Отмена запрошена";
    case "cancelled": return "Отменена";
    default: return "Неизвестный статус";
  }
}
