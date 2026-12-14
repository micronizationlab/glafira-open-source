import { createElement as h, type ChangeEvent } from "react";
import {
  modelRouterHealthLabel,
  type ModelRouterSettingsStatus,
} from "./model-router-settings.ts";

export interface ModelRouterSettingsPanelProps {
  status: ModelRouterSettingsStatus | null;
  loading: boolean;
  busy: boolean;
  coreReady: boolean;
  canHealthCheck: boolean;
  error: string;
  notice: string;
  operationProgress: string;
  enabled: boolean;
  port: string;
  model: string;
  timeoutSeconds: string;
  fieldError: string;
  onRefresh: () => void;
  onEnabledChange: (value: boolean) => void;
  onPortChange: (value: string) => void;
  onModelChange: (value: string) => void;
  onTimeoutChange: (value: string) => void;
  onHealthCheck: () => void;
  onSave: () => void;
  onDisable: () => void;
}

function stateClass(status: ModelRouterSettingsStatus | null, loading: boolean): string {
  if (!status) return "bridge-status bridge-status-unknown";
  const state = status.runtime.state;
  if (state === "disabled") return "bridge-status bridge-status-disabled";
  if (state === "ready") return "bridge-status bridge-status-ready";
  return loading
    ? "bridge-status bridge-status-unknown"
    : "bridge-status bridge-status-degraded";
}

function stateDetail(status: ModelRouterSettingsStatus | null, loading: boolean): string {
  if (!status) {
    return loading
      ? "Получаем фактическое состояние из Core Lite."
      : "Готовность не подтверждена. Не считайте локальный адаптер активным.";
  }
  return status.runtime.message;
}

