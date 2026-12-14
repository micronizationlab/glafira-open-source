import { useCallback, useEffect, useRef, useState } from "react";

type Invoke = <T>(command: string, args?: Record<string, unknown>) => Promise<T>;
type Entry = { memory_id: string; title: string; content: string; source_label: string | null; source_reference: string | null; version: number; created_at: string; updated_at: string; deleted_at: string | null };
type Summary = Omit<Entry, "content" | "deleted_at">;
type Version = { version: number; title: string; change_type: string; created_at: string };

function entry(value: unknown): Entry {
  if (!value || typeof value !== "object") throw new Error("invalid_memory_response");
  const x = value as Record<string, unknown>;
  if (typeof x.memory_id !== "string" || !/^[A-Za-z0-9_-]{1,64}$/.test(x.memory_id)
    || typeof x.title !== "string" || x.title.length > 160
    || typeof x.content !== "string" || x.content.length > 16384
    || typeof x.version !== "number" || !Number.isSafeInteger(x.version) || x.version < 1
    || typeof x.created_at !== "string" || typeof x.updated_at !== "string"
    || !(x.deleted_at === null || typeof x.deleted_at === "string")
    || !(x.source_label === null || typeof x.source_label === "string")
    || !(x.source_reference === null || typeof x.source_reference === "string")) throw new Error("invalid_memory_response");
  return x as Entry;
}
function summary(value: unknown): Summary {
  const x = value as Record<string, unknown>;
  return entry({ ...x, content: "", deleted_at: null });
}
function messageFor(error: unknown): string {
  const raw = String(error);
  if (raw.includes("owner_session_expired")) return "Сессия владельца истекла. Войдите снова.";
  if (raw.includes("memory_conflict")) return "Запись изменилась. Обновите её перед повторной операцией.";
  if (raw.includes("memory_not_found")) return "Запись не найдена. Обновите список.";
  if (raw.includes("core_unavailable") || raw.includes("memory_busy")) return "Core Lite временно недоступно.";
  if (raw.includes("outcome_unknown")) return "Результат операции неизвестен. Обновите состояние записи.";
  return "Не удалось выполнить операцию с памятью.";
}

