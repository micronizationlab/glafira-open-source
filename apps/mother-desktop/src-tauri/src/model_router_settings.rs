use serde::{Deserialize, Serialize};
use std::fs::{self, OpenOptions};
use std::io::Write;
use std::path::{Path, PathBuf};

use crate::core_supervisor::ModelEnvironment;

const SETTINGS_FILE: &str = "model-router-settings.json";
const MAX_SETTINGS_BYTES: u64 = 4096;

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Eq)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(crate) struct ModelRouterSettings {
    pub schema_version: u16,
    pub enabled: bool,
    pub port: u16,
    pub model: String,
    pub timeout_seconds: u16,
}

impl Default for ModelRouterSettings {
    fn default() -> Self {
        Self {
            schema_version: 1,
            enabled: false,
            port: 8080,
            model: "local-model".to_string(),
            timeout_seconds: 120,
        }
    }
}

impl ModelRouterSettings {
    pub(crate) fn validate(&self) -> Result<Option<ModelEnvironment>, String> {
        if self.schema_version != 1 {
            return Err("Model Router settings schema version is unsupported".to_string());
        }
        ModelEnvironment::from_settings(self.enabled, self.port, &self.model, self.timeout_seconds)
    }

    pub(crate) fn load(config_dir: &Path) -> Result<Self, String> {
        match fs::symlink_metadata(config_dir) {
            Err(error) if error.kind() == std::io::ErrorKind::NotFound => {
                return Ok(Self::default())
            }
            Err(_) => {
                return Err(
                    "Model Router configuration directory could not be inspected".to_string(),
                )
            }
            Ok(_) => validate_config_directory(config_dir)?,
        }
        let path = config_dir.join(SETTINGS_FILE);
        match fs::symlink_metadata(&path) {
            Err(error) if error.kind() == std::io::ErrorKind::NotFound => {
                return Ok(Self::default());
            }
            Err(_) => return Err("Model Router settings file could not be inspected".to_string()),
            Ok(metadata) => {
                if is_reparse_or_symlink(&metadata) || !metadata.is_file() {
                    return Err("Model Router settings path is not a regular file".to_string());
                }
                if metadata.len() > MAX_SETTINGS_BYTES {
                    return Err("Model Router settings file exceeds the size limit".to_string());
                }
            }
        }
        let bytes = fs::read(&path)
            .map_err(|_| "Model Router settings file could not be read".to_string())?;
        let settings: Self = serde_json::from_slice(&bytes)
            .map_err(|_| "Model Router settings file is malformed or unsupported".to_string())?;
        settings.validate()?;
        Ok(settings)
    }

    pub(crate) fn save(&self, config_dir: &Path) -> Result<(), String> {
        self.validate()?;
        validate_existing_config_ancestors(config_dir)?;
        fs::create_dir_all(config_dir)
            .map_err(|_| "Model Router configuration directory could not be created".to_string())?;
        validate_config_directory(config_dir)?;

        let destination = config_dir.join(SETTINGS_FILE);
        if let Ok(metadata) = fs::symlink_metadata(&destination) {
            if is_reparse_or_symlink(&metadata) || !metadata.is_file() {
                return Err("Model Router settings destination is not a regular file".to_string());
            }
        }

        let bytes = serde_json::to_vec(self)
            .map_err(|_| "Model Router settings could not be encoded".to_string())?;
        if bytes.len() as u64 > MAX_SETTINGS_BYTES {
            return Err("Model Router settings exceed the size limit".to_string());
        }

        let pending = pending_path(config_dir);
        if let Ok(metadata) = fs::symlink_metadata(&pending) {
            if is_reparse_or_symlink(&metadata) || !metadata.is_file() {
                return Err("Model Router pending settings path is not a regular file".to_string());
            }
            fs::remove_file(&pending).map_err(|_| {
                "Stale Model Router pending settings could not be removed".to_string()
            })?;
        }
        let mut file = OpenOptions::new()
            .write(true)
            .create_new(true)
            .open(&pending)
            .map_err(|_| "Model Router pending settings file could not be created".to_string())?;
        if let Err(_) = file.write_all(&bytes).and_then(|_| file.sync_all()) {
            drop(file);
            let _ = fs::remove_file(&pending);
            return Err("Model Router settings could not be written safely".to_string());
        }
        drop(file);
        if let Err(_) = crate::commit_pending_recovery_record(&pending, &destination) {
            let _ = fs::remove_file(&pending);
            return Err("Model Router settings could not be committed atomically".to_string());
        }
        Ok(())
    }
}

fn pending_path(config_dir: &Path) -> PathBuf {
    config_dir.join(".model-router-settings.pending")
}

fn validate_existing_config_ancestors(config_dir: &Path) -> Result<(), String> {
    for ancestor in config_dir.ancestors() {
        match fs::symlink_metadata(ancestor) {
            Ok(metadata) if is_reparse_or_symlink(&metadata) || !metadata.is_dir() => {
                return Err(
                    "Model Router configuration path contains a link or non-directory component"
                        .to_string(),
                );
            }
            Ok(_) => {}
            Err(error) if error.kind() == std::io::ErrorKind::NotFound => {}
            Err(_) => {
                return Err(
                    "Model Router configuration directory could not be inspected".to_string(),
                );
            }
        }
    }
    Ok(())
}

