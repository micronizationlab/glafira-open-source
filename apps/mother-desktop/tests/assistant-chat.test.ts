import assert from "node:assert/strict";
import test from "node:test";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";

import { AssistantChat } from "../src/AssistantChat.tsx";
import {
  appendAssistantResponse,
  assistantErrorMessage,
  buildAssistantRequest,
  MAX_ASSISTANT_CONTEXT_MESSAGES,
  MAX_ASSISTANT_CONTEXT_BYTES,
  MAX_ASSISTANT_VISIBLE_MESSAGES,
  type AssistantChatMessage,
} from "../src/assistant-chat.ts";
import type { ModelGenerationInvoke } from "../src/model-generation.ts";

function message(role: "user" | "assistant", content: string, id: string): AssistantChatMessage {
  return { id, role, content };
}

test("builds a bounded local assistant request without credentials or endpoint fields", () => {
  const request = buildAssistantRequest([
    message("user", "Привет", "u1"),
    message("assistant", "Здравствуйте", "a1"),
    message("user", "Продолжим", "u2"),
  ]);
  assert.equal(request.purpose, "assistant_reply");
  assert.deepEqual(request.messages, [
    { role: "user", content: "Привет" },
    { role: "assistant", content: "Здравствуйте" },
    { role: "user", content: "Продолжим" },
  ]);
  assert.equal(request.profile, "general");
  assert.equal(request.max_output_tokens, 512);
  assert.deepEqual(Object.keys(request).sort(), ["max_output_tokens", "messages", "profile", "purpose"]);
});

test("bounds prompt length, context message count and encoded context bytes", () => {
  assert.throws(
    () => buildAssistantRequest([message("user", "x".repeat(8_001), "u")]),
    /prompt_too_long/,
  );
  const longHistory = Array.from({ length: 20 }, (_, index) =>
    message(index % 2 === 0 ? "user" : "assistant", `message-${index}`, `m${index}`),
  );
  longHistory.push(message("user", "last", "last"));
  const request = buildAssistantRequest(longHistory);
  assert.ok(request.messages.length <= MAX_ASSISTANT_CONTEXT_MESSAGES);
  assert.ok(new TextEncoder().encode(JSON.stringify(request.messages)).byteLength <= MAX_ASSISTANT_CONTEXT_BYTES);
  assert.ok(appendAssistantResponse(
    Array.from({ length: MAX_ASSISTANT_VISIBLE_MESSAGES }, (_, index) =>
      message(index % 2 === 0 ? "user" : "assistant", "x", String(index)),
    ),
    "answer",
    "new",
  ).length <= MAX_ASSISTANT_VISIBLE_MESSAGES);
});

test("appends assistant responses without mutating existing transient messages", () => {
  const original = [message("user", "question", "u1")];
  const next = appendAssistantResponse(original, "answer", "a1");
  assert.equal(original.length, 1);
  assert.deepEqual(next, [
    message("user", "question", "u1"),
    message("assistant", "answer", "a1"),
  ]);
});

test("maps native failures to safe user-facing states without leaking raw details", () => {
  const cases = [
    ["model_unavailable: secret endpoint", "Локальная модель не настроена или недоступна.", false],
    ["model_busy: internal diagnostic", "Локальная модель уже обрабатывает", true],
    ["model_timeout: internal diagnostic", "не ответила в отведённое время", true],
    ["owner_session_expired: bearer token", "Сессия владельца истекла", false],
    ["model_policy_denied: internal", "отклонён локальной политикой", false],
  ] as const;
  for (const [raw, expected, retryable] of cases) {
    const failure = assistantErrorMessage(raw);
    assert.ok(failure.message.includes(expected));
    assert.equal(failure.retryable, retryable);
    assert.equal(failure.message.includes("secret"), false);
    assert.equal(failure.message.includes("bearer"), false);
  }
  assert.equal(assistantErrorMessage("owner_session_expired").sessionExpired, true);
});

test("renders the transient owner-facing dialogue and does not expose native arguments", () => {
  const invoke: ModelGenerationInvoke = async <T>() => {
    throw new Error("not called during render");
  };
  const html = renderToStaticMarkup(
    createElement(AssistantChat, { invoke, onSessionExpired: () => undefined }),
  );
  assert.match(html, /Диалог с Глафирой/);
  assert.match(html, /Начните диалог/);
  assert.match(html, /История существует только в памяти этого окна/);
  assert.doesNotMatch(html, /owner_session|bridge_secret|127\.0\.0\.1/);
});
