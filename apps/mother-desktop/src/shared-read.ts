export type SharedReadItem = {
  id: string; version: number; name?: string; title?: string; description?: string;
  status?: string; project_id?: string; due_at?: string; labels?: string[];
};
export type SharedReadPage = { items: SharedReadItem[]; next_cursor: string | null };
export type SharedReadPageRequest = { limit: number; cursor?: string };
export const SHARED_READ_PAGE_SIZE = 100;
export const MAX_SHARED_READ_PAGES = 10;
export const MAX_SHARED_READ_ITEMS = SHARED_READ_PAGE_SIZE * MAX_SHARED_READ_PAGES;

export function parseSharedReadPage(value: unknown, requestedLimit = SHARED_READ_PAGE_SIZE): SharedReadPage {
  if (!value || typeof value !== "object" || Array.isArray(value)) {
    throw new Error("Core Lite returned an invalid shared-data page.");
  }
  const page = value as Record<string, unknown>;
  if (
    page.limit !== requestedLimit
    || !Array.isArray(page.items)
    || page.items.length > requestedLimit
    || !(page.next_cursor === null || typeof page.next_cursor === "string")
  ) {
    throw new Error("Core Lite returned an invalid shared-data page.");
  }

  const nextCursor = page.next_cursor;
  if (
    nextCursor !== null
    && (nextCursor.length === 0 || nextCursor.length > 512 || !CURSOR_PATTERN.test(nextCursor))
  ) {
    throw new Error("Core Lite returned a malformed shared-data cursor.");
  }
  if (page.items.length === 0 && nextCursor !== null) {
    throw new Error("Core Lite returned an empty page with a continuation cursor.");
  }

  const seenIds = new Set<string>();
  const items = page.items.map((value): SharedReadItem => {
    if (!value || typeof value !== "object" || Array.isArray(value)) {
      throw new Error("Core Lite returned an invalid shared-data item.");
    }
    const raw = value as Record<string, unknown>;
    if (
      typeof raw.id !== "string"
      || !/^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$/.test(raw.id)
      || !Number.isSafeInteger(raw.version)
      || (raw.version as number) < 1
      || seenIds.has(raw.id)
    ) {
      throw new Error("Core Lite returned an invalid or duplicate shared-data identifier.");
    }
    seenIds.add(raw.id);

    const item: SharedReadItem = { id: raw.id, version: raw.version as number };
    const stringLimits: Record<string, number> = {
      name: 256,
      title: 256,
      description: 8192,
      status: 64,
      project_id: 128,
      due_at: 64,
    };
    for (const [key, maximum] of Object.entries(stringLimits)) {
      if (key in raw) {
        const field = raw[key];
        if (typeof field !== "string" || field.length > maximum) {
          throw new Error("Core Lite returned invalid shared-data text metadata.");
        }
        item[key as keyof SharedReadItem] = field as never;
      }
    }
    if ("labels" in raw) {
      if (
        !Array.isArray(raw.labels)
        || raw.labels.length > 64
        || raw.labels.some(label => typeof label !== "string" || label.length === 0 || label.length > 128)
      ) {
        throw new Error("Core Lite returned invalid shared-data labels.");
      }
      item.labels = raw.labels as string[];
    }
    return item;
  });

  return { items, next_cursor: nextCursor };
}
const CURSOR_PATTERN = /^[A-Za-z0-9_-]{1,512}$/;

/** Return only a complete bounded inventory; cursors remain opaque. */
export async function fetchAllSharedItems(
  fetchPage: (request: SharedReadPageRequest) => Promise<SharedReadPage>,
): Promise<SharedReadItem[]> {
  const items: SharedReadItem[] = [];
  const seenIds = new Set<string>();
  const requestedCursors = new Set<string>();
  let cursor: string | undefined;
  for (let pageIndex = 0; pageIndex < MAX_SHARED_READ_PAGES; pageIndex += 1) {
    if (cursor !== undefined) {
      if (requestedCursors.has(cursor)) throw new Error("Core Lite repeated a shared-data cursor.");
      requestedCursors.add(cursor);
    }
    const request = cursor === undefined ? { limit: SHARED_READ_PAGE_SIZE } : { limit: SHARED_READ_PAGE_SIZE, cursor };
    const page = await fetchPage(request);
    if (!page || !Array.isArray(page.items) || page.items.length > SHARED_READ_PAGE_SIZE
      || !(page.next_cursor === null || typeof page.next_cursor === "string")) {
      throw new Error("Core Lite returned an invalid shared-data page.");
    }
    for (const item of page.items) {
      if (!item || typeof item.id !== "string" || item.id.length === 0
        || !Number.isSafeInteger(item.version) || item.version < 1 || seenIds.has(item.id)) {
        throw new Error("Core Lite returned an invalid or duplicate shared-data identifier.");
      }
      seenIds.add(item.id);
    }
    if (items.length + page.items.length > MAX_SHARED_READ_ITEMS) {
      throw new Error("Core Lite shared-data inventory exceeded its maximum size.");
    }
    items.push(...page.items);
    const nextCursor = page.next_cursor;
    if (nextCursor === null) return items;
    if (typeof nextCursor !== "string" || !CURSOR_PATTERN.test(nextCursor)) {
      throw new Error("Core Lite returned a malformed shared-data cursor.");
    }
    if (requestedCursors.has(nextCursor)) throw new Error("Core Lite repeated a shared-data cursor.");
    cursor = nextCursor;
  }
  throw new Error("Core Lite shared-data inventory exceeded its maximum page count.");
}
