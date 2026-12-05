import { useEffect, useState } from "react";
import { listen } from "@tauri-apps/api/event";
import { isTauri } from "@tauri-apps/api/core";
import { modeLabel, normalizeMode, type AppMode } from "./mode";

const navigation = [
  { id: "overview", label: "Обзор", icon: "◫" },
  { id: "dialogue", label: "Диалог", icon: "◌" },
  { id: "agents", label: "Агенты", icon: "◇" },
  { id: "tasks", label: "Задачи", icon: "▤" },
  { id: "models", label: "Модели", icon: "✳" },
  { id: "devices", label: "Устройства", icon: "▣" },
  { id: "settings", label: "Настройки", icon: "⚙" }
] as const;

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

function DesktopOverview() {
  return (
    <section className="workspace-grid" aria-label="Обзор GLAFIRA Desktop">
      <article className="panel welcome-panel">
        <div className="panel-eyebrow">ЛИЧНОЕ РАБОЧЕЕ ПРОСТРАНСТВО</div>
        <h2>Добро пожаловать в GLAFIRA</h2>
        <p>Единое пространство для диалога, моделей, задач и управления вашими устройствами.</p>
        <div className="notice-row">
          <span className="status-dot status-muted" />
          <div>
            <strong>Локальное ядро пока не подключено</strong>
            <span>Интерфейс готов. Подключение Core будет добавлено следующим этапом.</span>
          </div>
        </div>
      </article>
      <article className="panel compact-panel">
        <div className="panel-heading">
          <span className="panel-icon">✳</span>
          <div><h3>AI-среда</h3><span>Локальные и внешние модели</span></div>
        </div>
        <div className="empty-state">
          <span className="empty-symbol">⌁</span>
          <strong>Нет активного подключения</strong>
          <p>Статус моделей появится после подключения ядра.</p>
        </div>
      </article>
      <article className="panel compact-panel">
        <div className="panel-heading">
          <span className="panel-icon">▤</span>
          <div><h3>Рабочие задачи</h3><span>Очередь и выполнение</span></div>
        </div>
        <div className="empty-state">
          <span className="empty-symbol">—</span>
          <strong>Очередь пока недоступна</strong>
          <p>Здесь будут отображаться реальные задачи и их состояния.</p>
        </div>
      </article>
    </section>
  );
}

function ServerOverview() {
  return (
    <section className="workspace-grid" aria-label="Управление GLAFIRA Server">
      <article className="panel welcome-panel server-welcome">
        <div className="panel-eyebrow">СЕТЕВОЕ УПРАВЛЕНИЕ</div>
        <h2>GLAFIRA Server</h2>
        <p>Администрирование серверного профиля общего ядра GLAFIRA с этого компьютера.</p>
        <div className="notice-row">
          <span className="status-dot status-muted" />
          <div>
            <strong>Сервер не подключён</strong>
            <span>Сетевой адаптер, защищённая авторизация и API управления ещё не реализованы.</span>
          </div>
        </div>
      </article>
      <article className="panel compact-panel server-connection">
        <div className="panel-heading">
          <span className="panel-icon">⌘</span>
          <div><h3>Подключение к серверу</h3><span>Доверенный узел в локальной сети</span></div>
        </div>
        <div className="connection-placeholder">
          <div className="placeholder-icon">⇄</div>
          <strong>Настройка соединения появится здесь</strong>
          <p>Адрес сервера, проверка его идентичности, TLS и вход владельца будут добавлены отдельным этапом. До этого приложение не отправляет сетевые запросы и не запрашивает пароль.</p>
        </div>
      </article>
      <article className="panel compact-panel">
        <div className="panel-heading">
          <span className="panel-icon">◈</span>
          <div><h3>Состояние сервера</h3><span>Службы, агенты и ресурсы</span></div>
        </div>
        <div className="empty-state">
          <span className="empty-symbol">—</span>
          <strong>Нет подтверждённых данных</strong>
          <p>Метрики и состояние служб будут показаны только после ответа сервера.</p>
        </div>
      </article>
    </section>
  );
}

