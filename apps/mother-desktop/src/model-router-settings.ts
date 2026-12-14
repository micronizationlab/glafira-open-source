export type ModelRouterHealthState =
  | "disabled"
  | "unavailable"
  | "not_ready"
  | "ready"
  | "error";

export interface ModelRouterSettings {
  schemaVersion: 1;
  enabled: boolean;
  port: number;
  model: string;
  timeoutSeconds: number;
}

export interface ModelRouterHealth {
  state: ModelRouterHealthState;
  message: string;
}

export interface ModelRouterSettingsStatus {
  settings: ModelRouterSettings;
  runtime: ModelRouterHealth;
  configError: string | null;
}

export const DEFAULT_MODEL_ROUTER_SETTINGS: ModelRouterSettings = {
  schemaVersion: 1,
  enabled: false,
  port: 8080,
  model: "local-model",
  timeoutSeconds: 120,
};

const MODEL_ID = /^[A-Za-z0-9][A-Za-z0-9._:/-]{0,127}$/;
const HEALTH_STATES = new Set<ModelRouterHealthState>([
  "disabled",
  "unavailable",
  "not_ready",
  "ready",
  "error",
]);

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function hasExactKeys(value: Record<string, unknown>, keys: string[]): boolean {
  const actual = Object.keys(value).sort();
  return actual.length === keys.length && actual.every((key, index) => key === [...keys].sort()[index]);
}

export function validateModelRouterSettings(value: ModelRouterSettings): string | null {
  if (value.schemaVersion !== 1) return "Неподдерживаемая версия настроек.";
  if (typeof value.enabled !== "boolean") return "Некорректный флаг включения.";
  if (!Number.isInteger(value.port) || value.port < 1 || value.port > 65535) {
    return "Порт должен быть целым числом от 1 до 65535.";
  }
  if (typeof value.model !== "string" || !MODEL_ID.test(value.model)) {
    return "Идентификатор модели содержит недопустимые символы или превышает 128 знаков.";
  }
  if (!Number.isInteger(value.timeoutSeconds) || value.timeoutSeconds < 1 || value.timeoutSeconds > 600) {
    return "Тайм-аут должен быть от 1 до 600 секунд.";
  }
  return null;
}

export function parseModelRouterSettingsStatus(value: unknown): ModelRouterSettingsStatus {
  if (!isRecord(value) || !hasExactKeys(value, ["settings", "runtime", "configError"])) {
    throw new Error("Core Lite вернул некорректный статус Model Router.");
  }
  const rawSettings = value.settings;
  const rawRuntime = value.runtime;
  if (!isRecord(rawSettings) || !hasExactKeys(rawSettings, [
    "schemaVersion", "enabled", "port", "model", "timeoutSeconds",
  ])) {
    throw new Error("Формат настроек Model Router не распознан.");
  }
  const settings: ModelRouterSettings = {
    schemaVersion: rawSettings.schemaVersion as 1,
    enabled: rawSettings.enabled as boolean,
    port: rawSettings.port as number,
    model: rawSettings.model as string,
    timeoutSeconds: rawSettings.timeoutSeconds as number,
  };
  const validation = validateModelRouterSettings(settings);
  if (validation) throw new Error(validation);
  if (!isRecord(rawRuntime) || !hasExactKeys(rawRuntime, ["state", "message"])) {
    throw new Error("Core Lite вернул некорректное состояние локального runtime.");
  }
  if (typeof rawRuntime.state !== "string" || !HEALTH_STATES.has(rawRuntime.state as ModelRouterHealthState)) {
    throw new Error("Core Lite вернул неизвестное состояние локального runtime.");
  }
  if (typeof rawRuntime.message !== "string" || rawRuntime.message.length === 0 || rawRuntime.message.length > 256) {
    throw new Error("Core Lite вернул некорректное сообщение состояния runtime.");
  }
  if (value.configError !== null && (
    typeof value.configError !== "string" || value.configError.length === 0 || value.configError.length > 256
  )) {
    throw new Error("Core Lite вернул некорректную ошибку файла настроек.");
  }
  return {
    settings,
    runtime: { state: rawRuntime.state as ModelRouterHealthState, message: rawRuntime.message },
    configError: value.configError as string | null,
  };
}

export function parseModelRouterHealth(value: unknown): ModelRouterHealth {
  if (!isRecord(value) || !hasExactKeys(value, ["state", "message"])) {
    throw new Error("Core Lite вернул некорректный результат проверки модели.");
  }
  if (typeof value.state !== "string" || !HEALTH_STATES.has(value.state as ModelRouterHealthState)) {
    throw new Error("Неизвестное состояние локальной модели.");
  }
  if (typeof value.message !== "string" || value.message.length === 0 || value.message.length > 256) {
    throw new Error("Некорректное сообщение состояния локальной модели.");
  }
  return { state: value.state as ModelRouterHealthState, message: value.message };
}

export function modelRouterHealthLabel(state: ModelRouterHealthState): string {
  switch (state) {
    case "disabled": return "Отключён";
    case "unavailable": return "Недоступен / не установлен";
    case "not_ready": return "Загрузка / не готов";
    case "ready": return "Готов";
    case "error": return "Ошибка проверки";
  }
}

export function modelRouterErrorMessage(error: unknown): string {
  const message = error instanceof Error ? error.message : String(error);
  if (message.includes("owner_session_expired") || message.includes("Owner session") ||
      message.includes("An authenticated owner session is required")) {
    return "Сессия владельца недействительна или истекла. Войдите снова.";
  }
  if (message.includes("model_busy")) {
    return "Сейчас выполняется генерация. Дождитесь её завершения и повторите изменение настроек.";
  }
  if (message.includes("Core Lite is not ready")) {
    return "Core Lite не готов. Настройки нельзя применить до восстановления Core Lite.";
  }
  if (message.includes("could not be restored")) {
    return "Не удалось применить настройки и восстановить прежнее состояние Core Lite. Проверьте состояние Desktop.";
  }
  return "Операция Model Router не выполнена. Проверьте состояние Core Lite и повторите попытку.";
}

export function isOwnerSessionExpired(error: unknown): boolean {
  const message = error instanceof Error ? error.message : String(error);
  return message.includes("owner_session_expired") ||
    message.includes("Owner session") ||
    message.includes("An authenticated owner session is required");
}
