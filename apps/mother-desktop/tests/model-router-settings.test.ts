import test from "node:test";
import assert from "node:assert/strict";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { ModelRouterSettingsPanel, type ModelRouterSettingsPanelProps } from "../src/ModelRouterSettingsPanel.ts";
import {
  DEFAULT_MODEL_ROUTER_SETTINGS,
  modelRouterErrorMessage,
  modelRouterHealthLabel,
  parseModelRouterHealth,
  parseModelRouterSettingsStatus,
  validateModelRouterSettings,
  type ModelRouterSettingsStatus,
} from "../src/model-router-settings.ts";

const disabledStatus: ModelRouterSettingsStatus = {
  settings: { ...DEFAULT_MODEL_ROUTER_SETTINGS },
  runtime: { state: "disabled", message: "Local model adapter is disabled." },
  configError: null,
};

const readyStatus: ModelRouterSettingsStatus = {
  settings: {
    schemaVersion: 1,
    enabled: true,
    port: 8080,
    model: "qwen2.5-1.5b",
    timeoutSeconds: 90,
  },
  runtime: { state: "ready", message: "Local model runtime is ready." },
  configError: null,
};

function panelProps(overrides: Partial<ModelRouterSettingsPanelProps> = {}): ModelRouterSettingsPanelProps {
  return {
    status: disabledStatus,
    loading: false,
    busy: false,
    coreReady: true,
    canHealthCheck: false,
    error: "",
    notice: "",
    operationProgress: "",
    enabled: false,
    port: "8080",
    model: "local-model",
    timeoutSeconds: "120",
    fieldError: "",
    onRefresh: () => {},
    onEnabledChange: () => {},
    onPortChange: () => {},
    onModelChange: () => {},
    onTimeoutChange: () => {},
    onHealthCheck: () => {},
    onSave: () => {},
    onDisable: () => {},
    ...overrides,
  };
}

function renderPanel(overrides: Partial<ModelRouterSettingsPanelProps> = {}): string {
  return renderToStaticMarkup(createElement(ModelRouterSettingsPanel, panelProps(overrides)));
}

test("local Model Router settings default to disabled and validate bounded loopback inputs", () => {
  assert.equal(validateModelRouterSettings(DEFAULT_MODEL_ROUTER_SETTINGS), null);
  assert.equal(validateModelRouterSettings({ ...readyStatus.settings, port: 0 }), "Порт должен быть целым числом от 1 до 65535.");
  assert.equal(validateModelRouterSettings({ ...readyStatus.settings, port: 65536 }) !== null, true);
  assert.equal(validateModelRouterSettings({ ...readyStatus.settings, model: "model with spaces" }) !== null, true);
  assert.equal(validateModelRouterSettings({ ...readyStatus.settings, timeoutSeconds: 601 }) !== null, true);
});

test("settings parser rejects unknown keys including accidental secret fields", () => {
  assert.throws(() => parseModelRouterSettingsStatus({
    ...disabledStatus,
    settings: { ...disabledStatus.settings, apiKey: "must-not-be-accepted" },
  }), /Формат настроек/);
});

test("settings parser accepts only explicit runtime states and bounded messages", () => {
  assert.deepEqual(parseModelRouterSettingsStatus(readyStatus), readyStatus);
  assert.deepEqual(parseModelRouterHealth({ state: "ready", message: "ready" }), {
    state: "ready",
    message: "ready",
  });
  assert.throws(() => parseModelRouterHealth({ state: "online", message: "ready" }), /Неизвестное состояние/);
  assert.throws(() => parseModelRouterHealth({ state: "ready", message: "x".repeat(257) }), /Некорректное сообщение/);
});

test("runtime labels distinguish disabled, unavailable, loading and ready", () => {
  assert.equal(modelRouterHealthLabel("disabled"), "Отключён");
  assert.equal(modelRouterHealthLabel("unavailable"), "Недоступен / не установлен");
  assert.equal(modelRouterHealthLabel("not_ready"), "Загрузка / не готов");
  assert.equal(modelRouterHealthLabel("ready"), "Готов");
  assert.equal(modelRouterHealthLabel("error"), "Ошибка проверки");
});

test("owner settings panel renders safe disabled default without external provider fallback", () => {
  const html = renderPanel();
  assert.match(html, /Отключён/);
  assert.match(html, /Включить локальный адаптер/);
  assert.match(html, /127\.0\.0\.1/);
  assert.match(html, /облачный fallback не используются/);
  assert.match(html, /Проверить runtime/);
});

test("owner settings panel displays ready local runtime and explicit health action", () => {
  const html = renderPanel({
    status: readyStatus,
    enabled: true,
    canHealthCheck: true,
    port: "8080",
    model: "qwen2.5-1.5b",
    timeoutSeconds: "90",
  });
  assert.match(html, /Готов/);
  assert.match(html, /http:\/\/127\.0\.0\.1:8080\/v1/);
  assert.match(html, /Отключить адаптер/);
  assert.doesNotMatch(html, /apiKey|private_key/i);
});


test("unsaved settings are labeled and cannot trigger a probe against the old configuration", () => {
  const html = renderPanel({
    status: readyStatus,
    enabled: true,
    model: "different-unsaved-model",
    canHealthCheck: false,
  });
  assert.match(html, /Есть несохранённые изменения/);
  assert.match(html, /Проверить runtime<\/button>/);
  assert.match(html, /disabled=""[^>]*>Проверить runtime/);
});

test("owner settings panel never claims readiness when Core Lite is unavailable", () => {
  const html = renderPanel({ coreReady: false, status: null, loading: false });
  assert.match(html, /Неизвестно/);
  assert.match(html, /Готовность не подтверждена/);
  assert.match(html, /disabled/);
});

test("owner session and model busy errors remain explicit", () => {
  assert.match(modelRouterErrorMessage("owner_session_expired"), /Сессия владельца недействительна/);
  assert.match(modelRouterErrorMessage("model_busy"), /выполняется генерация/);
});
