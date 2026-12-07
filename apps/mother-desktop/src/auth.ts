export type OwnerAuthMode =
  | "checking"
  | "setup"
  | "login"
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

/**
 * A failed password submission must never unlock a session left by an earlier
 * attempt. If a session exists, revoke it before returning to the login form.
 */
export function ownerLoginFailureAction(
  sessionAuthenticated: boolean,
): "revoke" | "remain_locked" {
  return sessionAuthenticated ? "revoke" : "remain_locked";
}
