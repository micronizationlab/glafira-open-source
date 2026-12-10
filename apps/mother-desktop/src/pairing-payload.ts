export interface OwnerPairingChallenge {
  pairing_code: string;
  challenge: string;
  expires_at: string;
  bridge_url: string;
  certificate_sha256: string;
}

const URL_SAFE_TOKEN = /^[A-Za-z0-9_-]{32,128}$/;
const SHA256_PIN = /^sha256:[0-9a-f]{64}$/i;

export function buildPairingQrPayload(challenge: OwnerPairingChallenge): string {
  const endpoint = new URL(challenge.bridge_url);
  const authority = challenge.bridge_url.slice("https://".length).split(/[/?#]/, 1)[0] ?? "";
  const explicitPort = authority.startsWith("[")
    ? /^\[[^\]]+\]:(\d+)$/.exec(authority)?.[1]
    : /^[^:]+:(\d+)$/.exec(authority)?.[1];
  const port = explicitPort === undefined ? Number.NaN : Number(explicitPort);
  if (
    endpoint.protocol !== "https:" ||
    !endpoint.hostname ||
    !Number.isInteger(port) ||
    port < 1 ||
    port > 65535 ||
    endpoint.username ||
    endpoint.password ||
    endpoint.search ||
    endpoint.hash ||
    endpoint.pathname !== "/"
  ) {
    throw new Error("Pairing requires a plain HTTPS Bridge endpoint with an explicit port");
  }
  if (!URL_SAFE_TOKEN.test(challenge.pairing_code) || !URL_SAFE_TOKEN.test(challenge.challenge)) {
    throw new Error("Pairing challenge contains an invalid one-time token");
  }
  if (!SHA256_PIN.test(challenge.certificate_sha256)) {
    throw new Error("Pairing challenge contains an invalid TLS certificate pin");
  }
  if (!Number.isFinite(Date.parse(challenge.expires_at))) {
    throw new Error("Pairing challenge contains an invalid expiry");
  }

  return JSON.stringify({
    protocol: "glafira.device-pairing.v1",
    bridge_url: endpoint.origin,
    certificate_sha256: challenge.certificate_sha256,
    pairing_code: challenge.pairing_code,
    challenge: challenge.challenge,
    expires_at: challenge.expires_at,
  });
}
