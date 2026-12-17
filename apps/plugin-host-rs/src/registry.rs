use crate::{verify_package, VerifiedPackage};
use std::{
    collections::HashMap,
    fs::{self, File, OpenOptions},
    io::Write,
    path::{Path, PathBuf},
};

/// Cross-process exclusive registry lock. A crash leaves a stale lock and
/// deliberately fails closed until an operator inspects and removes it.
pub struct RegistryLock {
    path: PathBuf,
    file: Option<File>,
}

impl RegistryLock {
    pub fn acquire(root: &Path) -> Result<Self, String> {
        fs::create_dir_all(root).map_err(|_| "plugin root cannot be created")?;
        let metadata = fs::symlink_metadata(root).map_err(|_| "plugin root cannot be inspected")?;
        if !metadata.file_type().is_dir() {
            return Err("plugin root must be a real directory".into());
        }
        let path = root.join(".plugin-host.lock");
        let mut file = OpenOptions::new()
            .write(true)
            .create_new(true)
            .open(&path)
            .map_err(|_| "plugin registry is busy or a stale lock requires operator review")?;
        if writeln!(file, "pid={}", std::process::id()).is_err() || file.sync_all().is_err() {
            drop(file);
            let _ = fs::remove_file(&path);
            return Err("plugin registry lock could not be committed".into());
        }
        Ok(Self {
            path,
            file: Some(file),
        })
    }
}

impl Drop for RegistryLock {
    fn drop(&mut self) {
        self.file.take();
        let _ = fs::remove_file(&self.path);
    }
}

fn path_exists(path: &Path) -> Result<bool, String> {
    match fs::symlink_metadata(path) {
        Ok(_) => Ok(true),
        Err(error) if error.kind() == std::io::ErrorKind::NotFound => Ok(false),
        Err(_) => Err("plugin registry path cannot be inspected".into()),
    }
}

fn regular_marker_exists(package_dir: &Path) -> Result<bool, String> {
    let marker = package_dir.join(".enabled");
    match fs::symlink_metadata(marker) {
        Ok(metadata) if metadata.file_type().is_file() => Ok(true),
        Ok(_) => Err("plugin enablement marker must be a regular file".into()),
        Err(error) if error.kind() == std::io::ErrorKind::NotFound => Ok(false),
        Err(_) => Err("plugin enablement marker cannot be inspected".into()),
    }
}

pub fn verify(
    directory: &Path,
    trust: &HashMap<String, String>,
    grants: &HashMap<String, Vec<String>>,
) -> Result<VerifiedPackage, String> {
    verify_package(directory, trust, grants)
}

pub fn list(root: &Path) -> Result<Vec<String>, String> {
    let _lock = RegistryLock::acquire(root)?;
    let mut names = Vec::new();
    for entry in fs::read_dir(root).map_err(|_| "plugin directory cannot be read")? {
        let entry = entry.map_err(|_| "plugin directory entry is invalid")?;
        let name = entry.file_name().to_string_lossy().into_owned();
        if name.starts_with('.') {
            continue;
        }
        if entry
            .file_type()
            .map_err(|_| "plugin entry type unavailable")?
            .is_dir()
        {
            names.push(name);
        }
    }
    names.sort();
    Ok(names)
}

fn copy_tree(source: &Path, target: &Path) -> Result<(), String> {
    fs::create_dir_all(target).map_err(|_| "staging directory cannot be created")?;
    for entry in fs::read_dir(source).map_err(|_| "source package cannot be read")? {
        let entry = entry.map_err(|_| "source package entry invalid")?;
        let name = entry.file_name();
        // Enablement is operator state, never publisher-controlled package data.
        if name == ".enabled" {
            continue;
        }
        let kind = entry
            .file_type()
            .map_err(|_| "source package type unavailable")?;
        let destination = target.join(name);
        if kind.is_symlink() {
            return Err("symlinks are not allowed in plugin packages".into());
        }
        if kind.is_dir() {
            copy_tree(&entry.path(), &destination)?;
        } else if kind.is_file() {
            fs::copy(entry.path(), destination).map_err(|_| "package file copy failed")?;
        } else {
            return Err("unsupported package entry".into());
        }
    }
    Ok(())
}

