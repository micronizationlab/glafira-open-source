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

export function taskQueueErrorKind(error: unknown):
  | "session-expired"
  | "core-unavailable"
  | "busy"
  | "conflict"
  | "unknown" {
  const message = typeof error === "string"
    ? error
    : error instanceof Error
      ? error.message
      : String(error ?? "");
  if (message.includes("owner_session_expired")) return "session-expired";
  if (message.includes("core_unavailable")) return "core-unavailable";
  if (message.includes("task_queue_busy") || message.includes("temporarily unavailable")) return "busy";
  if (message.includes("task_conflict") || message.includes("task_outcome_unknown")) return "conflict";
  return "unknown";
}

export function taskQueueErrorLabel(kind: ReturnType<typeof taskQueueErrorKind>): string {
  switch (kind) {
    case "session-expired": return "Сессия владельца истекла. Войдите снова.";
    case "core-unavailable": return "Core Lite недоступно. Очередь не обновлена.";
    case "busy": return "Core Lite занято или временно недоступно. Повторите позже.";
    case "conflict": return "Состояние задачи изменилось. Обновите очередь перед повтором действия.";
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
  }
}
