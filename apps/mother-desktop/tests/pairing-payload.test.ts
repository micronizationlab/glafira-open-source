import assert from "node:assert/strict";
import test from "node:test";
import { buildPairingQrPayload } from "../src/pairing-payload.ts";

const validChallenge = {
  pairing_code: "a".repeat(32),
  challenge: "b".repeat(43),
  expires_at: "2026-12-09T12:05:00Z",
  bridge_url: "https://192.0.2.10:8765",
  certificate_sha256: `sha256:${"c".repeat(64)}`,
};

test("pairing QR payload contains only the one-time claim and TLS trust descriptor", () => {
  const payload = JSON.parse(buildPairingQrPayload(validChallenge));
  assert.deepEqual(Object.keys(payload).sort(), [
    "bridge_url",
    "certificate_sha256",
    "challenge",
    "expires_at",
    "pairing_code",
    "protocol",
  ]);
  assert.equal(payload.protocol, "glafira.device-pairing.v1");
  assert.equal(payload.bridge_url, validChallenge.bridge_url);
  assert.equal(payload.certificate_sha256, validChallenge.certificate_sha256);
  assert.equal(payload.pairing_code, validChallenge.pairing_code);
  assert.equal(payload.challenge, validChallenge.challenge);
});

test("pairing QR payload rejects cleartext endpoints and malformed certificate pins", () => {
  assert.throws(() =>
    buildPairingQrPayload({ ...validChallenge, bridge_url: "http://192.0.2.10:8765" }),
  );
  assert.throws(() =>
    buildPairingQrPayload({ ...validChallenge, certificate_sha256: "sha256:1234" }),
  );
});

test("pairing QR payload accepts an explicitly configured default HTTPS port", () => {
  const payload = JSON.parse(
    buildPairingQrPayload({ ...validChallenge, bridge_url: "https://192.0.2.10:443" }),
  );
  assert.equal(payload.bridge_url, "https://192.0.2.10");
  assert.throws(() =>
    buildPairingQrPayload({ ...validChallenge, bridge_url: "https://192.0.2.10" }),
  );
});

test("pairing QR payload rejects credentials and query strings in the endpoint", () => {
  assert.throws(() =>
    buildPairingQrPayload({ ...validChallenge, bridge_url: "https://user:pass@192.0.2.10:8765" }),
  );
  assert.throws(() =>
    buildPairingQrPayload({ ...validChallenge, bridge_url: "https://192.0.2.10:8765?token=x" }),
  );
});
