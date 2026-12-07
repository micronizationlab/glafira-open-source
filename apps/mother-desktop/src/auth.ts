export type OwnerAuthMode =
  | "checking"
  | "setup"
  | "login"
  | "recover"
  | "authenticated"
  | "unavailable";

export type PasswordValidation =
  | "too_short"
  | "too_long"
  | "confirmation_mismatch"
  | null;

export function resolveOwnerAuthMode(
  coreReady: boolean,
  ownerInitialized?: boolean,
  authenticated?: boolean,
): OwnerAuthMode {
  if (!coreReady) return "unavailable";
  if (ownerInitialized === undefined) return "checking";
  if (!ownerInitialized) return "setup";
  if (authenticated === undefined) return "checking";
  return authenticated ? "authenticated" : "login";
}

export function validateOwnerPassword(
  password: string,
  confirmation?: string,
): PasswordValidation {
  const length = Array.from(password).length;
  if (length < 12) return "too_short";
  if (length > 1024) return "too_long";
  if (confirmation !== undefined && password !== confirmation) {
    return "confirmation_mismatch";
  }
  return null;
}

export function ownerAuthModeAfterLogout(): OwnerAuthMode {
  return "login";
}

export function ownerAuthErrorMessage(error: unknown): string {
  const message =
    typeof error === "string"
      ? error
      : error instanceof Error
        ? error.message
        : "";
  const normalized = message.replace(/\s+/g, " ").trim();
  return normalized.length > 0
    ? normalized.slice(0, 300)
    : "Не удалось выполнить операцию. Проверьте состояние Core Lite и повторите попытку.";
}

/** Renderer-side recovery after owner_login rejects the password submission. */
export type OwnerAuthInvoke = <T>(command: string, args?: Record<string, unknown>) => Promise<T>;
export type FailedOwnerLoginAction = "remain_locked" | "revoked" | "stale";

/**
 * A failed password submission is never proof that a session observed
 * afterwards belongs to the submitted password. Keep the workspace locked;
 * revoke any session that appeared after the failed IPC call.
 */
export async function reconcileFailedOwnerLogin(
  invoke: OwnerAuthInvoke,
  isCurrent: () => boolean,
): Promise<FailedOwnerLoginAction> {
  const authenticated = await invoke<boolean>("owner_session_status");
  if (typeof authenticated !== "boolean") {
    throw new Error("Core Lite вернул некорректный статус сессии.");
  }
  if (!isCurrent()) return "stale";
  if (!authenticated) return "remain_locked";
  await invoke<void>("owner_logout");
  return isCurrent() ? "revoked" : "stale";
}

/** Confirm that a freshly verified native login has an active session. */
export async function confirmFreshOwnerSession(invoke: OwnerAuthInvoke): Promise<void> {
  const authenticated = await invoke<boolean>("owner_session_status");
  if (typeof authenticated !== "boolean") {
    throw new Error("Core Lite вернул некорректный статус сессии.");
  }
  if (!authenticated) {
    throw new Error("Core Lite не подтвердило вход. Повторите проверку сессии.");
  }
}

/** Reject any native login result that does not explicitly attest fresh password verification. */
export function requireFreshOwnerLoginOutcome(outcome: unknown): void {
  if (outcome !== "fresh") {
    throw new Error("Core Lite не подтвердило новую проверку пароля. Рабочее пространство остаётся закрытым.");
  }
}
