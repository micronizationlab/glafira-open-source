import { invoke } from "@tauri-apps/api/core";
import { useCallback, useEffect, useState } from "react";

type Device = {
  device_id: string; device_name: string; key_fingerprint: string;
  status: "pending" | "trusted" | "revoked"; created_at: string;
  last_seen_at: string | null; operations_write_enabled: boolean; shared_read_enabled: boolean;
};
type DevicePage = { devices: Device[]; next_cursor?: string };
const dateLabel = (value: string | null) => {
  if (!value) return "—";
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? value : date.toLocaleString();
};
const errorLabel = (reason: unknown) => {
  const value = reason instanceof Error ? reason.message : String(reason);
  if (value.includes("owner_session_required") || value.includes("owner_session_expired")) return "Сессия владельца завершена. Войдите снова.";
  return value || "Операция не выполнена.";
};

export function DeviceManagementScreen({ coreStatus }: { coreStatus: string }) {
  const [devices, setDevices] = useState<Device[]>([]);
  const [loading, setLoading] = useState(false);
  const [refreshFailed, setRefreshFailed] = useState(false);
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const refresh = useCallback(async (): Promise<boolean> => {
    if (coreStatus !== "ready") { setDevices([]); setRefreshFailed(false); return false; }
    setLoading(true); setError("");
    try {
      const page = await invoke<DevicePage>("owner_list_devices");
      if (!page || !Array.isArray(page.devices)) throw new Error("Core Lite вернул некорректный список устройств.");
      setDevices(page.devices);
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
            <div><dt>Отпечаток ключа</dt><dd>{device.key_fingerprint}</dd></div>
            <div><dt>Последняя активность</dt><dd>{dateLabel(device.last_seen_at)}</dd></div>
          </dl>
          {device.status === "pending" && <div className="device-actions">
            <button type="button" className="auth-primary-button" disabled={isBusy} onClick={() => void execute(device, () => invoke("owner_approve_device", { deviceId: device.device_id }), "Устройство подтверждено. Дополнительные права выключены.")}>{isBusy ? "Обработка…" : "Подтвердить устройство"}</button>
          </div>}
          {device.status === "trusted" && <>
            <div className="device-scope-controls">
              <label><input type="checkbox" checked={device.shared_read_enabled} disabled={isBusy} onChange={event => void execute(device, () => invoke("owner_set_device_scope", { deviceId: device.device_id, scope: "device:projects:read", enabled: event.target.checked }), "Права чтения обновлены. Android должен обновить сессию.")}/> Чтение общих проектов и задач</label>
              <label><input type="checkbox" checked={device.operations_write_enabled} disabled={isBusy} onChange={event => void execute(device, () => invoke("owner_set_device_scope", { deviceId: device.device_id, scope: "device:operations:write", enabled: event.target.checked }), "Права изменения обновлены. Android должен обновить сессию.")}/> Создание, изменение и удаление проектов и задач</label>
            </div>
            <div className="device-actions"><button type="button" className="device-pairing-cancel" disabled={isBusy} onClick={() => {
              if (window.confirm(`Отозвать доступ устройства «${device.device_name}»? Все активные сессии будут закрыты.`)) void execute(device, () => invoke("owner_revoke_device", { deviceId: device.device_id }), "Доступ отозван; активные сессии закрыты.");
            }}>{isBusy ? "Обработка…" : "Отозвать доступ"}</button></div>
          </>}
        </article>;
      })}</div>}
  </section>;
}
