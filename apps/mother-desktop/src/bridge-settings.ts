export type BridgeTlsState =
  | "disabled"
  | "configured_not_ready"
  | "ready"
  | "degraded";

export interface BridgeTlsStatus {
  state: BridgeTlsState;
  enabled: boolean;
  listener_ready: boolean;
  bind_host: string | null;
  bind_port: number | null;
  active_generation: string | null;
  configuration_error: string | null;
  certificate_sha256: string | null;
  not_valid_before: string | null;
  not_valid_after: string | null;
}

export type BridgeBindValidation =
  | { ok: true; host: string; port: number }
  | { ok: false; error: string };

export type BridgeRotationOutcome =
  | { kind: "cancelled" }
  | { kind: "enabled"; previousGenerationRetired: boolean };

export type BridgeDisableOutcome =
  | { kind: "already_disabled" }
  | { kind: "disabled"; previousGenerationRetired: boolean };

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function optionalString(value: unknown, field: string): string | null {
  if (value === null || value === undefined) return null;
  if (typeof value !== "string") {
    throw new Error(`Core Lite returned invalid Bridge field: ${field}`);
  }
  return value;
}

function validUtcDate(value: string | null): boolean {
  return value !== null && Number.isFinite(Date.parse(value));
}

export function validateBridgeBind(hostValue: string, portValue: string): BridgeBindValidation {
  const host = hostValue.trim();
  if (!host || host !== hostValue) {
    return { ok: false, error: "Укажите IPv4-адрес для Bridge listener." };
  }

  const octets = host.split(".");
  if (
    octets.length !== 4 ||
    octets.some((part) => !/^\d{1,3}$/.test(part)) ||
    octets.some((part) => String(Number(part)) !== part || Number(part) > 255)
  ) {
    return { ok: false, error: "Нужен корректный IPv4-адрес без имени хоста." };
  }

  const values = octets.map(Number);
  const loopback = values[0] === 127;
  const unspecified = values.every((value) => value === 0);
  const multicast = values[0] >= 224 && values[0] <= 239;
  if (loopback || unspecified || multicast) {
    return {
      ok: false,
      error: "Bridge listener требует IPv4-адрес, отличный от loopback, unspecified и multicast.",
    };
  }

  if (!/^\d+$/.test(portValue)) {
    return { ok: false, error: "Порт должен быть целым числом от 1 до 65535." };
  }
  const port = Number(portValue);
  if (!Number.isSafeInteger(port) || port < 1 || port > 65535) {
    return { ok: false, error: "Порт должен быть целым числом от 1 до 65535." };
  }

  return { ok: true, host, port };
}

export function parseBridgeTlsStatus(value: unknown): BridgeTlsStatus {
  if (!isRecord(value)) throw new Error("Core Lite returned invalid Bridge TLS status.");

  const state = value.state;
  const enabled = value.enabled;
  const listenerReady = value.listener_ready;
  if (
    !["disabled", "configured_not_ready", "ready", "degraded"].includes(String(state)) ||
    typeof enabled !== "boolean" ||
    typeof listenerReady !== "boolean"
  ) {
    throw new Error("Core Lite returned an incomplete Bridge TLS status.");
  }

  const bindHost = optionalString(value.bind_host, "bind_host");
  const generation = optionalString(value.active_generation, "active_generation");
  const configurationError = optionalString(value.configuration_error, "configuration_error");
  const fingerprint = optionalString(value.certificate_sha256, "certificate_sha256");
  const notBefore = optionalString(value.not_valid_before, "not_valid_before");
  const notAfter = optionalString(value.not_valid_after, "not_valid_after");
  const bindPortValue = value.bind_port;
  const bindPort = bindPortValue === null || bindPortValue === undefined
    ? null
    : typeof bindPortValue === "number" && Number.isInteger(bindPortValue)
      ? bindPortValue
      : null;

  if (bindPortValue !== null && bindPortValue !== undefined && bindPort === null) {
    throw new Error("Core Lite returned an invalid Bridge listener port.");
  }

  if (!enabled) {
    if (
      state !== "disabled" ||
      listenerReady ||
      bindHost !== null ||
      bindPort !== null ||
      generation !== null ||
      fingerprint !== null ||
      notBefore !== null ||
      notAfter !== null
    ) {
      throw new Error("Core Lite returned an inconsistent disabled Bridge status.");
    }
  } else {
    if (state === "disabled") {
      throw new Error("Core Lite returned an inconsistent disabled Bridge status.");
    }
    if (
      bindHost === null ||
      bindPort === null ||
      generation === null ||
      fingerprint === null ||
      !/^[0-9a-f]{64}$/i.test(fingerprint) ||
      !validUtcDate(notBefore) ||
      !validUtcDate(notAfter)
    ) {
      throw new Error("Core Lite returned incomplete active Bridge TLS metadata.");
    }
    const bind = validateBridgeBind(bindHost, String(bindPort));
    if (!bind.ok) throw new Error("Core Lite returned an invalid Bridge bind address.");
    if (state === "ready" && (!listenerReady || configurationError !== null)) {
      throw new Error("Core Lite returned an inconsistent ready Bridge status.");
    }
    if (state === "configured_not_ready" && (listenerReady || configurationError !== null)) {
      throw new Error("Core Lite returned an inconsistent not-ready Bridge status.");
    }
    if (state === "degraded" && listenerReady && configurationError === null) {
      throw new Error("Core Lite returned an inconsistent degraded Bridge status.");
    }
  }

  return {
    state: state as BridgeTlsState,
    enabled,
    listener_ready: listenerReady,
    bind_host: bindHost,
    bind_port: bindPort,
    active_generation: generation,
    configuration_error: configurationError,
    certificate_sha256: fingerprint,
    not_valid_before: notBefore,
    not_valid_after: notAfter,
  };
}

