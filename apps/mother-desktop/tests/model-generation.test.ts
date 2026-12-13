import assert from "node:assert/strict";
import test from "node:test";

import {
  generateOwnerModel,
  type ModelGenerationInvoke,
  type ModelGenerationRequest,
  type ModelGenerationResponse,
} from "../src/model-generation.ts";

const request: ModelGenerationRequest = {
  purpose: "assistant",
  messages: [{ role: "user", content: "Hello" }],
};

const response: ModelGenerationResponse = {
  content: "Hello back",
  profile: "default",
  model_id: "local-model",
  input_tokens: 2,
  output_tokens: 2,
  latency_ms: 12,
};

test("owner model bridge invokes only the native owner command without credentials", async () => {
  const calls: Array<{ command: string; args?: Record<string, unknown> }> = [];
  const invoke: ModelGenerationInvoke = async <T>(command: string, args?: Record<string, unknown>) => {
    calls.push({ command, args });
    return response as T;
  };

  const result = await generateOwnerModel(invoke, request);

  assert.deepEqual(result, response);
  assert.equal(calls.length, 1);
  assert.equal(calls[0]?.command, "owner_model_generate");
  assert.match(String(calls[0]?.args?.requestId), /^[A-Za-z0-9-]{36}$/);
  assert.deepEqual(calls[0]?.args?.request, request);
  assert.deepEqual(Object.keys(calls[0]?.args ?? {}).sort(), ["request", "requestId"]);
});

test("aborting a model request invokes native cancellation and rejects as AbortError", async () => {
  const controller = new AbortController();
  const calls: string[] = [];
  let resolveGeneration: ((value: ModelGenerationResponse) => void) | undefined;
  const invoke: ModelGenerationInvoke = async <T>(command: string) => {
    calls.push(command);
    if (command === "owner_model_generate") {
      return await new Promise<ModelGenerationResponse>((resolve) => {
        resolveGeneration = resolve;
      }) as T;
    }
    if (command === "owner_cancel_model_generation") {
      resolveGeneration?.(response);
      return true as T;
    }
    throw new Error("unexpected native command");
  };

  const pending = generateOwnerModel(invoke, request, controller.signal);
  controller.abort();

  await assert.rejects(pending, (error: unknown) =>
    error instanceof Error && error.name === "AbortError",
  );
  assert.deepEqual(calls, ["owner_model_generate", "owner_cancel_model_generation"]);
});

test("cancellation retries when the native request has not registered yet", async () => {
  const controller = new AbortController();
  const calls: string[] = [];
  let cancelAttempts = 0;
  let resolveGeneration: ((value: ModelGenerationResponse) => void) | undefined;
  const invoke: ModelGenerationInvoke = async <T>(command: string) => {
    calls.push(command);
    if (command === "owner_model_generate") {
      return await new Promise<ModelGenerationResponse>((resolve) => {
        resolveGeneration = resolve;
      }) as T;
    }
    if (command === "owner_cancel_model_generation") {
      cancelAttempts += 1;
      if (cancelAttempts === 1) return false as T;
      resolveGeneration?.(response);
      return true as T;
    }
    throw new Error("unexpected native command");
  };

  const pending = generateOwnerModel(invoke, request, controller.signal);
  controller.abort();

  await assert.rejects(pending, (error: unknown) =>
    error instanceof Error && error.name === "AbortError",
  );
  assert.equal(cancelAttempts, 2);
  assert.deepEqual(calls, [
    "owner_model_generate",
    "owner_cancel_model_generation",
    "owner_cancel_model_generation",
  ]);
});

test("an already-aborted signal does not start native model generation", async () => {
  const controller = new AbortController();
  controller.abort();
  let called = false;
  const invoke: ModelGenerationInvoke = async <T>() => {
    called = true;
    return response as T;
  };

  await assert.rejects(
    generateOwnerModel(invoke, request, controller.signal),
    (error: unknown) => error instanceof Error && error.name === "AbortError",
  );
  assert.equal(called, false);
});