export default function App() {
  const [mode, setMode] = useState<AppMode>("desktop");
  const [activePage, setActivePage] = useState("overview");

  useEffect(() => {
    if (!isTauri()) return;
    let unlisten: (() => void) | undefined;
    let active = true;

    void listen<unknown>("glafira://mode-change", (event) => {
      setMode(normalizeMode(event.payload));
      setActivePage("overview");
    }).then((stop) => {
      if (active) unlisten = stop;
      else stop();
    });

    return () => {
      active = false;
      unlisten?.();
    };
  }, []);

  const isDesktop = mode === "desktop";

  return (
    <main className="app-shell">
      <aside className="sidebar">
        <div className="brand">
          <FlowerMark />
          <div><strong>GLAFIRA</strong><span>AI HUB</span></div>
        </div>

        <div className="mode-switch" role="group" aria-label="Режим приложения">
          <button className={isDesktop ? "mode-button selected" : "mode-button"} onClick={() => { setMode("desktop"); setActivePage("overview"); }} aria-pressed={isDesktop}>
            <span className="mode-glyph">◉</span><span>Desktop</span>
          </button>
          <button className={!isDesktop ? "mode-button selected" : "mode-button"} onClick={() => { setMode("server"); setActivePage("overview"); }} aria-pressed={!isDesktop}>
            <span className="mode-glyph">⌘</span><span>Server</span>
          </button>
        </div>

        <div className="sidebar-caption">РАБОЧЕЕ ПРОСТРАНСТВО</div>
        <nav className="navigation" aria-label="Основная навигация">
          {navigation.map((item) => (
            <button key={item.id} className={activePage === item.id ? "nav-item active" : "nav-item"} onClick={() => setActivePage(item.id)} aria-current={activePage === item.id ? "page" : undefined}>
              <span className="nav-icon" aria-hidden="true">{item.icon}</span>{item.label}
            </button>
          ))}
        </nav>

        <div className="sidebar-footer">
          <span className="status-dot status-muted" />
          <div><strong>Автономный режим</strong><span>Сервисы не подключены</span></div>
        </div>
      </aside>

      <section className="main-area">
        <header className="topbar">
          <div className="breadcrumbs"><span>GLAFIRA</span><span className="crumb-separator">/</span><strong>{modeLabel(mode)}</strong></div>
          <div className="topbar-right">
            <span className="environment-pill"><span className="status-dot status-muted" />Не подключено</span>
            <div className="avatar" aria-label="Владелец">В</div>
          </div>
        </header>

        <div className="page-content">
          <div className="page-heading">
            <div>
              <div className="page-kicker">{isDesktop ? "ПЕРСОНАЛЬНЫЙ AI-ЦЕНТР" : "УПРАВЛЕНИЕ ИНФРАСТРУКТУРОЙ"}</div>
              <h1>{activePage === "overview" ? (isDesktop ? "Моя Глафира" : "Панель сервера") : navigation.find((item) => item.id === activePage)?.label}</h1>
              <p>{activePage === "overview" ? (isDesktop ? "Ваше рабочее пространство и инструменты." : "Контроль серверного профиля GLAFIRA.") : "Раздел подготовлен; подключение функционального модуля будет добавлено отдельно."}</p>
            </div>
            <span className="mode-chip">{modeLabel(mode)}</span>
          </div>

          {activePage === "overview" ? (isDesktop ? <DesktopOverview /> : <ServerOverview />) : (
            <article className="panel section-placeholder">
              <span className="empty-symbol">◇</span>
              <h2>{navigation.find((item) => item.id === activePage)?.label}</h2>
              <p>Этот раздел появится после реализации соответствующего сервиса в общем ядре GLAFIRA. Сейчас он не имитирует работу несуществующего модуля.</p>
            </article>
          )}
        </div>
        <footer className="statusbar">
          <span><span className="status-dot status-muted" />Локальный интерфейс</span>
          <span>GLAFIRA Mother Desktop · 0.1.0</span>
        </footer>
      </section>
    </main>
  );
}