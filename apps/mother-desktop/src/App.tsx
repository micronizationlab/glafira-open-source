import { type FormEvent, useCallback, useEffect, useRef, useState } from "react";
import { invoke } from "@tauri-apps/api/core";
import { check } from "@tauri-apps/plugin-updater";
import { DevicePairingScreen } from "./DevicePairing";
import { AssistantChat } from "./AssistantChat";
import { TaskQueueScreen } from "./TaskQueue";
import { OwnerMemoryScreen } from "./OwnerMemory";
import { DeviceManagementScreen } from "./DeviceManagement";
import { BridgeSettingsScreen } from "./BridgeSettings";
import { ModelRouterSettingsScreen } from "./ModelRouterSettings";
import { parseSharedReadPage, SHARED_READ_PAGE_SIZE, type SharedReadItem } from "./shared-read";
import {
  getModuleGroups,
  getProductName,
  resolveProductVariant,
  type NavigationModule,
} from "./product";
import {
  isOwnerRecoveryOutcomeUnknown,
  ownerAuthErrorMessage,
  ownerAuthModeAfterLogout,
  submitOwnerLogin,
  resolveOwnerAuthMode,
  validateOwnerPassword,
  type OwnerAuthMode,
} from "./auth";

const productVariant = resolveProductVariant(import.meta.env.VITE_GLAFIRA_PRODUCT_VARIANT);
const productName = getProductName(productVariant);
const moduleGroups = getModuleGroups(productVariant);
const visibleNavigationPageIds = new Set(
  [...moduleGroups.common, ...moduleGroups.server].map((item) => item.id),
);

function FlowerMark() {
  return (
    <svg className="flower-mark" viewBox="0 0 40 40" role="img" aria-label="GLAFIRA">
      <g fill="#27b875">
        <ellipse cx="20" cy="10" rx="6.2" ry="9" />
        <ellipse cx="29.5" cy="16.5" rx="6.2" ry="9" transform="rotate(72 29.5 16.5)" />
        <ellipse cx="25.8" cy="28" rx="6.2" ry="9" transform="rotate(144 25.8 28)" />
        <ellipse cx="14.2" cy="28" rx="6.2" ry="9" transform="rotate(216 14.2 28)" />
        <ellipse cx="10.5" cy="16.5" rx="6.2" ry="9" transform="rotate(288 10.5 16.5)" />
      </g>
      <circle cx="20" cy="20" r="4.4" fill="#f7fff9" />
    </svg>
  );
}

function NavigationGroup({
  title,
  modules,
  activePage,
  onSelect,
}: {
  title: string;
  modules: readonly NavigationModule[];
  activePage: string;
  onSelect: (id: string) => void;
}) {
  if (modules.length === 0) return null;
  return (
    <div className="navigation-group">
      <div className="navigation-group-label">{title}</div>
      <nav className="navigation" aria-label={title}>
        {modules.map((item) => (
          <button
            key={item.id}
            className={activePage === item.id ? "nav-item active" : "nav-item"}
            onClick={() => onSelect(item.id)}
            aria-current={activePage === item.id ? "page" : undefined}
          >
            <span className="nav-icon" aria-hidden="true">{item.icon}</span>
            {item.label}
          </button>
        ))}
      </nav>
    </div>
  );
}

function StatusDot({ ready = false, warning = false }: { ready?: boolean; warning?: boolean }) {
  const className = ready ? "status-ready" : warning ? "status-warning" : "status-muted";
  return <span className={`status-dot ${className}`} aria-hidden="true" />;
}

function coreStatusLabel(status: string): string {
  if (status === "ready") return "Core Lite готов";
  if (status === "starting" || status === "checking") return "Core Lite запускается";
  if (status === "stopped" || status.startsWith("stopped:")) return "Core Lite остановлено";
  if (status.startsWith("degraded:")) return "Core Lite работает, API не готово";
  return "Core Lite недоступно";
}

function coreStatusDiagnostic(status: string): string {
  const separator = status.indexOf(":");
  return separator >= 0 ? status.slice(separator + 1).trim() : "";
}

function isPendingOwnerLogoutCleanup(error: unknown): boolean {
  const message = typeof error === "string" ? error : error instanceof Error ? error.message : "";
  return message.startsWith("owner_logout_pending:");
}

function ServerOverview({ coreStatus }: { coreStatus: string }) {
  const coreReady = coreStatus === "ready";
  const coreWarning = coreStatus.startsWith("degraded:") || coreStatus.startsWith("stopped:");
  const diagnostic = coreStatusDiagnostic(coreStatus);
  const coreLabel = coreStatusLabel(coreStatus);
  return (
    <section className="server-dashboard" aria-label="Обзор GLAFIRA Server Desktop">
      <article className="panel welcome-panel server-welcome">
        <div className="panel-eyebrow">ЕДИНОЕ РАБОЧЕЕ ПРОСТРАНСТВО И УПРАВЛЕНИЕ СЕРВЕРОМ</div>
        <h2>Ваша GLAFIRA — в одном окне</h2>
        <p>
          Windows Desktop запускает локальное Python Core Lite и хранит общую базу Stage 1.
          Подключение Android по защищённому Bridge — следующий шаг интеграции.
        </p>
        <div className="notice-row">
          <StatusDot ready={coreReady} warning={coreWarning} />
          <div>
            <strong>{coreLabel}</strong>
            <span>
              {coreReady
                ? "Python Core Lite работает на этом компьютере. Android Bridge ещё не подключён."
                : diagnostic || (coreWarning
                  ? "Процесс Core Lite запущен, но проверка готовности API не пройдена."
                  : "Оболочка Desktop доступна, но локальное ядро не подтвердило готовность.")}
            </span>
          </div>
        </div>
      </article>

      <article className="panel service-card">
        <div className="service-card-heading"><span className="panel-icon">✿</span><div><h3>Mother Core</h3><span>Полная серверная платформа Stage 2</span></div></div>
        <div className="service-card-state"><StatusDot /><strong>Отложено до Stage 2</strong></div>
        <p>На первом этапе общую логику выполняет локальный Python Core Lite.</p>
      </article>

      <article className="panel service-card">
        <div className="service-card-heading"><span className="panel-icon">✳</span><div><h3>Языковые модели</h3><span>Model Router · Stage 1</span></div></div>
        <div className="service-card-state"><StatusDot /><strong>Работа без LLM поддерживается</strong></div>
        <p>Core Lite работает без языковой модели. Локальный inference — необязательная функция и по умолчанию не настроен.</p>
      </article>

      <article className="panel service-card">
        <div className="service-card-heading"><span className="panel-icon">▣</span><div><h3>Контейнеры и рабочие области</h3><span>Изолированное выполнение ботов</span></div></div>
        <div className="service-card-state"><StatusDot /><strong>Нет данных</strong></div>
        <p>Количество контейнеров и состояние рабочих областей не имитируются.</p>
      </article>

      <article className="panel service-card">
        <div className="service-card-heading"><span className="panel-icon">▰</span><div><h3>Хранилище</h3><span>Память и данные GLAFIRA</span></div></div>
        <div className="service-card-state"><StatusDot /><strong>Не подключено</strong></div>
        <p>Объём и состояние хранилища появятся после подключения серверного API.</p>
      </article>

      <article className="panel workspace-card">
        <div className="panel-eyebrow">ОБЩИЕ ФУНКЦИИ DESKTOP</div>
        <h3>Пользовательское пространство</h3>
        <p>Диалог, проекты, память, задачи, агенты, модели и устройства используют общие модули приложения.</p>
      </article>
    </section>
  );
}