export function OwnerMemoryScreen({ invoke, coreStatus, onSessionExpired }: {
  invoke: Invoke; coreStatus: string; onSessionExpired: () => void;
}) {
  const [items, setItems] = useState<Summary[]>([]);
  const [selected, setSelected] = useState<Entry | null>(null);
  const [versions, setVersions] = useState<Version[]>([]);
  const [query, setQuery] = useState("");
  const [title, setTitle] = useState("");
  const [content, setContent] = useState("");
  const [sourceLabel, setSourceLabel] = useState("");
  const [sourceReference, setSourceReference] = useState("");
  const [editing, setEditing] = useState(false);
  const [busy, setBusy] = useState(false);
  const [loading, setLoading] = useState(false);
  const [notice, setNotice] = useState("");
  const generation = useRef(0);

  const load = useCallback(async () => {
    const id = ++generation.current;
    if (coreStatus !== "ready") { setItems([]); setSelected(null); setNotice("Core Lite недоступно."); return; }
    setLoading(true); setNotice("");
    try {
      const result = await invoke<unknown>("owner_memory_list", { query: query.trim() || null, limit: 50, offset: 0 });
      if (!result || typeof result !== "object" || !Array.isArray((result as {items?: unknown}).items)) throw new Error("invalid_memory_response");
      const next = (result as {items: unknown[]}).items.map(summary);
      if (id === generation.current) setItems(next);
    } catch (error) {
      if (id === generation.current) { setItems([]); setNotice(messageFor(error)); }
      if (String(error).includes("owner_session_expired")) onSessionExpired();
    } finally { if (id === generation.current) setLoading(false); }
  }, [coreStatus, invoke, onSessionExpired, query]);

  useEffect(() => {
    const timer = window.setTimeout(() => { void load(); }, 180);
    return () => { window.clearTimeout(timer); generation.current += 1; };
  }, [load]);

  const open = async (item: Summary) => {
    setBusy(true); setNotice("");
    try {
      const [raw, history] = await Promise.all([
        invoke<unknown>("owner_memory_get", { memoryId: item.memory_id }),
        invoke<unknown>("owner_memory_versions", { memoryId: item.memory_id, limit: 50, offset: 0 }),
      ]);
      const selectedEntry = entry(raw);
      setSelected(selectedEntry);
      setVersions(history && typeof history === "object" && Array.isArray((history as {items?: unknown}).items)
        ? (history as {items: Version[]}).items : []);
      setTitle(selectedEntry.title); setContent(selectedEntry.content);
      setSourceLabel(selectedEntry.source_label ?? ""); setSourceReference(selectedEntry.source_reference ?? "");
      setEditing(false);
    } catch (error) { setNotice(messageFor(error)); if (String(error).includes("owner_session_expired")) onSessionExpired(); }
    finally { setBusy(false); }
  };

  const create = () => { setSelected(null); setVersions([]); setTitle(""); setContent(""); setSourceLabel(""); setSourceReference(""); setEditing(true); setNotice(""); };
  const save = async () => {
    if (busy || !title.trim() || !content.trim()) return;
    setBusy(true); setNotice("");
    try {
      const fields = { title, content, sourceLabel: sourceLabel.trim() || null, sourceReference: sourceReference.trim() || null };
      const raw = selected
        ? await invoke<unknown>("owner_memory_update", { memoryId: selected.memory_id, expectedVersion: selected.version, ...fields })
        : await invoke<unknown>("owner_memory_create", fields);
      const saved = entry(raw);
      setSelected(saved); setTitle(saved.title); setContent(saved.content);
      setSourceLabel(saved.source_label ?? ""); setSourceReference(saved.source_reference ?? "");
      setEditing(false); await load(); setNotice("Запись памяти сохранена.");
    } catch (error) { setNotice(messageFor(error)); if (String(error).includes("owner_session_expired")) onSessionExpired(); }
    finally { setBusy(false); }
  };
  const remove = async () => {
    if (!selected || busy || !window.confirm("Переместить запись в удалённые? История версий сохранится.")) return;
    setBusy(true);
    try { await invoke("owner_memory_delete", { memoryId: selected.memory_id, expectedVersion: selected.version }); setSelected(null); setVersions([]); await load(); setNotice("Запись перемещена в удалённые."); }
    catch (error) { setNotice(messageFor(error)); if (String(error).includes("owner_session_expired")) onSessionExpired(); }
    finally { setBusy(false); }
  };
  const rollback = async (targetVersion: number) => {
    if (!selected || busy || !window.confirm("Восстановить эту версию как новую?")) return;
    setBusy(true);
    try {
      const saved = entry(await invoke("owner_memory_rollback", { memoryId: selected.memory_id, expectedVersion: selected.version, targetVersion }));
      setSelected(saved); setTitle(saved.title); setContent(saved.content);
      setSourceLabel(saved.source_label ?? ""); setSourceReference(saved.source_reference ?? "");
      const history = await invoke<unknown>("owner_memory_versions", { memoryId: saved.memory_id, limit: 50, offset: 0 });
      setVersions(history && typeof history === "object" && Array.isArray((history as {items?: unknown}).items) ? (history as {items: Version[]}).items : []);
      await load(); setNotice("Историческая версия восстановлена.");
    } catch (error) { setNotice(messageFor(error)); if (String(error).includes("owner_session_expired")) onSessionExpired(); }
    finally { setBusy(false); }
  };

  return <section className="memory-workspace" aria-label="Память владельца">
    <header className="memory-toolbar"><div><span className="panel-eyebrow">ЛИЧНАЯ БАЗА ЗНАНИЙ</span><h2>Память GLAFIRA</h2><p>Записи создаются и изменяются только по явному действию владельца.</p></div>
      <button className="memory-primary" onClick={create} disabled={busy}>＋ Новая запись</button></header>
    {notice && <p className="memory-message" role="status">{notice}</p>}
    <div className="memory-layout">
      <aside className="panel memory-list"><label htmlFor="memory-search">Поиск по записям</label>
        <input id="memory-search" value={query} onChange={e => setQuery(e.target.value)} placeholder="Заголовок или содержание…" maxLength={128}/>
        <div className="memory-list-meta">{loading ? "Загрузка…" : items.length + " записей"}</div>
        {items.map(item => <button key={item.memory_id} className={selected?.memory_id === item.memory_id ? "memory-list-item active" : "memory-list-item"} onClick={() => void open(item)} disabled={busy}>
          <strong>{item.title}</strong><span>Версия {item.version} · {item.source_label || "Без источника"}</span></button>)}
        {!loading && items.length === 0 && <p className="memory-empty">Записей пока нет.</p>}
      </aside>
      <article className="panel memory-editor">
        {editing ? <><h3>{selected ? "Изменить запись" : "Новая запись"}</h3>
          <label htmlFor="memory-title">Заголовок</label><input id="memory-title" value={title} onChange={e => setTitle(e.target.value)} maxLength={160}/>
          <label htmlFor="memory-content">Содержание</label><textarea id="memory-content" rows={10} value={content} onChange={e => setContent(e.target.value)} maxLength={16384}/>
          <div className="memory-two-fields"><div><label htmlFor="memory-source">Тип источника</label><input id="memory-source" value={sourceLabel} onChange={e => setSourceLabel(e.target.value)} maxLength={80}/></div>
            <div><label htmlFor="memory-reference">Ссылка / ID источника</label><input id="memory-reference" value={sourceReference} onChange={e => setSourceReference(e.target.value)} maxLength={512}/></div></div>
          <div className="memory-actions"><button className="memory-primary" onClick={() => void save()} disabled={busy || !title.trim() || !content.trim()}>{busy ? "Сохранение…" : "Сохранить"}</button><button onClick={() => { setEditing(false); if (selected) void open(selected); }}>Отмена</button></div>
        </> : selected ? <><div className="memory-entry-heading"><div><span className="panel-eyebrow">ВЕРСИЯ {selected.version}</span><h3>{selected.title}</h3></div><button onClick={() => setEditing(true)} disabled={busy}>Изменить</button></div>
          <p className="memory-entry-content">{selected.content}</p><p className="memory-source">Источник: {selected.source_label || "не указан"} {selected.source_reference || ""}</p>
          <div className="memory-actions"><button onClick={() => void remove()} disabled={busy}>Удалить</button></div><h4>История версий</h4>
          <div className="memory-version-list">{versions.map(v => <div key={v.version}><span><strong>v{v.version}</strong> · {v.change_type} · {new Date(v.created_at).toLocaleString()}</span>
            {v.version !== selected.version && <button onClick={() => void rollback(v.version)} disabled={busy}>Восстановить</button>}</div>)}</div>
        </> : <div className="memory-empty-detail"><span>◈</span><h3>Ваша память</h3><p>Выберите запись или создайте новую. История изменений доступна для каждой записи.</p></div>}
      </article>
    </div>
  </section>;
}