export function ModelRouterSettingsPanel(props: ModelRouterSettingsPanelProps) {
  const {
    status,
    loading,
    busy,
    coreReady,
    canHealthCheck,
    error,
    notice,
    operationProgress,
    enabled,
    port,
    model,
    timeoutSeconds,
    fieldError,
    onRefresh,
    onEnabledChange,
    onPortChange,
    onModelChange,
    onTimeoutChange,
    onHealthCheck,
    onSave,
    onDisable,
  } = props;

  const canOperate = coreReady && !loading && !busy;
  const hasUnsavedSettings = Boolean(status && (
    status.settings.enabled !== enabled ||
    status.settings.port !== Number(port) ||
    status.settings.model !== model ||
    status.settings.timeoutSeconds !== Number(timeoutSeconds)
  ));
  const runtime = status?.runtime ?? null;
  const label = runtime
    ? modelRouterHealthLabel(runtime.state)
    : loading ? "Проверка…" : "Неизвестно";

  return h(
    "section",
    { className: "bridge-settings-page", "aria-label": "Настройки локальной модели" },
    h(
      "article",
      { className: "panel bridge-settings-panel" },
      h(
        "div",
        { className: "bridge-settings-heading" },
        h("div", null,
          h("p", { className: "panel-eyebrow" }, "LOCAL MODEL ROUTER"),
          h("h2", null, "Локальная модель llama.cpp"),
          h("p", { className: "bridge-settings-description" },
            "Управление локальным runtime через Core Lite. Внешние провайдеры и облачный fallback не используются.",
          ),
        ),
        h("button", {
          type: "button",
          className: "bridge-secondary-button",
          onClick: onRefresh,
          disabled: loading || busy || !coreReady,
        }, loading ? "Проверяем…" : "Обновить состояние"),
      ),
      h(
        "div",
        { className: stateClass(status, loading), role: "status", "aria-live": "polite" },
        h("span", { className: "bridge-status-indicator", "aria-hidden": "true" }),
        h("div", null,
          h("strong", null, label),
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
      hasUnsavedSettings
        ? h("p", { className: "bridge-message bridge-message-warning", role: "status" },
            "Есть несохранённые изменения. Показанное состояние относится к последней применённой конфигурации.",
          )
        : null,
      status?.configError
        ? h("p", { className: "bridge-message bridge-message-warning", role: "alert" },
            "Сохранённый файл настроек повреждён или не поддерживается. Адаптер запущен в отключённом безопасном режиме. Сохраните корректные значения, чтобы заменить файл.",
          )
        : null,
      !coreReady
        ? h("p", { className: "bridge-message bridge-message-warning" },
            "Изменение настроек доступно только при готовом Core Lite. Сначала восстановите состояние Core Lite.",
          )
        : null,
      h(
        "div",
        { className: "bridge-bind-form" },
        h("h3", null, "Параметры локального runtime"),
        h("p", { className: "bridge-settings-description" },
          "Адрес сервера фиксирован: http://127.0.0.1. Из интерфейса нельзя указать DNS, LAN или публичный адрес.",
        ),
        h(
          "label",
          { className: "model-router-toggle" },
          h("input", {
            type: "checkbox",
            checked: enabled,
            disabled: !canOperate,
            onChange: (event: ChangeEvent<HTMLInputElement>) => onEnabledChange(event.currentTarget.checked),
          }),
          "Включить локальный адаптер",
        ),
        h(
          "div",
          { className: "bridge-bind-fields" },
          h("label", { htmlFor: "model-router-port" },
            "Loopback-порт",
            h("input", {
              id: "model-router-port",
              name: "port",
              type: "text",
              inputMode: "numeric",
              autoComplete: "off",
              value: port,
              disabled: !canOperate,
              onChange: (event: ChangeEvent<HTMLInputElement>) => onPortChange(event.currentTarget.value),
            }),
          ),
          h("label", { htmlFor: "model-router-timeout" },
            "Тайм-аут, секунд",
            h("input", {
              id: "model-router-timeout",
              name: "timeoutSeconds",
              type: "text",
              inputMode: "numeric",
              autoComplete: "off",
              value: timeoutSeconds,
              disabled: !canOperate,
              onChange: (event: ChangeEvent<HTMLInputElement>) => onTimeoutChange(event.currentTarget.value),
            }),
          ),
          h("label", { htmlFor: "model-router-model" },
            "Идентификатор модели",
            h("input", {
              id: "model-router-model",
              name: "model",
              type: "text",
              autoComplete: "off",
              maxLength: 128,
              value: model,
              disabled: !canOperate,
              onChange: (event: ChangeEvent<HTMLInputElement>) => onModelChange(event.currentTarget.value),
            }),
          ),
        ),
        h("p", { className: "bridge-settings-description" },
          `Endpoint: http://127.0.0.1:${port || "—"}/v1 · секреты и API-ключи не поддерживаются и не сохраняются.`,
        ),
        fieldError
          ? h("p", { className: "bridge-field-error", role: "alert" }, fieldError)
          : null,
      ),
      h(
        "div",
        { className: "bridge-actions" },
        h("button", {
          type: "button",
          className: "bridge-secondary-button",
          onClick: onHealthCheck,
          disabled: !canOperate || !canHealthCheck,
        }, "Проверить runtime"),
        h("button", {
          type: "button",
          className: "bridge-primary-button",
          onClick: onSave,
          disabled: !canOperate || Boolean(fieldError),
        }, busy ? "Применяем…" : "Сохранить и применить"),
        status?.settings.enabled
          ? h("button", {
              type: "button",
              className: "bridge-danger-button",
              onClick: onDisable,
              disabled: !canOperate,
            }, "Отключить адаптер")
          : null,
      ),
      h(
        "div",
        { className: "bridge-safety-note" },
        h("strong", null, "Границы безопасности"),
        h("ul", null,
          h("li", null, "Адаптер по умолчанию выключен; отсутствие llama.cpp не блокирует работу Core Lite."),
          h("li", null, "Core Lite принимает только IPv4 loopback endpoint и выполняет повторную backend-проверку."),
          h("li", null, "Изменение настроек перезапускает Core Lite с восстановлением прежней конфигурации при ошибке."),
          h("li", null, "Проверка состояния не отправляет prompt и не запускает генерацию."),
          h("li", null, "Нет автоматического переключения на облачные модели, Ollama, DNS или внешние адреса."),
        ),
      ),
    ),
  );
}