pub fn install(
    source: &Path,
    root: &Path,
    trust: &HashMap<String, String>,
    grants: &HashMap<String, Vec<String>>,
) -> Result<PathBuf, String> {
    let _lock = RegistryLock::acquire(root)?;
    let verified = verify_package(source, trust, grants)?;

    let id = &verified.manifest().plugin_id;
    let target = root.join(id);
    let staging = root.join(format!(".{id}.installing"));
    let backup = root.join(format!(".{id}.previous"));

    if path_exists(&staging)? || path_exists(&backup)? {
        return Err("stale install transaction requires operator review".into());
    }
    let target_exists = path_exists(&target)?;
    if target_exists {
        let metadata =
            fs::symlink_metadata(&target).map_err(|_| "installed plugin cannot be inspected")?;
        if !metadata.file_type().is_dir() {
            return Err("installed plugin path must be a real directory".into());
        }
    }
    let was_enabled = if target_exists {
        regular_marker_exists(&target)?
    } else {
        false
    };

    if let Err(error) = copy_tree(source, &staging) {
        let _ = fs::remove_dir_all(&staging);
        return Err(error);
    }
    let staged_verified = match verify_package(&staging, trust, grants) {
        Ok(package) => package,
        Err(error) => {
            let _ = fs::remove_dir_all(&staging);
            return Err(error);
        }
    };
    if let Err(error) =
        crate::runtime::validate_package(&staged_verified, crate::RuntimeLimits::default())
    {
        let _ = fs::remove_dir_all(&staging);
        return Err(error);
    }
    if was_enabled && fs::write(staging.join(".enabled"), b"enabled").is_err() {
        let _ = fs::remove_dir_all(&staging);
        return Err("previous operator enablement state could not be preserved".into());
    }

    if target_exists && fs::rename(&target, &backup).is_err() {
        let _ = fs::remove_dir_all(&staging);
        return Err("existing plugin cannot be staged for replacement".into());
    }
    if fs::rename(&staging, &target).is_err() {
        if target_exists {
            let _ = fs::rename(&backup, &target);
        }
        let _ = fs::remove_dir_all(&staging);
        return Err("plugin promotion failed; previous package restored when possible".into());
    }
    if target_exists && fs::remove_dir_all(&backup).is_err() {
        return Err("new plugin installed but previous package cleanup needs review".into());
    }
    Ok(target)
}

pub fn is_enabled(package_dir: &Path) -> bool {
    regular_marker_exists(package_dir).unwrap_or(false)
}

pub fn set_enabled(root: &Path, plugin_id: &str, enabled: bool) -> Result<(), String> {
    let _lock = RegistryLock::acquire(root)?;
    if plugin_id.is_empty()
        || plugin_id.len() > 64
        || !plugin_id
            .bytes()
            .all(|b| b.is_ascii_lowercase() || b.is_ascii_digit() || b == b'-')
    {
        return Err("invalid plugin identifier".into());
    }
    let directory = root.join(plugin_id);
    let metadata = fs::symlink_metadata(&directory).map_err(|_| "plugin is not installed")?;
    if !metadata.file_type().is_dir() {
        return Err("plugin installation must be a real directory".into());
    }
    let marker = directory.join(".enabled");
    let marker_exists = regular_marker_exists(&directory)?;
    if enabled {
        if !marker_exists {
            let mut file = OpenOptions::new()
                .write(true)
                .create_new(true)
                .open(marker)
                .map_err(|_| "could not enable plugin")?;
            file.write_all(b"enabled")
                .and_then(|_| file.sync_all())
                .map_err(|_| "could not commit plugin enablement")?;
        }
    } else if marker_exists {
        fs::remove_file(marker).map_err(|_| "could not disable plugin")?;
    }
    Ok(())
}
