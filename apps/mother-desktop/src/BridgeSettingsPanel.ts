import { createElement as h, type ChangeEvent } from "react";
import {
  bridgeStateLabel,
  formatBridgeUtc,
  type BridgeTlsStatus,
} from "./bridge-settings.ts";

export type BridgePendingAction = "enable" | "rotate" | "disable" | null;

export interface BridgeSettingsPanelProps {
  status: BridgeTlsStatus | null;
  loading: boolean;
  busy: boolean;
  coreReady: boolean;
  error: string;
  notice: string;
  operationProgress: string;
  bindHost: string;
  bindPort: string;
  bindError: string;
  pendingAction: BridgePendingAction;
  onRefresh: () => void;
  onBindHostChange: (value: string) => void;
  onBindPortChange: (value: string) => void;
  onRequestEnable: () => void;
  onRequestRotate: () => void;
  onRequestDisable: () => void;
  onConfirmAction: () => void;
  onCancelAction: () => void;
}

function stateDetail(status: BridgeTlsStatus | null, loading: boolean): string {
  if (!status) {
    return loading
      ? "Получаем фактическое состояние из Core Lite и Desktop supervisor."
      : "Готовность не подтверждена. Не считайте listener включённым или отключённым.";
  }
  switch (status.state) {
    case "disabled":
      return "Listener выключен. Bridge не принимает новые подключения.";
    case "configured_not_ready":
      return "TLS-конфигурация сохранена, но готовность listener не подтверждена.";
    case "ready":
      return "Core Lite и Desktop supervisor подтвердили готовность listener.";
    case "degraded":
      return "Состояние Bridge требует проверки. Готовность не считается подтверждённой.";
  }
}

