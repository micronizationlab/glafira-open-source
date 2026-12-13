import type { ModelGenerationRequest } from "./model-generation";

export type AssistantChatMessage = {
  id: string;
  role: "user" | "assistant";
  content: string;
};

export type AssistantFailure = {
  message: string;
  sessionExpired: boolean;
  retryable: boolean;
};

export const MAX_ASSISTANT_PROMPT_CHARACTERS = 8_000;
export const MAX_ASSISTANT_CONTEXT_MESSAGES = 12;
export const MAX_ASSISTANT_CONTEXT_BYTES = 32 * 1024;
export const MAX_ASSISTANT_VISIBLE_MESSAGES = 40;

export function buildAssistantRequest(
  messages: readonly AssistantChatMessage[],
): ModelGenerationRequest {
  const latest = messages.at(-1);
  if (!latest || latest.role !== "user" || !latest.content.trim()) {
    throw new Error("empty_prompt");
  }
  if (latest.content.length > MAX_ASSISTANT_PROMPT_CHARACTERS) {
    throw new Error("prompt_too_long");
  }

  const context = messages.slice(-MAX_ASSISTANT_CONTEXT_MESSAGES).map(({ role, content }) => {
    if ((role !== "user" && role !== "assistant") || typeof content !== "string") {
      throw new Error("invalid_conversation");
    }
    return { role, content };
  });
  while (
    context.length > 1 &&
    new TextEncoder().encode(JSON.stringify(context)).byteLength > MAX_ASSISTANT_CONTEXT_BYTES
  ) {
    context.shift();
  }
  if (new TextEncoder().encode(JSON.stringify(context)).byteLength > MAX_ASSISTANT_CONTEXT_BYTES) {
    throw new Error("conversation_too_large");
  }

  return {
    purpose: "assistant_reply",
    messages: context,
    profile: "general",
    max_output_tokens: 512,
  };
}

export function appendAssistantResponse(
  messages: readonly AssistantChatMessage[],
  content: string,
  id: string,
): AssistantChatMessage[] {
  if (typeof content !== "string" || !content.trim() || !id) {
    throw new Error("invalid_assistant_response");
  }
  return [
    ...messages,
    { id, role: "assistant" as const, content },
  ].slice(-MAX_ASSISTANT_VISIBLE_MESSAGES);
}

export function assistantErrorMessage(error: unknown): AssistantFailure {
  const name = error instanceof Error ? error.name : "";
  const raw = typeof error === "string" ? error : error instanceof Error ? error.message : "";

  if (name === "AbortError" || raw.includes("model_generation_cancelled")) {
    return { message: "Генерация отменена.", sessionExpired: false, retryable: true };
  }
  if (raw.includes("owner_session_expired") || raw.includes("401")) {
    return {
      message: "Сессия владельца истекла. Войдите снова.",
      sessionExpired: true,
      retryable: false,
    };
  }
  if (raw.includes("model_unavailable")) {
    return {
      message: "Локальная модель не настроена или недоступна. Проверьте настройки Model Router.",
      sessionExpired: false,
      retryable: false,
    };
  }
  if (raw.includes("model_busy") || raw.includes("429")) {
    return { message: "Локальная модель уже обрабатывает другой запрос. Попробуйте позже.", sessionExpired: false, retryable: true };
  }
  if (raw.includes("model_timeout") || raw.includes("504") || raw.toLowerCase().includes("timeout")) {
    return { message: "Локальная модель не ответила в отведённое время.", sessionExpired: false, retryable: true };
  }
  if (raw.includes("empty_prompt")) {
    return { message: "Введите сообщение для Глафиры.", sessionExpired: false, retryable: false };
  }
  if (raw.includes("prompt_too_long") || raw.includes("conversation_too_large") || raw.includes("invalid_conversation")) {
    return { message: "Слишком длинный запрос. Сократите сообщение или историю диалога.", sessionExpired: false, retryable: false };
  }
  if (raw.includes("model_request_too_large") || raw.includes("413")) {
    return { message: "Запрос слишком большой. Сократите сообщение или историю диалога.", sessionExpired: false, retryable: false };
  }
  if (raw.includes("model_policy_denied") || raw.includes("403")) {
    return { message: "Запрос отклонён локальной политикой безопасности.", sessionExpired: false, retryable: false };
  }
  if (raw.includes("Core Lite is not ready") || raw.includes("core_unavailable")) {
    return { message: "Локальное ядро GLAFIRA временно недоступно.", sessionExpired: false, retryable: true };
  }
  return {
    message: "Не удалось получить ответ от локальной модели. Проверьте состояние Core Lite и повторите запрос.",
    sessionExpired: false,
    retryable: true,
  };
}
