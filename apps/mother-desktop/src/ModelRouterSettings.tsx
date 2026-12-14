import { useCallback, useEffect, useRef, useState } from "react";
import { invoke } from "@tauri-apps/api/core";
import { ModelRouterSettingsPanel } from "./ModelRouterSettingsPanel";
import {
  DEFAULT_MODEL_ROUTER_SETTINGS,
  isOwnerSessionExpired,
  modelRouterErrorMessage,
  parseModelRouterHealth,
  parseModelRouterSettingsStatus,
  validateModelRouterSettings,
  type ModelRouterSettings,
  type ModelRouterSettingsStatus,
} from "./model-router-settings.ts";

export function ModelRouterSettingsScreen({
  coreStatus,
  onSessionExpired,
}: {
  coreStatus: string;
  onSessionExpired: () => void;
}) {
  const [status, setStatus] = useState<ModelRouterSettingsStatus | null>(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [statusError, setStatusError] = useState("");
  const [operationError, setOperationError] = useState("");
  const [notice, setNotice] = useState("");
  const [operationProgress, setOperationProgress] = useState("");
  const [enabled, setEnabled] = useState(DEFAULT_MODEL_ROUTER_SETTINGS.enabled);
  const [port, setPort] = useState(String(DEFAULT_MODEL_ROUTER_SETTINGS.port));
  const [model, setModel] = useState(DEFAULT_MODEL_ROUTER_SETTINGS.model);
  const [timeoutSeconds, setTimeoutSeconds] = useState(String(DEFAULT_MODEL_ROUTER_SETTINGS.timeoutSeconds));
  const statusRequest = useRef(0);
  const onSessionExpiredRef = useRef(onSessionExpired);

  useEffect(() => {
    onSessionExpiredRef.current = onSessionExpired;
  }, []);

  const refreshStatus = useCallback(async () => {
    const request = ++statusRequest.current;
    setLoading(true);
    setStatusError("");
    try {
      const value = await invoke<unknown>("owner_model_settings_get");
      const next = parseModelRouterSettingsStatus(value);
      if (request !== statusRequest.current) return;
      setStatus(next);
      setEnabled(next.settings.enabled);
      setPort(String(next.settings.port));
      setModel(next.settings.model);
      setTimeoutSeconds(String(next.settings.timeoutSeconds));
    } catch (error) {
      if (request !== statusRequest.current) return;
      setStatus(null);
      setStatusError(modelRouterErrorMessage(error));
      if (isOwnerSessionExpired(error)) onSessionExpiredRef.current();
    } finally {
      if (request === statusRequest.current) setLoading(false);
    }
  }, [onSessionExpired]);

  useEffect(() => {
    if (coreStatus === "ready") {
      void refreshStatus();
    } else {
      statusRequest.current += 1;
      setStatus(null);
      setLoading(false);
      setStatusError("");
    }
    return () => { statusRequest.current += 1; };
  }, [coreStatus, refreshStatus]);

  const settingsFromForm = (): ModelRouterSettings => ({
    schemaVersion: 1,
    enabled,
    port: /^\d+$/.test(port.trim()) ? Number(port) : Number.NaN,
    model,
    timeoutSeconds: /^\d+$/.test(timeoutSeconds.trim()) ? Number(timeoutSeconds) : Number.NaN,
  });
  const draft = settingsFromForm();
  const fieldError = validateModelRouterSettings(draft) ?? "";
  const hasUnsavedSettings = !status ||
    status.settings.enabled !== draft.enabled ||
    status.settings.port !== draft.port ||
    status.settings.model !== draft.model ||
    status.settings.timeoutSeconds !== draft.timeoutSeconds;
  const canHealthCheck = Boolean(status?.settings.enabled && enabled && !hasUnsavedSettings);

  const applySettings = async (nextSettings: ModelRouterSettings) => {
    if (busy || loading || coreStatus !== "ready") return;
    const validation = validateModelRouterSettings(nextSettings);
    if (validation) {
      setOperationError(validation);
      return;
    }
    setBusy(true);
    setOperationError("");
    setStatusError("");
    setNotice("");
    setOperationProgress("Перезапускаем Core Lite с новой конфигурацией. Готовность модели пока не считается подтверждённой.");
    statusRequest.current += 1;
    try {
      const value = await invoke<unknown>("owner_model_settings_save", { settings: nextSettings });
      const next = parseModelRouterSettingsStatus(value);
      setStatus(next);
      setEnabled(next.settings.enabled);
      setPort(String(next.settings.port));
      setModel(next.settings.model);
      setTimeoutSeconds(String(next.settings.timeoutSeconds));
      setNotice(next.settings.enabled
        ? "Настройки сохранены и применены. Выполните отдельную проверку runtime, прежде чем считать модель готовой."
        : "Локальный адаптер отключён. Core Lite продолжает работать без модели.");
    } catch (error) {
      setStatus((current) => current
        ? { ...current, runtime: { state: "error", message: "Core Lite runtime state could not be confirmed." } }
        : current);
      setOperationError(modelRouterErrorMessage(error));
      if (isOwnerSessionExpired(error)) onSessionExpiredRef.current();
    } finally {
      setBusy(false);
      setOperationProgress("");
    }
  };

  const runHealthCheck = async () => {
    if (busy || loading || coreStatus !== "ready" || !canHealthCheck) return;
    setBusy(true);
    setOperationError("");
    setNotice("");
    setOperationProgress("Проверяем только локальный health endpoint. Prompt и генерация не отправляются.");
    try {
      const health = parseModelRouterHealth(await invoke<unknown>("owner_model_health"));
      setStatus((current) => current
        ? { ...current, runtime: health }
        : {
            settings: draft,
            runtime: health,
            configError: null,
          });
      setNotice(health.state === "ready"
        ? "Core Lite подтвердил готовность локального runtime."
        : "Core Lite не подтвердил готовность локального runtime. Автоматическое включение или fallback не выполняется.");
    } catch (error) {
      setStatus((current) => current
        ? { ...current, runtime: { state: "error", message: "Core Lite runtime state could not be confirmed." } }
        : current);
      setOperationError(modelRouterErrorMessage(error));
      if (isOwnerSessionExpired(error)) onSessionExpiredRef.current();
    } finally {
      setBusy(false);
      setOperationProgress("");
    }
  };

  const disableAdapter = () => {
    const lastValid = status?.settings ?? DEFAULT_MODEL_ROUTER_SETTINGS;
    void applySettings({ ...lastValid, enabled: false });
  };

  return (
    <ModelRouterSettingsPanel
      status={status}
      loading={loading}
      busy={busy}
      coreReady={coreStatus === "ready"}
      canHealthCheck={canHealthCheck}
      error={[statusError, operationError].filter(Boolean).join(" ")}
      notice={notice}
      operationProgress={operationProgress}
      enabled={enabled}
      port={port}
      model={model}
      timeoutSeconds={timeoutSeconds}
      fieldError={fieldError}
      onRefresh={() => void refreshStatus()}
      onEnabledChange={setEnabled}
      onPortChange={setPort}
      onModelChange={setModel}
      onTimeoutChange={setTimeoutSeconds}
      onHealthCheck={() => void runHealthCheck()}
      onSave={() => void applySettings(settingsFromForm())}
      onDisable={disableAdapter}
    />
  );
}
