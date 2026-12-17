use crate::{verify_package, VerifiedPackage};
use std::{collections::HashMap, fs, path::{Path, PathBuf}};

pub fn verify(directory: &Path, trust: &HashMap<String, String>, grants: &HashMap<String, Vec<String>>) -> Result<VerifiedPackage, String> {
    verify_package(directory, trust, grants)
}

pub fn list(root: &Path) -> Result<Vec<String>, String> {
    let mut names = Vec::new();
    for entry in fs::read_dir(root).map_err(|_| "plugin directory cannot be read")? {
        let entry = entry.map_err(|_| "plugin directory entry is invalid")?;
        let name = entry.file_name().to_string_lossy().into_owned();
        if name.starts_with('.') { continue; }
        if entry.file_type().map_err(|_| "plugin entry type unavailable")?.is_dir()
            && entry.path().join("manifest.json").is_file() {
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
        let kind = entry.file_type().map_err(|_| "source package type unavailable")?;
        let destination = target.join(entry.file_name());
        if kind.is_symlink() { return Err("symlinks are not allowed in plugin packages".into()); }
        if kind.is_dir() { copy_tree(&entry.path(), &destination)?; }
        else if kind.is_file() { fs::copy(entry.path(), destination).map_err(|_| "package file copy failed")?; }
        else { return Err("unsupported package entry".into()); }
    }
    Ok(())
}

pub fn install(source: &Path, root: &Path, trust: &HashMap<String, String>, grants: &HashMap<String, Vec<String>>) -> Result<PathBuf, String> {
    let verified = verify_package(source, trust, grants)?;
    fs::create_dir_all(root).map_err(|_| "plugin root cannot be created")?;
    let id = &verified.manifest.plugin_id;
    let target = root.join(id);
    let staging = root.join(format!(".{id}.installing"));
    let backup = root.join(format!(".{id}.previous"));
    if staging.exists() || backup.exists() { return Err("stale install transaction requires operator review".into()); }
    if let Err(error) = copy_tree(source, &staging) {
        let _ = fs::remove_dir_all(&staging);
        return Err(error);
    }
    if let Err(error) = verify_package(&staging, trust, grants) {
        let _ = fs::remove_dir_all(&staging);
        return Err(error);
    }
    if target.exists() { fs::rename(&target, &backup).map_err(|_| "existing plugin cannot be staged for replacement")?; }
    if fs::rename(&staging, &target).is_err() {
        if backup.exists() { let _ = fs::rename(&backup, &target); }
        let _ = fs::remove_dir_all(&staging);
        return Err("atomic plugin promotion failed; previous package restored when possible".into());
    }
    if backup.exists() { fs::remove_dir_all(&backup).map_err(|_| "new plugin installed but previous package cleanup needs review")?; }
    Ok(target)
}

pub fn set_enabled(root: &Path, plugin_id: &str, enabled: bool) -> Result<(), String> {
    if plugin_id.is_empty() || !plugin_id.bytes().all(|b| b.is_ascii_lowercase() || b.is_ascii_digit() || b == b'-') {
        return Err("invalid plugin identifier".into());
    }
    let directory = root.join(plugin_id);
    if !directory.is_dir() { return Err("plugin is not installed".into()); }
    let marker = directory.join(".enabled");
    if enabled { fs::write(marker, b"enabled").map_err(|_| "could not enable plugin")?; }
    else if marker.exists() { fs::remove_file(marker).map_err(|_| "could not disable plugin")?; }
    Ok(())
}

pub fn is_enabled(package_dir: &Path) -> bool { package_dir.join(".enabled").is_file() }
