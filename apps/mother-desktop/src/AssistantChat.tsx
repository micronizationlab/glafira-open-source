import { useEffect, useRef, useState, type FormEvent } from "react";
import {
  appendAssistantResponse,
  assistantErrorMessage,
  buildAssistantRequest,
  MAX_ASSISTANT_PROMPT_CHARACTERS,
  MAX_ASSISTANT_VISIBLE_MESSAGES,
  type AssistantChatMessage,
} from "./assistant-chat";
import { generateOwnerModel, type ModelGenerationInvoke, type ModelGenerationRequest } from "./model-generation";

export function AssistantChat({
  invoke,
  onSessionExpired,
}: {
  invoke: ModelGenerationInvoke;
  onSessionExpired: () => void;
}) {
  const [messages, setMessages] = useState<AssistantChatMessage[]>([]);
  const [draft, setDraft] = useState("");
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("Диалог выполняется локально и не сохраняется после закрытия страницы.");
  const [retryContent, setRetryContent] = useState<string | null>(null);
  const controllerRef = useRef<AbortController | null>(null);
  const inFlightRef = useRef(false);
  const mountedRef = useRef(true);

  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
      controllerRef.current?.abort();
    };
  }, []);

  const sendPrompt = async (rawContent: string, reuseLastUserMessage = false) => {
    if (inFlightRef.current) return;
    const content = rawContent.trim();
    if (!content) return;

    const last = messages.at(-1);
    const nextMessages = reuseLastUserMessage && last?.role === "user"
      ? messages
      : [...messages, { id: crypto.randomUUID(), role: "user" as const, content }]
        .slice(-MAX_ASSISTANT_VISIBLE_MESSAGES);

    let request: ModelGenerationRequest;
    try {
      request = buildAssistantRequest(nextMessages);
    } catch (error) {
      const failure = assistantErrorMessage(error);
      setNotice(failure.message);
      return;
    }

    const controller = new AbortController();
    controllerRef.current = controller;
    inFlightRef.current = true;
    setBusy(true);
    setMessages(nextMessages);
    setDraft("");
    setRetryContent(null);
    setNotice("Локальная модель формирует ответ…");

    try {
      const result = await generateOwnerModel(invoke, request, controller.signal);
      if (!mountedRef.current || controller.signal.aborted) return;
      setMessages((current) =>
        appendAssistantResponse(current, result.content, crypto.randomUUID()),
      );
      setRetryContent(null);
      setNotice(`Ответ получен от локальной модели ${result.model_id}.`);
    } catch (error) {
      if (!mountedRef.current) return;
      const failure = assistantErrorMessage(error);
      setNotice(failure.message);
      setRetryContent(failure.retryable ? content : null);
      if (failure.sessionExpired) onSessionExpired();
    } finally {
      if (controllerRef.current === controller) controllerRef.current = null;
      inFlightRef.current = false;
      if (mountedRef.current) setBusy(false);
    }
  };

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    void sendPrompt(draft);
  };

  return (
    <section className="assistant-chat" aria-label="Локальный диалог GLAFIRA">
      <div className="assistant-chat-heading">
        <div>
          <div className="panel-eyebrow">ЛОКАЛЬНЫЙ AI · STAGE 1</div>
          <h2>Диалог с Глафирой</h2>
          <p>Запросы направляются только через защищённый нативный канал к локальному Core Lite.</p>
        </div>
        <button
          className="bridge-secondary-button"
          type="button"
          onClick={() => {
            if (!busy) {
              setMessages([]);
              setRetryContent(null);
              setNotice("Диалог очищен. История не сохранялась.");
            }
          }}
          disabled={busy || messages.length === 0}
        >
          Очистить диалог
        </button>
      </div>

      <div className="assistant-chat-transcript" aria-live="polite" aria-relevant="additions text">
        {messages.length === 0 ? (
          <div className="assistant-chat-empty">
            <span className="empty-symbol">◌</span>
            <strong>Начните диалог</strong>
            <p>История существует только в памяти этого окна. Синхронизация и долговременное хранение пока не подключены.</p>
          </div>
        ) : messages.map((message) => (
          <article className={`assistant-message assistant-message-${message.role}`} key={message.id}>
            <span>{message.role === "user" ? "Вы" : "Глафира"}</span>
            <p>{message.content}</p>
          </article>
        ))}
      </div>

      <p className="assistant-chat-notice" role="status">{notice}</p>

      {retryContent && !busy && (
        <button
          className="bridge-secondary-button assistant-chat-retry"
          type="button"
          onClick={() => void sendPrompt(retryContent, true)}
        >
          Повторить последний запрос
        </button>
      )}

      <form className="assistant-chat-composer" onSubmit={handleSubmit}>
        <label htmlFor="assistant-chat-prompt">Сообщение</label>
        <textarea
          id="assistant-chat-prompt"
          value={draft}
          onChange={(event) => setDraft(event.currentTarget.value)}
          maxLength={MAX_ASSISTANT_PROMPT_CHARACTERS}
          rows={4}
          placeholder="Напишите сообщение Глафире…"
          disabled={busy}
        />
        <div className="assistant-chat-composer-footer">
          <span>{draft.length.toLocaleString("ru-RU")} / {MAX_ASSISTANT_PROMPT_CHARACTERS}</span>
          <div>
            {busy && (
              <button className="bridge-danger-button" type="button" onClick={() => controllerRef.current?.abort()}>
                Отменить
              </button>
            )}
            <button className="bridge-primary-button" type="submit" disabled={busy || !draft.trim()}>
              {busy ? "Генерация…" : "Отправить"}
            </button>
          </div>
        </div>
      </form>
    </section>
  );
}