function SectionPlaceholder({ item }: { item: NavigationModule | undefined }) {
  return (
    <article className="panel section-placeholder">
      <span className="empty-symbol">{item?.icon ?? "◇"}</span>
      <h2>{item?.label ?? "Раздел"}</h2>
      <p>
        Модуль предусмотрен в архитектуре GLAFIRA, но его сервис ещё не подключён.
        Здесь не отображаются вымышленные данные и не выполняются неподтверждённые операции.
      </p>
      <div className="notice-row placeholder-notice">
        <StatusDot />
        <div>
          <strong>Модуль ещё не подключён к Core Lite API</strong>
          <span>Данные и действия появятся после реализации и проверки соответствующего API.</span>
        </div>
      </div>
    </article>
  );
}


type SharedReadDomain = "projects" | "tasks";
type SharedReadFreshness = "loading" | "current" | "stale" | "offline" | "session-expired" | "error";

function SharedReadModule({ domain, coreStatus }: { domain: SharedReadDomain; coreStatus: string }) {
  const [items, setItems] = useState<SharedReadItem[]>([]);
  const [itemsDomain, setItemsDomain] = useState<SharedReadDomain | null>(null);
  const [selected, setSelected] = useState<SharedReadItem | null>(null);
  const [freshness, setFreshness] = useState<SharedReadFreshness>("loading");
  const [message, setMessage] = useState("");
  const [refreshKey, setRefreshKey] = useState(0);
  const [pageLoading, setPageLoading] = useState(false);
  const [currentCursor, setCurrentCursor] = useState<string | undefined>(undefined);
  const [cursorHistory, setCursorHistory] = useState<Array<string | undefined>>([]);
  const [nextCursor, setNextCursor] = useState<string | null>(null);
  const requestGeneration = useRef(0);
  const detailGeneration = useRef(0);
  const pageState = useRef<{ cursor: string | undefined; history: Array<string | undefined> }>({
    cursor: undefined,
    history: [],
  });
  const previousKey = useRef({ domain, refreshKey });
  const hasSnapshot = useRef(false);
  hasSnapshot.current = itemsDomain === domain && items.length > 0;

  const loadPage = useCallback(async (
    cursor: string | undefined,
    history: Array<string | undefined>,
  ) => {
    const generation = ++requestGeneration.current;
    detailGeneration.current += 1;
    setSelected(null);
    if (coreStatus !== "ready") {
      setPageLoading(false);
      setFreshness(hasSnapshot.current ? "stale" : "offline");
      setMessage("Core Lite недоступно. Данные не обновлены.");
      return;
    }
    setPageLoading(true);
    setMessage("");
    setFreshness(hasSnapshot.current ? "stale" : "loading");
    try {
      const page = parseSharedReadPage(
        await invoke<unknown>("owner_shared_read", {
          domain,
          aggregateId: null,
          pageLimit: SHARED_READ_PAGE_SIZE,
          cursor: cursor ?? null,
        }),
        SHARED_READ_PAGE_SIZE,
      );
      if (generation !== requestGeneration.current) return;
      setItems(page.items);
      setItemsDomain(domain);
      setCurrentCursor(cursor);
      setCursorHistory(history);
      setNextCursor(page.next_cursor);
      pageState.current = { cursor, history };
      setFreshness("current");
      setMessage("");
    } catch (error) {
      if (generation !== requestGeneration.current) return;
      const detail = String(error);
      if (detail.includes("owner_session_expired")) {
        setFreshness("session-expired");
        setMessage("Сессия владельца истекла. Войдите снова.");
      } else if (hasSnapshot.current) {
        setFreshness("stale");
        setMessage("Не удалось загрузить страницу. Показана предыдущая страница.");
      } else {
        setFreshness("error");
        setMessage("Не удалось получить страницу из Core Lite.");
      }
    } finally {
      if (generation === requestGeneration.current) setPageLoading(false);
    }
  }, [domain, coreStatus]);

  useEffect(() => {
    const reset = previousKey.current.domain !== domain
      || previousKey.current.refreshKey !== refreshKey;
    previousKey.current = { domain, refreshKey };
    if (reset) {
      pageState.current = { cursor: undefined, history: [] };
      setCurrentCursor(undefined);
      setCursorHistory([]);
      setNextCursor(null);
    }
    const page = reset ? { cursor: undefined, history: [] } : pageState.current;
    void loadPage(page.cursor, page.history);
    return () => {
      requestGeneration.current += 1;
      detailGeneration.current += 1;
    };
  }, [domain, refreshKey, coreStatus, loadPage]);

  const openDetail = async (item: SharedReadItem) => {
    const pageGeneration = requestGeneration.current;
    const generation = ++detailGeneration.current;
    try {
      const detail = await invoke<SharedReadItem>("owner_shared_read", {
        domain,
        aggregateId: item.id,
      });
      if (
        requestGeneration.current !== pageGeneration
        || detailGeneration.current !== generation
      ) return;
      setSelected(detail);
      setMessage("");
    } catch (error) {
      if (
        requestGeneration.current !== pageGeneration
        || detailGeneration.current !== generation
      ) return;
      const detail = String(error);
      if (detail.includes("owner_session_expired")) {
        setFreshness("session-expired");
        setMessage("Сессия владельца истекла. Войдите снова.");
      } else {
        setFreshness(hasSnapshot.current ? "stale" : "offline");
        setMessage("Не удалось обновить карточку из Core Lite.");
      }
    }
  };

  const goToPreviousPage = () => {
    if (pageLoading || cursorHistory.length === 0) return;
    const previousCursor = cursorHistory[cursorHistory.length - 1];
    void loadPage(previousCursor, cursorHistory.slice(0, -1));
  };

  const goToNextPage = () => {
    if (pageLoading || nextCursor === null) return;
    void loadPage(nextCursor, [...cursorHistory, currentCursor]);
  };

  const visibleItems = itemsDomain === domain ? items : [];
  const heading = domain === "projects" ? "Проекты" : "Задачи";
  const statusLabel = freshness === "current" ? "Актуальная страница Core Lite"
    : freshness === "stale" ? "Показана предыдущая страница"
    : freshness === "session-expired" ? "Сессия истекла"
    : freshness === "loading" ? "Загрузка из Core Lite" : "Core Lite недоступно";

  return (
    <section className="shared-read-module" aria-label={heading}>
      <article className="panel">
        <div className="panel-eyebrow">CORE LITE · READ ONLY</div>
        <div className="shared-read-heading">
          <h2>{heading}</h2>
          <button
            className="logout-button"
            type="button"
            onClick={() => setRefreshKey(value => value + 1)}
            disabled={pageLoading}
          >
            Обновить
          </button>
        </div>
        <div className="notice-row" role="status">
          <StatusDot ready={freshness === "current"} warning={freshness === "stale" || freshness === "session-expired" || freshness === "error"} />
          <div>
            <strong>{statusLabel}</strong>
            <span>
              {message || (freshness === "current"
                ? "Показана одна страница; переход между страницами не загружает весь архив."
                : pageLoading ? "Загружаем страницу…" : " ")}
            </span>
          </div>
        </div>
        {selected ? (
          <div className="shared-read-detail">
            <button
              className="logout-button"
              type="button"
              onClick={() => {
                detailGeneration.current += 1;
                setSelected(null);
              }}
            >
              ← К списку
            </button>
            <h3>{selected.name ?? selected.title ?? selected.id}</h3>
            {selected.description && <p>{selected.description}</p>}
            {selected.status && <p>Статус: {selected.status}</p>}
            {selected.project_id && <p>Проект: {selected.project_id}</p>}
            {selected.due_at && <p>Срок: {selected.due_at}</p>}
            <p>Версия Core: {selected.version}</p>
            {selected.labels && selected.labels.length > 0 && <p>Метки: {selected.labels.join(", ")}</p>}
          </div>
        ) : visibleItems.length > 0 ? (
          <div className="shared-read-list">
            {visibleItems.map(item => (
              <button
                className="shared-read-item"
                type="button"
                key={item.id}
                onClick={() => void openDetail(item)}
                disabled={pageLoading || coreStatus !== "ready"}
              >
                <strong>{item.name ?? item.title ?? item.id}</strong>
                <span>{item.description ?? item.status ?? item.id}</span>
                <small>Версия {item.version}</small>
              </button>
            ))}
          </div>
        ) : (
          <p className="shared-read-empty">
            {pageLoading ? "Загружаем страницу…" : "На этой странице нет доступных данных."}
          </p>
        )}
        {!selected && (
          <div className="shared-read-pagination">
            <button
              className="bridge-secondary-button"
              type="button"
              onClick={goToPreviousPage}
              disabled={pageLoading || cursorHistory.length === 0 || coreStatus !== "ready"}
            >
              Назад
            </button>
            <span>Страница {cursorHistory.length + 1} · записей: {visibleItems.length}</span>
            <button
              className="bridge-secondary-button"
              type="button"
              onClick={goToNextPage}
              disabled={pageLoading || nextCursor === null || coreStatus !== "ready"}
            >
              Далее
            </button>
          </div>
        )}
      </article>
    </section>
  );
}

