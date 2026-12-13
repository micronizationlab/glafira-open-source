export type ModelMessageRole = "system" | "user" | "assistant";

export type ModelGenerationMessage = {
  role: ModelMessageRole;
  content: string;
};

export type ModelGenerationRequest = {
  purpose: string;
  messages: ModelGenerationMessage[];
  profile?: string;
  max_output_tokens?: number;
};

export type ModelGenerationResponse = {
  content: string;
  profile: string;
  model_id: string;
  input_tokens: number | null;
  output_tokens: number | null;
  latency_ms: number | null;
};

export type ModelGenerationInvoke = <T>(
  command: string,
  args?: Record<string, unknown>,
) => Promise<T>;

function abortError(): Error {
  return new DOMException("Model generation was cancelled.", "AbortError");
}

/**
 * Invoke only the native owner-session command. Credentials and Core Lite
 * endpoint details stay inside Rust; an AbortSignal asks the native command
 * to close its bounded local request. Core Lite may finish an already-started
 * inference in the background and retains its single admission slot until it
 * actually completes.
 */
export async function generateOwnerModel(
  invoke: ModelGenerationInvoke,
  request: ModelGenerationRequest,
  signal?: AbortSignal,
): Promise<ModelGenerationResponse> {
  if (signal?.aborted) throw abortError();
  const requestId = globalThis.crypto.randomUUID();
  let cancellationRequested = false;
  let generationSettled = false;
  let cancellationRetry: ReturnType<typeof setTimeout> | undefined;
  const requestCancellation = async (): Promise<void> => {
    try {
      const accepted = await invoke<boolean>("owner_cancel_model_generation", { requestId });
      if (!accepted && !generationSettled) {
        cancellationRetry = setTimeout(() => void requestCancellation(), 50);
      }
    } catch {
      if (!generationSettled) {
        cancellationRetry = setTimeout(() => void requestCancellation(), 50);
      }
    }
  };
  const cancel = () => {
    cancellationRequested = true;
    void requestCancellation();
  };
  signal?.addEventListener("abort", cancel, { once: true });
  try {
    const response = await invoke<ModelGenerationResponse>("owner_model_generate", {
      requestId,
      request,
    });
    if (cancellationRequested) throw abortError();
    return response;
  } catch (error) {
    if (cancellationRequested) throw abortError();
    throw error;
  } finally {
    generationSettled = true;
    if (cancellationRetry !== undefined) clearTimeout(cancellationRetry);
    signal?.removeEventListener("abort", cancel);
  }
}
