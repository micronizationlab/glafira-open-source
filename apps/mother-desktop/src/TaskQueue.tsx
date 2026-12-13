import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  canCancelTask,
  canRetryTask,
  filterTaskQueueItems,
  hasNextTaskQueuePage,
  hasNextTaskQueueEventPage,
  parseTaskQueueEventsPage,
  parseTaskQueueItem,
  parseTaskQueuePage,
  TASK_QUEUE_EVENT_LIMIT,
  TASK_QUEUE_MAX_OFFSET,
  TASK_QUEUE_PAGE_SIZE,
  taskQueueErrorKind,
  taskQueueErrorLabel,
  taskQueueStatusLabel,
  type TaskQueueEventsPage,
  type TaskQueueFilter,
  type TaskQueueItem,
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

export function TaskQueueScreen({ invoke, coreStatus, onSessionExpired }: TaskQueueProps) {
  const [items, setItems] = useState<TaskQueueItem[]>([]);
  const [offset, setOffset] = useState(0);
  const [hasNext, setHasNext] = useState(false);
  const [filter, setFilter] = useState<TaskQueueFilter>("all");
  const [selected, setSelected] = useState<TaskQueueItem | null>(null);
  const [events, setEvents] = useState<TaskQueueEventsPage["items"]>([]);
  const [eventOffset, setEventOffset] = useState(0);
  const [eventsHasNext, setEventsHasNext] = useState(false);
  const [detailError, setDetailError] = useState("");
  const [loading, setLoading] = useState(false);
  const [eventsLoading, setEventsLoading] = useState(false);
  const [busyTaskId, setBusyTaskId] = useState<string | null>(null);
  const [message, setMessage] = useState("");
  const [actionMessage, setActionMessage] = useState("");
  const [errorKind, setErrorKind] = useState<ReturnType<typeof taskQueueErrorKind> | null>(null);
  const [refreshKey, setRefreshKey] = useState(0);
  const pageRequestId = useRef(0);
  const detailRequestId = useRef(0);
  const actionInFlight = useRef(false);

  const handleError = useCallback((error: unknown) => {
    const kind = taskQueueErrorKind(error);
    setErrorKind(kind);
    setMessage(taskQueueErrorLabel(kind));
    if (kind === "session-expired") onSessionExpired();
  }, [onSessionExpired]);

  const loadPage = useCallback(async () => {
    const requestId = ++pageRequestId.current;
    detailRequestId.current += 1;
    setSelected(null);
    setEvents([]);
    setEventsLoading(false);
    setDetailError("");
    setEventsHasNext(false);
    setEventOffset(0);
    if (coreStatus !== "ready") {
      setActionMessage("");
      setLoading(false);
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
      const rawPage = await invoke<unknown>("owner_task_queue_list", {
        limit: TASK_QUEUE_PAGE_SIZE,
        offset,
      });
      const page = parseTaskQueuePage(rawPage, TASK_QUEUE_PAGE_SIZE, offset);
      if (requestId !== pageRequestId.current) return;
      setItems(page.items);
      setHasNext(hasNextTaskQueuePage(page));
    } catch (error) {
      if (requestId !== pageRequestId.current) return;
      setItems([]);
      setHasNext(false);
      handleError(error);
    } finally {
      if (requestId === pageRequestId.current) setLoading(false);
    }
  }, [coreStatus, handleError, invoke, offset]);

  useEffect(() => {
    void loadPage();
  }, [loadPage, refreshKey]);

  const loadEvents = useCallback(async (task: TaskQueueItem, nextOffset = 0) => {
    const requestId = ++detailRequestId.current;
    setSelected(task);
    setEvents([]);
    setEventOffset(nextOffset);
    setEventsHasNext(false);
    setDetailError("");
    setEventsLoading(true);
    setMessage("");
    setErrorKind(null);
    try {
      const [rawDetail, rawEvents] = await Promise.all([
        invoke<unknown>("owner_task_queue_get", { taskId: task.task_id }),
        invoke<unknown>("owner_task_queue_events", {
          taskId: task.task_id,
          limit: TASK_QUEUE_EVENT_LIMIT,
          offset: nextOffset,
        }),
      ]);
      const detail = parseTaskQueueItem(rawDetail);
      const page = parseTaskQueueEventsPage(rawEvents, task.task_id);
      if (requestId !== detailRequestId.current) return;
      setSelected(detail);
      setEvents(page.items);
      setEventsHasNext(hasNextTaskQueueEventPage(page.items.length, nextOffset));
    } catch (error) {
      if (requestId !== detailRequestId.current) return;
      setEvents([]);
      setEventsHasNext(false);
      const kind = taskQueueErrorKind(error);
      setDetailError(taskQueueErrorLabel(kind));
      handleError(error);
      if (kind === "conflict" || kind === "core-unavailable") {
        setActionMessage(taskQueueErrorLabel(kind));
        setSelected(null);
        setRefreshKey(value => value + 1);
      }
    } finally {
      if (requestId === detailRequestId.current) setEventsLoading(false);
    }
  }, [handleError, invoke]);

  const performTransition = async (task: TaskQueueItem, action: "cancel" | "retry") => {
    if (busyTaskId !== null || actionInFlight.current) return;
    if (action === "cancel" && !canCancelTask(task.status)) return;
    if (action === "retry" && !canRetryTask(task.status)) return;
    actionInFlight.current = true;
    setBusyTaskId(task.task_id);
    setMessage("");
    setActionMessage("");
    setErrorKind(null);
    try {
      const command = action === "cancel" ? "owner_task_queue_cancel" : "owner_task_queue_retry";
      const rawUpdated = await invoke<unknown>(command, { taskId: task.task_id });
      try {
        parseTaskQueueItem(rawUpdated);
      } catch {
        throw new Error("task_outcome_unknown: Core Lite returned invalid task metadata");
      }
      detailRequestId.current += 1;
      setSelected(null);
      setEvents([]);
      setEventsLoading(false);
      setDetailError("");
      setEventsHasNext(false);
      setEventOffset(0);
      setOffset(0);
      setActionMessage(
        action === "cancel" ? "Отмена задачи подтверждена." : "Задача возвращена в очередь.",
      );
      setRefreshKey(value => value + 1);
    } catch (error) {
      const kind = taskQueueErrorKind(error);
      setActionMessage(taskQueueErrorLabel(kind));
      handleError(error);
      if (kind === "core-unavailable") {
        setItems([]);
        setHasNext(false);
        detailRequestId.current += 1;
        setSelected(null);
        setEvents([]);
        setEventsLoading(false);
        setDetailError("");
        setEventsHasNext(false);
        setEventOffset(0);
      } else if (kind === "conflict" || kind === "busy" || kind === "outcome-unknown") {
        detailRequestId.current += 1;
        setSelected(null);
        setEvents([]);
        setEventsLoading(false);
        setDetailError("");
        setEventsHasNext(false);
        setEventOffset(0);
        setRefreshKey(value => value + 1);
      }
    } finally {
      actionInFlight.current = false;
      setBusyTaskId(null);
    }
  };

  const visibleItems = useMemo(
    () => filterTaskQueueItems(items, filter),
    [items, filter],
  );

  const changeFilter = (nextFilter: TaskQueueFilter) => {
    setFilter(nextFilter);
    setOffset(0);
    detailRequestId.current += 1;
    setSelected(null);
    setEvents([]);
    setEventsLoading(false);
    setDetailError("");
    setEventsHasNext(false);
    setEventOffset(0);
    setActionMessage("");
  };

  const changeOffset = (nextOffset: number) => {
    setOffset(nextOffset);
    detailRequestId.current += 1;
    setSelected(null);
    setEvents([]);
    setEventsLoading(false);
    setDetailError("");
    setEventsHasNext(false);
    setEventOffset(0);
    setActionMessage("");
  };

  return (
    <section className="task-queue" aria-label="Очередь локальных задач">
      <article className="panel">
        <div className="panel-eyebrow">CORE LITE · OWNER ONLY · LOCAL QUEUE</div>
        <div className="task-queue-heading">
          <div>
            <h2>Очередь задач</h2>
            <p>Локальные задания Core Lite. Этот экран показывает состояние очереди и не запускает задачи.</p>
          </div>
          <button
            className="logout-button"
            type="button"
            onClick={() => {
              setActionMessage("");
              setRefreshKey(value => value + 1);
            }}
            disabled={loading || coreStatus !== "ready"}
          >
            Обновить
          </button>
        </div>

        <div className="task-queue-toolbar">
          <label>
            Статус
            <select
              value={filter}
              onChange={event => changeFilter(event.target.value as TaskQueueFilter)}
              disabled={loading}
            >
              <option value="all">Все</option>
              <option value="pending">Ожидают</option>
              <option value="running">Выполняются</option>
              <option value="completed">Завершены</option>
              <option value="failed">С ошибкой</option>
              <option value="cancel_requested">Отмена запрошена</option>
              <option value="cancelled">Отменены</option>
            </select>
          </label>
          <span className="task-queue-count">На странице: {visibleItems.length}</span>
          <span className="task-queue-filter-note">Фильтр применяется к загруженной странице.</span>
        </div>

        {message && (
          <p className="task-queue-message task-queue-error" role="status">
            {message}
          </p>
        )}
        {actionMessage && (
          <p className="task-queue-message" role="status">
            {actionMessage}
          </p>
        )}

        {loading ? (
          <p className="task-queue-empty" role="status">Загрузка очереди…</p>
        ) : errorKind !== null && items.length === 0 ? (
          <p className="task-queue-empty" role="status">Данные очереди сейчас недоступны.</p>
        ) : visibleItems.length === 0 ? (
          <p className="task-queue-empty" role="status">
            {items.length === 0
              ? offset === 0 ? "Очередь пока пуста." : "На этой странице нет задач."
              : "На этой странице нет задач с выбранным статусом."}
          </p>
        ) : (
          <div className="task-queue-list">
            {visibleItems.map(task => (
              <div className="task-queue-row" key={task.task_id}>
                <button
                  className="task-queue-item"
                  type="button"
                  onClick={() => void loadEvents(task)}
                  aria-pressed={selected?.task_id === task.task_id}
                >
                  <strong>{task.task_type}</strong>
                  <code>{task.task_id}</code>
                  <span>{taskQueueStatusLabel(task.status)} · попыток: {task.attempt_count}</span>
                  {task.failure_code && <span>Код ошибки: {task.failure_code}</span>}
                  <small>Создана: {formatTimestamp(task.created_at)} · Обновлена: {formatTimestamp(task.updated_at)}</small>
                </button>
                <div className="task-queue-row-actions">
                  {canCancelTask(task.status) && (
                    <button
                      className="bridge-danger-button"
                      type="button"
                      disabled={busyTaskId !== null}
                      onClick={() => void performTransition(task, "cancel")}
                    >
                      {busyTaskId === task.task_id ? "Отмена…" : "Отменить"}
                    </button>
                  )}
                  {canRetryTask(task.status) && (
                    <button
                      className="bridge-secondary-button"
                      type="button"
                      disabled={busyTaskId !== null}
                      onClick={() => void performTransition(task, "retry")}
                    >
                      {busyTaskId === task.task_id ? "Повтор…" : "Повторить"}
                    </button>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}

        <div className="task-queue-pagination">
          <button
            className="bridge-secondary-button"
            type="button"
            disabled={loading || offset === 0}
            onClick={() => changeOffset(Math.max(0, offset - TASK_QUEUE_PAGE_SIZE))}
          >
            Назад
          </button>
          <span>
            {items.length === 0 ? "Нет записей" : "Записи " + (offset + 1) + "–" + (offset + items.length)}
          </span>
          <button
            className="bridge-secondary-button"
            type="button"
            disabled={loading || !hasNext}
            onClick={() => changeOffset(offset + TASK_QUEUE_PAGE_SIZE)}
          >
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
              <code>{selected.task_id}</code>
              <p>
                {taskQueueStatusLabel(selected.status)} · попыток: {selected.attempt_count}
                {selected.failure_code ? " · код: " + selected.failure_code : ""}
              </p>
              <small>
                Создана: {formatTimestamp(selected.created_at)} · Обновлена: {formatTimestamp(selected.updated_at)}
              </small>
            </div>
            <button
              className="logout-button"
              type="button"
              onClick={() => {
                detailRequestId.current += 1;
                setSelected(null);
                setEvents([]);
                setEventsLoading(false);
                setDetailError("");
                setEventsHasNext(false);
                setEventOffset(0);
              }}
            >
              Закрыть
            </button>
          </div>
          {eventsLoading ? (
            <p role="status">Загрузка истории…</p>
          ) : detailError ? (
            <p className="task-queue-message task-queue-error" role="status">{detailError}</p>
          ) : events.length === 0 ? (
            <p className="task-queue-empty">История состояний пока пуста.</p>
          ) : (
            <>
              <ol className="task-queue-events">
                {events.map(event => (
                  <li key={event.event_id}>
                    <strong>
                      {event.from_status ? taskQueueStatusLabel(event.from_status) + " → " : ""}
                      {taskQueueStatusLabel(event.to_status)}
                    </strong>
                    <span>{formatTimestamp(event.occurred_at)}</span>
                  </li>
                ))}
              </ol>
              <div className="task-queue-pagination">
                <button
                  className="bridge-secondary-button"
                  type="button"
                  disabled={eventsLoading || eventOffset === 0}
                  onClick={() => void loadEvents(selected, Math.max(0, eventOffset - TASK_QUEUE_EVENT_LIMIT))}
                >
                  Старее
                </button>
                <span>
                  История: {eventOffset + 1}–{eventOffset + events.length}
                  {eventsHasNext ? " · есть следующие события" : ""}
                </span>
                <button
                  className="bridge-secondary-button"
                  type="button"
                  disabled={eventsLoading || !eventsHasNext}
                  onClick={() => void loadEvents(selected, eventOffset + TASK_QUEUE_EVENT_LIMIT)}
                >
                  Новее
                </button>
              </div>
              {eventOffset + events.length > TASK_QUEUE_MAX_OFFSET && (
                <p className="task-queue-safe-note">API ограничивает просмотр первыми 1100 событиями; при более длинной истории последующие события недоступны.</p>
              )}
            </>
          )}
          <p className="task-queue-safe-note">
            Содержимое задания, ключи идемпотентности, идентификаторы работников и данные аренды здесь не отображаются.
          </p>
        </article>
      )}
    </section>
  );
}
