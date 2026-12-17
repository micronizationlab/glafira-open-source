use serde_json::Value;
use tauri::AppHandle;
use tauri_plugin_store::StoreExt;

const STORE_FILE: &str = "ui-preferences.json";
const ACTIVE_PAGE_KEY: &str = "active_page";
const ALLOWED_ACTIVE_PAGES: &[&str] = &[
    "overview",
    "dialogue",
    "projects",
    "memory",
    "tasks",
    "task-queue",
    "agents",
    "models",
    "devices",
    "settings",
    "mother",
    "server-models",
    "containers",
    "workspaces",
    "storage",
    "monitoring",
    "security",
    "bridge",
];

fn is_allowed_active_page(page_id: &str) -> bool {
    ALLOWED_ACTIVE_PAGES.contains(&page_id)
}

/// Load only the one non-sensitive navigation preference. Invalid persisted
/// values are discarded rather than reflected into the WebView.
pub fn get_active_navigation_page(app: &AppHandle) -> Result<Option<String>, String> {
    let store = app
        .store(STORE_FILE)
        .map_err(|_| "UI preferences are unavailable".to_string())?;
    match store.get(ACTIVE_PAGE_KEY) {
        Some(Value::String(page_id)) if is_allowed_active_page(&page_id) => Ok(Some(page_id)),
        Some(_) => {
            store.delete(ACTIVE_PAGE_KEY);
            store
                .save()
                .map_err(|_| "UI preferences could not be repaired".to_string())?;
            Ok(None)
        }
        None => Ok(None),
    }
}

/// Persist a fixed navigation ID only; there is no generic key/value command.
pub fn set_active_navigation_page(app: &AppHandle, page_id: String) -> Result<(), String> {
    if !is_allowed_active_page(&page_id) {
        return Err("Navigation page is not allowlisted".to_string());
    }
    let store = app
        .store(STORE_FILE)
        .map_err(|_| "UI preferences are unavailable".to_string())?;
    store.set(ACTIVE_PAGE_KEY, Value::String(page_id));
    store
        .save()
        .map_err(|_| "UI preferences could not be saved".to_string())
}

#[cfg(test)]
mod tests {
    use super::{is_allowed_active_page, ALLOWED_ACTIVE_PAGES};

    #[test]
    fn navigation_allowlist_contains_only_known_page_identifiers() {
        assert!(is_allowed_active_page("overview"));
        assert!(is_allowed_active_page("bridge"));
        assert_eq!(ALLOWED_ACTIVE_PAGES.len(), 18);
    }

    #[test]
    fn arbitrary_and_sensitive_identifiers_are_rejected() {
        for value in [
            "",
            "../secrets",
            "owner-token",
            "session",
            "recovery-secret",
            "permission",
            "authority",
            "unknown-page",
        ] {
            assert!(
                !is_allowed_active_page(value),
                "unexpectedly allowed {value}"
            );
        }
    }
}
