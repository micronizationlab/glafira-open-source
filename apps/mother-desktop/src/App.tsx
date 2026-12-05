import { useState } from "react";
import {
  getModuleGroups,
  getProductName,
  resolveProductVariant,
  type NavigationModule,
} from "./product";

const productVariant = resolveProductVariant(import.meta.env.VITE_GLAFIRA_PRODUCT_VARIANT);
const productName = getProductName(productVariant);
const moduleGroups = getModuleGroups(productVariant);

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

function StatusDot() {
  return <span className="status-dot status-muted" aria-hidden="true" />;
}

function ServerOverview() {
  return (
    <section className="server-dashboard" aria-label="Обзор GLAFIRA Server Desktop">
      <article className="panel welcome-panel server-welcome">
        <div className="panel-eyebrow">ЕДИНОЕ РАБОЧЕЕ ПРОСТРАНСТВО И УПРАВЛЕНИЕ СЕРВЕРОМ</div>
        <h2>Ваша GLAFIRA — в одном окне</h2>
        <p>
          Общайтесь с Mother, управляйте проектами и агентами, работайте с моделями.
          Здесь же находятся инструменты администрирования серверной инфраструктуры.
        </p>
        <div className="notice-row">
          <StatusDot />
          <div>
            <strong>Сервер GLAFIRA Mother не подключён</strong>
            <span>
              Интерфейс подготовлен. Защищённое соединение, проверка идентичности сервера
              и авторизация владельца будут подключены отдельным этапом.
            </span>
          </div>
        </div>
      </article>

      <article className="panel service-card">
        <div className="service-card-heading"><span className="panel-icon">✿</span><div><h3>GLAFIRA Mother</h3><span>Главное ядро на сервере</span></div></div>
        <div className="service-card-state"><StatusDot /><strong>Нет соединения</strong></div>
        <p>Состояние ядра будет показано после подтверждённого ответа сервера.</p>
      </article>

      <article className="panel service-card">
        <div className="service-card-heading"><span className="panel-icon">✳</span><div><h3>Языковые модели</h3><span>Три выбранные серверные модели</span></div></div>
        <div className="service-card-state"><StatusDot /><strong>Не проверены</strong></div>
        <p>Наличие, версии, загрузка и готовность моделей пока не подтверждены.</p>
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
          <strong>Модуль ожидает подключения GLAFIRA Mother</strong>
          <span>Данные и действия появятся после реализации и проверки соответствующего API.</span>
        </div>
      </div>
    </article>
  );
}

export default function App() {
  const [activePage, setActivePage] = useState("overview");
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
          onSelect={setActivePage}
        />
        {productVariant === "server" && (
          <NavigationGroup
            title="УПРАВЛЕНИЕ СЕРВЕРОМ"
            modules={moduleGroups.server}
            activePage={activePage}
            onSelect={setActivePage}
          />
        )}

        <div className="sidebar-footer">
          <StatusDot />
          <div><strong>Сервер не подключён</strong><span>Нет подтверждённой сессии</span></div>
        </div>
      </aside>

      <section className="main-area">
        <header className="topbar">
          <div className="breadcrumbs"><span>GLAFIRA</span><span className="crumb-separator">/</span><strong>{productName}</strong></div>
          <div className="topbar-right">
            <span className="environment-pill"><StatusDot />Не подключено</span>
            <div className="avatar" aria-label="Владелец">В</div>
          </div>
        </header>

        <div className="page-content">
          <div className="page-heading">
            <div>
              <div className="page-kicker">{activePage === "overview" ? "ПЕРСОНАЛЬНЫЙ AI-ЦЕНТР" : "РАБОЧИЙ МОДУЛЬ"}</div>
              <h1>{activePage === "overview" ? "Моя Глафира" : activeModule?.label ?? "Раздел"}</h1>
              <p>{activePage === "overview" ? "Все пользовательские функции и серверное управление — в одном приложении." : "Общий интерфейс GLAFIRA Server Desktop."}</p>
            </div>
            <span className="mode-chip">{productName}</span>
          </div>

          {activePage === "overview" ? <ServerOverview /> : <SectionPlaceholder item={activeModule} />}
        </div>

        <footer className="statusbar">
          <span><StatusDot />Клиентский интерфейс · сервер не подключён</span>
          <span>{productName} · 0.1.0</span>
        </footer>
      </section>
    </main>
  );
}