export function BridgeSettingsPanel(props: BridgeSettingsPanelProps) {
  const {
    status,
    loading,
    busy,
    coreReady,
    error,
    notice,
    operationProgress,
    bindHost,
    bindPort,
    bindError,
    pendingAction,
    onRefresh,
    onBindHostChange,
    onBindPortChange,
    onRequestEnable,
    onRequestRotate,
    onRequestDisable,
    onConfirmAction,
    onCancelAction,
  } = props;

  const canOperate = coreReady && status !== null && !loading && !busy && pendingAction === null;
  const canEditBind = canOperate && status?.state === "disabled" && pendingAction === null;
  const stateClass = status
    ? `bridge-status bridge-status-${status.state}`
    : "bridge-status bridge-status-unknown";
  const stateLabel = status ? bridgeStateLabel(status.state) : loading ? "Проверка…" : "Неизвестно";
  const confirmationTitle = pendingAction === "enable"
    ? "Подтвердите включение Bridge"
    : pendingAction === "rotate"
      ? "Подтвердите замену TLS-сертификата"
      : pendingAction === "disable"
        ? "Подтвердите отключение Bridge listener"
        : "";
  const confirmationText = pendingAction === "enable"
    ? `Будет настроен listener на ${bindHost || "указанном IPv4"}:${bindPort || "указанном порту"} и открыты системные окна выбора сертификата и приватного ключа. Сертификат должен содержать этот IP в Subject Alternative Name (SAN).`
    : pendingAction === "rotate"
      ? "Новая пара сертификат/ключ будет проверена и активирована через существующий staged/rollback-процесс. При ошибке готовности Desktop попытается восстановить прежнюю конфигурацию."
      : pendingAction === "disable"
        ? "Bridge listener будет остановлен. Сопряжение Android-устройств останется отдельной операцией и не будет автоматически удалено."
        : "";

  return h(
    "section",
    { className: "bridge-settings-page", "aria-label": "Настройки Bridge" },
    h(
      "article",
      { className: "panel bridge-settings-panel" },
      h(
        "div",
        { className: "bridge-settings-heading" },
        h("div", null,
          h("p", { className: "panel-eyebrow" }, "ANDROID BRIDGE"),
          h("h2", null, "TLS listener"),
          h("p", { className: "bridge-settings-description" },
            "Управление сетевым listener, сертификатом и фактической готовностью Bridge.",
          ),
        ),
        h("button", {
          type: "button",
          className: "bridge-secondary-button",
          onClick: onRefresh,
          disabled: loading || busy || pendingAction !== null,
        }, loading ? "Проверяем…" : "Обновить состояние"),
      ),
      h(
        "div",
        { className: stateClass, role: "status", "aria-live": "polite" },
        h("span", { className: "bridge-status-indicator", "aria-hidden": "true" }),
        h("div", null,
          h("strong", null, stateLabel),
          h("p", null, stateDetail(status, loading)),
        ),
      ),
      error
        ? h("p", { className: "bridge-message bridge-message-error", role: "alert" }, error)
        : null,
      notice
        ? h("p", { className: "bridge-message bridge-message-notice", role: "status" }, notice)
        : null,
      busy && operationProgress
        ? h("p", { className: "bridge-operation-progress", role: "status" }, operationProgress)
        : null,
      !coreReady
        ? h("p", { className: "bridge-message bridge-message-warning" },
            "Изменение настроек доступно только при готовом Core Lite. Сначала восстановите состояние Core Lite.",
          )
        : null,
      status?.configuration_error
        ? h("p", { className: "bridge-message bridge-message-warning", role: "alert" },
            `Сообщение Core Lite: ${status.configuration_error}`,
          )
        : null,
      status?.enabled
        ? h(
            "dl",
            { className: "bridge-metadata-grid" },
            h("div", null, h("dt", null, "Адрес listener"), h("dd", null, `${status.bind_host}:${status.bind_port}`)),
            h("div", null, h("dt", null, "SHA-256 сертификата"), h("dd", { className: "bridge-fingerprint" }, h("code", null, status.certificate_sha256))),
            h("div", null, h("dt", null, "Начало действия (UTC)"), h("dd", null, formatBridgeUtc(status.not_valid_before ?? ""))),
            h("div", null, h("dt", null, "Окончание действия (UTC)"), h("dd", null, formatBridgeUtc(status.not_valid_after ?? ""))),
            h("div", null, h("dt", null, "TLS generation"), h("dd", null, h("code", null, status.active_generation))),
            h("div", null, h("dt", null, "Готовность listener"), h("dd", null, status.listener_ready ? "Подтверждена" : "Не подтверждена")),
          )
        : h("p", { className: "bridge-disabled-detail" },
            status?.state === "disabled"
              ? "Активный сертификат и сетевой endpoint отсутствуют."
              : "Метаданные сертификата появятся после подтверждённой TLS-настройки.",
          ),
      h(
        "div",
        { className: "bridge-bind-form" },
        h("h3", null, status?.enabled ? "Текущий bind endpoint" : "Настройка bind endpoint"),
        status?.enabled
          ? h("p", { className: "bridge-settings-description" },
              "Адрес и порт фиксируются на время активной TLS-генерации. Чтобы изменить endpoint, сначала отключите listener.",
            )
          : h("p", { className: "bridge-settings-description" },
              "Укажите IPv4-адрес интерфейса Windows. Loopback, unspecified и multicast адреса не допускаются.",
            ),
        h(
          "div",
          { className: "bridge-bind-fields" },
          h("label", { htmlFor: "bridge-bind-host" },
            "IPv4-адрес",
            h("input", {
              id: "bridge-bind-host",
              name: "bindHost",
              type: "text",
              inputMode: "decimal",
              autoComplete: "off",
              placeholder: "192.168.1.10",
              value: bindHost,
              disabled: !canEditBind,
              onChange: (event: ChangeEvent<HTMLInputElement>) => onBindHostChange(event.currentTarget.value),
            }),
          ),
          h("label", { htmlFor: "bridge-bind-port" },
            "Порт",
            h("input", {
              id: "bridge-bind-port",
              name: "bindPort",
              type: "text",
              inputMode: "numeric",
              autoComplete: "off",
              placeholder: "8443",
              value: bindPort,
              disabled: !canEditBind,
              onChange: (event: ChangeEvent<HTMLInputElement>) => onBindPortChange(event.currentTarget.value),
            }),
          ),
        ),
        bindError && status?.state === "disabled"
          ? h("p", { className: "bridge-field-error", role: "alert" }, bindError)
          : null,
        h("p", { className: "bridge-settings-description" },
          "Core Lite дополнительно проверяет соответствие сертификата IP в SAN, срок действия и совпадение приватного ключа. Приватный ключ выбирается в системном окне и не передаётся в React.",
        ),
      ),
      h(
        "div",
        { className: "bridge-actions" },
        status?.state === "disabled"
          ? h("button", {
              type: "button",
              className: "bridge-primary-button",
              onClick: onRequestEnable,
              disabled: !canEditBind || Boolean(bindError),
            }, "Включить и выбрать сертификат")
          : null,
        status?.enabled && status.state !== "degraded"
          ? h("button", {
              type: "button",
              className: "bridge-primary-button",
              onClick: onRequestRotate,
              disabled: !canOperate,
            }, "Сменить сертификат")
          : null,
        status?.enabled
          ? h("button", {
              type: "button",
              className: "bridge-danger-button",
              onClick: onRequestDisable,
              disabled: !canOperate,
            }, "Отключить listener")
          : null,
      ),
      status?.state === "degraded"
        ? h("p", { className: "bridge-message bridge-message-warning" },
            "При деградированном состоянии сначала проверьте статус или отключите listener. Автоматическое повторное включение не выполняется.",
          )
        : null,
      h(
        "div",
        { className: "bridge-safety-note" },
        h("strong", null, "Границы безопасности"),
        h("p", null, "Bridge listener отключён по умолчанию. Настройка listener не создаёт pairing и не подтверждает устройства."),
        h("p", null, "Сопряжение Android выполняется отдельно; каждое ожидающее устройство требует явного подтверждения владельца."),
        h("p", null, "Экран показывает только публичный fingerprint и срок действия сертификата. Приватный ключ и его содержимое не отображаются и не сохраняются в интерфейсе."),
      ),
    ),
    pendingAction
      ? h(
          "div",
          { className: "bridge-confirmation-backdrop" },
          h(
            "section",
            {
              className: "bridge-confirmation",
              role: "alertdialog",
              "aria-modal": true,
              "aria-labelledby": "bridge-confirmation-title",
            },
            h("h3", { id: "bridge-confirmation-title" }, confirmationTitle),
            h("p", null, confirmationText),
            h("div", { className: "bridge-actions" },
              h("button", {
                type: "button",
                className: "bridge-secondary-button",
                onClick: onCancelAction,
                disabled: busy,
              }, "Отмена"),
              h("button", {
                type: "button",
                className: pendingAction === "disable" ? "bridge-danger-button" : "bridge-primary-button",
                onClick: onConfirmAction,
                disabled: busy || (pendingAction !== "disable" && Boolean(bindError)),
              }, busy ? "Выполняется…" : pendingAction === "disable" ? "Отключить" : "Продолжить"),
            ),
          ),
        )
      : null,
  );
}
