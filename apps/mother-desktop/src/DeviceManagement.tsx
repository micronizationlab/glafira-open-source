import { invoke } from "@tauri-apps/api/core";
import { useCallback, useEffect, useState } from "react";
import {
  fetchAllDevices,
  deviceIdDisplay,
  buildDeviceGrantChangeRequest,
  deviceGrantStepUpAction,
  type Device,
  type DevicePage,
} from "./device-management";
const dateLabel = (value: string | null) => {
  if (!value) return "—";
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? value : date.toLocaleString();
};
const errorLabel = (reason: unknown) => {
  const value = reason instanceof Error ? reason.message : String(reason);
  if (value.includes("owner_session_required") || value.includes("owner_session_expired")) return "Сессия владельца завершена. Войдите снова.";
  if (value.includes("Owner password verification failed")) return "Неверный пароль владельца.";
  if (value.includes("Fresh owner authentication is required")) return "Подтвердите изменение прав ещё раз.";
  return value || "Операция не выполнена.";
};

export function DeviceManagementScreen({ coreStatus }: { coreStatus: string }) {
  const [devices, setDevices] = useState<Device[]>([]);
  const [loading, setLoading] = useState(false);
  const [refreshFailed, setRefreshFailed] = useState(false);
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [revokeTargetId, setRevokeTargetId] = useState<string | null>(null);
  const [revokePassword, setRevokePassword] = useState("");
  const [scopeTarget, setScopeTarget] = useState<{
    deviceId: string;
    scope: "device:projects:read" | "device:operations:write";
    enabled: boolean;
  } | null>(null);
  const [scopePassword, setScopePassword] = useState("");
  const refresh = useCallback(async (): Promise<boolean> => {
    if (coreStatus !== "ready") { setDevices([]); setRefreshFailed(false); return false; }
    setLoading(true); setError("");
    try {
      const inventory = await fetchAllDevices(({ limit, cursor }) =>
        invoke<DevicePage>("owner_list_devices", { limit, cursor: cursor ?? null })
      );
      setDevices(inventory);
      setRefreshFailed(false);
      return true;
    } catch (reason) {
      setDevices([]);
      setRefreshFailed(true);
      setError(errorLabel(reason));
      return false;
    } finally { setLoading(false); }
  }, [coreStatus]);
  useEffect(() => { void refresh(); }, [refresh]);

  const execute = async (device: Device, operation: () => Promise<unknown>, success: string) => {
    setBusy(device.device_id); setError(""); setNotice("");
    try {
      await operation();
      if (await refresh()) setNotice(success);
      else setNotice("");
    } catch (reason) { setError(errorLabel(reason)); }
    finally { setBusy(null); }
  };

  return <section className="panel device-management-panel" aria-label="Управление доверенными устройствами">
    <div className="panel-heading">
      <span className="panel-icon" aria-hidden="true">⌘</span>
      <div><h3>Доверенные устройства</h3><span>Подтверждение Android, права доступа и отзыв доверия</span></div>
      <button type="button" className="device-refresh" onClick={() => void refresh()} disabled={loading || coreStatus !== "ready"}>{loading ? "Обновление…" : "Обновить"}</button>
    </div>
    <p className="device-pairing-description">Новые устройства ожидают явного подтверждения владельцем. После подтверждения дополнительные права выключены до отдельного разрешения.</p>
    {error && <p className="owner-auth-error" role="alert">{error}</p>}
    {notice && <p className="owner-auth-success" role="status">{notice}</p>}
    {coreStatus !== "ready" ? <p role="status">Core Lite недоступно. Управление устройствами закрыто.</p>
      : refreshFailed ? <p role="alert">Не удалось получить актуальный список устройств. Управление временно недоступно.</p>
      : loading && devices.length === 0 ? <p role="status">Загрузка устройств из Core Lite…</p>
      : devices.length === 0 ? <p className="device-empty-state">Устройств пока нет. Создайте QR-код выше и отсканируйте его в GLAFIRA Android.</p>
      : <div className="device-list">{devices.map(device => {
        const isBusy = busy === device.device_id;
        return <article className="device-card" key={device.device_id}>
          <div className="device-card-heading"><div>
            <strong>{device.device_name || "Android-устройство"}</strong>
            <span className={`device-status device-status-${device.status}`}>{device.status === "pending" ? "Ожидает подтверждения" : device.status === "trusted" ? "Доверенное" : "Доступ отозван"}</span>
          </div><span className="device-created">Добавлено: {dateLabel(device.created_at)}</span></div>
          <dl className="device-metadata">
            <div><dt>{deviceIdDisplay(device.device_id).label}</dt><dd className="device-id-value">{deviceIdDisplay(device.device_id).value}</dd></div>
            <div><dt>Отпечаток ключа</dt><dd>{device.key_fingerprint}</dd></div>
            <div><dt>Последняя активность</dt><dd>{dateLabel(device.last_seen_at)}</dd></div>
          </dl>
          {device.status === "pending" && <div className="device-actions">
            <button type="button" className="auth-primary-button" disabled={isBusy} onClick={() => void execute(device, () => invoke("owner_approve_device", { deviceId: device.device_id }), "Устройство подтверждено. Дополнительные права выключены.")}>{isBusy ? "Обработка…" : "Подтвердить устройство"}</button>
          </div>}
          {device.status === "trusted" && <>
            <div className="device-scope-controls">
              <label><input type="checkbox" checked={device.shared_read_enabled} disabled={isBusy} onChange={event => {
                setScopeTarget({ deviceId: device.device_id, scope: "device:projects:read", enabled: event.target.checked });
                setScopePassword("");
                setRevokeTargetId(null);
                setRevokePassword("");
                setError("");
                setNotice("");
              }}/> Чтение общих проектов и задач</label>
              <label><input type="checkbox" checked={device.operations_write_enabled} disabled={isBusy} onChange={event => {
                setScopeTarget({ deviceId: device.device_id, scope: "device:operations:write", enabled: event.target.checked });
                setScopePassword("");
                setRevokeTargetId(null);
                setRevokePassword("");
                setError("");
                setNotice("");
              }}/> Создание, изменение и удаление проектов и задач</label>
            </div>
            {scopeTarget?.deviceId === device.device_id && <form className="device-revoke-step-up" onSubmit={event => {
              event.preventDefault();
              const target = scopeTarget;
              const password = scopePassword;
              setScopePassword("");
              setScopeTarget(null);
              void execute(
                device,
                () => invoke("owner_set_device_scope", buildDeviceGrantChangeRequest(
                  target.deviceId,
                  target.scope,
                  target.enabled,
                  password,
                )),
                target.enabled
                  ? "Право доступа включено. Android должен обновить сессию."
                  : "Право доступа выключено. Android должен обновить сессию.",
              );
            }}>
              <p>Для изменения права «{deviceGrantStepUpAction(scopeTarget.scope) === "device.shared_read" ? "чтение общих проектов и задач" : "изменение проектов и задач"}» устройства «{device.device_name}» подтвердите действие паролем владельца.</p>
              <label>Пароль владельца
                <input
                  type="password"
                  autoComplete="current-password"
                  minLength={12}
                  maxLength={1024}
                  required
                  value={scopePassword}
                  onChange={event => setScopePassword(event.target.value)}
                />
              </label>
              <div className="device-actions">
                <button type="submit" className="auth-primary-button" disabled={scopePassword.length < 12 || isBusy}>Подтвердить изменение прав</button>
                <button type="button" className="device-pairing-cancel" onClick={() => {
                  setScopeTarget(null);
                  setScopePassword("");
                }}>Отмена</button>
              </div>
            </form>}
            <div className="device-actions"><button type="button" className="device-pairing-cancel" disabled={isBusy} onClick={() => {
              setRevokeTargetId(device.device_id);
              setRevokePassword("");
              setScopeTarget(null);
              setScopePassword("");
              setError("");
              setNotice("");
            }}>{isBusy ? "Обработка…" : "Отозвать доступ"}</button></div>
            {revokeTargetId === device.device_id && <form className="device-revoke-step-up" onSubmit={event => {
              event.preventDefault();
              const password = revokePassword;
              setRevokePassword("");
              setRevokeTargetId(null);
              void execute(
                device,
                () => invoke("owner_revoke_device", { deviceId: device.device_id, password }),
                "Доступ отозван; активные сессии и разрешения закрыты.",
              );
            }}>
              <p>Для подтверждения отзыва доступа устройства «{device.device_name}» введите пароль владельца.</p>
              <label>Пароль владельца
                <input
                  type="password"
                  autoComplete="current-password"
                  minLength={12}
                  maxLength={1024}
                  required
                  value={revokePassword}
                  onChange={event => setRevokePassword(event.target.value)}
                />
              </label>
              <div className="device-actions">
                <button type="submit" className="auth-primary-button" disabled={revokePassword.length < 12 || isBusy}>Подтвердить отзыв</button>
                <button type="button" className="device-pairing-cancel" onClick={() => {
                  setRevokeTargetId(null);
                  setRevokePassword("");
                }}>Отмена</button>
              </div>
            </form>}
          </>}
        </article>;
      })}</div>}
  </section>;
}