function OwnerAuthScreen({
  mode,
  coreStatus,
  error,
  notice,
  pendingLogoutError,
  recoveryStatusError,
  password,
  confirmation,
  busy,
  pendingLogout,
  pendingRecovery,
  onPasswordChange,
  onConfirmationChange,
  onSubmit,
  onRetry,
  onRetryRecoveryStatus,
  onCancelRecovery,
  onRecoveryClick,
  onLoginClick,
  onLogout,
}: {
  mode: OwnerAuthMode;
  coreStatus: string;
  error: string;
  notice: string;
  pendingLogoutError: string;
  recoveryStatusError: string;
  password: string;
  confirmation: string;
  busy: boolean;
  pendingLogout: boolean;
  pendingRecovery: boolean;
  onPasswordChange: (value: string) => void;
  onConfirmationChange: (value: string) => void;
  onSubmit: (event: FormEvent<HTMLFormElement>) => void;
  onRetry: () => void;
  onRetryRecoveryStatus: () => void;
  onCancelRecovery: () => void;
  onRecoveryClick: () => void;
  onLoginClick: () => void;
  onLogout: () => void;
}) {
  const isSetup = mode === "setup";
  const isRecovery = mode === "recover";
  const isChecking = mode === "checking";
  const isUnavailable = mode === "unavailable";

  return (
    <main className="owner-auth-shell">
      <section className="owner-auth-card" aria-labelledby="owner-auth-title">
        <div className="owner-auth-brand">
          <FlowerMark />
          <div className="brand-copy">
            <strong>GLAFIRA</strong>
            <span>{productName.toUpperCase()}</span>
          </div>
        </div>

        <div className="owner-auth-status">
          <StatusDot ready={coreStatus === "ready"} warning={isUnavailable} />
          <span>{coreStatusLabel(coreStatus)}</span>
        </div>

        {notice && !isChecking && (
          <p className="owner-auth-success" role="status">{notice}</p>
        )}

        {isChecking && (
          <div className="owner-auth-message" aria-live="polite">
            <h1 id="owner-auth-title">Проверка доступа</h1>
            <p>GLAFIRA проверяет локальное ядро и состояние сессии владельца.</p>
          </div>
        )}

        {isUnavailable && (
          <div className="owner-auth-message">
            <h1 id="owner-auth-title">
              {pendingRecovery
                ? "Восстановление ожидает подтверждения"
                : pendingLogout
                  ? "Завершение сессии не подтверждено"
                  : coreStatus === "ready"
                  ? "Проверка сессии не завершена"
                  : "Core Lite недоступно"}
            </h1>
            <p>
              {pendingRecovery
                ? "Результат восстановления ещё не подтверждён. Рабочее пространство остаётся закрытым. Проверьте только квитанцию; пароль повторно не отправляется."
                : pendingLogout
                  ? "Core Lite не подтвердило отзыв предыдущей сессии. Рабочее пространство остаётся закрытым. Повторите отзыв сессии; вход будет доступен только после подтверждения."
                  : coreStatus === "ready"
                  ? "Core Lite запущено, но состояние сессии не подтверждено. Рабочее пространство остаётся закрытым. Повторите проверку."
                  : "Пока локальное ядро не подтвердит готовность, рабочие модули закрыты. Проверьте запуск GLAFIRA Core Lite и повторите проверку."}
            </p>
            {!pendingLogout && coreStatusDiagnostic(coreStatus) && (
              <p className="owner-auth-diagnostic" role="status">
                {coreStatusDiagnostic(coreStatus)}
              </p>
            )}
            {(pendingLogout || coreStatus === "ready") && (pendingLogout ? pendingLogoutError || error : error) && (
              <p className="owner-auth-error" role="alert">{pendingLogout ? pendingLogoutError || error : error}</p>
            )}
            {recoveryStatusError && (
              <p className="owner-auth-error" role="alert">{recoveryStatusError}</p>
            )}
            <button className="auth-primary-button" type="button" onClick={onRetry} disabled={busy}>
              {pendingRecovery ? "Проверить квитанцию восстановления" : pendingLogout ? "Повторить завершение сессии" : "Повторить проверку"}
            </button>
            {coreStatus === "ready" && pendingRecovery && !pendingLogout && (
              <>
                <p className="owner-auth-notice">
                  Это действие прекращает только локальное отслеживание. Запрос к Core не отменяется; после этого приложение отдельно проверит текущую сессию.
                </p>
                <button className="logout-button" type="button" onClick={onCancelRecovery} disabled={busy}>
                  Прекратить локальное отслеживание и проверить сессию
                </button>
              </>
            )}
            {pendingLogout && !pendingRecovery && (
              <button className="logout-button" type="button" onClick={onRetryRecoveryStatus} disabled={busy}>
                Проверить квитанцию восстановления
              </button>
            )}
            {coreStatus === "ready" && !pendingLogout && !pendingRecovery && (
              <button className="logout-button" type="button" onClick={onLoginClick} disabled={busy}>
                Вернуться ко входу
              </button>
            )}
            {coreStatus === "ready" && !pendingRecovery && (
              <button className="logout-button" type="button" onClick={onRecoveryClick} disabled={busy}>
                Восстановить доступ паролем владельца
              </button>
            )}
            {!pendingLogout && !pendingRecovery && coreStatus === "ready" && (
              <button className="logout-button" type="button" onClick={onLogout} disabled={busy}>
                Отозвать текущую сессию и вернуться ко входу
              </button>
            )}
          </div>
        )}

        {(mode === "setup" || mode === "login" || isRecovery) && (
          <form className="owner-auth-form" onSubmit={onSubmit} noValidate>
            <div className="owner-auth-message">
              <div className="panel-eyebrow">ЛОКАЛЬНАЯ УЧЁТНАЯ ЗАПИСЬ</div>
              <h1 id="owner-auth-title">
                {isSetup ? "Создание владельца" : isRecovery ? "Восстановление доступа" : "Вход владельца"}
              </h1>
              <p>
                {isSetup
                  ? "Это первый запуск GLAFIRA на этом компьютере. Создайте пароль владельца для защиты Core Lite."
                  : isRecovery
                    ? "Восстановление отзовёт все активные сессии GLAFIRA на всех устройствах, включая этот компьютер. После этого потребуется войти заново. Введите пароль владельца для подтверждения."
                    : "Введите пароль владельца, чтобы открыть рабочее пространство GLAFIRA."}
              </p>
            </div>

            <label className="owner-auth-label" htmlFor="owner-password">
              Пароль
            </label>
            <input
              id="owner-password"
              className="owner-auth-input"
              type="password"
              autoComplete={isSetup ? "new-password" : "current-password"}
              minLength={12}
              required
              value={password}
              onChange={(event) => onPasswordChange(event.currentTarget.value)}
              disabled={busy}
            />

            {isSetup && (
              <>
                <label className="owner-auth-label" htmlFor="owner-password-confirmation">
                  Повторите пароль
                </label>
                <input
                  id="owner-password-confirmation"
                  className="owner-auth-input"
                  type="password"
                  autoComplete="new-password"
                  minLength={12}
                      required
                  value={confirmation}
                  onChange={(event) => onConfirmationChange(event.currentTarget.value)}
                  disabled={busy}
                />
                <p className="owner-auth-hint">От 12 до 1024 символов. Пароль хранится только в памяти формы до завершения операции.</p>
              </>
            )}

            {error && <p className="owner-auth-error" role="alert">{error}</p>}

            <button className="auth-primary-button" type="submit" disabled={busy}>
              {busy
                ? "Подождите…"
                : isSetup
                  ? "Создать владельца и войти"
                  : isRecovery
                    ? "Отозвать все сессии и восстановить доступ"
                    : "Войти"}
            </button>
            {mode === "login" && (
              <button className="logout-button" type="button" onClick={onRecoveryClick} disabled={busy}>
                Восстановить доступ при заполненном лимите сессий
              </button>
            )}
            {isRecovery && (
              <>
                <p className="owner-auth-hint">
                  Отказ от отслеживания удалит локальный идентификатор операции. Если ответ Core был потерян,
                  отзыв сессий уже мог состояться и отменить его этим действием нельзя.
                </p>
                <button className="logout-button" type="button" onClick={onRecoveryClick} disabled={busy}>
                  Отказаться от отслеживания восстановления
                </button>
              </>
            )}
          </form>
        )}
      </section>
    </main>
  );
}

