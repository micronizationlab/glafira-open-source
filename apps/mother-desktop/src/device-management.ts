export type Device = {
  device_id: string;
  device_name: string;
  key_fingerprint: string;
  status: "pending" | "trusted" | "revoked";
  created_at: string;
  last_seen_at: string | null;
  operations_write_enabled: boolean;
  shared_read_enabled: boolean;
};

export type DeviceGrantScope =
  | "device:projects:read"
  | "device:operations:write";

export type DeviceGrantStepUpAction =
  | "device.shared_read"
  | "device.operations_write";

export function deviceGrantStepUpAction(scope: DeviceGrantScope): DeviceGrantStepUpAction {
  switch (scope) {
    case "device:projects:read":
      return "device.shared_read";
    case "device:operations:write":
      return "device.operations_write";
    default:
      throw new Error("Unsupported device permission");
  }
}

export function buildDeviceGrantChangeRequest(
  deviceId: string,
  scope: DeviceGrantScope,
  enabled: boolean,
  password: string,
): { deviceId: string; scope: DeviceGrantScope; enabled: boolean; password: string } {
  if (!deviceId || deviceId.length > 80 || Array.from(password).length < 12 || Array.from(password).length > 1024) {
    throw new Error("A valid Device ID and Owner password are required.");
  }
  return { deviceId, scope, enabled, password };
}

export type DevicePage = {
  devices: Device[];
  next_cursor?: string | null;
};

export type DevicePageRequest = {
  limit: number;
  cursor?: string;
};

export const DEVICE_PAGE_SIZE = 100;
export const MAX_DEVICE_PAGES = 10;
export const MAX_DEVICE_COUNT = DEVICE_PAGE_SIZE * MAX_DEVICE_PAGES;

const CURSOR_PATTERN = /^[A-Za-z0-9_-]{1,512}$/;

/**
 * Read the complete owner inventory before returning any rows. Cursors remain
 * opaque: the renderer forwards them unchanged and never decodes or constructs
 * a cursor. A failed later page rejects the entire refresh rather than returning
 * a partial list that could be mistaken for the complete trusted-device set.
 */
export async function fetchAllDevices(
  fetchPage: (request: DevicePageRequest) => Promise<DevicePage>,
): Promise<Device[]> {
  const devices: Device[] = [];
  const seenDeviceIds = new Set<string>();
  const requestedCursors = new Set<string>();
  let cursor: string | undefined;

  for (let pageIndex = 0; pageIndex < MAX_DEVICE_PAGES; pageIndex += 1) {
    if (cursor !== undefined) {
      if (requestedCursors.has(cursor)) {
        throw new Error("Core Lite repeated a device inventory cursor.");
      }
      requestedCursors.add(cursor);
    }

    const request: DevicePageRequest = cursor === undefined
      ? { limit: DEVICE_PAGE_SIZE }
      : { limit: DEVICE_PAGE_SIZE, cursor };
    const page = await fetchPage(request);

    if (!page || !Array.isArray(page.devices) || page.devices.length > DEVICE_PAGE_SIZE) {
      throw new Error("Core Lite returned an invalid device inventory page.");
    }

    for (const device of page.devices) {
      if (
        !device ||
        typeof device.device_id !== "string" ||
        device.device_id.length === 0 ||
        seenDeviceIds.has(device.device_id)
      ) {
        throw new Error("Core Lite returned an invalid or duplicate device identifier.");
      }
      seenDeviceIds.add(device.device_id);
    }

    if (devices.length + page.devices.length > MAX_DEVICE_COUNT) {
      throw new Error("Core Lite device inventory exceeded its maximum size.");
    }
    devices.push(...page.devices);

    const nextCursor = page.next_cursor;
    if (nextCursor === undefined || nextCursor === null) {
      return devices;
    }
    if (typeof nextCursor !== "string" || !CURSOR_PATTERN.test(nextCursor)) {
      throw new Error("Core Lite returned a malformed device inventory cursor.");
    }
    if (requestedCursors.has(nextCursor)) {
      throw new Error("Core Lite repeated a device inventory cursor.");
    }
    cursor = nextCursor;
  }

  throw new Error("Core Lite device inventory exceeded its maximum page count.");
}

/** Keep the device identifier exact so the owner can match Android's pairing screen. */
export function deviceIdDisplay(deviceId: string): { label: string; value: string } {
  return { label: "ID устройства", value: deviceId };
}
