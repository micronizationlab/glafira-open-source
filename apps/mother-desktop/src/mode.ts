export type AppMode = "desktop" | "server";

export const APP_MODES: readonly AppMode[] = ["desktop", "server"];

export function normalizeMode(value: unknown): AppMode {
  return value === "server" ? "server" : "desktop";
}

export function modeLabel(mode: AppMode): string {
  return mode === "server" ? "GLAFIRA Server" : "GLAFIRA Desktop";
}