export default function App() {
  const [activePage, setActivePage] = useState("overview");
  const navigationRevisionRef = useRef(0);
  const savedNavigationPageRef = useRef<string | null>(null);
  const selectPage = useCallback((pageId: string) => {
    if (!visibleNavigationPageIds.has(pageId)) return;
    navigationRevisionRef.current += 1;
    savedNavigationPageRef.current = pageId;
    setActivePage(pageId);
    void invoke<void>("set_active_navigation_page", { pageId }).catch(() => {
      // Keep navigation usable when local preference persistence is unavailable.
    });
  }, []);
  const restorePreferredPage = useCallback(() => {
    setActivePage(savedNavigationPageRef.current ?? "overview");
  }, []);
  useEffect(() => {
    let mounted = true;
    const revisionAtStart = navigationRevisionRef.current;
    void invoke<string | null>("get_active_navigation_page")
      .then((pageId) => {
        if (
          mounted &&
          navigationRevisionRef.current === revisionAtStart &&
          pageId &&
          visibleNavigationPageIds.has(pageId)
        ) {
          savedNavigationPageRef.current = pageId;
          setActivePage(pageId);
        }
      })
      .catch(() => {
        // First launch or unavailable preference storage uses the default page.
      });
    return () => { mounted = false; };
  }, []);
  const [coreStatus, setCoreStatus] = useState("checking");
  const [authMode, setAuthMode] = useState<OwnerAuthMode>("checking");
  const [authRefreshKey, setAuthRefreshKey] = useState(0);
  const [password, setPassword] = useState("");
  const [confirmation, setConfirmation] = useState("");
  const [authError, setAuthError] = useState("");
  const [recoveryNotice, setRecoveryNotice] = useState("");
  const [recoveryStatusError, setRecoveryStatusError] = useState("");
  const [authBusy, setAuthBusy] = useState(false);
  const [updaterBusy, setUpdaterBusy] = useState(false);
  const [updaterMessage, setUpdaterMessage] = useState("");
  const [pendingUpdate, setPendingUpdate] = useState<Awaited<ReturnType<typeof check>>>(null);
  const [pendingLogout, setPendingLogout] = useState(false);
  const [pendingRecovery, setPendingRecovery] = useState(false);
  const [pendingLogoutError, setPendingLogoutError] = useState("");
  const authRevisionRef = useRef(0);
  const authSubmitInFlightRef = useRef(false);

  useEffect(() => {
    let active = true;
    let latestRequestId = 0;
    const refreshCoreStatus = async () => {
      const requestId = ++latestRequestId;
      try {
        const status = await invoke<string>("core_status");
        if (active && requestId === latestRequestId) setCoreStatus(status);
      } catch {
        if (active && requestId === latestRequestId) setCoreStatus("unavailable");
      }
    };
    void refreshCoreStatus();
    const timer = window.setInterval(() => void refreshCoreStatus(), 3000);
    return () => {
      active = false;
      window.clearInterval(timer);
    };
  }, [authRefreshKey]);

  useEffect(() => {
    let active = true;
    const revision = authRevisionRef.current;
    const isCurrent = () => active && revision === authRevisionRef.current;
    if (authBusy) return () => { active = false; };
    if (pendingRecovery) {
      setAuthMode("unavailable");
      return () => { active = false; };
    }
    if (pendingLogout) {
      setAuthMode("unavailable");
      return () => { active = false; };
    }
    if (coreStatus !== "ready") {
      const isStarting = coreStatus === "checking" || coreStatus === "starting";
      setAuthMode(isStarting ? "checking" : resolveOwnerAuthMode(false));
      setPassword("");
      setConfirmation("");
      if (isStarting) setAuthError("");
      return () => {
        active = false;
      };
    }

    setAuthMode("checking");
    setAuthError("");
    setRecoveryStatusError("");
    const refreshAuth = async () => {
      try {
        const ownerInitialized = await invoke<boolean>("owner_setup_status");
        if (typeof ownerInitialized !== "boolean") {
          throw new Error("Core Lite вернул некорректный статус настройки владельца.");
        }
        if (!isCurrent()) return;
        if (!ownerInitialized) {
          setAuthMode(resolveOwnerAuthMode(true, false));
          return;
        }

        // Reconcile a durable recovery receipt before interpreting the cached
        // session. This covers a Desktop restart after Core committed revocation
        // but before the renderer received the response.
        try {
          const recoveredCount = await invoke<number | null>("owner_recovery_status");
          if (
            typeof recoveredCount === "number" &&
            Number.isSafeInteger(recoveredCount) &&
            recoveredCount >= 0 &&
            isCurrent()
          ) {
            setRecoveryNotice(
              "Завершённое восстановление подтверждено после перезапуска. Отозвано активных сессий: " +
                recoveredCount +
                ".",
            );
          }
        } catch (recoveryError) {
          if (isCurrent()) {
            const message = ownerAuthErrorMessage(recoveryError);
            if (message.startsWith("owner_recovery_pending:")) {
              setPendingRecovery(true);
              setAuthMode("unavailable");
              setRecoveryStatusError("Восстановление ещё обрабатывается. Рабочее пространство закрыто; повторите проверку квитанции.");
              return;
            }
            if (message.startsWith("owner_recovery_committed_cleanup_pending:")) {
              setPendingRecovery(true);
              setAuthMode("unavailable");
              setRecoveryStatusError("Восстановление подтверждено, но локальная запись ещё не очищена. Проверьте квитанцию повторно.");
              return;
            }
            if (message === "owner_recovery_expired") {
              setRecoveryNotice("Срок квитанции предыдущего восстановления истёк. Состояние текущей сессии проверяется отдельно.");
            } else {
              setPendingRecovery(true);
              setAuthMode("unavailable");
              setRecoveryStatusError("Не удалось подтвердить результат восстановления. Рабочее пространство остаётся закрытым; повторите проверку квитанции.");
              return;
            }
          }
        }
        if (!isCurrent()) return;
        const authenticated = await invoke<boolean>("owner_session_status");
        if (typeof authenticated !== "boolean") {
          throw new Error("Core Lite вернул некорректный статус сессии.");
        }
        if (isCurrent()) {
          setRecoveryStatusError("");
          setAuthMode(resolveOwnerAuthMode(true, true, authenticated));
        }
      } catch (error) {
        if (isCurrent()) {
          setAuthMode("unavailable");
          setAuthError(
        ownerAuthErrorMessage(error).replace(/^owner_recovery_rejected:\s*/, ""),
      );
        }
      }
    };
    void refreshAuth();
    return () => {
      active = false;
    };
  }, [coreStatus, authRefreshKey, pendingLogout, pendingRecovery]);

  useEffect(() => {
    if (authMode !== "authenticated" || coreStatus !== "ready") return;
    let active = true;
    const verifySession = async () => {
      try {
        const authenticated = await invoke<boolean>("owner_session_status");
        if (typeof authenticated !== "boolean") {
          throw new Error("Core Lite вернул некорректный статус сессии.");
        }
        if (active && authenticated) setRecoveryStatusError("");
        if (active && !authenticated) {
          setAuthMode("login");
          setAuthError("Сессия завершилась или была отозвана. Войдите снова.");
          restorePreferredPage();
        }
      } catch (error) {
        if (active) {
          setAuthMode("unavailable");
          setAuthError(ownerAuthErrorMessage(error));
        }
      }
    };
    let timer: number | undefined;
    const verifyAndSchedule = async () => {
      await verifySession();
      if (active) timer = window.setTimeout(() => void verifyAndSchedule(), 3000);
    };
    void verifyAndSchedule();
    return () => {
      active = false;
      if (timer !== undefined) window.clearTimeout(timer);
    };
  }, [authMode, coreStatus]);

  const handleAuthSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (authSubmitInFlightRef.current || authBusy || !["setup", "login", "recover"].includes(authMode)) return;

    const validation = validateOwnerPassword(
      password,
      authMode === "setup" ? confirmation : undefined,
    );
    if (validation) {
      const validationMessages = {
        too_short: "Пароль должен содержать не менее 12 символов.",
        too_long: "Пароль не должен превышать 1024 символа.",
        confirmation_mismatch: "Пароли не совпадают.",
      };
      setAuthError(validationMessages[validation]);
      return;
    }

    authSubmitInFlightRef.current = true;
    const startingMode = authMode;
    const pendingLogoutAtSubmit = startingMode === "recover" && pendingLogout;
    const authRevision = ++authRevisionRef.current;
    // One ID belongs to this logical form submission. Only the automatic
    // retransmission below reuses it; a later submit creates a fresh ID.
    const recoveryAttemptBytes = startingMode === "recover"
      ? window.crypto.getRandomValues(new Uint8Array(16))
      : undefined;
    const recoveryAttemptId = recoveryAttemptBytes
      ? Array.from(recoveryAttemptBytes, (byte) => byte.toString(16).padStart(2, "0")).join("")
      : undefined;
    let setupCompleted = false;
    setAuthBusy(true);
    setAuthError("");
    setRecoveryStatusError("");
    setRecoveryNotice("");
    try {
      if (startingMode === "setup") {
        await invoke<void>("owner_setup", { password });
        setupCompleted = true;
      }
      if (startingMode === "recover") {
        const revoked = await invoke<number>("owner_recover_sessions", {
          password,
          attemptId: recoveryAttemptId,
        });
        if (!Number.isSafeInteger(revoked) || revoked < 0) {
          throw new Error("Core Lite вернул некорректное число отозванных сессий.");
        }
        if (authRevisionRef.current === authRevision) {
          try {
            const authenticated = await invoke<boolean>("owner_session_status");
            if (typeof authenticated !== "boolean") throw new Error("Core Lite вернул некорректный статус сессии.");
            setPendingRecovery(false);
            setRecoveryStatusError("");
            if (pendingLogoutAtSubmit && authenticated) {
              setPendingLogout(true);
              setPendingLogoutError("После восстановления Core Lite всё ещё сообщает об активной сессии.");
              setAuthMode("unavailable");
              setAuthError("Восстановление подтверждено, но завершение предыдущего выхода ещё не подтверждено. Рабочее пространство остаётся закрытым; повторите завершение сессии.");
              setRecoveryNotice("Отозвано активных сессий: " + revoked + ". Текущая сессия остаётся закрытой до подтверждения завершения выхода.");
            } else {
              setPendingLogout(false);
              setPendingLogoutError("");
              setAuthMode(authenticated ? "authenticated" : "login");
              if (authenticated) restorePreferredPage();
              setAuthError("");
              setRecoveryNotice("Операция восстановления подтверждена. Отозвано активных сессий: " + revoked + ".");
            }
          } catch (statusError) {
            const cleanupPending = isPendingOwnerLogoutCleanup(statusError);
            const keepLogoutPending = pendingLogoutAtSubmit || cleanupPending;
            setPendingLogout(keepLogoutPending);
            setPendingLogoutError(
              keepLogoutPending
                ? ownerAuthErrorMessage(statusError).replace(/^owner_logout_pending:\s*/, "")
                : "",
            );
            setAuthMode("unavailable");
            setAuthError(
              keepLogoutPending
                ? "Восстановление подтверждено, но завершение предыдущего выхода ещё не подтверждено. Рабочее пространство остаётся закрытым; повторите завершение сессии."
                : "Восстановление подтверждено, но Core Lite пока не позволяет проверить текущую сессию. Рабочее пространство остаётся закрытым; повторите проверку.",
            );
          }
        }
        return;
      }

      const result = await submitOwnerLogin(
        invoke,
        password,
        () => authRevisionRef.current === authRevision,
      );
      if (result.kind === "stale" || result.kind === "in_flight") return;
      if (result.kind === "accepted") {
        if (authRevisionRef.current === authRevision) {
          setPendingLogout(false);
          setPendingLogoutError("");
          setRecoveryNotice("");
          setAuthMode("authenticated");
          restorePreferredPage();
        }
        return;
      }
      if (result.kind === "confirmation_pending") {
        if (authRevisionRef.current === authRevision) {
          setAuthMode("unavailable");
          setAuthError(result.error);
        }
        return;
      }
      if (result.kind === "existing_session") {
        if (authRevisionRef.current === authRevision) {
          setAuthMode("unavailable");
          setAuthError(result.error);
        }
        return;
      }
      if (result.kind === "rejected") {
        if (authRevisionRef.current === authRevision) {
          setPendingLogout(false);
          setPendingLogoutError("");
          setAuthMode("login");
          setAuthError(
            result.action === "revoked"
              ? "Предыдущая сессия отозвана. Повторите вход с паролем."
              : result.error,
          );
        }
        return;
      }
      if (authRevisionRef.current === authRevision) {
        const message = "Не удалось подтвердить и безопасно отозвать предыдущую сессию. " + result.error;
        setPendingLogout(true);
        setPendingLogoutError(message);
        setAuthMode("unavailable");
        setAuthError(message + " Рабочее пространство остаётся закрытым; повторите проверку завершения сессии.");
      }
    } catch (error) {
      if (authRevisionRef.current !== authRevision) return;
      if (
        startingMode === "recover" &&
        ownerAuthErrorMessage(error) === "owner_recovery_expired"
      ) {
        // An expired receipt proves only that the old recovery completed; it
        // does not authenticate any later session. Keep the workspace locked.
        setPendingRecovery(false);
        setAuthMode("unavailable");
        setAuthError("");
        setRecoveryStatusError("Срок действия квитанции восстановления истёк. Состояние текущей сессии нужно проверить отдельно.");
        setRecoveryNotice(
          "Срок квитанции предыдущего восстановления истёк. Автоматическая очистка локального идентификатора выполняется по возможности. Если запись осталась, отмените отслеживание восстановления перед новой операцией. Состояние сессии проверяется отдельно.",
        );
        return;
      }
      if (
        startingMode === "recover" &&
        ownerAuthErrorMessage(error).startsWith("owner_recovery_committed_cleanup_pending:")
      ) {
        setPendingRecovery(true);
        setAuthMode("unavailable");
        setRecoveryStatusError("Восстановление уже подтверждено Core Lite, но локальная запись операции ещё не очищена. Не отправляйте пароль повторно; проверьте квитанцию.");
        return;
      }
      if (startingMode === "recover" && isOwnerRecoveryOutcomeUnknown(error)) {
        setPendingRecovery(true);
        // Never repeat a password-bearing recovery request after an ambiguous
        // outcome. A 404 may race the original transaction; only a later
        // read-only receipt check can establish its result.
        try {
          const receiptCount = await invoke<number | null>("owner_recovery_status");
          if (
            authRevisionRef.current === authRevision &&
            typeof receiptCount === "number" &&
            Number.isSafeInteger(receiptCount) &&
            receiptCount >= 0
          ) {
            setPendingRecovery(false);
            try {
              const authenticated = await invoke<boolean>("owner_session_status");
              if (typeof authenticated !== "boolean") {
                throw new Error("Core Lite вернул некорректный статус сессии.");
              }
              setPendingRecovery(false);
              setPendingLogout(false);
              setPendingLogoutError("");
              setAuthMode(authenticated ? "authenticated" : "login");
              if (authenticated) restorePreferredPage();
              setAuthError("");
              setRecoveryNotice(
                "Квитанция восстановления подтверждена проверкой статуса. Отозвано активных сессий: " +
                  receiptCount +
                  ".",
              );
            } catch (statusError) {
              const cleanupPending = isPendingOwnerLogoutCleanup(statusError);
              setPendingLogout(cleanupPending);
              setPendingLogoutError(
                cleanupPending
                  ? ownerAuthErrorMessage(statusError).replace(/^owner_logout_pending:\s*/, "")
                  : "",
              );
              setAuthMode("unavailable");
              setRecoveryStatusError(
                cleanupPending
                  ? "Квитанция восстановления подтверждена, но очередь отзыва более поздней сессии ещё не завершена. Рабочее пространство остаётся закрытым; повторите завершение сессии."
                  : "Квитанция восстановления найдена, но текущую сессию пока нельзя подтвердить. Рабочее пространство остаётся закрытым; повторите проверку.",
              );
            }
          } else if (authRevisionRef.current === authRevision) {
            setPendingRecovery(true);
            setAuthMode("unavailable");
            setRecoveryStatusError(
              "Квитанция пока не найдена: исходный запрос мог продолжать обработку. Пароль повторно не отправляется; повторите только проверку статуса.",
            );
          }
        } catch (statusError) {
          if (authRevisionRef.current === authRevision) {
            const statusMessage = ownerAuthErrorMessage(statusError);
            if (statusMessage === "owner_recovery_expired") {
              setPendingRecovery(false);
              setAuthError("");
              setRecoveryNotice("");
              setAuthMode("unavailable");
              setRecoveryStatusError("Срок действия квитанции восстановления истёк. Состояние сессии будет проверено отдельно; рабочее пространство остаётся закрытым.");
            } else {
              setPendingRecovery(true);
              setAuthMode("unavailable");
              setRecoveryStatusError(
                "Не удалось проверить результат восстановления. Рабочее пространство остаётся закрытым. Повторите только проверку квитанции; пароль повторно не отправляется.",
              );
            }
          }
        }
        return;
      }
      setAuthError(
        ownerAuthErrorMessage(error).replace(/^owner_recovery_rejected:\s*/, ""),
      );
      if (startingMode === "setup") {
        if (setupCompleted) {
          setAuthMode("login");
        } else {
          try {
            const ownerInitialized = await invoke<boolean>("owner_setup_status");
            if (typeof ownerInitialized !== "boolean") {
              throw new Error("Core Lite вернул некорректный статус настройки владельца.");
            }
            if (authRevisionRef.current === authRevision) {
              setAuthMode(ownerInitialized ? "login" : "setup");
            }
          } catch {
            if (authRevisionRef.current === authRevision) setAuthMode("unavailable");
          }
        }
      } else if (startingMode === "recover" && authRevisionRef.current === authRevision) {
        setAuthMode("recover");
      } else if (authRevisionRef.current === authRevision) {
        setAuthMode("login");
      }
    } finally {
      authSubmitInFlightRef.current = false;
      setPassword("");
      setConfirmation("");
      setAuthBusy(false);
    }
  };

  const handleReturnToLogin = async () => {
    if (authBusy || pendingLogout || pendingRecovery) return;
    const revision = ++authRevisionRef.current;
    setAuthBusy(true);
    setAuthError("");
    setRecoveryStatusError("");
    setRecoveryNotice("");
    try {
      const ownerInitialized = await invoke<boolean>("owner_setup_status");
      if (typeof ownerInitialized !== "boolean") {
        throw new Error("Core Lite вернул некорректный статус настройки владельца.");
      }
      if (authRevisionRef.current === revision) {
        setAuthMode(ownerInitialized ? "login" : "setup");
      }
    } catch (error) {
      if (authRevisionRef.current === revision) {
        setAuthMode("unavailable");
        setAuthError(ownerAuthErrorMessage(error));
      }
    } finally {
      setAuthBusy(false);
    }
  };

  const handleLogout = async () => {
    if (authBusy || updaterBusy) return;
    ++authRevisionRef.current;
    setAuthMode("checking");
    setAuthBusy(true);
    setAuthError("");
    setRecoveryStatusError("");
    setRecoveryNotice("");
    try {
      await invoke<void>("owner_logout");
      setPendingLogout(false);
      setPendingLogoutError("");
      setAuthMode(ownerAuthModeAfterLogout());
      restorePreferredPage();
    } catch (error) {
      setPendingLogout(true);
      setPendingLogoutError(ownerAuthErrorMessage(error));
      setAuthMode("unavailable");
      setAuthError(ownerAuthErrorMessage(error));
    } finally {
      setPassword("");
      setConfirmation("");
      setAuthBusy(false);
    }
  };

  const handleRetryLogout = async () => {
    if (authBusy || !pendingLogout) return;
    setAuthBusy(true);
    setAuthError("");
    setRecoveryStatusError("");
    setRecoveryNotice("");
    try {
      await invoke<void>("owner_logout");
      setPendingLogout(false);
      setPendingLogoutError("");
      setAuthMode(ownerAuthModeAfterLogout());
      restorePreferredPage();
    } catch (error) {
      setAuthMode("unavailable");
      setPendingLogoutError(ownerAuthErrorMessage(error));
      setAuthError(ownerAuthErrorMessage(error));
    } finally {
      setPassword("");
      setConfirmation("");
      setAuthBusy(false);
    }
  };

  const handleRetryRecoveryStatus = async () => {
    if (authBusy) return;
    const revision = authRevisionRef.current;
    setPendingRecovery(true);
    setAuthBusy(true);
    setRecoveryStatusError("");
    try {
      const receiptCount = await invoke<number | null>("owner_recovery_status");
      if (authRevisionRef.current !== revision) return;
      if (
        typeof receiptCount === "number" &&
        Number.isSafeInteger(receiptCount) &&
        receiptCount >= 0
      ) {
        setPendingRecovery(false);
        try {
          const authenticated = await invoke<boolean>("owner_session_status");
          if (typeof authenticated !== "boolean") {
            throw new Error("Core Lite вернул некорректный статус сессии.");
          }
          setPendingRecovery(false);
          setPendingLogout(false);
          setPendingLogoutError("");
          setAuthMode(authenticated ? "authenticated" : "login");
          if (authenticated) restorePreferredPage();
          setAuthError("");
          setRecoveryNotice(
            "Квитанция восстановления подтверждена. Отозвано активных сессий: " +
              receiptCount +
              ". Текущее состояние сессии проверено отдельно.",
          );
        } catch (statusError) {
          const cleanupPending = isPendingOwnerLogoutCleanup(statusError);
          setPendingLogout(cleanupPending);
          setPendingLogoutError(
            cleanupPending
              ? ownerAuthErrorMessage(statusError).replace(/^owner_logout_pending:\s*/, "")
              : "",
          );
          setAuthMode("unavailable");
          setRecoveryStatusError(
            cleanupPending
              ? "Квитанция подтверждена, но очередь отзыва более поздней сессии ещё не завершена."
              : "Квитанция подтверждена, но текущую сессию пока нельзя проверить. Рабочее пространство остаётся закрытым.",
          );
        }
      } else {
        // No local recovery ID means there is no receipt to reconcile. Preserve
        // a pending logout so the primary retry returns to logout cleanup.
        setPendingRecovery(false);
        setAuthMode("unavailable");
        setRecoveryStatusError("");
        setRecoveryNotice(
          "Квитанция восстановления не найдена. Если завершение сессии ожидает повтора, используйте его отдельную кнопку.",
        );
      }
    } catch (error) {
      if (authRevisionRef.current === revision) {
        const message = ownerAuthErrorMessage(error);
        if (message === "owner_recovery_expired") {
          setPendingRecovery(false);
          setRecoveryStatusError("Срок действия квитанции восстановления истёк. Проверьте состояние сессии отдельно.");
        } else if (message.startsWith("owner_recovery_outcome_unknown:")) {
          setPendingRecovery(true);
          setRecoveryStatusError("Core Lite пока не подтвердило результат восстановления. Рабочее пространство остаётся закрытым; повторите проверку квитанции.");
        } else if (message.startsWith("owner_recovery_pending:")) {
          setPendingRecovery(true);
          setRecoveryStatusError("Восстановление ещё обрабатывается. Повторите проверку квитанции; пароль повторно не отправляется.");
        } else if (message.startsWith("owner_recovery_committed_cleanup_pending:")) {
          setPendingRecovery(true);
          setRecoveryStatusError("Восстановление подтверждено, но локальная запись ещё не очищена. Повторите проверку квитанции.");
        } else {
          setRecoveryStatusError(message);
        }
      }
    } finally {
      setAuthBusy(false);
    }
  };

  const handleCancelRecovery = async () => {
    if (authBusy || coreStatus !== "ready" || !pendingRecovery || pendingLogout) return;
    const revision = authRevisionRef.current;
    let trackingCancelled = false;
    setAuthBusy(true);
    setRecoveryStatusError("");
    setRecoveryNotice("");
    setAuthError("");
    try {
      await invoke<void>("owner_cancel_recovery");
      trackingCancelled = true;
      if (authRevisionRef.current !== revision) return;
      setPendingRecovery(false);
      const authenticated = await invoke<boolean>("owner_session_status");
      if (typeof authenticated !== "boolean") {
        throw new Error("Core Lite вернул некорректный статус сессии.");
      }
      if (authRevisionRef.current !== revision) return;
      setPendingLogout(false);
      setPendingLogoutError("");
      setAuthMode(authenticated ? "authenticated" : "login");
      if (authenticated) restorePreferredPage();
      setRecoveryStatusError("");
      setAuthError("");
      setRecoveryNotice(
        authenticated
          ? "Локальное отслеживание прекращено. Текущая сессия подтверждена."
          : "Локальное отслеживание прекращено. Активная сессия не найдена; войдите паролем владельца.",
      );
    } catch (error) {
      if (authRevisionRef.current === revision) {
        setAuthMode("unavailable");
        setRecoveryStatusError(
          trackingCancelled
            ? "Локальное отслеживание прекращено, но Core Lite не подтвердило состояние сессии. Рабочее пространство остаётся закрытым; повторите проверку."
            : "Не удалось прекратить локальное отслеживание восстановления. Рабочее пространство остаётся закрытым; повторите попытку.",
        );
      }
    } finally {
      if (authRevisionRef.current === revision) setAuthBusy(false);
    }
  };

  const handleRetryAuth = () => {
    if (pendingRecovery) {
      void handleRetryRecoveryStatus();
      return;
    }
    if (pendingLogout) {
      void handleRetryLogout();
      return;
    }
    ++authRevisionRef.current;
    setAuthError("");
    setRecoveryStatusError("");
    setRecoveryNotice("");
    setCoreStatus("checking");
    setAuthRefreshKey((current) => current + 1);
  };

  if (authMode !== "authenticated" || coreStatus !== "ready") {
    const coreIsStarting = coreStatus === "checking" || coreStatus === "starting";
    const visibleMode = coreStatus === "ready"
      ? authMode
      : coreIsStarting
        ? "checking"
        : "unavailable";
    return (
      <OwnerAuthScreen
        mode={visibleMode}
        coreStatus={coreStatus}
        error={authError}
        notice={recoveryNotice}
        pendingLogoutError={pendingLogoutError}
        recoveryStatusError={recoveryStatusError}
        password={password}
        confirmation={confirmation}
        busy={authBusy}
        pendingLogout={pendingLogout}
        pendingRecovery={pendingRecovery}
        onPasswordChange={setPassword}
        onConfirmationChange={setConfirmation}
        onSubmit={handleAuthSubmit}
        onRetry={handleRetryAuth}
        onRetryRecoveryStatus={handleRetryRecoveryStatus}
        onCancelRecovery={handleCancelRecovery}
        onRecoveryClick={() => {
          if (authBusy || authSubmitInFlightRef.current) return;
          if (authMode === "recover") {
            const keepPendingLogout = pendingLogout;
            authRevisionRef.current += 1;
            setRecoveryStatusError("");
            setAuthBusy(true);
            void invoke<void>("owner_cancel_recovery")
              .then(async () => {
                setAuthError("");
                setRecoveryNotice(
                  "Локальное ожидание восстановления отменено. Результат запроса к Core мог уже быть зафиксирован; перед новой операцией проверьте состояние сессии.",
                );
                if (keepPendingLogout) {
                  setAuthMode("unavailable");
                  return;
                }
                const authenticated = await invoke<boolean>("owner_session_status");
                if (typeof authenticated !== "boolean") {
                  throw new Error("Core Lite вернул некорректный статус сессии.");
                }
                setAuthMode(authenticated ? "authenticated" : "login");
                if (authenticated) restorePreferredPage();
              })
              .catch((error) => {
                const cleanupPending = isPendingOwnerLogoutCleanup(error);
                const message = ownerAuthErrorMessage(error);
                setPendingLogout(cleanupPending);
                setPendingLogoutError(
                  cleanupPending
                    ? message.replace(/^owner_logout_pending:\s*/, "")
                    : "",
                );
                setAuthMode("unavailable");
                setAuthError(
                  cleanupPending
                    ? ""
                    : message.replace(/^owner_recovery_rejected:\s*/, ""),
                );
              })
              .finally(() => setAuthBusy(false));
            return;
          }
          if (!pendingLogout && !pendingRecovery) setAuthError("");
          setRecoveryStatusError("");
          setRecoveryNotice("");
          setAuthMode("recover");
        }}
        onLoginClick={() => void handleReturnToLogin()}
        onLogout={() => void handleLogout()}
      />
    );
  }

  const handleUpdateCheck = async () => {
    if (updaterBusy || authMode !== "authenticated") return;
    setUpdaterBusy(true);
    setUpdaterMessage("");
    try {
      const update = await check();
      setPendingUpdate(update);
      setUpdaterMessage(update
        ? "Доступна версия " + update.version + ". Установка не начата — подтвердите её отдельно."
        : "Установлена последняя доступная версия GLAFIRA.");
    } catch (error) {
      setPendingUpdate(null);
      const detail = error instanceof Error ? error.message : String(error);
      setUpdaterMessage("Не удалось проверить обновления: " + detail.slice(0, 240));
    } finally { setUpdaterBusy(false); }
  };

  const handleUpdateInstall = async () => {
    const update = pendingUpdate;
    if (!update || updaterBusy || authMode !== "authenticated") return;
    setUpdaterBusy(true);
    try {
      const authenticated = await invoke<boolean>("owner_session_status");
      if (typeof authenticated !== "boolean" || !authenticated) {
        setAuthMode("login");
        setPendingUpdate(null);
        setUpdaterMessage("Сессия владельца завершилась. Войдите снова перед установкой обновления.");
        return;
      }
      const confirmed = window.confirm(
        "Обнаружено подписанное обновление GLAFIRA " + update.version + ". Скачать и установить его сейчас? Приложение может закрыться во время установки.",
      );
      if (!confirmed) return;
      setUpdaterMessage("Загрузка обновления…");
      await update.download();
      setUpdaterMessage("Создание и проверка зашифрованной резервной копии Core Lite…");
      const recoveryGatePassed = await invoke<boolean>("owner_prepare_update");
      if (recoveryGatePassed !== true) {
        throw new Error("Core Lite recovery gate did not authorize installation.");
      }
      setUpdaterMessage("Резервная копия Core Lite проверена. Запускаю установку подписанного обновления…");
      await update.install();
      setPendingUpdate(null);
      setUpdaterMessage("Установщик запущен. Дождитесь завершения обновления.");
    } catch (error) {
      const detail = error instanceof Error ? error.message : String(error);
      setUpdaterMessage("Установка отклонена или не завершена: " + detail.slice(0, 240));
    } finally { setUpdaterBusy(false); }
  };

  const allModules = [...moduleGroups.common, ...moduleGroups.server];
  const activeModule = allModules.find((item) => item.id === activePage);

  return (
    <main className="app-shell">
      <aside className="sidebar">
        <div className="brand">
          <FlowerMark />
          <div className="brand-copy">
            <strong>GLAFIRA</strong>
            <span>SERVER DESKTOP</span>
          </div>
        </div>

        <NavigationGroup
          title="ОБЩИЕ ФУНКЦИИ"
          modules={moduleGroups.common}
          activePage={activePage}
          onSelect={selectPage}
        />
        {productVariant === "server" && (
          <NavigationGroup
            title="УПРАВЛЕНИЕ СЕРВЕРОМ"
            modules={moduleGroups.server}
            activePage={activePage}
            onSelect={selectPage}
          />
        )}

        <div className="sidebar-footer">
          <StatusDot ready={coreStatus === "ready"} warning={coreStatus.startsWith("degraded:")} />
          <div><strong>{coreStatusLabel(coreStatus)}</strong><span>Локальное ядро Windows</span></div>
        </div>
      </aside>

      <section className="main-area">
        <header className="topbar">
          <div className="breadcrumbs"><span>GLAFIRA</span><span className="crumb-separator">/</span><strong>{productName}</strong></div>
          <div className="topbar-right">
            <span className="environment-pill"><StatusDot ready={coreStatus === "ready"} warning={coreStatus.startsWith("degraded:")} />{coreStatusLabel(coreStatus)}</span>
            <button className="logout-button" type="button" onClick={() => void handleUpdateCheck()} disabled={updaterBusy || authMode !== "authenticated"}>
              {updaterBusy ? "Проверка…" : "Проверить обновления"}
            </button>
            {pendingUpdate && (
              <button className="logout-button" type="button" onClick={() => void handleUpdateInstall()} disabled={updaterBusy || authMode !== "authenticated"}>
                Установить {pendingUpdate.version}
              </button>
            )}
            <button className="logout-button" type="button" onClick={() => void handleLogout()} disabled={authBusy || updaterBusy}>
              {authBusy ? "Выход…" : "Выйти"}
            </button>
          </div>
        </header>

        <div className="page-content">
          {updaterMessage && <p className="owner-auth-notice" role="status">{updaterMessage}</p>}
          {recoveryNotice && (
            <p className="owner-auth-success" role="status">{recoveryNotice}</p>
          )}
          <div className="page-heading">
            <div>
              <div className="page-kicker">{activePage === "overview" ? "ПЕРСОНАЛЬНЫЙ AI-ЦЕНТР" : "РАБОЧИЙ МОДУЛЬ"}</div>
              <h1>{activePage === "overview" ? "Моя Глафира" : activeModule?.label ?? "Раздел"}</h1>
              <p>{activePage === "overview" ? "Все пользовательские функции и серверное управление — в одном приложении." : "Общий интерфейс GLAFIRA Server Desktop."}</p>
            </div>
            <span className="mode-chip">{productName}</span>
          </div>

          {activePage === "overview" ? (
            <ServerOverview coreStatus={coreStatus} />
          ) : activePage === "devices" ? (
            <>
              <DevicePairingScreen />
              <DeviceManagementScreen coreStatus={coreStatus} />
            </>
          ) : activePage === "bridge" ? (
            <BridgeSettingsScreen coreStatus={coreStatus} />
          ) : activePage === "models" ? (
            <ModelRouterSettingsScreen
              coreStatus={coreStatus}
              onSessionExpired={() => {
                setAuthMode("login");
                setAuthError("Сессия владельца истекла. Войдите снова.");
              }}
            />
          ) : activePage === "memory" ? (
            <OwnerMemoryScreen
              invoke={invoke}
              coreStatus={coreStatus}
              onSessionExpired={() => {
                setAuthMode("login");
                setAuthError("Сессия владельца истекла. Войдите снова.");
              }}
            />
          ) : activePage === "projects" ? (
            <SharedReadModule key={activePage} domain="projects" coreStatus={coreStatus} />
          ) : activePage === "tasks" ? (
            <SharedReadModule key={activePage} domain="tasks" coreStatus={coreStatus} />
          ) : activePage === "task-queue" ? (
            <TaskQueueScreen
              invoke={invoke}
              coreStatus={coreStatus}
              onSessionExpired={() => {
                setAuthMode("login");
                setAuthError("Сессия владельца истекла. Войдите снова.");
              }}
            />
          ) : activePage === "dialogue" ? (
            <AssistantChat
              invoke={invoke}
              onSessionExpired={() => {
                setAuthMode("login");
                setAuthError("Сессия владельца истекла. Войдите снова.");
              }}
            />
          ) : (
            <SectionPlaceholder item={activeModule} />
          )}
        </div>

        <footer className="statusbar">
          <span><StatusDot ready={coreStatus === "ready"} warning={coreStatus.startsWith("degraded:")} />Desktop · {coreStatusLabel(coreStatus)}</span>
          <span>{productName} · 0.1.0</span>
        </footer>
      </section>
    </main>
  );
}
