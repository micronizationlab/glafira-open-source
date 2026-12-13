export type ProductVariant = "server" | "desktop";
export type ModuleScope = "common" | "server";

export interface NavigationModule {
  id: string;
  label: string;
  icon: string;
  scope: ModuleScope;
}

const MODULES: readonly NavigationModule[] = [
  { id: "overview", label: "Обзор", icon: "◫", scope: "common" },
  { id: "dialogue", label: "Диалог", icon: "◌", scope: "common" },
  { id: "projects", label: "Проекты", icon: "▦", scope: "common" },
  { id: "memory", label: "Память", icon: "◈", scope: "common" },
  { id: "tasks", label: "Задачи", icon: "▤", scope: "common" },
  { id: "task-queue", label: "Очередь задач", icon: "⇄", scope: "common" },
  { id: "agents", label: "Агенты", icon: "◇", scope: "common" },
  { id: "models", label: "AI-модели", icon: "✳", scope: "common" },
  { id: "devices", label: "Устройства", icon: "▣", scope: "common" },
  { id: "settings", label: "Настройки", icon: "⚙", scope: "common" },
  { id: "mother", label: "GLAFIRA Mother", icon: "✿", scope: "server" },
  { id: "server-models", label: "Модели сервера", icon: "◉", scope: "server" },
  { id: "containers", label: "Контейнеры ботов", icon: "▣", scope: "server" },
  { id: "workspaces", label: "Рабочие области", icon: "▥", scope: "server" },
  { id: "storage", label: "Хранилище и backup", icon: "▰", scope: "server" },
  { id: "monitoring", label: "Мониторинг и логи", icon: "⌁", scope: "server" },
  { id: "security", label: "Безопасность", icon: "⛨", scope: "server" },
  { id: "bridge", label: "Android Bridge", icon: "↔", scope: "server" },
];

export function resolveProductVariant(value: unknown): ProductVariant {
  return value === "desktop" ? "desktop" : "server";
}

export function getNavigation(variant: ProductVariant): readonly NavigationModule[] {
  return MODULES.filter((item) => item.scope === "common" || variant === "server");
}

export function getProductName(variant: ProductVariant): string {
  return variant === "server" ? "GLAFIRA Server Desktop" : "GLAFIRA Desktop";
}

export function getModuleGroups(variant: ProductVariant): {
  common: readonly NavigationModule[];
  server: readonly NavigationModule[];
} {
  const visible = getNavigation(variant);
  return {
    common: visible.filter((item) => item.scope === "common"),
    server: visible.filter((item) => item.scope === "server"),
  };
}
