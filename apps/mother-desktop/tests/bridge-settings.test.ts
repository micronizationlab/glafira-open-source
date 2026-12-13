import test from "node:test";
import assert from "node:assert/strict";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { BridgeSettingsPanel, type BridgeSettingsPanelProps } from "../src/BridgeSettingsPanel.ts";
import {
  bridgeErrorMessage,
  parseBridgeDisableOutcome,
  parseBridgeRotationOutcome,
  parseBridgeTlsStatus,
  validateBridgeBind,
  type BridgeTlsStatus,
} from "../src/bridge-settings.ts";

const disabledStatus: BridgeTlsStatus = {
  state: "disabled",
  enabled: false,
  listener_ready: false,
  bind_host: null,
  bind_port: null,
  active_generation: null,
  configuration_error: null,
  certificate_sha256: null,
  not_valid_before: null,
  not_valid_after: null,
};

const readyStatus: BridgeTlsStatus = {
  state: "ready",
  enabled: true,
  listener_ready: true,
  bind_host: "192.168.1.10",
  bind_port: 8443,
  active_generation: "0123456789abcdef0123456789abcdef",
  configuration_error: null,
  certificate_sha256: "a".repeat(64),
  not_valid_before: "2026-12-01T00:00:00Z",
  not_valid_after: "2027-12-01T00:00:00Z",
};

function panelProps(overrides: Partial<BridgeSettingsPanelProps> = {}): BridgeSettingsPanelProps {
  return {
    status: disabledStatus,
    loading: false,
    busy: false,
    coreReady: true,
    error: "",
    notice: "",
    operationProgress: "",
    bindHost: "192.168.1.10",
    bindPort: "8443",
    bindError: "",
    pendingAction: null,
    onRefresh: () => {},
    onBindHostChange: () => {},
    onBindPortChange: () => {},
    onRequestEnable: () => {},
    onRequestRotate: () => {},
    onRequestDisable: () => {},
    onConfirmAction: () => {},
    onCancelAction: () => {},
    ...overrides,
  };
}

function renderPanel(overrides: Partial<BridgeSettingsPanelProps> = {}): string {
  return renderToStaticMarkup(createElement(BridgeSettingsPanel, panelProps(overrides)));
}

test("Bridge bind validation accepts a non-loopback IPv4 endpoint", () => {
  assert.deepEqual(validateBridgeBind("192.168.1.10", "8443"), {
    ok: true,
    host: "192.168.1.10",
    port: 8443,
  });
});

test("Bridge bind validation rejects loopback, unspecified, multicast and invalid ports", () => {
  assert.equal(validateBridgeBind("127.0.0.1", "8443").ok, false);
  assert.equal(validateBridgeBind("0.0.0.0", "8443").ok, false);
  assert.equal(validateBridgeBind("224.0.0.1", "8443").ok, false);
  assert.equal(validateBridgeBind("192.168.1.10", "0").ok, false);
  assert.equal(validateBridgeBind("192.168.1.10", "65536").ok, false);
  assert.equal(validateBridgeBind("localhost", "8443").ok, false);
  assert.equal(validateBridgeBind("192.168.001.10", "8443").ok, false);
});

test("Bridge status parser accepts explicit disabled and ready states", () => {
  assert.deepEqual(parseBridgeTlsStatus(disabledStatus), disabledStatus);
  assert.deepEqual(parseBridgeTlsStatus(readyStatus), readyStatus);
});

test("Bridge status parser fails closed for inconsistent readiness", () => {
  assert.throws(
    () => parseBridgeTlsStatus({ ...readyStatus, listener_ready: false }),
    /inconsistent ready Bridge status/,
  );
  assert.throws(
    () => parseBridgeTlsStatus({ ...disabledStatus, enabled: true }),
    /inconsistent disabled Bridge status/,
  );
});

test("Bridge rotation and disable parsers preserve cancellation and retained-generation outcomes", () => {
  assert.deepEqual(parseBridgeRotationOutcome({ cancelled: true }), { kind: "cancelled" });
  assert.deepEqual(
    parseBridgeRotationOutcome({
      enabled: true,
      generation: "0123456789abcdef",
      certificate_sha256: "b".repeat(64),
      previous_generation_retired: false,
    }),
    { kind: "enabled", previousGenerationRetired: false },
  );
  assert.deepEqual(parseBridgeDisableOutcome({ enabled: false, already_disabled: true }), {
    kind: "already_disabled",
  });
});

test("Bridge confirmation uses visible action styles and owner-session errors are explicit", () => {
  const html = renderPanel({ pendingAction: "enable" });
  assert.match(html, /class="bridge-primary-button"/);
  assert.match(
    bridgeErrorMessage("owner_session_required"),
    /Сессия владельца недействительна или истекла/,
  );
});

test("Bridge error messaging distinguishes rollback from an unknown activation outcome", () => {
  assert.match(bridgeErrorMessage("previous configuration restored"), /предыдущая конфигурация восстановлена/i);
  assert.match(bridgeErrorMessage("Bridge TLS activation outcome is unknown"), /Исход операции не подтверждён/i);
});

test("Bridge settings panel renders disabled-by-default state without certificate metadata", () => {
  const html = renderPanel();
  assert.match(html, /Отключён/);
  assert.match(html, /Listener выключен/);
  assert.match(html, /Включить и выбрать сертификат/);
  assert.doesNotMatch(html, /SHA-256 сертификата/);
});

test("Bridge settings panel displays verified listener readiness and public certificate fingerprint", () => {
  const html = renderPanel({ status: readyStatus });
  assert.match(html, /Готов/);
  assert.match(html, /192\.168\.1\.10:8443/);
  assert.match(html, new RegExp("a".repeat(64)));
  assert.match(html, /Сменить сертификат/);
  assert.match(html, /Подтверждена/);
  assert.doesNotMatch(html, /private_key/i);
});

test("Bridge settings panel shows degraded state and explicit disable confirmation", () => {
  const degraded: BridgeTlsStatus = {
    ...readyStatus,
    state: "degraded",
    listener_ready: false,
    configuration_error: "listener readiness mismatch",
  };
  const html = renderPanel({ status: degraded, pendingAction: "disable" });
  assert.match(html, /Деградированное состояние/);
  assert.match(html, /listener readiness mismatch/);
  assert.match(html, /Подтвердите отключение Bridge listener/);
  assert.match(html, /role="alertdialog"/);
  assert.match(html, /Отключить/);
  assert.doesNotMatch(html, /Сменить сертификат/);
});

test("Bridge settings panel never reports ready while status is unknown", () => {
  const html = renderPanel({ status: null, loading: false, error: "Core Lite unavailable" });
  assert.match(html, /Неизвестно/);
  assert.match(html, /Готовность не подтверждена/);
  assert.doesNotMatch(html, /Отключён/);
  assert.doesNotMatch(html, /Включить и выбрать сертификат/);
});