export function parseBridgeRotationOutcome(value: unknown): BridgeRotationOutcome {
  if (!isRecord(value)) throw new Error("Native Bridge rotation returned an invalid result.");
  if (value.cancelled === true) return { kind: "cancelled" };
  if (
    value.enabled !== true ||
    typeof value.generation !== "string" ||
    value.generation.length === 0 ||
    typeof value.certificate_sha256 !== "string" ||
    !/^[0-9a-f]{64}$/i.test(value.certificate_sha256) ||
    typeof value.previous_generation_retired !== "boolean"
  ) {
    throw new Error("Native Bridge rotation returned incomplete activation metadata.");
  }
  return {
    kind: "enabled",
    previousGenerationRetired: value.previous_generation_retired,
  };
}

export function parseBridgeDisableOutcome(value: unknown): BridgeDisableOutcome {
  if (!isRecord(value) || value.enabled !== false) {
    throw new Error("Native Bridge disable returned an invalid result.");
  }
  if (value.already_disabled === true) return { kind: "already_disabled" };
  if (typeof value.previous_generation_retired !== "boolean") {
    throw new Error("Native Bridge disable returned incomplete retirement metadata.");
  }
  return {
    kind: "disabled",
    previousGenerationRetired: value.previous_generation_retired,
  };
}

export function bridgeStateLabel(state: BridgeTlsState): string {
  switch (state) {
    case "disabled":
      return "Отключён";
    case "configured_not_ready":
      return "Настроен, но не готов";
    case "ready":
      return "Готов";
    case "degraded":
      return "Деградированное состояние";
  }
}

export function bridgeErrorMessage(error: unknown): string {
  const raw = typeof error === "string"
    ? error
    : error instanceof Error
      ? error.message
      : String(error);
  if (/owner session is invalid|owner_session_required|owner session.*expired/i.test(raw)) {
    return "Сессия владельца недействительна или истекла. Повторно войдите в GLAFIRA.";
  }
  if (/rollback|previous configuration restored|restored/i.test(raw)) {
    return `Изменение не применено: предыдущая конфигурация восстановлена. Фактическое состояние будет обновлено. ${raw}`;
  }
  if (/outcome is unknown|outcome is inconsistent|outcome.*unknown/i.test(raw)) {
    return `Исход операции не подтверждён. Не повторяйте действие до проверки состояния Bridge. ${raw}`;
  }
  return raw || "Не удалось выполнить операцию Bridge.";
}

export function bridgeRotationMessage(outcome: BridgeRotationOutcome): string {
  if (outcome.kind === "cancelled") {
    return "Выбор сертификата или ключа отменён. Текущее состояние Bridge не изменено.";
  }
  return outcome.previousGenerationRetired
    ? "Новая TLS-конфигурация активирована; предыдущая генерация выведена из обращения."
    : "Новая TLS-конфигурация активирована; предыдущая генерация сохранена для безопасного завершения.";
}

export function bridgeDisableMessage(outcome: BridgeDisableOutcome): string {
  if (outcome.kind === "already_disabled") return "Bridge listener уже был отключён.";
  return outcome.previousGenerationRetired
    ? "Bridge listener отключён; предыдущая TLS-генерация выведена из обращения."
    : "Bridge listener отключён; предыдущая TLS-генерация сохранена.";
}

export function formatBridgeUtc(value: string): string {
  const date = new Date(value);
  if (!Number.isFinite(date.getTime())) return value;
  return `${new Intl.DateTimeFormat("ru-RU", {
    dateStyle: "medium",
    timeStyle: "short",
    timeZone: "UTC",
  }).format(date)} UTC`;
}
