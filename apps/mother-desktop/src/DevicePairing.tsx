import { invoke } from "@tauri-apps/api/core";
import { useEffect, useMemo, useRef, useState } from "react";
import { buildPairingQrPayload, type OwnerPairingChallenge } from "./pairing-payload";
import { qrcodegen } from "./vendor/qrcodegen";

const QR_BORDER = 4;

function createQrMatrix(value: string): { size: number; path: string } {
  const qr = qrcodegen.QrCode.encodeText(value, qrcodegen.QrCode.Ecc.MEDIUM);
  const size = qr.size + QR_BORDER * 2;
  const modules: string[] = [];
  for (let y = 0; y < qr.size; y += 1) {
    for (let x = 0; x < qr.size; x += 1) {
      if (qr.getModule(x, y)) {
        modules.push(`M${x + QR_BORDER} ${y + QR_BORDER}h1v1h-1z`);
      }
    }
  }
  return { size, path: modules.join(" ") };
}

function PairingQrCode({ value }: { value: string }) {
  const qr = useMemo(() => createQrMatrix(value), [value]);
  return (
    <svg
      className="device-pairing-qr"
      viewBox={`0 0 ${qr.size} ${qr.size}`}
      role="img"
      aria-label="QR-код защищённого сопряжения устройства"
      shapeRendering="crispEdges"
    >
      <rect width={qr.size} height={qr.size} fill="#ffffff" />
      <path d={qr.path} fill="#14251b" />
    </svg>
  );
}

function errorMessage(error: unknown): string {
  const message = error instanceof Error ? error.message : String(error);
  if (message.includes("Bridge is not configured")) {
    return "Для сопряжения сначала включите TLS Bridge в настройках Core Lite.";
  }
  if (message.includes("owner_session_required") || message.includes("owner_session_expired")) {
    return "Сессия владельца завершена. Войдите снова.";
  }
  return message || "Не удалось создать QR-код сопряжения.";
}

function formatRemaining(seconds: number): string {
  const minutes = Math.floor(seconds / 60);
  const remainder = seconds % 60;
  return `${minutes}:${String(remainder).padStart(2, "0")}`;
}

export function DevicePairingScreen() {
  const [challenge, setChallenge] = useState<OwnerPairingChallenge | null>(null);
  const [remainingSeconds, setRemainingSeconds] = useState(0);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const activeChallengeRef = useRef(false);
  const mountedRef = useRef(false);

  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
      if (activeChallengeRef.current) {
        activeChallengeRef.current = false;
        void invoke<number>("owner_cancel_device_pairing").catch(() => undefined);
      }
    };
  }, []);

  const payload = useMemo(
    () => (challenge ? buildPairingQrPayload(challenge) : null),
    [challenge],
  );

  useEffect(() => {
    if (!challenge) {
      setRemainingSeconds(0);
      return;
    }
    const updateRemaining = () => {
      const expiresAt = Date.parse(challenge.expires_at);
      const remaining = Math.ceil((expiresAt - Date.now()) / 1000);
      if (!Number.isFinite(remaining) || remaining <= 0) {
        activeChallengeRef.current = false;
        void invoke<number>("owner_cancel_device_pairing").catch(() => undefined);
        setChallenge(null);
        setNotice("Срок действия QR-кода истёк. Создайте новый код.");
        return;
      }
      setRemainingSeconds(remaining);
    };
    updateRemaining();
    const timer = window.setInterval(updateRemaining, 1000);
    return () => window.clearInterval(timer);
  }, [challenge]);

  const startPairing = async () => {
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const next = await invoke<OwnerPairingChallenge>("owner_start_device_pairing");
      if (!mountedRef.current) {
        void invoke<number>("owner_cancel_device_pairing").catch(() => undefined);
        return;
      }
      buildPairingQrPayload(next);
      activeChallengeRef.current = true;
      setChallenge(next);
    } catch (reason) {
      setError(errorMessage(reason));
    } finally {
      setBusy(false);
    }
  };

  const cancelPairing = async () => {
    setBusy(true);
    setError(null);
    try {
      const cancelled = await invoke<number>("owner_cancel_device_pairing");
      activeChallengeRef.current = false;
      setChallenge(null);
      setNotice(
        cancelled > 0
          ? "Запрос на сопряжение отменён."
          : "Активный запрос сопряжения уже отсутствует: он истёк или был использован.",
      );
    } catch (reason) {
      setError(errorMessage(reason));
    } finally {
      setBusy(false);
    }
  };

  return (
    <section className="panel device-pairing-panel">
      <div className="panel-heading">
        <span className="panel-icon" aria-hidden="true">⌁</span>
        <div>
          <h3>Сопряжение нового устройства</h3>
          <span>Защищённое подключение Android к Windows Mother</span>
        </div>
      </div>
      <p className="device-pairing-description">
        Создайте одноразовый QR-код. В нём находятся адрес TLS Bridge, отпечаток
        сертификата и короткоживущий challenge. Код не содержит сессию владельца
        и автоматически истекает.
      </p>

      {error && <p className="owner-auth-error" role="alert">{error}</p>}
      {notice && <p className="owner-auth-success" role="status">{notice}</p>}

      {!challenge ? (
        <button
          className="auth-primary-button device-pairing-start"
          type="button"
          onClick={() => void startPairing()}
          disabled={busy}
        >
          {busy ? "Создание QR-кода…" : "Создать QR-код"}
        </button>
      ) : (
        <div className="device-pairing-active">
          <div className="device-pairing-qr-frame">
            {payload && <PairingQrCode value={payload} />}
          </div>
          <div className="device-pairing-details">
            <strong>QR-код для защищённого Android-сопряжения</strong>
            <p>Срок действия: {formatRemaining(remainingSeconds)}</p>
            <p>Откройте GLAFIRA Android, выберите сопряжение устройства и отсканируйте этот код.</p>
            <p className="device-pairing-endpoint">{challenge.bridge_url}</p>
            <p className="device-pairing-fingerprint">
              TLS pin: {challenge.certificate_sha256}
            </p>
            <button
              className="device-pairing-cancel"
              type="button"
              onClick={() => void cancelPairing()}
              disabled={busy}
            >
              {busy ? "Отмена…" : "Отменить сопряжение"}
            </button>
          </div>
        </div>
      )}
    </section>
  );
}
