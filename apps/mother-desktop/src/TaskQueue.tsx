import { useCallback, useEffect, useMemo, useState } from "react";
import {
  canCancelTask,
  canRetryTask,
  filterTaskQueueItems,
  hasNextTaskQueuePage,
  TASK_QUEUE_EVENT_LIMIT,
  TASK_QUEUE_PAGE_SIZE,
  taskQueueErrorKind,
  taskQueueErrorLabel,
  taskQueueStatusLabel,
  type TaskQueueEventsPage,
  type TaskQueueFilter,
  type TaskQueueItem,
  type TaskQueuePage,
} from "./task-queue";

type Invoke = <T>(command: string, args?: Record<string, unknown>) => Promise<T>;

type TaskQueueProps = {
  invoke: Invoke;
  coreStatus: string;
  onSessionExpired: () => void;
};

function formatTimestamp(value: string): string {
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? "Время недоступно" : date.toLocaleString();
}

function errorMessage(error: unknown): string {
  const kind = taskQueueErrorKind(error);
  return taskQueueErrorLabel(kind);
}

export function TaskQueueScreen({ invoke, coreStatus, onSessionExpired }: TaskQueueProps) {
  const [items, setItems] = useState<TaskQueueItem[]>([]);
  const [offset, setOffset] = useState(0);
  const [hasNext, setHasNext] = useState(false);
  const [filter, setFilter] = useState<TaskQueueFilter>("all");
  const [selected, setSelected] = useState<TaskQueueItem | null>(null);
  const [events, setEvents] = useState<TaskQueueEventsPage["items"]>([]);
  const [loading, setLoading] = useState(false);
  const [eventsLoading, setEventsLoading] = useState(false);
  const [busyTaskId, setBusyTaskId] = useState<string | null>(null);
  const [message, setMessage] = useState("");
  const [errorKind, setErrorKind] = useState<ReturnType<typeof taskQueueErrorKind> | null>(null);
  const [refreshKey, setRefreshKey] = useState(0);

  const handleError = useCallback((error: unknown) => {
    const kind = taskQueueErrorKind(error);
    setErrorKind(kind);
    setMessage(errorMessage(error));
    if (kind === "session-expired") onSessionExpired();
  }, [onSessionExpired]);

  const loadPage = useCallback(async () => {
    if (coreStatus !== "ready") {
      setItems([]);
      setHasNext(false);
      setMessage("Core Lite недоступно. Очередь не обновлена.");
      setErrorKind("core-unavailable");
      return;
    }
    setLoading(true);
    setMessage("");
    setErrorKind(null);
    try {
      const page = await invoke<TaskQueuePage>("owner_task_queue_list", {
        limit: TASK_QUEUE_PAGE_SIZE,
        offset,
      });
      if (!page || !Array.isArray(page.items) || page.limit !== TASK_QUEUE_PAGE_SIZE || page.offset !== offset) {
        throw new Error("Invalid task queue page");
      }
      setItems(page.items);
      setHasNext(hasNextTaskQueuePage(page));
      setSelected(current => current ? page.items.find(item => item.task_id === current.task_id) ?? null : null);
    } catch (error) {
      handleError(error);
    } finally {
      setLoading(false);
    }
  }, [coreStatus, handleError, invoke, offset]);

  useEffect(() => {
    void loadPage();
  }, [loadPage, refreshKey]);

  const loadEvents = useCallback(async (task: TaskQueueItem) => {
    setSelected(task);
    setEvents([]);
    setEventsLoading(true);
    setMessage("");
    setErrorKind(null);
    try {
      const page = await invoke<TaskQueueEventsPage>("owner_task_queue_events", {
        taskId: task.task_id,
        limit: TASK_QUEUE_EVENT_LIMIT,
        offset: 0,
      });
      if (!page || !Array.isArray(page.items) || page.items.length > TASK_QUEUE_EVENT_LIMIT) {
        throw new Error("Invalid task state event page");
      }
      setEvents(page.items);
    } catch (error) {
      handleError(error);
    } finally {
      setEventsLoading(false);
    }
  }, [handleError, invoke]);

  const performTransition = async (task: TaskQueueItem, action: "cancel" | "retry") => {
    if (busyTaskId !== null) return;
    if (action === "cancel" && !canCancelTask(task.status)) return;
    if (action === "retry" && !canRetryTask(task.status)) return;
    setBusyTaskId(task.task_id);
    setMessage("");
    setErrorKind(null);
    try {
      await invoke<unknown>(action === "cancel" ? "owner_task_queue_cancel" : "owner_task_queue_retry", {
        taskId: task.task_id,
      });
      setSelected(null);
      setEvents([]);
      setOffset(0);
      setRefreshKey(value => value + 1);
      setMessage(action === "cancel" ? "Отмена задачи подтверждена." : "Задача возвращена в очередь.");
    } catch (error) {
      handleError(error);
      const kind = taskQueueErrorKind(error);
      if (kind === "conflict" || kind === "busy") setRefreshKey(value => value + 1);
    } finally {
      setBusyTaskId(null);
    }
  };

  const visibleItems = useMemo(() => filterTaskQueueItems(items, filter), [items, filter]);

  return (
    <section className="task-queue" aria-label="Очередь локальных задач">
      <article className="panel">
        <div className="panel-eyebrow">CORE LITE · OWNER ONLY · LOCAL QUEUE</div>
        <div className="task-queue-heading">
          <div>
            <h2>Очередь задач</h2>
            <p>Локальные задания Core Lite. Этот экран показывает состояние очереди и не запускает задачи.</p>
          </div>
          <button className="logout-button" type="button" onClick={() => setRefreshKey(value => value + 1)} disabled={loading || coreStatus !== "ready"}>
            Обновить
          </button>
        </div>

        <div className="task-queue-toolbar">
          <label>
            Статус
            <select value={filter} onChange={event => setFilter(event.target.value as TaskQueueFilter)}>
              <option value="all">Все</option>
              <option value="pending">Ожидают</option>
              <option value="running">Выполняются</option>
              <option value="completed">Завершены</option>
              <option value="failed">С ошибкой</option>
              <option value="cancel_requested">Отмена запрошена</option>
              <option value="cancelled">Отменены</option>
            </select>
          </label>
          <span className="task-queue-count">Показано: {visibleItems.length}</span>
        </div>

        {message && (
          <p className={errorKind ? "task-queue-message task-queue-error" : "task-queue-message"} role="status">
            {message}
          </p>
        )}

        {loading ? (
          <p className="task-queue-empty" role="status">Загрузка очереди…</p>
        ) : errorKind === "core-unavailable" || errorKind === "session-expired" ? (
          <p className="task-queue-empty" role="status">{message}</p>
        ) : visibleItems.length === 0 ? (
          <p className="task-queue-empty" role="status">
            {items.length === 0 ? "Очередь пока пуста." : "На этой странице нет задач с выбранным статусом."}
          </p>
        ) : (
          <div className="task-queue-list">
            {visibleItems.map(task => (
              <div className="task-queue-row" key={task.task_id}>
                <button className="task-queue-item" type="button" onClick={() => void loadEvents(task)}>
                  <strong>{task.task_type}</strong>
                  <span>{taskQueueStatusLabel(task.status)} · попыток: {task.attempt_count}</span>
                  {task.failure_code && <span>Код ошибки: {task.failure_code}</span>}
                  <small>Создана: {formatTimestamp(task.created_at)} · Обновлена: {formatTimestamp(task.updated_at)}</small>
                </button>
                <div className="task-queue-row-actions">
                  {canCancelTask(task.status) && (
                    <button className="bridge-danger-button" type="button" disabled={busyTaskId !== null} onClick={() => void performTransition(task, "cancel")}>
                      Отменить
                    </button>
                  )}
                  {canRetryTask(task.status) && (
                    <button className="bridge-secondary-button" type="button" disabled={busyTaskId !== null} onClick={() => void performTransition(task, "retry")}>
                      Повторить
                    </button>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}

        <div className="task-queue-pagination">
          <button className="bridge-secondary-button" type="button" disabled={loading || offset === 0} onClick={() => setOffset(value => Math.max(0, value - TASK_QUEUE_PAGE_SIZE))}>
            Назад
          </button>
          <span>Записи {offset + 1}–{offset + items.length}</span>
          <button className="bridge-secondary-button" type="button" disabled={loading || !hasNext} onClick={() => setOffset(value => value + TASK_QUEUE_PAGE_SIZE)}>
            Далее
          </button>
        </div>
      </article>

      {selected && (
        <article className="panel task-queue-detail">
          <div className="task-queue-heading">
            <div>
              <div className="panel-eyebrow">ИСТОРИЯ СОСТОЯНИЙ</div>
              <h3>{selected.task_type}</h3>
              <p>{taskQueueStatusLabel(selected.status)} · попыток: {selected.attempt_count}</p>
            </div>
            <button className="logout-button" type="button" onClick={() => { setSelected(null); setEvents([]); }}>
              Закрыть
            </button>
          </div>
          {eventsLoading ? (
            <p role="status">Загрузка истории…</p>
          ) : events.length === 0 ? (
            <p className="task-queue-empty">История состояний пока пуста.</p>
          ) : (
            <ol className="task-queue-events">
              {events.map(event => (
                <li key={event.event_id}>
                  <strong>{event.from_status ? taskQueueStatusLabel(event.from_status) + " → " : ""}{taskQueueStatusLabel(event.to_status)}</strong>
                  <span>{formatTimestamp(event.occurred_at)}</span>
                </li>
              ))}
            </ol>
          )}
          <p className="task-queue-safe-note">Содержимое задания, ключи идемпотентности, идентификаторы работников и данные аренды здесь не отображаются.</p>
        </article>
      )}
    </section>
  );
}
