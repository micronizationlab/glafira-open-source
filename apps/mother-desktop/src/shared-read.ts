export type SharedReadItem = {
  id: string;
  version: number;
  name?: string;
  title?: string;
  description?: string;
  status?: string;
  project_id?: string;
  due_at?: string;
  labels?: string[];
};

export type SharedReadPage = {
  items: SharedReadItem[];
  next_cursor: string | null;
};

export const SHARED_READ_PAGE_SIZE = 100;

const CURSOR_PATTERN = /^[A-Za-z0-9_-]{1,512}$/;

/** Validate one bounded page and project only fields the read-only UI renders. */
export function parseSharedReadPage(
  value: unknown,
  requestedLimit = SHARED_READ_PAGE_SIZE,
): SharedReadPage {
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
        if (typeof field !== "string" || Array.from(field).length > maximum) {
          throw new Error("Core Lite returned invalid shared-data text metadata.");
        }
        Object.assign(item, { [key]: field });
      }
    }
    if ("labels" in raw) {
      if (
        !Array.isArray(raw.labels)
        || raw.labels.length > 64
        || raw.labels.some(label => typeof label !== "string" || label.trim().length === 0 || Array.from(label).length > 128)
      ) {
        throw new Error("Core Lite returned invalid shared-data labels.");
      }
      item.labels = raw.labels as string[];
    }
    return item;
  });

  return { items, next_cursor: nextCursor };
}
