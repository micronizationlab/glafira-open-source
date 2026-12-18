import assert from "node:assert/strict";
import test from "node:test";
import {
  DEVICE_PAGE_SIZE,
  MAX_DEVICE_PAGES,
  fetchAllDevices,
  deviceIdDisplay,
  buildDeviceGrantChangeRequest,
  deviceGrantStepUpAction,
  type Device,
  type DevicePage,
  type DevicePageRequest,
} from "../src/device-management.ts";

const device = (device_id: string): Device => ({
  device_id,
  device_name: "Android",
  key_fingerprint: "sha256:test",
  status: "pending",
  created_at: "2026-12-12T00:00:00Z",
  last_seen_at: null,
  operations_write_enabled: false,
  shared_read_enabled: false,
});

test("loads every device page by forwarding opaque cursors unchanged", async () => {
  const requests: DevicePageRequest[] = [];
  const pages = new Map<string | undefined, DevicePage>([
    [undefined, { devices: [device("device-one")], next_cursor: "opaque_cursor_A" }],
    ["opaque_cursor_A", { devices: [device("device-two")], next_cursor: "opaque_cursor_B" }],
    ["opaque_cursor_B", { devices: [], next_cursor: null }],
  ]);

  const result = await fetchAllDevices(async request => {
    requests.push(request);
    return pages.get(request.cursor) ?? { devices: [] };
  });

  assert.deepEqual(result.map(item => item.device_id), ["device-one", "device-two"]);
  assert.deepEqual(requests, [
    { limit: DEVICE_PAGE_SIZE },
    { limit: DEVICE_PAGE_SIZE, cursor: "opaque_cursor_A" },
    { limit: DEVICE_PAGE_SIZE, cursor: "opaque_cursor_B" },
  ]);
});

test("returns an empty inventory when the first page is empty", async () => {
  const result = await fetchAllDevices(async () => ({ devices: [], next_cursor: null }));
  assert.deepEqual(result, []);
});

test("rejects repeated cursors instead of looping", async () => {
  let calls = 0;
  await assert.rejects(
    fetchAllDevices(async () => {
      calls += 1;
      return { devices: [device(`device-${calls}`)], next_cursor: "same_cursor" };
    }),
    /repeated a device inventory cursor/,
  );
  assert.equal(calls, 2);
});

test("rejects malformed cursors and duplicate device IDs", async () => {
  await assert.rejects(
    fetchAllDevices(async () => ({ devices: [device("device-one")], next_cursor: "bad/cursor" })),
    /malformed device inventory cursor/,
  );
  let page = 0;
  await assert.rejects(
    fetchAllDevices(async () => {
      page += 1;
      return page === 1
        ? { devices: [device("device-one")], next_cursor: "next" }
        : { devices: [device("device-one")] };
    }),
    /duplicate device identifier/,
  );
});

test("does not return a partial inventory when a later page fails", async () => {
  await assert.rejects(
    fetchAllDevices(async request => {
      if (!request.cursor) return { devices: [device("device-one")], next_cursor: "next" };
      throw new Error("second page unavailable");
    }),
    /second page unavailable/,
  );
});

test("rejects an inventory that exceeds the documented page bound", async () => {
  let calls = 0;
  await assert.rejects(
    fetchAllDevices(async () => {
      calls += 1;
      return { devices: [], next_cursor: `cursor_${calls}` };
    }),
    /exceeded its maximum page count/,
  );
  assert.equal(calls, MAX_DEVICE_PAGES);
});

test("renders the exact Android pairing device identifier in the owner label", () => {
  const id = "device_android_0123456789";
  assert.deepEqual(deviceIdDisplay(id), { label: "ID устройства", value: id });
});

test("rejects malformed pages and pages larger than the Core Lite page bound", async () => {
  await assert.rejects(
    fetchAllDevices(async () => ({ devices: "not-an-array" as unknown as Device[], next_cursor: null })),
    /invalid device inventory page/,
  );
  const oversizedPage = Array.from(
    { length: DEVICE_PAGE_SIZE + 1 },
    (_, index) => device(`device-${index}`),
  );
  await assert.rejects(
    fetchAllDevices(async () => ({ devices: oversizedPage })),
    /invalid device inventory page/,
  );
});

test("maps only the two R2 Device grant scopes to their exact Owner Step-up actions", () => {
  assert.equal(deviceGrantStepUpAction("device:operations:write"), "device.operations_write");
  assert.equal(deviceGrantStepUpAction("device:projects:read"), "device.shared_read");
});

test("builds a password-bearing command for an exact R2 Device grant change", () => {
  assert.deepEqual(
    buildDeviceGrantChangeRequest("device_android_012345", "device:operations:write", true, "correct horse battery"),
    {
      deviceId: "device_android_012345",
      scope: "device:operations:write",
      enabled: true,
      password: "correct horse battery",
    },
  );
});

test("rejects missing, short or oversized Owner passwords before invoking Tauri", () => {
  assert.throws(
    () => buildDeviceGrantChangeRequest("device_android_012345", "device:projects:read", true, "short"),
    /Owner password are required/,
  );
  assert.throws(
    () => buildDeviceGrantChangeRequest("device_android_012345", "device:projects:read", true, "x".repeat(1025)),
    /Owner password are required/,
  );
});

test("accepts passwords within the code-point limit even when UTF-16 length is larger", () => {
  assert.doesNotThrow(() =>
    buildDeviceGrantChangeRequest(
      "device_android_012345",
      "device:projects:read",
      true,
      "😀".repeat(600),
    ),
  );
});