fn validate_config_directory(config_dir: &Path) -> Result<(), String> {
    for ancestor in config_dir.ancestors() {
        let metadata = fs::symlink_metadata(ancestor).map_err(|_| {
            "Model Router configuration directory could not be inspected".to_string()
        })?;
        if is_reparse_or_symlink(&metadata) || !metadata.is_dir() {
            return Err(
                "Model Router configuration path contains a link or non-directory component"
                    .to_string(),
            );
        }
    }
    Ok(())
}

#[cfg(windows)]
fn is_reparse_or_symlink(metadata: &std::fs::Metadata) -> bool {
    use std::os::windows::fs::MetadataExt;
    metadata.file_attributes() & 0x400 != 0
}

#[cfg(not(windows))]
fn is_reparse_or_symlink(metadata: &std::fs::Metadata) -> bool {
    metadata.file_type().is_symlink()
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::time::{SystemTime, UNIX_EPOCH};

    fn temp_dir() -> PathBuf {
        let unique = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos();
        let path = std::env::temp_dir().join(format!(
            "glafira-model-router-settings-{}-{unique}",
            std::process::id()
        ));
        fs::create_dir_all(&path).unwrap();
        path
    }

    #[test]
    fn missing_settings_default_to_disabled() {
        let dir = temp_dir();
        let settings = ModelRouterSettings::load(&dir).unwrap();
        assert_eq!(settings, ModelRouterSettings::default());
        assert!(settings.validate().unwrap().is_none());
        fs::remove_dir_all(dir).unwrap();
    }

    #[test]
    fn settings_round_trip_without_secret_fields() {
        let dir = temp_dir();
        let settings = ModelRouterSettings {
            enabled: true,
            port: 8080,
            model: "qwen2.5-1.5b".to_string(),
            timeout_seconds: 90,
            ..ModelRouterSettings::default()
        };
        settings.save(&dir).unwrap();
        assert_eq!(ModelRouterSettings::load(&dir).unwrap(), settings);
        let bytes = fs::read(dir.join(SETTINGS_FILE)).unwrap();
        let text = String::from_utf8(bytes).unwrap();
        assert!(!text.to_ascii_lowercase().contains("api_key"));
        assert!(!text.to_ascii_lowercase().contains("token"));
        fs::remove_dir_all(dir).unwrap();
    }

    #[test]
    fn invalid_loopback_port_model_and_timeout_are_rejected() {
        let invalid = [
            ModelRouterSettings {
                enabled: true,
                port: 0,
                ..ModelRouterSettings::default()
            },
            ModelRouterSettings {
                enabled: true,
                model: "model with spaces".to_string(),
                ..ModelRouterSettings::default()
            },
            ModelRouterSettings {
                enabled: true,
                timeout_seconds: 601,
                ..ModelRouterSettings::default()
            },
        ];
        for settings in invalid {
            assert!(settings.validate().is_err());
        }
    }

    #[test]
    fn unknown_fields_and_unsupported_schema_fail_closed() {
        let dir = temp_dir();
        let path = dir.join(SETTINGS_FILE);
        fs::write(&path, br#"{"schemaVersion":1,"enabled":false,"port":8080,"model":"local-model","timeoutSeconds":120,"apiKey":"secret"}"#).unwrap();
        assert!(ModelRouterSettings::load(&dir).is_err());
        fs::write(&path, br#"{"schemaVersion":99,"enabled":false,"port":8080,"model":"local-model","timeoutSeconds":120}"#).unwrap();
        assert!(ModelRouterSettings::load(&dir).is_err());
        fs::remove_dir_all(dir).unwrap();
    }

    #[cfg(unix)]
    #[test]
    fn linked_settings_file_and_config_directory_are_rejected() {
        use std::os::unix::fs::symlink;

        let dir = temp_dir();
        let real = dir.join("real");
        fs::create_dir_all(&real).unwrap();
        let secret = real.join(SETTINGS_FILE);
        fs::write(
            &secret,
            serde_json::to_vec(&ModelRouterSettings::default()).unwrap(),
        )
        .unwrap();

        let linked_file_dir = dir.join("linked-file");
        fs::create_dir_all(&linked_file_dir).unwrap();
        symlink(&secret, linked_file_dir.join(SETTINGS_FILE)).unwrap();
        assert!(ModelRouterSettings::load(&linked_file_dir).is_err());

        let linked_dir = dir.join("linked-dir");
        symlink(&real, &linked_dir).unwrap();
        assert!(ModelRouterSettings::load(&linked_dir).is_err());
        fs::remove_dir_all(dir).unwrap();
    }

    #[cfg(unix)]
    #[test]
    fn save_rejects_linked_ancestor_before_creating_descendants() {
        use std::os::unix::fs::symlink;

        let dir = temp_dir();
        let real = dir.join("real");
        fs::create_dir_all(&real).unwrap();
        let linked = dir.join("linked");
        symlink(&real, &linked).unwrap();
        let target = linked.join("missing").join("nested");
        assert!(ModelRouterSettings::default().save(&target).is_err());
        assert!(!real.join("missing").exists());
        fs::remove_dir_all(dir).unwrap();
    }

    #[test]
    fn oversized_settings_fail_closed() {
        let dir = temp_dir();
        fs::write(
            dir.join(SETTINGS_FILE),
            vec![b'x'; MAX_SETTINGS_BYTES as usize + 1],
        )
        .unwrap();
        assert!(ModelRouterSettings::load(&dir).is_err());
        fs::remove_dir_all(dir).unwrap();
    }
}
