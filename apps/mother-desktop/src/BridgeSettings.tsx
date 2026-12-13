import { useCallback, useEffect, useRef, useState } from "react";
import { invoke } from "@tauri-apps/api/core";
import { BridgeSettingsPanel, type BridgePendingAction } from "./BridgeSettingsPanel";
import {
  bridgeDisableMessage,
  bridgeErrorMessage,
  bridgeRotationMessage,
  parseBridgeDisableOutcome,
  parseBridgeRotationOutcome,
  parseBridgeTlsStatus,
  validateBridgeBind,
  type BridgeTlsStatus,
} from "./bridge-settings";

export function BridgeSettingsScreen({ coreStatus }: { coreStatus: string }) {
  const [status, setStatus] = useState<BridgeTlsStatus | null>(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [statusError, setStatusError] = useState("");
  const [operationError, setOperationError] = useState("");
  const [notice, setNotice] = useState("");
  const [operationProgress, setOperationProgress] = useState("");
  const [bindHost, setBindHost] = useState("");
  const [bindPort, setBindPort] = useState("8443");
  const [pendingAction, setPendingAction] = useState<BridgePendingAction>(null);
  const statusRequest = useRef(0);

  const refreshStatus = useCallback(async () => {
    const request = ++statusRequest.current;
    setLoading(true);
    setStatusError("");
    try {
      const value = await invoke<unknown>("owner_bridge_tls_status");
      const nextStatus = parseBridgeTlsStatus(value);
      if (request !== statusRequest.current) return;
      setStatus(nextStatus);
      if (nextStatus.enabled && nextStatus.bind_host && nextStatus.bind_port !== null) {
        setBindHost(nextStatus.bind_host);
        setBindPort(String(nextStatus.bind_port));
      }
    } catch (error) {
      if (request !== statusRequest.current) return;
      setStatus(null);
      setStatusError(bridgeErrorMessage(error));
    } finally {
      if (request === statusRequest.current) setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (coreStatus === "ready") {
      void refreshStatus();
    } else {
      statusRequest.current += 1;
      setStatus(null);
      setLoading(false);
      setStatusError("");
    }
  }, [coreStatus, refreshStatus]);

  const bindValidation = validateBridgeBind(bindHost, bindPort);
  const bindError = bindValidation.ok ? "" : bindValidation.error;
  const error = [statusError, operationError].filter(Boolean).join(" ");

  const confirmAction = async () => {
    if (!pendingAction || busy) return;

    if (pendingAction === "enable" && status?.state !== "disabled") {
      setOperationError("Фактическое состояние Bridge изменилось. Обновите статус перед включением.");
      setPendingAction(null);
      return;
    }
    if (pendingAction === "rotate" && (!status?.enabled || status.state === "degraded")) {
      setOperationError("Замена сертификата недоступна при текущем состоянии Bridge. Обновите статус или отключите listener.");
      setPendingAction(null);
      return;
    }
    if (pendingAction !== "disable" && !bindValidation.ok) {
      setOperationError(bindValidation.error);
      return;
    }
    if (pendingAction === "rotate" && status?.enabled) {
      const currentBind = validateBridgeBind(status.bind_host ?? "", String(status.bind_port ?? ""));
      if (!currentBind.ok || !bindValidation.ok ||
          currentBind.host !== bindValidation.host || currentBind.port !== bindValidation.port) {
        setOperationError("Для активного listener нельзя менять bind endpoint во время ротации сертификата.");
        return;
      }
    }

    const action = pendingAction;
    setBusy(true);
    setOperationError("");
    setNotice("");
    setOperationProgress(
      action === "disable"
        ? "Останавливаем listener и проверяем фактический результат в Core Lite."
        : "Откройте системные окна выбора сертификата и приватного ключа. После выбора Core Lite проверит TLS-пару и выполнит staged activation.",
    );

    try {
      if (action === "disable") {
        const result = parseBridgeDisableOutcome(
          await invoke<unknown>("owner_bridge_tls_disable"),
        );
        setNotice(bridgeDisableMessage(result));
      } else {
        const validation = bindValidation;
        if (!validation.ok) throw new Error(validation.error);
        const result = parseBridgeRotationOutcome(
          await invoke<unknown>("owner_bridge_tls_rotate", {
            bindHost: validation.host,
            bindPort: validation.port,
          }),
        );
        setNotice(bridgeRotationMessage(result));
      }
    } catch (error) {
      setOperationError(bridgeErrorMessage(error));
    } finally {
      setBusy(false);
      setOperationProgress("");
      setPendingAction(null);
      await refreshStatus();
    }
  };

  const requestRefresh = () => {
    setOperationError("");
    setNotice("");
    void refreshStatus();
  };

  return (
    <BridgeSettingsPanel
      status={status}
      loading={loading}
      busy={busy}
      coreReady={coreStatus === "ready"}
      error={error}
      notice={notice}
      operationProgress={operationProgress}
      bindHost={bindHost}
      bindPort={bindPort}
      bindError={bindError}
      pendingAction={pendingAction}
      onRefresh={requestRefresh}
      onBindHostChange={setBindHost}
      onBindPortChange={setBindPort}
      onRequestEnable={() => setPendingAction("enable")}
      onRequestRotate={() => setPendingAction("rotate")}
      onRequestDisable={() => setPendingAction("disable")}
      onConfirmAction={() => void confirmAction()}
      onCancelAction={() => setPendingAction(null)}
    />
  );
}
